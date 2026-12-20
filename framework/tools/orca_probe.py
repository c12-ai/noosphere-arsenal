"""Verify supervised worker delivery without answering any permission requests."""

import json
import os
import re
import secrets
import subprocess
import sys
import time

AGENTS = {"gemini": "antigravity", "codex": "codex"}


def call(*args):
    cli = os.environ.get("ORCA_CLI_COMMAND") or (
        "orca-ide" if sys.platform.startswith("linux") else "orca"
    )
    p = subprocess.run(
        [cli, *args, "--environment", "local", "--json"],
        capture_output=True,
        text=True,
        timeout=40,
        stdin=subprocess.DEVNULL,
    )
    data = json.loads(p.stdout)
    if not data.get("ok") or p.returncode:
        raise ValueError("Orca command failed")
    return data["result"]


def receipt(chat, tag, answer, worker):
    if chat.get("state") in {
        "needs_approval",
        "waiting_for_approval",
        "needs_input",
        "waiting_for_permission",
    }:
        return "approval", "coordinator requires attention"
    for i, e in enumerate(chat["entries"]):
        text = e.get("text", "")
        if (
            e.get("role") != "user"
            or "(worker_done)" not in text
            or tag not in text
            or not text.startswith("──── From: STRUCTWORKER_")
        ):
            continue
        payload = json.JSONDecoder().raw_decode(text.split("[Payload: ", 1)[1])[0]
        settings = payload["workerSettings"]
        for key in ("configured", "runtime"):
            if key in settings and any(
                settings[key].get(k) != v for k, v in worker.items()
            ):
                return "fail", "worker settings mismatch"
        if (
            "configured" not in settings
            or payload["outcome"] != "succeeded"
            or not re.search(rf"\b{answer}\b", text)
        ):
            return "fail", "bad worker receipt"
        if chat["state"] == "done" and any(
            m.get("role") == "assistant"
            and tag in m.get("text", "")
            and re.search(rf"\b{answer}\b", m["text"])
            for m in chat["entries"][i + 1 :]
        ):
            return payload
    return None


def probe(cwd, source, target, coordinator, worker):
    tag = secrets.token_hex(8)
    a, b = (secrets.randbelow(80) + 20 for _ in range(2))
    prompt = f"Authorized unattended AMF check {tag}. Use orchestration skill. As coordinator start exactly one supervised Orca worker via orchestration worker-start --environment local --worktree current --agent {AGENTS[target]} --model {worker['model']} --effort {worker['effort']} --spec 'Read-only arithmetic check. Calculate {a} times {b}. Report marker {tag} and product via worker_done. No other work, files, or delegation.' No approvals, retries, direct CLI workers or edits. Stop on denial. On wake report marker and answer."
    session = None
    try:
        launch = call(
            "agent",
            "launch",
            "--surface",
            "chat",
            "--worktree",
            f"path:{cwd}",
            "--agent",
            AGENTS[source],
            "--model",
            coordinator["model"],
            *(
                []
                if coordinator["effort"] == "default"
                else ["--effort", coordinator["effort"]]
            ),
            "--prompt",
            prompt,
        )
        session = launch["outcome"]["sessionId"]
        if launch["outcome"]["kind"] != "structured":
            return "unverified", f"unexpected launch surface, reconcile {session}"
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            time.sleep(4)
            chat = call("agent", "read", session, "--limit", "60")
            if chat["agent"] != AGENTS[source]:
                return "fail", "wrong coordinator"
            result = receipt(chat, tag, a * b, worker)
            if isinstance(result, tuple):
                return result
            if result:
                dispatch = result["dispatchId"]
                actual = call("orchestration", "worker-show", "--dispatch", dispatch)
                workers = call(
                    "orchestration", "worker-list", "--run", actual["runId"]
                )["workers"]
                if (
                    len(workers) != 1
                    or workers[0]["dispatchId"] != dispatch
                    or workers[0].get("agent") != AGENTS[target] + "/" + worker["model"]
                ):
                    return "unverified", f"cannot confirm unique worker for {dispatch}"
                if (
                    actual["state"] != "succeeded"
                    or actual["taskId"] != result["taskId"]
                    or actual["settings"]["configured"] != worker
                    or actual.get("waitingOnHuman") in ("yes", True)
                    or actual["workspace"] != launch["worktreeId"]
                    or actual["terminal"].upper() not in str(chat["entries"]).upper()
                ):
                    return "fail", "unmatched runtime receipt"
                level = (
                    "admitted"
                    if "runtime" in result["workerSettings"]
                    else "configured"
                )
                return (
                    "pass",
                    f"{dispatch} worker_done + wake (worker model {level}, coordinator model requested)",
                )
    except (
        OSError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        subprocess.TimeoutExpired,
    ):
        pass
    return "unverified", f"reconcile session {session or 'unknown'} before retry"
