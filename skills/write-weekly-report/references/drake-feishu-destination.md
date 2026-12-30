# Drake's weekly-report conventions and Feishu destination

## Editorial conventions

Apply the personal-report selection rule before this ordering (Week 53, 2026-12-30). If the workflow has no material update, start with the first substantive result.

1. **AI-Native first.** Report changes in the workflow from requirements to accepted software. Name what Drake actually delivered, such as a share he gave, scripts he added, or an acceptance mechanism he introduced. Keep small fixes with their workstream. When relevant, describe how the acceptance pack concentrates human verification during implementation.
2. **Argo second.** Report progress on the shared foundation, changes to the implementation or acceptance state, and the next meaningful milestone. Call Drake's immediate delivery group 小组. Use 团队 when the wider APEX team is the actor. Use the [APEX team knowledge base](https://carbon12.feishu.cn/wiki/SAndwckr7iPPDPkJopGcgljTnEh) as scope context and follow the latest project evidence.
3. **Project delivery third.** Check all active projects for material contributions by Drake, including Cytiva PD/RL, BIC PRF (Purification) and DMPK. Omit projects represented only by another owner’s progress or routine logistics. Include the current platform or a proposed migration only when it changes the delivery decision.

## Destination and format

Use Markdown for chat previews. Convert to native Feishu formatting only when publishing. Preserve Drake’s live edits and the structure of the version he approves.

- Canonical page: https://carbon12.feishu.cn/wiki/CGg1whcV3i2bGDk5dUcc3Mx2nVg
- Author: 周宇轩 (Drake). Locate his heading by its user mention, not its position.
- Read the live outline and current week before publishing; preserve other authors and earlier weeks.
- The report sits under the reporting week's heading: Week 43 contains progress for Oct 12–18 and plans for Oct 19–25, 2026. Resolve future weeks from the document and calendar, not this example.
- Preserve the author heading. Under H4 `Argo 平台`, use a native ordered list for parallel conclusions such as a milestone, an agreed contract and a proposed direction. Keep each at its actual decision stage. Use an Argo table only when comparing distinct workstreams with separate next steps. Under H4 `业务项目交付`, use `项目｜当前进展｜下一步` even if only one project qualifies.
- Use native ordered lists (`<ol><li>...</li></ol>`) for independent results within a cell and for multi-part next steps. Group connected events into one result. For example, combine the on-site run, release and retrospective; give a separate finding about site differences its own item.
- Follow the Feishu document-reference rules in `~/.claude/STANDARDS-writing.md`. Place each native document mention at the end of the sentence or list item it supports, including in `下一步`. Reserve `详见：` for a reference covering the whole section. Keep existing report references unless superseded by a better source for that claim. Verify the referenced document, not just its title. For Base records and external resources, try a URL preview and preserve the exact record link.
- Set each weekly-report table to **820 px total column width** with explicit `<colgroup><col width="..."/>...</colgroup>`. Drake confirmed this as the maximum width for his default-page-width layout on 2026-10-27. For three-column BIC/Argo tables, use 项目 140 px, 当前进展 360 px, 下一步 320 px (total 820), applied and read back on 2026-11-10. Existing four-column sections retain 120/240/260/200 px unless requested otherwise. Change this distribution only when Drake requests it; do not rely on automatic widths or describe this as a universal Feishu limit. Verify the saved column widths after publishing.
- Allen is a reader. Apply the skill's rationale-and-initiative guidance so he can understand why the work exists and what Drake/the team proactively drove, without reconstructing this from feature names (confirmed 2026-10-27).
- Review in chat first when requested. After approval, edit the existing author section precisely and read it back.
- Never interpret “write it into Feishu” as permission to create a separate weekly-report document when this destination applies.

Verify the correct week, author, approved content, and unchanged neighboring sections after writing.
