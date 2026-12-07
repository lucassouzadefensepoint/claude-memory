---
name: coachee-summary
description: Summarizes one person from your 1:1 roster using the private journal repo - current state, open action items, recurring themes and an agenda for the next 1:1. Use when the user asks "summary of <name>", "how is <name> doing", "prep my 1:1 with <name>", or passes a name from the roster.
argument-hint: "<name or slug> | all"
---

Summarize one person from the 1:1 roster in the journal repo.

## Find the repo

1. Read `repo` from `~/.claude/claude-memory.json`.
2. Run `git -C <repo> pull -q --ff-only` before reading. If it fails, continue with the local copy and say so in one line.
3. If `<repo>/people/` does not exist, say that the journal has no 1:1 notes yet and stop.

## Who

- Read `<repo>/people/roster.yml` (entries with `slug`, `name`, `role`). Match the argument against `slug` or `name`, ignoring accents and case; partial matches count.
- No argument or more than one match: ask which person and list the roster.
- `all`: one short block per person, in roster order.

## What to read (in `<repo>/people/<slug>/`)

1. `profile.md`: all of it.
2. `actions.md`: all of it. The `[ ]` items matter.
3. `1on1/`: the 3 most recent files by name (date). If the user asks for a period ("since October"), read every file in it.
4. `slack/`: the current and the previous month, if present.

Do not read `sessions/` here unless the user asks.

## Answer

Reply in the language the user wrote in, in this shape:

```
**<Name>** · last 1:1 YYYY-MM-DD · <N> open actions

Now: 2-3 lines on where they are (project, focus, blockers), with the source date.

Open actions
- Theirs: ... (source)
- Mine: ... (source)

Recurring themes: 2-4 items that show up in more than one 1:1 or in the profile.

Agenda for the next 1:1: 3-5 items, overdue or stalled actions first.
```

- Cite the source of every fact: `(1:1 2026-11-09)`, `(Slack 2026-11-13)`.
- An open action with no update for more than 3 weeks: mark it "stalled since YYYY-MM-DD".
- Facts from the journal only. Do not infer feelings or motives. If the journal does not have something, say so.

## Rules

- Read only. Do not edit or commit.
- People notes are private. Never copy them into a shared wiki, a PR, a ticket or a chat message unless the user asks for that specific text.
