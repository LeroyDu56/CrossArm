# Upgrading

**What never changes in 1.x:** a mapping file written by an earlier version is read as before, and given back it gives the
same numbers; the command line keeps its commands and options ([what 1.x keeps](../CHANGELOG.md#what-1x-keeps)).

**What can change:** a program converted again may differ, because more RAPID is converted. This page lists those
differences, version by version, with what to do. Coming from an older version, read every section above yours.

**Before replacing programs already on a robot:**

1. Convert again with the `crossarm_mapping.json` of the first conversion (`--map`).
2. Keep the touch-ups with [`--keep-taught`](guide.md#converting-again-keeping-the-touch-ups).
3. See what changed, program by program, with [`crossarm diff`](guide.md#comparing-two-conversions-crossarm-diff).

**The number of TODO can go up** when you upgrade (1.12, 1.13 and 1.14 above all). A block or a routine once lost in one
TODO is converted, and what it holds that TP cannot write now shows as TODO of its own.

The lines of each version: [changelog](../CHANGELOG.md). Its full notes: [changelog, in detail](changelog_details.md).

## Upgrading to 1.18

Nothing changes in the programs, the mapping file or the command line.

- **The window is new** and needs Microsoft Edge WebView2, included in Windows 11 and most Windows 10. Without it the previous
  window opens.
- **CrossArm run from Python:** `pip install "crossarm[gui]"` adds the new window. The converter still has no dependency.

## Upgrading to 1.17

What changes in the programs:

- **A work object's `ufmec` is ignored when its `ufprog` is TRUE**, as RobotWare does. A work object the robot holds that
  names a unit now converts as a Remote TCP move with a stationary tool. *What to do:* read the report's J624 action if it
  appears.
- **`GetDataVal` then `SetDataVal` of the same name** changes only the fields set in between, so frames computed from the
  other fields are no longer left TODO.
- **`RelTool()` of a known point, displaced or turned about one axis by a value known at run time only**, is written with
  `Tool_Offset,PR[m]`. Turns about more than one axis at run time stay TODO.
- **A pose parameter is passed in a position register of its own.** *What to do:* give back the mapping file of the first
  conversion. Without it, position registers may be numbered differently.
- A tool a FUNC builds from a base tool whose load changes at run time now says why it is not known.

New: [`crossarm kit`, `convert --kit` and `crossarm fleet`](fleet.md), for cells sharing a standard library.
`crossarm_summary.json` gains a `"kit"` key when a kit is used.

## Upgrading to 1.16

No conversion changed: a program converted again comes out as with 1.15.

- New: [`convert --pack`](guide.md#commissioning-pack---pack) and
  [`crossarm diff`](guide.md#comparing-two-conversions-crossarm-diff). `convert` prints each task's verdict.
- **`--keep-taught`** no longer takes a task folder of an earlier output, or a commissioning pack, for the robot's
  programs. *What to do:* nothing, unless you gave such a folder to get the touch-ups back: give the robot's programs.

## Upgrading to 1.15

- **`TPWrite` showing a value.** A value known at conversion time is written into the `MESSAGE` text. With `--karel`, a
  value known at run time only is shown on the USER screen by the KAREL program `CA_TPWRITE`. *What to do:* with
  `--karel`, load `ca_tpwrite.pc` with the other KAREL programs, before the `.LS`.
- **Remarks are 32 characters at most**, the length the controller keeps.
- **A point exactly on J6 = 180 moved to with a frame kept in a position register** gets turn 1 in its `CONFIG`. It got
  turn 0, and the controller refused the move (MOTN-018).

## Upgrading to 1.14

- **`StopMove` / `StartMove` and `ExitCycle` convert with `--karel`.** *What to do:* load the two `.pc` with the other
  KAREL programs, before the `.LS`; pin `CROSSARM.STOPPED` and `CROSSARM.STOPMOVE.<INTERRUPT>` (in `flags`) to numbers
  your cell keeps free.
- **`WaitRob \InPos` after a move through a zone** is a zero incremental FINE move, which uses the position register
  `CROSSARM.STANDSTILL`.
- **A routine that calibrates the tool it is given by reference** is passed the tool's number. *What to do:* a program of
  your own calling such a routine passes the tool's number.
- **A FUNC giving a text known at run time only** is a TP program writing it in a string register.
- **TODO have new causes.** World zones: "world zone or safety function: set up in DCS on the FANUC". Modules loaded from
  outside the input: "module loaded at run time, not in the input" (add the files the analysis lists, and convert
  again). `SyncMoveOn` and the like: "motion without a TP equivalent". `WaitSyncTask` / `WaitTestAndSet`: "RAPID
  instruction without a TP equivalent". *What to do:* update a filter or a script that reads causes by name.
- `crossarm_summary.json` gains `causes_to_workable`, `instructions_to_workable` and `verdict_with_karel`.

## Upgrading to 1.13

- **An optional `num`, `bool` or `string` parameter is passed as two arguments**: 1 / 0 whether the call gives it, then its
  value: `Station 3\Speed:=200;` is `CALL STATION(3,1,200)`, `Station 4;` is `CALL STATION(4,0,0)`. *What to do:* a program
  of your own calling such a routine passes both, in that order.
- **A `FOR` whose bound is a calculation is converted**, the bound in a register `CROSSARM.FOR.<ROUTINE>.L<line>.FROM|TO`.
  A bound TP cannot work out is [left to you](conversion.md#conditions-left-to-you). *What to do:* pin the new registers to
  numbers your cell keeps free.
- **`Load`, `UnLoad` and the like of a module the backup holds** are remarks with a warning, no longer TODO. So is a frame
  set at run time that no move selects and no program reads.
- **A stationary tool with a work object the robot holds** is written with the Remote TCP. *What to do:* check that the
  robot has option J624, teach the user frame on the stationary tool's TCP and the tool frame on the part the robot
  holds. A mapping file written by 1.12 that numbered them the other way keeps those numbers reserved, unused.

## Upgrading to 1.12

- **An `IF`, `ELSEIF`, `WHILE` or `TEST` whose condition TP cannot write keeps its blocks.** The whole instruction used to
  be one `!TODO` remark. Now only the condition is left to you, and **nothing of the instruction runs until you replace the
  `JMP` before it**. *What to do:* for each item of "Conditions to set" in the report, write the test your cell makes, for
  example `F[1]=(DI[3]=ON)`, in place of the `JMP` ([conditions left to
  you](conversion.md#conditions-left-to-you)).

## Upgrading to 1.10

- **Data of a routine with the name of module data get their own register.** Since 1.0, they shared it with the module data
  (or with data of a routine they call, or that calls them), so either changed the other without warning. *What to do:*
  convert again, look for the new `ROUTINE.name` keys in `crossarm_mapping.json`, and give them your cell's numbers if it
  has its own. A key naming the data by its RAPID name keeps pinning the module data.
- **The end of an ERROR handler stops the program (`ABORT`), as in RAPID.** So does a `RAISE` in a routine without a
  handler. Before, the end of a wait's timeout handler ended the routine and the caller went on, which the ABB never did.
  *What to do:* if a program converted by an earlier version was commissioned around the old behaviour, check its handlers
  before replacing it.

## From older versions

- **1.0.0 to 1.7.0**: a mapping file with frames past the controller's limit selected them by their number
  (`UTOOL_NUM=11`), which the controller refuses. Convert again with the same mapping file.
- **Before 1.6**: a conversion wrote no `crossarm_points.json`. To keep the touch-ups of its programs, convert that old
  backup once more, with its mapping file, then convert the new backup with `--keep-taught`.
- **Before 1.5**: a condition with a negative constant was written bare (`IF R[1]>-30`). The controller loads it, but the
  program stops when the line runs (INTP-202). Convert again.
