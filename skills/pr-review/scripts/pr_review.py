#!/usr/bin/env python3
"""Helpers for the pr-review skill: pick the review tier and owning bot, and keep one review per head SHA.

  pr_review.py classify <owner/repo#N | PR URL>         print PR facts, tier, reasons and owner bot as JSON
  pr_review.py claim <owner/repo#N> <sha>               exit 0 and mark in_progress if nobody handled this SHA, else exit 1
  pr_review.py record <owner/repo#N> --sha S --tier T --verdict V
  claim and record take --dry-run: print what they would write and write nothing.

Tier and routing rules live in tiers.toml next to this folder. Patterns use fnmatch:
`*` also crosses `/`, so `*.md` matches every Markdown file in the repo.
State lives in ./state/pr-review.json under the directory the command runs in: always run it from the bot home.
"""

import argparse
import contextlib
import datetime as dt
import fcntl
import fnmatch
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

CONFIG = Path(__file__).resolve().parent.parent / "tiers.toml"
STATE = Path("state") / "pr-review.json"
DRAKE = "DrakeZhou97"
# Verdicts that mean this SHA is handled; "skipped" is not, so a draft marked ready is reviewed later.
DONE = {"in_progress", "approved", "changes_requested", "waiting_for_drake", "forwarded"}


def parse_ref(ref):
    m = re.search(r"([\w.-]+/[\w.-]+)(?:#|/pull/)(\d+)", ref)
    if not m:
        sys.exit(f"cannot read a PR from {ref!r}; use owner/repo#N or a PR URL")
    return m.group(1).lower(), int(m.group(2))


def matches(path, patterns):
    return any(fnmatch.fnmatch(path, p) for p in patterns)


def owner_bot(repo, base, cfg):
    routing = cfg["routing"]
    for rule in routing.get("branch", []):
        if rule["repo"].lower() == repo.lower() and rule["base"] == base:
            return rule["bot"]
    for bot, repos in routing["bots"].items():
        if repo.lower() in (r.lower() for r in repos):
            return bot
    return routing["default_bot"]


def core_patterns(repo, cfg):
    repos = {k.lower(): v for k, v in cfg["t2"].get("repos", {}).items()}
    return cfg["t2"]["any_repo"] + repos.get(repo.lower(), {}).get("core", [])


def classify(repo, files, labels, cfg):
    """files: list of {"path", "additions", "deletions"}. Returns (tier, reasons)."""
    limits, t0, t2 = cfg["limits"], cfg["t0"], cfg["t2"]
    t2_labels = {l.lower() for l in t2["labels"]}
    reasons = [f"label: {l}" for l in labels if l.lower() in t2_labels]
    if reasons:
        return "T2", reasons

    # Trellis task files are task notes, not code: they never raise the tier.
    rest = [f for f in files if not matches(f["path"], t0["trellis"])]
    if files and not rest:
        return "T0", ["only Trellis task files"]

    core = core_patterns(repo, cfg)
    # A docs file under a core folder (for example `docs/migrations/notes.md`) is still docs.
    reasons = [f"core path: {f['path']}" for f in rest
               if matches(f["path"], core) and not matches(f["path"], t0["docs"])]
    lines = sum(f["additions"] + f["deletions"] for f in rest)
    docs_only = bool(rest) and all(matches(f["path"], t0["docs"]) for f in rest)
    if lines > limits["t2_min_lines"] and not docs_only:
        reasons.append(f"lines {lines} > {limits['t2_min_lines']}")
    if reasons:
        return "T2", reasons

    if docs_only:
        if lines <= limits["t0_doc_max_lines"]:
            return "T0", [f"docs only, {lines} lines"]
        return "T1", [f"docs only but {lines} lines > {limits['t0_doc_max_lines']}"]
    return "T1", ["code change"]


def gh_json(*args):
    return json.loads(subprocess.run(["gh", *args], capture_output=True, text=True, check=True).stdout)


def cmd_classify(args, cfg):
    repo, number = parse_ref(args.pr)
    pr = gh_json("pr", "view", str(number), "-R", repo, "--json",
                 "baseRefName,headRefOid,labels,author,title,state,isDraft,changedFiles,reviews,reviewRequests")
    # `gh pr view --json files` stops at 100 files; the REST endpoint pages through all of them.
    pages = gh_json("api", "--paginate", "--slurp", f"repos/{repo}/pulls/{number}/files?per_page=100")
    files = [{"path": f["filename"], "additions": f["additions"], "deletions": f["deletions"]}
             for page in pages for f in page]
    labels = [l["name"] for l in pr["labels"]]
    tier, reasons = classify(repo, files, labels, cfg)
    if len(files) < pr["changedFiles"]:
        tier, reasons = "T2", reasons + [f"file list incomplete: {len(files)} of {pr['changedFiles']}"]
    head = pr["headRefOid"]
    author = pr.get("author") or {}
    print(json.dumps({
        "repo": repo, "pr": number, "title": pr["title"],
        "author": author.get("login", ""),
        # Dependabot and other apps cannot act on review comments (R1 exempts them; no re-review wait).
        "bot_author": bool(author.get("is_bot")) or author.get("login", "").startswith("app/")
                      or author.get("login", "").endswith("[bot]"),
        "state": pr["state"], "draft": pr["isDraft"], "base": pr["baseRefName"], "head_sha": head,
        "labels": labels, "changed_files": pr["changedFiles"],
        "review_requested_from": [r.get("login") or r.get("slug") or r.get("name") for r in pr["reviewRequests"]],
        # Only a real verdict counts; a comment reply or a dismissed review does not.
        "drake_reviewed_head": any((r.get("author") or {}).get("login", "").lower() == DRAKE.lower()
                                   and (r.get("commit") or {}).get("oid") == head
                                   and r.get("state") in {"APPROVED", "CHANGES_REQUESTED"}
                                   for r in pr["reviews"]),
        "tier": tier, "reasons": reasons, "owner_bot": owner_bot(repo, pr["baseRefName"], cfg),
    }, ensure_ascii=False, indent=1))


@contextlib.contextmanager
def locked_state(dry_run=False):
    """Read-modify-write the state file under an exclusive lock; the write is atomic.
    With dry_run, print the new state instead of writing anything."""
    if dry_run:
        state = json.loads(STATE.read_text()) if STATE.exists() else {}
        yield state
        print("dry run, would write:", json.dumps(state, indent=1))
        return
    STATE.parent.mkdir(exist_ok=True)
    with open(STATE.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = json.loads(STATE.read_text()) if STATE.exists() else {}
        yield state
        fd, tmp = tempfile.mkstemp(dir=STATE.parent)
        with os.fdopen(fd, "w") as out:
            out.write(json.dumps(state, indent=1) + "\n")
        os.replace(tmp, STATE)


def entry(sha, tier, verdict):
    return {"sha": sha, "tier": tier, "verdict": verdict,
            "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}


def cmd_claim(args, _cfg):
    repo, number = parse_ref(args.pr)
    with locked_state(args.dry_run) as state:
        old = state.get(f"{repo}#{number}")
        if old and old["sha"] == args.sha and old["verdict"] in DONE:
            sys.exit(1)
        state[f"{repo}#{number}"] = entry(args.sha, old["tier"] if old else "", "in_progress")


def cmd_record(args, _cfg):
    repo, number = parse_ref(args.pr)
    with locked_state(args.dry_run) as state:
        state[f"{repo}#{number}"] = entry(args.sha, args.tier, args.verdict)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("classify").add_argument("pr")
    c = sub.add_parser("claim")
    c.add_argument("pr")
    c.add_argument("sha")
    c.add_argument("--dry-run", action="store_true", help="check and print; write nothing")
    r = sub.add_parser("record")
    r.add_argument("pr")
    r.add_argument("--sha", required=True)
    r.add_argument("--dry-run", action="store_true", help="print; write nothing")
    r.add_argument("--tier", required=True, choices=["T0", "T1", "T2"])
    r.add_argument("--verdict", required=True,
                   choices=["approved", "changes_requested", "waiting_for_drake", "forwarded", "skipped", "failed"])
    args = p.parse_args()
    cfg = tomllib.loads(CONFIG.read_text())
    {"classify": cmd_classify, "claim": cmd_claim, "record": cmd_record}[args.cmd](args, cfg)


if __name__ == "__main__":
    main()
