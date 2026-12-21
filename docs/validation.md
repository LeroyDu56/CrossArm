# How CrossArm was validated

A converter that produces plausible-looking but wrong robot programs is dangerous, so every claim
here is backed by a test. The tests on the local test corpus run locally only. Everything else, including
the controller measurements stored as fixtures, runs in CI on Windows and Linux.

The reference robots are an ABB IRB 6700 in RobotStudio and FANUC robots in ROBOGUIDE, which runs
the controller's own software: an M-20iD/25 first, then an R-2000iC/190S and an R-1000iA/80F.

## Summary

**What is measured.** Every form of TP instruction CrossArm writes is loaded on a FANUC controller and read
back as written. The conversions that matter are then run: the converted program on the FANUC controller, the
RAPID on the ABB controller, and what they do compared (values, flange poses, paths, times). The share of RAPID
converted is counted on two corpora.

**On what.** An ABB IRB 6700 in RobotStudio (RobotWare 8.1); FANUC robots in ROBOGUIDE, which runs the
controller's own software: an M-20iD/25, an R-2000iC/190S and an R-1000iA/80F (the probes run on the last, V10.10). A local test corpus
written for testing (three RobotWare backups in three integrators' styles, three FANUC backups, calibration
modules), and public open-source RAPID programs. Simulated controllers only: the points are theoretical and
touched up on the robot at commissioning anyway.

**The figures published.**

| What | Result |
|---|---|
| RAPID instructions converted, public open-source programs ([what that means](#public-programs)) | about 65 % |
| RAPID instructions converted, our test corpus, written for testing | 87 % to 93 % |
| Programs of the test corpus (three RobotWare backups and the calibration modules), loaded on a FANUC controller and read back, with and without `--karel` | 228 of 228, and 247 of 247 with the KAREL programs: none refused, none changed, every `CALL` finding its program |
| The same programs run on a FANUC controller the way a cell starts them | every stop left is the cell's (I/O it lacks, points out of this robot's reach), none the programs' |
| Forms of instruction CrossArm writes, read back from the controller | 234, stored as written |
| Controller probes (51 run again for 1.15.0, the new one for 1.17.0) | 52 of 52 give what was measured |
| Flange pose, RobotStudio against ROBOGUIDE | within 0.004 mm and 0.001° |
| Path through corners, approaches, retracts, reversals, zigzags | within 4 mm of the ABB's |

Both coverage figures are without `--karel` and without provided routines. **What they do not say:**
converted means written in TP and loaded by the controller without an error, not validated on a robot; the
output is a starting point for commissioning ([user guide](guide.md#what-to-expect)).

**Reading on.** [All results](#all-results) lists every check in one table; the [sections](#sections) below
it give, for each, how it was measured and the tool that measures it again.

## All results


| What | Result |
|---|---|
| RAPID instructions converted, public open-source programs (indicative, [why not all](#public-programs)), without `--karel` and without provided routines | about 65 %, from about 15 % to all of it per project |
| RAPID instructions converted, our test corpus, written for testing, without `--karel` and without provided routines | 87 % to 93 % |
| Every program converted from the test corpus (three RobotWare backups, calibration modules), loaded on a FANUC controller (R-1000iA/80F, V10.10), read back and its `CALL`s checked, without and with `--karel` ([how](#10-every-program-of-the-test-corpus-loaded)) | 228 of 228; 247 of 247 with the KAREL programs: none refused, none changed by the controller, no `CALL` without its program |
| The same programs run on the controller the way a cell starts them (reduced speed, `SETUP_FRAMES`, the main program and the cycles it calls) | the stops left are the cell's: group I/O it lacks, points of larger robots out of its reach, inputs another task sets |
| Every form of instruction CrossArm writes, read back from the controller | stored as written (234 forms) |
| The controller probes on ROBOGUIDE (R-1000iA/80F, V10.10) and RobotStudio (IRB 6700, RobotWare 8.1), 51 run again for 1.15.0, the new one for 1.17.0 ([which](#11-stored-as-written-and-every-probe-run-again-unattended)) | 52 of 52 give what was measured |
| Flange pose, RobotStudio against ROBOGUIDE running the converted program | within 0.004 mm and 0.001° |
| Arm configuration (`confdata` → `CONFIG`) | the controller's own, on three FANUC robots (two edge cases, listed) |
| Joint moves, converted, against the ABB | −16 % to +19 % in time |
| Corners, approaches, retracts, reversals, zigzags, converted, against the ABB | the path within 4 mm |
| Frames and points the programs compute, worked out by CrossArm, run on ROBOGUIDE | within 0.005 mm and 0.001° of RobotStudio |
| `TEST` / `CASE` converted to `SELECT`, run on both controllers | the branches RAPID takes |
| Pulses, inverted outputs, clocks, payloads, converted and run on ROBOGUIDE | what RAPID does, the clock within 50 ms |
| Points passed to routines or read from arrays indexed at run time, `Offs()` and `RelTool()` of them, run on ROBOGUIDE | the poses of the moves written out, to 0.001 mm |
| Records and nums passed by reference, run on both controllers | the values RAPID computes |
| Routines given their tool and work object, run on ROBOGUIDE | the faceplate where the moves written out put it |
| Points worked out at run time (palletizing), run on ROBOGUIDE | the faceplate where the moves written out put it |
| Arrays of numbers indexed at run time, run on both controllers | the values RAPID reads |
| Interrupts converted to condition monitors, run on ROBOGUIDE | the TRAP calls RAPID makes |
| Data of RECORD types kept field by field (a state machine), run on both controllers | the values RAPID computes, the moves at the record's speed |
| Strings kept in string registers (texts compared, worked out, passed on), run on both controllers | the values RAPID computes |
| Arrays of numbers the programs write, run on both controllers | the values RAPID computes |
| Bools set to a condition, kept in flags, run on both controllers | the values RAPID computes |
| Points a routine changes (VAR, INOUT robtarget), read back by the caller, run on both controllers | the values RAPID computes, after the moves |
| `MoveLDO` to a fine point: the move, then the output, run on ROBOGUIDE | the output switches with the TCP on the point |
| Waits with `\MaxTime` and `\TimeFlag`, run on both controllers | the flags RAPID sets |
| `SearchL` converted to a skip, run on ROBOGUIDE with the input switched as the TCP passes a point | the point found within 0.1 mm of where the input switched |
| Arrays of bools kept in flags, run on both controllers | the values RAPID computes |
| Routines given their speed and zone, run on both controllers | the time of the same moves written with constants, to 5 ms |
| Binary `.TP` made by FANUC MakeTP from the `.LS`, loaded and run on ROBOGUIDE | the values RAPID computes; decoded back, the lines of the `.LS` |
| Jointtargets read on the robot (`CJointT`), kept in joint position registers, run on both controllers | the ABB axes, within 0.01° |
| Calls to programs the integrator provides (`external_routines`), run on ROBOGUIDE | each program given what the call passes, the num read back; without them, the caller loads and stops on the `CALL` |
| Points touched up on ROBOGUIDE, the backup changed and converted again with `--keep-taught`, run | the touch-up kept where the point did not change, the new point where it did, within 0.001 mm |
| With `--karel`: `PoseMult` of poses known at run time by CrossArm's KAREL program, run on ROBOGUIDE; a wrong argument | the pose RAPID computes, within 0.001 mm; the controller's alarm on the `CALL` |
| With `--karel`: `PoseInv`, `RelTool`, `DefFrame`, and a work object and a tool calibrated from them, run on ROBOGUIDE | what RAPID computes, within 0.001 mm and 0.01°; the flange where RAPID puts it |
| With `--karel`: RAPID's text files written by a KAREL program, run on ROBOGUIDE | the bytes RAPID writes, line ends and numbers included |
| Tools and work objects written part by part at run time, and copied, run on ROBOGUIDE | the flange where RAPID puts it, within 0.001 mm |
| FUNCs building tools and work objects from frames calibrated at run time, copied into each call, run on ROBOGUIDE | the flange where RAPID puts it, within 0.001 mm |
| Functions the integrator provides (`external_routines` with `"returns"`), their results read back, run on ROBOGUIDE | the values and the flange where RAPID puts them |
| A TP program reading a system variable (what `GetSysData` and `OpMode()` read), on ROBOGUIDE | loads, stops on the line (VARS-034): left TODO, saying so |
| FUNCs of the backup known only at run time, written as TP programs, run on ROBOGUIDE | the values RAPID works out, the positions within 0.0001 mm |
| Errors the program raises itself (`RAISE`), converted with a register, run on ROBOGUIDE | the values RAPID works out; a `RETRY` past its limit, `ABORT` |
| `IF`, `ELSEIF`, `WHILE`, `TEST` whose condition is left to the integrator, run on ROBOGUIDE | nothing of them runs while the jumps are in place; the jumps replaced, the branches RAPID takes |
| `FOR` loops whose bounds are worked out at run time, with a `STEP`, or left to the integrator, run on ROBOGUIDE | the turns RAPID makes; a bound left to set, no turn until its jump is replaced |
| Routines with optional arguments, given or not, passed on, read back, run on ROBOGUIDE | the values RAPID works out |
| A stationary tool with a work object the robot holds, as the FANUC Remote TCP, run on ROBOGUIDE | the flange where RAPID puts it, within 0.001 mm; the stationary TCP on RAPID's line and circle in the part, within 0.03 mm |
| With `--karel`: `StopMove` / `StartMove` in the program and in TRAPs on inputs, run on ROBOGUIDE | the robot stopped, then on along the same path within 0.17 mm, the last point at 0.000 mm; the counters RAPID keeps |
| `WaitRob \InPos` after a move through a zone, as a zero incremental FINE move, run on ROBOGUIDE | the robot on the point before the next line, 0.000 mm (9.3 mm before it without) |
| With `--karel`: `ExitCycle` in the program and from a TRAP that stopped the robot, run on ROBOGUIDE | the program run again from its first line, the data RAPID keeps, no alarm |
| With `--karel`: a work object's frame computed from a pose chosen in the branches of an `IF`, run on ROBOGUIDE | the flange where RAPID puts it, within 0.001 mm |
| A routine given a tool by reference that sets its tframe, a bool by reference, an optional point, run on ROBOGUIDE | the flange where RAPID puts it, 0.000 mm; the values RAPID works out |
| FUNCs giving a text, as TP programs writing a string register, run on ROBOGUIDE | the texts RAPID works out |
| `TPWrite` of a value known at conversion time written into the `MESSAGE`; with `--karel`, of a value known at run time by CrossArm's KAREL program, run on ROBOGUIDE | the lines RAPID writes, number for number |

## Sections

1. [The test corpus](#1-the-test-corpus)
2. [Round trip through a FANUC controller](#2-round-trip-through-a-fanuc-controller)
3. [Arm configuration measured on both controllers](#3-arm-configuration-measured-on-both-controllers)
4. [Geometry](#4-geometry)
5. [Same flange pose on both controllers](#5-same-flange-pose-on-both-controllers)
6. [Frames set by program](#6-frames-set-by-program)
7. [Calls with arguments, run](#7-calls-with-arguments-run)
8. [Conditions from the backup's own functions, run](#8-conditions-from-the-backups-own-functions-run)
9. [Waits with a time limit, run](#9-waits-with-a-time-limit-run)
10. [Every program of the test corpus, loaded](#10-every-program-of-the-test-corpus-loaded)
11. [Stored as written, and every probe run again unattended](#11-stored-as-written-and-every-probe-run-again-unattended)
12. [Speeds and zones, measured on both robots](#12-speeds-and-zones-measured-on-both-robots)
13. [The path where zones matter](#13-the-path-where-zones-matter)
14. [Other robots](#14-other-robots)
15. [Frames and points the programs compute](#15-frames-and-points-the-programs-compute)
16. [TEST and CASE, run](#16-test-and-case-run)
17. [Pulses, inverted outputs, clocks and analog outputs, run](#17-pulses-inverted-outputs-clocks-and-analog-outputs-run)
18. [Routines given their points, and arrays of points, run](#18-routines-given-their-points-and-arrays-of-points-run)
19. [Arrays of numbers, run](#19-arrays-of-numbers-run)
20. [Interrupts, run](#20-interrupts-run)
21. [Records and nums passed by reference, run](#21-records-and-nums-passed-by-reference-run)
22. [Points worked out at run time, run](#22-points-worked-out-at-run-time-run)
23. [Records kept field by field, run](#23-records-kept-field-by-field-run)
24. [Strings in string registers, run](#24-strings-in-string-registers-run)
25. [Arrays the programs write, run](#25-arrays-the-programs-write-run)
26. [Bools set to a condition, run](#26-bools-set-to-a-condition-run)
27. [Points passed by reference, run](#27-points-passed-by-reference-run)
28. [An output set at a fine point, run](#28-an-output-set-at-a-fine-point-run)
29. [Waits with a time flag, run](#29-waits-with-a-time-flag-run)
30. [A search, run](#30-a-search-run)
31. [Arrays of bools, run](#31-arrays-of-bools-run)
32. [Speeds and zones given to a routine, run](#32-speeds-and-zones-given-to-a-routine-run)
33. [Binary .TP programs made by MakeTP, run](#33-binary-tp-programs-made-by-maketp-run)
34. [Jointtargets read on the robot, run](#34-jointtargets-read-on-the-robot-run)
35. [Programs the integrator provides, run](#35-programs-the-integrator-provides-run)
36. [Converting again, the touch-ups kept, run](#36-converting-again-the-touch-ups-kept-run)
37. [KAREL programs called from TP, run](#37-karel-programs-called-from-tp-run)
38. [Poses and frames computed at run time, run](#38-poses-and-frames-computed-at-run-time-run)
39. [Text files, run](#39-text-files-run)
40. [Frames written part by part and copied, run](#40-frames-written-part-by-part-and-copied-run)
41. [FUNCs copied into their calls, run](#41-funcs-copied-into-their-calls-run)
42. [Functions the integrator provides, run](#42-functions-the-integrator-provides-run)
43. [System variables read by TP, refused](#43-system-variables-read-by-tp-refused)
44. [FUNCs of the backup as TP programs, run](#44-funcs-of-the-backup-as-tp-programs-run)
45. [Errors the program raises itself, run](#45-errors-the-program-raises-itself-run)
46. [Conditions left to the integrator, run](#46-conditions-left-to-the-integrator-run)
47. [FOR loops and their bounds, run](#47-for-loops-and-their-bounds-run)
48. [Optional arguments, run](#48-optional-arguments-run)
49. [Stationary tool and held work object (Remote TCP), run](#49-stationary-tool-and-held-work-object-remote-tcp-run)
50. [StopMove and StartMove, run](#50-stopmove-and-startmove-run)
51. [WaitRob after a move through a zone, run](#51-waitrob-after-a-move-through-a-zone-run)
52. [ExitCycle, run](#52-exitcycle-run)
53. [A frame from a pose chosen in the branches of an IF, run](#53-a-frame-from-a-pose-chosen-in-the-branches-of-an-if-run)
54. [A tool passed by reference, run](#54-a-tool-passed-by-reference-run)
55. [FUNCs giving a text, as TP programs, run](#55-funcs-giving-a-text-as-tp-programs-run)
56. [TPWrite showing a value, run](#56-tpwrite-showing-a-value-run)
57. [ufmec, RelTool and poses worked out at run time, run](#57-ufmec-reltool-and-poses-worked-out-at-run-time-run)

## 1. The test corpus

Besides the demo programs committed here, CrossArm is tested on a local corpus it does not
distribute, written for testing: three RobotWare backups and three FANUC backups, each in the style
of a different integrator (a palletizing and machine-tending cell with a PLC task, a deburring cell
that builds its tools and fixtures in RAPID, an assembly cell run as a state machine over three
tasks), with as much of RAPID and of TP as the controllers offer; since 1.8, also a set of RAPID
modules of calibration routines that compute tools and work objects while the robot runs (calibrated
part by part, copied, built by FUNCs), since 1.12 one testing the operating mode and operator dialogs, and since
1.13 modules of loops with computed bounds, module loads, optional arguments, tools built from records and a
stationary tool with held parts, and since 1.14 modules of motion paused on inputs, cycles ended from TRAPs,
gauges calibrating the tool they are given, world zones, module loads, FUNCs giving texts and tasks working
together, and since 1.15 one of operator messages showing values, and since 1.17 a module of library routines (counted apart, with the
figures of the calibration modules that predate it) and a line of three cells sharing one standard library, for
the kit and the fleet report (counted apart, not in these figures). Without `--karel` and without provided routines, CrossArm converts
87 %, 93 % and 91 % of the instructions of the three RobotWare backups, and 89 % of the calibration modules
as they stood until 1.13. The edge-case modules added in 1.14 (world zones, motion paused on inputs, cycles ended
from TRAPs, tasks working together: forms TP has none for without `--karel`, or at all, and safety that CrossArm
never counts as converted) and the one of 1.15 are counted apart: 63 % on their own (59 % for those of 1.14).
Together, 79 %: the figure went down in 1.14 because the test got harder, not because less is converted (the
modules of 1.13 still give 89 %). It is checked on the controllers
themselves: RobotStudio loads every RAPID task, every reference resolved (the World Zones
instructions aside, an option the virtual controller lacks); the three FANUC backups are what three
ROBOGUIDE controllers (R-2000iC/190S, ARC Mate 120iD, R-1000iA/80F) hold once their programs are
loaded, exported from them.

- **RAPID side:** every module parses with zero syntax errors.
- **FANUC side:** every TP program goes through the `.LS` parser and back through the writer
  **byte for byte**; a file that is not a program is refused rather than half-read.
- **Robustness:** deliberately corrupted RAPID — 400 cases from the demo programs in CI, 800 from
  the test corpus — goes through the parser and the converter without a single crash
  ([tests/rapid/test_fuzz.py](../tests/rapid/test_fuzz.py)).
- The tests for this corpus run locally and are skipped in CI.

### Public programs

Because we wrote the test corpus, it says little about programs we did not write. So CrossArm is also
run on a second local corpus: RAPID programs published on the Internet under permissive open-source
licences, read and converted as they are, every program written loaded on ROBOGUIDE. CrossArm converts
**about 65 %** of their instructions, from about 15 % to all of them depending on the project, where it
converts 87 % to 93 % of the test corpus. The projects that convert least are built around files,
sockets, operator dialogs and error handlers, or are libraries using data declared in other projects.

What the figure does not say:

- **Converted means written in TP and loaded by the controller without an error**, not validated on
  a robot. Only the probes below compare what the programs compute and where they move; the points
  stay theoretical, within 10 mm of the ABB's path, to be touched up at commissioning.
- It is indicative, neither stable nor reproducible: the corpus is not distributed (its licences do
  not allow it here), it changes as programs are added, and the figure is rounded.
- The projects are mostly students' work and libraries, not an industrial integrator's code; copies of
  one project in several folders are counted as many times as they appear.

**Reading `.LS` back, losslessly.** The parser's contract is `write_ls(parse_ls(text)) == text`. That
is what lets CrossArm check itself without a controller, and it holds on every `.LS` file in this
repository, including the programs ROBOGUIDE exported back. Holding it meant keeping what controllers
really write rather than what a generator would: the spaces before each `;` (anything from 0 to 18),
task-control values, a `LINE_COUNT` that does not match the body, an empty `/APPL` section. It also
exposed a writer bug: a converted axis of −0.0 was written `-0.000`, a form no controller writes.

## 2. Round trip through a FANUC controller

The generated programs were loaded into ROBOGUIDE, compiled by the virtual controller without
error, then exported back. CrossArm's output matches that export **byte for byte**. The only
exception is the header values the controller computes itself. Every TP construct CrossArm emits is
covered:
- motions: J / L / C, cartesian and joint `/POS`;
- logic: mixed-logic `IF`, `FOR`, `LBL`/`JMP`;
- instructions: `WAIT`, registers, flags, digital and group I/O, operator messages.

A probe also measured the `MESSAGE[...]` limit. Texts of 25, 32 and 40 characters are accepted but
silently cut to 24 by the controller. CrossArm cuts at the same length and says so in the report.

See [fanuc_ls_format.md](fanuc_ls_format.md).

## 3. Arm configuration measured on both controllers

ABB `confdata` and FANUC `CONFIG` encode the arm posture differently, and no reference maps one to
the other reliably. So CrossArm measures it:

- [tools/make_config_probes.py](../tools/make_config_probes.py) turns one list of joint sets into a
  FANUC program and a RAPID module.
- ROBOGUIDE (M-20iD/25) computes `CONFIG`, position and orientation for each set.
- RobotStudio (IRB 6700, `CalcRobT`) computes `confdata`, position and orientation for the same sets.
- Fitting kinematic models to both sets of measurements gives the conventions below. Both fits
  are exact to the printed precision. They also recover the arm dimensions: 75 / 840 / 215 / 890 mm
  for the M-20iD/25, its documented kinematics.

| Axis | ABB | FANUC | Consequence |
|---|---|---|---|
| J1, J2 | + | + | same |
| J3 | relative to the upper arm | absolute (J2/J3 coupling) | `J3_fanuc = -(J2 + J3)_abb` |
| J4, J5, J6 | + | **−** | all three wrist axes reversed |
| flange frame | — | reported 180° about z | `J6_fanuc = 180 - J6_abb` |

The mapping `confdata → 'F/N U/D T/B, t1, t4, t6'` is then checked in
[tests/convert/test_configuration.py](../tests/convert/test_configuration.py) against:
- the measurements of both controllers;
- a J3 sweep across the elbow singularity, where the ABB bit flips exactly at the predicted −81.83°;
- 5000 random postures.

## 4. Geometry

Quaternion → W, P, R is checked on known orientations and on 2000 random rotations, including gimbal
lock.

## 5. Same flange pose on both controllers

The final check measures the whole chain end to end.
[tools/make_pose_probe.py](../tools/make_pose_probe.py) writes 16 test moves that combine:
- three tools with asymmetric offsets, two of them rotated;
- work objects with a rotated user frame and an object frame on top;
- `Offs`, `RelTool` with rotations, and one inside the other.

CrossArm converts the moves. Then each controller works out where the robot flange ends up, in the
world frame:
- RobotStudio computes it with `PoseMult` / `PoseInv`;
- ROBOGUIDE (M-20iD/25) runs the converted program with the frames CrossArm derived, and records
  the faceplate pose after each move.

| Comparison | Worst gap over 16 moves |
|---|---|
| RobotStudio vs CrossArm's own computation | 0.0007 mm, 0.00001° |
| RobotStudio vs ROBOGUIDE running the converted program | **0.004 mm, 0.001°** |

Both gaps are at the print precision of the controllers. The two measurement files are in
[tests/fixtures/probes/pose/results/](../tests/fixtures/probes/pose/results/), and
[tests/convert/test_pose_probe.py](../tests/convert/test_pose_probe.py) fails if a change to CrossArm
moves a single flange by more than 0.05 mm or 0.01°.

The same moves converted with `"tool_pin": "+x"` (the ABB flanges half a turn about z, the usual
`[0,0,1,0]` orientation pointing down) put the ROBOGUIDE faceplate half a turn about z from the
flange RobotStudio computes, within 0.004 mm and 0.001°: the tool turned on its flange, the TCP
where RAPID puts it ([tests/fixtures/probes/pin/](../tests/fixtures/probes/pin/)).

## 6. Frames set by program

`SETUP_FRAMES.LS` was run on ROBOGUIDE with frames unlike those already on the robot, then read back
into position registers ([tools/make_setup_probe.py](../tools/make_setup_probe.py)). The robot is
left with the frames of the report within 0.0004 mm and 0.0005°. Payloads cannot be set the same
way: the controller holds the payload schedules read-only for TP programs, so the report gives them
in the units of the payload screen.

## 7. Calls with arguments, run

[tools/make_arg_probe.py](../tools/make_arg_probe.py) converts a module of calls with num, bool and
switch arguments (negative and decimal values, switches given or not, arguments passed on, a
parameter the routine changes, a FOR bounded by an argument, a WAIT on one). Run on ROBOGUIDE, it
leaves every register with the value RAPID computes, and the controller stores the five programs
line for line as CrossArm writes them. On the way, a probe of negative constants showed the
controller's own forms: `(-2.5)` in assignments, calculations, FOR bounds and CALL arguments, where
the bare form is refused. No `.LS` written by a controller had shown one before. That probe only
loaded its programs, and it took `-2.5` as the form of conditions; run, in 1.5, a condition with the
bare form (`IF (R[1]>-30)`, `WAIT`, `F[n]=(...)`) stops the program with INTP-202 (syntax error).
CrossArm 1.5 writes `(-30)` there too, which runs ([section 34](#34-jointtargets-read-on-the-robot-run)).

**Text arguments.** A string passed in a call (`CALL FAULT('Pince non ouverte')`) reaches the routine
whole: `SR[5]=AR[1]` holds it, `STRLEN AR[1]` measures it. The controller takes 38 characters per
string, whatever the length of the line, refuses an apostrophe inside, and has no way to show the
text: `MESSAGE` takes fixed text, and writing it into a user alarm (`$UALRM_MSG[1]=AR[1]`) runs
without setting anything. So CrossArm passes the text, and leaves a `TPWrite` of it TODO.

## 8. Conditions from the backup's own functions, run

[tools/make_condition_probe.py](../tools/make_condition_probe.py) converts conditions calling bool
functions of the common shape (`IF x=0 OR RobOS()=FALSE THEN RETURN TRUE`), compared with
TRUE and FALSE, negated, nested in another function, in a `WHILE` and a `WaitUntil`, and a negated
group next to `AND` (`a AND NOT (b OR c)`), which needs its parentheses in TP. Run on ROBOGUIDE,
every register holds the value RAPID computes on a real controller, and the programs are stored as
CrossArm writes them. Writing its tests showed that CrossArm used to drop those parentheses:
`a AND NOT (b AND c)` came out as `a AND NOT b OR NOT c`.

## 9. Waits with a time limit, run

[tools/make_wait_probe.py](../tools/make_wait_probe.py) converts waits with `\MaxTime` whose `ERROR`
handler goes on (`TRYNEXT`) or tries again (`RETRY`) before leaving the routine. Its first version
used `WAIT ... TIMEOUT` with `$WAITTMOUT` set by the program: the controller refused (VARS-010, the
variable is write-protected for programs). Each wait is now a loop on a timer. Run on ROBOGUIDE,
every register holds the value RAPID computes, the waits take 1.47 s for the 1.4 s of their
`MaxTime`, and the controller stores the four programs as CrossArm writes them — down to `R[4]<.5`,
not `<0.5`, in conditions.

## 10. Every program of the test corpus, loaded

The 130 programs converted from the three RobotWare backups of the test corpus were loaded on
ROBOGUIDE by FTP, and the controller's error log read for any it refused: all 130 load. Earlier
conversions of larger backups found two causes of refusal, both fixed: a group output set from a
group input (`GO[4]=GI[3]`), and selecting more tool or user frames than the controller holds. The
frames past the limit are loaded from position registers before use;
[tools/make_bank_probe.py](../tools/make_bank_probe.py) runs the pose probe's moves that way on a
controller of 2 tool frames and 1 user frame, and the flanges land within 0.004 mm of RobotStudio's.

**Loaded in full and read back (1.15).** [tools/load_all.py](../tools/load_all.py) loads a whole conversion the
way the report says to (the KAREL programs, then `SETUP_FRAMES`, then the `.LS` of every task), notes each refusal
(the controller's answer and its error log), reads every program back from the controller and compares it with
its file, checks that every `CALL` finds its program, then deletes what it loaded. On ROBOGUIDE (R-1000iA/80F,
V10.10, with the KAREL option), on 2026-12-18:

| Test-corpus backup | Without `--karel` | With `--karel` (TP + KAREL programs) |
|---|---|---|
| assembly cell, three tasks | 34 of 34 | 35 of 35 (34 + 1) |
| calibration modules | 98 of 98 | 113 of 113 (108 + 5) |
| palletizing cell, two tasks | 56 of 56 | 57 of 57 (56 + 1) |
| deburring cell, two tasks | 40 of 40 | 42 of 42 (40 + 2) |
| in all | 228 loaded, none refused, none changed by the controller, no `CALL` without its program | 247, the same |

Read back, the controller keeps every program as written, with two differences that are its own way of listing
them: a constant shown with six significant digits (it runs with the value written), and an empty text argument
`''` listed `'...'` (the program receives an empty text). The first loads of 1.15 found one difference, now fixed: a
remark longer than 32 characters was cut by the controller (CrossArm now writes none longer).

**The commissioning pack, loaded in its own order (1.16).** `convert --pack` writes a `PACK` folder with a
`README.txt` giving the loading order; [tools/load_all.py](../tools/load_all.py) loads a pack in that order. On the
same controller (R-1000iA/80F, V10.10), on 2026-12-18: the pack of the assembly cell loaded 34 of 34 programs, the
packs of the calibration modules 98 of 98 without `--karel` and 113 of 113 with it (5 KAREL programs and 108
programs), with no refusal, no program changed by the controller and no `CALL` left without its program.

**A kit and the cells of a line, loaded (1.17).** On the same controller, on 2026-12-21, the kit of a synthetic line
of three cells sharing one standard library ([migrating a fleet of cells](fleet.md)) loaded 22 of 22 programs
without `--karel` and 23 of 23 with it, and each cell converted with that kit (`convert --kit`) loaded in full: 22
of 22, 21 of 21 and 23 of 23 programs, 24 of 24 with `--karel` for the third (its three routines that differ from
the kit's converted with the cell). No refusal, no program changed by the controller, no `CALL` left without its
program.

**Run the way a cell starts them (1.15).** [tools/run_all.py](../tools/run_all.py) then runs a conversion: a 30 %
speed override, a joint move home, `SETUP_FRAMES`, the registers the report asks to set, then the main program or
another entry program, with its arguments. A `WAIT` on digital inputs is answered by simulating the inputs, as the
cell's sensors would, and a `PAUSE` written in a program is continued, as the operator would; each run ends, or
stops and is classed. Registers, frames, outputs, flags and files are put back after it. The same day, 37 runs of
the main programs and of the cycles they call, without `--karel`:

| Where a run ends | Runs | What it is |
|---|---|---|
| the program comes back | 24 of 37 | |
| still running at its time limit (60 to 90 s) | 3 | cycles that loop on, or wait for an operator to continue |
| waiting on an input or an output another task sets | 3 | the cell: the other task, or a sensor loop with a timer |
| group I/O the cell does not have (`GO[1]=0`, `R[2]=GI[1]`) | 3 | the cell: the simulated robot has no group I/O configured |
| a point out of reach, or an axis past its limit | 4 | the robot: points taught for an IRB 4600 and an IRB 6700, run on an R-1000iA/80F |

No run stopped on the converted logic: no register, `CALL`, argument or KAREL error. With `--karel`, the
calibration cycles writing values with `CA_TPWRITE` and using tools calibrated at run time come back, and a cycle
ended by `ExitCycle` starts again from its first line, as in RAPID. The run found one difference, now fixed: a
point exactly on J6 = 180 moved to with a tool kept in a bank register got turn 0 in its `CONFIG`, and the
controller refused the move (MOTN-018).

## 11. Stored as written, and every probe run again unattended

Every program converted from the test corpus, 234 forms of instruction between them, was loaded on
ROBOGUIDE and read back from it: the controller stores every one as CrossArm wrote it, register and
frame names aside. Forms that first differed by a space before the `;` are now written the
controller's way.

[tools/probe_all.py](../tools/probe_all.py) then runs the probes again on both simulators with
nobody at either pendant, in about half an hour. On ROBOGUIDE: FTP to load, a small KAREL program called
from the robot's web server to run ([tools/ca_web.kl](../tools/ca_web.kl); the FANUC COM interface when its
licence is there), the robot's web pages to read: the measurements need no FANUC licence beyond ROBOGUIDE
itself. Before each group of probes the cell is checked (the robot, its options, no program but its own) and
its registers, frames and outputs are put back after it ([tools/cells.py](../tools/cells.py)). On RobotStudio, where RobotWare 7 and 8 give a PC
program no right to load or start programs, a small RAPID module started once
([tools/CrossArmServer.mod](../tools/CrossArmServer.mod)) loads and runs each probe module itself, and
the results are read from the virtual controller's `HOME:` folder:

| Probe | Checked on the controller |
|---|---|
| negative constants | the one refused form is still the only one refused (load only: see [section 7](#7-calls-with-arguments-run)) |
| calls with arguments | 7 registers as RAPID computes them |
| conditions | 4 registers as RAPID computes them |
| waits with MaxTime | 3 registers, and 1.47 s of waiting for 1.4 s of MaxTime |
| SETUP_FRAMES | 5 frames within 0.0004 mm, 0.0005° |
| flange poses | 16 moves within 0.004 mm, 0.001° of RobotStudio |
| tool pin on +x | the same moves, tools turned: faceplate half a turn about z, within 0.004 mm, 0.001° |
| frames from registers | the same 16 moves, frames loaded from registers: same flanges |
| computed frames | 9 moves within 0.005 mm, 0.001° of RobotStudio ([section 15](#15-frames-and-points-the-programs-compute)) |
| `TEST` / `CASE` as `SELECT` | 3 registers as RAPID computes them ([section 16](#16-test-and-case-run)) |
| pulses, clocks, analog outputs, payloads | 3 registers as RAPID computes them, the payload of the tool with the part active ([section 17](#17-pulses-inverted-outputs-clocks-and-analog-outputs-run)) |
| routines given their points, arrays of points | 43 moves where the moves written out go ([section 18](#18-routines-given-their-points-and-arrays-of-points-run)) |
| arrays of numbers indexed at run time | 3 registers as RAPID computes them ([section 19](#19-arrays-of-numbers-run)) |
| interrupts | 6 registers as RAPID computes them ([section 20](#20-interrupts-run)) |
| records and nums passed by reference | 3 registers as RAPID computes them ([section 21](#21-records-and-nums-passed-by-reference-run)) |
| points worked out at run time | 13 moves where the moves written out go ([section 22](#22-points-worked-out-at-run-time-run)) |
| records kept field by field | 7 registers as RAPID computes them, in three programs (speed and zone as constants, from registers) ([section 23](#23-records-kept-field-by-field-run)) |
| strings in string registers | 20 registers as RAPID computes them ([section 24](#24-strings-in-string-registers-run)) |
| arrays the programs write | 5 registers as RAPID computes them ([section 25](#25-arrays-the-programs-write-run)) |
| bools set to a condition | 6 registers as RAPID computes them ([section 26](#26-bools-set-to-a-condition-run)) |
| points passed by reference | 5 registers as RAPID computes them, after 4 moves ([section 27](#27-points-passed-by-reference-run)) |
| an output set at a fine point | set 0.000 mm from the point ([section 28](#28-an-output-set-at-a-fine-point-run)) |
| waits with a time flag | 2 registers as RAPID computes them ([section 29](#29-waits-with-a-time-flag-run)) |
| a search | the point found within 0.1 mm of the switch, `\Sup` on to the point, a pause with the input on at the start ([section 30](#30-a-search-run)) |
| arrays of bools | 4 registers as RAPID computes them ([section 31](#31-arrays-of-bools-run)) |
| speeds and zones given to a routine | 1 register as RAPID computes it, the moves in the time they take with constants ([section 32](#32-speeds-and-zones-given-to-a-routine-run)) |
| binary `.TP` made by MakeTP | 4 `.TP` loaded, run, registers as RAPID computes them, decoded back to the lines of their `.LS` ([section 33](#33-binary-tp-programs-made-by-maketp-run)) |
| jointtargets read on the robot | 21 registers within 0.01° of the ABB axes ([section 34](#34-jointtargets-read-on-the-robot-run)) |
| programs the integrator provides | the caller loads without them and stops on the `CALL` (INTP-222); with them, 6 registers as expected ([section 35](#35-programs-the-integrator-provides-run)) |
| touch-ups kept when converting again | 2 points touched up, 4 statuses as expected from the `.LS` and from the `.TP`, the robot at each point within 0.001 mm ([section 36](#36-converting-again-the-touch-ups-kept-run)) |
| KAREL programs called from TP (`--karel`) | the caller stops on the `CALL` without the `.pc`; `PoseMult` within 0.001 mm; 5 wrong arguments, each its alarm ([section 37](#37-karel-programs-called-from-tp-run)) |
| poses and frames computed at run time (`--karel`) | `PoseInv`, `RelTool`, `DefFrame` within 0.001 mm and 0.01°; the moves in frames calibrated at run time where RAPID puts them ([section 38](#38-poses-and-frames-computed-at-run-time-run)) |
| text files (`--karel`) | the files read back byte for byte; 4 errors, each its alarm ([section 39](#39-text-files-run)) |
| frames written part by part and copied | 12 flanges within 0.001 mm of RAPID ([section 40](#40-frames-written-part-by-part-and-copied-run)) |
| FUNCs copied into their calls | 13 flanges within 0.001 mm of RAPID ([section 41](#41-funcs-copied-into-their-calls-run)) |
| functions the integrator provides | 1 register and 5 flanges as RAPID computes them ([section 42](#42-functions-the-integrator-provides-run)) |
| system variables read by TP | each read stops the program (VARS-034); the selections from a register load ([section 43](#43-system-variables-read-by-tp-refused)) |
| FUNCs of the backup as TP programs | 12 values as RAPID works them out, the positions within 0.0001 mm ([section 44](#44-funcs-of-the-backup-as-tp-programs-run)) |
| errors the program raises itself | 8 values as RAPID works them out ([section 45](#45-errors-the-program-raises-itself-run)) |
| conditions left to the integrator | as written, none of the 5 instructions runs; the jumps replaced, 6 values as RAPID works them out ([section 46](#46-conditions-left-to-the-integrator-run)) |
| `FOR` bounds | the turns RAPID makes, the end copied when the body changes it; a bound left to set, no turn ([section 47](#47-for-loops-and-their-bounds-run)) |
| optional arguments | the values RAPID works out, given, absent and passed on ([section 48](#48-optional-arguments-run)) |
| Remote TCP | the flange within 0.001 mm of RAPID; the stationary TCP on the line and the circle; `J ... RTCP` refused ([section 49](#49-stationary-tool-and-held-work-object-remote-tcp-run)) |
| `StopMove` / `StartMove` (`--karel`) | 4 stops on inputs, the robot on along the same path within 0.17 mm, the counters RAPID keeps ([section 50](#50-stopmove-and-startmove-run)) |
| `WaitRob \InPos` | the robot on the point, 0.000 mm, in the program and after a call ([section 51](#51-waitrob-after-a-move-through-a-zone-run)) |
| `ExitCycle` (`--karel`) | 3 cycles, each run again from its first line, the data RAPID keeps ([section 52](#52-exitcycle-run)) |
| frame from a pose chosen in branches (`--karel`) | 4 moves within 0.001 mm of RAPID ([section 53](#53-a-frame-from-a-pose-chosen-in-the-branches-of-an-if-run)) |
| tool passed by reference | the flange 0.000 mm from RAPID with two tools; bools and optional points as RAPID ([section 54](#54-a-tool-passed-by-reference-run)) |
| FUNCs giving a text | 6 texts as RAPID works them out ([section 55](#55-funcs-giving-a-text-as-tp-programs-run)) |
| `TPWrite` showing a value (`--karel`) | 25 lines as RAPID writes them ([section 56](#56-tpwrite-showing-a-value-run)) |
| `RelTool()` displaced or turned at run time, pose parameters | 34 moves within 0.001 mm and 0.000° of the same moves written out ([section 57](#57-ufmec-reltool-and-poses-worked-out-at-run-time-run)) |
| ABB probe modules (RobotStudio) | the 17 modules write what RobotStudio measured before, number for number; `ufmec` with `ufprog` TRUE: the same moves whatever the name ([section 57](#57-ufmec-reltool-and-poses-worked-out-at-run-time-run)) |

For 1.10.0, on 2026-10-12, every probe was run again, in groups of under ten minutes: the 39 on ROBOGUIDE
(R-1000iA/80F, V10.10, with the KAREL option), two of them new (FUNCs of the backup as TP programs, errors the
program raises itself), and the ABB probe modules on RobotStudio. Each gave what was measured. A first run of
the search probe sampled the speeds differently and was run again alone, as measured; the KAREL probe now sets
the position register it clears to a Cartesian position first, which another probe could leave as joints.
For 1.12.0, on 2026-10-13, the new probe (conditions left to the integrator) and those whose forms it uses
(conditions, flags, `SELECT`, FUNCs as TP programs, errors raised, system variables) were run and gave what was
measured. For 1.13.0, on 2026-10-13, the three new probes (`FOR` bounds, optional arguments, Remote TCP, on the
R-1000iA/80F with the Remote TCP option added) and those whose forms they use (calls with arguments, conditions,
frames written part by part, FUNCs copied into their calls and as TP programs, functions the integrator provides,
poses computed by KAREL, system variables) were run and gave what was measured. For 1.14.0, on 2026-10-14, the six
new probes (`StopMove` / `StartMove`, `WaitRob`, `ExitCycle`, a frame from a pose chosen in branches, a tool passed
by reference, FUNCs giving a text) were run on the R-1000iA/80F (V10.10, with the KAREL option) and gave what was
measured. For 1.15.0, on 2026-12-18, every probe was run again, in groups of under ten minutes: the 50 on ROBOGUIDE
(R-1000iA/80F, V10.10, with the KAREL option), one of them new (`TPWrite` showing a value), through the KAREL
program called from the robot's web server, and the ABB probe modules on RobotStudio. Each gave what was measured.
The probes that sample the robot as it moves read it about every 20 to 35 ms that way (2.5 ms through the COM
interface), and every 50 to 100 ms where reading back to back slowed the virtual controller's own clock: their
tolerances were left as they were, and they passed within them. For 1.17.0, on 2026-12-21, the new probe (`RelTool()`
displaced at run time, pose parameters) and those whose forms it uses (Remote TCP, frames written part by part, FUNCs
copied into their calls, optional arguments, points) were run on the R-1000iA/80F, and the ABB probe modules on
RobotStudio with the module added for `ufmec`. Each gave what was measured.

## 12. Speeds and zones, measured on both robots

Neither has an exact equivalent, and both depend on the robots, so both were measured:
[tools/probe_motion.py](../tools/probe_motion.py) runs the same moves on the IRB 6700 of a
RobotStudio station and on the M-20iD/25 of a ROBOGUIDE cell, timed by each controller's clock, the
TCP read while it moves (every millisecond or so, through the ABB PC SDK and the FANUC COM
interface). 86 runs on the ABB and 96 on the FANUC:

- **Linear moves** take as long on both at the same mm/s, up to 1000 mm/s: the speed carries over.
- **Joint moves**: a MoveJ takes about as long as its TCP path at the RAPID speed; a J move, its
  joint path at a share of the axes' top speed. The J % that takes as long as each RAPID speed
  gives the TCP speed a J 100 % move reaches: 3,800 to 5,300 mm/s depending on the move, nearly the
  same at every speed. CrossArm divides by 4500. The former 2000 made the FANUC 2 to 2.5 times
  faster than the ABB.
- **Zones**: a RAPID zone rounds a corner by about the same distance at any speed (`z10`: 5 mm at
  200 to 1000 mm/s); a CNT, by more the faster the move (`CNT50`: 1.9 mm at 200 mm/s, 11 mm at
  1000). No single ratio fits, so CrossArm writes the smallest CNT that rounds a right-angle corner
  as much as the RAPID zone at the move's speed: `z10` is `CNT97` at 200 mm/s, `CNT54` at 500,
  `CNT31` at 1000. Where even `CNT100` rounds less (`z50` below about 700 mm/s), the report says so.
  The former rule, `CNT = radius in mm`, rounded `z10` by 0.5 mm instead of 5.

RAPID moves at speeds the fit never saw, converted by CrossArm and run on both robots:

| Check | FANUC against ABB |
|---|---|
| joint moves, 3 paths, v400 and v600 | −16 % to +19 % in time |
| right-angle corner, linear, z5 to z30, v300 and v600 | −1 % to +3 % in time, corner cut within 0.8 mm (z30 at v300: CNT100 rounds less, as reported) |
| the same corner in joint moves, z10 and z20, v600 | corner cut within 0.15 mm |

[tests/convert/test_motion.py](../tests/convert/test_motion.py) fails if the profile CrossArm
converts with is not what the stored runs fit to, or if the check drifts.

## 13. The path where zones matter

A CNT that rounds more than the RAPID zone did takes the tool off the taught path where the
programmer did not expect it. [tools/make_path_probe.py](../tools/make_path_probe.py) runs the moves
where that counts, with the zones programs commonly use, on the IRB 6700 and, converted by CrossArm, on
an R-1000iA/80F and an R-2000iC/190S, and reads the TCP on both: approaches onto a part 100, 50 and
20 mm below the travel point, in linear and joint moves; retracts off it; a reversal; corners of 45
and 135 degrees; zigzags with 50 mm legs. 32 runs:

- **On the way down onto a part the FANUC stays on the line longer than the ABB** in every case
  (`z100` 100 mm above the part: straight for the last 86 mm, where the ABB is for 12), and passes
  closer to the approach point: into a slower move, a CNT rounds less than at the move's own speed.
- **Into a faster move it rounds more.** Off the top of a retract (300 mm/s, then 1000), the CNT
  for 300 mm/s cut the corner by 6.8 mm, where the ABB cut it by 4.9. CrossArm now matches a
  corner at the next move's speed when that is faster, past outputs and remarks in between: 1.3 mm.
  On the test corpus the rule lowers 72 CNT of 654 moves and raises none.
- **A reversal turns short of the bottom by up to 4 mm more.** Down and back up through a zone, the
  R-2000iC turns 5.6 mm short of the bottom with `z5` (the ABB 2.6), 12.1 with `z20` (9.5), still
  on the line: the tool goes less deep, not aside. The R-1000iA: 3.9 mm for 2.6 with `z5`, as
  the ABB with `z20`. The CNT is matched on a right-angle corner, which heavier arms round
  differently when they turn back.
- Everywhere else the FANUC is within 1 mm of the ABB or closer to the points.

So a converted program keeps to the ABB's path within 4 mm on the moves measured, and within about
a millimetre but for zoned reversals: well inside the 10 mm CrossArm aims for, since the points are
touched up on the robot anyway. [tests/convert/test_path_probe.py](../tests/convert/test_path_probe.py)
fails if the FANUC strays more than 1.5 mm further from the taught path than the ABB (4 mm short of
the bottom of a reversal), or leaves the line sooner on the way down onto a part.

## 14. Other robots

The probes were run again on an R-2000iC/190S and an R-1000iA/80F in ROBOGUIDE. At the same posture,
their flange has the ABB flange's orientation to within 1e-6, as the M-20iD/25's does, and CrossArm's
CONFIG is the one the controller computes ([tools/check_conventions.py](../tools/check_conventions.py),
with nobody at the pendant). The pose probe and every other probe pass on both. Two limits, both said
by the tool: with J4 off the arm's plane and J6 exactly on 180 (the arm's lengths would be needed),
and the elbow letter within a few degrees of the elbow singularity, where two arms of different
proportions part at the same joint angles.

On the way, a real fault: FANUC counts J6 = 180 exactly in turn 1 (turn 0 is open at both ends,
with a tolerance of about 0.0005 deg, measured), and a point written with turn 0 there is refused
(MOTN-018). An ABB target with J6 = 0 exactly, a tool straight down in front of the robot, is exactly
that point, and the demo's `pHome` was one. CrossArm now finds it from the pose, whatever the arm
([tools/make_boundary_probe.py](../tools/make_boundary_probe.py): every target reached).

**Speeds and zones differ from one arm to another.** Run the same way on an R-2000iC/190S, the motion
probe finds axes 2.25 times slower for the same TCP path (J 100 % reaches 2,000 mm/s, not 4,500) and
corners rounded 2 to 2.4 times more by the same CNT; with its own profile the check matches as well
(time within 27 %, corners within 1.4 mm). An R-1000iA/80F sits between the two: J 100 % reaches
3,400 mm/s, corners as round as the M-20iD's up to 500 mm/s and about 1.3 times rounder at 1,000
(check: time within 24 %, corners within 1.5 mm where CNT100 is enough). This is why CrossArm takes
the profile of the target robot's series ([user guide](guide.md#speeds-and-zones)).

## 15. Frames and points the programs compute

**What TP can do with a frame** was asked of the controller before choosing what to write
([tools/make_tp_frame_probe.py](../tools/make_tp_frame_probe.py), R-2000iC/190S): each candidate
instruction loaded alone, then a program that combines known values and moves with offsets, each
result read back and compared with a product of frames and with a component-by-component sum.

| Instruction | On ROBOGUIDE |
|---|---|
| `PR[a]=PR[b]+PR[c]` | adds component by component, W, P and R included: 76 mm and 6° from the product of the two frames |
| `PR[a]=PR[b]*PR[c]`, `PR[a]=PR[b]/PR[c]` | loads, then stops the program where it runs (INTP-202) |
| `PR[a]=PR[b]:PR[c]`, `PR[a]=UFRAME[n]+PR[b]`, `PR[a]=PR[b]*R[n]` | refused (ASBN-092) |
| `SIN`, `ATAN2`, `SQRT`, with brackets, parentheses or inside a calculation | refused (ASBN-092); several operators in one calculation, `R[1]=(R[2]*R[3]+R[4])`, load |
| `UFRAME[n]=PR[m]`, `PR[m]=UFRAME[n]` | exact |
| `PR[n]=LPOS` with a user frame selected | the pose in that frame, exact |
| `Offset,PR[n]` on a move | the offset added component by component in the selected user frame, W, P, R included |
| `OFFSET CONDITION PR[n],UFRAME[m]` then `Offset` | the offset expressed in that user frame |
| `Tool_Offset,PR[n]` on a move | the offset composed in the tool frame, rotations included |
| a joint point whose tool number is not the one selected | refused when it runs (INTP-253) |

A TP program can load a frame and move relative to it, but it cannot compute one. So CrossArm works
a computed frame out at conversion time, when every value it reads is fixed
([user guide](guide.md#frames-and-points-the-programs-compute)); a frame measured on the robot
(`CRobT`) stays TODO, as it would need KAREL, which has pose operators (not measured here).

**End to end.** [tools/make_compute_probe.py](../tools/make_compute_probe.py) writes a module that
builds its frames the way programs do: a tool made by a FUNC from a base tool and a `RECORD`, a
`uframe` copied from another work object, one work object computed four times with `DefFrame`
(each `\Origin`, then the first again), a point put together from `PoseVect`, `PoseInv`, `EulerZYX`
and `OrientZYX`, `RelTool` on that point, a `MoveAbsJ` with a stationary tool. CrossArm converts it
with no TODO. RobotStudio runs the same statements with each move replaced by the flange pose it
would reach; ROBOGUIDE runs what `SETUP_FRAMES.LS` sets, then the converted program:

| Comparison | Worst gap over 9 moves |
|---|---|
| RobotStudio vs ROBOGUIDE running the converted program | **0.005 mm, 0.001°** |

The three `DefFrame` origins put the flange in three places, the same on both; the fourth
computation reuses the first one's register; the `MoveAbsJ` runs, with the tool selected before it
(not compared: a joint target puts the flange elsewhere on another arm). The results are in
[tests/fixtures/probes/compute/results/](../tests/fixtures/probes/compute/results/), checked by
[tests/convert/test_compute_probe.py](../tests/convert/test_compute_probe.py).

**Only when certain.** A frame frozen at a wrong value would be worse than a TODO, so each way a value
can change keeps it: [tests/convert/test_compute.py](../tests/convert/test_compute.py) covers a PERS
another routine changes, one changed through an `INOUT` parameter (and one only read through a
`PERS` parameter, which does not count), `SetDataVal` on the data's type, a value set in one branch
of an `IF` (and the same value on both), a loop, a frame read from the robot and what derives from
it, a function that does more than compute.

On the test corpus, the deburring cell's burr tools, built by a FUNC from the spindle frame, and two
of its fixtures (a `uframe` copied, one from `DefFrame` on measured reference points) are worked out
and loaded from five registers; the fixture it measures with a search and the TCP it checks with
`CRobT` stay TODO, as calibrations. Computing them takes 9 TODO off the three backups, and the automatic
numbers of their mapping files do not move.

## 16. TEST and CASE, run

**What `SELECT` does** was asked of ROBOGUIDE first, with hand-written programs: every form loads
(values negative, decimal, repeated; a `CALL` with or without arguments on a line; no `ELSE`), the
controller indents the lines after the first by 7 spaces whatever they had, and stores `-1` as
`(-1)`. Run with each value: the first equal line wins, as the first `CASE` does in RAPID; with no
`ELSE` and no equal value the program goes on after the `SELECT`; a `CALL` made on a `SELECT` line
comes back after the `SELECT`. So a `CASE` that only calls a routine is written on its line, and the
other branches behind labels, each jumping to a common exit.

**End to end.** [tools/make_select_probe.py](../tools/make_select_probe.py) writes a module that runs
`TEST` in the shapes programs use: several values on a `CASE`, a negative and a decimal value, a
`CASE` that only calls a routine, an empty one, with and without `DEFAULT`, a value no `CASE` has, a
`TEST` nested in a `CASE`, one on a constant and one on a routine's argument. Each branch adds its own
weight to three totals, so a wrong branch shows. RobotStudio runs the RAPID, ROBOGUIDE the converted
programs:

| Total | RobotStudio | ROBOGUIDE |
|---|---|---|
| `nSum` | 21120 | 21120 |
| `nCalls` | 112 | 112 |
| `nPath` | 114 | 114 |

The results are in [tests/fixtures/probes/select/results](../tests/fixtures/probes/select/results).

## 17. Pulses, inverted outputs, clocks and analog outputs, run

**The forms** were asked of ROBOGUIDE first. `DO[1]=PULSE,0.5sec` loads and is stored with its zero;
the length is in tenths of a second: 0.25 is stored `0.3sec`, 0.05 `0.1sec`, a length below that is
dropped (the controller's default then applies), and 25.5 s is the longest (25.6 is refused). So
CrossArm rounds the length of a `PulseDO` to the tenth, with a warning when that changes it, and
leaves a longer pulse TODO. `DO[1]=(!DO[1])` loads. `AO[1]=` takes a constant, decimal or negative,
or a register, but not a calculation. `PAYLOAD[3]` loads and selects schedule 3 (`$PLST_PARNUM[1]`
reads 3 after it, 7 after `PAYLOAD[7]`); `PAYLOAD[11]` loads but stops the program when it runs.

**Run.** [tools/make_io_probe.py](../tools/make_io_probe.py) converts a module that inverts an output
twice, pulses another for half a second and reads it 0.1 s and 0.7 s in, times half a second with a
clock, sets an analog output with a scale from the mapping file, and grips a part between two joint
moves. On ROBOGUIDE the output is inverted and back, the pulse is on during its length and off
after, and the clock reads 0.500 s: every register as RAPID computes it; after the run the active
payload schedule is the one CrossArm gave the tool with the part. The virtual ABB controller has none of these signals, so the
RAPID side is worked out by hand, as for the argument probe. An analog output is not read back: the
probe checks that the line loads and runs.

## 18. Routines given their points, and arrays of points, run

**What a position register does** was asked of ROBOGUIDE first. A point recorded in user frame 1 and
copied into a position register (`PR[60]=P[1]`) keeps its values and its configuration; moved to
with user frame 2 selected, the robot goes to those values in frame 2 (`LPOS` read in frame 2 gives
them back). A move to a position register takes the frames selected when it runs, as a RAPID move
takes the tool and work object written in it with the robtarget it is given. `PR[62,3]=PR[62,3]+40`
moves the point 40 mm along the frame's z, as `Offs()` does. A register can also be named by another:
`L PR[R[5]]`, `J PR[R[5]]` and `PR[63]=PR[R[5]]` go to, and copy, the register whose number `R[5]` holds, and
the index can be worked out beforehand (`R[5]=R[1]*2`, `R[5]=R[5]+R[2]`, `R[5]=R[5]+76`).

**End to end.** [tools/make_point_probe.py](../tools/make_point_probe.py) converts forty-three moves
twice: through routines that take a robtarget (one approaches its point with `Offs()`, moves to it,
leaves with another `Offs()`; another passes its own point on, as it is and with `Offs()`) and through a
CONST 2 x 2 array walked in two FOR loops (each element moved to, and handed with `Offs()` to the first
routine), and written out with their points. ROBOGUIDE runs both, with the frames `SETUP_FRAMES` sets, and records the pose after
every move:

| Comparison | Worst gap |
|---|---|
| Moves through routines and arrays vs the moves written out, over 43 moves | **0.000 mm, 0.000°** |

The poses are the RAPID values themselves (the point 40 mm above, the retract offset by 10, -20 and
40 mm), the array's elements row after row, as the loops walk them. The results are in [tests/fixtures/probes/points/results](../tests/fixtures/probes/points/results).

## 19. Arrays of numbers, run

A numeric register named by another, `R[R[5]]`, reads in an assignment, a calculation, an `IF`
condition, a `FOR` bound and a `CALL` argument on ROBOGUIDE, and the values `SETUP_FRAMES` writes are
stored as the controller writes them (`R[81]=0.5` becomes `.5`, `(-2.5)` keeps its parentheses).

[tools/make_array_probe.py](../tools/make_array_probe.py) converts a module that reads a CONST table
of decimals and negatives, a CONST 2 x 3 table and a PERS table no program changes, in FOR loops,
sums, `IF` conditions, a `WHILE` whose index the loop moves, and a call given two elements at once.
Each read adds its own weight to three totals. RobotStudio runs the RAPID; ROBOGUIDE sets the tables
in their registers as `SETUP_FRAMES` does, then runs the converted programs:

| Total | RobotStudio | ROBOGUIDE |
|---|---|---|
| `nSum` | 160.75 | 160.75 |
| `nCalls` | 156 | 156 |
| `nHits` | 211 | 211 |

Writing the probe found a fault before it ran: a call given two elements, the first one's index
already worked out by the statement before, had both read through the same index register. A
statement now keeps every index register it reads. The results are in
[tests/fixtures/probes/arrays/results](../tests/fixtures/probes/arrays/results).

## 20. Interrupts, run

TP has no interrupt, but FANUC's Condition Monitor function comes close: a condition program holds
`WHEN DI[1]=ON+,CALL TRAP`, and `MONITOR NAME` arms it. Short probes on ROBOGUIDE (R-1000iA/80F)
measured how it behaves before CrossArm wrote any:

- it fires once and is then disarmed: a TRAP arms it again as it ends, and one armed again while a
  level condition holds fires again at once, where an edge (`ON+`, `OFF-`) fires once per edge, and
  not for a signal already set when armed, as `ISignalDI` does;
- the program stops while the TRAP runs, but the move under way goes on: a joint move took 3.762 s
  with a TRAP of 1 s during it, 3.761 s without, as a RAPID interrupt leaves the path alone;
- it stays active in the programs called, and after they return;
- the TRAP runs as a task of its own: calling a program with a motion group fails while the
  interrupted program holds the robot (INTP-222, PROG-040 Already locked by other task), so the TRAP
  and every routine it calls are written without one;
- the condition is checked periodically: an edge made at once after `MONITOR` is missed, one 0.05 s
  later is seen; a pulse of no width is missed, one of 0.02 s is seen. The report says so;
- a digital input simulated on the controller fires like the output the probes drive;
- a condition program refuses a remark, a flag, a timer and a condition with `AND`.

[tools/make_interrupt_probe.py](../tools/make_interrupt_probe.py) then converts a module that arms
`ISignalDO` on a rising edge, on a falling edge and with `\Single`, and `IPers` on a PERS; drives
the outputs and the PERS, puts one interrupt to sleep (`ISleep`) and wakes it (`IWatch`), pulses the
output from a called routine, and deletes them all (`IDelete`) before pulsing once more. Each TRAP
counts its calls, one of them through a routine it calls; one TRAP serves two interrupts, through a
relay each that notes which one called it. ROBOGUIDE runs the converted programs;
the counts RAPID gives are worked out by hand, the virtual ABB controller having no signal for
`ISignalDO` to watch:

| Count | RAPID | ROBOGUIDE |
|---|---|---|
| `nHits`: rising edges, one while asleep and one after `IDelete` not counted | 4 | 4 |
| `nOnce`: `\Single`, two rising edges | 1 | 1 |
| `nFall`: falling edges, the output already down when armed | 2 | 2 |
| `nWatch`: changes of the PERS, the last after `IDelete` not counted | 2 | 2 |
| `nLast`: the value the last one saw | 7 | 7 |
| `nShared`: a TRAP two interrupts share (rising and falling edges of one output), telling them apart by `INTNO`: up twice, down once | 12 | 12 |

On the test corpus, the palletizing cell's two interrupts on inputs convert; the one on a timer
(`ITimer`) and the assembly cell's, whose TRAP stops the motion (`StopMove`), stay TODO. The results
are in [tests/fixtures/probes/interrupts/results](../tests/fixtures/probes/interrupts/results).

## 21. Records and nums passed by reference, run

TP passes values only: a CALL argument is read as `AR[n]` and cannot be written. A record is passed
as the components the routine reads, each an argument of its own; a num passed by reference goes in a
register of the routine's own, which the caller reads back after the CALL.
[tools/make_param_probe.py](../tools/make_param_probe.py) converts a module that gives a routine two
records of the backup's own type (a loop count, a decimal, a bool), passes a num by reference to a
routine that adds to it and to one that passes it on and increments it, and changes the totals with
`Incr`, `Decr`, `Add` and `Clear`. RobotStudio runs the RAPID, ROBOGUIDE the converted programs:

| Total | RobotStudio | ROBOGUIDE |
|---|---|---|
| `nSum` | 10.5 | 10.5 |
| `nCount` | 11 | 11 |
| `nBack` | 4.5 | 4.5 |

Writing it found a routine passing on a parameter it had copied: it passed the value it was given,
not its copy. It now passes the copy. The point probe ([section 18](#18-routines-given-their-points-and-arrays-of-points-run))
gained `RelTool()` of a point given to a routine and of an array element, displaced and turned about
one axis and about all three, a displacement given negated, and a routine given its tool and work
object, called with two of each: forty-three moves. It now records the faceplate in the world frame
after each move, not the TCP in the frames the move ran in, which a routine selecting the wrong tool
would not show; the two tools put it 57 mm apart, and every move where the move written out puts it,
to the thousandth of a millimetre. Reading the programs back showed the
controller stores a register's component, `PR[95,3]=(-30)`, with four spaces before `;`, as it does
a whole register; CrossArm now writes it so.

## 22. Points worked out at run time, run

Palletizing programs work the place out as they go: `Offs()` of the pallet's corner by the loop counters
times the part's size, a turn on every other layer, the robot's own position read with `CRobT()`. TP
has none of that arithmetic in one line, but a position register can be copied from a P (whatever
frames are selected: measured), offset component by component, set from `LPOS`, and moved to in the
frames selected. A calculation of several operations is made one per line in scratch registers.

[tools/make_pallet_probe.py](../tools/make_pallet_probe.py) converts a module that places parts in two
FOR loops (`pPlace:=Offs(pOrigin,(c-1)*LENGTH+nShift{k},(k-1)*WIDTH,(k-1)*HEIGHT)`), turns them on the
second layer with `RelTool(pPlace,0,0,0\Rz:=90)`, moves above and onto each and to `Offs()` of the
corner by the counters written in the move, then reads `CRobT()`, moves its x and goes above it.
ROBOGUIDE runs it and the same moves with the points written out: thirteen moves, the faceplate at the
same pose to the thousandth of a millimetre. Reading the first conversion showed the three offsets
of one `Offs()` worked out in the same scratch register before any was added: each is now worked out
just before its line. On the test corpus, the palletizing cell's place is worked out so, and its
TODO go from 39 to 25.

## 23. Records kept field by field, run

A state machine often keeps its state in data of a RECORD type: its state, its counters, the speed and
zone of its moves. TP has no records. CrossArm keeps each field a program changes in a register (a bool
in a flag), named by its path, and writes a field no program changes as its value; a speed or zone
field is the value every write gives it, when they all give the same.

[tools/make_record_probe.py](../tools/make_record_probe.py) converts a module whose state machine
(`VAR probectrl recCtrl`) is set up by one routine, moved on by two others in a `WHILE` on a `TEST` of
its state, and read in a fourth; its moves run at the speed and zone the set-up routine gives a record
inside it. A PERS record no program changes is read, a bool field in an `IF`; a routine keeps a record
of its own, which RAPID sets to zeros at each call; a record is copied whole into another. RobotStudio
runs the RAPID, ROBOGUIDE the converted programs, then two variants giving the speed, then the zone
too, from registers (`L P[3] R[8]mm/sec`, `CNT R[9]`):

| Total | RobotStudio | ROBOGUIDE (3 programs) |
|---|---|---|
| state, written by three routines | 3 | 3 |
| counter | 11 | 11 |
| passes, the bool read in another routine | 3, 1 | 3, 1 |
| fields of a PERS no program changes, a bool among them | 1307 | 1307 |
| calls where the routine's own record was not zeros | 0 | 0 |
| the copy of a record (its counter, its bool) | 103 | 103 |
| 200 mm at the record's speed, then two moves through its zone | 0.620 s, 1.300 s | 0.745 s, 1.392 s |

The times differ as joint and linear moves of the same speed do between the two robots
([section 12](#12-speeds-and-zones-measured-on-both-robots)); from registers, the moves take the same time
as with constants, to 3 ms. The same probe loads the forms a bool or a string field would need: a
flag set from a condition or from another flag loads, a string register set from an argument or from
another loads, but not from text written in the program (`SR[20]='IDLE'`), and a comparison of two
string registers in parentheses is refused too (the form without them loads:
[section 24](#24-strings-in-string-registers-run)). Writing it found a field read inside a speed
(`recSaved.p.speed.v_tcp`) and a bool field copied from another: both converted now. It also found
that `CONST zonedata zPick:=z50` was not read: a predefined speed or zone given as the value of a data
is read now.

## 24. Strings in string registers, run

A state machine can keep its state in a string, a program read a text one character at a time. TP
has 25 string registers, but a TP line can neither write a text in one nor compare one with a text:
CrossArm loads a text written in the program through a program given it as an argument
(`CALL CA_TEXT(3,'IDLE',0)`) into a scratch register, just before it is compared or passed on, and
compares two string registers in the one form TP has, `IF SR[a]=SR[b],JMP LBL[n]`.

[tools/make_string_probe.py](../tools/make_string_probe.py) converts a module that counts the letters
of `"LOAD. ROBOT!!"` read one character at a time (`StrLen`, `StrPart`, an `IF` / `ELSEIF` on each),
runs a state machine whose state is a string (`WHILE strState<>"DONE"`), looks for texts (`StrMatch`,
found and not), writes numbers as texts (`NumToStr`, `ValToStr`), loads a text of 80 characters, an
empty one and one with an apostrophe, puts a text before itself, sets a string of a routine at each
call and passes texts to a routine taking one. RobotStudio runs the RAPID, ROBOGUIDE the converted
programs:

| Total | RobotStudio | ROBOGUIDE |
|---|---|---|
| A, O, spaces, !, other characters of "LOAD. ROBOT!!" | 1, 3, 1, 2, 6 | 1, 3, 1, 2, 6 |
| turns of the state machine | 3 | 3 |
| `StrMatch` found, not found | 7, 14 | 7, 14 |
| `NumToStr(3,0)+"-"+ValToStr(1)`: its length, compared with "3-1" | 3, 1 | 3, 1 |
| a text of 80 characters (3 pieces): its length, compared | 80, 1 | 80, 1 |
| `"<"+strState` compared with "<DONE"; an empty text's length + 10 | 1, 10 | 1, 10 |
| "it's" (a backquote on the FANUC): its length, compared with itself | 4, 1 | 4, 1 |
| a routine's own string, set at each of two calls | 2 | 2 |
| texts passed to a routine: their lengths, those equal to "42" | 10, 1 | 10, 1 |

A program written by hand measures what TP does otherwise than RAPID: TP finds 'A' and 'a' equal
(RAPID does not) but not 'A' and 'A '; `FINDSTR` finds 'ROBOT' in 'load robot' (RAPID's `StrMatch`
does not) and gives 0 for an empty pattern (RAPID length+1, as for any text not found); a whole number
held as a real is written '3.000000' (RAPID's `NumToStr(3,0)` '3'); '12AB' reads as 12 where RAPID's
`StrToVal` fails. Hence what CrossArm converts: comparisons where the texts cannot differ by case
alone, `NumToStr` of numbers only ever whole, no `StrToVal`. `SUBSTR` past the end of a text stops the
program (INTP-323), as `StrPart` stops RAPID's. Loaded only: a text written in a string register, a
comparison with a text, a block `IF` or a `SELECT` on string registers, an argument of 39 characters
and an apostrophe are refused; an empty argument is stored `'...'`, so CrossArm writes an empty text
as one character and `SUBSTR` of none past it; no string register comment is kept.

Writing the probe found that a string never written and without initial value was not read as RAPID's
empty text, and that `roboguide.py` reported a program stopped by an error as done: both fixed. The
same measures settled the largest whole number a register line keeps, 2147483646 (2147483647 is
stored `********`): past it CrossArm writes a TODO.

## 25. Arrays the programs write, run

An array of numbers the programs change (a grid filled in loops, a command table written field by
field) is a block of registers, as an array only read is: an element at a fixed index is its own
register, one at an index known at run time `R[R[n]]`, the index worked out in a register first. A raw
probe first measured that the controller takes and runs `R[R[50]]=R[R[50]]+1`, `R[R[50]]=(-2.5)`,
`R[R[50]]=R[R[52]]` and `F[R[50]]=(ON)` read back in an `IF`.

[tools/make_array_write_probe.py](../tools/make_array_write_probe.py) converts a module that fills a
VAR array of 3 x 4 in two `FOR` loops (`awGrid{i,j}:=i*10+j`) in one routine and sums it in another,
then changes a PERS array at a fixed index from another element, with `Incr`, and at an index worked
out (`awTable{awK+1}:=awTable{awK}*2`), and reads elements back at fixed indices and at indices known
at run time. RobotStudio runs the RAPID, ROBOGUIDE the converted programs:

| Total | RobotStudio | ROBOGUIDE |
|---|---|---|
| sum of the grid | 270 | 270 |
| sum of the table after its changes | 231 | 231 |
| `awGrid{2,3}`; `awGrid{3,4}+awGrid{1,1}` | 23, 45 | 23, 45 |
| `awGrid{awK,awK+2}+awTable{awK}` | 94 | 94 |

Writing the probe found that the controller stores `R[R[3]]=...` with 4 spaces before `;`, as a register
assignment: CrossArm writes it so. Two tasks declaring the same PERS array each took a block of their
own: they share one now, as they share the PERS.

## 26. Bools set to a condition, run

A bool set to a condition is a flag set to TP's mixed logic, `F[n]=(R[1]<5 AND F[2]=OFF)`. A raw probe
loaded thirteen forms (NOT, AND, OR, nested parentheses, outputs, registers, flags, a negative constant):
each is stored as written and each gives the condition's value.

[tools/make_flag_probe.py](../tools/make_flag_probe.py) converts a module setting bools to a comparison,
to two joined by AND, to NOT another bool, to another bool, and to a comparison of texts joined with one
of numbers (written with jumps: TP compares texts in a jump only), then looping on a bool set at each turn:

| Total | RobotStudio | ROBOGUIDE |
|---|---|---|
| `3<5`, `3<5 AND 7>8`, `NOT TRUE`, a copy of TRUE, `"RUN"="RUN" AND 3=3` (1 when TRUE) | 1, 0, 0, 1, 1 | 1, 0, 0, 1, 1 |
| turns of `WHILE fpGo` with `fpGo:=fpTurns<4` | 4 | 4 |

## 27. Points passed by reference, run

A routine taking a point as `VAR` or `INOUT robtarget` can change it; the caller sees the change. On the
FANUC the point travels in a position register: the caller sets it before the CALL, the routine changes it
there and moves to it, and the caller reads it back after the CALL into the register its own point is
kept in.

[tools/make_point_ref_probe.py](../tools/make_point_ref_probe.py) converts a module that moves to a
point, shifts it twice by a routine taking it as `VAR robtarget` (which offsets it by 50 mm and moves
there), lowers it by 100 mm in a routine taking it as `INOUT robtarget` which passes it on to the first,
and reads its x, y and z back:

| Total | RobotStudio | ROBOGUIDE |
|---|---|---|
| y after two shifts; y, z, x after the lowering and a third shift | 150; 200, 900, 1100 | 150; 200, 900, 1100 |
| shifts made | 3 | 3 |

## 28. An output set at a fine point, run

`MoveLDO p,v500,fine,tool,doGrip,1` moves to `p` and sets `doGrip` when the robot reaches the fine point.
CrossArm writes the move, then `DO[1]=ON`: the line after a FINE move runs once the robot stands on the
point. [tools/make_move_do_probe.py](../tools/make_move_do_probe.py) runs that on ROBOGUIDE, reading the
TCP and `DO[1]` through COM while it runs: the output switches with the TCP 0.000 mm from the point, 50 ms
after the TCP is within 0.5 mm of it. The RobotStudio virtual controller has no signals to run `MoveLDO`
on: RAPID's timing is the manual's. Through a zone, RAPID sets the output in the middle of the corner
path, which no TP line does (TP sets one at a time or distance before the point): such a `MoveLDO` stays
TODO. For the same reason `WaitRob \InPos` after a FINE move needs nothing on the FANUC.

## 29. Waits with a time flag, run

With `\TimeFlag`, a wait with `\MaxTime` raises no error when the time runs out: it sets the bool and
the program goes on. CrossArm writes the timed wait as for the other waits with `\MaxTime` (a loop
polling a TIMER: `$WAITTMOUT` is write-protected for programs), then sets the flag to whether the time
ran out, `F[3]=(R[5:WaitTimer]>=1.5)`.

[tools/make_time_flag_probe.py](../tools/make_time_flag_probe.py) converts a module waiting 1.5 s at most
on a bool no one sets, then on one already TRUE, timing each wait with a clock:

| Total | RobotStudio | ROBOGUIDE |
|---|---|---|
| the flag after the wait that runs out; after the one that does not | TRUE, FALSE | TRUE, FALSE |
| the time each wait took | 1.600 s, 0.000 s | 1.504 s, 0.000 s |

RAPID's `WaitUntil` checks its condition every 0.1 s (`\PollRate`): it notices the time ran out at the
next check, 1.6 s.

## 30. A search, run

`SearchL \Stop,diProbe,pFound,pEnd,v50,tool` moves towards `pEnd` until `diProbe` switches on, and
`pFound` is where the TCP was then. CrossArm writes `SKIP CONDITION DI[1]=ON`, then the move with
`Skip,LBL[2],PR[99]=LPOS`: `PR[99]` keeps `pFound`, read afterwards as any point known at run time. RAPID
searches for the input switching on: before the move, the program checks it is not on already.

The RobotStudio virtual controller has no signals to run `SearchL` on: what RAPID does is the manual's.
[tools/make_search_probe.py](../tools/make_search_probe.py) converts a module searching along y from 50
to 250 mm and runs it on ROBOGUIDE, a sampler reading the TCP through COM and switching the input on as
the TCP passes y = 150:

| Search | ROBOGUIDE | RAPID |
|---|---|---|
| `\Stop`: y of the point found, for the input switched at 150.025 | 150.025 | where the input switched |
| `\Stop`: y where the robot stands after the search | 150.125 (it went 6.4 mm past, then came back) | past the switch, by the stopping distance |
| a move 50 mm above the point found (`Offs`) | y 150.025, z 1050 | the same |
| `\Sup`: the point found; where the robot stands after the search | 150.075; 250 | the same: it goes on to the point |
| the input already on at the start | the program pauses on the `MESSAGE` | an error stops the program |

The difference that stays is where the robot stops: past the switch on both, but the FANUC comes back to
it. The report says it, as a search by contact pushes the tool into the part by the stopping distance at
the search speed.

The same probe moves along y at several speeds with and without a skip recording the position, never
switched. A skip recording it (`PR[k]=LPOS`) slows the move down: at 50 and 100 mm/s the TCP moves as
fast as without a skip, at 120 and 250 mm/s at the speed of 100 mm/s (the FANUC course says 250 for the
high-speed skip). CrossArm leaves a search faster than 100 mm/s TODO rather than slow it down, which
would change what it measures and the cycle time.

## 31. Arrays of bools, run

An array of bools the programs change, or read at an index known at run time, is a block of flags, as
an array of numbers is a block of registers: an element at a fixed index is its own flag, one at an
index known at run time `F[R[n]]`, the index worked out in a register first, set to a condition as
any flag (`F[R[12]]=(F[R[2]])`, `F[1020]=(F[1023]=ON AND F[1021]=OFF)`).

[tools/make_flag_array_probe.py](../tools/make_flag_array_probe.py) converts a module that marks a VAR
array of six slots in a `FOR` loop in one routine (`faSlot{i}:=i>3`) and counts the slots set in
another, sets elements at fixed indices and to a condition of other elements, then sets a PERS array of
2 x 3 at indices worked out and counts what is set. RobotStudio runs the RAPID, ROBOGUIDE the converted
programs:

| Total | RobotStudio | ROBOGUIDE |
|---|---|---|
| slots set | 5 | 5 |
| sum of i*10+j over the elements of the 2 x 3 array set | 44 | 44 |
| an element and another set at fixed indices both set; an element clear | 1, 1 | 1, 1 |

## 32. Speeds and zones given to a routine, run

A routine given its speed and zone (`PROC SpdMoves(speeddata v,zonedata z)`) makes its moves with them. TP
takes neither an argument as the speed of a move nor as its CNT: ROBOGUIDE refuses `L P[1] AR[1]mm/sec`,
`J P[1] AR[1]%` and `CNT AR[1]` at load (ASBN-092), and a negative argument (`CALL X(25,-1)`), but loads
`J P[1] R[20]%`. So the call passes numbers worked out from the speed and the zone as each move would be
written with them, the mm/s, the joint % and the CNT of each corner (`CALL SPDMOVES(400,9,100,100)`), and the
routine copies them to registers where it starts (`R[1:v.tcp]=AR[1]`) and moves with those,
`L P[2] R[1]mm/sec CNT R[4]`. `fine` given for the zone is passed as 101: a move through it is written both
ways, `IF R[4]>100,JMP LBL[3]`, the move with `CNT R[4]`, else with `FINE`.

[tools/make_speed_arg_probe.py](../tools/make_speed_arg_probe.py) converts a module calling such a routine
three times (`v400,z50`; a speeddata of its own at 200 mm/s and `z10`; `v400,fine`), each followed by the same
three moves written with those constants, every run timed with a clock. RobotStudio runs the RAPID,
ROBOGUIDE the converted programs:

| Run | RobotStudio, routine / constants | ROBOGUIDE, routine / constants |
|---|---|---|
| `v400`, `z50` | 5.476 s / 5.476 s | 10.584 s / 10.579 s |
| 200 mm/s, `z10` | 10.936 s / 10.936 s | 23.216 s / 23.211 s |
| `v400`, `fine` | 5.796 s / 5.796 s | 11.074 s / 11.071 s |
| calls made | 3 | 3 |

On each controller the routine takes the time of the moves written with constants, to 5 ms: the corner is
rounded across the lines of the double form. The two robots differ from each other as their moves do
([section 12](#12-speeds-and-zones-measured-on-both-robots)); only the pairs on the same controller compare.

## 33. Binary .TP programs made by MakeTP, run

A FANUC controller without the ASCII Upload option loads binary `.TP` programs only. FANUC MakeTP, installed
with ROBOGUIDE, makes them: it loads the `.LS` into the virtual controller of a ROBOGUIDE robot and saves the
program it compiles. [tools/make_maketp_probe.py](../tools/make_maketp_probe.py) converts a module that adds in
a loop, calls a routine at each turn and moves to a joint position, and a routine with a tool and a work object
so that `SETUP_FRAMES` is written too; CrossArm has MakeTP make a `.TP` of each of the four `.LS`. On ROBOGUIDE
(R-1000iA/80F, V10.10), each `.TP` is loaded by FTP; the probe program runs and leaves the registers RAPID
computes (30, 5, 100), and `SETUP_FRAMES` runs to its end. FANUC PrintTP then decodes each `.TP` back to text:
its `/MN` and `/POS` are the lines of the `.LS`, line for line (the header differs: sizes, dates).

Every `.LS` of the local test corpus, and of the public programs, was accepted by MakeTP. A `.TP` is made for the
software version of the robot chosen; loading it on a controller with older software is not measured.

## 34. Jointtargets read on the robot, run

A jointtarget read on the robot, `jNow:=CJointT()`, is kept in a joint position register, `PR[k]=JPOS`, and each
axis read from it with the conventions measured for `MoveAbsJ` ([section 3](#3-arm-configuration-measured-on-both-controllers)),
the other way round: rax_1 = J1, rax_2 = J2, rax_3 = −(J3+J2), rax_4 = −J4, rax_5 = −J5, rax_6 = 180−J6.

[tools/make_joint_probe.py](../tools/make_joint_probe.py) converts a module that moves to two joint targets,
reads the joints after each and their six axes, compares them (an `IF` on a negative constant, a calculation on
rax_3 first, a bool set to a comparison), adds two up, then goes back to the first reading with another tool
selected (`MoveAbsJ` to the jointtarget read, `J PR[k]`) and reads the joints again. RobotStudio runs the RAPID
(IRB 6700), ROBOGUIDE the converted program (R-1000iA/80F):

| Total | Written in the targets | RobotStudio | ROBOGUIDE |
|---|---|---|---|
| 6 axes after the first move | 10, −20, 30, 40, −50, 60 | each within 0.02° | the same, within 0.00001° |
| 6 axes after the second move | −30, 15, −10, −100, 70, −150 | each within 0.03° | the same, within 0.00001° |
| 6 axes back at the first reading, another tool selected | 10, −20, 30, 40, −50, 60 | each within 0.04° | the same, within 0.00001° |
| `IF rax_2 > -30` and `rax_3 > 25`, a bool `rax_5 < -40`, rax_4 + rax_6 | 11, 1, 100 | 11, 1, 99.98 | 11, 1, 100 |

RobotStudio reads the joints where the robot stopped, a few hundredths of a degree from the target after a fine
move; ROBOGUIDE reads the target. The joint move back to a register read with another tool selected raises no
alarm (a joint `P[n]` recorded with another tool does: INTP-253). On the way, the probe showed that a bare
negative constant in a condition, `IF (R[1]>-30)`, loads but stops the program when the line runs (INTP-202):
CrossArm writes `(-30)` ([section 7](#7-calls-with-arguments-run)). External axes and writing an axis stay TODO.

## 35. Programs the integrator provides, run

A routine CrossArm cannot write, because the backup does not declare it or because it uses files or sockets, can
be a TP or KAREL program the integrator writes on the FANUC side, named under `external_routines` in the mapping
file ([user guide](guide.md#programs-you-provide)). CrossArm then writes each call as `CALL NAME(args)`, its
arguments passed as to the routines it converts ([section 7](#7-calls-with-arguments-run)), and does not write
the routine.

[tools/make_external_probe.py](../tools/make_external_probe.py) converts a module calling three such routines:
one the backup does not declare (`ProbeAdd 3,-2.5,TRUE`), one writing a file (`ProbeLog "HELLO",nBack`), and one
writing a file and doubling its `INOUT num` (`ProbeTwice nBack`). CrossArm writes `CALL EXTADD(3,(-2.5),1)`,
`CALL EXTLOG('HELLO',R[5])`, `CALL EXTTWICE(R[5])` and, after the last, the num read back from the register it
names for it. The three programs are written by hand, as an integrator would, with no motion group
(`DEFAULT_GROUP = *`): each copies what it is given (`AR[1]+AR[2]`, `STRLEN AR[1]`, `AR[1]*2`) into registers.
On ROBOGUIDE (R-1000iA/80F, V10.10):

| Check | ROBOGUIDE |
|---|---|
| the caller loaded alone, without the programs | loaded |
| run alone | stops on the first `CALL`: INTP-222 Call program failed (MEMO-073 Program does not exist) |
| the programs loaded, run | to the end |
| `3 + (-2.5)`, `TRUE`, length of `'HELLO'`, the num passed | 0.5, 1, 5, 7 |
| the `INOUT num` doubled, read back by the caller | 14 |
| the line after the calls | run once |

A program the robot does not have does not stop the `.LS` loading: the report and the checklist list the
programs to provide, each with its arguments. A function provided this way cannot give a value to an
expression (TP gives none back), so a statement using one stays TODO.

## 36. Converting again, the touch-ups kept, run

The points CrossArm writes are theoretical and touched up on the robot at commissioning. Every conversion
writes `crossarm_points.json`, each point with the RAPID it came from; `crossarm convert --keep-taught`
reads the robot's programs and that file, and keeps a touch-up where the ABB point and its frames did not
change ([user guide](guide.md#converting-again-keeping-the-touch-ups)).

[tools/make_taught_probe.py](../tools/make_taught_probe.py) converts a module of three points with a tool and
a work object, loads it on ROBOGUIDE (R-1000iA/80F, V10.10), runs `SETUP_FRAMES`, and touches up two points
through the FANUC COM interface, as SHIFT+TOUCHUP does on the pendant (the pose recorded in the point's frames).
The module then changes, one point moved, one added, and is converted again with `--keep-taught`, from the
robot's programs read as `.LS` and again as `.TP` decoded by FANUC PrintTP (the same points both ways). The new
programs are loaded and run, the robot's position read at each point:

| Point | In RAPID, version 1 → 2 | On the robot | Status | The robot at the point, version 2 |
|---|---|---|---|---|
| `pKeep` | unchanged | touched up to 104, −150, 197, R −178 | kept | 104, −150, 197, R −178 |
| `pMove` | y 100 → 120 | touched up to z 205 | touch up again | 150, 120, 200, the new point |
| `pPlain` | unchanged | as written | theoretical | −50, 0, 250 |
| `pNew` | added | — | new | 0, −100, 300 |

Each position within 0.001 mm of the one expected (W of 180° and −180° being the same). Points kept in position
registers (arrays of points, which the report counts) and frames touched up on the robot are not read.

## 37. KAREL programs called from TP, run

TP has no pose product, no inverse and no instruction for files. With `--karel`
([user guide](guide.md#karel-programs---karel)), CrossArm writes what it converts of them as calls to its own
KAREL programs, a fixed library (`src/crossarm/karel/`), the TP program passing the numbers of the registers
to work on: `CALL CA_POSEMULT(81,82,83)` sets `PR[83]` to the product of `PR[81]` and `PR[82]`.

[tools/make_karel_probe.py](../tools/make_karel_probe.py) compiles the library with FANUC ktrans for the
controller's software, converts a module of `PoseMult` of poses known only at run time, loads them on ROBOGUIDE
(R-1000iA/80F, V10.10) and runs them. The poses are compared with RAPID's `PoseMult`, worked out independently
(the arithmetic CrossArm's frames use at conversion time, checked against RobotStudio in
[section 15](#15-frames-and-points-the-programs-compute)):

| Check | ROBOGUIDE |
|---|---|
| the caller loaded without the `.pc`, run | loaded; stops on the `CALL`: INTP-222 Call program failed (MEMO-073 Program does not exist) |
| a `.pc` compiled for ktrans's default version, older than the controller's | refused at load: "Program version is too old" |
| a `.pc` compiled for the controller's version, and for a newer one (V10.13) | loaded and run |
| `PoseMult` of two poses, in both orders | the pose RAPID computes, within 0.001 mm |
| a register past the controller's, a real where a register number is expected, an argument missing, a joint position register, a position register never set | VARS-024, ROUT-043, ROUT-042, ROUT-032, ROUT-038, the program aborted on the `CALL`, the line after it not run |

A constant whole number in the `CALL` arrives in the KAREL program as an integer, a register `R[i]` as its
value. A real robot needs the KAREL option (R632) to load the `.pc`.

## 38. Poses and frames computed at run time, run

[tools/make_karel_pose_probe.py](../tools/make_karel_pose_probe.py) runs `CA_POSEINV`, `CA_RELTOOL` and
`CA_DEFFRAME` on poses in position registers, then a converted module that calibrates a work object with
`DefFrame` of three points read with `CRobT` and moves in it, reads a tool back, changes it with `PoseMult` and
`PoseInv`, and turns a point read on the robot with `RelTool`. On ROBOGUIDE (R-1000iA/80F, V10.10):

| Check | ROBOGUIDE |
|---|---|
| `PoseInv`, `RelTool` (displacement, `\Rx` `\Ry` `\Rz` past 180°, from constants and registers), `DefFrame` (`\Origin` 1, 2, 3) | what RAPID computes, within 0.001 mm and 0.01° |
| `DefFrame` of points closer than 10 mm, `\Origin` 4, a text where a number is expected | ROUT-035, ROUT-035, ROUT-043, the program aborted on the `CALL` |
| the work object calibrated at run time, saved 50 mm and 37° away from what was measured: `UFRAME[1]=PR[k]`, then a move in it | the flange where RAPID puts it, within 0.001 mm |
| the tool read back, `PR[k]=UTOOL[2]` | the tool `SETUP_FRAMES` set, exactly |
| the tool changed by `PoseMult` and `PoseInv`, `UTOOL[2]=PR[k]`, then a move | the flange where RAPID puts it |
| `RelTool \Rz:=-90` of a point read on the robot, moved to | reached, the configuration kept, the wrist turned a quarter turn |

The values are compared with RAPID's functions worked out independently, the same as RobotStudio gave in the
compute and pose probes ([section 15](#15-frames-and-points-the-programs-compute)); RobotStudio itself was not
run for this probe.

## 39. Text files, run

[tools/make_karel_file_probe.py](../tools/make_karel_file_probe.py) converts a module that opens files of
`HOME:` (`\Write`, then `\Append`), writes texts (an apostrophe, commas, a text of 70 characters), numbers
with `\Num` (15 values: decimals, a negative, large numbers, a fraction of a millionth) and a line with
`\NoNewLine`, and closes them, through `CA_FILE`. On ROBOGUIDE (R-1000iA/80F, V10.10), the files are read
back from `UD1:` by FTP:

| Check | ROBOGUIDE |
|---|---|
| the files written, read back | the bytes RAPID writes: lines ended by CR LF, each number as `Write \Num` writes it (six significant digits) |
| a file written in one program, then written from another program run later | the file is closed when the first program ends (its content kept): INTP-328 |
| writing a file not open, opening a file in a sub-folder of `HOME:`, on a device that does not exist | INTP-328, INTP-325, FILE-008, the program aborted on the `CALL`, the line after it not run |

RAPID keeps a file open until it is closed; a KAREL file is closed when the TP program that opened it ends or
is aborted. The number format follows RAPID's rule for `Write \Num` and the line ends the files RobotStudio
wrote in earlier probes; RobotStudio was not run for this probe.

Sockets are not converted, with `--karel` either: KAREL socket messaging needs client tags configured on the
robot, and a KAREL program could not set them on the controller measured, so a RAPID program choosing its host
and port has no equivalent. They stay TODO, with that reason in the report.

## 40. Frames written part by part and copied, run

Calibration routines often set a tool or a work object part by part from what they read on the robot, then
copy it. TP can read a frame back from the controller (`PR[k]=UTOOL[n]`), write the parts of a position register
and load it (`UTOOL[n]=PR[k]`): that is how CrossArm writes them
([user guide](guide.md#frames-and-points-the-programs-compute)).

[tools/make_frame_field_probe.py](../tools/make_frame_field_probe.py) converts a module (with `--karel`) that
sets a tool's `tframe.trans` from a point kept in a position register, then its x alone from a value TP computes;
sets a work object's `uframe.trans` and `uframe.rot` from a point read on the robot (`CRobT`); copies that
`uframe` to nine work objects, more than the controller's UFRAME numbers (the last ones kept in bank registers),
two of them with an `oframe` other than the identity (`CA_POSEMULT`), one set whole from the trans of a point
and the rot of a frame; and moves with and in each. `SETUP_FRAMES.LS` runs first, the frames as saved tens of
millimetres and degrees from those the program makes, so only the frames it loads put the flange there. After
each move the flange is read in the world frame and compared with where RAPID puts it, worked out independently
from the points read, with quaternions. On ROBOGUIDE (R-1000iA/80F, V10.10):

| Check | ROBOGUIDE |
|---|---|
| the tool written part by part (`PR[k]=UTOOL[2]`, `PR[k,1..3]=...`, `UTOOL[2]=PR[k]`), then a move | the flange where RAPID puts it |
| the work object's `uframe` set from a point read on the robot (W, P, R of the LPOS), then a move in it | the flange where RAPID puts it |
| the `uframe` copied to nine work objects, past the UFRAME limit through bank registers, two `oframe` multiplied in by KAREL | 12 flanges in all within 0.001 mm and 0.001° of RAPID |

## 41. FUNCs copied into their calls, run

A FUNC of the backup that builds a tool, a work object or a pose from a frame calibrated at run time cannot be
worked out at conversion time, and TP returns no value to an expression: CrossArm writes its body at each call
([user guide](guide.md#frames-and-points-the-programs-compute)).

[tools/make_func_inline_probe.py](../tools/make_func_inline_probe.py) converts a module (with `--karel`) whose
calibration routine reads base tools and a table on the robot, then builds eight tools and two work objects from
them with four FUNCs: a tool composed with an offset (`PoseMult`) and given a load, a tool with another load, a
tool shifted along z, a tool turned about z, a fixture shifted. A frame whose orientation is known at conversion
time is shifted and turned by TP (`PR[F,i]=PR[F,i]+d`); one turned at run time by `CA_POSEMULT`; some past the
UTOOL limit (bank registers). A move with each tool and in each work object, the flange compared with where RAPID
puts it, worked out independently. On ROBOGUIDE (R-1000iA/80F, V10.10):

| Check | ROBOGUIDE |
|---|---|
| the FUNCs copied into their calls, by TP and by KAREL, then a move with each tool and in each work object | 13 flanges within 0.001 mm and 0.001° of RAPID |

## 42. Functions the integrator provides, run

A function the backup does not declare can be a program written on the FANUC side
([user guide](guide.md#programs-you-provide)): `x := F(args)` is `CALL PROG(args,k)`, the program writing its
result where its last argument says.

[tools/make_func_result_probe.py](../tools/make_func_result_probe.py) converts, without `--karel`, a module that
reads two points on the robot and calls four functions it does not declare: one returning a num (a gap), a
robtarget (a middle point), a pose (a work object fitted to two points and the gap) and a pos (a tool offset), then
moves to the point, in work objects set from the results and with the tool. The four programs are written by hand,
as an integrator would, reading their points as `PR[AR[n]]` and writing their result in `R[AR[k]]` or `PR[AR[k]]`.
On ROBOGUIDE (R-1000iA/80F, V10.10):

| Check | ROBOGUIDE |
|---|---|
| registers indexed by an argument in the program provided (`R[AR[3]]=...`, `PR[AR[3]]=PR[AR[1]]`, `PR[AR[4],3]=...`) | loaded and run |
| the num read back after the `CALL` | 59.9999 for a gap of 60 mm between two points read on the robot |
| the robtarget, the pose and the pos read back, then the moves | 5 flanges where RAPID puts them, within 0.001 mm |

## 43. System variables read by TP, refused

RAPID's `GetSysData` reads the active tool, work object or load, `OpMode()` the operating mode. On a FANUC they
are system variables. [tools/make_sysvar_probe.py](../tools/make_sysvar_probe.py) loads programs reading each
into a register (`R[1]=$MNUTOOLNUM[1]`, `$MNUFRAMENUM[1]`, `$PLST_PARNUM[1]`, `$MSKKEY`, `$MSKKEY_PANL`) and runs
them. On ROBOGUIDE (R-1000iA/80F, V10.10):

| Check | ROBOGUIDE |
|---|---|
| each read | loads; run, stops on that line: INTP-103 Program error, VARS-034 Variable cannot be accessed |
| `UTOOL_NUM=R[3]`, `UFRAME_NUM=R[3]`, `PAYLOAD[R[3]]` | load |

So `GetSysData` and `OpMode()` stay TODO, the report saying why. `SetSysData`, which only selects a tool, a work
object or a load, is converted (`UTOOL_NUM=n`, `UFRAME_NUM=n`, a load as `GripLoad`).

## 44. FUNCs of the backup as TP programs, run

A FUNC of the backup whose value is only known at run time is written as a TP program of its own: the caller runs
`CALL F(args,k)` just before the line that reads it, the program writing its result in `R[AR[n]]` or `PR[AR[n]]`
([user guide](guide.md#what-is-converted)).

[tools/make_func_body_probe.py](../tools/make_func_body_probe.py) converts, without `--karel`, a module whose FUNCs
return a num (`RETURN` inside an `IF`: `END`), a bool (1 / 0) and a robtarget, called in an assignment, an `IF`, an
`ELSEIF` (the `CALL` inside the `ELSE`), the test of a `WHILE` (after its label), a move, and a FUNC calling a
FUNC (a result register per caller). On ROBOGUIDE (R-1000iA/80F, V10.10):

| Check | ROBOGUIDE |
|---|---|
| the FUNC programs written by CrossArm, loaded and run | 12 values as RAPID works them out (worked out independently), the positions within 0.0001 mm |

## 45. Errors the program raises itself, run

`RAISE` of the program's own errors is converted with a register: the routine raising sets it and ends, its caller
tests it after the `CALL` and runs its `ERROR` handler there ([user guide](guide.md#what-is-converted)).
On RobotStudio (RobotWare 8.1), an error raised in a routine without a handler stops the program, the caller's
handler not run: CrossArm writes `ABORT` there.

[tools/make_raise_probe.py](../tools/make_raise_probe.py) converts a module whose routines raise their own errors
and whose callers' handlers `RETRY` (counted: at most 4, then `ABORT`), `TRYNEXT`, `RETURN`, `RAISE` up two levels
and read `ERRNO`. On ROBOGUIDE (R-1000iA/80F, V10.10):

| Check | ROBOGUIDE |
|---|---|
| `R[e]=code` then `END`, `IF R[e]=0,JMP LBL[a]` after the `CALL`, `SELECT` on `ERRNO`, jumps back out of a block | loaded and run, 8 values as RAPID works them out |
| a `RETRY` past its limit | `ABORT` after 5 calls |

## 46. Conditions left to the integrator, run

An `IF`, `ELSEIF`, `WHILE` or `TEST` whose condition TP cannot write keeps its blocks: the condition alone is left
to the integrator in a flag CrossArm reserves (a register for a `TEST`), and a `JMP LBL[n]` before the instruction
skips it until the integrator replaces the jump with the line setting the flag
([user guide](guide.md#what-is-converted)). The safety rule: as written, nothing of the instruction runs, the
`ELSE` and the other branches included, and a `WHILE` does not turn, as when the instruction was one TODO remark.

[tools/make_condition_gate_probe.py](../tools/make_condition_gate_probe.py) converts a module of five such
instructions (an `IF` / `ELSE` on `OpMode()`, an `ELSEIF` on it after a convertible `IF`, the same after a
comparison of texts, a `WHILE` on it, a `TEST` on `StrLen()`), between two assignments, and writes the program
twice: as converted, and with each jump replaced by what an integrator writes (`F[k]=(ON)`, `F[k]=(R[n]<3)` for
the `WHILE`, `R[k]=1` for the `TEST`). On ROBOGUIDE (R-1000iA/80F, V10.10):

| Check | ROBOGUIDE |
|---|---|
| the program as converted, loaded and run | the assignments before and after run; none of the 5 instructions runs, no `ELSE` included |
| the jumps replaced, loaded and run | the branches RAPID takes, the `WHILE` turning 3 times: 6 values as RAPID works them out |

Tests also check, on 9 forms, that while the jumps are in place no line of the blocks can be reached from the
start of the program, and that each becomes reachable once its jump is replaced.

## 47. FOR loops and their bounds, run

A `FOR` whose bound is a calculation, an input or a function is converted: the bound is worked out before the loop
in a register of its own; one TP cannot work out is left to the integrator in a register CrossArm reserves, the
loop skipped by a jump until the line setting it replaces the jump, as a condition is
([section 46](#46-conditions-left-to-the-integrator-run)); a constant `STEP` other than ±1 is a loop of labels
([user guide](guide.md#what-is-converted)).

[tools/make_for_bound_probe.py](../tools/make_for_bound_probe.py) converts loops counting up to a register and down
from one, a bound worked out before the loop, nested loops of computed bounds, a start past the end, steps of 4, -3
and 0.25, and a bound left to set. On ROBOGUIDE (R-1000iA/80F, V10.10):

| Check | ROBOGUIDE |
|---|---|
| `FOR R[i]=1 TO R[n]`, `DOWNTO`, computed bounds, nested, a start past the end | the turns RAPID makes |
| a body changing the data of the end | TP reads the end register again at each turn (2 turns where RAPID makes 4): CrossArm copies the end first, the turns RAPID makes |
| `STEP` 4, -3, 0.25 as a loop of labels | the turns and values RAPID makes |
| a bound left to set | no turn while the jump is in place; replaced by `R[k]=3`, 3 turns |

## 48. Optional arguments, run

A routine with optional `num`, `bool` or `string` parameters takes two arguments for each: 1 / 0 whether the call
gives it, then its value ([user guide](guide.md#what-is-converted)). A flag, rather than a value standing for "absent",
which a real value could equal.

[tools/make_optional_arg_probe.py](../tools/make_optional_arg_probe.py) converts calls giving and leaving out
optional numbers, bools and texts, `Present()` tested alone and in an `AND`, an optional passed on (`\X?X`), an
optional `\INOUT num` read back, and a FUNC written as a program with an optional parameter. On ROBOGUIDE
(R-1000iA/80F, V10.10):

| Check | ROBOGUIDE |
|---|---|
| `CALL X(9,1,200)`, `CALL X(9,0,0)`, `CALL X(...,'',...)`, `IF (AR[k]=1 AND AR[k+1]=1)`, an optional passed on | loaded and run, the values RAPID works out |
| an optional `\INOUT num` read back only when given | the values RAPID works out |

The probe also found a fault present since 1.0, fixed: a condition with a calculation on each side of an `AND` or
`OR` worked both out in the same scratch register.

## 49. Stationary tool and held work object (Remote TCP), run

A stationary tool (`robhold` FALSE) with a work object the robot holds (`robhold` TRUE) is converted to the FANUC
Remote TCP option (J624): the user frame selected is the stationary tool, the tool frame the work object, each
point the inverse pose, `L` and `C` with `RTCP`, `J` without ([user guide](guide.md#what-is-converted)). On the
controller, the user frame selected is the remote TCP: nothing else to set.

[tools/make_rtcp_probe.py](../tools/make_rtcp_probe.py) converts linear, circular and joint moves with a stationary
nozzle and a held panel, and reads the robot's position while it moves. On ROBOGUIDE (R-1000iA/80F, V10.10, with the
Remote TCP option), and on RobotStudio for RAPID's side:

| Check | ROBOGUIDE |
|---|---|
| the flange at each point (user frame x point x inverse of the tool frame) | where RAPID puts it, within 0.001 mm (RobotStudio: RAPID's own formula, within 0.3 mm) |
| `L ... RTCP` | the stationary TCP on RAPID's line in the part, within 0.03 mm (without `RTCP`, 18 mm off it) |
| `C ... RTCP` | the stationary TCP on RAPID's circle in the part |
| `L`, `C`, `A` with `RTCP`, CNT, offsets, `TB` | loaded; `J ... RTCP` refused (ASBN-092) |

## 50. StopMove and StartMove, run

With `--karel`, `StopMove` and `StartMove` are calls of CrossArm's KAREL program `CA_STOPMOVE`
([user guide](guide.md#karel-programs---karel)). Measured first, on ROBOGUIDE (R-1000iA/80F, V10.10, KAREL option):
in the program moving the robot, KAREL `STOP` stops the motion where the robot is and `RESUME` goes on along the
same path to the same point (`HOLD` / `UNHOLD` there leaves the next move blocked); from a program without a motion
group, as a TRAP is, `HOLD` stops the robot but `UNHOLD` and `RESUME` are refused (PROG-040), while pausing the task
that holds the robot and continuing it resumes at the same place (0.000 mm), when the TRAP's program ignores pause
requests (`PAUSE_REQUEST = 2`). No condition monitor fires while its program is paused, nor afterwards for an edge
met meanwhile: a TRAP leaving the robot stopped waits itself for the input of the TRAP that starts it again.

[tools/make_stopmove_probe.py](../tools/make_stopmove_probe.py) converts a TRAP stopping the robot on an input, one
starting it again, a TRAP on any change of an input, and a stop and start in line after a CNT move, the inputs
switched through the controller's COM interface while the robot moves. On ROBOGUIDE:

| Check | ROBOGUIDE |
|---|---|
| 4 stops (a TRAP, in line, a TRAP waiting for another, a TRAP on any change) | the robot stopped 1.4 s to 2.1 s, then on along the same path within 0.17 mm, the last point at 0.000 mm |
| counters the TRAPs and the program keep | the values RAPID computes |
| `F[n]=(ON)`, `F[n]=(DI[k])`, `IF (F[n]=OFF),JMP LBL[x]` | loaded and run; `F[n]=ON` and `IF F[n]=OFF,JMP` refused in these programs (ASBN-092) |

## 51. WaitRob after a move through a zone, run

TP runs the line after a move through a zone before the robot is on the point: after `L P[1] 100mm/sec CNT100`,
9.3 mm before it, also when the move is the last of a program called. A TP program reading whether the robot moves
(`$MOR_GRP[1].$ROB_MOVE`) loads but stops on the line (VARS-034). `WaitRob \InPos` (or `\ZeroSpeed`) there is written
`PR[k]=LPOS`, `PR[k]=PR[k]-PR[k]`, `L PR[k] 100mm/sec FINE INC` ([user guide](guide.md#what-is-converted)).

[tools/make_waitrob_probe.py](../tools/make_waitrob_probe.py) converts moves through a zone followed by a `WaitRob`, in
the program and after a call, and reads the robot's position on the next line. On ROBOGUIDE (R-1000iA/80F, V10.10):

| Check | ROBOGUIDE |
|---|---|
| the line after the zero incremental FINE move | the robot on the point, 0.000 mm, in the program and after a `CALL` |
| the robot already standing still | nothing moves (`L` and `J` alike) |

## 52. ExitCycle, run

With `--karel`, `ExitCycle` is `CALL CA_EXITCYCLE(1)` ([user guide](guide.md#karel-programs---karel)). Measured first,
on ROBOGUIDE (R-1000iA/80F, V10.10, KAREL option): a KAREL program aborting the task that holds the robot from a TRAP
dies with it, nothing runs again; started as a task of its own, it aborts that task and runs it again from its first
line, from the program and from a TRAP, the caller never running its next line. A task aborted while paused and run
again at once stays aborted: CrossArm's program waits 100 ms first.

[tools/make_exitcycle_probe.py](../tools/make_exitcycle_probe.py) converts a TRAP on an input that stops the robot,
clears its path and ends the cycle, then an `ExitCycle` in line, over three cycles:

| Check | ROBOGUIDE |
|---|---|
| each cycle | run again from its first line, the robot stopped where the input switched |
| counters kept from one cycle to the next | the values RAPID keeps; no alarm |

## 53. A frame from a pose chosen in the branches of an IF, run

With `--karel`, a pose set in the branches of an `IF` is kept in one position register every branch writes,
`p.rot := OrientZYX(z, y, x)` as its W, P, R (`PR[k,4]=x`, `PR[k,5]=y`, `PR[k,6]=z`), and a work object's frame
computed from it by `CA_POSEMULT`, then copied to another work object ([user guide](guide.md#karel-programs---karel)).

[tools/make_branch_frame_probe.py](../tools/make_branch_frame_probe.py) converts a routine choosing the pose by side,
called for side A, then side B turned 90°, with moves in both work objects. On ROBOGUIDE (R-1000iA/80F, V10.10, KAREL
option):

| Check | ROBOGUIDE |
|---|---|
| 4 moves in the frames computed and copied | within 0.001 mm and 0.000° of RAPID's computation, worked out independently |

## 54. A tool passed by reference, run

A routine given a tool by reference (`INOUT tooldata`) that sets its tframe is passed the tool's number and writes
the robot's tool frame; a `bool` passed by reference it sets is copied to a register and read back; an optional
robtarget is passed as whether the call gives it, then the point ([user guide](guide.md#what-is-converted)).

[tools/make_tool_arg_probe.py](../tools/make_tool_arg_probe.py) converts a routine setting the length of the tool it
is given, called for two tools, a routine setting a bool by reference, an optional point given and not, and points
put together from the x, y, z of one and the orientation of another. On ROBOGUIDE (R-1000iA/80F, V10.10):

| Check | ROBOGUIDE |
|---|---|
| `PR[k]=UTOOL[AR[1]]`, `PR[k,3]=AR[2]`, `UTOOL[AR[1]]=PR[k]` in the routine, then a move with each tool | the flange 0.000 mm and 0.000° from RAPID's computation |
| a bool by reference (`IF (F[n]=ON) THEN R[k]=1 ELSE R[k]=0 ENDIF`, read back `F[n]=(R[k]=1)`) | the values RAPID works out |
| an optional point; `PR[k,1..3]=PR[a,1..3]`, `PR[k,4..6]=PR[b,4..6]` | on the point; exact |

## 55. FUNCs giving a text, as TP programs, run

A FUNC of the backup giving a text known at run time only is a TP program writing its text in `SR[AR[n]]`, the caller
reading that string register ([user guide](guide.md#what-is-converted)).

[tools/make_func_text_probe.py](../tools/make_func_text_probe.py) converts FUNCs padding a number with zeros and
putting a code together, one given as the argument of another, an empty text as an argument and a FUNC returning
early. On ROBOGUIDE (R-1000iA/80F, V10.10):

| Check | ROBOGUIDE |
|---|---|
| `CALL F(SR[a],5,1,'0',k)`, `SR[AR[n]]=SR[m]`, `SR[AR[n]]=AR[1]`, the caller reading `SR[k]` | 6 texts as RAPID works them out |
| a string register doubled (`SR[n]=SR[n]+SR[n]`) | 152 characters held; 304 stop the program (INTP-323); RAPID's texts are 80 at most |

## 56. TPWrite showing a value, run

`MESSAGE` shows a fixed text, and no TP instruction shows a register to the operator. A value known at conversion
time is written into the `MESSAGE` as RAPID writes it; with `--karel`, a value known at run time only is written on
the USER screen by CrossArm's KAREL program `CA_TPWRITE`, `CALL CA_TPWRITE(op,format,parts...)`
([user guide](guide.md#karel-programs---karel)).

[tools/make_tpwrite_probe.py](../tools/make_tpwrite_probe.py) first has RobotStudio (IRB 6700, RobotWare 8.1) write
30 values to a file with `Write`, which writes them as `TPWrite` does: `\Num`, `\Bool`, `\Pos`, `\Orient`,
`\Dnum`, `NumToStr` and `ValToStr`, read back as the reference CrossArm writes known values with. It then converts
a module of `TPWrite`s of values known at run time only with `--karel`, sets the registers, runs each program on
ROBOGUIDE (R-1000iA/80F, V10.10, with the KAREL option) and reads the line `CA_TPWRITE` wrote:

| Check | Result |
|---|---|
| numbers as `\Num` writes them: six significant digits, an exponent from 1E6 up and below 1E-4 (`3.14159`, `123457`, `1.23457E+6`, `1.23E-5`) | the 30 RAPID texts written alike by CrossArm; on ROBOGUIDE, 25 lines as RAPID writes them |
| `NumToStr(x, d)`, a half rounded to the even digit (`NumToStr(2.5, 0)` = `2`, `NumToStr(0.125, 2)` = `0.12`) | as RAPID |
| `\Bool` from a flag and from a comparison, `\Pos` from a position register, a text register, `ValToStr`, a line given in three `CALL`s | as RAPID |
| what the pendant shows, looked at once on ROBOGUIDE's virtual pendant | the USER screen brought up from another screen, 40 characters of a line, the last 9 lines, `MESSAGE` lines among them |
| a negative constant as a `CALL` argument | refused at load (ASBN-092): CrossArm works it out in a register first |

## 57. ufmec, RelTool and poses worked out at run time, run

**`ufmec` with `ufprog` TRUE.** RAPID's work object data name a mechanical unit (`ufmec`) only for a moving work
object (`ufprog` FALSE). [tools/make_ufmec_probe.py](../tools/make_ufmec_probe.py) has RobotStudio (IRB 6700,
RobotWare 8.1) move in fixed work objects and in work objects the robot holds (with a stationary tool), each named
with `ufmec` `""`, the robot's own unit and an unknown name, and read the flange and `CRobT`:

| Check | RobotStudio |
|---|---|
| `ufprog` TRUE, `ufmec` `""`, `"ROB_1"`, `"NOSUCH"`: a fixed work object, a held one | the same flange and the same `CRobT` for the three names, within 0.01 mm of the poses worked out by hand |
| `ufprog` FALSE (measured by hand: each stops the task), `ufmec` `""`, then `"ROB_1"` | execution errors 41450 (a unit not active or unknown) and 41563 (the unit is the task's own robot) |

CrossArm therefore does not read `ufmec` when `ufprog` is TRUE.

**`RelTool()` displaced at run time, pose parameters.** A `RelTool()` of a point known at conversion time displaced
by values known at run time only is written `PR[m]=P[k]`, the displacement and turns in the components of `PR[m]`,
then `L P[k] ... Tool_Offset,PR[m]`; a pose parameter is passed as six components in a position register of its own
([user guide](guide.md#upgrading-to-117)). [tools/make_reltool_run_probe.py](../tools/make_reltool_run_probe.py)
converts a module making 34 moves twice, once with `RelTool()` and the displacements worked out at run time (a `FOR`
counter, data a routine sets, a negation; a turn about `\Rz`, `\Rx` or `\Ry` alone by such a value, -105 to 210
degrees; turns known now; in `J` and `L` moves; a routine given a pose, present or absent), once with the numbers
written in the moves, and compares, move by move, the flange pose each makes on ROBOGUIDE (R-1000iA/80F, V10.10):

| Check | ROBOGUIDE |
|---|---|
| 34 moves, `Tool_Offset,PR[m]` against the same moves written out | within 0.001 mm and 0.000° |
| a pose given, then absent (the work object keeps it), loaded into the user frame; `pose.trans.z` read as `PR[k,3]` | the same poses |
