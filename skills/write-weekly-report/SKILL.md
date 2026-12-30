---
name: write-weekly-report
description: Draft, revise, and publish evidence-based weekly reports for any audience or destination. Use when the user asks to write, update, summarize, or polish a weekly report from notes, messages, tasks, calendars, documents, tickets, or an existing report; especially when the report must match a current-week section, named author section, existing template, or audience-specific level of detail.
---

# Write Weekly Report

## Core rule

Build a hierarchy, not a task inventory:

1. Time period or report section
2. Major work object or objective
3. Concrete evidence, representative details, collaborators, links, and status

Treat audience, reporting period, sources, language, destination, and formatting as runtime inputs. Never encode a temporary context such as XFT, Feishu, or a specific project into the skill's purpose.

## Workflow

### 1. Establish the reporting context

- Determine the reporting period, author or owner, audience, destination, and required format.
- Inspect existing documents or templates before drafting. Follow their week naming, author sections, heading levels, and tone.
- For Drake's recurring weekly report, read [his reporting conventions and Feishu destination](references/drake-feishu-destination.md) before drafting, including for a draft that stays local. When authorized to publish, update the current reporting-week and author section unless Drake requests a separate document.
- Resolve discoverable facts directly. Ask only when a missing choice would materially change the report.
- For relative periods, calculate the correct date or ISO week from the current date and timezone.
- Reconcile the period with the latest user wording and existing report. A report written this week may summarize the previous completed week; do not silently substitute Monday-to-today.

### 2. Gather complete evidence

- Read every source the user identifies and proactively discover established work sources.
- For Drake's work reports, search Feishu messages before drafting unless he explicitly limits the sources. Read `lark-im`, resolve the current user, search the entire reporting period with an empty keyword and the sender filter, and exhaust pagination. Follow relevant group/thread context and linked release notes, design documents, and deliverables. Document-search permission failure does not establish that message search is unavailable; try the message capability separately.
- For activity searches such as messages or tickets, cover the full reporting period and paginate exhaustively.
- Record coverage (period, author, message count, pagination completion, inaccessible sources) before summarizing. If Feishu messages cannot be read, disclose the gap and label any draft partial rather than presenting local Git history as a complete work report.
- Reconcile messages with release/deployment records, tasks, and work notes. Cover product features, Demo and onsite support, design/review, team coordination, and tooling where evidenced. Commit dates alone miss features released later and non-code work; distinguish implementation, release, rollout, and promotion, especially when release notes span multiple weeks.
- Filter by the correct author, project, or workspace when possible.
- Group evidence by objective or workstream, not chronology.
- Before compressing a workstream, compare its previous commitments with the full discussion and delivery records. Follow later replies from collaborators and check related changes across services. A small fix may be part of a larger rollout, fallback decision, or newly supported use case. Update stale conclusions per scenario and credit the people who did the work.
- Track status accurately: completed, in progress, decided, blocked, or planned. Do not turn activity into completion without evidence.
- When revising a status or preparing to publish, recheck the latest evidence for any affected open item. Report the exact stage of a pilot separately from the broader workstream: criteria defined, run started, or accepted. Use a run record or an explicit update about the pilot. If its start is unverified, state the acceptance criteria without assigning it a start state. Date material updates outside the reporting period.
- Preserve concrete metrics, decisions, collaborators, document links, and material risks.
- Capture why each major task was initiated, who identified the need, and what judgment or action they contributed. Use the user's explanation, messages, or task records as evidence; if the rationale is missing and materially affects the report, ask rather than inventing it.

### 3. Select at the right level

Select before sorting. Priority determines the order of qualifying work, not a checklist of mandatory sections. In a personal report, include what the author led, decided, delivered or materially helped achieve. Use teammates' independent updates to verify context, not to fill the author's section. Retain a stalled commitment when its impact or a decision needs attention.

Give a standalone section only to a major work object, outcome, decision, material risk, or next-step priority.

Fold small implementation items into a larger object when they:

- support the same delivery objective;
- are examples of a broader capability;
- are fixes, deployment mechanics, or intermediate steps;
- matter mainly as evidence that the larger work progressed.

Keep details that explain real scope. Remove repeated status, incidental process, and low-signal activity. Do not add a risk, benefit, or governance section merely to complete a template.

### 4. Structure the report

- Preserve the user's requested or existing heading hierarchy.
- When H4/H5 is requested, use H4 for major time sections such as progress and plan, and H5 for major work objects. Put concrete work in bullets below the H5.
- If no structure exists, default to two sections: progress and next period. Use a small number of objective-level subsections under each.
- Keep distinct actions as separate bullets only when they deserve separate attention within the same work object.
- Name collaborators and attach evidence to the specific claim, even inside a numbered list. For an agreement, prefer the decision record over a draft specification. For delivery or investigation, look for the author’s retrospective or comparison shared with stakeholders. State the finding and its consequence; leave test cases and implementation details in the source. A difference alone does not establish a cause.
- In report tables, split independent progress statements into numbered items inside the cell. Keep each item concise. Label task and document links by what they establish. For a requirement-driven delivery, include both the discussion/requirements document and the author's collaboration task when available and relevant to the reported outcome; a code PR alone does not replace them.

### 5. Write for the actual audience

- Use short, factual headings such as `BI-0808`, `Platform reliability`, or `Product collaboration`.
- Avoid evaluative headings such as `Continues to converge`, `Focuses on the shared objective`, or other abstract summaries.
- Lead with what changed. Include the reason for a decision when it helps the reader understand the outcome or next step. Attribute the action to the person or group that took it. Use team strategy and reference documents as context and credit their authors only when the evidence supports it.
- Use familiar platform names and roles without reintroducing them. Keep a caveat only if it affects the reader's understanding of the result, readiness, or next action. Describe the verified scope directly instead of rebutting a claim the draft never makes.
- Separate intended benefit from achieved results. Use “aims to” or “provides a basis for” for unverified effects; a prototype, API test, or completed implementation does not prove production impact.
- Keep factual work-object headings. When asked to simplify, preserve the reason and meaningful progress while removing incidental technical detail; do not replace concrete work with broad promises such as “make the team independent.”
- Prefer one information-rich bullet over several tiny bullets.
- Keep technical names that carry meaning; do not expand every implementation detail.
- Match the source language and the user's natural terminology. Avoid artificial executive phrasing.
- For senior audiences, emphasize outcomes, decisions, delivery confidence, material risks, and next priorities. For delivery teams, retain more execution detail. Audience changes emphasis, not the skill's identity.
- When senior leaders or cross-functional partners are in the audience, read [references/leadership-and-cross-functional.md](references/leadership-and-cross-functional.md). Apply its decision-ready model only to that audience; do not force it into every weekly report.

### 6. Publish safely

- When review-before-publication is requested, show the draft in chat and wait for approval. Publish the exact approved version and its links without asking again, even if an earlier local draft differs. If fresh evidence changes a material claim, show the revision and get approval for that claim before publishing.
- Re-read the latest target section immediately before editing because collaborative documents can change concurrently.
- Edit only the requested week and author section. Preserve other authors, resources, links, and formatting.
- Prefer precise section or block edits over whole-document replacement.
- Replace placeholders or stale content only when the user's request authorizes it; otherwise append within the target section.
- Re-read the edited section and verify placement, week, owner, headings, list structure, duplication, and factual fidelity.

## Granularity example

Avoid promoting every detail:

```markdown
##### MarsMockService image fix
##### 0.5-minute gradient support
##### Robot media path change
```

Group them under the work they serve:

```markdown
##### Demo delivery

- Completed the key workflow capabilities and aligned the demo environment and robot data contract; representative changes included short gradient support and media-path standardization.
```

The subsection names the major object. The bullet retains enough detail to show scope.

## Quality gate

Before publishing, check:

- **Hierarchy:** Is every subsection a major work object rather than a small task?
- **Evidence:** Can every completion, metric, decision, and risk be traced to a source?
- **Freshness and scope:** Have any cited states changed? Does evidence of start or acceptance name the exact work item being reported?
- **Rationale and initiative:** Can the reader see why each major task exists, what the author/team proactively contributed, and what actually advanced? Are intended benefits clearly distinct from demonstrated outcomes?
- **Coverage:** Were the established message sources searched for the complete agreed period, linked deliverables inspected, and source gaps disclosed?
- **Signal:** Does each detail help the reader understand scope, outcome, or next action?
- **Tone:** Are headings factual and direct rather than abstract or self-congratulatory?
- **Audience:** Is the emphasis appropriate without hardcoding the audience into the workflow?
- **Decision value:** For leadership or cross-functional readers, can they see delivery health, material changes, dependencies, and any required decision without reconstructing them from task details?
- **Focus:** Are next-period plans limited to the priorities that matter now?
- **Integrity:** Were unrelated document content and collaborator edits preserved?

Treat the user's later edits as the strongest style signal. Compare their revision with the draft, infer the changed granularity and tone, and apply that learning to future reports.
