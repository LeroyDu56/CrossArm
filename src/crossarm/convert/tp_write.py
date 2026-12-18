# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""TPWrite: a message to the operator (a mixin of the routine translator).

    TPWrite "Cycle start";                 MESSAGE[Cycle start]

MESSAGE shows a fixed text on the USER screen, cut by the controller at 24 characters (ROBOGUIDE probe).
"""

from crossarm.convert.blockers import Blocker, Untranslatable
from crossarm.convert.tp_numbers import ascii_text
from crossarm.convert.values import Unresolvable
from crossarm.rapid import nodes as n
from crossarm.rapid.to_pseudo import format_expr

MESSAGE_MAX = 24  # MESSAGE[...] text length: longer texts are silently cut by the controller (ROBOGUIDE probe)


class TpWrites:
    """The routine translator's part that writes TPWrite (mixed into it)."""

    def message(self, call: n.ProcCall, text_expr: n.Expr, options: list[n.Arg]) -> None:
        """TPWrite -> MESSAGE[fixed text]. MESSAGE cannot show a variable: values (\\Num, \\Pos,
        ValToStr...) are left out and listed in a warning, so the operator still sees the text."""
        fixed, dropped = self.split_text(text_expr)
        dropped += [f"\\{a.name}:={format_expr(a.value)}" if a.value else f"\\{a.name}" for a in options]
        text = ascii_text(fixed).replace("[", "(").replace("]", ")").strip()
        if not text:
            if dropped:
                raise Untranslatable("TPWrite shows only a value: MESSAGE cannot display variables", Blocker.MESSAGE_VALUE)
            return
        if dropped and self.c.config.tpwrite_values == "todo":  # type: ignore[attr-defined]
            raise Untranslatable(f"TPWrite shows a value ({', '.join(dropped)}): MESSAGE cannot display variables", Blocker.MESSAGE_VALUE)
        if dropped:
            self.warn(call, f"TPWrite value not shown (MESSAGE displays fixed text only): {', '.join(dropped)}",  # type: ignore[attr-defined]
                      Blocker.MESSAGE_VALUE)
        if len(text) > MESSAGE_MAX:
            self.warn(call, f"TPWrite text cut to {MESSAGE_MAX} characters (FANUC MESSAGE limit): '{text}'",  # type: ignore[attr-defined]
                      Blocker.MESSAGE_CUT)
            text = text[:MESSAGE_MAX].rstrip()
        self.emit(f"MESSAGE[{text}]")  # type: ignore[attr-defined]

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
