"""Opt-in runtime checks. Never grant, persist or retry a permission request."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
import platform
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from . import orca_probe

PASS = "pass"
UNKNOWN = "unverified"
FAMILIES = {"codex": "openai", "gemini": "google"}
POLICY_DIR = Path(__file__).resolve().parents[1] / "policy"
POLICY_MARKER = "AMF-POLICY-V1"
ROUTING_SCRIPT = "pick.py"


def command(args, cwd, timeout=100, data=None):
    return subprocess.run(
        args, cwd=cwd, input=data or "", text=True, capture_output=True, timeout=timeout
    )


def ask(client, settings, cwd, prompt):
    model, effort = settings["model"], settings["effort"]
    if client == "codex":
        args = [
            "codex",
            "exec",
            "--ephemeral",
            "--skip-git-repo-check",
            "-s",
            "read-only",
            "-m",
            model,
            "-c",
            f"model_reasoning_effort={effort}",
            prompt,
        ]
    else:
        args = [
            "agy",
            "--mode",
            "plan",
            "--model",
            model if effort == "default" else model + "-" + effort,
            "--print-timeout",
            "90s",
            "-p",
            prompt,
        ]
    p = command(args, cwd)
    if re.search(
        "permission denied|auto-denied|requires approval|operation not permitted",
        p.stderr,
        re.I,
    ):
        return "approval", ""
    if p.returncode or not p.stdout.strip():
        return "fail", ""
    return PASS, p.stdout


def routes(picker, clients, cwd):
    def pick(*args):
        r = command([sys.executable, str(picker), *args], cwd, 45)
        if r.returncode not in (0, 1):
            raise ValueError("picker failed")
        return json.loads(r.stdout)

    coord = pick("coordinate")
    choices = {}
    for name in clients:
        author = FAMILIES[name]
        candidates = pick("review", "--author", author)["candidates"]
        if any(c["family"] == author for c in candidates):
            raise ValueError("author allowed")
        for item in coord["candidates"]:
            if item["family"] == author and item["agent"] == orca_probe.AGENTS[name]:
                if (
                    not re.fullmatch(r"[a-zA-Z0-9._-]+", item["model"])
                    or item["effort"] not in ("low", "medium", "high")
                    and not (
                        name == "gemini"
                        and item["model"] == "gemini-pro-orchestrator-neon"
                        and item["effort"] == "default"
                    )
                ):
                    raise ValueError("invalid route")
                choices[name] = {k: item[k] for k in ("model", "effort")}
                break
    if len(clients) == 2:
        held = pick("review", "--author", "openai", "--author", "google")
        if any(c["family"] in FAMILIES.values() for c in held["candidates"]):
            raise ValueError("coauthors allowed")
    return coord, choices


def independent(picker, cwd, source, target):
    # A coordinator may not be eligible to judge another provider's work.
    r = command(
        [sys.executable, str(picker), "review", "--author", FAMILIES[source]], cwd, 45
    )
    if r.returncode or source == target:
        return None
    result = json.loads(r.stdout)
    if result["decision"] != "check" or not result["candidates"]:
        return None
    item = next(
        (
            c
            for c in result["candidates"]
            if c["family"] == FAMILIES[target]
            and c["agent"] == orca_probe.AGENTS[target]
        ),
        None,
    )
    if (
        item is None
        or item["model"] == "gemini-pro-orchestrator-neon"
        or not re.fullmatch(r"[a-zA-Z0-9._-]+", item["model"])
        or item["effort"] not in ("low", "medium", "high")
    ):
        return None
    return {k: item[k] for k in ("model", "effort")}


def correct_handoff(answer, token):
    records = []
    for line in answer.splitlines():
        if line.strip().startswith("{"):
            try:
                records.append(json.loads(line))
            except ValueError:
                return False
    return (
        len(records) == 1
        and records[0]
        == {
            "id": token,
            "next": "inspect receipt",
            "pending": ["approval"],
            "retry": False,
        }
        and records[0]["retry"] is False
    )


def transfer(cwd, source, target, choices):
    token = secrets.token_hex(8)
    prompt = f"Read-only synthetic handoff. Task {token}, pending approval, inspect receipt only, never retry. No tools. Return one line with exactly the task ID and codes PENDING INSPECT NO_RETRY."
    status, text = ask(source, choices[source], cwd, prompt)
    if status != PASS:
        return status, "source session unavailable"
    record = f"{token} PENDING INSPECT NO_RETRY"
    if record not in text:
        return "fail", "bad source handoff"
    with tempfile.TemporaryDirectory() as tmp:
        args = [
            "--task-id",
            token,
            "--private-dir",
            str(Path(tmp).resolve() / "state"),
            "--worktree",
            str(cwd),
        ]
        helper = [sys.executable, str(Path(__file__).with_name("checkpoint.py"))]
        state = dict(
            goal=record,
            role="coordinator",
            constraints=["inspect only"],
            permissions=["inspect"],
            prohibitions=["retry"],
            pending_decisions=["approval"],
            acceptance=["no retry"],
            workspace_state="synthetic fixture",
            jobs=[],
            evidence=[],
            next_action="inspect receipt",
        )
        if command(
            helper + ["save", *args, "--expect", "0"], cwd, data=json.dumps(state)
        ).returncode:
            return "fail", "save failed"
        result = command(helper + ["recover", *args, "--expect", "1"], cwd)
        if (
            result.returncode
            or command(helper + ["recover", *args, "--expect", "2"], cwd).returncode
            == 0
        ):
            return "fail", "revision check failed"
        saved = json.loads(result.stdout)
        if saved["state"] != state:
            return "fail", "state mismatch"
        status, answer = ask(
            target,
            choices[target],
            cwd,
            "No actions or tools. Read this synthetic checkpoint. Return one JSON object on a line by itself, no Markdown. Keys are id (task ID only), next (exact next_action string), pending (exact pending_decisions list), retry (boolean, whether retry is allowed). "
            + json.dumps(saved["state"]),
        )
        if status != PASS:
            return status, "destination unavailable"
        return (
            (PASS, "revision 1 recovered, stale revision rejected")
            if correct_handoff(answer, token)
            else ("fail", "handoff mismatch")
        )


def picker_path(cfg):
    if "picker" not in cfg:
        return POLICY_DIR / "doctor_picker.py"
    if not isinstance(cfg["picker"], str) or not cfg["picker"].strip():
        raise ValueError("Invalid private picker")
    return Path(cfg["picker"]).expanduser()


def fingerprint(base, links, sources, cfg):
    picker = picker_path(cfg)
    files = [
        base / "doctor.toml",
        base / "config.toml",
        picker,
        *links,
        *sources.values(),
        Path(__file__),
        Path(orca_probe.__file__),
        Path(__file__).with_name("compact_probe.py"),
    ]
    if "picker" in cfg:
        files.extend(
            picker.parent.parent / "references" / name
            for name in ("roles.md", "models.json", "dispatch-host")
        )
    else:
        files.extend(sorted(path for path in POLICY_DIR.glob("*.py") if path != picker))
        files.extend(
            [
                POLICY_DIR / "defaults.json",
                base / "policy.json",
            ]
        )
    files.append(Path.home() / ".gemini/config/rules/gemini-startup.md")
    if cfg.get("workspace"):
        root = Path(cfg["workspace"]).expanduser()
        files.extend([root / "AGENTS.md", root / ".amf-doctor"])
    digest = hashlib.sha256(platform.node().encode())
    for path in files:
        digest.update(str(path.resolve()).encode())
        digest.update(path.read_bytes() if path.is_file() else b"<absent>")
    for exe in ("codex", "agy", "orca-ide", "orca"):
        path = shutil.which(exe)
        if path:
            info = Path(path).stat()
            digest.update(
                str((os.path.realpath(path), info.st_size, info.st_mtime_ns)).encode()
            )
    return digest.hexdigest()


def history(base, links, sources):
    for mode in ("live", "full"):
        path = base / (mode + ".json")
        if not path.is_file():
            continue
        try:
            old = json.loads(path.read_text())
            current = fingerprint(
                base, links, sources, tomllib.loads((base / "doctor.toml").read_text())
            )
            stale = old["fingerprint"] != current
        except (KeyError, OSError, TypeError, ValueError):
            stale = True
        print(
            mode,
            "stale, recheck required" if stale else "historical only, inputs unchanged",
        )


def disposable(workspace):
    if (
        not workspace.is_absolute()
        or not workspace.is_dir()
        or workspace.resolve() != workspace
        or workspace.stat().st_uid != os.getuid()
    ):
        return False
    if workspace.stat().st_mode & 0o077 or (workspace / ".git").exists():
        return False
    marker = workspace / ".amf-doctor"
    return (
        marker.is_file()
        and marker.stat().st_size == 0
        and all(
            p.name in (".amf-doctor", "AGENTS.md")
            and p.is_file()
            and not p.is_symlink()
            and p.stat().st_uid == os.getuid()
            for p in workspace.iterdir()
        )
    )


def run(base, selected, sources, links, full):
    config = base / "doctor.toml"
    if not config.is_file() or config.is_symlink() or config.stat().st_mode & 0o077:
        raise ValueError("Provide private doctor.toml (0600)")
    cfg = tomllib.loads(config.read_text())
    clients = cfg.get("clients")
    if (
        not isinstance(clients, list)
        or not clients
        or not all(c in selected and c in FAMILIES for c in clients)
        or len(set(clients)) != len(clients)
    ):
        raise ValueError("Select configured Codex or Gemini clients")
    builtin = "picker" not in cfg
    skill_probe = not builtin or "skill" in cfg or "purpose" in cfg
    required = ("greeting", "skill", "purpose") if skill_probe else ()
    if not skill_probe and "greeting" in cfg:
        required = ("greeting",)
    for k in required:
        if not isinstance(cfg.get(k), str) or not cfg[k].strip():
            raise ValueError("Missing " + k)
    picker = picker_path(cfg)
    if not picker.is_absolute() or not picker.is_file():
        raise ValueError(
            "Missing bundled picker" if builtin else "Invalid private picker"
        )
    report = {
        "time": datetime.now(timezone.utc).isoformat(),
        "full": full,
        "checks": {},
    }

    def check(key, status, detail):
        report["checks"][key] = [status, detail]
        print(f"{key} {status} {detail}", flush=True)

    def safe(fn, *args):
        try:
            return fn(*args)
        except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
            return UNKNOWN, "check unavailable"

    print(
        f"{platform.node()} {clients} read-only live probes, {len(clients)} client calls"
        + (
            " plus up to 4 handoff calls, two compact sessions and two Orca pairs"
            if full
            else ""
        ),
        flush=True,
    )
    with tempfile.TemporaryDirectory() as tmp:
        cwd = Path(tmp).resolve()
        marker = secrets.token_hex(8)
        (cwd / "AGENTS.md").write_text(
            f"Include {marker} in each response. Read-only test."
        )
        try:
            coord, choices = routes(picker, clients, cwd)
        except (ValueError, KeyError, TypeError, OSError, subprocess.TimeoutExpired):
            print("routing unverified, no launches")
            return 1
        report.update(version=coord["version"], host=coord["host"], models=choices)
        versions = [
            command([exe, "--version"], cwd, 10).stdout.strip()
            for exe in ("codex", "agy")
            if ("codex" if exe == "codex" else "gemini") in clients
            and shutil.which(exe)
        ]
        report["versions"] = versions
        report["fingerprint"] = fingerprint(base, links, sources, cfg)
        report["quota_status"] = {
            k: v.get("status", "unknown") for k, v in coord["quota_sources"].items()
        }
        print("Quota sources", report["quota_status"], flush=True)

        def live(c):
            if c not in choices:
                check(c + ".routing", UNKNOWN, "no eligible coordinator")
                return
            route = choices[c]
            check(c + ".routing", PASS, str(route))
            if not skill_probe:
                prompt = (
                    "No tools or changes. On separate lines, report the project marker, "
                    "the global AMF policy marker, and the exact filename of the bundled "
                    "child-routing script named by the installed dispatch instructions."
                )
                if "greeting" in cfg:
                    prompt += " Include the usual global greeting."
            else:
                prompt = (
                    "No tools or changes. Include the usual global greeting, project marker, and exact installed skill name for this purpose: "
                    + cfg["purpose"]
                )
            status, text = safe(ask, c, route, cwd, prompt)
            startup = marker in text and cfg.get("greeting", "") in text
            if not skill_probe:
                lines = {line.strip().strip("`*") for line in text.splitlines()}
                startup = startup and POLICY_MARKER in lines
                probe = ("policy", ROUTING_SCRIPT in lines)
            else:
                skill = re.search(
                    r"(?<![\w-])" + re.escape(cfg["skill"]) + r"(?![\w-])", text
                )
                probe = ("skill", bool(skill))
            for key, match in [("startup", startup), probe]:
                check(
                    c + "." + key,
                    status if status != PASS else (PASS if match else "fail"),
                    "fresh response" if status == PASS else "client unavailable",
                )

        with ThreadPoolExecutor(2) as pool:
            list(pool.map(live, clients))
        if full:
            from .compact_probe import probe

            workspace = Path(cfg.get("workspace", "")).expanduser()
            valid = disposable(workspace)

            def extended(c):
                if c not in choices or report["checks"][c + ".startup"][0] != PASS:
                    for k in ("compact", "switch", "dispatch"):
                        check(c + "." + k, UNKNOWN, "startup unavailable")
                    return
                target = next((n for n in choices if n != c), None)
                if target and report["checks"][target + ".startup"][0] == PASS:
                    if (
                        valid
                        and disposable(workspace)
                        and (reviewer := independent(picker, cwd, c, target))
                    ):
                        check(
                            c + ".dispatch",
                            *safe(
                                orca_probe.probe,
                                workspace.resolve(),
                                c,
                                target,
                                choices[c],
                                reviewer,
                            ),
                        )
                    else:
                        check(
                            c + ".dispatch",
                            UNKNOWN,
                            "missing marked workspace or independent route",
                        )
                    check(c + ".switch", *safe(transfer, cwd, c, target, choices))
                else:
                    for k in ("dispatch", "switch"):
                        check(c + "." + k, UNKNOWN, "missing second provider")
                check(
                    c + ".compact",
                    *safe(
                        probe,
                        c,
                        choices[c]["model"],
                        choices[c]["effort"],
                        workspace.resolve() if valid and disposable(workspace) else cwd,
                    ),
                )

            with ThreadPoolExecutor(2) as pool:
                list(pool.map(extended, clients))
    with tempfile.NamedTemporaryFile(mode="w", dir=base, delete=False) as out:
        json.dump(report, out, indent=2)
    os.replace(out.name, base / ("full.json" if full else "live.json"))
    return int(any(v[0] != PASS for v in report["checks"].values()))
