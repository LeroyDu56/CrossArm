# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""Generate and run the probe of a work object's ufmec when its ufprog is TRUE (RobotStudio only).

The wobjdata ufmec names the mechanical unit a moving user frame follows; ABB's manual says it is given only for
a moving one (ufprog FALSE). UfmecProbe.mod moves to the same points with work objects that differ by their ufmec
alone, ufprog TRUE: "", "ROB_1" (the robot of the task) and a name no unit of the system has. Fixed work objects
(robhold FALSE) with tool0, then robot-held work objects (robhold TRUE) with a stationary tool (robhold FALSE).
After each move (WaitRob \\InPos, WaitTime 0.3) it reads the flange in the world and the point back in the move's own frames.
Every ufmec gives the same numbers: RobotWare reads no ufmec when ufprog is TRUE. So CrossArm takes such a work
object for a fixed user frame, and a robot-held one with a stationary tool for a remote TCP move.

Measured by hand on the same controller (RobotWare 8.1, not part of the probe: each stops the task): ufprog FALSE
with ufmec "" -> 41450 (\\WObj names a mechanical unit not active or unknown), ufprog FALSE with ufmec "ROB_1"
-> 41563 (the unit is the task's own robot), robhold TRUE with ufprog FALSE -> the task stops too.

  ABB (RobotStudio): PROC Probe writes HOME:/ufmecprobe.txt.

Usage:  python tools/make_ufmec_probe.py write    UfmecProbe.mod in tests/fixtures/probes/ufmec
        python tools/make_ufmec_probe.py run      RobotStudio (probe server); result stored, then checked
        python tools/make_ufmec_probe.py check    each ufmec gives the numbers of ufmec "", and the ones worked out
"""

import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from crossarm.convert import ConversionConfig, ConversionResult, convert
from crossarm.rapid import parse_text

PROBE = ROOT / "tests" / "fixtures" / "probes" / "ufmec"
RESULTS = PROBE / "results"
ABB_RESULT = RESULTS / "ufmecprobe_robotstudio.txt"
NINES = "[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]"
UNITS = {"e": "", "m": "ROB_1", "x": "NOSUCH"}  # the ufmec of each work object, ufprog TRUE
FIXED = {"umF1": (800, 50, 800)}  # in the fixed work objects (uframe 300, 0, 200)
HELD = {"umP1": (0, 0, 0), "umP2": (20, -30, 10)}  # the stationary tool's TCP in the robot-held work objects
# Worked out by hand: a fixed point is uframe + point; a remote one puts the flange at tframe x inv(p) x inv(wobj),
# the stationary tool at (1100, 50, 1100) turned 180 deg about x, the work object 100 mm along the flange's z.
EXPECTED = {
    "umF1": (1100, 50, 1000),
    "umP1": (1100, 50, 1200),
    "umP2": (1080, 20, 1210),
}


def _wobj(held: bool, unit: str) -> str:
    if held:
        return f'[TRUE,TRUE,"{unit}",[[0,0,100],[1,0,0,0]],[[0,0,0],[1,0,0,0]]]'
    return f'[FALSE,TRUE,"{unit}",[[300,0,200],[1,0,0,0]],[[0,0,0],[1,0,0,0]]]'


def _moves(wobj: str, tool: str, points: dict[str, tuple[int, int, int]]) -> list[str]:
    lines = []
    for point in points:
        lines += [
            f"        MoveL {point},v200,fine,{tool}\\WObj:={wobj};",
            "        WaitRob \\InPos;",
            "        WaitTime 0.3;",  # InPos alone reads up to 0.2 mm short on the virtual controller
            "        r:=CRobT(\\Tool:=tool0\\WObj:=wobj0);",
            f'        Put "{wobj}_{point}_flange", r;',
            f"        r:=CRobT(\\Tool:={tool}\\WObj:={wobj});",
            f'        Put "{wobj}_{point}_back", r;',
        ]
    return lines


MODULE = "\r\n".join([
    "MODULE UfmecProbe",
    "    ! CrossArm - probe of ufmec with ufprog TRUE: see tools/make_ufmec_probe.py.",
    f"    CONST jointtarget umHome:=[[0,0,0,0,-90,0],{NINES}];",
    "    PERS tooldata umStat:=[FALSE,[[1100,50,1100],[0,1,0,0]],[1,[0,0,1],[1,0,0,0],0,0,0]];",
    *[f"    CONST robtarget {p}:=[[{x},{y},{z}],[1,0,0,0],[0,0,0,0],{NINES}];" for p, (x, y, z) in HELD.items()],
    *[f"    CONST robtarget {p}:=[[{x},{y},{z}],[0,1,0,0],[0,0,0,0],{NINES}];" for p, (x, y, z) in FIXED.items()],
    *[f"    PERS wobjdata umF{k}:={_wobj(False, unit)};" for k, unit in UNITS.items()],
    *[f"    PERS wobjdata umH{k}:={_wobj(True, unit)};" for k, unit in UNITS.items()],
    "    VAR iodev f;",
    "    VAR robtarget r;",
    "",
    "    PROC Put(string s,robtarget q)",
    '        Write f, s+" x " \\Num:=Round(q.trans.x\\Dec:=2);',
    '        Write f, s+" y " \\Num:=Round(q.trans.y\\Dec:=2);',
    '        Write f, s+" z " \\Num:=Round(q.trans.z\\Dec:=2);',
    '        Write f, s+" q1 " \\Num:=Round(Abs(q.rot.q1)\\Dec:=4);',
    '        Write f, s+" q2 " \\Num:=Round(Abs(q.rot.q2)\\Dec:=4);',
    "    ENDPROC",
    "",
    "    PROC UmMoves()",
    "        MoveAbsJ umHome,v1000,fine,tool0;",
    "        MoveJ Offs(umF1,0,0,-100),v1000,fine,tool0\\WObj:=umFe;",
    *[line for k in UNITS for line in _moves(f"umF{k}", "tool0", FIXED)],
    *[line for k in UNITS for line in _moves(f"umH{k}", "umStat", HELD)],
    "        MoveAbsJ umHome,v1000,fine,tool0;",
    "    ENDPROC",
    "",
    "    PROC Probe()",
    "        ConfJ\\Off;",
    "        ConfL\\Off;",
    '        Open "HOME:" \\File:="ufmecprobe.txt", f \\Write;',
    "        UmMoves;",
    "        Close f;",
    "    ENDPROC",
    "ENDMODULE",
    "",
])  # fmt: skip


def conversion() -> ConversionResult:
    """The moves as CrossArm converts them (UmMoves): every work object a fixed user frame or a remote TCP pair."""
    parsed = parse_text(MODULE, path="UfmecProbe.mod")
    assert parsed.module is not None, parsed.diagnostics
    return convert([parsed.module], ConversionConfig(timestamp=datetime(2026, 1, 1)), routines=["UmMoves"],
                   sources={"UfmecProbe": MODULE})  # fmt: skip


def write() -> None:
    PROBE.mkdir(parents=True, exist_ok=True)
    (PROBE / "UfmecProbe.mod").write_bytes(MODULE.encode("ascii"))
    print("UfmecProbe.mod")


def read(text: str) -> dict[str, float]:
    values = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 3:
            values[f"{parts[0]} {parts[1]}"] = float(parts[2])
    return values


def run() -> None:
    import robotstudio

    write()
    RESULTS.mkdir(parents=True, exist_ok=True)
    home = robotstudio.home()
    (home / "ufmecprobe.txt").unlink(missing_ok=True)
    print(f"RobotStudio: {robotstudio.run(PROBE / 'UfmecProbe.mod', 'Probe', 180, home)}")
    ABB_RESULT.write_text((home / "ufmecprobe.txt").read_text(encoding="utf-8", errors="replace"), encoding="utf-8")
    check()


def check() -> bool:
    values = read(ABB_RESULT.read_text(encoding="utf-8"))
    ok = bool(values)
    for prefix, points in (("umF", FIXED), ("umH", HELD)):
        for point, back in points.items():
            for k, unit in UNITS.items():
                flange = tuple(values.get(f"{prefix}{k}_{point}_flange {a}", float("nan")) for a in "xyz")
                read_back = tuple(values.get(f"{prefix}{k}_{point}_back {a}", float("nan")) for a in "xyz")
                same = all(abs(a - b) <= 0.01 for a, b in zip(flange, EXPECTED[point], strict=True)) and all(
                    abs(a - b) <= 0.01 for a, b in zip(read_back, back, strict=True))  # fmt: skip
                ok &= same
                print(f"{prefix}{k} ufmec '{unit}' {point}: flange {flange} back {read_back}"
                      f" {'ok' if same else 'DIFFERENT'}")  # fmt: skip
    return ok


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "write"
    result = {"write": write, "run": run, "check": check}[command]()
    sys.exit(0 if result is not False else 1)
