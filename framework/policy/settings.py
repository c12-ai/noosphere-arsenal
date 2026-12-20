"""Validate the bundled catalog and an optional, data-only private overlay."""

import json
import os
from pathlib import Path
import re

BASE = Path.home() / ".config/noosphere-arsenal"
DEFAULTS = Path(__file__).with_name("defaults.json")
PRIVATE = BASE / "policy.json"
CLIENTS = {"codex": "codex", "gemini": "antigravity", "claude-code": "claude"}
EXECUTABLES = {"codex": "codex", "antigravity": "agy", "claude": "claude"}
JUDGES = {"review", "critical-review", "acceptance", "evidence-review"}


def unique(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("Duplicate policy key")
    return obj


def valid(value):
    return isinstance(value, str) and re.fullmatch(
        r"[a-zA-Z0-9][a-zA-Z0-9_./:-]*", value
    )


def require(condition, field):
    if not condition:
        raise ValueError("Invalid policy field: " + field)


def names(seq):
    return (
        isinstance(seq, list)
        and all(valid(s) for s in seq)
        and len(set(seq)) == len(seq)
    )


def load():
    cfg = json.loads(DEFAULTS.read_text(), object_pairs_hook=unique)
    if PRIVATE.exists() or PRIVATE.is_symlink():
        require(
            PRIVATE.is_file()
            and not PRIVATE.is_symlink()
            and PRIVATE.stat().st_uid == os.getuid()
            and not PRIVATE.stat().st_mode & 0o077,
            "policy.json (use a private file, mode 0600)",
        )
        custom = json.loads(PRIVATE.read_text(), object_pairs_hook=unique)
        require(
            isinstance(custom, dict) and custom.keys() <= cfg.keys(), "override keys"
        )
        for key, value in custom.items():
            if key == "routes":
                require(isinstance(value, dict), key)
                cfg[key].update(value)
            else:
                cfg[key] = value
    for k in ("version", "host"):
        require(valid(cfg[k]), k)
    for k in (
        "author_families",
        "family_preference_tasks",
        "provider_effort",
        "require_quota",
    ):
        require(names(cfg[k]), k)
    cutoffs = [cfg[k + "_percent"] for k in ("critical", "reserve", "conserve")]
    require(
        all(type(v) in (float, int) for v in cutoffs)
        and 0 < cutoffs[0] <= cutoffs[1] <= cutoffs[2] <= 100,
        "quota thresholds",
    )
    models = cfg["models"]
    require(isinstance(models, dict) and models, "models")
    ids = set()
    for key, row in models.items():
        require(
            valid(key)
            and isinstance(row, list)
            and len(row) == 5
            and all(valid(v) for v in row),
            "model",
        )
        require(
            row[0] in EXECUTABLES and row[1] not in ids, "client or duplicate model ID"
        )
        ids.add(row[1])
    pools = {row[3] for row in models.values()}
    require(
        set(cfg["require_quota"]) <= pools & {"codex", "gemini"},
        "require_quota (live pools only)",
    )
    require(set(cfg["provider_effort"]) <= models.keys(), "provider_effort")
    routes = cfg["routes"]
    for task, row in routes.items():
        require(
            valid(task)
            and task not in ("coordinate", "doctor-probes")
            and isinstance(row, list)
            and len(row) >= 2,
            "task",
        )
        require(
            row[0] in ("worker", "judge") and (task not in JUDGES or row[0] == "judge"),
            "role",
        )
        require(
            row[1] in ("low", "medium", "high")
            and names(row[2:])
            and set(row[2:]) <= models.keys(),
            "task order",
        )
    require(
        all(
            t in routes and routes[t][0] == "worker"
            for t in cfg["family_preference_tasks"]
        ),
        "family_preference_tasks",
    )
    require(isinstance(cfg["doctor_probes"], dict), "doctor_probes")
    for agent, key in cfg["doctor_probes"].items():
        require(
            valid(key) and key in models and models[key][0] == agent, "doctor_probes"
        )
    return cfg


def selected_agents():
    import tomllib

    path = BASE / "config.toml"
    require(
        path.is_file() and not path.is_symlink() and not path.stat().st_mode & 0o077,
        "run init and check config.toml permissions",
    )
    clients = tomllib.loads(path.read_text()).get("profile", {}).get("clients")
    require(names(clients) and clients and set(clients) <= CLIENTS.keys(), "clients")
    return {CLIENTS[c] for c in clients}
