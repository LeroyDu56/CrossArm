# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""Load a whole CrossArm conversion on a ROBOGUIDE virtual robot, check it, then remove it again.

What an integrator does first on the cell, done on the simulator: every program of the output folder is
loaded in the order the report gives (the KAREL programs of the KAREL folder, then SETUP_FRAMES, then the
.LS of every task folder), each refusal is noted (error code, program, line), each program is read back and
compared with its file (instruction for instruction, but for the comments the robot shows in its registers),
every CALL is checked against the programs the robot then has, and every program of the conversion is deleted at
the end (also when a load fails, and also one of the same name the robot had before).

    CROSSARM_RG_WEB=80 python tools/load_all.py crossarm_<name> [more output folders] [--batch N] [--keep]
                                                [--no-preflight] [--bg TAG]

A CALL to a program the integrator provides (`external_routines` of crossarm_mapping.json, with a "program")
is listed apart: it is expected missing. `--batch N` loads N programs at a time and removes them before the next
batch (for a cell short of memory or of program slots; the CALL check then counts every program loaded in any
batch). `--keep` leaves the programs on the robot. Exit code 0 when everything loaded and every CALL resolves.
The cell is checked first and put back at the end (tools/cells.py preflight / restore: the robot, its options, no
program but its own; --no-preflight: not). --bg TAG: in the background (tools/bg.py: python tools/bg.py wait TAG).
The same channels on a real robot would change its programs: use it on a simulator only.
"""

import json
import math
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bg
import roboguide

_CALL = re.compile(r"^\s*\d+:\s*(?![!/])[^!\n]*?\b(?:CALL|RUN) ([A-Z][A-Z0-9_]*)", re.MULTILINE)  # not in a remark
SETUP = "SETUP_FRAMES"


@dataclass
class Plan:
    """What to load, in order, and what the programs call."""

    karel: list[Path] = field(default_factory=list)  # .pc, loaded first
    programs: list[Path] = field(default_factory=list)  # .LS, SETUP_FRAMES first
    provided: set[str] = field(default_factory=set)  # programs the integrator writes: not in the output
    missing_pc: list[Path] = field(default_factory=list)  # a .kl with no .pc (ktrans was not there)

    @property
    def files(self) -> list[Path]:
        return self.karel + self.programs


def plan(folders: list[Path]) -> Plan:
    """The files of conversion output folders, in loading order. A folder holds .LS files and, for a backup with
    several tasks, one sub-folder per task; KAREL/ holds the .kl and the .pc ktrans made of them."""
    result = Plan()
    seen: dict[str, Path] = {}
    for folder in folders:
        for kl in sorted(folder.glob("KAREL/*.kl")):
            pc = kl.with_suffix(".pc")
            if pc.exists():
                result.karel.append(pc)
            elif "%INCLUDE" not in kl.read_text("ascii", "replace") and kl.stem != "ca_lib":
                result.missing_pc.append(kl)
        for path in sorted([*folder.glob("*.LS"), *folder.glob("*/*.LS")], key=lambda p: (p.stem != SETUP, p.stem)):
            if path.parent.name in ("TP", "KAREL"):
                continue
            if path.stem.upper() in seen and seen[path.stem.upper()].read_bytes() != path.read_bytes():
                raise ValueError(f"two different programs named {path.stem}: {seen[path.stem.upper()]} and {path}")
            if path.stem.upper() not in seen:
                seen[path.stem.upper()] = path
                result.programs.append(path)
        for mapping in [folder / "crossarm_mapping.json", *folder.glob("*/crossarm_mapping.json")]:
            if mapping.exists():
                routines = json.loads(mapping.read_text("utf-8")).get("external_routines") or {}
                result.provided |= {r["program"].upper() for r in routines.values()
                                    if isinstance(r, dict) and r.get("program")}  # fmt: skip
    result.programs.sort(key=lambda p: p.stem != SETUP)  # stable: SETUP_FRAMES first, then by folder
    return result


def calls(path: Path) -> set[str]:
    """The programs a .LS calls (CALL NAME, CALL NAME(...), RUN NAME)."""
    section = path.read_bytes().decode("ascii", "replace").split("/MN", 1)[-1].split("/POS", 1)[0]
    return set(_CALL.findall(section))


def unresolved(programs: list[Path], on_robot: set[str], provided: set[str]) -> tuple[dict, dict]:
    """(calls to a program the robot does not have, calls to a program the integrator provides), as
    {called: [callers]}."""
    missing: dict[str, list[str]] = {}
    expected: dict[str, list[str]] = {}
    for path in programs:
        for name in sorted(calls(path) - on_robot):
            (expected if name in provided else missing).setdefault(name, []).append(path.stem)
    return missing, expected


def robot_programs() -> set[str]:
    """The TP and KAREL programs the robot has, upper case."""
    ftp = roboguide._ftp()
    try:
        names = ftp.nlst()
    finally:
        ftp.quit()
    return {n.rsplit(".", 1)[0].upper() for n in names if n.lower().endswith((".tp", ".pc"))}


def instructions(text: str) -> list[str]:
    """The /MN lines of a .LS, as the robot gives them back and as CrossArm writes them alike: without the comments
    the robot shows in its registers and frames (R[11:Count], PR[61,1:Base]), nor the padding before the ';'."""
    section = text.split("/MN", 1)[-1].split("/POS", 1)[0]
    unnamed = r"\b([A-Z]+)\[(\d+(?:,\d+)?):[^\]]*\]"
    lines = (re.sub(unnamed, r"\1[\2]", line.strip()) for line in section.splitlines())
    return [re.sub(r"\s+;$", " ;", line) for line in lines if line]


_NUMBER = re.compile(r"(?<![\w\[.])-?\d+\.\d*|(?<![\w\[.])-?\.\d+")


def same_line(robot_line: str, file_line: str) -> bool:
    """Whether the robot holds the line as written. Two forms read back otherwise, the same instruction:
    an empty text argument is shown '...' (CALL X('') measured: the program receives length 0), and a constant
    is kept as a 32-bit float, listed cut to 6 significant digits and 3 decimals (262.4 reads back 262.399,
    2125.268 reads back 2125.26; measured: R[n]=2125.268 run gives 2125.268066)."""
    robot_line = robot_line.replace("'...'", "''")
    if robot_line == file_line:
        return True
    if _NUMBER.sub("#", robot_line) != _NUMBER.sub("#", file_line):
        return False

    def close(shown: float, written: float) -> bool:
        digit = 10.0 ** (math.floor(math.log10(abs(written))) - 5) if written else 0.0  # 6th significant digit
        return abs(shown - written) <= max(0.001, digit) * 1.01 + 1e-6 * abs(written)

    pairs = zip(_NUMBER.findall(robot_line), _NUMBER.findall(file_line))
    return all(close(float(a), float(b)) for a, b in pairs)


def stored_differs(path: Path, stored_text: str | None = None) -> str:
    """'' when the robot holds the program as the file has it, else the first line that differs."""
    mine = instructions(path.read_bytes().decode("ascii", "replace"))
    stored = instructions(roboguide.page(f"md/{path.stem.upper()}.LS") if stored_text is None else stored_text)
    for robot_line, file_line in zip(stored, mine):
        if not same_line(robot_line, file_line):
            return f"robot `{robot_line}`, file `{file_line}`"
    return "" if len(stored) == len(mine) else f"{len(stored)} lines on the robot, {len(mine)} in the file"


def _new_errors(before: set[str] | None) -> str:
    after = roboguide._alarms()
    if before is None or after is None:
        return ""
    lines = [" ".join(line.split('"')[1:3]).strip() for line in after - before]
    return "; ".join(dict.fromkeys(line for line in lines if line))


class _Log:
    """The robot's error log as last read: a refusal is told by the entries added since (a load the robot takes
    logs nothing, so the log is read again only after a refusal)."""

    def __init__(self) -> None:
        self.seen = roboguide._alarms()

    def load(self, path: Path) -> str:
        """'' when the robot took the file, else the refusal: the FTP reply and the errors the robot logged."""
        reason = roboguide.load(path)
        if not reason:
            return ""
        if "ASBN-" not in reason:  # roboguide.load found the line already otherwise
            time.sleep(0.3)
            logged = _new_errors(self.seen)
            reason = f"{reason}: {logged}" if logged else reason
        self.seen = roboguide._alarms()
        return reason


def remove(names: list[str]) -> list[str]:
    """Delete programs (.tp, or .pc with its .vr); the names it could not delete."""
    roboguide.select()  # the program run or loaded last may stay selected, and cannot be deleted
    left = []
    ftp = roboguide._ftp()
    try:
        present = {n.lower() for n in ftp.nlst()}
        for name in names:
            files = [f for f in (f"{name.lower()}.tp", f"{name.lower()}.pc", f"{name.lower()}.vr") if f in present]
            for file in files:
                try:
                    ftp.delete(file)
                except Exception as exc:  # noqa: BLE001 - reported, the others are still deleted
                    left.append(f"{file} ({exc})")
    finally:
        ftp.quit()
    return left


def main(argv: list[str]) -> int:
    if bg.detach(argv, __file__):
        return 0
    keep = "--keep" in argv
    batch = int(argv[argv.index("--batch") + 1]) if "--batch" in argv else 0
    folders = [Path(a) for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or argv[i - 1] != "--batch")]
    if not folders or not all(f.is_dir() for f in folders):
        print(__doc__)
        return 2
    import cells

    check = None if "--no-preflight" in argv else cells.preflight(rg=True, rs=False, registers=False)
    if check and not check.ok("roboguide"):
        print("\n".join(check.lines()))
        return 2
    try:
        robot = roboguide.model()
        before = robot_programs()
    except OSError as exc:
        print(f"robot not answering at {roboguide.WEB} / FTP {roboguide.HOST}:{roboguide.FTP_PORT}: {exc}")
        return 2
    todo = plan(folders)
    clash = sorted(p.stem.upper() for p in todo.files if p.stem.upper() in before)
    print(f"robot {robot}: {len(before)} programs before; {len(todo.karel)} KAREL + {len(todo.programs)} TP"
          f" to load" + (f"; already on the robot (replaced, then deleted at the end): {', '.join(clash)}" if clash else ""))  # fmt: skip
    for kl in todo.missing_pc:
        print(f"  {kl.name}: no .pc (ktrans not there?), not loaded")
    started = time.monotonic()
    refused: list[tuple[str, str]] = []
    loaded: set[str] = set()
    files = todo.files
    size = batch or len(files) or 1
    log = _Log()
    changed: list[tuple[str, str]] = []
    try:
        for first in range(0, len(files), size):
            part = files[first : first + size]
            bg.step(f"load {first + 1}-{first + len(part)} of {len(files)}")
            done = []
            for path in part:
                reason = log.load(path)
                if reason:
                    refused.append((path.name, reason))
                    print(f"  REFUSED {path.name}: {reason}")
                else:
                    done.append(path.stem.upper())
            bg.step(f"read back {first + 1}-{first + len(part)} of {len(files)}")
            for path in part:  # read back: the robot holds what the file says
                why = stored_differs(path) if path.suffix == ".LS" and path.stem.upper() in done else ""
                if why:
                    changed.append((path.name, why))
                    print(f"  CHANGED {path.name}: {why}")
            loaded |= set(done)
            if batch and not keep and first + size < len(files):
                for name in remove(done):
                    print(f"  not deleted: {name}")
        on_robot = robot_programs() | loaded
    finally:
        bg.step("remove")
        left = [] if keep else remove(sorted({p.stem.upper() for p in files}))
        if check and not keep:
            for line in cells.restore(check.photo):
                print(f"  {line}")
    missing, expected = unresolved(todo.programs, on_robot, todo.provided)
    for name, callers in sorted(missing.items()):
        print(f"  CALL {name}: no such program (called by {', '.join(callers[:6])}"
              f"{' and more' if len(callers) > 6 else ''})")  # fmt: skip
    for name, callers in sorted(expected.items()):
        print(f"  CALL {name}: to provide (external_routines), called by {len(callers)} program(s)")
    for name in left:
        print(f"  not deleted: {name}")
    after = robot_programs()
    print(f"{len(loaded)}/{len(files)} loaded, {len(refused)} refused, {len(changed)} changed by the robot,"
          f" {len(missing)} CALL unresolved,"
          f" {len(expected)} to provide; {'kept on the robot' if keep else f'robot back to {len(after)} programs'}"
          f" ({time.monotonic() - started:.0f} s)")  # fmt: skip
    return 0 if not refused and not changed and not missing and not todo.missing_pc else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
