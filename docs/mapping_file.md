# The mapping file (crossarm_mapping.json)

CrossArm gives registers, I/O, frames and programs their numbers and names automatically, in order of first use. That
almost never matches your cell. So **every conversion writes the numbering it used** in `crossarm_mapping.json`, next to
the report. Change the numbers you need, then convert again with the file:

```bash
crossarm convert backup/                                  # writes crossarm_mapping.json
crossarm convert backup/ --map crossarm_<name>/T_ROB1/crossarm_mapping.json
```

**Keep the file of a conversion whose programs are on the robot, and give it back to the next one.** Given back, a later
1.x version gives the same numbers. Without it, automatic numbers can shift from one version to the next, as more RAPID
is converted.

- Names match the RAPID data, upper or lower case alike.
- Keys starting with `_` are notes: they are ignored.
- The file CrossArm writes names every number it gave. You can also write one from scratch, with only the keys you care
  about.
- **A backup of several robot tasks** gives one file per task, in the task's folder. `"task"` says which task it was
  written for: given back to the whole backup, its `programs` name that task's programs only. Registers, I/O and frames
  are named by their data and apply to every task. A file without `"task"` is recognised by its folder or by the routines
  it names; otherwise the report warns and asks for it.

## Example

```json
{
  "registers": {"nCycles": 10},
  "flags": {"bPartPresent": 5},
  "digital_outputs": {"DO_GripperClose": 3},
  "digital_inputs": {"DI_PartReady": 7},
  "group_outputs": {"goStatus": 1},
  "analog_outputs": {"aoGlueFlow": 1},
  "analog_scales": {"aoGlueFlow": 409.5},
  "timers": {"ckCycle": 1},
  "uframes": {"wobjFixture": 2},
  "utools": {"tGripper": 1},
  "payloads": {"tGripper+lBox": 9},
  "string_registers": {"sState": 3, "CROSSARM.TEXT": 25},
  "point_registers": {"PickAt.pPick": 90},
  "point_arrays": {"pSlot": 80},
  "number_arrays": {"nTorque": 190},
  "flag_arrays": {"bSlotFull": 1001},
  "frame_registers": {"10,-5,215,0,0,25": 95},
  "programs": {"PickPart": "PICKPART", "CROSSARM.TEXT": "CA_TEXT"},
  "limits": {"UFRAME": 9, "UTOOL": 10, "TIMER": 10, "R": 200, "PR": 100, "F": 1024, "SR": 25},
  "reserved": {"DO": [1, 2, 3], "UTOOL": [1]},
  "move_routines": {"MoveL_Side": true},
  "external_routines": {"WriteLog": {"program": "WRITE_LOG"}},
  "tool_pin": "-x",
  "tpwrite_values": "text",
  "program_name_max_length": 36
}
```

## Numbers of your cell

| Key | Gives | Named by |
|---|---|---|
| `registers`, `flags` | `R[n]`, `F[n]` | the `num` or `bool` |
| `digital_outputs`, `digital_inputs`, `group_outputs`, `group_inputs`, `analog_outputs` | `DO`, `DI`, `GO`, `GI`, `AO` | the signal |
| `timers` | `TIMER[n]` | the RAPID clock |
| `uframes`, `utools` | `UFRAME`, `UTOOL` | the work object or tool |
| `payloads` | the payload schedule of a tool holding a part | `tool+load` |
| `string_registers` | `SR[n]` | the string |
| `programs` | the TP name of a program | the routine; for an interrupt's condition program, the interrupt (its relay: `iStop.relay`) |

- **Data of a routine** is named after it: `MAIN.i` for a `FOR` counter or the copy of a parameter, `MAIN.nCount` for data
  with the name of module data, `Routine.name` for a string.
- **A field of a record** is named by its path: `"rCell.state": 12`; for a routine's own record, `"COUNT.t.n": 3`. A field
  the file does not name is numbered after every number it pins.
- **A stationary tool** used with a work object the robot holds is listed under `uframes`, and that work object under
  `utools`, as the Remote TCP selects them. A file written by 1.12 that numbered them the other way keeps those numbers
  reserved, unused.
- **`programs`**: without it, a program whose name the FANUC robot already has takes a suffix (`PICK_2`). Given back, the
  file keeps the names it gives, even when the robot has a program of that name by then (the report says so): the
  programs already loaded call those names.
- **Files written by 1.0 to 1.2** name a counter by its RAPID name alone (`i`); that still pins the first register of the
  name. Files written up to 1.9 name routine data by its RAPID name, which pins the module data.

## Data kept in registers

| Key | Gives |
|---|---|
| `point_registers` | the position register a point or pose parameter is passed in (`Routine.parameter`) |
| `point_arrays`, `number_arrays`, `flag_arrays` | the **first** position register, register or flag of an array: the elements follow |
| `frame_registers` | the position register that keeps a [frame the programs compute](conversion.md#frames-and-points-the-programs-compute), named by its value X, Y, Z, W, P, R as the report writes it |

**Registers CrossArm uses itself** have names starting with `CROSSARM.` Pin them to numbers your cell keeps free:

| Name | Table | Used for |
|---|---|---|
| `CROSSARM.CONDITION.<ROUTINE>.L<line>` | `flags` (`registers` for a `TEST` or a `FOR` bound) | a [condition left to you](conversion.md#conditions-left-to-you) |
| `CROSSARM.FOR.<ROUTINE>.L<line>.FROM` / `.TO` | `registers` | a `FOR` bound worked out before the loop |
| `CROSSARM.CALC<n>`, `CROSSARM.TESTVALUE`, `CROSSARM.NUMBERINDEX`, `CROSSARM.POINTINDEX`, `CROSSARM.WAITCLOCK` | `registers` | calculations, copies and indexes |
| `CROSSARM.RAISED`, `CROSSARM.ERRNO`, `CROSSARM.RETRY.<routine>` | `registers` | the [errors](conversion.md#errors) the program raises |
| `CROSSARM.TEXT`, `CROSSARM.TEXT2`, `CROSSARM.TRAPTEXT`, `CROSSARM.TRAPTEXT2` | `string_registers`, taken from the top | scratch texts, the last two for what a `TRAP` runs |
| `CROSSARM.POINT` | `point_registers` | the point a routine offsets |
| `CROSSARM.STANDSTILL` | `point_registers` | the zero incremental move of `WaitRob \InPos` |
| `CROSSARM.STOPPED`, `CROSSARM.STOPMOVE.<INTERRUPT>` | `flags` | with `--karel`: the robot stopped by a `TRAP`, and the input a stopping `TRAP` waits for as last read |
| `<PROGRAM>.<FUNC>.result` | `registers`, `point_registers` or `string_registers` | the result of a FUNC, for that calling program |

A register that only the statements converted with texts use is numbered from the top down (`R[200]`...).

## The controller

- **`limits`** is what your controller holds. The defaults, in the example above, are those of a standard controller.
  Options raise several of them: check yours. The report flags any resource the conversion takes past its limit.
- **A frame number past `limits.UTOOL` or `limits.UFRAME`** is a frame kept in a position register, loaded into a reserved
  number before each use. If your controller holds more frames (raised at a Controlled Start, `$SCR.$MAXNUMUTOOL`,
  `$SCR.$MAXNUMUFRAM`), write that number and every frame is selected directly. Versions 1.0.0 to 1.7.0 selected such a
  frame by its number when the file was given back (`UTOOL_NUM=11`, which the controller refuses): convert again with the
  same file.
- **`reserved`** lists numbers already in use, when you know them but have no backup of the robot to give.
- **`program_name_max_length`** is 36 by default; older controllers take 8.

## Choices

| Key | Value |
|---|---|
| `analog_scales` | per analog output, the FANUC counts for one unit of the RAPID value |
| `move_routines` | `true` converts the calls of one of your move routines as the plain move |
| `external_routines` | the [programs you provide](#programs-you-provide) |
| `tool_pin` | `"-x"` (default) or `"+x"`: [the tool on the flange](guide.md#the-tool-on-the-flange) |
| `tpwrite_values` | `"text"` (default) shows a `TPWrite` without its run-time value; `"todo"` keeps a TODO |
| `joint_speed_ref_mm_s`, `zone_mapping`, `cnt_per_mm`, `motion_profile` | [speeds and zones](guide.md#speeds-and-zones) |
| `config_mapping`, `default_config` | `false` writes `default_config` (`'N U T, 0, 0, 0'`) instead of the `CONFIG` converted from `confdata` |
| `joint_mapping` | `false` copies joint values as they are |

- **`analog_scales`.** A FANUC `AO` takes the module's counts (0-4095 for 0-10 V on many modules: see its manual), RAPID a
  logical value. With 409.5, `SetAO aoGlueFlow,4.5` is `AO[1]=1843`. The file CrossArm writes lists each analog output
  with `null`: until a number replaces it, `SetAO` on that signal stays TODO.
- **`move_routines`.** A routine that makes one `MoveL` with the point, speed, zone and tool it is given, and does
  something else too (choosing a station, for example). Converting its calls as the plain move leaves that out, so it is
  your decision. The file lists these routines set to `false`, and the report says what each does besides the move. The
  window offers the same choice in the result.

## Programs you provide

Some routines CrossArm cannot write: one that no module of the backup declares, or one that uses files, sockets or byte
buffers. Write it yourself on the FANUC side, in TP or KAREL, and name it:

```json
{
  "external_routines": {
    "WriteLog": {"program": "WRITE_LOG"},
    "GetPart": {"program": "GET_PART", "arguments": ["num", "string", "INOUT num"]}
  }
}
```

Each call becomes `CALL WRITE_LOG(args)`, and the routine is not written. **The report has a "Programs to provide"
section**, and the checklist a group of the same name: for each program, its arguments in order (`AR[1]`, `AR[2]`...) with
their RAPID types, and the register to write before it ends when RAPID reads a number back.

- **Every conversion lists the candidates** in its mapping file, with `"program": null` and a `_why`. Nothing changes until
  a program name replaces `null`.
- **`arguments`** is for a routine the backup does not declare. Without it, the types are taken from the calls. Types:
  `num`, `bool`, `string`; `INOUT num` for a number RAPID reads back; `robtarget`, `pos` and `pose`, passed by the number of
  the position register they are in; `null` when not known.
- Arguments are passed as to the routines CrossArm converts: numbers, registers, texts up to 38 characters, 1 or 0 for a
  switch, a frame by its number.
- **What TP cannot pass stays TODO**, with why: a speed or a zone, a record, an array, data passed by reference other than
  a `num`.
- The name is a letter, then letters, digits and `_`, up to `program_name_max_length`. A name `programs` already gives is
  refused with a clear error.
- **A program missing from the robot does not stop the `.LS` from loading**: the program stops on that `CALL` when it runs
  (INTP-222).

**A function** works too. `x := F(args)` becomes `CALL PROG(args,k)`: the last argument is the number of the register your
program writes its result in, `R[AR[n]]` for a `num`, `PR[AR[n]]` for a `pose` or a `robtarget`, `PR[AR[n],1..3]` for a
`pos`. For a function the backup does not declare, `"returns"` gives its type:

```json
{
  "external_routines": {
    "FitRing": {"program": "FIT_RING", "arguments": ["robtarget", "robtarget", "num"], "returns": "pose"}
  }
}
```

Measured on ROBOGUIDE with [three provided programs](validation_details.md#35-programs-the-integrator-provides-run) and
[four provided functions](validation_details.md#42-functions-the-integrator-provides-run).
