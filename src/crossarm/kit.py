# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""The kit of a standard library (crossarm kit): the routines a set of cells share, converted once.

A cell's RAPID is the cell's own code (its paths, points, frames) and a library of system modules that is the same
from one cell to the next (frame calibration, messages, loads, errors). The kit converts that library once, on its
own, so that the cells using it can take its programs and its numbering as they are (convert --kit).

    crossarm_kit_<name>/
      README.txt          what the kit holds and why: its modules, those refused, its routines, its TODO (counts)
      crossarm_kit.json   schema_version 1: the modules, each routine (its fingerprint, what became of it, its
                          program), the numbering of the library's data by qualified name (MODULE.name), the
                          routines of the cell the library calls (cell_routines: each cell writes its own)
      PROGRAMS/           the programs CrossArm wrote in full (and the programs it adds itself: CA_TEXT...)
      TO_COMPLETE/        the programs with TODO lines, and a skeleton for each routine CrossArm does not write
                          (its name, its arguments, the RAPID it does, as remarks)
      KAREL/              --karel: CrossArm's KAREL programs the library's programs call
      RAPID/              the library's modules as read: the fingerprints are of these
      crossarm_report.md / .html   the conversion report of the library

What goes in (scope(), the only rule): the system modules of the backup (its SYSMOD folder, or the SYSMODULE
attribute), and the modules named with --kit-module. Never everything: a module of the cell's program is only taken
when named, and refused when it moves to points the cell declares or passes them on (cell code, not a library).

The library is converted without the cell's modules: every one of its routines is written, called or not (a cell
calls some of them only), and what it writes does not depend on the cell it was taken from. Which PERS the programs
change is read from every module of the task, so that a frame the cell changes is never taken as fixed. The data the
cell declares are read (declarations only: "cell data" in the numbering), and so are the routines of the cell the
library calls, by their signature only (cell_routines(): a routine each cell writes its own way, the library calling
it by name): the library's program calls it as any program, each cell writes it, the kit never does.

The fingerprint of a routine (fingerprint()) is of its parsed RAPID, normalized: neither spaces, the case of
names and keywords, comments, the order of the routines in their module nor their place in the file change it. A
LOCAL routine or datum is named by its place in the routine (the first LOCAL used, the second...) and its
declaration taken in: renamed the same everywhere, the fingerprint stays; two LOCAL of one name in two modules are
two. The library's data a routine uses are named MODULE.NAME and their declaration taken in (a CONST's or VAR's
value, a PERS's type only: a PERS's value is what the cell last saved, not code). The signature (parameters,
types, modes, optional ones) is in it. Any other change (a constant, an argument, a condition, an instruction) makes
another fingerprint.
"""

import hashlib
import json
import re
import shutil
import textwrap
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field, fields, is_dataclass, replace
from datetime import datetime
from enum import Enum
from pathlib import Path

from crossarm import __version__
from crossarm.backup import open_source
from crossarm.convert import ConversionConfig, ConversionResult, build_mapping, build_report
from crossarm.convert.arguments import Signature, signature
from crossarm.convert.blockers import Blocker
from crossarm.convert.compute import LAYOUTS, Layouts, Written
from crossarm.convert.html_report import build_html_report
from crossarm.convert.translate import ControllerScope, remark_lines, tp_program_name
from crossarm.fanuc import ktrans
from crossarm.fanuc.ktrans import KarelRequest
from crossarm.fanuc.ls_writer import write_ls
from crossarm.fanuc.tp import Attributes, Instruction, Program
from crossarm.licence import LicenceStatus
from crossarm.licence import current as current_licence
from crossarm.rapid import ParseResult, parse_file
from crossarm.rapid import nodes as n
from crossarm.rapid.eio import read_eio
from crossarm.rapid.lexer import tokenize
from crossarm.rapid.tokens import TokenKind
from crossarm.rapid.walk import split_params, walk_statements

KIT_FILE = "crossarm_kit.json"
README = "README.txt"
PROGRAMS = "PROGRAMS"
TO_COMPLETE = "TO_COMPLETE"
RAPID = "RAPID"
SCHEMA_VERSION = 1
FINGERPRINT = "rapid-ast-1"  # how fingerprint() normalizes: a kit made with another scheme is compared again
WIDTH = 100  # README.txt: characters a line
_EPOCH = datetime(2000, 1, 1)  # program_digest(): every program dated the same

SYSTEM = "system module"
NAMED = "named with --kit-module"

# What became of a routine of the library.
WRITTEN = "program"  # written in full: PROGRAMS/
TODO = "to_complete"  # written, with TODO lines: TO_COMPLETE/
SKELETON = "skeleton"  # not written by CrossArm: a skeleton to write by hand, TO_COMPLETE/
AT_CALLS = "at_calls"  # a FUNC, a routine wrapping one move: converted where the cell calls it
NOT_WRITTEN = "not_written"  # a TRAP no interrupt of the library arms: converted with the cell that arms it

_RAPID_OWN = frozenset({"TOOL0", "WOBJ0", "LOAD0"})
_IO_TABLES = frozenset({"digital_outputs", "digital_inputs", "group_outputs", "group_inputs", "analog_outputs"})
_NUMBERED = ("registers", "flags", "string_registers", "digital_outputs", "digital_inputs", "group_outputs",
             "group_inputs", "analog_outputs", "timers", "uframes", "utools", "point_registers", "payloads",
             "frame_registers", "number_arrays", "flag_arrays", "point_arrays")  # fmt: skip
_RECORD = re.compile(r"^\s*(LOCAL\s+)?RECORD\s+(\w+)", re.IGNORECASE)
_PARAM_NAME = re.compile(r"(\w+)\s*(?:\{[^}]*\})?\s*$")
_END = re.compile(r"^\s*END(?:PROC|FUNC|TRAP)\b", re.IGNORECASE)

Log = Callable[[str], None]


# ---------------------------------------------------------------------------
# Scope: which modules are the library
# ---------------------------------------------------------------------------


@dataclass
class KitModule:
    name: str
    path: Path
    why: str  # SYSTEM | NAMED
    module: n.Module
    text: str
    cell_points: list[str] = field(default_factory=list)  # a system module moving to points the cell declares


@dataclass(frozen=True)
class Refused:
    name: str
    why: str


def cell_points(modules: list[n.Module], kit: set[str]) -> dict[str, str]:
    """NAME -> module, of the robtargets and jointtargets declared in modules outside the kit."""
    return {d.name.upper(): m.name for m in modules if m.name.upper() not in kit for d in m.declarations
            if d.type_name.lower() in ("robtarget", "jointtarget")}  # fmt: skip


def moves_to(module: n.Module, points: dict[str, str]) -> list[str]:
    """The points of `points` the module's routines move to (a move's point, or a name in it: RelTool(pPick,...)) or
    pass to a routine (which moves to it: StdApproach pPick,...), 'pPick (CellData)', in order of first use. A
    routine's own datum or parameter of that name is its own."""
    found: dict[str, str] = {}
    for routine in module.routines:
        own = _own_names(routine)
        for stmt in walk_statements(routine.body):
            targets: list[n.Expr | None] = []
            if isinstance(stmt, n.Move):
                targets = [stmt.to_point, stmt.via_point]
            elif isinstance(stmt, n.ProcCall):  # SearchL, TriggL..., and a routine given the point
                targets = [arg.value for arg in stmt.args]
            for target in targets:
                for name in _names(target):
                    key = name.upper()
                    if key in points and key not in own and key not in found:
                        found[key] = f"{name} ({points[key]})"
    return list(found.values())


def scope(parsed: list[tuple[ParseResult, bool]], named: list[str]) -> tuple[list[KitModule], list[Refused]]:
    """The modules of the kit and those refused. `parsed`: each module of the task, and whether it is a system
    module by where the backup keeps it (SYSMOD); `named`: the modules --kit-module names. A name no module has:
    ValueError."""
    modules = [p.module for p, _ in parsed if p.module is not None]
    by_name = {m.name.upper(): m for m in modules}
    unknown = [name for name in named if name.upper() not in by_name]
    if unknown:
        raise ValueError(f"--kit-module {unknown[0]}: no module of that name in the input (modules: "
                         f"{', '.join(sorted(m.name for m in modules))})")  # fmt: skip
    wanted = {name.upper() for name in named}
    chosen: list[KitModule] = []
    for result, system in parsed:
        module = result.module
        if module is None:
            continue
        if system or "SYSMODULE" in (a.upper() for a in module.attributes):
            chosen.append(KitModule(module.name, Path(result.path), SYSTEM, module, result.text))
        elif module.name.upper() in wanted:
            chosen.append(KitModule(module.name, Path(result.path), NAMED, module, result.text))
    points = cell_points(modules, {k.name.upper() for k in chosen})
    refused: list[Refused] = []
    for kit_module in list(chosen):
        found = moves_to(kit_module.module, points)
        if not found:
            continue
        if kit_module.why == NAMED:
            chosen.remove(kit_module)
            refused.append(Refused(kit_module.name, f"it moves to points the cell declares, or passes them on ({', '.join(found[:4])}"
                                   f"{' and more' if len(found) > 4 else ''}): this is cell code, not a library."
                                   " A library routine is given the cell's points as arguments"))  # fmt: skip
        else:
            kit_module.cell_points = found
    # A point the library declares but a refused module would have taken stays a cell point: worked out again.
    if refused:
        points = cell_points(modules, {k.name.upper() for k in chosen})
        for kit_module in chosen:
            kit_module.cell_points = moves_to(kit_module.module, points) if kit_module.why == SYSTEM else []
    return chosen, refused


# ---------------------------------------------------------------------------
# Fingerprints
# ---------------------------------------------------------------------------


def _own_names(routine: n.Routine) -> set[str]:
    """The routine's parameters, data and FOR counters (upper case)."""
    own = set()
    for part in split_params(routine.params):
        for alternative in part.lstrip("\\").split("|"):
            if found := _PARAM_NAME.search(alternative.strip()):
                own.add(found[1].upper())
    for stmt in walk_statements(routine.body):
        if isinstance(stmt, n.DataDecl):
            own.add(stmt.name.upper())
        elif isinstance(stmt, n.For):
            own.add(stmt.var.upper())
    return own


def _names(expr: object) -> list[str]:
    """Every name an expression reads (not record fields, not argument names)."""
    out: list[str] = []
    if isinstance(expr, n.Name):
        out.append(expr.name)
    elif isinstance(expr, n.Component):
        out += _names(expr.base)
    elif isinstance(expr, n.Index):
        out += _names(expr.base)
        for index in expr.indices:
            out += _names(index)
    elif isinstance(expr, n.UnaryOp):
        out += _names(expr.operand)
    elif isinstance(expr, n.BinaryOp):
        out += _names(expr.left) + _names(expr.right)
    elif isinstance(expr, n.Aggregate):
        for item in expr.items:
            out += _names(item)
    elif isinstance(expr, n.FuncCall):
        for arg in expr.args:
            out += _names(arg.value)
    return out


def _number(text: str) -> str:
    """A number's value, as one text whatever way it is written (1, 1.0, 1E0, 0x1)."""
    try:
        value = float(int(text, 0)) if text[:2].lower() in ("0x", "0o", "0b") else float(text)
    except ValueError:
        return text
    return repr(value)


class Fingerprints:
    """The fingerprint of each routine of a set of modules (the kit's), against the names those modules declare."""

    def __init__(self, modules: list[n.Module]) -> None:
        self.globals: dict[str, tuple[n.Module, object]] = {}  # NAME -> (module, DataDecl | Routine | record raw)
        self.locals: dict[tuple[str, str], tuple[n.Module, object]] = {}  # (MODULE, NAME) -> the same
        for module in modules:
            for item in module.body:
                name, local = self._declared(item)
                if not name:
                    continue
                if local:
                    self.locals.setdefault((module.name.upper(), name.upper()), (module, item))
                else:
                    self.globals.setdefault(name.upper(), (module, item))

    @staticmethod
    def _declared(item: object) -> tuple[str, bool]:
        if isinstance(item, n.DataDecl):
            return item.name, (item.scope or "").upper() == "LOCAL"
        if isinstance(item, n.Routine):
            return item.name, (item.scope or "").upper() == "LOCAL"
        if isinstance(item, n.Unsupported) and item.kind == "RECORD" and (found := _RECORD.match(item.raw)):
            return found[2], bool(found[1])
        return "", False

    def of(self, module: n.Module, routine: n.Routine) -> str:
        """The routine's fingerprint: sha256 of its normalized form, hexadecimal."""
        text = json.dumps(_Canon(self, module, routine).run(), separators=(",", ":"), ensure_ascii=True)
        return hashlib.sha256(text.encode("ascii")).hexdigest()


class _Canon:
    """One routine as nested lists, without what does not change what it does."""

    def __init__(self, prints: Fingerprints, module: n.Module, routine: n.Routine) -> None:
        self.prints = prints
        self.routine = routine
        self.module = module  # where a name is looked up: the routine's module, or a declaration's
        self.own = _own_names(routine)
        self.local_ids: dict[tuple[str, str], int] = {}  # (MODULE, NAME) -> its place among the LOCAL used
        self.used: dict[str, None] = {}  # the library's global data and records used (NAME), in no order kept

    def run(self) -> list:
        routine = self.routine
        out: list = [routine.kind.upper(), (routine.scope or "").upper(),
                     self.name(routine.return_type) if routine.return_type else None,
                     self.tokens(routine.params), self.node(routine.body),
                     [self.node(h) for h in routine.handlers]]  # fmt: skip
        self.own = set()  # the declarations below are read in their own module, without the routine's names
        locals_out: list = []
        done = 0
        while done < len(self.local_ids):  # a LOCAL's declaration may use another LOCAL, numbered on
            key = next(k for k, i in self.local_ids.items() if i == done)
            owner, item = self.prints.locals[key]
            locals_out.append(self.declaration(owner, item))
            done += 1
        data_out: dict[str, list] = {}
        while pending := [name for name in self.used if name not in data_out]:
            for name in pending:
                owner, item = self.prints.globals[name]
                data_out[name] = [f"{owner.name.upper()}.{name}", self.declaration(owner, item)]
        out += [locals_out, [data_out[name] for name in sorted(data_out)]]
        return out

    def declaration(self, owner: n.Module, item: object) -> list:
        """What a datum's declaration says the routine depends on; a routine's own content is in its fingerprint."""
        self.module = owner
        if isinstance(item, n.DataDecl):
            value = self.node(item.init) if item.storage.upper() in ("CONST", "VAR") else None  # a PERS: saved value
            return ["DATA", item.storage.upper(), self.name(item.type_name), self.node(item.dims), value]
        if isinstance(item, n.Routine):
            return ["ROUTINE", item.kind.upper()]
        return ["RECORD", self.tokens(str(item.raw))] if isinstance(item, n.Unsupported) else []

    def name(self, name: str) -> str:
        key = name.upper()
        if key in self.own:
            return key
        local = (self.module.name.upper(), key)
        if local in self.prints.locals:
            index = self.local_ids.setdefault(local, len(self.local_ids))
            return f"<LOCAL {index}>"
        if key in self.prints.globals:
            owner, item = self.prints.globals[key]
            if not isinstance(item, n.Routine):
                self.used.setdefault(key, None)
            return f"{owner.name.upper()}.{key}"
        return key

    def tokens(self, raw: str) -> list[str]:
        """Raw RAPID (parameters, an error handler, what the parser keeps as text) as its tokens: no spaces, no
        comments, names looked up, keywords upper case, numbers by value."""
        out: list[str] = []
        previous = ""
        for token in tokenize(raw).tokens:
            if token.kind is TokenKind.EOF:
                break
            if token.kind is TokenKind.IDENT:
                # a record field (.x) or an argument's name (\WObj) is not data
                out.append("I" + (token.value.upper() if previous in (".", "\\") else self.name(token.value)))
            elif token.kind is TokenKind.NUMBER:
                out.append("N" + _number(token.text))
            elif token.kind is TokenKind.STRING:
                out.append("S" + token.value)
            else:
                out.append(token.value.upper())
            previous = token.value if token.kind is TokenKind.OP else ""
        return out

    def node(self, x: object) -> object:
        if isinstance(x, tuple):
            return [self.node(item) for item in x if not isinstance(item, n.Comment)]
        if isinstance(x, n.Name):
            return ["Name", self.name(x.name)]
        if isinstance(x, n.Number):
            return ["Number", _number(x.text) if x.text else repr(float(x.value))]
        if isinstance(x, n.ProcCall | n.FuncCall):
            return [type(x).__name__, self.name(x.name), self.node(x.args)]
        if isinstance(x, n.Arg):
            return ["Arg", self.node(x.value), (x.name or "").upper(), x.conditional]
        if isinstance(x, n.Component):
            return ["Component", self.node(x.base), x.field.upper()]
        if isinstance(x, n.DataDecl):
            return ["DataDecl", x.storage.upper(), self.name(x.type_name), self.name(x.name), self.node(x.dims),
                    self.node(x.init), (x.scope or "").upper()]  # fmt: skip
        if isinstance(x, n.For):
            return ["For", self.name(x.var), self.node(x.start), self.node(x.end), self.node(x.step), self.node(x.body)]
        if isinstance(x, n.If):  # IF c x; and IF c THEN x; ENDIF are one
            return ["If", self.node(x.branches), self.node(x.else_body)]
        if isinstance(x, n.Unsupported):  # its reason is CrossArm's words, not RAPID
            return ["Unsupported", x.kind, self.tokens(x.raw)]
        if isinstance(x, Enum):
            return x.value
        if is_dataclass(x):
            return [type(x).__name__, *(self.node(getattr(x, f.name)) for f in fields(x) if f.name != "span")]
        return x


def fingerprint(modules: list[n.Module], module: str, routine: str) -> str:
    """The fingerprint of `module`.`routine` among `modules` (the kit's): Fingerprints(modules).of(...)."""
    found = next(m for m in modules if m.name.upper() == module.upper())
    return Fingerprints(modules).of(found, next(r for r in found.routines if r.name.upper() == routine.upper()))


# ---------------------------------------------------------------------------
# The kit
# ---------------------------------------------------------------------------


@dataclass
class KitRoutine:
    module: str
    name: str
    kind: str  # PROC | FUNC | TRAP
    local: bool
    fingerprint: str
    status: str  # WRITTEN | TODO | SKELETON | AT_CALLS | NOT_WRITTEN
    program: str = ""  # TP name, when a program is written (skeletons too)
    file: str = ""  # in the kit
    todo: list[str] = field(default_factory=list)  # the TODO of its program: 'line 12: message'
    causes: dict[str, int] = field(default_factory=dict)  # TODO by cause
    arguments: list[str] = field(default_factory=list)  # 'AR[1] nDist (num)'
    why: str = ""  # a skeleton, a routine converted at its calls, one not written: why
    digest: str = ""  # program_digest() of its program as CrossArm wrote it (WRITTEN, TODO)

    @property
    def key(self) -> str:
        return f"{self.module}.{self.name}" if self.local else self.name


@dataclass
class Kit:
    name: str
    task: str
    folder: Path
    modules: list[KitModule]
    refused: list[Refused]
    routines: list[KitRoutine]
    result: ConversionResult
    numbering: dict[str, list[dict[str, object]]]
    helpers: list[str]  # the programs CrossArm adds itself (CA_TEXT...), in PROGRAMS/
    syntax_errors: list[str] = field(default_factory=list)
    karel: object = None  # --karel: the KarelExport
    cell_routines: "list[CellRoutine]" = field(default_factory=list)

    def count(self, status: str) -> int:
        return sum(1 for r in self.routines if r.status == status)


@dataclass
class CellRoutine:
    """A routine of the cell the library calls: each cell writes it, the library's programs call it by name."""

    name: str
    module: str  # the cell's module it was read from (the kit's source cell)
    parameters: str  # as in the RAPID: each cell's has to take the same arguments
    called_by: list[str]  # the library's routines calling it (MODULE.ROUTINE)
    program: str = ""  # the TP name the library's programs call


def cell_routines(library: list[n.Module], cell: list[n.Module]) -> list[CellRoutine]:
    """The PROC routines of the cell's modules the library's routines call (not LOCAL, no routine of the library of
    that name), in the order the library calls them first."""
    own = {r.name.upper() for m in library for r in m.routines}
    declared = {r.name.upper(): (m, r) for m in reversed(cell) for r in m.routines
                if r.kind == "PROC" and (r.scope or "").upper() != "LOCAL"}  # fmt: skip
    found: dict[str, CellRoutine] = {}
    for module in library:
        for routine in module.routines:
            for stmt in walk_statements(routine.body):
                key = stmt.name.upper() if isinstance(stmt, n.ProcCall) else ""
                if key not in declared or key in own:
                    continue
                owner, called = declared[key]
                entry = found.setdefault(key, CellRoutine(called.name, owner.name, called.params, []))
                caller = f"{module.name}.{routine.name}"
                if caller not in entry.called_by:
                    entry.called_by.append(caller)
    return list(found.values())


def cell_declarations(modules: list[n.Module], signatures: set[str] = frozenset()) -> list[n.Module]:
    """The modules of the cell, their declarations only (data, records): the library reads the cell's data (a PERS,
    a tool the cell declares) without any routine of the cell being converted into the kit. The routines named in
    `signatures` (upper case) are kept by their signature only, without their body (cell_routines())."""
    def kept(item: object) -> object:
        if isinstance(item, n.Routine):
            return replace(item, body=(), handlers=()) if item.name.upper() in signatures else None
        return item

    return [replace(m, body=tuple(x for x in map(kept, m.body) if x is not None)) for m in modules]


def program_digest(program: Program) -> str:
    """The digest of a program as CrossArm wrote it, without its dates (nor the licence mark, added on writing):
    a cell converting a routine of the kit into the same program can take the kit's file (completed by hand)."""
    dated = replace(program, attributes=replace(program.attributes, created=_EPOCH, modified=None))
    return hashlib.sha256(write_ls(dated).encode("ascii", "replace")).hexdigest()


def default_folder(paths: list[Path]) -> Path:
    from crossarm.pipeline import unique_folder

    first = Path(paths[0]).resolve()
    stem = first.stem if first.is_file() else first.name
    return unique_folder(first.parent / f"crossarm_kit_{stem}")


def make(paths: list[Path], output: Path | None = None, named: list[str] | None = None,
         config: ConversionConfig | None = None, eio: Path | None = None, task: str | None = None,
         log: Log = print) -> Kit:  # fmt: skip
    """Write the kit of the library of `paths` (an ABB backup, or RAPID files and folders) in `output`."""
    from crossarm.pipeline import convert_isolating  # pipeline imports the pack, this module none of it

    config = config or ConversionConfig()
    licence = current_licence()
    with open_source([Path(p) for p in paths]) as source:
        tasks = [t for t in source.tasks if t.files]
        if not tasks:
            raise ValueError("no RAPID module found (.mod, .modx, .sys, .sysx, .prg)")
        if task is not None:
            chosen_task = next((t for t in tasks if t.name.upper() == task.upper()), None)
            if chosen_task is None:
                raise ValueError(f"--task {task}: no such task (tasks: {', '.join(t.name for t in tasks)})")
        elif len(tasks) > 1:
            raise ValueError(f"the input has {len(tasks)} tasks ({', '.join(t.name for t in tasks)}): name the one "
                             "whose library to take with --task")  # fmt: skip
        else:
            chosen_task = tasks[0]
        system_files = set(chosen_task.data_files)
        parsed: list[tuple[ParseResult, bool]] = []
        errors: list[str] = []
        for path in chosen_task.files:
            result = parse_file(path)
            if result.module is None:
                errors.append(f"{path.name}: not a RAPID module")
                continue
            parsed.append((result, path in system_files))
        modules, refused = scope(parsed, named or [])
        kept = {id(k.module) for k in modules}
        errors += [f"{Path(p.path).name}:{d}" for p, _ in parsed if id(p.module) in kept for d in p.diagnostics
                   if d.severity.value == "error"]  # fmt: skip
        if not modules:
            raise ValueError("no module for a kit: the input has no system module (SYSMOD folder, SYSMODULE "
                             "attribute); name the library's modules with --kit-module")  # fmt: skip
        eio_path = eio or source.eio
        signals = read_eio(eio_path) if eio_path else None
        folder = output or default_folder(paths)
        log(f"Kit of '{source.name}' ({chosen_task.name}): {len(modules)} modules"
            + (f", {len(refused)} refused" if refused else ""))  # fmt: skip
        for item in refused:
            log(f"  {item.name} refused: {item.why}")
        kit_modules = [k.module for k in modules]
        cell_modules = [p.module for p, _ in parsed if p.module is not None and id(p.module) not in kept]
        hooks = cell_routines(kit_modules, cell_modules)
        if hooks:  # called by their program name, which the kit gives them (a cell's mapping file keeps priority)
            taken = {tp_program_name(r.name, config.program_name_max_length) for m in kit_modules for r in m.routines}
            programs = dict(config.programs)
            for hook in hooks:
                hook.program = programs.get(hook.name.upper()) or _free_name(hook.name, config.program_name_max_length,
                                                                             taken)  # fmt: skip
                programs[hook.name.upper()] = hook.program
            config = replace(config, programs=programs, signature_only=frozenset(h.name.upper() for h in hooks))
            log(f"  {len(hooks)} routine(s) of the cell the library calls, each cell writing its own: "
                + ", ".join(h.name for h in hooks))  # fmt: skip
        cell = cell_declarations(cell_modules, {h.name.upper() for h in hooks})
        shared = ControllerScope.from_config(config)
        # What the cell changes counts: a frame of the library the cell writes is never taken as fixed.
        shared.written = Written.of(p.module for p, _ in parsed if p.module is not None)
        result, left_out = convert_isolating(kit_modules + cell, config, None, {k.name: k.text for k in modules},
                                             signals, {k.name.upper() for k in modules}, shared)  # fmt: skip
        for module, why in left_out:
            errors.append(f"module {module} not converted: {why}")
        kit = _assemble(source.name, chosen_task.name, folder, modules, refused, result, config, signals, cell)
        kit.syntax_errors = errors
        kit.cell_routines = hooks
        for hook in hooks:  # its program name, for the cells: numbered as the kit's other names
            kit.numbering.setdefault("programs", []).append(
                {"key": hook.name, "name": hook.program, "data": None, "kind": "cell routine", "called_by": hook.called_by})
        _write(kit, config, licence, log)
        return kit


def _assemble(name: str, task: str, folder: Path, modules: list[KitModule], refused: list[Refused],
              result: ConversionResult, config: ConversionConfig, signals,
              cell: list[n.Module] = ()) -> Kit:  # fmt: skip
    prints = Fingerprints([k.module for k in modules])
    records = {key: value for key, value in Layouts(k.module for k in modules).layouts.items() if key not in LAYOUTS}
    programs = {(info.module.upper(), info.routine.upper()): info for info in result.programs if info.routine}
    skipped = {(m.upper(), r.upper()): why for m, r, why in result.skipped_routines}
    taken = {info.program.name.upper() for info in result.programs}
    routines: list[KitRoutine] = []
    for kit_module in modules:
        module = kit_module.module
        for routine in module.routines:
            item = KitRoutine(module.name, routine.name, routine.kind.upper(), (routine.scope or "").upper() == "LOCAL",
                              prints.of(module, routine), WRITTEN)  # fmt: skip
            layout = signature(routine, records) if routine.kind == "PROC" and routine.params else None
            if isinstance(layout, Signature):
                item.arguments = _arguments(layout)
            info = programs.get((module.name.upper(), routine.name.upper()))
            if info is not None:
                item.program = info.program.name
                item.digest = program_digest(info.program)
                notes = [note for note in result.notes if note.kind == "TODO" and note.program == info.program.name]
                item.todo = [f"line {note.rapid_line}: {note.message}" if note.rapid_line else note.message
                             for note in notes]  # fmt: skip
                item.causes = dict(Counter(str(note.category) for note in notes))
                item.status = TODO if notes else WRITTEN
            else:
                why = skipped.get((module.name.upper(), routine.name.upper()), "")
                item.why = why
                if routine.kind == "FUNC":
                    item.status = AT_CALLS
                    item.why = ("a FUNC: worked out where the cell calls it (at conversion, copied into the call, or "
                                "written as a program then)")  # fmt: skip
                elif "wraps one move" in why:
                    item.status = AT_CALLS
                elif routine.kind == "TRAP":
                    item.status = NOT_WRITTEN
                    item.why = (why or "no interrupt of the library arms it") + ": converted with the cell that arms it"
                else:
                    item.status = SKELETON
                    item.why = why or "not written by CrossArm"
                    item.program = _free_name(routine.name, config.program_name_max_length, taken)
            routines.append(item)
    own = {r.program.upper() for r in routines if r.status in (WRITTEN, TODO)}
    helpers = [info.program.name for info in result.programs if info.program.name.upper() not in own]
    numbering = _numbering(result, config, modules, signals, cell)
    return Kit(name, task, folder, modules, refused, routines, result, numbering, helpers)


def _free_name(routine: str, max_length: int, taken: set[str]) -> str:
    name, number = tp_program_name(routine, max_length), 1
    base = name
    while name.upper() in taken:
        number += 1
        name = f"{base[: max_length - len(str(number)) - 1]}_{number}"
    taken.add(name.upper())
    return name


def _arguments(layout: Signature) -> list[str]:
    out = [f"AR[{i}] {slot.name} ({slot.kind})" for i, slot in enumerate(layout.arguments, 1)]
    out += [f"{slot.name} ({slot.kind}): in a position register, set by the caller" for slot in layout.slots
            if slot.kind in ("robtarget", "pose", "pos") and not slot.optional]  # fmt: skip
    return out


def _numbering(result: ConversionResult, config: ConversionConfig, modules: list[KitModule], signals,
               cell: list[n.Module] = ()) -> dict[str, list[dict[str, object]]]:  # fmt: skip
    """The numbers of the kit, by the table and key a crossarm_mapping.json names them by, each with the datum of the
    library it is for (MODULE.name, MODULE.ROUTINE.name) and what it is. A datum the cell declares and the library
    reads is "cell data", with its type: each cell declares it (its module's name is the cell's)."""
    mapping = json.loads(build_mapping(result, config))
    data = {d.name.upper(): (m.name, d.name) for k in modules for m in (k.module,) for d in m.declarations}
    cell_types = {d.name.upper(): d.type_name for m in cell for d in m.declarations}
    routines = {r.name.upper(): (k.module.name, r.name) for k in modules for r in k.module.routines}
    io = {name.upper() for name in (signals or {})}
    out: dict[str, list[dict[str, object]]] = {}
    for table in _NUMBERED:
        for key, number in (mapping.get(table) or {}).items():
            qualified, kind = _owner(key, data, routines)
            entry: dict[str, object] = {"key": key, "number": number, "data": qualified, "kind": kind}
            if kind == "outside the kit" and (table in _IO_TABLES or key.upper() in io):
                entry["kind"] = "signal"
            elif kind == "outside the kit" and key.upper() in cell_types:
                entry.update(kind="cell data", type=cell_types[key.upper()])
            out.setdefault(table, []).append(entry)
    for key, program in (mapping.get("programs") or {}).items():
        qualified, kind = _owner(key, data, routines)
        out.setdefault("programs", []).append({"key": key, "name": program, "data": qualified, "kind": kind})
    return out


def _owner(key: str, data: dict[str, tuple[str, str]], routines: dict[str, tuple[str, str]]) -> tuple[str | None, str]:
    upper = key.upper()
    if upper.startswith("CROSSARM."):
        return None, "CrossArm"
    head, _, rest = key.partition(".")
    if rest and head.upper() in routines:
        module, routine = routines[head.upper()]
        return f"{module}.{routine}.{rest}", "routine data"
    if upper in data:
        return ".".join(data[upper]), "module data"
    if upper in routines:
        return ".".join(routines[upper]), "routine"
    if upper in _RAPID_OWN:
        return None, "RAPID"
    return None, "outside the kit"


# ---------------------------------------------------------------------------
# Writing
# ---------------------------------------------------------------------------


def _marked(program: Program, licence: LicenceStatus) -> Program:
    from crossarm.pipeline import _marked as marked

    return marked(program, licence)


def skeleton(routine: KitRoutine, rapid: list[str], config: ConversionConfig) -> Program:
    """A program for a routine CrossArm does not write: named as the cells call it, its arguments and the RAPID it
    runs as remarks, for the integrator to write."""
    texts = ["CROSSARM KIT: TO COMPLETE", f"RAPID {routine.module}.{routine.name}", f"not written: {routine.why}"]
    texts += routine.arguments
    texts += ["RAPID it runs:", *(line.strip() for line in rapid if line.strip())]
    lines = [Instruction(text) for line in texts for text in remark_lines(line)]
    attributes = Attributes(comment=routine.name[:16], created=config.timestamp)
    return Program(routine.program, lines, [], attributes)


def routine_text(text: str, line: int) -> list[str]:
    """The lines of a routine starting at `line` (1-based), to its END..."""
    lines = text.splitlines()[line - 1:]
    out = []
    for source in lines:
        out.append(source)
        if _END.match(source):
            break
    return out


def _write(kit: Kit, config: ConversionConfig, licence: LicenceStatus, log: Log) -> None:
    folder = kit.folder
    folder.mkdir(parents=True, exist_ok=True)
    for sub in (PROGRAMS, TO_COMPLETE, RAPID):
        if (folder / sub).exists():
            shutil.rmtree(folder / sub)
    by_program = {info.program.name.upper(): info for info in kit.result.programs}
    for routine in kit.routines:
        if routine.status in (WRITTEN, TODO):
            where = PROGRAMS if routine.status == WRITTEN else TO_COMPLETE
            program = by_program[routine.program.upper()].program
        elif routine.status == SKELETON:
            where = TO_COMPLETE
            module = next(k for k in kit.modules if k.name == routine.module)
            start = next(r.span.line for r in module.module.routines if r.name == routine.name)
            program = skeleton(routine, routine_text(module.text, start), config)
        else:
            continue
        routine.file = f"{where}/{program.name}.LS"
        (folder / where).mkdir(exist_ok=True)
        (folder / routine.file).write_text(write_ls(_marked(program, licence)), encoding="ascii", newline="")
    for name in kit.helpers:
        (folder / PROGRAMS).mkdir(exist_ok=True)
        (folder / PROGRAMS / f"{name}.LS").write_text(write_ls(_marked(by_program[name.upper()].program, licence)),
                                                       encoding="ascii", newline="")  # fmt: skip
    (folder / RAPID).mkdir()
    for kit_module in kit.modules:
        shutil.copyfile(kit_module.path, folder / RAPID / kit_module.path.name)
    if config.karel and kit.result.karel_programs:
        kit.karel = ktrans.export(kit.result.karel_programs, folder / ktrans.FOLDER, KarelRequest(None), log)
    names = [k.path.name for k in kit.modules]
    (folder / "crossarm_report.md").write_text(build_report(kit.result, config, names, licence), encoding="utf-8")
    page = build_html_report(kit.result, config, names, licence, title=f"CrossArm - kit {kit.name} - {kit.task}",
                             karel=kit.karel, karel_where=ktrans.FOLDER if kit.karel else "")  # fmt: skip
    (folder / "crossarm_report.html").write_text(page, encoding="utf-8")
    (folder / KIT_FILE).write_text(json.dumps(manifest(kit, config), indent=2, ensure_ascii=False) + "\n",
                                   encoding="utf-8")  # fmt: skip
    (folder / README).write_text(readme(kit, licence), encoding="utf-8", newline="\r\n")
    log(f"Kit written: {folder} ({README} first)")


KIT_README = (
    "The standard library of a cell converted once, on its own: the routines of its modules (\"routines\", each "
    "with the fingerprint of its RAPID and what became of it), and the numbers its data got (\"numbering\", by the "
    "table and key of crossarm_mapping.json, each with the library datum it is for). A cell using the same library "
    "takes its programs and numbers from here; a routine whose fingerprint differs in the cell is converted again."
)


def manifest(kit: Kit, config: ConversionConfig) -> dict[str, object]:
    """crossarm_kit.json."""
    return {
        "_README": KIT_README,
        "schema_version": SCHEMA_VERSION,
        "crossarm": __version__,
        "fingerprint": FINGERPRINT,
        "source": kit.name,
        "task": kit.task,
        "karel": config.karel,
        "program_name_max_length": config.program_name_max_length,
        "modules": [{"name": k.name, "file": f"{RAPID}/{k.path.name}", "why": k.why,
                     "routines": len(k.module.routines), "data": len(k.module.declarations),
                     **({"moves_to_cell_points": k.cell_points} if k.cell_points else {})}
                    for k in kit.modules],
        "refused": [{"name": r.name, "why": r.why} for r in kit.refused],
        "routines": [{"key": r.key, "module": r.module, "name": r.name, "kind": r.kind, "local": r.local,
                      "fingerprint": r.fingerprint, "status": r.status, "program": r.program or None,
                      "file": r.file or None, "arguments": r.arguments, "todo": len(r.todo), "causes": r.causes,
                      **({"why": r.why} if r.why else {}), **({"digest": r.digest} if r.digest else {})}
                     for r in kit.routines],
        "helpers": [{"program": name, "file": f"{PROGRAMS}/{name}.LS"} for name in kit.helpers],
        "cell_routines": [{"name": h.name, "program": h.program, "parameters": h.parameters, "called_by": h.called_by,
                           "read_from": h.module} for h in kit.cell_routines],
        "numbering": kit.numbering,
        "todo": kit.result.todo_count,
        "todo_by_cause": dict(Counter(str(note.category) for note in kit.result.notes if note.kind == "TODO")),
        "todo_for_capacity": capacity_todo(kit.result),
        "capacity": [{"resource": c.resource, "used": c.used, "highest": c.highest, "limit": c.limit,
                      "over": len(c.over)} for c in kit.result.capacity],
    }


def capacity_todo(result: ConversionResult) -> int:
    """The TODO lines only for lack of room (a text or a number the controller has no register left for): the
    library converted whole, at once, needs more than any one cell, which converts the routines it calls only."""
    return sum(1 for note in result.notes if note.kind == "TODO" and note.category == Blocker.CAPACITY)


def read(folder: Path) -> dict:
    """A kit's crossarm_kit.json; ValueError when it is not a kit CrossArm can read."""
    path = folder / KIT_FILE if folder.is_dir() else folder
    try:
        data = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"{path}: not a CrossArm kit ({exc})") from exc
    if not isinstance(data, dict) or not isinstance(data.get("schema_version"), int):
        raise ValueError(f"{path}: not a CrossArm kit (no schema_version)")  # noqa: TRY004 - a file given, read
    if data["schema_version"] > SCHEMA_VERSION:
        raise ValueError(f"{path}: kit schema {data['schema_version']}, this CrossArm reads up to {SCHEMA_VERSION}")
    return data


_STATUS_TEXT = {
    WRITTEN: "written in full",
    TODO: "written with TODO lines",
    SKELETON: "not written by CrossArm (a skeleton each, to write by hand)",
    AT_CALLS: "converted where the cell calls them",
    NOT_WRITTEN: "not written",
}


def readme(kit: Kit, licence: LicenceStatus) -> str:
    """README.txt: what the kit holds and why, plain text, counts only."""
    out: list[str] = []

    def say(text: str, indent: str = "", hang: str = "") -> None:
        out.extend(textwrap.wrap(text, WIDTH, initial_indent=indent, subsequent_indent=hang or indent,
                                 break_on_hyphens=False, break_long_words=False) or [""])  # fmt: skip

    out.append(f"CROSSARM KIT - {kit.name} ({kit.task})")
    say(f"Written by CrossArm {__version__}. The standard library of this cell (its system modules, and the modules"
        " named with --kit-module) converted once, on its own, for the cells that use the same library: they take"
        " its programs and its numbers from here (convert --kit) instead of converting it again. A routine whose"
        " RAPID differs in a cell (another fingerprint) is said and converted with the cell.")
    if not licence.licensed:
        say(f"{licence.describe()}. Every program starts with the remark 'CrossArm EVALUATION copy'.")
    out.append("")
    out.append("MODULES IN THE KIT")
    for k in kit.modules:
        say(f"{k.name} ({k.path.name}): {k.why}, {len(k.module.routines)} routines, {len(k.module.declarations)}"
            " data.", "  - ", "    ")  # fmt: skip
        if k.cell_points:
            say(f"It moves to points the cell declares ({', '.join(k.cell_points[:4])}): its programs depend on the"
                " cell they were taken from.", "    ")  # fmt: skip
    if kit.refused:
        out.append("")
        out.append("MODULES REFUSED")
        for r in kit.refused:
            say(f"{r.name}: {r.why}.", "  - ", "    ")
    out.append("")
    out.append("ROUTINES")
    for status in (WRITTEN, TODO, SKELETON, AT_CALLS, NOT_WRITTEN):
        count = kit.count(status)
        if count:
            names = [r.key for r in kit.routines if r.status == status]
            say(f"{count} {_STATUS_TEXT[status]}: {', '.join(names)}.", "  - ", "    ")
    if kit.helpers:
        say(f"{len(kit.helpers)} program(s) CrossArm adds for them: {', '.join(kit.helpers)}.", "  - ", "    ")
    if kit.cell_routines:
        out.append("")
        out.append("ROUTINES OF THE CELL THE LIBRARY CALLS (each cell writes its own; not in the kit)")
        for h in kit.cell_routines:
            say(f"{h.name}({h.parameters}): called as {h.program} by {', '.join(h.called_by)}. Each cell using the"
                " kit has to declare it, with these parameters.", "  - ", "    ")  # fmt: skip
    out.append("")
    out.append(f"TO COMPLETE ({TO_COMPLETE}/): {kit.result.todo_count} TODO")
    room = capacity_todo(kit.result)
    if room:
        say(f"Of which {room} only for lack of room on the controller (see CAPACITY): not logic to write. A cell"
            " converts the routines it calls only, with the room it has: such a routine is converted again in the"
            " cell, its program here is not taken.", "  ")
    to_complete = [r for r in kit.routines if r.status in (TODO, SKELETON)]
    if not to_complete:
        say("Nothing: every program of the kit is written in full.", "  ")
    for r in to_complete:
        what = f"{len(r.todo)} TODO" if r.status == TODO else f"skeleton: {r.why}"
        say(f"{r.program}.LS ({r.module}.{r.name}): {what}.", "  - ", "    ")
        for line in r.todo:
            say(line, "      ", "        ")
        if r.arguments and r.status == SKELETON:
            say("Arguments: " + "; ".join(r.arguments) + ".", "    ")
    out.append("")
    out.append("NUMBERING (crossarm_kit.json, \"numbering\")")
    for table, entries in kit.numbering.items():
        say(f"{table}: {len(entries)}", "  - ")
    say("The cells using this kit get these numbers for the library's data; a cell's own mapping file keeps"
        " priority, and a number it gives otherwise is said, never changed silently.", "  ")
    out.append("")
    out.append("CAPACITY (numbers the library uses, converted whole)")
    for c in kit.result.capacity:
        limit = f" of {c.limit}" if c.limit is not None else ""
        full = ", full" if c.limit is not None and c.used >= c.limit else ""
        say(f"{c.resource}: {c.used}{limit} used{full}" + (f", {len(c.over)} over the limit" if c.over else ""), "  - ")
    if not kit.result.capacity:
        say("None.", "  ")
    out.append("")
    out.append("FILES")
    files = [(PROGRAMS + "/", "the programs written in full, and those CrossArm adds"),
             (TO_COMPLETE + "/", "the programs to complete by hand"),
             (RAPID + "/", "the library's modules as read: the fingerprints are of these"),
             (KIT_FILE, "the routines, their fingerprints, the numbering"),
             ("crossarm_report.html", "the conversion report of the library")]  # fmt: skip
    if kit.karel is not None:
        files.insert(2, (ktrans.FOLDER + "/", "CrossArm's KAREL programs the library's programs call"))
    for name, what in files:
        say(f"{name}: {what}.", "  - ", "    ")
    say("Not in the kit: SETUP_FRAMES. The frames and tools of the library are set by each cell's own conversion,"
        " with the kit's numbers.", "  ")
    if kit.syntax_errors:
        out.append("")
        out.append("SYNTAX ERRORS (statements skipped by the parser)")
        for error in kit.syntax_errors:
            say(error, "  - ", "    ")
    return "\n".join(out) + "\n"
