# Agent Policy

AMF includes a read-only picker for delegated tasks. The person or agent
opening a top-level session chooses its model. The picker never starts a
session, changes an account or authorizes a command.

## Use

Run on the execution host from the installed checkout with Python 3.11+.
Replace the parent ID with the verified immediate parent. Check provider
aliases and project constraints before launch.

```sh
python3 framework/policy/pick.py coordinate --init
python3 framework/policy/pick.py backend --parent gemini-4-neon
python3 framework/policy/pick.py review --parent gpt-6.3-astra --parent-authored
python3 framework/policy/pick.py review --author google --author openai
python3 framework/policy/pick.py tests --exclude gemini --remaining codex=30
```

1. Choose a task in [defaults.json](defaults.json). For each child, pass
   the exact parent ID. A parent outside the catalog is allowed. Verify its
   client yourself. An unknown parent cannot supply an inferred author.
2. For a judge, include every material author family with repeated
   `--author`. Use `--parent-authored` only when that parent wrote the work
   and the catalog identifies its actual family. Include previous writers
   after provider switches. Never count a different model name from the
   same family as independent. For a new independent review use a clean,
   read-only session and supply the evidence without the writer's verdict.
3. Apply a required model ID with `--pin`. Use `--exclude` for an unavailable
   model key or pool. Verify the returned client, real family, host, effort,
   account, live model availability and scope. Model aliases in the starter
   catalog assume normal provider mappings. Replace aliases for proxies.
   A CLI on PATH does not establish entitlement. Never change host or
   credentials for fallback. A child inherits at most its parent's authorized
   scope. Carry these constraints and the policy revision into nested work.
4. `manual` leaves the main selection alone. `check` offers a ranked list
   for verification. `hold` blocks the affected task with exit 1. Invalid
   input exits nonzero. Use the first eligible candidate. Use native dispatch
   only if the client supports the exact assignment and supervision. Otherwise
   use a permitted supervisor such as Orca. Check the dispatch receipt, result
   and coordinator wake. Never treat approval clicks as unattended operation.
   Reconcile a missing receipt before retrying. Checkpoint before switching.

## Private settings

The bundled defaults are available as soon as the framework is installed.
Only clients selected in config.toml and found on PATH are eligible. Keep
an optional JSON overlay in ~/.config/noosphere-arsenal/policy.json (0600).
Replace individual route rows by task name. Other supplied top-level fields
replace that entire field. Unknown fields and invalid references are errors.
A complete replacement catalog must also update routes and test fixtures
that refer to removed keys. This example works with the bundled catalog.

```json
{
  "version": "team-1",
  "host": "laptop",
  "family_preference_tasks": ["plan", "writing"],
  "routes": {
    "backend": ["worker", "medium", "sol", "neon"],
    "review": ["judge", "medium", "astra", "neon"]
  }
}
```

Each model row contains client, exact model ID, actual family, shared quota
pool and host. The host token `both` permits any configured host. Route rows
contain role, effort and ordered model keys. An empty shortlist disables
that task. Mark provider-managed effort with `provider_effort` and omit
the effort flag at launch. Use `--hard REASON` for a medium-to-high override.
The mandatory review roles cannot be converted to workers. Author families
can include retired providers. Only Doctor uses `doctor_probes` for test
sessions. Never use its adapter to choose a main model.

Quota probes read the local Orca account for the codex pool and the minimum
of the five-hour and weekly windows from agy for gemini. Other pools are
unmeasured. Use `--remaining POOL=PERCENT` to reduce a reading. The most
conservative window applies. Only codex and gemini have live collectors. A pool in `require_quota` needs a complete live reading. A manual ceiling cannot grant it capacity.
Treat partial or missing windows as uncertain. Verify capacity before batches.
Below the critical threshold, stop. Below reserve, admit only independent
judgment. Up to and including conserve, prefer less constrained candidates.
Within each quota tier an opted-in worker route prefers the parent's family
then the listed order. This preference cannot add a candidate or affect judges.

Use the offline doctor after editing. Keep private profiles, probe output
and deployment-specific account configuration outside the checkout.
