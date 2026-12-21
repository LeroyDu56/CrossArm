# CrossArm user guide

How to use CrossArm: start with the [quick start](#quick-start) and [what to expect](#what-to-expect); the
reference below it is there to look things up, not to read in one go. What CrossArm is, in one screen: the
[README](../README.md). How each figure and each choice was checked: [validation.md](validation.md).

**Start here**
- [Quick start](#quick-start)
- [Your first cell in one day](first_cell.md): the whole way, from the ABB backup to the
  programs run in ROBOGUIDE, step by step
- [Migrating a fleet of cells](fleet.md): one standard library converted once, taken by every cell that uses it
- [What to expect](#what-to-expect)
- [Upgrading to 1.17](#upgrading-to-117)
- [Upgrading to 1.16](#upgrading-to-116)
- [Upgrading to 1.15](#upgrading-to-115)
- [Upgrading to 1.14](#upgrading-to-114)
- [Upgrading to 1.13](#upgrading-to-113)
- [Upgrading to 1.12](#upgrading-to-112)
- [Upgrading to 1.10](#upgrading-to-110)

**Reference**
- [Input: what CrossArm reads](#input-what-crossarm-reads)
- [The window](#the-window)
- [Command line](#command-line):
  [commissioning pack](#commissioning-pack---pack),
  [comparing two conversions](#comparing-two-conversions-crossarm-diff),
  [a fleet of cells](#a-fleet-of-cells-kit-convert---kit-fleet),
  [binary .TP programs](#binary-tp-programs),
  [converting again, keeping the touch-ups](#converting-again-keeping-the-touch-ups),
  [KAREL programs](#karel-programs---karel)
- [What is converted](#what-is-converted):
  [frames and points the programs compute](#frames-and-points-the-programs-compute)
- [Reading the report](#reading-the-report):
  [the analysis first](#the-analysis-first),
  [summaries and comparison](#summaries-and-comparison-with-the-previous-conversion)
- [Numbering: mapping file and target robot](#numbering-mapping-file-and-target-robot):
  [the mapping file](#the-mapping-file),
  [programs you provide](#programs-you-provide),
  [the FANUC robot in place](#the-fanuc-robot-in-place)
- [The tool on the flange](#the-tool-on-the-flange)
- [Speeds and zones](#speeds-and-zones)

**Questions**
- [FAQ](#faq)
- [Roadmap](#roadmap)
- [How it works inside](#how-it-works-inside)

## Quick start

1. **Get it.** Download `CrossArm.exe` from the
   [latest release](https://github.com/LeroyDu56/CrossArm/releases/latest) (Windows, nothing to install; on
   first launch SmartScreen may ask **More info → Run anyway**). With Python 3.11 or later, `pip install -e .` in a
   clone of the repository gives the same `crossarm` command ([command line](#command-line)).
2. **Convert.** In the window, choose the ABB backup (folder, `.zip` or RAPID modules) and, if you have it, the
   backup of the FANUC robot the programs will run on, then **Convert** ([the window](#the-window)). From a
   prompt, the same thing:

   ```bash
   CrossArm.exe convert abb_backup.zip --fanuc fanuc_backup/
   ```

   Everything is written to a new `crossarm_<name>` folder next to the backup
   ([what CrossArm writes](#input-what-crossarm-reads)).
3. **Read the report.** Open `crossarm_report.html`: the line at the top gives the decision (ready, workable or
   not ready) and the figures, then what to do first and who acts; each `!TODO` gives its cause
   ([reading the report](#reading-the-report)).
4. **Commission.** Load the `.LS` programs in ROBOGUIDE (or on the controller), run `SETUP_FRAMES` once, set
   the payloads, check reachability, work through every `!TODO` and touch up the points
   ([what to expect](#what-to-expect)).
5. **Next time.** Give back the edited `crossarm_mapping.json` to keep your numbers
   ([the mapping file](#the-mapping-file)), and the robot's programs with `--keep-taught` to keep the
   touch-ups ([converting again](#converting-again-keeping-the-touch-ups)).

The whole way, step by step, with what you see and how long it takes:
[your first cell in one day](first_cell.md).

Without a licence, every program starts with the remark `CrossArm EVALUATION copy`. Free for evaluation and
other non-production use; production use needs a commercial licence: enzoleroy56@gmail.com
([how to get one](../LICENSING.md#from-evaluation-to-a-commercial-licence)).

## What to expect

**About 65 % of the instructions, on real programs.** On public open-source RAPID programs of widely
mixed quality, CrossArm converts about 65 % of the instructions, from about 15 % to all of them
depending on the program; programs built around files, sockets, operator dialogs or error handlers
convert least. On our own test corpus, written for testing, it converts 87 % to 93 %: that figure is
higher because we wrote the programs. Both figures are without `--karel` and without programs you provide
(`external_routines`), which convert a few TODO more in programs that write text files or compute poses at
run time. Converted means written in TP and loaded by the controller
without an error, not validated on a robot ([why not 100 %](#why-not-100-)). A program converted again by a
newer version can have more TODO than before: since 1.12, the blocks of an `IF`, `WHILE` or `TEST` whose
condition TP cannot write are converted instead of lost in one TODO, and what they hold that TP cannot write
shows as TODO of its own.

**The output is a starting point for commissioning, not a program to run blind.** Load the `.LS`
files in ROBOGUIDE or on the controller, set the payloads, check reachability, and work through
every `!TODO`.

**The points are theoretical, to be touched up on the robot.** They are the ABB's, carried over
exactly, but the FANUC robot is not where the ABB was, its tool is on another flange, and the cell
was never exact to the millimetre: every point is re-taught at commissioning, as on any robot swap.
What CrossArm sets out to do is give a program that goes where the ABB went, closely enough to be
touched up rather than rewritten: **within 10 mm of the ABB's path**, the way it moves included.
Measured, it stays within 4 mm.

**Limits:**
- Another robot model may need another posture, or may not reach a point at all: check reachability
  in ROBOGUIDE.
- An ABB tool goes on a FANUC robot through an adapter plate, which decides which way round the tool
  sits. CrossArm puts the tool's guide pin where it was on the ABB; `"tool_pin": "+x"` turns the
  tools for the ISO 9409-1 hole ([the tool on the flange](#the-tool-on-the-flange)).
- Speeds and zones are measured per FANUC series: M-20iD (and ARC Mate 120iD), R-2000iC and
  R-1000iA. For another robot CrossArm uses the M-20iD's and says so
  ([speeds and zones](#speeds-and-zones)).

How each figure was measured: [validation.md](validation.md).

## Upgrading to 1.17

A mapping file written by an earlier version is read as before (no key is removed or redefined; `point_registers`
gains entries), and the command line keeps its options. These changes make a program converted again with 1.17
differ:

- **A work object's `ufmec` is not read when its `ufprog` is TRUE**, as RobotWare does (measured on RobotStudio: an
  empty name, the robot's own unit and an unknown name move alike). A work object the robot holds that names a unit
  converts as a Remote TCP move with a stationary tool instead of stopping at a TODO, and a fixed one that names a
  unit is no longer taken for a moving one. *What to do:* nothing; read the report's J624 action if it appears.
- **`GetDataVal` then `SetDataVal` of the same name** (a loop over the tools setting their load, for example)
  changes only the fields set in between: the other fields of every tool stay known, so the frames computed from them
  are no longer left TODO.
- **`RelTool()` of a point known at conversion time, displaced or turned about one axis by a value known at run
  time only** (a `FOR` counter, a `VAR num`, `\Rz:=nAngle`) is written `PR[m]=P[k]`, the displacement and the turn in
  `PR[m]`'s components, then `L P[k] ... Tool_Offset,PR[m]`. Turns about more than one axis at run time stay TODO.
  Measured on ROBOGUIDE: the flange within 0.001 mm and 0.000 degree of RAPID's, turns of -105 to 210 degrees
  ([validation](validation.md#57-ufmec-reltool-and-poses-worked-out-at-run-time-run)).
- **A pose parameter, optional or not, is passed in a position register of its own**, as a point is, and a work
  object's `oframe` set from one is loaded into its user frame (a rotated one by `CA_POSEMULT` with `--karel`). A
  routine that changes its pose parameter is still left out. The register is a `point_registers` entry
  (`ROUTINE.NAME`). *What to do:* position registers a backup used without a mapping file may be numbered
  differently; a mapping file given back gives the same numbers, so give back the one of the first conversion
  (`crossarm diff` lists what moved).
- **A tool a FUNC builds from a base tool whose load changes at run time** says why it is not known (the TODO showed
  an internal value).

New, nothing to do for what you have: **[`crossarm kit`, `convert --kit` and `crossarm fleet`](fleet.md)** convert a
standard library shared by several cells once, take it for each cell with the same numbers, and count the fleet.
`crossarm_summary.json` gains a `"kit"` key when a kit is used. The diagnostic stays schema 4.

## Upgrading to 1.16

A mapping file written by an earlier version is read as before (no key is added, removed or redefined), and the
command line keeps its options. No conversion changed: a program converted again with 1.16 comes out as with 1.15.
What 1.16 adds:

- **`convert --pack`** (the **Commissioning pack** box of the window) writes a `PACK` folder next to the
  programs: the programs in the order the robot loads them, with a one-page `README.txt` and the commissioning
  checklist as a page of its own ([commissioning pack](#commissioning-pack---pack)). Without it the output is
  unchanged.
- **`crossarm diff OLD NEW`** compares two conversions program by program
  ([comparing two conversions](#comparing-two-conversions-crossarm-diff)); the report's "Since the previous
  conversion" now lists the programs changed.
- **`convert` prints each task's verdict** (ready, workable, not ready) and, when it is not workable, the path to
  workable, as the window does.
- **`--keep-taught`:** the programs of a task folder of an earlier output of several tasks, or of a commissioning
  pack, given on their own, are no longer taken for the robot's programs (given before the robot's, their
  theoretical points hid the touch-ups). *What to do:* nothing, unless you gave such a folder first to get the
  touch-ups back: give the robot's programs, as before.
- **The window:** the **Commissioning pack** box next to **Convert**, and the text of the licence dialog, which
  now points to [the way from the evaluation copy to a commercial licence](../LICENSING.md#from-evaluation-to-a-commercial-licence).
- The count in "N RAPID files differ" now agrees in the singular ("1 RAPID file differs").

## Upgrading to 1.15

A mapping file written by an earlier version is read as before (no key is added, removed or redefined), and the
command line keeps its options. These changes make a program converted again with 1.15 differ:

- **`TPWrite` showing a value.** A value known at conversion time (a `CONST`, data no program changes) is
  written into the `MESSAGE` text as RAPID writes it (`TPWrite "Limit " \Num:=nLimit;` with `CONST num
  nLimit:=250`: `MESSAGE[Limit 250]`); a value read from a point, a frame or a tool is not (commissioning touches
  them up: the text would keep the old value). With `--karel`, a value known at run time only (`\Num`, `\Dnum`,
  `\Bool`, `\Pos`, `NumToStr`, `ValToStr`, a text register) is written on the USER screen by CrossArm's new
  KAREL program `CA_TPWRITE` ([KAREL programs](#karel-programs---karel)), numbers as RAPID writes them, and a
  fixed text longer than the 24 characters `MESSAGE` takes too. Without `--karel` the text is shown and the value
  left out, with a warning that now says `--karel` converts it; `"tpwrite_values"` keeps its two values (`"text"`,
  `"todo"`). *What to do:* with `--karel`, load `ca_tpwrite.pc` with the other KAREL programs, before the `.LS`
  (a real robot needs the KAREL option, R632); the registers it works numbers and texts out in are the
  `CROSSARM.CALC<n>` and `CROSSARM.TEXT<n>` registers CrossArm already reserves.
- **Remarks are 32 characters at most**, the length the controller keeps of a remark line: a longer one was cut
  by the controller when it loaded the program (the remark of `WaitRob \ZeroSpeed` lost its last word). CrossArm
  now writes every remark within that length, as it did for TODO lines.
- **A point exactly on J6 = 180 moved to with a tool (or work object) kept in a bank register**, past the
  controller's count of frames, gets turn 1 in its `CONFIG`, as with a tool selected by its own number. It got
  turn 0, and the controller refused the move (MOTN-018). Only for a tool no program changes.
- **The system named in `crossarm_log.txt`, `crossarm_error.txt` and the diagnostic** (Windows and its release)
  is read from Windows directly, in the same words: no WMI query runs alongside the conversion any more.

## Upgrading to 1.14

A mapping file written by an earlier version is read as before (keys are only added), and the command line keeps
its options. These changes make a program converted again with 1.14 differ:

- **`StopMove` / `StartMove` and `ExitCycle` convert with `--karel`**, through CrossArm's KAREL programs
  `CA_STOPMOVE` and `CA_EXITCYCLE` ([KAREL programs](#karel-programs---karel)); a real robot needs the KAREL option
  (R632). Without `--karel` they stay TODO, now under "motion without a TP equivalent" (`StopMove` / `StartMove`
  were under "routine call with arguments"), and the analysis says what `--karel` would make of the decision.
  *What to do:* load the two `.pc` with the other KAREL programs, before the `.LS`; pin `CROSSARM.STOPPED` and
  `CROSSARM.STOPMOVE.<INTERRUPT>` (in `flags`) to numbers your cell keeps free.
- **`WaitRob \InPos` (or `\ZeroSpeed`) after a move through a zone, a call or a branch is a zero incremental FINE
  move**: `PR[k]=LPOS`, `PR[k]=PR[k]-PR[k]`, `L PR[k] 100mm/sec FINE INC`. The robot ends the move before on its
  point and stops there before the next line runs, as RAPID waits for. `CROSSARM.STANDSTILL` (in
  `point_registers`) is that register. In a TRAP it stays TODO.
- **A routine given a tool by reference (`INOUT tooldata`) that sets its tframe is passed the tool's number** and
  writes the robot's tool frame (`PR[k]=UTOOL[AR[1]]`, the parts it sets, `UTOOL[AR[1]]=PR[k]`); a `bool` passed by
  reference that it sets is read back into the caller's flag. *What to do:* a program of your own calling such a
  routine passes the tool's number.
- **A FUNC giving a text known at run time only is a TP program** writing its text in a string register
  (`SR[AR[n]]`), called just before the line (`CALL F(args,k)`). The mapping file names its result registers
  `<PROGRAM>.<FUNC>.result` in `string_registers`.
- **New causes.** World zones (`WZBoxDef`, `WZLimSup`, `WZDOSet`...) are TODO under "world zone or safety
  function: set up in DCS on the FANUC" (before: "RAPID instruction without a TP equivalent"), each listed in the
  checklist group "Safety and world zones (DCS)": CrossArm converts no safety function, set each zone up again in
  DCS and validate it on the robot. A module that `Load` / `StartLoad` name and the input does not hold, or whose
  file is named at run time, is TODO under "module loaded at run time, not in the input" (before: "routine or data
  not in the backup" or "value not known at conversion time"): add the files the analysis lists to the input and
  convert again. `SyncMoveOn` and the other instructions of coordinated robots are under "motion without a TP
  equivalent", `WaitSyncTask` / `WaitTestAndSet` under "RAPID instruction without a TP equivalent" (before:
  "routine call with arguments"). *What to do:* a filter or a script reading the causes by name sees these.
- **The analysis says what stands between "not ready" and workable** ("Path to workable", under the decision);
  the rule is unchanged. `crossarm_summary.json` gains `causes_to_workable`, `instructions_to_workable` and
  `verdict_with_karel`; the diagnostic is [schema 4](diagnostic.md#schema).
- **The number of TODO can go up**: routines once left out (a `bool` they set passed by reference, a tool they
  calibrate) are converted now and show their own TODO.

## Upgrading to 1.13

A mapping file written by an earlier version is read as before (keys are only added), and the command line keeps
its options. These changes make a program converted again with 1.13 differ:

- **A routine with optional `num`, `bool` or `string` parameters is written, each optional parameter passed as two
  arguments**: 1 / 0 whether the call gives it, then its value (0, or '' for a text, when it does not):
  `Station 3\Speed:=200;` is `CALL STATION(3,1,200)`, `Station 4;` is `CALL STATION(4,0,0)`. *What to do:* a
  program of your own that calls such a routine passes two arguments per optional parameter, in that order.
- **A `FOR` whose bound is a calculation is converted**: the bound worked out before the loop in a register of its
  own (`CROSSARM.FOR.<ROUTINE>.L<line>.FROM|TO` in `registers`, added), the end copied there when the loop's body
  can change it (TP reads the end again at each turn, RAPID once). A bound TP cannot work out is left to you, as a
  condition is since 1.12: the loop does not turn until you replace the `JMP` before it (`CROSSARM.CONDITION.<ROUTINE>.L<line>`,
  "Conditions to set" in the report). *What to do:* pin the new registers to numbers your cell keeps free.
- **`Load`, `StartLoad`, `WaitLoad`, `UnLoad` and `EraseModule` of a module the backup holds are a remark** with
  a warning, no longer a TODO: the module's programs are converted with the others and are on the controller.
- **A tool or work object set at run time that no move selects and no program reads is a remark** with a warning
  ("nothing written on the FANUC"), no longer a TODO. One read anywhere (an expression, an argument,
  `GetDataVal`) is as before; one another frame of the moves is computed from is kept on the robot, numbered where
  it is first read.
- **A stationary tool with a work object the robot holds is converted to the FANUC Remote TCP**: the controller
  needs the Remote TCP option (J624). The mapping file lists the stationary tool under `uframes` and the work object
  under `utools`; a file written by 1.12 that numbered them the other way keeps those numbers reserved, unused.
  *What to do:* check the option on the robot (the analysis and the checklist say so), teach the user frame on the
  stationary tool's TCP and the tool frame on the part the robot holds.
- **The number of TODO can go up**: routines once left out (optional parameters) and loops once one TODO are
  converted now, and what they hold that TP cannot write shows as TODO of its own.

## Upgrading to 1.12

A mapping file written by an earlier version is read as before (keys are only added), and the command line keeps
its options. One change makes a program converted again with 1.12 differ:

- **An `IF`, `ELSEIF`, `WHILE` or `TEST` whose condition TP cannot write keeps its blocks.** Up to 1.11 the whole
  instruction was one `!TODO` remark, its blocks with it: the moves, calls and waits inside were lost. 1.12 writes
  the blocks and leaves only the condition to you, in a flag CrossArm reserves (a register for a `TEST`), named
  `CROSSARM.CONDITION.<ROUTINE>.L<line>` in the mapping file. A `JMP LBL[n]` before the instruction skips all of
  it: **nothing of it runs until you replace that jump** with the line setting the flag, as the remark above it
  says (`!Replace JMP by F[1]=(...)`): no branch, not the `ELSE`, and a `WHILE` does not turn, as when it was a
  remark. *What to do:* for each item of "Conditions to set" in the report, write the test your cell makes (an
  input, a register: `F[1]=(DI[3]=ON)`) in place of the `JMP`.
- **The number of TODO can go up.** The blocks once inside one TODO are converted now, and what they hold that TP
  cannot write shows as TODO of its own: more instructions convert, and the report can list more TODO than before.

## Upgrading to 1.10

A mapping file written by an earlier version is read as before, and the command line keeps its options. Two
changes can make a program converted again with 1.10 differ from the one converted before; look for them before
replacing programs already commissioned:

- **Data of a routine with the name of module data get their own register.** Since 1.0, a num or bool of a
  routine with the name of module data, or of data of a routine it calls (or that calls it), shared that data's
  `R[]` / `F[]`, so either changed the other without warning. 1.10 gives it its own, named `ROUTINE.name` in
  the mapping file (keys are only added). *What to do:* convert again, look for the new `ROUTINE.name` keys in
  `crossarm_mapping.json` and give them your cell's numbers if it has its own; a key naming the data by its
  RAPID name keeps pinning the module data, as before.
- **The end of an ERROR handler stops the program (`ABORT`), as in RAPID.** So does a `RAISE` in a routine
  without a handler. Before 1.10, the end of a wait's timeout handler ended the routine (`END`) and the caller
  went on, which the ABB never did. *What to do:* nothing for the program to behave as on the ABB; if a program
  converted by an earlier version was commissioned around the old behaviour, check its handlers before
  replacing it. The checklist of the report has an item for the ERROR handlers converted in part.

Also new in 1.10, nothing to do: FUNCs of the backup known only at run time become TP programs of their own,
the errors the program raises itself are converted, and `CrossArm.exe` runs the command line too
([CHANGELOG](../CHANGELOG.md)).

## Input: what CrossArm reads

An ABB RobotWare 6 or 7 backup (folder or `.zip`), or loose RAPID modules (`.mod`, `.modx`, `.sys`,
`.sysx`, `.prg`). CrossArm recognises the backup layout:
- each robot task (`T_ROB1`, `T_ROB2`...) becomes its own folder of programs;
- all tasks run on one controller, so they share its registers, flags, I/O and program names: two
  tasks never get the same number for different data, and a second `MAIN` is written `MAIN_2`;
- system modules are used as data, and `EIO.cfg` gives the I/O types;
- licences, binaries and other files are ignored.

Loose modules are one task, unless modules of the same name come from several folders (a folder per
robot task, or several versions of a program side by side): RAPID loads one module of a name per task,
so each of those folders is then converted as a task of its own, in a folder of the same name, and the
modules directly above go into each. Within a task, a routine name two modules declare (`LOCAL PROC`)
is converted once, from the first module, and the report says so for the other.

Optionally, the backup of the FANUC robot the programs will run on (folder, `.zip` or `.LS` files):
see [target robot](#the-fanuc-robot-in-place).

Everything is written to a new `crossarm_<name>` folder next to the input, a previous one never
overwritten:
- the `.LS` programs, one per routine;
- `SETUP_FRAMES.LS`: run once on the robot, it sets every tool and user frame of the report, so none
  has to be typed in on the pendant;
- the report, `crossarm_report.html` (and `.md`): see [reading the report](#reading-the-report);
- `crossarm_report_summary.md`, the report on one page, and `crossarm_summary.json`, its figures in machine
  form, read by the next conversion to compare ([summaries and comparison](#summaries-and-comparison-with-the-previous-conversion));
- `crossarm_mapping.json`, the numbering used, to edit and give back;
- `crossarm_log.txt`;
- `crossarm_points.json`, every point written and the RAPID it came from, so that a later conversion keeps
  the touch-ups made on the robot ([converting again](#converting-again-keeping-the-touch-ups));
- when asked for, a `TP` folder of binary `.TP` programs ([binary .TP programs](#binary-tp-programs));
- with `--karel`, a `KAREL` folder of CrossArm's KAREL programs the `.LS` call
  ([KAREL programs](#karel-programs---karel)).

Everything runs locally: no file leaves the computer.

## The window

`CrossArm.exe` walks through six steps, and each one says what it found before anything is
converted:

1. **ABB program to convert**: a backup folder, a `.zip` or RAPID files. CrossArm reports the robot
   tasks, the number of modules and whether `EIO.cfg` gave the I/O types.
2. **FANUC robot it will run on** (optional, recommended): its backup, so the frames, registers, I/O
   and program names already used on that robot are left alone.
3. **Your numbering** (optional): a `crossarm_mapping.json` from a previous run, edited with your
   cell's numbers. For a backup of several tasks, the step names the task the file was written for
   (`(task T_ROB1)`).
4. **Binary .TP programs** (optional), for a robot without the ASCII Upload option: the ROBOGUIDE
   robot folder (`...\Robot_1`) of a robot like yours, or a `robot.ini` made by FANUC Setrobot,
   checked as soon as it is chosen ([binary .TP programs](#binary-tp-programs)).
5. **Positions touched up** (optional), the positions touched up on the robot, when converting again a program already
   commissioned: **Robot programs...** (a folder of the robot's programs, or its backup), **Files or
   .zip...** (`.LS`, `.TP` or a `.zip`) and **Earlier output...** (the CrossArm output folder those programs
   were converted into, for its `crossarm_points.json`; a mapping file chosen in step 3 is looked beside
   too). The step says at once what it found: the programs read, the `.TP` to decode (with the robot of
   step 4), the points of the earlier conversion. **Clear** empties it
   ([converting again](#converting-again-keeping-the-touch-ups)).
6. **KAREL programs** (optional): **Use KAREL programs** converts with `--karel`, for what TP cannot
   compute ([KAREL programs](#karel-programs---karel)). Without it, the result says how many TODO it would
   convert.

On a small screen the steps scroll, and **Convert** stays at the bottom. Then **Convert**. The result
gives the decision of the [analysis](#the-analysis-first) (ready, workable or not ready) under its tiles,
how many programs are ready as is and what to look at first — anything that would stop the programs
loading or running comes before where the manual work is — with the touch-ups kept and to redo when step 5
was used, the KAREL programs to load first when step 6 was, a line comparing with the previous conversion of
the same backup when there is one, and the report one click away. **Create diagnostic report** (in the same panel, also before converting) writes an
anonymous report to send, shows it and opens the issue form in your browser on your click
([diagnostic report](#diagnostic-report-and-anonymized-copy)). **How it works** in the header explains the outputs and the limits
in plain words. Dropping the backups on the `CrossArm.exe` icon converts them straight away.

The executable is not code-signed. On first launch, SmartScreen may ask for confirmation
(**More info → Run anyway**). Each release ships the SHA-256 of the exe, built by GitHub Actions
from the tagged commit.

## Command line

Python 3.11 or later, no runtime dependency:

```bash
pip install -e ".[dev]"

crossarm convert tests/fixtures/rapid/pick_and_place.mod              # -> crossarm_pick_and_place/
crossarm convert path/to/backup.zip --fanuc path/to/fanuc_backup/      # number around the robot in place
crossarm convert path/to/backup.zip --map mapping.json                 # pin your own numbers
crossarm convert path/to/backup.zip --routine Main --routine Pick      # only these PROCs (default: all)
crossarm convert path/to/backup.zip --tp-robot path/to/Robot_1         # binary .TP too, made by FANUC MakeTP
crossarm convert new_backup.zip --keep-taught robot/ --keep-taught crossarm_old/   # keep the robot's touch-ups
crossarm convert path/to/backup.zip --karel                            # what TP cannot compute, in KAREL
crossarm convert path/to/backup.zip --pack                             # + a PACK folder for the USB stick
crossarm diff crossarm_old crossarm_new                                # two conversions, program by program
crossarm kit path/to/backup.zip -o kit                                 # a standard library converted once
crossarm convert path/to/backup.zip --kit kit                          # a cell taking it from the kit
crossarm fleet cell_a.zip cell_b.zip cell_c.zip -o line                # a whole line, with a fleet report
crossarm-gui                                                           # the desktop window
crossarm parse   tests/fixtures/rapid/pick_and_place.mod              # RAPID AST as a readable listing
crossarm stats   backup/RAPID                                          # parser coverage report
crossarm diagnose path/to/backup.zip                                   # anonymous diagnostic report, to send
crossarm anonymize path/to/backup.zip                                  # anonymized copy that converts the same
```

`CrossArm.exe` takes the same commands without opening its window: `CrossArm.exe convert <backup> [options]`,
`CrossArm.exe parse ...`, `CrossArm.exe stats ...`, `CrossArm.exe diagnose ...`, `CrossArm.exe anonymize ...`,
`CrossArm.exe diff ...`, `CrossArm.exe kit ...`, `CrossArm.exe fleet ...`, `CrossArm.exe --help`, `CrossArm.exe --version`, with the
same output and exit codes (0; 1 when a RAPID file has syntax errors; 2 for a usage error or an input that cannot
be read; 3 for a CrossArm internal error, its details saved in `crossarm_error.txt`: please send that file;
`diff` gives 0 for two identical conversions, 1 for different ones, 2 for a folder that is not a CrossArm output;
`fleet` gives 0 when every cell was converted, 1 when a backup was not or a RAPID file has syntax errors, 2 for a
usage error or a kit or mapping file that cannot be read, 3 for an internal error).
Without arguments,
or given files dropped on its icon, it opens the window. A `.bat` script waits for it and reads its exit code
(`%ERRORLEVEL%`); at a cmd prompt use `start /wait CrossArm.exe convert ...`, and in PowerShell
`Start-Process CrossArm.exe -ArgumentList 'convert','backup.zip' -Wait -PassThru` (its `ExitCode`), as
PowerShell does not wait for a program that has a window.

### Diagnostic report and anonymized copy

`crossarm diagnose BACKUP` writes `crossarm_diag.md` and `crossarm_diag.json` in `crossarm_diag_<name>` next to
the input: what CrossArm understood and converted, as counts only (no name, comment, text, number or path of the
backup). `crossarm anonymize BACKUP` writes `crossarm_anonymized.zip`, a copy of the backup that converts the
same, every name and text replaced, comments removed and positions moved. Nothing is sent anywhere: you read the
files and decide whether to send them. Options, contents and limits: [docs/diagnostic.md](diagnostic.md).

### Commissioning pack (--pack)

`--pack` (the **Commissioning pack** box of the window, next to **Convert**) also writes `PACK` in the output
folder: a copy of the programs to put on a USB stick, in the order the robot loads them, so that nothing has to
be sorted by hand:

```
PACK/
  README.txt            one page: the verdict of each task, the robot options needed, the loading order, what to set
  CHECKLIST.html        the commissioning checklist, to tick in a browser or print (CHECKLIST_<task>.html per task)
  crossarm_pack.json    the same order, for tools
  1_KAREL/              with --karel: CrossArm's KAREL programs (.pc, or .kl and the ktrans command)
  2_SETUP/              SETUP_FRAMES, run once before the rest
  3_PROGRAMS/           the programs (.LS, the .TP beside each with --tp); one folder per task when there are several
```

The folders are numbered in loading order; a step with nothing to load is left out and the next ones renumbered.
`README.txt` names the robot options the programs need (ASCII Upload R507 for `.LS`, the KAREL option R632 with
`--karel`, Remote TCP J624) and the registers, frames and signals to set before running. The output folder is
unchanged by `--pack`; without it nothing is written. Step by step:
[your first cell in one day](first_cell.md#6-load-the-pack-in-roboguide). Loaded in that order on a FANUC
controller in ROBOGUIDE, the packs of the test corpus gave no refusal and no `CALL` left without its program
([validation](validation.md#10-every-program-of-the-test-corpus-loaded)).

### Comparing two conversions (crossarm diff)

`crossarm diff OLD NEW` compares two CrossArm output folders (or their `PACK` folders), program by program: what
the second conversion changes on the robot compared with the first. Nothing is written.

```
Task files: programs 1 changed, 3 identical (1 RAPID file differs)
  ~ PICK: 1 position (P[n]) changed
  numbering: unchanged
  points: 1 new, 1 gone
Different.
```

- **Programs** added, removed, renamed and changed (lines added and removed, TODO then and now, positions
  changed), for each task of an output of several tasks;
- **numbering** (`crossarm_mapping.json`): a key whose number changed is named with its two values;
- **points** (`crossarm_points.json`), by the RAPID they come from: moved (and by how much) or renumbered;
- CrossArm's KAREL programs, added, removed or changed.

Not compared: the dates, the sizes, the licence mark the programs start with, and the RAPID line a `!TODO` remark
names (a line added above it moves it): converting the same backup twice gives no difference. Exit code 0 when
identical, 1 when different, 2 for a usage error or a folder that is not a CrossArm output. By default each task
lists its first 30 lines; `--all` lists every change. The report's "Since the previous conversion"
([summaries and comparison](#summaries-and-comparison-with-the-previous-conversion)) gives the same programs
changed when converting again.

### A fleet of cells (kit, convert --kit, fleet)

Cells that share one standard library (the integrator's or the plant's system modules: frame calibration, messages,
loads, errors) convert the library once instead of once per cell:

- `crossarm kit BACKUP [-o KIT] [--kit-module NAME] [--map FILE] [--eio FILE] [--karel] [--task TASK]` converts the
  library of a backup (its system modules, plus the modules named with `--kit-module`; a module that moves to the
  cell's points is refused) into a kit folder: the programs written, those to complete by hand, and
  `crossarm_kit.json` with a fingerprint of each RAPID routine and the numbering of the library's data;
- `crossarm convert BACKUP --kit KIT` gives the library's data the kit's numbers (the cell's `--map` file keeps
  priority, a conflict is said), takes the kit's program for each routine whose RAPID and conversion are the kit's,
  and says and converts with the cell every one that differs;
- `crossarm fleet BACKUP BACKUP... [-o FOLDER] [--kit KIT | --kit-from BACKUP] [--kit-module NAME] [--map CELL=FILE]
  [--karel] [--task TASK]` makes the kit once (or takes `--kit`), converts each cell with it into its own folder and
  writes `fleet_report.html` / `.md` and `crossarm_fleet.json`: counts only, per cell and per cause.

The whole page, with the rules (what goes in a kit, what the fingerprint ignores, the numbers' priority, what is said
when a routine differs) and an example: [Migrating a fleet of cells](fleet.md).

### Binary .TP programs

A FANUC controller loads `.LS` programs only with the ASCII Upload option; without it, it loads the
binary `.TP`. `--tp` (or step 4 of the window) has FANUC MakeTP, installed with ROBOGUIDE
(`C:\Program Files (x86)\FANUC\WinOLPC\bin\maketp.exe`), make a `.TP` of every `.LS` written,
`SETUP_FRAMES` included, into a `TP` folder of the output: copy it to a USB stick and load the programs
from the FILE menu of the pendant. MakeTP makes them for a robot: `--tp-robot` names a ROBOGUIDE robot
folder (`...\Robot_1`, or a cell of one robot) or a `robot.ini` made by FANUC Setrobot; `--tp` alone takes
the `robot.ini` of the current folder. Choose a robot like yours, of the same software version: a
controller with older software may refuse them (not measured). MakeTP loads each program into that
robot's virtual controller: about 20 s a program, at once while its cell is open in ROBOGUIDE, but a
program of the same name in that cell is then removed. The report lists the `.TP` written and any `.LS`
MakeTP refused, with its reason; without MakeTP it says so, and the `.LS` are written as usual. Measured
on ROBOGUIDE: the `.TP` load and run, and decode back to the lines of their `.LS`
([validation](validation.md#33-binary-tp-programs-made-by-maketp-run)).

### Converting again: keeping the touch-ups

CrossArm's points are theoretical: they are touched up on the robot at commissioning. When the ABB program
changes later and the backup is converted again, the new programs would carry theoretical points over every
one of those touch-ups. `--keep-taught` (step 5 of the window) keeps them.

Every conversion writes `crossarm_points.json` next to its programs: each point written, named by the RAPID
it came from (routine, expression, and its rank when the routine writes it more than once), with its `P[n]`,
its frames and its theoretical value, and the values of the frames. A `.LS` alone does not say which `P[n]`
is which RAPID point, and P numbers move when a routine gains a point. A conversion made before 1.6 wrote no
such file: convert that old backup once with 1.6, with its mapping file, to get one.

`--keep-taught PATH` is given once per path:
- the robot's programs as they are now: a folder (a backup of the robot), a `.zip`, `.LS` files, or `.TP`
  files, which FANUC PrintTP, installed with ROBOGUIDE, decodes with the robot of `--tp-robot` (or the
  `robot.ini` of the current folder). Like MakeTP, PrintTP deletes a program of the same name in a cell open in
  ROBOGUIDE: name a robot whose cell is closed;
- the earlier CrossArm output folder, for its `crossarm_points.json`. Without it, the file is looked for next
  to the `--map` file; if there is none, CrossArm says what to add.

Each point of the new conversion gets a status, in the report and in the checklist:
- **kept**: touched up on the robot, and neither its ABB position nor its frames changed: its taught value
  (configuration and turns included) is written;
- **touch up again**: touched up, but its ABB position or one of its frames changed: the touch-up no longer
  fits, the new theoretical value is written, with why and how far the touch-up was from it;
- **theoretical**: the robot holds it as CrossArm wrote it (not touched up): written theoretical again;
- **new**: not in the earlier conversion; **gone**: in the earlier conversion, no longer written;
- **not read**: its program, or that `P[n]`, was not found or not readable among the robot's programs.

Two values are the same point within 0.01 mm and 0.01° (the `.LS` holds three decimals), with the same
configuration and turns. Not read: the points of arrays kept in position registers (the robot's registers
are not read, and `SETUP_FRAMES.LS` sets them theoretical again; the report counts them), and frames touched
up on the robot. Positions in the robot's programs that CrossArm did not write are listed, as the new
programs do not have them. Measured on ROBOGUIDE: a point touched up, the backup changed and converted
again, the robot goes to the touch-up kept and to the new point
([validation](validation.md#36-converting-again-the-touch-ups-kept-run)).

### KAREL programs (--karel)

Some RAPID does what TP has no instruction or arithmetic for. `--karel` (step 6 of the window, off by
default) writes part of it as calls to CrossArm's own KAREL programs, a fixed library written for this:
the TP program stays the main program and calls them with the numbers of the registers to work on.

| Program | Does | Called for |
|---|---|---|
| `CA_POSEMULT` | the product of two poses in position registers | `PoseMult` |
| `CA_POSEINV` | the inverse of a pose | `PoseInv` |
| `CA_RELTOOL` | a displacement and turns in the tool frame of a pose (constants or registers) | `RelTool` of a point whose orientation is only known at run time |
| `CA_DEFFRAME` | a frame from three points (and the origin RAPID's `\Origin` asks for) | `DefFrame` |
| `CA_FILE` | open, write and close a text file | `Open` (`\Write`, `\Append`), `Write` (texts, `\Num`, `\NoNewLine`), `Close` |
| `CA_STOPMOVE` | stops and resumes the robot's motion: in the program moving it (`STOP` / `RESUME`), or from a `TRAP` (the program holding the robot paused and continued) | `StopMove`, `StartMove` (since 1.14) |
| `CA_EXITCYCLE` | as a task of its own, aborts the program holding the robot and runs it again from its first line | `ExitCycle` (since 1.14) |
| `CA_TPWRITE` | writes a line on the USER screen of the pendant and brings that screen up: texts, numbers as RAPID writes them, `TRUE` / `FALSE`, a position | `TPWrite` of a value known at run time, and of a fixed text longer than `MESSAGE` takes (since 1.15) |

What it converts:
- poses the programs change while they run (`VAR` poses, points read with `CRobT`) are kept in position
  registers, and `PoseMult`, `PoseInv`, `RelTool` and `DefFrame` of them become `CALL CA_POSEMULT(81,82,83)`
  and the like;
- a work object's `uframe` or a tool's `tframe` computed from them (a calibration) is loaded where the RAPID
  sets it, `UFRAME[1]=PR[96]` or `UTOOL[2]=PR[96]`, and read back by `PR[91]=UTOOL[2]` where the programs
  use it;
- a work object written part by part or copied whose `oframe` is not the identity is multiplied in by
  `CA_POSEMULT`, and a [FUNC copied into its calls](#frames-and-points-the-programs-compute) that turns a
  frame whose orientation is only known at run time calls it too;
- a pose set in the branches of an `IF` or a `TEST` is kept in one position register every branch writes
  (`p.rot := OrientZYX(z, y, x)` as its W, P, R), and a work object's frame computed from it, and its copies,
  follow (measured, [validation](validation.md#53-a-frame-from-a-pose-chosen-in-the-branches-of-an-if-run));
- `StopMove` / `StartMove` and `ExitCycle`, in the program and in `TRAP`s
  ([what is converted](#what-is-converted); measured,
  [validation](validation.md#50-stopmove-and-startmove-run), [section 52](validation.md#52-exitcycle-run));
- `TPWrite` of a value known at run time: `TPWrite "Parts: " \Num:=nParts;` becomes
  `CALL CA_TPWRITE(1,10,'Parts: ',R[5])` (the first argument says which part of the line the `CALL` gives, the
  second how numbers are written: 0 to 9 decimals as `NumToStr`, 10 as `\Num`, 11 as `\Bool`). The USER screen
  shows 40 characters of a line and the last 9 lines, `MESSAGE` lines among them (measured,
  [validation](validation.md#56-tpwrite-showing-a-value-run));
- RAPID's text files: `Open "HOME:" \File:="log.txt", ioLog \Write;` becomes
  `CALL CA_FILE(1,1,1,'UD1:log.txt')`, the iodev a register (here `R[1]`) keeping the file's handle; `Write` and
  `Close` the same. The files of `HOME:` are written on the controller's `UD1:` (its USB memory stick, read
  on a PC as `HOME:` is), byte for byte as RAPID writes them: lines ended by CR LF, numbers with six
  significant digits as `Write \Num` writes them. A file stays open from one `CALL` to the next while the
  program runs, and is closed when the TP program ends or is aborted.

The output gets a `KAREL` folder: `ca_lib.kl` and the `.kl` of each program called. When FANUC ktrans is
found (installed with ROBOGUIDE or WinOLPC, or named by `CROSSARM_KTRANS`), each is compiled to a `.pc` for
the software version of the `--tp-robot` robot, else the newest version installed. A controller refuses a
`.pc` made for an older software version than its own ("Program version is too old"; ROBOGUIDE V10.10 ran
those made for V10.13), so the report gives the command to compile them again for another version. Without ktrans, the `.kl` are written with that command.

On the robot:
- a real controller needs the **KAREL option (R632)** to load a `.pc`; ROBOGUIDE runs them;
- load every `.pc` of the `KAREL` folder **before** the `.LS`: a `.LS` calling a program the robot does not
  have loads, but stops on the `CALL` when it runs (INTP-222);
- a wrong argument (a register past the controller's, a position register never set or holding joints, a
  file not open, a file in a sub-folder) posts the controller's alarm and aborts the program on the
  `CALL`.

What stays TODO with `--karel`: sockets (KAREL socket messaging needs client tags configured on the robot,
which CrossArm does not set up: a RAPID program choosing its host and port as it runs has no equivalent there;
a socket routine can be a program you provide, [external_routines](#programs-you-provide)), `PoseVect`,
reading files (`ReadNum`, `ReadStr`), `WriteStr`, `Write` of a bool or a pose, texts with control characters,
and the `ERROR` handlers of file routines. A routine named in `external_routines` is never converted by KAREL.

The report says what it did: a line of the analysis naming each KAREL program called, from which programs
and how many times (or that no KAREL program was used), an action, "Load the KAREL programs", a "KAREL
programs" section (each program, what it does, its arguments, the programs it is called from, the file to
load) and a checklist group. Without
`--karel`, the report, the log and the window say how many TODO it would convert. Measured on ROBOGUIDE,
program by program ([validation](validation.md#37-karel-programs-called-from-tp-run)).

## What is converted

In short:

- **Motion**: `MoveJ`, `MoveL`, `MoveC`, `MoveAbsJ` with their targets (`Offs`, `RelTool` included),
  the arm configuration, speeds and zones, tool and user frames, payloads (`GripLoad` included), `WaitRob \InPos` after a move through a zone, a stationary
  tool with a work object the robot holds (the FANUC Remote TCP, option J624).
- **I/O**: digital, group and analog signals, typed by the backup's `EIO.cfg`, pulses, clocks; waits,
  including a wait with a time limit and its error handler.
- **Logic**: `IF`/`ELSEIF`, `TEST`/`CASE`, `FOR` (bounds worked out at run time, any constant `STEP`), `WHILE`,
  conditions calling the backup's own functions, the
  backup's FUNCs known only at run time as TP programs of their own (texts included), errors the program raises itself (`RAISE`)
  and the `ERROR` handlers of its callers (`RETRY`, `TRYNEXT`), calls with
  num, bool, string, point (robtarget), record, tool, work object, speed, zone and switch arguments (optional
  num, bool and string ones included), nums passed by reference, the integrator's own move routines; loading a
  module of the backup (`Load`...), a remark;
  interrupts (`ISignalDI`, `ISignalDO`, `IPers`) as FANUC condition monitors calling the `TRAP`.
- **Data**: `num` and `bool` to registers and flags, data of the backup's own `RECORD` types field by field
  (a state machine's state in a register named by its path), strings in string registers (texts compared,
  measured, cut and passed on), calculations of any length; points worked out at run
  time (palletizing: `Offs()` of loop counters, `RelTool()`, `CRobT()`) in position registers, jointtargets
  read on the robot (`CJointT()`) in joint position registers; operator messages; comments.
- **Calibration**: tools and work objects written part by part or copied at run time, FUNCs that build them
  (from a base tool and a record of offsets and angles too) worked out or copied into each call, functions you
  provide as programs (their result read back from a register), routines given the tool they calibrate by
  reference, `SetSysData`, `GetSysData` of a frame the routine
  selected; routines called by a name worked out at run time (`%"Bay_" + NumToStr(n,0)%`, `CallByVar`).
- **With `--karel`**: `PoseMult`, `PoseInv`, `RelTool` and `DefFrame` of poses known only at run time, the
  tool and user frames calibrated from them (from a pose chosen in the branches of an `IF` too), text files,
  `StopMove` / `StartMove` and `ExitCycle`, by CrossArm's KAREL programs.

Frames and points the programs compute are worked out at conversion time when every value they read
is fixed; points worked out from data that changes at run time are kept in position registers. Marked
`!TODO` in the program and listed in the report, never guessed: other routine parameters, frames
computed from data that changes at run time in ways TP cannot write (those written part by part, copied or
built by a FUNC of the backup are converted, and with `--karel` those computed by `PoseMult`, `PoseInv`,
`RelTool` or `DefFrame`), reading the controller's state (`GetSysData` where only the caller knows the active
frame, `OpMode()`),
error handlers beyond wait timeouts and the program's own errors, timer interrupts and a `TRAP` that moves the robot, analog inputs
and a few ABB-specific instructions. The full table:

| RAPID | FANUC TP | Notes |
|---|---|---|
| `MoveJ` / `MoveL` / `MoveC` / `MoveAbsJ` | `J` / `L` / `C` / `J` + local `P[n]` | Targets resolved at conversion time, including `Offs()` and `RelTool()`. Joint targets converted with the measured axis conventions. A `MoveAbsJ` with a stationary tool is made with the tool already selected (a joint target does not depend on it) |
| a stationary tool (`tooldata` with `robhold` FALSE) with a work object the robot holds (`wobjdata` with `robhold` TRUE, a fixed user frame): `MoveL p20,v100,z10,tNozzle\WObj:=wPanel` | `UFRAME_NUM=1`, `UTOOL_NUM=2`, `L P[3] 100mm/sec CNT100 RTCP`, `C P[4] P[5] 100mm/sec FINE RTCP`; `J P[2] 11% CNT64` | The FANUC Remote TCP (**option J624**): the user frame selected is the stationary tool (its `tframe`, in the world), the tool frame the work object (`uframe` x `oframe`, on the faceplate), each point the part seen from the tool (the inverse pose). `MoveL` and `MoveC` are written with `RTCP`, the TCP then moving along RAPID's line or circle in the part; `MoveJ` and `MoveAbsJ` without it (a `J` refuses `RTCP`, ASBN-092). A point passed to a routine is passed that way by the callers (`PR[k]=P[j]`). The mapping file lists the tool under `uframes`, the work object under `utools`. The analysis and the checklist say the option is needed. Stays TODO, saying why: a point only known at run time (`CRobT`, `Offs()` / `RelTool()` of a parameter, an array indexed at run time), a work object moved by a mechanical unit, a stationary tool or a held work object alone. Measured on ROBOGUIDE ([validation](validation.md#49-stationary-tool-and-held-work-object-remote-tcp-run)) |
| frame or point the programs compute from fixed values: `tGrip:=MakeTool(tBase,sShift)`, `wB.uframe:=wA.uframe`, `DefFrame`, `PoseMult`, `OrientZYX`… | `UTOOL[n]=PR[m]` / `UFRAME[n]=PR[m]` where the RAPID computes it; a point, moved to with its value | Worked out at conversion time ([below](#frames-and-points-the-programs-compute)), the value kept in a position register `SETUP_FRAMES.LS` sets |
| robtarget quaternion | W, P, R | Fixed-axis XYZ angles |
| `confdata` | `CONFIG 'F/N U/D T/B, t1, t4, t6'` | Measured conventions ([validation](validation.md#3-arm-configuration-measured-on-both-controllers)) |
| `wobjdata` / `tooldata` | `UFRAME_NUM` / `UTOOL_NUM` | Frame values (X Y Z W P R) listed in the report. A frame the programs calibrate themselves: its value saved in the backup, flagged to check |
| a tool or work object the programs change: `tGun.tframe.trans.z := nLen`, `wTable.uframe := pCal`, `wB.uframe := wA.uframe`, `SetSysData tGlue` | `PR[91]=UTOOL[2]`, `PR[91,3]=R[4]`, `UTOOL[2]=PR[91]`; `UFRAME[3]=PR[91]`; `UTOOL_NUM=3` | Followed field by field: a frame computed from `tframe` (or `uframe`, `oframe`) does not wait for `robhold` or `tload`, a field every program sets to its declared value does not count as changed, and a field left TODO makes TODO only what reads it. A frame written part by part (`.trans`, `.rot`, `.trans.z`) is read back from the controller, its parts written by TP and loaded again; a copy is read back and loaded into the other frame (or the bank register of one past the limit); an `oframe` other than the identity is multiplied in with `--karel`, else TODO. `ufprog` / `ufmec` write nothing (a warning when they name a moving work object). `SetSysData` of a tool or work object selects it, of a loaddata it is a `GripLoad`. Measured on ROBOGUIDE ([validation](validation.md#40-frames-written-part-by-part-and-copied-run)) |
| tool load (`loaddata`) | PAYLOAD schedule | Mass, centre of gravity and inertia listed in the report, to set up before running |
| `GripLoad` | `PAYLOAD[n]` | A FANUC schedule is all the flange carries: the tool and the part together, worked out (common centre of gravity, inertia about it) and listed in the report. Numbered from the top down past the tools' own; `load0` selects the tool's schedule (its UTOOL number). The tool is the one the moves after it use, else the one selected, else the task's only tool |
| `speeddata` | `%` (joint) / `mm/sec` | mm/s kept; joint % from the target robot's measured profile ([speeds and zones](#speeds-and-zones)) |
| `zonedata` | `FINE` / `CNTn` | The CNT that rounds the corner as much at the move's speed, measured on both robots |
| `num` / `bool` / `byte` data | `R[n:name]` / `F[n]` | A `byte` is kept in a register as a `num` is |
| data of a `RECORD` type the backup declares: a state machine's `rCell.state:=2`, `MoveL p,rCell.move.speed,rCell.move.zone,...` | `R[12:rCell.state]=2`, a bool field `F[n]`, `L P[1] 400mm/sec CNT57` | TP has no records: each field a program changes is a register (a bool a flag) named by its path, a record set whole is set field by field (`F[3]=(F[2])` for a bool). A field no program changes is written as its value where it is read (a PERS at its saved value, with a warning). A speed or zone field is the speed or zone of the moves: the value every write gives it, when they all give the same (the routine that sets up the state machine), with a warning, and where it is read before that routine sets it. What changes a field: an assignment to it, to a record it is part of or to the whole data, a routine given the data to change, `Incr` / `Clear`, `SetDataVal`, code CrossArm does not read; in any task for a PERS, in its own task for a VAR. A record of a routine whose fields are all `num` and `bool` is set to its initial value where the routine starts, as RAPID does at each call (`R[3:COUNT.t.n]=0`). The mapping file names a field by its path (`rCell.state`, `Routine.data.field` for a routine's own); a field it does not name is numbered after every number it pins. The report gives the registers and flags each record takes |
| `Set` / `Reset` / `SetDO` | `DO[n]=ON/OFF` | Signal types read from the backup's `EIO.cfg` |
| `WaitTime`, `WaitDI/DO`, `WaitUntil` | `WAIT` | A `WaitTime` of a calculation (`WaitTime PERIOD-tSpent`) is worked out in a register first, then `WAIT R[n]`. With `\Visualize` (and `\Header`, `\Message`, `\MsgArray`, `\Icon`, `\Image`, `\VisualizeTime`), the same wait: the FlexPendant message is dropped, with a warning |
| `MoveLDO` / `MoveJDO` / `MoveCDO` to a fine point | `L P[1] 500mm/sec FINE`, then `DO[1]=ON` | The line after a FINE move runs with the robot on the point (measured: the output switches with the TCP 0.000 mm from it), where RAPID sets it. Through a zone RAPID sets it in the middle of the corner path: TODO |
| `SearchL \Stop,diProbe,pFound,pEnd,v50,tool` on a digital input | `SKIP CONDITION DI[1]=ON`, then `L P[2] 50mm/sec FINE Skip,LBL[2],PR[99]=LPOS` | The move stops where the input switches, the point found in a position register, read as any point known at run time (`Offs()`, its x, y, z). A search for a change (`\PosFlank`, the default, `\NegFlank`) first checks the input is not already at that level. `\Sup` or no stop option: the FANUC stops, then goes on to the point, where RAPID does not stop (warning). Where RAPID stops with an error (nothing found, the input already on), a `MESSAGE` and `PAUSE`, then the search again when resumed. **The FANUC stops past the switch and comes back to it, where RAPID stays past it: check the stopping distance at the search speed, mostly for a search by contact.** `\Flanks`, a search faster than 100 mm/s (the controller slows a move recording the position down to that: measured), a routine with an `ERROR` handler: TODO |
| `TestDI(di)`; `WaitRob \InPos` (or `\ZeroSpeed`) | `DI[n]=ON`; after a FINE move a remark; after a move through a zone, a call or a branch `PR[k]=LPOS`, `PR[k]=PR[k]-PR[k]`, `L PR[k] 100mm/sec FINE INC` | TP runs the line after a FINE move once the robot stands on the point: nothing to wait for. After a move through a zone it runs the next line before the robot is there (9.3 mm before a CNT100 point at 100 mm/s, measured): the zero incremental FINE move ends the move before on its point and stops there, 0.000 mm from it, as `WaitRob` waits for (`CROSSARM.STANDSTILL` in `point_registers`). In a TRAP: TODO. Measured on ROBOGUIDE ([validation](validation.md#51-waitrob-after-a-move-through-a-zone-run)) |
| wait with `\MaxTime` and `\TimeFlag` | the same loop, then `F[n]=(R[m:WaitTimer]>=2.5)` | RAPID raises no error then: the flag says whether the time ran out, no handler needed |
| wait with `\MaxTime` and the `ERROR` handler's `ERR_WAIT_MAXTIME` case | a loop on a `TIMER`, then the handler's steps (`RETRY` → back to the wait, `TRYNEXT` → past it) | `$WAITTMOUT`, the limit of `WAIT ... TIMEOUT`, is write-protected for programs. A handler that only passes errors on (`RAISE`) needs nothing on FANUC |
| `SetGO`, `GInput()`, a group input read by name | `GO[n]=…`, `GI[n]` | Group signals, typed by `EIO.cfg` |
| `PulseDO` | `DO[n]=PULSE,0.2sec` | Length in tenths of a second, 0.1 to 25.5 s (FANUC's range): rounded, with a warning when that moves it. `PULSE` sets the output ON whatever it was, as `PulseDO\High` |
| `InvertDO` | `DO[n]=(!DO[n])` | |
| `SetAO` | `AO[n]=counts` | A FANUC analog output takes the module's counts: give the counts per RAPID unit in the [mapping file](#the-mapping-file) (`analog_scales`); until then the line stays TODO |
| clocks: `ClkReset`, `ClkStart`, `ClkStop`, `ClkRead` | `TIMER[n]=RESET/START/STOP`, `R[m]=TIMER[n]` | In seconds, as `ClkRead`. The timer the waits with `\MaxTime` use is kept apart |
| `ConfL`, `ConfJ`, `SingArea`, `CirPathMode` | nothing | FANUC does without them: a warning where it does it its own way (`ConfL\Off`: each point keeps its `CONFIG`). `AccSet` / `VelSet` back to their defaults: nothing |
| `TPWrite` | `MESSAGE[…]`; with `--karel`, `CALL CA_TPWRITE(1,10,'Parts: ',R[5])` | 24 characters max. A value known at conversion time is written into the text as RAPID writes it (not one read from a point, frame or tool: touched up at commissioning). With `--karel`, a value known at run time only (`\Num`, `\Dnum`, `\Bool`, `\Pos`, `NumToStr`, `ValToStr`, a text register) and a fixed text longer than 24 characters are written on the USER screen by `CA_TPWRITE` (40 characters of a line shown; measured, [validation](validation.md#56-tpwrite-showing-a-value-run)). Without `--karel` the text is kept and the report lists the value (`"tpwrite_values": "todo"` keeps a TODO instead); `\Orient` known at run time only, a warning |
| `TPErase` | nothing | No equivalent on the FANUC pendant |
| `IF / ELSEIF / ELSE` | `IF (...) THEN / ELSE / ENDIF` | `ELSEIF` unrolled, negations pushed down |
| condition calling the backup's own bool function (`IF HasVision()=TRUE`) | the test the function makes: `IF (DI[5]=OFF)` | For a function that only returns a test, with a remark keeping the RAPID text. `RobOS()` is TRUE (the programs run on a real robot) |
| `FOR` (step ±1), `WHILE` | `FOR R[n]=a TO/DOWNTO b`, `LBL`/`JMP` loop | |
| `FOR` whose bound is a calculation, an input or a function: `FOR i FROM 1 TO nRows*2-1`, `FOR k FROM 1 TO StrLen(sCode)` | `R[3:Calc1]=R[1:nRows]*2`, `R[4:FOR TO l.7]=R[3:Calc1]-1`, `FOR R[2:i]=1 TO R[4:FOR TO l.7]` | The bound is worked out before the loop in a register of its own (`CROSSARM.FOR.<ROUTINE>.L<line>.FROM` / `.TO` in the mapping file). TP reads the end register again at each turn, RAPID works it out once: when the body (or a routine it calls) can change it, the end is copied first. A bound TP cannot work out is left to the integrator in a register CrossArm reserves (`CROSSARM.CONDITION.<ROUTINE>.L<line>`, listed in "Conditions to set"): **the loop does not turn until the `JMP LBL[n]` before it is replaced** by the line setting it. Measured on ROBOGUIDE ([validation](validation.md#47-for-loops-and-their-bounds-run)) |
| `FOR` with a constant `STEP` other than 1 or -1: `FOR i FROM 0 TO 10 STEP 2` | `R[1:i]=0`, `LBL[1]`, `IF R[1:i]>10,JMP LBL[2]`, the body, `R[1:i]=R[1:i]+2`, `JMP LBL[1]`, `LBL[2]` | The counter tested before each turn (`<` for a negative step) and stepped after it. A `STEP` only known at run time, or 0, stays TODO |
| a string the programs change: `sState:="IDLE"`, `IF sState="RUN" THEN`, `WHILE i<=StrLen(sWord)`, `ch:=StrPart(sWord,i,1)`, `sNum:=NumToStr(nCount,0)`, `nAt:=StrMatch(sWord,1,"ROBOT")`, `Show sState` | `CALL CA_TEXT(3,'IDLE',0)`, `IF SR[3]<>SR[25],JMP LBL[2]`, `R[4:Calc1]=STRLEN SR[2]`, `SR[1]=SUBSTR SR[2],R[5:i],1`, `SR[4]=R[6:nCount]`, `R[7]=FINDSTR SR[2],SR[25]`, `CALL SHOW(SR[3])` | Each string a program changes is a string register (`SR`, 25 on a standard controller), named like the data in the mapping file (`Routine.name` for a routine's own, set where the routine starts, as RAPID does at each call); one no program changes is its value. A TP line can neither write a text in a string register nor compare one with a text (ROBOGUIDE refuses `SR[3]='IDLE'`, `IF SR[3]='A',JMP`, `IF (SR[3]=SR[4]) THEN`): a text written in the program is loaded by `CA_TEXT`, a program written with the others (`SR[AR[1]]=AR[2]`; 38 characters at a time, a longer text in pieces added at the end; an apostrophe written as a backquote, with a warning), into a scratch register taken from the top just before it is compared or passed on, never kept from one instruction to the next. What a TRAP runs has scratch registers of its own (a TRAP can stop a program between loading a text and reading it), a routine both a TRAP and the programs run loads no text. A comparison is a jump, `IF SR[a]=SR[b],JMP LBL[n]`, the one form TP has: `IF` / `ELSEIF` / `ELSE`, `WHILE`, `AND`, `OR`, `NOT` on texts are written with jumps. TP compares texts regardless of case ('A' = 'a') but not of spaces: a comparison where the texts compared could differ by case alone stays TODO (what each string can hold is worked out from what the programs give it). `StrLen` is `STRLEN`; `StrPart` is `SUBSTR` (past the end both stop the program); `StrMatch` from the first character is `FINDSTR`, its 0 for not found set to RAPID's length+1; `NumToStr(n,0)` and `ValToStr(n)` are `SR=R` when the programs only ever give n whole numbers (TP writes a number held as a real with six decimals, `'3.000000'`). A text worked out for a call is passed in a scratch register, which the CALL copies |
| a bool set to a condition: `bOk:=nCount>2 AND NOT bBusy`, `bCopy:=bBusy`, `bOn:=sState="RUN"` | `F[2]=(R[1]>2 AND F[1]=OFF)`, `F[3]=(F[1])` | TP's mixed logic sets a flag to a condition (ROBOGUIDE: NOT, AND, OR, nested parentheses, outputs, registers and flags load and give the condition's value); a comparison of texts is the flag set OFF, then ON past the jump that skips it. Also a bool field of a record and a bool of a routine declared with a condition |
| `TEST` / `CASE` / `DEFAULT` | `SELECT R[n]=1,JMP LBL[2]` / `=2,CALL PICK` / `ELSE,JMP LBL[3]` | One line per `CASE` value; a `CASE` that only calls a routine calls it on its line, the other branches are behind labels. A `TEST` on an argument or a group input selects a copy (`R[n:TestValue]`). On a string, or with a `CASE` value only known at run time: TODO |
| an `IF` / `ELSEIF`, `WHILE` or `TEST` whose condition (a `TEST`'s value) TP cannot write: `IF OpMode()=OP_AUTO THEN`, `WHILE UIMessageBox(...)<>resYes DO`, `TEST StrLen(s)` | `!TODO l.15 IF OpMode()=OP_AUTO TH`, `!Replace JMP by F[1]=(...)`, `JMP LBL[1]`, then `IF (F[1]=ON) THEN` ... `ENDIF`, `LBL[1]`; a `TEST`: `SELECT R[200]=1,JMP LBL[10]` | The blocks are converted; the condition alone is left to the integrator, in a flag CrossArm reserves (a register for a `TEST`), `CROSSARM.CONDITION.<ROUTINE>.L<line>` in the mapping file. **Nothing of the instruction runs until the `JMP LBL[n]` before it is replaced** by the line setting the flag (`F[1]=(DI[3]=ON)`; for a `TEST`, `R[200]=...`): no branch, not the `ELSE`, and a `WHILE` does not turn (its jump is at the top of each turn, so the condition written there is tested at each turn). An `ELSEIF`'s condition is set before the `IF`. One TODO per condition, with the cause of the condition; the report lists each under "Conditions to set". A `TEST` on a string, or with a `CASE` value TP cannot write, is still TODO as a whole. Measured on ROBOGUIDE |
| `CONNECT` + `ISignalDI` / `ISignalDO`, `IPers`; `ISleep`, `IDelete`, `IWatch` | a condition program `WHEN DI[3]=ON+,CALL TSTOP` armed with `MONITOR ISTOP`; `MONITOR END ISTOP`, `MONITOR ISTOP` | The FANUC Condition Monitor function: one condition program per interrupt, named after it, `ON+` for 1, `OFF-` for 0, both for `edge`; `IPers` compares the data's register with a copy of the value last seen. The `TRAP` is a program without a motion group (and so is every routine it calls: it runs as a task of its own while the program it interrupted holds the robot); it arms its condition program again as it ends, as the controller disarms one when it fires, unless `\Single`. A `TRAP` several interrupts share, or one reading `INTNO`, is called through a relay per interrupt, which notes the interrupt in `R[n:IntNo]` (what `INTNO` reads; an `intnum` reads as its interrupt's number), calls the `TRAP` and arms its condition again. The program stops while the `TRAP` runs, the move under way goes on, as in RAPID. The controller checks the condition periodically: a change within 0.05 s of `MONITOR`, or held less than 0.02 s, can be missed (a warning says so). Data a `TRAP` changes is never taken as known |
| routine call, `Stop`, `RETURN`, `EXIT` | `CALL`, `PAUSE`, `END`, `ABORT` | A routine of a system module the programs call is written too: the robot needs it |
| `StopMove` / `StartMove` (`--karel`), in the program or in a `TRAP` an input calls | in the program `CALL CA_STOPMOVE(1,0)` / `CALL CA_STOPMOVE(0,0)`; in a `TRAP` `CALL CA_STOPMOVE(1,1)` / `CALL CA_STOPMOVE(0,1)` | CrossArm's KAREL program ([KAREL programs](#karel-programs---karel)): in the program, KAREL `STOP` / `RESUME`, when the same routine starts the motion again before its next move; in a `TRAP`, the program holding the robot paused and continued (the TRAP's program ignoring pause requests, `PAUSE_REQUEST = 2`), the flag `CROSSARM.STOPPED` ON meanwhile. A `TRAP` leaving the robot stopped waits itself for the input of the `TRAP` that starts it again, as no condition monitor fires while its program is paused. Differences, said by warnings: in a `TRAP` the program is paused (its logic and timers too) where RAPID's logic goes on up to the next move; in the program, TP runs the line at the end of the corner. `ClearPath` after it in a `TRAP`: a remark. `StopMoveReset`, `StartMoveRetry`, `\AllMotionTasks`, a stopping `TRAP` several interrupts share: TODO. Without `--karel`: TODO, "motion without a TP equivalent". Measured on ROBOGUIDE ([validation](validation.md#50-stopmove-and-startmove-run)) |
| `ExitCycle` (`--karel`), in the program or in a `TRAP` | `CALL CA_EXITCYCLE(1)` | CrossArm's program starts itself as a task of its own, aborts the program holding the robot (its motion cancelled) and runs it again from its first line: the line after the `CALL` never runs, data keep their values, as in RAPID. The program run again is the one started (a warning says so when it is not RAPID's main). A `TRAP` that stops the robot, then ends the cycle, needs no `TRAP` to start it again. Without `--karel`: TODO, "motion without a TP equivalent". Measured on ROBOGUIDE ([validation](validation.md#52-exitcycle-run)) |
| world zones: `WZBoxDef`, `WZCylDef`, `WZSphDef`, `WZHomeJointDef`, `WZLimJointDef`, `WZLimSup`, `WZDOSet`, `WZEnable`, `WZDisable`, `WZFree` | TODO, under "world zone or safety function: set up in DCS on the FANUC" | **CrossArm converts no safety function.** The checklist group "Safety and world zones (DCS)" lists each zone: its shape, its values when known at conversion (corners, centre, radius, joint values; none for 9E9), what it does (the robot stops, or an output is set) and where the RAPID switches it. Set it up again on the FANUC, in DCS (Cartesian or Joint Position Check, the zone's status on a safe output) or as an interference check zone, and validate it on the robot. When the backup's system description lists SafeMove or World Zones, the analysis and the checklist remind it. Not a blocking cause |
| tasks and robots working together: `WaitSyncTask`, `WaitTestAndSet`; `SyncMoveOn`, `SyncMoveOff`, `SyncMoveResume`, `SyncMoveSuspend`, `SyncMoveUndo` | TODO, saying what it is for | A meeting point of tasks (flags or outputs each program sets and waits for, set up by hand), a semaphore (TP has no test-and-set in one step): "RAPID instruction without a TP equivalent"; the coordinated motion of several robots, the FANUC's own options: "motion without a TP equivalent". `IsSyncMoveOn()` is a condition left to the integrator |
| `Load`, `StartLoad`, `WaitLoad`, `UnLoad`, `EraseModule` of a module the backup holds: `Load \Dynamic, diskhome \File:="CellJobs.mod"` | a remark: `!l.12 Load CellJobs (loaded)` | A FANUC controller has no modules: the module's programs are converted with the others and are on the controller before the line runs (they stay there after an `UnLoad`); a warning says so. The module is read from the path written, a constant or data no program changes. A module the backup does not hold, or a path only known at run time, stays TODO under "module loaded at run time, not in the input": the analysis lists the files as the RAPID names them; add them to the input and convert again. `Save` stays TODO |
| `GetSysData tSaved` of a tool or work object a move or `SetSysData` of the same routine selected before it | the copy of that frame, as `tSaved := tGrip` is written | Where only the caller knows the active frame (at the start of a routine, after a call), it stays TODO (a TP program reads no system variable, VARS-034). `GetSysData` of a `loaddata`: a remark with a warning, the payload carried being the PAYLOAD schedule selected |
| a routine called by its name worked out at run time: `%"Bay_" + NumToStr(n,0)%`, `CallByVar "Bay_", n`, `%sStep%` | `SELECT R[3:n]=1,CALL BAY_1` / `=2,CALL BAY_2` / `ELSE,JMP`; for a text, `IF SR[2]<>SR[25],JMP LBL[n]` then the `CALL` | TP calls a program by the name written in the line only: the call is one branch per routine of the backup the name can be (the texts the string is set to, or the routines named by the prefix and a number), its arguments passed as written. A name outside those ends the program (`ABORT`, where RAPID raises ERR_REFUNKPRC), with a warning |
| a FUNC of the backup that builds a tool, a work object or a pose: `tNew := MakeTool(tBase, tOffset)`, its body only assignments, pose functions and a final `RETURN`; one building poses part by part from a `RECORD` of `pos` fields (`pe.trans := g.offset`, `pe.rot := OrientZYX(g.angles.z, g.angles.y, g.angles.x)`) and returning `PoseMult(PoseMult(base.tframe, pe1), pe2)` | its body, written at each call: `PR[91]=UTOOL[2]`, `PR[91,2]=PR[91,2]+25`, `UTOOL[4]=PR[91]` | Worked out at conversion time when its base is fixed (a constant tool). When its result cannot be (a base frame calibrated at run time): TP when the base frame's orientation is known (a shift, a turn about known axes), else `CA_POSEMULT` with `--karel`. The report notes at how many calls each FUNC was copied, and the analysis says to convert again after the FUNC changes. Another body stays TODO, naming the FUNC and the statement. Measured on ROBOGUIDE ([validation](validation.md#41-funcs-copied-into-their-calls-run)) |
| a FUNC of the backup returning a `num`, `dnum`, `bool`, `robtarget` or `string` known only at run time: `nGap:=nGap+Gap(r)*3`, `IF Free(r) THEN`, `pCell:=Cell(r,2)` | `CALL GAP(R[1:r],5)` just before the line, which reads `R[5]`; the program `GAP` ends with `R[AR[2]]=...` (a bool: 1 / 0; a robtarget: `PR[AR[n]]=PR[k]`) | Its parameters are passed as a routine's, plus the number of the register for its result, one per calling program. Each test of a `WHILE` calls it again; an `ELSEIF` calls it inside the `ELSE`. Written only when its whole body converts: otherwise its calls stay TODO and name the line of the FUNC that stops it, and the analysis lists them. A FUNC calling itself back, with array or `INOUT` record parameters, or read in a `WaitUntil`: TODO. A FUNC giving a text (since 1.14) writes it in `SR[AR[n]]`, the caller reading the string register of its result (`<PROGRAM>.<FUNC>.result` in `string_registers`); its text can be put together with others, compared, passed on. It is called before any scratch string register of the line is used, else TODO; a comparison reading it converts when what it can give back cannot differ from the other side by case alone. A string register took 152 characters; 304 stopped the program (INTP-323). Measured on ROBOGUIDE ([validation](validation.md#55-funcs-giving-a-text-as-tp-programs-run)) |
| the program's own errors: `RAISE ERR_JAM;` (an `errnum` of the backup), `RAISE 12;`, a caller's `ERROR` handler testing `ERRNO` | the routine sets `R[e:Raised]` and ends; after `CALL FEED`: `IF R[e:Raised]=0,JMP LBL[n]`, then the handler: `RETRY` (counted, at most 4 times, then `ABORT`), `TRYNEXT`, `RETURN` (`END`), `RAISE` (to its own caller) | `R[e]` (`CROSSARM.RAISED` in the mapping file) holds the error a routine ends with, `ERRNO` is `CROSSARM.ERRNO`, each RETRY count `CROSSARM.RETRY.<routine>`: keep them for CrossArm. An error raised with no handler to take it stops the program (`ABORT`), as in RAPID. **The end of an `ERROR` handler, the one of a wait's timeout included, stops the program (`ABORT`), as RAPID does; CrossArm 1.9 and earlier wrote `END`.** Errors of the system (`ERR_...`) stay TODO; `BookErrNo` becomes a remark. Measured on ROBOGUIDE |
| routine with `num`, `bool`, `string`, switch parameters, optional ones included: `Station 3\Speed:=200;`, `IF Present(Speed) THEN` | `CALL NAME(3,(-2.5),1,0)`, `CALL FAULT('Gripper not open')`, read as `AR[n]`; `CALL STATION(3,1,200)`, `CALL STATION(4,0,0)`, `IF (AR[2]=1) THEN` | Every argument on every call (a switch as 1 / 0). An optional `num`, `bool` or `string` is two arguments: 1 / 0 whether the call gives it, then its value (0, or '' for a text, when it does not: a flag rather than a value standing for "absent", which a real value could equal), and `Present()` reads the first; they count in the ten arguments a TP `CALL` takes. `\Speed?Speed` passes on what the caller was given; an optional `\INOUT num` the routine changes is read back after the `CALL` only when the call gives it. Measured on ROBOGUIDE ([validation](validation.md#48-optional-arguments-run)). A parameter the routine changes is copied to a register; a `num` passed by reference (`INOUT`, `VAR`, `PERS`) the routine changes is read back by the caller after the CALL (`R[3:nBack]=R[4:n]`). A record of a type the backup declares is passed as the components the routine reads, each an argument of its own (`CALL DEBURRPART('HOUSING-120',2,35,.8,1)`), a PERS no program changes at its saved values; passed by reference (`INOUT`, `VAR`) to a routine that changes its num components, each is copied to a register and read back after the CALL, as a num passed by reference is. A tool or a work object is passed as its frame number and selected by the routine (`UTOOL_NUM=AR[1]`; an optional work object not given is 0, wobj0); the points it moves to with them are in position registers `SETUP_FRAMES` sets, as the controller refuses a P recorded in another tool than the one selected (INTP-253). A string is text written in the call, 38 characters at most; the routine cannot show it (`MESSAGE` takes fixed text), so a `TPWrite` of it stays TODO. A point (robtarget) goes in a position register of its own: the caller sets it (`PR[99]=P[1]`), the routine moves to it (`L PR[99]`) in the frames it selects; passed by reference (`VAR`, `INOUT`), the routine may change it there (`pAt:=Offs(pAt,0,50,0)`, `pAt.trans.z:=...`) and the caller reads it back after the CALL into the position register its own point is then kept in; `Offs()` of it is a copy offset component by component, `RelTool()` of it a move with `Tool_Offset,PR[m]` (the displacement and the turns, as W, P, R, in a copy of the point), and it can be passed on as it is or with `Offs()`. A tool or work object passed by reference (`INOUT`, `VAR`) that the routine only moves with or passes on is passed by its number, as one passed by value; a `bool` or `string` passed by reference that the routine does not change, as one passed by value. A tool passed by reference (`INOUT tooldata`) to a routine that only sets its tframe (a calibration: assignments, `MToolTCPCalib`..., routines doing so) is passed by its number: the routine writes the robot's tool frame (`PR[k]=UTOOL[AR[1]]`, the parts it sets, `UTOOL[AR[1]]=PR[k]`), a tool kept in a bank register read back after the `CALL`; the tool must be one the robot holds, known in its other fields (measured, [validation](validation.md#54-a-tool-passed-by-reference-run)). A `bool` passed by reference the routine sets is copied to a register (1 / 0) and read back into the caller's flag; an optional robtarget is passed as whether the call gives it, the point in its position register. Other parameters (a frame used other than to move with, a tool passed by reference changed other than in its tframe, a work object passed by reference the routine changes, an optional pose, tool, speed or zone, a record used whole...) stay TODO, with the reason |
| routine given its speed and zone: `PROC Approach(robtarget p,speeddata v,zonedata z)` making its `MoveJ`, `MoveL`, `MoveAbsJ` with them | `CALL APPROACH(400,9,100)`; in the routine `R[1:v.tcp]=AR[1]`, `L P[1] R[1]mm/sec CNT R[3]` | TP takes no argument as the speed or the CNT of a move (measured): the call passes the speed (mm/s, and % for joint moves) and the CNT of each corner, worked out as the move would be written with them, and the routine copies them to registers where it starts. `fine` given for the zone: the moves through it are FINE when every call gives it; when only some do, each is written both ways (`IF R[3]>100,JMP LBL[1]`, the move with `CNT R[3]`, else with `FINE`) and the call passes 101 for fine, as a CALL takes no negative number. Measured on both controllers: the moves take the time they take written with constants ([validation](validation.md#32-speeds-and-zones-given-to-a-routine-run)). `MoveC` and other uses of the speed or zone stay TODO |
| array of points indexed at run time: `MoveL pSlot{nTool}`, `pGrid{r,c}` in FOR loops | `PR[R[n]]` | `SETUP_FRAMES` keeps the array in consecutive position registers, row after row; the program works the index out in `R[n:PointIndex]` and reads `PR[R[n]]`, moved to, offset with `Offs()` or passed to a routine. An element at a fixed index is an ordinary point |
| array of numbers indexed at run time: `nTorque{nScrew}` | `R[R[n]]` | The same with numeric registers, read in calculations, conditions and arguments (`R[n:NumberIndex]`, a second one when a statement reads two elements). For both: a CONST array, or a PERS one no program changes, kept at the values saved in the backup (a warning says so) |
| array of numbers the programs change: `nCmd{4}:=nDetail-1`, `nGrid{i,j}:=i*10+j`, `Incr nCount{k}` | `R[186]=R[186]+1`, `R[R[3]]=R[4:Calc1]+R[2:j]` | The same block of registers: an element at a fixed index is its own register, one at an index known at run time `R[R[n]]` (an index of several operations worked out first). `SETUP_FRAMES` sets the values the array is declared with (zeros without), or saved with for a PERS, with a warning: on the FANUC the registers keep their values, where RAPID sets a VAR again when the program starts from main. The tasks of a backup share the block of a PERS array, as they share the PERS. An array of a routine or of strings (TP has 25 string registers) stays TODO |
| array of bools the programs change or index at run time: `bSlot{i}:=i>3`, `IF bSlot{k} ...` | `F[1022]=(ON)`, `F[R[4]]=(F[R[3]]=OFF)`, `IF (F[R[4]]=ON) THEN` | The same with a block of consecutive flags, from the top down: `SETUP_FRAMES` sets the values it is declared or saved with; the mapping file gives its first flag (`flag_arrays`) |
| call to a routine that makes one move (`MyMoveL p10,v500,z10,tool1`) | `L P[n] …` | Converted when the routine does nothing else; otherwise listed in the report and converted on request ([`move_routines`](#the-mapping-file)) |
| `Incr`, `Decr`, `Add`, `Clear` | `R[2]=R[2]+1`, `R[2]=R[2]-1`, `R[2]=R[2]+R[3]`, `R[2]=0` | |
| calculation of several operations: `nA:=(nB-1)*600+nC*3` | `R[2:Calc1]=R[3]-1`, `R[2:Calc1]=R[2:Calc1]*600`, `R[4:Calc2]=R[5]*3`, `R[1:nA]=R[2:Calc1]+R[4:Calc2]` | One operation per line in scratch registers: TP refuses `+` and `*` in one calculation. In assignments, conditions, arguments and `Offs()` / `RelTool()` offsets; a `WaitUntil` on one stays TODO (worked out once, it would not follow the data) |
| a number RAPID's math functions work out from data no program changes: `FOR i FROM 1 TO Pow(2, nRings) - 1` | the number: `FOR R[1:i]=1 TO 7` (`nRings` 3) | Worked out once at conversion, as TP has no such function (`Pow`, `Sqrt`, `Exp`, `Sin`, `Cos`, `ATan2`...): a PERS read at its saved value, with a warning. One that reads data the programs change stays TODO, saying where |
| a point worked out at run time: `pPlace:=Offs(pCorner,(nCol-1)*L,0,nLayer*H)`, `RelTool(pPlace,0,0,0\Rz:=90)`, `CRobT()`, `pPlace.trans.z:=...`, `MoveL Offs(pCorner,nCol*L,0,0)` | `PR[98]=P[1]`, `PR[98,1]=PR[98,1]+R[4:Calc1]`, `PR[98,6]=(-90)`, `PR[97]=LPOS`, `PR[98,3]=...`, `L PR[98]` | A robtarget set from data that changes at run time is kept in a position register every assignment sets and every move reads, in any routine. `RelTool()` of it when its orientation is known at conversion time (after `Offs()` of a fixed point); `CRobT()` in the frames its `\Tool` and `\WObj` name, selected first; without them, in a routine whose moves have not selected frames yet, `PR[k]=LPOS` in the frames selected when it runs, as RAPID reads in the active tool and work object, those of the last move. A point whose assignment stays TODO is never moved to |
| a jointtarget read on the robot: `jNow:=CJointT()`, `jNow.robax.rax_3`, `MoveAbsJ jNow` | `PR[99]=JPOS`, `R[4:Calc1]=PR[99,3]+PR[99,2]` then `R[4:Calc1]=R[4:Calc1]*(-1)`, `J PR[99]` | Kept in a joint position register. Each axis is read with the measured conventions, the ABB value: rax_1 = J1, rax_2 = J2, rax_3 = −(J3+J2), rax_4 = −J4, rax_5 = −J5, rax_6 = 180−J6 (−J6 with `"tool_pin": "+x"`; the raw FANUC joint with `"joint_mapping": false`), with a warning. `MoveAbsJ` to it is a joint move to the register, whatever tool is selected; a copy is `PR[m]=PR[k]`. External axes, writing an axis and a jointtarget set to a constant stay TODO. Measured on both controllers ([validation](validation.md#34-jointtargets-read-on-the-robot-run)) |
| `IF FALSE` / `WHILE FALSE`, `TEST` on a constant | a remark | Code switched off by hand: left out, `IF TRUE` converted without a test, a `TEST` on a constant as the branch it takes |
| comments | `!remark` | Split to 32 characters, accents folded to ASCII |

**Reported as TODO**:
- routines with other parameters (a frame used other than to move with or in a MoveAbsJ, a tool passed
  by reference the routine changes other than in its tframe, a pose the routine changes, an optional tool, speed or zone, a record used whole, a speed or zone used in a `MoveC` or other than to move with), a
  string argument only known at run time, a VAR array no program sets indexed at run time, an array of a
  routine the routine changes, arrays of bools, strings and points the programs change, a
  point parameter passed on with `RelTool()` (TP has no pose product), `FUNC` whose body does not
  convert in full (other than those [copied into their calls](#frames-and-points-the-programs-compute) and those
  [you provide](#programs-you-provide));
- frames computed from data that changes at run time, with that data and where it changes; `RelTool()` of a
  point whose orientation is only known at run time; with a stationary tool and a work object the robot holds, a
  point only known at run time and a work object moved by a mechanical unit;
  frames **measured on the robot** (`CRobT`, a calibration), with what reads the robot; a position read on
  the robot that is not kept in a position register (an external axis of a `CJointT()`, a `pos` from
  `CPos()`), saying what TP reads;
- payload changes (`tool.tload`), to redo with the FANUC `PAYLOAD[n]` schedules;
- `AccSet` and `VelSet` that slow the robot down (dropping them would run it faster than the ABB), a
  `SetAO` without its scale; interrupts a condition monitor cannot watch (`ITimer`, `IError`, group and
  analog signals), `IDisable` / `IEnable`, a `TRAP` that moves the robot (it runs without a motion group), one that controls its motion
  without `--karel` (`StopMove`, `StartMove`, `ExitCycle`), `StopMoveReset`, `StartMoveRetry`;
- texts TP handles otherwise: a comparison where the texts could differ by case alone, `StrToVal` (TP
  reads 'ABC' as 0 and '12AB' as 12 where RAPID fails), `StrFind`, `StrMemb`, `StrOrder`, `StrMap`,
  `StrMatch` from another character than the first, a number with decimals written as a text, more than
  25 strings (listed), strings of records and arrays of strings, showing a text (`TPWrite`);
- analog inputs, error handlers beyond wait timeouts and the program's own errors (FANUC has no exceptions), `UNDO`, `GOTO`, a
  late-bound call whose name does not read as a text set to constants or a prefix and a number; string, point and other fields of records, arrays of records, a speed or zone field set to
  several values, a record of a routine that calls itself back or with fields other than `num` and `bool`;
- RAPID instructions TP has nothing for, under a cause of their own in the report, "RAPID instruction
  without a TP equivalent", each with why: files and serial channels (`Open`, `Write`...; text files are
  written with [`--karel`](#karel-programs---karel)), sockets,
  raw byte buffers, operator dialogs waiting for an answer (`TPReadFK`, `UIMessageBox`...), screens of
  the ABB pendant (`TPShow`), the ABB event log (`BookErrNo`, `ErrLog`...), system instructions
  (`GetSysData` where only the caller knows the active frame,
  `OpMode()`, `ActUnit`...: a TP program reads no system variable on the
  controller measured, where `R[1]=$MNUTOOLNUM[1]` loads but stops the program with VARS-034,
  [validation](validation.md#43-system-variables-read-by-tp-refused)), tasks meeting or sharing a semaphore
  (`WaitSyncTask`, `WaitTestAndSet`); what an operator dialog or a
  socket gave (`IF answer=resCancel`); a call to a routine of the backup that writes files or uses sockets
  or byte buffers, itself or through the routines it calls, saying which (`Ask, through SendLine, calls
  SocketSend`), and the `ERROR` handler of such a routine; a byte array handed to a socket or a file (a
  frame); a position a function of the backup gets over a socket (a camera); and calibration functions;
- world zones, under a cause of their own, "world zone or safety function: set up in DCS on the FANUC" (the
  checklist lists each zone to set up in DCS); a module `Load` names that the input does not hold, under "module
  loaded at run time, not in the input" (the analysis lists the files to add); the coordinated motion of several
  robots (`SyncMoveOn`...), `StopMove`, `StartMove` and `ExitCycle` without `--karel`, under "motion without a
  TP equivalent";
- a routine or data no module of the backup declares (a system module, an option, another task), under a
  cause of its own, "routine or data not in the backup", saying what to add, and the conditions on such
  data.

### Frames and points the programs compute

RAPID programs often build a frame rather than declare it: a tool made by a function from a base
tool and an offset, a work object whose `uframe` is copied from another one, a frame from three
points (`DefFrame`), a point put together from a pose. TP cannot do that arithmetic: `PR[1]=PR[2]+PR[3]`
adds component by component, W, P and R included, and TP has no pose product, no inverse and no angle
function ([measured](validation.md#15-frames-and-points-the-programs-compute)). So CrossArm works the
value out at conversion time, when it can be certain of it: every value it reads is

- a `CONST`, or a `PERS` / `VAR` that no program of any task changes: no assignment, no call that
  changes it through a `VAR`, `PERS` or `INOUT` parameter, no error handler, no `SetDataVal` on its type;
- or data the routine itself set earlier on every path to that point: set in one branch of an `IF`
  only, in a loop, or before a call that may change it, it is not known after.

A tool or work object computed that way is loaded where the RAPID computes it, `UTOOL[3]=PR[95]`,
from a position register `SETUP_FRAMES.LS` sets; each distinct value gets one register, the free ones
after the frame banks, from the top down (`frame_registers` in the mapping file pins them). A point
computed that way is moved to with its value. A function of the backup is run on the values when it
only computes (no instruction, no change to other data).

Anything else stays TODO, and the report says which input is not fixed and where it changes, or that
the value is **measured on the robot**: a calibration reading `CRobT`, and every frame derived from
it. TP can read the robot's pose (`PR[n]=LPOS`) but not compute a frame from it: such a frame is set
again on the FANUC with its frame setup (3- or 4-point user frame, 6-point tool frame), or computed while the
robot runs by CrossArm's KAREL programs when it comes from `PoseMult`, `PoseInv`, `RelTool` or `DefFrame`
([`--karel`](#karel-programs---karel)).

Calibration routines often set a tool or a work object part by part, from what they read on the robot,
then build other frames from it. CrossArm follows each frame field by field, so what one field changes does
not make the others unknown, and writes at run time what TP can:
- a frame written part by part (`wTable.uframe.trans := pCal.trans`, `tGun.tframe.trans.z := nLen`): the frame
  read back from the controller (`PR[91]=UFRAME[3]`), its parts written (`PR[91,1]=PR[97,1]`...), then loaded
  (`UFRAME[3]=PR[91]`), where the RAPID writes it;
- a frame copied (`wB.uframe := wA.uframe`), to a frame past the controller's limit too (its bank register);
- a FUNC of the backup that builds a tool, a work object or a pose from such a frame, its body only
  assignments, pose functions and a final `RETURN`: its body is written at each call, in TP when the base
  frame's orientation is known (`PR[91,2]=PR[91,2]+25`), else with `--karel`. The FUNC is copied, not called:
  convert again after it changes (the report says at how many calls each was copied);
- a function you provide as a program (`external_routines` with `"returns"`), its result read back from the
  register it writes ([programs you provide](#programs-you-provide)).

A tool or work object set at run time that no move selects and no program reads (a routine that computes it and
only keeps it, for a later version of the cell) needs nothing on the FANUC: the lines setting it are remarks, with
a warning "nothing written on the FANUC", not TODO. One read anywhere (in an expression, passed as an argument,
or by `GetDataVal` of its type with a name worked out at run time) is converted or left TODO as before. A tool or
work object no move selects, from which one the moves select is computed at run time, is kept on the robot
(`PR[k]=UTOOL[n]` reads it back) and numbered where it is first read.

## Reading the report

`crossarm_report.html` is one page, with nothing to install or download: it works offline, in light
or dark, and prints. It is built as a cockpit: what to read first is open, the rest stays folded until
asked for, and a long list is laid out only when its section is opened, so a large backup opens as fast
as a small one.

A line stays at the top of the page: the decision, the share of the RAPID converted, the TODO, the
blocking causes, the points to touch up, the CrossArm version and the date of the conversion, the view and
the print buttons; the menu is under it. The **view** chooses how much opens:
- **Synthesis**: the analysis alone, the rest one line per section;
- **Integrator**: also the checklist, its groups one line each with their counts and the next items to
  do (**Show all** for every item), the items to review and the program folders;
- **Detail**: everything open.

The view is kept in the browser. A link such as `#todo&cause=...&prog=...` opens the items to review
filtered, and every count of TODO in the page leads to that list. Its menu leads to:
- **Analysis**, first: the decision and what to do first ([the analysis first](#the-analysis-first));
- **Taught positions**, when converting again with `--keep-taught`: each point kept, to touch up again,
  new or gone, with how far its touch-up is from the theoretical point and why, filtered by status, the
  programs folded, each point linked to its RAPID line
  ([converting again](#converting-again-keeping-the-touch-ups));
- **Summary**: programs ready as is, the TODO by cause (a cause clicked filters the list below), and
  the share of the RAPID converted;
- **Checklist**: the commissioning, in the order the cell is brought up: load the programs (the KAREL
  programs first with `--karel`, then the `.LS`, or the `TP` folder), frames and tools with their values, payloads, the
  safety and world zones to set up in DCS, I/O to map, registers, flags and
  timers with their initial values, TODO lines to finish by hand, points to touch up, motion to check
  (each zone's CNT, the speeds), other assumptions, and the programs to provide
  ([programs you provide](#programs-you-provide)). It is folded until opened, with its number of
  items. Each item links to the lines that use it. Ticks are kept in the browser, for that report
  (an item whose values change in a new conversion comes back unticked); "hide the items done",
  "Untick all", and "Print the checklist" prints it alone, boxes ticked or empty;
- **Items to review**: every TODO and warning, filtered by kind, cause and program, or searched, 50 at a
  time, each leading to its line; **Export CSV** writes what the filters keep (program, RAPID line, kind,
  cause, family, who acts, detail) for a spreadsheet;
- **RAPID and TP**: the programs in folders, by the start of their names (or by RAPID module), each
  folder and program with its counts of TODO and warnings, the programs with TODO first, those ready as
  is in one line. A program opens on its TODO and warnings, two lines around each, the lines converted
  between them one click away (**Full program** shows it all); lines repeating the same warning are
  folded behind one line. Its RAPID routine and its TP are side by side, line by line, the TP line
  numbers those of the `.LS`; a TODO followed from the items to review highlights its RAPID line and the
  TP lines written from it. Each program also says what it calls of CrossArm's KAREL programs, the
  FUNCs copied into it and the routines you provide;
- **Points**: one line per program, its points in a table when opened, searched by name;
- **Details**: the rest of the report, as in `crossarm_report.md`, which stays for reading as text.

Without JavaScript, the analysis is shown and the rest is in `crossarm_report.md`.

Two print buttons: **summary (2 pages)** prints the analysis alone, **site checklist** every item of
the checklist, to tick on paper. The checklist also exports as CSV (group, item, values, ticked).

### The analysis first

A large backup produces hundreds of TODO entries that come down to a handful of causes, so the report
(the `.md` too) opens with an analysis, to read in a minute, before the detail:
- **the decision**: ready, workable or not ready, in one sentence, with the rule applied and the figures
  it was applied to printed under it. The rule is fixed, not a judgement: **ready** when every RAPID
  instruction is converted, nothing is left TODO and nothing is over the controller's capacity;
  **workable** when at least 85 % of the RAPID instructions are converted and at most 3 TODO causes are
  blocking; **not ready** otherwise. A cause is blocking when the robot's path or the cell's logic depends
  on something CrossArm cannot know from the backup: a frame or position measured or built while the robot
  runs, an interrupt, a search, a stationary tool CrossArm cannot write with the Remote TCP, a motion TP has
  no form for, a function provided as a
  program, a CrossArm internal error. It needs a solution designed on the FANUC side. Every other cause is
  work to plan, with a known fix the report gives (provide a module, map a signal, write a line by hand,
  redo an error handler or a dialog the FANUC way). "How this is decided" lists the blocking causes found;
- **the path to workable**, under the decision when it is not ready: the blocking causes to solve (the fewest
  that bring them down to the 3 allowed, those with the fewest TODO first, each a link to its TODO), the RAPID
  instructions to convert besides when less than 85 % are (solving those causes counts towards it), and,
  converted without `--karel`, the decision `--karel` gives when it differs ("With --karel and the KAREL option
  R632, the conversion is workable"). The window, the one-page summary and `crossarm_summary.json`
  (`causes_to_workable`, `instructions_to_workable`, `verdict_with_karel`) give it too;
- **what to do first**: 3 to 7 actions drawn from what is left, each with its detail, the exact number of
  TODO it concerns ("N TODO concerned", leading to them) and who acts: the FANUC integrator, the ABB
  backup (a module to add), a robot option, or "a later CrossArm version may help" (no date is given).
  The cosmetic TODO (operator messages cut or computed) are an action apart. The actions cover the
  resources over the controller's capacity, routines or data missing from the backup (with the
  `external_routines` candidates), the module files the programs load to add to the input, the safety and world
  zones to set up in DCS, the KAREL programs to load first (with `--karel`; without it, converting
  again with `--karel` when it would convert TODO), programs to provide, the blocking causes with their programs, error
  handlers to redo the FANUC way (not a CrossArm bug), what TP has no instruction for, then the points to
  touch up again and to touch up;
- **the main TODO causes**, five at most, each with its count, its share of the TODO, its family
  (calibration, frames, motion, I/O...) and an example; under them, what TP has no equivalent for apart
  from what a later CrossArm version may help with;
- **the share converted by area** (motion, I/O, program flow, data, calls, messages, error handling),
  with one sentence under it saying what that means for the cell;
- **the controller resources** only when one is over its limit or close to it (80 % used).

Links lead to the checklist, the items to review and the programs. The summary that follows ranks every
cause by how much code it blocks: two or three causes often account for most of the work left.

A TODO count says how many places need work, not how much of the backup is done: one TODO can stand
for one line or for a whole `IF` block. So the report also counts RAPID instructions, by area
(motion, I/O, program flow, data, calls, messages, error handling), and gives the share written as
TP. An instruction inside a block that became a TODO counts as not converted, and so do the routines
left out; the window shows the overall figure next to the TODO count. What TP has no instruction for
at all (files, sockets, operator dialogs...) is a cause of its own, "RAPID instruction
without a TP equivalent": work to redo another way on the FANUC, not a conversion still to come. A
routine or data that no module of the backup declares is one too, "routine or data not in the backup":
the backup to complete (a system module, an option, another task), not RAPID CrossArm cannot read.
World zones and safety functions are one, "world zone or safety function: set up in DCS on the FANUC", not
blocking: each is set up again and validated on the FANUC. A module loaded from the disk that the input does not
hold is one too, "module loaded at run time, not in the input": its file to add.

It also compares what the conversion allocated with what the controller holds. Numbers are handed
out from 1 up with no upper bound, so a large backup can ask for `UTOOL_NUM=19` when a standard
controller has ten tool frames. Frames past the limit are kept in position registers the robot does
not use, and loaded into one reserved number before each use; the report says which register holds
which frame. A controller can hold more frames, raised at a Controlled Start
(`$SCR.$MAXNUMUTOOL`, `$SCR.$MAXNUMUFRAM`): with that number under `limits` in the mapping file,
every frame is selected directly. When the conversion is over the capacity, the analysis proposes the
renumbering: the mapping keys to edit and the free numbers to give them.

With `--karel`, the analysis has a line saying which KAREL programs were called, from which programs and how
many times (or that none was used), and a "KAREL programs" section lists the programs called, what each does,
its arguments, the programs it is called from ("Called from") and the file to load, with the command to
compile them again for another software version. Without a licence, the HTML report shows the
evaluation-copy notice under the decision. The actions also point at the FUNCs copied into their calls
(convert again after a change), the result register of the functions you provide, and the frames kept in
position registers past the controller's limit.

The report also lists the frames and payloads to set up, the frames the programs compute and the
register each is kept in, the registers, flags and I/O used, every point, and how each speed and zone
was written ([speeds and zones](#speeds-and-zones)). The position registers CrossArm takes (the one
`SETUP_FRAMES.LS` works with, the frame banks, the computed frames) are counted against what the
controller holds, with those the robot's own programs use.

### Summaries and comparison with the previous conversion

Each conversion writes, next to the report, `crossarm_report_summary.md`, the report on one page (the
decision, the figures, the causes, what to do first and who acts, the capacity, `--karel`, the licence),
and `crossarm_summary.json`, the same figures in machine form: CrossArm version, date, backup, task, a
fingerprint of each RAPID file, the options used, the TODO and warnings by cause, the share converted by
area and the decision.

Converting again compares with the previous conversion of the same input: CrossArm reads the
`crossarm_summary.json` of the output folder, or else of the latest `crossarm_<name>` folder next to the
input, before writing anything. The analysis (HTML and `.md`), the summary, the log and the window then
give the TODO, the warnings and the share converted then and now, the causes gone and new, and the
options that differ, and the programs changed (the same comparison as
[`crossarm diff`](#comparing-two-conversions-crossarm-diff)). The RAPID files decide, never the folder's name: when some of them changed, the
comparison says how many differ and labels its figures accordingly; a conversion with no RAPID file in
common, or of another task, is not compared. An older output folder, without `crossarm_summary.json`, is
not compared either.

## Numbering: mapping file and target robot

### The mapping file

Register, I/O and frame numbers are allocated automatically in order of first use. That almost
never matches the target cell, so **every conversion writes the numbering it used** to
`crossarm_mapping.json`, next to the report. Edit the numbers to the ones the controller already
has, then convert again with `--map` on that file:

```bash
crossarm convert backup/                                  # writes crossarm_mapping.json
crossarm convert backup/ --map crossarm_<name>/T_ROB1/crossarm_mapping.json
```

On a large backup that file comes out with dozens of numbers already filled in — signals,
frames and registers — which is the part nobody wants to transcribe by hand. Keys starting with
`_` are ignored, so the file can explain itself. Given back its mapping file, a later 1.x version
gives the same numbers ([what 1.x keeps](../CHANGELOG.md#100--2026-09-26)). Without it, the numbers
allocated automatically can shift from one version to the next, as more RAPID is converted: keep the
mapping file of a conversion whose programs are on the robot, and give it back to the next one.

A mapping file can also be written from scratch, with only the keys you care about:

```json
{
  "registers": {"nCycles": 10},
  "digital_outputs": {"DO_GripperClose": 3},
  "uframes": {"wobjFixture": 2},
  "utools": {"tGripper": 1},
  "joint_speed_ref_mm_s": 4500,
  "zone_mapping": "measured",
  "config_mapping": true,
  "joint_mapping": true,
  "tool_pin": "-x",
  "group_outputs": {"goStatus": 1},
  "analog_outputs": {"aoGlueFlow": 1},
  "analog_scales": {"aoGlueFlow": 409.5},
  "timers": {"ckCycle": 1},
  "payloads": {"tGripper+lBox": 9},
  "point_registers": {"PickAt.pPick": 90},
  "point_arrays": {"pSlot": 80},
  "number_arrays": {"nTorque": 190},
  "flag_arrays": {"bSlotFull": 1001},
  "programs": {"PickPart": "PICKPART", "CROSSARM.TEXT": "CA_TEXT"},
  "string_registers": {"sState": 3, "CROSSARM.TEXT": 25},
  "tpwrite_values": "text",
  "program_name_max_length": 8,
  "limits": {"UFRAME": 9, "UTOOL": 10, "R": 200, "PR": 100, "F": 1024},
  "reserved": {"DO": [1, 2, 3], "UTOOL": [1]},
  "move_routines": {"MoveL_Side": true},
  "frame_registers": {"10,-5,215,0,0,25": 95},
  "external_routines": {"WriteLog": {"program": "WRITE_LOG"}}
}
```

- In `registers`, the FOR counters of a routine and the copies of its parameters are named after it
  (`MAIN.i`), and the registers CrossArm uses itself `CROSSARM.` and their use (`CROSSARM.TESTVALUE`,
  `CROSSARM.NUMBERINDEX`): two routines counting with `i` keep a register each. A file written by 1.0
  to 1.2 names them by their RAPID name only (`i`); such a name still pins the first register of that
  name, so the file gives the numbers it gave.
- A `num` or `bool` of a routine with the name of module data, or of data of a routine it calls or that
  calls it, has its own register or flag, named after the routine (`MAIN.nCount`). Up to 1.9 it shared the
  other's number; a file written then names it by its RAPID name, which pins the module data.
- A field of a record is named by its path in `registers` or `flags` (`"rCell.state": 12`), a
  field of a routine's own record by the routine's program, the data and the field (`"COUNT.t.n": 3`).
  A field the file does not name is numbered after every number it pins, so that a file written before
  records were converted keeps its numbers free.
- `string_registers` gives the string register of each string the programs change (`Routine.name` for
  a routine's own), and the scratch ones: `CROSSARM.TEXT`, `CROSSARM.TEXT2`, and `CROSSARM.TRAPTEXT`,
  `CROSSARM.TRAPTEXT2` for what a TRAP runs, taken from the top. `limits.SR` (25) is written when strings
  are used. A register only the statements converted with texts use is numbered from the top down
  (`R[200]`...), so that the other programs keep the numbers earlier versions gave them.
- `CROSSARM.CONDITION.<ROUTINE>.L<line>`, in `flags` (in `registers` for a `TEST` or a `FOR` bound), is the flag
  of a condition CrossArm could not write, left for you to set (since 1.12; a `FOR` bound since 1.13): pin it to a
  number your cell keeps free.
- `CROSSARM.FOR.<ROUTINE>.L<line>.FROM` / `.TO`, in `registers` (since 1.13), hold a `FOR` bound worked out
  before the loop.
- `CROSSARM.STOPPED` and `CROSSARM.STOPMOVE.<INTERRUPT>`, in `flags` (since 1.14, with `--karel`): the robot
  stopped by a `TRAP`, and the input a stopping `TRAP` waits for as last read. `CROSSARM.STANDSTILL`, in
  `point_registers` (since 1.14): the position register of the zero incremental move `WaitRob \InPos` is
  written as.
- `<PROGRAM>.<FUNC>.result`, in `string_registers` (since 1.14): the string register a FUNC giving a text
  writes its result in, for that calling program, as in `registers` or `point_registers` for a num or a point.
- A stationary tool used with a work object the robot holds is a user frame (`uframes`), that work object a tool
  frame (`utools`), as the Remote TCP selects them (since 1.13). A file written by 1.12 that numbered them the
  other way keeps those numbers reserved, unused.
- `limits` is what the controller actually holds; the report flags any resource the conversion
  allocates past it. The defaults above are those of a standard controller — options raise several
  of them, so check yours and adjust. A frame number in `utools` / `uframes` past `limits.UTOOL` /
  `limits.UFRAME` is a frame kept in a position register (a bank), loaded into the reserved number before
  use, as the file CrossArm writes means it. Versions 1.0.0 to 1.7.0 selected such a frame by its number when
  the file was given back (`UTOOL_NUM=11`, which the controller refuses): convert again with the same mapping
  file.
- `task`, written for a backup of several robot tasks (each task folder of the output has its own mapping
  file): the task the file was written for. Given back to the whole backup, its `programs` name that task's
  programs only, and the other tasks keep their own names. A file without it is recognised by the task
  folder it is read from, or by the routines it names; otherwise the report warns and asks for `"task"`.
  Registers, I/O and frames are named by their data and apply to every task, as before.
- `reserved` lists numbers already in use when you know them but have no backup of the controller
  to hand.
- `joint_speed_ref_mm_s`, `zone_mapping` and `motion_profile`: see [speeds and zones](#speeds-and-zones).
- `tool_pin`: see [the tool on the flange](#the-tool-on-the-flange).
- `move_routines` is for the integrator's own move instructions: a routine taking a point, a speed,
  a zone and a tool that makes one `MoveL` with them, and does something else too, such as
  choosing a station before moving. Converting a call as the plain move leaves that out, so it is
  your decision:
  the generated mapping file lists these routines set to `false`, the report says what each one
  does besides the move, and `true` converts their calls. In the window, **choose which to
  convert** in the result does the same with check boxes.
- `analog_scales` gives, per analog output, the FANUC counts for one unit of the RAPID value: a
  FANUC `AO` takes the module's counts (0-4095 for 0-10 V on many modules, see its manual), RAPID a
  logical value. `SetAO aoGlueFlow,4.5` with 409.5 is `AO[1]=1843`. The generated file lists each
  analog output with `null`: until a number replaces it, `SetAO` on that signal stays TODO.
- `payloads` gives the payload schedule of a tool holding a part (`GripLoad`), as `tool+load`.
- `point_registers` gives the position register each point or pose parameter is passed in, as
  `Routine.parameter`; `CROSSARM.POINT` is the one a routine offsets its point in (`Offs()`).
- `point_arrays` and `number_arrays` give the first of the consecutive position registers, or
  numeric registers, an array indexed at run time is kept in; `flag_arrays` the first of the
  consecutive flags an array of bools the programs change or index at run time is kept in.
- `programs` gives the TP name of each program written that other programs call or arm: a routine by
  its name, an interrupt's condition program by the interrupt's (its relay `iStop.relay`), and
  `CROSSARM.TEXT` the program loading texts. Without it, a program whose name the FANUC robot already
  has takes a suffix (`PICK_2`); given back, the file keeps the names it gives, even when the robot has
  a program of that name by then (the report says so): the programs already loaded call those names.
- `frame_registers` gives the position register that keeps each
  [frame the programs compute](#frames-and-points-the-programs-compute), by its value X, Y, Z, W, P, R
  as the report writes it. The generated file lists them; change a number to a register the robot
  does not use.
- `external_routines` names the TP or KAREL programs you provide in place of routines CrossArm cannot
  write: see below.

### Programs you provide

Some RAPID routines CrossArm cannot write: one no module of the backup declares (a system module, an
option, another task holds it), or one that reads or writes files, uses sockets or packs byte buffers,
itself or through the routines it calls. Such a routine can be a program written on the FANUC side, in TP
or KAREL, named in the mapping file:

```json
{
  "external_routines": {
    "WriteLog": {"program": "WRITE_LOG"},
    "GetPart": {"program": "GET_PART", "arguments": ["num", "string", "INOUT num"]}
  }
}
```

Each call is then written `CALL WRITE_LOG(args)`, its arguments passed as CrossArm passes them to the
routines it converts (numbers, registers, texts up to 38 characters, 1 or 0 for a switch, a frame by its
number), and the routine is not written. The report has a **Programs to provide** section and the
checklist a group of the same name: for each program, its arguments in order (`AR[1]`, `AR[2]`...) with
their RAPID types, the calls, and the num RAPID reads back, which the program writes in the register named
before it ends (the caller reads it back after the `CALL`, as from the routines CrossArm converts).

- `arguments` is for a routine the backup does not declare, which has no parameter list: its arguments are
  otherwise typed from what the calls pass. Types: `num`, `bool`, `string`, and `INOUT num` for a num
  RAPID reads back; `null` where not known. The parameters of a routine the backup declares are read from
  it: num, bool, string, switch, tool and work object.
- Every conversion writes the candidates in its mapping file, each with `"program": null` and a `_why`:
  nothing changes until a program name replaces `null`. Keys starting with `_` are ignored.
- A program name follows the rules of `programs` (a letter, then letters, digits and `_`, at most
  `program_name_max_length`), and cannot be a name `programs` gives a program CrossArm writes: the
  conversion stops with a clear error otherwise.
- `"robtarget"`, `"pos"` and `"pose"` in `arguments` pass a point or a pose by the number of the position
  register it is in (a point known at conversion time is copied into one first, `PR[k]=P[j]`).
- What TP cannot pass stays TODO, with why: a speed or a zone, a record, an array, data passed by
  reference other than a num.

A function (`FUNC`) can be provided too. `x := F(args)`, F returning a num, pos, pose or robtarget, becomes
`CALL PROG(args,k)`: the last argument is the number of the register the program writes its result in,
`R[AR[n]]` for a num, `PR[AR[n]]` for a pose or a robtarget (a pos: its x, y, z, `PR[AR[n],1..3]`), and the
caller reads it from there after the `CALL`. For a function the backup does not declare, `"returns"` gives its
type:

```json
{
  "external_routines": {
    "FitRing": {"program": "FIT_RING", "arguments": ["robtarget", "robtarget", "num"], "returns": "pose"}
  }
}
```

The mapping file CrossArm writes offers the functions missing from the backup this way, inactive until a
program name is filled in; the report's analysis names the result register of each. Measured on ROBOGUIDE
with four provided functions ([validation](validation.md#42-functions-the-integrator-provides-run)).

A `.LS` calling a program the robot does not have loads; run, it stops on that `CALL` (INTP-222). Measured
on ROBOGUIDE with three provided programs ([validation](validation.md#35-programs-the-integrator-provides-run)).

### The FANUC robot in place

A migration lands on a robot that already has tool frames, registers, I/O and programs. Give
CrossArm that controller's backup and it works around them:

```bash
crossarm convert abb_backup/ --fanuc fanuc_backup/       # folder, .zip or .LS files
crossarm convert abb_backup/ fanuc_backup/               # the same: FANUC programs are recognised
```

In the window, choose it in step 2 or drop both backups together. The FANUC programs are not
converted; they are read with the `.LS` parser for every UFRAME, UTOOL, R, PR, F, DO, DI, GO and GI
number they touch, and for their names. Automatic numbering then never lands on those, a program
that would replace one of the robot's is renamed, and the report's capacity table gains a
**Taken** column. A number you pin in the mapping file onto a taken one is kept — often it is the
same physical signal on the new cell — but reported, with the programs that already use it.

CrossArm also reads the robot model in that backup (`orderfil.dat`, `dcsvrfy.dg`), to use the speeds
and zones measured on its series.

## The tool on the flange

Simulation shows where each controller puts its flange frame, not where a tool sits on the metal.
That comes from the makers' manuals:

| | ABB IRB 6700 | FANUC M-20iD/25 |
|---|---|---|
| mounting | Ø160 pitch circle, 11 × M12, one Ø12 H7 guide pin hole | Ø64 pitch circle, 14 × M4, two Ø4 H7 pin holes |
| pin hole | up at the calibration position: **−x** of `tool0` | on **+x and −x** of the faceplate frame (x up at all axes 0) |

The flanges have nothing in common, so an ABB tool goes on a FANUC robot through an adapter plate,
and the plate decides which way round the tool sits. With the measured axis conventions, the two
flange frames coincide in space for the same TCP pose, so the FANUC hole on −x is where the ABB pin
was: that is CrossArm's default, the tool frames as they are (`"tool_pin": "-x"`). ISO 9409-1 puts
the pin of a standard flange on +x; with the pin there (`"tool_pin": "+x"`), the tool is half a turn
about z from the flange frame, and CrossArm turns every tool frame and payload centre (x and y change
sign), the J6 turn number and the J6 of joint targets (`-J6` instead of `180 - J6`). The report says
which one was used. Sources: IRB 6700 product manual (3HAC044266-001, *Tool flange, standard*),
M-20iD mechanical unit operator's manual (B-84074EN, fig. 3.1 (b) and 4.1 (a)).

## Speeds and zones

Neither has an exact equivalent between the two brands, and both depend on the robot, so CrossArm
converts them with a **motion profile measured** on both simulators
([validation](validation.md#12-speeds-and-zones-measured-on-both-robots)):

- **Linear and circular moves** keep their speed in mm/s: at the same speed they take as long on
  both robots.
- **Joint moves**: `%` = RAPID TCP speed / the TCP speed a J 100 % move reaches on the target robot
  (`joint_speed_ref_mm_s`): 4,500 mm/s on an M-20iD/25, 3,400 on an R-1000iA/80F, 2,000 on an
  R-2000iC/190S. A joint move can take 20 % more or less time than on the ABB, depending on the path.
- **Zones**: a RAPID zone rounds a corner by about the same distance at any speed; a CNT by more the
  faster the move. So each zone is written as the smallest CNT that rounds a right-angle corner as
  much as the RAPID zone at the move's speed: on an M-20iD/25, `z10` is `CNT97` at 200 mm/s,
  `CNT54` at 500, `CNT31` at 1000. Into a faster move the FANUC rounds more, so there the CNT is
  matched at the next move's speed (looking past outputs and remarks). Where even `CNT100` rounds
  less than the RAPID zone, CNT100 is written and the report says so: the FANUC path stays closer to
  the point.

The report gives, for each zone and speed used, the CNT written and both corner cuts.

**Which profile.** Given the FANUC robot's backup, CrossArm reads its model and takes the profile
measured on that series: M-20iD (and the ARC Mate 120iD, the same arm), R-2000iC or R-1000iA. For
any other robot it keeps the M-20iD/25 profile and says so, in the report and the window: another
arm can differ by twice as much. [tools/probe_motion.py](../tools/probe_motion.py) measures a new
profile in about 15 minutes of simulation, and `motion_profile` in the mapping file (the output of
`probe_motion.py fit`) brings it in. `"zone_mapping": "linear"` goes back to the old rule,
`CNT = zone radius x cnt_per_mm`.

**How close.** The points are exact; how the robot moves between them cannot be. CrossArm aims for a
path within 10 mm of the ABB's, since the points are touched up on the robot anyway. Measured, it
stays within 4 mm: on the way down onto a part the FANUC keeps to the line at least as long as the
ABB, and the largest gap is a zoned reversal (down and back up through a zone), which turns up to
4 mm shorter of the bottom ([validation](validation.md#13-the-path-where-zones-matter)).

## FAQ

### How do I convert an ABB RAPID program to FANUC TP?
Download [CrossArm.exe](https://github.com/LeroyDu56/CrossArm/releases/latest), choose the ABB backup
(folder or `.zip`) or the RAPID modules, optionally the backup of the FANUC robot the programs will
run on, and click **Convert**. The `.LS` programs, an HTML report and a numbering file are written
next to your input. From the command line: `crossarm convert abb_backup/ --fanuc fanuc_backup/`
([the window](#the-window), [command line](#command-line)).

### Can RobotStudio or ROBOGUIDE convert programs between ABB and FANUC?
RobotStudio works in RAPID and ROBOGUIDE in TP and KAREL; neither is meant to translate the other
brand's programs. Offline programming tools generate programs for many brands from a path you draw;
translating an *existing* program — its logic, its I/O, its data — is a different job. CrossArm does
that job, and ROBOGUIDE is then the place to check its output before it goes to the robot.

### What is a FANUC `.LS` file?
The text form of a FANUC TP (teach pendant) program: a header, numbered instructions and the
positions they use. The controller runs the compiled `.TP`; ROBOGUIDE compiles a `.LS` into it, and
so can a controller that accepts ASCII programs (the ASCII Upload option). CrossArm writes `.LS` files
and can read them back byte for byte; for a controller without that option, it has FANUC MakeTP,
installed with ROBOGUIDE, make the `.TP` too ([binary .TP programs](#binary-tp-programs)).

### Are the converted programs ready to run on the robot?
No, and CrossArm says so on every report. They are a starting point for commissioning: set the tool
payloads, check tool and user frames, check reachability on the new robot model, work through every
TODO, and touch up the points. ROBOGUIDE is the right place to do that before the real robot.

### What happens to the touched-up points when the ABB program changes?
Convert the new backup with `--keep-taught` (or step 5 of the window), giving it the robot's programs
as they are now and the earlier CrossArm output: each point touched up on the robot keeps its taught
value, unless its ABB position or its frames changed; those are written theoretical again and listed to
touch up again. A conversion made before 1.6 wrote no `crossarm_points.json`: convert that old backup
once with 1.6 or later to get one ([converting again](#converting-again-keeping-the-touch-ups)).

### Why not 100 %?
Three reasons, and the report gives each `!TODO` its cause.
- **What TP cannot do** without KAREL or a robot option (`--karel` converts poses computed at run time
  and text files): files, sockets and raw byte buffers; an
  operator dialog that waits for an answer; more than 25 string registers; an event log;
  trigonometric functions of data that changes at run time; setting some outputs in the middle of a
  corner path; turning positions the robot measures (a calibration, a search on either edge of an
  input) into a frame. A routine using files or sockets can be replaced by a TP or KAREL program written
  on the FANUC side: the mapping file's `external_routines` makes its calls `CALL` that program
  ([programs you provide](#programs-you-provide)).
- **What CrossArm does not convert yet:** error handlers for the errors of the system (`ERR_...`; the
  errors the program raises itself are converted since 1.10); data the programs work out other than as
  constants; routines taking parameters of other types (optional points, poses and tools); some conditions;
  arrays of strings.
- **Programs that are not complete:** a library using data or routines declared in another project
  cannot be resolved, by CrossArm or by RobotStudio; the report lists them as "routine or data not in
  the backup".

### How close to the ABB is the converted program?
The points are exactly the ABB's: the FANUC flange lands within 0.004 mm and 0.001° of where the ABB
put it. How the robot moves between them cannot be exact (a CNT is not a RAPID zone), so CrossArm
aims for a path within 10 mm of the ABB's. Measured against an IRB 6700 (corners on three FANUC
robots; approaches, retracts, reversals and zigzags on two), it stays within 4 mm, and on the way
down onto a part the FANUC keeps to the line at least as long as the ABB.

### How are ABB robtargets converted to FANUC positions?
The quaternion becomes W, P, R (fixed-axis XYZ angles), the position stays in millimetres in the
user frame, and ABB `confdata` becomes a FANUC `CONFIG` string through conventions measured on both
controllers. `Offs()` and `RelTool()` are resolved at conversion time; `MoveAbsJ` joints are mapped
axis by axis (the FANUC J3 is absolute, the wrist axes turn the other way).

### How does CrossArm number registers, I/O, frames and programs?
Automatically from 1, with one numbering per controller shared by all robot tasks. Given the backup
of the FANUC robot in place, it leaves that robot's numbers and program names alone. Every run
writes `crossarm_mapping.json`: edit it and convert again to use your cell's own numbers
([numbering](#numbering-mapping-file-and-target-robot)).

### Does my backup leave my computer?
No. CrossArm runs entirely offline, reads only the files you give it and writes its output next to
them.

### What does the diagnostic report contain?
Counts only: CrossArm and RobotWare versions, ABB options, how often each RAPID instruction and function is used
and converted, the causes of TODO, the share converted per task, signal counts by type, CrossArm's own errors.
Never a name, comment, text, number or path of the backup ([docs/diagnostic.md](diagnostic.md)).

### Which versions are supported?
RAPID from RobotWare 6 and 7 backups (`.mod`, `.modx`, `.sys`, `.sysx`, `.prg`). On the FANUC side,
the `.LS` format as FANUC controllers and current ROBOGUIDE versions export it. The conventions
were measured against an IRB 6700 on an M-20iD/25, an R-2000iC/190S and an R-1000iA/80F; other
models should be checked in ROBOGUIDE.

### What changes when I upgrade to 1.17?
A `ufmec` is ignored when `ufprog` is TRUE, `GetDataVal` then `SetDataVal` of one name changes only the fields
set in between, `RelTool()` of a known point displaced or turned about one axis at run time is an `L P[k] ...
Tool_Offset,PR[m]`, and pose parameters are passed in a position register (so position registers may be numbered
differently without a mapping file). `crossarm kit`, `convert --kit` and `crossarm fleet` are new. Mapping files and
the command line keep working. What to do: [upgrading to 1.17](#upgrading-to-117).

### I have twenty cells with the same library: do I convert it twenty times?
No: convert the library once with `crossarm kit`, complete its TODO once, and convert the cells with `--kit` (or the
whole line with `crossarm fleet`). Each cell takes the kit's programs and numbers for the routines whose RAPID is the
kit's, and says which routines differ. [Migrating a fleet of cells](fleet.md).

### What changes when I upgrade to 1.16?
No conversion changed. `convert --pack` writes a commissioning pack, `crossarm diff` compares two conversions,
`convert` prints each task's verdict, and `--keep-taught` no longer takes a task folder or a pack given on its own
for the robot's programs. Mapping files and the command line keep working. What to do:
[upgrading to 1.16](#upgrading-to-116).

### What changes when I upgrade to 1.15?
A `TPWrite` value known at conversion time is written into the `MESSAGE`; with `--karel`, one known at run time is
shown on the USER screen by CrossArm's KAREL program `CA_TPWRITE`; remarks are held to the 32 characters the
controller keeps; a point on J6 = 180 moved to with a tool kept in a bank register gets the right turn. Mapping
files and the command line keep working. What to do: [upgrading to 1.15](#upgrading-to-115).

### What changes when I upgrade to 1.14?
`StopMove` / `StartMove` and `ExitCycle` convert with `--karel`; `WaitRob \InPos` after a move through a zone is
a zero incremental FINE move; a routine given a tool by reference that sets its tframe is passed the tool's
number; a FUNC giving a text is a TP program; world zones and modules loaded from outside the input are TODO under
causes of their own; the analysis says what stands between not ready and workable. Mapping files and the command
line keep working. What to do: [upgrading to 1.14](#upgrading-to-114).

### What changes when I upgrade to 1.13?
An optional `num`, `bool` or `string` parameter is passed as two arguments; a `FOR` bound is worked out in a
register of its own; a module loaded and a frame set but never used are remarks; a stationary tool with a work
object the robot holds is written with the Remote TCP (option J624). Mapping files and the command line keep
working. What to do: [upgrading to 1.13](#upgrading-to-113).

### What changes when I upgrade to 1.12?
An `IF`, `WHILE` or `TEST` whose condition TP cannot write is written with its blocks, skipped by a jump until you
set its condition; the number of TODO can go up, as the blocks once lost show their own. Mapping files and the
command line keep working. What to do: [upgrading to 1.12](#upgrading-to-112).

### What changes when I upgrade to 1.10?
Mapping files and the command line keep working. Two changes can make a program converted again differ: data of
a routine with the name of module data get their own register (a fix since 1.0), and the end of an ERROR handler
stops the program as in RAPID. What to do: [upgrading to 1.10](#upgrading-to-110).

### Is CrossArm free?
Free for evaluation and other non-production use: development, testing, teaching and personal
projects. Production use —
programs that run on a real robot, conversions delivered to a customer, billed migration work —
needs a commercial licence: enzoleroy56@gmail.com. The price is on quote, per company; a licence is valid for
one year from its issue date, renewable. The steps, from the evaluation copy to the licence file:
[from evaluation to a commercial licence](../LICENSING.md#from-evaluation-to-a-commercial-licence).

### Can it convert FANUC to ABB, or KUKA and Yaskawa programs?
Not yet. CrossArm is built around a brand-neutral program model, and it can already read FANUC `.LS`
files back; other brands (KUKA KRL, Yaskawa INFORM) are on the [roadmap](#roadmap).

## Roadmap

Progress is measured as the share of RAPID instructions written as TP: on the three RobotWare
backups of the test corpus, written for testing in three integrators' styles and checked on the
controllers ([validation](validation.md#1-the-test-corpus)), 87 %, 93 % and 91 %; on public
open-source programs, about 65 %. What is left gives the order of the next steps:

1. Values only known at run time, and the conditions on them: what is left of them is spread over
   many forms, each found in few programs.
2. Calls whose arguments TP cannot take (an optional tool, a tool the routine changes other than in its
   tframe, a work object the routine changes).
3. Error handlers (`ERROR`, `RETRY`, `RAISE`) for the errors of the instructions the program calls (those
   it raises itself are converted since 1.10).
4. Frames and positions measured on the robot (calibration): TP cannot compute a frame. Those computed
   from fixed values, searches on one edge of an input, frames written part by part or copied, and FUNCs
   building them are converted; with `--karel` (1.7), those computed by `PoseMult`, `PoseInv`, `RelTool` or
   `DefFrame` too.

Done in 1.7: KAREL, as an option, for the poses computed at run time and text files. Done in 1.8: tools and
work objects computed by calibration routines (written part by part, copied, built by FUNCs, or by functions
the integrator provides). Done in 1.9: the report as a cockpit (decision and figures first, detail on demand,
actions saying who acts), a one-page summary, the comparison with the previous conversion, CSV. Done in
1.10: the backup's FUNCs as TP programs, the errors the program raises itself, `CrossArm.exe` on the command
line. Done in 1.12: an `IF`, `WHILE` or `TEST` whose condition TP cannot write keeps its blocks, the condition
left to the integrator. Done in 1.13: `FOR` bounds worked out at run time, optional arguments, module loads,
tools built by FUNCs from records, a stationary tool with a work object the robot holds (Remote TCP). Done in 1.14: the motion paused on an input and
cycles ended from a `TRAP` (with `--karel`), waits for the robot to stand still, calibration routines given the
tool to set, FUNCs giving a text, and the path from a not ready conversion to a workable one. Done in 1.15: every program
of the test corpus loaded in full and run on a FANUC controller in ROBOGUIDE, and `TPWrite` showing a value
(known at conversion time, or at run time with `--karel`). Done in 1.16: a commissioning pack for the USB stick,
`crossarm diff` between two conversions, and [a first cell in one day](first_cell.md). Done in 1.17: a standard
library shared by several cells converted once (`crossarm kit`, `convert --kit`) and a line of cells converted
at once with a report in counts (`crossarm fleet`, [fleet](fleet.md)). Sockets are
not planned: a routine using them can be replaced by a program the integrator writes
(`external_routines`). Further out: other brands behind the same program model (KUKA KRL, Yaskawa INFORM).

## How it works inside

```mermaid
flowchart LR
    subgraph ABB["ABB backup"]
        MOD[".mod / .modx / .sys"]
        EIO["SYSPAR/EIO.cfg"]
    end
    MOD --> LEX["lexer"] --> PAR["parser<br/>(error recovery)"] --> AST["RAPID AST"]
    AST --> EVAL["static evaluation<br/>robtargets, Offs, RelTool,<br/>speed / zone / tool / wobj"]
    EIO --> TR
    subgraph FANUC["target FANUC backup (optional)"]
        OLD["existing .LS"]
    end
    OLD --> LSP[".LS parser"] --> USED["numbers and names<br/>already used"] --> TR
    EVAL --> TR["translation<br/>+ measured conventions<br/>(W,P,R, CONFIG, joints)"]
    TR --> LS[".LS programs"]
    TR --> REP["crossarm_report.md<br/>frames, payloads, registers, I/O, TODO"]
    TR --> MAP["crossarm_mapping.json<br/>edit, then --map"]
    MAP -. "next run" .-> TR
    TR --> PTS["crossarm_points.json<br/>points written"]
    PTS -. "--keep-taught, with the<br/>robot's programs" .-> TR
    LS --> RG["ROBOGUIDE / controller"]
```

Pure Python, no runtime dependency. See also the [design notes](design.md) and the
[`.LS` format status](fanuc_ls_format.md).
