"""Manage a private user profile. Requires Python 3.11+ on macOS or Linux."""

import argparse
import hashlib
import os
from pathlib import Path
import tempfile
import tomllib

from tools.budget import advise
from policy import settings
import shlex
import sys

ROOT = Path(__file__).resolve().parent
BASE = Path.home() / ".config/noosphere-arsenal"
CONFIG = BASE / "config.toml"
EXAMPLE = ROOT / "config.toml.example"
ENTRY = BASE / "AGENTS.md"

CLIENTS = {
    "claude-code": ".claude/CLAUDE.md",
    "codex": ".codex/AGENTS.md",
    "gemini": ".gemini/GEMINI.md",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_profile():
    require(
        CONFIG.is_file() and not CONFIG.is_symlink(),
        "Run init or check the private config.",
    )
    require(not CONFIG.stat().st_mode & 0o077, "Set config permissions to 0600.")
    schema = tomllib.loads(EXAMPLE.read_text())
    try:
        cfg = tomllib.loads(CONFIG.read_text())
    except tomllib.TOMLDecodeError:
        raise ValueError("Invalid private TOML. Check the example.") from None
    require(cfg.keys() == schema.keys(), "Invalid configuration sections.")
    for key, fields in schema.items():
        require(
            isinstance(cfg[key], dict)
            and cfg[key].keys() == fields.keys()
            and all(type(cfg[key][k]) is type(v) for k, v in fields.items()),
            "Invalid fields in " + key,
        )
    profile, budget = cfg["profile"], cfg["budget"]
    names = profile.pop("clients")
    require(
        names
        and all(isinstance(n, str) and n in CLIENTS for n in names)
        and len(set(names)) == len(names),
        "Select distinct supported clients.",
    )
    values = [budget[k] for k in schema["budget"]]
    require(
        0 < values[0] <= values[1] < values[2] < values[3] <= 100,
        "Invalid budget order.",
    )
    sources = {}
    for key, value in profile.items():
        if value:
            path = Path(value).expanduser()
            require(
                path.is_absolute() and path.is_file(), "Check private file for " + key
            )
            sources[key] = path
    return [Path.home() / CLIENTS[n] for n in names], sources, budget


def render(sources, budget):
    core = ROOT / "core"
    parts = [
        sources.get("standards", core / "STANDARDS.template.md").read_text(),
        (core / "AGENTS.md").read_text(),
    ]
    command = shlex.join([sys.executable, str(ROOT / "policy/pick.py")])
    parts.append(
        f"AMF-POLICY-V1 · Keep the main model chosen by the session initiator. "
        f"For subagents and subsessions consult {ROOT / 'policy/README.md'} and run "
        f"{command} TASK --parent MODEL_ID on the execution host. "
        "For review supply --author FAMILY for every actual writer. Hold if none is eligible. "
        "A candidate grants no permission. Never widen access or retry an uncertain dispatch."
    )
    if "extra_rules" in sources:
        parts.append(sources["extra_rules"].read_text())
    for key, event in (("routing", "dispatch"), ("procedures", "task discovery")):
        if key in sources:
            parts.append(f"For {event}, consult {sources[key]}.")
    parts.append(
        f"Resolve guide commands relative to {ROOT.parent}. Long tasks: {core / 'continuity.md'}. Rule changes: {core / 'maintenance.md'}."
    )
    parts.append(
        "Local advisory percentages take precedence over guide examples. "
        "Initial target {initial_target}%, review above {initial_review}%, "
        "checkpoint at {checkpoint}% projected, hold large reads at {hold}% current.".format(
            **budget
        )
    )
    return "\n\n".join(p.strip() for p in parts) + "\n"


def stamp(data):
    return b"<!-- arsenal " + hashlib.sha256(data).hexdigest().encode() + b" -->\n"


def publish(links, data):
    created = []
    with tempfile.TemporaryDirectory(dir=BASE) as tmp:
        pending = Path(tmp) / "entry"
        pending.write_bytes(data)
        try:
            for link in links:
                link.parent.mkdir(exist_ok=True, mode=0o700)
                if not link.is_symlink():
                    link.symlink_to(ENTRY)
                    created.append(link)
            os.replace(pending, ENTRY)
        except BaseException:
            for link in reversed(created):
                if link.is_symlink() and link.readlink() == ENTRY:
                    link.unlink()
            raise


def manage(action, links, sources, budget):
    existing = sources.get("existing_entry")
    if existing:
        require(action == "doctor", "Existing profile is read-only.")
        for link in links:
            if (
                link.name == "GEMINI.md"
                and "standards" in sources
                and link.is_file()
                and link.samefile(sources["standards"])
            ):
                link = link.with_name("AGENTS.md")
            require(
                link.is_file() and link.samefile(existing),
                f"Check existing entry for {link.parent.name}.",
            )
        print("Existing entry and private sources verified. Content is user-managed.")
        return
    for name, relative in CLIENTS.items():
        old = Path.home() / relative
        if old not in links and old.is_symlink() and old.readlink() == ENTRY:
            raise ValueError(
                f"Detach the managed {name} link before removing this client."
            )
    data = render(sources, budget).encode()
    data = stamp(data) + data
    for link in links:
        if link.is_symlink():
            require(link.readlink() == ENTRY, f"Existing link in {link.parent.name}.")
        else:
            require(
                not link.exists() and action != "doctor",
                f"Check entry in {link.parent.name}.",
            )
        require(
            not link.parent.exists() or link.parent.is_dir(),
            "Invalid client directory.",
        )
    require(not ENTRY.is_symlink(), "Unexpected managed symlink.")
    if ENTRY.exists():
        require(
            ENTRY.is_file() and not ENTRY.stat().st_mode & 0o077,
            "Check private entry permissions.",
        )
        marker, _, body = ENTRY.read_bytes().partition(b"\n")
        require(
            marker + b"\n" == stamp(body),
            "Managed instructions changed. Reconcile manually.",
        )
    else:
        require(action == "install", "Run install first.")
    if action == "doctor":
        require(
            ENTRY.read_bytes() == data, "Profile drift. Review changes before update."
        )
        print("Managed instructions and selected links verified.")
        return
    if action == "install" and ENTRY.exists():
        require(ENTRY.read_bytes() == data, "Use update to refresh the managed entry.")
    publish(links, data)
    manage("doctor", links, sources, budget)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["init", "install", "update", "doctor", "budget"]
    )
    for name in ("limit", "used", "growth"):
        parser.add_argument("--" + name, type=int)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--live", action="store_true", help="Run fresh local client probes"
    )
    modes.add_argument(
        "--full",
        action="store_true",
        help="Also dispatch Orca workers, compact and transfer checkpoints",
    )
    args = parser.parse_args()
    if (args.live or args.full) and args.action != "doctor":
        parser.error("Runtime checks require doctor")
    os.umask(0o077)
    try:
        if args.action == "init":
            BASE.mkdir(parents=True, exist_ok=True, mode=0o700)
        require(
            BASE.is_dir() and not BASE.is_symlink() and not BASE.stat().st_mode & 0o077,
            "Run init or check private directory permissions (0700).",
        )
        if args.action == "init":
            with CONFIG.open("xb") as f:
                f.write(EXAMPLE.read_bytes())
            print("Created ~/.config/noosphere-arsenal/config.toml")
            return
        links, sources, budget = read_profile()
        if args.action == "budget":
            require(
                args.limit != 0
                and all(
                    v is None or v >= 0 for v in (args.limit, args.used, args.growth)
                ),
                "Invalid token counts.",
            )
            print(
                advise(
                    args.limit,
                    args.used,
                    args.growth,
                    budget["checkpoint"],
                    budget["hold"],
                )
            )
        else:
            for filename in ("pick.py", "doctor_picker.py", "quota.py", "README.md"):
                require(
                    (ROOT / "policy" / filename).is_file(), "Incomplete bundled policy"
                )
            settings.load()
            manage(args.action, links, sources, budget)
            if args.action == "doctor" and not (args.live or args.full):
                from tools.runtime_doctor import history

                history(BASE, links, sources)
            if args.live or args.full:
                from tools.runtime_doctor import run

                selected = [
                    name
                    for name, path in CLIENTS.items()
                    if Path.home() / path in links
                ]
                raise SystemExit(run(BASE, selected, sources, links, args.full))
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(
            str(exc)
            if type(exc) is ValueError
            else "Check local paths, permissions or existing files."
        )


if __name__ == "__main__":
    main()
