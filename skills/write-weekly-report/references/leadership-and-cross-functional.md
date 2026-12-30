# Leadership and Cross-Functional Weekly Reports

Use this guidance when the report will be read by senior leaders, product or program partners, operations, design, data, security, or other cross-functional stakeholders. It is an audience-specific layer; the weekly-report skill remains general.

## Reader contract

Help the reader answer, in order:

1. Is the objective or milestone healthy?
2. What materially changed since the last update?
3. Why does that change matter to the shared objective, user, or service?
4. What decision, dependency, or risk needs attention?
5. What is the next meaningful milestone?

Do not make the reader infer these answers from a task diary.

## Layer the update

For a standalone report, open with the overall health, the most important change and any explicit ask. In a short author section of a shared report, lead directly with the first outcome. Link detailed tickets, designs, dashboards and decision records instead of copying them into the report.

For each major work object, select only the fields that carry signal:

- **Outcome or delta:** what changed relative to the objective, milestone, plan, or prior update;
- **Evidence:** a concrete result, user or service effect, milestone reached, or a small number of relevant metrics;
- **Health or confidence:** on track, needs attention, at risk, or blocked, with the reason when not on track;
- **Dependency or decision:** the owner, required action, and date when another group must respond;
- **Next milestone:** the next result that will change delivery state, not a list of routine tasks.

Do not add every field to every section. Omit empty or immaterial fields.

## Show the lead's judgment

For the most consequential change, connect the observation to the decision it prompted. Explain what the lead prioritized, deferred or redirected, who acted, and what result will test that choice. Attribute only decisions supported by the record. Keep implementation details, version histories and ticket lists in linked evidence unless they change a delivery decision.

For a platform supporting customer projects, connect the trial result to the next delivery. Identify what can be reused, what still requires integration, and what the group can prepare in parallel. Report project-specific work and dependencies once.

## Make status decision-ready

Use a stable vocabulary tied to milestone confidence:

- **On track:** high confidence in the current milestone or objective.
- **Needs attention:** the objective remains achievable, but confidence has fallen or help is required.
- **At risk:** low confidence without a change in scope, timing, resources, or dependency.
- **Blocked:** progress cannot continue until a named condition is resolved.

When status is not on track, state the cause, likely impact, mitigation, accountable owner, and specific ask or decision date. Surface uncertainty early; do not hide it behind optimistic language or an invented completion percentage.

For a missed milestone, name the affected commitment and remaining acceptance conditions. If a new delivery date is uncertain, give the next reassessment date or observable checkpoint, the evidence needed, and what scope or trade-off can be decided then. Distinguish a proposed review date from an agreed delivery date. Never invent a commitment.

## Report outcomes and metrics carefully

- Prefer the benefit or change experienced by users, the business, or the service over the number of features or tickets completed.
- If the outcome is not measurable yet, report the concrete delivery result and the evidence that supports it. Do not invent a benefit.
- Use only a few metrics that are connected to the objective and understandable in context. Show actual versus plan, target, or the same system's prior baseline when that comparison is meaningful.
- For engineering delivery, balance throughput with stability or quality. Do not optimize or judge a team on a single metric, and do not compare unlike services or teams without context.
- For reliability work, name the operation users cannot complete and the next result they need. Keep individual faults, recovery steps and test assertions in the engineering record unless they change the delivery decision. When several use cases justify a shared capability, name the representative ones together and state which problem comes first.
- For an automation trial, pair throughput with quality and cost. State what the evidence supports, what limits broader use, and what comparison will guide the next decision. Keep completed tasks separate from accepted workflows. Index size alone cannot establish savings in tokens, time or human effort.

## Express cross-functional work as a contract

Replace vague phrases such as `aligning with Product` or `waiting on Platform` with the useful coordination facts:

- what dependency, interface, or decision is involved;
- who owns the next action;
- what is needed and by when;
- what outcome or milestone is affected;
- where the source document, ticket, or decision record lives.

Mention routine collaboration only when it changed the outcome, resolved uncertainty, or created a dependency the audience should know.

## Avoid misleading progress signals

- Do not use task counts or percent complete when important unknown work can still emerge.
- Report what moved from unknown to understood and from understood to delivered.
- Call out a stalled commitment when it affects delivery or requires a decision. Omit routine coordination and inactive headings with no material change.
- Split a major work object only when its parts have genuinely different health, ownership, or milestones.

## Source basis

These practices are synthesized from primary or first-party engineering and delivery sources:

- [GitLab: Weekly Async Updates](https://handbook.gitlab.com/handbook/engineering/ai/ai-coding/how-we-work/async-updates/) — progress and status, next steps, blockers, milestone confidence, concise links, and collaborator visibility.
- [GitLab: Engineering DRI](https://handbook.gitlab.com/handbook/engineering/development/growth/engineering_dri/) — named ownership, weekly health, emerging risks, mitigation, and escalation.
- [Google SRE: Communication and Collaboration](https://sre.google/sre-book/communication-and-collaboration/) — service-level metrics and trends, changes, incidents, and owned action items.
- [GitHub Engineering: How We Communicate](https://github.blog/engineering/engineering-principles/how-to-communicate-like-a-github-engineer-our-principles-practices-and-tools/) — async visibility, a short impact-oriented TL;DR, and calls to action.
- [Atlassian: Weekly Project Updates](https://www.atlassian.com/team-playbook/plays/weekly-project-updates) — compact headlines, decision rationale, risks, next steps, and specific requests for help.
- [Linear: Initiative and Project Updates](https://linear.app/docs/initiative-and-project-updates) — health indicators, weekly update history, delivery deltas, target dates, milestones, and leads.
- [Basecamp Shape Up: Show Progress](https://basecamp.com/shapeup/3.4-chapter-13) — visible uncertainty and the limits of task counts and percent-complete reporting.
- [AWS: Communication Management Layers](https://docs.aws.amazon.com/prescriptive-guidance/latest/large-migration-intro-governance/communication-management-layers.html) and [Project Management](https://docs.aws.amazon.com/prescriptive-guidance/latest/large-migration-governance-playbook/task-project-management.html) — progress against plan, decision records, owners, risks, actions, issues, and dependencies.
- [GOV.UK: Measuring and Reporting Progress](https://www.gov.uk/service-manual/agile-delivery/measuring-reporting-progress) — reporting for senior decisions, consistent views across teams, and reuse of existing planning data.
- [UK Department for Education: Be Accountable for Outcomes](https://apply-the-service-standard.education.gov.uk/guides/product-management-principles/principle-3-be-accountable-for-your-outcomes) — outcomes over outputs and a small number of relevant indicators.
- [DORA: Software Delivery Performance Metrics](https://dora.dev/guides/dora-metrics/) — balanced delivery measures, service-level context, and warnings against single-metric targets or unlike comparisons.
- [Google Cloud SRE: SLI, SLO, and SLA](https://cloud.google.com/blog/products/devops-sre/sre-fundamentals-sli-vs-slo-vs-sla) — connecting reliability measures to user and business objectives.
