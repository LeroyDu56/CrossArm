# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""Complete conversion of what the user drops, shared by the CLI and the desktop app.

    input (backup folder / .zip / files) -> Source -> one conversion per task -> output folder

The target FANUC controller's own programs can be given too (--fanuc, or simply
dropped alongside the ABB backup): they are not converted, only read for the numbers
they already use, which the conversion then leaves free.

Output layout, created next to the input unless an output folder is given:

    crossarm_<name>/
      <task>/                   one folder per task of a backup (T_ROB1, T_ROB2...)
        *.LS
        crossarm_report.md / .html
        crossarm_report_summary.md  one page: the decision, the figures, what to do first (convert/run_summary.py)
        crossarm_summary.json   the machine summary a later conversion compares itself with
      TP/                       when asked: the .TP of every task, made by FANUC MakeTP (fanuc/maketp.py)
      KAREL/                    --karel: the KAREL library programs the tasks call, .kl and .pc (fanuc/ktrans.py)
      PACK/                     --pack: the commissioning pack, a copy ordered for the USB stick (pack.py)

Each task folder also holds crossarm_points.json: the points written, for a later conversion keeping the
positions touched up on the robot (--keep-taught, convert/taught.py).
"""

import json
import os
import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

from crossarm import compare as program_diff
from crossarm import kit_use
from crossarm import pack as commissioning
from crossarm.backup import Source, TaskSource, open_source
from crossarm.convert import (
    ConversionConfig,
    ConversionResult,
    analysis,
    build_mapping,
    build_report,
    convert,
    run_summary,
)
from crossarm.convert.blockers import Blocker
from crossarm.convert.compute import Written
from crossarm.convert.coverage import Coverage, fmt_percent
from crossarm.convert.html_report import build_html_report
from crossarm.convert.motion import M20ID_25, profile_for
from crossarm.convert.setup import SETUP_NAME, SETUP_NAME_SHORT, build_setup
from crossarm.convert.shared_pers import saved_values
from crossarm.convert.taught import (
    AGAIN,
    POINTS_FILE,
    PointsFile,
    RobotPrograms,
    apply,
    build_points,
    compare,
    earlier_for,
    read_points,
    read_robot,
    records,
)
from crossarm.convert.taught import report_section as taught_section
from crossarm.convert.translate import ControllerScope, Note, remark_lines
from crossarm.convert.world_zones import safety_options
from crossarm.fanuc import ktrans
from crossarm.fanuc.ktrans import KarelExport, KarelRequest
from crossarm.fanuc.ls_writer import write_ls
from crossarm.fanuc.maketp import FOLDER as TP_FOLDER
from crossarm.fanuc.maketp import TpDecoded, TpExport, TpRequest, make_tp, report_section
from crossarm.fanuc.tp import Instruction, Program
from crossarm.fanuc.usage import RESOURCES, ControllerUsage, is_fanuc_input, read_controller
from crossarm.licence import LicenceStatus
from crossarm.licence import current as current_licence
from crossarm.rapid import ParseResult, parse_file
from crossarm.rapid.eio import find_eio, read_eio
from crossarm.rapid.system_info import read_system
from crossarm.support import internal_error, log_text, record_internal

Log = Callable[[str], None]


@dataclass
class TaskOutput:
    task: str
    folder: Path
    programs: int = 0
    todo: int = 0
    warnings: int = 0
    syntax_errors: list[str] = field(default_factory=list)
    report_html: Path | None = None
    result: ConversionResult | None = None  # the full detail, for a summary on screen
    tp: TpExport | None = None  # the .TP files, when asked for
    karel: KarelExport | None = None  # --karel: the KAREL programs its programs call
    kit: "kit_use.Use | None" = None  # --kit: what the kit gave this task (crossarm.kit_use)


@dataclass(frozen=True)
class KeepTaught:
    """What the user gave to keep the positions touched up on the robot (--keep-taught)."""

    paths: list[Path]  # the robot's programs (.LS, .TP, folders, .zip), and the earlier conversion's output
    mapping: Path | None = None  # the --map file: an earlier conversion's crossarm_points.json next to it is found


@dataclass
class KeepCheck:
    """What --keep-taught was given, looked at before converting: the window says it as soon as it is chosen."""

    programs: int  # the robot's programs read (.LS)
    tp_files: int  # .TP, decoded by FANUC PrintTP when converting
    unread: dict[str, str]  # program -> why not read (the .TP left out)
    earlier: list[PointsFile]  # crossarm_points.json of an earlier conversion
    beside_mapping: bool = False  # found next to the mapping file, not among the paths


_LATER = "decoded when converting"


def check_keep(paths: list[Path], mapping: Path | None = None) -> KeepCheck:
    """The robot's programs and the earlier conversion's points found in what --keep-taught is given, without
    running FANUC PrintTP (slow: it goes through a virtual controller): the .TP are only counted."""
    robot = read_robot(paths, decode=lambda files, request: TpDecoded(problem=_LATER))
    unread = {name: why for name, why in robot.unread.items() if _LATER not in why}
    earlier, beside = list(robot.earlier), False
    if not earlier and mapping is not None and (mapping.parent / POINTS_FILE).is_file():
        earlier, beside = [read_points(mapping.parent / POINTS_FILE)], True
    return KeepCheck(len(robot.programs), robot.tp_files, unread, earlier, beside)


@dataclass
class _Keeping:
    robot: RobotPrograms
    earlier: list[PointsFile]
    where: str  # the robot's programs, as the report names them
    tasks: int = 1


@dataclass
class Inspection:
    """What CrossArm understood from the user's input, before converting anything."""

    name: str
    kind: str  # "backup" | "files"
    tasks: list[tuple[str, int]]  # robot task, number of RAPID modules
    eio_signals: int | None  # signals typed by EIO.cfg; None: no EIO.cfg found
    fanuc: list[Path]  # FANUC programs given among the paths (read, not converted)

    @property
    def modules(self) -> int:
        return sum(count for _, count in self.tasks)


def split_fanuc(paths: list[Path]) -> tuple[list[Path], list[Path]]:
    """(RAPID inputs, FANUC inputs): FANUC programs dropped with the ABB backup are set aside,
    or the backup would be taken for a pile of loose files."""
    fanuc = [Path(p) for p in paths if is_fanuc_input(Path(p))]
    return [Path(p) for p in paths if Path(p) not in fanuc], fanuc


def inspect(paths: list[Path], eio: Path | None = None) -> Inspection:
    """Look at the input without converting it: the window shows this as soon as the user picks it."""
    rapid, fanuc = split_fanuc(paths)
    if not rapid:
        raise ValueError("only FANUC programs were given: add the ABB backup or RAPID files to convert")
    with open_source(rapid) as source:
        tasks = [(task.name, len(task.files)) for task in source.tasks if task.files]
        if not tasks:
            raise ValueError("no RAPID module found (.mod, .modx, .sys, .sysx, .prg)")
        eio_path = eio or source.eio or (find_eio(rapid) if source.kind == "files" else None)
        signals = len(read_eio(eio_path)) if eio_path else None
        return Inspection(source.name, source.kind, tasks, signals, fanuc)


@dataclass
class RunOutput:
    source_name: str
    kind: str
    folder: Path
    tasks: list[TaskOutput]
    eio: Path | None
    controller: ControllerUsage | None = None  # the target controller's programs, when given
    licence: LicenceStatus | None = None  # the licence the conversion ran under
    config: ConversionConfig | None = None  # as the conversion ran: speeds and zones chosen for the robot
    pack: Path | None = None  # --pack: the commissioning pack folder (crossarm.pack)

    @property
    def programs(self) -> int:
        return sum(t.programs for t in self.tasks)

    @property
    def todo(self) -> int:
        return sum(t.todo for t in self.tasks)

    @property
    def coverage(self) -> Coverage:
        """Instructions converted, every task of the backup counted together."""
        return sum((t.result.coverage for t in self.tasks if t.result), Coverage(()))


def unique_folder(base: Path) -> Path:
    """base, or base_2, base_3... : never write into a previous run's output."""
    candidate, n = base, 1
    while candidate.exists():
        n += 1
        candidate = base.with_name(f"{base.name}_{n}")
    return candidate


def _setup_name(config: ConversionConfig, taken: set[str]) -> str:
    """SETUP_FRAMES, or SETFRAME on controllers with 8-character names; suffixed if the name is taken."""
    max_len = config.program_name_max_length
    base = SETUP_NAME if max_len >= len(SETUP_NAME) else SETUP_NAME_SHORT
    name, n = base, 1
    while name in taken:
        n += 1
        name = f"{base[: max_len - len(str(n)) - 1]}_{n}"
    return name


def _marked(program: Program, licence: LicenceStatus) -> Program:
    """The program with the licence mark as its first lines: an evaluation copy says so where it is used.

    Not a condition program: it holds WHEN lines only, a remark in one is refused (ROBOGUIDE, ASBN-092).
    The TRAP it calls carries the mark."""
    if program.condition:
        return program
    return replace(program, lines=[*map(Instruction, _mark(licence)), *program.lines])


def _mark(licence: LicenceStatus) -> list[str]:
    """The remark lines of the licence mark, as written first in each program."""
    return [text for line in licence.remarks() for text in remark_lines(line)]


def _parse_task(task: TaskSource) -> tuple[list[ParseResult], list[str]]:
    """The task's modules as parsed, and its syntax errors."""
    parsed: list[ParseResult] = []
    errors: list[str] = []
    for path in task.files:
        try:
            parsed_file = parse_file(path)
        except OSError as exc:  # locked, or gone since the backup was listed
            errors.append(f"{path.name}: cannot be read ({exc.strerror or exc})")
            continue
        except Exception as exc:  # noqa: BLE001 - one file must never cost the whole backup
            record_internal(exc, "file")
            errors.append(f"{path.name}: not read: {internal_error(exc)}")
            continue
        if parsed_file.module is None:
            errors.append(f"{path.name}: not a RAPID module ({parsed_file.diagnostics[0].message})")
            continue
        errors += [f"{path.name}:{d}" for d in parsed_file.diagnostics if d.severity.value == "error"]
        parsed.append(parsed_file)
    return parsed, errors


def _convert_task(task: TaskSource, parsed_task: tuple[list[ParseResult], list[str]], folder: Path,
                  config: ConversionConfig, signals, routines, source: Source, log: Log, numbers: ControllerScope,
                  other_tasks: list[str], licence: LicenceStatus,
                  tp: tuple[TpRequest, Path] | None = None, keeping: _Keeping | None = None,
                  karel: tuple[KarelRequest, Path] | None = None, mapping_warning: str = "",
                  options: dict[str, object] | None = None, previous: dict | None = None,
                  previous_programs: "program_diff.Unit | None" = None,
                  kit: tuple[kit_use.Kit, list[kit_use.Conflict]] | None = None) -> TaskOutput:  # fmt: skip
    out = TaskOutput(task.name, folder)
    parsed, out.syntax_errors = parsed_task
    modules = [p.module for p in parsed if p.module is not None]
    program_names = {m.name.upper() for p, m in zip(parsed, modules, strict=True) if Path(p.path) in set(task.program_files)}

    result, left_out = convert_isolating(
        modules, config, routines, {m.name: p.text for p, m in zip(parsed, modules, strict=True)}, signals,
        program_names if source.kind == "backup" else None, numbers,
    )  # fmt: skip
    for module, why in left_out:
        result.notes.append(Note("", None, "TODO", f"module {module} not converted: {why}", Blocker.INTERNAL))
        log(f"  {task.name}: module {module} not converted: {why}")
    # The library's routines the cell converts as its kit did: the kit's programs, its TODO the kit's.
    kit_used = kit_use.take(result, kit[0], modules, kit[1]) if kit is not None else None
    result.shared_with = other_tasks
    result.safety_options = safety_options(read_system(source.root).options)  # convert.world_zones: DCS reminder
    if mapping_warning:
        result.notes.append(Note("", None, "WARNING", mapping_warning, Blocker.OTHER))
    points = records(result, task.name)  # theoretical, before any taught value is kept
    if keeping is not None:
        earlier = earlier_for(task.name, keeping.earlier, keeping.tasks)
        if earlier is None:
            log(f"  {task.name}: no {POINTS_FILE} of this task in the earlier conversion: every point theoretical")
        else:
            result.taught = compare(result, earlier, keeping.robot, task.name)
            apply(result, result.taught)
    folder.mkdir(parents=True, exist_ok=True)
    written_ls: dict[str, str] = {}  # NAME -> the .LS text written, compared with the previous conversion's
    for info in result.programs:
        written_ls[info.program.name.upper()] = write_ls(_marked(info.program, licence))
        (folder / f"{info.program.name}.LS").write_text(written_ls[info.program.name.upper()], encoding="ascii",
                                                        newline="")  # fmt: skip
    # The frames, ready to set on the robot: one program instead of every value typed on the pendant.
    result.setup = build_setup(result, config, _setup_name(config, numbers.program_names))
    if result.setup.program is not None:
        numbers.program_names.add(result.setup.program.name)
        written_ls[result.setup.program.name.upper()] = write_ls(_marked(result.setup.program, licence))
        (folder / f"{result.setup.program.name}.LS").write_text(written_ls[result.setup.program.name.upper()],
                                                             encoding="ascii", newline="")  # fmt: skip
    if tp is not None:  # binary copies of the programs just written, for a robot that cannot load .LS
        written = [info.program.name for info in result.programs]
        if result.setup.program is not None:
            written.append(result.setup.program.name)
        out.tp = make_tp([folder / f"{name}.LS" for name in written], tp[1], tp[0], log)
    if karel is not None and result.karel_programs:  # the library programs they call, before the .LS on the robot
        out.karel = ktrans.export(result.karel_programs, karel[1], karel[0], log)
    names = [Path(p.path).name for p in parsed]
    # The machine summary, and what changed since the previous conversion (read before this one overwrote it).
    summary = run_summary.build_summary(result, config, backup=source.name, task=task.name,
                                        files=run_summary.file_hashes(Path(p.path) for p in parsed),
                                        options=options or {}, licensed=licence.licensed)  # fmt: skip
    if kit_used is not None:
        summary["kit"] = kit_use.summary(kit_used)
    result.since = run_summary.compare(previous, summary)
    mapping = build_mapping(result, config, task.name if other_tasks else None)
    if result.since is not None and previous_programs is not None:  # program by program (crossarm diff)
        now = program_diff.Unit(task.name, written_ls, json.loads(mapping), points, summary)
        result.since = replace(result.since, changes=program_diff.compare_units(previous_programs, now))
    extra = kit_use.report_section(kit_used) if kit_used is not None else ""  # what this run adds to the report
    if out.tp is not None:
        extra += report_section(out.tp, os.path.relpath(tp[1], folder) if tp else "")
    karel_where = os.path.relpath(karel[1], folder) if karel else ""
    if out.karel is not None:
        extra += ktrans.report_section(out.karel, karel_where, result.karel_calls)
    # The .md has the taught positions as Markdown; the page builds its own section from result.taught.
    markdown = extra + (taught_section(result.taught, keeping.where) if result.taught is not None and keeping else "")
    if out.syntax_errors:
        errors = "\n## Syntax errors (statements skipped by the parser)\n\n"
        errors += "\n".join(f"- `{e}`" for e in out.syntax_errors) + "\n"
        extra, markdown = extra + errors, markdown + errors
    (folder / "crossarm_report.md").write_text(build_report(result, config, names, licence) + markdown,
                                               encoding="utf-8")  # fmt: skip
    out.report_html = folder / "crossarm_report.html"
    page = build_html_report(result, config, names, licence, title=f"CrossArm - {source.name} - {task.name}",
                             extra=extra, lead=_mark(licence), tp=out.tp,
                             tp_where=os.path.relpath(tp[1], folder) if tp else "", karel=out.karel,
                             karel_where=karel_where,
                             taught_where=keeping.where if keeping is not None else "")  # fmt: skip
    out.report_html.write_text(page, encoding="utf-8")
    # The numbering this run used, ready to edit and feed back with --map.
    (folder / "crossarm_mapping.json").write_text(mapping, encoding="utf-8")
    # The points written, for a later conversion keeping what is touched up on the robot (--keep-taught).
    (folder / POINTS_FILE).write_text(build_points(points), encoding="utf-8")
    # One page to print or send, and the figures a later conversion compares itself with.
    (folder / run_summary.SUMMARY_MD).write_text(
        run_summary.summary_markdown(result, config, summary, licence_line=licence.describe(), since=result.since),
        encoding="utf-8")  # fmt: skip
    run_summary.write_summary(folder, summary)

    out.result = result
    out.kit = kit_used
    out.programs = len(result.programs)
    out.todo = result.todo_count
    out.warnings = sum(1 for n in result.notes if n.kind == "WARNING")
    log(f"  {task.name}: {out.programs} programs, {out.todo} TODO, {out.warnings} warnings"
        + (f", {len(out.syntax_errors)} syntax errors" if out.syntax_errors else "")
        + (f", {fmt_percent(result.coverage.percent)} of {result.coverage.total} instructions converted"
           if result.coverage.total else ""))  # fmt: skip
    for line in kit_use.log_lines(task.name, kit_used) if kit_used is not None else []:
        log(line)
    if result.programs:  # the report's verdict, and when not workable the path to it
        path = analysis.path_to_workable(result).text()
        log(f"  {task.name}: {analysis.verdict(result).level}" + (f". {path}" if path else ""))
    if out.tp is not None:
        log(f"  {task.name}: {out.tp.summary()}")
    if out.karel is not None:
        log(f"  {task.name}: {out.karel.summary()}")
    if result.since is not None:
        log(f"  {task.name}: {result.since.short()}")
    elif result.karel_todo:
        log(f"  {task.name}: {result.karel_todo} TODO would be converted with --karel (KAREL option R632)")
    if result.taught is not None:
        log(f"  {task.name}: taught positions: {result.taught.summary()}")
        for point in result.taught.of(AGAIN):
            log(f"    touch up again: {point.program} P[{point.number}] {point.source}: {point.why}")
    return out


def convert_isolating(modules: list, config: ConversionConfig, routines: list[str] | None,
                      sources: dict[str, str], signals, program_modules: set[str] | None,
                      shared: ControllerScope) -> tuple[ConversionResult, list[tuple[str, str]]]:  # fmt: skip
    """convert(), leaving out a module CrossArm fails on outside a statement (a bug in CrossArm: one statement that
    fails is already a TODO of its own), so that one module never costs the task. Returns the result and (module,
    why) for each module left out. The modules CrossArm fails on are found converting each on its own; the
    numbers the failed conversion took are given back first. Raises when no module alone explains the failure."""
    saved = shared.checkpoint()
    try:
        return convert(modules, config, routines, sources, signals, program_modules, shared), []
    except Exception as exc:  # noqa: BLE001 - the modules are looked at one by one below
        first = exc
    failing: dict[int, str] = {}
    for module in modules:
        try:
            convert([module], config, None, {module.name: sources.get(module.name, "")}, signals, None,
                    ControllerScope.from_config(config))  # fmt: skip
        except Exception as exc:  # noqa: BLE001
            record_internal(exc, "module", module.name)
            failing[id(module)] = internal_error(exc)
    kept = [m for m in modules if id(m) not in failing]
    if not failing or not kept:
        raise first
    shared.restore(saved)
    result = convert(kept, config, routines, {m.name: sources[m.name] for m in kept if m.name in sources}, signals,
                     program_modules, shared)  # fmt: skip
    return result, [(m.name, failing[id(m)]) for m in modules if id(m) in failing]


def run(
    paths: list[Path],
    output: Path | None = None,
    config: ConversionConfig | None = None,
    routines: list[str] | None = None,
    eio: Path | None = None,
    log: Log = print,
    fanuc: list[Path] | None = None,
    tp: TpRequest | None = None,
    keep: KeepTaught | None = None,
    karel: KarelRequest | None = None,
    pack: bool = False,
    kit: Path | None = None,
) -> RunOutput:
    """Convert; with `tp`, also write the programs as .TP with FANUC MakeTP (fanuc/maketp.py), in TP/; with `keep`,
    keep the positions touched up on the robot (convert/taught.py). With config.karel, the KAREL programs called are
    written in KAREL/, compiled as `karel` says (default: for the robot of `tp`, else the newest version installed).
    With `pack`, the commissioning pack is written in PACK/ besides (crossarm.pack): the rest is written the same.
    With `kit` (a kit folder of crossarm kit, or its crossarm_kit.json), the standard library's data are numbered as
    in the kit and its routines the cell converts as the kit did are taken from it (crossarm.kit_use)."""
    given, lines = list(paths), []
    user_log = log

    def log(line: str) -> None:  # also kept for crossarm_log.txt
        lines.append(line)
        user_log(line)

    config = config or ConversionConfig()
    licence = current_licence()
    log(licence.describe())
    paths, detected = split_fanuc(paths)
    fanuc = [*(fanuc or []), *detected]
    if not paths:
        raise ValueError("only FANUC programs were given: add the ABB backup or RAPID files to convert")
    controller = None
    if fanuc:
        controller = read_controller(fanuc)
        log(f"Existing FANUC programs: {len(controller.programs)} read"
            + (f", {len(controller.skipped)} other files ignored" if controller.skipped else ""))  # fmt: skip
        log(f"  numbers already in use, left free: {controller.summary()}")
        reserved = {resource: dict(numbers) for resource, numbers in config.reserved.items()}
        for resource, numbers in controller.reserved().items():
            reserved.setdefault(resource, {}).update(numbers)
        for resource in RESOURCES:  # read, even if unused: 'no PR in use' is known, not unknown
            reserved.setdefault(resource, {})
        config = replace(config, reserved=reserved)
        if controller.robot:
            log(f"  robot: {controller.robot}")
            config = replace(config, target_robot=controller.robot)
            untouched = config.motion_profile is M20ID_25 and config.joint_speed_ref_mm_s == M20ID_25.joint_speed_ref_mm_s
            if untouched and not config.motion_profile_source:  # nothing given in the mapping file
                profile, how = profile_for(controller.robot)
                if how:
                    config = replace(config, motion_profile=profile, joint_speed_ref_mm_s=profile.joint_speed_ref_mm_s,
                                     motion_profile_source=how)  # fmt: skip
                log(f"  speeds and zones: {how or 'no profile measured on its series, the M-20iD/25 one is used'}")

    keeping = _keeping(keep, tp, log) if keep is not None else None
    library = kit_use.load(kit) if kit is not None else None

    with open_source(paths) as source:
        if not any(task.files for task in source.tasks):
            raise ValueError("no RAPID module found (.mod, .modx, .sys, .sysx, .prg)")
        location = source.location or Path.cwd()
        folder = output or unique_folder(location / f"crossarm_{source.name}")
        earlier = earlier_outputs(folder, None if output else location / f"crossarm_{source.name}")
        eio_path = eio or source.eio or (find_eio([Path(p) for p in paths]) if source.kind == "files" else None)
        signals = read_eio(eio_path) if eio_path else None

        what = "ABB backup" if source.kind == "backup" else "RAPID files"
        log(f"{what} '{source.name}': {len(source.tasks)} task(s)")
        if source.kind == "files" and len(source.tasks) > 1:
            log("  modules of the same name in several folders: each folder converted as a task of its own")
        if eio_path:
            log(f"I/O signal types from {eio_path.name} ({len(signals or {})} signals)")
        names = [task.name for task in source.tasks if task.files]
        if keeping is not None:
            keeping.tasks = len(names)
        parsed = [_parse_task(task) for task in source.tasks]
        # A PERS is shared by the tasks: what one task changes, a frame another computes from is not fixed.
        changed = Written.of(p.module for modules, _ in parsed for p in modules if p.module is not None)
        # A PERS a task declares without value has the one another task gives it.
        saved = saved_values(p.module for modules, _ in parsed for p in modules if p.module is not None)
        conflicts: list[kit_use.Conflict] = []
        if library is not None:  # the kit's numbers for the keys this cell uses, under its mapping file
            used = _used_keys(source, parsed, config, signals, routines, controller, changed, saved)
            config, conflicts = kit_use.impose(config, library, used)
            log(f"Kit '{library.name}' ({library.folder}): {len(library.routines)} routines of"
                f" {len(library.modules)} modules" + (f", {len(conflicts)} numbering conflicts with the mapping file"
                                                      if conflicts else ""))  # fmt: skip
        # One controller: its registers, flags and I/O are shared by every task converted here.
        shared = ControllerScope.from_config(config, controller.programs if controller else ())
        shared.written, shared.saved_pers = changed, saved
        tasks = []
        if tp is not None:
            log("Binary .TP programs: made by FANUC MakeTP, which loads each program into the robot's virtual "
                "controller (a cell open in ROBOGUIDE loses its programs of the same names)")  # fmt: skip
        if config.karel:
            karel = karel or KarelRequest(tp.robot if tp is not None else None)
            log("KAREL: what TP cannot compute is called in CrossArm's KAREL programs (the robot needs the KAREL "
                "option, R632)")  # fmt: skip
        owner, warning = None, ""
        if len(names) > 1 and config.programs:  # one file for several tasks: whose programs does it name?
            owner = mapping_task(config, [(t.name, [p.module for p in modules if p.module is not None])
                                          for t, (modules, _) in zip(source.tasks, parsed, strict=True) if t.files])  # fmt: skip
            if owner is None:
                warning = (f"the mapping file names programs (\"programs\") and the backup has {len(names)} tasks: which"
                           " task it was written for is not known, so its names apply to the routines of those names"
                           " in every task, which renames the programs of the others (MAIN_2_2). Add \"task\":"
                           " \"<task>\" to the file, as CrossArm writes it, and convert again")  # fmt: skip
                log(f"  mapping file: {warning}")
            else:
                log(f"  mapping file written for task {owner}: its program names apply to {owner} only")
        options = {
            "karel": config.karel, "map": bool(config.mapping_folder),
            "provided_routines": len(config.external_routines),
            "move_routines": sum(1 for convert in config.move_routines.values() if convert),
            "keep_taught": keeping is not None, "fanuc": controller is not None, "tp": tp is not None,
            "eio": eio_path is not None, **({"kit": True} if library is not None else {}),
        }  # fmt: skip
        # The previous conversions' summaries, read before this one writes over them.
        previous: dict[str, tuple[dict | None, program_diff.Unit | None]] = {}
        for task in source.tasks:
            inner = task.name if source.kind == "backup" or len(source.tasks) > 1 else ""
            summary, where = previous_conversion(earlier, inner)
            previous[task.name] = (summary, program_diff.read_unit(where, task.name) if where is not None else None)
        for task, parsed_task in zip(source.tasks, parsed, strict=True):
            task_folder = folder / task.name if source.kind == "backup" or len(source.tasks) > 1 else folder
            others = [name for name in names if name != task.name]
            task_config = config
            if owner is not None and task.name != owner:  # another task's names: left free, not given
                task_config = replace(config, programs={}, programs_elsewhere=frozenset(config.programs.values()))
            tasks.append(_convert_task(task, parsed_task, task_folder, task_config, signals, routines, source, log,
                                       shared, others, licence, (tp, folder / TP_FOLDER) if tp else None,
                                       keeping, (karel, folder / ktrans.FOLDER) if config.karel and karel else None,
                                       warning, options, *previous.get(task.name, (None, None)),
                                       (library, conflicts) if library is not None else None))  # fmt: skip
        written = None
        if pack:  # a copy of what was written, ordered for the USB stick, with its README and checklist
            parts = [commissioning.TaskPart(t.task, t.result, t.tp, t.karel) for t in tasks if t.result is not None]
            written = commissioning.write(folder, source.name, parts, config, licence, log)
        log(f"Output: {folder}")
        # What a user can send when a result looks wrong: stays next to the report.
        (folder / "crossarm_log.txt").write_text(log_text(given, fanuc, lines), encoding="utf-8")
        return RunOutput(source.name, source.kind, folder, tasks, eio_path, controller, licence, config, written)


def _used_keys(source: Source, parsed: list[tuple[list[ParseResult], list[str]]], config: ConversionConfig,
               signals, routines, controller: ControllerUsage | None, changed: Written,
               saved: dict) -> dict[str, set[str]]:  # fmt: skip
    """The keys of crossarm_mapping.json this input's conversion uses, by table: the input converted once without
    the kit, nothing written (kit_use.impose gives the kit's numbers to these only)."""
    scope = ControllerScope.from_config(config, controller.programs if controller else ())
    scope.written, scope.saved_pers = changed, saved
    used: dict[str, set[str]] = {}
    for task, (parsed_files, _) in zip(source.tasks, parsed, strict=True):
        modules = [p.module for p in parsed_files if p.module is not None]
        if not modules:
            continue
        program_names = {m.name.upper() for p, m in zip(parsed_files, modules, strict=True)
                         if Path(p.path) in set(task.program_files)}  # fmt: skip
        result, _ = convert_isolating(modules, config, routines,
                                      {m.name: p.text for p, m in zip(parsed_files, modules, strict=True)}, signals,
                                      program_names if source.kind == "backup" else None, scope)  # fmt: skip
        for table, keys in kit_use.used_keys(build_mapping(result, config)).items():
            used.setdefault(table, set()).update(keys)
    return used


def earlier_outputs(folder: Path, base: Path | None) -> list[Path]:
    """Where the previous conversion of this input may be: the output folder itself (a conversion into it again),
    then, without an output folder given (`base`: crossarm_<name> next to the input), the earlier outputs
    crossarm_<name>, crossarm_<name>_2... Which one is the previous conversion, and whether it is of the same backup,
    their crossarm_summary.json says (run_summary.compare), never their name."""
    out = [folder]
    if base is not None and base.parent.is_dir():
        pattern = re.compile(re.escape(base.name) + r"(_\d+)?")
        out += sorted(p for p in base.parent.iterdir() if p.is_dir() and p != folder and pattern.fullmatch(p.name))
    return out


def previous_summary(earlier: list[Path], inner: str) -> dict | None:
    """The previous conversion's summary of a task (`inner`: its folder in an output, "" for the output itself): the
    one in the output folder, else the newest of the earlier outputs."""
    return previous_conversion(earlier, inner)[0]


def previous_conversion(earlier: list[Path], inner: str) -> tuple[dict | None, Path | None]:
    """The previous conversion of a task: its summary and the folder it is in (previous_summary), (None, None)."""
    found = [(run_summary.read_summary(folder / inner / run_summary.SUMMARY_JSON), folder / inner) for folder in earlier]
    if found and found[0][0] is not None:
        return found[0]
    dated = [(s, where) for s, where in found[1:] if s is not None and isinstance(s.get("date"), str)]
    return max(dated, key=lambda pair: pair[0]["date"]) if dated else (None, None)


def mapping_task(config: ConversionConfig, tasks: list[tuple[str, list]]) -> str | None:
    """The task of the backup a mapping file naming programs was written for: the one its "task" key names, else the
    one whose folder it was read from (CrossArm writes one file per task folder), else the only task declaring every
    routine and interrupt it names. None: not known (a file written by hand, or before CrossArm 1.8, for a backup
    whose tasks have the same routines)."""
    upper = {name.upper(): name for name, _ in tasks}
    for hint in (config.task, config.mapping_folder):
        if hint and hint.upper() in upper:
            return upper[hint.upper()]
    keys = {key.split(".")[0] for key in config.programs if not key.startswith("CROSSARM.")}
    matches = []
    for name, modules in tasks:
        declared = {item.name.upper() for module in modules for item in (*module.routines, *module.declarations)}
        if keys <= declared:
            matches.append(name)
    return matches[0] if len(matches) == 1 else None


def _keeping(keep: KeepTaught, tp: TpRequest | None, log: Log) -> _Keeping:
    """The robot's programs and the earlier conversion's points, read once for every task."""
    robot = read_robot(keep.paths, tp)
    earlier = list(robot.earlier)
    if not earlier and keep.mapping is not None and (keep.mapping.parent / POINTS_FILE).is_file():
        earlier.append(read_points(keep.mapping.parent / POINTS_FILE))
    if not earlier:
        raise ValueError(
            f"--keep-taught: no {POINTS_FILE} of an earlier conversion found: give the earlier CrossArm output folder "
            "too (--keep-taught again), or its crossarm_mapping.json with --map. A conversion made before CrossArm "
            "1.6 has none: convert the earlier ABB backup again, with its mapping file, to make one"
        )  # fmt: skip
    where = ", ".join(f"`{p}`" for p in keep.paths)
    log(f"Taught positions: {len(robot.programs)} programs read on the robot"
        + (f", {len(robot.unread)} not read" if robot.unread else "")
        + f"; earlier conversion: {', '.join(str(e.path) for e in earlier)}")  # fmt: skip
    if robot.tp_files:
        log("  robot's .TP decoded by FANUC PrintTP, which goes through the robot's virtual controller (a cell open "
            "in ROBOGUIDE loses its programs of the same names)" + (f": {robot.tp_problem}" if robot.tp_problem else ""))  # fmt: skip
    return _Keeping(robot, earlier, f"{len(robot.programs)} read from {where}")
