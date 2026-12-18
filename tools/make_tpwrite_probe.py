# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""Generate and run the TPWrite probe (--karel): TPWrite of a value known at run time converted to CALL CA_TPWRITE,
the line it writes on the USER screen compared with what RAPID writes.

RAPID side (RobotStudio, `rapid`): TpwRapid.mod writes with Write \\Num, \\Bool, \\Pos, \\Orient, \\Dnum,
NumToStr and ValToStr (the conversion TPWrite makes, said alike in ABB's manual) into a file of HOME:, read back:
the reference for crossarm.convert.tp_write.rapid_num / rapid_fixed / value_text, which CrossArm writes known values
with and which give the lines expected from the robot.

Robot side (ROBOGUIDE, `run`): TpWriteProbe.mod (one TPWrite per routine, values only known at run time) is
converted with --karel; for each case the registers, flag, string and position register are set, the program run,
and the line CA_TPWRITE wrote last read from its variables (CA_TPWRITE.VA): numbers as \\Num and NumToStr(x, d)
(a half to the even digit), \\Bool from a flag and from a comparison, \\Pos from a position register, a text register,
ValToStr, a line in three CALLs.

What the pendant shows was looked at once on ROBOGUIDE's virtual pendant (2026-12-18; opening it switches the
pendant on, which stops TP programs from running, so not in this probe): the USER screen brought up by CA_TPWRITE
from another screen, 40 characters of a line shown (no wrapping), the last 9 lines kept, MESSAGE lines in between.

  python tools/make_tpwrite_probe.py write     the modules and the programs, in tests/fixtures/probes/tpwrite
  python tools/make_tpwrite_probe.py rapid     RobotStudio (tools/robotstudio.py); RAPID's texts in results/
  python tools/make_tpwrite_probe.py run       ROBOGUIDE (CROSSARM_RG_WEB as tools/roboguide.py); results in results/
  python tools/make_tpwrite_probe.py check     the stored results against RAPID's texts
"""

import re
import struct
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from make_karel_probe import _ftp

from crossarm.convert.tp_write import rapid_fixed, rapid_num, value_text
from crossarm.fanuc.ktrans import KarelRequest, export
from crossarm.fanuc.ls_writer import write_ls

PROBE = ROOT / "tests" / "fixtures" / "probes" / "tpwrite"
RESULT = PROBE / "results" / "tpwrite_roboguide.txt"
RAPID_RESULT = PROBE / "results" / "tpwrite_robotstudio.txt"
RAPID_FILE = "crossarm_tpw.txt"
STAMP = datetime(2026, 1, 1)
CONFIG = "N U T, 0, 0, 0"

# RAPID side: (key, RAPID expression written, kind, value(s) for CrossArm's own formatting)
RAPID_CASES = [
    ("n01", "\\Num:=13", "num", 13), ("n02", "\\Num:=-2.5", "num", -2.5), ("n03", "\\Num:=3.14159265", "num", 3.14159265),
    ("n04", "\\Num:=third", "num", 1 / 3), ("n05", "\\Num:=123456.7", "num", 123456.7),
    ("n06", "\\Num:=1234567", "num", 1234567), ("n07", "\\Num:=-0.3", "num", -0.3), ("n08", "\\Num:=0.1+0.2", "num", 0.1 + 0.2),
    ("n09", "\\Num:=99.99999", "num", 99.99999), ("n10", "\\Num:=0.0000123", "num", 0.0000123),
    ("n11", "\\Num:=12345678.9", "num", 12345678.9), ("n12", "\\Num:=0", "num", 0),
    ("b01", "\\Bool:=TRUE", "bool", True), ("b02", "\\Bool:=FALSE", "bool", False),
    ("p01", "\\Pos:=[1817.3,905.17,-879.11]", "pos", [1817.3, 905.17, -879.11]),
    ("p02", "\\Pos:=[0.333333333,-2,1234567.8]", "pos", [0.333333333, -2, 1234567.8]),
    ("o01", "\\Orient:=[0.96592583,0,0.25881905,0]", "orient", [0.96592583, 0, 0.25881905, 0]),
    ("o02", "\\Orient:=[1,0,0,0]", "orient", [1, 0, 0, 0]),
    ("d01", "\\Dnum:=4294967295", "dnum", 4294967295), ("d02", "\\Dnum:=1.23456789012", "dnum", 1.23456789012),
    ("s01", "NumToStr(3.14159,2)", 2, 3.14159), ("s02", "NumToStr(2.5,0)", 0, 2.5), ("s03", "NumToStr(-2.5,0)", 0, -2.5),
    ("s04", "NumToStr(-0.5,1)", 1, -0.5), ("s05", "NumToStr(13,2)", 2, 13), ("s06", "NumToStr(0.125,2)", 2, 0.125),
    ("s07", "ValToStr(third)", "num", 1 / 3), ("s08", "ValToStr(TRUE)", "bool", True),
    ("s09", "NumToStr(1.005,2)", 2, 1.005), ("s10", "NumToStr(1234567.89,1)", 1, 1234567.89),
]  # fmt: skip


def rapid_module() -> str:
    lines = ["MODULE TpwRapid", "    ! CrossArm - TPWrite probe, RAPID side: see tools/make_tpwrite_probe.py.",
             "    PROC Probe()", "        VAR iodev f;", "        VAR num third;", "        third:=1/3;",
             f'        Open "HOME:" \\File:="{RAPID_FILE}", f \\Write;']  # fmt: skip
    for key, expr, _kind, _value in RAPID_CASES:
        lines.append(f'        Write f, "{key} " {expr};' if expr.startswith("\\") else f'        Write f, "{key} " + {expr};')
    lines += ["        Close f;", "    ENDPROC", "ENDMODULE", ""]
    return "\r\n".join(lines)


def crossarm_text(kind, value) -> str:
    """What CrossArm writes for a value known at conversion time (and expects CA_TPWRITE to write)."""
    return rapid_fixed(value, kind) if isinstance(kind, int) else value_text(kind, value)  # type: ignore[return-value]


# Robot side: the module, one routine per TPWrite.
_MODULE_LINES = [
    "MODULE TpWriteProbe",
    "    ! CrossArm - TPWrite probe: see tools/make_tpwrite_probe.py.",
    "    CONST num twLimit:=250;",
    "    VAR num twParts:=0;",
    "    VAR num twGap:=0;",
    "    VAR bool twOk:=FALSE;",
    "    VAR string twName:=\"x\";",
    "    VAR robtarget twAt;",
    "",
    "    PROC TwSet()",
    "        twParts:=twParts+1;",
    "        twGap:=twGap/3;",
    "        twOk:=NOT twOk;",
    "        twName:=twName+\"y\";",
    "        twAt:=CRobT(\\Tool:=tool0);",
    "    ENDPROC",
    "",
    "    PROC TwNum()",
    "        TPWrite \"Gap \"\\Num:=twGap;",
    "    ENDPROC",
    "",
    "    PROC TwFixed()",
    "        TPWrite \"Gap \"+NumToStr(twGap,2)+\" mm\";",
    "    ENDPROC",
    "",
    "    PROC TwRound()",
    "        TPWrite \"Round \"+NumToStr(twGap,0);",
    "    ENDPROC",
    "",
    "    PROC TwFlag()",
    "        TPWrite \"Ok: \"\\Bool:=twOk;",
    "    ENDPROC",
    "",
    "    PROC TwOver()",
    "        TPWrite \"Over: \"\\Bool:=twParts>twLimit;",
    "    ENDPROC",
    "",
    "    PROC TwText()",
    "        TPWrite \"Cell \"+twName+\" #\"+ValToStr(twParts);",
    "    ENDPROC",
    "",
    "    PROC TwPos()",
    "        TPWrite \"At \"\\Pos:=twAt.trans;",
    "    ENDPROC",
    "",
    "    PROC TwSplit()",
    "        TPWrite \"P\"+NumToStr(twParts,1)+\" G\"+NumToStr(twGap,3)+\" \"+ValToStr(twGap)+\" it's\";",
    "    ENDPROC",
    "",
    "    PROC TwKnown()",
    "        TPWrite \"Limit \"\\Num:=twLimit;",
    "    ENDPROC",
    "ENDMODULE",
    "",
]  # fmt: skip
MODULE = "\r\n".join(_MODULE_LINES)

# (program, what is set: parts, gap, ok, name, at (x, y, z)) -> the line RAPID writes
GAPS = [3.14159265, 1 / 3, 123456.7, 1234567.8, 0.0000123, -2.5, 99.99999, 0, 2.5]
FIXED_GAPS = [2.5, 0.125, -0.5, 1.005, 13]
ROUND_GAPS = [2.5, -2.5, 3.5, 0.4]
AT = (1817.3, 905.17, -879.11)


def f32(value: float) -> float:
    return struct.unpack("f", struct.pack("f", float(value)))[0]


def cases() -> list[tuple[str, str, dict, str]]:
    """(key, program, values set, the line RAPID writes)."""
    out = []
    for i, gap in enumerate(GAPS):
        out.append((f"num{i}", "TWNUM", {"gap": gap}, f"Gap {rapid_num(f32(gap))}"))
    for i, gap in enumerate(FIXED_GAPS):
        out.append((f"fixed{i}", "TWFIXED", {"gap": gap}, f"Gap {rapid_fixed(f32(gap), 2)} mm"))
    for i, gap in enumerate(ROUND_GAPS):
        out.append((f"round{i}", "TWROUND", {"gap": gap}, f"Round {rapid_fixed(f32(gap), 0)}"))
    out += [("flag1", "TWFLAG", {"ok": True}, "Ok: TRUE"), ("flag0", "TWFLAG", {"ok": False}, "Ok: FALSE"),
            ("over0", "TWOVER", {"parts": 13}, "Over: FALSE"), ("over1", "TWOVER", {"parts": 251}, "Over: TRUE"),
            ("text", "TWTEXT", {"name": "B-2 & co", "parts": 13}, "Cell B-2 & co #13"),
            ("pos", "TWPOS", {"at": AT}, "At [" + ",".join(rapid_num(f32(c)) for c in AT) + "]"),
            ("split", "TWSPLIT", {"parts": 13, "gap": 1 / 3},
             f"P{rapid_fixed(13, 1)} G{rapid_fixed(f32(1 / 3), 3)} {rapid_num(f32(1 / 3))} it's")]  # fmt: skip
    return out


def conversion(folder: Path):
    """TpWriteProbe.mod converted with --karel as `crossarm convert` does."""
    from crossarm import pipeline
    from crossarm.convert import ConversionConfig

    PROBE.mkdir(parents=True, exist_ok=True)
    (PROBE / "TpWriteProbe.mod").write_bytes(MODULE.encode("ascii"))
    run = pipeline.run([PROBE / "TpWriteProbe.mod"], folder, ConversionConfig(timestamp=STAMP, karel=True),
                       log=lambda _: None)  # fmt: skip
    result = run.tasks[0].result
    assert result is not None and not [n for n in result.notes if n.kind == "TODO"], result and result.notes
    assert result.karel_programs == ["CA_TPWRITE"], result.karel_programs
    return result


def allocation(result) -> dict[str, str]:
    """The registers of the probe's data: parts, gap (R), ok (F), name (SR), at (PR)."""
    found = {}
    for kind, table in (("R", result.registers), ("F", result.flags), ("SR", result.string_registers)):
        for a in table:
            found[a.rapid_name] = f"{kind}{a.number}"
    pos = next(info.program for info in result.programs if info.program.name == "TWPOS")
    match = re.search(r"=PR\[(\d+),1\]", "\n".join(line.text for line in pos.lines))
    assert match, "TWPOS reads no position register"
    found["twAt"] = f"PR{match[1]}"
    return found


def write() -> list[str]:
    PROBE.mkdir(parents=True, exist_ok=True)
    (PROBE / "TpwRapid.mod").write_bytes(rapid_module().encode("ascii"))
    names = []
    with tempfile.TemporaryDirectory(prefix="crossarm_tpwrite_") as temp:
        result = conversion(Path(temp))
        for info in result.programs:
            (PROBE / f"{info.program.name}.LS").write_bytes(write_ls(info.program).encode("ascii"))
            names.append(info.program.name)
    print(f"probe written to {PROBE}: {', '.join(names)}")
    return names


# -- RobotStudio --------------------------------------------------------------------------------------------------


def rapid() -> str:
    import robotstudio

    write()
    folder = robotstudio.home()
    (folder / RAPID_FILE).unlink(missing_ok=True)
    answer = robotstudio.run(PROBE / "TpwRapid.mod", "Probe", 60, folder)
    try:
        text = (folder / RAPID_FILE).read_text(encoding="ascii") if answer == "done" else ""
    finally:
        (folder / RAPID_FILE).unlink(missing_ok=True)
        (folder / "crossarm" / "TpwRapid.mod").unlink(missing_ok=True)
    RAPID_RESULT.parent.mkdir(parents=True, exist_ok=True)
    RAPID_RESULT.write_text(f"run {answer}\n" + text.replace("\r\n", "\n"), encoding="ascii")
    print(RAPID_RESULT.read_text(encoding="ascii"))
    return check()


# -- ROBOGUIDE ------------------------------------------------------------------------------------------------------


def _set(numbers: dict[str, str], values: dict) -> None:
    import roboguide

    web = roboguide.web
    for name, value in values.items():
        where = numbers[{"parts": "twParts", "gap": "twGap", "ok": "twOk", "name": "twName", "at": "twAt"}[name]]
        kind, number = re.match(r"([A-Z]+)(\d+)", where).groups()  # type: ignore[union-attr]
        if kind == "R":
            roboguide.set_register(int(number), value)
        elif kind == "F":
            roboguide.set_port("F", int(number), bool(value))
        elif kind == "SR":
            web("setsr", n=number, s=value)
        else:
            web("setpr", n=number, k="c", c=CONFIG, **dict(zip("xyzwpr", (*value, 180, 0, 0), strict=True)))


def last_line() -> str:
    import roboguide

    text = roboguide.page("md/ca_tpwrite.va")
    match = re.search(r"LASTLINE[^=]*=\s*'(.*?)'\s*$", text, re.MULTILINE | re.DOTALL)
    return match[1] if match else "unread"


def measure() -> dict[str, str]:
    import make_maketp_probe
    import roboguide

    names = write()
    found: dict[str, str] = {}
    with tempfile.TemporaryDirectory(prefix="crossarm_tpwrite_") as temp:
        work = Path(temp)
        numbers = allocation(conversion(work / "out"))
        out = export(["CA_TPWRITE"], work, KarelRequest(make_maketp_probe.robot()), log=print)
        if out.compiled != ["CA_TPWRITE"]:
            raise RuntimeError(f"CA_TPWRITE not compiled: {out.problem or out.refused}")
        found["version"] = out.version
        for name in names:
            roboguide.release(name)
        roboguide.select()
        for name in names:
            _ftp(f"DELE {name.lower()}.tp")
        _ftp("DELE ca_tpwrite.pc")
        _ftp("DELE ca_tpwrite.vr")
        try:
            found["ca_tpwrite_load"] = _ftp("STOR", work / "ca_tpwrite.pc") or "loaded"
            for name in names:
                found[f"{name}_load"] = roboguide.load(PROBE / f"{name}.LS") or "loaded"
            for key, program, values, _line in cases():
                _set(numbers, values)
                found[f"{key}_run"] = roboguide.run(program, 60)
                found[key] = last_line()
            return found
        finally:
            roboguide.select()
            for name in names:
                roboguide.release(name)
            roboguide.select()
            for name in names:
                _ftp(f"DELE {name.lower()}.tp")
            _ftp("DELE ca_tpwrite.pc")
            _ftp("DELE ca_tpwrite.vr")  # its variables, left after the program (the .va view goes with them)


def run() -> str:
    """Measure on ROBOGUIDE, store the result (results/tpwrite_roboguide.txt), check it: '' when as measured."""
    found = measure()
    RESULT.parent.mkdir(parents=True, exist_ok=True)
    RESULT.write_text("".join(f"{k} {v}\n" for k, v in found.items()), encoding="ascii")
    print(RESULT.read_text(encoding="ascii"))
    return check()


# -- check ------------------------------------------------------------------------------------------------------------


def stored(path: Path = RESULT) -> dict[str, str]:
    return dict((line.split(" ", 1) + [""])[:2] for line in path.read_text(encoding="ascii").splitlines())


# The robot's registers are 32-bit reals: the lines expected from it are RAPID's texts of the value a register holds
# (RobotWare 8 keeps more digits: 12345678.9 is not whole there, it is in a register).
def verdict(robot: dict[str, str], written: dict[str, str]) -> str:
    wrong = []
    if written.get("run") != "done":
        wrong.append(f"RobotStudio: {written.get('run')}")
    for key, _expr, kind, value in RAPID_CASES:
        if written.get(key) != crossarm_text(kind, value):
            wrong.append(f"{key}: RAPID '{written.get(key)}', CrossArm '{crossarm_text(kind, value)}'")
    loads = [f"{k[:-5]}: {v}" for k, v in robot.items() if k.endswith("_load") and v != "loaded"]
    wrong += loads
    for key, program, _values, line in cases():
        if robot.get(f"{key}_run") != "done" or robot.get(key) != line:
            wrong.append(f"{key} ({program}): {robot.get(f'{key}_run')}, '{robot.get(key)}' where RAPID writes '{line}'")
    return "; ".join(wrong)


def summary(robot: dict[str, str]) -> str:
    return (f"{len(RAPID_CASES)} RAPID texts (RobotStudio) as CrossArm writes them; {len(cases())} TPWrite lines"
            f" written by CA_TPWRITE (compiled for {robot.get('version')}) as RAPID writes them")


def check() -> str:
    robot, written = stored(RESULT), stored(RAPID_RESULT)
    problem = verdict(robot, written)
    print(f"FAIL {problem}" if problem else f"tpwrite probe: as measured ({summary(robot)})")
    return problem


if __name__ == "__main__":
    {"write": write, "rapid": rapid, "run": run, "check": check}[sys.argv[1] if len(sys.argv) > 1 else "write"]()
