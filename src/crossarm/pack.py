# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""The commissioning pack (convert --pack): what goes on the USB stick, in the order the robot loads it.

    crossarm_<name>/PACK/
      README.txt            one page: the order, the robot options the programs need, what to set before running
      CHECKLIST.html        the commissioning checklist, a page of its own (CHECKLIST_<task>.html: one per task)
      crossarm_pack.json    the same order, for tools (tools/load_all.py loads a pack in it)
      1_KAREL/              --karel: CrossArm's KAREL programs, .pc (the .kl and ca_lib.kl when not compiled)
      2_SETUP/              SETUP_FRAMES: the frames and tools, run once before the rest
      3_PROGRAMS/           every program (.LS, and the .TP beside it with --tp); one folder per task when several

The folders are numbered in loading order (a step with nothing to load is left out, the next ones numbered on); the
files keep the names the robot gives the programs. The pack is a copy of what the conversion wrote: the output
folder is unchanged by it. load_order() is the one place the loading order is worked out, for the pack and for
tools/load_all.py (KAREL first, SETUP_FRAMES, then the programs of every task).
"""

import json
import re
import shutil
import textwrap
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from crossarm import __version__
from crossarm.convert import analysis
from crossarm.convert.checklist import group_counts
from crossarm.convert.config import ConversionConfig
from crossarm.convert.coverage import fmt_percent
from crossarm.convert.html_report import build_checklist_page
from crossarm.convert.setup import SETUP_NAME, SETUP_NAME_SHORT
from crossarm.convert.translate import ConversionResult
from crossarm.fanuc.ktrans import FOLDER as KAREL_FOLDER
from crossarm.fanuc.ktrans import KarelExport, compile_command
from crossarm.fanuc.maketp import FOLDER as TP_FOLDER
from crossarm.fanuc.maketp import TpExport
from crossarm.karel import PROGRAMS as KAREL_PROGRAMS
from crossarm.licence import LicenceStatus

FOLDER = "PACK"
README = "README.txt"
MANIFEST = "crossarm_pack.json"
CHECKLIST = "CHECKLIST"
LIBRARY_INCLUDE = "ca_lib"  # included by the KAREL programs when compiled, never loaded itself
WIDTH = 100  # README.txt: characters a line
_SETUP = re.compile(rf"^(?:{SETUP_NAME}|{SETUP_NAME_SHORT})$", re.IGNORECASE)
_KAREL_PROGRAM = re.compile(r"^\s*PROGRAM\s+\w+", re.IGNORECASE | re.MULTILINE)

# The options a robot needs for what the programs hold, by the code the robot lists them under.
ASCII_UPLOAD = "R507"
KAREL = analysis.KAREL_OPTION  # R632
REMOTE_TCP = "J624"


# ---------------------------------------------------------------------------
# The loading order: the pack's, and tools/load_all.py's
# ---------------------------------------------------------------------------


@dataclass
class LoadOrder:
    """What to load, in order, and what the programs call."""

    karel: list[Path] = field(default_factory=list)  # .pc, loaded first
    programs: list[Path] = field(default_factory=list)  # .LS, the frames setup first
    provided: set[str] = field(default_factory=set)  # programs the integrator writes: not in the output
    missing_pc: list[Path] = field(default_factory=list)  # a .kl with no .pc (ktrans was not there)
    setups: list[Path] = field(default_factory=list)  # of programs: the frames setup of each task

    @property
    def files(self) -> list[Path]:
        return self.karel + self.programs


def load_order(folders: Iterable[Path], setups: Iterable[str] = ()) -> LoadOrder:
    """The files of conversion output folders, or of commissioning packs, in loading order. An output folder holds
    .LS files and, for a backup with several tasks, one sub-folder per task; KAREL/ holds the .kl and the .pc ktrans
    made of them. `setups`: the names of the frames setup programs (SETUP_FRAMES, SETFRAME are known without).
    Two different programs of one name: ValueError (the robot holds one)."""
    result = LoadOrder()
    seen: dict[str, Path] = {}
    names = {name.upper() for name in setups}

    def is_setup(path: Path) -> bool:
        return path.stem.upper() in names or bool(_SETUP.match(path.stem))

    for folder in folders:
        if (folder / MANIFEST).is_file():
            _read_manifest(folder, result)
            continue
        for kl in sorted(folder.glob(f"{KAREL_FOLDER}/*.kl")):
            pc = kl.with_suffix(".pc")
            if pc.exists():
                result.karel.append(pc)
            elif _KAREL_PROGRAM.search(kl.read_text("ascii", "replace")) and kl.stem != LIBRARY_INCLUDE:
                result.missing_pc.append(kl)  # a program (each includes ca_lib), not the routines it includes
        found = sorted([*folder.glob("*.LS"), *folder.glob("*/*.LS")], key=lambda p: (not is_setup(p), p.stem))
        for path in found:
            if path.parent.name in (TP_FOLDER, KAREL_FOLDER, FOLDER):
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
    result.programs.sort(key=lambda p: not is_setup(p))  # stable: the setups first, then by folder
    result.setups = [p for p in result.programs if is_setup(p)]
    return result


def _read_manifest(folder: Path, into: LoadOrder) -> None:
    data = json.loads((folder / MANIFEST).read_text("utf-8"))
    into.karel += [folder / p for p in data.get("karel", [])]
    into.missing_pc += [folder / p for p in data.get("to_compile", [])]
    setups = [folder / p for p in data.get("setup", [])]
    into.setups += setups
    into.programs[:0] = [p for p in setups if p not in into.programs]  # first, before any other folder's programs
    into.programs += [folder / p for p in data.get("programs", [])]
    into.provided |= {name.upper() for name in data.get("provided", [])}


# ---------------------------------------------------------------------------
# The pack
# ---------------------------------------------------------------------------


@dataclass
class TaskPart:
    """What the pack says of one task: its conversion and what was made of it."""

    task: str
    result: ConversionResult
    tp: TpExport | None = None
    karel: KarelExport | None = None


@dataclass
class Step:
    folder: str  # 1_KAREL...
    files: list[Path]  # in the pack, in loading order
    what: str  # the README's words


def write(output: Path, backup: str, tasks: list[TaskPart], config: ConversionConfig, licence: LicenceStatus,
          log: Callable[[str], None] = print) -> Path:  # fmt: skip
    """Write output/PACK from what the conversion wrote in `output`; the folder written. A PACK there before (an
    earlier run into the same output folder) is replaced."""
    setups = [t.result.setup.program.name for t in tasks if t.result.setup and t.result.setup.program]
    order = load_order([output], setups)
    pack = output / FOLDER
    if pack.exists():
        shutil.rmtree(pack)
    pack.mkdir(parents=True)
    steps: list[Step] = []
    karel_files = _karel_files(output, order)
    if karel_files:
        steps.append(Step("KAREL", karel_files, ""))
    if order.setups:
        steps.append(Step("SETUP", list(order.setups), ""))
    others = [p for p in order.programs if p not in order.setups]
    if others:
        steps.append(Step("PROGRAMS", others, ""))
    several = len({p.parent for p in others}) > 1
    manifest: dict[str, object] = {"crossarm": __version__, "karel": [], "to_compile": [], "setup": [],
                                   "programs": [], "tp": [], "provided": sorted(order.provided)}  # fmt: skip
    tp_made = False
    for number, step in enumerate(steps, 1):
        name = f"{number}_{step.folder}"
        copied = []
        for path in step.files:
            where = Path(name) / (path.parent.name if step.folder == "PROGRAMS" and several else "")
            (pack / where).mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, pack / where / path.name)
            copied.append(where / path.name)
            key = {"KAREL": "karel", "SETUP": "setup", "PROGRAMS": "programs"}[step.folder]
            if path.suffix == ".kl":
                key = "to_compile" if path in order.missing_pc else ""
            if key:
                manifest[key].append((where / path.name).as_posix())  # type: ignore[union-attr]
            binary = output / TP_FOLDER / f"{path.stem}.TP"
            if path.suffix == ".LS" and binary.is_file():
                shutil.copyfile(binary, pack / where / binary.name)
                manifest["tp"].append((where / binary.name).as_posix())  # type: ignore[union-attr]
                tp_made = True
        step.folder = name
        step.files = copied
    checklists = _checklists(pack, backup, tasks, config, licence, steps)
    text = readme(backup, tasks, steps, order, config, licence, checklists, tp_made)
    (pack / README).write_text(text, encoding="utf-8", newline="\r\n")
    (pack / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    log(f"Commissioning pack: {pack} ({README} first: the order and what to set before running)")
    return pack


def _karel_files(output: Path, order: LoadOrder) -> list[Path]:
    """The .pc ktrans made; the .kl not compiled, with the routines they include to compile them."""
    if not order.missing_pc:
        return list(order.karel)
    include = sorted((output / KAREL_FOLDER).glob(f"{LIBRARY_INCLUDE}*.kl"))
    return [*order.karel, *order.missing_pc, *include]


def _checklists(pack: Path, backup: str, tasks: list[TaskPart], config: ConversionConfig, licence: LicenceStatus,
                steps: list[Step]) -> dict[str, str]:  # fmt: skip
    """CHECKLIST.html (CHECKLIST_<task>.html for several tasks): task -> file name."""
    karel_where = next((s.folder for s in steps if s.folder.endswith("_KAREL")), "")
    programs_where = next((s.folder for s in steps if s.folder.endswith("_PROGRAMS")), FOLDER)
    names = {}
    for part in tasks:
        name = f"{CHECKLIST}_{part.task}.html" if len(tasks) > 1 else f"{CHECKLIST}.html"
        lead = [f"Verdict: {_verdict_line(part, False)}", licence.describe()]
        page = build_checklist_page(part.result, config, title=f"CrossArm - {backup} - {part.task} - checklist",
                                    lead=lead, identity=f"CrossArm - {backup} - {part.task}|pack", tp=part.tp,
                                    tp_where=programs_where, karel=part.karel, karel_where=karel_where)  # fmt: skip
        (pack / name).write_text(page, encoding="utf-8")
        names[part.task] = name
    return names


def _verdict_line(part: TaskPart, named: bool = True) -> str:
    """'T_ROB1: workable, 87.2 % of 307 RAPID instructions converted, 31 TODO' (the report's verdict)."""
    result = part.result
    level = analysis.verdict(result).level
    share = (f", {fmt_percent(result.coverage.percent)} of {result.coverage.total:,} RAPID instructions converted"
             if result.coverage.total else "")  # fmt: skip
    return f"{part.task + ': ' if named else ''}{level}{share}, {result.todo_count:,} TODO"


def needed_options(tasks: list[TaskPart], config: ConversionConfig, tp_made: bool,
                   karel_where: str = KAREL_FOLDER) -> list[str]:  # fmt: skip
    """The robot options the programs need, one line each: the option code first."""
    lines = [f"{ASCII_UPLOAD} ASCII Upload: loads the .LS files. Without it, "
             + ("load the .TP files beside them." if tp_made else
                "convert again with --tp: FANUC MakeTP writes the .TP files.")]  # fmt: skip
    if any(t.karel is not None and t.karel.written for t in tasks):
        lines.append(f"{KAREL} KAREL: runs CrossArm's KAREL programs ({karel_where}).")
    if any(t.result.remote_tcp for t in tasks):
        lines.append(f"{REMOTE_TCP} Remote TCP: the moves with a stationary tool are written with RTCP.")
    said = {ASCII_UPLOAD, KAREL, REMOTE_TCP}
    for part in tasks:
        for action in analysis.priority_actions(part.result, config):
            if action.option and action.option not in said and action.option != KAREL:
                said.add(action.option)
                lines.append(f"{action.option}: {_plain(action.title)}.")
    return lines


def _plain(markdown: str) -> str:
    return markdown.replace("`", "").replace("**", "")


_SETTINGS = {  # the checklist groups the README sums up, and what it says of each
    "provided": "CrossArm calls them, it does not write them (external_routines)",
    "frames": f"{SETUP_NAME} sets the values; check them, teach what it cannot set",
    "payloads": "",
    "safety": "set up in DCS and validated on the robot: CrossArm converts no safety function",
    "io": "the FANUC signal each RAPID signal became",
    "registers": "free on the controller, initial values to set",
    "conditions": "each is skipped (JMP LBL) until its line is written",
    "motion": "",
    "assumptions": "",
}


def _settings(part: TaskPart, config: ConversionConfig) -> list[str]:
    result = part.result
    lines = []
    total, kept, again = analysis.touch_up_counts(result)
    for gid, title, count in group_counts(result, config, tp=part.tp, karel=part.karel):
        if gid in ("load", "karel"):
            continue  # the order above says it
        if gid == "todo":
            programs = len({n.program for n in result.notes if n.kind == "TODO"})
            lines.append(f"{title}: {result.todo_count:,} TODO in {programs:,} program{'s' if programs != 1 else ''}.")
            continue
        if gid == "points" and total:
            text = f"{title}: {total:,} point{'s' if total != 1 else ''}, theoretical: touch them up on the robot"
            if kept or again:
                text = f"{title}: {total:,} points, {kept:,} kept as touched up, {again:,} to touch up again"
            lines.append(text + ".")
            continue
        what = f"{count:,} item{'s' if count != 1 else ''}"
        if gid == "provided":
            names = list(dict.fromkeys(use.program for use in result.provided))
            what = f"{len(names)} ({', '.join(names[:6])}{' and more' if len(names) > 6 else ''})"
        lines.append(f"{title}: {what}" + (f": {_SETTINGS[gid]}" if _SETTINGS.get(gid) else "") + ".")
    return lines


def readme(backup: str, tasks: list[TaskPart], steps: list[Step], order: LoadOrder, config: ConversionConfig,
           licence: LicenceStatus, checklists: dict[str, str], tp_made: bool) -> str:  # fmt: skip
    """README.txt: one page, plain text."""
    out: list[str] = []

    def say(text: str, indent: str = "", hang: str = "") -> None:
        out.extend(textwrap.wrap(text, WIDTH, initial_indent=indent, subsequent_indent=hang or indent,
                                 break_on_hyphens=False, break_long_words=False) or [""])  # fmt: skip

    out.append(f"CROSSARM COMMISSIONING PACK - {backup}")
    say(f"Written by CrossArm {__version__}. Copy this folder to a USB stick and load it in the order below.")
    if not licence.licensed:
        say(f"{licence.describe()}. Every program starts with the remark 'CrossArm EVALUATION copy'.")
    out.append("")
    out.append("RESULT (the report's verdict)")
    for part in tasks:
        say(_verdict_line(part, len(tasks) > 1), "  ", "    ")
    out.append("")
    out.append("ROBOT OPTIONS NEEDED (MENU > STATUS > Version ID lists those the robot has)")
    karel_where = next((s.folder for s in steps if s.folder.endswith("_KAREL")), KAREL_FOLDER)
    for line in needed_options(tasks, config, tp_made, karel_where):
        say(line, "  - ", "    ")
    out.append("")
    out.append("LOAD, IN THIS ORDER (FILE menu, the USB stick as device: UD1: or UT1:)")
    for number, step in enumerate(steps, 1):
        head = f"  {number}. {step.folder + '/':<13}"
        hang = " " * len(head)
        say(_step_text(step, order, tasks), head, hang)
    out.append("")
    files = ", ".join(checklists.values())
    out.append("BEFORE RUNNING: WHAT TO SET")
    say(f"{files}: every item with its values, in commissioning order; tick it in a browser or print it.", "  ")
    for part in tasks:
        settings = _settings(part, config)
        if len(tasks) > 1:
            say(f"{part.task}:", "  ")
        for line in settings:
            say(line, "  - " if len(tasks) == 1 else "    - ", "    " if len(tasks) == 1 else "      ")
    out.append("")
    say("Then run each program step by step, in T1 at low speed, before running it in a cycle: the points are"
        " theoretical, from the ABB backup, and a TODO line is a remark (!TODO) that does nothing until it is"
        " written.")
    return "\n".join(out) + "\n"


def _step_text(step: Step, order: LoadOrder, tasks: list[TaskPart]) -> str:
    folder = step.folder.split("_", 1)[1]
    names = [p.name for p in step.files]
    if folder == "KAREL":
        loaded = [n for n in names if n.endswith(".pc")]
        text = (f"{len(loaded)} KAREL program{'s' if len(loaded) != 1 else ''}: {', '.join(loaded)}. Before the"
                " programs that call them." if loaded else "")  # fmt: skip
        if order.missing_pc:
            exports = [t.karel for t in tasks if t.karel is not None]
            written = list(dict.fromkeys(n for e in exports for n in e.written))
            version = next((e.version for e in exports if e.version), "")
            missing = {p.stem.lower() for p in order.missing_pc}
            command = compile_command(KarelExport(Path(), [n for n in written if _source_stem(n) in missing],
                                                  version=version))  # fmt: skip
            text += (f" Not compiled ({len(order.missing_pc)} .kl): compile each with FANUC ktrans (installed with"
                     f" ROBOGUIDE) for the robot's software version, {LIBRARY_INCLUDE}.kl in the same folder, then"
                     f" load the .pc: {command}.")  # fmt: skip
        return text.strip()
    if folder == "SETUP":
        return (f"{', '.join(n for n in names if n.endswith('.LS'))}: run it once, in T1, before any other program:"
                " it sets the user frames and tool frames.")  # fmt: skip
    programs = [p for p in step.files if p.suffix == ".LS"]
    tasks_in = sorted({p.parent.name for p in programs if p.parent.name != step.folder})
    where = f" (one folder per task: {', '.join(tasks_in)})" if tasks_in else ""
    binary = " and its .TP beside it" if any(p.suffix == ".TP" for p in step.files) else ""
    return (f"{len(programs):,} program{'s' if len(programs) != 1 else ''}{where}, each .LS{binary}. Load every one"
            " before running any: a CALL to a program the robot does not have stops it (INTP-222).")


def _source_stem(name: str) -> str:
    return Path(KAREL_PROGRAMS[name].source).stem.lower()
