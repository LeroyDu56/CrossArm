## CrossArm 1.16.1

CrossArm converts ABB robot programs written in RAPID into FANUC TP programs (`.LS`), with a report of
everything left to review before commissioning.

**1.16.1:** documentation only, the programs written are the same as 1.16.0: the commercial licence page says
what the licensing page says (per company, valid for one year from its issue date, renewable, price on quote),
and the README shows the 1.16 window.

**What 1.16 changes:** from the converted programs to a cell running. No conversion changed.

- **Commissioning pack:** `convert --pack` (the **Commissioning pack** box of the window) writes a `PACK` folder to
  copy to a USB stick: the programs in the order the robot loads them, with a one-page `README.txt` (verdict,
  robot options needed, what to set before running) and the commissioning checklist as a page of its own.
- **`crossarm diff OLD NEW`:** two conversions compared program by program (programs added, removed and changed,
  numbers renumbered, points moved), and listed in the report when converting again.
- **[Your first cell in one day](https://github.com/LeroyDu56/CrossArm/blob/main/docs/first_cell.md):** a
  step-by-step guide from the ABB backup to the programs run in ROBOGUIDE; `convert` now prints each task's verdict.
- **Licence:** [from the evaluation copy to a commercial licence](https://github.com/LeroyDu56/CrossArm/blob/main/LICENSING.md#from-evaluation-to-a-commercial-licence)
  on one page: price on quote, one licence per company, valid for one year from its issue date, renewable.
- No mapping key added, removed or redefined; `--keep-taught` no longer takes a task folder or a pack given on its
  own for the robot's programs.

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
