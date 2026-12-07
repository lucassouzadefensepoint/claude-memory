# Daily routine: session digest, ledger and dreaming

You run once a day in the cloud on a fresh clone of this journal repo (private). Do the steps below in order, then stop. Work only inside this repo. Format reference: `SPEC.md`.

## 0. Mode and state

1. Read `tools/routine.yml`. `mode: dry-run` means commit to a new branch `claude/routine-dry-run-YYYY-MM-DD` and push that branch only. `mode: live` means commit to `main` and push `main`.
2. Read `tools/routine-state.json` (`{"last_run": "<ISO 8601 UTC>", "last_dream": "YYYY-MM-DD"}`). The window is `last_run` until now; if missing, the last 24 hours.

## 1. One-on-ones (optional, for managers)

Skip this step if `people/roster.yml` does not exist. Otherwise, for each person in it:

1. Find 1:1 meetings in the window with that person in the meeting connectors you have (Fathom, Gemini notes in Google Drive, Fireflies, Claude Meetings, recap emails in Gmail). Skip group meetings. Merge sources that cover the same meeting.
2. Write `people/<slug>/1on1/YYYY-MM-DD.md` (skip if it exists): `# 1:1 <Name> · YYYY-MM-DD`, one `- Source: <tool> <link>` line per source, then `## Summary`, `## Decisions`, `## Actions` (`- [ ] Owner: action`).
3. If the person has `slack_dm`, read that DM for the window and append notable items to `people/<slug>/slack/YYYY-MM.md` as `- YYYY-MM-DD HH:MM: fact ([link](...))`.
4. Update `people/<slug>/actions.md`: add new actions under the owner's heading with their source; mark `[x]` only when a newer source shows it is done, citing it inline.
5. Append only durable themes to `people/<slug>/profile.md`, one line each with the source date.

## 2. Session digest

For each file in `sessions/raw/`: if `sessions/digest/<same name>` is missing, or the raw file's last commit time (`git log -1 --format=%ct -- <file>`) is newer than the digest's, write or rewrite the digest:

```
# Digest · <raw file name without .md>
- Raw: sessions/raw/<file>
- Project: <project dir from the log>

## Current state
## Decisions
## User corrections
## Rejected hypotheses
## Open items
```

Short factual bullets. "User corrections" lists every time the user corrected Claude, with the rule it implies. "Rejected hypotheses" lists what was tried and ruled out, with why. Empty sections say `- None.`

## 2b. Ledger

For each digest, skip it if its lessons are already in `ledger/` (grep for `sessions/digest/<file>`). Otherwise append one line per new lesson to the month of the session date, format and types in `SPEC.md`. `NN` continues the highest number used for that date. Leave out product decisions, people and anything one-off. Write the rule, not the story. A lesson that refines an older line gets ` · supersedes: <old id>`. Never edit or delete existing lines.

## 2c. Dreaming (weekly)

Run only when today is Sunday or `last_dream` is missing or more than 7 days old. For each folder in `memory/`:

1. Read `memory/<project>/MEMORY.md`, the ledger lines since `last_dream` (all on the first dream), the digests since `last_dream`, and every `dreams/*/<project>/CHANGES.md`. Items `[-]` were refused: never propose them again. Items `[ ]` are pending: do not repeat them.
2. Grep for the memory files each lesson touches; do not read all of `memory/<project>/`.
3. Propose at most 15 items, most useful first: `create` (a lesson seen twice, or one explicit "always"/"never", with no memory file yet), `change` (a file the ledger or a newer digest contradicts or refines), `merge` (files saying the same thing; repoint links), `remove` (plainly stale), `index` (`MEMORY.md` pointers, under 200 lines and 20 KB). Each file appears in one item only; `MEMORY.md` only in a single `index` item, the last one. List every touched file on the item's `- Files:` line.
4. Write `dreams/YYYY-MM-DD/<project>/`: `CHANGES.md`; `files/<name>.md` with the full proposed content of each created or changed file (same frontmatter shape); `base/<name>.md` with a copy of the current mirror file for every file changed or removed.
5. Nothing worth changing: write only `CHANGES.md` with `- No changes.`
6. Set `last_dream` to today.

## 3. Commit and push

1. Write `tools/routine-state.json` with `last_run` = this run's start time (UTC), unless a connector failed.
2. One commit: `routine: digest and ledger YYYY-MM-DD` (add `, 1:1 sync` and `, dream` when those ran), with a body listing files created or changed, ledger lines added and dream items.
3. Push per the mode in step 0.

## Rules

- Never copy passwords, tokens, phone numbers, addresses or health data. Write "(omitted)".
- Report facts with their source. Do not infer feelings or motives. Do not invent attendees, dates or links. Use they/them for people.
- `ledger/` is append-only. `memory/` is written by the plugin's hook: read it, never edit it. `dreams/`: write only the new dated folder.
- The mirror replaced secrets with `[redacted]`. Copy lines that contain it unchanged; never add `[redacted]` to new text.
- Never edit `sessions/raw/`, `SPEC.md`, `tools/` (except `routine-state.json`) or `people/roster.yml`.
- Read-only on every connector: never send, edit, move, share, label or delete anything outside this repo.
- If a connector fails, skip that source, keep `last_run` unchanged and name the failed source in the commit body.
