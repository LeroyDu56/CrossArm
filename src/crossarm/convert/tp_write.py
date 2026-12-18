# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""TPWrite: a message to the operator (a mixin of the routine translator).

    TPWrite "Cycle start";                     MESSAGE[Cycle start]
    TPWrite "Parts: " \\Num:=nParts;            CALL CA_TPWRITE(1,10,'Parts: ',R[5])           (--karel)
    TPWrite "Gap " + NumToStr(nGap, 2);        CALL CA_TPWRITE(1,2,'Gap ',R[6])               (--karel)
    TPWrite "Ready " \\Bool:=bReady;            IF (F[3]=ON) THEN / R[7]=1 / ELSE / R[7]=0 / ENDIF
                                               CALL CA_TPWRITE(1,11,'Ready ',R[7])            (--karel)

MESSAGE shows a fixed text on the USER screen, cut by the controller at 24 characters (ROBOGUIDE probe); no TP
instruction shows the value of a register to the operator. A value known at conversion time is written into the
text as RAPID writes it, except one read from a point, a frame or a tool (touched up at commissioning: the text
would keep the old value). A value only known at run time is shown with --karel by CrossArm's KAREL program
CA_TPWRITE (crossarm.karel), which writes the line on the USER screen (KAREL WRITE TPDISPLAY) and brings that
screen up on the pendant, as MESSAGE does; without --karel the text is shown and the value left out, with a
warning (a TODO with "tpwrite_values": "todo"). With --karel a fixed text longer than MESSAGE takes is written
by CA_TPWRITE too.

Measured (tools/make_tpwrite_probe.py; ROBOGUIDE R-1000iA/80F V10.10, RobotStudio RobotWare 8.1):
- RAPID writes a num (\\Num, \\Pos and \\Orient components, ValToStr) whole when its decimals are within 0.000005
  of a whole number, else with six significant digits and no zeros at the end, with an exponent from 1E6 up and
  below 1E-4 ('3.14159', '123457', '1.23457E+6', '1.23E-5'); \\Pos '[1817.3,905.17,-879.11]'; \\Bool 'TRUE';
  \\Dnum with 15 significant digits; NumToStr(x, d) with d decimals, a half rounded to the even digit
  (NumToStr(2.5, 0) = '2', NumToStr(0.125, 2) = '0.12'). CA_TPWRITE writes them alike from the registers (32-bit
  reals: about seven significant digits, so \\Dnum as \\Num).
- The USER screen of the pendant shows 40 characters of a line (the end of a longer one is not seen, nothing
  wraps) and the last 9 lines written; MESSAGE lines go to the same screen. A TP CALL takes no negative constant
  (ASBN-092 at load) and 10 arguments: a longer line is written by several CALLs, the screen gets it once whole.
"""

import math
import re

from crossarm.convert.blockers import Blocker, Untranslatable
from crossarm.convert.karel_files import _bare
from crossarm.convert.strings import TEXT_PIECE
from crossarm.convert.tp_numbers import ascii_text
from crossarm.convert.values import Unresolvable
from crossarm.fanuc.tp import Instruction
from crossarm.karel import PROGRAMS
from crossarm.rapid import nodes as n
from crossarm.rapid.to_pseudo import format_expr

MESSAGE_MAX = 24  # MESSAGE[...] text length: longer texts are silently cut by the controller (ROBOGUIDE probe)
PROGRAM = "CA_TPWRITE"
SCREEN_WIDTH = 40  # characters of a line the USER screen shows (ROBOGUIDE, measured)
VALUES = {"NUM": "num", "DNUM": "dnum", "BOOL": "bool", "POS": "pos", "ORIENT": "orient"}  # TPWrite's options
WHOLE, FIRST, NEXT, LAST = 1, 2, 3, 4  # CA_TPWRITE's first argument: which part of a line a CALL gives
NUM_FORMAT, BOOL_FORMAT = 10, 11  # its second: 0 to 9 decimals as NumToStr, 10 as \Num, 11 as \Bool
MAX_PARTS = 8  # a TP CALL takes 10 arguments (CA_FILE probe): the op and the format, then the parts
SCRATCH_TEXTS = 3  # worked-out texts one CALL takes, each in a scratch string register
NUMBER_SLOTS = 4  # numbers worked out for one CALL, each in a Calc register
_PLAIN_NUMBER = re.compile(r"^\d+(\.\d+)?$")  # a constant a CALL takes (no negative one: ASBN-092)
GEOMETRY = frozenset({"robtarget", "jointtarget", "pos", "orient", "pose", "wobjdata", "tooldata"})
_OP = "%OP%"  # placeholder of the first argument, set once the CALLs of a line are written


def rapid_num(value: float, dnum: bool = False) -> str:
    """A num as RAPID writes it in a text (TPWrite \\Num, ValToStr): whole when its decimals are within 0.000005
    of a whole number, else six significant digits (15 for a dnum) without the zeros at the end, with an exponent
    from 1E6 up and below 1E-4 (measured on RobotStudio, RobotWare 8: 12345678.9 is not taken whole, as a 32-bit
    real would be)."""
    v = float(value)
    a = abs(v)
    fraction = a - math.trunc(a)
    if fraction < 0.000005 or fraction > 0.999995:
        return str(round(v))
    text = f"{v:.{15 if dnum else 6}g}"
    if "e" not in text:
        return text
    mantissa, exponent = text.split("e")
    return f"{mantissa}E{'+' if int(exponent) >= 0 else '-'}{abs(int(exponent))}"


def rapid_fixed(value: float, decimals: int) -> str:
    """NumToStr(value, decimals): a half rounded to the even digit, as RAPID does (measured on RobotStudio)."""
    return f"{float(value):.{decimals}f}"


def value_text(kind: str, value) -> str | None:
    """A TPWrite value known at conversion time, as RAPID writes it; None for a value of another shape."""
    if kind == "bool" and isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if kind in ("num", "dnum") and isinstance(value, int | float) and not isinstance(value, bool):
        return rapid_num(value, kind == "dnum")
    size = {"pos": 3, "orient": 4}.get(kind)
    if size and isinstance(value, list | tuple) and len(value) == size and all(isinstance(c, int | float) for c in value):
        return "[" + ",".join(rapid_num(c) for c in value) + "]"
    return None


class TpWrites:
    """The routine translator's part that writes TPWrite (mixed into it)."""

    def message(self, call: n.ProcCall, text_expr: n.Expr, options: list[n.Arg]) -> None:
        """TPWrite -> MESSAGE[text], or CALL CA_TPWRITE(...) with --karel for a value known at run time (module
        docstring). Without it the value is left out and listed in a warning: the operator still sees the text."""
        parts: list = self.tpwrite_parts(text_expr)
        if options:
            value = self.tpwrite_value(options)
            parts.append(value)  # None: options that are no value TPWrite shows
        parts = _joined(parts)
        fixed = "".join(p for p in parts if isinstance(p, str))
        karel = self.c.config.karel  # type: ignore[attr-defined]
        if all(isinstance(p, str) for p in parts) and not (karel and len(_shown(fixed)) > MESSAGE_MAX):
            self.fixed_message(call, fixed)
            return
        why = self.tpwrite_karel(call, parts) if karel else ""
        if why is None:
            return
        dropped = [_dropped(p, options) for p in parts if not isinstance(p, str)]
        if karel and not dropped:  # a long fixed text CA_TPWRITE could not write: MESSAGE, cut
            self.fixed_message(call, fixed)
            return
        later = " (converts with --karel: CA_TPWRITE shows it on the USER screen)" if not karel else f" ({why})"
        if not _shown(fixed):
            raise Untranslatable(f"TPWrite shows only a value: MESSAGE cannot display variables{later}",
                                 Blocker.MESSAGE_VALUE)  # fmt: skip
        if self.c.config.tpwrite_values == "todo":  # type: ignore[attr-defined]
            raise Untranslatable(f"TPWrite shows a value ({', '.join(dropped)}): MESSAGE cannot display variables"
                                 f"{later}", Blocker.MESSAGE_VALUE)  # fmt: skip
        self.warn(call, f"TPWrite value not shown (MESSAGE displays fixed text only): {', '.join(dropped)}{later}",  # type: ignore[attr-defined]
                  Blocker.MESSAGE_VALUE)
        self.fixed_message(call, fixed)

    def fixed_message(self, call: n.ProcCall, fixed: str) -> None:
        text = _shown(fixed)
        if not text:
            return
        if len(text) > MESSAGE_MAX:
            self.warn(call, f"TPWrite text cut to {MESSAGE_MAX} characters (FANUC MESSAGE limit): '{text}'",  # type: ignore[attr-defined]
                      Blocker.MESSAGE_CUT)
            text = text[:MESSAGE_MAX].rstrip()
        self.emit(f"MESSAGE[{text}]")  # type: ignore[attr-defined]

    def tpwrite_parts(self, expr: n.Expr) -> list:
        """The text's parts: a str for a text known at conversion time, the expression otherwise."""
        parts: list = []
        for part in self._text_parts(expr):  # type: ignore[attr-defined]
            fixed = None if self.reads_geometry(part) else self.fixed_text(part)  # type: ignore[attr-defined]
            parts.append(fixed if fixed is not None else part)
        return parts

    def tpwrite_value(self, options: list[n.Arg]) -> str | tuple[str, n.Expr] | None:
        """The value TPWrite shows: its text when known at conversion time, (kind, expression) otherwise; None for
        options TPWrite does not have."""
        if len(options) != 1 or options[0].value is None or (options[0].name or "").upper() not in VALUES:
            return None
        kind, expr = VALUES[(options[0].name or "").upper()], options[0].value
        try:
            found = None if self.reads_geometry(expr) else self.c.computer.value(expr)  # type: ignore[attr-defined]
        except Unresolvable:
            found = None
        if found is not None and (text := value_text(kind, found.value)) is not None:
            return text
        return kind, expr

    def reads_geometry(self, expr: n.Expr) -> bool:
        """Whether an expression reads a point, a frame or a tool: never written into a text as known (points are
        touched up at commissioning, the text would keep the value they had)."""
        if isinstance(expr, n.Name):
            return self.c.symbols.type_of(expr.name) in GEOMETRY  # type: ignore[attr-defined]
        return any(self.reads_geometry(child) for child in _children(expr))

    # -- CA_TPWRITE (--karel) -------------------------------------------------------------------------------------------

    def tpwrite_karel(self, call: n.ProcCall, parts: list) -> str | None:
        """CALL CA_TPWRITE(...) for the line: None when written, else why not (nothing written)."""
        if len(PROGRAM) > self.c.config.program_name_max_length:  # type: ignore[attr-defined]
            return f"KAREL program {PROGRAM}: longer than a program name on this controller"
        if any(p is None for p in parts):
            return "CA_TPWRITE shows \\Num, \\Dnum, \\Bool, \\Pos and \\Orient"
        mark = len(self.lines)  # type: ignore[attr-defined]
        try:
            self._tpwrite_calls(parts)
        except Untranslatable as exc:
            del self.lines[mark:]  # type: ignore[attr-defined]
            self.point_index = None  # what emit() keeps of the lines: forgotten, as after a CALL
            self.number_index, self.index_reads = {}, {}
            return f"CA_TPWRITE: {exc}"
        width = len(_shown("".join(p for p in parts if isinstance(p, str))))
        if width > SCREEN_WIDTH:
            self.warn(call, f"TPWrite line of {width} characters or more: the USER screen shows the first"  # type: ignore[attr-defined]
                      f" {SCREEN_WIDTH} of a line", Blocker.MESSAGE_CUT)  # fmt: skip
        return None

    def _tpwrite_calls(self, parts: list) -> None:
        assert PROGRAM in PROGRAMS
        written: list[int] = []  # the CALL lines, their first argument set at the end
        pending: list[str] = []
        state = {"format": None, "texts": 0, "slots": 0}

        def flush() -> None:
            fmt = NUM_FORMAT if state["format"] is None else state["format"]
            self.emit(f"CALL {PROGRAM}({_OP},{fmt},{','.join(pending)})")  # type: ignore[attr-defined]
            written.append(len(self.lines) - 1)  # type: ignore[attr-defined]
            pending.clear()
            state.update(format=None, texts=0, slots=0)

        def room(arguments: int, fmt: int | None = None, slots: int = 0, texts: int = 0) -> None:
            """A new CALL first when this one cannot take these arguments."""
            if pending and (len(pending) + arguments > MAX_PARTS or state["slots"] + slots > NUMBER_SLOTS
                            or state["texts"] + texts > SCRATCH_TEXTS
                            or (fmt is not None and state["format"] not in (None, fmt))):  # fmt: skip
                flush()
            if fmt is not None:
                state["format"] = fmt

        def number(expr: n.Expr, kind: str, fmt: int) -> None:
            room(1, fmt, slots=1)
            state["slots"] += 1
            pending.append(self.tpwrite_number(expr, kind, state["slots"]))

        def text(value: str) -> None:
            for piece in _pieces(value):
                if pending and pending[-1].startswith("'") and len(pending[-1]) - 2 + len(piece) <= TEXT_PIECE:
                    pending[-1] = f"{pending[-1][:-1]}{piece}'"  # with the text before it, in one argument
                    continue
                room(1)
                pending.append(f"'{piece}'")

        for part in parts:
            if isinstance(part, str):
                text(part)
            elif isinstance(part, tuple):
                kind, expr = part
                if kind == "orient":
                    raise Untranslatable("an orientation known at run time only (TP keeps W, P, R, RAPID writes the"
                                         " quaternion)", Blocker.MESSAGE_VALUE)  # fmt: skip
                if kind == "pos":
                    room(7, NUM_FORMAT, slots=3)
                    for axis, before in (("x", "["), ("y", ","), ("z", ",")):
                        text(before)
                        state["slots"] += 1
                        pending.append(self.tpwrite_number(n.Component(expr.span, expr, axis), "num", state["slots"]))
                    text("]")
                else:
                    number(expr, kind, BOOL_FORMAT if kind == "bool" else NUM_FORMAT)
            elif (found := self.tpwrite_number_text(part)) is not None:
                number(*found)
            elif (register := self.file_text_register(part)) is not None:  # type: ignore[attr-defined]
                room(1)
                pending.append(register)
            else:
                room(1, texts=1)
                state["texts"] += 1
                scratch = self.text_scratch(state["texts"])  # type: ignore[attr-defined]
                self.load_text(part, scratch, (state["texts"] + 1, state["texts"] + 2))  # type: ignore[attr-defined]
                pending.append(scratch)
        if pending or not written:
            flush()
        for i, index in enumerate(written):
            op = WHOLE if len(written) == 1 else FIRST if i == 0 else LAST if i == len(written) - 1 else NEXT
            self.lines[index] = Instruction(self.lines[index].text.replace(_OP, str(op)))  # type: ignore[attr-defined]

    def tpwrite_number_text(self, expr: n.Expr) -> tuple[n.Expr, str, int] | None:
        """NumToStr(x, d) and ValToStr(x) of a num or a bool in the text: (x, kind, CA_TPWRITE format)."""
        if not isinstance(expr, n.FuncCall) or expr.name.upper() not in ("NUMTOSTR", "VALTOSTR") \
                or expr.name.upper() in self.c.computer.functions:  # type: ignore[attr-defined]  # fmt: skip
            return None
        positional = [a.value for a in expr.args if a.name is None]
        if any(a.name is not None for a in expr.args) or None in positional or not positional:
            return None
        value = positional[0]
        kind = self.c.symbols.type_of(value.name) if isinstance(value, n.Name) else None  # type: ignore[attr-defined]
        if expr.name.upper() == "VALTOSTR":
            if len(positional) != 1:
                return None
            if kind == "bool":
                return value, "bool", BOOL_FORMAT
            return (value, "num", NUM_FORMAT) if kind in (None, "num", "dnum") else None
        if len(positional) != 2 or kind not in (None, "num", "dnum"):
            return None
        try:
            decimals = self.c.evaluator.constant_number(positional[1])  # type: ignore[attr-defined]
        except Unresolvable:
            return None
        if not float(decimals).is_integer() or not 0 <= decimals <= 9:
            return None
        return value, "num", int(decimals)

    def tpwrite_number(self, expr: n.Expr, kind: str, slot: int) -> str:
        """A CALL argument holding a number: a constant or R[n], worked out in R[n:Calc<slot>] when needed; a bool as
        1 / 0."""
        floor = slot + self.calc_floor  # type: ignore[attr-defined]
        if kind == "bool":
            register = self.c.written_register(f"Calc{floor}", key=f"CROSSARM.CALC{floor}")  # type: ignore[attr-defined]
            self.calc_top = max(self.calc_top, floor)  # type: ignore[attr-defined]
            self.bool_copy(register, expr)  # type: ignore[attr-defined]
            return _bare(register)
        found = self.single(expr, slot)  # type: ignore[attr-defined]
        if (found.startswith("R[") and found.count("[") == 1) or _PLAIN_NUMBER.match(found):
            return _bare(found)
        register = self.c.written_register(f"Calc{floor}", key=f"CROSSARM.CALC{floor}")  # type: ignore[attr-defined]
        self.calc_top = max(self.calc_top, floor)  # type: ignore[attr-defined]
        if found != register:
            self.emit(f"{register}={found}")  # type: ignore[attr-defined]
        return _bare(register)

    def split_text(self, expr: n.Expr) -> tuple[str, list[str]]:
        """(fixed text, parts only known at run time) of a string expression."""
        match expr:
            case n.String(value=value):
                return value, []
            case n.BinaryOp(op="+", left=left, right=right):
                left_text, left_dropped = self.split_text(left)
                right_text, right_dropped = self.split_text(right)
                return left_text + right_text, left_dropped + right_dropped
            case n.Name(name=name):
                decl = self.c.symbols.get(name)  # type: ignore[attr-defined]
                if decl is not None and decl.storage == "CONST" and isinstance(decl.init, n.String):
                    return decl.init.value, []
            case n.Component():  # a record's text no program changes: pdHousing.name
                try:
                    found = self.c.computer.value(expr)  # type: ignore[attr-defined]
                except Unresolvable:
                    found = None
                if found is not None and isinstance(found.value, str):
                    return found.value, []
        return "", [format_expr(expr)]


def _children(expr: n.Expr) -> list[n.Expr]:
    match expr:
        case n.Component(base=base):
            return [base]
        case n.Index(base=base, indices=indices):
            return [base, *indices]
        case n.BinaryOp(left=left, right=right):
            return [left, right]
        case n.UnaryOp(operand=operand):
            return [operand]
        case n.FuncCall(args=args):
            return [a.value for a in args if a.value is not None]
        case n.Aggregate(items=items):
            return list(items)
    return []


def _joined(parts: list) -> list:
    """Texts known now next to each other put together."""
    out: list = []
    for part in parts:
        if isinstance(part, str) and out and isinstance(out[-1], str):
            out[-1] += part
        else:
            out.append(part)
    return out


def _shown(text: str) -> str:
    """A text as MESSAGE takes it: ASCII, no brackets."""
    return ascii_text(text).replace("[", "(").replace("]", ")").strip()


def _pieces(text: str) -> list[str]:
    """A text as TP text arguments of 38 characters at most: ASCII, an apostrophe as a backquote (CA_TPWRITE turns
    it back into one)."""
    text = ascii_text(text).replace("'", "`")
    if any(ord(c) < 32 for c in text):
        raise Untranslatable(f"text '{text}' has a character TP texts do not have", Blocker.TEXT)
    return [text[i : i + TEXT_PIECE] for i in range(0, len(text), TEXT_PIECE)]


def _dropped(part, options: list[n.Arg]) -> str:
    """How the warning names a value left out."""
    if part is not None and not isinstance(part, tuple):  # a text worked out at run time
        return format_expr(part)
    return ", ".join(f"\\{a.name}:={format_expr(a.value)}" if a.value else f"\\{a.name}" for a in options)
