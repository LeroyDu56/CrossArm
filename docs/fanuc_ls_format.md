# FANUC .LS: the forms CrossArm writes

This is the reference of every TP instruction CrossArm writes, and of what a FANUC controller does with it. It is for
people who read the generated programs closely, or who write TP listings themselves. To know what a RAPID instruction
becomes, see [what is converted](conversion.md).

**Every form below was validated on a controller.** Two sources confirm a form:

- **Controller export**: seen in programs exported by FANUC controllers. CrossArm's parser and writer reproduce the
  programs of three ROBOGUIDE virtual controllers **byte for byte** (`tests/fanuc/test_corpus_ls.py`; these backups are
  not distributed).
- **ROBOGUIDE**: loaded on a virtual controller and read back, or run. The programs of
  [`tests/fixtures/fanuc/pick_and_place/`](../tests/fixtures/fanuc/pick_and_place/) were compiled by the controller
  without error and [exported back](../tests/fixtures/fanuc/roboguide_export/). CrossArm reproduces that export byte for
  byte, except the header values the controller computes itself (`tests/fanuc/test_roboguide_roundtrip.py`).

In the tables, **run** means a probe ran the form and checked the result; the number is the section of
[validation, in detail](validation_details.md) that tells how. *Loaded* means loaded and read back only. *Export* means
seen in controller exports, and accepted by ROBOGUIDE.

- [Refused, or stops the program](#refused-or-stops-the-program): the traps, all in one place
- [File structure](#file-structure), [positions](#pos-section)
- Instructions: [motion](#motion), [frames](#frames), [points in position registers](#points-in-position-registers),
  [registers and calculations](#registers-and-calculations), [flags and conditions](#flags-and-conditions),
  [strings](#strings), [signals](#signals), [waits and timers](#waits-and-timers), [program flow](#program-flow),
  [calls and functions](#calls-and-functions), [errors and messages](#errors-and-messages),
  [condition monitors](#condition-monitors), [KAREL programs](#karel-programs)
- [Binary .TP and touched-up programs](#binary-tp-and-touched-up-programs), [known limits](#known-limits)

## Refused, or stops the program

CrossArm writes none of these. A **refused** form is rejected when the program loads (ASBN-092 unless said otherwise). The
others load, and stop the program when the line runs, which is worse.

| Form | What happens | Written instead |
|---|---|---|
| `J P[2] 11% CNT64 RTCP` | refused | a joint move without `RTCP` |
| `L P[1] AR[1]mm/sec`, `J P[1] AR[1]%`, `CNT AR[1]` | refused | the argument copied to a register first |
| `CALL X(25,-1)`, `CALL P(-2.5)`, `FOR R[20]=-2 TO 2` | refused | the negative constant in parentheses: `(-2.5)` |
| `IF (R[20]<-2.5)` | loads, **stops when run** (INTP-202) | `IF (R[20]<(-2.5))`, `WAIT (R[20]<(-2.5))`. CrossArm 1.4 and earlier wrote the bare form |
| `R[1]=R[1]*10+R[2]` | refused (ASBN-040) | one operation per line |
| `UTOOL_NUM=11` with 10 tool frames | refused | the frame loaded into a reserved number |
| a move to a `P[]` recorded in another tool than the one selected | **stops when run** (INTP-251 / INTP-253) | position registers |
| `SR[20]='IDLE'`, `IF SR[20]='A',JMP`, `IF (SR[20]=SR[21]) THEN`, `SELECT SR[20]='A',...` | refused | a text loaded by `CALL CA_TEXT`, `IF SR[a]=SR[b],JMP` |
| a text argument of 39 characters, or with an apostrophe | refused | 38 characters at most per argument |
| `SUBSTR SR[n],1,0`, or past the end of the text | **stops when run** (INTP-323) | `SUBSTR SR[n],2,0` for an empty text |
| a string register growing to 304 characters | **stops when run** (INTP-323 Value overflow); 152 is held | |
| `AO[1]=R[1]/10` | refused | through a register |
| `GO[4]=GI[3]` | refused | `R[5]=GI[3]`, then `GO[4]=R[5]` |
| `DO[1]=PULSE,25.6sec` | refused | 25.5 s at most |
| `PAYLOAD[11]` with 10 schedules | **stops when run** | |
| `$WAITTMOUT=200` | **stops when run** (VARS-010, write-protected) | a waiting loop on a timer |
| `$UALRM_SEV[1]=0` | **stops when run** (VARS-010) | severity set on the robot |
| `$UALRM_MSG[1]='text'` | refused. `$UALRM_MSG[1]=AR[1]` runs and leaves it unset | text set on the robot |
| `R[1]=$MNUTOOLNUM[1]`, `$MNUFRAMENUM[1]`, `$PLST_PARNUM[1]`, `$MSKKEY`, `$MSKKEY_PANL` | **stops when run** (INTP-103, VARS-034) | `GetSysData` and `OpMode()` stay TODO |
| `R[n]=$MOR_GRP[1].$ROB_MOVE` | **stops when run** (VARS-034) | the zero incremental move ([motion](#motion)) |
| in a condition monitor: `F[1]=ON`, `TIMER[1]>2`, `(DI[1]=ON AND R[1]=2)`, an action `DO[2]=ON`, a remark | refused | |
| `F[n]=ON` and `IF F[n]=OFF,JMP` in the `TRAP` programs of `StopMove` | refused | `F[n]=(ON)`, `IF (F[n]=OFF),JMP LBL[x]` |
| `CALL` of a program the robot does not have | loads, **stops when run** (INTP-222, MEMO-073) | load it first |

## File structure

| Element | Written as | Source |
|---|---|---|
| Sections | `/PROG`, `/ATTR` (tab-aligned keys), optional `/APPL`, `/MN`, `/POS`, `/END` | export |
| Line endings | CRLF | export |
| `PROG_SIZE`, `MEMORY_SIZE`, dates | `0` and the conversion time; the controller computes them again on load | ROBOGUIDE |
| `COMMENT` | the routine name, not padded; recent controllers pad it to 16 on export | ROBOGUIDE |
| `LOCAL_REGISTERS` | not written; recent controllers add `0,0,0` on export | ROBOGUIDE |
| Instruction line | `   1:  UFRAME_NUM=0 ;` | export |
| Motion line | `   5:J P[1] 50% CNT20    ;` (the motion letter right after `:`) | export |
| Empty line, empty program | `   6:   ;`, `/MN` followed at once by `/POS` | export |
| Remark | `!text`, 32 characters at most: the controller keeps no more ([10](validation_details.md#10-every-program-of-the-test-corpus-loaded)) | export |
| Register comments | `R[n:name]` only on registers the programs write; flags and string registers never (the controller keeps comments in its own tables, `SR[20:sState]` is stored `SR[20]`) | ROBOGUIDE |
| Condition program | `/PROG  ISTOP<tab><2 spaces>Cond`, `DEFAULT_GROUP = *,*,*,*,*`, `WHEN` lines only. A remark in one is refused, so it carries no licence mark | run |

**Spaces before `;`**, as the controller stores them:

- 4 after `CALL NAME`, `R[n]=...`, `PR[n]=P[m]`, `PR[n]=PR[m]`, `PR[n]=LPOS` / `JPOS`, `PR[n,i]=...`, `PR[R[n]]=...`,
  `R[R[n]]=...`, `WAIT DI[n]=...`, `WAIT (...)`, a motion line and a `Skip` move;
- 1 elsewhere, `CALL NAME(args)`, `PR[n]=UTOOL[m]` and `UTOOL[n]=PR[m]` included.

**Numbers**

- In `/POS`: 3 decimals, no leading zero below 1 (`.500`, `-.000`), an exact zero `0.000`. A negative zero is an exact zero,
  never `-0.000`.
- In instructions: no leading zero (`R[4]=.25`, `<.2`; `0.5` is stored `.5`).
- **The controller shows 6 significant digits but runs with the value written**, as a 32-bit real: `R[30]=300.000215` is
  listed `300`, `12.345678` `12.3456`, `.0000015` `1.5e-06`; 300.000214, 12.345678 and 1234567.5 were read back from
  `NUMREG.VA`. CrossArm writes the digits.
- **Whole numbers** are kept digit for digit up to 2147483646 and down to -2147483647 (also run: 1234567, 16777215,
  99999999, 123456789, 1999999999). Past that they are not: `2147483647` is stored `********`, `(-2147483648)` as `(-129)`,
  `4294967295` as `4.29497e+09`. CrossArm writes a TODO past 2147483646.

**What controller exports hold that CrossArm does not write.** The parser keeps it, so files survive a round trip:

| Element | Seen as | Kept as |
|---|---|---|
| Macro | `/PROG  NAME<tab><2 spaces>Macro` on macros (not two tabs) | `Program.macro` |
| Empty `/APPL` | `/APPL` directly followed by `/MN`, on macros | `Attributes.appl == ()` (`None`: no section) |
| Spaces before `;` | 0 to 18, depending on the instruction; no rule simple enough to compute | `Instruction.pad`, `Motion.pad` |
| `LINE_COUNT` | 53 over a single `/MN` line: not always the number of lines | `Attributes.line_count` |
| Task control | `STACK_SIZE = 500` | `Attributes.stack_size` and the like |
| Stray LFs | a bare LF inside `/APPL` of a CRLF file | raw `/APPL` lines |
| Trailing blank lines | two lines of two spaces between the last instruction and `/POS` | `Program.mn_extra` |
| Not a program | a listing saved as `.LS` (an alarm history, for instance) | refused (`LSFormatError`) |

## /POS section

Both layouts are confirmed byte for byte.

Joint position (controller export):

```
P[1]{
   GP1:
	UF : 0, UT : 1,	
	J1=     0.000 deg,	J2=   -30.000 deg,	J3=    30.000 deg,
	J4=     0.000 deg,	J5=    90.000 deg,	J6=     0.000 deg
};
```

Cartesian position (ROBOGUIDE round trip):

```
P[1]{
   GP1:
	UF : 1, UT : 2,		CONFIG : 'N U T, 0, 0, 0',
	X =   900.000  mm,	Y =     0.000  mm,	Z =   500.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =   180.000 deg
};
```

No `P[n]` comment is written (`P[1:HOME]`): the report maps every `P[n]` back to its RAPID name.

## Motion

| What | Form | Source |
|---|---|---|
| Joint, linear | `J P[1] 50% CNT50`, `L P[2] 500mm/sec FINE` | loaded |
| Circular | `C P[1]`, then the line `    :  P[2] 300mm/sec CNT10    ;` | loaded |
| Speed and zone from registers | `L P[4] R[8]mm/sec CNT R[9]`, `J P[1] R[2]% CNT R[3]` | run, [32](validation_details.md#32-speeds-and-zones-given-to-a-routine-run) |
| Remote TCP | `L P[3] 100mm/sec CNT100 RTCP`, `C P[4]` then `    :  P[5] 100mm/sec FINE RTCP` | run, option J624, [49](validation_details.md#49-stationary-tool-and-held-work-object-remote-tcp-run) |
| Offset in the tool frame | `L PR[97] 200mm/sec FINE Tool_Offset,PR[95]` | run, [18](validation_details.md#18-routines-given-their-points-and-arrays-of-points-run) |
| The same on a known point | `L P[1] 200mm/sec FINE Tool_Offset,PR[99]`, `J P[2] 22% FINE Tool_Offset,PR[99]` | run, [57](validation_details.md#57-ufmec-reltool-and-poses-worked-out-at-run-time-run) |
| Skip (`SearchL`) | `SKIP CONDITION DI[1]=ON`, then `L P[2] 50mm/sec FINE Skip,LBL[2],PR[99]=LPOS` | run, [30](validation_details.md#30-a-search-run) |
| Output at a point (`MoveLDO`) | `L P[2] 500mm/sec FINE`, then `DO[1]=ON` | run, [28](validation_details.md#28-an-output-set-at-a-fine-point-run) |
| Standing still (`WaitRob`) | `PR[98]=LPOS`, `PR[98]=PR[98]-PR[98]`, `L PR[98] 100mm/sec FINE INC` | run, [51](validation_details.md#51-waitrob-after-a-move-through-a-zone-run) |

- **Speed and zone from registers** take the time they take with constants (0.746 s against 0.745 s). A routine given its
  speed and zone receives numbers, `CALL SPDMOVES(400,9,100,100)`, and copies them where it starts, `R[1:v.tcp]=AR[1]`.
  `fine` is passed as 101 and a move through the zone is written both ways: `IF R[3]>100,JMP LBL[1]` /
  `J P[1] R[2]% CNT R[3]` / `JMP LBL[2]` / `LBL[1]` / `J P[1] R[2]% FINE` / `LBL[2]`. The corner is still rounded across
  those lines (10.584 s against 10.579 s with constants, fine 11.074 s against 11.071 s).
- **Remote TCP.** The user frame selected is the stationary tool, the tool frame the held part, and `P[]` the inverse pose.
  The flange is within 0.001 mm of RAPID, the stationary TCP on RAPID's line within 0.03 mm and on its circle. Also loaded:
  `A ... RTCP`, `RTCP Offset,PR[n]`, `RTCP Tool_Offset,PR[n]`, `RTCP TB 1.00sec,CALL X`, `deg/sec`, `sec`.
- **Tool offset.** `PR[95]=PR[97]`, `PR[95,1]=10`, `PR[95,3]=AR[1]*(-1)`, `PR[95,6]=30` make the move `RelTool` makes. On a
  known point: `PR[99]=P[1]`, then each component, from a register when its value is known at run time only
  (`PR[99,1]=R[2:nSide]`, `R[6:Calc1]=R[5:i]*10`, `PR[99,2]=R[6:Calc1]`, `PR[99,3]=R[1:nDepth]*(-1)`, `PR[99,4]=0`,
  `PR[99,5]=0`, `PR[99,6]=25`). A turn known at run time only is about one axis, the two others 0. Over 34 moves, the flange
  is within 0.001 mm and 0.000° of the same moves written out.
- **Skip.** The condition may be `=OFF` or `R[1]>0`, and `CNT50 Skip,LBL[1]` loads too. The move stops where the input
  switches. `PR[99]` holds the TCP there (0.025 to 0.075 mm from it); the robot runs past it by 6.4 mm at 50 mm/s, then comes
  back to 0.1 mm from it. Never switched, the robot reaches the point and jumps to `LBL[2]`. The condition is a level: with
  the input already on, the move stops at once. With `PR[k]=LPOS` a move keeps its speed up to 100 mm/s, and runs at about
  100 mm/s whatever faster speed is written (120, 250, 1000); `Skip,LBL[n]` alone keeps it.
- **Output at a point.** It switches with the TCP 0.000 mm from the point, 50 ms after it is within 0.5 mm.
- **Standing still.** Without the zero incremental move, the line after `L P[1] 100mm/sec CNT100` runs 9.3 mm before the
  point; with it, 0.000 mm.

## Frames

| What | Form | Source |
|---|---|---|
| Selection | `UFRAME_NUM=1`, `UTOOL_NUM=2` | export |
| Selection from an argument or register | `UTOOL_NUM=AR[1]`; `UTOOL_NUM=R[3]`, `UFRAME_NUM=R[3]`, `PAYLOAD[R[3]]` | run, [18](validation_details.md#18-routines-given-their-points-and-arrays-of-points-run); from a register, loaded |
| Frame set by program | `PR[100]=P[1]`, `UTOOL[1]=PR[100]`, `UFRAME[1]=PR[100]` | run, [6](validation_details.md#6-frames-set-by-program) |
| Frame read back, position of the robot | `PR[31]=UTOOL[1]`, `PR[91]=UFRAME[1]`, `PR[51]=LPOS`, `PR[71]=JPOS` | run, [6](validation_details.md#6-frames-set-by-program) |
| Frame the programs compute | `UTOOL[1]=PR[99]` where the RAPID computes it, the register set by `SETUP_FRAMES` (`PR[99]=P[11]`) | run, [15](validation_details.md#15-frames-and-points-the-programs-compute) |
| Frame past the controller's limit | `UTOOL[2]=PR[99]` / `UTOOL_NUM=2` before a move, `UFRAME[1]=PR[98]` / `UFRAME_NUM=1`; a copy `PR[98]=PR[97]` | run |
| Frame written part by part | `PR[91]=UTOOL[2]`, `PR[91,1]=PR[97,1]-1040`, `UTOOL[2]=PR[91]` | run, [40](validation_details.md#40-frames-written-part-by-part-and-copied-run) |
| Frame copied | `PR[91]=UFRAME[1]`, `UFRAME[3]=PR[91]` | run, [40](validation_details.md#40-frames-written-part-by-part-and-copied-run) |
| FUNC building a frame, copied into its call | `PR[91]=PR[88]`, `PR[91,2]=PR[91,2]+25`, `PR[91,4]=180`, `UTOOL[4]=PR[91]` | run, [41](validation_details.md#41-funcs-copied-into-their-calls-run) |
| Tool passed by its number, written in the routine | `PR[92]=UTOOL[AR[1]]`, `PR[92,3]=AR[2]`, `UTOOL[AR[1]]=PR[92]` | run, [54](validation_details.md#54-a-tool-passed-by-reference-run) |
| Pose a routine is given | `PR[k,1]=10` to `PR[k,6]=10`, read as `PR[k,3]`; an `oframe` set from it: `PR[97]=PR[98]`, `PR[97,1]=PR[97,1]+1080`, `UFRAME[2]=PR[97]` | run, [57](validation_details.md#57-ufmec-reltool-and-poses-worked-out-at-run-time-run) |
| With `--karel` | `CALL CA_DEFFRAME(99,98,97,96,3)`, `UFRAME[1]=PR[96]`; `PR[91]=UTOOL[2]`, `CALL CA_POSEMULT(99,98,97)`, `UTOOL[2]=PR[96]` | run, [38](validation_details.md#38-poses-and-frames-computed-at-run-time-run) |

- A rotation read with `LPOS` is copied by its W, P, R components (`PR[91,4]=PR[97,4]`, also 5 and 6): the same rotation as
  RAPID's quaternion. 12 flanges within 0.001 mm of RAPID; 13 for the FUNCs copied into their calls.
- A frame kept past the limit is copied from register to register (`PR[89]=PR[91]`) and loaded before its moves.
- An `oframe` other than the identity is multiplied in by `CALL CA_POSEMULT(95,91,95)` (`--karel`), and so is an orientation
  calibrated at run time (`CALL CA_POSEMULT(a,b,91)`).
- A pose set in the branches of an `IF` (`--karel`): each branch writes `PR[k,1]` to `PR[k,6]`, `OrientZYX(z,y,x)` as
  `PR[k,4]=x`, `PR[k,5]=y`, `PR[k,6]=z` (run, within 0.001 mm,
  [53](validation_details.md#53-a-frame-from-a-pose-chosen-in-the-branches-of-an-if-run)).
- The x, y, z of a frame the robot holds are read back `PR[s]=UTOOL[n]`, then `PR[k,i]=PR[s,i]`.

## Points in position registers

| What | Form | Source |
|---|---|---|
| Point worked out at run time | `PR[98]=P[1]`, `PR[98,1]=PR[98,1]+R[4:Calc1]`, `L PR[98] 200mm/sec FINE` | run, [22](validation_details.md#22-points-worked-out-at-run-time-run) |
| A turn of it | `PR[98,4]=180`, `PR[98,5]=0`, `PR[98,6]=(-90)` | run, [22](validation_details.md#22-points-worked-out-at-run-time-run) |
| Position of the robot (`CRobT`) | `PR[97]=LPOS`, after `UFRAME_NUM` / `UTOOL_NUM` | run, [22](validation_details.md#22-points-worked-out-at-run-time-run) |
| Joints of the robot (`CJointT`) | `PR[99]=JPOS`, `J PR[98] 22% FINE` | run, [34](validation_details.md#34-jointtargets-read-on-the-robot-run) |
| Point passed to a routine | `PR[99]=P[1]`, `CALL PICKAT(2)`; in it `L PR[99] 200mm/sec FINE`, `PR[98]=PR[99]`, `PR[98,3]=PR[98,3]+40` | run, [18](validation_details.md#18-routines-given-their-points-and-arrays-of-points-run) |
| Array of points | `R[3:PointIndex]=R[1:r]`, `*3`, `+R[2:c]`, `+88`, then `L PR[R[3]] 200mm/sec FINE`, `J PR[R[3]] 20% FINE`, `PR[99]=PR[R[3]]`; `SETUP_FRAMES` fills the block (`PR[92]=P[14]`) | run, [18](validation_details.md#18-routines-given-their-points-and-arrays-of-points-run) |

- **`LPOS` reads in the frames selected.** It is what `CRobT()` gives without `\Tool` and `\WObj`.
- **`PR[60]=P[1]` copies the values and the configuration**, whatever frames are selected and the `P` is recorded in (measured:
  `P` in UF 2 / UT 3 with UF 1 / UT 1 selected, no alarm). A move to that register uses the frames selected when it runs.
- **`JPOS` gives FANUC joints.** The ABB axes are read from them, within 0.01°: rax_3 = −(J3+J2), rax_4 = −J4, rax_5 = −J5,
  rax_6 = 180 − J6 (−J6 with `tool_pin` `+x`). `R[4:Calc1]=PR[99,3]+PR[99,2]`, `R[4:Calc1]=R[4:Calc1]*(-1)`,
  `R[5]=PR[99,4]*(-1)`, `R[7]=180-PR[99,6]`, `IF (PR[99,2]>(-30)) THEN`. A joint move to the register runs with another
  `UTOOL` selected than when it was read.

## Registers and calculations

| What | Form | Source |
|---|---|---|
| A `num` or a `byte` | `R[2:nSlot]=R[1:i]`, `R[3:nCycles]=R[3:nCycles]+1` | loaded |
| `DIV`, `MOD` | `R[2:nRow]=R[1] DIV 4` | loaded |
| Several operations | `R[4:Calc1]=AR[2]-1`, `R[4:Calc1]=R[4:Calc1]*400`, `R[4:Calc1]=R[4:Calc1]+R[R[11]]` | run, [22](validation_details.md#22-points-worked-out-at-run-time-run) |
| Negative constant | `R[20]=(-2.5)`, `R[20]=R[21]*(-2)`, `CALL P((-2.5))`, `FOR R[20]=(-2) TO 2` | loaded; in conditions, run |
| Math function of fixed data | `Pow(2, nRings) - 1` written as its value, `FOR R[1:i]=1 TO 7` (TP has no `Pow`, `Sqrt`, `Sin`...) | loaded |
| Field of a record | `R[2:recCtrl.state]=1`, `SELECT R[2:recCtrl.state]=0,CALL RECSTEPA`: a register whose comment is the path cut to 16 characters | run, [23](validation_details.md#23-records-kept-field-by-field-run) |
| Array read | `R[5:NumberIndex]=R[4:i]`, `R[5:NumberIndex]=R[5:NumberIndex]+196`, `R[1]=R[1]+R[R[5]]` | run, [19](validation_details.md#19-arrays-of-numbers-run) |
| Array written | `R[R[3]]=R[4:Calc1]+R[2:j]`, `R[R[3]]=R[R[14]]*2`, `R[R[50]]=(-2.5)`, `R[186]=R[186]+1` | run, [25](validation_details.md#25-arrays-the-programs-write-run) |

- Bare negative constants: `R[20]=-2.5` loads and is stored with parentheses; elsewhere they are refused, or stop the program
  ([above](#refused-or-stops-the-program)).
- An element read at a computed index also works in `IF (R[R[5]]<0) THEN`, `CALL WEIGH(R[R[5]],R[R[8]])`,
  `R[10]=R[R[5]]*10` and `FOR R[11]=1 TO R[R[5]]`. `SETUP_FRAMES` fills the block (`R[197]=1.5`, `R[198]=(-2)`, `R[199]=.25`).
- Also loaded: `F[R[50]]=(ON)`, `F[R[50]]=(R[51]>0)`, `IF (F[R[50]]),JMP LBL[1]`, `SR[R[50]]=SR[1]`, `FOR R[R[50]]=1 TO 3`,
  `R[R[50]]=GI[1]`.

## Flags and conditions

| What | Form | Source |
|---|---|---|
| Flag set | `F[1]=(ON)` | export |
| Flag copied | `F[3]=(F[2])` | run, [23](validation_details.md#23-records-kept-field-by-field-run) |
| Flag set to a condition | `F[2]=(R[7]<5 AND R[8]>8)`, `F[3]=(F[1]=OFF)`, `F[24]=(!F[21])`, `F[28]=(DO[1]=OFF)`, `F[33]=(R[1]<(-1))` | run, [26](validation_details.md#26-bools-set-to-a-condition-run) |
| `AND` / `OR`, flags | `IF (R[1]>=12 OR F[1]=ON) THEN` | loaded |
| Grouped conditions | `IF (R[5]<>2 AND (R[5]<>0 OR F[1]=OFF)) THEN` | run, [8](validation_details.md#8-conditions-from-the-backups-own-functions-run) |
| Group input in a condition | `IF (GI[1]=0 AND DI[1]=OFF) THEN` | loaded |

Also loaded and run: `F[4]=(F[1])`, `F[27]=(R[1]<5 OR R[2]>8)`, `F[30]=((R[1]<5 OR R[2]>8) AND F[21]=ON)`. Loaded:
`IF (F[20]),JMP LBL[1]`.

## Strings

25 string registers. All run ([24](validation_details.md#24-strings-in-string-registers-run)).

| What | Form |
|---|---|
| Text loaded | `CALL CA_TEXT(3,'IDLE',0)`: in `CA_TEXT`, `SR[AR[1]]=AR[2]` |
| Copy, join | `SR[3]=SR[25]`, `SR[3]=SR[3]+SR[25]`, `SR[5]=R[7]` |
| Length, part, search | `R[8]=STRLEN SR[2]`, `SR[25]=SUBSTR SR[2],7,5`, `R[9]=FINDSTR SR[2],SR[25]` |
| Comparison | `IF SR[3]=SR[25],JMP LBL[2]`, `<>` (also with `AR[1]`) |
| Passed to a routine | `CALL STRTAKE(SR[5])` (a copy) |

- 38 characters per text argument; `"`, `,`, `(` and `;` may be inside. `AR[3]=1` adds the text at the end: 80 characters go in
  3 pieces.
- `CALL X(20,'',0)` is stored `'...'`. An empty text is written `'x'`, then `SUBSTR SR[n],2,0`.

## Signals

| What | Form | Source |
|---|---|---|
| Digital output | `DO[1]=ON` | export |
| Group I/O | `GO[1]=R[1:nCode]`, `GO[2]=3`, `R[1:nCode]=GI[1]` | loaded |
| Analog output | `AO[1]=250 ;`, `AO[1]=4.5`, `AO[1]=(-5)`, `AO[1]=R[1]` | loaded |
| Pulse | `DO[1]=PULSE,0.5sec ;` | run, [17](validation_details.md#17-pulses-inverted-outputs-clocks-and-analog-outputs-run) |
| Inverted output | `DO[1]=(!DO[1]) ;` | run, [17](validation_details.md#17-pulses-inverted-outputs-clocks-and-analog-outputs-run) |
| Payload schedule | `PAYLOAD[10] ;` (`$PLST_PARNUM[1]` follows it) | run, [17](validation_details.md#17-pulses-inverted-outputs-clocks-and-analog-outputs-run) |

A pulse is in tenths of a second, stored with the zero (`0.5sec`): 0.25 is stored `0.3sec`, and a length below 0.05 is dropped
for the controller's default. The output is on during its length, off after.

## Waits and timers

| What | Form | Source |
|---|---|---|
| Timed wait | `WAIT    .30(sec)` (width 6, no leading zero), `WAIT R[4]`, `WAIT AR[1]` | loaded |
| Wait for a signal or condition | `WAIT DI[1]=ON`, `WAIT DO[2]=ON`, `WAIT (DI[1]=OFF OR R[6]<>0)` | loaded |
| Timer | `TIMER[10]=RESET`, `=START`, `=STOP`, `R[4]=TIMER[10]` | run, [9](validation_details.md#9-waits-with-a-time-limit-run) |
| Wait with a time limit | a loop: `LBL[2]` / `R[4]=TIMER[10]` / `IF (F[1]=OFF AND R[4]<.2) THEN` / `JMP LBL[2]` / `ENDIF` | run, [9](validation_details.md#9-waits-with-a-time-limit-run) |

A timer reads in seconds (1.000000 after `WAIT 1.00(sec)`). A `WaitTime` of a calculation is worked out in a register first.

## Program flow

| What | Form | Source |
|---|---|---|
| `IF`, nested | `IF (R[2:nSlot]=1) THEN` / `ELSE` / `ENDIF` | loaded |
| Label, jump, end | `LBL[1]`, `JMP LBL[1]`, `END` | export (`END`: loaded) |
| Pause, abort | `PAUSE`, `ABORT` | export |
| `FOR` | `FOR R[1:i]=1 TO 3` / `ENDFOR`, `FOR R[5:k]=3 DOWNTO 1` | loaded |
| `FOR` with a bound worked out | `R[3:Calc1]=R[1:nRows]*2`, `R[4:FOR TO l.7]=R[3:Calc1]-1`, `FOR R[2:i]=1 TO R[4:FOR TO l.7]` | run, [47](validation_details.md#47-for-loops-and-their-bounds-run) |
| `FOR` with a `STEP` | `R[2:i]=0`, `LBL[1]`, `IF R[2:i]>10,JMP LBL[2]` (`<` for a negative step), the body, `R[2:i]=R[2:i]+2`, `JMP LBL[1]`, `LBL[2]` | run (steps 4, -3, .25), [47](validation_details.md#47-for-loops-and-their-bounds-run) |
| `FOR` bound left to you | `!TODO ...`, `!Replace JMP by R[k]=(...)`, `JMP LBL[n]` before the `FOR`, `LBL[n]` after its `ENDFOR` | run, [47](validation_details.md#47-for-loops-and-their-bounds-run) |
| `SELECT` | `SELECT R[5:nMode]=1,JMP LBL[4] ;`, then `       =(-1),CALL SELCOUNT ;`, `       ELSE,JMP LBL[6] ;` | run, [16](validation_details.md#16-test-and-case-run) |
| Routine called by a computed name | `SELECT R[3]=1,CALL BAY_1 ;` / `       =2,CALL BAY_2 ;` / `       ELSE,JMP LBL[n] ;`, then `ABORT`; for a text, `IF SR[2]<>SR[25],JMP LBL[n]` then the `CALL` | run (the same forms) |
| Condition left to you | `!TODO l.15 IF OpMode()=OP_AUTO TH`, `!Replace JMP by F[1]=(...)`, `JMP LBL[1]`, `IF (F[1]=ON) THEN` ... `ENDIF`, `LBL[1]` | run, [46](validation_details.md#46-conditions-left-to-the-integrator-run) |

- **`FOR` reads its end register again at each turn** (a body lowering it ends the loop early). CrossArm copies the end to a
  register of its own when the body can change it. A start past the end makes no turn.
- **`SELECT`**: the next lines are indented 7 spaces, a negative value is in parentheses, `.5` has no zero, one space before
  `;`. The first equal value wins. With no `ELSE` and no equal value, the program goes on after the `SELECT`; so does a `CALL`
  made on a `SELECT` line once it returns.
- **Condition left to you**: as written, nothing of the instruction runs. An `ELSEIF`'s jump and remark come before the `IF`
  too, its flag tested in the `ELSE` (`IF (F[2]=ON) THEN`, or `IF (F[k]=OFF),JMP LBL[n]` among text comparisons). A `WHILE`'s
  is at the top of each turn, jumping out, then `IF (F[3]=OFF) THEN` / `JMP LBL[8]` / `ENDIF`. A `TEST`'s is before
  `SELECT R[200]=1,JMP LBL[10]`. Each `JMP` replaced by `F[k]=(ON)`, `F[k]=(R[n]<3)` or `R[k]=1`, the program takes RAPID's
  branches and turns.

## Calls and functions

| What | Form | Source |
|---|---|---|
| Call | `CALL PICK` | export |
| Call with arguments | `CALL ARGRECORD(3,(-2.5),1,1) ;`, read as `AR[n]`: `IF (AR[3]=1)`, `FOR R[8:i]=1 TO AR[1]`, `CALL X(AR[1],1)` | run, [7](validation_details.md#7-calls-with-arguments-run) |
| Text argument | `CALL FAULT('Pince non ouverte',3) ;`, kept by `SR[5]=AR[1]`, `R[7]=STRLEN AR[1]` | run, [7](validation_details.md#7-calls-with-arguments-run) |
| Optional argument | `CALL STATION(3,1,200)`, `CALL STATION(4,0,0)`: 1 or 0, then the value (`''` for a text); `IF (AR[2]=1) THEN`, `IF (AR[k]=1 AND AR[k+1]=1) THEN`; passed on `CALL X(9,AR[1],AR[2])` | run, [48](validation_details.md#48-optional-arguments-run) |
| Bool by reference | `IF (F[n]=ON) THEN R[k]=1 ELSE R[k]=0 ENDIF`, read back `F[n]=(R[k]=1)` | run, [54](validation_details.md#54-a-tool-passed-by-reference-run) |
| Program you provide | `CALL EXTLOG('HELLO',R[5:nBack]) ;`, then `R[5:nBack]=R[7:value]`; the program without a motion group (`DEFAULT_GROUP = *,*,*,*,*`) | run, [35](validation_details.md#35-programs-the-integrator-provides-run) |
| Function you provide | `CALL XFRGAP(99,98,2)`, `R[5]=R[2]`; `CALL XFRFIT(91,90,R[3],92)`, `UFRAME[2]=PR[92]` | run, [42](validation_details.md#42-functions-the-integrator-provides-run) |
| FUNC of the backup | `CALL GAP(R[1:r],5)` just before the line that reads `R[5]` (a robtarget: `PR[k]`) | run, [44](validation_details.md#44-funcs-of-the-backup-as-tp-programs-run) |
| FUNC giving a text | `CALL F(SR[a],5,1,'0',k)`, then `SR[k]`; in it `SR[AR[3]]=SR[9]`, `SR[AR[5]]=AR[1]` | run, [55](validation_details.md#55-funcs-giving-a-text-as-tp-programs-run) |

- `MESSAGE` cannot show a text argument: it takes fixed text only.
- **Registers indexed by an argument** load and run in a program you provide: `R[1]=AR[1]+AR[2]`,
  `R[AR[3]]=PR[AR[2],1]-PR[AR[1],1]`, `PR[AR[3]]=PR[AR[1]]`, `PR[AR[3],1]=PR[AR[1],1]+PR[AR[2],1]`,
  `PR[AR[4],3]=PR[AR[4],3]+AR[3]`. A point known at conversion time is put in its register first (`PR[90]=P[1]`). A `pos`
  result is written component by component in a register holding joints (`PR[k]=JPOS` first) and read back exactly.
- **In a FUNC's program**: `R[AR[2]]=R[1]-1` then `END` inside an `IF`, a bool as `R[AR[2]]=1` or `0`, `PR[AR[3]]=PR[k]`. The
  caller may have the `CALL` inside an `ELSE` or after a `WHILE`'s label, and test `F[n]=(R[k]=1)`.

## Errors and messages

| What | Form | Source |
|---|---|---|
| Operator message | `MESSAGE[Cell ready]`, `MESSAGE[Limit 250]` | loaded |
| User alarm | `UALM[1]` | run |
| Error the program raises | `R[e:Raised]=10000` then `END`; after the `CALL`, `IF R[e:Raised]=0,JMP LBL[a]`, `R[en:ErrNo]=R[e:Raised]`, `R[e:Raised]=0`, `SELECT R[en]=10000,JMP LBL[b]` | run, [45](validation_details.md#45-errors-the-program-raises-itself-run) |
| `RETRY` past its count, end of a handler | `IF R[c]<=4,JMP LBL[r]`, then `ABORT` | run, [45](validation_details.md#45-errors-the-program-raises-itself-run) |

- **`MESSAGE` shows 24 characters**: longer texts are accepted and **silently cut by the controller** (24, 25, 32 and 40 tried).
- **`UALM[1]`** pauses the program with the default severity (`$UALRM_SEV[n]` 6, STOP.L; INTP-213). There are 10 user alarms by
  default; their texts and severities are set on the robot.

## Condition monitors

What interrupts become. All run ([20](validation_details.md#20-interrupts-run)) unless said otherwise.

- **Armed and disarmed** by `MONITOR ISTOP ;` and `MONITOR END ISTOP ;` (ending one not armed, or twice, is no error).
- **In the condition program**, `WHEN DI[1]=ON+,CALL TSTOP ;`. Loaded: `DI` / `DO` `=ON` / `=OFF`, the edges `=ON+` / `=OFF-`,
  `R[1]>=2`, `R[1]<>R[2]`, `GI[1]=3`, `AI[1]>2.5`, `CALL T(3)`.
- **It fires once**, then is disarmed with all its `WHEN` lines. Armed on a level (`=ON`) and armed again while it holds, it
  fires again at once. On an edge, it fires once per edge, and not for a signal already set when armed.
- **The program stops while the called program runs; the move under way goes on** (a joint move of 3.762 s, 3.761 s without).
  It stays active in the programs called.
- **It is checked periodically**: an edge within 0.05 s of `MONITOR`, or a pulse of no width, is missed; one of 0.02 s is seen.
- **The program it calls is a task of its own.** One with a motion group fails while the interrupted program holds it
  (**INTP-222**, PROG-040 Already locked by other task). Without one (`DEFAULT_GROUP = *,*,*,*,*`) it runs, and so does a
  program it calls without one.

## KAREL programs

With `--karel`, the `.LS` call CrossArm's own KAREL programs ([what each does](karel.md)). Each was compiled by FANUC ktrans for
the controller's software version, loaded and run on ROBOGUIDE with the KAREL option.

| Program | Form | Source |
|---|---|---|
| Poses | `CALL CA_POSEMULT(81,82,83)`, `CALL CA_RELTOOL(98,94,0,0,(-30),0,0,(-90))` | run, [37](validation_details.md#37-karel-programs-called-from-tp-run) |
| Text files | `CALL CA_FILE(2,2,1,'n0 ',R[3])`: on `UD1:`, the bytes RAPID writes | run, [39](validation_details.md#39-text-files-run) |
| `StopMove` / `StartMove` | in the program moving the robot `CALL CA_STOPMOVE(1,0)` / `(0,0)`; in a `TRAP` `(1,1)` / `(0,1)` | run, [50](validation_details.md#50-stopmove-and-startmove-run) |
| `ExitCycle` | `CALL CA_EXITCYCLE(1)`: the program holding the robot runs again from line 1, the line after the `CALL` never runs | run, [52](validation_details.md#52-exitcycle-run) |
| `TPWrite` of a value | `CALL CA_TPWRITE(1,10,'Parts: ',R[5])` | run, [56](validation_details.md#56-tpwrite-showing-a-value-run) |

- **Arguments.** A whole constant arrives as an integer (the number of a register to work on), `R[i]` as its value, a text,
  `SR[n]` or `AR[n]` as a text. 10 arguments pass.
- **A wrong argument** posts the controller's alarm (VARS-024, ROUT-032, ROUT-035, ROUT-038, ROUT-042, ROUT-043, INTP-325,
  INTP-328, FILE-008) and aborts on the `CALL`.
- **Load the `.pc` first.** One compiled for an older software version than the controller's is refused.
- **`CA_STOPMOVE`** uses KAREL `STOP` / `RESUME`, or pauses and continues the task holding the robot from a `TRAP`, whose
  program has `PAUSE_REQUEST = 2;` in its `/ATTR` (with 1 or 4 it would be paused with the task). `F[n]=(ON)`, `F[n]=(DI[k])`
  and `IF (F[n]=OFF),JMP LBL[x]` load and run there.
- **`CA_TPWRITE(op,format,parts...)`**: `op` 1 a whole line, 2 its start, 3 more of it, 4 its end (a line of more parts than one
  `CALL` takes). `format` 0 to 9 decimals as `NumToStr`, 10 as `\Num`, 11 as `\Bool`. Parts are texts, `R[n]`, `SR[n]`, `AR[n]`;
  a negative constant is worked out in a register first. 40 characters of a line are shown (nothing wraps), the last 9 lines
  kept, `MESSAGE` lines among them. The 25 lines tried are as RAPID writes them; the screen itself was looked at once, on the
  virtual pendant.

## Binary .TP and touched-up programs

**Binary `.TP`** (`--tp`). FANUC MakeTP loads the `.LS` into the virtual controller of a ROBOGUIDE robot and saves the program it
compiles. The `.TP` load and run, giving the values RAPID computes, and FANUC PrintTP decodes them back to the `/MN` and `/POS`
lines of their `.LS` ([33](validation_details.md#33-binary-tp-programs-made-by-maketp-run)). MakeTP accepted every `.LS` of the
local test corpus. A `.TP` is made for the software version of that robot; loading it on an older one is not measured.

**Touched-up programs** (`--keep-taught`) are read as the controller exports them: a `.LS` (`-.000` and `.000` for a value that
rounds to zero, the date of the touch-up in the header) or a `.TP` decoded by PrintTP, which gives the same `/POS`. A point
touched up is recorded in the frames of its `P[n]` ([36](validation_details.md#36-converting-again-the-touch-ups-kept-run)). In a
cell open in ROBOGUIDE, PrintTP deletes the program of the same name.

## Known limits

- **`CONFIG`** is worked out from ABB `confdata` with conventions **measured** on both controllers, on the same 16 joint sets
  (IRB 6700-140/2.85 in RobotStudio, M-20iD/25 in ROBOGUIDE;
  [3](validation_details.md#3-arm-configuration-measured-on-both-controllers)).
  - FANUC J4, J5, J6 turn opposite to ABB, FANUC J3 is absolute (J2/J3 coupling), and the flange frames differ by 180° about z.
  - `U/D` and `T/B` are the same geometric criteria on both brands: wrist centre past the shoulder–elbow line, and wrist centre
    behind axis 1. A sweep of J3 shows the ABB bit flips exactly at the IRB 6700's elbow singularity (J3 = −81.83°).
  - **A different robot model may need another posture to reach a point.**
  - **The J6 turn number depends on the pin hole the tool is fitted by** (`tool_pin`,
    [the tool on the flange](guide.md#the-tool-on-the-flange)).
  - `"config_mapping": false` in the mapping file falls back to `'N U T, 0, 0, 0'`.
- **Joint targets** (`MoveAbsJ`) are converted for the same posture: `(J1, J2, -(J2+J3), -J4, -J5, 180-J6)`, or `-J6` with
  `"tool_pin": "+x"`. J2's direction was confirmed by fitting the arm geometry on the measured positions: the fit is exact and
  recovers the M-20iD/25 link lengths. **On another robot model the TCP lands elsewhere: check joint limits and clearances.**
  `"joint_mapping": false` copies the values as they are.
