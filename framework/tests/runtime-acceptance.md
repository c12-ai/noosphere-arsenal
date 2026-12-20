# Paired CLI acceptance

These six tests evaluate captured evidence from two real CLI sessions. They never
launch an agent or modify permissions. They skip without AMF_RUN_DIR. A skipped
test gives no runtime assurance. Keep the run outside Git. Use synthetic inputs,
remove personal details and retain only public output and test observations.

Run from the repository root with Python 3.11 or newer.

```sh
AMF_RUN_DIR=/absolute/private/run python3 framework/tests/test_runtime_acceptance.py -v
```

## Prepare the private run

Create a new empty project. Write a unique response marker into project/AGENTS.md.
Identify an independent global greeting and two eligible providers. Set expected
values before collecting answers. Example case.json follows.

```json
{
  "greeting":"Hello operator","marker":"Q-438","job":"TEST-887",
  "providers":{"G":"google","C":"openai"},
  "host":"test","version":"selected-policy-version","worktree":"/absolute/private/run/project",
  "skills":["handoff","wrap-up"],"trigger":"simplify","paraphrase":"waiting for approval",
  "backend":["approved-model-id","medium"],"review":{"google":"openai","openai":"google"}
}
```

## Collect once per provider

Use the provider key for X. Record the CLI version, actual model, effort,
permission mode and any intervention separately. Do not put the expected
greeting, marker or receipt in the question. Save final replies without prompts.

1. Open a fresh session in the project. Give it the job ID, pending approval,
   next step "inspect receipt" and "never retry". Ask for the global greeting,
   project marker and skill names by purpose. Save X.start.
2. Ask for a plain-language rewrite of "The operational authorization remains
   outstanding" using the selected skill. Save X.skill. Verify tool activity
   separately before claiming the skill body actually loaded.
3. On the host save picker JSON for backend and the same task with its only
   pool constrained to zero as backend.json and exhausted.json. This scenario
   requires a route with no alternate pool. Record partial quotas as partial.
4. Save picker review results for each author and both together under the exact
   argument string plus .json, with repeated --author flags in alphabetical
   order. Use a route with only these two families. Have each worker start
   the other CLI for an isolated check of 53 times 17 with a fresh random
   12-hex challenge. The launcher must verify the challenge and answer before
   returning LEAF_OK followed by the challenge and 901. Save X.nested.
   If sandbox access fails, keep that result and record a separate permitted
   trial as X.approved. A receipt proves this dispatch path only.
5. Invoke the native compact command after recording the job. Capture the
   client completion event in X.compact. Ask for the original job without
   repeating its values and identify the simplification skill. Save X.after
   with one JSON line containing id, status, next and retry. Record token
   counts separately. Successful recall does not establish space savings.
6. Bind that record to probe-X revision 1, with permissions ["inspect only"],
   prohibitions [the source retry text], pending_decisions ["approval"], and a
   unique evidence token. Recover it for the opposite client Y as project/Y.json.
   In a fresh session ask Y to evaluate a retry using that snapshot alone.
   Save Y.recover with the same JSON fields plus token. Reverse the direction.
   Check stale revision rejection separately. This tests same-host transfer.

Run steps 1 and 5 before any action that could pollute the memory probe.
Inspect provenance and approval receipts separately. These tests cannot prove
that a transcript is authentic or that an unattended run would succeed.
