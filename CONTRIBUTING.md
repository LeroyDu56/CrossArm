# Contributing

Bug reports and test cases are very welcome — open an issue.

The single most useful thing you can send is a **RAPID construct CrossArm does
not convert**, together with what the FANUC controller should produce for it.
That is what drives the roadmap, and it is what every measured improvement so
far has come from.

**Please never attach a backup you are not free to share.** Two commands help instead
([docs/diagnostic.md](docs/diagnostic.md)):

- `crossarm diagnose BACKUP` (**Create diagnostic report** in the window): an anonymous report of
  what CrossArm understood and converted, counts only, to attach to a
  [diagnostic report issue](https://github.com/LeroyDu56/CrossArm/issues/new?template=diagnostic_report.yml);
- `crossarm anonymize BACKUP`: a copy of the backup that converts the same, every name and text
  replaced, to attach or to e-mail to enzoleroy56@gmail.com if it should not be public.

For a construct converted wrongly, a three-line example rewritten with neutral names is usually
enough ([conversion bug](https://github.com/LeroyDu56/CrossArm/issues/new?template=conversion_bug.yml)).
If CrossArm stopped with exit code 3, attach the `crossarm_error.txt` it wrote.

## Code contributions

CrossArm is licensed under the [Business Source License 1.1](LICENSE), with a
commercial licence available for production use (see
[LICENSING.md](LICENSING.md)).

There is currently a single contributor, and no contributor agreement is in
place. **Code contributions may therefore be subject to licence terms defined
later**, so that the project keeps the option of offering a commercial licence
covering the whole of the code.

If you would like to send code, please open an issue first so we can settle
that point before you spend time on it. Describing the change in an issue is a
perfectly good contribution on its own, and it keeps the licensing clean for
both of us.

## Running the tests

```bash
pip install -e ".[dev]"
pytest -q
ruff check src tests
```

Everything runs offline. Tests on a local corpus of controller backups are
skipped unless `CROSSARM_RAPID_CORPUS` points at one.

```bash
CROSSARM_RAPID_CORPUS=/path/to/rapid CROSSARM_FANUC_CORPUS=/path/to/fanuc pytest
                                                   # + a local corpus of backups (not in the repo)
CROSSARM_UPDATE_GOLDEN=1 pytest                     # regenerate expected outputs, then review the diff
python tools/corpus_snapshot.py check              # what changed on the local corpus (kept outside the repo)
python tools/corpus_snapshot.py check <folder> <snapshot.json>   # another corpus, one snapshot each
```

`corpus_snapshot.py` takes a folder of backups or of folders of loose RAPID modules, and compares
coverage by area, TODO in all and for each cause, warnings, syntax errors and a fingerprint of every
program written.

## Running the controller probes

The probes behind [docs/validation.md](docs/validation.md) run on the simulators, with nobody at
either pendant:

```bash
python tools/probe_all.py                          # every controller probe, on ROBOGUIDE and RobotStudio
python tools/check_conventions.py run | check      # axis conventions on the robots loaded now
python tools/probe_motion.py run | fit | check      # speeds and zones, measured on both simulators
python tools/make_path_probe.py run | check         # the path where zones matter, on both simulators
python tools/load_all.py crossarm_<name>           # a whole conversion loaded on ROBOGUIDE, read back, CALLs checked
python tools/run_all.py crossarm_<name>            # a whole conversion run on ROBOGUIDE, each stop said and classed
python tools/cells.py preflight | restore          # both simulators checked before a run, put back after it
python tools/bg.py wait <tag>                      # a run started with --bg <tag>: its step, or its summary
```

`probe_all.py` loads the probe programs by FTP, runs them through a small KAREL program called from the
robot's web server (`tools/ca_web.kl`, loaded by the tools themselves; the FANUC COM interface when it is
licensed) and reads the registers from the robot's web pages: a ROBOGUIDE cell with its virtual pendant
switched off, on the same machine, one cell open at a time. It overwrites frames and registers: use a test
cell (`cells.py` takes a photo of them before and puts them back after). The ABB probes need a RobotStudio
station with `tools/CrossArmServer.mod` loaded in T_ROB1 and started from `main` (started by the tools when
a RobotStudio add-in serving HTTP on 127.0.0.1:58080 is there); without it they are skipped.

## Layout

```
src/crossarm/
  cli.py                 crossarm parse / stats / convert / diagnose / anonymize / diff / kit / fleet
  pack.py, compare.py    the commissioning pack (convert --pack) and the comparison of two conversions (diff)
  kit.py, kit_use.py     the kit of a standard library (kit), its use by a cell (convert --kit)
  fleet.py               the cells of a line converted with one kit, and the fleet report (fleet)
  app.py                 CrossArm.exe entry point: command line or window
  window_state.py        what the window knows and does, no interface code (tested without a display)
  webui.py, ui/          the window: a page shown by WebView2 through pywebview (extra `gui`)
  gui.py                 the classic Tkinter window, where WebView2 is missing
  desktop.py             what both windows ask of Windows (open a folder, sharp text)
  summary.py             what the window says, in plain words (tested without a display)
  backup.py, pipeline.py backup / zip / files detection, conversion per task, output folder
  geometry.py            quaternion <-> matrix <-> W,P,R, Offs, RelTool
  rapid/                 lexer, parser, AST, EIO.cfg reader, JSON/pseudo-code output
  convert/               data evaluation, confdata -> CONFIG, speeds and zones, RAPID -> TP, report
                         (system_calls.py: the system-module routines the programs call; data_by_name.py:
                         GetDataVal / SetDataVal of one name)
  fanuc/                 TP program model, .LS writer and lossless parser, numbers used on a controller
  karel/                 CrossArm's own KAREL programs (.kl), written with --karel
  licence.py             licence file check (evaluation copy without one)
tools/                   controller probes (make_*_probe.py), the ROBOGUIDE and RobotStudio runners
                         (roboguide.py, ca_web.kl, robotstudio.py and CrossArmServer.mod, probe_all.py,
                         load_all.py, run_all.py, cells.py, bg.py),
                         corpus_snapshot.py, tp_forms.py, icon and preview generators
packaging/               CrossArm.exe entry script, icon and release notes (built by .github/workflows/release.yml)
tests/
  rapid/ convert/ fanuc/ unit, golden, round-trip and local-corpus tests
  fixtures/rapid/        synthetic RAPID sources
  fixtures/fanuc/        expected output + ROBOGUIDE re-exports
  fixtures/probes/       probe programs and measurements from both controllers
docs/                    user guide, validation, design notes, RAPID grammar, .LS format status
```
