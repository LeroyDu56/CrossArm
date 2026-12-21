# CrossArm — ABB RAPID to FANUC TP converter

[![tests](https://github.com/LeroyDu56/CrossArm/actions/workflows/tests.yml/badge.svg)](https://github.com/LeroyDu56/CrossArm/actions/workflows/tests.yml)
[![release](https://img.shields.io/github/v/release/LeroyDu56/CrossArm)](https://github.com/LeroyDu56/CrossArm/releases/latest)
[![license](https://img.shields.io/badge/license-BUSL--1.1-blue)](LICENSING.md)

**CrossArm converts ABB robot programs (RAPID) into FANUC TP programs (`.LS`), and lists what is left to do before
commissioning.** It is for integrators and plant teams moving a cell from ABB to FANUC robots, who would otherwise rewrite every
program by hand.

**[Download CrossArm.exe](https://github.com/LeroyDu56/CrossArm/releases/latest)**: Windows, nothing to install, runs offline.
On any system, Python 3.11 or later also runs it, with no dependencies.

| You give | You get |
|---|---|
| The ABB backup (RobotWare 6 or 7, folder or `.zip`) or RAPID modules | One FANUC program per routine, and `SETUP_FRAMES.LS` for the frames |
| Optionally, the backup of the FANUC robot in place: its numbers and program names are left alone | A report: is it workable, what is left, who does it, with a commissioning checklist |
| | A numbering file, to edit with your cell's numbers |

## Try it in 2 minutes

1. Download **`CrossArm.exe`** from the [latest release](https://github.com/LeroyDu56/CrossArm/releases/latest) and open it.
2. Choose the **ABB program**: a backup folder, a `.zip` or RAPID files. No backup at hand? Take
   [pick_and_place.mod](tests/fixtures/rapid/pick_and_place.mod).
3. **Convert.** The programs and `crossarm_report.html` land in a new `crossarm_<name>` folder next to the input.

![CrossArm desktop window: ABB program and FANUC robot chosen, then the conversion summary with programs ready as is and items to review](docs/images/crossarm_window.png)

The same from the command line:

```
CrossArm.exe convert abb_backup/ --fanuc fanuc_backup/
```

Then follow [your first cell in one day](docs/first_cell.md), from the backup to the programs run in ROBOGUIDE.

## What to expect

- **It is a starting point for commissioning, not plug-and-play.** Check the programs in ROBOGUIDE first: frames, payloads,
  reachability, every `!TODO`.
- **Not everything converts.** About **65 %** of the instructions on public open-source programs (from about 15 % to all of them
  per project), **87 % to 93 %** on our own test corpus, written for testing. The rest is marked `!TODO` with its cause, never
  guessed. Converted means written in TP and loaded by the controller without an error, not validated on a robot.
- **The points are the ABB's, to be touched up.** The path aims to stay within 10 mm of the ABB's (measured: within 4 mm). The
  FANUC robot is not where the ABB was, so every point is re-taught at commissioning.
- **Measured on simulators, not on a physical robot.** Every form of instruction CrossArm writes was read back from a FANUC
  controller in ROBOGUIDE, the programs of its test corpus load in full and run there, and its 52 controller probes on ROBOGUIDE
  and RobotStudio give what was measured (51 run again for 1.15.0, the new one for 1.17.0)
  ([validation](docs/validation.md)).
- **Speeds and zones** are measured for the M-20iD, R-2000iC and R-1000iA series; another robot gets the M-20iD's, and the
  report says so ([speeds and zones](docs/guide.md#speeds-and-zones)).

What converts: moves with their configuration, speeds and zones, tool and user frames, signals, `IF` / `TEST` / `FOR` / `WHILE`,
calls with arguments, records, strings, interrupts, functions. The list, construct by construct:
[what is converted](docs/conversion.md).

## An example

RAPID in, from [tests/fixtures/rapid/pick_and_place.mod](tests/fixtures/rapid/pick_and_place.mod):

```
PROC Pick()
    ! approach, grip, retract
    MoveJ Offs(pPick,0,0,100),v1000,z20,tGripper;
    MoveL pPick,v200,fine,tGripper;
    Set DO_GripperClose;
    WaitTime 0.3;
    MoveL Offs(pPick,0,0,100),v500,z10,tGripper;
ENDPROC
```

FANUC TP out, from [tests/fixtures/fanuc/pick_and_place/PICK.LS](tests/fixtures/fanuc/pick_and_place/PICK.LS):

```
/MN
   1:  !RAPID PickAndPlace.Pick ;
   2:  ! approach, grip, retract ;
   3:  UFRAME_NUM=0 ;
   4:  UTOOL_NUM=2 ;
   5:J P[1] 22% CNT55    ;
   6:L P[2] 200mm/sec FINE    ;
   7:  DO[1]=ON ;
   8:  WAIT    .30(sec) ;
   9:L P[1] 500mm/sec CNT54    ;
/POS
P[1]{
   GP1:
	UF : 0, UT : 2,		CONFIG : 'N U T, 0, 0, 1',
	X =   812.350  mm,	Y =  -245.100  mm,	Z =   405.000  mm,
	W =  -179.293 deg,	P =     0.000 deg,	R =   -90.000 deg
};
...
```

And the [report](tests/fixtures/fanuc/pick_and_place/crossarm_report.md) that goes with it.

## Documentation

| Page | What it answers |
|---|---|
| [User guide](docs/guide.md) | the window, the command line, the report, the settings |
| [Your first cell in one day](docs/first_cell.md) | the whole way, step by step |
| [What is converted](docs/conversion.md) | what does this RAPID become in TP? what stays TODO? |
| [The mapping file](docs/mapping_file.md) | how do I use my cell's numbers, or a program of mine? |
| [KAREL programs](docs/karel.md) | what does `--karel` convert, and what does the robot need? |
| [Migrating a fleet of cells](docs/fleet.md) | how do I convert a library shared by several cells once? |
| [Upgrading](docs/upgrading.md), [changelog](CHANGELOG.md) | what changes with a new version? |
| [How it was validated](docs/validation.md) | how was each figure measured? |
| [FANUC `.LS` forms](docs/fanuc_ls_format.md), [design notes](docs/design.md), [contributing](CONTRIBUTING.md) | how does it work inside? |

## Help improve CrossArm

Something converts wrongly or stays TODO? Two commands describe the problem without sending your backup:

- **`crossarm diagnose BACKUP`** (**Create diagnostic report** in the window) writes a report in counts only: no name, comment,
  text, number or path of the backup. Attach its two files to the
  [issue form](https://github.com/LeroyDu56/CrossArm/issues/new?template=diagnostic_report.yml).
- **`crossarm anonymize BACKUP`** writes a copy that converts the same, every name and text replaced, the comments removed, the
  positions moved. E-mail it to **enzoleroy56@gmail.com** if you would rather not publish it.

Nothing is sent automatically. What the files hold: [diagnostic report](docs/diagnostic.md).

**The first 10 users who send a diagnostic report (or an anonymized backup) made from a real backup get a free one-year commercial licence, at the author's discretion: one per company, sent by e-mail.**

## FAQ

### Why not 100 %?

Some RAPID has no TP equivalent without KAREL or a robot option (files, sockets, operator dialogs), some is not converted yet
(handlers of system errors, some run-time values and conditions), and some programs are not complete (routines or data from
another project). The report gives each `!TODO` its cause ([details](docs/guide.md#why-not-100-)).

### Does my backup leave my computer?

No. CrossArm works offline, contains no network code and writes its output next to your input
([details](docs/guide.md#does-my-backup-leave-my-computer)).

### Is CrossArm free?

Free for evaluation and other non-production use; production use needs a commercial licence. See [License](#license).

More questions: [user guide](docs/guide.md#faq).

## License

CrossArm is published under the [Business Source License 1.1](LICENSE).

- **Non-production use is free**: reading the code, building it, evaluating it on your own backups, development, testing,
  teaching and personal projects. Nothing is locked: the programs then start with `CrossArm EVALUATION copy`.
- **Production use requires a commercial licence**: converting programs that run on a real robot, that are delivered to a
  customer, or that are part of billed migration work. Its licence file replaces the mark with the licence number and company
  name. On quote, per company, valid for one year from its issue date, renewable: **enzoleroy56@gmail.com**
  ([from evaluation to a commercial licence](LICENSING.md#from-evaluation-to-a-commercial-licence),
  [LICENSE-COMMERCIAL.md](LICENSE-COMMERCIAL.md)). Where the line falls: [LICENSING.md](LICENSING.md).
- **Each released version becomes Apache 2.0 four years after it is published** (v1.18.0 on 2030-12-21; every date in
  [LICENSING.md](LICENSING.md)). Versions published before 1.0.0 keep the licence they were published under.
- Third-party components bundled in `CrossArm.exe`: [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md). To cite CrossArm:
  **Cite this repository** on GitHub ([CITATION.cff](CITATION.cff)).

FANUC, ROBOGUIDE and KAREL are trademarks of FANUC Corporation. ABB, RAPID, RobotStudio and RobotWare are
trademarks of ABB Ltd. **CrossArm is an independent project, not affiliated with or endorsed by either
company.** The `.LS` and RAPID formats were worked out by observing files and controller round trips, for
interoperability.
