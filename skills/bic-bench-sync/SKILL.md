---
name: bic-bench-sync
description: Bring the local BIC bench (iChor Dev Container) to the latest code in one safe procedure - fast-forward clean service repos, run ichor setup and migrate inside the container, restart only the stale services, then verify health and print a version table. Use when the user says "sync the bench", "update local code", "更新本地代码", "bench is stale", "bring local up to date", or after a merge when the Portal/Lab/Device/Agent may run old code.
---

# Sync the local BIC bench

One command, run on the Mac host. It never runs pnpm or uv on the host (everything installs inside `ichor-container`), never stashes or resets, never kills a process by name, never prints the token or env values.

```sh
python3 ~/.claude/skills/bic-bench-sync/sync.py          # full run
python3 ~/.claude/skills/bic-bench-sync/sync.py --check  # report only, change nothing
```

Run `--check` first when unsure. Exit code 0 = OK (warnings allowed), 1 = something failed. Env: `BIC_ROOT` overrides the workspace path (default `/Users/drakezhou/Development/BIC`).

## What it does, in order

1. **Repos.** The service repos and their expected branches come from `ops/field/ichor/local.py` (`REPOS`, `SERVICES`), not from names typed here. For each: branch, dirty (tracked files), ahead/behind `origin/<branch>`. `git fetch` then `git merge --ff-only` (inside the container) ONLY when the repo is clean, on its expected branch, and not diverged. Everything else is listed as SKIP with the reason. A detached HEAD (for example the Agent pinned to a PR head) is warned about and left alone. If Lab or Device is skipped while the other moves, it reports a split pair (they break together).
2. **`bin/ichor setup --token-stdin`.** Token from `gh auth token` on stdin, redacted from output. Failure shows the last lines and stops.
3. **`bin/ichor migrate`.** Reported per service. A refusal (detached HEAD) is reported, not forced; another failure stops before any restart.
4. **Restart only stale services.** For each tmux window of the `ichor` session, start time = now - `ps etimes` of the pane pid. Stale when HEAD now differs from `HEAD@{start}`, or the HEAD commit is newer than the process, or `pyproject.toml`, `uv.lock`, `package.json`, `pnpm-lock.yaml` or the stage file (`.env.local` / `.env.localdev`) changed after start. Restart with `bin/ichor restart <svc>`. A service that is not running or has a dead window is reported, not started.
5. **Verify.** `bin/ichor status` (all `running, healthy`), `bin/ichor doctor` (exit code plus the FAIL/WARN lines), and a version table: service, repo, `branch@sha`, package version, and the C12 `@c12-ai/ui-design` version installed in `node_modules` against the version declared in `package.json` (MISMATCH counts as a failure).

## Rules

- Never kill by name (`pkill`, `kill $(pgrep -f ...)`). Stop and start through `bin/ichor restart|stop|start <svc>`; only kill PIDs you started yourself.
- Never run `pnpm` or `uv` on the host. A host install leaks Mac binaries into the container's `node_modules` / `.venv`. A Portal dependency change needs `ichor setup` (the token also reaches pnpm for private `@c12-ai` packages); a bare `pnpm install` gets 401.
- Never stash, reset, rebase or checkout to make a repo updatable. A dirty or diverged repo is Drake's to resolve; report it.
- Config lives in each repo's `.env.<stage>` (`.env.local`, `.env.localdev`; git-ignored). When a service rejects dead keys after an upgrade (device-service 2.0 rejected old `.env.local` keys): compare the file with `.env.example` by key NAMES only (`bin/ichor doctor` lists dead and missing keys), never print values, copy the file to a backup next to it first (for example `.env.local.bak-<date>`; the pattern is git-ignored, check with `git check-ignore`), then remove only the dead keys and report which. Add missing required keys from the example, asking Drake for any value you cannot derive.
- `ichor setup` stops on a missing `devices.example.yaml`: the Device repo is on a branch without it; update that repo to the expected branch first.
- Do not touch a deliberately detached repo; do not run `reset`. Updating code does not imply resetting data.
