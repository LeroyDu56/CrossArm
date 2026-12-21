# Your first cell in one day

From an ABB backup to FANUC programs running in ROBOGUIDE, step by step, for an integrator who has a day to see
what CrossArm gives on a real cell. Each step says what you do, what you see and how long it typically takes.
The commands and outputs quoted come from one run of this guide, end to end, on an assembly cell of our test
corpus (three tasks, 33 programs, about 340 RAPID instructions), loaded and run on a ROBOGUIDE R-1000iA/80F.

**This is not plug-and-play.** At the end of the day you have programs that load, a list of what is left and
the moves tried at low speed in simulation. You do not have a cell ready for production: the points are
theoretical until they are touched up on the robot, the `!TODO` lines do nothing until someone writes them, and
the safety, payloads and I/O wiring are yours to set and validate, as on any robot swap.

The reference for every option is the [user guide](guide.md); this page links to it rather than repeating it.

- [The day at a glance](#the-day-at-a-glance)
- [1. Before you start](#1-before-you-start)
- [2. Convert](#2-convert)
- [3. Read the verdict and the path to workable](#3-read-the-verdict-and-the-path-to-workable)
- [4. Set the numbering and the I/O](#4-set-the-numbering-and-the-io)
- [5. Set the conditions and look at the TODO](#5-set-the-conditions-and-look-at-the-todo)
- [6. Load the pack in ROBOGUIDE](#6-load-the-pack-in-roboguide)
- [7. Dry run at low speed](#7-dry-run-at-low-speed)
- [8. Touch up the points](#8-touch-up-the-points)
- [9. Convert again, keeping the touch-ups](#9-convert-again-keeping-the-touch-ups)
- [On the real robot: what changes](#on-the-real-robot-what-changes)
- [What the day leaves for later](#what-the-day-leaves-for-later)

## The day at a glance

| Step | What you do | Machine time (measured here) | Your time (typical) |
|---|---|---|---|
| 1 | Gather the backups, open a ROBOGUIDE cell with the FANUC robot | | 30 min |
| 2 | Convert, with the commissioning pack | under 1 s (4 s for 100 programs) | 5 min |
| 3 | Read the verdict, the path to workable, what to do first | | 30 min |
| 4 | Edit the mapping file (I/O, registers), convert again | 1 s | 1 h |
| 5 | Write the conditions left to you, look at each TODO | | 1 to 2 h |
| 6 | Load the pack in the simulator | 24 s for 34 programs | 30 min |
| 7 | Run each program at low speed, note where it stops | 7 to 50 s a program | 2 to 3 h |
| 8 | Touch up the points that matter in simulation | seconds a point | 1 h |
| 9 | Convert again with `--keep-taught` | 1 s | 15 min |

The "your time" column is an order of magnitude for a cell of this size whose verdict is *workable*, not a
promise: a cell of several hundred programs, or a *not ready* verdict, takes longer, and the touch-up of every
point on the real robot is days of commissioning, not part of this day.

## 1. Before you start

What you need:
- `CrossArm.exe` from the [latest release](https://github.com/LeroyDu56/CrossArm/releases/latest) (or the
  `crossarm` command, Python 3.11 or later: [command line](guide.md#command-line)).
- The ABB backup: the RobotWare backup folder or its `.zip` (with `SYSPAR/EIO.cfg`, which gives the I/O types),
  or the RAPID modules alone.
- If you have it, the backup of the FANUC robot the programs will run on: CrossArm then leaves its frame,
  register and I/O numbers and its program names alone ([the FANUC robot in place](guide.md#the-fanuc-robot-in-place)).
- ROBOGUIDE with a cell of the FANUC robot model you will use, its virtual controller started, at the software
  version of the real robot if you can.

**What you see:** nothing yet. **Typical time:** 30 minutes, most of it creating the ROBOGUIDE cell.

## 2. Convert

**In the window:** choose the ABB backup (step 1), the FANUC backup (step 2, optional), tick
**Commissioning pack** next to **Convert**, then **Convert**. The result panel gives the verdict and what to look
at first ([the window](guide.md#the-window)).

**From a prompt**, the same:

```bash
CrossArm.exe convert ASSEMBLY_BACKUP --pack
```

**What you see** (per task: programs, TODO, the share converted, then the verdict):

```
ABB backup 'ASSEMBLY_BACKUP': 3 task(s)
I/O signal types from EIO.cfg (27 signals)
  T_ROB1: 30 programs, 31 TODO, 29 warnings, 87.2 % of 307 instructions converted
  T_ROB1: workable
  T_PLC: 2 programs, 2 TODO, 1 warnings, 90 % of 20 instructions converted
  T_PLC: workable
  T_HMI: 1 programs, 0 TODO, 1 warnings, 100 % of 9 instructions converted
  T_HMI: ready
Commissioning pack: ...\crossarm_ASSEMBLY_BACKUP\PACK (README.txt first: the order and what to set before running)
```

Everything is in a new `crossarm_<name>` folder next to the backup: one folder per task (its `.LS` programs,
`SETUP_FRAMES.LS`, `crossarm_report.html`, `crossarm_mapping.json`, `crossarm_points.json`), and `PACK/`, the
same programs ordered for a USB stick:

```
PACK/
  README.txt            one page: the verdict, the robot options needed, the loading order, what to set
  CHECKLIST_T_ROB1.html the commissioning checklist of each task, to tick in a browser or print
  1_SETUP/              SETUP_FRAMES.LS
  2_PROGRAMS/           the programs, one folder per task when there are several
```

With `--karel` a `1_KAREL/` folder comes first (the `.pc` CrossArm's KAREL programs compile to, or the `.kl`
with the `ktrans` command when FANUC ktrans is not installed), and the other folders move down by one. With
`--tp` each `.TP` lies beside its `.LS` ([binary .TP programs](guide.md#binary-tp-programs)).

**Typical time:** 5 minutes. The conversion itself took under a second here, 4 s for a backup of 100 programs.

## 3. Read the verdict and the path to workable

Open `crossarm_report.html` of the main task (or `README.txt` of the pack, which gives each task's verdict on its
first lines). The analysis at the top gives a decision by a fixed rule printed under it
([the analysis first](guide.md#the-analysis-first)):
- **ready**: every RAPID instruction converted;
- **workable**: at least 85 % converted and at most 3 blocking causes: planned work, not a rewrite;
- **not ready**: otherwise. The report then gives the **path to workable**: the fewest blocking causes to solve
  and the instructions to convert besides.

Under it, the 3 to 7 things to do first, each with the number of TODO it concerns and who acts (the FANUC
integrator, the ABB backup, a robot option). Here, for `T_ROB1`:

```
1. Set the 1 condition CrossArm could not convert
2. Rebuild the positions computed at run time
3. Redo the interrupts left TODO
...
7. Touch up the 150 points on the robot
```

**When to convert with `--karel`.** If the result says `N TODO would be converted with --karel`, or the path to
workable ends with *With --karel and the KAREL option R632, the conversion is workable*, convert again with
`--karel` (step 6 of the window): what TP cannot compute (poses, frames calibrated at run time, text files,
StopMove, ExitCycle...) is then written as calls to CrossArm's KAREL programs, and the robot needs the KAREL
option R632 ([KAREL programs](guide.md#karel-programs---karel)). On a calibration cell of our test corpus:

```
  files: 97 programs, 101 TODO, 129 warnings, 78.2 % of 630 instructions converted
  files: not ready. Path to workable: solve 3 of the 6 blocking causes (3 are allowed), ...
  files: 39 TODO would be converted with --karel (KAREL option R632)
```

and with `--karel`: 87.4 % converted, 67 TODO, still *not ready*, the path down to one blocking cause of one TODO.
`--karel` is not a switch to *workable*: it converts what KAREL can compute, and says what is left.

**Typical time:** 30 minutes, reading the report's "What to do first" and the causes of the TODO.

## 4. Set the numbering and the I/O

CrossArm numbers registers, flags, I/O, frames and program names in order of first use, around what the FANUC
backup already uses. To give your cell's own numbers, copy `crossarm_mapping.json` of the task (here
`T_ROB1/`) next to the backup as `my_mapping.json`, edit it and convert again with it ([the mapping file](guide.md#the-mapping-file)). Here, one output moved to the number the cell wires,
the glue flow's analog scale filled in (the FANUC counts for one RAPID unit: until then a `SetAO` stays TODO),
and a register moved:

```json
"digital_outputs": {"DO_GlueGun": 13, ...},
"analog_scales":   {"AO_GlueFlow": 409.5},
"registers":       {"nScrew": 50, ...}
```

```bash
CrossArm.exe convert ASSEMBLY_BACKUP --map my_mapping.json --pack
```

**What you see:** `T_ROB1: 30 programs, 29 TODO, ... 87.9 %`: the two `SetAO` lines are now `AO[1]=1843` and
`AO[1]=0`, the output is `DO[13]`, and every other number is the same as before (the two mapping files differ
in those three numbers only). A mapping file given back always gives the same numbers: edit it as often as you
need. For a backup of several tasks, each task has its own file, which says the task it was written for.

**The I/O on the FANUC side.** The checklist's "I/O to map" lists each FANUC signal and the RAPID signal it was
(with its `EIO.cfg` line): assign each one to its physical I/O on the controller (I/O screens: rack, slot,
start). Do the same in the ROBOGUIDE cell for the signals you want to simulate. **Group I/O (`GI[]`, `GO[]`) not
configured stop a program** on the line that uses them (here `INTP-207 Group I/O port access error`, see
step 7).

**Typical time:** 1 hour, most of it matching the I/O list with the cell's wiring.

## 5. Set the conditions and look at the TODO

**Conditions left to you.** An `IF`, `WHILE` or `TEST` whose condition TP cannot write keeps its blocks; the
condition alone is yours, in a flag CrossArm reserves, and a `JMP` skips the whole instruction until you replace
it. In this cell, a RAPID zone check:

```
   4:  !TODO l.62 IF NOT In_Zone(pWhere, ;
   5:  !Replace JMP by F[4]=(...) ;
   6:  JMP LBL[1] ;
   7:  IF (F[4]=ON) THEN ;
```

Replace line 6 by the test your cell makes (an input, a register, a DCS position check), `F[4]=(DI[9]=OFF)` for
instance. The report lists each one under "Conditions to set"; its flag is `CROSSARM.CONDITION.<ROUTINE>.L<line>`
in the mapping file ([what is converted](guide.md#what-is-converted)).

**The TODO.** Each `!TODO` line is the RAPID instruction as a remark, with its cause in the report. It does
nothing on the robot. Sort them before the dry run: those that change where the robot goes (positions computed
at run time, moves left TODO) matter now; messages and error logging can wait. In the report, the Integrator view
opens each program on its TODO, the RAPID beside the TP. A routine CrossArm cannot write, you can provide as a
FANUC program of your own (`external_routines`, [programs you provide](guide.md#programs-you-provide)).

**Typical time:** 1 to 2 hours for some thirty TODO; much more for a *not ready* cell.

## 6. Load the pack in ROBOGUIDE

Follow `README.txt` of the pack, in its order:
1. `1_KAREL/` (with `--karel` only): the `.pc` first, before the programs that call them.
2. `SETUP_FRAMES.LS`: it sets the user and tool frames. Run it once, before any other program.
3. Every program of `n_PROGRAMS/`, all of them before running any: a `CALL` to a program the robot does not have
   stops it (`INTP-222`).

Here they were copied by FTP to the virtual controller (its `MD:` device), in that order; ROBOGUIDE also
loads programs from its own menus.

**What you see:** here 34 programs loaded in 24 s by FTP, none refused; read back, none changed by the
controller; every `CALL` found its program. The calibration cell converted with `--karel` loaded the same way: 5
KAREL programs and 108 programs in 72 s. A program the controller refuses gives its error and line in the
controller's alarm log: send it with a [diagnostic report](guide.md#diagnostic-report-and-anonymized-copy).

**Typical time:** 30 minutes, the first time.

## 7. Dry run at low speed

Run `SETUP_FRAMES`, then each program, at a low override (we ran at 30 %), step by step the first time, and
watch where it stops. Set first what the other tasks or the cell would have set (registers, flags, inputs: the
checklist's "Registers, flags and timers" gives the RAPID initial values), and simulate the inputs the programs
wait for.

**What you see** here (one run per program, the entry programs of the main task):

| Program | Result | Why |
|---|---|---|
| `GO_HOME` | done, 11 s | |
| `STATION_2` | done, 15 s | the approach and the glue flow (`AO[1]`, step 4) run; the bead's moves are TODO (a speed set at run time) |
| `STATION_4` | done, 49 s | screwing |
| `STATION_5` | waiting in `GRIP`; with the inputs on, done in 13 s | a loop on the gripper's feedback inputs, as on the ABB: nobody closes the gripper in simulation until you set `DI[4]`, `DI[5]` |
| `STATION_1` | done, 7 s | but its pick moves are TODO (a position computed at run time): *done* is not *does the job* |
| `STATION_3` | stopped, `MOTN-017 Limit error (G:1, A:6)` | a point this robot does not reach with that posture: check reachability, change the posture or move the point |
| `MAIN` | stopped in `INIT_ROBOT`, `INTP-207 Group I/O port access error` | `GO[1]` not configured on the cell (step 4) |

Each stop is a line of your commissioning list: an I/O to configure, a point to move, a TODO to write. On
another robot model than the ABB's, axis-limit and reach stops are expected: CrossArm keeps the ABB's points and
postures ([what to expect](guide.md#what-to-expect)).

**Typical time:** 2 to 3 hours: running is quick, finding why it stopped is not.

## 8. Touch up the points

The points are the ABB's, carried over exactly, as theoretical points: CrossArm aims for a path within 10 mm of
the ABB's. Touch them up in their user frame and tool, as on any robot swap: jog the robot to where it should be
and record the point (SHIFT + TOUCHUP on the pendant). The checklist's "Points to touch up" lists each program's
points with their RAPID name and frames. In simulation, touch up the ones the dry run showed wrong; on the real
robot, all of them.

**What you see** here: `STATION_2` `P[2]` (the glue start), jogged 3 mm, -2 mm and +2 mm from its theoretical
value and recorded.

**Typical time:** in simulation, an hour for the points that matter; on the real robot, the larger part of
commissioning.

## 9. Convert again, keeping the touch-ups

When the ABB program changes, or a new CrossArm version converts more, convert again without losing the
touch-ups: give the robot's programs as they are now (its backup, a folder or a `.zip` of `.LS`, or `.TP`) and
the earlier CrossArm output folder ([converting again](guide.md#converting-again-keeping-the-touch-ups)):

```bash
CrossArm.exe convert ASSEMBLY_BACKUP --map my_mapping.json --keep-taught robot_programs --keep-taught crossarm_ASSEMBLY_BACKUP --pack
```

**What you see:**

```
  T_ROB1: taught positions: 1 kept, 1 theoretical, 148 not read
```

`P[2]` of `STATION_2` keeps its taught value; `P[1]`, in the same program and not touched up, stays theoretical;
the 148 others are *not read* because only `STATION_2` was given back here (give the whole robot backup). A point
whose ABB position or frames changed in the new backup is listed *touch up again*, with how far the touch-up was.
Keep the mapping file: given back, it gives the same numbers, so the new programs replace the old ones one for one.
Converting into the default folder writes `crossarm_<name>_2` beside the first one, and the report compares the
two conversions ([summaries and comparison](guide.md#summaries-and-comparison-with-the-previous-conversion)).

To see what the second conversion changes on the robot, program by program, compare the two output folders (or their
`PACK` folders):

```bash
CrossArm.exe diff crossarm_ASSEMBLY_BACKUP crossarm_ASSEMBLY_BACKUP_2
```

It lists the programs added, removed and changed (lines, TODO, positions), each number of the mapping that moved with
its two values, and the points moved or renumbered; the exit code is 0 when the two conversions are identical, 1 when
they differ ([comparing two conversions](guide.md#comparing-two-conversions-crossarm-diff)).

**Typical time:** 15 minutes.

## On the real robot: what changes

The steps are the same; these are the differences that matter.

- **Robot options.** `README.txt` lists those the programs need: R507 ASCII Upload to load `.LS` (without it,
  convert with `--tp` and load the `.TP` FANUC MakeTP makes), R632 KAREL with `--karel`, J624 Remote TCP for a
  stationary tool. MENU > STATUS > Version ID lists those the robot has.
- **Loading.** From the FILE menu, the USB stick as device (`UD1:` on the controller, `UT1:` on the pendant), in
  the README's order. The controller asks before replacing a program of the same name: give CrossArm the robot's backup
  (`--fanuc`) so that it never picks the names, frames or registers the robot already uses. Loading from a USB
  stick on a real controller was not timed.
- **SETUP_FRAMES** writes the user and tool frames it lists. On a robot already in use, check those numbers
  first; on a new cell, re-teach the user frames on the real fixtures rather than trust the ABB's values.
- **Payloads, safety and I/O are yours.** Payloads are set in MENU > SYSTEM > Motion (a program cannot set them;
  a wrong payload makes collision detection wrong). World zones and SafeMove become DCS, set up and validated by
  you: CrossArm converts no safety function. Every I/O is wired and assigned on the controller.
- **First runs** in T1, step by step, at low override, with the deadman: nothing in the simulator tells you about
  the real cell's obstacles, cables and fixtures. Every point is touched up.
- **Licence.** Programs run on a real robot are production use: they need a commercial licence
  ([LICENSING.md](../LICENSING.md)). Without one, every program starts with the remark
  `CrossArm EVALUATION copy`, and everything converts the same.

## What the day leaves for later

- The TODO that do not stop the dry run but matter in production: error handling, operator messages, interrupts
  (here: the interrupts left TODO, the error log lines).
- The blocking causes the report names, solved on the FANUC side.
- The points touched up on the real robot, the cycle time measured, the safety validated.
- The other cells of the line, when they share the library of this one: convert the library once and the cells with
  it ([migrating a fleet of cells](fleet.md)).
- Anything CrossArm got wrong: a [diagnostic report](guide.md#diagnostic-report-and-anonymized-copy), counts only,
  helps us convert more next time.
