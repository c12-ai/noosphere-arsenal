"""Save or recover a complete, versioned task record on a local POSIX filesystem."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
import re
from pathlib import Path
import stat
import sys
import tempfile


PREFIX = b"Agent-policy checkpoint v1 "
FIELDS = {
    "goal",
    "constraints",
    "permissions",
    "prohibitions",
    "pending_decisions",
    "acceptance",
    "role",
    "workspace_state",
    "jobs",
    "evidence",
    "next_action",
}
STATUS = {"queued", "running", "blocked", "uncertain", "completed", "failed"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encode(value):
    return json.dumps(
        value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("ascii")


def validate(state):
    require(
        isinstance(state, dict) and FIELDS <= state.keys(),
        "incomplete checkpoint fields",
    )
    for key in ("goal", "role", "workspace_state", "next_action"):
        require(
            isinstance(state[key], str) and state[key].strip(),
            f"expected text for {key}",
        )
    for key in (
        "constraints",
        "permissions",
        "prohibitions",
        "pending_decisions",
        "acceptance",
        "evidence",
    ):
        require(
            isinstance(state[key], list)
            and all(isinstance(s, str) and s.strip() for s in state[key]),
            f"expected a list of text for {key}",
        )
    require(isinstance(state["jobs"], list), "expected a list of jobs")
    ids = set()
    for job in state["jobs"]:
        require(
            isinstance(job, dict)
            and isinstance(job.get("id"), str)
            and job["id"].strip()
            and job["id"] not in ids
            and job.get("status") in STATUS
            and isinstance(job.get("source"), str)
            and job["source"].strip(),
            "job needs a unique ID, supported status and evidence reference",
        )
        ids.add(job["id"])


def read_file(path):
    if not path.exists() and not path.is_symlink():
        return b""
    require(
        stat.S_ISREG(path.lstat().st_mode) and path.stat().st_nlink == 1,
        "checkpoint target must be a regular unlinked file",
    )
    return path.read_bytes()


def location(args, root):
    task_directory = None
    if args.trellis_task:
        directory = Path(args.trellis_task).absolute()
        require(
            directory.resolve() == directory
            and directory.parent == root / ".trellis/tasks",
            "expected an explicit task directory under this worktree's .trellis/tasks",
        )
        meta = json.loads(read_file(directory / "task.json"))
        require(
            isinstance(meta, dict) and meta.get("id") == args.task_id,
            "Trellis task ID mismatch",
        )
        task_directory = directory
    directory = args.private_dir.absolute()
    require(
        directory.resolve() == directory
        and directory != root
        and root not in directory.parents,
        "use a dedicated private directory outside this worktree",
    )
    if args.command == "save":
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = directory.stat()
    require(
        stat.S_ISDIR(info.st_mode)
        and info.st_uid == os.getuid()
        and info.st_mode & 0o077 == 0,
        "private directory must belong to you and have mode 0700",
    )
    return directory, task_directory


@contextmanager
def locked(directory, write):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX if write else fcntl.LOCK_SH)
        yield fd
    finally:
        os.close(fd)


def unpack(line, task_id, root, revision):
    digest, separator, payload = line[len(PREFIX) :].partition(b" ")
    require(
        separator and hashlib.sha256(payload).hexdigest().encode() == digest,
        "damaged checkpoint; inspect existing evidence before saving",
    )
    record = json.loads(payload)
    require(
        record["task_id"] == task_id and record["worktree"] == str(root),
        "task or worktree mismatch",
    )
    require(
        type(record["revision"]) is int and record["revision"] == revision,
        "revision history conflict",
    )
    validate(record["state"])
    return record


def current(directory, task_directory, args, root):
    private_records = {p.name for p in directory.glob("*.record")}
    if task_directory:
        data = read_file(task_directory / "handoff.md")
        entries = [line for line in data.split(b"\n") if line.startswith(PREFIX)]
        referenced = set()
        for revision, line in enumerate(entries, 1):
            fields = line[len(PREFIX) :].split()
            require(
                len(fields) == 2
                and fields[0] == str(revision).encode()
                and re.fullmatch(b"[a-f0-9]{64}", fields[1]),
                "Trellis revision history conflict",
            )
            referenced.add(fields[1].decode() + ".record")
        require(
            referenced == private_records,
            "private records and Trellis pointers differ; reconcile first",
        )
        if not entries:
            return None, data
        digest = fields[1]
        payload = read_file(directory / (digest.decode() + ".record"))
        last = unpack(PREFIX + digest + b" " + payload, args.task_id, root, revision)
        require(
            last.get("trellis_task") == str(task_directory),
            "Trellis task directory mismatch",
        )
        return last, data
    files = sorted(directory.glob("checkpoint-*.record"))
    require(
        len(files) == len(private_records),
        "Trellis pointer required for these private records",
    )
    if not files:
        return None, b""
    revision = len(files)
    require(
        files[-1].name == f"checkpoint-{revision:09}.record",
        "private revision history conflict",
    )
    line = read_file(files[-1]).rstrip(b"\n")
    require(line.startswith(PREFIX), "damaged private checkpoint")
    return unpack(line, args.task_id, root, revision), b""


def write_private(directory, name, data):
    path = directory / name
    fd, name = tempfile.mkstemp(dir=directory)
    scratch = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        # A hard link publishes the new inode atomically and never replaces another revision.
        os.link(scratch, path)
    finally:
        scratch.unlink(missing_ok=True)
    require(read_file(path) == data, "private record readback failed")
    fd = os.open(directory, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def save(directory, task_directory, fd, before, record):
    payload = encode(record)
    digest = hashlib.sha256(payload).hexdigest()
    if task_directory:
        write_private(directory, digest + ".record", payload)
        path = task_directory / "handoff.md"
        require(read_file(path) == before, "handoff changed before append")
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        revision = record["revision"]
        entry = (
            f"\n\n## {stamp} · Checkpoint {revision}\n".encode()
            + PREFIX
            + f"{revision} {digest}\n".encode()
        )
        out = os.open(
            path, os.O_APPEND | os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600
        )
        try:
            require(
                os.write(out, entry) == len(entry), "partial append; inspect handoff"
            )
            os.fsync(out)
        finally:
            os.close(out)
        require(
            read_file(path) == before + entry,
            "handoff changed during append; inspect before retry",
        )
        os.fsync(fd)
    else:
        frame = PREFIX + digest.encode() + b" " + payload + b"\n"
        write_private(directory, f"checkpoint-{record['revision']:09}.record", frame)


def run(args):
    root = args.worktree.resolve(strict=True)
    require(
        root.is_dir() and args.task_id.strip() and args.expect >= 0,
        "invalid task locator or revision",
    )
    directory, task_directory = location(args, root)
    writing = args.command == "save"
    with locked(task_directory or directory, writing) as fd:
        last, before = current(directory, task_directory, args, root)
        rev = last["revision"] if last else 0
        require(
            rev == args.expect,
            f"revision conflict: expected {args.expect}, found {rev}",
        )
        if writing:
            state = json.load(sys.stdin)
            validate(state)
            if last:
                jobs = {job["id"]: job for job in state["jobs"]}
                for old in last["state"]["jobs"]:
                    if old["status"] in {"uncertain", "running", "queued", "blocked"}:
                        require(old["id"] in jobs, "lost outstanding job ID")
                        updated = jobs[old["id"]]
                        if (
                            old["status"] == "uncertain"
                            and updated["status"] != "uncertain"
                        ):
                            require(
                                updated.get("resolution")
                                and isinstance(updated["resolution"], str)
                                and updated["resolution"].strip(),
                                "uncertain write needs resolution evidence",
                            )
            record = {
                "task_id": args.task_id,
                "worktree": str(root),
                "revision": rev + 1,
                "saved_at": datetime.now(timezone.utc).isoformat(),
                "state": state,
            }
            if task_directory:
                record["trellis_task"] = str(task_directory)
            save(directory, task_directory, fd, before, record)
            last, _ = current(directory, task_directory, args, root)
            require(last == record, "checkpoint readback failed; inspect before retry")
        require(last is not None, "checkpoint missing")
        output = last
        if writing:
            output = {
                "revision": last["revision"],
                "task_id": args.task_id,
                "worktree": str(root),
                "private_directory": str(directory),
            }
            if task_directory:
                output["trellis_task_directory"] = str(task_directory)
        print(json.dumps(output, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["save", "recover"])
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--task-id", required=True)
    parser.add_argument(
        "--expect",
        type=int,
        required=True,
        help="current revision, zero for the first save",
    )
    parser.add_argument(
        "--private-dir", required=True, type=Path, help="dedicated per-task directory"
    )
    parser.add_argument(
        "--trellis-task", type=Path, help="append/read a short revision pointer here"
    )
    try:
        run(parser.parse_args())
    except (OSError, ValueError, TypeError, KeyError) as error:
        sys.exit(f"checkpoint: {error}")
