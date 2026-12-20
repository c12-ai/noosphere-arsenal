"""Read only quota percentages from the local host. No raw account data leaves this module."""

from datetime import datetime, timezone
import json
import os

import sys
import subprocess
import time

MAX_AGE = 900


def run(*args, env=None):
    return subprocess.run(
        args,
        check=True,
        capture_output=True,
        text=True,
        timeout=6,
        env=env,
        stdin=subprocess.DEVNULL,
    ).stdout


def unknown(source, reason):
    return {"source": source, "status": reason, "remaining": None}


def summarize(source, stamp, windows, now):
    if not -60 <= now - stamp <= MAX_AGE:
        return unknown(source, "stale")
    if not windows:
        return unknown(source, "unknown")
    return {
        "source": source,
        "status": "complete" if {"session", "weekly"} <= windows.keys() else "partial",
        "sampled_at": datetime.fromtimestamp(stamp, timezone.utc).isoformat(),
        "windows": windows,
        "remaining": min(windows.values()),
    }


def codex(payload, now):
    source = "orca.account"
    if payload.get("ok") is not True:
        return unknown(source, "unavailable")
    data = payload["result"]
    row = data["rateLimits"]["codex"]
    if row["status"] != "ok" or row["provider"] != "codex":
        return unknown(source, "unavailable")
    reader = row["usageMetadata"]["readingAccount"]
    if (
        reader.get("runtime") != "host"
        or not reader.get("accountId")
        or reader["accountId"] != data["codex"]["activeAccountId"]
    ):
        return unknown(source, "identity-unconfirmed")
    windows = {}
    for key in ("session", "weekly", "monthly"):
        bucket = row.get(key)
        if bucket is None:
            continue
        used = bucket["usedPercent"]
        reset = bucket.get("resetsAt")
        if type(used) not in (int, float) or not 0 <= used <= 100:
            return unknown(source, "invalid")
        if reset is not None and reset / 1000 <= now:
            return unknown(source, "past-reset")
        windows[key] = round(100 - used, 6)
    return summarize(source, row["updatedAt"] / 1000, windows, now)


def read(pool):
    if pool == "codex":
        try:
            exe = os.environ.get("ORCA_CLI_COMMAND") or (
                "orca" if sys.platform == "darwin" else "orca-ide"
            )
            payload = json.loads(
                run(exe, "account", "list", "--environment", "local", "--json")
            )
            return codex(payload, time.time())
        except (
            OSError,
            subprocess.SubprocessError,
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
            OverflowError,
        ):
            return unknown(pool, "unavailable")
    return unknown(pool, "unmeasured")
