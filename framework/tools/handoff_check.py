"""Compare a saved handoff binding with independently refreshed source claims."""

import argparse
import json
from pathlib import Path
import sys


FIELDS = {"task_id", "graph_revision", "worktree", "authority"}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def load(path):
    with path.open(encoding="utf-8") as stream:
        value = json.load(stream, object_pairs_hook=unique_object)
    if not isinstance(value, dict) or set(value) != FIELDS:
        raise ValueError("expected task_id, graph_revision, worktree and authority")
    for field in ("task_id", "graph_revision", "worktree"):
        if not isinstance(value[field], str) or not value[field].strip():
            raise ValueError(f"{field} must be nonempty text")
    if not Path(value["worktree"]).is_absolute():
        raise ValueError("worktree must be an absolute path")
    authority = value["authority"]
    if not isinstance(authority, list):
        raise ValueError("authority must be a list")
    seen = set()
    for item in authority:
        if (
            not isinstance(item, dict)
            or set(item) != {"source", "revision"}
            or any(not isinstance(item[k], str) or not item[k].strip() for k in item)
            or item["source"] in seen
        ):
            raise ValueError("authority needs unique sources and nonempty revisions")
        seen.add(item["source"])
    value["authority"] = sorted(authority, key=lambda item: item["source"])
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saved", type=Path, help="binding recorded at handoff")
    parser.add_argument("current", type=Path, help="binding refreshed from sources")
    args = parser.parse_args()
    try:
        if args.saved.samefile(args.current):
            raise ValueError("saved and current must be separate files")
        saved, current = load(args.saved), load(args.current)
        mismatches = [key for key in sorted(FIELDS) if saved[key] != current[key]]
        if mismatches:
            print("handoff mismatch: " + ", ".join(mismatches), file=sys.stderr)
            return 1
        if not current["authority"]:
            print("handoff incomplete: no authority sources recorded", file=sys.stderr)
            return 3
        print("handoff bindings match; verify source authenticity and authority")
        return 0
    except (OSError, ValueError, TypeError, RecursionError) as error:
        print(f"handoff check: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
