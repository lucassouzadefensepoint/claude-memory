# claude-memory (session-journal plugin)

A Claude Code plugin that journals your sessions into a private git repo you own. Your prompts and Claude's replies are written to Markdown after every reply, so decisions survive compaction, closed sessions and switching machines.

## Install

Requirements: Claude Code, git, Python 3.9+, and a private git repo for the journal. On Windows, git must be Git for Windows: the hooks run in its Git Bash, so they behave the same on every OS.

```
/plugin marketplace add lucassouzadefensepoint/claude-memory
/plugin install session-journal@session-journal
/journal-setup
```

`/journal-setup` asks for the journal repo and the project folders to capture, then writes `~/.claude/claude-memory.json`:

```json
{"repo": "/home/me/my-journal", "projects": ["/home/me/work/project-a"]}
```

Each project folder also covers the git worktrees inside it. An empty `projects` list captures every project.

## What it does

| Hook | When | Does |
|---|---|---|
| `Stop` | After every Claude reply | Appends the new text to `sessions/raw/YYYY-MM-DD-<id>.md`. Commits and pushes at most every 10 minutes, in the background |
| `SessionStart` | Session start, resume, compact | `git pull`; recovers sessions from the last 3 days whose log fell behind (crash, killed terminal); after compact or resume, tells Claude where this session's log is |
| `SessionEnd` | Session end | Mirrors each captured project's Claude Code memory (`~/.claude/projects/<slug>/memory/`) into `memory/<project>/`, scrubbed. Never writes back |

Kept: your prompts, Claude's text replies, your answers to Claude's questions.
Dropped: tool calls and results, thinking, system messages, subagent traffic, headless runs (`claude -p`, SDK).

Per-session watermarks live in `<repo>/.state/` (git-ignored), so every run is idempotent.

## Skills

They answer in the language you write in.

| Skill | Use it for |
|---|---|
| `/ask-wiki <question>` | "When did we decide X?" Searches digests, 1:1 notes, Slack DMs, project notes and, when needed, raw logs, and cites the source of every fact. Read-only |
| `/coachee-summary <name>` | Prep a 1:1: current state, open actions, recurring themes and an agenda, from `people/<slug>/`. Read-only |
| `/dream [date]` | Review the routine's weekly memory proposal item by item and apply only what you approve to your local memory |

## Daily routine and dreaming

The hooks write `sessions/raw/` and `memory/`. Everything else comes from a cloud routine you schedule with `/schedule` (it runs with your PC off). `/journal-setup` offers to copy the templates into your journal repo:

- `templates/routine-prompt.md` → `tools/routine-prompt.md`: daily session digests, a ledger of lessons (corrections, preferences, gotchas), a weekly dream that proposes memory changes, and optional 1:1 sync for managers from `people/roster.yml`.
- `templates/SPEC.md` → `SPEC.md`: the repo layout and the ledger and dream formats.

Start in `mode: dry-run` (pushes a branch) and switch to `live` once a run looks right. Set `autoDreamEnabled: false` so `/dream` is the only process that rewrites memory.

## Privacy

- **Keep the journal repo private.** It holds everything you type in a captured session.
- A scrubber masks common secret shapes before writing: `password=`/`token=`/`api_key=` assignments, `PGPASSWORD`, bearer tokens, `sk-`/`ghp_`/`xox*`/`AKIA` keys, password-shaped words and long opaque tokens. It cannot catch everything. Don't paste secrets into sessions.
- Nothing is sent anywhere except your own git remote.

## Troubleshooting

- No logs appear: check that `~/.claude/claude-memory.json` exists and that the session's folder is under one of `projects`.
- Errors are written to `<repo>/.state/claude-memory-errors.log` (or `~/.claude/claude-memory-errors.log` if the config cannot be read). Hooks never block a session.
- Run the tests: `python3 -m unittest discover tests`.
