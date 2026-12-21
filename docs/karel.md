# KAREL programs (--karel)

Some RAPID does what TP has no instruction or arithmetic for. With `--karel` (off by default; also in the window),
CrossArm writes part of it as calls to its own small KAREL programs. The TP program stays the main program.

**Is it worth it for your backup?** Convert without it first: the report, the log and the window say how many TODO
`--karel` would convert, and the analysis gives the decision (ready, workable, not ready) it would lead to. Without the
option, the output is unchanged.

**What the robot needs**

- A real controller needs the **KAREL option (R632)** to load a `.pc`. ROBOGUIDE runs them.
- Load every `.pc` of the `KAREL` folder **before** the `.LS`. A `.LS` calling a program the robot does not have loads,
  but stops on the `CALL` when it runs (INTP-222).

## The programs

| Program | Does | Converts |
|---|---|---|
| `CA_POSEMULT` | the product of two poses in position registers | `PoseMult` |
| `CA_POSEINV` | the inverse of a pose | `PoseInv` |
| `CA_RELTOOL` | a displacement and turns in the tool frame of a pose | `RelTool` of a point whose orientation is known at run time only |
| `CA_DEFFRAME` | a frame from three points, with the origin `\Origin` asks for | `DefFrame` |
| `CA_FILE` | opens, writes and closes a text file | `Open` (`\Write`, `\Append`), `Write` (texts, `\Num`, `\NoNewLine`), `Close` |
| `CA_STOPMOVE` | stops and resumes the robot's motion | `StopMove`, `StartMove` |
| `CA_EXITCYCLE` | ends the program holding the robot and runs it again from its first line | `ExitCycle` |
| `CA_TPWRITE` | writes a line on the USER screen and brings that screen up | `TPWrite` of a value known at run time, or of a fixed text longer than `MESSAGE` takes |

## What they convert

**Poses and calibrated frames.** Poses the programs change while they run (`VAR` poses, points read with `CRobT`) are kept
in position registers, and `PoseMult` becomes `CALL CA_POSEMULT(81,82,83)`: the arguments are register numbers. A work
object's `uframe` or a tool's `tframe` computed from them is loaded where the RAPID sets it (`UFRAME[1]=PR[96]`,
`UTOOL[2]=PR[96]`) and read back where the programs use it (`PR[91]=UTOOL[2]`). This also covers:

- a work object written part by part or copied whose `oframe` is not the identity;
- a [FUNC copied into its calls](conversion.md#frames-and-points-the-programs-compute) that turns a frame whose
  orientation is known at run time only;
- a pose set in the branches of an `IF` or a `TEST`, and the frames computed from it
  ([measured](validation_details.md#53-a-frame-from-a-pose-chosen-in-the-branches-of-an-if-run)).

**Text files.** `Open "HOME:" \File:="log.txt", ioLog \Write;` becomes `CALL CA_FILE(1,1,1,'UD1:log.txt')`; a register
keeps the file's handle.

- The files of `HOME:` are written on the controller's `UD1:`, its USB memory stick.
- They hold the bytes RAPID writes: lines ended by CR LF, numbers with six significant digits as `Write \Num`.
- **A file is closed when the TP program that opened it ends or is aborted**; RAPID keeps it open until it is closed.

**`StopMove`, `StartMove`, `ExitCycle`**, in the program and in a `TRAP`: how they behave, and where they differ from
RAPID, is in [stopping and starting the motion](conversion.md#stopping-and-starting-the-motion).

**`TPWrite` of a value.** `TPWrite "Parts: " \Num:=nParts;` becomes `CALL CA_TPWRITE(1,10,'Parts: ',R[5])`. The first
argument says which part of the line the `CALL` gives, the second how numbers are written: 0 to 9 decimals as `NumToStr`,
10 as `\Num`, 11 as `\Bool`. The USER screen shows 40 characters of a line and the last 9 lines, `MESSAGE` lines among
them ([measured](validation_details.md#56-tpwrite-showing-a-value-run)).

## The KAREL folder

The output gets a `KAREL` folder with `ca_lib.kl` and the `.kl` source of each program called. When FANUC **ktrans** is
found (installed with ROBOGUIDE or WinOLPC, or named by the environment variable `CROSSARM_KTRANS`), each is compiled to a
`.pc`. Without ktrans, the `.kl` come with the command to compile them.

**The software version matters.** A controller refuses a `.pc` made for an older software version than its own ("Program
version is too old"); ROBOGUIDE V10.10 ran those made for V10.13. CrossArm compiles for the version of the `--tp-robot`
robot, else for the newest version installed. The report gives the command to compile them again for another version.

A wrong argument (a register past the controller's, a position register never set or holding joints, a file not open, a
file in a sub-folder) posts the controller's alarm and aborts the program on the `CALL`.

The report says what was used: a line of the analysis (which programs, called from where, how many times), an action "Load
the KAREL programs", a "KAREL programs" section and a checklist group.

## What stays TODO with --karel

- **Sockets.** KAREL socket messaging needs client tags configured on the robot, which CrossArm does not set up: a RAPID
  program choosing its host and port as it runs has no equivalent there. A socket routine can be a [program you
  provide](mapping_file.md#programs-you-provide).
- Reading files (`ReadNum`, `ReadStr`), `WriteStr`, `Write` of a bool or a pose, texts with control characters, the
  `ERROR` handlers of file routines.
- `PoseVect` of poses known at run time only.

A routine named in `external_routines` is never converted by KAREL.

Each program was measured on ROBOGUIDE: [calls](validation_details.md#37-karel-programs-called-from-tp-run),
[poses and frames](validation_details.md#38-poses-and-frames-computed-at-run-time-run),
[text files](validation_details.md#39-text-files-run).
