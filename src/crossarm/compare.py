# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""Two conversions compared program by program: what changes on the robot (crossarm diff OLD NEW, and the report's
"Since the previous conversion"). The ONLY place the comparison is made; it reads the two folders, never writes.

What is compared, for each task (an output of several tasks has a folder per task; a pack, crossarm_pack.json, holds
the programs only, and is compared as one set of programs, the other side's tasks put together):

- the programs (.LS): added, removed, changed. A program is compared as the robot runs it: its instructions, its
  positions (P[n], within taught.TOLERANCE_MM and TOLERANCE_DEG) and the header fields that change how it runs.
  The dates, the line count, the sizes, the licence mark (the remarks every program starts with: an evaluation
  copy's or a licence's) and the RAPID line a TODO remark names ("!TODO l.54 ...": a line added above it moves
  it) are not: converting the same backup twice gives no difference. A changed program says
  its lines added and removed, its TODO then and now, its positions changed;
- the numbering (crossarm_mapping.json): every key holding a number or a program name, under every table
  (registers, flags, signals, frames, programs, limits...). A key whose number changed is renumbered, said with
  its two values; a key there only once is added or removed;
- the points (crossarm_points.json), by the RAPID they come from: a point whose value or frames changed is
  changed (how far it moved); the same point under another P[n] or in another program is renumbered;
- CrossArm's KAREL programs (KAREL/, --karel): added, removed, changed.
"""

import difflib
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path

from crossarm.convert import run_summary
from crossarm.convert.taught import POINTS_FILE, PointsFile, difference, read_points, same
from crossarm.fanuc.ktrans import FOLDER as KAREL_FOLDER
from crossarm.fanuc.ls_parser import LSFormatError, parse_ls
from crossarm.fanuc.maketp import FOLDER as TP_FOLDER
from crossarm.fanuc.tp import Motion, Position
from crossarm.licence import LicenceStatus

MAPPING = "crossarm_mapping.json"
PACK_FOLDER = "PACK"  # crossarm.pack.FOLDER (not imported: the pack module imports the reports)
PACK_MANIFEST = "crossarm_pack.json"  # crossarm.pack.MANIFEST
LINES = 30  # what `crossarm diff` prints of one task, at most (unless --all)
SHOWN_PROGRAMS = 15
SHOWN_NUMBERS = 5
SHOWN_POINTS = 4

# The licence mark every program starts with (pipeline._marked): not part of what the robot runs.
_EVALUATION_MARK = tuple("!" + text for text in LicenceStatus(None).remarks())
_LICENCE_MARK = "!crossarm licence "
_TODO_LINE = re.compile(r"^!TODO l\.\d+ ")
_HEADER_LINES = ("CREATE", "MODIFIED", "LINE_COUNT", "PROG_SIZE", "MEMORY_SIZE", "FILE_NAME")

# How a mapping table's numbers are said: "R[12]"; a table not listed says its name and the value.
_TABLES = {
    "registers": "R[{}]", "flags": "F[{}]", "string_registers": "SR[{}]", "digital_outputs": "DO[{}]",
    "digital_inputs": "DI[{}]", "group_outputs": "GO[{}]", "group_inputs": "GI[{}]", "analog_outputs": "AO[{}]",
    "timers": "TIMER[{}]", "uframes": "UFRAME[{}]", "utools": "UTOOL[{}]", "point_registers": "PR[{}]",
    "frame_registers": "PR[{}]", "payloads": "PAYLOAD[{}]", "number_arrays": "R[{}..]", "flag_arrays": "F[{}..]",
    "point_arrays": "PR[{}..]", "programs": "{}", "limits": "{}",
}  # fmt: skip


# ---------------------------------------------------------------------------
# What a conversion wrote
# ---------------------------------------------------------------------------


@dataclass
class Unit:
    """What one conversion of one task wrote, or the programs of a pack."""

    name: str  # the task; "" when not known (a pack, an output of one task without its summary)
    programs: dict[str, str]  # NAME (upper case) -> the .LS text
    mapping: dict | None = None  # crossarm_mapping.json
    points: PointsFile | None = None  # crossarm_points.json
    summary: dict | None = None  # crossarm_summary.json
    problems: list[str] = field(default_factory=list)  # files there but not read


@dataclass
class Side:
    """One of the two folders compared."""

    path: Path
    pack: bool
    units: list[Unit]
    karel: dict[str, str | None] = field(default_factory=dict)  # NAME -> the .kl text, None: compiled (.pc) only
    version: str = ""  # the CrossArm that wrote it, and when ("" when not known)
    date: str = ""

    def describe(self) -> str:
        what = "commissioning pack" if self.pack else "output"
        when = f"CrossArm {self.version}" if self.version else ""
        if self.date:
            when += f", {self.date.replace('T', ' ')[:16]}"
        return f"{self.path} ({what}{': ' + when if when else ''})"


def _text(path: Path) -> str:
    data = path.read_bytes()
    try:
        return data.decode("ascii")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _holds_programs(folder: Path) -> bool:
    return any(folder.glob("*.LS")) or (folder / MAPPING).is_file()


def read_unit(folder: Path, name: str | None = None) -> Unit | None:
    """The programs, numbering and points a conversion wrote in `folder` (a task's folder, or an output of one task);
    None when it holds none. `name`: the task, else the one its summary names."""
    folder = Path(folder)
    if not folder.is_dir() or not _holds_programs(folder):
        return None
    summary = run_summary.read_summary(folder / run_summary.SUMMARY_JSON)
    unit = Unit(name if name is not None else str((summary or {}).get("task", "")), {}, summary=summary)
    for path in sorted(folder.glob("*.LS")):
        unit.programs.setdefault(path.stem.upper(), _text(path))
    if (folder / MAPPING).is_file():
        try:
            data = json.loads((folder / MAPPING).read_text(encoding="utf-8"))
            unit.mapping = data if isinstance(data, dict) else None
        except ValueError as exc:
            unit.problems.append(f"{MAPPING} not read: {exc}")
    if (folder / POINTS_FILE).is_file():
        try:
            unit.points = read_points(folder / POINTS_FILE)
        except ValueError as exc:
            unit.problems.append(f"{POINTS_FILE} not read: {exc}")
    return unit


def _karel(folder: Path) -> dict[str, str | None]:
    out: dict[str, str | None] = {}
    if not folder.is_dir():
        return out
    for path in sorted(folder.iterdir()):
        if path.suffix.lower() == ".kl":
            out[path.stem.upper()] = _text(path)
        elif path.suffix.lower() == ".pc":
            out.setdefault(path.stem.upper(), None)
    return out


def read_side(path: Path) -> Side:
    """A CrossArm output folder (with a folder per task when several), one task's folder, or a commissioning pack.
    ValueError when it is none of them."""
    path = Path(path)
    if not path.is_dir():
        raise ValueError(f"{path}: not a folder: give a CrossArm output folder, or its {PACK_FOLDER} folder")
    if (path / PACK_MANIFEST).is_file():
        return _read_pack(path)
    units = []
    root = read_unit(path)
    if root is not None:
        units.append(root)
    for sub in sorted(p for p in path.iterdir() if p.is_dir() and p.name not in (PACK_FOLDER, TP_FOLDER, KAREL_FOLDER)):
        unit = read_unit(sub)
        if unit is not None:
            unit.name = unit.name or sub.name
            units.append(unit)
    if not units:
        raise ValueError(f"{path}: no .LS program in it: not a CrossArm output folder or commissioning pack")
    side = Side(path, False, units, _karel(path / KAREL_FOLDER))
    summary = next((u.summary for u in units if u.summary), None)
    if summary:
        side.version, side.date = str(summary.get("crossarm", "")), str(summary.get("date", ""))
    return side


def _read_pack(path: Path) -> Side:
    try:
        manifest = json.loads((path / PACK_MANIFEST).read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ValueError(f"{path / PACK_MANIFEST}: not read: {exc}") from exc
    unit = Unit("", {})
    for relative in [*manifest.get("setup", []), *manifest.get("programs", [])]:
        file = path / relative
        if file.is_file():
            unit.programs.setdefault(file.stem.upper(), _text(file))
        else:
            unit.problems.append(f"{relative}: listed in {PACK_MANIFEST}, not in the pack")
    karel: dict[str, str | None] = {}
    for folder in sorted(p for p in path.iterdir() if p.is_dir() and p.name.endswith("_KAREL")):
        karel.update(_karel(folder))
    return Side(path, True, [unit], karel, str(manifest.get("crossarm", "")))


def _together(side: Side) -> Unit:
    """Every task's programs as one set (compared with a pack, which holds them so)."""
    if side.pack:
        return side.units[0]
    unit = Unit("", {})
    for task in side.units:
        for name, text in task.programs.items():
            unit.programs.setdefault(name, text)
        unit.problems += task.problems
    return unit


# ---------------------------------------------------------------------------
# One program
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _Shape:
    """A program as the robot runs it."""

    lines: tuple[str, ...]
    positions: dict[int, Position]
    header: tuple
    todo: int


def _line(line) -> str:
    if isinstance(line, Motion):
        via = f"{line.via} " if line.via else ""
        return f"{line.kind} {via}{line.target} {line.speed} {line.termination}" + (f" {line.options}" if line.options else "")
    return _TODO_LINE.sub("!TODO l.? ", line.text)


def _unmarked(lines: list[str]) -> list[str]:
    if tuple(lines[:2]) == _EVALUATION_MARK or (lines and lines[0].startswith(_LICENCE_MARK)):
        return lines[2:]
    return lines


def _shape(text: str) -> _Shape:
    try:
        program = parse_ls(text.strip())
    except LSFormatError:  # not one CrossArm wrote: compared as text, its dates left out
        lines = [line.strip() for line in text.splitlines()
                 if line.strip() and not line.strip().startswith(_HEADER_LINES)]  # fmt: skip
        return _Shape(tuple(lines), {}, (), sum(1 for line in lines if "!TODO" in line))
    lines = _unmarked([_line(line) for line in program.lines])
    a = program.attributes
    header = (program.macro, program.condition, a.comment, a.protect, a.default_group, a.appl, a.version,
              a.stack_size, a.task_priority, a.time_slice, a.busy_lamp_off, a.abort_request, a.pause_request,
              a.control_code, a.local_registers)  # fmt: skip
    return _Shape(tuple(lines), {p.number: p for p in program.positions}, header,
                  sum(1 for line in lines if line.startswith("!TODO")))  # fmt: skip


def _same_position(a: Position, b: Position) -> bool:
    return (a.uf, a.ut) == (b.uf, b.ut) and same(a.value, b.value)


@dataclass(frozen=True)
class ProgramChange:
    """One program added, removed or changed."""

    name: str
    status: str  # "added" | "removed" | "changed" | "renamed" (the mapping gives its routine another name)
    lines: int = 0  # its lines (added, removed); else the lines added
    removed: int = 0  # changed: the lines removed
    todo: tuple[int, int] = (0, 0)  # then, now
    positions: int = 0  # changed: P[n] changed, added or removed
    header: bool = False  # changed: a header field that changes how it runs
    was: str = ""  # renamed: its name then

    def text(self) -> str:
        if self.status == "added":
            return f"+ {self.name}: new, {_plural(self.lines, 'line')}" + (f", {self.todo[1]} TODO" if self.todo[1] else "")
        if self.status == "removed":
            return f"- {self.name}: no longer written"
        parts = []
        if self.lines or self.removed:
            parts.append(f"{_plural(self.lines, 'line')} added, {self.removed} removed")
        if self.todo[0] != self.todo[1]:
            parts.append(f"TODO {self.todo[0]} -> {self.todo[1]}")
        if self.positions:
            parts.append(f"{_plural(self.positions, 'position')} (P[n]) changed")
        if self.header:
            parts.append("header changed")
        if self.status == "renamed":
            return f"~ {self.was} -> {self.name}: renamed" + "".join(f"; {part}" for part in parts)
        return f"~ {self.name}: " + "; ".join(parts)


def compare_program(name: str, old: str, new: str) -> ProgramChange | None:
    """What changed in a program between two conversions; None when it runs the same."""
    a, b = _shape(old), _shape(new)
    added = removed = 0
    if a.lines != b.lines:
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a.lines, b.lines, autojunk=False).get_opcodes():
            if op in ("replace", "delete"):
                removed += i2 - i1
            if op in ("replace", "insert"):
                added += j2 - j1
    positions = sum(1 for n in set(a.positions) | set(b.positions)
                    if n not in a.positions or n not in b.positions or not _same_position(a.positions[n], b.positions[n]))  # fmt: skip
    header = a.header != b.header
    if not (added or removed or positions or header):
        return None
    return ProgramChange(name, "changed", added, removed, (a.todo, b.todo), positions, header)


# ---------------------------------------------------------------------------
# One task
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Renumbered:
    table: str
    key: str
    then: object
    now: object

    def text(self) -> str:
        pattern = _TABLES.get(self.table)
        if pattern is None:
            return f"{self.table} {self.key}: {self.then} -> {self.now}"
        lead = f"limit {self.key}" if self.table == "limits" else (
            f"program of {self.key}" if self.table == "programs" else self.key)  # fmt: skip
        return f"{lead}: {pattern.format(self.then)} -> {pattern.format(self.now)}"


@dataclass(frozen=True)
class PointChange:
    point: str  # the RAPID it comes from, and its routine
    then: str  # "MAIN P[3]"
    now: str
    how: str  # changed: how far it moved; renumbered: ""

    def text(self) -> str:
        if self.how:
            return f"{self.point}, {self.now}: {self.how}"
        return f"{self.point}: {self.then} -> {self.now}"


@dataclass
class UnitDiff:
    """What changed in one task between two conversions."""

    name: str
    only: str = ""  # "old" | "new": the task is in one of them only
    programs: int = 0  # in the new conversion (the old one when only there)
    identical: int = 0
    changes: list[ProgramChange] = field(default_factory=list)
    sources: str = ""  # "same RAPID files", "2 RAPID files differ": when both say
    numbering: bool = False  # both have a mapping file: compared
    renumbered: list[Renumbered] = field(default_factory=list)
    keys_added: int = 0
    keys_removed: int = 0
    points: bool = False  # both have a points file: compared
    points_changed: list[PointChange] = field(default_factory=list)
    points_renumbered: list[PointChange] = field(default_factory=list)
    points_added: int = 0
    points_removed: int = 0
    problems: list[str] = field(default_factory=list)
    programs_only: bool = False  # a pack on one side: numbering and points not there to compare

    def of(self, status: str) -> list[ProgramChange]:
        return [c for c in self.changes if c.status == status]

    @property
    def different(self) -> bool:
        return bool(self.only or self.changes or self.renumbered or self.keys_added or self.keys_removed
                    or self.points_changed or self.points_renumbered or self.points_added or self.points_removed)  # fmt: skip

    def counts(self) -> str:
        """'2 changed, 1 added, 1 removed, 9 identical', or 'all 12 identical'."""
        if not self.changes:
            return f"all {self.programs} identical" if self.programs != 1 else "the one program identical"
        parts = [f"{len(self.of(s))} {s}" for s in ("changed", "renamed", "added", "removed") if self.of(s)]
        return ", ".join(parts + [f"{self.identical} identical"])

    def numbering_line(self) -> str:
        if not self.numbering:
            return ""
        if not (self.renumbered or self.keys_added or self.keys_removed):
            return "numbering: unchanged"
        parts = [f"{len(self.renumbered)} renumbered"] if self.renumbered else []
        parts += [f"{self.keys_added} key{'s' if self.keys_added != 1 else ''} added"] if self.keys_added else []
        parts += [f"{self.keys_removed} removed"] if self.keys_removed else []
        return "numbering: " + ", ".join(parts)

    def points_line(self) -> str:
        if not self.points:
            return ""
        counts = [(len(self.points_changed), "changed"), (len(self.points_renumbered), "renumbered"),
                  (self.points_added, "new"), (self.points_removed, "gone")]  # fmt: skip
        parts = [f"{n} {what}" for n, what in counts if n]
        return "points: " + (", ".join(parts) if parts else "unchanged")

    def title(self) -> str:
        name = f"Task {self.name}" if self.name else "Programs"
        if self.only:
            return f"{name}: only in the {self.only} conversion ({_plural(self.programs, 'program')})"
        sources = f" ({self.sources})" if self.sources else ""
        if not self.different:
            what = " and numbering" if self.numbering else ""
            what = ", numbering and points" if self.numbering and self.points else what
            return f"{name}: identical: {_plural(self.programs, 'program')}{what}{sources}"
        return f"{name}: {'programs ' if self.name else ''}{self.counts()}{sources}"

    def lines(self, every: bool = False) -> list[str]:
        """What `crossarm diff` prints of this task: at most LINES lines unless `every`."""
        out = [self.title()]
        if self.only or not self.different:
            return out + [f"  {p}" for p in self.problems[: (len(self.problems) if every else 2)]]

        def listed(items: list, shown: int, indent: str, what: str) -> list[str]:
            if every or len(items) <= shown:
                return [f"{indent}{item.text()}" for item in items]
            return [f"{indent}{item.text()}" for item in items[:shown - 1]] + [
                f"{indent}... and {len(items) - shown + 1} more {what} (crossarm diff --all lists them)"]

        out += listed(self.changes, SHOWN_PROGRAMS, "  ", "programs")
        if self.numbering_line():
            out.append(f"  {self.numbering_line()}")
            out += listed(self.renumbered, SHOWN_NUMBERS, "    ", "renumbered")
        elif not self.programs_only:
            out.append(f"  numbering: not compared (no {MAPPING} on both sides)")
        if self.points_line():
            out.append(f"  {self.points_line()}")
            out += listed([*self.points_changed, *self.points_renumbered], SHOWN_POINTS, "    ", "points")
        out += [f"  {p}" for p in self.problems[: (len(self.problems) if every else 2)]]
        return out

    def report_lines(self, shown: int = 12) -> list[str]:
        """For the report: the programs changed, then the numbering and points, one short line each."""
        if not self.different:
            return []
        out = [c.text() for c in self.changes[:shown]]
        if len(self.changes) > shown:
            out.append(f"... and {len(self.changes) - shown} more programs: crossarm diff OLD NEW lists them all")
        if self.numbering_line():
            out.append(self.numbering_line() + "".join(f"; {r.text()}" for r in self.renumbered[:3])
                       + ("; ..." if len(self.renumbered) > 3 else ""))  # fmt: skip
        if self.points_line():
            moved = [*self.points_changed, *self.points_renumbered]
            out.append(self.points_line() + "".join(f"; {p.text()}" for p in moved[:3]) + ("; ..." if len(moved) > 3 else ""))
        return out

    def short(self) -> str:
        """For the window and the log: 'programs: 2 changed, 1 added'; 'programs identical'."""
        if not self.different:
            return "programs identical"
        parts = [f"{len(self.of(s))} {s}" for s in ("changed", "renamed", "added", "removed") if self.of(s)]
        if self.renumbered:
            parts.append(f"{len(self.renumbered)} renumbered")
        return "programs: " + (", ".join(parts) if parts else "the same, numbering or points changed")


def _numbers(mapping: dict) -> dict[tuple[str, str], tuple[str, object]]:
    """(table, KEY) -> (key as written, number or program name), for every table of a mapping file."""
    out: dict[tuple[str, str], tuple[str, object]] = {}
    for table, entries in mapping.items():
        if table.startswith("_") or not isinstance(entries, dict):
            continue
        for key, value in entries.items():
            if isinstance(value, (int, str)) and not isinstance(value, bool):
                out[(table, str(key).upper())] = (str(key), value)
    return out


def _point_name(record) -> str:
    rank = f" #{record.rank}" if record.rank > 1 else ""
    return f"{record.source}{rank} ({record.routine})"


def _frames(record) -> str:
    return f"UF {record.uf} UT {record.ut}" + (f" ({record.wobj}, {record.tool})" if record.wobj or record.tool else "")


def _renamed(old: Unit, new: Unit) -> dict[str, str]:
    """The programs the mappings give other names (their "programs" table): NAME then -> NAME now, both written."""
    if old.mapping is None or new.mapping is None:
        return {}
    then, now = (m.get("programs") if isinstance(m.get("programs"), dict) else {} for m in (old.mapping, new.mapping))
    out = {}
    for key, was in then.items():
        name = now.get(key)
        if isinstance(was, str) and isinstance(name, str) and was.upper() != name.upper():
            was, name = was.upper(), name.upper()
            if was in old.programs and was not in new.programs and name in new.programs and name not in old.programs:
                out[was] = name
    return out


def compare_units(old: Unit, new: Unit) -> UnitDiff:
    """What changed in one task between two conversions."""
    out = UnitDiff(new.name or old.name, programs=len(new.programs), problems=[*old.problems, *new.problems])
    renamed = _renamed(old, new)
    for was, name in renamed.items():
        change = compare_program(name, old.programs[was], new.programs[name])
        out.changes.append(replace(change, status="renamed", was=was) if change else ProgramChange(name, "renamed", was=was))
    for name in sorted((set(old.programs) | set(new.programs)) - set(renamed) - set(renamed.values())):
        if name not in old.programs:
            shape = _shape(new.programs[name])
            out.changes.append(ProgramChange(name, "added", len(shape.lines), todo=(0, shape.todo)))
        elif name not in new.programs:
            out.changes.append(ProgramChange(name, "removed", len(_shape(old.programs[name]).lines)))
        elif old.programs[name] == new.programs[name] or (change := compare_program(name, old.programs[name],
                                                                                   new.programs[name])) is None:  # fmt: skip
            out.identical += 1
        else:
            out.changes.append(change)
    order = {"changed": 0, "renamed": 1, "added": 2, "removed": 3}
    out.changes.sort(key=lambda c: (order[c.status], c.name))
    if old.summary and new.summary:
        then, now = old.summary.get("sources", {}), new.summary.get("sources", {})
        if isinstance(then, dict) and isinstance(now, dict) and then.get("fingerprint") and now.get("fingerprint"):
            differ = run_summary.files_differ(then.get("files") or {}, now.get("files") or {})
            out.sources = "same RAPID files" if then["fingerprint"] == now["fingerprint"] else (
                f"{_plural(differ, 'RAPID file')} differ{'s' if differ == 1 else ''}")  # fmt: skip
    if old.mapping is not None and new.mapping is not None:
        out.numbering = True
        then, now = _numbers(old.mapping), _numbers(new.mapping)
        for key in sorted(set(then) & set(now)):
            if then[key][1] != now[key][1]:
                out.renumbered.append(Renumbered(key[0], now[key][0], then[key][1], now[key][1]))
        out.keys_added, out.keys_removed = len(set(now) - set(then)), len(set(then) - set(now))
    if old.points is not None and new.points is not None:
        out.points = True
        then_points = {p.key: p for p in old.points.points}
        now_points = {p.key: p for p in new.points.points}
        for key in sorted(set(then_points) & set(now_points)):
            a, b = then_points[key], now_points[key]
            where_then, where_now = f"{a.program} P[{a.number}]", f"{b.program} P[{b.number}]"
            if not same(a.value, b.value) or _frames(a) != _frames(b):
                how = difference(a.value, b.value) if not same(a.value, b.value) else ""
                if _frames(a) != _frames(b):
                    how = (f"{how}, " if how else "") + f"frames {_frames(a)} -> {_frames(b)}"
                out.points_changed.append(PointChange(_point_name(b), where_then, where_now, how))
            elif where_then != where_now:
                out.points_renumbered.append(PointChange(_point_name(b), where_then, where_now, ""))
        out.points_added, out.points_removed = len(set(now_points) - set(then_points)), len(set(then_points) - set(now_points))
    return out


# ---------------------------------------------------------------------------
# Two folders
# ---------------------------------------------------------------------------


@dataclass
class Comparison:
    old: Side
    new: Side
    tasks: list[UnitDiff]
    together: bool  # a pack on one side: every task's programs compared as one set
    karel: list[str] = field(default_factory=list)  # "added CA_TPWRITE"...

    @property
    def different(self) -> bool:
        return bool(self.karel) or any(t.different for t in self.tasks)

    def lines(self, every: bool = False) -> list[str]:
        out = [f"old: {self.old.describe()}", f"new: {self.new.describe()}"]
        if self.together:
            out.append("A pack holds the programs only: every task's programs compared as one set; numbering and "
                       "points compared between output folders only.")  # fmt: skip
        for task in self.tasks:
            out += task.lines(every)
        if self.karel:
            out.append("KAREL programs: " + ", ".join(self.karel))
        out.append("Different." if self.different else
                   "Identical: the same programs" + ("" if self.together else ", numbering and points") + ".")  # fmt: skip
        return out

    def text(self, every: bool = False) -> str:
        return "\n".join(self.lines(every)) + "\n"


def _karel_changes(old: dict[str, str | None], new: dict[str, str | None]) -> list[str]:
    out = [f"{name} added" for name in sorted(set(new) - set(old))]
    out += [f"{name} removed" for name in sorted(set(old) - set(new))]
    out += [f"{name} changed" for name in sorted(set(old) & set(new))
            if old[name] is not None and new[name] is not None and old[name] != new[name]]  # fmt: skip
    return out


def _pairs(old: list[Unit], new: list[Unit]) -> Iterable[tuple[Unit | None, Unit | None]]:
    if len(old) == 1 and len(new) == 1:  # one task each: the same task, whatever the names say
        yield old[0], new[0]
        return
    then = {u.name.upper(): u for u in old}
    now = {u.name.upper(): u for u in new}
    for name in [*now, *(n for n in then if n not in now)]:
        yield then.get(name), now.get(name)


def compare_sides(old: Side, new: Side) -> Comparison:
    """Two outputs (or packs) compared task by task."""
    together = old.pack or new.pack
    olds, news = ([_together(old)], [_together(new)]) if together else (old.units, new.units)
    tasks = []
    for a, b in _pairs(olds, news):
        if a is None or b is None:
            unit = a or b
            tasks.append(UnitDiff(unit.name, only="old" if b is None else "new", programs=len(unit.programs)))
        else:
            tasks.append(compare_units(a, b))
        tasks[-1].programs_only = together
    return Comparison(old, new, tasks, together, _karel_changes(old.karel, new.karel))


def compare_folders(old: Path, new: Path) -> Comparison:
    return compare_sides(read_side(old), read_side(new))


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'s' if n != 1 else ''}"
