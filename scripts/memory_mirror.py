"""Mirror each tracked project's Claude Code memory into the journal repo (memory/<project>/).

Runs on SessionEnd. Reuses journal.py for config, secret scrubbing and push,
so the cloud routine can read the memory and dream over it. The local memory is never written.
"""

import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import journal  # noqa: E402


def project_slug(path):
    return re.sub(r"[^A-Za-z0-9]", "-", path)


def scrub(text, names):
    # The journal's long-token rule also matches long memory slugs; keep links to other memories intact.
    keep = [r"\[\[[^\[\]\n]+\]\]"] + [re.escape(n) for n in sorted(names, key=len, reverse=True)]
    pattern = re.compile("|".join(keep))
    parts, last = [], 0
    for match in pattern.finditer(text):
        parts.append(journal.scrub(text[last:match.start()]))
        parts.append(match.group(0))
        last = match.end()
    parts.append(journal.scrub(text[last:]))
    return "".join(parts)


def mirror(src, dest):
    dest.mkdir(parents=True, exist_ok=True)
    files = list(src.glob("*.md"))
    names = {f.stem for f in files}
    wanted = set()
    for file in files:
        wanted.add(file.name)
        text = scrub(file.read_text(encoding="utf-8", errors="replace"), names)
        target = dest / file.name
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            target.write_text(text, encoding="utf-8", newline="\n")
    for stale in dest.glob("*.md"):
        if stale.name not in wanted:
            stale.unlink()


def commit():
    lock = journal.STATE / "push.lock"
    journal.STATE.mkdir(parents=True, exist_ok=True)
    for _ in range(30):
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            if time.time() - lock.stat().st_mtime > 300:
                lock.unlink(missing_ok=True)
            time.sleep(1)
    else:
        return False
    try:
        journal._git("add", "memory")
        if journal._git("diff", "--cached", "--quiet").returncode == 0:
            return False
        journal._git("commit", "-q", "-m", f"memory: mirror {datetime.now():%Y-%m-%d %H:%M}")
        return True
    finally:
        lock.unlink(missing_ok=True)


def main():
    if not journal.load_config():
        return
    cfg = json.loads(journal.CONFIG.read_text(encoding="utf-8"))
    for project in cfg.get("projects") or []:
        src = journal.PROJECTS_DIR / project_slug(project) / "memory"
        if src.is_dir():
            mirror(src, journal.REPO / "memory" / Path(project).name)
    if commit():
        journal.push()


if __name__ == "__main__":
    main()
