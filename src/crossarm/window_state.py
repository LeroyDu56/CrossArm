# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""The desktop window without its interface: what was given, what was chosen, what the conversion said.

webui.py shows it: the page calls an action by name (ACTIONS), and is sent snapshot(), a JSON-ready dict, each time
something changed. Nothing here knows about the page, WebView2 or Tk, so all of it is tested without a display.
Reading and converting run in a thread of their own, one job at a time; the native dialogs and the programs opened
are the caller's (Shell).

The wording both windows share (this one and the Tk one, gui.py) is here too.
"""

import json
import threading
import zipfile
from collections import deque
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from crossarm import __version__, anonymize, diagnose, pipeline
from crossarm.convert import ConversionConfig
from crossarm.convert.analysis import MIN_CONVERTED
from crossarm.convert.coverage import fmt_percent
from crossarm.convert.run_summary import SUMMARY_MD
from crossarm.convert.taught import OUTPUT_MARKS
from crossarm.fanuc.ktrans import FOLDER as KAREL_FOLDER
from crossarm.fanuc.ktrans import find_ktrans
from crossarm.fanuc.maketp import FOLDER as TP_FOLDER
from crossarm.fanuc.maketp import TpRequest, check_robot, find_maketp
from crossarm.fanuc.usage import ControllerUsage, is_fanuc_input, read_controller
from crossarm.licence import CONTACT, LICENCE_FILE, licence_folder, read_licence
from crossarm.licence import current as current_licence
from crossarm.pack import README as PACK_README
from crossarm.rapid import RAPID_SUFFIXES
from crossarm.summary import (
    describe_controller,
    describe_keep,
    describe_source,
    plural,
    summarize,
)
from crossarm.support import write_error_report

# The issue form for a diagnostic report: the browser opens it empty, the user attaches the files. No data in the URL.
ISSUE_URL = "https://github.com/LeroyDu56/CrossArm/issues/new?template=diagnostic_report.yml"

HOW_IT_WORKS = """\
What CrossArm does
CrossArm reads an ABB robot program (RAPID) and writes the equivalent FANUC programs (.LS). \
Motions, frames, I/O, registers and program logic are converted. What cannot be converted \
faithfully is never guessed: it is marked TODO in the program and listed in the report.

What you get, next to your ABB backup
  - one .LS program per RAPID routine, to load in ROBOGUIDE or on the controller;
  - crossarm_report.html: what was converted, what needs review, and the frames and I/O \
to set up on the robot;
  - SETUP_FRAMES.LS: sets the tool and user frames on the robot, run once before the \
programs instead of typing the values in (it starts with a pause, since it overwrites them);
  - crossarm_mapping.json: the frame, register and I/O numbers the programs use.

Getting the numbers right
The first run numbers everything from 1. To match your cell: give the backup of the \
"FANUC robot" (its numbers already in use are left free), or edit crossarm_mapping.json, \
choose it under "Your numbering" and convert again.

A robot that cannot load .LS programs
Without the ASCII Upload option, a FANUC controller loads only binary .TP programs. If \
ROBOGUIDE is installed, "Binary .TP programs" has FANUC MakeTP write them too, in a TP folder to copy to \
a USB stick: choose the ROBOGUIDE robot folder (...\\Robot_1) of a robot like yours, of the \
same software version. MakeTP loads each program into that robot's virtual controller: \
with its cell open in ROBOGUIDE it is quicker, but a program of the same name there is removed.

Converting again for a robot already commissioned
The points are touched up on the robot at commissioning. When the ABB program changes later, \
"Positions touched up" keeps them: give the robot's programs as they are now (.LS, or .TP decoded \
by FANUC PrintTP with the ROBOGUIDE robot chosen under "Binary .TP programs") and the CrossArm output they were converted into \
(its crossarm_points.json). A point unchanged in the backup keeps its taught value; one whose \
ABB position or frame changed gets the new theoretical value, to touch up again. The report \
lists each point.

What TP cannot compute
Some RAPID computes poses while it runs (PoseMult, PoseInv, RelTool, DefFrame of poses and points \
the programs change, frames calibrated from them) and writes text files. TP cannot: those lines \
stay TODO, and the report says how many KAREL would convert. "KAREL programs" writes them as calls \
to CrossArm's own, in a KAREL folder: load each .pc before the programs. The robot \
needs the KAREL option (R632). Sockets stay TODO.

Moves inside routines
Many backups move through the integrator's own routines (a "MoveL" that also picks a station, \
checks a zone...). One that only moves is converted as the move. One that also does something \
else is your call: after a conversion, "Moves inside routines" lists them with what they do \
besides; ticked ones are converted as the plain move, and that extra part is left out.

Before running a robot
The programs are a starting point for commissioning, not programs to run blind. Load them \
in ROBOGUIDE, work through every TODO in the report, and check reachability: another robot \
model may need another posture. The points are the ABB's, as theoretical points: touch them \
up on the robot. The path between them stays within 10 mm of the ABB's.

Your files
Everything runs on this computer: no file is sent anywhere. The output is written next to \
your input, in a new crossarm_<name> folder; a previous one is never overwritten.

Helping improve CrossArm
"Create diagnostic report" writes crossarm_diag.md and crossarm_diag.json next to your input: \
what CrossArm understood and converted, as counts only, with no name, comment, text, position or \
path of your backup. Read the .md to see exactly what it holds. Nothing is sent: "Open a GitHub \
issue" opens the issue page in your browser, where you attach the two files if you choose to. \
"Anonymized copy" writes a .zip of the backup that converts the same, every name and text replaced.

Licence
Free for evaluation, development, teaching and personal use. Production use needs a \
commercial licence: enzoleroy56@gmail.com. Without one, every program CrossArm writes starts \
with "CrossArm EVALUATION copy". A licence is on quote, per company, valid for one year, renewable: \
the steps are in LICENSING.md on GitHub. To install a licence file, click the licence status at the \
top right of the window.
CrossArm is independent and not affiliated with ABB or FANUC."""

LICENCE_TEXT = (
    "CrossArm is free to evaluate, develop with, teach and learn. Using its programs in production —"
    " on a robot doing real work, or delivered to a customer — needs a commercial licence. Without"
    " one, every program it writes starts with \"CrossArm EVALUATION copy\".\n\n"
    f"To get a licence, write to {CONTACT} with your company, a contact, your country and"
    " what you plan to convert. It is on quote, per company, valid for one year from its issue date,"
    " renewable. The steps: LICENSING.md in the CrossArm repository on GitHub."
)  # fmt: skip


def move_decisions(run: pipeline.RunOutput) -> list[tuple[str, str, str, int, str, bool]]:
    """(upper-case key, name, instruction, calls, what else it does, converted) for every routine of this run
    that makes a move and something else: the ones the user decides on."""
    found: dict[str, list] = {}
    for task in run.tasks:
        for use in task.result.move_routines if task.result else []:
            if use.pure:
                continue
            key = use.name.upper()
            if key in found:
                found[key][2] += use.calls
            else:
                found[key] = [use.name, use.instruction, use.calls, use.also_does, use.converted]
    return [(key, *found[key]) for key in sorted(found, key=lambda k: -found[k][2])]  # type: ignore[misc]


def mapping_description(path: Path) -> str:
    name, task, pinned = _read_mapping(path)
    return f"{name}{f' (task {task})' if task else ''}: {plural(pinned, 'number')} pinned."


def _read_mapping(path: Path) -> tuple[str, str, int]:
    """(file name, the task it was written for or '', numbers it pins)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    pinned = sum(len(v) for k, v in data.items() if isinstance(v, dict) and k not in ("limits", "reserved"))
    return path.name, data["task"] if isinstance(data.get("task"), str) else "", pinned


class Shell(Protocol):
    """What the state asks of the computer: native dialogs, and opening what was written."""

    def pick_folder(self) -> Path | None: ...
    def pick_files(self, label: str, patterns: tuple[str, ...], several: bool) -> list[Path]: ...
    def open(self, path: Path) -> None: ...
    def show(self, path: Path) -> None: ...  # its folder, the file selected
    def browse(self, url: str) -> None: ...


ROBOT_FILES = ("*.ls", "*.tp", "*.zip")
# What a button chooses: (input it goes to, dialog label, patterns, several). No pattern: a folder.
PICKS: dict[str, tuple[str, str, tuple[str, ...], bool]] = {
    "source_folder": ("source", "", (), False),
    "source_zip": ("source", "Zipped ABB backup", ("*.zip",), False),
    "source_files": ("source", "RAPID modules", tuple(f"*{s}" for s in sorted(RAPID_SUFFIXES)), True),
    "source_more": ("more", "RAPID modules", tuple(f"*{s}" for s in sorted(RAPID_SUFFIXES)), True),
    "robot_folder": ("robot", "", (), False),
    "mapping_file": ("mapping", "Mapping file", ("*.json",), False),
    "tp_folder": ("tp", "", (), False),
    "tp_ini": ("tp", "Robot configuration", ("*.ini",), False),
    "keep_folder": ("keep", "", (), False),
    "keep_files": ("keep", "Robot programs", ROBOT_FILES, True),
    "keep_output": ("keep", "", (), False),
    "licence_file": ("licence", "CrossArm licence", ("*.licence",), False),
}
OPTIONS = ("mapping", "karel", "tp", "keep")  # under "More options"
FAILED = {"diagnose": "The diagnostic report", "anonymize": "The anonymized copy"}
RECENT_LINES = 9  # of the log, shown while converting


class WindowState:
    def __init__(self, shell: Shell, changed: Callable[[], None] = lambda: None) -> None:
        """`changed` is called, from any thread, each time snapshot() has something new to say."""
        self.shell, self.changed = shell, changed
        self._lock = threading.RLock()
        self._idle = threading.Condition(self._lock)
        self._next: deque[Callable[[], None]] = deque()  # jobs waiting for the one running

        self.source: list[Path] = []  # RAPID inputs, FANUC ones set aside
        self.inspection: pipeline.Inspection | None = None
        self.robot: list[Path] = []  # the FANUC robot the programs will run on
        self.usage: ControllerUsage | None = None
        self.mapping: Path | None = None
        self._mapping_read = ("", "", 0)  # its name, the task it was written for, the numbers it pins
        self.tp_robot: Path | None = None  # .TP files too, made by FANUC MakeTP for this robot
        self.keep: list[Path] = []  # the robot's programs as they are now and the earlier output (--keep-taught)
        self.keep_check: pipeline.KeepCheck | None = None
        self.karel = self.pack = False
        self.ktrans = False  # FANUC ktrans found, looked for when KAREL is turned on
        # Routines making a move and something else: convert their calls as the move? Chosen after a first
        # conversion; overrides the mapping file for this input.
        self.move_choices: dict[str, bool] = {}
        self.problems: dict[str, str] = {}  # input -> why what was chosen for it is not used
        self.licence = current_licence()
        self.licence_note = ("", False)  # what the last installation said, and whether it failed

        self.busy: tuple[str, str] | None = None  # (stage, what the window says it is doing)
        self.convert_next = False  # files dropped on the exe icon: converted once read
        self.last: pipeline.RunOutput | None = None
        self._result: dict | None = None  # its snapshot: worked out once
        self._opens: dict[str, tuple[str, Path]] = {}  # what the page can open, by id: it never sends a path
        self.outdated = False  # an option changed since `last`
        self.failure: dict | None = None  # the conversion that failed, or the report or copy
        self.dialog: dict | None = None  # diagnostic, anonymized or log, opened from here
        self.view = ("source", 0)  # where the page should go, and a count: it goes there when the count changes
        self.log_lines: list[str] = []

    # -- actions, called by name from the page ---------------------------------

    def act(self, name: str, args: list) -> None:
        """Run an action of the page. Only the names in ACTIONS exist; a wrong call changes nothing."""
        method = ACTIONS.get(name)
        if method is None:
            raise ValueError(f"no action {name!r}")
        method(self, *args)

    def pick(self, what: str) -> None:
        target, label, patterns, several = PICKS[what]
        if self.busy:
            return
        if patterns:
            paths = self.shell.pick_files(label, patterns, several)
        else:
            folder = self.shell.pick_folder()
            paths = [folder] if folder else []
        if paths:
            self._give(target, paths)

    def _give(self, target: str, paths: list[Path]) -> None:
        if target == "source":
            self.choose_source(paths)
        elif target == "more":
            self.choose_source([*self.source, *(p for p in paths if p not in self.source)])
        elif target == "robot":
            self.choose_robot(paths)
        elif target == "mapping":
            self.choose_mapping(paths[0])
        elif target == "tp":
            self.choose_tp_robot(paths[0])
        elif target == "keep":
            self.add_keep(paths)
        else:
            self.install_licence(paths[0])

    def drop(self, paths: list[Path], view: str = "", convert: bool = False) -> None:
        """Files dropped in the window (`view`: the input shown), or given to the exe (converted once read).
        Each goes to the input it is for: dropping both backups together sets both."""
        if self.busy or not paths:
            return

        def sort() -> dict[str, list[Path]]:
            found: dict[str, list[Path]] = {}
            for path in paths:
                found.setdefault(view if view in ("keep", "tp") else recognize(path), []).append(path)
            return found

        def sorted_(found: dict[str, list[Path]]) -> None:
            # What needs no reading first; the ABB program last, so that the window ends on it.
            for target in ("licence", "mapping", "tp", "keep", "robot", "source"):
                if target in found:
                    self._next.append(lambda t=target, p=found[target]: self._give_dropped(t, p))
            self.convert_next = convert and "source" in found

        self._run("drop", "Reading what was dropped...", sort, sorted_)

    def _give_dropped(self, target: str, paths: list[Path]) -> None:
        if target != "licence":
            self._show(target)  # where it went
        self._give(target, paths)

    def clear(self, what: str) -> None:
        with self._lock:
            if self.busy:
                return
            self.problems.pop(what, None)
            if what == "source":
                self.source, self.inspection = [], None
                self._forget_result()
            elif what == "robot":
                self.robot, self.usage = [], None
            elif what == "mapping":
                self.mapping = None
            elif what == "tp":
                self.tp_robot = None
            elif what == "keep":
                self.keep, self.keep_check = [], None
            self._option_changed()
        if what == "mapping":  # an earlier conversion's points may have been found next to it
            self._check_keep(self.keep)

    def remove(self, what: str, index: int) -> None:
        """Take one file out of an input holding several."""
        paths = {"source": self.source, "keep": self.keep}.get(what, [])
        if self.busy or not 0 <= index < len(paths):
            return
        left = [p for i, p in enumerate(paths) if i != index]
        if not left:
            self.clear(what)
        elif what == "source":
            self.choose_source(left)
        else:
            self._check_keep(left)

    def set_karel(self, on: bool) -> None:
        with self._lock:
            if not self.busy:
                self.karel, self.ktrans = bool(on), bool(on) and find_ktrans() is not None
                self._option_changed()

    def set_pack(self, on: bool) -> None:
        with self._lock:
            if not self.busy:
                self.pack = bool(on)
                self._option_changed()

    def _option_changed(self) -> None:
        self.outdated, self.failure = self.last is not None, None
        self.changed()

    def open(self, key: str) -> None:
        """Open or show something written, by the id the snapshot gave it."""
        found = self._opens.get(key)
        if found is None:
            return
        how, path = found
        try:
            (self.shell.show if how == "show" else self.shell.open)(path)
        except OSError:  # no program opens it (.md, .json), or it was moved since
            if path.exists():
                self.shell.show(path)

    def report_issue(self) -> None:
        """The issue form in the user's browser. The URL carries no data: the user attaches the files there."""
        self.shell.browse(ISSUE_URL)

    def show_log(self) -> None:
        with self._lock:
            self.dialog = {"kind": "log"}
            self.changed()

    def close_dialog(self) -> None:
        with self._lock:
            self.dialog = None
            self.changed()

    def dismiss_failure(self) -> None:
        with self._lock:
            self.failure = None
            self._show("result" if self._result else "source")
            self.changed()

    # -- the inputs --------------------------------------------------------------

    def choose_source(self, paths: list[Path]) -> None:
        """Inspect the input and say what it holds."""

        def read(info: pipeline.Inspection) -> None:
            self.source, self.inspection = [p for p in paths if p not in info.fanuc], info
            self.move_choices = {}  # they were about the previous input's routines
            if info.fanuc:  # FANUC backup given together with the ABB one
                self._next.append(lambda: self.choose_robot(info.fanuc))
            elif not self.convert_next:
                self._show("source")

        with self._lock:
            if self.busy:
                return
            self.source, self.inspection = list(paths), None
            self._forget_result()
            self._show("source")
        self._run("source", "Reading the ABB program...", lambda: pipeline.inspect(paths), read)

    def choose_robot(self, paths: list[Path]) -> None:
        def job() -> ControllerUsage:
            if not all(is_fanuc_input(p) for p in paths):
                raise ValueError("no FANUC .LS program in this folder, or it also holds RAPID modules")
            return read_controller(paths)

        def read(usage: ControllerUsage) -> None:
            self.robot, self.usage = list(paths), usage
            self._option_changed()

        self._run("robot", "Reading the FANUC programs...", job, read)

    def choose_mapping(self, path: Path) -> None:
        with self._lock:
            if self.busy:
                return
            try:
                ConversionConfig.from_mapping_file(path)
                read = _read_mapping(path)
            except (OSError, ValueError, TypeError, AttributeError) as exc:
                self._refuse("mapping", f"{path.name} is not usable: {exc}")
                return
            self.problems.pop("mapping", None)
            self.mapping, self._mapping_read = path, read
            self._option_changed()
        self._check_keep(self.keep)  # an earlier conversion's points may lie next to it

    def choose_tp_robot(self, robot: Path) -> None:
        with self._lock:
            if self.busy:
                return
            maketp = find_maketp()
            problem = "FANUC MakeTP not found (installed with ROBOGUIDE)" if maketp is None else check_robot(robot)
            if problem:
                self._refuse("tp", f"{robot.name} is not usable: {problem}")
                return
            self.problems.pop("tp", None)
            self.tp_robot = robot
            self._option_changed()

    def add_keep(self, paths: list[Path]) -> None:
        """Add to what "Positions touched up" was given, and say at once what is in it."""
        self._check_keep([*self.keep, *(p for p in paths if p not in self.keep)])

    def _check_keep(self, paths: list[Path]) -> None:
        mapping = self.mapping

        def checked(check: pipeline.KeepCheck) -> None:
            self.keep, self.keep_check = list(paths), check
            self._option_changed()

        if paths:
            self._run("keep", "Reading the robot's programs...", lambda: pipeline.check_keep(paths, mapping), checked)

    def _refuse(self, what: str, why: str) -> None:
        self.problems[what] = f"{why[:1].upper()}{why[1:]}{'' if why.endswith('.') else '.'}"
        self._show(what)
        self.changed()

    # -- conversion ----------------------------------------------------------------

    def _config(self) -> ConversionConfig:
        config = ConversionConfig.from_mapping_file(self.mapping) if self.mapping else ConversionConfig()
        config.move_routines.update(self.move_choices)
        config.karel = self.karel
        return config

    def convert(self) -> None:
        source, robot, pack = list(self.source), list(self.robot), self.pack
        if self.inspection is None or self.busy:
            return
        tp = TpRequest(self.tp_robot) if self.tp_robot else None
        keep = pipeline.KeepTaught(list(self.keep), self.mapping) if self.keep else None

        def log(line: str) -> None:
            with self._lock:
                self.log_lines.append(line)
            self.changed()

        def job() -> pipeline.RunOutput:
            return pipeline.run(source, config=self._config(), log=log, fanuc=robot or None, tp=tp, keep=keep, pack=pack)

        def done(run: pipeline.RunOutput) -> None:
            self.last, self.outdated = run, False
            self._describe_result(run)
            self._show("result")

        with self._lock:
            del self.log_lines[:]
            self._forget_result()
            self._show("result")
        self._run("convert", "Converting...", job, done)

    def convert_moves(self, choices: dict[str, bool]) -> None:
        """Convert again, the calls of the routines ticked as the plain move each makes."""
        if self.last is None or self.busy:
            return
        known = {key for key, *_ in move_decisions(self.last)}
        self.move_choices.update({key: bool(on) for key, on in choices.items() if key in known})
        self.convert()

    # -- diagnostic report, anonymized copy -------------------------------------------

    def create_diagnostic(self) -> None:
        """crossarm_diag.json + .md for the chosen input, converted with the window's choices (as `crossarm
        diagnose` would), then shown: the user reads what they would send before deciding to send it."""
        if self.inspection is None or self.busy:
            return
        source, robot = list(self.source), list(self.robot)

        def job() -> Path:
            diag = diagnose.diagnose(source, self._config(), fanuc=robot or None)
            return diagnose.write(diag, diagnose.default_folder(source))[1]

        def done(md: Path) -> None:
            self._opens["diagnostic"] = ("open", md.parent)
            self.dialog = {"kind": "diagnostic", "folder": md.parent.name, "files": [diagnose.DIAG_MD, diagnose.DIAG_JSON],
                           "text": md.read_text(encoding="utf-8")}  # fmt: skip

        self._run("diagnose", "Writing the diagnostic report...", job, done)

    def create_anonymized(self) -> None:
        if self.inspection is None or self.busy:
            return
        source = list(self.source)

        def done(path: Path) -> None:
            self._opens["anonymized"] = ("show", path)
            self.dialog = {"kind": "anonymized", "file": path.name, "report": anonymize.REPORT, "contact": CONTACT,
                           "limit": anonymize.LIMIT}  # fmt: skip

        self._run("anonymize", "Writing the anonymized copy...",
                  lambda: anonymize.write(anonymize.anonymize(source), anonymize.default_output(source)), done)  # fmt: skip

    # -- licence -----------------------------------------------------------------

    def install_licence(self, chosen: Path) -> None:
        found = read_licence(chosen)
        target = licence_folder() / LICENCE_FILE
        problem = "" if found.licensed else found.reason
        if not problem:
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(chosen.read_bytes())
            except OSError as exc:
                problem = str(exc)
        with self._lock:
            self.licence = current_licence()
            self.licence_note = ((f"Not installed: {problem}.", True) if problem else
                                 (f"Installed in {target}. Programs converted from now on carry the licence.", False))  # fmt: skip
            self.changed()

    # -- jobs ----------------------------------------------------------------------

    def _run(self, stage: str, text: str, job: Callable, done: Callable) -> None:
        """`job` in a thread, then `done` with its result; the jobs in _next follow, then a conversion when asked."""
        with self._lock:
            if self.busy:
                return
            self.busy = (stage, text)
            self.problems.pop(stage, None)
            self.changed()
        threading.Thread(target=self._work, args=(stage, job, done), daemon=True).start()

    def _work(self, stage: str, job: Callable, done: Callable) -> None:
        context = {"stage": stage, "input": self.source, "target": self.robot, "mapping": self.mapping}
        try:
            result = job()
            with self._lock:
                done(result)
        except (OSError, ValueError, TypeError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
            self._failed(stage, str(exc))
        except Exception as exc:  # noqa: BLE001 - never leave the window stuck on "busy"
            # A bug: keep the traceback, and say where it is.
            try:
                self._opens["error"] = ("show", write_error_report(exc, context))
            except OSError:
                self._opens.pop("error", None)
            self._failed(stage, f"unexpected error ({type(exc).__name__}): {exc}", unexpected=True)
        with self._lock:
            self.busy = None
            while self._next and not self.busy:
                self._next.popleft()()
            if not self.busy and self.convert_next:
                self.convert_next = False
                self.convert()
            self._idle.notify_all()
            self.changed()

    def _failed(self, stage: str, message: str, unexpected: bool = False) -> None:
        with self._lock:
            message = f"{message[:1].upper()}{message[1:]}"
            self.log_lines.append(f"ERROR: {message}")
            if stage in ("source", "robot", "keep") and not unexpected:
                if stage == "source":
                    self.convert_next = False
                self._refuse(stage, message)
                return
            self.convert_next = False
            self._next.clear()
            if stage == "source":
                self._refuse(stage, message)
            self.failure = {"what": FAILED.get(stage, "The conversion" if stage == "convert" else "Reading the files"),
                            "message": message, "file": unexpected and "error" in self._opens, "contact": CONTACT}  # fmt: skip
            self._show("failure")

    def wait(self, timeout: float = 60) -> bool:
        """Until nothing runs any more (tests)."""
        with self._idle:
            return self._idle.wait_for(lambda: self.busy is None, timeout)

    def _show(self, view: str) -> None:
        self.view = (view, self.view[1] + 1)

    def _forget_result(self) -> None:
        self.last, self._result, self.failure, self.outdated = None, None, None, False

    # -- what the page shows --------------------------------------------------------

    def snapshot(self) -> dict:
        with self._lock:
            ready = self.inspection is not None and self.busy is None
            stage, text = self.busy or ("", "")
            return {
                "version": __version__,
                "view": list(self.view),
                "busy": {"stage": stage, "text": text, "lines": self.log_lines[-RECENT_LINES:]} if self.busy else None,
                "ready": ready,
                "status": self._status(),
                "inputs": {"source": self._source(), "robot": self._robot(), "mapping": self._mapping(),
                           "karel": self._karel(), "tp": self._tp(), "keep": self._keep()},
                "options_on": sum((self.mapping is not None, self.karel, self.tp_robot is not None, bool(self.keep))),
                "karel": self.karel,
                "pack": self.pack,
                "plan": self._plan(),
                "result": self._result,
                "outdated": self.outdated,
                "failure": self.failure,
                "dialog": self._dialog(),
                "licence": {
                    "licensed": self.licence.licensed, "status": self.licence.describe(),
                    "path": str(self.licence.path or ""), "note": self.licence_note[0], "failed": self.licence_note[1],
                },
            }  # fmt: skip

    def _status(self) -> dict:
        """One line under Convert: what to do now."""
        if self.busy:
            return {"kind": "busy", "text": "The result opens here when it is done." if self.busy[0] == "convert" else self.busy[1]}
        if self.inspection is None:
            return {"kind": "idle", "text": "Start with the ABB program."}
        if self.outdated:
            return {"kind": "warn", "text": "Options changed: convert again to apply them."}
        if self.failure:
            return {"kind": "fail", "text": f"{self.failure['what'].removeprefix('The ').capitalize()} failed."}
        if self.last is not None:
            return {"kind": "ok", "text": f"Done: {plural(self.last.programs, 'program')} written."}
        return {"kind": "ready", "text": "Ready to convert."}

    def _dialog(self) -> dict | None:
        if self.dialog and self.dialog["kind"] == "log":
            return {"kind": "log", "text": "\n".join(self.log_lines) or "Nothing converted yet."}
        return self.dialog

    def _input(self, key: str, *, chosen: bool, line: str, name: str = "", text: str = "", facts: list | None = None,
               entries: list[Path] | None = None) -> dict:  # fmt: skip
        """One row on the left and its panel: `line` under its title, then what was read (`facts`: label and text, or
        a list shown as chips)."""
        reading = self.busy is not None and self.busy[0] == key
        problem = self.problems.get(key, "")
        state = "busy" if reading else "ok" if chosen else "fail" if problem else "none"
        if problem and chosen:
            problem += " What was chosen before is kept."
        return {
            "state": state, "name": name, "text": text, "problem": problem, "facts": facts or [],
            "line": "Reading..." if reading else "Not usable: see why" if state == "fail" else line,
            "entries": [{"name": p.name or str(p), "path": str(p)} for p in entries or []],
        }  # fmt: skip

    def _source(self) -> dict:
        info = self.inspection
        if info is None:
            return self._input("source", chosen=False, line="Not chosen yet", name=_names(self.source), entries=self.source)
        modules = plural(info.modules, "RAPID module")
        facts: list[list] = [["Read as", "ABB controller backup" if info.kind == "backup" else "RAPID files"]]
        if info.kind == "backup" or len(info.tasks) > 1:
            label = "Robot tasks" if info.kind == "backup" else "Converted apart"
            facts.append([label, [f"{name} · {plural(count, 'module')}" for name, count in info.tasks]])
        facts.append(["RAPID modules", f"{info.modules}"])
        facts.append(["I/O types", f"read from EIO.cfg ({plural(info.eio_signals, 'signal')})" if info.eio_signals is not None
                      else "guessed from how the programs use them (no EIO.cfg)"])  # fmt: skip
        name = info.name if info.kind == "backup" else _names(self.source)
        return {**self._input("source", chosen=True, line=f"{name} · {modules}", name=name, text=describe_source(info),
                              facts=facts, entries=self.source),
                "files": info.kind == "files" and all(map(_is_file, self.source))}  # fmt: skip

    def _robot(self) -> dict:
        if self.usage is None:
            return self._input("robot", chosen=False, line="Numbering starts at 1")
        used = self.usage.summary()
        facts: list[list] = [["Robot", self.usage.robot]] if self.usage.robot else []
        facts += [["Programs read", f"{len(self.usage.programs)}"],
                  ["In use, left alone", "nothing" if used == "none" else used.split(", ")]]  # fmt: skip
        name = _names(self.robot)
        return self._input("robot", chosen=True, line=f"{name} · {plural(len(self.usage.programs), 'program')}", name=name,
                           text=describe_controller(self.usage), facts=facts, entries=self.robot)  # fmt: skip

    def _mapping(self) -> dict:
        if self.mapping is None:
            return self._input("mapping", chosen=False, line="Automatic")
        name, task, pinned = self._mapping_read
        facts = [["Numbers pinned", f"{pinned}"], *([["Written for task", task]] if task else [])]
        return self._input("mapping", chosen=True, line=f"{name} · {pinned} pinned", name=name, facts=facts,
                           entries=[self.mapping])  # fmt: skip

    def _karel(self) -> dict:
        if not self.karel:
            return self._input("karel", chosen=False, line="Off", text=(
                "Off: what TP cannot compute stays TODO; the report says how much KAREL would do."))  # fmt: skip
        how = ("compiled by FANUC ktrans." if self.ktrans else
               "as .kl files to compile yourself (FANUC ktrans, installed with ROBOGUIDE, was not found).")  # fmt: skip
        return self._input("karel", chosen=True, line="On · compiled" if self.ktrans else "On · .kl to compile",
                           text=f"On: the KAREL folder will hold the programs called, {how}")  # fmt: skip

    def _tp(self) -> dict:
        if self.tp_robot is None:
            return self._input("tp", chosen=False, line="Only .LS are written")
        return self._input("tp", chosen=True, line=self.tp_robot.name, name=self.tp_robot.name, entries=[self.tp_robot], text=(
            f"The .TP files are written to a {TP_FOLDER} folder, about 20 s a program (at once while its cell is open in"
            " ROBOGUIDE)."))  # fmt: skip

    def _keep(self) -> dict:
        if self.keep_check is None:
            return self._input("keep", chosen=False, line="Points as the ABB's")
        text, usable = describe_keep(self.keep_check, self.tp_robot is not None)
        name = _names(self.keep)
        shown = self._input("keep", chosen=True, line=f"{name} · {plural(self.keep_check.programs + self.keep_check.tp_files, 'program')}",
                            name=name, text=text, entries=self.keep)  # fmt: skip
        if not usable and shown["state"] == "ok":
            shown.update(state="fail", line="Something is missing", problem=text, text="")
        return shown

    def _plan(self) -> list[dict]:
        """What Convert will do, in plain words: what is on, then in one line what is not."""
        info = self.inspection
        if info is None:
            return []
        on = [f"Convert {_names(self.source) if info.kind == 'files' else info.name} ({plural(info.modules, 'RAPID module')})."]
        off = []
        for chosen, does, does_not in (
            (self.usage, f"Leave the numbers already used on {_names(self.robot)} free.", "numbering starts at 1"),
            (self.mapping, f"Use the numbers of {self.mapping.name if self.mapping else ''}.", "numbers allocated automatically"),
            (self.keep, "Keep the positions touched up on the robot where the ABB point did not change.",
             "points written as the ABB's"),
            (self.tp_robot, f"Write the programs as .TP too ({TP_FOLDER} folder).", "only .LS programs"),
            (self.karel, f"Convert with KAREL programs what TP cannot compute ({KAREL_FOLDER} folder).", "KAREL off"),
            (self.pack, "Write a commissioning pack (PACK folder) for the USB stick.", "no commissioning pack"),
        ):  # fmt: skip
            (on if chosen else off).append(does if chosen else does_not)
        plan = [{"on": True, "text": text} for text in on]
        if off:
            text = " · ".join(off)
            plan.append({"on": False, "text": f"{text[:1].upper()}{text[1:]}."})
        return plan

    def _describe_result(self, run: pipeline.RunOutput) -> None:
        summary = summarize(run)
        decision, path = summary.decision, summary.path
        kept = {key: self._opens[key] for key in ("diagnostic", "anonymized", "error") if key in self._opens}
        self._opens = {**kept, "folder": ("open", run.folder)}
        several = len(run.tasks) > 1
        files, reports = [], []

        def add(group: str, name: str, about: str, how: str, target: Path, icon: str = "file") -> str:
            key = f"f{len(files)}"
            self._opens[key] = (how, target)
            files.append({"id": key, "group": group, "name": name, "about": about, "action": how, "icon": icon})
            return key

        for task in run.tasks:
            group = task.task if several else ""
            if task.report_html:
                key = add(group, task.report_html.name, "the full report: TODO, checklist, frames, I/O", "open", task.report_html)
                reports.append({"id": key, "task": task.task})
            clean = task.result.clean_programs() if task.result else 0
            if task.programs:
                add(group, f"{plural(task.programs, 'program')} (.LS)", f"one per RAPID routine; {clean} ready as is", "open",
                    task.folder, "folder")  # fmt: skip
            setup = task.result.setup if task.result else None
            if setup and setup.program:
                add(group, f"{setup.program.name}.LS", f"sets the {plural(len(setup.written), 'tool and user frame')}: run it once",
                    "show", task.folder / f"{setup.program.name}.LS")  # fmt: skip
            for name, about, icon in ((SUMMARY_MD, "one page: the verdict, the counts, what to do", "file"),
                                      ("crossarm_mapping.json", "the numbers used: edit them, then give it to Your numbering",
                                       "tag")):  # fmt: skip
                if (task.folder / name).is_file():
                    add(group, name, about, "show", task.folder / name, icon)
        for folder, about in ((run.folder / KAREL_FOLDER, "KAREL programs: load them before the others"),
                              (run.folder / TP_FOLDER, "the programs as .TP, for a USB stick")):  # fmt: skip
            if folder.is_dir():
                add("", f"{folder.name}\\", about, "open", folder, "folder")
        if run.pack is not None:
            add("", f"{run.pack.name}\\", f"commissioning pack for the USB stick: start with its {PACK_README}", "open",
                run.pack, "folder")  # fmt: skip

        attention = [{"level": level, "text": text, "act": (level, text) in summary.to_do} for level, text in summary.attention]
        self._result = {
            "id": self.view[1],
            "level": decision.level if decision else "empty",
            "headline": decision.headline if decision else "",
            "path": path.text() if path is not None and path.needed else "",
            "rule": decision.brief if decision else "",
            "percent": None if summary.converted is None else fmt_percent(summary.converted),
            "share": summary.converted or 0,
            "needed": MIN_CONVERTED,
            "blocking": len(decision.blocking) if decision else 0,
            "programs": summary.programs, "clean": summary.ready, "review": summary.to_review,
            "since": " ".join(summary.since),
            "taught": None if summary.taught is None else {
                "text": summary.taught.headline, "detail": summary.taught.detail, "level": summary.taught.level},
            "attention": attention,
            "to_do": len(summary.to_do),
            "moves": [{"key": key, "name": name, "instruction": instruction, "calls": plural(calls, "move"), "also": also,
                       "converted": converted} for key, name, instruction, calls, also, converted in move_decisions(run)],
            "folder": str(run.folder), "pack": run.pack.name if run.pack else "",
            "reports": reports, "files": files,
        }  # fmt: skip


def recognize(path: Path) -> str:
    """The input a dropped file or folder is for."""
    suffix = path.suffix.lower()
    if path.is_file() and suffix in (".json", ".ini", ".licence", ".tp"):
        return {".json": "mapping", ".ini": "tp", ".licence": "licence", ".tp": "keep"}[suffix]
    if path.is_dir() and any((path / mark).is_file() for mark in OUTPUT_MARKS):  # a CrossArm output
        return "keep"
    return "robot" if is_fanuc_input(path) else "source"


@lru_cache(maxsize=512)
def _is_file(path: Path) -> bool:
    """Asked once: snapshot() runs ten times a second while converting, on what may be a network drive."""
    return path.is_file()


def _names(paths: list[Path]) -> str:
    """'pick_and_place', 'main and 2 more'."""
    if not paths:
        return ""
    first = paths[0].stem if _is_file(paths[0]) else paths[0].name or str(paths[0])
    return first if len(paths) == 1 else f"{first} and {len(paths) - 1} more"


ACTIONS: dict[str, Callable] = {
    name: getattr(WindowState, name)
    for name in ("pick", "clear", "remove", "set_karel", "set_pack", "convert", "convert_moves", "create_diagnostic",
                 "create_anonymized", "open", "report_issue", "show_log", "close_dialog", "dismiss_failure")
}  # fmt: skip
