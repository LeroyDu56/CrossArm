## CrossArm 1.15.0

CrossArm converts ABB robot programs written in RAPID into FANUC TP programs (`.LS`), with a report of
everything left to review before commissioning.

**What 1.15 changes:** proof on the controller, and `TPWrite` showing a value.

- **Every program of the test corpus loaded and run** on a FANUC controller in ROBOGUIDE (R-1000iA/80F): the
  four backups, with and without `--karel`, load in full with no refusal, read back as written, every `CALL`
  finding its program; run the way a cell starts them, the stops left are the cell's (I/O it lacks, points out of
  this robot's reach), not the programs'. What it found is fixed: remarks are held to the 32 characters the
  controller keeps; a point on J6 = 180 moved to with a tool kept in a bank register gets the right turn.
- **`TPWrite` showing a value:** a value known at conversion time is written into the `MESSAGE`; with `--karel`
  (KAREL option R632), one known at run time is shown on the USER screen by CrossArm's new KAREL program
  `CA_TPWRITE`, numbers as RAPID writes them. Measured on ROBOGUIDE and RobotStudio.
- **All 51 controller probes run again** for this version. No mapping key added, removed or redefined.

Full list: [CHANGELOG](https://github.com/LeroyDu56/CrossArm/blob/main/CHANGELOG.md).

**The first 10 users who send a diagnostic report (or an anonymized backup) made from a real backup get a free one-year commercial licence, at the author's discretion: one per company, sent by e-mail.**

Not 100 %, not plug-and-play: about 65 % of the instructions of public programs convert, 87 % to 93 % of our own
test corpus, written for testing; the rest is marked `!TODO` with its cause
([why not 100 %](https://github.com/LeroyDu56/CrossArm#why-not-100-)).

**Licence:** free for evaluation and other non-production use; production use needs a commercial licence:
**enzoleroy56@gmail.com** ([LICENSING.md](https://github.com/LeroyDu56/CrossArm/blob/main/LICENSING.md)).
Business Source License 1.1; this version becomes Apache 2.0 on 2030-12-18. `python_license.txt` covers the
Python runtime bundled in the executable.

**Download `CrossArm.exe`**: Windows 10/11, nothing to install, runs offline. Drop a backup on its icon,
double-click it, or run `CrossArm.exe convert <backup> -o <folder>`.

**First launch:** the executable is not code-signed, so Windows SmartScreen may show *"Windows protected your
PC"*: **More info → Run anyway**. Check it against `CrossArm.exe.sha256` (built by GitHub Actions from the
tagged commit): `(Get-FileHash CrossArm.exe -Algorithm SHA256).Hash`
