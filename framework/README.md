# Context framework v0.2

Choose the smallest setup that fits your work. For a single skill, use the
[existing installer](../README.md#install). The framework is optional. Installing
it does not install skills, change project files or enable any background process.

## First use

Use a stable, trusted checkout on macOS or Linux with Python 3.11+ and symlink support.
From the repository root, run the first command, edit the private file, then run
the remaining commands. Substitute your Python executable if necessary.

```sh
python3 framework/manage.py init
# Edit ~/.config/noosphere-arsenal/config.toml before continuing.
python3 framework/manage.py install
python3 framework/manage.py doctor
```

Only [config.toml.example](config.toml.example) belongs in Git. Init creates a new
private file (0600 in a 0700 directory) and refuses to overwrite it. Select the
clients you use. Empty paths use the provided defaults. Use trusted Markdown only.
Keep secrets out of all fields. Instructions and the local paths they reference
can enter model context. Never publish local diagnostics without reviewing them.

| Layer | Source | When used |
| --- | --- | --- |
| L1 judgment | Local `standards` or [starter](core/STANDARDS.template.md) | Startup |
| L2 execution | [Shared rules](core/AGENTS.md) plus optional `extra_rules` | Startup |
| L3 discovery | Private `procedures` index, project and skill entry points | Task selection |
| L4 detail | Private `routing`, role brief, relevant skill, spec or handoff | When needed |

The installer renders L1 and the shared instructions into one private file,
`~/.config/noosphere-arsenal/AGENTS.md`. References to procedures and routing
stay short. Point routing at the policy that selects roles, models and effort.
A software factory can supply its own role and project rules at dispatch. Leave
team-owned procedures with their owner. Do not copy them into this checkout.

Selected client paths link to that same file. Defaults assume standard home directories.

| Client | Entry |
| --- | --- |
| claude-code | `~/.claude/CLAUDE.md` |
| codex | `~/.codex/AGENTS.md` |
| gemini | `~/.gemini/GEMINI.md` |

**Already have instructions?** Install refuses existing files and unrelated links.
For an existing shared file, set `existing_entry` and run only `doctor` and
`budget`. Doctor checks that the selected entries resolve to that file and that
configured sources exist. It also recognizes a split Gemini setup where GEMINI.md
points to standards and AGENTS.md points to the shared rules. In this read-only
mode the owner maintains the content. Changing a path does not rewrite live rules.

## Updates and removal

1. Review upstream changes and compare your config with the example. Keep the
   checkout available. Run one management command at a time.
2. For managed installs, run `python3 framework/manage.py update` after changing
   sources, moving the checkout or selecting more clients. Then run `doctor`.
   The embedded checksum detects accidental edits. Move intentional edits to your
   private sources before restoring a generated file. Keep a private backup.
3. To detach a client, verify its link points directly to the generated file,
   remove only that link, then remove the client from the list. To uninstall,
   detach all managed links. Keep your private files. For rollback, restore the
   prior checkout and matching config, then run update. After interruption check
   for dangling managed links and retry the same operation.
4. Start a new session in each client and check a matching and unrelated task.
   Doctor checks files only. Native discovery, injection and compression vary.

## Operate on demand

```sh
python3 framework/manage.py budget --limit 100000 --used 61000 --growth 10000
python3 framework/tools/audit.py --project /absolute/path/to/project
python3 -m unittest discover -s framework/tests -v
```

The example recommends a checkpoint before the next stage. Percentages are adjustable
heuristics. Initial target and review values guide the agent. The budget command
uses projected checkpoint and current hold thresholds. It cannot trigger compaction.
Inventory shows possible sources, not measured token use. Treat output as private.

Use [continuity](core/continuity.md) for long tasks, [checkpoints](core/checkpoint.md)
for private recovery, and [maintenance](core/maintenance.md) for stale rules.
Trellis and TeamAI are optional. No provider account or team service is required.

For projects with a task graph and an ontology, the optional [context package and
comparison protocol](context-comparison.md) describes how to select traceable
context and evaluate it. It does not change the installer or load context by default.

## Check a handoff binding

Before resuming a task, compare the binding saved at handoff with a freshly
collected binding from the authoritative task and approval sources:

```sh
python3 framework/tools/handoff_check.py saved.json current.json
```

Both private JSON files use this shape. Replace every value with the actual task
and source identifiers. An empty `authority` list means no authority sources were
recorded and returns exit 3 on a match; it is not evidence that no permissions
are required. Use an exact graph digest for `graph_revision` and versioned grant
references for `authority`.

```json
{
  "task_id": "node-1",
  "graph_revision": "graph-7",
  "worktree": "/absolute/path/to/worktree",
  "authority": [{"source": "approval-1", "revision": "sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"}]
}
```

A changed task, graph revision, worktree or authority source/revision returns exit
1. Invalid input or the same file used twice returns exit 2. Source order does not matter; each authority source must be unique. All nonzero
exit codes block resumption until reconciled. Collect revocations
and current restrictions as part of the fresh authority record. A match only
compares caller-supplied claims: it does not fetch sources, verify identities,
establish access, validate an approval's scope or grant permission. Check those
against the live sources before acting. Mutable labels and stale copies can match even
when the underlying sources changed; use immutable revisions and refresh independently.
The worktree field compares path strings only; check the actual branch, commit and
dirty state separately. Keep the files private and exclude secrets.
