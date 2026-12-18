# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""Run a long development command in the background, and follow it step by step.

    python tools/bg.py start TAG -- python tools/probe_all.py --summary data
    python tools/probe_all.py --bg TAG data        the same, from the tool itself (probe_all, load_all, run_all, check)
    python tools/bg.py wait TAG [seconds]          wait until it ends, at most `seconds` (default 100): the summary,
                                                   or "running for N min, step: ..." when it has not ended yet
    python tools/bg.py list                        every tag of local/logs/ and where it is

Three files per tag in local/logs/ (written over by the next run of the same tag):
  TAG.log    everything the command prints
  TAG.etape  one line per step, with its time: the start (process id, command), then each step the tool gives
             (`bg.step("...")`: nothing happens when the tool does not run in the background), then the end
  TAG.done   written when the command ends: its exit code, how long it took, the last lines it printed
A command that died without writing TAG.done (the PC restarted, it was killed) is said so by `wait`.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGS = Path(os.environ.get("CROSSARM_LOGS") or ROOT / "local" / "logs")  # another folder: for the tests
ENV_TAG = "CROSSARM_TAG"
_TAG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,40}")
SUMMARY_LINES = 12


def files(tag: str) -> tuple[Path, Path, Path]:
    """(TAG.log, TAG.etape, TAG.done) in local/logs/."""
    return LOGS / f"{tag}.log", LOGS / f"{tag}.etape", LOGS / f"{tag}.done"


def step(text: str) -> None:
    """Note a step of the running command in TAG.etape, when it runs in the background (else nothing)."""
    tag = os.environ.get(ENV_TAG)
    if not tag:
        return
    with files(tag)[1].open("a", encoding="utf-8") as out:
        out.write(f"{time.strftime('%H:%M:%S')} {text.splitlines()[0] if text else ''}\n")


# Logs the tools write in local/logs/ themselves (check.py: one per step; probe_all.py --summary): a tag of that name
# would write its TAG.log over theirs.
RESERVED = {"pytest", "ruff", "snapshot", "real", "probe_all", "cell_photo"}


def _check_tag(tag: str) -> str:
    if not _TAG.fullmatch(tag):
        raise SystemExit(f"tag {tag!r}: letters, digits, '_', '.', '-' only (41 at most)")
    if tag.lower() in RESERVED:
        raise SystemExit(f"tag {tag!r}: local/logs/{tag}.log is written by the tools themselves; take another tag")
    return tag


def spawn(tag: str, command: list[str]) -> str:
    """Start `command` in the background under `tag`: returns what to tell the user."""
    _check_tag(tag)
    LOGS.mkdir(parents=True, exist_ok=True)
    log, etape, done = files(tag)
    if etape.exists() and not done.exists() and _alive(_pid(etape)):
        raise SystemExit(f"{tag} is still running (python tools/bg.py wait {tag})")
    for path in (log, etape, done):
        path.unlink(missing_ok=True)
    etape.write_text(f"{time.strftime('%H:%M:%S')} start {time.time():.0f}: {' '.join(command)}\n", "utf-8")
    flags = 0
    if os.name == "nt":
        # A console of its own, never shown (the PowerShell the tools start inherits it), in a process group of
        # its own; out of the caller's job when the job allows it, so that it outlives the shell that started it.
        flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    child = [sys.executable, str(Path(__file__).resolve()), "_child", tag, "--", *command]
    kwargs = {"cwd": ROOT, "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    try:
        process = subprocess.Popen(child, creationflags=flags | getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0), **kwargs)
    except OSError:  # the job does not allow breaking away
        process = subprocess.Popen(child, creationflags=flags, **kwargs)
    return f"started {tag} (process {process.pid}); follow it: python tools/bg.py wait {tag}"


def detach(argv: list[str], script: str) -> bool:
    """For a tool given `--bg TAG`: start itself again in the background, without it, and say so. False when not."""
    if "--bg" not in argv:
        return False
    at = argv.index("--bg")
    if at + 1 >= len(argv):
        raise SystemExit("--bg TAG: a tag is needed")
    tag = argv[at + 1]
    print(spawn(tag, [sys.executable, str(Path(script).resolve()), *argv[:at], *argv[at + 2 :]]))
    return True


def _child(tag: str, command: list[str]) -> int:
    """What runs in the background: the command, its output in TAG.log, TAG.done at the end."""
    log, etape, done = files(tag)
    with etape.open("a", encoding="utf-8") as out:
        out.write(f"{time.strftime('%H:%M:%S')} pid {os.getpid()}\n")
    env = {**os.environ, ENV_TAG: tag, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
    start = time.monotonic()
    with log.open("w", encoding="utf-8") as out:
        try:
            code = subprocess.run(command, cwd=ROOT, stdout=out, stderr=subprocess.STDOUT, env=env, check=False).returncode
        except OSError as exc:
            out.write(f"could not start {command[0]}: {exc}\n")
            code = 127
    seconds = time.monotonic() - start
    lines = [line for line in log.read_text("utf-8", "replace").splitlines() if line.strip()]
    with etape.open("a", encoding="utf-8") as out:
        out.write(f"{time.strftime('%H:%M:%S')} end, exit {code}\n")
    done.write_text(f"exit {code} after {_duration(seconds)}\n" + "".join(f"{line}\n" for line in lines[-SUMMARY_LINES:]), "utf-8")
    return code


def _duration(seconds: float) -> str:
    return f"{seconds:.0f} s" if seconds < 120 else f"{seconds / 60:.1f} min"


def _pid(etape: Path) -> int:
    found = re.search(r"^\S+ pid (\d+)$", etape.read_text("utf-8", "replace"), re.MULTILINE) if etape.exists() else None
    return int(found[1]) if found else 0


def _alive(pid: int) -> bool:
    """Whether a process runs (on Windows without os.kill, which would end it)."""
    if pid <= 0:
        return False
    if os.name != "nt":
        try:
            os.kill(pid, 0)
        except OSError:
            return False
        return True
    import ctypes

    kernel = ctypes.windll.kernel32
    handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    try:
        code = ctypes.c_ulong()
        return bool(kernel.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == 259  # STILL_ACTIVE
    finally:
        kernel.CloseHandle(handle)


def status(tag: str) -> tuple[str, str]:
    """(state, text): 'done' and the summary, 'running' and where it is, 'dead' or 'unknown' and why."""
    log, etape, done = files(_check_tag(tag))
    if done.exists():
        return "done", done.read_text("utf-8", "replace").rstrip()
    if not etape.exists():
        return "unknown", f"no task {tag} in {LOGS} (python tools/bg.py list)"
    lines = etape.read_text("utf-8", "replace").splitlines()
    started = re.search(r"start (\d+):", lines[0]) if lines else None
    minutes = (time.time() - int(started[1])) / 60 if started else 0.0
    steps = [line for line in lines[1:] if not re.match(r"^\S+ pid \d+$", line)]
    where = steps[-1] if steps else (lines[0] if lines else "")
    pid = _pid(etape)
    if pid and not _alive(pid):
        return "dead", f"{tag} stopped without an end after {minutes:.0f} min (killed?); last step: {where}; see {log}"
    if not pid and minutes > 1:
        return "dead", f"{tag} never started its command; see {etape}"
    return "running", f"{tag} running for {minutes:.0f} min, step: {where}"


def wait(tag: str, seconds: float) -> tuple[str, str]:
    """status(), once the task has ended or after `seconds`."""
    end = time.monotonic() + seconds
    state, text = status(tag)
    while state == "running" and time.monotonic() < end:
        time.sleep(min(2.0, max(0.1, end - time.monotonic())))
        state, text = status(tag)
    return state, text


def tags() -> list[str]:
    return sorted(path.stem for path in LOGS.glob("*.etape"))


def main(argv: list[str]) -> int:
    if len(argv) >= 2 and argv[0] == "_child" and "--" in argv:
        return _child(argv[1], argv[argv.index("--") + 1 :])
    if len(argv) >= 4 and argv[0] == "start" and argv[2] == "--":
        print(spawn(argv[1], argv[3:]))
        return 0
    if len(argv) in (2, 3) and argv[0] == "wait":
        state, text = wait(argv[1], float(argv[2]) if len(argv) == 3 else 100)
        print(text)
        if state == "done":
            return 0 if text.startswith("exit 0 ") else 1
        return 3 if state == "running" else 2
    if argv == ["list"]:
        for tag in tags():
            print(f"{tag:16s} " + status(tag)[1].splitlines()[0])
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
