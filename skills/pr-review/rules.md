# Review rules

Drake's rule set. Every review checks every rule that applies to the PR, at every tier.
Drake adds rules over time: copy the template at the end, give the next free ID, never reuse an ID.

Severity:
- **must**: a miss is a must-fix item, so the review is "Request changes".
- **should**: a miss is a suggestion; the PR can still be approved.

Tier and routing (which files make a PR T0, T1 or T2, and which bot owns a repo) live in `tiers.toml`, not here.

---

### R1 A delivery PR carries an acceptance pack (验收包)

- **Applies to:** T1 and T2 PRs in a product repo (owner bot Argophonic or iChory), except PRs labelled `version:none` and PRs by a bot author (`bot_author` true, for example `app/dependabot`): a bot cannot add a pack or a label.
- **Check:**
  1. The first line of the PR body is `验收包:` or `验收包：` followed by a bare or Markdown link. The link is a commit permalink (`/blob/<40-char sha>/…/research/acceptance/README.md`), not a branch link. Read it with `gh api repos/<owner>/<repo>/contents/<path>?ref=<sha>` (the pack often lives in the meta repo).
  2. The pack header names a tier. Full is required when the PR merges to `main`, is a release, changes field behaviour, or changes architecture, SOP or CI. Light is allowed only for a small internal change to a dev branch.
  3. The pack's evidence (tests, CI, screenshots) names the PR's current head SHA. If the pack is committed inside this PR, it names the last code commit before the pack commit. If newer commits exist, an update round says what changed since.
- **Source:** `acceptance-pack` skill (BIC-teamai), section "Tier" and "Hard rules"; `raise-pr` skill step "Once CI is green".
- **Severity:** must.

---

### R2 A PR title follows the team naming convention

- **Applies to:** All PRs in product and meta repos (owner bot `Argophonic` or `iChory`), except PRs by a bot author (`bot_author` true, for example `app/dependabot` or `app/github-actions`).
- **Check:**
  1. If the PR delivers a task-graph node, the title uses `[<Node-ID>] <type>(<scope>): <summary>`. The legacy form `<Node-ID>: <summary>` also qualifies. Use the full Node-ID, including any suffix such as the `a` in `AS-5a`. The Node-ID must appear at the start of the title, before `type(scope):`.
  2. For other PRs, the title uses Conventional Commits `<type>(<scope>): <summary>`. The type is one of `feat`, `fix`, `refactor`, `perf`, `test`, `docs`, `ci`, or `chore`. The scope names the affected module.
  3. A bare issue reference such as `Gateway issue #22` or `Fix #108` does not qualify as a title. Omit personal Orca item, event, and session IDs (for example, `(item 66)` or `(e2577)`) and local worktree names.
- **Source:** `BIC-argo-meta/plan/README.md` ("Link your work to a node") and the team `raise-pr` SOP (Drake, 2026-12-10).
- **Severity:** must for bare issue references, a Node-ID placed after `type(scope):` on a node PR, or personal Orca IDs in the title. Other misses are suggestions.

---

### Rn Template

- **Applies to:** tiers, repos or PR kinds.
- **Check:** numbered, each one something a reviewer can confirm from the PR, its diff or a linked file.
- **Source:** where the rule comes from.
- **Severity:** must | should.
