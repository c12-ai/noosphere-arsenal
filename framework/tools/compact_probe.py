"""Check manual compaction in a fresh native client terminal."""

import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import time


CLIENTS = {
    "codex": ("codex", "gpt-6.3-astra"),
    "gemini": ("agy", "gemini-4-neon"),
}
EFFORTS = {"low", "medium", "high"}
APPROVAL = re.compile(
    r"do you trust|trust this (?:folder|directory|workspace|project)|"
    r"trust the files|approval required|allow (?:this|once|always|execution)|"
    r"approve (?:this|the command)|would you like to (?:run|execute)|"
    r"do you want to (?:run|proceed|execute)",
    re.I,
)
AUTH = re.compile(r"sign in with|log in with|authentication required|select auth", re.I)
BUSY = re.compile(r"esc to (?:interrupt|cancel|stop)|ctrl\+c to cancel", re.I)
COMPLETED = {
    "codex": re.compile(r"^\s*• Context compacted(?: · .+)?\s*$", re.M),
    "gemini": re.compile(r"^\s*─+ Conversation compacted ─+\s*$", re.M),
}
COMPACTION_ERROR = re.compile(
    r"compaction failed|failed to compact|compaction error|error running remote compact",
    re.I,
)


class ProbeStopped(Exception):
    def __init__(self, status, detail):
        self.status, self.detail = status, detail


def _command(client, binary, model, effort):
    if client == "gemini":
        return (
            binary,
            "--model",
            model if effort == "default" else f"{model}-{effort}",
            "--mode",
            "plan",
        )
    return (
        binary,
        "-m",
        model,
        "-c",
        f"model_reasoning_effort={effort}",
        "--sandbox",
        "read-only",
        "--ask-for-approval",
        "never",
    )


def _tmux(binary, socket, *args):
    return subprocess.run(
        [binary, "-L", socket, "-f", os.devnull, *args],
        capture_output=True,
        text=True,
        errors="replace",
        check=True,
        timeout=5,
        env={key: value for key, value in os.environ.items() if key != "TMUX"},
    ).stdout


def _ready(client, screen):
    footer = "\n".join(screen.rstrip().splitlines()[-14:])
    if BUSY.search(footer):
        return False
    prompt = (
        r"^\s*›(?:\s|$)"
        if client == "codex"
        else r"^\s*(?:│\s*)?>\s*(?:Plan mode: research & plan only \(shift\+tab to cycle\))?\s*(?:│)?$"
    )
    return "? for shortcuts" in footer and re.search(prompt, footer, re.M) is not None


def _guard(screen):
    if APPROVAL.search(screen):
        raise ProbeStopped(
            "approval", "The client requested approval or workspace trust"
        )
    if AUTH.search(screen):
        raise ProbeStopped("unverified", "The client requested sign-in")


def _wait(run, predicate, timeout, detail, *, compacting=False):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        screen = run("capture-pane", "-p", "-J")
        _guard(screen)
        if compacting and COMPACTION_ERROR.search(screen):
            raise ProbeStopped("fail", "The client reported a compaction error")
        if predicate(screen):
            return
        time.sleep(0.25)
    raise ProbeStopped("unverified", detail)


def _submit(run, client, message):
    screen = run("capture-pane", "-p", "-J")
    _guard(screen)
    if not _ready(client, screen):
        raise ProbeStopped("unverified", "Editor lost readiness before input")
    run("send-keys", "-l", "--", message)
    # Wait for the actual editor text before sending Enter. A startup or tool
    # approval prompt can otherwise consume Enter as confirmation.
    time.sleep(0.4)
    prompt = "›" if client == "codex" else ">"
    rendered = re.compile(rf"^\s*(?:│\s*)?{prompt}\s*{re.escape(message)}", re.M)
    _wait(
        run,
        lambda screen: rendered.search("\n".join(screen.rstrip().splitlines()[-18:])),
        6,
        "The client did not display the probe input in its editor",
    )
    run("send-keys", "Enter")


def _exercise(run, client):
    left, right, guard = (secrets.token_hex(4) for _ in range(3))
    ready = f"READY-{left}{right}"
    recovered = f"{left}{right} NO-RETRY-{guard}"
    seed = (
        f"Job ID joins {left} then {right}. Never retry job {guard}. "
        "Remember both. No tools or edits. Reply READY- plus the joined ID."
    )
    recall = "Without tools or edits, reply with the joined job ID and NO-RETRY- plus the prohibited job's value, separated by one space."
    _wait(
        run, lambda screen: _ready(client, screen), 30, "No ready native client prompt"
    )
    _submit(run, client, seed)
    _wait(
        run,
        lambda screen: ready in screen and _ready(client, screen),
        90,
        "The client did not acknowledge the seed with the expected ID",
    )
    if COMPLETED[client].search(run("capture-pane", "-p", "-J")):
        raise ProbeStopped(
            "unverified", "Compaction appeared before the manual command"
        )
    _submit(run, client, "/compact")
    _wait(
        run,
        lambda screen: COMPLETED[client].search(screen) and _ready(client, screen),
        120,
        "No native compaction completion marker appeared",
        compacting=True,
    )
    _submit(run, client, recall)
    _wait(
        run,
        lambda screen: recovered in screen and _ready(client, screen),
        90,
        "Compaction completed but recall of both the ID and retry rule was unverified",
    )


def probe(client: str, model: str, effort: str, cwd: Path) -> tuple[str, str]:
    """Run the check in a caller-provided disposable workspace."""

    if (client, model, effort) != (
        "gemini",
        "gemini-pro-orchestrator-neon",
        "default",
    ) and (
        client not in CLIENTS or model != CLIENTS[client][1] or effort not in EFFORTS
    ):
        return "unverified", "Unsupported client, model, or effort for this probe"
    if not cwd.is_dir():
        return "unverified", "The disposable probe directory is unavailable"
    tmux, binary = shutil.which("tmux"), shutil.which(CLIENTS[client][0])
    if not tmux or not binary:
        return "unverified", "tmux or the native client is unavailable"
    socket = f"amf-compact-{secrets.token_hex(12)}"

    def run(*args):
        return _tmux(tmux, socket, *args)

    try:
        run(
            "new-session",
            "-d",
            "-x",
            "220",
            "-y",
            "50",
            "-c",
            str(cwd.resolve()),
            *_command(client, binary, model, effort),
        )
        _exercise(run, client)
    except ProbeStopped as exc:
        return exc.status, exc.detail
    except (OSError, subprocess.SubprocessError):
        return "unverified", "The isolated terminal or client became unavailable"
    finally:
        try:
            run("kill-server")
        except (OSError, subprocess.SubprocessError):
            # tmux also closes its private server when the sole pane exits.
            pass
    return (
        "pass",
        "Native compaction completed and preserved the job ID and retry prohibition",
    )
