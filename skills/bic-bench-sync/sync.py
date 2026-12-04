#!/usr/bin/env python3
"""Bring the local BIC bench (iChor Dev Container) to the latest code, safely.

Run on the Mac host. Every git write and every install happens INSIDE
`ichor-container`; this script never runs pnpm or uv itself, never stashes or
resets, never kills a process by name, and never prints a token or an env value.

  sync.py            full run: ff repos -> ichor setup -> migrate -> restart changed -> verify
  sync.py --check    report only (repo state + which services are stale); change nothing
"""

import argparse
import ast
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CONTAINER = "ichor-container"
SESSION = "ichor"
DEFAULT_ROOT = "/Users/drakezhou/Development/BIC"
# Files whose change after a service started means the running process is stale.
STALE_FILES = ("pyproject.toml", "uv.lock", "package.json", "pnpm-lock.yaml")
STAGE_FILES = {"BIC-agent-portal": ".env.localdev", "BIC-admin-portal": ".env.localdev"}

problems = []  # anything that makes the final verdict not OK
warnings = []


def say(msg=""):
    print(msg, flush=True)


def head(title):
    say(f"\n=== {title} ===")


def dx(args, cwd=None, check=False, input=None):
    """Run a command inside the container."""
    cmd = ["docker", "exec", "-i"]
    if cwd:
        cmd += ["-w", str(cwd)]
    cmd += [CONTAINER, *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=check, input=input)


def out(proc):
    return proc.stdout.strip()


def load_maps(root):
    """REPOS (repo -> expected branch) and SERVICES (name -> repo) from ichor's own source,
    so nothing here hard-codes repo names or branches."""
    tree = ast.parse((root / "ops/field/ichor/local.py").read_text())
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in ("REPOS", "SERVICES"):
                found[node.targets[0].id] = ast.literal_eval(node.value)
    return found["REPOS"], {k: v[0] for k, v in found["SERVICES"].items()}


# ------------------------------------------------------------------ step 1: repos


def repo_state(root, repo, expected):
    path = root / repo
    s = {"repo": repo, "path": path, "expected": expected, "action": "", "note": ""}
    g = lambda *a: dx(["git", *a], cwd=path)
    s["branch"] = out(g("branch", "--show-current"))
    s["sha_before"] = out(g("rev-parse", "--short", "HEAD"))
    s["dirty"] = bool(out(g("status", "--porcelain=v1", "--untracked-files=no")))
    ref = f"origin/{s['branch'] or expected}"
    if not s["branch"]:
        s["ahead"] = s["behind"] = "n/a"  # a detached HEAD has no upstream to compare
        return s
    counts = g("rev-list", "--left-right", "--count", f"HEAD...{ref}")
    s["ahead"], s["behind"] = (counts.stdout.split() + ["?", "?"])[:2] if counts.returncode == 0 else ("?", "?")
    return s


def step_repos(root, repos, services, check_only):
    head("1. Repos: branch, dirty state, ahead/behind, fast-forward")
    used = [r for r in repos if r in set(services.values())]
    rows = []
    cloned = [r for r in used if (root / r / ".git").exists()]
    with ThreadPoolExecutor(max_workers=6) as pool:
        fetched = dict(zip(cloned, pool.map(lambda r: dx(["git", "fetch", "--prune", "--quiet", "origin"], cwd=root / r), cloned)))
    for repo in used:
        if repo not in fetched:
            rows.append({"repo": repo, "action": "missing", "note": "not cloned; ichor setup will clone it"})
            continue
        f = fetched[repo]
        s = repo_state(root, repo, repos[repo])
        if f.returncode != 0:
            s["note"] = "fetch failed: " + f.stderr.strip().splitlines()[-1][:120] if f.stderr.strip() else "fetch failed"
        if not s["branch"]:
            s["action"] = "SKIP"
            s["note"] = "detached HEAD (pinned on purpose?): left untouched"
            warnings.append(f"{repo}: detached HEAD at {s['sha_before']}; not updated")
        elif s["branch"] != s["expected"]:
            s["action"] = "SKIP"
            s["note"] = f"on '{s['branch']}', bench expects '{s['expected']}': left untouched"
            warnings.append(f"{repo}: on branch {s['branch']}, expected {s['expected']}; not updated")
        elif s["dirty"]:
            s["action"] = "SKIP"
            s["note"] = "tracked files modified: left untouched"
            warnings.append(f"{repo}: has local modifications; not updated")
        elif s["behind"] == "?":
            s["action"] = "SKIP"
            s["note"] = "cannot compare with origin: " + (s["note"] or "unknown")
            warnings.append(f"{repo}: cannot compare with origin")
        elif s["behind"] == "0":
            s["action"] = "up to date"
        elif s["ahead"] != "0":
            s["action"] = "SKIP"
            s["note"] = f"diverged ({s['ahead']} ahead, {s['behind']} behind): needs a human"
            warnings.append(f"{repo}: diverged from origin; not updated")
        elif check_only:
            s["action"] = "would ff"
        else:
            m = dx(["git", "merge", "--ff-only", "--quiet", f"origin/{s['branch']}"], cwd=s["path"])
            if m.returncode == 0:
                s["action"] = "fast-forwarded"
            else:
                s["action"] = "SKIP"
                s["note"] = "ff failed: " + (m.stderr.strip().splitlines() or ["?"])[-1][:120]
                warnings.append(f"{repo}: fast-forward failed")
        s["sha_after"] = out(dx(["git", "rev-parse", "--short", "HEAD"], cwd=root / repo)) if (root / repo / ".git").exists() else ""
        rows.append(s)
    for s in rows:
        if s["action"] == "missing":
            say(f"  {s['repo']:<22} MISSING  {s['note']}")
            continue
        move = f"{s['sha_before']}->{s['sha_after']}" if s["sha_before"] != s["sha_after"] else s["sha_after"]
        say(
            f"  {s['repo']:<22} {s['branch'] or 'DETACHED':<12} {move:<18} "
            f"dirty={'yes' if s['dirty'] else 'no':<3} {('+%s/-%s' % (s['ahead'], s['behind'])) if s['branch'] else 'no upstream':<11} {s['action']}"
            + (f"  ({s['note']})" if s["note"] else "")
        )
    # The Lab/Device pair breaks if one side moves without the other.
    pair = [s for s in rows if s["repo"] in ("BIC-lab-service", "BIC-device-service") and s.get("action")]
    if len(pair) == 2 and {p["action"] in ("fast-forwarded", "would ff") for p in pair} == {True, False}:
        stuck = [p["repo"] for p in pair if p["action"] == "SKIP"]
        if stuck:
            problems.append(f"Lab/Device pair split: {', '.join(stuck)} was skipped while the other moved")
    return rows


# ------------------------------------------------------------------ step 2/3


def run_ichor(root, args, token=None, redact=()):
    """Stream `bin/ichor <args>` (it forwards into the container); return (rc, tail lines)."""
    proc = subprocess.Popen(
        [str(root / "bin/ichor"), *args],
        stdin=subprocess.PIPE if token else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if token:
        proc.stdin.write(token + "\n")
        proc.stdin.close()
    lines = []
    for line in proc.stdout:
        line = line.rstrip("\n")
        for secret in redact:
            if secret:
                line = line.replace(secret, "***")
        lines.append(line)
        print("  | " + line, flush=True)
    return proc.wait(), lines


def step_setup(root):
    head("2. ichor setup (installs run inside the container)")
    gh = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True)
    token = gh.stdout.strip()
    if gh.returncode != 0 or not token:
        say("  STOP: `gh auth token` gave no token. Run `gh auth login` on the host.")
        return False
    rc, lines = run_ichor(root, ["setup", "--token-stdin"], token=token, redact=(token,))
    if rc != 0:
        say(f"\n  STOP: ichor setup failed (exit {rc}). Last lines:")
        for line in lines[-8:]:
            say("    " + line)
        problems.append("ichor setup failed")
        return False
    return True


def step_migrate(root):
    head("3. ichor migrate")
    rc, lines = run_ichor(root, ["migrate"])
    text = "\n".join(lines)
    done = re.findall(r"^--- (\S+): alembic upgrade head", text, re.M)
    refused = re.findall(r"(\S+) is on (.+?); review its migrations", text)
    for repo in done:
        say(f"  {repo}: migrated" if not (rc != 0 and repo == done[-1] and not refused) else f"  {repo}: FAILED")
    for repo, why in refused:
        say(f"  {repo}: REFUSED (on {why}); reported, not forced")
        warnings.append(f"{repo}: migration refused (on {why})")
    if rc != 0 and not refused:
        problems.append("ichor migrate failed")
        return False
    return True


# ------------------------------------------------------------------ step 4: restart changed


def service_start_epochs():
    """name -> (pane pid, start epoch) for each live tmux window in the container."""
    w = dx(["tmux", "list-panes", "-s", "-t", SESSION, "-F", "#{window_name} #{pane_pid} #{pane_dead}"])
    result = {}
    if w.returncode != 0:
        return result
    for line in w.stdout.splitlines():
        name, pid, dead = line.split()
        if dead == "1":
            result[name] = (int(pid), None)
            continue
        r = dx(["sh", "-c", f"echo $(( $(date +%s) - $(ps -o etimes= -p {pid} | tr -d ' ') ))"])
        result[name] = (int(pid), int(r.stdout.strip()) if r.stdout.strip().isdigit() else None)
    return result


def stale_reasons(root, repo, start):
    path = root / repo
    reasons = []
    # 1. HEAD at process start vs HEAD now (exact, survives old commit dates).
    then = out(dx(["git", "rev-parse", f"HEAD@{{{start}}}"], cwd=path))
    now = out(dx(["git", "rev-parse", "HEAD"], cwd=path))
    if then and now and then != now:
        reasons.append(f"HEAD moved {then[:7]}->{now[:7]} since start")
    # 2. HEAD commit time newer than the process.
    ct = out(dx(["git", "log", "-1", "--format=%ct"], cwd=path))
    if ct.isdigit() and int(ct) > start and not reasons:
        reasons.append("HEAD commit is newer than the process")
    # 3. dependency locks, manifests and the stage file changed after start.
    names = list(STALE_FILES) + [STAGE_FILES.get(repo, ".env.local")]
    expr = []
    for n in names:
        expr += ["-o", "-name", n] if expr else ["-name", n]
    f = dx(["find", str(path), "-maxdepth", "1", "(", *expr, ")", "-newermt", f"@{start}", "-printf", "%f\\n"])
    changed = f.stdout.split()
    if changed:
        reasons.append("changed after start: " + ", ".join(sorted(changed)))
    return reasons


def step_restart(root, services, check_only):
    head("4. Restart only services whose code or deps changed")
    epochs = service_start_epochs()
    to_restart = []
    for name, repo in services.items():
        if name not in epochs:
            say(f"  {name:<7} not running (no tmux window): not restarted; use `bin/ichor start {name}`")
            warnings.append(f"{name}: not running")
            continue
        pid, start = epochs[name]
        if start is None:
            say(f"  {name:<7} window is dead: needs `bin/ichor start {name}` after checking `bin/ichor logs {name}`")
            problems.append(f"{name}: tmux window dead")
            continue
        reasons = stale_reasons(root, repo, start)
        started = time.strftime("%m-%d %H:%M", time.localtime(start))
        if reasons:
            say(f"  {name:<7} STALE (started {started}): " + "; ".join(reasons))
            to_restart.append(name)
        else:
            say(f"  {name:<7} current (started {started})")
    if check_only:
        say(f"  --check: would restart {', '.join(to_restart) or 'nothing'}")
        return
    for name in to_restart:
        say(f"  restarting {name} ...")
        rc, lines = run_ichor(root, ["restart", name])
        if rc != 0:
            problems.append(f"restart {name} failed")
            say(f"  STOP: restart {name} failed (exit {rc}); not touching other services.")
            return


# ------------------------------------------------------------------ step 5: verify


def pkg_version(path):
    if (path / "pyproject.toml").is_file():
        m = re.search(r'^version\s*=\s*"([^"]+)"', (path / "pyproject.toml").read_text(), re.M)
        return m.group(1) if m else "?"
    if (path / "package.json").is_file():
        return json.loads((path / "package.json").read_text()).get("version", "?")
    return "?"


def c12_version(path):
    pkg = path / "node_modules/@c12-ai/ui-design/package.json"
    if not pkg.is_file():
        return None, None
    installed = re.search(r'"version"\s*:\s*"([^"]+)"', pkg.read_text()).group(1)
    declared = None
    if (path / "package.json").is_file():
        p = json.loads((path / "package.json").read_text())
        declared = {**p.get("dependencies", {}), **p.get("devDependencies", {})}.get("@c12-ai/ui-design")
    return installed, declared


def step_verify(root, repos, services):
    head("5. Verify")
    rc, lines = run_ichor(root, ["status"])
    for name in services:
        row = next((l for l in lines if l.strip().startswith(name + " ")), "")
        if "running, healthy" not in row:
            problems.append(f"{name} not healthy")
    rc, lines = run_ichor(root, ["doctor"])
    if rc != 0:
        problems.append("ichor doctor reported failures")
    interesting = [l for l in lines if re.search(r"\b(FAIL|WARN|dead|lacks|differ|missing)\b", l, re.I)]
    say(f"  doctor exit code: {rc}" + ("" if not interesting else "; lines to read:"))
    for l in interesting[:15]:
        say("    " + l.strip())

    head("Version table")
    say(f"  {'service':<8} {'repo':<22} {'branch@sha':<28} {'version':<10} C12 ui-design (installed / declared)")
    for name, repo in services.items():
        path = root / repo
        branch = out(dx(["git", "branch", "--show-current"], cwd=path)) or "DETACHED"
        sha = out(dx(["git", "rev-parse", "--short", "HEAD"], cwd=path))
        inst, decl = c12_version(path)
        c12 = "-"
        if inst:
            c12 = f"{inst} / {decl}"
            if decl and decl.lstrip("^~") != inst:
                c12 += "  MISMATCH"
                problems.append(f"{repo}: installed C12 {inst} differs from package.json {decl}")
        say(f"  {name:<8} {repo:<22} {branch + '@' + sha:<28} {pkg_version(path):<10} {c12}")


# ------------------------------------------------------------------ main


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="report only; change nothing")
    args = ap.parse_args()
    root = Path(os.environ.get("BIC_ROOT", DEFAULT_ROOT))
    if not (root / "bin/ichor").is_file():
        sys.exit(f"{root} is not the BIC workspace (no bin/ichor); set BIC_ROOT")
    if dx(["true"]).returncode != 0:
        sys.exit(f"{CONTAINER} is not running; start the iChor Dev Container first")

    repos, services = load_maps(root)
    chem = out(dx(["printenv", "ICHOR_CHEM"]))
    if chem != "local":
        services.pop("chem", None)

    t0 = time.monotonic()
    marks = {}

    def timed(label, fn, *a):
        t = time.monotonic()
        r = fn(*a)
        marks[label] = time.monotonic() - t
        return r

    timed("repos", step_repos, root, repos, services, args.check)
    if args.check:
        timed("restart-check", step_restart, root, services, True)
        say("\n--check done. Nothing was changed.")
    else:
        if timed("setup", step_setup, root):
            if timed("migrate", step_migrate, root):
                timed("restart", step_restart, root, services, False)
        timed("verify", step_verify, root, repos, services)

    head("Result")
    for w in warnings:
        say(f"  WARN  {w}")
    for p in problems:
        say(f"  FAIL  {p}")
    say("  " + ", ".join(f"{k} {v:.0f}s" for k, v in marks.items()) + f", total {time.monotonic() - t0:.0f}s")
    say("  RESULT: " + ("OK" if not problems else "NOT OK") + (" (with warnings)" if warnings and not problems else ""))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
