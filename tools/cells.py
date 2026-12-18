# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""Check the simulators before a run on them (preflight), and put them back as they were after it (restore).

    python tools/cells.py preflight [--rg] [--rs] [--no-registers]   both simulators when neither is named
    python tools/cells.py restore                                     back to what the last preflight saw
    python tools/cells.py clean                                       delete the programs the FANUC cell should not have

ROBOGUIDE (the FANUC cell): the robot answers on its web port (CROSSARM_RG_WEB) and is the R-1000iA/80F
(CROSSARM_RG_MODEL) with the options the probes need (R632 KAREL, R648 User Socket Msg, J624 Remote TCP, read in
VERSION.DG on the web server); a channel runs the programs and reads the registers (tools/roboguide.py: the KAREL
program CA_WEB through the web server, loaded when missing; else FANUC's COM interface when its licence allows); the
robot has no program but its own (GETDATA, REQMENU, SENDDATA, SENDEVNT, SENDSYSV, -BCKED*-) and CA_WEB. Then a
photo: the programs, the files of UD1:,
and (unless --no-registers) the numeric, string and position registers, tool and user frames, outputs and flags
(1 to CROSSARM_PHOTO_IO, 256 by default), in local/logs/cell_photo.json.
RobotStudio (the ABB station): the bridge answers (tools/robotstudio.py) with a station open, the controller started,
CrossArmServer in T_ROB1 and no module but it and BASE, the server running (the bridge starts it when it is not).

Each problem comes with what to do. restore deletes every program and UD1: file the photo does not have, puts back
every register, frame, output and flag that changed (a position register set during the run that was never set
before cannot be set back to unset: said), sets the speed override back to 100 % (programs ran), and leaves the
RobotStudio server running. probe_all, load_all and run_all call both (--no-preflight: not).
"""

from __future__ import annotations

import json
import math
import os
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import roboguide
import robotstudio

ROOT = Path(__file__).resolve().parent.parent
PHOTO = ROOT / "local" / "logs" / "cell_photo.json"
MODEL = os.environ.get("CROSSARM_RG_MODEL", "R-1000iA/80F")
OPTIONS = {"R632": "KAREL", "R648": "User Socket Msg", "J624": "Remote TCP"}
SYSTEM_PROGRAMS = {"GETDATA", "REQMENU", "SENDDATA", "SENDEVNT", "SENDSYSV", roboguide.HELPER}  # CA_WEB stays loaded
WEB_PORTS = ("80", "9000")  # the ports ROBOGUIDE has given this cell's web server
PHOTO_IO = int(os.environ.get("CROSSARM_PHOTO_IO", "256"))

_COM_CHECK = r"""
try {{
  $r = New-Object -ComObject FRRobot.FRCRobot
  $r.ConnectEx("{host}", $false, 10, 1)
  function IoT($t) {{ foreach ($x in $r.IOTypes) {{ if ($x.Type -eq $t) {{ return $x }} }} }}
  "ok`t$($r.RegNumerics.Count)`t$((IoT 2).Signals.Count)`t$((IoT 35).Signals.Count)"
}} catch {{ "error`t" + $_.Exception.Message }}
"""


@dataclass
class Report:
    """What preflight found: problems (each with what to do) and notes, per simulator, and the photo."""

    problems: dict[str, list[str]] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    photo: dict = field(default_factory=dict)

    def ok(self, simulator: str) -> bool:
        return not self.problems.get(simulator)

    def lines(self) -> list[str]:
        out = [f"preflight {name}: {'ok' if not found else 'NOT READY'}" for name, found in self.problems.items()]
        out += [f"  {name}: {problem}" for name, found in self.problems.items() for problem in found]
        return out + [f"  {note}" for note in self.notes]


def foreign(programs: set[str]) -> list[str]:
    """The programs that are not the controller's own."""
    return sorted(p for p in programs if p not in SYSTEM_PROGRAMS and not re.fullmatch(r"-BCKED\w*-", p))


def missing_options(version: str) -> list[str]:
    """The options the probes need that VERSION.DG does not list ('R648 User Socket Msg', ...)."""
    return [f"{code} {name}" for code, name in OPTIONS.items() if not re.search(rf"\b{code}\b", version)]


def _model_at(port: str) -> str | None:
    """The robot answering on a web port (None when nothing answers there)."""
    kept = roboguide.WEB
    roboguide.WEB = f"http://{roboguide.HOST}:{port}"
    try:
        return roboguide.model()
    except OSError:
        return None
    finally:
        roboguide.WEB = kept


def _ftp_answers() -> bool:
    try:
        roboguide._ftp().quit()
        return True
    except OSError:
        return False


def port_problem(port: str, found: str | None, elsewhere: dict[str, str | None]) -> str:
    """'' when the web port has the expected robot, else what is wrong and what to do."""
    if found == MODEL:
        return ""
    there = [p for p, model in elsewhere.items() if model == MODEL]
    seen = f"a {found} answers there" if found else "nothing answers there"
    if there:
        return f"web port {port}: {seen}; the {MODEL} answers on port {there[0]}: set CROSSARM_RG_WEB={there[0]}"
    return f"web port {port}: {seen}; open the {MODEL} cell alone in ROBOGUIDE (and set CROSSARM_RG_WEB to its port)"


def channel_problem(reason: str) -> str:
    """What to do when no channel runs programs (CA_WEB not answering, COM refused)."""
    return (f"no channel to run programs: {reason} (CA_WEB needs ktrans and the web server; the COM interface "
            "needs ROBOGUIDE's Robot Server licence)")  # fmt: skip


def com_problem(answer: str) -> str:
    """'' when the COM interface connected, else what is wrong and what to do."""
    kind, *rest = answer.split("\t")
    if kind == "ok":
        return ""
    reason = rest[0] if rest else answer
    if "license" in reason.lower():
        return (f"FANUC COM interface refused: {reason} (it comes with ROBOGUIDE's licence: check the licence in "
                "ROBOGUIDE, restart ROBOGUIDE, open the cell again)")  # fmt: skip
    return f"FANUC COM interface: {reason} (is ROBOGUIDE running with the cell open?)"


def _roboguide(report: Report, registers: bool) -> None:
    problems = report.problems.setdefault("roboguide", [])
    port = roboguide.WEB.rsplit(":", 1)[-1]
    found = _model_at(port)
    if found != MODEL:
        elsewhere = {p: _model_at(p) for p in WEB_PORTS if p != port}
        problems.append(port_problem(port, found, elsewhere))
        if found is None and not any(elsewhere.values()) and _ftp_answers():
            problems.append("the robot's FTP answers but not its web server: a KAREL program called through the web "
                            "server (CA_WEB) may have hung it; restart the controller (ROBOGUIDE: Robot > Restart "
                            "Controller), then preflight again")  # fmt: skip
        return
    missing = missing_options(roboguide.page("md/VERSION.DG"))
    if missing:
        problems.append(f"options missing: {', '.join(missing)} (ROBOGUIDE: robot properties > software options)")
    import load_all
    import run_all

    try:
        channel = roboguide.channel()
        report.notes.append(f"roboguide: {roboguide.channel_note()}")
    except OSError as exc:
        problems.append(channel_problem(str(exc)))
        return
    try:
        programs = load_all.robot_programs()
    except OSError as exc:
        problems.append(f"FTP {roboguide.HOST}:{roboguide.FTP_PORT} not answering: {exc}")
        return
    others = foreign(programs)
    if others:
        problems.append(f"programs not the controller's own: {', '.join(others)} (python tools/cells.py clean deletes them)")
    problem = ""
    if channel == "com":
        answer = (run_all._powershell(_COM_CHECK.format(host=roboguide.HOST), timeout=60) or ["error\tno answer"])[-1]
        problem = com_problem(answer)
        if problem:
            problems.append(problem)
    photo = {"web": port, "model": found, "channel": channel, "programs": sorted(programs),
             "ud1": sorted(run_all.ud1_files())}  # fmt: skip
    if registers and not problem:
        if channel == "com":
            _, numerics, outputs, flags = answer.split("\t")
            io = {"DO": set(range(1, min(int(outputs), PHOTO_IO) + 1)), "F": set(range(1, min(int(flags), PHOTO_IO) + 1))}
        else:
            io = run_all.io_ports(PHOTO_IO)
        start = time.monotonic()
        try:
            photo["registers"] = run_all.snapshot(io)
        except OSError as exc:
            problems.append(f"photo of the registers not taken: {exc}")
            return
        numerics = len([line for line in photo["registers"] if line.startswith("R\t")]) if channel == "web" else numerics
        photo["io"] = {kind: max(numbers, default=0) for kind, numbers in io.items()}
        report.notes.append(f"photo of {numerics} registers, frames, {len(io['DO'])} outputs and {len(io['F'])} flags "
                            f"in {time.monotonic() - start:.0f} s")  # fmt: skip
    report.photo["roboguide"] = photo


def _robotstudio(report: Report) -> None:
    problems = report.problems.setdefault("robotstudio", [])
    up = robotstudio.bridge_up()
    if not up:
        problems.append(f"bridge not answering at {robotstudio.BRIDGE}: open RobotStudio with its station and the "
                        "bridge add-in (without it, start CrossArmServer by hand: PP to Main, Play)")  # fmt: skip
        return
    if not up.get("stationOpen"):
        problems.append("RobotStudio has no station open: open the station with CrossArmServer in T_ROB1")
        return
    try:
        status = robotstudio.bridge("/controller/status")
        modules = robotstudio.modules()
        if status.get("systemState") != "Started":
            problems.append(f"virtual controller {status.get('name')}: {status.get('systemState')} (start it)")
            return
        if robotstudio.SERVER not in modules:
            problems.append(f"{robotstudio.SERVER} is not in {robotstudio.TASK}: load tools/{robotstudio.SERVER}.mod "
                            "there once (RAPID > Load Module)")  # fmt: skip
            return
        others = [m for m in modules if m not in (robotstudio.SERVER, "BASE")]
        found = robotstudio.state()
        if not robotstudio.server_running(found) or others:
            why = robotstudio.start_server()  # unloads what a stopped request left loaded, starts the server
            if why:
                problems.append(why)
                return
            report.notes.append("RobotStudio: CrossArmServer started (simulation Play: program pointer to main)")
        others = [m for m in robotstudio.modules() if m not in (robotstudio.SERVER, "BASE")]
        if others:
            problems.append(f"modules in {robotstudio.TASK} besides {robotstudio.SERVER}: {', '.join(others)} "
                            "(unload them in RobotStudio)")  # fmt: skip
    except OSError as exc:
        problems.append(str(exc))
        return
    report.photo["robotstudio"] = {"station": up.get("stationName"), "system": status.get("name"), "modules": modules}


def preflight(rg: bool = True, rs: bool = True, registers: bool = True) -> Report:
    """Check the simulators named, and save the photo restore puts back."""
    report = Report()
    if rg:
        try:
            _roboguide(report, registers)
        except OSError as exc:
            report.problems.setdefault("roboguide", []).append(f"no answer: {exc}")
    if rs:
        _robotstudio(report)
    report.photo["taken"] = time.strftime("%Y-%m-%d %H:%M:%S")
    PHOTO.parent.mkdir(parents=True, exist_ok=True)
    PHOTO.write_text(json.dumps(report.photo, indent=1), "utf-8")
    return report


def same_line(a: str, b: str) -> bool:
    """Two photo lines alike, numbers within a float32 step: CA_WEB writes a value below 1 with 12 decimals at most
    (KAREL's limit, measured), so a tiny orientation (-.000001204765) comes back a few units off in its last digit."""
    if a == b:
        return True
    left, right = a.split("\t"), b.split("\t")
    if len(left) != len(right):
        return False
    for x, y in zip(left, right, strict=True):
        if x == y:
            continue
        try:
            if not math.isclose(float(x), float(y), rel_tol=1e-7, abs_tol=1e-9):
                return False
        except ValueError:
            return False
    return True


def changed_lines(photo: list[str], now: list[str]) -> tuple[list[str], list[str]]:
    """(lines of the photo to put back, names that cannot be): a register's line, by kind and number, that differs
    now. A position register, tool or user frame set since but never set in the photo cannot be unset through COM."""
    current = {tuple(line.split("\t")[:2]): line for line in now}
    back, kept = [], []
    for line in photo:
        fields = line.split("\t")
        if same_line(current.get(tuple(fields[:2]), line), line):
            continue
        if fields[0] in ("PR", "UT", "UF") and fields[2] == "False":
            kept.append(f"{fields[0]}[{fields[1]}]")
            continue
        back.append(line)
    return back, kept


def restore(photo: dict | None = None) -> list[str]:
    """Put the simulators back as the photo has them: what was done, one line each."""
    if photo is None:
        if not PHOTO.exists():
            return ["no photo: run python tools/cells.py preflight first"]
        photo = json.loads(PHOTO.read_text("utf-8"))
    out = []
    if rg := photo.get("roboguide"):
        out += _restore_roboguide(rg)
    if "robotstudio" in photo:
        out.append(_restore_robotstudio(photo["robotstudio"]))
    return out


def _restore_roboguide(photo: dict) -> list[str]:
    import load_all
    import run_all

    out = []
    kept = roboguide.WEB
    roboguide.WEB = f"http://{roboguide.HOST}:{photo['web']}"
    try:
        extra = sorted(load_all.robot_programs() - set(photo["programs"]))
        for name in extra:
            roboguide.release(name)  # a program paused or selected cannot be deleted
        left = load_all.remove(extra)
        out.append(f"roboguide: {len(extra) - len(left)} program(s) deleted" + (f", NOT deleted: {', '.join(left)}" if left else ""))
        files = run_all.ud1_files() - set(photo["ud1"])
        if files:
            run_all.remove_ud1(files)
            out.append(f"roboguide: UD1: files deleted: {', '.join(sorted(files))}")
        if "registers" in photo and photo.get("channel", "com") != roboguide.channel():
            out.append(f"roboguide: registers NOT put back: the photo was taken through {photo.get('channel', 'com')}, "
                       f"the channel is {roboguide.channel()} now (take a new photo: python tools/cells.py preflight)")  # fmt: skip
        elif "registers" in photo:
            out.append("roboguide: speed override " + ("100 %" if run_all.set_override_back() else "NOT set back (set it on the pendant)"))
            io = {kind: set(range(1, last + 1)) for kind, last in photo["io"].items()}
            if roboguide.channel() == "web":  # only the ports the robot has
                ports = run_all.io_ports(max(photo["io"].values(), default=0))
                io = {kind: io[kind] & ports[kind] for kind in io}
            back, unset = changed_lines(photo["registers"], run_all.snapshot(io))
            if back:
                run_all.put_back(back, set())
            out.append(f"roboguide: {len(back)} register(s), frame(s), output(s), flag(s) put back"
                       + (f"; set during the run, cannot be unset: {', '.join(unset)}" if unset else ""))  # fmt: skip
    except OSError as exc:
        out.append(f"roboguide: restore cut short: {exc}")
    finally:
        roboguide.WEB = kept
    return out


def _restore_robotstudio(photo: dict) -> str:
    if not robotstudio.bridge_up():
        return "robotstudio: bridge not answering, nothing checked"
    try:
        extra = [m for m in robotstudio.modules() if m not in photo["modules"]]
        if extra or not robotstudio.server_running(robotstudio.state()):
            why = robotstudio.start_server()
            return f"robotstudio: server started again{f' ({why})' if why else ''}" + (f", it unloaded {', '.join(extra)}" if extra else "")
    except OSError as exc:
        return f"robotstudio: {exc}"
    return "robotstudio: server running, modules as before"


def clean() -> list[str]:
    import load_all

    others = foreign(load_all.robot_programs())
    for name in others:
        roboguide.release(name)
    left = load_all.remove(others)
    return [f"deleted: {', '.join(n for n in others if not any(x.startswith(n.lower()) for x in left)) or 'nothing'}"] + [
        f"NOT deleted: {name}" for name in left
    ]


def main(argv: list[str]) -> int:
    if argv and argv[0] == "preflight":
        rg, rs = "--rg" in argv, "--rs" in argv
        report = preflight(rg or not rs, rs or not rg, "--no-registers" not in argv)
        for line in report.lines():
            print(line)
        return 0 if all(report.ok(name) for name in report.problems) else 1
    if argv == ["restore"]:
        for line in restore():
            print(line)
        return 0
    if argv == ["clean"]:
        for line in clean():
            print(line)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
