# CrossArm user guide

CrossArm reads the backup of an ABB robot (RAPID) and writes the same programs for a FANUC robot (TP, `.LS` files), with
a report that says what was converted, what is left to do and who does it.

New to it? Read [quick start](#quick-start) and [what to expect](#what-to-expect), then follow
[your first cell in one day](first_cell.md). The rest of this page is there to look things up.

**On this page**

- [Quick start](#quick-start), [what to expect](#what-to-expect)
- [What goes in, what comes out](#input-what-crossarm-reads), [the window](#the-window), [the command
  line](#command-line)
- Everyday tasks: [converting again without losing the touch-ups](#converting-again-keeping-the-touch-ups),
  [comparing two conversions](#comparing-two-conversions-crossarm-diff),
  [a pack for the USB stick](#commissioning-pack---pack), [binary .TP programs](#binary-tp-programs),
  [KAREL programs](#karel-programs---karel), [several cells](#a-fleet-of-cells-kit-convert---kit-fleet),
  [sending a report](#diagnostic-report-and-anonymized-copy)
- [Reading the report](#reading-the-report)
- Settings: [your cell's numbers](#numbering-mapping-file-and-target-robot),
  [the FANUC robot in place](#the-fanuc-robot-in-place), [the tool on the flange](#the-tool-on-the-flange),
  [speeds and zones](#speeds-and-zones)
- [Questions](#faq), [roadmap](#roadmap)

**Other pages**

| Page | What it answers |
|---|---|
| [Your first cell in one day](first_cell.md) | the whole way, from the ABB backup to the programs run in ROBOGUIDE |
| [What is converted](conversion.md) | what does this RAPID become in TP? what stays TODO? |
| [The mapping file](mapping_file.md) | how do I use my cell's register, I/O and frame numbers? |
| [KAREL programs](karel.md) | what does `--karel` add, and what does the robot need? |
| [Migrating a fleet of cells](fleet.md) | how do I convert a library shared by several cells once? |
| [Diagnostic report](diagnostic.md) | how do I report a problem without sending my backup? |
| [Upgrading](upgrading.md) | what changes in my programs with a newer version? |
| [How CrossArm was validated](validation.md) | how was each figure measured? |

## Quick start

1. **Get it.** Download `CrossArm.exe` from the
   [latest release](https://github.com/LeroyDu56/CrossArm/releases/latest). It runs on Windows, with nothing to install.
   On first launch SmartScreen may ask: **More info → Run anyway**.
2. **Convert.** Choose the ABB backup (folder, `.zip` or RAPID modules) and, if you have it, the backup of the FANUC
   robot the programs will run on, then **Convert** ([the window](#the-window)). The same from a prompt:

   ```bash
   CrossArm.exe convert abb_backup.zip --fanuc fanuc_backup/
   ```

   Everything is written to a new `crossarm_<name>` folder next to the backup.
3. **Read the report**, `crossarm_report.html`. The line at the top gives the decision (ready, workable or not ready),
   then what to do first and who does it. Each `!TODO` gives its cause ([reading the report](#reading-the-report)).
4. **Commission.** Load the `.LS` programs in ROBOGUIDE or on the controller, run `SETUP_FRAMES` once, set the
   payloads, check reachability, work through every `!TODO` and touch up the points.
5. **Next time**, give back the edited `crossarm_mapping.json` to keep your numbers
   ([the mapping file](mapping_file.md)), and the robot's programs to keep the touch-ups
   ([converting again](#converting-again-keeping-the-touch-ups)).

Without a licence, every program starts with the remark `CrossArm EVALUATION copy`. CrossArm is free for evaluation and
other non-production use; production use needs a commercial licence: enzoleroy56@gmail.com
([how to get one](../LICENSING.md#from-evaluation-to-a-commercial-licence)).

## What to expect

**The output is a starting point for commissioning, not a program to run blind.** "Converted" means written in TP and
loaded by the controller without an error, not validated on a robot.

**How much is converted**, in share of RAPID instructions, without `--karel` and without programs you provide:

| Programs | Converted |
|---|---|
| Public open-source RAPID programs, of widely mixed quality | about 65 %, from about 15 % to all of them depending on the program |
| Our own test corpus, written for testing | 87 % to 93 % (higher because we wrote the programs) |

Programs built around files, sockets, operator dialogs or error handlers convert least
([why not 100 %](#why-not-100-)).

**The points are theoretical, to be touched up on the robot.** They are the ABB's, carried over exactly. But the FANUC
robot is not where the ABB was, its tool is on another flange, and the cell was never exact to the millimetre. Every
point is re-taught at commissioning, as on any robot swap. CrossArm aims for a program close enough to be touched up
rather than rewritten: **within 10 mm of the ABB's path**. Measured, it stays within 4 mm.

**Limits**

- **Reachability.** Another robot model may need another posture, or may not reach a point at all: check it in
  ROBOGUIDE.
- **The tool on the flange.** An ABB tool goes on a FANUC robot through an adapter plate, which decides which way round
  the tool sits. Check the `tool_pin` setting ([the tool on the flange](#the-tool-on-the-flange)).
- **Speeds and zones** are measured on three FANUC series: M-20iD (and ARC Mate 120iD), R-2000iC and R-1000iA. For
  another robot, CrossArm uses the M-20iD's and says so ([speeds and zones](#speeds-and-zones)).
- **Safety.** CrossArm converts no safety function: world zones are to be set up again in DCS and validated on the robot
  ([world zones and safety](conversion.md#world-zones-and-safety)).
- **Simulators only.** CrossArm was validated in RobotStudio and ROBOGUIDE, not on a physical robot
  ([validation](validation.md)).

## Input: what CrossArm reads

**The ABB side**: a RobotWare 6 or 7 backup (folder or `.zip`), or loose RAPID modules (`.mod`, `.modx`, `.sys`,
`.sysx`, `.prg`).

- Each robot task (`T_ROB1`, `T_ROB2`...) becomes a folder of programs of its own.
- All tasks run on one controller, so they share its registers, flags, I/O and program names. Two tasks never get the
  same number for different data, and a second `MAIN` is written `MAIN_2`.
- System modules are used as data, and `EIO.cfg` gives the I/O types. Licences, binaries and other files are ignored.
- Loose modules are one task. When modules of the same name come from several folders, each folder is converted as a
  task of its own, and the modules directly above go into each.
- When two modules of a task declare the same routine name (`LOCAL PROC`), the first is converted and the report says so
  for the other.

**The FANUC side**, optional but recommended: the backup of the robot the programs will run on (folder, `.zip` or `.LS`
files). See [the FANUC robot in place](#the-fanuc-robot-in-place).

**What comes out**, in a new `crossarm_<name>` folder next to the input (a previous one is never overwritten):

| File | What it is |
|---|---|
| `*.LS` | the programs, one per routine |
| `SETUP_FRAMES.LS` | run once on the robot, it sets every tool and user frame of the report |
| `crossarm_report.html`, `.md` | the report ([how to read it](#reading-the-report)) |
| `crossarm_report_summary.md` | the report on one page |
| `crossarm_mapping.json` | the numbering used, to edit and give back ([the mapping file](mapping_file.md)) |
| `crossarm_points.json` | every point written and the RAPID it came from: keep it, it saves the touch-ups when [converting again](#converting-again-keeping-the-touch-ups) |
| `crossarm_summary.json` | the report's figures for other tools and for the next conversion |
| `crossarm_log.txt` | the log |
| `TP`, `KAREL`, `PACK` folders | when asked for: [binary programs](#binary-tp-programs), [KAREL programs](#karel-programs---karel), [commissioning pack](#commissioning-pack---pack) |

A backup gives one folder per robot task (`T_ROB1`, `T_ROB2`...), each with its programs, its report and its mapping file.
Everything runs locally: no file leaves the computer.

## The window

The window has two sides. On the left, what you give and the **Convert** button; on the right, the input you selected, then
the result. Choose the ABB program, press **Convert**: everything else is optional.

**What you give.** Drop files or folders anywhere in the window, or choose them with the buttons. CrossArm says what it
found before anything is converted.

| On the left | What it is for |
|---|---|
| **ABB program** (required) | the backup folder, its `.zip`, or RAPID files. You see the robot tasks, the number of modules, and whether `EIO.cfg` gave the I/O types |
| **FANUC robot** (recommended) | the backup of the robot the programs will run on: its frames, registers, I/O and program names are left alone |
| **More options → Your numbering** | a `crossarm_mapping.json` from an earlier conversion, edited with your cell's numbers ([the mapping file](mapping_file.md)) |
| **More options → KAREL programs** | converts what TP cannot compute, for a robot with the KAREL option ([KAREL programs](karel.md)). Left off, the result says how many TODO it would convert |
| **More options → Binary .TP programs** | for a robot without the ASCII Upload option: the ROBOGUIDE robot folder (`...\Robot_1`) of a robot like yours, or its `robot.ini` ([binary .TP programs](#binary-tp-programs)) |
| **More options → Positions touched up** | when converting again a program already commissioned: the robot's programs as they are now, and the CrossArm output they came from ([converting again](#converting-again-keeping-the-touch-ups)) |
| **Commissioning pack** | also writes a `PACK` folder for the USB stick ([commissioning pack](#commissioning-pack---pack)) |

**The result**, in three tabs:

- **Summary**: the decision of the [analysis](#the-analysis-first) (ready, workable or not ready), how much is converted, how
  many programs are ready as is, and what to do next.
- **Actions**: everything to do, then what is good to know. If the backup moves the robot through its own routines, you choose
  here which ones to convert as plain moves.
- **Files**: every file written, and the diagnostic report.

**Open report** and **Open folder** stay at the top. Change an option and the window reminds you to convert again.

**Other things it does**

- **Create diagnostic report** writes an anonymous report in counts, shows it, and opens the issue form in your browser only when
  you click ([diagnostic report](#diagnostic-report-and-anonymized-copy)).
- **Evaluation copy**, at the top right, is where you install a licence file. **How it works** (F1) explains the outputs and the
  limits.
- Dropping the backups on the `CrossArm.exe` icon converts them straight away.
- `Ctrl+O` chooses a backup folder, `Ctrl+Enter` converts.
- On a narrow window, the left side becomes a strip at the top.

**If an older, plainer window opens**, the computer has no Microsoft Edge WebView2, which Windows 11 and most Windows 10 include.
It converts exactly the same; **Log** says why it opened. Setting the environment variable `CROSSARM_CLASSIC=1` opens it on
purpose. When you run CrossArm from Python, `pip install "crossarm[gui]"` adds what the main window needs.

The executable is not code-signed. On first launch, SmartScreen may ask for confirmation
(**More info → Run anyway**). Each release ships the SHA-256 of the exe, built by GitHub Actions
from the tagged commit.

## Command line

`CrossArm.exe` takes the commands below without opening its window (`CrossArm.exe convert ...`). With Python 3.11 or
later, `pip install -e .` in a clone of the repository gives the same commands as `crossarm`, and `crossarm-gui` opens
the window.

| Command | What it does |
|---|---|
| `crossarm convert BACKUP` | converts a backup |
| `crossarm diff OLD NEW` | [compares two conversions](#comparing-two-conversions-crossarm-diff) |
| `crossarm kit BACKUP` | [converts a shared library once](#a-fleet-of-cells-kit-convert---kit-fleet) |
| `crossarm fleet BACKUP BACKUP...` | converts the cells of a line, with a fleet report |
| `crossarm diagnose BACKUP` | writes an [anonymous report](#diagnostic-report-and-anonymized-copy) to send |
| `crossarm anonymize BACKUP` | writes an anonymized copy that converts the same |
| `crossarm stats PATH` | says how much of the RAPID CrossArm can read |
| `crossarm parse FILE` | shows a module as CrossArm reads it |

The options of `convert` used most (`crossarm convert --help` lists them all):

```bash
crossarm convert backup.zip                                     # -> crossarm_backup/
crossarm convert backup.zip --fanuc fanuc_backup/               # number around the robot in place
crossarm convert backup.zip --map mapping.json                  # use your own numbers
crossarm convert backup.zip --routine Main --routine Pick       # only these routines
crossarm convert backup.zip --pack                              # + a folder for the USB stick
crossarm convert backup.zip --karel                             # what TP cannot compute, in KAREL
crossarm convert backup.zip --tp-robot path/to/Robot_1          # binary .TP too
crossarm convert new.zip --keep-taught robot/ --keep-taught crossarm_old/   # keep the touch-ups
crossarm convert backup.zip --kit kit                           # take the library from a kit
```

`convert` prints the decision for each task and, when it is not ready, the path to workable.

**Exit codes**

| Code | `convert` and the other commands | `diff` | `fleet` |
|---|---|---|---|
| 0 | done | identical | every cell converted |
| 1 | a RAPID file has syntax errors | different | a backup was not converted, or a RAPID file has syntax errors |
| 2 | usage error, or an input that cannot be read | usage error, or not a CrossArm output | usage error, or a kit or mapping file that cannot be read |
| 3 | internal error: please send `crossarm_error.txt` | internal error | internal error |

**Waiting for the exe.** A `.bat` script waits for `CrossArm.exe` and reads `%ERRORLEVEL%`. At a cmd prompt, use
`start /wait CrossArm.exe convert ...`. PowerShell does not wait for a program that has a window: use
`Start-Process CrossArm.exe -ArgumentList 'convert','backup.zip' -Wait -PassThru` and read its `ExitCode`.

### Converting again: keeping the touch-ups

The ABB program changed, and the points were already touched up on the FANUC robot. A plain conversion would write
theoretical points over the touch-ups. `--keep-taught` (also in the window) keeps them. Give it twice:

```bash
crossarm convert new_backup.zip --map crossarm_old/T_ROB1/crossarm_mapping.json --keep-taught robot/ --keep-taught crossarm_old/
```

- **The robot's programs as they are now**: a folder (a backup of the robot), a `.zip`, `.LS` files or `.TP` files.
- **The earlier CrossArm output**, for its `crossarm_points.json`: it says which RAPID point each `P[n]` is, which a
  `.LS` alone does not. Without it, the file is looked for next to the `--map` file; if there is none, CrossArm says
  what to add.

Each point then gets a status, in the report and in the checklist:

| Status | Meaning | Written |
|---|---|---|
| **kept** | touched up, and neither its ABB position nor its frames changed | the taught value, configuration and turns included |
| **touch up again** | touched up, but its ABB position or one of its frames changed | the new theoretical value, with why and how far the touch-up was from it |
| **theoretical** | not touched up | theoretical |
| **new** / **gone** | not in the earlier conversion / no longer written | theoretical / nothing |
| **not read** | its program, or that `P[n]`, was not found or not readable on the robot | theoretical |

What to know:

- **Not kept: points of arrays kept in position registers, and frames touched up on the robot.** The robot's registers
  are not read, and `SETUP_FRAMES.LS` sets them theoretical again. The report counts these points.
- Positions CrossArm did not write are listed: the new programs do not have them.
- Two values are the same point within 0.01 mm and 0.01° (the `.LS` holds three decimals), with the same configuration
  and turns.
- **`.TP` files** are decoded by FANUC PrintTP, installed with ROBOGUIDE, with the robot of `--tp-robot` (or the
  `robot.ini` of the current folder). PrintTP deletes a program of the same name in a cell open in ROBOGUIDE: name a
  robot whose cell is closed.
- **A conversion made before 1.6** wrote no `crossarm_points.json`: convert that old backup once with 1.6 or later, with
  its mapping file, to get one.

Measured on ROBOGUIDE: the robot goes to the touch-up kept, and to the new point where it changed
([validation](validation_details.md#36-converting-again-the-touch-ups-kept-run)).

### Comparing two conversions (crossarm diff)

`crossarm diff OLD NEW` compares two CrossArm output folders, or their `PACK` folders: what does the second conversion
change on the robot? It writes nothing.

```
Task files: programs 1 changed, 3 identical (1 RAPID file differs)
  ~ PICK: 1 position (P[n]) changed
  numbering: unchanged
  points: 1 new, 1 gone
Different.
```

- **Programs** added, removed, renamed and changed: lines added and removed, TODO then and now, positions changed.
- **Numbering**: each key whose number changed, with its two values.
- **Points**, by the RAPID they come from: moved (and by how much) or renumbered.
- CrossArm's KAREL programs added, removed or changed.

Dates, sizes, the licence mark and the RAPID line number in a `!TODO` are not compared: converting the same backup twice
gives no difference. Each task lists its first 30 lines; `--all` lists every change.

### Commissioning pack (--pack)

`--pack` (also in the window) adds a `PACK` folder: a copy of the programs to put on a USB stick, in the order the robot
loads them.

```
PACK/
  README.txt            one page: the decision of each task, the robot options needed, the loading order, what to set
  CHECKLIST.html        the commissioning checklist, to tick in a browser or print (CHECKLIST_<task>.html per task)
  crossarm_pack.json    the same order, for tools
  1_KAREL/              with --karel: CrossArm's KAREL programs (.pc, or .kl and the ktrans command)
  2_SETUP/              SETUP_FRAMES, run once before the rest
  3_PROGRAMS/           the programs (.LS, the .TP beside each with --tp); one folder per task when there are several
```

A step with nothing to load is left out and the next ones are renumbered. `README.txt` names the robot options the
programs need (ASCII Upload R507 for `.LS`, KAREL R632 with `--karel`, Remote TCP J624) and the registers, frames and
signals to set before running. Loaded in that order in ROBOGUIDE, the packs of the test corpus gave no refusal and no
`CALL` without its program ([validation](validation_details.md#10-every-program-of-the-test-corpus-loaded)). Step by step:
[your first cell in one day](first_cell.md#6-load-the-pack-in-roboguide).

### Binary .TP programs

A FANUC controller loads `.LS` programs only with the ASCII Upload option (R507). Without it, it loads binary `.TP`
programs. `--tp` (also in the window) makes them with FANUC MakeTP, which is installed with ROBOGUIDE
(`C:\Program Files (x86)\FANUC\WinOLPC\bin\maketp.exe`): a `TP` folder with a `.TP` for every `.LS`, `SETUP_FRAMES`
included. Copy it to a USB stick and load the programs from the FILE menu of the pendant.

- **MakeTP makes them for a robot.** `--tp-robot` names a ROBOGUIDE robot folder (`...\Robot_1`, or a cell of one robot)
  or a `robot.ini` made by FANUC Setrobot. `--tp` alone takes the `robot.ini` of the current folder.
- **Choose a robot like yours, of the same software version.** A controller with older software may refuse them (not
  measured).
- **It loads each program into that robot's virtual controller**: about 20 s a program, at once while its cell is open in
  ROBOGUIDE, but a program of the same name in that cell is then removed.
- The report lists the `.TP` written and any `.LS` MakeTP refused, with its reason. Without MakeTP it says so, and the
  `.LS` are written as usual.

Measured on ROBOGUIDE: the `.TP` load and run, and decode back to the lines of their `.LS`
([validation](validation_details.md#33-binary-tp-programs-made-by-maketp-run)).

### KAREL programs (--karel)

TP cannot compute a frame, write a text file or show a register's value to the operator. `--karel` (off by default; also
in the window) writes these as calls to CrossArm's own KAREL programs: poses and calibrated frames known at run time
only, text files, `StopMove` / `StartMove`, `ExitCycle`, `TPWrite` of a value.

- Convert without it first: the report says how many TODO it would convert.
- A real robot needs the **KAREL option (R632)**.
- Load the `.pc` files of the `KAREL` folder **before** the `.LS`.

The programs, what each converts, the software versions and what stays TODO: [KAREL programs](karel.md).

### A fleet of cells (kit, convert --kit, fleet)

When several cells share one standard library, convert the library once, complete its TODO once, and take it for each
cell:

```bash
crossarm kit cell_a.zip -o kit                                  # the library, converted once
crossarm convert cell_b.zip --kit kit                           # a cell that takes it from the kit
crossarm fleet cell_a.zip cell_b.zip cell_c.zip -o line         # or the whole line at once, with a report
```

A cell takes the kit's program for each routine that is the same as the kit's; each one that differs is converted with the
cell, and named. The rules and an example: [migrating a fleet of cells](fleet.md).

### Diagnostic report and anonymized copy

- `crossarm diagnose BACKUP` writes `crossarm_diag.md` and `.json`: what CrossArm understood and converted, in counts
  only. No name, comment, text, number or path of the backup.
- `crossarm anonymize BACKUP` writes `crossarm_anonymized.zip`: a copy that converts the same, every name and text
  replaced, comments removed and positions moved.

Nothing is sent anywhere: you read the files and decide whether to send them. Options, contents and limits:
[diagnostic report](diagnostic.md).

## What is converted

- **Moves** (`MoveJ`, `MoveL`, `MoveC`, `MoveAbsJ`, searches), with their arm configuration, speeds and zones.
- **Frames**: tools, work objects, payloads, stationary tools (Remote TCP), frames computed from known values.
- **Signals**: digital, group and analog I/O, pulses, waits with a time limit, interrupts.
- **Program flow**: `IF`, `FOR`, `WHILE`, `TEST`, calls with arguments, functions, errors the program raises itself.
- **Data**: numbers, bools, arrays, records, strings.

Anything CrossArm cannot write faithfully stays in the program as a `!TODO` remark with its cause. An `IF`, `WHILE` or
`TEST` whose condition TP cannot write keeps its blocks, but **nothing of it runs until you write the condition**
([conditions left to you](conversion.md#conditions-left-to-you)).

The whole reference, construct by construct: [what is converted](conversion.md).

## Reading the report

`crossarm_report.html` is one page. It works offline, in light or dark, and prints. Read it in this order:

1. **The line at the top**: the decision, the share of the RAPID converted, the TODO, the blocking causes, the points to
   touch up.
2. **Analysis**: what to do first and who does it ([below](#the-analysis-first)).
3. **Checklist**: the commissioning, in the order the cell is brought up. Load the programs, set frames and payloads, the
   safety zones in DCS, the I/O, the registers, then the TODO, the points and the motion to check.
4. **Items to review**: every TODO and warning, filtered by kind, cause and program, each leading to its line.

The other sections:

| Section | What it holds |
|---|---|
| **Taught positions** | with `--keep-taught`: each point kept, to touch up again, new or gone, and why |
| **Summary** | the programs ready as is, the TODO by cause, the share converted |
| **RAPID and TP** | each routine and its TP program side by side, line by line, those with TODO first |
| **Points** | the points of each program, searched by name |
| **Details** | the rest: frames and payloads, registers, flags and I/O used, every speed and zone |

Handy to know:

- **The view** chooses how much opens: **Synthesis** (the analysis alone), **Integrator** (also the checklist, the items
  to review and the program folders), **Detail** (everything).
- **Ticks** of the checklist are kept in the browser, for that report. An item whose values change in a new conversion
  comes back unticked.
- **Printing**: **summary (2 pages)** prints the analysis, **site checklist** every item to tick on paper.
- **CSV**: the items to review and the checklist export for a spreadsheet.
- A link such as `#todo&cause=...&prog=...` opens the items to review filtered.
- Without JavaScript, the analysis is shown and the rest is in `crossarm_report.md`.
- Without a licence, the evaluation-copy notice is under the decision.

### The analysis first

**The decision** follows a fixed rule, printed under it with its figures:

| Decision | When |
|---|---|
| **ready** | every RAPID instruction converted, nothing left TODO, nothing over the controller's capacity |
| **workable** | at least 85 % of the RAPID instructions converted, and at most 3 blocking causes |
| **not ready** | otherwise |

A cause is **blocking** when the robot's path or the cell's logic depends on something CrossArm cannot know from the
backup, and needs a solution designed on the FANUC side: a frame or position measured or built while the robot runs, an
interrupt, a search, a stationary tool CrossArm cannot write with the Remote TCP, a motion TP has no form for, a function
provided as a program, a CrossArm internal error. Every other cause is work to plan, with a known fix the report gives.

**The path to workable**, when the decision is not ready: the fewest blocking causes to solve, the instructions still to
convert, and the decision `--karel` would give when it differs.

**What to do first**: 3 to 7 actions, each with the number of TODO it concerns and who acts: the FANUC integrator, the ABB
backup (a module to add), a robot option, or a later CrossArm version (no date is given).

**The main causes and the share converted by area** (motion, I/O, program flow, data, calls, messages, error handling).
Two or three causes often account for most of the work left. Three of them are not RAPID CrossArm failed to read:

- "RAPID instruction without a TP equivalent" (files, sockets, operator dialogs): work to redo another way on the FANUC.
- "routine or data not in the backup" and "module loaded at run time, not in the input": files to add to the input.
- "world zone or safety function: set up in DCS on the FANUC": to set up again and validate on the robot; not blocking.

**The controller's resources**, when one is over its limit or close to it (80 % used). A standard controller has ten tool
frames; CrossArm may need `UTOOL_NUM=19`. Frames past the limit are kept in position registers the robot does not use, and
loaded into one reserved number before each use. A controller can hold more frames, raised at a Controlled Start
(`$SCR.$MAXNUMUTOOL`, `$SCR.$MAXNUMUFRAM`): put that number under `limits` in the
[mapping file](mapping_file.md#the-controller) and every frame is selected directly. When the conversion is over the
capacity, the analysis proposes the keys to renumber and the free numbers to give them.

**How to read the counts.** One TODO can stand for one line or for a whole block: it says how many places need work, not
how much is done. The share converted says how much is done: an instruction inside a block left TODO counts as not
converted, and so do the routines left out.

### Summaries and comparison with the previous conversion

Each conversion also writes `crossarm_report_summary.md`, the report on one page, and `crossarm_summary.json`, the same
figures for other tools: version, date, a fingerprint of each RAPID file, the options, the TODO and warnings by cause, the
share converted by area, the decision, the path to workable (`causes_to_workable`, `instructions_to_workable`,
`verdict_with_karel`).

When you convert the same backup again, the report compares with the previous conversion: TODO, warnings and share converted
then and now, causes gone and new, options that differ, programs changed. CrossArm reads the `crossarm_summary.json` of the
output folder, or else of the latest `crossarm_<name>` folder next to the input. It compares the RAPID files, not the
folder names: when some changed, it says how many. A conversion of another task, with no RAPID file in common, or without
that file, is not compared.

## Numbering: mapping file and target robot

CrossArm numbers registers, flags, I/O and frames from 1, with one numbering per controller shared by all robot tasks.
Every run writes `crossarm_mapping.json`: edit it with your cell's numbers, give it back with `--map` (also in the
window), and the next conversion uses them. The same file gives the same numbers in every 1.x version.

It also sets the capacity of your controller, some choices of conversion, and the
[programs you provide](mapping_file.md#programs-you-provide) in place of what CrossArm cannot convert. The whole file, with
an example: [the mapping file](mapping_file.md).

### The FANUC robot in place

The programs often land on a robot that already has frames, registers, I/O and programs. Give CrossArm its backup and it
works around them:

```bash
crossarm convert abb_backup/ --fanuc fanuc_backup/       # folder, .zip or .LS files
crossarm convert abb_backup/ fanuc_backup/               # the same: FANUC programs are recognised
```

- The FANUC programs are not converted. CrossArm reads every UFRAME, UTOOL, R, PR, F, DO, DI, GO and GI number they use,
  and their names.
- Automatic numbering never takes those numbers, and a program that would replace one of the robot's is renamed.
- A number you pin in the mapping file onto a taken one is kept (it is often the same physical signal) but reported, with
  the programs that already use it.
- The report's capacity table shows what is **Taken**.
- The robot model is read too (`orderfil.dat`, `dcsvrfy.dg`), to use the speeds and zones measured on its series.

## The tool on the flange

The flanges of the two robots have nothing in common, so an ABB tool goes on a FANUC robot through an adapter plate. The
plate decides which way round the tool sits, and you tell CrossArm with `tool_pin` in the mapping file:

| `"tool_pin"` | The plate puts the tool's guide pin | CrossArm writes |
|---|---|---|
| `"-x"` (default) | in the FANUC hole on −x, where it was on the ABB | the tool frames as they are |
| `"+x"` | in the hole on +x, where ISO 9409-1 puts it on a standard flange | every tool frame and payload centre turned half a turn about z (x and y change sign), with the J6 turn number and the J6 of joint targets (`-J6` instead of `180 - J6`) |

The report says which one was used. **Check it on your plate:** simulation shows where each controller puts its flange
frame, not where a tool sits on the metal. That comes from the makers' manuals:

| | ABB IRB 6700 | FANUC M-20iD/25 |
|---|---|---|
| mounting | Ø160 pitch circle, 11 × M12, one Ø12 H7 guide pin hole | Ø64 pitch circle, 14 × M4, two Ø4 H7 pin holes |
| pin hole | up at the calibration position: **−x** of `tool0` | on **+x and −x** of the faceplate frame (x up at all axes 0) |

With the measured axis conventions, the two flange frames coincide in space for the same TCP pose: that is why −x is where
the ABB pin was. Sources: IRB 6700 product manual (3HAC044266-001, *Tool flange, standard*), M-20iD mechanical unit
operator's manual (B-84074EN, fig. 3.1 (b) and 4.1 (a)).

## Speeds and zones

Neither has an exact equivalent between the two brands, and both depend on the robot. CrossArm converts them with a
**motion profile**, measured on both simulators
([validation](validation_details.md#12-speeds-and-zones-measured-on-both-robots)):

- **Linear and circular moves** keep their speed in mm/s. At the same speed they take as long on both robots.
- **Joint moves** are written in %: the RAPID TCP speed divided by the TCP speed a J 100 % move reaches on the target robot
  (`joint_speed_ref_mm_s`: 4,500 mm/s on an M-20iD/25, 3,400 on an R-1000iA/80F, 2,000 on an R-2000iC/190S). A joint move
  can take 20 % more or less time than on the ABB, depending on the path.
- **Zones** become the smallest CNT that rounds a right-angle corner as much as the RAPID zone does, at the move's speed. A
  RAPID zone rounds about the same distance at any speed, a CNT rounds more the faster the move. On an M-20iD/25, `z10` is
  `CNT97` at 200 mm/s, `CNT54` at 500 and `CNT31` at 1000.
  - Into a faster move the FANUC rounds more, so there the CNT is matched at the next move's speed (looking past outputs
    and remarks).
  - Where even `CNT100` rounds less than the RAPID zone, `CNT100` is written and the report says so: the FANUC path stays
    closer to the point.

The report gives, for each zone and speed used, the CNT written and both corner cuts.

**Which profile.** Given the FANUC robot's backup, CrossArm takes the profile of its series: M-20iD (and the ARC Mate
120iD, the same arm), R-2000iC or R-1000iA. For any other robot it keeps the M-20iD/25 profile and says so: another arm can
differ by twice as much. [tools/probe_motion.py](../tools/probe_motion.py) measures a new profile in about 15 minutes of
simulation; `motion_profile` in the mapping file (the output of `probe_motion.py fit`) brings it in.
`"zone_mapping": "linear"` writes `CNT = zone radius x cnt_per_mm` instead.

**How close.** The points are exact; the way the robot moves between them cannot be. The path stays within 4 mm of the
ABB's, measured, for a target of 10 mm. On the way down onto a part, the FANUC keeps to the line at least as long as the
ABB. The largest gap is a zoned reversal (down and back up through a zone), which turns up to 4 mm shorter of the bottom
([validation](validation_details.md#13-the-path-where-zones-matter)).

## FAQ

### Can RobotStudio or ROBOGUIDE convert programs between ABB and FANUC?

RobotStudio works in RAPID and ROBOGUIDE in TP and KAREL; neither is meant to translate the other brand's programs.
Offline programming tools generate programs for many brands from a path you draw. Translating an *existing* program (its
logic, its I/O, its data) is a different job: CrossArm does that one, and ROBOGUIDE is where you check its output before it
goes to the robot.

### What is a FANUC .LS file?

The text form of a TP (teach pendant) program: a header, numbered instructions and the positions they use. The controller
runs the compiled `.TP`. ROBOGUIDE compiles a `.LS` into it, and so does a controller with the ASCII Upload option. Without
that option, see [binary .TP programs](#binary-tp-programs).

### Are the converted programs ready to run on the robot?

No, and every report says so. They are a starting point for commissioning: set the payloads, check tool and user frames,
check reachability on the new robot, work through every TODO and touch up the points. Do it in ROBOGUIDE before the real
robot.

### Why not 100 %?

Three reasons. The report gives each `!TODO` its cause.

- **What TP cannot do** without KAREL or a robot option (`--karel` converts poses computed at run time and text files):
  files, sockets and raw byte buffers; an operator dialog that waits for an answer; more than 25 string registers; an event
  log; trigonometric functions of data that changes at run time; setting some outputs in the middle of a corner path;
  turning positions the robot measures (a calibration, a search on either edge of an input) into a frame.
- **What CrossArm does not convert yet**: handlers for the system's errors (`ERR_...`); data the programs work out other
  than as constants; routines with some types of parameters (optional tools, speeds and zones, for example); some
  conditions; arrays of strings.
- **Programs that are not complete**: a library using data or routines declared in another project cannot be resolved, by
  CrossArm or by RobotStudio. The report lists them as "routine or data not in the backup".

The full list is in [what stays TODO](conversion.md#what-stays-todo). A routine CrossArm cannot convert (sockets, for
example) can be replaced by a TP or KAREL program written on the FANUC side
([programs you provide](mapping_file.md#programs-you-provide)).

### How close to the ABB is the converted program?

The points are the ABB's: the FANUC flange lands within 0.004 mm and 0.001° of where the ABB put it. Between them, the path
stays within 4 mm of the ABB's, for a target of 10 mm (measured against an IRB 6700: corners on three FANUC robots;
approaches, retracts, reversals and zigzags on two). See [speeds and zones](#speeds-and-zones).

### Which versions are supported?

RAPID from RobotWare 6 and 7 backups. On the FANUC side, the `.LS` format as FANUC controllers and current ROBOGUIDE
versions export it. The conventions were measured with an IRB 6700 against an M-20iD/25, an R-2000iC/190S and an
R-1000iA/80F; check other models in ROBOGUIDE.

### Does my backup leave my computer?

No. CrossArm works offline, contains no network code of its own, reads only the files you give it and writes its output next
to them.

Its window is drawn by WebView2, the Microsoft browser engine that comes with Windows. The page it shows is inside CrossArm and
loads nothing from the internet, and CrossArm starts the engine with every host name blocked and its background requests
turned off: the network log of the engine shows no request. The updates and crash reports of WebView2 itself are managed by
Windows, outside CrossArm, and were not measured. To do without WebView2: the command line, or the classic window
([the window](#the-window)).

### Is CrossArm free?

For evaluation and other non-production use, yes: development, testing, teaching and personal projects. Production use
(programs that run on a real robot, conversions delivered to a customer, billed migration work) needs a commercial licence:
enzoleroy56@gmail.com. The price is on quote, per company; a licence is valid for one year from its issue date, renewable.
The steps: [from evaluation to a commercial licence](../LICENSING.md#from-evaluation-to-a-commercial-licence).

### Can it convert FANUC to ABB, or KUKA and Yaskawa programs?

Not yet. It can already read FANUC `.LS` files back, but only to check its own output and read the robot in place.

## Roadmap

What is left to convert, in order:

1. Values known at run time only, and the conditions on them. They are spread over many forms, each found in few programs.
2. Calls whose arguments TP cannot take: an optional tool, a tool the routine changes other than in its tframe, a work
   object the routine changes.
3. Error handlers for the errors of the instructions the program calls (those it raises itself are converted).
4. Frames and positions measured on the robot (calibration) that neither TP nor `--karel` computes yet.

Further out: other brands (KUKA KRL, Yaskawa INFORM). Sockets are not planned: a routine using them can be replaced by a
program you provide. What each version brought: the [changelog](../CHANGELOG.md).
