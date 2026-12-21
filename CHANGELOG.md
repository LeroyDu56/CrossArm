# Changelog

What each version of CrossArm brings, in a few lines. The full technical notes of each version are in
[changelog, in detail](docs/changelog_details.md). What to do when you upgrade: [upgrading](docs/upgrading.md).

Dates are release dates; downloads are on the [releases page](https://github.com/LeroyDu56/CrossArm/releases).

## Unreleased

Nothing yet.

## 1.18.0 — 2026-12-21

A new window, and shorter docs. The programs written are the same as 1.17.0.

- New window: what you give on the left, the result in three tabs on the right, one next step at a time, at any window size.
  Files and folders can be dropped on it ([the window](docs/guide.md#the-window)).
- It is drawn by the WebView2 of Windows. Where that is missing, or with `CROSSARM_CLASSIC=1`, the previous window opens.
- Docs rewritten: a shorter guide, a page for [what is converted](docs/conversion.md), this changelog in a few lines per version.
- **Upgrading:** nothing to do ([details](docs/upgrading.md#upgrading-to-118)).

## 1.17.0 — 2026-12-21

A standard library shared by several cells, converted once.

- New commands `crossarm kit` and `crossarm fleet`, new option `convert --kit`
  ([migrating a fleet of cells](docs/fleet.md)).
- Converts `RelTool()` of a known point displaced or turned at run time, and routines given a pose.
- A work object's `ufmec` is ignored when `ufprog` is TRUE, as RobotWare does.
- **Upgrading:** without a mapping file, position registers may be numbered differently
  ([what to do](docs/upgrading.md#upgrading-to-117)).

## 1.16.1 — 2026-12-21

Documentation only: the licence pages say the same thing everywhere (per company, one year, renewable).

## 1.16.0 — 2026-12-21

From the converted programs to a cell running. No conversion changed.

- `convert --pack`: a folder for the USB stick, the programs in loading order, with a README and the checklist.
- `crossarm diff OLD NEW`: what a second conversion changes, program by program.
- [Your first cell in one day](docs/first_cell.md), and [from evaluation to a commercial
  licence](LICENSING.md#from-evaluation-to-a-commercial-licence) on one page.

## 1.15.0 — 2026-12-18

Proof on the controller: every program of the test corpus loaded, read back and run in ROBOGUIDE.

- `TPWrite` shows a value: written into the message when known, on the USER screen with `--karel` otherwise.
- Remarks are 32 characters at most, as the controller keeps them.
- Fixed: a point exactly on J6 = 180 with a frame kept in a register was refused by the controller (MOTN-018).

## 1.14.0 — 2026-10-14

Motion paused on an input, cycles ended from a `TRAP`, and what stands between "not ready" and "workable".

- With `--karel`: `StopMove`, `StartMove`, `ExitCycle`, and frames from a pose chosen in the branches of an `IF`.
- Converts `WaitRob` after a zone, calibration routines given their tool, and functions giving a text.
- World zones are listed in the checklist, to set up in DCS: CrossArm converts no safety function.
- The report gives the path to workable. Fixed: a remark could differ from one run to the next.
- **Upgrading:** the number of TODO can go up, and some causes are renamed
  ([what to do](docs/upgrading.md#upgrading-to-114)).

## 1.13.0 — 2026-10-13

- Converts `FOR` bounds worked out at run time and any constant `STEP`, optional arguments, and modules loaded at run time.
- A stationary tool with a part the robot holds is written with the FANUC Remote TCP (option J624).
- Fixed: a `FOR` whose body changes its end turned a different number of times; a condition with a calculation on each side
  of an `AND` or `OR` mixed them up.
- **Upgrading:** optional parameters are passed as two arguments ([what to do](docs/upgrading.md#upgrading-to-113)).

## 1.12.0 — 2026-10-13

- An `IF`, `WHILE` or `TEST` whose condition TP cannot write keeps its blocks; only the condition is left to you.
- **Upgrading:** nothing of such an instruction runs until you write its condition, and the number of TODO can go up
  ([what to do](docs/upgrading.md#upgrading-to-112)).

## 1.11.1 — 2026-10-13

The counts of the diagnostic report add up. The programs written are the same.

## 1.11.0 — 2026-10-12

- `crossarm diagnose`: an anonymous report of counts, to send without sharing the backup.
- `crossarm anonymize`: a copy of the backup that converts the same, its names and texts replaced and its
  positions moved.
- A damaged or unusual backup no longer stops the conversion.

## 1.10.1 — 2026-10-12

Documentation only.

## 1.10.0 — 2026-10-12

- Functions known at run time only become TP programs, and the errors the program raises itself are converted.
- `CrossArm.exe` runs the command line too.
- Fixed (since 1.0): data of a routine shared the register of module data of the same name.
- **Upgrading:** the end of an `ERROR` handler now stops the program, as in RAPID
  ([what to do](docs/upgrading.md#upgrading-to-110)).

## 1.9.0 — 2026-10-09

- The report opens on the decision, the figures and what to do first; the detail opens when asked for.
- A one-page summary, a comparison with the previous conversion, CSV export and two ways to print.

## 1.8.0 — 2026-10-09

For calibration routines, which compute tools and work objects while the robot runs.

- Converts frames written part by part or copied, functions that build frames, and routines called by a computed name.
- `external_routines` takes functions too.
- Fixed: a mapping file with frames past the controller's limit selected them by their number, which the controller refuses
  (1.0.0 to 1.7.0: convert again with the same file).

## 1.7.0 — 2026-10-08

- `--karel`: poses computed at run time, frames calibrated from them and text files, by CrossArm's KAREL programs
  (option R632 on a real robot).

## 1.6.0 — 2026-10-07

- `--keep-taught`: converting again keeps the points touched up on the robot.
- `external_routines`: a program of yours in place of a routine CrossArm cannot write.
- The report opens on a decision (ready, workable, not ready) by a fixed rule.

## 1.5.0 — 2026-10-07

- Binary `.TP` programs through FANUC MakeTP, for a robot without the ASCII Upload option.
- An HTML report with RAPID and TP side by side, and a commissioning checklist to tick.
- Fixed: a condition with a negative constant stopped the program when the line ran (INTP-202). Convert again.

## 1.4.0 — 2026-10-06

- Converts routines given their speed and zone, bytes, waits of a calculated time, and math functions of fixed data.
- The report tells apart what is missing from the backup and what TP has nothing for.

## 1.3.0 — 2026-10-05

- Converts records, strings, arrays the programs write, bools set to conditions, points a routine changes, and searches on
  an input.
- A mapping file also keeps program names and counters.

## 1.2.0 — 2026-09-29

- Converts interrupts and their `TRAP`, routines given records, tools and work objects, points worked out at run time
  (palletizing), and calculations of several operations.

## 1.1.0 — 2026-09-29

- Converts `TEST`, pulses, clocks, analog outputs, payloads, routines given texts and points, and arrays indexed at run
  time.

## 1.0.0 — 2026-09-26

The first release: RAPID programs to FANUC TP, with a report of everything left to review, conventions measured on both
controllers, and a path within 4 mm of the ABB's on the moves measured.

## What 1.x keeps

- **A mapping file keeps working.** A `crossarm_mapping.json` written or edited for 1.0 is read the same way by every 1.x:
  no key is removed or changes meaning, new ones are optional.
- **Given back its mapping file, a conversion keeps its numbers.** Every register, flag, I/O, frame and program number a
  conversion wrote is in the mapping file it writes; converting again with it (`--map`) under a later 1.x gives the same
  numbers, so programs already on the robot still match.
- **The command line keeps its commands and options.**
- **What may change:** more RAPID converted where 1.0 writes a TODO, CNT and J % values where a robot is measured again or
  better, and the wording of the report and the window.
