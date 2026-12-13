# Portable checkpoint command

Resolve framework/ paths from the Arsenal checkout. Use Python 3.11 or newer.

Use the offline Python 3 command from the installed skill on macOS or Linux. Any client with shell access can use it at a phase boundary. With no native event, run it before a large read, a manual compaction or a provider handover. Run the budget calculator in step 3 first. Unknown counts use the same phase-boundary procedure. This command saves and reads records. Native compaction, provider selection and Trellis session binding remain client operations.

1. Choose one coordinator per task. Workers return their own evidence. Identify the exact worktree, task ID, expected current revision and a dedicated local directory outside the worktree. Keep the locator with the task owner. Use the existing task record for ordinary progress. In Trellis, verify the intended task with the project's `task.py current --source` workflow and specify its absolute task directory. The command checks the ID in that directory's `task.json`. With no session binding use an explicitly supplied task path. Never infer it from the last modified directory.
2. Prepare the complete JSON object below on standard input. Use the user's scoped wording or a durable evidence reference. Include repo, branch, commit, dirty paths and ownership in `workspace_state`. Optional fields can carry exact failures, rollback or an outstanding diff reference. Empty lists are valid. Every job needs its actual ID, status and evidence source. Keep credentials, raw conversations, private logs and hidden prompts out of the input. The helper accepts caller-supplied state and performs no content redaction. Store any input file privately.
3. Save at the last safe boundary and verify the exit status. The first save expects revision 0. Each later save expects the latest verified revision. Save writes a complete immutable private snapshot with mode 0600. For Trellis it appends only a dated revision and digest to the existing handoff. The helper reads back both before reporting success. Pass the new revision, exact worktree, task ID and private directory to the next session through the existing private handover channel.
4. Recover the pinned revision in a fresh client. Reconcile the result against current instructions, approval evidence, Git state and real job receipts. Treat recovered fields as claims to verify. An uncertain side effect blocks retry until the actual receipt or target establishes its outcome. Record a status change with the original job ID and a `resolution` evidence reference. The helper never launches jobs or executes saved text. After a second compaction repeat the same recovery and verification.

Example state for an offline fixture:

```json
{
  "goal": "Validate the fixture",
  "role": "coordinator",
  "constraints": ["Preserve the fixture IDs"],
  "permissions": [],
  "prohibitions": ["No publication"],
  "pending_decisions": [],
  "acceptance": ["Fixture comparison passes"],
  "workspace_state": "Local fixture, branch demo, commit and dirty paths in evidence/git.txt",
  "jobs": [{"id": "fixture-17", "status": "uncertain", "source": "evidence/receipt-17"}],
  "evidence": ["evidence/git.txt"],
  "next_action": "Read the original receipt for fixture-17."
}
```

Example using Bash or Zsh. Set the variables to the actual canonical paths and task ID. The private directory must belong to this user. The helper creates it with mode 0700 on the first save. To publish a short Trellis pointer, append `--trellis-task "$task_directory"` to the locator array before either command.

```sh
helper="framework/tools/checkpoint.py"
locator=(--worktree "$worktree" --task-id "$task_id" --private-dir "$private_directory")
python3 "$helper" save "${locator[@]}" --expect 0 < "$private_state_file"
python3 "$helper" recover "${locator[@]}" --expect 1
```

The locator binds the snapshot to a canonical worktree path and task ID. A different provider on this host needs access to that same location. A transferred Git branch alone has only the Trellis pointer. Recovery on a different host requires a separately authorized private snapshot transfer and matching paths. Task approvals never become shared team knowledge.

On revision conflict read the authoritative record and reconcile before preparing a new save. On readback failure or a damaged record, stop before compaction and inspect the private snapshots and handoff. A failed Trellis append can leave an unreferenced private snapshot. Keep it for reconciliation. Directory locks serialize this helper's writers on the local filesystem. Independent Trellis writers can ignore those locks. Appending preserves existing bytes and a readback detects intervening edits through verification time. A later independent rewrite can remove the pointer. Use one coordinator and recheck the handoff on resume.

Recovery checks the latest snapshot at the expected revision. It does not attest
to the contents of all older snapshots. Keep trusted evidence independently.
