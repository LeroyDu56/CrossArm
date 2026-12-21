## CrossArm 1.17.0

CrossArm converts ABB robot programs written in RAPID into FANUC TP programs (`.LS`), with a report of
everything left to review before commissioning.

**What 1.17 changes:** a standard library shared by several cells is converted once.

- **`crossarm kit BACKUP`:** converts the standard library of a backup (its system modules, plus modules named
  with `--kit-module`) once, every routine of it, into a kit folder: the programs written, those to complete by
  hand once, and a fingerprint of each RAPID routine with the numbering of the library's data.
- **`convert --kit KIT`:** a cell takes the kit's numbers and, for each routine whose RAPID is the kit's, the kit's
  program; a routine that differs is named and converted with the cell. The cell's own mapping file keeps priority.
- **`crossarm fleet BACKUP BACKUP...`:** the cells of a line converted at once with one kit, and a fleet report in
  counts: per cell, the library's routines the same as the kit's and those that differ, the programs taken from the
  kit, how much of the cell's own code is converted, the TODO left by cause. See
  [Migrating a fleet of cells](https://github.com/LeroyDu56/CrossArm/blob/main/docs/fleet.md).
- **Four conversions:** a work object's `ufmec` is ignored when `ufprog` is TRUE (a robot-held one then converts
  as Remote TCP); `GetDataVal` then `SetDataVal` of one name changes only the fields set in between; `RelTool()`
  of a known point displaced or turned about one axis at run time is an `L P[k] ... Tool_Offset,PR[m]` move; pose
  parameters are passed in a position register (position registers may be numbered differently without a mapping
  file).
- No mapping key removed or redefined; the diagnostic stays schema 4.

Full list: [CHANGELOG](https://github.com/LeroyDu56/CrossArm/blob/main/CHANGELOG.md).

**The first 10 users who send a diagnostic report (or an anonymized backup) made from a real backup get a free one-year commercial licence, at the author's discretion: one per company, sent by e-mail.**

Not 100 %, not plug-and-play: about 65 % of the instructions of public programs convert, 87 % to 93 % of our own
test corpus, written for testing; the rest is marked `!TODO` with its cause
([why not 100 %](https://github.com/LeroyDu56/CrossArm#why-not-100-)).

**Licence:** free for evaluation and other non-production use; production use needs a commercial licence:
**enzoleroy56@gmail.com** ([LICENSING.md](https://github.com/LeroyDu56/CrossArm/blob/main/LICENSING.md)).
Business Source License 1.1; this version becomes Apache 2.0 on 2030-12-21. `python_license.txt` covers the
Python runtime bundled in the executable.

**Download `CrossArm.exe`**: Windows 10/11, nothing to install, runs offline. Drop a backup on its icon,
double-click it, or run `CrossArm.exe convert <backup> -o <folder>`.

**First launch:** the executable is not code-signed, so Windows SmartScreen may show *"Windows protected your
PC"*: **More info → Run anyway**. Check it against `CrossArm.exe.sha256` (built by GitHub Actions from the
tagged commit): `(Get-FileHash CrossArm.exe -Algorithm SHA256).Hash`
