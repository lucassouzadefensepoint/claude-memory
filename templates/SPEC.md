# Journal repo spec

Copy this file to the root of your journal repo. The routine (`tools/routine-prompt.md`) and `/dream` follow it.

## Layout

```
sessions/
  raw/YYYY-MM-DD-<id8>.md    append-only log of one session (written by the plugin's Stop hook)
  digest/YYYY-MM-DD-<id8>.md decisions, corrections, rejected hypotheses, open items, current state (routine)
memory/
  <project>/*.md             scrubbed mirror of Claude Code's local memory (plugin's SessionEnd hook), read-only
ledger/
  YYYY-MM.md                 append-only lessons about how Claude should work, one line each, with source (routine)
dreams/
  YYYY-MM-DD/<project>/      weekly proposal to reorganize the memory: CHANGES.md, files/, base/ (routine)
people/                      optional, for managers: roster.yml and <slug>/{profile.md,actions.md,1on1/}
tools/
  routine-prompt.md          the cloud routine's instructions
  routine.yml                mode: dry-run | live
  routine-state.json         {"last_run": "<ISO UTC>", "last_dream": "YYYY-MM-DD"}
.state/                      local watermarks, never committed
```

## Memory mirror

On `SessionEnd`, the plugin copies `~/.claude/projects/<slug>/memory/*.md` of each project in `claude-memory.json` into
`memory/<project folder name>/`, scrubbed, then commits and pushes. Deleted memories are deleted in the mirror. Nothing
writes back to the local memory except `/dream`, after the user approves each item.

## Ledger

`ledger/YYYY-MM.md`, append-only. Lessons about how Claude should work, not product decisions. One line per entry:

```
- L-YYYYMMDD-NN · <type> · <rule or fact, one sentence> · source: sessions/digest/<file>.md[ · supersedes: L-...]
```

| Type | Comes from |
|---|---|
| correction | the digest's "User corrections" |
| preference | a stated way of working ("always", "never", formats, tone) |
| hypothesis | "Rejected hypotheses", only when the reason is reusable (tool or vendor behavior) |
| gotcha | environment, tool or vendor behavior learned in the session |

Each file opens with `# Ledger · YYYY-MM`. Never edit or delete a line; a change is a new line with `supersedes: <id>`.
The date in the id is the session date.

## Dreaming

Weekly, the routine reads the memory mirror, the ledger and the recent digests and proposes a reorganized memory. It
never touches the memory itself. The user reviews it with `/dream`, which applies only the approved items. Turn off
Claude Code's built-in auto-dream (`autoDreamEnabled: false`) so this is the only process that rewrites memory.

`dreams/YYYY-MM-DD/<project>/CHANGES.md`:

```
# Dream · YYYY-MM-DD · <project>

## D-01 · <create|change|merge|remove|index> · [ ]
- Files: <name>.md[, ...]
- Reason: <one sentence>
- Sources: L-... | sessions/digest/<file>.md
```

Status: `[ ]` pending, `[x]` applied, `[-]` refused (never proposed again), `[!]` skipped by `/dream` (conflict or
`[redacted]` line), with the reason on a `- Note:` line. `files/` holds the proposed content, `base/` the mirror's copy
at proposal time. `/dream` applies the base-to-proposal diff to the local file, so values the mirror redacted are never
overwritten; it skips the item when the local file no longer matches the base outside redacted lines.
