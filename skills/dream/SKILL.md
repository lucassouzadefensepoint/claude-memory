---
name: dream
description: Reviews a dream (a proposal to reorganize Claude Code's local memory, written by your journal routine to <journal repo>/dreams/) and applies only the items the user approves. Use when the user types /dream or asks to "review the dream", "apply the dreaming", "what did the dream propose".
argument-hint: "[date YYYY-MM-DD]"
---

Review and apply a dream from the journal repo. Format in `templates/SPEC.md` of this plugin, section Dreaming. `apply.py` sits in this skill's base directory; below, `<skill dir>` is that directory.

## Find the dream

1. Read `repo` from `~/.claude/claude-memory.json` and run `git -C <repo> pull -q --ff-only`. If it fails, stop and say why: applying an old dream can repeat a refused item.
2. With a date argument, use `<repo>/dreams/<date>/`. Without one, use the newest dream that still has a `[ ]` item.
3. No `dreams/` folder or nothing pending: say so in one line and stop. If there is no `dreams/` folder at all, mention that dreams come from the routine template in `templates/routine-prompt.md`.

## Review (one item at a time)

For each project and each `[ ]` item in `CHANGES.md`, in this order:

1. Run `python3 -I "<skill dir>/apply.py" show <dream>/<project> D-NN` (`python` on Windows).
2. Show: action, reason, sources, and the diff (short; past 40 lines, summarize and show only the part that changes a rule).
3. Ask with `AskUserQuestion`: Apply / Refuse / Skip for now. The `index` item (MEMORY.md) always goes last.
4. Keep the answer; do not apply yet.

## Apply

1. `python3 -I "<skill dir>/apply.py" apply <dream>/<project> <approved ids>`
2. `python3 -I "<skill dir>/apply.py" refuse <dream>/<project> <refused ids>`
3. Skipped items stay `[ ]` and come back on the next /dream.
4. Commit only `CHANGES.md`: `git -C <repo> add dreams && git -C <repo> commit -m "dream: review <date>"`, then `git -C <repo> push`. The plugin's SessionEnd hook mirrors the new memory on its own.

## Answer

Reply in the language the user wrote in.

- First line: how many applied, refused, and skipped on conflict.
- For each `[!]`, the reason the script printed and what to do (usually: wait for the next dream, which will see the current memory).

## Rules

- Never edit the local memory by hand or outside `apply.py`. Nothing without the item's approval.
- Never edit `memory/`, `ledger/` or older dreams in the journal repo; only the `CHANGES.md` statuses, through the script.
- Never show passwords or tokens, even if they appear in the local diff; replace them with `(omitted)`.
