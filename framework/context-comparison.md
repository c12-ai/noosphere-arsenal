# Optional task context and comparison protocol

This protocol is for a project that already owns a task graph and an ontology or
equivalent source of domain knowledge. It describes a portable contract, not an
implementation or a new source of truth. Adoption is explicit. The framework does
not assemble, inject or measure packages by default. The project owns its adapter,
access policy and validation. Use the smallest context that supports the task.

## Context package

At dispatch, resolve one unambiguous task against a pinned graph revision. Give the
recipient the objective, task identity and relevant authored task fields. Include
the run identity and worktree or execution scope when applicable. Include only the
task's directly connected upstream and downstream nodes and the authored edges that
explain those relationships. Identify each neighbor and its relevant outputs; do not
infer transitive dependencies or present them as authored edges.

Resolve task references against the project's ontology and any explicit bindings.
Include references to selected sections and their source, revision or digest, rather
than maintaining a second authoritative copy. Preserve required/optional status and
binding identities where the source provides them. Record the manifest identity and
revision or digest, resolver version, stage and graph revision so the selection can
be reproduced. A digest identifies bytes; it does not establish correctness or grant
access. Fail on ambiguous task identities, mismatched project instances or broken
required references. Report missing optional references and omitted material.

State coverage separately from selection:

- **Explicit:** task-authored references resolve to sections or their documented
  bindings. Report the selected and unresolved references. This does not prove that
  all knowledge needed for the task was selected.
- **Manifest-only:** a manifest is available but no task-specific mapping is proven.
  Report its identity and coverage as unknown. Do not claim that every section in a
  shared manifest applies to the task or that the task is covered.

Record which source and rule produced each selection. Keep source permissions and
confidentiality labels with references. The recipient must still check the current
source when freshness, authority or access matters. A package is a projection for a
single dispatch; it does not replace the graph, ontology or project review process.

## Controlled paired comparison

Use this protocol to evaluate a proposed context change, not to assume savings.
Before runs, define the task set, acceptance criteria, evidence required, baseline,
candidate, collection method and exclusion rules. Pair both conditions on the same
task and source revision. Hold model, settings, tools, permissions, task inputs and
execution environment constant where possible. Record deviations, run order and cache
state. Use fresh isolated workspaces and reset mutable state between conditions.
Avoid carrying outputs or conversation history from one condition into the other.
Use repeated pairs and vary order when practical; a single pair is exploratory.

For each condition and task, record:

1. Outcome and the same correctness and evidence checks, including failures and
   unresolved review findings. Compare efficiency only for pairs that meet the same
   acceptance and evidence requirements. Report failed or incomplete pairs separately.
2. Provider and model, settings, source revisions, package coverage and collection
   scope. Identify each attempt and its retries, including failed or abandoned attempts.
3. Input tokens, cache-read tokens, output tokens, request or model-call count, and
   total tokens for each attempt and the complete task, including retries. State the
   provider's counter definitions: cache reads may already be included in input, and
   totals must not double count them. Distinguish cache creation if reported. Include
   coordinator and worker usage when both are in scope, without counting an event twice.
4. Missing or estimated counters and their source. Mark unavailable values unknown,
   not zero. Do not compute a comparable total or savings claim from incomplete or
   incompatible counters. Report per-task pairs as well as any aggregate, the number
   of eligible pairs, exclusions and variation. State limits on generalization.

A missing or skipped required check or evidence item in either run makes the pair
ineligible for savings comparisons.

Run `python3 framework/examples/parity_fixture.py` from the repository root for a
synthetic parity check. It exercises matching evidence, missing evidence and failed
correctness. It is an example, not an evaluator for a project's real evidence.

Store only the minimum structured metadata and counters needed for the evaluation.
Keep transcripts, prompts, secrets, private paths and source content out of shared
reports. Apply the project access and retention policy to local evidence. Review and
redact identifiers and provenance before sharing; retain a private mapping if needed
to audit a result. Never publish measurements without confirming their scope and
permission to share.
