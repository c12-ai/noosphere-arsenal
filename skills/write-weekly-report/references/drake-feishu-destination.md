# Drake's weekly-report conventions and Feishu destination

## Editorial conventions

Confirmed in the Week 50 revision on 2026-12-08:

1. **AI-Native first.** Report changes in the workflow from requirements to accepted software. Name what Drake actually delivered, such as a share he gave, scripts he added, or an acceptance mechanism he introduced. Keep small fixes with their workstream. When relevant, describe how the acceptance pack concentrates human verification during implementation.
2. **Argo second.** Report progress on the shared foundation, changes to the implementation or acceptance state, and the next meaningful milestone. Call Drake's immediate delivery group 小组. Use 团队 when the wider APEX team is the actor. Use the [APEX team knowledge base](https://carbon12.feishu.cn/wiki/SAndwckr7iPPDPkJopGcgljTnEh) as scope context and follow the latest project evidence.
3. **Project delivery third.** Show Cytiva PD/RL, BIC PRF (Purification), and DMPK as separate delivery lines when they have material updates. State the foundation each project uses today and any evidenced migration plan. At the Week 50 baseline, Cytiva planned to use Argo, BIC PRF ran on iChor with a later Argo migration planned, and DMPK used a direct robot integration. Recheck these states before reuse.

## Destination and format

Confirmed by Drake on 2026-10-20:

- Canonical page: https://carbon12.feishu.cn/wiki/CGg1whcV3i2bGDk5dUcc3Mx2nVg
- Author: 周宇轩 (Drake). Locate his heading by its user mention, not its position.
- Read the live outline and current week before publishing; preserve other authors and earlier weeks.
- The report sits under the reporting week's heading: Week 43 contains progress for Oct 12–18 and plans for Oct 19–25, 2026. Resolve future weeks from the document and calendar, not this example.
- Preserve the author heading. BIC uses `任务｜当前进展｜下一步` (purpose column removed by Drake on 2026-11-10). Argo uses a table when it has two or more work items; retain native report references. Follow other sections' live structure. Explain non-obvious rationale only where useful, rather than adding generic purpose statements.
- Use native ordered lists (`<ol><li>...</li></ol>`) for multiple items in `当前进展` and multi-part `下一步`. Preserve user edits to the live structure, including an Argo document reference instead of a second table. Add task and discussion/requirements links directly in the relevant progress cell (confirmed 2026-11-03).
- Render references as `详见：` followed by a native document mention (`<cite type="doc" doc-id="..." file-type="docx|wiki" title="..."></cite>`), matching the live `Argo 汇报` reference. For specific Base records or external resources, attempt a URL preview while preserving the full record locator; the 2026-11-03 CLI readback retained these as ordinary links, so do not claim they became native mentions. Report that limitation; never replace a record link with a mention of the whole Base. Read back to verify native reference type and destination, rather than using ordinary text hyperlinks (confirmed 2026-11-03).
- Set each weekly-report table to **820 px total column width** with explicit `<colgroup><col width="..."/>...</colgroup>`. Drake confirmed this as the maximum width for his default-page-width layout on 2026-10-27. For three-column BIC/Argo tables, use 任务 140 px, 当前进展 360 px, 下一步 320 px (total 820), applied and read back on 2026-11-10. Existing four-column sections retain 120/240/260/200 px unless requested otherwise. Change this distribution only when Drake requests it; do not rely on automatic widths or describe this as a universal Feishu limit. Verify the saved column widths after publishing.
- Allen is a reader. Apply the skill's rationale-and-initiative guidance so he can understand why the work exists and what Drake/the team proactively drove, without reconstructing this from feature names (confirmed 2026-10-27).
- Review in chat first when requested. After approval, edit the existing author section precisely and read it back.
- Never interpret “write it into Feishu” as permission to create a separate weekly-report document when this destination applies.

Verify the correct week, author, approved content, and unchanged neighboring sections after writing.
