# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""ConversionResult -> the commissioning checklist of crossarm_report.html.

What the integrator does on the FANUC cell, in the order it is done, each item with the values to enter or
check and links to the lines that use it (their rows in the side-by-side view):

    Load the programs     .LS (ASCII Upload, R507) or the .TP of the TP folder; every program before any runs
    KAREL programs        --karel: the KAREL option (R632), each .pc of the KAREL folder loaded before the .LS
    Programs to provide   the TP or KAREL programs the integrator writes (external_routines): arguments, results
    Frames and tools      SETUP_FRAMES, each UFRAME / UTOOL and its values, what to teach on the robot
    Payloads              each PAYLOAD schedule and its values
    I/O                   each DI / DO / GI / GO / AO and the RAPID signal it was
    Registers and flags   R, F, SR, TIMER: free on the controller, initial values to set
    TODO lines            the lines left to write by hand, per program
    Points                the theoretical points to touch up, the positions kept in registers; converting again
                          with --keep-taught: the points kept as touched up (check only), those to touch up again
                          (why, how far), the positions on the robot the new programs do not have
    Motion                zones and speeds as converted, the moves converted on an assumption
    Other assumptions     every other warning, to check on the cell

Everything comes from what the conversion already knows; every text from the backup is escaped. Each item has
an id hashed from its group and what it says: the page keeps the ticks in the browser (localStorage, under the
report's identity), so a backup converted again keeps the ticks of the items that did not change, and an item
whose values changed comes back unticked. Without the script the list is all there, printable, boxes empty.
"""

import hashlib
import html
import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from crossarm.convert.blockers import Blocker
from crossarm.convert.config import ConversionConfig
from crossarm.convert.external import argument_texts, note_texts
from crossarm.convert.html import inline
from crossarm.convert.report import payload_rows
from crossarm.convert.source_map import line_anchor, todo_href, tp_text
from crossarm.convert.taught import AGAIN, KEPT, NEW, NOT_READ, THEORETICAL, Taught, foreign_by_program
from crossarm.convert.translate import Allocation, ConversionResult, FrameInfo, Note, ZoneUse
from crossarm.fanuc.ktrans import KarelExport, compile_command
from crossarm.fanuc.maketp import TpExport
from crossarm.fanuc.tp import CartesianPosition
from crossarm.karel import PROGRAMS as KAREL_PROGRAMS
from crossarm.karel import R632

# The TP data a line uses: UFRAME_NUM=2, DO[3:name], PR[98,1]... (remarks left out).
_USE = re.compile(r"\b(UFRAME_NUM|UTOOL_NUM|PAYLOAD|DO|DI|GO|GI|AO|AI|F|R|SR|PR|TIMER)(?:\[|=)(\d+)")
Place = tuple[str, int | None]  # (TP program, RAPID line)

# Notes that belong with a group of their own rather than with the motion checks.
_FRAME_CAUSES = (Blocker.CALIBRATION, Blocker.RUNTIME_FRAME, Blocker.SAVED_FRAME, Blocker.STATIONARY)
_PAYLOAD_CAUSES = (Blocker.PAYLOAD,)
_IO_CAUSES = (Blocker.SIGNAL, Blocker.IO_ROUNDED)
_POINT_CAUSES = (Blocker.RUNTIME_POSITION,)
_MOTION_CAUSES = (Blocker.MOTION, Blocker.MOTION_SETTING, Blocker.AXIS_CONVENTION, Blocker.SEARCH,
                  Blocker.MOVE_ROUTINE, Blocker.MOVE_ROUTINE_ASSUMED)  # fmt: skip


def _e(text: object) -> str:
    return html.escape(str(text), quote=True)


@dataclass
class _Item:
    key: str  # what makes it this item: hashed into its id
    title: str  # HTML
    values: str = ""  # HTML, the values to enter or check
    note: str = ""  # HTML
    links: str = ""  # HTML


class _Places:
    """Where the programs use each register, frame, I/O...: links from an item to the lines."""

    def __init__(self, result: ConversionResult, anchors: set[tuple[str, int]]) -> None:
        self.anchors = anchors
        self.programs = {info.program.name for info in result.programs}
        self.uses: dict[tuple[str, int], list[Place]] = defaultdict(list)
        for info in result.programs:
            for i, line in enumerate(info.program.lines):
                rapid = info.sources[i] if i < len(info.sources) else None
                for text in tp_text(line):
                    if text.lstrip().startswith("!"):
                        continue
                    for match in _USE.finditer(text):
                        places = self.uses[(match[1], int(match[2]))]
                        if (info.program.name, rapid) not in places:
                            places.append((info.program.name, rapid))

    def links(self, places: list[Place], lead: str = "used in", limit: int = 4) -> str:
        out, seen = [], set()
        for program, line in places:
            if line and (program, line) in self.anchors:
                link = f'<a href="#{_e(line_anchor(program, line))}">{_e(program)} l.{line}</a>'
            elif program in self.programs:
                link = f'<a href="#p-{_e(program)}">{_e(program)}</a>'
            else:
                continue
            if link not in seen:
                seen.add(link)
                out.append(link)
        if not out:
            return ""
        more = len(out) - limit
        return f"{lead} " + ", ".join(out[:limit]) + (f" and {more} more" if more > 0 else "")

    def of(self, kind: str, number: int, lead: str = "used in") -> str:
        return self.links(self.uses.get((kind, number), []), lead)


def _pose(frame: FrameInfo) -> str:
    assert frame.frame is not None
    (x, y, z), (w, p, r) = frame.frame.pose.pos, frame.frame.pose.wpr()
    return _values(("X", x), ("Y", y), ("Z", z), ("W", w), ("P", p), ("R", r))


def _values(*pairs: tuple[str, float]) -> str:
    return "  ".join(f"{name} {value:.3f}" for name, value in pairs)


def _code(text: str) -> str:
    return f"<code>{_e(text)}</code>"


def _note_items(result: ConversionResult, places: _Places, causes: tuple[str, ...] | None,
                kinds: tuple[str, ...] = ("TODO", "WARNING"), skip: tuple[str, ...] = ()) -> list[_Item]:  # fmt: skip
    """One item per cause and program: the notes of those causes (None: every cause not in `skip`)."""
    grouped: dict[tuple[str, str], list[Note]] = defaultdict(list)
    for note in sorted(result.notes, key=lambda x: (x.program, x.rapid_line or 0)):
        if note.kind in kinds and (note.category in causes if causes is not None else note.category not in skip):
            grouped[(note.category, note.program)].append(note)
    items = []
    for (cause, program), notes in sorted(grouped.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        count = len(notes)
        where = f"{_e(program)}.LS" if program else "Whole conversion"
        kind = "TODO" if notes[0].kind == "TODO" else "warning"
        lines = f"{count} line{'s' if count > 1 else ''}" if program else f"{count} item{'s' if count > 1 else ''}"
        items.append(_Item(
            f"{cause}|{program}|{count}", f"{where}: {_e(cause)}",
            note=f'<span class="tag {"todo" if kind == "TODO" else "warn"}">{_e(lines)}</span> {inline(notes[0].message)}',
            links=places.links([(n.program, n.rapid_line) for n in notes], "at"),
        ))  # fmt: skip
    return items


# ---------------------------------------------------------------------------
# The groups, in the order commissioning goes
# ---------------------------------------------------------------------------


def _loading(result: ConversionResult, tp: TpExport | None, tp_where: str) -> tuple[str, list[_Item]]:
    items = []
    if tp is not None and not tp.problem and tp.made:
        items.append(_Item(
            f"tp|{tp_where}|{len(tp.made)}",
            f"Copy the {_code(tp_where or 'TP')} folder to a USB stick and load its {len(tp.made)} .TP programs"
            " (FILE menu)",
            note=f"Made by FANUC MakeTP for the robot {_code(tp.robot)}: a controller with older software may"
                 " refuse them. The .LS files are the same programs, for a controller with ASCII Upload (R507).",
        ))  # fmt: skip
    else:
        problem = f"No .TP written: {_e(tp.problem)}. " if tp is not None and tp.problem else ""
        items.append(_Item(
            "ascii-upload",
            "The controller has the ASCII Upload option (R507): it loads the .LS programs",
            note=f"{problem}Without it, a controller loads only binary .TP programs: convert again with"
                 " <code>--tp</code> (Binary .TP programs in the window) to have FANUC MakeTP, installed with ROBOGUIDE, write"
                 " them in a TP folder to copy to a USB stick.",
        ))  # fmt: skip
    for name, why in tp.refused if tp is not None else ():
        items.append(_Item(f"refused|{name}", f"{_e(name)}.LS: refused by MakeTP, no .TP",
                           note=f"{_e(why)}. Load the .LS, or fix the line MakeTP names."))  # fmt: skip
    names = [info.program.name for info in result.programs]
    setup = result.setup.program.name if result.setup and result.setup.program else None
    every = names + ([setup] if setup else [])
    shown = ", ".join(f"{_e(n)}.LS" for n in every[:60]) + (f" and {len(every) - 60} more" if len(every) > 60 else "")
    items.append(_Item(
        "load|" + ",".join(every),
        f"Load all {len(every)} programs before running any" if len(every) > 1 else "Load the program",
        values=shown,
        note="A CALL to a program the robot does not have fails when it runs."
             + (f" {_e(setup)} runs first (frames and tools, below)." if setup else "")
             + (" The programs to provide (next group) are loaded too." if result.provided else ""),
    ))  # fmt: skip
    return "", items


def _karel(result: ConversionResult, karel: KarelExport | None, where: str, places: _Places) -> tuple[str, list[_Item]]:
    if karel is None or not karel.written:
        return "", []
    items = [_Item(
        "karel-option", f"The robot has the {R632}",
        note="Without it the controller does not run KAREL programs: convert again without <code>--karel</code>,"
             " the lines calling them stay TODO.",
    )]  # fmt: skip
    for name in karel.written:
        program = KAREL_PROGRAMS[name]
        stem = program.source.rsplit(".", 1)[0]
        calls = [(info.program.name, info.sources[i] if i < len(info.sources) else None)
                 for info in result.programs for i, line in enumerate(info.program.lines)
                 if any(text.startswith(f"CALL {name}(") for text in tp_text(line))]  # fmt: skip
        compiled = name in karel.compiled
        why = karel.problem or next((w for n, w in karel.refused if n == name), "")
        items.append(_Item(
            f"karel|{name}|{compiled}",
            f"Load {_code(f'{stem}.pc')} ({_e(name)}) before the programs that call it",
            values=f"{_code(where or 'KAREL')}: {_e(program.does)}",
            note=(f"Compiled by FANUC ktrans for {_e(karel.version)}: another software version may refuse it; compile"
                  f" {_e(program.source)} again for it." if compiled else
                  f"Not compiled ({_e(why)}): compile it with FANUC ktrans for the robot's version, with"
                  f" {_code('ca_lib.kl')} in the same folder: {_code(compile_command(karel))}.")
                 + " A CALL to it before it is loaded stops the program (INTP-222).",
            links=places.links(calls, "called in"),
        ))  # fmt: skip
    intro = ("CrossArm's KAREL programs compute what TP cannot (<code>--karel</code>); the TP programs call them with"
             " register numbers. They are the same for every conversion: load each once.")  # fmt: skip
    return intro, items


def _provided(result: ConversionResult, places: _Places) -> tuple[str, list[_Item]]:
    items = []
    for use in result.provided:
        arguments = argument_texts(use)
        items.append(_Item(
            f"provided|{use.program}|{use.routine}|{'|'.join(arguments)}",
            f"Provide {_code(use.program)}, a TP or KAREL program doing what RAPID {_code(use.routine)} did",
            values="<br>".join(_e(a) for a in arguments) or ("no argument" if use.arguments is not None else ""),
            note=_e("; ".join(note_texts(use))),
            links=places.links(use.calls, "called in"),
        ))  # fmt: skip
    intro = ("CrossArm does not write these routines (external_routines in the mapping file): write each program, load"
             " it with the others. It reads its arguments as <code>AR[1]</code>, <code>AR[2]</code>... and cannot"
             " change them; a num RAPID reads back is given back in the register named.")  # fmt: skip
    return intro, items


def _frames(result: ConversionResult, config: ConversionConfig, places: _Places) -> tuple[str, list[_Item]]:
    setup = result.setup
    items = []
    written = {(kind, f.number) for kind, f in setup.written} if setup else set()
    skipped = {(kind, f.number): why for kind, f, why in setup.skipped} if setup else {}
    if setup is not None and setup.program is not None:
        tools = sum(1 for kind, _ in setup.written if kind == "UTOOL")
        stored = []
        if setup.registers:
            stored.append(f"{len(setup.registers)} computed frame(s) in their position registers")
        stored += [f"{_e(a.name)} in PR[{a.base}] to PR[{a.base + len(a.values) - 1}]" for a in setup.arrays]
        stored += [f"{_e(a.name)} in R[{a.base}] to R[{a.base + len(a.values) - 1}]" for a in setup.numbers]
        items.append(_Item(
            f"setup|{setup.program.name}|{sorted(written)}",
            f"Run {_e(setup.program.name)}.LS once, before the converted programs",
            values=f"{tools} tool frame(s), {len(setup.written) - tools} user frame(s)"
                   + (f"; stores {', '.join(stored)}" if stored else ""),
            note=f"It overwrites those frame numbers: it starts with a message and a pause, resume to go on. It uses"
                 f" PR[{setup.scratch}] on the way"
                 + ("." if setup.scratch_checked else ": check that no program of the robot uses it."),
        ))  # fmt: skip
    for kind, frames, selected in (("UFRAME", result.uframes, "UFRAME_NUM"), ("UTOOL", result.utools, "UTOOL_NUM")):
        for f in frames:
            if f.number == 0:  # wobj0 / tool0: the world frame, the faceplate
                continue
            title = f"{kind}[{f.number}] {_code(f.rapid_name)}"
            links = places.of("PR", f.bank) if f.bank is not None else places.of(selected, f.number)
            if f.frame is None or f.problem:
                why = _e((f.problem or "built at run time").rstrip("."))
                items.append(_Item(f"{kind}|{f.number}|{f.rapid_name}|?", title,
                                   note=f"<strong>Not known at conversion time</strong>: {why}. Teach or measure it on"
                                        " the robot.", links=links))  # fmt: skip
                continue
            notes = []
            if (kind, f.number) in written:
                notes.append(f"set by {_e(setup.program.name)}.LS" if setup and setup.program else "")
            elif (kind, f.number) in skipped:
                notes.append(f"left out of the setup program ({_e(skipped[(kind, f.number)])}): enter it by hand")
            else:
                notes.append("enter it on the robot")
            if f.bank is not None:
                notes.append(f"above the controller's limit: kept in PR[{f.bank}], loaded into {kind}[{f.slot}]"
                             " before each use")  # fmt: skip
            if f.frame.saved:
                notes.append("value saved in the backup, changed at run time: check it")
            note = "; ".join(n for n in notes if n)
            items.append(_Item(f"{kind}|{f.number}|{f.rapid_name}|{_pose(f)}", title, values=_pose(f),
                               note=note[:1].upper() + note[1:] + ".", links=links))  # fmt: skip
    for tool, wobj, uf, ut in result.remote_tcp:  # crossarm.convert.remote_tcp
        items.append(_Item(
            f"remote_tcp|{tool}|{wobj}|{uf}|{ut}",
            f"Remote TCP: {_code(tool)} (UFRAME[{uf}]) with {_code(wobj)} (UTOOL[{ut}])",
            note="The moves with this stationary tool and this work object the robot holds are written with RTCP: the"
                 " controller needs the Remote TCP option (J624). The user frame selected is the remote TCP: teach"
                 f" UFRAME[{uf}] on the stationary tool's TCP, UTOOL[{ut}] on the part the robot holds.",
            links=places.of("UFRAME_NUM", uf),
        ))  # fmt: skip
    for c in result.computed_frames:
        x, y, z, w, p, r = c.values
        into = ", ".join(sorted({f"{kind} {name}" for kind, name, _, _ in c.uses}))
        register = f"PR[{c.number}]" if c.number is not None else "No position register left"
        items.append(_Item(
            f"computed|{c.key}|{c.number}", f"{register}: frame computed at conversion time, loaded into {_e(into)}",
            values=_values(("X", x), ("Y", y), ("Z", z), ("W", w), ("P", p), ("R", r)),
            note="Stored by the setup program." if c.number is not None else "Its loads stay TODO.",
            links=places.links([(program, line) for _, _, program, line in c.uses], "loaded in"),
        ))  # fmt: skip
    if result.utools:
        items.append(_Item(
            f"tool_pin|{config.tool_pin}",
            f"The tool's guide pin is in the {_e(config.tool_pin)} pin hole of the FANUC faceplate",
            note="The tool frames are written for that hole (<code>tool_pin</code>): with the pin in the other one,"
                 " change <code>tool_pin</code> in crossarm_mapping.json and convert again.",
        ))  # fmt: skip
    items += _note_items(result, places, _FRAME_CAUSES)
    intro = ("Values converted from the ABB: X, Y, Z in mm, W, P, R in degrees. User frames are relative to the robot"
             " world frame and the points to their user frame: where the FANUC robot does not stand where the ABB"
             " stood, teach the user frames again on the cell, and the points follow.")  # fmt: skip
    return intro, items


def _payloads(result: ConversionResult, config: ConversionConfig, places: _Places) -> tuple[str, list[_Item]]:
    items = []
    for schedule, name, mass, cog, inertia, note in payload_rows(result, config):
        title = f"PAYLOAD[{_e(schedule)}] {_code(name)}" if schedule != "—" else f"No schedule: {_code(name)}"
        if mass == "—":
            values = ""
            note = f"<strong>{_e(note)}</strong>: find the load and set it." if note else ""
        else:
            values = f"mass {_e(mass)} kg  centre {_e(cog)} cm  inertia {_e(inertia)} kgf.cm.s2"
            note = _e(note[:1].upper() + note[1:] + ".") if note else ""
        links = ""
        if schedule.isdigit():
            number = int(schedule)
            links = places.of("PAYLOAD", number, "selected in") or places.of("UTOOL_NUM", number, "tool used in")
        items.append(_Item(f"payload|{schedule}|{name}|{mass}|{cog}|{inertia}", title, values=values, note=note,
                           links=links))  # fmt: skip
    if result.utools and not items:
        items.append(_Item("payload|none", "No load declared in the backup: set each tool's payload schedule",
                           note="From the tool's data sheet: mass, centre of gravity, inertia."))  # fmt: skip
    items += _note_items(result, places, _PAYLOAD_CAUSES)
    intro = ("MENU > SYSTEM > Motion, one schedule per tool (its UTOOL number), the units of that screen: a program"
             " cannot set them. A robot running with the wrong payload has its collision detection wrong.")
    return intro, items


# The registers CrossArm keeps for the program's own errors (crossarm.convert.raised), by mapping key.
_RESERVED = (
    ("CROSSARM.RAISED", ("reserved by CrossArm: the error a routine ends with (0: none), set by the routines that"
                         " raise the program's own errors and tested after each CALL of them")),
    ("CROSSARM.ERRNO", "reserved by CrossArm: ERRNO, the error an ERROR handler takes"),
    ("CROSSARM.CONDITION.", ("reserved by CrossArm: a condition (a TEST's value, a FOR's bound) it could not"
                             " convert, set by the line the integrator writes before the instruction (Conditions to"
                             " set)")),
    ("CROSSARM.FOR.", ("reserved by CrossArm: a FOR's bound, worked out before the loop (TP reads the end register"
                       " again at each turn, RAPID once)")),
    ("CROSSARM.RETRY.", ("reserved by CrossArm: the RETRY count of this routine's ERROR handler (at most 4, then"
                         " the program stops)")),
    ("CROSSARM.STANDSTILL", ("reserved by CrossArm: zero, the incremental FINE move of a WaitRob that stops the"
                             " robot on its point")),
)  # fmt: skip


def _allocations(allocations: list[Allocation], prefix: str, places: _Places, what: str) -> list[_Item]:
    items = []
    for a in allocations:
        notes = [a.detail] if a.detail else []
        notes += [why for key, why in _RESERVED if a.key == key or (key.endswith(".") and a.key.startswith(key))]
        if a.fixed:
            notes.append("number pinned in the mapping file")
        note = "; ".join(notes)
        items.append(_Item(f"{prefix}|{a.number}|{a.rapid_name}|{a.detail}", f"{prefix}[{a.number}] {_code(a.rapid_name)}",
                           note=_e(note[:1].upper() + note[1:]) if note else "",
                           links=places.of(prefix, a.number, what)))  # fmt: skip
    return items


def _safety(result: ConversionResult, places: _Places) -> tuple[str, list[_Item]]:
    """The world zones the RAPID sets up and the safety options of the ABB system (crossarm.convert.world_zones):
    each to set up again in DCS and validate on the robot. CrossArm converts none of it."""
    program_of = {(info.module.upper(), info.routine.upper()): info.program.name for info in result.programs}
    items = []
    for zone in result.world_zones:
        shape = f"{'inside' if zone.inside else 'outside'} of a {zone.shape}" if zone.shape else "a shape"
        what = zone.action or "defined, not installed by the RAPID converted here"
        note = ("ABB world zones are in the world frame (positions in mm, joints in degrees). Set up the same zone on"
                " the FANUC: DCS Cartesian Position Check for a box, a cylinder or a sphere, Joint Position Check for"
                " joint values, the zone's status on a safe output where the cell reads one (or an interference check"
                " zone); then validate it on the robot.")  # fmt: skip
        if zone.temporary or zone.switched:
            note += (" A temporary zone, switched while running"
                     + (f" ({', '.join(zone.switched[:4])})" if zone.switched else "")
                     + ": a DCS zone is switched by a safe input, not by a TP program.")  # fmt: skip
        located = [(program_of.get((module.upper(), routine.upper()), ""), line) for module, routine, line in zone.places]
        where = ", ".join(f"{module}.{routine} l.{line}" for module, routine, line in zone.places[:3])
        items.append(_Item(
            f"zone|{zone.name}|{zone.shape}|{zone.values}|{zone.action}",
            f"Zone {_code(zone.name)}: {_e(shape)}, {_e(what)}",
            values=_e(zone.values), note=_e(note + f" RAPID: {where}."),
            links=places.links(located, "at")))  # fmt: skip
    for option in result.safety_options:
        zones = "world zone" in option.lower()
        items.append(_Item(
            f"option|{option}", f"ABB option {_code(option)}: set up the safety again on the FANUC",
            note=_e("World zones are set up by RAPID instructions, often in an event routine of a system module: the"
                    " zones listed here are the ones of the modules given; look for others on the ABB." if zones else
                    "Its configuration (zones, speed limits, tool orientation, safe I/O) is in the ABB's safety"
                    " controller, not in the RAPID: CrossArm reads none of it. Set up DCS to the same limits and"
                    " validate it on the robot.")))  # fmt: skip
    intro = ("CrossArm converts no safety function: what the ABB keeps the robot out of, or signals, is set up again"
             " in the FANUC's Dual Check Safety (DCS) on the pendant, and validated on the robot before production.")
    return intro, items


def _io(result: ConversionResult, places: _Places) -> tuple[str, list[_Item]]:
    items = []
    for allocations, prefix in ((result.digital_inputs, "DI"), (result.digital_outputs, "DO"),
                                (result.group_inputs, "GI"), (result.group_outputs, "GO"),
                                (result.analog_outputs, "AO")):  # fmt: skip
        items += _allocations(allocations, prefix, places, "used in")
    items += _note_items(result, places, _IO_CAUSES)
    intro = ("Assign each signal to its physical I/O on the controller (I/O screens: rack, slot, start), from the"
             " RAPID signal it was; the note gives its EIO.cfg line when the backup has it.")
    return intro, items


def _registers(result: ConversionResult, places: _Places) -> tuple[str, list[_Item]]:
    items = []
    for allocations, prefix in ((result.registers, "R"), (result.flags, "F"), (result.string_registers, "SR"),
                                (result.timers, "TIMER")):  # fmt: skip
        items += _allocations(allocations, prefix, places, "used in")
    if result.wait_clock:
        timer, clock = result.wait_clock
        number = int(re.sub(r"\D", "", timer) or 0)
        items.append(_Item(f"wait_clock|{timer}|{clock}", f"{_e(timer)}: times the waits with a RAPID MaxTime",
                           note=f"Read into {_e(clock.split(':')[0])}]: no other program may use that timer.",
                           links=places.of("TIMER", number)))  # fmt: skip
    intro = ("Registers, flags and timers are shared by every program on a FANUC controller: check that no program"
             " already on the robot uses these numbers (pin others in crossarm_mapping.json), and set the initial"
             " value a note gives.")  # fmt: skip
    return intro, items


def _conditions(result: ConversionResult, places: _Places) -> tuple[str, list[_Item]]:
    items = []
    for gate in result.gated:
        what = "bound" if gate.what == "FOR" else "value" if gate.slot.startswith("R[") else "condition"
        items.append(_Item(
            f"condition|{gate.program}|{gate.line}|{gate.slot}|{gate.rapid}",
            f"{_e(gate.program)}.LS: set {_code(gate.slot)} to {_code(gate.rapid)}",
            values=f"Replace {_code(f'JMP LBL[{gate.label}]')} by {_code(f'{gate.slot}=(...)')}",
            note=_e(f"RAPID l.{gate.line}. Not converted: {gate.reason[:200]}. Until the line is written, the jump"
                    f" skips the whole instruction (l.{gate.statement_line}): none of its blocks runs. The {what} is"
                    " set where the instruction starts, each turn for a WHILE."),
            links=places.links([(gate.program, gate.line)], "at"),
        ))  # fmt: skip
    intro = ("Conditions CrossArm could not write in TP: the IF, WHILE, TEST or FOR is converted with its blocks and"
             " tests a reserved flag (a register for a TEST's value or a FOR's bound). Write the line setting it, from"
             " what the robot can read (an input, a register), in place of the jump the remark before it names.")  # fmt: skip
    return intro, items


def _todo(result: ConversionResult, places: _Places) -> tuple[str, list[_Item]]:
    counts: dict[str, list[Note]] = defaultdict(list)
    for note in result.notes:
        if note.kind == "TODO":
            counts[note.program].append(note)
    items = []
    for program, notes in sorted(counts.items()):
        notes.sort(key=lambda n: n.rapid_line or 0)
        causes = sorted({n.category for n in notes})
        filter_link = (f'<a href="{_e(todo_href(prog=program))}" data-prog="{_e(program)}">the list</a>' if program
                       else '<a href="#todo">the list</a>')  # fmt: skip
        first = places.links([(n.program, n.rapid_line) for n in notes], "at")
        items.append(_Item(
            f"todo|{program}|{len(notes)}|{','.join(causes)}",
            f"{_e(program) + '.LS' if program else 'Whole conversion'}: {len(notes)} TODO",
            note=_e(", ".join(causes)),
            links=(first + "; " if first else "") + filter_link,
        ))  # fmt: skip
    intro = ("Lines left as <code>!TODO</code> remarks in the .LS: write them by hand (in ROBOGUIDE or on the"
             " pendant) before the program runs. The items to review give each one with why.")
    return intro, items


def _listed(points: list, more_at: int = 40) -> str:
    """'P[1] pPick, P[2] pPlace' (escaped), the first `more_at` and how many more."""
    listed = ", ".join(f"P[{p.number}] {_e(p.source)}" for p in points[:more_at])
    return listed + (f" and {len(points) - more_at} more" if len(points) > more_at else "")


def _theoretical_item(name: str, points: list, places: _Places, why: str = "") -> _Item:
    """The points of a program to touch up: its id the same with or without --keep-taught for the same points."""
    frames = sorted({(p.uf, p.ut) for p in points})
    cartesian = sum(1 for p in points if isinstance(p.value, CartesianPosition))
    joints = len(points) - cartesian
    return _Item(
        f"points|{name}|{len(points)}|" + ",".join(p.source for p in points),
        f"{_e(name)}.LS: {len(points)} point{'s' if len(points) > 1 else ''}" + (" to touch up" if why else ""),
        values=_listed(points),
        note="In " + ", ".join(f"UF {uf} / UT {ut}" for uf, ut in frames)
             + (f"; {joints} in joints" if joints else "") + "." + (f" {why}" if why else ""),
        links=f'<a href="#p-{_e(name)}">the program</a>' if name in places.programs else "",
    )  # fmt: skip


def _taught_items(info, taught: Taught, places: _Places) -> list[_Item]:
    """A program's points converting again (--keep-taught): to touch up again, theoretical (new, never touched up,
    not compared), kept as touched up (check only)."""
    name = info.program.name
    status = {p.number: p for p in taught.points if p.program == name and p.number is not None}
    again = [status[p.number] for p in info.points if p.number in status and status[p.number].status == AGAIN]
    kept = [status[p.number] for p in info.points if p.number in status and status[p.number].status == KEPT]
    plain = [p for p in info.points if p.number not in status or status[p.number].status not in (AGAIN, KEPT)]
    link = f'<a href="#p-{_e(name)}">the program</a>' if name in places.programs else ""
    items = []
    if again:
        lines = []
        for p in again:
            far = f"; the earlier touch-up is {p.deviation()} from it" if p.deviation() else ""
            lines.append(f"{_e(p.where)} {_e(p.rapid)}: {_e(p.why + far)}")
        items.append(_Item(
            f"again|{name}|" + ",".join(f"{p.number}:{p.rapid}:{p.why}" for p in again),
            f"{_e(name)}.LS: {len(again)} point{'s' if len(again) > 1 else ''} to touch up again",
            values="<br>".join(lines),
            note="Touched up on the robot, but the ABB point or its frame changed: the program holds the new"
                 " theoretical value. Touch it up again.",
            links="; ".join(x for x in (link, '<a href="#taught">taught positions</a>') if x),
        ))  # fmt: skip
    if plain:
        counts = Counter(status[p.number].status for p in plain if p.number in status)
        named = ((NEW, "new"), (THEORETICAL, "not touched up on the robot yet"),
                 (NOT_READ, "not compared: program not read on the robot"))  # fmt: skip
        why = ", ".join(f"{counts[s]} {what}" for s, what in named if counts[s])
        items.append(_theoretical_item(name, plain, places, f"Theoretical: {why}." if why else "Theoretical."))
    if kept:
        shown = [f"{_e(p.where)} {_e(p.rapid)}" + (f" ({_e(p.deviation())})" if p.deviation() else "") for p in kept]
        items.append(_Item(
            f"kept|{name}|" + ",".join(f"{p.number}:{p.rapid}" for p in kept),
            f"{_e(name)}.LS: {len(kept)} point{'s' if len(kept) > 1 else ''} kept as touched up: check only",
            values=", ".join(shown[:40]) + (f" and {len(kept) - 40} more" if len(kept) > 40 else ""),
            note="Touched up on the robot and unchanged in the backup: the program holds the taught value (its"
                 " distance from the theoretical point in brackets). Check the path, no touch-up needed.",
            links=link,
        ))  # fmt: skip
    return items


def _points(result: ConversionResult, places: _Places) -> tuple[str, list[_Item]]:
    items = []
    taught = result.taught
    for info in result.programs:
        if not info.points:
            continue
        if taught is not None:
            items += _taught_items(info, taught, places)
        else:
            items.append(_theoretical_item(info.program.name, list(info.points), places))
    for name, numbers in foreign_by_program(taught).items() if taught is not None else ():
        more = f" and {len(numbers) - 40} more" if len(numbers) > 40 else ""
        items.append(_Item(
            f"foreign|{name}|" + ",".join(map(str, numbers)),
            f"{_e(name)}: {len(numbers)} position{'s' if len(numbers) > 1 else ''} on the robot CrossArm did not write",
            values=", ".join(f"P[{n}]" for n in numbers[:40]) + more,
            note="Added on the robot: the new program does not have them, loading it removes them. Note them first.",
            links='<a href="#taught">taught positions</a>',
        ))  # fmt: skip
    for a in result.point_registers:
        items.append(_Item(f"pr|{a.number}|{a.rapid_name}", f"PR[{a.number}] {_code(a.rapid_name)}",
                           note="A position the programs set at run time: check the moves to it.",
                           links=places.of("PR", a.number)))  # fmt: skip
    for array in result.point_arrays:
        if array.base is None:
            continue
        last = array.base + len(array.values) - 1
        items.append(_Item(f"array|{array.name}|{array.base}|{len(array.values)}",
                           f"PR[{array.base}] to PR[{last}] {_code(array.name)}",
                           note=f"{len(array.values)} points the setup program stores, read at run time: touch them"
                                " up in the registers.",
                           links=places.of("PR", array.base)))  # fmt: skip
    items += _note_items(result, places, _POINT_CAUSES)
    intro = ("The points are the ABB's, as theoretical points: touch them up on the robot, in their user frame and"
             " tool. The target: within 10 mm of the ABB path.")
    if taught is not None:
        intro += (" Converted again with the programs on the robot: a point touched up there and unchanged in the"
                  " backup keeps its taught value (check only); one whose ABB point or frame changed is to touch up"
                  " again.")  # fmt: skip
    return intro, items


def _motion(result: ConversionResult, config: ConversionConfig, places: _Places) -> tuple[str, list[_Item]]:
    items = []
    if config.target_robot and not config.motion_profile_source:
        items.append(_Item(
            f"profile|{config.target_robot}",
            f"No speeds and zones measured on the {_e(config.target_robot)}: those of the"
            f" {_e(config.motion_profile.name)} are used",
            note="Check joint speeds and corners on the robot, or measure it with tools/probe_motion.py.",
        ))  # fmt: skip
    zones: dict[str, list[ZoneUse]] = defaultdict(list)
    for (zone, _speed, _motion, _then), use in sorted(result.zones.items()):
        if not (use.tp == "FINE" and zone.lower() == "fine"):
            zones[zone].append(use)
    for zone, uses in zones.items():
        items.append(_zone_item(zone, uses))
    speeds: dict[str, list[str]] = defaultdict(list)
    for (speed, motion), tp in sorted(result.speeds.items()):
        speeds[motion].append(f"{speed} {tp}")
    for motion, texts in sorted(speeds.items()):
        joint = motion == "J"
        items.append(_Item(
            f"speed|{motion}|{'|'.join(texts)}", f"{_e(_MOTIONS.get(motion, motion))} move speeds",
            values=_e(" · ".join(texts)),
            note=(f"% = RAPID TCP speed / {config.joint_speed_ref_mm_s:g} mm/s: a joint move can take 20 % more or"
                  " less time than on the ABB. Check the cycle time." if joint
                  else "Kept in mm/s: a move takes as long up to 1000 mm/s."),
        ))  # fmt: skip
    items += _note_items(result, places, _MOTION_CAUSES, kinds=("WARNING",))
    intro = ("How the moves were written, and the moves converted on an assumption: check them on the robot, at low"
             " speed first.")
    return intro, items


def _whole_run(result: ConversionResult, places: _Places, cause: str, title: str, note: str) -> list[_Item]:
    """One item for the warnings of `cause` in every program (none: no item)."""
    notes = sorted((x for x in result.notes if x.kind == "WARNING" and x.category == cause),
                   key=lambda x: (x.program, x.rapid_line or 0))  # fmt: skip
    if not notes:
        return []
    programs = sorted({x.program for x in notes if x.program})
    shown = ", ".join(f"{_e(p)}.LS" for p in programs[:6]) + (f" and {len(programs) - 6} more" if len(programs) > 6 else "")
    return [_Item(f"{cause}|all|{len(notes)}", title,
                  note=f'<span class="tag warn">{len(notes)} line{"s" if len(notes) > 1 else ""}</span> {note}'
                  + (f" ({shown})" if shown else ""),
                  links=places.links([(x.program, x.rapid_line) for x in notes], "at"))]  # fmt: skip


def _assumptions(result: ConversionResult, places: _Places) -> tuple[str, list[_Item]]:
    taken = _FRAME_CAUSES + _PAYLOAD_CAUSES + _IO_CAUSES + _POINT_CAUSES + _MOTION_CAUSES
    intro = "The other lines converted on an assumption (the warnings): check that it holds on this cell."
    items = _whole_run(result, places, Blocker.SAVED_VALUE, "PERS read at their saved value: check the value on"
                       " the robot", "A PERS no program changes (or one another task gives its value) is written"
                       " at the value saved in the backup: set on the ABB controller since, it is not.")  # fmt: skip
    items += _whole_run(result, places, Blocker.HANDLER, "ERROR handlers converted in part: check what other errors"
                        " do", "Each is written where the program raises its own errors or where a wait with MaxTime"
                        " times out, or left out (it only passes errors on, a BACKWARD handler); on FANUC any other"
                        " error stops the program with an alarm.")  # fmt: skip
    return intro, items + _note_items(result, places, None, kinds=("WARNING",),
                                      skip=taken + (Blocker.SAVED_VALUE, Blocker.HANDLER))  # fmt: skip


_MOTIONS = {"J": "Joint", "L": "Linear", "C": "Circular"}


def _span(values: list[float], unit: str = "") -> str:
    low, high = min(values), max(values)
    return f"{low:.1f}{unit}" if round(low, 1) == round(high, 1) else f"{low:.1f} to {high:.1f}{unit}"


def _zone_item(zone: str, uses: list[ZoneUse]) -> _Item:
    """A RAPID zone: the CNT it was written as (one per speed), and how close the corners come, both robots."""
    cnts = sorted({u.tp for u in uses}, key=lambda t: (t != "FINE", int(t[3:]) if t.startswith("CNT") else 0))
    values = cnts[0] if len(cnts) == 1 else f"{cnts[0]} to {cnts[-1]}"
    values += f" ({len(uses)} speed{'s' if len(uses) > 1 else ''})" if len(uses) > 1 else ""
    cut = [u for u in uses if u.abb_cut is not None and u.fanuc_cut is not None]
    if cut:
        values += (f"  corner cut ABB {_span([u.abb_cut for u in cut if u.abb_cut is not None], ' mm')},"
                   f" FANUC {_span([u.fanuc_cut for u in cut if u.fanuc_cut is not None], ' mm')}")  # fmt: skip
    capped = sum(1 for u in uses if u.capped)
    note = ("The path passes this close to the points: check it" if cut else "Corners rounded by the CNT: check the path") + " where it passes close to something."
    if capped:
        note += f" At {capped} speed{'s' if capped > 1 else ''} CNT100 rounds less: the FANUC path stays closer."
    return _Item(f"zone|{zone}|{values}", f"Zone {_code(zone)}", values=_e(values), note=note)


_GROUPS = (
    ("load", "Load the programs"),
    ("karel", "KAREL programs"),
    ("provided", "Programs to provide"),
    ("frames", "Frames and tools"),
    ("payloads", "Payloads"),
    ("safety", "Safety and world zones (DCS)"),
    ("io", "I/O to map"),
    ("registers", "Registers, flags and timers"),
    ("conditions", "Conditions to set"),
    ("todo", "TODO lines to finish by hand"),
    ("points", "Points to touch up"),
    ("motion", "Motion to check"),
    ("assumptions", "Other assumptions to check"),
)


def group_counts(result: ConversionResult, config: ConversionConfig, *, tp: TpExport | None = None,
                 karel: KarelExport | None = None) -> list[tuple[str, str, int]]:  # fmt: skip
    """(group id, title, items) of each group the checklist has, in its order: what the commissioning pack's
    README sums up (crossarm.pack)."""
    return [(gid, title, len(items)) for gid, title, _, items in _groups(result, config, set(), tp, "", karel, "")]


def _groups(result: ConversionResult, config: ConversionConfig, anchors: set[tuple[str, int]], tp: TpExport | None,
            tp_where: str, karel: KarelExport | None, karel_where: str) -> list[tuple[str, str, str, list[_Item]]]:  # fmt: skip
    """(id, title, intro, items) of each group that has items, in the order commissioning goes."""
    places = _Places(result, anchors)
    built = {
        "load": _loading(result, tp, tp_where),
        "karel": _karel(result, karel, karel_where, places),
        "provided": _provided(result, places),
        "frames": _frames(result, config, places),
        "payloads": _payloads(result, config, places),
        "safety": _safety(result, places),
        "io": _io(result, places),
        "registers": _registers(result, places),
        "conditions": _conditions(result, places),
        "todo": _todo(result, places),
        "points": _points(result, places),
        "motion": _motion(result, config, places),
        "assumptions": _assumptions(result, places),
    }
    return [(gid, title, *built[gid]) for gid, title in _GROUPS if built[gid][1]]


def checklist_section(result: ConversionResult, config: ConversionConfig, anchors: set[tuple[str, int]], *,
                      identity: str, tp: TpExport | None = None, tp_where: str = "", karel: KarelExport | None = None,
                      karel_where: str = "") -> tuple[str, str, str]:  # fmt: skip
    """The section of the page: (id, menu label, HTML). `anchors`: the RAPID lines the page shows (links lead
    there); `identity`: what tells this report from another (the ticks are kept under it)."""
    groups, total, ids = [], 0, set()
    built = _groups(result, config, anchors, tp, tp_where, karel, karel_where)
    for number, (gid, title, intro, items) in enumerate(built, 1):
        rows = []
        for item in items:
            digest = hashlib.sha1(f"{gid}|{item.key}".encode()).hexdigest()[:10]
            while digest in ids:  # two items saying the same thing: still two boxes
                digest = hashlib.sha1(digest.encode()).hexdigest()[:10]
            ids.add(digest)
            parts = [f'<label for="ck-{digest}" class="ckt">{item.title}</label>']
            if item.values:
                parts.append(f'<div class="ckv">{item.values}</div>')
            if item.note:
                parts.append(f'<div class="ckd">{item.note}</div>')
            if item.links:
                parts.append(f'<div class="ckl">{item.links}</div>')
            rows.append(f'<li data-id="{digest}"><input type="checkbox" id="ck-{digest}">'
                        f'<div class="ckb">{"".join(parts)}</div></li>')  # fmt: skip
        total += len(items)
        groups.append(
            f'<div class="ckg" id="ck-{gid}"><h3>{number}. {_e(title)} <span class="ckc">{len(items)}'
            f' item{"s" if len(items) > 1 else ""}</span></h3>'
            + (f'<p class="muted">{intro}</p>' if intro else "")
            + f'<ul class="ck">{"".join(rows)}</ul></div>'
        )
    key = hashlib.sha1(identity.encode()).hexdigest()[:16]
    body = [
        "<h2>Commissioning checklist</h2>",
        ("<p>What to do on the FANUC cell, in the order it is done, with the values to enter or check and links to"
         " the lines that use them. Tick each item when done: the ticks are kept in this browser, for this report."
         " Print it to tick it on paper.</p>"),
        # The page folds it (crossarm.convert.html_report): on a large backup it is hundreds of items.
        ('<div class="bar js-only"><span class="meter ck-meter"><span id="ck-meter"></span></span>'
         f' <b id="ck-total">{total} items</b> <label><input id="ck-hide" type="checkbox"> hide the items done</label>'
         ' <button type="button" id="ck-print">Print the checklist</button>'
         ' <button type="button" id="ck-reset">Untick all</button> <span id="ck-store" class="muted"></span>'
         ' <button type="button" id="ck-csv" title="Every item, its group and whether it is ticked, for a'
         ' spreadsheet">Export CSV</button></div>'),
        # The integrator view: the groups folded with their counts, the next items to do only (CHECKLIST_JS).
        ('<div class="bar ck-nextbar"><span id="ck-next"></span> <button type="button" id="ck-all">Show all'
         f' {total} items</button></div>'),
        f'<div id="ck" data-key="{key}">' + "".join(groups) + "</div>",
    ]  # fmt: skip
    return "checklist", "Checklist", "\n".join(body)


CHECKLIST_CSS = """
.ckg h3 { display: flex; gap: 12px; align-items: baseline; margin-bottom: .2em; }
.ckc { font-size: .8em; font-weight: 600; color: var(--muted); }
.ckg.complete .ckc { color: var(--ok); }
.ckg > p { margin: .2em 0 .5em; font-size: .92em; }
ul.ck { list-style: none; padding: 0; margin: 0 0 1em; border-top: 1px solid var(--line); }
ul.ck li { display: flex; gap: 10px; align-items: flex-start; padding: 6px 4px; border-bottom: 1px solid var(--line); }
ul.ck input[type=checkbox] { appearance: none; -webkit-appearance: none; flex: none; width: 18px; height: 18px;
  margin: 3px 0 0; border: 2px solid var(--muted); border-radius: 4px; background: var(--bg); cursor: pointer;
  display: grid; place-content: center; }
ul.ck input[type=checkbox]:checked { background: var(--ok); border-color: var(--ok); }
ul.ck input[type=checkbox]:checked::after { content: "\\2713"; color: #fff; font-weight: 700; font-size: 13px;
  line-height: 1; }
ul.ck input[type=checkbox]:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.ckb { min-width: 0; flex: 1; }
.ckt { font-weight: 600; cursor: pointer; }
li.done .ckt { color: var(--muted); }
.ckv { font: .88em ui-monospace, Consolas, "Courier New", monospace; overflow-wrap: anywhere; white-space: pre-wrap; }
.ckd, .ckl { font-size: .9em; }
.ckl { color: var(--muted); }
.ck-meter { display: inline-block; width: 160px; }
#ck-meter { width: 0; background: var(--ok); }
#ck.hide-done li.done { display: none; }
/* The integrator view: each group one line with its counts, the next items to do under the first unfinished one;
   a group's header shows it whole; "Show all" every item. Printed, every item is there. */
.ck-nextbar { display: none !important; }
html.js[data-view="i"] .ck-nextbar { display: flex !important; }
#ck-next { font-weight: 600; }
html[data-view="i"] #ck:not(.all) .ckg:not(.shown) li:not(.next) { display: none; }
html[data-view="i"] #ck:not(.all) .ckg:not(.shown):not(.has-next) > p { display: none; }
html[data-view="i"] #ck:not(.all) .ckg:not(.shown):not(.has-next) ul.ck { border-top: 0; margin: 0; }
html[data-view="i"] #ck:not(.all) .ckg h3 { cursor: pointer; font-size: 1em; margin: .35em 0 .15em; }
html[data-view="i"] #ck:not(.all) .ckg:not(.shown):not(.has-next) h3::before { content: "\\25B8"; color: var(--accent); }
html[data-view="i"] #ck:not(.all) .ckg.shown h3::before, html[data-view="i"] #ck:not(.all) .ckg.has-next h3::before {
  content: "\\25BE"; color: var(--accent); }
html[data-view="i"] #ck:not(.all) .ckg:not(.shown) .ckv { max-height: 4.4em; overflow: hidden; }
@media print {
  .ck-nextbar, html.js[data-view="i"] .ck-nextbar { display: none !important; }
  #ck li[data-id] { display: flex !important; }
  #ck .ckg > p { display: block !important; }
  #ck .ckv { max-height: none !important; }
  #ck .ckg h3::before { content: none !important; }
  html.print-ck main > :not(#checklist):not(header) { display: none !important; }
  #ck.hide-done li.done { display: flex; }
  .ckg h3 { break-after: avoid; }
  ul.ck li { break-inside: avoid; }
  ul.ck input[type=checkbox] { border-color: #000; }
  ul.ck input[type=checkbox]:checked { background: #fff; border-color: #000; }
  ul.ck input[type=checkbox]:checked::after { color: #000; }
}
"""

CHECKLIST_JS = r"""
(function () {
  // Commissioning checklist: the ticks are kept in this browser, under the report's identity. Storage may be
  // blocked (a file:// page in some browsers, a strict profile): the list still works, ticks are just not kept.
  // The list is built when its fold is first opened (crossarm:built); until then the fold says how many are done.
  var d = document, started = false;
  function stored(key) {
    try {
      var ticks = JSON.parse(window.localStorage.getItem(key) || '{}');
      return ticks && typeof ticks === 'object' ? ticks : {};
    } catch (e) { return null; }
  }
  var sum = d.getElementById('ck-sum');
  if (sum && sum.getAttribute('data-key')) {
    var all = +sum.getAttribute('data-total'), ticks0 = stored('crossarm-checklist:' + sum.getAttribute('data-key'));
    var done0 = ticks0 ? Math.min(all, Object.keys(ticks0).length) : 0;
    if (done0) { sum.textContent = done0 + ' of ' + all + ' items done'; }
  }
  function start() {
    var box = d.getElementById('ck');
    if (started || !box) { return; }
    started = true;
    var key = 'crossarm-checklist:' + box.getAttribute('data-key'), ticks = stored(key), kept = ticks !== null;
    if (!kept) { ticks = {}; }
    var items = [].slice.call(box.querySelectorAll('li[data-id]')), groups = [].slice.call(box.querySelectorAll('.ckg'));
    var NEXT = 5;
    function title(g) { var h = g.querySelector('h3'); return h && h.firstChild ? h.firstChild.textContent.trim() : ''; }
    // The next items to do: NEXT unticked items of the first unfinished group; with `keep`, the items just ticked
    // there stay in sight.
    function nextUp(keep) {
      var g = null;
      for (var i = 0; i < groups.length && !g; i++) { if (groups[i].querySelector('li[data-id]:not(.done)')) { g = groups[i]; } }
      items.forEach(function (li) {
        if (!keep || !li.classList.contains('done') || li.closest('.ckg') !== g) { li.classList.remove('next'); }
      });
      groups.forEach(function (x) { x.classList.toggle('has-next', x === g); });
      var el = d.getElementById('ck-next');
      if (!g) { if (el) { el.textContent = 'Every item is done.'; } return; }
      var left = g.querySelectorAll('li[data-id]:not(.done)'), n = 0;
      for (var k = 0; k < left.length && n < NEXT; k++) { left[k].classList.add('next'); n++; }
      if (el) {
        el.textContent = 'Next: ' + (n < left.length ? 'the first ' + n + ' of the ' : 'the ') + left.length
          + ' item' + (left.length === 1 ? '' : 's') + ' left in ' + title(g) + '. Every group below is one line: open it'
          + ' from its title.';
      }
    }
    groups.forEach(function (g) {
      var h = g.querySelector('h3');
      if (h) { h.addEventListener('click', function () { g.classList.toggle('shown'); }); }
    });
    d.getElementById('ck-all').addEventListener('click', function () {
      var all = box.classList.toggle('all');
      this.textContent = all ? 'Show the next items only' : 'Show all ' + items.length + ' items';
    });
    function rows() {  // every item, its group, its values and whether it is ticked
      var out = [['Group', 'Item', 'Values', 'Ticked']];
      items.forEach(function (li) {
        var g = li.closest('.ckg'), t = li.querySelector('.ckt'), v = li.querySelector('.ckv');
        out.push([title(g), t ? t.textContent.trim() : '', v ? v.textContent.trim() : '',
                  li.classList.contains('done') ? 'yes' : 'no']);
      });
      return out;
    }
    if (window.CrossArm) { window.CrossArm.checklistRows = rows; }
    d.getElementById('ck-csv').addEventListener('click', function () {
      if (window.CrossArm && window.CrossArm.csv) { window.CrossArm.csv('crossarm_checklist.csv', rows(), this); }
    });
    function told() {
      var el = d.getElementById('ck-store');
      if (el) { el.textContent = kept ? 'ticks kept in this browser' : 'ticks not kept: this browser blocks local storage'; }
    }
    function save() {
      if (!kept) { return; }
      try { window.localStorage.setItem(key, JSON.stringify(ticks)); } catch (e) { kept = false; told(); }
    }
    function count() {
      var all = 0, done = 0;
      groups.forEach(function (g) {
        var lis = g.querySelectorAll('li[data-id]'), n = lis.length, k = g.querySelectorAll('li.done').length;
        g.querySelector('.ckc').textContent = k + ' / ' + n;
        g.classList.toggle('complete', n > 0 && k === n);
        all += n; done += k;
      });
      d.getElementById('ck-total').textContent = done + ' of ' + all + ' done';
      if (sum) { sum.textContent = done ? done + ' of ' + all + ' items done' : all + ' items'; }
      d.getElementById('ck-meter').style.width = (all ? Math.round(done * 100 / all) : 0) + '%';
    }
    items.forEach(function (li) {
      var input = li.querySelector('input'), id = li.getAttribute('data-id');
      input.checked = ticks[id] === 1;
      li.classList.toggle('done', input.checked);
      input.addEventListener('change', function () {
        if (input.checked) { ticks[id] = 1; } else { delete ticks[id]; }
        li.classList.toggle('done', input.checked);
        save(); count(); nextUp(true);
      });
    });
    d.getElementById('ck-hide').addEventListener('change', function () { box.classList.toggle('hide-done', this.checked); });
    d.getElementById('ck-reset').addEventListener('click', function () {
      if (!window.confirm('Untick every item of the checklist?')) { return; }
      ticks = {};
      items.forEach(function (li) { li.querySelector('input').checked = false; li.classList.remove('done'); });
      try { window.localStorage.removeItem(key); } catch (e) { kept = false; told(); }
      count(); nextUp();
    });
    d.getElementById('ck-print').addEventListener('click', function () {
      d.documentElement.classList.add('print-ck');
      window.print();
    });
    told(); count(); nextUp();
  }
  // "Print the checklist": the checklist alone, open; the page as it was after. Printed from the browser's menu,
  // the page prints as shown (the summary, and what is open).
  var fold = d.getElementById('ck-fold'), wasOpen = true;
  window.addEventListener('beforeprint', function () {
    if (fold && d.documentElement.classList.contains('print-ck')) { wasOpen = fold.open; fold.open = true; }
  });
  window.addEventListener('afterprint', function () {
    if (fold && d.documentElement.classList.contains('print-ck')) { fold.open = wasOpen; }
    d.documentElement.classList.remove('print-ck');
  });
  d.addEventListener('crossarm:built', start);
  start();
})();
"""
