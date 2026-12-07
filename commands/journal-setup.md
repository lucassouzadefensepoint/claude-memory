---
description: Configure claude-memory - pick the private journal repo and the projects to capture
---

Set up the claude-memory session journal for this user. Work through these steps in order and confirm each with the user before any write.

1. Check prerequisites: `git --version` and `python3 --version` (or `python --version` on Windows). Python must be 3.9 or newer. On Windows, also check that Git Bash exists (`bash --version` from Git for Windows); the hooks run in it. Stop and explain if anything is missing.
2. Ask where the journal repo lives. Offer two options:
   - An existing local clone of a git repo the user owns.
   - A new private GitHub repo: create it with `gh repo create <name> --private --clone`, after the user confirms the name. Never create a public repo; session logs contain everything typed in a session.
3. Confirm the repo is private (`gh repo view --json visibility` for GitHub). If it is public, stop and tell the user to make it private first.
4. Ask which project folders to capture. Each folder also covers the worktrees inside it. An empty list captures every project; recommend listing folders instead.
5. Write `~/.claude/claude-memory.json`:
   ```json
   {"repo": "<absolute repo path>", "projects": ["<absolute project path>"]}
   ```
   Use forward slashes on Windows.
6. In the journal repo, add `.state/` to `.gitignore` (create it if missing) and commit that change.
7. Check for old journal hooks in `~/.claude/settings.json` that call another `session_journal.py` or `memory-mirror.py`. If there are any, show them and offer to remove them, or both would capture the same sessions or mirror the memory twice.
8. Ask whether the user wants the daily digest, ledger and weekly dreaming. If yes:
   - Copy `${CLAUDE_PLUGIN_ROOT}/templates/SPEC.md` to `<repo>/SPEC.md` and `${CLAUDE_PLUGIN_ROOT}/templates/routine-prompt.md` to `<repo>/tools/routine-prompt.md`, write `<repo>/tools/routine.yml` with `mode: dry-run` and `<repo>/tools/routine-state.json` with `{}`. Commit and push.
   - Offer to set `autoDreamEnabled: false` in `~/.claude/settings.json`, so `/dream` is the only process that rewrites memory.
   - Tell the user to create the cloud routine with `/schedule`: daily, on the journal repo, prompt "Follow tools/routine-prompt.md". After the first dry-run branch looks right, switch `routine.yml` to `mode: live`.
9. Tell the user it works from the next reply on: after one more message, `sessions/raw/` in the journal repo holds a log for this session, and a push happens at most every 10 minutes.

Remind the user that the scrubber masks common secret shapes (passwords in assignments, bearer tokens, API keys, long tokens) but cannot catch everything, so avoid pasting secrets into sessions.
