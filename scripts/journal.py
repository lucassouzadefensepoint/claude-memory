"""claude-memory: a Claude Code session journal kept in a git repo you own.

Hook entry points (stdin is the hook JSON):
    journal.py stop     after every reply: capture, then maybe push
    journal.py start    on session start: pull, recover, inject context
    journal.py push     commit and push sessions/ (spawned detached by stop)

Settings come from ~/.claude/claude-memory.json (override with CLAUDE_MEMORY_CONFIG):
    {"repo": "/path/to/journal-repo", "projects": ["/path/to/project", ...]}
An empty "projects" list captures every project. Headless runs (entrypoint sdk-*) are skipped.
Without a config file the hooks do nothing.
"""

import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

CONFIG = Path(os.environ.get("CLAUDE_MEMORY_CONFIG") or Path.home() / ".claude" / "claude-memory.json")
PROJECTS_DIR = Path.home() / ".claude" / "projects"
PUSH_INTERVAL = 600
RECOVERY_WINDOW = 3 * 24 * 3600
GIT_TIMEOUT = 60

REPO = RAW = STATE = None
TRACKED = []

SKIP_PREFIXES = (
    "<command-name>",
    "<command-message>",
    "<local-command-stdout>",
    "<local-command-caveat>",
    "<task-notification>",
    "<system-reminder>",
    "[SYSTEM NOTIFICATION",
    "Caveat:",
)

# A slug part: a word or camelCase name with up to 4 trailing digits (story165, central1), a number up to 8 digits
# (dates, revisions), or a 1-3 character id (78j, v1). Anything else, such as hex groups or uppercase key groups, is opaque.
_SLUG_PART = re.compile(r"(?:[A-Z]?[a-z]+)+\d{0,4}|\d{1,8}|[a-z0-9]{1,3}|[A-Z]")


def _opaque(match):
    # Fail closed: keep a long token only when it reads as words (a memory slug, a branch name, a revision id).
    token = match.group(0)
    parts = [p for p in re.split(r"[-_]+", token) if p]
    if all(_SLUG_PART.fullmatch(p) for p in parts) and any(re.match(r"[A-Za-z]{5}", p) for p in parts):
        return token
    return "[redacted]"


SECRET_PATTERNS = [
    (re.compile(r"(?i)(PGPASSWORD\s*=\s*)('[^']*'|\"[^\"]*\"|\S+)"), r"\1[redacted]"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]{12,}"), r"\1[redacted]"),
    (re.compile(r"(?i)\b(password|passwd|pwd|secret|token|api[_-]?key|senha)(\s*[:=]\s*)('[^']*'|\"[^\"]*\"|\S+)"), r"\1\2[redacted]"),
    (re.compile(r"\b(?:sk|ghp|gho|xox[abpr]|AKIA)[A-Za-z0-9_-]{12,}"), "[redacted]"),
    # Password-shaped words typed in prose: upper, lower, digit and symbol, no path or URL characters.
    (re.compile(r"(?<![\w/\\.@-])(?=[^\s/\\`'\"]*[A-Z])(?=[^\s/\\`'\"]*[a-z])(?=[^\s/\\`'\"]*\d)(?=[^\s/\\`'\"]*[!@#$%^&*?])[^\s/\\`'\"<>()\[\]]{8,}"), "[redacted]"),
    # Long opaque tokens: letters and digits mixed, no path separators, not a plain hex SHA or a file name.
    (re.compile(r"\b(?![0-9a-f]{40,}\b)(?![A-Za-z0-9_-]+\.[A-Za-z]\w*)(?=[A-Za-z0-9_-]*\d)(?=[A-Za-z0-9_-]*[A-Za-z])[A-Za-z0-9_-]{40,}={0,2}"), _opaque),
]


def configure(repo, projects=()):
    global REPO, RAW, STATE, TRACKED
    REPO = Path(repo).expanduser()
    RAW = REPO / "sessions" / "raw"
    STATE = REPO / ".state"
    TRACKED = [_norm(p) for p in projects]


def load_config():
    if not CONFIG.exists():
        return False
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    if not cfg.get("repo"):
        return False
    configure(cfg["repo"], cfg.get("projects") or [])
    return True


def _norm(path):
    return os.path.normcase(os.path.normpath(os.path.expanduser(path)))


def is_tracked(cwd):
    if not cwd:
        return False
    if not TRACKED:
        return True
    norm = _norm(cwd)
    return any(norm == root or norm.startswith(root.rstrip(os.sep) + os.sep) for root in TRACKED)


def scrub(text):
    for pattern, repl in SECRET_PATTERNS:
        text = pattern.sub(repl, text)
    return text


def _answer_tool_ids(record, pending):
    """Remember AskUserQuestion calls so their answers are kept as user text."""
    content = (record.get("message") or {}).get("content")
    if isinstance(content, list):
        for block in content:
            if block.get("type") == "tool_use" and block.get("name") == "AskUserQuestion":
                pending.add(block.get("id"))


def entries(record, pending):
    """Yield (role, text) pairs worth keeping from one transcript record."""
    if record.get("isSidechain") or record.get("isMeta") or record.get("isCompactSummary"):
        return
    kind = record.get("type")
    content = (record.get("message") or {}).get("content")
    if kind == "assistant":
        _answer_tool_ids(record, pending)
        if isinstance(content, list):
            text = "\n\n".join(b.get("text", "") for b in content if b.get("type") == "text").strip()
            if text:
                yield "Claude", text
    elif kind == "user":
        if isinstance(content, str):
            text = content.strip()
            if text and not text.startswith(SKIP_PREFIXES):
                yield "User", text
        elif isinstance(content, list):
            for block in content:
                if block.get("type") == "text":
                    text = block.get("text", "").strip()
                    if text and not text.startswith(SKIP_PREFIXES):
                        yield "User", text
                elif block.get("type") == "tool_result" and block.get("tool_use_id") in pending:
                    pending.discard(block.get("tool_use_id"))
                    result = block.get("content")
                    if isinstance(result, list):
                        result = "\n".join(r.get("text", "") for r in result if r.get("type") == "text")
                    if result:
                        yield "User (answer)", str(result).strip()


def _load_state(session_id):
    path = STATE / f"{session_id}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"offset": 0, "file": None, "pending": []}


def _save_state(session_id, state):
    STATE.mkdir(parents=True, exist_ok=True)
    tmp = STATE / f"{session_id}.json.tmp"
    tmp.write_text(json.dumps(state), encoding="utf-8")
    os.replace(tmp, STATE / f"{session_id}.json")


def _stamp(ts):
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()
        return dt.strftime("%Y-%m-%d %H:%M")
    except (AttributeError, ValueError):
        return ""


def _local_day(ts):
    return _stamp(ts)[:10] or None


def capture(session_id, transcript_path):
    """Append new text from the transcript to the session's raw log. Returns blocks written."""
    transcript = Path(transcript_path)
    if not transcript.exists():
        return 0
    state = _load_state(session_id)
    pending = set(state.get("pending", []))
    with transcript.open("rb") as fh:
        fh.seek(state["offset"])
        data = fh.read()
    end = data.rfind(b"\n")
    if end < 0:
        return 0
    chunk = data[: end + 1]

    blocks = []
    cwd = None
    started = None
    for line in chunk.splitlines():
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        cwd = record.get("cwd") or cwd
        started = started or _local_day(record.get("timestamp"))
        for role, text in entries(record, pending):
            blocks.append(f"### {role} · {_stamp(record.get('timestamp'))}\n\n{scrub(text)}\n")

    if state["file"] is None and blocks:
        day = started or datetime.now().strftime("%Y-%m-%d")
        state["file"] = f"{day}-{session_id[:8]}.md"
        RAW.mkdir(parents=True, exist_ok=True)
        header = f"# Session {session_id}\n\n- Project: `{cwd or '?'}`\n- Started: {day}\n\n"
        (RAW / state["file"]).write_text(header, encoding="utf-8")
    if blocks:
        with (RAW / state["file"]).open("a", encoding="utf-8") as out:
            out.write("\n".join(blocks) + "\n")

    state["offset"] += len(chunk)
    state["pending"] = sorted(pending)
    _save_state(session_id, state)
    return len(blocks)


def _git(*args):
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, timeout=GIT_TIMEOUT)


def push():
    lock = STATE / "push.lock"
    STATE.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        if time.time() - lock.stat().st_mtime < 300:
            return
        lock.unlink(missing_ok=True)
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.close(fd)
    try:
        _git("add", "sessions")
        if _git("diff", "--cached", "--quiet").returncode != 0:
            _git("commit", "-q", "-m", f"sessions: journal {datetime.now():%Y-%m-%d %H:%M}")
        _git("pull", "-q", "--rebase", "--autostash")
        _git("push", "-q")
        (STATE / "last_push").write_text(str(time.time()), encoding="utf-8")
    finally:
        lock.unlink(missing_ok=True)


def _spawn_push():
    kwargs = {}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen(
        [sys.executable, "-I", str(Path(__file__).resolve()), "push"],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        close_fds=True, **kwargs,
    )


def _push_due():
    marker = STATE / "last_push"
    if not marker.exists():
        return True
    try:
        return time.time() - float(marker.read_text(encoding="utf-8")) >= PUSH_INTERVAL
    except ValueError:
        return True


def wanted(transcript):
    """True for an interactive session in a tracked project. Reads only the first records."""
    cwd = entrypoint = None
    with Path(transcript).open("r", encoding="utf-8", errors="replace") as fh:
        for _, line in zip(range(50), fh):
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            cwd = cwd or record.get("cwd")
            entrypoint = entrypoint or record.get("entrypoint")
            if cwd and entrypoint:
                break
    return is_tracked(cwd) and not (entrypoint or "").startswith("sdk")


def recover(skip_session=None):
    """Capture recent transcripts whose journal fell behind (crash, killed terminal)."""
    cutoff = time.time() - RECOVERY_WINDOW
    recovered = 0
    for transcript in PROJECTS_DIR.glob("*/*.jsonl"):
        session_id = transcript.stem
        if session_id == skip_session or transcript.stat().st_mtime < cutoff:
            continue
        state = _load_state(session_id)
        if state["offset"] >= transcript.stat().st_size:
            continue
        if state["file"] is None and not wanted(transcript):
            continue
        recovered += capture(session_id, transcript)
    return recovered


def on_stop(hook):
    if not is_tracked(hook.get("cwd")):
        return
    if _load_state(hook["session_id"])["file"] is None and not wanted(hook["transcript_path"]):
        return
    capture(hook["session_id"], hook["transcript_path"])
    if _push_due():
        _spawn_push()


def on_start(hook):
    if not is_tracked(hook.get("cwd")):
        return
    try:
        _git("pull", "-q", "--rebase", "--autostash")
    except subprocess.TimeoutExpired:
        pass
    recover(skip_session=hook.get("session_id"))

    if hook.get("source") not in ("resume", "compact"):
        return
    state = _load_state(hook["session_id"])
    logs = sorted(RAW.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)[:3]
    lines = ["Session journal (claude-memory): earlier turns of your sessions, written as they happened."]
    if state["file"]:
        lines.append(f"- This session: {RAW / state['file']}")
    lines += [f"- Recent: {p}" for p in logs if p.name != state["file"]]
    lines.append("Read the relevant log before relying on the compaction summary for earlier decisions.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "\n".join(lines)}}))


def main():
    if not load_config():
        return
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "push":
        push()
        return
    hook = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
    if mode == "stop":
        on_stop(hook)
    elif mode == "start":
        on_start(hook)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # a journal failure must never block the session
        log_dir = STATE or Path.home() / ".claude"
        log_dir.mkdir(parents=True, exist_ok=True)
        with (log_dir / "claude-memory-errors.log").open("a", encoding="utf-8") as log:
            log.write(f"{datetime.now(timezone.utc).isoformat()} {type(exc).__name__}: {exc}\n")
