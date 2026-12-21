## CrossArm 1.18.0

CrossArm converts ABB robot programs written in RAPID into FANUC TP programs (`.LS`), with a report of
everything left to review before commissioning.

**What 1.18 changes:** a new window, and shorter docs. The programs written are the same as 1.17.0.

- **A new window.** What you give on the left, the result on the right in three tabs: summary, actions, files. Drop files
  anywhere in it. It adapts to small and large screens. Everything the previous window did is still there
  ([the window](https://github.com/LeroyDu56/CrossArm/blob/main/docs/guide.md#the-window)).
- **It uses Microsoft Edge WebView2**, included in Windows 11 and most Windows 10. Without it, the previous window opens
  instead. The command line does not need it.
- **Docs rewritten:** a shorter user guide, one page for
  [what is converted](https://github.com/LeroyDu56/CrossArm/blob/main/docs/conversion.md), and a changelog in a few lines per
  version.
- No mapping key, command or option removed or redefined.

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
