"""Show or apply items of a dream proposal (<journal repo>/dreams/<date>/<project>/) to the local Claude Code memory.

    python -I apply.py show  <dream dir> D-01 [D-02 ...]   unified diff of what each item would do locally
    python -I apply.py apply <dream dir> D-01 [D-02 ...]   apply, then mark [x] or [!] in CHANGES.md
    python -I apply.py refuse <dream dir> D-03 [...]        mark [-] in CHANGES.md

Per file of an item: in files/ and base/ = change, files/ only = create, base/ only = remove.
The proposal was made from the scrubbed mirror, so only the base-to-proposal diff is applied to the
local file. A hunk that touches a [redacted] line, or a local file that drifted from the base, skips the item.
"""

import difflib
import json
import re
import sys
from pathlib import Path

REDACTED = "[redacted]"
HEADER = re.compile(r"^## (D-\d+) · (\S+) · \[(.)\]\s*$")

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import memory_mirror as mirror  # noqa: E402
journal = mirror.journal


class Skip(Exception):
    pass


def local_memory(project):
    cfg = json.loads(journal.CONFIG.read_text(encoding="utf-8"))
    for path in cfg.get("projects") or []:
        if Path(path).name == project:
            return journal.PROJECTS_DIR / mirror.project_slug(path) / "memory"
    sys.exit(f"project {project} not in {journal.CONFIG}")


def read(path):
    return path.read_text(encoding="utf-8").splitlines(keepends=True) if path.exists() else None


def parse_items(changes):
    items, current = {}, None
    for i, line in enumerate(changes):
        m = HEADER.match(line)
        if m:
            current = m.group(1)
            items[current] = {"line": i, "action": m.group(2), "status": m.group(3), "files": []}
        elif current and line.startswith(("- Files:", "- Arquivos:")):  # dreams before 2026-11-24 are in Portuguese
            items[current]["files"] = [f.strip() for f in line.split(":", 1)[1].split(",") if f.strip()]
    return items


def links(line):
    return re.findall(r"\]\(([^)\s]+\.md)\)", line)


def merge(base, proposal, local, keep=lambda line: False):
    # base and local have the same lines except where the mirror redacted a value
    out = []
    for op, b1, b2, p1, p2 in difflib.SequenceMatcher(None, base, proposal, autojunk=False).get_opcodes():
        if op == "equal":
            out += local[b1:b2]
            continue
        if any(REDACTED in line for line in base[b1:b2]):
            raise Skip("the change touches a [redacted] line")
        out += [line for line in local[b1:b2] if keep(line)] + proposal[p1:p2]
    return out


def plan(dream, memory, name, names):
    """Return (target path, new lines or None for delete)."""
    base, proposal = read(dream / "base" / name), read(dream / "files" / name)
    target = memory / name
    local = read(target)
    if proposal and any(REDACTED in line for line in proposal) and not base:
        raise Skip(f"{name}: new proposal contains [redacted]")
    if base is None:
        if local is not None:
            raise Skip(f"{name}: already exists locally")
        return target, proposal
    if local is None:
        raise Skip(f"{name}: no longer exists locally")
    if mirror.scrub("".join(local), names).splitlines(keepends=True) != base:
        raise Skip(f"{name}: local file changed since the proposal")
    if proposal is None:
        return target, None
    keep = lambda line: False
    if name == "MEMORY.md":
        # a pointer the proposal drops survives if its file still exists (the item that removed it was refused)
        proposed = {l for line in proposal for l in links(line)}
        keep = lambda line: bool(links(line)) and all((memory / l).exists() and l not in proposed for l in links(line))
    return target, merge(base, proposal, local, keep)


def drop_dangling(lines, memory, pending):
    # index lines group several pointers; drop only the links whose file will not exist
    kept, dropped = [], []
    for line in lines:
        missing = [l for l in links(line) if not (memory / l).exists() and l not in pending]
        if not missing:
            kept.append(line)
            continue
        dropped += missing
        for l in missing:
            line = re.sub(r" ?\[[^\]]*\]\(" + re.escape(l) + r"\)", "", line)
        if links(line):
            kept.append(line)
    return kept, dropped


def item_plan(dream, memory, item):
    names = {f.stem for f in memory.glob("*.md")}
    steps = [plan(dream, memory, name, names) for name in item["files"]]
    if not steps:
        raise Skip("item lists no files")
    return steps


def set_status(changes, item, mark, note=None):
    line = changes[item["line"]]
    changes[item["line"]] = re.sub(r"\[.\]\s*$", f"[{mark}]\n", line)
    if note:
        changes.insert(item["line"] + 1, f"- Note: {note}\n")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cmd, dream, ids = sys.argv[1], Path(sys.argv[2]), sys.argv[3:]
    if not journal.load_config():
        sys.exit("claude-memory.json not found")
    memory = local_memory(dream.name)
    changes_path = dream / "CHANGES.md"
    changes = read(changes_path)
    items = parse_items(changes)
    unknown = [i for i in ids if i not in items]
    if unknown:
        sys.exit(f"unknown items: {unknown}")

    marks = []
    # in file order, so the index item (last) sees what the earlier items did
    for item_id in sorted(ids, key=lambda i: items[i]["line"]):
        item = items[item_id]
        if cmd == "refuse":
            marks.append((item, "-", None))
            print(f"{item_id}: refused")
            continue
        try:
            steps = item_plan(dream, memory, item)
        except Skip as e:
            print(f"{item_id}: skipped, {e}")
            marks.append((item, "!", str(e)))
            continue
        pending = {t.name for t, new in steps if new is not None}
        if cmd == "show":
            # preview as if every other proposed file were approved
            pending |= {f.name for f in (dream / "files").glob("*.md")}
        for target, new in steps:
            if new is not None and target.name == "MEMORY.md":
                new, dropped = drop_dangling(new, memory, pending)
                for d in dropped:
                    print(f"{item_id}: pointer dropped, target does not exist: {d}")
            old = read(target) or []
            if cmd == "show":
                sys.stdout.writelines(difflib.unified_diff(old, new or [], f"local/{target.name}", f"new/{target.name}"))
            elif new is None:
                target.unlink()
            else:
                target.write_text("".join(new), encoding="utf-8", newline="\n")
        if cmd == "apply":
            marks.append((item, "x", None))
            print(f"{item_id}: applied")

    if cmd in ("apply", "refuse"):
        # bottom-up so inserted notes do not shift the header lines still to be marked
        for item, mark, note in sorted(marks, key=lambda m: m[0]["line"], reverse=True):
            set_status(changes, item, mark, note)
        changes_path.write_text("".join(changes), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
