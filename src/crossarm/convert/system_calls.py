# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""The routines of the system modules the programs call: written too, with the TRAP routines they CONNECT.

System modules are data and utilities, not programs; but a program calling one of their routines needs it on the
robot, or its CALL fails when it runs; an interrupt it arms, its TRAP.
"""

from typing import TYPE_CHECKING

from crossarm.convert.interrupts import connected
from crossarm.rapid import nodes as n
from crossarm.rapid.walk import walk_statements

if TYPE_CHECKING:
    from crossarm.convert.translate import Converter


def called_from_system(c: "Converter", selected: list[tuple[n.Module, n.Routine]]) -> list[tuple[n.Module, n.Routine]]:
    """The routines of the system modules the `selected` routines call, directly or not, and the TRAP routines
    they CONNECT to an interrupt, in the order found; c.result.from_system says them (MODULE.ROUTINE)."""
    by_name = {r.name.upper(): (m, r) for m in reversed(c.modules) for r in m.routines if r.kind == "PROC"}
    traps = {r.name.upper(): (m, r) for m in reversed(c.modules) for r in m.routines if r.kind == "TRAP"}
    done = {r.name.upper() for _, r in selected}
    added: list[tuple[n.Module, n.Routine]] = []
    todo = [r for _, r in selected]
    while todo:
        for stmt in walk_statements(todo.pop().body):
            if (pair := connected(stmt)) is not None and pair[1].upper() in traps and pair[1].upper() not in done:
                done.add(pair[1].upper())
                module, routine = traps[pair[1].upper()]
                if not c._skip_reason(routine, None):
                    added.append((module, routine))
                    todo.append(routine)
                continue
            if not isinstance(stmt, n.ProcCall):
                continue
            key = stmt.name.upper()
            if key in done or key not in by_name or key in c.move_routines or key in c.externals:
                continue  # a move routine's calls are written as its move, not as a CALL; a provided one's,
                # as a CALL to the integrator's program
            if key in c.config.signature_only:
                continue  # known by its signature only (crossarm kit: a routine of the cell): called, not written
            done.add(key)
            module, routine = by_name[key]
            if c._skip_reason(routine, c.signatures.get(key)):
                continue  # its calls stay TODO, with the reason
            added.append((module, routine))
            todo.append(routine)
    c.result.from_system = [f"{m.name}.{r.name}" for m, r in added]
    return added
