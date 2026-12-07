---
name: ask-wiki
description: Answers a question from your private journal repo (session logs and digests, 1:1 notes, Slack DMs, weekly project notes) and cites the source of every fact. Use when the user asks "what does my wiki say about X", "when did we decide Y", "what did we already discuss about Z", or "search my journal".
argument-hint: "<topic or question>"
---

Answer a question using only the journal repo.

## Find the repo

1. Read `repo` from `~/.claude/claude-memory.json`.
2. Run `git -C <repo> pull -q --ff-only` before searching. If it fails, continue with the local copy and say so in one line.
3. No argument: ask which topic.

## Where to search, in this order

Skip any folder that does not exist. Only `sessions/raw/` is written by this plugin; the others come from your own digest routine or manual notes.

| Layer | Path | Good for |
|---|---|---|
| 1:1s | `people/<slug>/1on1/`, `actions.md`, `profile.md` | what was agreed with each person |
| Slack | `people/<slug>/slack/` | what was said in DMs |
| Digests | `sessions/digest/` | decisions, corrections and discarded hypotheses per session |
| Projects | `projects/<project>/` | what changed in a project, week by week |
| Raw logs | `sessions/raw/` | the literal detail, only when the digests are not enough |

## How to search

1. Build 3 to 6 search terms: the topic, synonyms, proper names, ticket keys, in every language the journal uses.
2. `grep -rniE '<terms>' <repo>/people <repo>/sessions/digest <repo>/projects` first. Go down to `sessions/raw` only when results are weak or the user wants the exact wording.
3. Raw logs can be large: grep with `-n` and read only the lines around a hit with `offset`/`limit`. Never read a whole raw log.
4. Many hits: prefer the most recent ones and the ones under decision or correction headings.

## Answer

Reply in the language the user wrote in.

1. First line: the direct answer.
2. Then the facts in chronological order, each with a clickable source such as `people/<slug>/1on1/2026-11-09.md:12` or `sessions/digest/2026-11-16-5dd552cd.md`.
3. If sources contradict each other, show both with their dates and say which is newer.
4. If the journal does not cover the topic, say so. Do not fill the gap with general knowledge or the codebase without saying that you did.

## Rules

- Read only. Do not edit or commit.
- Never repeat passwords, tokens or phone numbers, even if a raw log contains one.
