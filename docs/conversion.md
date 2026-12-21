# What is converted

The reference for "what does this RAPID become in TP?". Look things up here; the way to use CrossArm is in the
[user guide](guide.md).

What CrossArm cannot write faithfully stays in the program as a `!TODO` remark, with its cause in the report. It is
never guessed. [What stays TODO](#what-stays-todo) lists it all in one place.

Three words used below:

- **Known at conversion time**: a constant, or data that no program of the backup changes. CrossArm writes its value.
- **Known at run time only**: data the programs change while they run (a counter, an input, a position read on the
  robot). CrossArm keeps it in a register.
- **Warning**: the line is converted on an assumption the report states, for you to check.

**On this page**

- Motion: [moves](#moves), [speeds and zones](#speeds-and-zones), [points worked out at run
  time](#points-worked-out-at-run-time), [searches](#searches), [stopping and starting the
  motion](#stopping-and-starting-the-motion)
- Frames: [tools, work objects and payloads](#tools-work-objects-and-payloads), [frames and points the programs
  compute](#frames-and-points-the-programs-compute), [stationary tool (Remote
  TCP)](#stationary-tool-and-held-work-object-remote-tcp)
- [Signals and waits](#signals-and-waits)
- Program flow: [IF, TEST, FOR, WHILE](#if-test-for-while), [conditions left to you](#conditions-left-to-you),
  [interrupts](#interrupts), [errors](#errors)
- Routines: [calls and arguments](#calls-and-arguments), [functions](#functions-func), [routines called by a computed
  name](#routines-called-by-a-computed-name), [modules loaded at run time](#modules-loaded-at-run-time)
- Data: [numbers and bools](#numbers-and-bools), [arrays](#arrays), [records](#records), [strings](#strings)
- [Operator messages](#operator-messages)
- [Tasks working together](#tasks-working-together), [world zones and safety](#world-zones-and-safety)
- [What stays TODO](#what-stays-todo)

## Moves

| RAPID | FANUC TP |
|---|---|
| `MoveJ` / `MoveL` / `MoveC` / `MoveAbsJ` | `J` / `L` / `C` / `J` with a local `P[n]` |
| the robtarget's quaternion | W, P, R (fixed-axis XYZ angles) |
| `confdata` | `CONFIG 'F/N U/D T/B, t1, t4, t6'` |
| `WaitRob \InPos` or `\ZeroSpeed` | after a FINE move, a remark; otherwise a zero incremental move (below) |
| `MoveLDO` / `MoveJDO` / `MoveCDO` to a fine point | the move, then `DO[1]=ON` |
| `ConfL`, `ConfJ`, `SingArea`, `CirPathMode` | nothing |
| `AccSet` / `VelSet` back to their defaults | nothing |
| a routine of yours that makes one move (`MyMoveL p10,v500,z10,tool1`) | the move itself, `L P[n] …` |

- **Targets.** `Offs()` and `RelTool()` are worked out at conversion time when their values are known. Joint targets
  and `CONFIG` follow [axis conventions measured on both
  controllers](validation_details.md#3-arm-configuration-measured-on-both-controllers).
- **`MoveAbsJ` with a stationary tool** is made with the tool already selected: a joint target does not depend on it.
- **`WaitRob`.** TP runs the line after a FINE move once the robot stands on the point: there is nothing to wait for.
  After a move through a zone, a call or a branch, it runs the next line too early (9.3 mm before a CNT100 point at
  100 mm/s, measured). CrossArm then writes `PR[k]=LPOS`, `PR[k]=PR[k]-PR[k]`, `L PR[k] 100mm/sec FINE INC`: the robot
  ends the move before on its point and stops there, 0.000 mm from it
  ([measured](validation_details.md#51-waitrob-after-a-move-through-a-zone-run)). In a `TRAP`, TODO.
- **`MoveLDO` and the like.** To a fine point, the output switches with the TCP 0.000 mm from the point (measured), where
  RAPID sets it. Through a zone, RAPID sets it in the middle of the corner path: TODO.
- **Motion settings.** FANUC does without `ConfL` and the like; a warning says where it does things its own way
  (`ConfL\Off`: each point keeps its `CONFIG`). `AccSet` and `VelSet` that slow the robot down stay TODO: dropping them
  would run the robot faster than the ABB.
- **Your own move routines** are converted as the move when they do nothing else. The others are listed in the report,
  and converted on request ([`move_routines`](mapping_file.md#choices)).

## Speeds and zones

| RAPID | FANUC TP |
|---|---|
| `speeddata` in `MoveL`, `MoveC` | the same speed in `mm/sec` |
| `speeddata` in `MoveJ`, `MoveAbsJ` | `%`, from the profile measured on the target robot's series |
| `zonedata` | `FINE`, or the `CNTn` that rounds the corner as much at the move's speed |

How the values are chosen, and for which robots: [speeds and zones](guide.md#speeds-and-zones) in the user guide.

## Points worked out at run time

Palletizing, for example. The point is kept in a position register: every assignment sets it, every move reads it.

| RAPID | FANUC TP |
|---|---|
| `pPlace:=Offs(pCorner,(nCol-1)*L,0,nLayer*H)` | `PR[98]=P[1]`, then `PR[98,1]=PR[98,1]+R[4:Calc1]`... |
| `MoveL Offs(pCorner,nCol*L,0,0)` | the same, then `L PR[98]` |
| `RelTool(pPlace,0,0,0\Rz:=90)` | `PR[98,6]=(-90)`... |
| `CRobT()` | `PR[97]=LPOS` |
| `pPlace.trans.z:=...` | `PR[98,3]=...` |
| `RelTool()` of a known point, displaced or turned by a value known at run time only | `PR[m]=P[k]`, the values in its components, then `L P[k] ... Tool_Offset,PR[m]` |
| `jNow:=CJointT()`, `MoveAbsJ jNow` | `PR[99]=JPOS`, `J PR[99]` |

- **`RelTool()`** of a point kept in a register converts when its orientation is known at conversion time (after `Offs()`
  of a fixed point). With [`--karel`](karel.md), it converts whatever the orientation. A turn known at run time only
  converts about one axis alone; about more than one axis, it stays TODO.
- **`CRobT()`** reads in the frames its `\Tool` and `\WObj` name, selected first. Without them, in a routine whose moves
  have not selected frames yet, it reads in the frames selected when it runs, as RAPID does.
- **`CJointT()`**: each axis is read as the ABB value, with a warning: rax_1 = J1, rax_2 = J2, rax_3 = −(J3+J2),
  rax_4 = −J4, rax_5 = −J5, rax_6 = 180−J6 (−J6 with `"tool_pin": "+x"`; the raw FANUC joint with
  `"joint_mapping": false`). `MoveAbsJ` to it is a joint move to the register, whatever tool is selected.
  [Measured on both controllers](validation_details.md#34-jointtargets-read-on-the-robot-run). External axes, writing
  an axis and a jointtarget set to a constant stay TODO.
- **A point whose assignment stays TODO is never moved to**: its moves stay TODO too.

## Searches

`SearchL \Stop,diProbe,pFound,pEnd,v50,tool` on a digital input becomes `SKIP CONDITION DI[1]=ON`, then
`L P[2] 50mm/sec FINE Skip,LBL[2],PR[99]=LPOS`. The move stops where the input switches, and the point found is kept in
a position register, read afterwards like any other.

- **The FANUC stops past the switch and comes back to it; RAPID stays past it. Check the stopping distance at the search
  speed, mostly for a search by contact.**
- A search for a change (`\PosFlank`, the default, and `\NegFlank`) first checks that the input is not already at that
  level. `\HighLevel` and `\LowLevel` do not.
- `\Sup`, or no stop option: the FANUC stops, then goes on to the point, where RAPID does not stop (warning).
- Where RAPID stops with an error (nothing found, the input already on), the program shows a `MESSAGE` and a `PAUSE`,
  then searches again when resumed.
- **TODO**: `\Flanks`; a search faster than 100 mm/s (the controller slows a move recording the position down to that:
  measured); a search in a routine with an `ERROR` handler; an array element as the search point.

[How it was measured](validation_details.md#30-a-search-run).

## Stopping and starting the motion

These convert with [`--karel`](karel.md) only, through CrossArm's KAREL programs. Without it they stay TODO, under
"motion without a TP equivalent".

| RAPID | FANUC TP with `--karel` |
|---|---|
| `StopMove` / `StartMove` in the program | `CALL CA_STOPMOVE(1,0)` / `CALL CA_STOPMOVE(0,0)` |
| `StopMove` / `StartMove` in a `TRAP` an input calls | `CALL CA_STOPMOVE(1,1)` / `CALL CA_STOPMOVE(0,1)` |
| `ExitCycle` in the program or in a `TRAP` | `CALL CA_EXITCYCLE(1)` |

- **`StopMove` in the program** converts when the same routine starts the motion again before its next move. TP runs the
  line at the end of the corner (warning).
- **`StopMove` in a `TRAP`** pauses the whole program that holds the robot, its logic and timers too, where RAPID's logic
  goes on up to the next move (warning). The flag `CROSSARM.STOPPED` is ON meanwhile. A `TRAP` that leaves the robot
  stopped waits itself for the input of the `TRAP` that starts it again, as no condition monitor fires while its program
  is paused. `ClearPath` after it is a remark.
- **`ExitCycle`** aborts the program holding the robot and runs it again from its first line. Data keep their values, as
  in RAPID. The program run again is the one that was started (a warning says so when it is not RAPID's main). A `TRAP`
  that stops the robot, then ends the cycle, needs no `TRAP` to start it again.
- **TODO**: `StopMoveReset`, `StartMoveRetry`, `\AllMotionTasks`, a stopping `TRAP` shared by several interrupts.

Measured on ROBOGUIDE: [StopMove and StartMove](validation_details.md#50-stopmove-and-startmove-run),
[ExitCycle](validation_details.md#52-exitcycle-run).

## Tools, work objects and payloads

| RAPID | FANUC TP |
|---|---|
| `tooldata`, `wobjdata` | `UTOOL_NUM=n`, `UFRAME_NUM=n`; their values set on the robot by `SETUP_FRAMES.LS` |
| the load of a tool (`loaddata`) | a payload schedule, listed in the report, for you to set up before running |
| `GripLoad` | `PAYLOAD[n]` |
| `SetSysData` | the tool or work object selected; a load as `GripLoad` |
| `GetSysData tSaved` of a frame the same routine selected before it | the copy of that frame |

- **Payloads.** A FANUC schedule is all the flange carries. For a tool holding a part, CrossArm works out both together
  (mass, common centre of gravity, inertia about it) and lists the schedule in the report. These are numbered from the
  top down, past the tools' own. `load0` goes back to the tool's schedule, its UTOOL number. The tool is the one the
  moves after `GripLoad` use, else the one selected, else the task's only tool. A program cannot set a payload: a
  payload the RAPID changes (`tool.tload`) stays TODO.
- **A frame the programs calibrate** is set to the value saved in the backup, flagged to check.
- **`GetSysData`** where only the caller knows the active frame (at the start of a routine, after a call) stays TODO: a
  TP program reads no system variable on the controller measured
  ([VARS-034](validation_details.md#43-system-variables-read-by-tp-refused)). Of a `loaddata`, it is a remark with a
  warning: the payload carried is the schedule selected.

## Frames and points the programs compute

RAPID programs often build a frame rather than declare it: a tool made from a base tool and an offset, a `uframe` copied
from another work object, a frame from three points (`DefFrame`). TP cannot do that arithmetic
([measured](validation_details.md#15-frames-and-points-the-programs-compute)): `PR[1]=PR[2]+PR[3]` adds component by
component, W, P and R included, and TP has no pose product, no inverse and no angle function.

**When every value is known, CrossArm works the frame out itself.** The program loads it where the RAPID computes it
(`UTOOL[3]=PR[95]`), from a position register that `SETUP_FRAMES.LS` sets. A point computed that way is moved to with its
value. A value counts as known when it is:

- a `CONST`, or a `PERS` / `VAR` that no program of any task changes: no assignment, no call that changes it through a
  `VAR`, `PERS` or `INOUT` parameter, no error handler, no `SetDataVal` on its type;
- or data the routine itself set earlier, on every path to that point. Set in one branch of an `IF` only, in a loop, or
  before a call that may change it, it is not known after.

Each distinct value takes one register, among the free ones after the frame banks, from the top down
([`frame_registers`](mapping_file.md#data-kept-in-registers) pins them). A function of the backup is run on the values
when it only computes.

**When a calibration routine writes a frame part by part**, CrossArm follows each field and writes at run time what TP
can:

| RAPID | FANUC TP |
|---|---|
| `wTable.uframe.trans := pCal.trans`, `tGun.tframe.trans.z := nLen` | the frame read back, `PR[91]=UFRAME[3]`; its parts written, `PR[91,1]=PR[97,1]`...; then loaded, `UFRAME[3]=PR[91]` |
| `wB.uframe := wA.uframe` | the copy, also for a frame past the controller's limit (its bank register) |
| `tNew := MakeTool(tBase, tOffset)`, a FUNC of the backup that builds a tool, a work object or a pose | its body, written at each call: `PR[91]=UTOOL[2]`, `PR[91,2]=PR[91,2]+25`, `UTOOL[4]=PR[91]` |

- **An `oframe` other than the identity** is multiplied in with [`--karel`](karel.md), else TODO.
- **A FUNC copied into its calls** may hold assignments, pose functions and a final `RETURN`, poses built part by part
  from a `RECORD` of `pos` fields included. It is written in TP when the base frame's orientation is known (a shift, a
  turn about known axes), else with `--karel`. Another body stays TODO, naming the FUNC and the statement. **The FUNC is
  copied, not called: convert again after it changes.** The report says at how many calls each was copied.
- **`ufprog` / `ufmec`** write nothing. A warning says when they name a moving work object. `ufmec` is ignored when
  `ufprog` is TRUE, as RobotWare does.
- **A field left TODO** makes TODO only what reads it. A field every program sets to its declared value does not count as
  changed.
- **A frame no move selects and no program reads** needs nothing on the FANUC: the lines setting it are remarks, with the
  warning "nothing written on the FANUC". A frame no move selects, but from which one the moves use is computed, is kept
  on the robot.
- **Your own function** can give the frame ([programs you provide](mapping_file.md#programs-you-provide)).

**Everything else stays TODO**, and the report says which input is not fixed and where it changes, or that the value is
**measured on the robot**: a calibration reading `CRobT`, and every frame derived from it. Set such a frame up again on
the FANUC (3- or 4-point user frame, 6-point tool frame), or let `--karel` compute it when it comes from `PoseMult`,
`PoseInv`, `RelTool` or `DefFrame`.

Measured on ROBOGUIDE: [computed frames](validation_details.md#15-frames-and-points-the-programs-compute),
[frames written part by part](validation_details.md#40-frames-written-part-by-part-and-copied-run),
[FUNCs copied into their calls](validation_details.md#41-funcs-copied-into-their-calls-run).

## Stationary tool and held work object (Remote TCP)

A stationary tool (`robhold` FALSE) with a work object the robot holds (`robhold` TRUE, a fixed user frame) is written
with the FANUC Remote TCP. **The robot needs option J624**: the analysis and the checklist say so.

| RAPID | FANUC TP |
|---|---|
| `MoveL p20,v100,z10,tNozzle\WObj:=wPanel` | `UFRAME_NUM=1`, `UTOOL_NUM=2`, `L P[3] 100mm/sec CNT100 RTCP` |
| `MoveC` | `C P[4] P[5] 100mm/sec FINE RTCP` |
| `MoveJ`, `MoveAbsJ` | `J P[2] 11% CNT64`, without `RTCP`, which a `J` refuses (ASBN-092) |

- The user frame is the stationary tool, the tool frame is the part the robot holds, and each point is the part seen from
  the tool. The mapping file therefore lists the tool under `uframes` and the work object under `utools`.
- With `RTCP`, the TCP moves along RAPID's line or circle in the part.
- **TODO, saying why**: a point known at run time only (`CRobT`, `Offs()` or `RelTool()` of a parameter, an array indexed
  at run time), a work object moved by a mechanical unit, a stationary tool or a held work object alone.

[Measured on ROBOGUIDE](validation_details.md#49-stationary-tool-and-held-work-object-remote-tcp-run).

## Signals and waits

Signal types come from the backup's `EIO.cfg`.

| RAPID | FANUC TP |
|---|---|
| `Set`, `Reset`, `SetDO` | `DO[n]=ON/OFF` |
| `SetGO`, `GInput()`, a group input read by name | `GO[n]=…`, `GI[n]` |
| `TestDI(di)` | `DI[n]=ON` |
| `PulseDO` | `DO[n]=PULSE,0.2sec` |
| `InvertDO` | `DO[n]=(!DO[n])` |
| `SetAO` | `AO[n]=counts` |
| `ClkReset`, `ClkStart`, `ClkStop`, `ClkRead` | `TIMER[n]=RESET/START/STOP`, `R[m]=TIMER[n]`, in seconds |
| `WaitTime`, `WaitDI`, `WaitDO`, `WaitUntil` | `WAIT` |
| a wait with `\MaxTime`, its `ERROR` handler testing `ERR_WAIT_MAXTIME` | a loop on a `TIMER`, then the handler's steps |
| a wait with `\MaxTime` and `\TimeFlag` | the same loop, then `F[n]=(R[m:WaitTimer]>=2.5)` |

- **`PulseDO`**: the length is in tenths of a second, 0.1 to 25.5 s (FANUC's range), rounded, with a warning when that
  changes it. A longer pulse stays TODO. `PULSE` sets the output ON whatever it was, as `PulseDO\High`.
- **`SetAO`**: a FANUC analog output takes the module's counts. Give the counts per RAPID unit in the mapping file
  ([`analog_scales`](mapping_file.md#choices)); until then the line stays TODO. **Analog inputs** stay TODO.
- **Clocks** never use the timer the waits with `\MaxTime` use.
- **A `WaitTime` of a calculation** is worked out in a register first, then `WAIT R[n]`. A `WaitUntil` on a calculation
  of several operations stays TODO: worked out once, it would not follow the data.
- **`\MaxTime`**: `RETRY` goes back to the wait, `TRYNEXT` past it. A handler that only passes errors on (`RAISE`) needs
  nothing on the FANUC. CrossArm uses a loop because `$WAITTMOUT`, the limit of `WAIT ... TIMEOUT`, is write-protected for
  programs. With `\TimeFlag`, RAPID raises no error: no handler is needed.
- **`\Visualize`** (and `\Header`, `\Message`, `\MsgArray`, `\Icon`, `\Image`, `\VisualizeTime`): the same wait, the
  FlexPendant message dropped with a warning.

## IF, TEST, FOR, WHILE

| RAPID | FANUC TP |
|---|---|
| `IF` / `ELSEIF` / `ELSE` | `IF (...) THEN` / `ELSE` / `ENDIF`, the `ELSEIF` unrolled |
| a condition calling the backup's own bool function (`IF HasVision()=TRUE`) | the test the function makes, `IF (DI[5]=OFF)` |
| `TEST` / `CASE` / `DEFAULT` | `SELECT R[n]=1,JMP LBL[2]` / `=2,CALL PICK` / `ELSE,JMP LBL[3]` |
| `FOR` with a step of 1 or −1 | `FOR R[n]=a TO/DOWNTO b` |
| `FOR` with another constant `STEP` | a loop of labels: `IF R[1:i]>10,JMP LBL[2]`, the body, `R[1:i]=R[1:i]+2`, `JMP LBL[1]` |
| `WHILE` | an `LBL` / `JMP` loop |
| `IF FALSE`, `WHILE FALSE` | a remark; `IF TRUE` is converted without its test |
| `Stop`, `RETURN`, `EXIT` | `PAUSE`, `END`, `ABORT` |

- **A bool function** is written as its test when it only returns one, with a remark keeping the RAPID text. `RobOS()` is
  TRUE: the programs run on a real robot.
- **`TEST`**: one line per `CASE` value. On an argument or a group input, it selects a copy (`R[n:TestValue]`). On a
  constant, only the branch it takes is written. On a string, or with a `CASE` value known at run time only: TODO.
- **A `FOR` bound that is a calculation**, an input or a function (`1 TO nRows*2-1`, `1 TO StrLen(sCode)`) is worked out
  before the loop in a register of its own. TP reads that register again at each turn, where RAPID works the bound out
  once: when the body can change it, the end is copied first
  ([measured](validation_details.md#47-for-loops-and-their-bounds-run)).
- **A `STEP`** known at run time only, or 0, stays TODO.

## Conditions left to you

When TP cannot write the condition of an `IF`, `ELSEIF` or `WHILE`, or the value of a `TEST`, CrossArm converts the
blocks and leaves you the condition alone. `IF OpMode()=OP_AUTO THEN` becomes:

```
!TODO l.15 IF OpMode()=OP_AUTO TH ;
!Replace JMP by F[1]=(...) ;
JMP LBL[1] ;
IF (F[1]=ON) THEN ;
  ...
ENDIF ;
LBL[1] ;
```

**Nothing of the instruction runs until you replace the `JMP`** with the line setting the flag, `F[1]=(DI[3]=ON)` for
example: no branch, not the `ELSE`, and a `WHILE` does not turn.

- The report lists each one under "Conditions to set". The flag is `CROSSARM.CONDITION.<ROUTINE>.L<line>` in the mapping
  file.
- For a `TEST`, it is a register: `R[200]=...`.
- For a `WHILE`, the jump is at the top of each turn, so your condition is tested at each turn. An `ELSEIF`'s condition
  is set before the `IF`.
- **A `FOR` bound TP cannot work out** is left to you the same way, in a register: the loop does not turn until the `JMP`
  before it is replaced.
- A `TEST` on a string, or with a `CASE` value TP cannot write, is still one TODO as a whole.

[Measured on ROBOGUIDE](validation_details.md#46-conditions-left-to-the-integrator-run).

## Interrupts

| RAPID | FANUC TP |
|---|---|
| `CONNECT` with `ISignalDI` / `ISignalDO` | a condition program, `WHEN DI[3]=ON+,CALL TSTOP`, armed with `MONITOR ISTOP` |
| `IPers` | the same, comparing the data's register with a copy of the value last seen |
| `ISleep`, `IDelete` | `MONITOR END ISTOP` |
| `IWatch` | `MONITOR ISTOP` |

- **One condition program per interrupt**, named after it: `ON+` for 1, `OFF-` for 0, both for `edge`.
- **The `TRAP` runs as a task of its own**, without a motion group, and so does every routine it calls. It arms its
  condition program again as it ends (the controller disarms one when it fires), unless `\Single`.
- The program stops while the `TRAP` runs; the move under way goes on, as in RAPID.
- **The controller checks the condition periodically**: a change within 0.05 s of `MONITOR`, or held less than 0.02 s, can
  be missed (a warning says so).
- A `TRAP` shared by several interrupts, or one reading `INTNO`, is called through a small program per interrupt that
  notes which one fired (`R[n:IntNo]`).
- Data a `TRAP` changes is never taken as known.
- **TODO**: `ITimer`, `IError`, group and analog signals, `IDisable` / `IEnable`, a `TRAP` that moves the robot, and one
  that controls its motion without `--karel`.

[Measured on ROBOGUIDE](validation_details.md#20-interrupts-run).

## Errors

TP has no exceptions. CrossArm converts the errors **the program raises itself** (`RAISE ERR_JAM;` of an `errnum` of the
backup, `RAISE 12;`) with a register:

- the routine sets `R[e:Raised]` and ends;
- its caller tests it after the `CALL` (`IF R[e:Raised]=0,JMP LBL[n]`) and runs its `ERROR` handler there: `RETRY` (at
  most 4 times, then `ABORT`), `TRYNEXT`, `RETURN` (`END`), or `RAISE` to its own caller.

The registers are `CROSSARM.RAISED`, `CROSSARM.ERRNO` and `CROSSARM.RETRY.<routine>` in the mapping file: keep them for
CrossArm.

**The end of an `ERROR` handler, the one of a wait's timeout included, stops the program (`ABORT`), as RAPID does.** So
does an error raised with no handler to take it. CrossArm 1.9 and earlier wrote `END`.

`BookErrNo` becomes a remark. **TODO**: handlers of the system's errors (`ERR_...`), `UNDO`.
[Measured on ROBOGUIDE](validation_details.md#45-errors-the-program-raises-itself-run).

## Calls and arguments

A routine call is a `CALL`. A routine of a system module that the programs call is written too: the robot needs it.
Every argument is written on every call; a TP `CALL` takes ten at most.

| Parameter | How it is passed |
|---|---|
| `num`, `bool`, switch | its value, 1 / 0 for a bool or a switch: `CALL NAME(3,(-2.5),1,0)`, read as `AR[n]` |
| `string` | text in the call, `CALL FAULT('Gripper not open')`, 38 characters at most |
| optional `num`, `bool`, `string` | **two arguments**: 1 / 0 whether it is given, then its value: `CALL STATION(3,1,200)` or `CALL STATION(4,0,0)` |
| `num` by reference (`INOUT`, `VAR`, `PERS`) | its value; the caller reads it back from a register after the `CALL` |
| `bool` by reference | the same, back into the caller's flag |
| `robtarget`, optional or not | a position register of its own: `PR[99]=P[1]`, then `L PR[99]` in the routine |
| `pose`, optional or not | a position register of its own |
| `tooldata`, `wobjdata` | the frame's number: `UTOOL_NUM=AR[1]`; an optional work object not given is 0 (wobj0) |
| `speeddata`, `zonedata` the routine moves with | the speed (mm/s, and % for joint moves) and the CNT of each corner: `CALL APPROACH(400,9,100)` |
| a `RECORD` of the backup | the components the routine reads, one argument each: `CALL DEBURRPART('HOUSING-120',2,35,.8,1)` |

- **Optional parameters**: `Present()` reads the first of the two arguments (`IF (AR[2]=1) THEN`). The value is 0, or ''
  for a text, when it is not given. `\Speed?Speed` passes on what the caller was given. An optional `\INOUT num` is read
  back only when the call gives it. An optional point or pose is passed with the same 1 / 0.
  [Measured](validation_details.md#48-optional-arguments-run).
- **Strings**: a routine cannot show a text it is given in a `MESSAGE`, so a `TPWrite` of it stays TODO without
  [`--karel`](karel.md). A string the programs change is passed as its string register, `CALL SHOW(SR[3])`.
- **Points**: the routine moves in the frames it selects. A point passed by reference is changed in its register and read
  back by the caller. `Offs()` of a point given is a copy offset component by component; `RelTool()` of it is a move with
  `Tool_Offset,PR[m]`. A point can be passed on as it is or with `Offs()`, not with `RelTool()`.
- **Frames**: the points a routine moves to with a frame it is given are in position registers `SETUP_FRAMES` sets, as the
  controller refuses a `P[n]` recorded in another tool than the one selected (INTP-253).
- **A tool passed by reference that the routine calibrates** (it only sets its `tframe`) is passed by its number, and the
  routine writes the robot's tool frame: `PR[k]=UTOOL[AR[1]]`, the parts it sets, `UTOOL[AR[1]]=PR[k]`. The robot must
  hold that tool. [Measured](validation_details.md#54-a-tool-passed-by-reference-run).
- **Speeds and zones**: the routine copies the numbers to registers where it starts, then
  `L P[1] R[1]mm/sec CNT R[3]`, as TP takes no argument there. When only some calls give `fine`, they pass 101 and each
  move is written both ways, `CNT` and `FINE`. [Measured on both
  controllers](validation_details.md#32-speeds-and-zones-given-to-a-routine-run).
- **Records**: a `PERS` no program changes is passed at its saved values. Passed by reference to a routine that changes its
  `num` components, each is read back after the `CALL`.
- **TODO, with the reason**: an optional tool, speed or zone; a frame used other than to move with; a tool changed other
  than in its `tframe`; a work object or a pose the routine changes; a speed or zone used in a `MoveC` or other than to
  move with; a record used whole; an array; a routine given points that calls itself back.

## Functions (FUNC)

What a function of the backup becomes depends on what it gives, and on whether its value is known at conversion time:

| Function | FANUC TP |
|---|---|
| every value it reads is known | its value, worked out by CrossArm |
| gives a test (a `bool`) in a condition | [the test itself](#if-test-for-while) |
| builds a tool, a work object or a pose | [its body, copied into each call](#frames-and-points-the-programs-compute) |
| gives a `num`, `dnum`, `bool`, `robtarget` or `string` known at run time only | a TP program, called just before the line that reads it |
| provided by you | [your program](mapping_file.md#programs-you-provide) |

**As a TP program**, `nGap:=nGap+Gap(r)*3` becomes `CALL GAP(R[1:r],5)`, then the line reads `R[5]`. The last argument is
the number of the register for the result: `R[AR[n]]` (a bool: 1 / 0), `PR[AR[n]]` for a point, `SR[AR[n]]` for a text.

- It is written only when its whole body converts. Otherwise its calls stay TODO, naming the line of the FUNC that stops
  it.
- Each test of a `WHILE` calls it again; an `ELSEIF` calls it inside the `ELSE`.
- A text it gives can be put together with others, compared and passed on. A comparison converts when what it can give
  back cannot differ from the other side by case alone. A string register took 152 characters; 304 stopped the program
  (INTP-323).
- **TODO**: a FUNC calling itself back, with array or `INOUT` record parameters, read in a `WaitUntil`, or giving a text
  after a scratch string register of the same line is used.

Measured on ROBOGUIDE: [FUNCs as TP programs](validation_details.md#44-funcs-of-the-backup-as-tp-programs-run),
[FUNCs giving a text](validation_details.md#55-funcs-giving-a-text-as-tp-programs-run).

## Routines called by a computed name

`%"Bay_" + NumToStr(n,0)%`, `CallByVar "Bay_", n` and `%sStep%` become one branch per routine of the backup the name can
be: `SELECT R[3:n]=1,CALL BAY_1` / `=2,CALL BAY_2`, or a comparison of texts before each `CALL`. TP only calls a program
by the name written in the line. A name outside those ends the program (`ABORT`, where RAPID raises ERR_REFUNKPRC), with
a warning. A name that is neither a text set to constants nor a prefix and a number stays TODO.

## Modules loaded at run time

`Load`, `StartLoad`, `WaitLoad`, `UnLoad` and `EraseModule` of a module the backup holds become a remark, with a warning.
A FANUC controller has no modules: that module's programs are converted with the others and are on the controller before
the line runs. They stay there after an `UnLoad`.

A module the input does not hold, or a path known at run time only, is TODO under "module loaded at run time, not in the
input". The analysis lists the files as the RAPID names them: **add them to the input and convert again.** `Save` stays
TODO.

## Numbers and bools

| RAPID | FANUC TP |
|---|---|
| `num`, `byte` data | `R[n:name]` |
| `bool` data | `F[n]` |
| `Incr`, `Decr`, `Add`, `Clear` | `R[2]=R[2]+1`, `R[2]=R[2]-1`, `R[2]=R[2]+R[3]`, `R[2]=0` |
| `nA:=(nB-1)*600+nC*3` | one operation per line in scratch registers: `R[2:Calc1]=R[3]-1`, `R[2:Calc1]=R[2:Calc1]*600`... |
| `Pow`, `Sqrt`, `Exp`, `Sin`, `Cos`, `ATan2`... of known data | the number, worked out once |
| `bOk:=nCount>2 AND NOT bBusy` | `F[2]=(R[1]>2 AND F[1]=OFF)` |

- TP refuses `+` and `*` in one calculation, hence one operation per line. That holds in assignments, conditions,
  arguments and offsets.
- A `PERS` no program changes is read at its saved value, with a warning.
- A math function of data the programs change stays TODO: TP has none of them. So does a whole number past 2147483646,
  which a register line does not keep.

## Arrays

An array is a block of consecutive registers. `SETUP_FRAMES` sets its values, row after row.

| RAPID | FANUC TP |
|---|---|
| points, indexed at run time: `MoveL pSlot{nTool}`, `pGrid{r,c}` | `PR[R[n]]` |
| numbers, read or changed: `nTorque{nScrew}`, `nGrid{i,j}:=i*10+j` | `R[R[n]]` |
| bools, read or changed: `bSlot{i}:=i>3`, `IF bSlot{k}` | `F[R[n]]`, a block of flags from the top down |
| an element at a fixed index: `nCmd{4}` | its own register, `R[186]` |

- **Values**: an array only read is set at its declared values, or its saved ones for a `PERS` (a warning says so). An
  array the programs change starts with the same values (zeros when none is declared), with a warning: **on the FANUC the
  registers keep their values, where RAPID sets a `VAR` again when the program starts from main.**
- The tasks of a backup share the block of a `PERS` array, as they share the `PERS`.
- **TODO**: arrays of points the programs change, arrays of strings (TP has 25 string registers), arrays of a routine
  that the routine changes, a `VAR` array declared without values that no program sets, an array no run of free
  registers can hold.

## Records

TP has no records. Each field a program changes is a register (a flag for a bool), named by its path:
`rCell.state:=2` becomes `R[12:rCell.state]=2`. A field no program changes is written as its value.

- A record set whole is set field by field.
- **A speed or zone field** is the speed or zone of the moves when every program that writes it gives it the same value
  (a warning says so).
- What counts as a change: an assignment to the field, to a record it is part of or to the whole data, a routine given
  the data to change, `Incr` / `Clear`, `SetDataVal`, code CrossArm does not read; in any task for a `PERS`, in its own
  task for a `VAR`.
- A record of a routine whose fields are all `num` and `bool` is set to its initial value where the routine starts, as
  RAPID does at each call.
- `GetDataVal` then `SetDataVal` of one name changes only the fields set in between.
- **TODO**: string, point and other fields, arrays of records, a speed or zone field set to several values, a record of a
  routine that calls itself back or that has fields other than `num` and `bool`.

The report gives the registers and flags each record takes. [Measured on both
controllers](validation_details.md#23-records-kept-field-by-field-run).

## Strings

Each string a program changes is a string register `SR[n]` (25 on a standard controller). A string no program changes is
written as its value.

| RAPID | FANUC TP |
|---|---|
| `sState:="IDLE"` | `CALL CA_TEXT(3,'IDLE',0)` |
| `IF sState="RUN" THEN` | `IF SR[3]<>SR[25],JMP LBL[2]` |
| `StrLen(sWord)` | `STRLEN SR[2]` |
| `StrPart(sWord,i,1)` | `SUBSTR SR[2],R[5:i],1` |
| `StrMatch(sWord,1,"ROBOT")` | `FINDSTR SR[2],SR[25]` |
| `NumToStr(nCount,0)`, `ValToStr(n)` | `SR[4]=R[6:nCount]` |

- **`CA_TEXT`** is a small TP program CrossArm writes with the others: a TP line can neither write a text in a string
  register nor compare one with a text. It loads 38 characters at a time, a longer text in pieces. An apostrophe is
  written as a backquote, with a warning.
- **TP compares texts regardless of case** (`'A'` = `'a'`), though not of spaces. A comparison where the texts could
  differ by case alone stays TODO: its condition is [left to you](#conditions-left-to-you).
- `NumToStr` and `ValToStr` convert when the programs only ever give the number whole values: TP writes a number held as a
  real with six decimals (`'3.000000'`).
- What a `TRAP` runs has scratch string registers of its own. A routine that both a `TRAP` and the programs run loads no
  text.
- **TODO**: `StrToVal` (TP reads 'ABC' as 0 and '12AB' as 12 where RAPID fails), `StrFind`, `StrMemb`, `StrOrder`,
  `StrMap`, `StrMatch` from another character than the first, a number with decimals written as a text, more than 25
  strings (listed), strings of records, arrays of strings.

[Measured on both controllers](validation_details.md#24-strings-in-string-registers-run).

## Operator messages

| RAPID | FANUC TP |
|---|---|
| `TPWrite` of a fixed text | `MESSAGE[…]`, 24 characters at most |
| `TPWrite` of a value known at conversion time | the value written into the text, as RAPID writes it |
| `TPWrite` of a value known at run time only | with [`--karel`](karel.md), `CALL CA_TPWRITE(1,10,'Parts: ',R[5])` on the USER screen |
| `TPErase` | nothing |
| comments | remarks, split at 32 characters, accents removed |

- **Without `--karel`** the text is shown and the value left out, listed in the report. `"tpwrite_values": "todo"` in the
  mapping file keeps a TODO instead.
- **With `--karel`**, a fixed text longer than 24 characters goes to the USER screen too, which shows 40 characters of a
  line. It takes `\Num`, `\Dnum`, `\Bool`, `\Pos`, `NumToStr`, `ValToStr`, text registers and texts a routine is given.
  `\Orient` known at run time only is left out, with a warning.
- A value read from a point, a frame or a tool is not written into the text: commissioning touches it up.

[Measured](validation_details.md#56-tpwrite-showing-a-value-run).

## Tasks working together

All of these stay TODO, each saying what it is for:

- `WaitSyncTask` (a meeting point of tasks: set up by hand with flags or outputs each program sets and waits for) and
  `WaitTestAndSet` (a semaphore: TP has no test-and-set in one step), under "RAPID instruction without a TP equivalent";
- `SyncMoveOn`, `SyncMoveOff`, `SyncMoveResume`, `SyncMoveSuspend`, `SyncMoveUndo` (several robots moving together: the
  FANUC's own options), under "motion without a TP equivalent". `IsSyncMoveOn()` is a [condition left to
  you](#conditions-left-to-you).

## World zones and safety

**CrossArm converts no safety function.** `WZBoxDef`, `WZCylDef`, `WZSphDef`, `WZHomeJointDef`, `WZLimJointDef`,
`WZLimSup`, `WZDOSet`, `WZEnable`, `WZDisable` and `WZFree` are TODO under "world zone or safety function: set up in DCS
on the FANUC".

The checklist group "Safety and world zones (DCS)" lists each zone: its shape, its values when known at conversion
(corners, centre, radius, joint values; none for 9E9), what it does (the robot stops, or an output is set) and where the
RAPID switches it. **Set each zone up again on the FANUC**, in DCS (Cartesian or Joint Position Check, the zone's status
on a safe output) or as an interference check zone, **and validate it on the robot.** When the backup's system description
lists SafeMove or World Zones, the analysis and the checklist remind you of it. It is not a blocking cause.

## What stays TODO

By the cause the report gives. Each section above says more.

**What TP has nothing for** ("RAPID instruction without a TP equivalent"):

- files and serial channels (`Open`, `Write`...; [`--karel`](karel.md) writes text files), sockets, raw byte buffers;
- operator dialogs waiting for an answer (`TPReadFK`, `UIMessageBox`...), screens of the ABB pendant (`TPShow`), the ABB
  event log (`ErrLog`, `ErrWrite`...);
- system instructions (`OpMode()`, `ActUnit`, `Save`, `GetSysData` where only the caller knows the frame...);
- tasks meeting or sharing a semaphore (`WaitSyncTask`, `WaitTestAndSet`);
- what depends on them: a condition on what a dialog or a socket gave (`IF answer=resCancel`), a call to a routine that
  uses files or sockets, itself or through the routines it calls (`Ask, through SendLine, calls SocketSend`), its `ERROR`
  handler, a byte array handed to a socket or a file, a position a function gets over a socket (a camera).

Such a routine can be a program you write on the FANUC side: [programs you
provide](mapping_file.md#programs-you-provide).

**What is missing from the input:**

- "routine or data not in the backup": no module declares it (a system module, an option, another task). The report says
  what to add. Conditions on such data are under it too;
- "module loaded at run time, not in the input": the analysis lists the files to add.

**What needs FANUC work of its own:**

- "world zone or safety function: set up in DCS on the FANUC";
- "motion without a TP equivalent": several robots moving together; `StopMove`, `StartMove` and `ExitCycle` without
  `--karel`; `StopMoveReset`, `StartMoveRetry`;
- frames and positions measured on the robot (`CRobT`, a calibration), calibration functions, and what is computed from
  them in ways TP cannot write;
- positions read on the robot that no position register keeps: an external axis of a `CJointT()`, a `pos` from `CPos()`;
- payloads changed at run time; `AccSet` and `VelSet` that slow the robot down;
- interrupts a condition monitor cannot watch, and a `TRAP` that moves the robot.

**What CrossArm does not convert** (some of it may come in a later version):

- handlers of the system's errors (`ERR_...`), `UNDO`, `GOTO` and its labels;
- [parameters](#calls-and-arguments) TP cannot take: arrays, records used whole, an optional tool, speed or zone, a frame
  used other than to move with;
- a `FUNC` whose body does not convert in full;
- `RelTool()` of a point whose orientation is known at run time only (without `--karel`), a turn about more than one axis
  at run time, a point parameter passed on with `RelTool()`;
- the [array](#arrays), [record](#records) and [string](#strings) forms listed above;
- analog inputs, `SetAO` without its scale, `MoveLDO` through a zone, a search on both edges or faster than 100 mm/s.
