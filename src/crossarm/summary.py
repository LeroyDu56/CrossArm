# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""What the window says, in plain words: kept apart from the interface so it can be tested.

The desktop app is used by people who will not read a log. Each step tells them
what CrossArm understood from their input, and the result tells them what needs
their attention first, in the order they should deal with it.
"""

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from crossarm.convert.analysis import Verdict, WorkablePath, blocking_causes, decide, todo_causes, workable_path
from crossarm.convert.taught import AGAIN, KEPT, POINTS_FILE
from crossarm.convert.translate import Blocker, VerdictFigures
from crossarm.fanuc.ktrans import FOLDER as KAREL_FOLDER
from crossarm.fanuc.maketp import FOLDER as TP_FOLDER
from crossarm.fanuc.usage import ControllerUsage
from crossarm.pipeline import Inspection, KeepCheck, RunOutput

RESOURCE_NAMES = {
    "UFRAME": "User frames (UFRAME)", "UTOOL": "Tool frames (UTOOL)", "R": "Registers (R)",
    "PR": "Position registers (PR)", "F": "Flags (F)", "DO": "Digital outputs (DO)",
    "DI": "Digital inputs (DI)", "GO": "Group outputs (GO)", "GI": "Group inputs (GI)", "TIMER": "Timers (TIMER)",
}  # fmt: skip


def plural(count: int, word: str, words: str | None = None) -> str:
    return f"{count} {word if count == 1 else (words or word + 's')}"


def describe_source(info: Inspection) -> str:
    """'ABB backup "Cell A": 2 robot tasks, 32 RAPID modules. I/O types read from EIO.cfg (210 signals).'"""
    if info.kind == "backup":
        tasks = ", ".join(f"{name} ({count})" for name, count in info.tasks)
        text = (f'ABB backup "{info.name}": {plural(len(info.tasks), "robot task")}, '
                f"{plural(info.modules, 'RAPID module')} — {tasks}.")  # fmt: skip
    elif len(info.tasks) > 1:  # modules of the same name in several folders: a task per folder
        tasks = ", ".join(f"{name} ({count})" for name, count in info.tasks)
        text = (f"{plural(info.modules, 'RAPID module')} ({info.name}), modules of the same name in several "
                f"folders: {plural(len(info.tasks), 'folder')} converted apart — {tasks}.")  # fmt: skip
    else:
        text = f"{plural(info.modules, 'RAPID module')} ({info.name})."
    if info.eio_signals is not None:
        text += f" I/O types read from EIO.cfg ({plural(info.eio_signals, 'signal')})."
    else:
        text += " No EIO.cfg: I/O types are guessed from how the programs use them."
    return text


def describe_controller(usage: ControllerUsage) -> str:
    """'25 programs read. Already in use, left free: UTOOL 3, R 40, DO 32.'"""
    if not usage.programs:
        return "No FANUC program found in it."
    text = f"{plural(len(usage.programs), 'program')} read."
    summary = usage.summary()
    text += " Nothing in use to avoid." if summary == "none" else f" Already in use, left free: {summary}."
    return text


def describe_keep(check: KeepCheck, tp_robot: bool = False) -> tuple[str, bool]:
    """What the touched-up positions step found, and whether the conversion can keep them:
    '12 robot programs read, 2 .TP to decode by FANUC PrintTP. Earlier conversion: crossarm_points.json (340 points).'"""
    found = []
    if check.programs:
        found.append(f"{plural(check.programs, 'robot program')} read")
    if check.tp_files:
        found.append(f"{plural(check.tp_files, '.TP', '.TP')} to decode by FANUC PrintTP when converting"
                     + (" (with the ROBOGUIDE robot chosen)" if tp_robot else ": choose a ROBOGUIDE robot of the same software"
                        ' under "Binary .TP programs" (it also writes the new programs as .TP)'))  # fmt: skip
    if check.unread:
        found.append(f"{plural(len(check.unread), 'program')} not readable ({', '.join(sorted(check.unread)[:3])})")
    text = (", ".join(found) if found else "No robot program found (.LS or .TP)") + "."
    if check.earlier:
        points = sum(len(e.points) for e in check.earlier)
        where = " next to your mapping file" if check.beside_mapping else ""
        text += f" Earlier conversion: {POINTS_FILE} found{where} ({plural(points, 'point')})."
    else:
        text += (f" No {POINTS_FILE} of an earlier conversion: add the CrossArm output folder the robot's programs"
                 ' were converted into, or choose its crossarm_mapping.json under "Your numbering".')  # fmt: skip
    usable = bool(check.earlier) and bool(check.programs or (check.tp_files and tp_robot))
    return text, usable


@dataclass(frozen=True)
class TaughtLine:
    """What became of the touch-ups (--keep-taught), for the result panel."""

    headline: str  # '12 points kept, 3 to touch up again'
    detail: str  # what else to know: programs not read, positions the new programs lose; '' when nothing
    level: str  # WARN: something to do about them; GOOD: every touch-up kept


def describe_taught(run: RunOutput) -> TaughtLine | None:
    """The points kept as touched up and to touch up again, every task together; None without --keep-taught."""
    every = [t.result.taught for t in run.tasks if t.result and t.result.taught is not None]
    if not every:
        return None
    kept = sum(len(t.of(KEPT)) for t in every)
    again = sum(len(t.of(AGAIN)) for t in every)
    unread = sum(len(t.unread) for t in every)
    foreign = sum(len(t.foreign) for t in every)
    detail = []
    if unread:
        detail.append(f"{plural(unread, 'program')} not read on the robot")
    if foreign:
        detail.append(f"{plural(foreign, 'position')} on the robot not in the new programs")
    return TaughtLine(f"{plural(kept, 'point')} kept, {again} to touch up again",
                      "; ".join(detail) + (": see the report." if detail else ""),
                      WARN if again or unread or foreign else GOOD)  # fmt: skip


WARN, INFO, GOOD = "warn", "info", "good"


@dataclass
class Summary:
    programs: int
    ready: int  # converted with no TODO
    to_review: int  # TODO entries
    folder: Path
    converted: float | None = None  # percent of the RAPID instructions converted; None: nothing to count
    # (level, text), most important first. WARN: must be dealt with before the programs are
    # loaded or run; INFO: where the work is; GOOD: something that went as it should.
    attention: list[tuple[str, str]] = field(default_factory=list)
    # The lines of attention that ask for something to be done; the others only inform.
    to_do: list[tuple[str, str]] = field(default_factory=list)
    report: Path | None = None
    # The decision, every task counted together, by the rule of the report's analysis (crossarm.convert.analysis).
    decision: Verdict | None = None
    # What would make a 'not ready' decision workable, every task counted together (analysis.workable_path).
    path: WorkablePath | None = None
    # With --keep-taught: the points kept as touched up and to touch up again.
    taught: TaughtLine | None = None
    # What changed since the previous conversion (crossarm_summary.json), one line per task compared.
    since: list[str] = field(default_factory=list)


def describe_since(run: RunOutput) -> list[str]:
    """What changed since the previous conversion, in one short line: a task's own (run_summary.Since.short), or the
    TODO of the tasks compared added up, saying when a backup changed and which options differ. [] when nothing was
    compared."""
    compared = [t.result.since for t in run.tasks if t.result and t.result.since is not None]
    if len(compared) <= 1:
        return [since.short() for since in compared]
    then, now = sum(s.todo[0] for s in compared), sum(s.todo[1] for s in compared)
    changed = sum(s.files_differ for s in compared)
    options = list(dict.fromkeys(option for s in compared for option in s.options))
    lead = ("Since the previous conversion" if not changed else
            f"Backup changed ({plural(changed, 'file')} differ{'s' if changed == 1 else ''}) since the previous conversion")  # fmt: skip
    programs = ""
    if all(s.changes is not None for s in compared):  # the programs compared one by one (crossarm.compare)
        moved = sum(len(s.changes.changes) for s in compared)
        programs = f", {plural(moved, 'program')} changed" if moved else ", programs identical"
    return [f"{lead}: TODO {then:,} -> {now:,} in {plural(len(compared), 'task')}{programs}"
            + (f" (options differ: {'; '.join(options)})" if options else "") + "."]


def run_path(run: RunOutput) -> WorkablePath | None:
    """The path to a workable verdict of every task counted together; with --karel's figures when a task has them
    (a task without them converts the same with --karel). None when nothing was converted."""
    results = [t.result for t in run.tasks if t.result]
    if not results:
        return None
    figures = [VerdictFigures.of(r) for r in results]
    karel = None
    if any(r.with_karel is not None for r in results):
        karel_figures = [r.with_karel or f for r, f in zip(results, figures, strict=True)]
        karel = sum(karel_figures[1:], karel_figures[0])
    return workable_path(sum(figures[1:], figures[0]), karel)


def summarize(run: RunOutput) -> Summary:
    ready = sum(t.result.clean_programs() for t in run.tasks if t.result)
    report = next((t.report_html for t in run.tasks if t.report_html), None)
    coverage = run.coverage
    summary = Summary(run.programs, ready, run.todo, run.folder, coverage.percent if coverage.total else None,
                      report=report)  # fmt: skip
    several = len(run.tasks) > 1
    attention = summary.attention

    def act(level: str, text: str) -> None:
        """A line that asks for something to be done."""
        attention.append((level, text))
        summary.to_do.append((level, text))

    notes = [note for t in run.tasks if t.result for note in t.result.notes]
    summary.decision = decide(
        programs=run.programs, percent=coverage.percent, todo=run.todo, blocking=blocking_causes(notes),
        over=[c.resource for t in run.tasks if t.result for c in t.result.capacity if not c.fits],
        causes=todo_causes(notes),
    )  # fmt: skip
    summary.path = run_path(run)
    summary.taught = describe_taught(run)
    summary.since = describe_since(run)

    # 1. What stops the programs from loading at all.
    for task in run.tasks:
        where = f"{task.task}: " if several else ""
        for c in task.result.capacity if task.result else []:
            if not c.fits:
                act(WARN, (
                    f"{where}{RESOURCE_NAMES.get(c.resource, c.resource)}: {c.highest} needed, "
                    f"the controller holds {c.limit}. Pin numbers in the mapping file or raise the limit."
                ))  # fmt: skip
    # 1b. What the robot must know before it moves: nothing in the programs sets the payload.
    payloads = sum(len(t.result.payloads()) + len(t.result.unknown_payloads()) for t in run.tasks if t.result)
    if payloads:
        text = (f"Set the payload of {plural(payloads, 'tool')} on the robot (PAYLOAD) before running: "
                "mass and centre of gravity are in the report.")  # fmt: skip
        act(WARN, text)
    # 1c. A bug in CrossArm, caught on one statement: the rest was converted, this must be reported.
    internal = sum(1 for t in run.tasks if t.result for n in t.result.notes if n.category == Blocker.INTERNAL)
    if internal:
        text = (f"{plural(internal, 'statement')} hit an internal error in CrossArm and {'is' if internal == 1 else 'are'}"
                " marked TODO: please send the report and crossarm_log.txt so it can be fixed.")  # fmt: skip
        act(WARN, text)
    # 2. Code that was not read.
    errors = sum(len(t.syntax_errors) for t in run.tasks)
    if errors:
        verb = "was" if errors == 1 else "were"
        text = f"{plural(errors, 'RAPID statement')} could not be read and {verb} skipped: listed at the end of the report."
        act(WARN, text)
    # 2b. The frames: one program sets them all, rather than every value typed on the pendant.
    setups = [t.result.setup.program.name for t in run.tasks
              if t.result and t.result.setup and t.result.setup.program]  # fmt: skip
    if setups:
        frames = sum(len(t.result.setup.written) for t in run.tasks if t.result and t.result.setup)
        text = (f"{' and '.join(f'{name}.LS' for name in setups)} set{'s' if len(setups) == 1 else ''} the"
                f" {plural(frames, 'tool and user frame')} on the robot: run {'it' if len(setups) == 1 else 'them'}"
                " once before the programs instead of typing the values in.")  # fmt: skip
        act(INFO, text)
    # 2c. Programs the user did not ask for, but which the others call.
    called = sum(len(t.result.from_system) for t in run.tasks if t.result)
    if called:
        text = (f"{plural(called, 'routine')} of the system modules {'is' if called == 1 else 'are'} written too:"
                " the programs call them, so the robot needs them.")  # fmt: skip
        attention.append((INFO, text))
    # 2d. Frames past what the controller holds: loaded from position registers, which must stay free.
    banked = [f for t in run.tasks if t.result for f in [*t.result.utools, *t.result.uframes] if f.bank is not None]
    if banked:
        registers = sorted(f.bank for f in banked if f.bank is not None)
        text = (f"{plural(len(banked), 'tool or user frame')} past what the controller holds "
                f"{'is' if len(banked) == 1 else 'are'} kept in PR[{registers[0]}] to PR[{registers[-1]}] and loaded "
                "before use: keep those registers free, or raise the controller's number of frames and set it "
                "under limits in the mapping file.")  # fmt: skip
        act(INFO, text)
    # 1d. Speeds and zones measured on another arm than the target's.
    config = run.config
    if config is not None and config.target_robot and not config.motion_profile_source:
        act(WARN, (
            f"Target robot {config.target_robot}: speeds and zones were measured on the "
            f"{config.motion_profile.name}, and another arm can differ by twice as much. Check joint speeds and "
            "corners on the robot, or measure it (see the report)."
        ))  # fmt: skip
    # 2e. Corners the FANUC cannot round as much as the ABB did at that speed.
    capped = sum(1 for t in run.tasks if t.result for use in t.result.zones.values() if use.capped)
    if capped:
        text = (f"{plural(capped, 'zone')} {'is' if capped == 1 else 'are'} rounder on the ABB than CNT100 at the same"
                " speed: the FANUC path stays closer to those points (listed in the report).")  # fmt: skip
        attention.append((INFO, text))
    # 3. Numbers pinned onto the robot's own.
    taken = sum(1 for t in run.tasks if t.result for n in t.result.notes if n.category == Blocker.TAKEN)
    if taken:
        verb = "is" if taken == 1 else "are"
        text = (f"{plural(taken, 'number')} pinned in your mapping file {verb} already used on the FANUC robot: "
                "check that it is the same signal or frame.")  # fmt: skip
        act(INFO, text)
    renamed = sum(1 for t in run.tasks if t.result for n in t.result.notes if n.category == Blocker.RENAMED)
    if renamed:
        text = (f"{plural(renamed, 'program')} renamed so as not to replace a program of the same name "
                "on the robot or in another task: listed in the report.")  # fmt: skip
        attention.append((INFO, text))
    # 4. Where the manual work is. Moves made inside the backup's own routines first: one line in the
    # mapping file converts them all, and on some backups they are most of the TODO.
    waiting: dict[str, int] = {}
    for task in run.tasks:
        for use in task.result.move_routines if task.result else []:
            if not use.converted:
                waiting[use.name] = waiting.get(use.name, 0) + use.calls
    if waiting:
        calls = sum(waiting.values())
        names = ", ".join(sorted(waiting, key=lambda name: -waiting[name])[:4]) + (", ..." if len(waiting) > 4 else "")
        text = (f"{plural(calls, 'move')} {'is' if calls == 1 else 'are'} made inside routines that also do something"
                f" else ({names}), so they are not converted yet: choose which ones to convert as moves.")  # fmt: skip
        act(INFO, text)
    blockers: Counter[str] = Counter()
    for task in run.tasks:
        for category, count, _ in task.result.grouped("TODO") if task.result else []:
            blockers[category] += count
    blockers.pop(Blocker.rapid("SYNTAX_ERROR"), None)  # already said in 2.
    if waiting:
        blockers.pop(Blocker.MOVE_ROUTINE, None)  # just said
    if blockers:
        category, count = blockers.most_common(1)[0]
        act(INFO, f"Review the {plural(run.todo, 'item')} marked TODO, listed in the report."
                  f" Most come from: {category} ({count * 100 // run.todo} %).")  # fmt: skip
    elif run.programs and not errors:
        attention.append((GOOD, "Nothing to review: every routine was converted."))
    # 5. The numbering.
    if run.controller is not None:
        attention.append((GOOD, f"Numbers already used on the FANUC robot were left free ({run.controller.summary()})."))
    elif run.programs:
        act(INFO, "No FANUC backup was given, so numbering starts at 1: check it against the numbers the robot already uses,"
                  " or add its backup and convert again.")  # fmt: skip
    # 6. The binary .TP copies, when asked for.
    exports = [t.tp for t in run.tasks if t.tp is not None]
    problem = next((e.problem for e in exports if e.problem), "")
    refused = sum(len(e.refused) for e in exports)
    made = sum(len(e.made) for e in exports)
    if problem:
        act(WARN, f"No .TP written: {problem}. The .LS programs are written as usual.")
    elif refused:
        act(WARN, f"MakeTP refused {plural(refused, 'program')}: see the report; load their .LS instead.")
    if made:
        text = f"{plural(made, 'program')} also written as .TP in the {TP_FOLDER} folder, ready to copy to a USB stick."
        attention.append((GOOD, text))
    # 7. KAREL (--karel): the programs to load first; without it, what it would convert.
    karel = [t.karel for t in run.tasks if t.karel is not None]
    names = sorted({name for export in karel for name in export.written})
    if names:
        problem = next((e.problem for e in karel if e.problem), "")
        act(WARN if problem else GOOD,
            f"KAREL programs {', '.join(names)} in the {KAREL_FOLDER} folder: load them before the programs;"
            f" the robot needs the KAREL option (R632)." + (f" Not compiled: {problem}." if problem else ""))  # fmt: skip
    would = sum(t.result.karel_todo for t in run.tasks if t.result)
    if would:
        text = (f"{plural(would, 'TODO', 'TODO')} would be converted with KAREL programs (turn that option on, or --karel), loaded"
                " before the programs: a real robot needs the KAREL option (R632).")  # fmt: skip
        attention.append((INFO, text))
    return summary


__all__ = [
    "GOOD",
    "INFO",
    "RESOURCE_NAMES",
    "WARN",
    "Summary",
    "describe_controller",
    "describe_keep",
    "describe_since",
    "describe_source",
    "describe_taught",
    "plural",
    "summarize",
]  # fmt: skip
