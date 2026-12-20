# Context framework v0.3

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

Keep your profile outside Git. See [config.toml.example](config.toml.example). Init creates a new
private file (0600 in a 0700 directory) and refuses to overwrite it. Select the
clients you use. Empty paths use the provided defaults. Use trusted Markdown only.
Keep secrets out of all fields. Instructions and the local paths they reference
can enter model context. Never publish local diagnostics without reviewing them.

| Layer | Source | When used |
| --- | --- | --- |
| L1 judgment | Local `standards` or [starter](core/STANDARDS.template.md) | Startup |
| L2 execution | [Shared rules](core/AGENTS.md) plus optional `extra_rules` | Startup |
| L3 discovery | Private `procedures` index, project and skill entry points | Task selection |
| L4 detail | [Agent Policy](policy/README.md), optional private routing, role brief, relevant skill, spec or handoff | When needed |

The installer renders L1 and the shared instructions into one private file,
`~/.config/noosphere-arsenal/AGENTS.md`. References to procedures and routing
stay short. The bundled policy selects child roles, models and effort. Use the
optional routing reference for additional local instructions.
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

## Agent Policy

The [core policy](policy/README.md) runs from this checkout. No separate
skill or private picker is required. Leave the main session model to the user.
Use the child picker only for delegated work. These examples never launch a
worker. Quota checks can contact the local account tools.

```sh
python3 framework/policy/pick.py coordinate
python3 framework/policy/pick.py backend
python3 framework/policy/pick.py review --author openai
```

Check [the starter catalog](policy/defaults.json) against your available
models and accounts. Add personal overrides in a private policy.json beside
config.toml. Prior managed installs should run update to include the policy
instructions. Existing-entry profiles remain read-only. Point their own
instructions at the picker and keep private rules in their original location.
An explicit external picker in doctor.toml remains authoritative for diagnostics.
Remove that key to use the built-in adapter.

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

## Optional runtime doctor

Plain `python3 framework/manage.py doctor` still checks the profile offline.
If earlier reports exist, it also compares the client executables, paths,
instructions, policy and doctor code with the recorded fingerprint. Historical
checks never count as a fresh pass. A matching fingerprint cannot prove current
quota or remote service health.

For opt-in checks, create a private `~/.config/noosphere-arsenal/doctor.toml`
(mode 0600). Use only trusted local inputs. Never commit it. Example:

```toml
clients = ["codex", "gemini"]
# Only for --full, use a private disposable workspace registered in Orca.
# workspace = "/absolute/path/to/disposable-orca-project"
```

1. Select clients already enabled in your main profile. Live tests support
   Codex and Antigravity CLI. Use the built-in picker unless you need a
   custom executable Python file. An optional absolute `picker` path runs
   as the current user and must support the Doctor coordinate and review
   protocol. With an external picker, provide `greeting`, `skill` and
   `purpose` strings. These three settings also let an existing user-managed
   profile keep its own skill discovery check with the bundled picker.
2. Run `python3 framework/manage.py doctor --live` for a fresh session per
   eligible client. The standard check expects the project marker, global
   AMF policy marker and child picker filename. It checks discovery only.
   Quota status is separate from eligibility. Unknown or partial quota cannot
   establish remaining capacity.
3. For `python3 framework/manage.py doctor --full`, use an isolated registered
   local Orca workspace that you own. Use mode 0700, an empty .amf-doctor marker and at most a trusted AGENTS.md.
   Do not point this at a working project. Both agents must have permission
   to read that fixture. The command also attempts two local supervised
   dispatches with automatic coordinator wake, up to four handoff calls,
   and two interactive tmux compaction checks. Each may use multiple turns.
   The tests leave Orca and client conversation history. No test approves
   a prompt. Reconcile any unknown launch in Orca before repeating the run.
4. Check the private live.json or full.json beside doctor.toml. A pass requires
   all requested checks to pass. Approval means the client asked for access.
   Fail indicates incorrect output or a client error. Unverified means the
   run could not establish the outcome. All three return nonzero. Review
   permission history separately if a person could have intervened.

The handoff test saves and verifies a synthetic checkpoint and rejects a
mismatched revision. It passes the recovered state to a fresh client on the
same machine. Manual compaction verifies recall, not available context space.
Orca checks a synthetic arithmetic task only. It does not grant authority to
publish, modify services or exceed a parent task's scope. Native compaction
accepts Astra 6.3, Neon 4 and Orchestrator (Neon) as probe targets. Unknown terminal layouts return unverified.
For Orchestrator (Neon), the picker returns `default` effort. The client uses
the exact model ID without an effort override. The full check selects its
reviewer from the review route separately from the coordinator.
