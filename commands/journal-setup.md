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
7. Check for old journal hooks in `~/.claude/settings.json` that call another `session_journal.py`. If there are any, show them and offer to remove them, or both would capture the same sessions.
8. Tell the user it works from the next reply on: after one more message, `sessions/raw/` in the journal repo holds a log for this session, and a push happens at most every 10 minutes.

Remind the user that the scrubber masks common secret shapes (passwords in assignments, bearer tokens, API keys, long tokens) but cannot catch everything, so avoid pasting secrets into sessions.
