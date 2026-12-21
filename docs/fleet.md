# Migrating a fleet of cells

Several cells of a line often share one standard library, kept the same from one cell to the next: frame calibration,
messages, loads, errors. Much of the work left after a conversion sits there. Converting each cell on its own does that work
again for every cell, and numbers the library's data differently in each.

CrossArm converts the library **once**, into a *kit*. You complete its TODO once. Each cell then takes the kit's programs, with
the same register, flag, signal, frame and program numbers everywhere. Where a cell's copy of the library differs from the
kit, CrossArm says so and converts that routine with the cell: **the kit is never applied in silence.**

| Command | What it does |
|---|---|
| [`crossarm kit BACKUP`](#the-kit-crossarm-kit) | converts the library of one backup into a kit folder |
| [`crossarm convert BACKUP --kit KIT`](#converting-a-cell-with-the-kit-convert---kit) | converts a cell, taking the library from the kit |
| [`crossarm fleet BACKUP BACKUP...`](#a-whole-line-at-once-crossarm-fleet) | does both for every cell of a line, and writes the fleet report |

These commands have no window: use them at a prompt, `CrossArm.exe kit ...` included.

## In short

```bash
crossarm kit cell_a.zip -o kit                       # 1. the library, converted once
                                                     # 2. complete kit/TO_COMPLETE by hand, once
crossarm fleet cell_*.zip --kit kit -o line          # 3. every cell with it, and a report
```

## The kit (crossarm kit)

```bash
crossarm kit cell_a_backup.zip -o kit
```

**What goes in:**

- the system modules of the backup (its `SYSMOD` folder, or a module with the `SYSMODULE` attribute);
- the modules you name with `--kit-module NAME` (repeatable), when a module of the program is part of the library.

Never everything. A module you name that moves to points the cell declares, or passes them on, is **refused** with a message:
it is the cell's code, not a library.

Every routine of the library is converted, called or not, without the cell's modules. So the kit does not depend on the cell
it was taken from.

```
kit/
  README.txt            what the kit holds and why: modules (and those refused), routines, TODO, numbering, capacity
  PROGRAMS/             the programs written in full (and CA_TEXT, which CrossArm adds itself)
  TO_COMPLETE/          the programs that still have TODO lines, and a skeleton for each routine CrossArm does not write
  KAREL/                with --karel: CrossArm's KAREL programs the library calls
  RAPID/                the library's modules as read
  crossarm_kit.json     the routines and the numbering, for CrossArm (see below)
  crossarm_report.html  the conversion report of the library (and .md)
```

Other options: `-o` (default `crossarm_kit_<name>` next to the input), `--map FILE` (the numbers to give the library's data), `--eio FILE`, `--karel`, `--task TASK` (for a backup with
several).

## Completing the kit once

Open `README.txt` of the kit: it lists the TODO left, by routine. The programs in `TO_COMPLETE/` have those lines marked. A
skeleton holds a routine CrossArm cannot write: its name, its arguments and what the RAPID does, as remarks. Complete them in
the kit, on the FANUC side, as any [program you provide](mapping_file.md#programs-you-provide).

**Complete in the kit only what does not depend on the cell.** Every cell takes the kit's file as it is: a line that depends on
one cell's tools, frames or signals would go to all of them. It belongs to that cell's own programs.

## Converting a cell with the kit (convert --kit)

```bash
crossarm convert cell_b_backup.zip --kit kit            # the kit's folder, or its crossarm_kit.json
crossarm convert cell_b_backup.zip --kit kit --map cell_b_mapping.json
```

**Numbers.** The library's data get the kit's numbers. Only the data the cell uses take them; the others stay free for the
cell's own.

**Programs.** A routine is taken from the kit when both are true:

- its RAPID is the kit's (spaces, comments and order aside: [the fingerprint](#the-fingerprint));
- the cell converts it into the very program the kit holds.

The kit's file is then written as it is, completed by hand or not, and its TODO are the kit's, not the cell's.

**Otherwise CrossArm names the routine, says why and converts it with the cell:**

- the RAPID is not the kit's (`differs from the kit`);
- the RAPID is the kit's but the cell converts it into another program: a number the cell gives otherwise, or a tool of the cell
  the routine depends on. The first line that differs is quoted;
- the kit has no program of it (a skeleton), or its file is missing or unreadable.

A kit made with another `--karel` setting or by another CrossArm version is said at once.

**Your mapping file keeps priority.** If it numbers a key of the library otherwise than the kit, or if a number the kit took
belongs to another key of the cell, that is a *conflict*: it is said (a warning, the report, the log) and the cell's number is
kept. The cell is never renumbered to make room for the kit.

**A routine of the cell the library calls.** Each cell writes its own, and the kit's programs call it by name. When a cell does
not declare it, CrossArm says so and that call stays TODO.

The report of the cell gets a section "Standard library taken from its kit": the programs taken, with the TODO that are the
kit's, the routines that differ and those converted otherwise, the conflicts. `crossarm_summary.json` has them too (`"kit"`).

## A whole line at once (crossarm fleet)

```bash
crossarm fleet cell_a.zip cell_b.zip cell_c.zip -o line
crossarm fleet cell_*.zip --kit kit -o line                       # a kit you made or completed
crossarm fleet cell_*.zip --kit-from cell_b.zip --kit-module Pallet --map cell_a=cell_a_mapping.json
```

| Option | What it does |
|---|---|
| `-o FOLDER` | the fleet folder (default `crossarm_fleet` next to the first backup) |
| `--kit KIT` | a kit used as it is. Without it, one is made in `kit/` from the first backup |
| `--kit-from BACKUP` | the backup to make the kit from (with the `--map` of that cell if it has one) |
| `--kit-module NAME` | as for `kit` |
| `--map CELL=FILE` | a cell's mapping file (CELL: the name of the backup's folder or `.zip`). Never picked up by itself |
| `--karel`, `--task TASK` | as for `convert` and `kit` |

```
line/
  kit/                      the kit (not written when --kit names one)
  <cell>/                   each cell, exactly as `convert --kit` writes it
  fleet_report.html, .md    the fleet report
  crossarm_fleet.json       the same figures (schema_version 1)
  crossarm_log.txt          what the run said
```

A cell that cannot be converted is said in the report and the others go on (exit code 1).

### The fleet report

Counts only. For each cell and task:

- **Library**: the routines the same as the kit's, and those differing (named).
- **Programs**: those taken from the kit, and those converted otherwise in the cell (named).
- **Own code**: the modules the kit does not hold, and how much of their instructions is converted.
- **The TODO left, by cause**, in three parts: the cell's own code, the library's routines converted in the cell, and the kit's
  programs the cell takes (completed once, for every cell).
- **Conflicts** with the cell's mapping file.

A table across the cells lists each routine that differs, or is converted otherwise, and where.

**An example.** Three cells written for testing share a library of six system modules (the kit holds a seventh, the backup's
own `user.sys`, which has no routine). In the third cell, three routines of the library were changed. Without `--karel`:

| Cell | Programs | Library: same / differing | Taken from the kit / converted otherwise | Own code converted | TODO own code | TODO library in the cell | TODO in the kit's programs | Conflicts |
|---|---|---|---|---|---|---|---|---|
| A | 21 | 26 / 0 | 16 / 1 | 86.9 % of 23 | 3 | 1 | 6 | 0 |
| B | 20 | 26 / 0 | 16 / 1 | 84.6 % of 26 | 4 | 1 | 1 | 0 |
| C | 22 | 23 / 3 | 14 / 1 | 92.3 % of 26 | 2 | 1 | 7 | 0 |

- The kit has 26 routines and 7 TODO, completed once. Converted on its own, the library left 7 TODO in cell A, 2 in B and 8 in
  C; with the kit each cell leaves 1 (`StdRelease`, converted otherwise, see the limits).
- In cell C the report names the three routines that differ (`StdApproach`, `StdTwist`, `StdGripClose`), converted there.
- The numbers of the library's data are the same on the three cells (40 keys in common).

## Limits

- **The cell's coverage figure is the whole task's**: the percentage in a cell's own report counts the library's routines too.
  The share of the cell's own code is in the fleet report.
- **A FUNC of the cell that the library calls** stays TODO ("not in the backup"): the library can call a PROC the cell writes,
  not a FUNC.
- **A routine whose conversion depends on the body of a routine of the cell** (a parameter passed by reference and read back, for
  example) is converted otherwise in each cell, and said so.
- **A payload that depends on the tools the cell moves** (`GripLoad` of a load, `StdRelease` in the example) is converted with
  the cell: the library on its own moves one tool, the cell several.
- **Skeletons** are not called by a cell as long as the call's arguments cannot be passed to TP (a `loaddata` argument, for
  example): the call stays TODO in the cell.
- **A kit says nothing about the cell's own code**: it is converted, reported and commissioned as any cell
  ([your first cell](first_cell.md)).
- **Each cell is converted twice** with a kit: once to find which numbers it uses, then again with the kit.

## Reference

### The fingerprint

It says whether two routines are the same RAPID. It is taken from the **parsed** RAPID, not its text (`rapid-ast-1`).

- **Changes nothing**: spaces, line breaks, the case of names and keywords, comments, the order of the routines, where the
  routine sits in the file. A `LOCAL` routine or datum renamed the same way everywhere gives the same fingerprint; two `LOCAL`
  of the same name in two modules are two.
- **Changes the fingerprint**: the signature (parameters, types, modes, optional ones), any instruction or expression (a
  constant, an argument, a condition), and the library's data the routine reads or writes, by name with their declaration (the
  value of a `CONST` or `VAR`; the type only of a `PERS`, whose value is what the cell last saved, not code).

With another fingerprint scheme, the fingerprints are worked out again from the kit's `RAPID/` folder.

### crossarm_kit.json

`schema_version` 1. It holds:

- each routine's fingerprint and what became of it: `program` (written in full), `to_complete` (written with TODO lines),
  `skeleton` (not written by CrossArm), `at_calls` (a FUNC, or a
  routine that makes one move: converted where the cell calls it);
- the numbering of the library's data by name (`MODULE.name`). Data the library uses that the cell declares ("cell data") are
  listed as such and never counted as TODO;
- the routines of the cell the library calls (`cell_routines`);
- the room the library takes on the controller (`capacity`: registers, flags, string registers, position registers, frames,
  tools). A TODO that exists only for lack of room is counted apart.
