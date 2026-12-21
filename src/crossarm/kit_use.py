# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""convert --kit: a cell taking the programs and the numbers of its standard library from the library's kit.

The kit (crossarm.kit) converted the library once. A cell converted with it:

  - numbers the library's data as the kit does (impose()), so that every cell of a fleet uses the same registers,
    flags, signals, frames and program names for them. The cell's own mapping file keeps priority: a key it numbers
    otherwise keeps the cell's number, a kit number the file gives another key is left to the cell; each such
    conflict is said (warning, report, log), the cell is never renumbered to make room for the kit. Only the keys
    the cell uses are given the kit's number (worked out by converting the cell once without the kit): the numbers
    of library data the cell does not use stay free for the cell's own.
  - takes the kit's program for a routine of the library (take()) when its RAPID is the kit's (same fingerprint,
    crossarm.kit.fingerprint) AND the cell converts it into the very program the kit had (same digest,
    crossarm.kit.program_digest): the kit's file is then written as it is in the kit, completed by hand or not, and
    the TODO and warnings of that routine are the kit's, not the cell's. A routine whose RAPID differs from the
    kit's is said and converted with the cell; one whose RAPID is the kit's but which the cell converts otherwise
    (another number, a tool of the cell, a datum the cell gives another value) is said and converted with the
    cell. The kit's program is never applied silently.

A routine of the kit the cell does not call writes nothing. The library's modules stay read by the cell (its data,
its FUNC worked out at the calls): only the programs of the routines taken are replaced.

A routine of the cell the library calls (crossarm_kit.json "cell_routines": each cell writes its own) is the cell's
program, named as the kit's programs call it; a cell that declares none is told (a warning on the library's routine
calling it, whose call stays TODO), never left with a CALL to a program nobody writes.
"""

import json
from dataclasses import dataclass, field, replace
from pathlib import Path

from crossarm import __version__
from crossarm import kit as kits
from crossarm.convert import ConversionConfig, ConversionResult
from crossarm.convert.blockers import Blocker
from crossarm.convert.config import frame_key
from crossarm.convert.translate import Note
from crossarm.fanuc.ls_parser import LSFormatError, parse_ls
from crossarm.fanuc.tp import Instruction, Program
from crossarm.rapid import nodes as n
from crossarm.rapid import parse_file

# Each table of crossarm_mapping.json the kit numbers, and the controller resource its numbers are of (two tables
# of one resource must not give one number to two keys).
TABLES = {
    "registers": "R", "number_arrays": "R", "flags": "F", "flag_arrays": "F", "string_registers": "SR",
    "digital_outputs": "DO", "digital_inputs": "DI", "group_outputs": "GO", "group_inputs": "GI",
    "analog_outputs": "AO", "timers": "TIMER", "uframes": "UFRAME", "utools": "UTOOL", "point_registers": "PR",
    "frame_registers": "PR", "point_arrays": "PR", "payloads": "PAYLOAD", "programs": "PROGRAM",
}  # fmt: skip
_MARKS = ("!CrossArm EVALUATION copy", "!crossarm licence ")  # the licence mark the kit's programs start with


@dataclass
class Kit:
    """A kit as read for a conversion."""

    folder: Path
    name: str  # where it was made from
    data: dict
    routines: dict[tuple[str, str], dict]  # (MODULE, ROUTINE) upper case -> its entry of crossarm_kit.json
    modules: set[str]  # the kit's modules, upper case
    fingerprints: dict[tuple[str, str], str]  # (MODULE, ROUTINE) -> fingerprint, in this CrossArm's scheme
    remarks: list[str] = field(default_factory=list)  # what the cells are told of the kit itself


@dataclass(frozen=True)
class Conflict:
    table: str
    key: str
    kit: object  # the kit's number (name, for programs)
    cell: object  # the cell's number for that key, or None
    other: str = ""  # the cell's key that has the kit's number
    why: str = ""  # another reason the kit's number is not given

    def text(self) -> str:
        if self.why:
            return f"{self.table}.{self.key}: the kit gives it {self.kit}, {self.why}: numbered by the cell"
        if self.other:
            return (f"{self.table}.{self.key}: the kit gives it {self.kit}, which the cell's mapping file gives"
                    f" {self.other}: numbered by the cell")  # fmt: skip
        return f"{self.table}.{self.key}: the cell's mapping file gives {self.cell}, the kit {self.kit}: the cell's kept"


@dataclass
class Taken:
    routine: str  # MODULE.ROUTINE
    program: str
    file: str  # in the kit
    todo: int  # the kit's TODO for it (its notes, moved off the cell)
    left: int  # TODO lines still in the kit's file (0: completed by hand, or none)


@dataclass
class Use:
    """What --kit did for one task."""

    kit: Kit
    conflicts: list[Conflict]
    taken: list[Taken] = field(default_factory=list)
    differ: list[str] = field(default_factory=list)  # MODULE.ROUTINE: RAPID not the kit's, converted with the cell
    converted_here: list[tuple[str, str]] = field(default_factory=list)  # (MODULE.ROUTINE, why): same RAPID
    kit_notes: list[Note] = field(default_factory=list)  # the notes of the programs taken: the kit's
    missing: list[tuple[str, list[str]]] = field(default_factory=list)  # cell routines the cell lacks, their callers

    @property
    def kit_todo(self) -> int:
        return sum(1 for note in self.kit_notes if note.kind == "TODO")


def load(path: Path) -> Kit:
    """The kit of `path` (its folder or its crossarm_kit.json); ValueError when it is not one CrossArm reads."""
    path = Path(path)
    data = kits.read(path)
    folder = path if path.is_dir() else path.parent
    routines = {(str(r["module"]).upper(), str(r["name"]).upper()): r for r in data.get("routines", [])}
    modules = {str(m["name"]).upper() for m in data.get("modules", [])}
    remarks: list[str] = []
    if data.get("fingerprint") == kits.FINGERPRINT:
        prints = {key: str(r.get("fingerprint", "")) for key, r in routines.items()}
    else:  # made by a CrossArm fingerprinting otherwise: worked out again from the kit's RAPID
        prints = _again(folder, data)
        remarks.append(f"the kit's fingerprints are of another scheme ({data.get('fingerprint')}, this CrossArm"
                       f" {kits.FINGERPRINT}): " + ("worked out again from its RAPID folder" if prints else
                                                   "its RAPID folder is missing, every routine is converted"))  # fmt: skip
    if data.get("crossarm") != __version__:
        remarks.append(f"the kit was made by CrossArm {data.get('crossarm')}, this is {__version__}: a routine"
                       " this version converts otherwise is converted with the cell")  # fmt: skip
    return Kit(folder, str(data.get("source", folder.name)), data, routines, modules, prints, remarks)


def _again(folder: Path, data: dict) -> dict[tuple[str, str], str]:
    parsed = []
    for module in data.get("modules", []):
        file = folder / str(module.get("file", ""))
        if not file.is_file():
            return {}
        result = parse_file(file)
        if result.module is None:
            return {}
        parsed.append(result.module)
    prints = kits.Fingerprints(parsed)
    return {(m.name.upper(), r.name.upper()): prints.of(m, r) for m in parsed for r in m.routines}


# ---------------------------------------------------------------------------
# The kit's numbers, under the cell's mapping file
# ---------------------------------------------------------------------------


def used_keys(mapping_text: str) -> dict[str, set[str]]:
    """The keys of a crossarm_mapping.json text, by table (upper case; frames by their normalized value)."""
    data = json.loads(mapping_text)
    return {table: {_key(table, key) for key in data[table]} for table in TABLES if isinstance(data.get(table), dict)}


def _key(table: str, key: str) -> str:
    if table == "frame_registers":
        try:
            return frame_key(float(v) for v in key.split(","))
        except ValueError:
            return key.upper()
    return key.upper()


def impose(config: ConversionConfig, kit: Kit, used: dict[str, set[str]]) -> tuple[ConversionConfig, list[Conflict]]:
    """The configuration with the kit's numbers for the keys the cell uses (`used`) its mapping file does not
    number, and the conflicts between the two (said, the cell's kept)."""
    if bool(kit.data.get("karel")) != config.karel:
        made, now = ("with", "without") if kit.data.get("karel") else ("without", "with")
        remark = (f"the kit was made {made} --karel, this conversion is {now}: a routine converted otherwise for that"
                  " is converted with the cell")  # fmt: skip
        if remark not in kit.remarks:
            kit.remarks.append(remark)
    tables = {table: dict(getattr(config, table)) for table in TABLES}
    given: dict[str, dict[object, str]] = {}  # resource -> the cell's number -> its key (the mapping file's)
    for table, resource in TABLES.items():
        for key, number in getattr(config, table).items():
            given.setdefault(resource, {})[number] = key
    for program in config.external_routines.values():
        given.setdefault("PROGRAM", {})[program.program] = program.name.upper()
    for resource, numbers in config.reserved.items():
        for number in numbers:
            given.setdefault(resource, {}).setdefault(number, "a number used on the robot")
    conflicts: list[Conflict] = []
    for table, entries in kit.data.get("numbering", {}).items():
        resource = TABLES.get(table)
        if resource is None:
            continue
        for entry in entries:
            key = _key(table, str(entry["key"]))
            number = entry.get("name") if table == "programs" else entry.get("number")
            if key not in used.get(table, set()) or number is None:
                continue  # not used by this cell: its number stays free for the cell's own data
            if table == "programs":
                number = str(number).upper()
                if len(number) > config.program_name_max_length:
                    conflicts.append(Conflict(table, str(entry["key"]), number, None, why="longer than this cell's"
                                              f" program_name_max_length ({config.program_name_max_length})"))  # fmt: skip
                    continue
            if key in getattr(config, table):
                if getattr(config, table)[key] != number:
                    conflicts.append(Conflict(table, str(entry["key"]), number, getattr(config, table)[key]))
                continue
            other = given.get(resource, {}).get(number)
            if other is not None and other != key:
                conflicts.append(Conflict(table, str(entry["key"]), number, None, other))
                continue
            tables[table][key] = number
    return replace(config, **tables), conflicts


# ---------------------------------------------------------------------------
# The kit's programs, for the routines the cell converts as the kit did
# ---------------------------------------------------------------------------


def take(result: ConversionResult, kit: Kit, modules: list[n.Module], conflicts: list[Conflict]) -> Use:
    """Replace in `result` the programs of the routines of the library the cell converted into the kit's own
    program by the kit's files; say the others (warnings). The notes of the programs taken move to Use.kit_notes."""
    use = Use(kit, conflicts)
    for conflict in conflicts:
        result.notes.append(Note("", None, "WARNING", f"kit {kit.name}: {conflict.text()}", Blocker.OTHER))
    for remark in kit.remarks:
        result.notes.append(Note("", None, "WARNING", f"kit {kit.name}: {remark}", Blocker.OTHER))
    library = [m for m in modules if m.name.upper() in kit.modules]
    prints = kits.Fingerprints(library)
    same: dict[tuple[str, str], bool] = {}
    for module in library:
        for routine in module.routines:
            key = (module.name.upper(), routine.name.upper())
            if key in kit.routines:
                same[key] = kit.fingerprints.get(key) == prints.of(module, routine)
    taken_programs: set[str] = set()
    for i, info in enumerate(result.programs):
        key = (info.module.upper(), info.routine.upper())
        entry = kit.routines.get(key)
        if entry is None or not info.routine:
            continue
        name = f"{entry['module']}.{entry['name']}"
        if not same.get(key, False):
            use.differ.append(name)
            result.notes.append(Note(info.program.name, None, "WARNING", f"{name} differs from the kit {kit.name}"
                                     " (its RAPID is not the kit's): converted with this cell", Blocker.OTHER))  # fmt: skip
            continue
        why = _not_taken(entry, info.program, kit)
        if why:
            use.converted_here.append((name, why))
            result.notes.append(Note(info.program.name, None, "WARNING", f"{name}: same RAPID as in the kit"
                                     f" {kit.name}, {why}: converted with this cell", Blocker.OTHER))  # fmt: skip
            continue
        program = _kit_program(kit.folder / str(entry["file"]))
        result.programs[i] = replace(info, program=program,
                                     sources=info.sources if len(program.lines) == len(info.program.lines) else ())  # fmt: skip
        left = sum(1 for line in program.lines if isinstance(line, Instruction) and line.text.startswith("!TODO"))
        use.taken.append(Taken(name, program.name, str(entry["file"]), int(entry.get("todo", 0)), left))
        taken_programs.add(info.program.name.upper())
    _missing_cell_routines(result, kit, modules, use)
    use.kit_notes = [note for note in result.notes if note.program.upper() in taken_programs]
    result.notes[:] = [note for note in result.notes if note.program.upper() not in taken_programs]
    return use


def _missing_cell_routines(result: ConversionResult, kit: Kit, modules: list[n.Module], use: Use) -> None:
    """The routines of the cell the kit's programs call that this cell does not declare, for the library's routines
    it converts: said on each caller (its call stays TODO, its program is the cell's: converted otherwise)."""
    declared = {r.name.upper() for m in modules for r in m.routines}
    programs = {f"{info.module}.{info.routine}".upper(): info.program.name for info in result.programs if info.routine}
    for entry in kit.data.get("cell_routines", []):
        name = str(entry.get("name", ""))
        if not name or name.upper() in declared:
            continue
        callers = [str(c) for c in entry.get("called_by", []) if str(c).upper() in programs]
        if not callers:
            continue  # the library's routines calling it are not converted in this cell
        use.missing.append((name, callers))
        for caller in callers:
            result.notes.append(Note(programs[caller.upper()], None, "WARNING",
                                     f"kit {kit.name}: {caller} calls {name}({entry.get('parameters', '')}), a routine"
                                     " each cell writes (the kit's programs call it"
                                     f" {entry.get('program')}): this cell declares none, the call stays TODO",
                                     Blocker.MISSING))  # fmt: skip


def _not_taken(entry: dict, program: Program, kit: Kit) -> str:
    """Why the cell's program of a routine whose RAPID is the kit's is not replaced by the kit's; "" to take it."""
    if entry.get("status") not in (kits.WRITTEN, kits.TODO) or not entry.get("digest") or not entry.get("file"):
        return f"the kit has no program of it ({entry.get('status')})"
    if not (kit.folder / str(entry["file"])).is_file():
        return f"the kit's file {entry['file']} is missing"
    try:
        _kit_program(kit.folder / str(entry["file"]))
    except (LSFormatError, OSError) as exc:
        return f"the kit's file {entry['file']} is not a program CrossArm reads ({exc})"
    if kits.program_digest(program) != entry["digest"]:
        why = ("converted otherwise in this cell (a number the cell gives otherwise, or a datum, a tool of the cell"
               " the routine depends on)")  # fmt: skip
        return why + _first_difference(_kit_program(kit.folder / str(entry["file"])), program)
    return ""


def _first_difference(kit: Program, cell: Program) -> str:
    """Where the cell's program first differs from the kit's, as a TP line of each ("" when only the header does)."""
    texts = [[str(getattr(line, "text", line)) for line in p.lines] for p in (kit, cell)]
    for i, (a, b) in enumerate(zip(*texts, strict=False)):
        if a != b:
            return f"; line {i + 1}: kit '{a[:40]}', here '{b[:40]}'"
    if len(texts[0]) != len(texts[1]):
        return f"; kit {len(texts[0])} lines, here {len(texts[1])}"
    return ""


def _plural(count: int, word: str) -> str:
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def _kit_program(path: Path) -> Program:
    """The kit's program as in its file, without the licence mark it was written with (the cell's is added)."""
    program = parse_ls(path.read_text(encoding="ascii", errors="replace"))
    lines = list(program.lines)
    first = lines[0] if lines else None
    if isinstance(first, Instruction) and first.text.startswith(_MARKS):
        lines = lines[2:]
    return replace(program, lines=lines)


# ---------------------------------------------------------------------------
# What is said
# ---------------------------------------------------------------------------


def summary(use: Use) -> dict[str, object]:
    """crossarm_summary.json, "kit" (counts and names, additive)."""
    return {
        "source": use.kit.name,
        "routines_taken": len(use.taken),
        "todo_in_kit": use.kit_todo,
        "todo_left_in_kit_files": sum(t.left for t in use.taken),
        "routines_differing": use.differ,
        "converted_here": [name for name, _ in use.converted_here],
        "numbering_conflicts": len(use.conflicts),
        "cell_routines_missing": [name for name, _ in use.missing],
    }


def log_lines(task: str, use: Use) -> list[str]:
    out = [(f"  {task}: kit {use.kit.name}: {_plural(len(use.taken), 'program')} of the library taken from the kit"
            f" ({use.kit_todo} TODO the kit's)")]  # fmt: skip
    if use.differ:
        out.append(f"  {task}: kit: {_plural(len(use.differ), 'routine')} not the kit's, converted here:"
                   f" {', '.join(use.differ)}")  # fmt: skip
    for name, why in use.converted_here:
        out.append(f"  {task}: kit: {name} (the kit's RAPID) {why}")
    for name, callers in use.missing:
        out.append(f"  {task}: kit: {name}, a routine each cell writes, is not in this cell ({', '.join(callers)}"
                   " calls it: TODO)")  # fmt: skip
    for conflict in use.conflicts:
        out.append(f"  {task}: kit numbering conflict: {conflict.text()}")
    for remark in use.kit.remarks:
        out.append(f"  {task}: kit: {remark}")
    return out


def report_section(use: Use) -> str:
    """The report's section on the kit (Markdown; the HTML report renders it too)."""
    out = ["", "## Standard library taken from its kit", "",
           (f"Kit `{use.kit.name}` (folder `{use.kit.folder.name}`). A routine of the library whose RAPID is the"
            " kit's and which this cell converts into the kit's very program is taken from the kit as it is there"
            " (completed by hand or not): its TODO are the kit's, completed once for every cell. Any other is"
            " converted with this cell, and said."), ""]  # fmt: skip
    out.append(f"- **{_plural(len(use.taken), 'program')} taken from the kit**, {use.kit_todo} TODO the kit's"
               + (f", {sum(t.left for t in use.taken)} TODO lines still in its files" if any(t.left for t in use.taken)
                  else "") + ".")  # fmt: skip
    out.append(f"- **{_plural(len(use.differ), 'routine')} differing from the kit** (RAPID not the kit's), converted here"
               + (f": {', '.join(f'`{name}`' for name in use.differ)}." if use.differ else "."))  # fmt: skip
    if use.converted_here:
        out.append(f"- **{_plural(len(use.converted_here), 'routine')} with the kit's RAPID converted otherwise here**:")
        out += [f"  - `{name}`: {why}." for name, why in use.converted_here]
    if use.missing:
        out.append(f"- **{_plural(len(use.missing), 'routine')} each cell writes missing in this cell** (the library"
                   " calls it, the call stays TODO):")  # fmt: skip
        out += [f"  - `{name}`, called by {', '.join(f'`{c}`' for c in callers)}." for name, callers in use.missing]
    out.append(f"- **{_plural(len(use.conflicts), 'numbering conflict')}** between this cell's mapping file and the kit"
               + (" (the cell's numbers kept):" if use.conflicts else "."))  # fmt: skip
    out += [f"  - `{conflict.text()}`" for conflict in use.conflicts]
    for remark in use.kit.remarks:
        out.append(f"- {remark[0].upper()}{remark[1:]}.")
    if use.taken:
        out += ["", "| TP program | RAPID routine | Kit file | TODO of the kit | TODO lines left in the file |",
                "|---|---|---|---|---|"]  # fmt: skip
        out += [f"| {t.program} | {t.routine} | {t.file} | {t.todo} | {t.left} |" for t in use.taken]
    return "\n".join(out) + "\n"
