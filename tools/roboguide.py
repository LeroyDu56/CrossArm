# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""Drive a ROBOGUIDE virtual robot from this machine: load, run and read back, without the pendant.

The channels the virtual controller offers, all local:
  FTP (port 21, anonymous)   STOR NAME.LS loads a program (550: refused, reason in ERRALL.LS), DELE removes it;
                             PRGSTATE.DG: the tasks, their state and line
  HTTP (the robot's page)    /md/NUMREG.VA, /md/POSREG.VA, /md/ERRALL.LS: registers and the error log
  KAREL through HTTP         /KAREL/ca_web?op=...: tools/ca_web.kl, compiled (ktrans) and loaded by this module, runs
                             programs (RUN_TASK), continues and aborts them, RESET (KCL from inside the controller),
                             reads and sets registers and ports (the 'web' channel)
  COM (FRRobot.FRCRobot)     the same through FANUC's Robot Server (PowerShell): only when ROBOGUIDE's licence has it
                             (the 'com' channel)
The web server refuses KCL commands that change anything (/KCL/, /KCLDO/: HOST-238 Protected KCL command), hence
the KAREL program. The channel is chosen once: the web one when CA_WEB answers (or can be loaded), else COM when it
connects; CROSSARM_RG_CHANNEL=web|com forces one.

Running needs the virtual pendant switched OFF ("TP is enabled" otherwise). Each run starts with a RESET: a motion
alarm left by an earlier run holds the robot in error, and every later program would pause on its first move. Use
it on a simulator: the same channels on a real robot would move it.

    python tools/roboguide.py load  tests/fixtures/probes/waits/*.LS
    python tools/roboguide.py run   WAITTIME [timeout_s]
    python tools/roboguide.py numreg 1 2 41
    python tools/roboguide.py zero   1 2 41
    python tools/roboguide.py set    190=12 191=1.5    numeric registers (web channel)
    python tools/roboguide.py delete WAITTIME
    python tools/roboguide.py channel          which channel, CA_WEB loaded when missing
    python tools/roboguide.py tasks            the tasks (PRGSTATE.DG)
"""

import ftplib
import html
import io
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

# The first virtual robot started takes the usual ports; another one gets its own (seen in netstat:
# web 9001, FTP 9125...). The COM interface reaches the first one only: keep one cell open.
HOST = os.environ.get("CROSSARM_RG_HOST", "127.0.0.1")
WEB = f"http://{HOST}:{os.environ.get('CROSSARM_RG_WEB', '9000')}"
FTP_PORT = int(os.environ.get("CROSSARM_RG_FTP", "21"))
CHANNEL = os.environ.get("CROSSARM_RG_CHANNEL", "").lower()  # '' = chosen once (web first)
HELPER = "CA_WEB"
HELPER_SOURCE = Path(__file__).with_name("ca_web.kl")
HELPER_VERSION = "CA_WEB 5"  # what op=version answers: a CA_WEB answering otherwise is loaded again
HELPER_TIMEOUT = 20  # s: every op answers at once (none waits on the robot)
_KEYS = ("s", "k", "n", "m", "t", "x", "y", "z", "w", "p", "r", "c")
PORTS = {"DI": 1, "DO": 2, "F": 35}  # KAREL port types (the COM interface numbers them alike)
RUNNING, PAUSED, ABORTED = 0, 1, 2  # task status, as GET_TSK_INFO and the COM interface give it


def _ftp() -> ftplib.FTP:
    ftp = ftplib.FTP()
    ftp.connect(HOST, FTP_PORT, timeout=30)
    ftp.login()
    return ftp


def load(path: Path) -> str:
    """'' when the controller accepted the program, else its reason (from the error log)."""
    ftp = _ftp()
    try:
        ftp.storbinary(f"STOR {path.name}", io.BytesIO(path.read_bytes()))
        return ""
    except ftplib.error_perm as exc:
        if "in use" in str(exc):
            if same_as_loaded(path):
                return ""  # selected on the pendant, so it cannot be replaced: but it is this very program
            release(path.stem)  # selected on the pendant: select another one, then replace it
            ftp.delete(f"{path.stem.lower()}.tp")
            ftp.storbinary(f"STOR {path.name}", io.BytesIO(path.read_bytes()))
            return ""
        if "during load" not in str(exc):
            return str(exc)  # not a refusal of the program: the error log would name an older one
        log = page("md/ERRALL.LS")
        where = re.search(r"ASBN-009 on line (\d+), column (\d+)\s*\"\s*(ASBN-\d+ [^\"]*?)\s*\"", log)
        return f"{exc}: {where[3]} at line {where[1]}, column {where[2]}" if where else str(exc)
    finally:
        ftp.quit()


NEUTRAL = "GETDATA"  # a system program every controller has: selected instead of one to replace

_RELEASE = r"""
$r = New-Object -ComObject FRRobot.FRCRobot
$r.ConnectEx("{host}", $false, 10, 1)
$r.Tasks | Where-Object {{ $_.Name -eq "{name}" -and $_.Status -ne 2 }} | ForEach-Object {{ $_.Abort() }}
if ($r.Programs.Selected -eq "{name}") {{ $r.Programs.Selected = "{neutral}" }}
"released"
"""


def release(name: str) -> None:
    """A program selected on the pendant cannot be deleted or replaced: abort it if it is paused, and select
    another one instead (COM). The web channel runs programs as tasks without selecting them: abort the task."""
    if channel() == "web":
        try:
            found = task(name)
            if found is not None and found[0] != ABORTED:
                abort(name)
        except OSError:
            pass
        return
    script = _RELEASE.format(host=HOST, name=name.upper(), neutral=NEUTRAL)
    subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True, timeout=60,
                   check=False)  # fmt: skip


def select(name: str = NEUTRAL) -> None:
    """Select a program on the pendant: the one run last stays selected, and cannot be deleted (MEMO-068), even
    when Programs.Selected reads empty. The web channel selects nothing (RUN_TASK): nothing to do."""
    if channel() == "web":
        return
    script = (f'$r = New-Object -ComObject FRRobot.FRCRobot\n$r.ConnectEx("{HOST}", $false, 10, 1)\n'
              f'$r.Programs.Selected = "{name.upper()}"\n"selected"\n')  # fmt: skip
    subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True, timeout=60,
                   check=False)  # fmt: skip


# -- the channel that runs programs: CA_WEB through the web server, or the COM interface -----------------------------

_chosen: str | None = None
_why_not: dict[str, str] = {}


def channel() -> str:
    """'web' or 'com', chosen once per process: CROSSARM_RG_CHANNEL, else the web channel when CA_WEB answers or can be
    loaded, else COM when it connects. OSError (both reasons) when neither works."""
    global _chosen
    if _chosen is None:
        if CHANNEL in ("web", "com"):
            _chosen = CHANNEL
        elif not (why := helper_ready()):
            _chosen = "web"
        else:
            _why_not["web"] = why
            com = com_connects()
            if com:
                _why_not["com"] = com
                raise OSError(f"no channel to run programs: web: {why}; COM: {com}")
            _chosen = "com"
    return _chosen


def channel_note() -> str:
    """One line on the channel in use, and why the other is not."""
    name = channel()
    if name == "web":
        return f"programs run through {HELPER} (KAREL, robot web server)"
    return f"programs run through FANUC's COM interface ({HELPER}: {_why_not.get('web', 'not tried')})"


def com_connects() -> str:
    """'' when FANUC's COM interface connects, else its refusal (licence: 'The Robot Server run-time license is
    not valid.')."""
    script = ('try { $r = New-Object -ComObject FRRobot.FRCRobot\n'
              f'$r.ConnectEx("{HOST}", $false, 10, 1); "ok" }} catch {{ "error`t" + $_.Exception.Message }}\n')  # fmt: skip
    try:
        done = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True,
                              timeout=60, check=False)  # fmt: skip
    except (OSError, subprocess.TimeoutExpired) as exc:
        return str(exc)
    answer = (done.stdout.strip().splitlines() or [done.stderr.strip() or "no answer"])[-1]
    return "" if answer == "ok" else answer.split("\t")[-1]


class WebDown(OSError):
    """The robot's web server does not answer (as opposed to CA_WEB answering wrong)."""


class HelperAborted(OSError):
    """CA_WEB answered nothing: an error of global severity (ABORT.G: VARS-024, ROUT-04x...) in a program it had just
    started aborted every task, CA_WEB with it, while it answered (measured: the karel probe's error cases)."""


_READS = ("state", "sample", "getr", "getsr", "getpr", "getio", "getsim", "curpos", "version")  # asked again


def web(op: str, **values: object) -> tuple[int, list[str]]:
    """Call CA_WEB: (status, lines it wrote). Every variable is given (a KAREL variable keeps its value between
    calls). OSError when the web server does not answer or CA_WEB does not run; HelperAborted when CA_WEB was aborted
    while it answered (a read is asked once more first)."""
    try:
        return _web(op, values)
    except HelperAborted:
        if op not in _READS:
            raise
        time.sleep(0.2)
        return _web(op, values)


def _web(op: str, values: dict[str, object]) -> tuple[int, list[str]]:
    query = {key: "" for key in _KEYS} | {key: str(value) for key, value in values.items()}
    url = f"{WEB}/KAREL/ca_web?" + urllib.parse.urlencode({"op": op, **query}, quote_via=urllib.parse.quote)
    try:
        with urllib.request.urlopen(url, timeout=HELPER_TIMEOUT) as response:
            body = response.read().decode("utf-8", "replace")
    except TimeoutError as exc:
        raise WebDown(f"the robot's web server gave no answer to {HELPER} {op} in {HELPER_TIMEOUT} s: if it stays "
                      "silent (also on /md/ pages), restart the controller in ROBOGUIDE") from exc  # fmt: skip
    except OSError as exc:  # refused, reset: nothing answers on the port
        raise WebDown(f"the robot's web server at {WEB} does not answer: {exc}") from exc
    lines = [line.rstrip() for line in body.splitlines() if line.strip()]
    if not lines:
        raise HelperAborted(f"{HELPER} {op}: empty answer (aborted while it answered)")
    if not lines[-1].startswith(f"end {op} "):
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", body)).strip()
        raise OSError(f"{HELPER} {op}: {text[:200] or 'empty answer'}")
    return int(lines[-1].split()[-1]), lines[:-1]


def helper_ready() -> str:
    """'' when CA_WEB answers with this version; else loads it (compiled by ktrans for the robot's version) and says
    why it could not."""
    try:
        if HELPER_VERSION in web("version")[1]:
            return ""
    except WebDown as exc:
        return str(exc)
    except OSError:
        pass  # CA_WEB missing, or one that does not run: loaded (again)
    try:
        return _load_helper()
    except OSError as exc:
        return f"{HELPER} not loaded: {exc}"


def _load_helper() -> str:
    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root / "src"))
    from crossarm.fanuc.ktrans import find_ktrans, installed_versions

    ktrans = find_ktrans()
    if ktrans is None:
        return "ktrans.exe not found (installed with ROBOGUIDE): CA_WEB cannot be compiled"
    found = re.search(r"\$VERSION:\s*V(\d+)\.(\d\d)", page("md/VERSION.DG"))
    versions = installed_versions(ktrans)
    wanted = [v for v in versions if found and v.startswith(f"V{found[1]}.{found[2]}-")] or versions[-1:]
    if not wanted:
        return f"no WinOLPC version next to {ktrans}"
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        (work / "ca_web.kl").write_bytes(HELPER_SOURCE.read_bytes())
        done = subprocess.run([str(ktrans), "ca_web.kl", "ca_web.pc", "/ver", wanted[0]], cwd=work,
                              capture_output=True, text=True, errors="replace", timeout=60, check=False)  # fmt: skip
        pc = work / "ca_web.pc"
        if "Translation successful" not in done.stdout or not pc.is_file():
            return f"ktrans refused tools/ca_web.kl: {done.stdout[-300:]}"
        ftp = _ftp()
        try:
            for name in ("ca_web.pc", "ca_web.vr"):  # the program first: its variables are in use while it is there
                try:
                    ftp.delete(name)
                except ftplib.error_perm:
                    pass
            ftp.storbinary("STOR ca_web.pc", io.BytesIO(pc.read_bytes()))
        finally:
            ftp.quit()
    return "" if HELPER_VERSION in web("version")[1] else f"{HELPER} loaded but does not answer {HELPER_VERSION}"


def tasks() -> dict[str, tuple[str, int, str]]:
    """The controller's tasks from PRGSTATE.DG (FTP): {name: ('RUNNING'|'PAUSED'|'ABORTED'..., line, routine)}."""
    ftp = _ftp()
    data = io.BytesIO()
    try:
        ftp.retrbinary("RETR prgstate.dg", data.write)
    finally:
        ftp.quit()
    return parse_tasks(data.getvalue().decode("utf-8", "replace"))


def parse_tasks(text: str) -> dict[str, tuple[str, int, str]]:
    section = text.split("TASK STATES:", 1)[-1].split("PROGRAM STATES:", 1)[0]
    found = {}
    for line in section.splitlines():
        if match := re.match(r"\s*\d+\s+(\S+) (\w+) @\s*(\d+) in (\S+) of \S+", line):
            found[match[1]] = (match[2], int(match[3]), match[4])
        elif match := re.match(r"\s*\d+\s+(\S+) status = (\w+)", line):
            found[match[1]] = (match[2], 0, "")
    return found


def task(name: str) -> tuple[int, int, str] | None:
    """(status, line, routine) of a program's task, None when it never ran. Never asked of CA_WEB itself: a KAREL
    program reading its own task (or the system tasks) hung it, and the web server with it (measured)."""
    if name.upper() == HELPER:
        raise ValueError(f"{HELPER} does not read its own task")
    status, lines = web("state", s=name.upper())
    return parse_task(lines[-1] if lines and not status else "")


def parse_task(line: str) -> tuple[int, int, str] | None:
    """CA_WEB's 'task NAME status line routine' (or 'task NAME none code'): (status, line, routine)."""
    fields = line.split()
    if len(fields) < 4 or fields[0] != "task" or fields[2] == "none":
        return None
    return int(fields[2]), int(fields[3]), fields[4] if len(fields) > 4 else ""


def start(name: str) -> int:
    """Run a program from its first line (RUN_TASK, motion group 1): 0, or the controller's status."""
    try:
        return web("run", s=name.upper())[0]
    except HelperAborted:
        return 0  # started: its own global error aborted CA_WEB (the error log says it, as for any run)


def cont(name: str) -> int:
    try:
        return web("cont", s=name.upper())[0]
    except HelperAborted:
        return 0  # continued: same as start()


def abort(name: str) -> int:
    return web("abort", s=name.upper())[0]


def reset() -> int:
    """RESET, as the pendant's key does (KCL from inside the controller): alarms cleared. The KCL answers before the
    controller has left its error state: a run asked at once can be refused (INTP-105 MCTL-003 system is in error
    status, measured once in some fifty runs), hence the wait."""
    status = web("kcl", s="RESET")[0]
    time.sleep(0.5)
    return status


def abort_all() -> list[str]:
    """Abort every task running or paused that is a program of the robot (not CA_WEB, not the system's): their
    names."""
    import load_all

    programs = load_all.robot_programs() - {HELPER}
    names = [n for n, (state, _, _) in tasks().items() if n in programs and state in ("RUNNING", "PAUSED")]
    for name in names:
        abort(name)
    return names


def set_register(number: int, value: float) -> int:
    whole = float(value).is_integer() and abs(value) < 2**31
    return web("setr", n=number, k="i" if whole else "r", s=int(value) if whole else repr(float(value)))[0]


def set_port(kind: str, number: int, on: bool, simulate: bool = False) -> int:
    """An output, a flag (kind 'DO', 'F') ON or OFF; an input ('DI') simulated with that value."""
    op = "sim" if simulate or kind == "DI" else "setio"
    return web(op, t=PORTS[kind], n=number, s=int(on))[0]


def unsimulate(number: int) -> int:
    return web("unsim", t=PORTS["DI"], n=number)[0]


def watch(name: str, timeout: float, step=None, ports: tuple[str, int, int] | None = None, stop_on_pause: bool = True,
          ended_ms: float = 0, first_s: float = 0, period_ms: float = 0) -> str:  # fmt: skip
    """Run a program (RESET first) and sample, through CA_WEB, the flange in the world frame (CURPOS), its task and
    `ports` (kind, first, last) until it ends: one HTTP call per sample (the COM samplers read faster: a rule
    switching an input on a position reacts one call later). `step(ms, pose, status, ports)` is called on each
    sample (pose x, y, z, w, p, r; status -1 before the task exists; ports {number: value}) and may switch inputs
    (set_port). The run ends when the task has been aborted for `ended_ms` (after `first_s` seconds), on a pause
    (`stop_on_pause`), or at `timeout`: 'done', 'paused at line N', 'timeout', or 'refused: ...'.
    `period_ms`: at least that long between two samples. Measured: CA_WEB called back to back slows the virtual
    controller's own clock (WAIT 1.00(sec) lasted 1.37 s of the PC's, a KAREL CALL + WAIT 3.00 4.07 s; 0.95 s and
    3.33 s with 100 ms between calls): a probe timing the controller samples more slowly."""
    reset()
    refused = start(name)
    if refused:
        return f"refused: RUN_TASK status {refused}"
    began, ended = time.monotonic(), None
    kind, first, last = ports or ("DO", 0, 0)
    asked = 0.0
    while (elapsed := time.monotonic() - began) < timeout:
        if (wait := asked + period_ms / 1000 - time.monotonic()) > 0:
            time.sleep(wait)
            elapsed = time.monotonic() - began
        asked = time.monotonic()
        _, lines = web("sample", s=name.upper(), t=PORTS[kind], n=first, m=last)
        pose = next((tuple(float(v) for v in line.split()[1:7]) for line in lines if line.startswith("POS")), ())
        found = next((parse_task(line) for line in lines if line.startswith("task ")), None)
        values = {int(line.split()[1]): int(line.split()[2]) for line in lines if line.startswith("IO ")}
        status = -1 if found is None else found[0]
        if step is not None and pose:
            step(elapsed * 1000, pose, status, values)
        if status == PAUSED and stop_on_pause:
            return f"paused at line {found[1]}"
        if status == ABORTED and elapsed >= first_s:
            ended = elapsed if ended is None else ended
            if elapsed - ended >= ended_ms / 1000:
                return "done"
        else:
            ended = None
    return "timeout"


def curpos() -> tuple[float, ...]:
    """The flange (x, y, z, w, p, r) in the world frame: CA_WEB's CURPOS, whose frames stay identity (measured)."""
    _, lines = web("curpos")
    for line in lines:
        if line.startswith("POS"):
            return tuple(float(v) for v in line.split()[1:7])
    raise OSError(f"{HELPER} curpos: no position")


TOUCH = "CA_TCH"  # PR[k]=LPOS in the frames of the point touched up


def touch_up(program: str, number: int) -> str:
    """The robot's position recorded into P[number] of a TP program, in that point's own user frame and tool, as
    SHIFT+TOUCHUP does: a TP program CA_TCH selects them and writes LPOS into the last position register (put back
    after), then CA_WEB copies it into the point. 'recorded', or why not."""
    import run_all

    found = re.search(rf"P\[{number}(?::[^\]]*)?\]\s*\{{\s*GP1:\s*UF\s*:\s*(\d+),\s*UT\s*:\s*(\d+)",
                      page(f"md/{program.upper()}.LS"))  # fmt: skip
    if not found:
        return f"not recorded: no P[{number}] in {program}"
    scratch = run_all._count("md/POSREG.VA")
    _, kept = web("getpr", n=scratch, m=scratch)
    body = [f"UFRAME_NUM={found[1]}", f"UTOOL_NUM={found[2]}", f"PR[{scratch}]=LPOS"]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / f"{TOUCH}.LS"
        path.write_text(run_all._ls(TOUCH, body, ""), "ascii")
        why = load(path)
    status = why or run(TOUCH, 30)
    release(TOUCH)
    delete(TOUCH)
    if status != "done":
        return f"not recorded: {TOUCH} {status}"
    recorded = web("touchup", s=program.upper(), n=number, m=scratch)[0]
    if kept and (back := run_all.parse_web_lines("PR", kept)) and back[0].split("\t")[2] != "False":
        run_all._put_back_registers(back)
    return "recorded" if recorded == 0 else f"not recorded: status {recorded}"


def same_as_loaded(path: Path) -> bool:
    """Whether the robot holds this program already, instruction for instruction."""
    try:
        stored = page(f"md/{path.stem.upper()}.LS")
    except OSError:
        return False

    def body(text: str) -> list[str]:
        section = text.split("/MN", 1)[-1].split("/POS", 1)[0]
        return [line.strip() for line in section.splitlines() if line.strip()]

    # Compared as the controller stores it, but for the names it gives its own frames: UTOOL[1:Eoat1].
    unnamed = [re.sub(r"(UTOOL|UFRAME)\[(\d+):[^\]]*\]", r"\1[\2]", line) for line in body(stored)]
    return unnamed == body(path.read_bytes().decode("ascii", "replace"))


def delete(name: str) -> None:
    ftp = _ftp()
    try:
        ftp.delete(f"{name.lower()}.tp")
    finally:
        ftp.quit()


def page(path: str) -> str:
    """A file of the robot's web server, out of the HTML page it is served in."""
    with urllib.request.urlopen(f"{WEB}/{path}", timeout=30) as response:
        text = response.read().decode("utf-8", "replace")
    found = re.search(r"<XMP>(.*?)</XMP>", text, re.DOTALL | re.IGNORECASE) or re.search(r"<PRE>(.*?)</PRE>", text, re.DOTALL | re.IGNORECASE)
    return html.unescape(found.group(1)) if found else re.sub(r"<[^>]*>", "", text)


def numreg() -> dict[int, float]:
    values = {}
    for match in re.finditer(r"^\s*\[(\d+)\] = (-?[\d.eE+-]+)", page("md/NUMREG.VA"), re.MULTILINE):
        values[int(match[1])] = float(match[2])
    return values


_RUN = r"""
$r = New-Object -ComObject FRRobot.FRCRobot
$r.ConnectEx("{host}", $false, 10, 1)
$r.KCL("RESET", $true)
$r.Programs.Item("{name}").Run()
$resumes = {resumes}
$end = (Get-Date).AddSeconds({timeout})
Start-Sleep -Milliseconds 200
while ((Get-Date) -lt $end) {{
  $task = @($r.Tasks | Where-Object {{ $_.Name -eq "{name}" }})[0]
  if ($task -eq $null -or $task.Status -eq 0) {{ Start-Sleep -Milliseconds 200; continue }}
  if ($task.Status -eq 2) {{ "done"; exit 0 }}
  if ($resumes -gt 0) {{ $resumes -= 1; $task.Continue(); Start-Sleep -Milliseconds 300; continue }}
  "paused at line " + $task.CurLine; exit 0
}}
"timeout"
"""


_ZERO = r"""
$r = New-Object -ComObject FRRobot.FRCRobot
$r.ConnectEx("{host}", $false, 10, 1)
foreach ($n in @({numbers})) {{ $r.RegNumerics.Item($n).Value.RegLong = 0 }}
"zeroed"
"""
_SET = r"""
$r = New-Object -ComObject FRRobot.FRCRobot
$r.ConnectEx("{host}", $false, 10, 1)
{assignments}
"set"
"""


def set_registers(values: dict[int, int]) -> str:
    """Integer values into numeric registers, before a run that reads them."""
    if channel() == "web":
        refused = [f"R[{n}] {status}" for n, v in values.items() if (status := set_register(n, int(v)))]
        return f"not set: {', '.join(refused)}" if refused else "set"
    assignments = "\n".join(f"$r.RegNumerics.Item({n}).Value.RegLong = {int(v)}" for n, v in values.items())
    script = _SET.format(host=HOST, assignments=assignments)
    result = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True,
                            timeout=60, check=False)  # fmt: skip
    return (result.stdout.strip().splitlines() or [result.stderr.strip()])[-1]


def model() -> str:
    """The robot of the virtual cell, as the controller names it ($SCR_GRP[1].$ROBOT_ID, e.g. 'M-20iD/25')."""
    found = re.search(r"\$SCR_GRP\[1\]\.\$ROBOT_ID\s+Access:\s*\w+:\s*STRING\[\d+\]\s*=\s*'([^']*)'",
                      page("md/SYSVARS.VA"))  # fmt: skip
    return found[1].strip() if found else "unknown FANUC robot"


def zero(numbers: list[int]) -> str:
    """Set registers to 0 before a run, so that what a run leaves cannot be an earlier run's."""
    if channel() == "web":
        refused = [f"R[{n}] {status}" for n in numbers if (status := set_register(n, 0))]
        return f"not zeroed: {', '.join(refused)}" if refused else "zeroed"
    script = _ZERO.format(host=HOST, numbers=",".join(str(n) for n in numbers))
    result = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True,
                            timeout=60, check=False)  # fmt: skip
    return (result.stdout.strip().splitlines() or [result.stderr.strip()])[-1]


def run(name: str, timeout: float = 120, resumes: int = 0) -> str:
    """Run a loaded program and wait for it to end: 'done', 'paused at line N', 'timeout', or the refusal.

    `resumes`: how many pauses to continue from, for a program that pauses on purpose (SETUP_FRAMES
    starts with one). A pause past those is reported: an alarm pauses a program too.
    """
    before = _alarms()
    started = time.time()
    if channel() == "web":
        status = _run_web(name.upper(), timeout, resumes)
    else:
        script = _RUN.format(host=HOST, name=name.upper(), timeout=timeout, resumes=resumes)
        result = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True,
                                timeout=timeout + 60, check=False)  # fmt: skip
        status = (result.stdout.strip().splitlines() or [result.stderr.strip()])[-1]
    if status.startswith("refused: RUN_TASK"):
        newest = sorted((after := _alarms() or set()) - (before or set()))
        return status + (f" ({' '.join(newest[-1].split(chr(34))[1:3]).strip()})" if newest else "")
    # A run the controller refuses (another task holds the robot: INTP-105, PROG-040) ends the task at once,
    # which reads as done: the error log says otherwise.
    after = _alarms()
    for line in after - before if before is not None and after is not None else ():
        if "Run request failed" in line and f"({name.upper()}," in line:
            return "refused: " + " ".join(line.split('"')[2:4]).strip()
    # An error stopping the program (INTP-323 Value overflow...) ends the task too: in it, or in a program it
    # calls. Dated from the run on: the log can show an earlier run's alarm late.
    for line in after - before if before is not None and after is not None and status == "done" else ():
        stamp = re.search(r"(\d\d-[A-Z]{3}-\d\d \d\d:\d\d:\d\d)", line)
        if "INTP-" in line and "ABORT" in line and stamp and _logged_at(stamp[1]) >= started - 2:
            return "aborted: " + " ".join(line.split('"')[1:3]).split("ABORT")[0].strip()
    return status


def _run_web(name: str, timeout: float, resumes: int) -> str:
    """run() through CA_WEB: RESET, RUN_TASK, then the task's status every 0.2 s (as the COM script does)."""
    reset()
    refused = start(name)
    if refused:
        return f"refused: RUN_TASK status {refused}"
    end = time.monotonic() + timeout
    time.sleep(0.2)
    while time.monotonic() < end:
        found = task(name)
        if found is None or found[0] == RUNNING:
            time.sleep(0.2)
            continue
        if found[0] == ABORTED:
            return "done"
        if resumes > 0:
            resumes -= 1
            cont(name)
            time.sleep(0.3)
            continue
        return f"paused at line {found[1]}"
    return "timeout"


def _logged_at(stamp: str) -> float:
    """An error log time ('02-OCT-26 14:26:08', the PC's clock on a virtual robot) as time.time() gives it."""
    return time.mktime(time.strptime(stamp.title(), "%d-%b-%y %H:%M:%S"))


def _alarms() -> set[str] | None:
    """The entries of the controller's error log, each with its time; None when it cannot be read."""
    try:
        return {line.split('"', 1)[-1] for line in page("md/ERRALL.LS").splitlines()[2:] if line.strip()}
    except OSError:
        return None


def main() -> int:
    if len(sys.argv) < 3 and not (len(sys.argv) == 2 and sys.argv[1] in ("numreg", "channel", "tasks")):
        print(__doc__)
        return 2
    command, args = sys.argv[1], sys.argv[2:]
    if command == "channel":
        print(f"{channel()}: {channel_note()}")
    elif command == "tasks":
        for name, (state, line, routine) in tasks().items():
            print(f"{name}: {state}" + (f" at line {line} of {routine}" if routine else ""))
    elif command == "load":
        for path in args:
            reason = load(Path(path))
            print(f"{Path(path).name}: {reason or 'loaded'}")
    elif command == "run":
        began = time.monotonic()
        print(f"{args[0]}: {run(args[0], float(args[1]) if len(args) > 1 else 120)} "
              f"after {time.monotonic() - began:.1f} s")  # fmt: skip
    elif command == "numreg":
        values = numreg()
        for number in [int(a) for a in args] or sorted(values):
            print(f"R[{number}] = {values.get(number)}")
    elif command == "zero":
        print(zero([int(a) for a in args]))
    elif command == "set":
        for item in args:
            number, _, value = item.partition("=")
            print(f"R[{number}] = {value}: status {set_register(int(number), float(value))}")
    elif command == "delete":
        for name in args:
            delete(name)
            print(f"{name}: deleted")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
