# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""Run a whole CrossArm conversion on a ROBOGUIDE virtual robot, the way a cell starts it, and say where it stops.

After `load_all.py` has shown that every program loads, this runs them: the conversion is loaded (no read-back),
then a small program CA_RUN sets a reduced speed override, calls SETUP_FRAMES (its PAUSE is continued, as the
integrator does) and calls the main program. The run is followed until it ends, or stops:
  done        the main program came back (CA_RUN ends on a PAUSE of its own: that pause is the end)
  aborted     the task ended without coming back: an ABORT the program runs (RAPID stopping), or an error
  stopped     an error paused or aborted it: program, line, instruction, and the error the robot logged
  waiting     it stayed on one instruction (a WAIT on something nobody sets) longer than --stall seconds
  cycling     still running at --timeout (a production cycle runs for ever): where it was, which programs ran
  restarting  back on the same PAUSE again and again: the cycle restarts the top program (ExitCycle), which is
              CA_RUN here, so SETUP_FRAMES and its PAUSE come round each cycle
A WAIT on digital inputs (WAIT DI[n]=ON, WAIT (DI[a]=ON AND DI[b]=OFF)) is answered by simulating those inputs,
as the cell's sensors would, and said; a PAUSE written in a program is continued, and said.

    CROSSARM_RG_WEB=80 python tools/run_all.py crossarm_<name> [--main MAIN,X(1)] [--set R2=10 F1=ON DI8=ON]...
                                               [--override 30] [--timeout 300] [--stall 15] [--no-setup]
                                               [--no-preflight] [--bg TAG]

--set gives what the other tasks or the cell would have set before the cycle (registers, flags, inputs); several
--set runs the cycle once per scenario (`--set R2=10 --set R2=20`). Everything the runs change is put back at the
end: numeric, string and position registers, tool and user frames, flags and outputs the programs write, inputs
simulated; every program loaded is deleted. Exit code 0 when every run ends ('done' or 'cycling'), 1 otherwise,
2 when the robot does not answer or the cell is not ready (tools/cells.py preflight, which also deletes at the end
what is not the cell's: --no-preflight, not). --bg TAG: in the background (python tools/bg.py wait TAG).
A simulator only: the same channels on a real robot would move it.
"""

import base64
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bg
import cells
import load_all
import roboguide

WRAPPER = "CA_RUN"
OVERRIDE_RESET = "CA_OVR"  # sets the speed override back at the end: OVERRIDE=n% stays after the run
_WAIT_DI = re.compile(r"\bDI\[(\d+)(?::[^\]]*)?\]=(ON|OFF)")
_WRITES = re.compile(r"\b(DO|F)\[(\d+)(?::[^\]]*)?\]=")


@dataclass
class Program:
    """What the supervisor needs to know of a loaded program: its instructions by line number."""

    name: str
    lines: dict[int, str] = field(default_factory=dict)


def read_program(path: Path) -> Program:
    text = path.read_bytes().decode("ascii", "replace")
    section = text.split("/MN", 1)[-1].split("/POS", 1)[0]
    program = Program(path.stem.upper())
    for match in re.finditer(r"^\s*(\d+):\s*(.*?)\s*;\s*$", section, re.MULTILINE):
        program.lines[int(match[1])] = match[2]
    return program


def input_waits(programs: list[Program]) -> dict[str, list[tuple[int, bool]]]:
    """{'PROG|line': [(input, value)]} for each WAIT on digital inputs only (with AND): what to simulate when the
    run stays on it. A WAIT with OR, or on anything else (an output, a register), is left alone: said as waiting."""
    found = {}
    for program in programs:
        for number, line in program.lines.items():
            if not line.startswith("WAIT") or "TIMEOUT" in line or " OR " in line:
                continue
            terms = _WAIT_DI.findall(line)
            rest = _WAIT_DI.sub("", line.removeprefix("WAIT")).replace("AND", "")
            if terms and not re.sub(r"[\s()]", "", rest):
                found[f"{program.name}|{number}"] = [(int(n), value == "ON") for n, value in terms]
    return found


def pauses(programs: list[Program]) -> set[str]:
    """'PROG|line' of each PAUSE instruction: the operator's continue, given by the run."""
    return {f"{p.name}|{n}" for p in programs for n, line in p.lines.items() if line == "PAUSE"}


def written_io(programs: list[Program]) -> dict[str, set[int]]:
    """The outputs and flags the programs set, to put back as they were: {'DO': {...}, 'F': {...}}."""
    found: dict[str, set[int]] = {"DO": set(), "F": set()}
    for program in programs:
        for line in program.lines.values():
            for kind, number in _WRITES.findall(line):
                found[kind].add(int(number))
    return found


HOME = "J1=     0.000 deg,\tJ2=     0.000 deg,\tJ3=     0.000 deg,\n\tJ4=     0.000 deg,\tJ5=   -90.000 deg,\tJ6=     0.000 deg"


def wrapper(main: str, setup: bool, override: int, home: bool = True) -> str:
    """The .LS of the program that starts the cycle: reduced speed, a joint move to a home position (all axes at
    0 but the wrist pointing down: every run starts from the same place, as a cell starts from home, not from where
    the last run stopped), frames, then the main program."""
    moves = ["UFRAME_NUM=0", "UTOOL_NUM=1", "J P[1] 100% FINE"] if home else []
    body = [f"OVERRIDE={override}%", *moves, *(["CALL SETUP_FRAMES"] if setup else []), f"CALL {main.upper()}", "PAUSE"]
    pos = ("P[1]{\n   GP1:\n\tUF : 0, UT : 1,\t\n\t" + HOME + "\n};\n") if home else ""
    return _ls(WRAPPER, body, pos)


def override_reset(percent: int = 100) -> str:
    """The .LS of the program run at the end: the OVERRIDE instruction of CA_RUN changes the controller's general
    override for good (measured: the probes run 2.7 times slower after a run at 30 %), and it cannot be read
    beforehand (VARS-034 on $MCR.$GENOVERRIDE), so it is set back to 100 %, the override the probes are timed at."""
    return _ls(OVERRIDE_RESET, [f"OVERRIDE={percent}%"], "", group="*")


def set_override_back() -> bool:
    """Load CA_OVR, run it, delete it: whether the override is back to 100 %."""
    with tempfile.TemporaryDirectory() as scratch:
        path = Path(scratch) / f"{OVERRIDE_RESET}.LS"
        path.write_text(override_reset(), "ascii")
        ran = not load_all._Log().load(path) and roboguide.run(OVERRIDE_RESET, 30) == "done"
    load_all.remove([OVERRIDE_RESET])
    return ran


def _ls(name: str, body: list[str], pos: str, group: str = "1") -> str:
    lines = "\n".join(f"{i:4d}:  {line} ;" for i, line in enumerate(body, 1))
    return (f"/PROG  {name}\n/ATTR\nOWNER\t\t= MNEDITOR;\nCOMMENT\t\t= \"CrossArm run\";\nPROG_SIZE\t= 0;\n"
            "FILE_NAME\t= ;\nVERSION\t\t= 0;\nLINE_COUNT\t= " + str(len(body)) + ";\nMEMORY_SIZE\t= 0;\n"
            "PROTECT\t\t= READ_WRITE;\nTCD:  STACK_SIZE\t= 0,\n      TASK_PRIORITY\t= 50,\n      TIME_SLICE\t= 0,\n"
            "      BUSY_LAMP_OFF\t= 0,\n      ABORT_REQUEST\t= 0,\n      PAUSE_REQUEST\t= 0;\n"
            f"DEFAULT_GROUP\t= {group},*,*,*,*;\nCONTROL_CODE\t= 00000000 00000000;\n/MN\n" + lines + "\n/POS\n" + pos + "/END\n")  # fmt: skip


def presets(text: str) -> list[tuple[str, int, str]]:
    """'R2=10 F1=ON DI8=ON' -> [('R', 2, '10'), ('F', 1, 'ON'), ('DI', 8, 'ON')]."""
    found = []
    for item in text.replace(",", " ").split():
        match = re.fullmatch(r"(R|F|DI|DO)\[?(\d+)\]?=(-?[\d.]+|ON|OFF)", item.upper())
        if not match:
            raise ValueError(f"--set {item}: expected R<n>=<value>, F<n>=ON|OFF, DI<n>=ON|OFF or DO<n>=ON|OFF")
        found.append((match[1], int(match[2]), match[3]))
    return found


_INITIAL = re.compile(r"^\| R\[(\d+)\] \|[^|\n]*\|[^|\n]*\| RAPID \w+ initial value (-?[\d.]+(?:[eE][-+]?\d+)?):", re.MULTILINE)


def initial_values(folders: list[Path]) -> list[tuple[str, int, str]]:
    """The registers the report asks the integrator to set on the controller (RAPID initial values), as --set
    items: what commissioning does before the first cycle."""
    found: dict[int, str] = {}
    for folder in folders:
        for report in [folder / "crossarm_report.md", *folder.glob("*/crossarm_report.md")]:
            if report.exists():
                for number, value in _INITIAL.findall(report.read_text("utf-8")):
                    found[int(number)] = value
    return [("R", n, v) for n, v in sorted(found.items())]


def classify(error: str) -> str:
    """What kind of stop an error is, by its code: the robot of the cell cannot do it (expected: a different robot
    from the ABB one, points theoretical), the cell lacks an I/O the program uses (configuration), or the program
    itself (to look at)."""
    code = error.split()[0] if error else ""
    reach = ("not reachable", "limit error", "out of range", "singularity")
    if code in ("MOTN-017", "MOTN-018", "MOTN-023", "MOTN-063") or any(w in error.lower() for w in reach):
        return "robot reach or axis limit (expected on another robot)"
    if code == "MOTN-056":
        return "speed held to the robot's limits (warning, the run goes on)"
    if "PRIO-" in error or "Group I/O port" in error or "not assigned" in error.lower():
        return "I/O not configured on the cell"
    return "program (to look at)"


_COM = '$r = New-Object -ComObject FRRobot.FRCRobot\n$r.ConnectEx("{host}", $false, 10, 1)\n'
_IOTYPE = "function IoT($t) {{ foreach ($x in $r.IOTypes) {{ if ($x.Type -eq $t) {{ return $x }} }} }}\n"

_SNAPSHOT = _COM + _IOTYPE + r"""
for ($n = 1; $n -le $r.RegNumerics.Count; $n++) {{ $v = $r.RegNumerics.Item($n).Value
  "R`t$n`t$($v.Type)`t$($v.RegLong)`t$($v.RegFloat.ToString('R'))" }}
for ($n = 1; $n -le $r.RegStrings.Count; $n++) {{
  "SR`t$n`t" + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes([string]$r.RegStrings.Item($n).Value.Value)) }}
function Pos($kind, $n, $item) {{ $g = $item.Group(1); $x = $g.Formats(2)
  "$kind`t$n`t$($g.IsInitialized)`t$($x.X.ToString('R'))`t$($x.Y.ToString('R'))`t$($x.Z.ToString('R'))`t$($x.W.ToString('R'))`t$($x.P.ToString('R'))`t$($x.R.ToString('R'))`t$($x.Config.Text)" }}
for ($n = 1; $n -le $r.RegPositions.Count; $n++) {{ Pos "PR" $n $r.RegPositions.Item($n) }}
for ($n = 1; $n -le $r.ToolFrames.Count; $n++) {{ Pos "UT" $n $r.ToolFrames.Item($n) }}
for ($n = 1; $n -le $r.UserFrames.Count; $n++) {{ Pos "UF" $n $r.UserFrames.Item($n) }}
$do = IoT 2; foreach ($n in @({outputs})) {{ "DO`t$n`t$($do.Signals.Item($n).Value)" }}
$fl = IoT 35; foreach ($n in @({flags})) {{ "F`t$n`t$($fl.Signals.Item($n).Value)" }}
"end"
"""


def ud1_files() -> set[str]:
    """The files of UD1:, where the KAREL file routines (CA_FILE) write."""
    ftp = roboguide._ftp()
    try:
        ftp.cwd("ud1:")
        return {n for n in ftp.nlst() if n.strip(".")}
    finally:
        ftp.quit()


def remove_ud1(names: set[str]) -> None:
    ftp = roboguide._ftp()
    try:
        ftp.cwd("ud1:")
        for name in sorted(names):
            ftp.delete(name)
    finally:
        ftp.quit()


def _powershell(script: str, timeout: float = 120) -> list[str]:
    """Run a PowerShell script (from a file: a restore is longer than a command line) and give its output lines."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "crossarm_run.ps1"
        path.write_text(script, "utf-8-sig")
        result = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(path)],
                                capture_output=True, text=True, timeout=timeout, check=False)  # fmt: skip
    if result.returncode or not result.stdout.strip():
        raise OSError(result.stderr.strip()[-400:] or "no answer from the robot (COM)")
    return result.stdout.strip().splitlines()


def snapshot(io: dict[str, set[int]]) -> list[str]:
    """What the run may change, as the robot has it now: lines `restore` puts back."""
    script = _SNAPSHOT.format(host=roboguide.HOST, outputs=",".join(map(str, sorted(io["DO"]))) or "",
                              flags=",".join(map(str, sorted(io["F"]))) or "")  # fmt: skip
    lines = _powershell(script, timeout=300)
    if lines[-1] != "end":
        raise OSError("snapshot cut short: " + lines[-1])
    return lines[:-1]


def restore_script(lines: list[str], simulated: set[int]) -> str:
    """PowerShell that puts the snapshot back (and leaves no input simulated)."""
    out = [_COM.format(host=roboguide.HOST), _IOTYPE.replace("{{", "{").replace("}}", "}")]
    out.append("$do = IoT 2; $fl = IoT 35; $di = IoT 1")
    for line in lines:
        kind, n, *rest = line.split("\t")
        if kind == "R":
            target = "RegLong" if rest[0] == "16" else "RegFloat"
            value = rest[1] if target == "RegLong" else rest[2]
            out.append(f"$v = $r.RegNumerics.Item({n}).Value; $v.{target} = {value}")
        elif kind == "SR":
            text = base64.b64decode(rest[0]).decode("utf-8").replace("'", "''")
            out.append(f"$r.RegStrings.Item({n}).Value.Value = '{text}'")
        elif kind in ("PR", "UT", "UF"):
            items = {"PR": "RegPositions", "UT": "ToolFrames", "UF": "UserFrames"}[kind]
            if rest[0] != "True":
                continue  # never set: a run that sets it leaves it set (no way back through COM)
            x, y, z, w, p, r = rest[1:7]
            out.append(f"$i = $r.{items}.Item({n}); $x = $i.Group(1).Formats(2); $x.X = {x}; $x.Y = {y}; "
                       f"$x.Z = {z}; $x.W = {w}; $x.P = {p}; $x.R = {r}; $x.Config.Text = '{rest[7]}'; $i.Update()")  # fmt: skip
        elif kind in ("DO", "F"):
            out.append(f"${'do' if kind == 'DO' else 'fl'}.Signals.Item({n}).Value = ${rest[0].lower()}")
    for n in sorted(simulated):
        out.append(f"$s = $di.Signals.Item({n}); $s.Value = $false; $s.Simulate = $false")
    out.append('"restored"')
    return "\n".join(out)


_RUN = _COM + r"""
function IoT($t) {{ foreach ($x in $r.IOTypes) {{ if ($x.Type -eq $t) {{ return $x }} }} }}
$di = IoT 1; $do = IoT 2; $fl = IoT 35
$waits = @{{ {waits} }}
$pauses = @{{ {pauses} }}
$moves = @{{ {moves} }}
$r.KCL("RESET", $true) | Out-Null
{presets}
$r.Programs.Item("{wrapper}").Run()
$inner = ""; $tries = 0; $start = Get-Date; $end = $start.AddSeconds({timeout}); $key = ""; $since = Get-Date; $seen = @()
Start-Sleep -Milliseconds 300
$outcome = "cycling"
while ((Get-Date) -lt $end) {{
  $task = @($r.Tasks | Where-Object {{ $_.Name -eq "{wrapper}" }})[0]
  if ($task -eq $null) {{ Start-Sleep -Milliseconds 250; continue }}
  if ($task.Status -eq 2) {{ $outcome = "aborted`t$inner"; break }}
  if ($task.Status -ne 0 -and $task.CurRoutine -eq "{wrapper}" -and $task.CurLine -ge {end}) {{ $outcome = "done"; break }}
  $now = "$($task.CurRoutine)|$($task.CurLine)"
  if ($seen -notcontains $task.CurRoutine) {{ $seen += $task.CurRoutine }}
  if ($now -ne $key) {{ $key = $now; $since = Get-Date; $tries = 0 }}
  if ($task.CurRoutine -ne "{wrapper}") {{ $inner = $now }}
  if ($task.Status -ne 0) {{
    $before = "$($task.CurRoutine)|$($task.CurLine - 1)"  # a PAUSE leaves the cursor on the next line
    if (($pauses.ContainsKey($now) -or $pauses.ContainsKey($before)) -and $tries -lt 20) {{
      $tries += 1
      if ($tries -gt 2) {{ $r.KCL("RESET", $true) | Out-Null }}  # measured: an alarm left over holds the continue
      "continued`t$now"; $task.Continue(); Start-Sleep -Milliseconds 400; continue
    }}
    if ($pauses.ContainsKey($now) -or $pauses.ContainsKey($before)) {{ $outcome = "restarting`t$now"; break }}
    $outcome = "stopped`t$now"; break
  }}
  $limit = if ($moves.ContainsKey($now)) {{ 8 * {stall} }} else {{ {stall} }}  # a long move at low speed takes time
  if (((Get-Date) - $since).TotalSeconds -ge $limit) {{
    if ($waits.ContainsKey($now)) {{
      foreach ($w in $waits[$now].Split(";")) {{ $n, $v = $w.Split("="); $s = $di.Signals.Item([int]$n); $s.Simulate = $true
        $s.Value = ($v -eq "1"); "input`tDI[$n]=$(if ($v -eq '1') {{ 'ON' }} else {{ 'OFF' }})`t$now" }}
      $since = Get-Date; continue
    }}
    $outcome = "waiting`t$now"; break
  }}
  Start-Sleep -Milliseconds 250
}}
$task = @($r.Tasks | Where-Object {{ $_.Name -eq "{wrapper}" }})[0]
$where = if ($task -ne $null) {{ "$($task.CurRoutine)|$($task.CurLine)" }} else {{ "" }}
"last`t$inner"
if ($outcome -eq "cycling") {{ $outcome = "cycling`t$where" }}
# Twice: an ExitCycle (CA_EXITCYCLE, a task of its own) restarts CA_RUN a moment after it is aborted.
foreach ($pass in 1..2) {{
  $r.Tasks | Where-Object {{ $_.Status -ne 2 }} | ForEach-Object {{ try {{ $_.Abort() }} catch {{}} }}
  Start-Sleep -Milliseconds 1500
}}
"seen`t" + ($seen -join ",")
"elapsed`t" + [int]((Get-Date) - $start).TotalSeconds
$outcome
"""


@dataclass
class Outcome:
    state: str  # done, stopped, waiting, cycling, failed
    where: str = ""  # PROG|line
    seen: list[str] = field(default_factory=list)
    inputs: list[str] = field(default_factory=list)  # DI[n]=True at PROG|line
    continued: int = 0
    seconds: int = 0
    errors: list[str] = field(default_factory=list)
    last: str = ""  # PROG|line last seen in a program of the conversion


def parse_run(lines: list[str]) -> Outcome:
    outcome = Outcome("failed")
    for line in lines:
        kind, *rest = line.split("\t")
        if kind == "continued":
            outcome.continued += 1
        elif kind == "input":
            outcome.inputs.append(f"{rest[0]} at {rest[1]}")
        elif kind == "seen":
            outcome.seen = [s for s in rest[0].split(",") if s] if rest else []
        elif kind == "last":
            outcome.last = rest[0] if rest else ""
        elif kind == "elapsed":
            outcome.seconds = int(rest[0])
        elif kind in ("done", "aborted", "stopped", "waiting", "cycling", "restarting"):
            outcome.state, outcome.where = kind, rest[0] if rest else ""
    return outcome


def _preset_lines(items: list[tuple[str, int, str]]) -> str:
    out = []
    for kind, n, value in items:
        if kind == "R":
            target = "RegLong" if re.fullmatch(r"-?\d+", value) else "RegFloat"
            out.append(f"$v = $r.RegNumerics.Item({n}).Value; $v.{target} = {value}")
        elif kind == "DI":
            out.append(f"$s = $di.Signals.Item({n}); $s.Simulate = $true; $s.Value = ${str(value == 'ON').lower()}")
        else:
            out.append(f"${'do' if kind == 'DO' else 'fl'}.Signals.Item({n}).Value = ${str(value == 'ON').lower()}")
    return "\n".join(out)


def run(programs: list[Program], items: list[tuple[str, int, str]], timeout: float, stall: float,
        end: int) -> Outcome:  # fmt: skip
    """One run of CA_RUN (loaded), `end` the line of its closing PAUSE."""
    waits = input_waits(programs)
    table = "; ".join(f"'{k}' = '{';'.join(f'{n}={int(v)}' for n, v in terms)}'" for k, terms in waits.items())
    script = _RUN.format(host=roboguide.HOST, wrapper=WRAPPER, timeout=timeout, stall=stall, waits=table, end=end,
                         pauses="; ".join(f"'{k}' = 1" for k in sorted(pauses(programs))),
                         moves="; ".join(f"'{p.name}|{n}' = 1" for p in programs for n, line in p.lines.items()
                                         if re.match(r"[JLCA] |WAIT +[\d.]+\(sec\)", line)) + f"; '{WRAPPER}|4' = 1",
                         presets=_preset_lines(items))  # fmt: skip
    before = roboguide._alarms()
    started = time.time()
    outcome = parse_run(_powershell(script, timeout=timeout + 120))
    time.sleep(0.5)
    after = roboguide._alarms()
    for line in sorted(after - before) if before is not None and after is not None else ():
        stamp = re.search(r"(\d\d-[A-Z]{3}-\d\d \d\d:\d\d:\d\d)", line)
        if stamp and roboguide._logged_at(stamp[1]) < started - 2:
            continue
        text = " ".join(line.split('"')[1:3]).strip()
        if text and "R E S E T" not in text and not text.startswith(("SYST-", "TPIF-", "PROG-")) or "Run request" in text:
            outcome.errors.append(text)
    return outcome


def describe(outcome: Outcome, by_name: dict[str, Program]) -> str:
    where = outcome.last if outcome.where.startswith(WRAPPER + "|") and outcome.last else outcome.where
    prog, _, line = where.partition("|")
    instruction = by_name[prog].lines.get(int(line), "") if prog in by_name and line.isdigit() else ""
    if outcome.state == "stopped" and instruction == "ABORT":
        outcome.state = "aborted"  # caught while the task ends on it
    where = f" at {prog} line {line}" + (f" `{instruction}`" if instruction else "") if prog else ""
    text = f"{outcome.state}{where} after {outcome.seconds} s; {len(outcome.seen)} programs ran"
    if outcome.continued:
        text += f"; {outcome.continued} PAUSE continued"
    if outcome.inputs:
        text += f"; inputs simulated: {', '.join(outcome.inputs[:8])}{' ...' if len(outcome.inputs) > 8 else ''}"
    for error in dict.fromkeys(outcome.errors):
        text += f"\n    {error}  [{classify(error)}]"
    return text


def main(argv: list[str]) -> int:
    def option(name: str, default: str) -> str:
        return argv[argv.index(name) + 1] if name in argv else default

    if bg.detach(argv, __file__):
        return 0
    takes = {"--main", "--set", "--override", "--timeout", "--stall"}
    folders = [Path(a) for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or argv[i - 1] not in takes)]
    if not folders or not all(f.is_dir() for f in folders):
        print(__doc__)
        return 2
    mains = re.findall(r"[A-Z][A-Z0-9_]*(?:\([^)]*\))?", option("--main", "MAIN").upper())  # NAME or NAME(1,2)
    scenarios = [presets(argv[i + 1]) for i, a in enumerate(argv) if a == "--set"] or [[]]
    override, timeout, stall = int(option("--override", "30")), float(option("--timeout", "300")), float(option("--stall", "15"))
    if timeout > 600:
        print("--timeout: 600 s at most per run")
        return 2
    todo = load_all.plan(folders)
    programs = [read_program(p) for p in todo.programs]
    by_name = {p.name: p for p in programs}
    if any(m.split("(")[0] not in by_name for m in mains):
        unknown = [m for m in mains if m.split("(")[0] not in by_name]
        print(f"no program {', '.join(unknown)} in {', '.join(map(str, folders))}")
        return 2
    initial = [] if "--no-initial" in argv else initial_values(folders)
    runs = [(m, items) for m in mains for items in scenarios]
    setup = "--no-setup" not in argv and "SETUP_FRAMES" in by_name
    io = written_io(programs)
    io["DO"] |= {n for items in scenarios for kind, n, _ in items if kind == "DO"}
    io["F"] |= {n for items in scenarios for kind, n, _ in items if kind == "F"}
    check = None if "--no-preflight" in argv else cells.preflight(rg=True, rs=False, registers=False)
    if check and not check.ok("roboguide"):
        print("\n".join(check.lines()))
        return 2
    try:
        robot = roboguide.model()
        before = load_all.robot_programs()
        files_before = ud1_files()
        bg.step("photo of the registers")
        saved = snapshot(io)
    except OSError as exc:
        print(f"robot not answering at {roboguide.WEB} / FTP {roboguide.HOST}:{roboguide.FTP_PORT}: {exc}")
        return 2
    print(f"robot {robot}: {len(before)} programs; {len(todo.files)} to load, run {', '.join(mains)}"
          f"{' after SETUP_FRAMES' if setup else ''} at {override} % override; {len(initial)} registers set to their RAPID initial value")  # fmt: skip
    scratch = Path(folders[0]) / f"{WRAPPER}.LS"
    names = sorted({p.stem.upper() for p in todo.files} | {WRAPPER, OVERRIDE_RESET})
    simulated = {n for items in scenarios for kind, n, _ in items if kind == "DI"}
    results = []
    try:
        log = load_all._Log()
        bg.step(f"load {len(todo.files)} files")
        refused = [(p.name, why) for p in todo.files if (why := log.load(p))]
        for name, why in refused:
            print(f"  REFUSED {name}: {why}")
        for main, items in [] if refused else runs:
            text = wrapper(main, setup, override, "--no-home" not in argv)
            scratch.write_text(text, "ascii")
            end = int(re.search(r"LINE_COUNT\t= (\d+)", text)[1])
            why = log.load(scratch)
            if why:
                print(f"  REFUSED {WRAPPER}: {why}")
                break
            bg.step(f"run {main} {' '.join(f'{k}{n}={v}' for k, n, v in items)} ({len(results) + 1}/{len(runs)})")
            outcome = run(programs, initial + items, timeout, stall, end)
            roboguide.release(WRAPPER)
            if outcome.state == "stopped" and outcome.where == f"{WRAPPER}|4" and not outcome.last:
                # Measured: right after a run stopped on an axis limit, the next joint move home can stop on the
                # same limit once (MOTN-017); the RESET of a second start clears it.
                outcome = run(programs, initial + items, timeout, stall, end)
                roboguide.release(WRAPPER)
            simulated |= {int(i.split("[")[1].split("]")[0]) for i in outcome.inputs}
            if len(runs) > 1:  # each run from the registers and frames the cell had, not the last run's
                _powershell(restore_script(saved, simulated), timeout=300)
            results.append(outcome)
            label = " ".join(f"{k}{n}={v}" for k, n, v in items)
            print(f"  [{main}{' ' + label if label else ''}] {describe(outcome, by_name)}")
    finally:
        roboguide.release(WRAPPER)
        bg.step("restore")
        override_back = set_override_back()
        restored = _powershell(restore_script(saved, simulated), timeout=300)[-1]
        left = load_all.remove(names)
        scratch.unlink(missing_ok=True)
        written = ud1_files() - files_before
        remove_ud1(written)  # what the runs wrote (CA_FILE): the cell keeps nothing of them
    if check:
        for line in cells.restore(check.photo):
            print(f"  {line}")
    after = load_all.robot_programs()
    for name in left:
        print(f"  not deleted: {name}")
    if not override_back:
        print(f"  speed override NOT set back to 100 % ({OVERRIDE_RESET} did not run): set it on the pendant")
    print(f"{len(results)} run(s); registers, frames and I/O {restored}{'; override 100 %' if override_back else ''}; robot back to {len(after)} programs"
          + (f"; files written and deleted: {', '.join(sorted(written))}" if written else ""))
    return 0 if results and all(o.state in ("done", "aborted", "cycling", "restarting") for o in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
