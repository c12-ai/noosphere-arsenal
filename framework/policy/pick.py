"""Read-only policy advisor. No launch, authorization, fallback across hosts or quota writes."""

import argparse
import json
import math
from concurrent.futures import ThreadPoolExecutor
import shutil
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from policy import quota, settings

try:
    POLICY = settings.load()
except (OSError, ValueError, TypeError):
    raise SystemExit(
        "Invalid policy. Run framework/manage.py doctor to verify your private profile."
    ) from None
MODELS = POLICY["models"]
FAMILIES = {m[2] for m in MODELS.values()} | set(POLICY["author_families"])
POOLS = {m[3] for m in MODELS.values()}


def remaining(groups):
    # No inference from a third-party quota, another host, or just one window.
    values = {}
    for group in groups:
        for b in group["buckets"]:
            name = b.get("id")
            if name not in ("gemini-weekly", "gemini-5h"):
                continue
            v = b.get("remaining_fraction")
            if name in values or type(v) not in (float, int) or not 0 <= v <= 1:
                return None
            values[name] = v
    return 100 * min(values.values()) if len(values) == 2 else None


def gemini():
    try:
        result = subprocess.run(
            ["agy", "usage", "--json"],
            stdin=subprocess.DEVNULL,
            check=True,
            capture_output=True,
            text=True,
            timeout=12,
        )
        return remaining(json.loads(result.stdout)["command"]["data"]["groups"])
    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
    ):
        return None


def route(task):
    if task == "doctor-probes":
        return ["diagnostic", "medium", *POLICY["doctor_probes"].values()]
    return POLICY["routes"][task]


def pick(
    host,
    task,
    budgets,
    authors=(),
    exclude=(),
    pin=None,
    hard=False,
    *,
    parent=None,
    parent_authored=False,
):
    if task == "coordinate":
        return dict(
            version=POLICY["version"],
            host=host,
            role="coordinator",
            task=task,
            decision="manual",
            candidates=[],
            skipped={},
            remaining_percent={},
        )
    parent_model = next((m for m in MODELS.values() if m[1] == parent), None)
    if parent_authored:
        if not parent_model:
            raise ValueError(
                "Unknown parent model. Supply verified actual families with --author instead."
            )
        authors = (*authors, parent_model[2])
    role, effort, *order = route(task)
    if parent_authored and role != "judge":
        raise ValueError("--parent-authored applies only to independent judgments")
    if role == "judge" and not authors:
        raise ValueError("Supply every material author family with --author")
    if not set(authors) <= FAMILIES:
        raise ValueError("Unknown author family")
    prefer_family = (
        parent_model is not None
        and role == "worker"
        and task in POLICY["family_preference_tasks"]
    )
    choices, skipped = [], {}
    for i, key in enumerate(order):
        client, model, family, pool, where = MODELS[key]
        pct = budgets.get(pool)
        if where not in (host, "both") or (pin and pin != model):
            skipped[key] = (
                "host restriction" if where not in (host, "both") else "pin mismatch"
            )
            continue
        provider_effort = key in POLICY["provider_effort"]
        if provider_effort and hard:
            skipped[key] = "explicit high effort unavailable"
        elif key in exclude or pool in exclude:
            skipped[key] = "unavailable"
        elif family in authors:
            skipped[key] = "author family"
        elif pool in POLICY["require_quota"] and pct is None:
            skipped[key] = "required quota unknown"
        elif pct is not None and pct < POLICY["critical_percent"]:
            skipped[key] = "critical"
        elif pct is not None and pct < POLICY["reserve_percent"] and role != "judge":
            skipped[key] = "reserve for independent review"
        else:
            level = (
                0
                if pct is None or pct > POLICY["conserve_percent"]
                else (1 if pct >= POLICY["reserve_percent"] else 2)
            )
            choices.append(
                (
                    level,
                    prefer_family and family != parent_model[2],
                    i,
                    dict(
                        agent=client,
                        dispatch=(
                            "verify-client"
                            if not parent_model
                            else "orca"
                            if parent_model[0] != client
                            else "native-if-supported"
                        ),
                        model=model,
                        family=family,
                        pool=pool,
                        effort="default"
                        if provider_effort
                        else ("high" if hard and effort == "medium" else effort),
                    ),
                )
            )
    choices.sort()
    return dict(
        version=POLICY["version"],
        host=host,
        role=role,
        task=task,
        parent=parent,
        authors=sorted(set(authors)),
        remaining_percent=budgets,
        skipped=skipped,
        decision="check" if choices else "hold",
        candidates=[x[-1] for x in choices],
    )


def main(*, diagnostic=False):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "task",
        choices=sorted(set(POLICY["routes"]) | {"coordinate"}),
    )
    parser.add_argument(
        "--parent",
        help="Actual model ID of the delegating session. Never selects a main model.",
    )
    parser.add_argument(
        "--parent-authored",
        action="store_true",
        help="Add the verified parent family to the material authors for a judge.",
    )
    parser.add_argument(
        "--author", action="append", default=[], choices=sorted(FAMILIES)
    )
    parser.add_argument(
        "--exclude", action="append", default=[], choices=sorted(POOLS | set(MODELS))
    )
    parser.add_argument(
        "--remaining", action="append", default=[], metavar="POOL=PERCENT"
    )
    parser.add_argument("--pin", help="Required full model ID. No substitution.")
    parser.add_argument(
        "--hard", metavar="REASON", help="Document why medium should become high"
    )
    parser.add_argument(
        "--init",
        action="store_true",
        help="Report manual model selection without recommending a model",
    )
    args = parser.parse_args()
    if diagnostic and args.task == "coordinate" and not args.init:
        args.task = "doctor-probes"
    if args.init and args.task != "coordinate":
        parser.error("--init requires coordinate")
    host = POLICY["host"]
    if args.task == "coordinate":
        print(json.dumps(pick(host, "coordinate", {}), indent=2))
        return 0
    try:
        enabled = settings.selected_agents()
    except (OSError, ValueError, TypeError, AttributeError):
        parser.error("Run init and check the selected clients in config.toml")
    for key, (agent, model, _, _, _) in MODELS.items():
        if agent not in enabled or not shutil.which(settings.EXECUTABLES[agent]):
            args.exclude.append(key)
    budgets = {}
    try:
        for item in args.remaining:
            pool, value = item.split("=", 1)
            val = float(value)
            if pool not in POOLS or not math.isfinite(val) or not 0 <= val <= 100:
                raise ValueError("Invalid quota")
            budgets[pool] = min(budgets.get(pool, 100), val)
        order = route(args.task)[2:]
        pools = {
            MODELS[k][3]
            for k in order
            if MODELS[k][4] in ("both", host)
            and k not in args.exclude
            and (not args.pin or MODELS[k][1] == args.pin)
        } - set(args.exclude)
        probes = {}
        with ThreadPoolExecutor(max_workers=3) as workers:
            futures = {
                pool: workers.submit(quota.read, pool) for pool in pools - {"gemini"}
            }
            if "gemini" in pools:
                live = gemini()
                probes["gemini"] = {
                    "source": "agy.usage",
                    "remaining": live,
                    "status": "complete" if live is not None else "unknown",
                }
                budgets["gemini"] = (
                    (
                        None
                        if "gemini" in POLICY["require_quota"]
                        else budgets.get("gemini")
                    )
                    if live is None
                    else min(live, budgets.get("gemini", 100))
                )
            for pool, future in futures.items():
                reading = probes[pool] = future.result()
                live = reading["remaining"]
                if pool in POLICY["require_quota"] and reading["status"] != "complete":
                    live = None
                if live is not None:
                    budgets[pool] = min(live, budgets.get(pool, 100))
                elif pool not in budgets or pool in POLICY["require_quota"]:
                    budgets[pool] = None
        out = pick(
            host,
            args.task,
            budgets,
            args.author,
            args.exclude,
            args.pin,
            bool(args.hard and args.hard.strip()),
            parent=args.parent,
            parent_authored=args.parent_authored,
        )
    except ValueError as e:
        parser.error(str(e))
    out["quota_sources"] = probes
    out["scope"] = "doctor-only" if out["role"] == "diagnostic" else "child-assignment"
    out["high_reason"] = args.hard
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["candidates"] else 1


if __name__ == "__main__":
    sys.exit(main())
