# How CrossArm was validated

A converter that writes plausible-looking but wrong robot programs is dangerous. So every form of TP instruction CrossArm
writes was measured on a controller first, and every figure on this page comes from a test that can be run again.

This page gives the results and what they mean. How each one was measured:
[validation, in detail](validation_details.md).

## Summary

**The figures published**

| What | Result |
|---|---|
| RAPID instructions converted, public open-source programs ([what that means](#public-programs)) | about 65 %, from about 15 % to all of them per project |
| RAPID instructions converted, our test corpus, written for testing | 87 % to 93 % |
| Programs of the test corpus loaded on a FANUC controller and read back | 228 of 228; 247 of 247 with the `--karel` programs |
| The same programs run on a FANUC controller, the way a cell starts them | every stop left is the cell's (I/O it lacks, points out of this robot's reach), none the programs' |
| Forms of instruction CrossArm writes, read back from the controller | 234, stored as written |
| Controller probes (51 run again for 1.15.0, the new one for 1.17.0) | 52 of 52 give what was measured |
| Flange pose, RobotStudio against ROBOGUIDE | within 0.004 mm and 0.001° |
| Path through corners, approaches, retracts, reversals, zigzags | within 4 mm of the ABB's |

Both shares of instructions converted are without `--karel` and without programs you provide.

**What these figures do not say**

- **Converted means written in TP and loaded by the controller without an error, not validated on a robot.** The output is a
  starting point for commissioning ([user guide](guide.md#what-to-expect)).
- **Simulated controllers only.** No physical robot was used. The points are theoretical, and touched up on the robot at
  commissioning anyway.
- **Our test corpus flatters the figure**: we wrote its programs. The public programs say more about yours.

**How it is measured**

1. Every form of TP instruction is loaded on a FANUC controller and read back as written.
2. The conversions that matter are run: the converted program on the FANUC controller, the RAPID on the ABB controller.
   What they do is compared: values, flange poses, paths, times.
3. The share of RAPID converted is counted on two corpora.

**On what**

- An ABB IRB 6700 in RobotStudio (RobotWare 8.1).
- FANUC robots in ROBOGUIDE, which runs the controller's own software: an M-20iD/25, an R-2000iC/190S and an R-1000iA/80F.
  The probes run on the last (V10.10).
- [A local test corpus](validation_details.md#1-the-test-corpus), written for testing and not distributed: three RobotWare
  backups in three integrators' styles, three FANUC backups, calibration modules.
- Public open-source RAPID programs.

The tests on the local test corpus run locally only. Everything else, the controller measurements stored as fixtures
included, runs in CI on Windows and Linux.

## Public programs

Because we wrote the test corpus, it says little about programs we did not write. So CrossArm is also run on a second local
corpus: RAPID programs published on the Internet under permissive open-source licences, read and converted as they are, every
program written loaded on ROBOGUIDE.

CrossArm converts **about 65 %** of their instructions, from about 15 % to all of them depending on the project. The projects
that convert least are built around files, sockets, operator dialogs and error handlers, or are libraries using data declared
in other projects.

- The figure is indicative, neither stable nor reproducible: the corpus is not distributed (its licences do not allow it
  here), it changes as programs are added, and the figure is rounded.
- The projects are mostly students' work and libraries, not an industrial integrator's code. Copies of one project in
  several folders are counted as many times as they appear.

## All results

The number in the last column is the section of [validation, in detail](validation_details.md) that says how it was
measured. "What RAPID computes" is read on RobotStudio when its virtual controller can run the module, and worked out
independently otherwise: each section says which.

### Positions and motion

| What | Result | Section |
|---|---|---|
| Arm configuration, `confdata` to `CONFIG` | the controller's own, on three FANUC robots (two edge cases, listed) | [3](validation_details.md#3-arm-configuration-measured-on-both-controllers), [14](validation_details.md#14-other-robots) |
| Flange pose, 16 moves with rotated tools and work objects | within 0.004 mm and 0.001° of RobotStudio | [5](validation_details.md#5-same-flange-pose-on-both-controllers) |
| Frames set by `SETUP_FRAMES` | within 0.0004 mm and 0.0005° of the report | [6](validation_details.md#6-frames-set-by-program) |
| Joint moves, against the ABB | −16 % to +19 % in time | [12](validation_details.md#12-speeds-and-zones-measured-on-both-robots) |
| Corners, approaches, retracts, reversals, zigzags | the path within 4 mm of the ABB's | [13](validation_details.md#13-the-path-where-zones-matter) |
| Frames and points worked out by CrossArm | within 0.005 mm and 0.001° of RobotStudio | [15](validation_details.md#15-frames-and-points-the-programs-compute) |
| Points worked out at run time (palletizing) | the pose of the moves written out | [22](validation_details.md#22-points-worked-out-at-run-time-run) |
| `RelTool()` displaced or turned at run time, pose parameters | 34 moves within 0.001 mm and 0.000° of the moves written out | [57](validation_details.md#57-ufmec-reltool-and-poses-worked-out-at-run-time-run) |
| Jointtargets read on the robot (`CJointT`) | the ABB axes, within 0.01° | [34](validation_details.md#34-jointtargets-read-on-the-robot-run) |
| Tools and work objects written part by part, and copied | the flange within 0.001 mm of RAPID | [40](validation_details.md#40-frames-written-part-by-part-and-copied-run) |
| Functions building frames, copied into each call | the flange within 0.001 mm of RAPID | [41](validation_details.md#41-funcs-copied-into-their-calls-run) |
| Remote TCP: a stationary tool with a held part | the flange within 0.001 mm of RAPID; the TCP on RAPID's line within 0.03 mm, and on its circle | [49](validation_details.md#49-stationary-tool-and-held-work-object-remote-tcp-run) |
| `WaitRob \InPos` after a move through a zone | the robot on the point before the next line, 0.000 mm (9.3 mm before it without) | [51](validation_details.md#51-waitrob-after-a-move-through-a-zone-run) |
| `SearchL` as a skip | the point found within 0.1 mm of where the input switched | [30](validation_details.md#30-a-search-run) |
| `MoveLDO` to a fine point | the output switches with the TCP on the point | [28](validation_details.md#28-an-output-set-at-a-fine-point-run) |
| Points touched up, kept when converting again (`--keep-taught`) | the touch-up kept where the point did not change, the new point where it did, within 0.001 mm | [36](validation_details.md#36-converting-again-the-touch-ups-kept-run) |

### Logic, signals and data

| What | Result | Section |
|---|---|---|
| `TEST` / `CASE` as `SELECT` | the branches RAPID takes | [16](validation_details.md#16-test-and-case-run) |
| Conditions calling the backup's own functions | the values RAPID computes | [8](validation_details.md#8-conditions-from-the-backups-own-functions-run) |
| Conditions left to the integrator | nothing runs while the jumps are in place; the jumps replaced, the branches RAPID takes | [46](validation_details.md#46-conditions-left-to-the-integrator-run) |
| `FOR` bounds worked out at run time, with a `STEP`, or left to the integrator | the turns RAPID makes; a bound left to set, no turn | [47](validation_details.md#47-for-loops-and-their-bounds-run) |
| Waits with `\MaxTime` | the values RAPID computes, 1.47 s of waiting for 1.4 s | [9](validation_details.md#9-waits-with-a-time-limit-run) |
| Waits with `\MaxTime` and `\TimeFlag` | the flags RAPID sets | [29](validation_details.md#29-waits-with-a-time-flag-run) |
| Pulses, inverted outputs, clocks, payloads | what RAPID does, the clock within 50 ms | [17](validation_details.md#17-pulses-inverted-outputs-clocks-and-analog-outputs-run) |
| Interrupts as condition monitors | the TRAP calls RAPID makes | [20](validation_details.md#20-interrupts-run) |
| Errors the program raises itself (`RAISE`) | the values RAPID works out; a `RETRY` past its limit, `ABORT` | [45](validation_details.md#45-errors-the-program-raises-itself-run) |
| Records kept field by field (a state machine) | the values RAPID computes, the moves at the record's speed | [23](validation_details.md#23-records-kept-field-by-field-run) |
| Strings in string registers | the values RAPID computes | [24](validation_details.md#24-strings-in-string-registers-run) |
| Arrays of numbers, read and written | the values RAPID computes | [19](validation_details.md#19-arrays-of-numbers-run), [25](validation_details.md#25-arrays-the-programs-write-run) |
| Bools set to a condition, arrays of bools | the values RAPID computes | [26](validation_details.md#26-bools-set-to-a-condition-run), [31](validation_details.md#31-arrays-of-bools-run) |
| `TPWrite` of a value (at run time: `--karel`) | the lines RAPID writes, number for number | [56](validation_details.md#56-tpwrite-showing-a-value-run) |
| A system variable read by TP (what `GetSysData` and `OpMode()` read) | refused when it runs (VARS-034): left TODO, saying so | [43](validation_details.md#43-system-variables-read-by-tp-refused) |

### Routines and their arguments

| What | Result | Section |
|---|---|---|
| Calls with numbers, bools, switches, texts | the values RAPID computes | [7](validation_details.md#7-calls-with-arguments-run) |
| Optional arguments, given or not, passed on, read back | the values RAPID works out | [48](validation_details.md#48-optional-arguments-run) |
| Records and numbers passed by reference | the values RAPID computes | [21](validation_details.md#21-records-and-nums-passed-by-reference-run) |
| Points passed to routines or read from arrays, `Offs()` and `RelTool()` of them, a tool and work object given | the poses of the moves written out, to 0.001 mm | [18](validation_details.md#18-routines-given-their-points-and-arrays-of-points-run), [21](validation_details.md#21-records-and-nums-passed-by-reference-run) |
| Points a routine changes, read back | the values RAPID computes, after the moves | [27](validation_details.md#27-points-passed-by-reference-run) |
| Speed and zone given to a routine | the time of the same moves written with constants, to 5 ms | [32](validation_details.md#32-speeds-and-zones-given-to-a-routine-run) |
| A tool given by reference to calibrate, a bool by reference, an optional point | the flange 0.000 mm from RAPID; the values RAPID works out | [54](validation_details.md#54-a-tool-passed-by-reference-run) |
| Functions of the backup as TP programs | the values RAPID works out, the positions within 0.0001 mm | [44](validation_details.md#44-funcs-of-the-backup-as-tp-programs-run) |
| Functions giving a text | the texts RAPID works out | [55](validation_details.md#55-funcs-giving-a-text-as-tp-programs-run) |
| Programs you provide (`external_routines`) | each given what the call passes, the number read back; without them, the caller loads and stops on the `CALL` | [35](validation_details.md#35-programs-the-integrator-provides-run) |
| Functions you provide | the values and the flange where RAPID puts them | [42](validation_details.md#42-functions-the-integrator-provides-run) |

### With --karel

| What | Result | Section |
|---|---|---|
| `PoseMult` of poses known at run time; a wrong argument | the pose RAPID computes, within 0.001 mm; the controller's alarm on the `CALL` | [37](validation_details.md#37-karel-programs-called-from-tp-run) |
| `PoseInv`, `RelTool`, `DefFrame`, and frames calibrated from them | what RAPID computes, within 0.001 mm and 0.01° | [38](validation_details.md#38-poses-and-frames-computed-at-run-time-run) |
| A frame from a pose chosen in the branches of an `IF` | the flange within 0.001 mm of RAPID | [53](validation_details.md#53-a-frame-from-a-pose-chosen-in-the-branches-of-an-if-run) |
| Text files | the bytes RAPID writes, line ends and numbers included | [39](validation_details.md#39-text-files-run) |
| `StopMove` / `StartMove`, in the program and in TRAPs | the robot stopped, then on along the same path within 0.17 mm, the last point at 0.000 mm | [50](validation_details.md#50-stopmove-and-startmove-run) |
| `ExitCycle` | the program run again from its first line, the data RAPID keeps, no alarm | [52](validation_details.md#52-exitcycle-run) |

### Whole programs and files

| What | Result | Section |
|---|---|---|
| Every program of the test corpus loaded, read back and its `CALL`s checked | 228 of 228 without `--karel`, 247 of 247 with it: none refused, none changed, no `CALL` without its program | [10](validation_details.md#10-every-program-of-the-test-corpus-loaded) |
| The same programs run at reduced speed, from the main program and the cycles it calls | the stops left are the cell's: group I/O it lacks, points of larger robots out of its reach, inputs another task sets | [10](validation_details.md#10-every-program-of-the-test-corpus-loaded) |
| Commissioning packs, a kit and the cells of a line, loaded | all loaded, no refusal | [10](validation_details.md#10-every-program-of-the-test-corpus-loaded) |
| The 234 forms of instruction, read back | stored as written | [11](validation_details.md#11-stored-as-written-and-every-probe-run-again-unattended) |
| The `.LS` ROBOGUIDE exports back | byte for byte, except the header values the controller computes | [2](validation_details.md#2-round-trip-through-a-fanuc-controller) |
| Binary `.TP` made by FANUC MakeTP | loaded and run, the values RAPID computes; decoded back, the lines of the `.LS` | [33](validation_details.md#33-binary-tp-programs-made-by-maketp-run) |

## Running the checks again

[tools/probe_all.py](../tools/probe_all.py) runs the probes on both simulators with nobody at either pendant, in about half
an hour ([how, and what each one checks](validation_details.md#11-stored-as-written-and-every-probe-run-again-unattended)).
[CONTRIBUTING.md](../CONTRIBUTING.md) says how to set it up.
