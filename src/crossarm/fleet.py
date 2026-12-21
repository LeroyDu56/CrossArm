# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""crossarm fleet: the backups of the cells of one line converted at once, with one kit of their standard library.

    crossarm_fleet/
      kit/                  the kit, written once (crossarm kit of the first backup, or of --kit-from); not written
                            when --kit names one
      <cell>/               each cell exactly as `convert BACKUP -o <cell> --kit KIT` writes it
      fleet_report.md/.html one page: a row a cell, the library's routines that differ and where, TODO by cause
      crossarm_fleet.json   the same figures (schema_version 1)
      crossarm_log.txt      what the run said

Counts only: for each cell, the library's routines the same as in the kit, those that differ (named), those taken
from the kit, those converted otherwise in the cell; how much of the cell's own modules (every module the kit does
not hold) is converted; the TODO left, by cause, apart for the cell's own code, the library's routines converted in
the cell, and the kit's programs (completed once for every cell); the numbering conflicts with a cell's mapping
file. No time and no cost is worked out: what a TODO takes depends on who completes it.

A cell's mapping file (--map CELL=FILE) keeps priority over the kit's numbers, as with convert --kit. A backup that
cannot be converted is said in the report; the others are converted all the same.
"""

import json
import zipfile
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

from crossarm import __version__, kit_use
from crossarm import kit as kits
from crossarm.convert import ConversionConfig
from crossarm.convert.coverage import fmt_percent, percent, weight
from crossarm.convert.html import markdown_to_html
from crossarm.rapid.walk import walk_statements
from crossarm.support import internal_error

FLEET_FILE = "crossarm_fleet.json"
REPORT_MD = "fleet_report.md"
REPORT_HTML = "fleet_report.html"
LOG_FILE = "crossarm_log.txt"
KIT_FOLDER = "kit"
SCHEMA_VERSION = 1

Log = Callable[[str], None]

FLEET_README = (
    "The cells of one line converted with one kit of their standard library (crossarm fleet). Counts only: for "
    "each cell and task, the library's routines the same as in the kit, those differing, those taken from the kit "
    "and those converted otherwise in the cell; the cell's own modules (every module the kit does not hold) and how "
    "much of them is converted; the TODO left by cause, for the cell's own code, the library's routines converted "
    "in the cell, and the kit's programs (completed once for every cell)."
)


@dataclass
class TaskFigures:
    """One task of one cell, as the fleet report counts it."""

    task: str
    folder: str  # relative to the fleet folder
    programs: int
    todo: int
    warnings: int
    syntax_errors: int = 0
    same: list[str] = field(default_factory=list)  # the library's routines whose RAPID is the kit's (MODULE.ROUTINE)
    differing: list[str] = field(default_factory=list)  # RAPID not the kit's
    taken: list[str] = field(default_factory=list)  # programs taken from the kit
    converted_here: list[str] = field(default_factory=list)  # the kit's RAPID, converted otherwise in the cell
    not_in_cell: list[str] = field(default_factory=list)  # routines of the kit the cell's library has not
    only_in_cell: list[str] = field(default_factory=list)  # routines of the cell's library modules the kit has not
    own_modules: list[str] = field(default_factory=list)  # the cell's own modules: those the kit does not hold
    own_instructions: int = 0
    own_converted: int = 0
    todo_own: dict[str, int] = field(default_factory=dict)  # TODO by cause, in the programs of the cell's own code
    todo_library: dict[str, int] = field(default_factory=dict)  # in the library's routines converted in the cell
    todo_kit: dict[str, int] = field(default_factory=dict)  # in the kit's programs taken (the kit's TODO)
    conflicts: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)  # routines each cell writes, which this cell lacks

    @property
    def own_percent(self) -> float:
        return percent(self.own_converted, self.own_instructions)


@dataclass
class Cell:
    name: str
    source: Path
    folder: Path
    tasks: list[TaskFigures] = field(default_factory=list)
    error: str = ""  # why the backup was not converted


@dataclass
class Fleet:
    folder: Path
    kit_folder: Path
    kit_made: bool  # written here (else given with --kit)
    kit: kit_use.Kit
    cells: list[Cell]
    date: datetime = field(default_factory=lambda: datetime.now().replace(microsecond=0))

    @property
    def failed(self) -> list[Cell]:
        return [cell for cell in self.cells if cell.error]


def cell_name(path: Path) -> str:
    """The name of a backup: its folder's, or its file's without the extension."""
    path = Path(path).resolve()
    return path.stem if path.is_file() else path.name


def default_folder(paths: list[Path]) -> Path:
    from crossarm.pipeline import unique_folder

    return unique_folder(Path(paths[0]).resolve().parent / "crossarm_fleet")


def mapping_for(maps: dict[str, Path], paths: list[Path]) -> dict[int, Path]:
    """--map CELL=FILE: the index of the backup each names (by its name, or its path as given) -> the file. A CELL
    no backup has: ValueError."""
    out: dict[int, Path] = {}
    for cell, file in maps.items():
        found = [i for i, p in enumerate(paths)
                 if cell.upper() == cell_name(p).upper() or Path(cell).resolve() == Path(p).resolve()]  # fmt: skip
        if not found:
            raise ValueError(f"--map {cell}={file}: no backup of that name (backups: "
                             f"{', '.join(cell_name(p) for p in paths)})")  # fmt: skip
        out[found[0]] = Path(file)
    return out


def run(paths: list[Path], output: Path | None = None, config: ConversionConfig | None = None,
        kit: Path | None = None, kit_from: Path | None = None, named: list[str] | None = None,
        maps: dict[str, Path] | None = None, task: str | None = None, log: Log = print) -> Fleet:  # fmt: skip
    """Convert every backup of `paths` with one kit: `kit` (written by crossarm kit) or the kit made here, in
    <fleet>/kit, from `kit_from` (default: the first backup), with the modules `named` added. `maps`: a mapping file
    for some cells (CELL=FILE, the cell's numbers kept over the kit's). ValueError for what makes no fleet."""
    from crossarm.pipeline import run as convert  # pipeline imports the kit's modules, this module none of it

    if not paths:
        raise ValueError("no backup given")
    if kit is not None and (kit_from is not None or named):
        raise ValueError("--kit names a kit already made: --kit-from and --kit-module make one, not with --kit")
    base = config or ConversionConfig()
    cell_maps = mapping_for(maps or {}, [Path(p) for p in paths])
    configs: dict[int, ConversionConfig] = {}
    for i, file in cell_maps.items():  # read first: a file that is not a mapping file stops the fleet
        try:
            configs[i] = replace(ConversionConfig.from_mapping_file(file), karel=base.karel)
        except (OSError, ValueError, TypeError) as exc:
            raise ValueError(f"invalid mapping file {file}: {exc}") from exc
    folder = Path(output) if output else default_folder(paths)
    folder.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []

    def say(line: str) -> None:
        lines.append(line)
        log(line)

    say(f"Fleet of {len(paths)} backups: {folder}")
    made = kit is None
    if made:
        source = Path(kit_from) if kit_from is not None else Path(paths[0])
        index = next((i for i, p in enumerate(paths) if Path(p).resolve() == source.resolve()), None)
        kit_config = configs.get(index, base) if index is not None else base  # the source cell's numbers, if given
        kits.make([source], folder / KIT_FOLDER, named or [], kit_config, task=task, log=say)
        kit = folder / KIT_FOLDER
    library = kit_use.load(Path(kit))
    say(f"Kit '{library.name}': {len(library.routines)} routines of {len(library.modules)} modules")
    cells: list[Cell] = []
    taken_names: set[str] = {KIT_FOLDER.upper()}
    for i, path in enumerate(paths):
        name = _free(cell_name(path), taken_names)
        cell = Cell(name, Path(path), folder / name)
        cells.append(cell)
        say(f"Cell {name}:")
        try:
            out = convert([Path(path)], cell.folder, configs.get(i, base), log=lambda line: say("  " + line), kit=kit)
        except (OSError, ValueError, zipfile.BadZipFile) as exc:  # said in the report, the other cells go on
            cell.error = str(exc) or type(exc).__name__
        except Exception as exc:  # noqa: BLE001 - a bug in CrossArm on this backup: said, the other cells go on
            cell.error = internal_error(exc)
            say(f"  {name} not converted: {cell.error}")
            continue
        for task_output in out.tasks:
            if task_output.result is not None:
                cell.tasks.append(figures(task_output, library, folder))
    fleet = Fleet(folder, Path(kit), made, library, cells)
    write(fleet)
    say(f"Fleet report: {folder / REPORT_HTML}")
    (folder / LOG_FILE).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return fleet


def _free(name: str, taken: set[str]) -> str:
    candidate, number = name, 1
    while candidate.upper() in taken:
        number += 1
        candidate = f"{name}_{number}"
    taken.add(candidate.upper())
    return candidate


def figures(out, library: kit_use.Kit, fleet_folder: Path) -> TaskFigures:
    """The counts of one task converted with the kit (a pipeline.TaskOutput)."""
    result = out.result
    use: kit_use.Use | None = out.kit
    try:
        where = out.folder.relative_to(fleet_folder).as_posix()
    except ValueError:
        where = str(out.folder)
    found = TaskFigures(out.task, where, out.programs, out.todo, out.warnings, len(out.syntax_errors))
    in_kit = [m for m in result.modules if m.name.upper() in library.modules]
    prints = kits.Fingerprints(in_kit)
    present: set[tuple[str, str]] = set()
    for module in in_kit:
        for routine in module.routines:
            key = (module.name.upper(), routine.name.upper())
            name = f"{module.name}.{routine.name}"
            present.add(key)
            if key not in library.routines:
                found.only_in_cell.append(name)
            elif library.fingerprints.get(key) == prints.of(module, routine):
                found.same.append(name)
            else:
                found.differing.append(name)
    found.not_in_cell = [f"{e['module']}.{e['name']}" for key, e in library.routines.items() if key not in present]
    if use is not None:
        found.taken = [t.routine for t in use.taken]
        found.converted_here = [name for name, _ in use.converted_here]
        found.conflicts = [c.text() for c in use.conflicts]
        found.missing = [name for name, _ in use.missing]
        found.todo_kit = _by_cause(use.kit_notes)
    # The cell's own code: every module the kit does not hold, counted as the report's coverage counts.
    own = [m for m in result.modules if m.name.upper() not in library.modules]
    found.own_modules = [m.name for m in own]
    for module in own:
        for routine in module.routines:
            for stmt in [*walk_statements(routine.body), *routine.handlers]:
                if id(stmt) in result.instructions:
                    found.own_instructions += weight(stmt)
                    found.own_converted += weight(stmt) if result.instructions[id(stmt)] else 0
    library_programs = {info.program.name.upper() for info in result.programs if info.module.upper() in library.modules}
    found.todo_library = _by_cause(n for n in result.notes if n.program.upper() in library_programs)
    found.todo_own = _by_cause(n for n in result.notes if n.program.upper() not in library_programs)
    return found


def _by_cause(notes) -> dict[str, int]:
    return dict(Counter(str(note.category) for note in notes if note.kind == "TODO").most_common())


# ---------------------------------------------------------------------------
# What is written
# ---------------------------------------------------------------------------


def write(fleet: Fleet) -> None:
    (fleet.folder / FLEET_FILE).write_text(json.dumps(manifest(fleet), indent=2, ensure_ascii=False) + "\n",
                                           encoding="utf-8")  # fmt: skip
    text = report(fleet)
    (fleet.folder / REPORT_MD).write_text(text, encoding="utf-8")
    (fleet.folder / REPORT_HTML).write_text(markdown_to_html(text, "CrossArm - fleet report"), encoding="utf-8")


def _where(path: Path, folder: Path) -> str:
    try:
        return path.resolve().relative_to(folder.resolve()).as_posix()
    except ValueError:
        return str(path)


def _kit_counts(fleet: Fleet) -> dict[str, object]:
    data = fleet.kit.data
    statuses = Counter(str(r.get("status")) for r in data.get("routines", []))
    return {"folder": _where(fleet.kit_folder, fleet.folder), "made_here": fleet.kit_made, "source": fleet.kit.name,
            "modules": len(fleet.kit.modules), "routines": len(fleet.kit.routines), "by_status": dict(statuses),
            "todo": data.get("todo", 0), "todo_by_cause": data.get("todo_by_cause", {}),
            "cell_routines": [r.get("name") for r in data.get("cell_routines", [])]}  # fmt: skip


def manifest(fleet: Fleet) -> dict[str, object]:
    """crossarm_fleet.json."""
    cells = []
    for cell in fleet.cells:
        entry: dict[str, object] = {"name": cell.name, "source": str(cell.source),
                                    "folder": _where(cell.folder, fleet.folder)}  # fmt: skip
        if cell.error:
            entry["error"] = cell.error
        entry["tasks"] = [{
            "task": t.task, "folder": t.folder, "programs": t.programs, "todo": t.todo, "warnings": t.warnings,
            "library": {"same_as_kit": t.same, "differing": t.differing, "taken_from_kit": t.taken,
                        "converted_here": t.converted_here, "not_in_cell": t.not_in_cell,
                        "only_in_cell": t.only_in_cell},
            "own_code": {"modules": t.own_modules, "instructions": t.own_instructions, "converted": t.own_converted,
                         "percent": t.own_percent},
            "todo_by_cause": {"own_code": t.todo_own, "library_converted_here": t.todo_library, "kit": t.todo_kit},
            "numbering_conflicts": t.conflicts, "cell_routines_missing": t.missing,
        } for t in cell.tasks]  # fmt: skip
        cells.append(entry)
    return {"_README": FLEET_README, "schema_version": SCHEMA_VERSION, "crossarm": __version__,
            "date": fleet.date.isoformat(), "kit": _kit_counts(fleet), "cells": cells,
            "library": _library_rows(fleet)}  # fmt: skip


def _rows(fleet: Fleet) -> list[tuple[str, TaskFigures]]:
    """(label, figures) of every task converted: the cell's name, with the task's when it has several."""
    return [(cell.name if len(cell.tasks) == 1 else f"{cell.name} / {t.task}", t) for cell in fleet.cells
            for t in cell.tasks]  # fmt: skip


def _library_rows(fleet: Fleet) -> list[dict[str, object]]:
    """Each routine of the kit: the cells where it differs, is converted otherwise, is taken from the kit."""
    out = []
    rows = _rows(fleet)
    for entry in fleet.kit.routines.values():
        name = f"{entry['module']}.{entry['name']}"
        out.append({"routine": name, "in_kit": entry.get("status"),
                    "differs_in": [label for label, t in rows if name in t.differing],
                    "converted_otherwise_in": [label for label, t in rows if name in t.converted_here],
                    "taken_in": [label for label, t in rows if name in t.taken],
                    "not_in": [label for label, t in rows if name in t.not_in_cell]})  # fmt: skip
    return out


def _total(counts: dict[str, int]) -> int:
    return sum(counts.values())


def report(fleet: Fleet) -> str:
    """fleet_report.md: one page, counts only."""
    kit = _kit_counts(fleet)
    rows = _rows(fleet)
    out = ["# CrossArm fleet report", "",
           (f"{len(fleet.cells)} cells converted with one kit of their standard library, `{kit['source']}` (folder"
            f" `{kit['folder']}`, {'made by this run' if fleet.kit_made else 'given'}). CrossArm {__version__},"
            f" {fleet.date:%Y-%m-%d %H:%M}. Counts only: each cell's own report says what each TODO is."), ""]  # fmt: skip
    if fleet.failed:
        out.append(f"> **{len(fleet.failed)} of {len(fleet.cells)} backups not converted**: "
                   + "; ".join(f"`{c.name}`: {c.error}" for c in fleet.failed) + ".")  # fmt: skip
        out.append("")
    statuses = kit["by_status"]
    out += ["## The kit", "",
            (f"- {kit['routines']} routines of {kit['modules']} modules: {statuses.get(kits.WRITTEN, 0)} written in"
             f" full, {statuses.get(kits.TODO, 0)} with TODO lines, {statuses.get(kits.SKELETON, 0)} to write by hand"
             f" (skeletons), {statuses.get(kits.AT_CALLS, 0)} converted where the cells call them."),
            (f"- **{kit['todo']} TODO in the kit**, completed once for every cell that takes its programs"
             + (": " + ", ".join(f"{cause} {count}" for cause, count in kit["todo_by_cause"].items()) if kit["todo"]
                else "") + "."),
            ]  # fmt: skip
    if kit["cell_routines"]:
        out.append("- Routines of the cell the library calls (each cell writes its own): "
                   + ", ".join(f"`{name}`" for name in kit["cell_routines"]) + ".")  # fmt: skip
    out += ["", "## Cells", "",
            ("Library: the kit's routines in the cell's backup whose RAPID is the kit's / differing; programs taken from"
             " the kit / converted otherwise in the cell (same RAPID, another program). Own code: the cell's own"
             " modules (every module the kit does not hold), instructions converted. TODO: in the programs of the"
             " cell's own code, of the library's routines converted in the cell, of the kit's programs taken."), "",
            ("| Cell | Programs | Library: same / differing | Taken from the kit / converted otherwise | Own code converted"
             " | TODO own code | TODO library in the cell | TODO in the kit's programs | Numbering conflicts |"),
            "|---|---|---|---|---|---|---|---|---|"]  # fmt: skip
    for label, t in rows:
        own = (f"{fmt_percent(t.own_percent)} of {t.own_instructions}" if t.own_instructions else "-")
        out.append(f"| {label} | {t.programs} | {len(t.same)} / {len(t.differing)} | {len(t.taken)} /"
                   f" {len(t.converted_here)} | {own} | {_total(t.todo_own)} | {_total(t.todo_library)} |"
                   f" {_total(t.todo_kit)} | {len(t.conflicts)} |")  # fmt: skip
    for cell in fleet.failed:
        out.append(f"| {cell.name} | not converted | - | - | - | - | - | - | - |")
    details = [(label, t) for label, t in rows if t.differing or t.converted_here or t.missing or t.only_in_cell
               or t.conflicts]  # fmt: skip
    if details:
        out.append("")
        for label, t in details:
            out.append(f"- **{label}**:")
            if t.differing:
                out.append("  - differing from the kit (converted in the cell): "
                           + ", ".join(f"`{name}`" for name in t.differing) + ".")  # fmt: skip
            if t.converted_here:
                out.append("  - the kit's RAPID converted otherwise in the cell (its report says the line): "
                           + ", ".join(f"`{name}`" for name in t.converted_here) + ".")  # fmt: skip
            if t.only_in_cell:
                out.append("  - routines of the library's modules the kit has not: "
                           + ", ".join(f"`{name}`" for name in t.only_in_cell) + ".")  # fmt: skip
            if t.missing:
                out.append("  - routines each cell writes, missing here (the library's call stays TODO): "
                           + ", ".join(f"`{name}`" for name in t.missing) + ".")  # fmt: skip
            if t.conflicts:
                out.append(f"  - {len(t.conflicts)} numbering conflicts with the cell's mapping file (the cell's"
                           " numbers kept): " + "; ".join(f"`{text}`" for text in t.conflicts[:5])
                           + ("; ..." if len(t.conflicts) > 5 else "") + ".")  # fmt: skip
    library = [row for row in _library_rows(fleet) if row["differs_in"] or row["converted_otherwise_in"]]
    out += ["", "## The standard library across the cells", ""]
    if library:
        out += ["| Routine | Differs in | Converted otherwise in | Taken from the kit in |", "|---|---|---|---|"]
        for row in library:
            out.append(f"| `{row['routine']}` | {', '.join(row['differs_in']) or '-'} |"
                       f" {', '.join(row['converted_otherwise_in']) or '-'} | {', '.join(row['taken_in']) or '-'} |")  # fmt: skip
        out.append("")
    same = sum(1 for row in _library_rows(fleet) if not row["differs_in"] and not row["converted_otherwise_in"])
    out.append(f"{same} of the kit's {kit['routines']} routines differ in no cell and are converted otherwise in none.")
    causes = sorted({cause for _, t in rows for counts in (t.todo_own, t.todo_library, t.todo_kit) for cause in counts})
    if causes and rows:
        out += ["", "## TODO by cause", "",
                ("Each cell: TODO of its own code + of the library's routines converted in it (in brackets: in the"
                 " kit's programs it takes, completed once in the kit)."), "",
                "| Cause | " + " | ".join(label for label, _ in rows) + " |",
                "|---|" + "---|" * len(rows)]  # fmt: skip
        for cause in causes:
            cells = []
            for _, t in rows:
                here = t.todo_own.get(cause, 0) + t.todo_library.get(cause, 0)
                cells.append(f"{here}" + (f" ({t.todo_kit[cause]})" if t.todo_kit.get(cause) else ""))
            out.append(f"| {cause} | " + " | ".join(cells) + " |")
    out += ["", "## Files", "",
            f"- `{kit['folder']}/`: the kit (README.txt first).",
            *(f"- `{_where(cell.folder, fleet.folder)}/`: {cell.name}, as `convert --kit` writes it (crossarm_report.html"
              " first)." for cell in fleet.cells if not cell.error),
            f"- `{FLEET_FILE}`: these figures; `{LOG_FILE}`: what the run said."]  # fmt: skip
    return "\n".join(out) + "\n"
