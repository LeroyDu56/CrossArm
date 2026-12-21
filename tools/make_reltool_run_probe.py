# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""Generate and run the probe of RelTool() of a point known at conversion time, displaced by what is known at run
time only: the move to the point's P with `Tool_Offset,PR[m]`, PR[m] worked out just before; and of pose parameters,
passed in a position register of their own.

RelToolRun.mod makes the same thirty-four moves twice. PROC RelRun displaces two points with RelTool() by a FOR
counter and module data a routine sets (nDepth, nSide), with a negation, and with turns known now (\\Rz alone, \\Rx
\\Ry \\Rz together, in an L and a J move); then turns them about one axis by what is known at run time only (\\Rx,
\\Ry or \\Rz alone: a FOR counter times a number or module data, negated or not, -105 to 210 degrees, each in a J move
and in the L move after it, of the same orientation), then calls a routine given its tool and a num, which moves to
RelTool() of a point of its own by that num. Then RtShift, given an optional pose or not, sets a work object's oframe to it when
given (`IF Present(Shift) wShift.oframe:=Shift;`) and moves in it: not given, given, not given again (the work object
keeps it); RtDown, given a pose, moves to Offs() of a point by its z. PROC RelDirect makes the same moves with the
numbers written in them, in work objects declared with those oframes. CrossArm
converts the first as `PR[m]=P[k]` (a Cartesian copy of the point: nothing read from the robot),
each component set (a turn known at run time only: its W, P or R, the two others 0), then
`L P[k] ... Tool_Offset,PR[m]` (a routine given its frames: the point in a register of
its own, `L PR[j] ... Tool_Offset,PR[m]`); a pose argument as its six components written into the position register
of the parameter (`PR[k,1]=10` ... `PR[k,6]=10`), Present() reading the argument saying whether it is given, the
oframe loaded as `PR[F]=PR[k]`, the uframe's x, y, z added, `UFRAME[n]=PR[F]`, and pD.trans.z read as PR[k,3]; the
second as plain P[] moves.

On ROBOGUIDE, RTPROBE sets the frames as SETUP_FRAMES does, runs both, and records the faceplate after every move
in the world frame (UFRAME_NUM=0, a tool of zeros, PR[R[90]]=LPOS, then the frames the program had selected
again): the first run in PR[1..], the direct one in PR[21..]. Move by move they must be the same pose.

Usage:  python tools/make_reltool_run_probe.py write     RelToolRun.mod and the .LS in tests/fixtures/probes/reltoolrun
        python tools/make_reltool_run_probe.py run       ROBOGUIDE; the measured poses stored
        python tools/make_reltool_run_probe.py check     compare the stored poses
"""

import math
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from make_point_probe import ZERO_PR, measured
from make_pose_probe import HOME_JOINTS, ZERO_TOOL, read_posreg

from crossarm.convert import ConversionConfig, ConversionResult, convert
from crossarm.convert.setup import build_setup
from crossarm.fanuc.ls_writer import write_ls
from crossarm.fanuc.tp import Attributes, CartesianPosition, Instruction, JointPosition, Motion, Position, Program
from crossarm.rapid import parse_text

PROBE = ROOT / "tests" / "fixtures" / "probes" / "reltoolrun"
RESULT = PROBE / "results" / "reltoolrunprobe_roboguide.txt"
PROGRAM = "RTPROBE"
COUNTER = 90  # R[90]: the PR the next measurement goes in (make_point_probe.measured)
RUN_PR, DIRECT_PR = 1, 51  # PR[49] is make_point_probe.ZERO_PR
MOVES = 34
DEPTH, SIDE, AT = 12, -7, 8  # nDepth, nSide (set by RtSet), the num RtWith is given
TILT, TURN = -35, -100  # nTilt, nTurn (set by RtSet): turns about one axis known at run time only

DOWN = "[0,1,0,0]"
UFRAME = "[[1080,-120,640],[1,0,0,0]]"  # a translation: the oframe a pose sets is loaded in TP alone
SHIFT = "[[10,-20,5],[0.9961947,0,0,0.0871557]]"  # 10 deg about z
NINES = "[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]"
LOOP = [  # (RAPID move with i, nDepth, nSide) for i = 1..3
    "MoveL RelTool(pA,i*15,0,-20-nDepth),v200,fine,tProbe\\WObj:=wProbe;",
    "MoveL RelTool(pA,nSide,i*10,-nDepth\\Rz:=25),v200,fine,tProbe\\WObj:=wProbe;",
    "MoveJ RelTool(pB,0,-i*5,nDepth-30\\Rx:=6\\Ry:=-4\\Rz:=10),v1000,fine,tProbe\\WObj:=wProbe;",
]
TURNS = [  # (RAPID moves turned about one axis by what is known at run time only) for i = 1..3 again; each L move
    # starts where the J move before it ends, in the same orientation: no wrist turned through along a line
    "MoveJ RelTool(pB,nSide,0,-20\\Rx:=i*nTilt),v1000,fine,tProbe\\WObj:=wProbe;",  # -35, -70, -105
    "MoveL RelTool(pB,nSide,i*5,-20\\Rx:=i*nTilt),v200,fine,tProbe\\WObj:=wProbe;",
    "MoveJ RelTool(pA,0,0,-15\\Ry:=-nTurn),v1000,fine,tProbe\\WObj:=wProbe;",  # 100
    "MoveL RelTool(pA,i*5,0,-15\\Ry:=-nTurn),v200,fine,tProbe\\WObj:=wProbe;",
    "MoveJ RelTool(pA,0,0,-nDepth\\Rz:=i*70),v1000,fine,tProbe\\WObj:=wProbe;",  # 70, 140, 210
    "MoveL RelTool(pA,0,i*5,-nDepth\\Rz:=i*70),v200,fine,tProbe\\WObj:=wProbe;",
]
ONCE = [  # (RAPID moves turned by nTurn) once, after them
    "MoveJ RelTool(pB,0,0,-10\\Rz:=nTurn),v1000,fine,tProbe\\WObj:=wProbe;",  # -100 (Ry -100: beyond A5 here)
    "MoveL RelTool(pB,0,-5,-10\\Rz:=nTurn),v200,fine,tProbe\\WObj:=wProbe;",
]


def _direct(line: str, i: int) -> str:
    """The move with its numbers written in it."""
    for name, value in (("nDepth", DEPTH), ("nSide", SIDE), ("nTilt", TILT), ("nTurn", TURN)):
        line = line.replace(name, f"({value})")
    return line.replace("i*", f"{i}*")


MODULE = "\r\n".join([  # one RAPID line per item, CRLF like a controller
    "MODULE RelToolRun",
    "    ! CrossArm - RelTool() displaced at run time: see tools/make_reltool_run_probe.py.",
    "    PERS tooldata tProbe:=[TRUE,[[10,-5,120],[1,0,0,0]],[1,[0,0,50],[1,0,0,0],0,0,0]];",
    "    PERS wobjdata wProbe:=[FALSE,TRUE,\"\",[[1100,-150,650],[0.996195,0,0,0.087156]],[[0,0,0],[1,0,0,0]]];",
    f"    CONST robtarget pA:=[[60,20,250],{DOWN},[0,0,0,0],{NINES}];",
    f"    CONST robtarget pB:=[[180,120,250],{DOWN},[0,0,0,0],{NINES}];",
    f"    CONST robtarget pOwn:=[[120,40,240],{DOWN},[0,0,0,0],{NINES}];",
    f"    PERS wobjdata wShift:=[FALSE,TRUE,\"\",{UFRAME},[[0,0,0],[1,0,0,0]]];",
    f"    PERS wobjdata wPlain:=[FALSE,TRUE,\"\",{UFRAME},[[0,0,0],[1,0,0,0]]];",
    f"    PERS wobjdata wShifted:=[FALSE,TRUE,\"\",{UFRAME},{SHIFT}];",
    f"    CONST pose peShift:={SHIFT};",
    "    CONST pose peDown:=[[0,0,5],[1,0,0,0]];",
    "    VAR num nDepth:=0;",
    "    VAR num nSide:=0;",
    "    VAR num nTilt:=0;",
    "    VAR num nTurn:=0;",
    "",
    "    PROC RtSet()",
    f"        nDepth:={DEPTH};",
    f"        nSide:={SIDE};",
    f"        nTilt:={TILT};",
    f"        nTurn:={TURN};",
    "    ENDPROC",
    "",
    "    PROC RtWith(PERS tooldata tWith,num nAt)",
    "        MoveL RelTool(pOwn,nAt,0,-10),v200,fine,tWith\\WObj:=wProbe;",
    "    ENDPROC",
    "",
    "    PROC RtShift(\\pose Shift)",
    "        IF Present(Shift) wShift.oframe:=Shift;",
    "        MoveL pOwn,v200,fine,tProbe\\WObj:=wShift;",
    "    ENDPROC",
    "",
    "    PROC RtDown(pose pD)",
    "        MoveL Offs(pA,0,0,pD.trans.z),v200,fine,tProbe\\WObj:=wProbe;",
    "    ENDPROC",
    "",
    "    PROC RelRun()",
    "        RtSet;",
    "        FOR i FROM 1 TO 3 DO",
    *[f"            {line}" for line in LOOP],
    "        ENDFOR",
    "        FOR i FROM 1 TO 3 DO",
    *[f"            {line}" for line in TURNS],
    "        ENDFOR",
    *[f"        {line}" for line in ONCE],
    f"        RtWith tProbe,{AT};",
    "        RtShift;",
    "        RtShift\\Shift:=peShift;",
    "        RtShift;",
    "        RtDown peDown;",
    "    ENDPROC",
    "",
    "    PROC RelDirect()",
    *[f"        {_direct(line, i)}" for i in (1, 2, 3) for line in LOOP],
    *[f"        {_direct(line, i)}" for i in (1, 2, 3) for line in TURNS],
    *[f"        {_direct(line, 1)}" for line in ONCE],
    f"        MoveL RelTool(pOwn,{AT},0,-10),v200,fine,tProbe\\WObj:=wProbe;",
    "        MoveL pOwn,v200,fine,tProbe\\WObj:=wPlain;",
    "        MoveL pOwn,v200,fine,tProbe\\WObj:=wShifted;",
    "        MoveL pOwn,v200,fine,tProbe\\WObj:=wShifted;",
    "        MoveL Offs(pA,0,0,5),v200,fine,tProbe\\WObj:=wProbe;",
    "    ENDPROC",
    "ENDMODULE",
    "",
])  # fmt: skip


def conversion() -> tuple[ConversionResult, ConversionConfig]:
    parsed = parse_text(MODULE, path="RelToolRun.mod")
    assert parsed.module is not None, parsed.diagnostics
    config = ConversionConfig(timestamp=datetime(2026, 1, 1))
    result = convert([parsed.module], config, routines=["RelRun", "RtSet", "RtWith", "RtShift", "RtDown", "RelDirect"],
                     sources={"RelToolRun": MODULE})  # fmt: skip
    assert not [n for n in result.notes if n.kind == "TODO"], [n.message for n in result.notes if n.kind == "TODO"]
    return result, config


def programs() -> dict[str, str]:
    """RTPROBE (frames, a known start, both runs) and the converted programs, measured."""
    result, config = conversion()
    setup = build_setup(result, config, "SETUP_FRAMES")
    assert setup.program is not None
    positions = list(setup.program.positions)
    lines: list[Instruction | Motion] = [Instruction("!CrossArm RelTool run probe")]
    lines += [line for line in setup.program.lines if not line.text.startswith(("MESSAGE[", "PAUSE", "!"))]
    data = max((p.number for p in positions), default=0) + 1
    positions += [Position(data, 0, 1, CartesianPosition(0, 0, 0, 0, 0, 0)),
                  Position(data + 1, 0, ZERO_TOOL, JointPosition(HOME_JOINTS))]  # fmt: skip
    lines += [Instruction(f"PR[{ZERO_PR}]=P[{data}]"), Instruction(f"UTOOL[{ZERO_TOOL}]=PR[{ZERO_PR}]"),
              Instruction("UFRAME_NUM=0"), Instruction(f"UTOOL_NUM={ZERO_TOOL}"),
              Motion("J", f"P[{data + 1}]", "10%", "FINE"),
              Instruction(f"R[{COUNTER}]={RUN_PR}"), Instruction("CALL RELRUN"),
              Instruction(f"R[{COUNTER}]={DIRECT_PR}"), Instruction("CALL RELDIRECT")]  # fmt: skip
    out = {PROGRAM: write_ls(Program(PROGRAM, lines, positions, Attributes(comment="reltool run probe",
                                                                           created=datetime(2026, 1, 1))))}  # fmt: skip
    for info in result.programs:
        out[info.program.name] = write_ls(measured(info.program))
    return out


def write() -> None:
    PROBE.mkdir(parents=True, exist_ok=True)
    for stale in PROBE.glob("*.LS"):
        stale.unlink()
    (PROBE / "RelToolRun.mod").write_bytes(MODULE.encode("ascii"))
    for name, text in programs().items():
        (PROBE / f"{name}.LS").write_bytes(text.encode("ascii"))
        print(f"{name}.LS")


def poses(posreg: str) -> str:
    registers = read_posreg(posreg)
    rows = [f"{k} " + " ".join(f"{v:.3f}" for v in registers[k])
            for k in [*range(RUN_PR, RUN_PR + MOVES), *range(DIRECT_PR, DIRECT_PR + MOVES)] if k in registers]  # fmt: skip
    return "\n".join(rows) + "\n"


def read_poses(text: str) -> dict[int, tuple[float, ...]]:
    return {int(row.split()[0]): tuple(float(v) for v in row.split()[1:]) for row in text.splitlines() if row.strip()}


def gaps(found: dict[int, tuple[float, ...]]) -> list[tuple[int, float, float]]:
    """(move, mm, deg of W, P, R) between the move displaced at run time and the one written out."""
    rows = []
    for i in range(MOVES):
        a, b = found.get(RUN_PR + i), found.get(DIRECT_PR + i)
        if a is None or b is None:
            continue
        turn = max(abs((x - y + 180) % 360 - 180) for x, y in zip(a[3:6], b[3:6], strict=True))
        rows.append((i + 1, math.dist(a[:3], b[:3]), turn))
    return rows


def run() -> None:
    import roboguide

    write()
    names = [PROGRAM, *(p.stem for p in sorted(PROBE.glob("*.LS")) if p.stem != PROGRAM)]
    for name in names:
        try:
            roboguide.delete(name)  # a copy from an earlier run
        except Exception:  # noqa: BLE001, S110 - not there
            pass
        print(f"ROBOGUIDE load {name}: {roboguide.load(PROBE / f'{name}.LS') or 'loaded'}")
    roboguide.zero([COUNTER])
    print(f"ROBOGUIDE run: {roboguide.run(PROGRAM, 300)}")
    RESULT.parent.mkdir(parents=True, exist_ok=True)
    RESULT.write_text(poses(roboguide.page("md/POSREG.VA")), encoding="utf-8")
    for name in names:
        roboguide.release(name)
        roboguide.delete(name)
    check()


def check() -> list[tuple[int, float, float]]:
    rows = gaps(read_poses(RESULT.read_text(encoding="utf-8")))
    for move, mm, deg in rows:
        print(f"move {move:2d}: {mm:8.4f} mm  {deg:7.4f} deg")
    print(f"{len(rows)} of {MOVES} moves compared")
    return rows


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "write"
    {"write": write, "run": run, "check": check}[command]()
