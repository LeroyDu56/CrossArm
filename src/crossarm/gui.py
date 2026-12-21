# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""Desktop window (Tkinter, part of Python: no extra dependency).

Written for someone who has never seen CrossArm and will not read a log:

  1. ABB program to convert       required: each choice says what CrossArm found in it
  2. FANUC robot it will run on   optional: its numbers already in use are left free
  3. Your numbering               optional: a mapping file edited from a previous run
  4. Binary .TP programs           optional: FANUC MakeTP (with ROBOGUIDE) writes them for a USB stick
  5. Positions touched up          optional: converting again, the robot's programs keep their touch-ups
  6. KAREL programs               optional: what TP cannot compute, in CrossArm's KAREL programs (option R632)
  -> Convert                      nothing starts before the user asks

The right-hand panel first explains what the conversion produces, then shows the
result in plain words — how many programs are ready, what needs attention first —
with the report one click away. The technical log is kept in a separate window.
"Create diagnostic report" (in that panel once an input is chosen) writes `crossarm diagnose`'s two files, shows
the .md as written and opens GitHub's issue form in the browser on the user's click: CrossArm sends nothing itself.

Inputs are inspected and converted in a background thread so the window never
freezes. Files dropped on the CrossArm.exe icon arrive as arguments (see app.py):
they are inspected and converted straight away.
"""

import json
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser  # opens a page in the user's browser on their click: CrossArm itself sends nothing
import zipfile
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from crossarm import __version__, anonymize, diagnose, pipeline
from crossarm._icon import PNG as ICON_PNG
from crossarm.convert import ConversionConfig
from crossarm.convert.analysis import NOT_READY, READY, WORKABLE
from crossarm.convert.coverage import fmt_percent
from crossarm.fanuc.ktrans import find_ktrans
from crossarm.fanuc.maketp import TpRequest, check_robot, find_maketp
from crossarm.fanuc.usage import is_fanuc_input, read_controller
from crossarm.licence import LICENCE_FILE, LicenceStatus, licence_folder, read_licence
from crossarm.licence import current as current_licence
from crossarm.rapid import RAPID_SUFFIXES
from crossarm.summary import (
    GOOD,
    INFO,
    WARN,
    describe_controller,
    describe_keep,
    describe_source,
    plural,
    summarize,
)
from crossarm.support import write_error_report

RAPID_PATTERNS = " ".join(f"*{s}" for s in sorted(RAPID_SUFFIXES))

HEADER_BG = "#1F2A44"
HEADER_SUB = "#B8C2D6"
BODY_BG = "#F3F4F6"
CARD_BG = "#FFFFFF"
CARD_EDGE = "#DDE1E7"
TEXT = "#1F2937"
MUTED = "#6B7280"
OK = "#157347"
FAIL = "#B42318"
AMBER = "#9A6700"  # not WARN: that name is the summary's warning level
EVALUATION = "#F2C94C"  # the evaluation-copy mark, readable on the dark header
PRIMARY = "#1F2A44"
PRIMARY_HOVER = "#2F3F66"
PRIMARY_OFF = "#A7AFBD"
FONT = "Segoe UI"
# The issue form for a diagnostic report: the browser opens it empty, the user attaches the files. No data in the URL.
ISSUE_URL = "https://github.com/LeroyDu56/CrossArm/issues/new?template=diagnostic_report.yml"
CONTACT = "enzoleroy56@gmail.com"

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
The first run numbers everything from 1. To match your cell: give the backup of the FANUC \
robot in step 2 (its numbers already in use are left free), or edit crossarm_mapping.json, \
choose it in step 3 and convert again.

A robot that cannot load .LS programs
Without the ASCII Upload option, a FANUC controller loads only binary .TP programs. If \
ROBOGUIDE is installed, step 4 has FANUC MakeTP write them too, in a TP folder to copy to \
a USB stick: choose the ROBOGUIDE robot folder (...\\Robot_1) of a robot like yours, of the \
same software version. MakeTP loads each program into that robot's virtual controller: \
with its cell open in ROBOGUIDE it is quicker, but a program of the same name there is removed.

Converting again for a robot already commissioned
The points are touched up on the robot at commissioning. When the ABB program changes later, \
step 5 keeps those touch-ups: give the robot's programs as they are now (.LS, or .TP decoded \
by FANUC PrintTP with the robot of step 4) and the CrossArm output they were converted into \
(its crossarm_points.json). A point unchanged in the backup keeps its taught value; one whose \
ABB position or frame changed gets the new theoretical value, to touch up again. The report \
lists each point.

What TP cannot compute
Some RAPID computes poses while it runs (PoseMult, PoseInv, RelTool, DefFrame of poses and points the programs change, frames calibrated from them) and writes text files. TP cannot: those lines stay TODO, and the report says how many KAREL would convert. Step 6 writes them as calls to CrossArm's KAREL programs, in a KAREL folder: load each .pc before the programs. The robot needs the KAREL option (R632). Sockets stay TODO.

Moves inside routines
Many backups move through the integrator's own routines (a "MoveL" that also picks a station, \
checks a zone...). One that only moves is converted as the move. One that also does something \
else is your call: after a conversion, "choose which to convert" lists them with what they do \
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


def open_in_explorer(path: Path) -> None:
    if sys.platform == "win32":
        os.startfile(path)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])


def mapping_description(path: Path) -> str:
    data = json.loads(path.read_text(encoding="utf-8"))
    pinned = sum(len(v) for k, v in data.items() if isinstance(v, dict) and k not in ("limits", "reserved"))
    task = f" (task {data['task']})" if isinstance(data.get("task"), str) else ""
    return f"{path.name}{task}: {plural(pinned, 'number')} pinned."


class Step:
    """One numbered card: title, explanation, buttons, and a status line saying what was found."""

    def __init__(self, parent: tk.Widget, number: int, title: str, tag: str, explanation: str) -> None:
        self.frame = tk.Frame(parent, bg=CARD_BG, highlightthickness=1, highlightbackground=CARD_EDGE)
        self.frame.pack(fill="x", pady=(0, 8))
        inner = tk.Frame(self.frame, bg=CARD_BG)
        inner.pack(fill="x", padx=14, pady=9)

        head = tk.Frame(inner, bg=CARD_BG)
        head.pack(fill="x")
        badge = tk.Canvas(head, width=24, height=24, bg=CARD_BG, highlightthickness=0)
        badge.create_oval(1, 1, 23, 23, fill=PRIMARY, outline=PRIMARY)
        badge.create_text(12, 12, text=str(number), fill="white", font=(FONT, 10, "bold"))
        badge.pack(side="left")
        tk.Label(head, text=title, bg=CARD_BG, fg=TEXT, font=(FONT, 11, "bold")).pack(side="left", padx=(8, 6))
        tk.Label(head, text=tag, bg=CARD_BG, fg=MUTED, font=(FONT, 9)).pack(side="left")

        text = tk.Label(inner, text=explanation, bg=CARD_BG, fg=MUTED, font=(FONT, 9), justify="left", anchor="w")
        text.pack(fill="x", pady=(4, 6))
        self.buttons = tk.Frame(inner, bg=CARD_BG)
        self.buttons.pack(fill="x")
        self.status = tk.Label(inner, bg=CARD_BG, font=(FONT, 9), justify="left", anchor="w")
        self.status.pack(fill="x", pady=(6, 0))
        # Wrap text at the card's real width, which follows the window.
        inner.bind("<Configure>", lambda e: [w.config(wraplength=max(e.width - 8, 200)) for w in (text, self.status)])

    def button(self, text: str, command) -> ttk.Button:
        widget = ttk.Button(self.buttons, text=text, command=command, style="Card.TButton")
        widget.pack(side="left", padx=(0, 8))
        return widget

    def link(self, text: str, command) -> tk.Label:
        widget = tk.Label(self.buttons, text=text, bg=CARD_BG, fg=MUTED, font=(FONT, 9, "underline"), cursor="hand2")
        widget.bind("<Button-1>", lambda _: command())
        return widget

    def show(self, text: str, kind: str = "idle") -> None:
        mark, colour = {"idle": ("○", MUTED), "busy": ("…", MUTED), "ok": ("✔", OK), "fail": ("✖", FAIL)}[kind]
        self.status.config(text=f"{mark}  {text}", fg=colour)


def work_area(window: tk.Misc) -> tuple[int, int]:
    """(top, height) of the screen less the taskbar, in the window's pixels."""
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            rect = wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rect), 0):  # SPI_GETWORKAREA
                return rect.top, rect.bottom - rect.top
        except (AttributeError, OSError):
            pass
    return 0, window.winfo_screenheight() - int(48 * window.winfo_fpixels("1i") / 96)


def fit_height(height: int, missing: int, room: int, scale: float) -> int:
    """The window's height: grown by what its steps miss, within the room the screen leaves under its title bar."""
    wanted = height + max(missing, 0) + (4 if missing > 0 else 0)
    return max(int(400 * scale), min(wanted, room - int(40 * scale)))


RESULT_WRAP = 272  # the result panel's text, with room for its scroll bar


class Scrolled(tk.Frame):
    """A column that scrolls when the window is too short for it (a small screen, a scaled display): its scroll bar
    shows only then, and the mouse wheel scrolls it while over it."""

    def __init__(self, parent: tk.Widget, bg: str = BODY_BG, wheel: bool = True) -> None:
        """`wheel`: bind the mouse wheel for the whole application (once: the steps); else the owner calls
        wheel()."""
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, borderwidth=0)
        self.bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.bar.set)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._item = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner.bind("<Configure>", lambda _: self._fit())
        self.canvas.bind("<Configure>", self._resized)
        if wheel:
            self.bind_all("<MouseWheel>", self.wheel, add="+")

    def _resized(self, event: tk.Event) -> None:
        self.canvas.itemconfigure(self._item, width=event.width)
        self._fit()

    def _fit(self) -> None:
        self.canvas.configure(scrollregion=(0, 0, self.inner.winfo_reqwidth(), self.inner.winfo_reqheight()))
        needed = self.inner.winfo_reqheight() > self.canvas.winfo_height() + 1
        if needed and not self.bar.winfo_ismapped():
            self.bar.pack(side="right", fill="y", before=self.canvas)
        elif not needed and self.bar.winfo_ismapped():
            self.bar.pack_forget()
            self.canvas.yview_moveto(0)

    def wheel(self, event: tk.Event) -> None:
        widget = str(event.widget)
        if self.winfo_exists() and self.bar.winfo_ismapped() and widget.startswith(str(self)):
            self.canvas.yview_scroll(-1 * (event.delta // 120 or (1 if event.delta > 0 else -1)), "units")


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(f"CrossArm {__version__}")
        self._icons = [tk.PhotoImage(data=ICON_PNG[s]) for s in (64, 32, 16)]  # kept alive
        self.iconphoto(True, *self._icons)
        scale = self.winfo_fpixels("1i") / 96  # 1.25 / 1.5 on scaled Windows displays
        self.geometry(f"{int(900 * scale)}x{int(720 * scale)}")
        # Smaller than every step: the steps scroll (Scrolled), the Convert button stays in view.
        self.minsize(int(820 * scale), int(480 * scale))
        self.configure(bg=BODY_BG)

        self.source: list[Path] | None = None  # RAPID inputs, FANUC ones set aside
        self.target: list[Path] | None = None  # the FANUC robot the programs will run on
        self.mapping: Path | None = None
        self.tp_robot: Path | None = None  # .TP files too, made by FANUC MakeTP for this robot
        # The robot's programs as they are now and the earlier output (--keep-taught), and what was found in them.
        self.keep: list[Path] = []
        self.keep_check: pipeline.KeepCheck | None = None
        self.karel = tk.BooleanVar(self, value=False)  # --karel
        self.with_pack = tk.BooleanVar(self, value=False)  # --pack
        # Routines making a move and something else: convert their calls as the move? Ticked in the
        # window after a first conversion; overrides the mapping file for this input.
        self.move_choices: dict[str, bool] = {}
        self.last: pipeline.RunOutput | None = None
        self.busy = False
        self.convert_after_inspection = False
        self.log_lines: list[str] = []
        self.log_window: tk.Toplevel | None = None
        self.messages: queue.Queue[tuple[str, object]] = queue.Queue()
        self.diag_link: tk.Label | None = None  # "Create diagnostic report", in the right-hand panel

        self._styles()
        self._build()
        self._refresh()
        self._fit_height(scale)
        self.after(100, self._poll)

    # -- layout -----------------------------------------------------------

    def _styles(self) -> None:
        style = ttk.Style(self)
        style.configure("Card.TButton", background=CARD_BG, font=(FONT, 9))
        style.configure("Card.TCheckbutton", background=CARD_BG, font=(FONT, 9))
        style.configure("Body.TCheckbutton", background=BODY_BG, font=(FONT, 9))
        style.configure("TProgressbar", thickness=6)

    def _build(self) -> None:
        header = tk.Frame(self, bg=HEADER_BG)
        header.pack(fill="x")
        inner = tk.Frame(header, bg=HEADER_BG)
        inner.pack(fill="x", padx=18, pady=12)
        self._logo = tk.PhotoImage(data=ICON_PNG[32])
        tk.Label(inner, image=self._logo, bg=HEADER_BG).pack(side="left")
        tk.Label(inner, text="CrossArm", bg=HEADER_BG, fg="white", font=(FONT, 16, "bold")).pack(side="left", padx=(10, 8))
        tk.Label(inner, text="ABB RAPID  →  FANUC TP", bg=HEADER_BG, fg=HEADER_SUB, font=(FONT, 11)).pack(side="left")
        about = tk.Label(inner, text="How it works", bg=HEADER_BG, fg="white", font=(FONT, 10, "underline"),
                         cursor="hand2")  # fmt: skip
        about.pack(side="right")
        about.bind("<Button-1>", lambda _: self.show_help())
        self.licence: LicenceStatus = current_licence()
        self.licence_link = tk.Label(inner, bg=HEADER_BG, font=(FONT, 10, "underline"), cursor="hand2")
        self.licence_link.pack(side="right", padx=(0, 16))
        self.licence_link.bind("<Button-1>", lambda _: self.show_licence())
        self._show_licence_status()
        tk.Label(inner, text=f"v{__version__}", bg=HEADER_BG, fg=HEADER_SUB, font=(FONT, 9)).pack(side="right", padx=14)

        body = tk.Frame(self, bg=BODY_BG)
        body.pack(fill="both", expand=True, padx=18, pady=16)
        left = tk.Frame(body, bg=BODY_BG)
        left.pack(side="left", fill="both", expand=True)
        self.steps = Scrolled(left)
        column = self.steps.inner
        self.right = tk.Frame(body, bg=CARD_BG, highlightthickness=1, highlightbackground=CARD_EDGE, width=330)
        self.right.pack(side="right", fill="y", padx=(14, 0))
        self.right.pack_propagate(False)
        self.results: Scrolled | None = None  # the result panel's lines, scrolled on a short window
        self.bind_all("<MouseWheel>", lambda e: self.results.wheel(e) if self.results is not None else None, add="+")

        self.step_source = Step(
            column, 1, "ABB program to convert", "required",
            "A controller backup (folder or .zip) or RAPID modules. You can also drop them on the CrossArm.exe icon.",
        )  # fmt: skip
        self.inputs = [
            self.step_source.button("Backup folder...", self.pick_folder),
            self.step_source.button("Backup .zip...", self.pick_zip),
            self.step_source.button("RAPID files...", self.pick_files),
        ]
        self.step_target = Step(
            column, 2, "FANUC robot it will run on", "optional · recommended",
            "Its backup tells CrossArm which tool frames, registers and I/O are already used on the robot, "
            "so the converted programs leave them alone.",
        )  # fmt: skip
        self.inputs.append(self.step_target.button("FANUC backup folder...", self.pick_target))
        self.clear_target = self.step_target.link("Clear", self.forget_target)
        self.step_mapping = Step(
            column, 3, "Your numbering", "optional",
            "The crossarm_mapping.json written by a previous run, edited with your cell's numbers.",
        )  # fmt: skip
        self.inputs.append(self.step_mapping.button("Mapping file...", self.pick_mapping))
        self.clear_mapping = self.step_mapping.link("Clear", self.forget_mapping)
        self.step_tp = Step(
            column, 4, "Binary .TP programs", "optional",
            "For a robot without the ASCII Upload option: FANUC MakeTP (installed with ROBOGUIDE) also writes "
            "the programs as .TP, to load from a USB stick. Choose the ROBOGUIDE robot they are made on.",
        )  # fmt: skip
        self.inputs.append(self.step_tp.button("ROBOGUIDE robot folder...", self.pick_tp_robot))
        self.inputs.append(self.step_tp.button("robot.ini...", self.pick_tp_ini))
        self.clear_tp = self.step_tp.link("Clear", self.forget_tp_robot)
        self.step_keep = Step(
            column, 5, "Positions touched up", "optional · converting again",
            "The robot's programs as they are now (.LS or .TP, folder or .zip) and the CrossArm output they were "
            "converted into: the points touched up there are kept where the ABB point did not change.",
        )  # fmt: skip
        self.inputs.append(self.step_keep.button("Robot programs...", self.pick_keep_folder))
        self.inputs.append(self.step_keep.button("Files or .zip...", self.pick_keep_files))
        self.inputs.append(self.step_keep.button("Earlier output...", self.pick_keep_output))
        self.clear_keep = self.step_keep.link("Clear", self.forget_keep)
        self.step_karel = Step(
            column, 6, "KAREL programs", "optional · KAREL option R632",
            "What TP cannot do (poses computed at run time, text files) is done by CrossArm's KAREL programs, "
            "written in a KAREL folder and compiled by FANUC ktrans when ROBOGUIDE is installed.",
        )  # fmt: skip
        self.karel_box = ttk.Checkbutton(self.step_karel.buttons, text="Use KAREL programs", variable=self.karel,
                                         command=self._refresh, style="Card.TCheckbutton")  # fmt: skip
        self.karel_box.pack(side="left")
        self.inputs.append(self.karel_box)

        action = tk.Frame(left, bg=BODY_BG)
        action.pack(side="bottom", fill="x", pady=(6, 0))  # first: on a short window the steps scroll, not this
        self.steps.pack(side="top", fill="both", expand=True)
        self.convert_button = tk.Button(
            action, text="Convert", command=self.convert, font=(FONT, 11, "bold"), fg="white", bg=PRIMARY,
            activebackground=PRIMARY_HOVER, activeforeground="white", disabledforeground="white",
            relief="flat", padx=26, pady=7, cursor="hand2", borderwidth=0,
        )  # fmt: skip
        self.convert_button.pack(side="right")
        # --pack: the PACK folder for the USB stick, ordered, with its README and checklist (crossarm.pack).
        self.pack_box = ttk.Checkbutton(action, text="Commissioning pack", variable=self.with_pack,
                                        style="Body.TCheckbutton")  # fmt: skip
        self.pack_box.pack(side="right", padx=(0, 14))
        self.inputs.append(self.pack_box)
        self.convert_button.bind("<Enter>", lambda _: self._hover(True))
        self.convert_button.bind("<Leave>", lambda _: self._hover(False))
        self.progress = ttk.Progressbar(action, mode="indeterminate", length=160)
        self.state_label = tk.Label(action, bg=BODY_BG, fg=MUTED, font=(FONT, 9), anchor="w")
        self.state_label.pack(side="left", fill="x", expand=True)

        self._show_what_you_get()

    def _fit_height(self, scale: float) -> None:
        """Every step in view when the screen is tall enough (the window grows to them), and never past the taskbar
        (on a small screen the window shrinks: its steps scroll, the Convert button stays in view)."""
        self.update()  # the steps laid out at the window's width: their text wrapped as it will be
        top, room = work_area(self)
        missing = self.steps.inner.winfo_reqheight() - self.steps.canvas.winfo_height()
        height = fit_height(self.winfo_height(), missing, room, scale)
        width = self.winfo_width()
        x = max(0, (self.winfo_screenwidth() - width) // 2)
        y = top + max(0, (room - height - int(32 * scale)) // 3)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _panel(self) -> tk.Frame:
        """Empty the right-hand panel and return its content frame."""
        self.results = None
        for child in self.right.winfo_children():
            child.destroy()
        inner = tk.Frame(self.right, bg=CARD_BG)
        inner.pack(fill="both", expand=True, padx=16, pady=14)
        return inner

    def _text(self, parent: tk.Widget, text: str, *, size: int = 9, bold: bool = False, colour: str = TEXT,
              pad: tuple[int, int] = (0, 0), wrap: int = 292) -> tk.Label:  # fmt: skip
        label = tk.Label(parent, text=text, bg=CARD_BG, fg=colour, justify="left", anchor="w", wraplength=wrap,
                         font=(FONT, size, "bold" if bold else "normal"))  # fmt: skip
        label.pack(fill="x", pady=pad)
        return label

    def _show_what_you_get(self) -> None:
        panel = self._panel()
        self._text(panel, "What you will get", size=11, bold=True, pad=(0, 8))
        for title, text in (
            (".LS programs", "One FANUC program per RAPID routine, to load in ROBOGUIDE or on the controller."),
            ("Conversion report", "What was converted, what needs review, and the frames and I/O to set up."),
            ("SETUP_FRAMES.LS", "Sets the tool and user frames on the robot: run it once, nothing to type in."),
            ("crossarm_mapping.json", "The numbers the programs use. Edit it, choose it in step 3, convert again."),
        ):
            self._text(panel, title, bold=True, pad=(6, 0))
            self._text(panel, text, colour=MUTED)
        self._text(panel, "They are written next to your ABB backup. Nothing is sent anywhere.",
                   colour=MUTED, pad=(14, 0))  # fmt: skip
        self._text(panel, "The programs are a starting point for commissioning: check every TODO in the report "
                   "and touch up the points before running a robot.", colour=AMBER, pad=(10, 0))  # fmt: skip
        self.diag_link = self._diagnostic_link(panel)  # shown once an input is chosen (_refresh)

    def _diagnostic_link(self, panel: tk.Widget) -> tk.Label:
        link = tk.Label(panel, text="Create diagnostic report...", bg=CARD_BG, fg=PRIMARY,
                        font=(FONT, 9, "underline"), cursor="hand2", anchor="w")  # fmt: skip
        link.bind("<Button-1>", lambda _: self.create_diagnostic())
        return link

    def _show_result(self, run: pipeline.RunOutput) -> None:
        summary = summarize(run)
        panel = self._panel()
        # The buttons first, at the bottom: with many lines to show, those lines are cut, not the buttons.
        buttons = tk.Frame(panel, bg=CARD_BG)
        buttons.pack(side="bottom", fill="x")
        look = {"font": (FONT, 10, "bold"), "fg": "white", "bg": PRIMARY, "activebackground": PRIMARY_HOVER,
                "activeforeground": "white", "relief": "flat", "padx": 14, "pady": 5, "cursor": "hand2",
                "borderwidth": 0}  # fmt: skip
        reports = [(t.task, t.report_html) for t in run.tasks if t.report_html]
        if len(reports) > 1:  # one report per robot task: let the user pick
            self.report_button: tk.Widget = tk.Menubutton(buttons, text="Open report ▾", **look)
            menu = tk.Menu(self.report_button, tearoff=False)
            for task, path in reports:
                menu.add_command(label=task, command=lambda p=path: open_in_explorer(p))
            self.report_button["menu"] = menu
        else:
            self.report_button = tk.Button(buttons, text="Open report", command=self.show_report, **look)
        self.report_button.pack(side="left")
        ttk.Button(buttons, text="Open folder", command=self.show_folder, style="Card.TButton").pack(side="left", padx=8)
        log = tk.Label(buttons, text="Log", bg=CARD_BG, fg=MUTED, font=(FONT, 9, "underline"), cursor="hand2")
        log.pack(side="right")
        log.bind("<Button-1>", lambda _: self.show_log())
        self.diag_link = self._diagnostic_link(panel)
        self.diag_link.pack(side="bottom", fill="x", pady=(0, 8))
        if move_decisions(run):
            choose = tk.Label(panel, text="Moves inside routines: choose which to convert...", bg=CARD_BG,
                              fg=PRIMARY, font=(FONT, 9, "underline"), cursor="hand2", anchor="w")  # fmt: skip
            choose.pack(side="bottom", fill="x", pady=(0, 8))
            choose.bind("<Button-1>", lambda _: self.choose_move_routines())
        # The lines scroll on a short window (a small screen): the last ones (KAREL programs to load) stay readable.
        self.results = Scrolled(panel, bg=CARD_BG, wheel=False)
        self.results.pack(side="top", fill="both", expand=True)
        panel = self.results.inner
        self._text(panel, "Conversion done", size=11, bold=True, wrap=RESULT_WRAP)
        self._text(panel, f"Saved in {summary.folder.name}, next to your input.", colour=MUTED,
                   pad=(0, 2 if run.pack else 10), wrap=RESULT_WRAP)  # fmt: skip
        if run.pack is not None:  # --pack
            self._text(panel, f"Commissioning pack: the {run.pack.name} folder in it, to copy to a USB stick. Its "
                       "README.txt gives the loading order and what to set.", colour=MUTED, pad=(0, 10),
                       wrap=RESULT_WRAP)  # fmt: skip

        tiles = tk.Frame(panel, bg=CARD_BG)
        tiles.pack(fill="x", pady=(0, 10))
        tile_values: list[tuple[object, str, str]] = [
            (summary.programs, "programs", TEXT),
            (summary.ready, "ready as is", OK),
            (summary.to_review, "items to review", AMBER if summary.to_review else OK),
        ]
        if summary.converted is not None:
            tile_values.append((fmt_percent(summary.converted), "converted",
                                OK if summary.converted == 100 else TEXT))  # fmt: skip
        # Two per row, of equal width: four in one row overflow the narrow panel ("77.6 %" was cut off).
        tiles.columnconfigure((0, 1), weight=1, uniform="tile")
        for i, (value, caption, colour) in enumerate(tile_values):
            tile = tk.Frame(tiles, bg=BODY_BG)
            last_alone = i == len(tile_values) - 1 and i % 2 == 0
            tile.grid(row=i // 2, column=i % 2, columnspan=2 if last_alone else 1, sticky="ew",
                      padx=(0, 6), pady=(0, 6))  # fmt: skip
            tk.Label(tile, text=str(value), bg=BODY_BG, fg=colour, font=(FONT, 18, "bold")).pack(pady=(6, 0))
            tk.Label(tile, text=caption, bg=BODY_BG, fg=MUTED, font=(FONT, 8)).pack(pady=(0, 6))
        if summary.decision is not None:  # the report's decision, and the rule it follows
            colour = {READY: OK, WORKABLE: AMBER, NOT_READY: FAIL}.get(summary.decision.level, TEXT)
            self._text(panel, summary.decision.headline, bold=True, colour=colour, pad=(0, 2), wrap=RESULT_WRAP)
            if summary.path is not None and summary.path.needed:  # what would make it workable, one line
                self._text(panel, summary.path.text(), size=8, colour=TEXT, pad=(0, 2), wrap=RESULT_WRAP)
            self._text(panel, summary.decision.brief, size=8, colour=MUTED, pad=(0, 8), wrap=RESULT_WRAP)
        if summary.since:  # the previous conversion of the same input: TODO (and share) then and now, one line
            self._text(panel, " ".join(summary.since), size=8, colour=TEXT, pad=(0, 8), wrap=RESULT_WRAP)
        if summary.taught is not None:  # --keep-taught: what became of the touch-ups
            taught = summary.taught
            colour = AMBER if taught.level == WARN else OK
            self._text(panel, taught.headline, bold=True, colour=colour, pad=(0, 2 if taught.detail else 8),
                       wrap=RESULT_WRAP)
            if taught.detail:
                self._text(panel, taught.detail, size=8, colour=MUTED, pad=(0, 8), wrap=RESULT_WRAP)

        if summary.attention:
            self._text(panel, "What to look at", bold=True, pad=(0, 4), wrap=RESULT_WRAP)
            marks = {WARN: ("⚠", FAIL), INFO: ("•", TEXT), GOOD: ("✔", OK)}
            for level, line in summary.attention:
                row = tk.Frame(panel, bg=CARD_BG)
                row.pack(fill="x", pady=(0, 5))
                mark, colour = marks[level]
                tk.Label(row, text=mark, bg=CARD_BG, fg=colour, font=(FONT, 9, "bold"), width=2,
                         anchor="n").pack(side="left", anchor="n")  # fmt: skip
                tk.Label(row, text=line, bg=CARD_BG, fg=TEXT, font=(FONT, 9), justify="left", anchor="w",
                         wraplength=RESULT_WRAP - 22).pack(side="left", fill="x")  # fmt: skip

    # -- state ----------------------------------------------------------------

    def _hover(self, inside: bool) -> None:
        if str(self.convert_button["state"]) != "disabled":
            self.convert_button.config(bg=PRIMARY_HOVER if inside else PRIMARY)

    def _refresh(self) -> None:
        """Enable what can be used now, and say what is missing."""
        ready = self.source is not None and not self.busy
        self.convert_button.config(state="normal" if ready else "disabled", bg=PRIMARY if ready else PRIMARY_OFF,
                                   text="Convert again" if self.last else "Convert")  # fmt: skip
        for widget in self.inputs:
            widget.config(state="disabled" if self.busy else "normal")
        for link, value in ((self.clear_target, self.target), (self.clear_mapping, self.mapping),
                            (self.clear_tp, self.tp_robot), (self.clear_keep, self.keep)):
            if value and not self.busy:
                link.pack(side="left", padx=(4, 0))
            else:
                link.pack_forget()
        if not self.busy:
            self.progress.stop()
            self.progress.pack_forget()
            if self.source is None:
                self.state_label.config(text="Start with step 1.")
            elif self.last is None:
                self.state_label.config(text="Ready to convert.")
        if self.source is None and not self.step_source.status.cget("text"):
            self.step_source.show("Nothing chosen yet.")
        if self.target is None:
            self.step_target.show("Not set: numbering starts at 1.")
        if self.mapping is None:
            self.step_mapping.show("Not set: numbers are allocated automatically.")
        if self.tp_robot is None:
            self.step_tp.show("Not set: only .LS programs are written.")
        if not self.keep:
            self.step_keep.show("Not set: every point is written as the ABB's, theoretical.")
        if self.karel.get():
            found = find_ktrans()
            self.step_karel.show("On: the KAREL folder holds the programs called, " + (
                "compiled by FANUC ktrans." if found else "as .kl to compile (FANUC ktrans not found)."),
                "ok" if found else "fail")  # fmt: skip
        else:
            self.step_karel.show("Off: what TP cannot compute stays TODO; the report says how much KAREL would do.")
        link = self.diag_link
        if link is not None and link.winfo_exists():
            usable = self.source is not None and not self.busy
            link.config(fg=PRIMARY if usable else MUTED, cursor="hand2" if usable else "arrow")
            if self.last is None:  # the panel before a conversion: nothing to diagnose before step 1
                if self.source is None:
                    link.pack_forget()
                else:
                    link.pack(side="bottom", fill="x", pady=(10, 0))

    def _set_busy(self, text: str) -> None:
        self.busy = True
        self.state_label.config(text=text)
        self.progress.pack(side="left", padx=(0, 10), before=self.state_label)
        self.progress.start(12)
        self._refresh()

    def _set_idle(self, text: str = "") -> None:
        self.busy = False
        self._refresh()
        if text:
            self.state_label.config(text=text)

    # -- step 1: ABB input ------------------------------------------------------

    def pick_folder(self) -> None:
        folder = filedialog.askdirectory(title="ABB backup folder")
        if folder:
            self.choose_source([Path(folder)])

    def pick_zip(self) -> None:
        archive = filedialog.askopenfilename(title="Zipped ABB backup", filetypes=[("Zip archive", "*.zip")])
        if archive:
            self.choose_source([Path(archive)])

    def pick_files(self) -> None:
        files = filedialog.askopenfilenames(
            title="RAPID modules", filetypes=[("RAPID modules", RAPID_PATTERNS), ("All files", "*.*")]
        )
        if files:
            self.choose_source([Path(f) for f in files])

    def choose_source(self, paths: list[Path], convert: bool = False) -> None:
        """Inspect the input and say what it holds; convert afterwards when asked (icon drop)."""
        self.convert_after_inspection = convert
        self.step_source.show("Reading...", "busy")
        self._set_busy("Reading the ABB input...")
        self._run(lambda: ("inspected", (paths, pipeline.inspect(paths))), "source")

    def _inspected(self, paths: list[Path], info: pipeline.Inspection) -> None:
        self.source = [p for p in paths if p not in info.fanuc]
        self.move_choices = {}  # they were about the previous input's routines
        if self.last is not None:  # a new input: the previous result no longer applies
            self.last = None
            self._show_what_you_get()
        self.step_source.show(describe_source(info), "ok")
        if info.fanuc:  # FANUC backup dropped together with the ABB one
            self._set_target(info.fanuc)
            return
        self._set_idle()
        self._maybe_convert()

    def _maybe_convert(self) -> None:
        if self.convert_after_inspection:
            self.convert_after_inspection = False
            self.convert()

    # -- step 2: target FANUC robot --------------------------------------------

    def pick_target(self) -> None:
        folder = filedialog.askdirectory(title="Backup of the FANUC robot (.LS programs)")
        if not folder:
            return
        if not is_fanuc_input(Path(folder)):
            self.step_target.show("No FANUC .LS program in this folder, or it also holds RAPID modules.", "fail")
            return
        self._set_target([Path(folder)])

    def _set_target(self, paths: list[Path]) -> None:
        self.step_target.show("Reading...", "busy")
        self._set_busy("Reading the FANUC programs...")
        self._run(lambda: ("controller", (paths, read_controller(paths))), "target")

    def _controller_read(self, paths: list[Path], usage) -> None:
        self.target = paths
        self.step_target.show(f"{', '.join(p.name for p in paths)}: {describe_controller(usage)}", "ok")
        self._set_idle()
        self._maybe_convert()

    def forget_target(self) -> None:
        self.target = None
        self._refresh()

    # -- step 3: mapping file ------------------------------------------------------

    def pick_mapping(self) -> None:
        path = filedialog.askopenfilename(title="Mapping file", filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            ConversionConfig.from_mapping_file(path)
            text = mapping_description(Path(path))
        except (OSError, ValueError, TypeError) as exc:
            self.step_mapping.show(f"Not usable: {exc}", "fail")
            return
        self.mapping = Path(path)
        self.step_mapping.show(text, "ok")
        self._refresh()
        self._check_keep(self.keep)  # an earlier conversion's points may lie next to it

    def forget_mapping(self) -> None:
        self.mapping = None
        self._refresh()
        self._check_keep(self.keep)

    # -- step 4: binary .TP programs ----------------------------------------------

    def pick_tp_robot(self) -> None:
        folder = filedialog.askdirectory(title="ROBOGUIDE robot folder (...\\Robot_1)")
        if folder:
            self.set_tp_robot(Path(folder))

    def pick_tp_ini(self) -> None:
        path = filedialog.askopenfilename(title="Robot configuration made by FANUC Setrobot",
                                          filetypes=[("Robot configuration", "*.ini")])  # fmt: skip
        if path:
            self.set_tp_robot(Path(path))

    def set_tp_robot(self, robot: Path) -> None:
        maketp = find_maketp()
        problem = "FANUC MakeTP not found (installed with ROBOGUIDE)" if maketp is None else check_robot(robot)
        if problem:
            self.step_tp.show(f"Not usable: {problem}.", "fail")
            return
        self.tp_robot = robot
        self.step_tp.show(f"{robot.name}: .TP files written to a TP folder, about 20 s a program "
                          "(at once while its cell is open in ROBOGUIDE).", "ok")  # fmt: skip
        self._refresh()
        self._show_keep()  # the robot's .TP are decoded with this robot

    def forget_tp_robot(self) -> None:
        self.tp_robot = None
        self._refresh()
        self._show_keep()

    # -- step 5: positions touched up on the robot (--keep-taught) -------------------

    def pick_keep_folder(self) -> None:
        folder = filedialog.askdirectory(title="The robot's programs as they are now (.LS or .TP)")
        if folder:
            self.add_keep([Path(folder)])

    def pick_keep_files(self) -> None:
        files = filedialog.askopenfilenames(title="The robot's programs (.LS, .TP) or a .zip of them", filetypes=[
            ("Robot programs", "*.ls *.LS *.tp *.TP *.zip"), ("All files", "*.*")])  # fmt: skip
        if files:
            self.add_keep([Path(f) for f in files])

    def pick_keep_output(self) -> None:
        folder = filedialog.askdirectory(title="The CrossArm output the robot's programs were converted into")
        if folder:
            self.add_keep([Path(folder)])

    def add_keep(self, paths: list[Path]) -> None:
        """Add to what step 5 was given, and say at once what is in it."""
        self._check_keep([*self.keep, *(p for p in paths if p not in self.keep)])

    def _check_keep(self, paths: list[Path]) -> None:
        if not paths or self.busy:
            return
        mapping = self.mapping
        self.step_keep.show("Reading...", "busy")
        self._set_busy("Reading the robot's programs...")
        self._run(lambda: ("kept", (paths, pipeline.check_keep(paths, mapping))), "keep")

    def _keep_checked(self, paths: list[Path], check: pipeline.KeepCheck) -> None:
        self.keep, self.keep_check = paths, check
        self._set_idle()
        self._show_keep()

    def _show_keep(self) -> None:
        if not self.keep or self.keep_check is None:
            return
        text, usable = describe_keep(self.keep_check, self.tp_robot is not None)
        names = ", ".join(p.name for p in self.keep)
        self.step_keep.show(f"{names}: {text}", "ok" if usable else "fail")

    def forget_keep(self) -> None:
        self.keep, self.keep_check = [], None
        self._refresh()

    # -- conversion (background thread) -------------------------------------------

    def convert(self) -> None:
        if self.source is None or self.busy:
            return
        self.log_lines.clear()
        self._set_busy("Converting...")
        source, target, mapping = self.source, self.target, self.mapping
        tp = TpRequest(self.tp_robot) if self.tp_robot else None
        keep = pipeline.KeepTaught(list(self.keep), mapping) if self.keep else None
        choices = dict(self.move_choices)
        karel, pack = self.karel.get(), self.with_pack.get()

        def log(line: str) -> None:
            self.messages.put(("log", line))

        def work():
            config = ConversionConfig.from_mapping_file(mapping) if mapping else ConversionConfig()
            config.move_routines.update(choices)
            config.karel = karel
            return "done", pipeline.run(source, config=config, log=log, fanuc=list(target) if target else None,
                                        tp=tp, keep=keep, pack=pack)  # fmt: skip

        self._run(work, "convert")

    # -- feedback: diagnostic report, anonymized copy ---------------------------

    def create_diagnostic(self) -> None:
        """crossarm_diag.json + .md for the chosen input, converted with the window's choices (as `crossarm
        diagnose` would), then shown: the user reads what they would send before deciding to send it."""
        if self.source is None or self.busy:
            return
        self._set_busy("Writing the diagnostic report...")
        source, target, mapping = list(self.source), self.target, self.mapping
        choices, karel = dict(self.move_choices), self.karel.get()

        def work():
            config = ConversionConfig.from_mapping_file(mapping) if mapping else ConversionConfig()
            config.move_routines.update(choices)
            config.karel = karel
            diag = diagnose.diagnose(source, config, fanuc=list(target) if target else None)
            return "diagnosed", diagnose.write(diag, diagnose.default_folder(source))

        self._run(work, "diagnose")

    def _diagnosed(self, written: tuple[Path, Path]) -> None:
        _json, md = written
        self._set_idle(f"Diagnostic report written in {md.parent.name}, next to your input.")
        self.show_diagnostic(md)

    def show_diagnostic(self, md: Path) -> None:
        """The report as it is written, read-only, and what the user can do with it: nothing leaves on its own."""
        dialog = tk.Toplevel(self, bg=CARD_BG)
        dialog.title("Diagnostic report")
        dialog.transient(self)
        body = tk.Frame(dialog, bg=CARD_BG)
        body.pack(fill="both", expand=True, padx=18, pady=14)
        tk.Label(body, text="Diagnostic report", bg=CARD_BG, fg=TEXT, font=(FONT, 11, "bold"),
                 anchor="w").pack(fill="x")  # fmt: skip
        tk.Label(body, text=(
            f"Written in {md.parent.name}, next to your input: {diagnose.DIAG_MD} (below, exactly as written) and "
            f"{diagnose.DIAG_JSON}. Counts only: no name, comment, text, position or path of your backup. "
            "Nothing has been sent. To help improve CrossArm, open a GitHub issue and attach both files."
        ), bg=CARD_BG, fg=MUTED, font=(FONT, 9), justify="left", anchor="w", wraplength=640).pack(fill="x", pady=(4, 8))  # fmt: skip
        buttons = tk.Frame(body, bg=CARD_BG)
        buttons.pack(side="bottom", fill="x", pady=(10, 0))
        view = ScrolledText(body, font=("Consolas", 9), wrap="word", width=96, height=22)
        view.pack(fill="both", expand=True)
        view.insert("end", md.read_text(encoding="utf-8"))
        view.config(state="disabled")
        tk.Button(buttons, text="Open a GitHub issue", command=self.open_issue, font=(FONT, 10, "bold"), fg="white",
                  bg=PRIMARY, activebackground=PRIMARY_HOVER, activeforeground="white", relief="flat", padx=14,
                  pady=5, cursor="hand2", borderwidth=0).pack(side="left")  # fmt: skip
        ttk.Button(buttons, text="Open folder", command=lambda: open_in_explorer(md.parent),
                   style="Card.TButton").pack(side="left", padx=8)  # fmt: skip
        ttk.Button(buttons, text="Anonymized copy...", command=self.create_anonymized,
                   style="Card.TButton").pack(side="left")  # fmt: skip
        ttk.Button(buttons, text="Close", command=dialog.destroy, style="Card.TButton").pack(side="right")
        dialog.view = view  # type: ignore[attr-defined]
        self.diag_dialog = dialog

    def open_issue(self) -> None:
        """The issue form in the user's browser. The URL carries no data: the user attaches the files there."""
        webbrowser.open(ISSUE_URL)

    def create_anonymized(self) -> None:
        if self.source is None or self.busy:
            return
        self._set_busy("Writing the anonymized copy...")
        source = list(self.source)

        def work():
            return "anonymized", anonymize.write(anonymize.anonymize(source), anonymize.default_output(source))

        self._run(work, "anonymize")

    def _anonymized(self, path: Path) -> None:
        self._set_idle(f"Anonymized copy written: {path.name}, next to your input.")
        messagebox.showinfo("CrossArm", (
            f"Anonymized copy written: {path.name}, next to your input. It converts as your backup does; every "
            f"name, text and comment is replaced ({anonymize.REPORT} in the zip says what changed, as counts).\n\n"
            f"Nothing has been sent. To share it without publishing it, e-mail it to {CONTACT}.\n\n"
            f"{anonymize.LIMIT}"
        ))  # fmt: skip

    def _run(self, job, stage: str) -> None:
        context = {"stage": stage, "input": self.source, "target": self.target, "mapping": self.mapping}

        def worker():
            try:
                self.messages.put(job())
            except (OSError, ValueError, TypeError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
                self.messages.put(("error", (stage, str(exc))))
            except Exception as exc:  # noqa: BLE001 - never leave the window stuck on "busy"
                # A bug: keep the traceback the message box cannot show, and say where it is.
                try:
                    where = f" Details saved in {write_error_report(exc, context)}: please send that file."
                except OSError:
                    where = ""
                self.messages.put(("error", (stage, f"unexpected error ({type(exc).__name__}): {exc}.{where}")))

        threading.Thread(target=worker, daemon=True).start()

    def _poll(self) -> None:
        while not self.messages.empty():
            kind, payload = self.messages.get()
            if kind == "log":
                self._log(str(payload))
            elif kind == "inspected":
                self._inspected(*payload)  # type: ignore[misc]
            elif kind == "controller":
                self._controller_read(*payload)  # type: ignore[misc]
            elif kind == "kept":
                self._keep_checked(*payload)  # type: ignore[misc]
            elif kind == "done":
                self._finished(payload)  # type: ignore[arg-type]
            elif kind == "diagnosed":
                self._diagnosed(payload)  # type: ignore[arg-type]
            elif kind == "anonymized":
                self._anonymized(payload)  # type: ignore[arg-type]
            elif kind == "error":
                self._failed(*payload)  # type: ignore[misc]
        self.after(100, self._poll)

    def _finished(self, run: pipeline.RunOutput) -> None:
        self.last = run
        self._set_idle(f"Done: {plural(run.programs, 'program')} written.")
        self._show_result(run)

    def _failed(self, stage: str, message: str) -> None:
        self.convert_after_inspection = False
        step = {"source": self.step_source, "target": self.step_target, "keep": self.step_keep}.get(stage)
        if stage == "source":
            self.source = None
        if step:
            step.show(message[:1].upper() + message[1:], "fail")
            self._set_idle()
        else:
            what = {"diagnose": "The diagnostic report", "anonymize": "The anonymized copy"}.get(stage, "The conversion")
            self._log(f"ERROR: {message}")
            self._set_idle(f"{what[4:].capitalize()} failed: see the log.")
            messagebox.showerror("CrossArm", f"{what} failed:\n\n{message}")

    # -- output ---------------------------------------------------------------

    def _log(self, line: str) -> None:
        self.log_lines.append(line)
        if not line.startswith(" "):
            self.state_label.config(text=line[:90])
        if self.log_window is not None and self.log_window.winfo_exists():
            view = self.log_window.view  # type: ignore[attr-defined]
            view.config(state="normal")
            view.insert("end", line + "\n")
            view.see("end")
            view.config(state="disabled")

    def choose_move_routines(self) -> None:
        """Which routines that make a move and do something else are converted as that move.

        The choice cannot be made for the user: converting such a call as the plain move drops
        what the routine does around it, e.g. choosing the point from a parameter.
        So the dialog says what each one does besides, and converts again with the choice.
        """
        if self.last is None or self.busy:
            return
        decisions = move_decisions(self.last)
        dialog = tk.Toplevel(self, bg=CARD_BG)
        dialog.title("Moves inside routines")
        dialog.transient(self)
        body = tk.Frame(dialog, bg=CARD_BG)
        body.pack(fill="both", expand=True, padx=18, pady=14)

        def text(parent: tk.Widget, value: str, fg: str = TEXT, font: tuple = (FONT, 9), padx=0, pady=0) -> None:
            tk.Label(parent, text=value, bg=CARD_BG, fg=fg, justify="left", anchor="w", wraplength=520,
                     font=font).pack(fill="x", padx=padx, pady=pady)  # fmt: skip

        text(body, "Moves made inside routines", font=(FONT, 11, "bold"))
        text(body, (
            "These routines of the backup take a point, a speed, a zone and a tool and make one move with them, "
            "but they also do something else. Converted as the plain move, that part is left out: the robot "
            "goes to the point as written, whatever the routine would have changed. Tick a routine only if "
            "that is right for the new cell."
        ), fg=MUTED, pady=(4, 10))  # fmt: skip
        ticks: dict[str, tk.BooleanVar] = {}
        for key, name, instruction, calls, also, converted in decisions:
            ticks[key] = tk.BooleanVar(dialog, value=converted)
            tk.Checkbutton(body, text=f"{name}  →  {instruction}    ({plural(calls, 'move')})", variable=ticks[key],
                           bg=CARD_BG, activebackground=CARD_BG, font=(FONT, 9, "bold"),
                           anchor="w").pack(fill="x")  # fmt: skip
            text(body, f"Also: {also}", fg=MUTED, padx=24, pady=(0, 6))
        buttons = tk.Frame(body, bg=CARD_BG)
        buttons.pack(fill="x", pady=(8, 0))

        def apply() -> None:
            self.move_choices.update({name: var.get() for name, var in ticks.items()})
            dialog.destroy()
            self.convert()

        tk.Button(buttons, text="Convert again", command=apply, font=(FONT, 10, "bold"), fg="white", bg=PRIMARY,
                  activebackground=PRIMARY_HOVER, activeforeground="white", relief="flat", padx=14, pady=5,
                  cursor="hand2", borderwidth=0).pack(side="right")  # fmt: skip
        ttk.Button(buttons, text="Cancel", command=dialog.destroy, style="Card.TButton").pack(side="right", padx=8)
        self.move_dialog = dialog

    def show_log(self) -> None:
        if self.log_window is not None and self.log_window.winfo_exists():
            self.log_window.lift()
            return
        window = tk.Toplevel(self)
        window.title("CrossArm - conversion log")
        window.geometry(f"{int(720 * self.winfo_fpixels('1i') / 96)}x{int(360 * self.winfo_fpixels('1i') / 96)}")
        view = ScrolledText(window, font=("Consolas", 9), state="normal", wrap="none")
        view.pack(fill="both", expand=True)
        view.insert("end", "\n".join(self.log_lines) + "\n")
        view.config(state="disabled")
        window.view = view  # type: ignore[attr-defined]
        self.log_window = window

    def _show_licence_status(self) -> None:
        if self.licence.licensed:
            self.licence_link.config(text="Licensed", fg=HEADER_SUB)
        else:
            self.licence_link.config(text="Evaluation copy", fg=EVALUATION)

    def show_licence(self) -> None:
        """Who CrossArm is licensed to, and a way to install a licence file without looking for a folder."""
        dialog = tk.Toplevel(self, bg=CARD_BG)
        dialog.title("Licence")
        dialog.transient(self)
        body = tk.Frame(dialog, bg=CARD_BG)
        body.pack(fill="both", expand=True, padx=18, pady=14)
        status = tk.Label(body, bg=CARD_BG, justify="left", anchor="w", wraplength=460, font=(FONT, 10, "bold"))
        status.pack(fill="x")
        detail = tk.Label(body, bg=CARD_BG, fg=MUTED, justify="left", anchor="w", wraplength=460, font=(FONT, 9))
        detail.pack(fill="x", pady=(6, 12))

        def refresh(message: str = "", failed: bool = False) -> None:
            status.config(text=self.licence.describe(), fg=OK if self.licence.licensed else TEXT)
            text = message or (
                f"Licence file: {self.licence.path}" if self.licence.licensed else
                "CrossArm is free to evaluate, develop with, teach and learn. Using its programs in production —"
                " on a robot doing real work, or delivered to a customer — needs a commercial licence. Without"
                " one, every program it writes starts with \"CrossArm EVALUATION copy\".\n\n"
                "To get a licence, write to enzoleroy56@gmail.com with your company, a contact, your country and"
                " what you plan to convert. It is on quote, per company, valid for one year from its issue date,"
                " renewable. The steps: LICENSING.md in the CrossArm repository on GitHub."
            )  # fmt: skip
            detail.config(text=text, fg=FAIL if failed else MUTED)

        def install() -> None:
            chosen = filedialog.askopenfilename(parent=dialog, title="crossarm licence file",
                                                filetypes=[("crossarm licence", "*.licence"), ("All files", "*.*")])  # fmt: skip
            if not chosen:
                return
            found = read_licence(Path(chosen))
            if not found.licensed:
                refresh(f"Not installed: {found.reason}.", failed=True)
                return
            target = licence_folder() / LICENCE_FILE
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(Path(chosen).read_bytes())
            except OSError as exc:
                refresh(f"Not installed: {exc}", failed=True)
                return
            self.licence = current_licence()
            self._show_licence_status()
            refresh(f"Installed in {target}. Programs converted from now on carry the licence.")

        buttons = tk.Frame(body, bg=CARD_BG)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Install a licence file...", command=install, style="Card.TButton").pack(side="left")
        ttk.Button(buttons, text="Close", command=dialog.destroy, style="Card.TButton").pack(side="right")
        refresh()
        self.licence_dialog = dialog

    def show_help(self) -> None:
        window = tk.Toplevel(self, bg=CARD_BG)
        window.title("How CrossArm works")
        window.transient(self)
        text = tk.Text(window, wrap="word", bg=CARD_BG, fg=TEXT, font=(FONT, 10), relief="flat", padx=20,
                       pady=16, width=78, height=30, borderwidth=0)  # fmt: skip
        text.tag_configure("title", font=(FONT, 11, "bold"), spacing1=10, spacing3=4)
        for paragraph in HOW_IT_WORKS.split("\n\n"):
            title, _, body = paragraph.partition("\n")
            text.insert("end", title + "\n", "title")
            text.insert("end", body + "\n")
        text.config(state="disabled")
        text.pack(fill="both", expand=True)
        ttk.Button(window, text="Close", command=window.destroy).pack(pady=(0, 14))

    def show_folder(self) -> None:
        if self.last:
            open_in_explorer(self.last.folder)

    def show_report(self) -> None:
        report = summarize(self.last).report if self.last else None
        if report:
            open_in_explorer(report)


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


def _sharp_on_high_dpi() -> None:
    """Without this, Windows scales the window as a bitmap on 125-150 % displays: blurry text."""
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
            # Own taskbar entry and icon, instead of being grouped under python.exe.
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("crossarm.desktop")
        except (AttributeError, OSError):
            pass


def close_splash() -> None:
    """CrossArm.exe shows a splash image the moment it is launched, while it unpacks (2 to 3 s
    with nothing on screen otherwise, and users launch it again). Close it once the window
    is up. pyi_splash only exists in an executable built with PyInstaller --splash."""
    try:
        import pyi_splash  # type: ignore[import-not-found]
    except ImportError:
        return
    pyi_splash.close()


def launch(paths: list[Path] | None = None) -> None:
    _sharp_on_high_dpi()
    app = App()
    app.update_idletasks()
    app.after(0, close_splash)  # the window is drawn: the splash can go
    if paths:
        app.after(200, app.choose_source, paths, True)  # dropped on the exe icon: convert right away
    app.mainloop()
