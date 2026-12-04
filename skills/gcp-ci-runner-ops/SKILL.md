---
name: gcp-ci-runner-ops
description: Inspect and clean up the GCP self-hosted GitHub Actions runners (bic-gcp-*) on bic-cloud-dev-host — job containers, leaked github_network_* job networks, Docker address-pool exhaustion, and CI jobs that cannot reach containers they start (testcontainers / Ryuk timeouts). Use when the user says "GCP runner", "CI 网络泄漏", "job network leak", "address pool exhausted", "清 runner 网络", "check the GCP CI host", or "testcontainers fails on CI".
---

# GCP CI runner ops

Verified 2026-10-23 (runner move to rootless Docker, 2026-10-22, done by Valen).

## Facts

- Host: SSH alias `bic-cloud-dev-host` (hostname `bic-agent-dev`). `argo-gcp` and `ichor-gcp` resolve to the same machine.
- Since 2026-10-22 20:37 the runners (`bic-gcp-1..6`, `bic-agent-1..3`) are containers with `--network host` on user **`ghrunner`'s rootless Docker** (uid 950, rootlesskit with `gvisor-tap-vsock`), not on the system Docker. Their job and service containers live there too.
- Inspect that daemon with:
  `sudo -n -u ghrunner env XDG_RUNTIME_DIR=/run/user/950 DOCKER_HOST=unix:///run/user/950/docker.sock docker …`
  Wrong way: `sudo docker …` (the system daemon; it shows only the `bic-gcp-pick-*` runners and other stacks) or plain `docker …` (your own rootless daemon). Neither shows the `bic-gcp-*` jobs; "no github_network_* found" there proves nothing.
- **Published ports are not reachable from a job.** In rootless Docker a container's published port exists only on the real host, not inside the rootless network namespace the runner lives in. A job that starts a container and connects to `172.17.0.1:<published port>` gets "connection refused". This breaks testcontainers: the first symptom is Ryuk `TimeoutError: container did not become running`; with Ryuk disabled it becomes `connection refused` to the Postgres container.
- Fix pattern: use the job's `services:` containers and reach them by container IP on the job network (as `PG_HOST` / `REDIS_HOST` do). Example: BIC-argo-backend #23, `pg_engine` reads `TEST_DATABASE_URL` and `test.yml` points it at the job's Postgres service. Wrong way: `TESTCONTAINERS_RYUK_DISABLED=true` (removes only the first symptom).
- Code that is green on an older run can fail now with the same SHA and lockfile: compare the run date with 2026-10-22 before blaming the change.
- Leaked job networks: a workflow that runs `docker network connect` to put the runner on the job network without a matching disconnect leaves the network behind. Fix: an `if: always()` "Leave the job network" step (BIC-agent-service `test.yml`, BIC-argo-backend #22). The old rule "leaked = a `github_network_*` with exactly 1 container (the runner)" predates the host-network runners; re-check what that one container is before deleting.
- Runner `$HOME` (`/root`) survives between jobs. A workflow that appends to `~/.npmrc` (or any `~` config) poisons later jobs of other repos: expired `//npm.pkg.github.com/:_authToken=` lines made bun get 401 on GitHub Packages (BIC-argo-portal #26, 2026-10-19). Write job credentials to `$RUNNER_TEMP` and point `NPM_CONFIG_USERCONFIG` there. A green run can be a bun-cache hit, not proof that auth works — check `Runner name` in the log.

## Steps

1. Read-only survey of the runners' daemon:
   ```bash
   ssh bic-cloud-dev-host 'D="sudo -n -u ghrunner env XDG_RUNTIME_DIR=/run/user/950 DOCKER_HOST=unix:///run/user/950/docker.sock docker"
   echo "networks: $($D network ls -q | wc -l) running: $($D ps -q | wc -l)"
   for n in $($D network ls -q --filter name=github_network_); do
     $D network inspect -f "{{.Name}} created={{.Created}} containers={{len .Containers}} {{range \$i,\$c := .Containers}}{{\$c.Name}} {{end}}" "$n"; done'
   ```
2. For a CI job that cannot reach a container it started (testcontainers, `docker run -p`): check the run date against 2026-10-22, then the log for `172.17.0.1` / Ryuk timeouts. Fix the workflow with the service-container pattern above; do not change the runner host.
3. For leaks: report the numbers and the candidate networks to the user before deleting anything. Remove one first, then the rest, with `$D network disconnect` + `$D network rm`. Never restart Docker: it stops every running job.
4. If leaks keep coming, find the workflow that runs `docker network connect` without a matching disconnect and fix it.
5. Verify: rerun step 1 (no leftover networks after finished jobs), and for a CI fix, the job log shows the tests passing on a `bic-gcp-*` runner.
