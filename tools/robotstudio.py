# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""Run RAPID probe modules on a RobotStudio virtual controller, and read what they write.

RobotWare 7 and 8 (OmniCore) let a PC program read the controller through ABB's PC SDK, but loading
and starting programs needs write access, which the controller gives only to its control stations
(the pendant, RobotStudio). So the controller does it itself: tools/CrossArmServer.mod, loaded once in
T_ROB1 of the station, waits for requests in HOME:/crossarm/, loads the module named there with
Load \\Dynamic, calls its routine by name and unloads it.

HOME: of a virtual controller is a folder of this PC: requests and results go through the file
system. The folder is asked from the controller once (CROSSARM_RS_HOME gives it instead).

The bridge: an HTTP add-in of RobotStudio (http://127.0.0.1:58080, CROSSARM_RS_BRIDGE), when the
station has it, watches and drives the server from inside RobotStudio. Measured on RobotWare 8.1: its
own load / program pointer / start / stop pages ask the PC SDK for write access and are refused like
any PC (C0048409 "Functionality currently not enabled"), but RobotStudio's simulation Play is not:
it sets the program pointer to main and starts. So, with the bridge:
  - the server is started when it is not running (no "PP to Main, Play" by hand);
  - an error that stops the server (an error no handler takes, a Write of more than 80 characters)
    is read in the controller's event log (only the events after the request) and said, and the
    server is started again, the module of the failed request unloaded with it (the program pointer
    set to main unloads what Load \\Dynamic loaded): the next probe runs, nobody needs to step in;
  - a request with no answer by its timeout stops and starts the server the same way.
Without the bridge, the server must be running already (started by hand), as before.

A probe written to be run by hand ends with Stop, which would stop the server too: the copy sent
to the server has its Stop instructions turned into remarks. The station is never saved.

    python tools/robotstudio.py home
    python tools/robotstudio.py state                          (the bridge: station, program pointer, server)
    python tools/robotstudio.py run tests/fixtures/probes/pose/PoseProbe.mod Probe [timeout_s]
    python tools/robotstudio.py selftest                       (errors on purpose: each one recovered)
"""

import html
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

BRIDGE = os.environ.get("CROSSARM_RS_BRIDGE", "http://127.0.0.1:58080")
SERVER = "CrossArmServer"
TASK = "T_ROB1"

_HOME = r"""
$bin = @("C:\Program Files (x86)\ABB\RobotStudio *\Bin-net48", "C:\Program Files (x86)\ABB\RobotStudio *\Bin") |
  ForEach-Object { Resolve-Path $_ -ErrorAction SilentlyContinue } | Select-Object -First 1
Add-Type -Path (Join-Path $bin "ABB.Robotics.Controllers.PC.dll")
$s = New-Object ABB.Robotics.Controllers.Discovery.NetworkScanner
$s.Scan()
$found = @($s.Controllers | Where-Object { $_.IsVirtual -and (-not $env:CROSSARM_RS_SYSTEM -or $_.SystemName -eq $env:CROSSARM_RS_SYSTEM) })
if ($found.Count -eq 0) { "no virtual controller running"; exit 1 }
if ($found.Count -gt 1) { "several virtual controllers running (" + (($found | ForEach-Object { $_.SystemName }) -join ", ") + "): set CROSSARM_RS_SYSTEM"; exit 1 }
$info = $found[0]
$info.SystemName
$c = [ABB.Robotics.Controllers.ControllerFactory]::CreateFrom($info)
$c.Logon([ABB.Robotics.Controllers.UserInfo]::DefaultUser)
$c.FileSystem.RemoteDirectory
$c.Logoff(); $c.Dispose()
"""
_STATUS = _HOME.replace(
    "$c.FileSystem.RemoteDirectory",
    '"execution " + $c.Rapid.ExecutionStatus + ", " + $c.State\n'
    "$c.EventLog.GetCategory(0).Messages | Select-Object -First 4 | ForEach-Object { $_.Number.ToString() + ' ' + $_.Title }",
)
_STOP = re.compile(r"^(\s*)Stop;", re.MULTILINE | re.IGNORECASE)


# --- the bridge ------------------------------------------------------------------------------------------------------


def bridge(path: str, timeout: float = 30) -> object:
    """A page of the bridge, as JSON. OSError when the bridge does not answer, or answers an error."""
    try:
        with urllib.request.urlopen(BRIDGE + path, timeout=timeout) as response:
            text = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        found = re.search(r'"error"\s*:\s*"([^"\\]*)', body)
        raise OSError(f"bridge {path.split('?')[0]}: HTTP {exc.code} {found[1] if found else body[:120]}") from None
    except (OSError, TimeoutError) as exc:
        raise OSError(f"bridge not answering at {BRIDGE} ({exc})") from None
    try:
        return json.loads(text or "null")
    except json.JSONDecodeError:
        raise OSError(f"bridge {path}: not JSON: {text[:80]}") from None


def bridge_up() -> dict | None:
    """The bridge's /ping (station open, its name), None when it does not answer."""
    try:
        answer = bridge("/ping", timeout=5)
    except OSError:
        return None
    return answer if isinstance(answer, dict) and answer.get("status") == "ok" and "stationOpen" in answer else None


def state() -> dict:
    """The task's execution and program pointer (bridge): {'execution': 'Running', 'programPointer': {...}, ...}."""
    answer = bridge(f"/x/rapid/state?task={TASK}")
    return answer if isinstance(answer, dict) else {}


def server_running(found: dict) -> bool:
    """Whether the state read is CrossArmServer's loop running."""
    return found.get("execution") == "Running" and (found.get("programPointer") or {}).get("module") == SERVER


def modules() -> list[str]:
    """The modules of T_ROB1 (bridge)."""
    answer = bridge(f"/rapid/modules?task={TASK}")
    return [m.get("name", "") for m in answer if isinstance(m, dict)] if isinstance(answer, list) else []


def last_seq() -> int:
    """The sequence number of the controller's latest event (-1 when the log is empty)."""
    answer = bridge("/x/eventlog?count=1")
    messages = answer.get("messages", []) if isinstance(answer, dict) else []
    return int(messages[0].get("seq", -1)) if messages else -1


def events_since(seq: int, second: str, messages: list[dict] | None = None) -> list[dict]:
    """The events logged after event `seq`, oldest first. The log plays its history again when the controller
    starts, numbered anew and dated from that start: an event logged before the second `second` (HH:MM:SS, the
    PC's clock, which is the virtual controller's) is one of those, and left out."""
    if messages is None:
        answer = bridge(f"/x/eventlog?count=100&sinceSeq={seq}")
        messages = answer.get("messages", []) if isinstance(answer, dict) else []
    found = [m for m in messages if int(m.get("seq", -1)) > seq and str(m.get("time") or "")[:8] >= second]
    return sorted(found, key=lambda m: int(m.get("seq", -1)))


UNLOAD_WARNING = 704  # the server unloads the module named before loading it: "not loaded" each time, taken


def describe_events(events: list[dict]) -> str:
    """'194 Title: description; ...' of the errors among events, else of the warnings but the server's own unload
    warning ('' when none)."""
    out = []
    errors = [e for e in events if str(e.get("type")) == "Error"]
    warnings = [e for e in events if str(e.get("type")) == "Warning" and e.get("number") != UNLOAD_WARNING]
    for event in errors or warnings:
        body = str(event.get("body") or "")
        found = re.search(r"<Description>(.*?)</Description>", body, re.DOTALL)
        text = html.unescape(re.sub(r"<[^>]+>", " ", found[1] if found else "")) if found else ""
        text = re.sub(r"\s+", " ", text).strip()
        out.append(f"{event.get('number')} {event.get('title')}" + (f": {text[:160]}" if text else ""))
    return "; ".join(dict.fromkeys(out))


def start_server(timeout: float = 30) -> str:
    """Start CrossArmServer again through RobotStudio's simulation Play (it sets the program pointer to main, which
    also unloads what Load \\Dynamic loaded): '' once the server runs, else why."""
    try:
        if not any(SERVER.lower() == m.lower() for m in modules()):
            return f"{SERVER} is not in {TASK}: load tools/{SERVER}.mod there once (RAPID > Load Module)"
        sim = bridge("/simulation/status")
        if isinstance(sim, dict) and sim.get("state") == "Running":
            bridge("/simulation/stop")  # a simulation running with RAPID stopped: Play again does nothing
            end = time.monotonic() + 10
            while state().get("execution") == "Running" and time.monotonic() < end:
                time.sleep(0.3)
        bridge("/simulation/start")
        end = time.monotonic() + timeout
        found: dict = {}
        while time.monotonic() < end:
            found = state()
            if server_running(found):
                return ""
            time.sleep(0.3)
    except OSError as exc:
        return str(exc)
    pointer = found.get("programPointer") or {}
    return f"{SERVER} not running after a start: execution {found.get('execution')}, at {pointer.get('module')}.{pointer.get('routine')}"


# --- the server ------------------------------------------------------------------------------------------------------


def _controller() -> tuple[str, Path]:
    result = subprocess.run(["powershell", "-NoProfile", "-Command", _HOME], capture_output=True, text=True,
                            encoding="oem", errors="replace", timeout=120, check=False)  # fmt: skip
    lines = result.stdout.strip().splitlines()
    if result.returncode or len(lines) < 2 or not Path(lines[-1]).is_dir():
        raise RuntimeError(f"virtual controller not found: {(lines or [result.stderr.strip()])[-1]}")
    return lines[-2], Path(lines[-1])


def _bridge_controller() -> tuple[str, Path] | None:
    try:
        found = bridge("/controller/status", timeout=10)
    except OSError:
        return None
    if not isinstance(found, dict) or not found.get("systemPath"):
        return None
    folder = Path(found["systemPath"]) / "HOME"
    return (str(found.get("name", "")), folder) if folder.is_dir() else None


def home() -> Path:
    """HOME: of the running virtual controller, as a folder of this PC."""
    if given := os.environ.get("CROSSARM_RS_HOME"):
        return Path(given)
    found = _bridge_controller()
    return found[1] if found else _controller()[1]


def system() -> str:
    """The name of the running virtual controller's system (RobotStudio names it after the robot)."""
    found = _bridge_controller()
    return found[0] if found else _controller()[0]


def status() -> str:
    """The controller's execution state and its latest events: why a request got no answer."""
    result = subprocess.run(["powershell", "-NoProfile", "-Command", _STATUS], capture_output=True, text=True,
                            encoding="oem", errors="replace", timeout=120, check=False)  # fmt: skip
    return "; ".join(result.stdout.strip().splitlines()) or result.stderr.strip()


def served_copy(text: str) -> str:
    """The module as the server runs it: a Stop would stop the server, so it becomes a remark."""
    return _STOP.sub(r"\1! Stop; (taken out by CrossArm: run by the probe server)", text)


def _recover(queue: Path, routine: str, seq: int, second: str, why: str) -> str:
    """The server stopped (or did not answer): what the controller logged since the request, then the server started
    again, the request dropped."""
    try:
        logged = describe_events(events_since(seq, second))
    except OSError:
        logged = ""
    (queue / "request.txt").unlink(missing_ok=True)
    restarted = start_server()
    (queue / "done.txt").unlink(missing_ok=True)
    told = f"error in {routine}: {logged or why}"
    return told + ("; server started again" if not restarted else f"; server NOT started again: {restarted}")


def run(module: Path, routine: str, timeout: float = 120, folder: Path | None = None) -> str:
    """Have the server run `routine` of `module`: 'done', 'error N in routine' (the server's handler took it), 'error
    in routine: ...' (the server stopped, then started again by the bridge), or why nothing ran."""
    folder = folder or home()
    queue = folder / "crossarm"
    queue.mkdir(exist_ok=True)
    (queue / "done.txt").unlink(missing_ok=True)
    watched = bridge_up() is not None
    if watched and not server_running(state()):
        (queue / "request.txt").unlink(missing_ok=True)  # left by a server that stopped: it starts afresh
        why = start_server()
        if why:
            return f"server not running: {why}"
    if (queue / "request.txt").exists():
        return "server not running: an earlier request is still waiting (start CrossArmServer, PP to Main)"
    seq, second = (last_seq(), time.strftime("%H:%M:%S")) if watched else (-1, "")
    text = module.read_text(encoding="utf-8", errors="replace")
    (queue / module.name).write_text(served_copy(text), encoding="utf-8", newline="")
    request = queue / "request.tmp"
    request.write_text(f"{module.name}\r\n{routine}\r\n", encoding="ascii", newline="")
    request.replace(queue / "request.txt")  # whole, or not at all: the server polls for it
    end = time.monotonic() + timeout
    looked = time.monotonic()
    while time.monotonic() < end:
        done = queue / "done.txt"
        if done.exists():
            answer = done.read_text(encoding="utf-8", errors="replace").strip()
            if answer:
                done.unlink()
                if answer != "done" and watched:
                    logged = describe_events(events_since(seq, second))
                    answer += f" ({logged})" if logged else ""
                return answer
        if watched and time.monotonic() - looked > 1.0:
            looked = time.monotonic()
            found = state()  # while the probe runs, the program pointer is in the probe's module
            if found.get("execution") != "Running" and not (queue / "done.txt").exists():
                time.sleep(0.5)  # the event log is written a moment after the stop
                return _recover(queue, routine, seq, second, f"execution {found.get('execution')}")
        time.sleep(0.2)
    if watched:
        return "timeout, " + _recover(queue, routine, seq, second, f"no answer in {timeout:.0f} s")
    if (queue / "request.txt").exists():
        (queue / "request.txt").unlink()
        return "server not running (start CrossArmServer in RobotStudio, PP to Main)"
    return f"timeout: {status()}"


# --- a check of the recovery -----------------------------------------------------------------------------------------

SELFTEST = {
    # A text constant of more than 80 characters: the module does not load, the server's handler says so (CheckRef).
    "CaSyntax": 'PROC Probe()\n        TPWrite "{long}";\n    ENDPROC',
    # A division by zero in the probe: an error no handler takes (40194), the server stops.
    "CaDivide": "VAR num k:=0;\n    PROC Probe()\n        k:=1/k;\n    ENDPROC",
    # Never ends: no answer by the timeout.
    "CaLoop": "PROC Probe()\n        WHILE TRUE DO\n            WaitTime 0.1;\n        ENDWHILE\n    ENDPROC",
    "CaGood": 'PROC Probe()\n        VAR iodev f;\n        Open "HOME:" \\File:="cagood.txt", f \\Write;\n'
    '        Write f, "ok";\n        Close f;\n    ENDPROC',
}


def selftest() -> int:
    """Errors on purpose, one after the other, with no one stepping in: each is said, the next request runs."""
    if bridge_up() is None:
        print(f"no bridge at {BRIDGE}: the recovery needs it")
        return 2
    folder = home()
    expected = {"CaSyntax": "error 1", "CaDivide": "error in Probe: ", "CaLoop": "timeout, error in Probe: no answer",
                "CaGood": "done"}
    failed = 0
    with tempfile.TemporaryDirectory() as scratch:
        for name, body in SELFTEST.items():
            path = Path(scratch) / f"{name}.mod"
            path.write_text(f"MODULE {name}\n    {body.replace('{long}', 'x' * 100)}\nENDMODULE\n", "utf-8")
            start = time.monotonic()
            answer = run(path, "Probe", 8 if name == "CaLoop" else 30, folder)
            ok = answer.startswith(expected[name]) and "NOT started again" not in answer
            failed += not ok
            print(f"{name:9s} {time.monotonic() - start:5.1f} s  {'ok  ' if ok else 'FAIL'} {answer[:150]}")
            (folder / "crossarm" / path.name).unlink(missing_ok=True)
    (folder / "cagood.txt").unlink(missing_ok=True)
    left = [m for m in modules() if m not in (SERVER, "BASE")]
    print(f"server running: {server_running(state())}; modules left in {TASK}: {', '.join(left) or 'none'}")
    return 1 if failed or left else 0


def main() -> int:
    if len(sys.argv) == 2 and sys.argv[1] == "home":
        print(home())
        return 0
    if len(sys.argv) == 2 and sys.argv[1] == "state":
        up = bridge_up()
        if not up:
            print(f"no bridge at {BRIDGE}")
            return 2
        found = state()
        pointer = found.get("programPointer") or {}
        print(f"station {up.get('stationName')}; {TASK}: {found.get('execution')} at {pointer.get('module')}."
              f"{pointer.get('routine')} line {pointer.get('row')}; modules {', '.join(modules())}; "
              f"server {'running' if server_running(found) else 'NOT running'}")  # fmt: skip
        return 0
    if len(sys.argv) == 2 and sys.argv[1] == "selftest":
        return selftest()
    if len(sys.argv) in (4, 5) and sys.argv[1] == "run":
        timeout = float(sys.argv[4]) if len(sys.argv) == 5 else 120
        answer = run(Path(sys.argv[2]), sys.argv[3], timeout)
        print(answer)
        return 0 if answer == "done" else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
