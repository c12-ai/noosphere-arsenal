# Context framework verification

## Agent Policy 0.3.0

Run `python3 -m unittest discover -s framework/tests -v` with Python 3.11+.
The policy tests create a temporary home and simulated CLIs with no network
or existing account state. They cover install, startup instructions, manual
main selection, host restrictions, quota ceilings, family preference, review
independence and Doctor integration. They do not prove a real provider is
available. For that, use [the live checks](README.md#optional-runtime-doctor)
with your selected clients. Paired evidence checks skip unless explicitly
configured.

## Historical 0.1.0 checks

### Scope and decision

The optional framework shares a user-owned instruction entry across selected clients.
The skill catalog and installer remain independent. Only a blank profile example
ships. Existing custom instructions can be checked without transferring ownership.

### Local evidence

- Python 3.13 on macOS, `python3 -m unittest discover -s framework/tests -v` passed
  all nine tests. An independent review repeated the suite with an isolated home.
- Ruff lint and format checks passed. The staged diff passed whitespace checks.
- Compared skill listings from two temporary exports (base and candidate).
  Both returned the same 18 skills. Installing only worklog for Claude Code
  and Codex preserved its source bytes and created no framework profile.
- In the temporary home, init, install and doctor then passed. The budget example
  in the guide returned `checkpoint-before-next-stage`.
- No repository CI workflow or pre-commit configuration existed at the base revision.

### Review and limits

Review identified interrupted installs, checkout-relative commands and the scope
of recovery checks. The installer now publishes a single checksummed file with
atomic replacement and rolls back newly created links on ordinary errors. The
instructions locate the checkout. Recovery verifies only the latest snapshot.
A hard interruption can leave dangling links. See the [recovery steps](README.md#updates-and-removal).

These checks establish filesystem behavior. They do not measure context savings,
prove runtime loading in a client, or test automatic compression. Before adoption
check the selected clients in fresh sessions. No migration is required for skill users.

## Paired session tests

See [the six runtime acceptance tests](tests/runtime-acceptance.md) for the private evidence format and separate test command.
