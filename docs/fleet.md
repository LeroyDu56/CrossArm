# Migrating a fleet of cells

An industrial ABB cell is two things: the code of the cell (its paths, points, tools and work objects, the calls
that run its cycle) and, often, a standard library the integrator or the plant keeps the same from one cell to the
next (system modules: frame calibration, messages, loads, errors). The first converts well; most of what is left
to a person in such a cell sits in the library, or in the calls to its routines. Converting each cell on its own
does the same work again for every cell, and numbers the library's data differently in each.

CrossArm converts the library **once**, into a *kit*, and takes it as it is for every cell that uses it, with the
same register, flag, signal, frame and program numbers on every cell. Where a cell's copy of the library differs
from the kit, it says so and converts that routine with the cell: the kit is never applied in silence. A fleet
report counts, cell by cell, what is the library's and what is the cell's own.

Three commands, all on the command line (they have no window):

| Command | What it does |
|---|---|
| [`crossarm kit BACKUP`](#the-kit-crossarm-kit) | converts the standard library of one backup into a kit folder |
| [`crossarm convert BACKUP --kit KIT`](#converting-a-cell-with-the-kit-convert---kit) | converts a cell, taking the library from the kit |
| [`crossarm fleet BACKUP BACKUP...`](#a-whole-line-at-once-crossarm-fleet) | does both for every cell of a line, and writes the fleet report |

The example figures below are those of a synthetic line of three cells written for testing, which share one
library of six system modules and differ in their own code; in the third, three routines of the library are not
the same as in the other two.

## The kit (crossarm kit)

```bash
crossarm kit cell_a_backup.zip -o kit
```

The kit holds the library of the backup you give it. **What goes in is one narrow rule:**

- the system modules of the backup (its `SYSMOD` folder, or a module with the `SYSMODULE` attribute);
- and the modules you name with `--kit-module NAME` (repeatable): a module of the program that is part of the
  library;
- never everything. A module you name that moves to points the cell declares, or passes them on, is **refused**
  with a message: it is the cell's code, not a library.

The library is converted without the cell's modules, **every routine of it, called or not**, so that what is
written does not depend on which routines the cell it was taken from happens to call. The kit folder:

```
kit/
  README.txt            what the kit holds and why: modules (and those refused), routines, TODO, numbering, capacity
  crossarm_kit.json     the routines with the fingerprint of each, the numbering, the routines of the cell it calls
  PROGRAMS/             the programs CrossArm wrote in full (and CA_TEXT, which it adds itself)
  TO_COMPLETE/          the programs that still have TODO lines, and a skeleton for each routine CrossArm does not write
  KAREL/                with --karel: CrossArm's KAREL programs the library's programs call
  RAPID/                the library's modules as read: the fingerprints are of these
  crossarm_report.html  the conversion report of the library
```

`crossarm_kit.json` (`schema_version` 1) names, for each routine of the library:

- its **fingerprint** and what became of it (`program`: written in full; `to_complete`: written with TODO lines;
  `skeleton`: not written by CrossArm; `at_calls`: a FUNC, converted where the cell calls it);
- the **numbering** of the library's data by name (`MODULE.name`): the number each got in
  [`crossarm_mapping.json`](guide.md#the-mapping-file)'s tables. Data the library uses that the cell declares
  ("cell data") are listed as such and never counted as TODO;
- the **routines of the cell the library calls** (`cell_routines`): a routine each cell writes in its own way,
  called by its name from the library. The kit's programs call it as any program; the kit never writes it, and a
  cell that declares none is told;
- the room the library takes on the controller (`capacity`: registers, flags, string registers, position
  registers, frames, tools). A TODO that exists only for lack of room is counted apart.

### The fingerprint

The fingerprint of a routine is taken from its **parsed** RAPID, not its text (`rapid-ast-1`):

- **Not in it:** spaces, line breaks, the case of names and keywords, comments, the order of the routines in their
  module, where the routine sits in the file. A `LOCAL` routine or datum renamed the same way everywhere gives the
  same fingerprint; two `LOCAL` of the same name in two modules are two.
- **In it:** the signature (parameters, types, modes, optional ones), every instruction and expression (a constant
  changed, an argument added, a condition inverted, an instruction more all give another fingerprint), and the
  library's data the routine reads or writes, by name with their declaration (the value of a `CONST` or `VAR`; the
  type only of a `PERS`, whose value is what the cell last saved, not code).

## Completing the kit once

Open `README.txt` of the kit: it lists, in counts and by routine, the TODO that are left. The programs in
`TO_COMPLETE/` are written by CrossArm with those lines marked, and a skeleton for each routine it cannot write
(its name, its arguments, what the RAPID does, as remarks). Complete them **once**, in the kit, on the FANUC side,
as for any [program you provide](guide.md#programs-you-provide). Every cell converted with the kit then takes the
completed file.

**Complete in the kit only what does not depend on the cell.** A cell takes the kit's file as it is, completed or
not: if a line you wrote depends on one cell's tools, frames or signals, every cell would take it. What depends on a
cell belongs to that cell's own programs.

## Converting a cell with the kit (convert --kit)

```bash
crossarm convert cell_b_backup.zip --kit kit            # the kit's folder, or its crossarm_kit.json
crossarm convert cell_b_backup.zip --kit kit --map cell_b_mapping.json
```

CrossArm converts the cell, then compares it with the kit:

- **Numbers.** The library's data get the kit's numbers, so that they are the same on every cell. Only the data the
  cell uses are given the kit's numbers; the numbers of library data the cell does not use stay free for its own.
- **Programs.** A routine of the library is **taken from the kit** when its RAPID is the kit's (same fingerprint)
  **and** the cell converts it into the very program the kit holds (same digest). The kit's file is then written as
  it is, completed by hand or not, and its TODO are the kit's, not the cell's.
- **Otherwise it is said, and the routine is converted with the cell:** the RAPID is not the kit's (`differs from the
  kit`: the routine is named); or the RAPID is the kit's but the cell converts it into another program (a number the
  cell gives otherwise, a tool of the cell the routine depends on: the first line that differs is quoted); or the
  kit has no program of it (a skeleton), or its file is missing or unreadable. A kit made with another `--karel`
  setting, by another CrossArm version or with another fingerprint scheme is said at once (with another scheme the
  fingerprints are worked out again from the kit's `RAPID/` folder). The cell's report and
  `crossarm_summary.json` ("kit") say each of these.
- **Priority of the cell's mapping file.** A [`crossarm_mapping.json`](guide.md#the-mapping-file) you give keeps the
  numbers it gives. Given back with `--kit`, it gives the same numbers as without. If it numbers a key of the
  library otherwise than the kit, or a number the kit took belongs to another key of the cell, that is a *conflict*:
  said (a warning, the report, the log) and the cell's number kept. The cell is never renumbered to make room for
  the kit.
- **A routine of the cell the library calls** (`cell_routines`) that the cell does not declare is said on the
  library routine that calls it; that call stays TODO.

The report of the cell gets a section "Standard library taken from its kit": the programs taken, with the TODO that
are the kit's, the routines that differ and those converted otherwise, the conflicts.

## A whole line at once (crossarm fleet)

```bash
crossarm fleet cell_a.zip cell_b.zip cell_c.zip -o line
crossarm fleet cell_*.zip --kit kit -o line                       # a kit you made or completed
crossarm fleet cell_*.zip --kit-from cell_b.zip --kit-module Pallet --map cell_a=cell_a_mapping.json
```

Options: `-o` the fleet folder (default `crossarm_fleet` next to the first backup); `--kit KIT` a kit used as it
is, otherwise one is made once in `kit/` from the first backup, or `--kit-from BACKUP` (with the `--map` of that
cell if it has one); `--kit-module NAME` as for `kit`; `--map CELL=FILE` a cell's mapping file (CELL: the backup's
folder or `.zip` name; given explicitly, never picked up by itself); `--karel` as for `convert`; `--task TASK` for
backups of several tasks. A cell that cannot be converted is said in the report and the others go on (exit code 1).

```
line/
  kit/                      the kit (not written when --kit names one)
  <cell>/                   each cell, exactly as `convert --kit` writes it
  fleet_report.html, .md    the fleet report
  crossarm_fleet.json       the same figures (schema_version 1)
  crossarm_log.txt          what the run said
```

### The fleet report

Counts only. For each cell and task:

- the library's routines **the same as the kit's** and those **differing** (named);
- the programs **taken from the kit** and those **converted otherwise** in the cell (named);
- **own code**: the cell's own modules, which means every module the kit does not hold, and how much of their
  instructions is converted (counted as the coverage published in the [validation](validation.md) is);
- the TODO left, by cause, in three parts: the cell's own code, the library's routines converted in the cell, and
  the kit's programs the cell takes (completed once, for every cell);
- the numbering conflicts with the cell's mapping file.

A table across the cells lists each routine of the library that differs, or is converted otherwise, in some cell and
where. The synthetic line, without `--karel`:

| Cell | Programs | Library: same / differing | Taken from the kit / converted otherwise | Own code converted | TODO own code | TODO library in the cell | TODO in the kit's programs | Conflicts |
|---|---|---|---|---|---|---|---|---|
| A | 21 | 26 / 0 | 16 / 1 | 86.9 % of 23 | 3 | 1 | 6 | 0 |
| B | 20 | 26 / 0 | 16 / 1 | 84.6 % of 26 | 4 | 1 | 1 | 0 |
| C | 22 | 23 / 3 | 14 / 1 | 92.3 % of 26 | 2 | 1 | 7 | 0 |

The kit has 26 routines and 7 TODO, completed once. Converted on its own, the library left 7 TODO in cell A, 2 in
B and 8 in C; with the kit each cell leaves 1 (`StdRelease`, converted otherwise, see the limits). In cell C the
report names the three routines that differ (`StdApproach`, `StdTwist`, `StdGripClose`), converted there. The
numbers of the library's data are the same on the three cells (40 keys in common).

## Limits

- **Command line only.** `kit` and `fleet` have no window; `CrossArm.exe kit ...` and `CrossArm.exe fleet ...` run
  without opening it.
- **Two conversions per cell.** `convert --kit` converts the cell once to find which numbers it uses, then again with
  the kit: a fleet converts each cell twice.
- **The cell's coverage figure is the whole task's.** The percentage in a cell's own report counts the library's
  routines too; the share of the cell's own code is in the fleet report.
- **A FUNC of the cell that the library calls** stays TODO ("not in the backup"): the library can call a PROC the
  cell writes, not a FUNC.
- **A routine whose conversion depends on the body of a routine of the cell** (a parameter passed by reference and
  read back, for example) is converted otherwise in each cell, and said so.
- **A payload that depends on the tools the cell moves** (`GripLoad` of a load, `StdRelease` in the example) is
  converted with the cell: the library on its own moves one tool, the cell several.
- **Skeletons** are not called by a cell as long as the call's arguments cannot be passed to TP (a `loaddata`
  argument, for example): the call stays TODO in the cell.
- **A kit says nothing about the cell's own code**; it is converted, reported and commissioned as any cell
  ([your first cell](first_cell.md)).
