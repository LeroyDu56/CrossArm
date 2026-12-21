# Sending a problem without sending your backup

Something converts wrongly, or stays TODO, and you want CrossArm to handle it? Two commands describe your backup without
giving it away:

| | Diagnostic report | Anonymized copy |
|---|---|---|
| Command | `crossarm diagnose BACKUP` | `crossarm anonymize BACKUP` |
| What it gives | counts only: what CrossArm understood and converted | a backup that converts the same, every name and text replaced |
| Use it | first | when the counts are not enough to see the problem |
| Holds | no name, comment, text, number or path of the backup | none of its names, texts or comments; most numbers are kept, positions are moved |

**Nothing is sent anywhere.** CrossArm has no network code of its own (a test checks its modules; for the window, see
[does my backup leave my computer?](guide.md#does-my-backup-leave-my-computer)). You read the
files and decide whether to send them.

- [Sending them](#sending-a-report-or-an-anonymized-backup)
- [The diagnostic report](#the-diagnostic-report-crossarm-diagnose): [what it holds](#the-rule-an-allow-list),
  [an example](#example), [how its rows add up](#how-the-rows-add-up), [schema](#schema)
- [The anonymized copy](#the-anonymized-copy-crossarm-anonymize)

## Sending a report or an anonymized backup

**In the window**, **Create diagnostic report** writes the two files with the window's choices and shows `crossarm_diag.md` as it
is written. Then:

- **Open a GitHub issue** opens the
  [diagnostic report form](https://github.com/LeroyDu56/CrossArm/issues/new?template=diagnostic_report.yml) in your browser.
  The address carries no data: you attach `crossarm_diag.md` and `crossarm_diag.json` there yourself.
- **Open folder** opens the folder holding the two files.
- **Anonymized copy...** runs `crossarm anonymize` on the same input, next to it.

**From a prompt**, run the command and attach the files to the same form.

**An anonymized backup you would rather not publish**: e-mail it to **enzoleroy56@gmail.com**. **Never attach a backup that is not
anonymized.**

**A RAPID construction converted wrongly**: the
[conversion bug form](https://github.com/LeroyDu56/CrossArm/issues/new?template=conversion_bug.yml), with a few lines of RAPID
rewritten so they hold nothing of your cell.

**The first 10 users who send a diagnostic report (or an anonymized backup) made from a real backup get a free one-year commercial licence, at the author's discretion: one per company, sent by e-mail.**

## The diagnostic report (crossarm diagnose)

```
crossarm diagnose BACKUP|FILES [-o OUTDIR] [--map mapping.json] [--eio EIO.cfg] [--fanuc TARGET] [--karel]
```

It converts the backup as `crossarm convert` does, in a temporary folder deleted afterwards, and writes two files in
`crossarm_diag_<name>` next to the input (the name is only in the folder's path on your computer, never in the files):

- `crossarm_diag.md`: the page to read. It is made from the JSON alone, so it shows exactly what you would send.
- `crossarm_diag.json`: the same, for the author's tools.

Exit codes: 0 the report is written (syntax errors and CrossArm errors are counted in it); 2 the input cannot be read (missing,
empty, not RAPID, damaged zip) or the mapping file is invalid; 3 a CrossArm internal error outside the conversion (details in
`crossarm_error.txt`).

### The rule: an allow-list

The report holds what the list below names, and nothing else. Everything is counted. The only words in clear are RAPID's own
vocabulary (public, from ABB's manuals), ABB option names and CrossArm's own.

| Section | What it holds |
|---|---|
| `crossarm`, `environment` | CrossArm version, operating system and release, Python version, whether `CrossArm.exe` ran, the day (never the time) |
| `input` | backup or files; counts of tasks, modules, PROC / FUNC / TRAP, lines, files not read, syntax errors; which options were given, as yes / no |
| `system` | RobotWare version, ABB options with their code (`616-1 PC Interface`), robot models (`IRB 1600-10/1.45`) |
| `conversion` | programs, TODO and warnings, by cause; instructions and the share converted, overall and by area; the decision and its blocking causes; the same per task, named `task_1`, `task_2`... |
| `instructions`, `functions` | how often each RAPID instruction and function is used (`MOVEL`, `OFFS`), and what became of it |
| `user_calls` | calls of the backup's own routines, never by name: `user_proc(num,robtarget,\switch)`, `user_func(num)->bool`, `missing_proc/2` |
| `data_types`, `records`, `aliases` | declarations by type and storage; the backup's records as `record_1`, `record_2`... with the types of their fields |
| `control` | `IF`, `FOR`, `WHILE`, `TEST`, `GOTO`, handlers... and the deepest nesting |
| `signals` | signals by type (DI, DO, GI, GO, AI, AO) and the sections of `EIO.cfg` with their record counts |
| `internal_errors` | CrossArm bugs met: where in CrossArm, and the RAPID around as word categories (`<IDENT>`, `<NUM>`, `<STR>`) |

Details that matter if you check it closely:

- **`system`** is read from `BACKINFO/backinfo.txt` and `system.xml`. Anything else in those files (system name, serial number,
  paths, an option without its ABB code) is only counted, in `other_product_lines`.
- **A cause** outside the fixed list of the report is `other (cause not listed)`. A task's name is never written.
- **`user_calls`**: parameters are reduced to their types. For a routine the backup does not hold, only the number of arguments.
- **A type** that is neither RAPID's nor a record is `user_type`. ALIAS types are only counted.
- **`signals`**: never a signal, device or network name, label or address. The bus and device kinds are as ABB names them
  (`DEVICENET_DEVICE: 2`).
- **`internal_errors`**: the exception's type, where in CrossArm (`convert/translate.py:2400:stmt`), the stage (`statement` left
  TODO, `module` left out, `file` not read, `run` conversion stopped) and how many places. RAPID's reserved words, instructions,
  functions, types and punctuation are as written. Never the exception's message, which may quote the RAPID.

**Checked by a test.** `tests/test_diagnose_privacy.py` makes the report of every input at hand (the test fixtures, and the
author's local test corpus) and collects from each input every identifier, string, comment word, number of two digits or more,
file, folder, task, signal and device name. None may appear in the report, compared word by word (RAPID's and CrossArm's own
vocabulary excepted). The numbers of the report are counts: they can equal a number of the backup by chance, so the test checks
numbers in the report's text, not in its counts.

### Example

From the report of the test fixture `tests/fixtures/rapid/pick_and_place.mod` (shortened: the real one has every table in full):

```
# CrossArm diagnostic report

Counts only: no name, comment, text, number or path of the backup is in this report or in crossarm_diag.json.

- Schema version: 4
- CrossArm 1.17.0, Python 3.14.11, Windows 11, 2026-12-21
- Input: files, 1 task(s), 1 program module(s), 0 system module(s), 76 lines
- Routines: 3 PROC, 1 FUNC, 0 TRAP
- Files not read: 0, syntax errors: 0
- Options: map no, eio no, fanuc no, karel no

## Conversion

- Programs: 3, TODO: 3, warnings: 5
- Instructions: 27, converted: 85.1 %
- TODO on an instruction: 3, not on an instruction: 0
- Instructions in no program: FUNC never called 1
- Verdict: workable, blocking causes: none

### TODO by cause

| Cause | TODO |
|---|---|
| RAPID error handler | 1 |
| RAPID goto | 1 |
| RAPID label | 1 |

## RAPID instructions

| Name | Uses | Converted | Partial | TODO | Inside TODO | Not converted | Why not converted |
|---|---|---|---|---|---|---|---|
| assignment | 4 | 4 | 0 | 0 | 0 | 0 | - |
| MOVEJ | 3 | 2 | 1 | 0 | 0 | 0 | - |
| MOVEL | 3 | 3 | 0 | 0 | 0 | 0 | - |
| ERROR_HANDLER | 1 | 0 | 0 | 1 | 0 | 0 | - |
| RETURN | 1 | 0 | 0 | 0 | 0 | 1 | FUNC never called 1 |
...

## Calls of the backup's routines (by parameter types)

| Name | Uses | Converted | Partial | TODO | Inside TODO | Not converted | Why not converted |
|---|---|---|---|---|---|---|---|
| user_proc() | 2 | 1 | 1 | 0 | 0 | 0 | - |

## Records

| Record | Field types |
|---|---|
| record_1 | num, string |
...
```

### How the rows add up

Each row of `instructions`, `functions` and `user_calls` counts every use in the task's modules:

    occurrences = converted + partial + todo + inside_todo + not_converted

- **`partial`**: converted, with a warning on its line.
- **`todo`**: the statement carrying a TODO itself, counted once. An `IF`, `WHILE` or `TEST` whose condition alone is left to you
  is the TODO; its blocks are counted as they were converted. These rows add up to `conversion.todo_on_instructions`;
  `conversion.todo_not_on_an_instruction` is the rest of the report's TODO.
- **`inside_todo`**: inside a statement left TODO as a whole. A function is counted with its statement, so its own `todo` is always 0.
- **`not_converted`**: in code no program is written from. `not_converted_by` says why:

| Reason | Meaning |
|---|---|
| `system module` | a routine of a system module no program calls, converted only on request |
| `routine left out` | a TRAP no interrupt connects, parameters not converted, a second routine of the same name |
| `wraps one move` | its calls are written as its move |
| `FUNC computed at conversion` | every call of it in the code converted is converted, its value worked out |
| `FUNC inlined` | its body copied into its calls, or a bool FUNC written as its test in the conditions calling it |
| `FUNC left TODO at its calls` | a call of it in the code converted is left TODO |
| `FUNC never called` | no call of it in the code converted |
| `provided by the integrator` | named in `external_routines` |
| `conversion did not complete` | the conversion stopped |
| `other` | none expected: the tests check no input at hand has any |

A call made by a FUNC with no program counts as that FUNC's own calls do.

### Schema

`schema_version` is 4, since CrossArm 1.14.0. A later version adds keys and never removes one, so a tool reading an earlier version
reads a later one as is.

| Version | What it added |
|---|---|
| 4 | to `conversion` and to each task: `blocking_causes`, `causes_to_workable`, `instructions_to_workable` (0 when 85 % are converted), `verdict_with_karel` (null when it does not differ), `loaded_modules_missing` (module files `Load` / `StartLoad` name that the input does not hold), `loaded_modules_named_at_run_time`; to `conversion`: `verdict`, every task counted together. Counts and fixed names only, never a module's name or path |
| 3 | the four `FUNC ...` reasons, in place of `FUNC computed or inlined` |
| 2 | `inside_todo`, `not_converted`, `not_converted_by`, `todo_on_instructions`, `todo_not_on_an_instruction`. The rows add up since then: in version 1, `todo` also counted the statements inside one left TODO, the functions it calls and the routines left out |

## The anonymized copy (crossarm anonymize)

```
crossarm anonymize BACKUP|FILES [-o FILE.zip] [--seed N] [--keep-geometry] [--scramble-tools]
                   [--write-mapping FILE] [--eio EIO.cfg]
```

It writes `crossarm_anonymized.zip` next to the input (`_2`, `_3`... when it exists: the input's name is not in it). Read
`anonymize_report.md` in the zip before sending it.

| In the backup | In the copy |
|---|---|
| Files | only what CrossArm reads: the RAPID modules, `EIO.cfg` and `backinfo.txt` cut down |
| Names | all renamed, the same way everywhere: `MOD_1`, `PROC_12`, `TOOL_3`, `PT_17`, `DO_5`... |
| Comments | removed |
| Texts | replaced by a code of the same length (`"SA_______"`) |
| Positions | each declared robtarget and user frame moved by a random offset; orientations kept |
| Tool frames | kept, unless `--scramble-tools` |
| **Every other number** | **kept** (speeds, zones, offsets, counters): the conversion depends on them |

**Limits**

- **Joint positions (`jointtarget`, `MoveAbsJ`) are not moved** while the robtargets are. The conversion stays equivalent, but the
  copy cannot be used to check paths in ROBOGUIDE unless it is made with `--keep-geometry`.
- **Positions written in an instruction rather than declared are kept as they are** (`p := [[...], ...]`), and so is a pose at
  0,0,0.
- **Not handled**: a routine name built at run time from several texts joined (`"Sta" + "tion_"`).
- A text with no letter and at most one digit (`","`, `" "`, `"1"`) is kept.

**Options**

- `--keep-geometry`: the positions are not moved.
- `--seed N`: the offsets are random; a seed makes them repeatable (the same input and seed give the same bytes). It is never
  written in the zip.
- `--write-mapping FILE`: also writes the table of correspondence (original names and texts, the new ones, the offsets) outside
  the zip. **It reverses the anonymization: keep it and never send it.**

Exit codes: 0 the zip is written (a RAPID file CrossArm failed to anonymize is left out of it, and said so); 2 the input cannot be
read; 3 a CrossArm internal error (details in `crossarm_error.txt`).

**In detail**

- **Files.** A backup keeps its `RAPID/TASKn/PROGMOD|SYSMOD` layout, each file named after its module's new name. `SYSPAR/EIO.cfg`
  is reduced to each signal's name, type and device and to each section's records (renamed: no label, address or device map).
  `BACKINFO/backinfo.txt` is reduced to the task names (renamed), the RobotWare version, the ABB options with their code and the
  robot models. HOME, License, `system.xml`, the `.bin` files, dates, paths, the system's name and serial number are left out. The
  zip's entries have a fixed date.
- **Names.** A name keeps what a rule of CrossArm reads in it: a signal name starting with di / do keeps that start, an `ERR_` name
  keeps `ERR_`, and routines whose FANUC program names clash once shortened still clash. A name the backup uses without declaring
  it becomes `EXT_3`. Never renamed: RAPID's reserved words, its own instructions, functions, data types, predefined data (`tool0`,
  `wobj0`, `v1000`, `z50`, `fine`...), constants and error numbers, the components of its data types (`.trans`, `.uframe`) and the
  optional arguments of its own instructions (`\WObj`, `\Conc`).
- **Comments.** One holding semicolons keeps them alone (`!;;`): the coverage counts an error handler's instructions by its
  semicolons.
- **Texts** keep their apostrophes and semicolons, and whether they have a character TP texts do not have. A text equal to a name of
  the backup becomes that name's new name. A text starting the names of routines called by a name built at run time
  (`CallByVar "Station_", n`, `%"Station_" + NumToStr(n, 0)%`) is renamed with those routines.
- **Positions.** The offset is the same for every point of a frame: the work object its moves name, `wobj0` otherwise. Each work
  object's user frame moves by the offset of `wobj0`.

**Checked by a test.** `tests/test_anonymize.py` anonymizes every input at hand (the test fixtures, a module of tricky cases, and
the author's local test corpus). It checks that the copy converts the same (the diagnostic reports of the original and of the copy
are equal, with as many points) and that nothing of the input is in the zip (identifiers, strings, comment words, numbers in texts
and comments, file and folder names; every robtarget coordinate moved).
