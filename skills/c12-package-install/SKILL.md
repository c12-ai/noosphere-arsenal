---
name: c12-package-install
description: Install or upgrade a private @c12-ai/* package (for example @c12-ai/ui-design) locally in a host repo such as BIC-agent-portal or BIC-argo-portal, or inside the Argo Dev Container (argo-container), with a temporary GitHub Packages token and the right release line. Use when the user says "upgrade C12 UI", "adopt C12 x.y.z", "install @c12-ai/ui-design", or when pnpm gets 401/404 from npm.pkg.github.com.
---

# Install a private @c12-ai/* package locally

`@c12-ai/*` packages live in GitHub Packages (`npm.pkg.github.com`, private). The local `~/.npmrc` has no token (verified 2026-10-29), so a plain `pnpm install` fails with 401/404.

## Steps

1. Pick the version by release line (verified 2026-10-29):
   - iChor line (0.5.x, branch `ichor-ui-design`) is published under the dist-tag `ichor`. Install an EXACT version, for example `@c12-ai/ui-design@0.5.5`.
   - Argo line (0.6.x and later, branch `main`) is `latest`.
   - Never install by `latest` into an iChor host.
2. Write a temporary npmrc OUTSIDE the repo (the same as CI):
   ```sh
   NPMRC=$(mktemp /tmp/c12-npmrc.XXXXXX)
   printf '@c12-ai:registry=https://npm.pkg.github.com\n//npm.pkg.github.com/:_authToken=%s\n' "$(gh auth token)" > "$NPMRC"
   ```
3. Run pnpm with it, for example:
   `NPM_CONFIG_USERCONFIG="$NPMRC" pnpm add -E @c12-ai/ui-design@<version>` (or `pnpm install --frozen-lockfile`).
   In a non-interactive shell, prefix `CI=true`: pnpm otherwise aborts with `ERR_PNPM_ABORTED_REMOVE_MODULES_DIR_NO_TTY` when it must rebuild an existing `node_modules` (verified 2026-10-29).
4. Delete the file at once: `rm -f "$NPMRC"`.
   Inside the Argo Dev Container (`argo-container`), do the same steps in the container: the image's `/root/.npmrc` reads `${GITHUB_TOKEN}`, and when that token is expired `pnpm install` gets 401 and can REMOVE an installed `@c12-ai/*` package (BIC-argo-portal, 2026-11-09: the container held a stale `@c12-ai/ui-design` 0.7.0 for a 0.8.0 lockfile; a plain `pnpm install` removed it and installed nothing). Take the token from `gh auth token` on the host, write the temporary file to the container's `/tmp` (never into the checkout, the host sees it), pass it with `NPM_CONFIG_USERCONFIG`, and delete it. Never edit `/root/.npmrc`.
5. Wrong ways, never do these: write the token into the repo, into `~/.npmrc`, into logs or into chat; append credentials to `~` config on shared CI runners (see `gcp-ci-runner-ops`).
6. Verify: `grep -m1 '"version"' node_modules/@c12-ai/ui-design/package.json` prints the intended version (the package does not export `./package.json`, so `require()` of it fails; verified 2026-10-29), `git status` shows only `package.json` and the lockfile changed, and `/tmp/c12-npmrc.*` no longer exists (on the host and in the container).
