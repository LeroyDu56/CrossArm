# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""SetDataVal of a value GetDataVal read from the same name: which fields of the named data it can change.

SetDataVal writes data found by its name, a text often only known at run time (a SetDataSearch / GetNextSym loop
over every tooldata, a name the routine is given): any data of the type of the value may change. A common form
reads the data first, changes some of its fields and writes it back:

    SetDataSearch "tooldata", block;
    WHILE GetNextSym(sName, block) DO
        GetDataVal sName\\Block:=block, t;
        IF t.robhold THEN
            t.tload.mass := nMass;      only the load of each tool changes
        ENDIF
        SetDataVal sName\\Block:=block, t;
    ENDWHILE

Then the other fields keep the value the data had: the tools' tframe and robhold stay what they are, and what is
worked out from them at conversion time stays known. That holds when the value written is a local VAR of the
routine, every GetDataVal into it reads the name SetDataVal writes (the same text, the same options), one comes
before the SetDataVal in the same statement list with nothing in between changing the name, and the routine
changes nothing of the value but some of its fields (assignments to a field or a part of one). Anything else: any
field may change, as before.
"""

import re
from collections.abc import Iterable, Iterator

from crossarm.convert.handlers import body as handler_body
from crossarm.rapid import nodes as n
from crossarm.rapid.to_pseudo import format_expr
from crossarm.rapid.walk import walk_statements

_WORD = re.compile(r"[A-Za-z_]\w*")
# a parameter's name: the word before a comma, a bar, a backslash, its dimensions or the end of the list
_PARAM_NAME = re.compile(r"([A-Za-z_]\w*)\s*(?:\{[^}]*\})?\s*(?=[,|\\]|$)")


def _blocks(stmts: tuple[n.Stmt, ...]) -> Iterator[tuple[n.Stmt, ...]]:
    """Every statement list: the routine's body and each block nested in it."""
    yield stmts
    for stmt in stmts:
        match stmt:
            case n.If():
                for branch in stmt.branches:
                    yield from _blocks(branch.body)
                yield from _blocks(stmt.else_body)
            case n.For() | n.While():
                yield from _blocks(stmt.body)
            case n.Test():
                for case in stmt.cases:
                    yield from _blocks(case.body)
                yield from _blocks(stmt.default or ())


def _call(stmt: n.Stmt, name: str) -> bool:
    return isinstance(stmt, n.ProcCall) and stmt.name.upper() == name


def _shape(call: n.ProcCall) -> tuple[str, n.Expr | None, tuple[tuple[str, str], ...]] | None:
    """(name text, value, options as text) of a GetDataVal / SetDataVal; None when it is not one of two positional
    arguments."""
    positional = [a.value for a in call.args if a.name is None]
    if len(positional) != 2 or None in positional:
        return None
    options = tuple(sorted((a.name.upper(), format_expr(a.value) if a.value is not None else "")
                           for a in call.args if a.name is not None))  # fmt: skip
    return format_expr(positional[0]).upper(), positional[1], options  # type: ignore[arg-type]


def _names(expr: object) -> set[str]:
    """Upper-case names an expression reads."""
    found: set[str] = set()
    stack = [expr]
    while stack:
        item = stack.pop()
        if isinstance(item, n.Name):
            found.add(item.name.upper())
        elif isinstance(item, tuple | list):
            stack.extend(item)
        elif hasattr(item, "__slots__") and not isinstance(item, n.Span | str):
            stack.extend(getattr(item, slot, None) for slot in item.__slots__)
    return found


def fields_written(routine: n.Routine, call: n.ProcCall, changed) -> frozenset[str] | None:
    """The upper-case fields of the named data a SetDataVal of the routine can change; None when it can change all of
    it. `changed(stmts)`: the upper-case names of the data running these statements may change, and whether they may
    change any module data (compute.Effects.of)."""
    shape = _shape(call)
    if shape is None or not isinstance(shape[1], n.Name):
        return None
    name_text, value, options = shape
    var = value.name.upper()  # type: ignore[union-attr]
    local = {s.name.upper(): s for s in walk_statements(routine.body) if isinstance(s, n.DataDecl)}
    if var not in local or local[var].storage != "VAR" or local[var].dims:
        return None
    mine = set(local) | {w.upper() for w in _PARAM_NAME.findall(routine.params or "")}
    name_reads = _names(next(a.value for a in call.args if a.name is None))
    bodies: list[Iterable[n.Stmt]] = [routine.body]
    for handler in routine.handlers:
        stmts = handler_body(handler)
        if stmts is None:  # an ERROR handler CrossArm does not read: naming the value, it may change it
            if var in {w.upper() for w in _WORD.findall(handler.raw)}:
                return None
        else:
            bodies.append(stmts)
    # a GetDataVal of the same name before the SetDataVal in its statement list, nothing between changing the name
    if not any(_read_before(block, call, (name_text, var, options), name_reads - mine, name_reads, changed)
               for block in _blocks(routine.body)):  # fmt: skip
        return None
    fields: set[str] = set()
    for body in bodies:
        for stmt in walk_statements(body):
            if isinstance(stmt, n.Assign) and (path := _path(stmt.target)) and path[0] == var:
                if len(path) < 2 or path[1] == "{}":
                    return None
                fields.add(path[1])
                continue
            found = _shape(stmt) if _call(stmt, "GETDATAVAL") else None  # type: ignore[arg-type]
            if found is not None and isinstance(found[1], n.Name) and found[1].name.upper() == var:
                if (found[0], found[2]) != (name_text, options):
                    return None  # another data read into it: SetDataVal would copy that one
                continue
            if stmt is call:
                continue
            if isinstance(stmt, n.If | n.For | n.While | n.Test):
                if var in _condition_names(stmt):  # a FUNC given it in a condition may change it
                    return None
                continue
            if var in changed([stmt])[0]:
                return None
    return frozenset(fields)


def _condition_names(stmt: n.Stmt) -> set[str]:
    """The names the function calls of a compound statement's conditions or bounds are given."""
    match stmt:
        case n.If():
            parts: list[object] = [b.condition for b in stmt.branches]
        case n.While():
            parts = [stmt.condition]
        case n.For():
            parts = [stmt.start, stmt.end, stmt.step]
        case n.Test():
            parts = [stmt.subject, *(v for c in stmt.cases for v in c.values)]
        case _:
            parts = []
    return {name for call in _func_calls(parts) for a in call.args for name in _names(a.value)}


def _func_calls(expr: object) -> list[n.FuncCall]:
    found: list[n.FuncCall] = []
    stack = [expr]
    while stack:
        item = stack.pop()
        if isinstance(item, n.FuncCall):
            found.append(item)
        if isinstance(item, tuple | list):
            stack.extend(item)
        elif hasattr(item, "__slots__") and not isinstance(item, n.Span | str):
            stack.extend(getattr(item, slot, None) for slot in item.__slots__)
    return found


def _read_before(block: tuple[n.Stmt, ...], call: n.ProcCall, shape: tuple[str, str, tuple[tuple[str, str], ...]],
                 module_names: set[str], name_reads: set[str], changed) -> bool:  # fmt: skip
    """Whether `call` is in this statement list after a GetDataVal of the same name into the same value, nothing
    between them changing the name (`module_names`: what it reads of the module's data, which a call may change)."""
    index = next((i for i, stmt in enumerate(block) if stmt is call), None)
    if index is None:
        return False
    name_text, var, options = shape
    for before in range(index - 1, -1, -1):
        stmt = block[before]
        found = _shape(stmt) if _call(stmt, "GETDATAVAL") else None  # type: ignore[arg-type]
        if found is not None and isinstance(found[1], n.Name) and found[1].name.upper() == var:
            if (found[0], found[2]) != (name_text, options):
                return False
            names, anything = changed(block[before + 1 : index])
            return not (names & name_reads) and not (anything and module_names)
    return False


def _path(expr: n.Expr) -> tuple[str, ...] | None:
    parts: list[str] = []
    while isinstance(expr, n.Component | n.Index):
        parts.append(expr.field.upper() if isinstance(expr, n.Component) else "{}")
        expr = expr.base
    return (expr.name.upper(), *reversed(parts)) if isinstance(expr, n.Name) else None
