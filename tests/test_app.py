# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""Desktop entry point without a window (the GUI itself needs a display)."""

import sys

import pytest

from crossarm import __version__
from crossarm.app import _attach_console, is_command_line, main


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        ([], False),
        (["backup.zip"], False),
        (["abb_backup", "fanuc_backup"], False),
        (["convert", "backup.zip"], True),
        (["parse", "a.mod"], True),
        (["stats", "."], True),
        (["--help"], True),
        (["-h"], True),
        (["--version"], True),
    ],
)
def test_command_line_or_dropped_files(args, expected):
    assert is_command_line(args) is expected


def test_the_exe_runs_every_command_of_the_command_line():
    """A command missing from CLI_COMMANDS would open the window with the command taken as a dropped file."""
    import argparse

    from crossarm.app import CLI_COMMANDS
    from crossarm.cli import _build_parser

    sub = next(a for a in _build_parser()._actions if isinstance(a, argparse._SubParsersAction))
    assert set(sub.choices) == CLI_COMMANDS
    assert all(is_command_line([name, "x"]) for name in sub.choices)


def test_the_classic_window_opens_where_the_main_one_cannot_and_says_why(monkeypatch, tmp_path):
    import types

    from crossarm import webui

    opened = []
    classic = types.SimpleNamespace(launch=lambda paths, note="": opened.append((paths, note)))
    monkeypatch.setitem(sys.modules, "crossarm.gui", classic)
    monkeypatch.delenv(webui.CHECK, raising=False)
    monkeypatch.setattr(webui, "launch", lambda paths: "pywebview is not installed")
    assert main([str(tmp_path)]) == 0
    assert opened == [([tmp_path], "Classic window: pywebview is not installed.")]
    monkeypatch.setattr(webui, "launch", lambda paths: "")  # the main window opened, and was closed
    assert main([]) == 0
    assert len(opened) == 1


def test_exe_command_line_version_and_help_without_a_window(capsys, monkeypatch):
    monkeypatch.setitem(sys.modules, "crossarm.gui", None)  # importing a window would fail
    monkeypatch.setitem(sys.modules, "crossarm.webui", None)
    assert main(["--version"]) == 0
    assert capsys.readouterr().out.strip() == f"CrossArm {__version__}"
    assert main(["--help"]) == 0
    assert "convert" in capsys.readouterr().out
    assert main(["convert", "--help"]) == 0
    assert "--keep-taught" in capsys.readouterr().out


def test_exe_command_line_exit_codes_match_the_crossarm_command(tmp_path, fixtures_dir, monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "crossarm.gui", None)
    source = tmp_path / "pick_and_place.mod"
    source.write_bytes((fixtures_dir / "rapid" / "pick_and_place.mod").read_bytes())
    assert main(["convert", str(source), "-o", str(tmp_path / "out")]) == 0
    assert (tmp_path / "out" / "MAIN.LS").exists()
    bad = tmp_path / "bad.mod"
    bad.write_text("MODULE B\nPROC p()\n  x := ;\nENDPROC\nENDMODULE\n", encoding="utf-8")
    assert main(["parse", str(bad)]) == 1
    assert main(["parse", str(tmp_path / "nope.mod")]) == 2
    assert main(["convert", "--no-such-option"]) == 2  # argparse usage error
    assert "usage: crossarm" in capsys.readouterr().err


def test_windowed_exe_without_streams_still_prints(monkeypatch):
    """A windowed exe started from Explorer has no console: sys.stdout is None, printing must not fail."""
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    monkeypatch.setattr("crossarm.app._attach_parent_console", lambda: False)
    _attach_console()
    try:
        assert sys.stdout is not None and sys.stderr is not None
        print("converted")
    finally:
        sys.stdout.close()
        sys.stderr.close()


def test_headless_conversion_of_dropped_files(tmp_path, fixtures_dir, monkeypatch, capsys):
    source = tmp_path / "pick_and_place.mod"
    source.write_bytes((fixtures_dir / "rapid" / "pick_and_place.mod").read_bytes())
    monkeypatch.setenv("CROSSARM_NO_GUI", "1")
    assert main([str(source)]) == 0
    assert (tmp_path / "crossarm_pick_and_place" / "MAIN.LS").exists()
    assert "3 programs" in capsys.readouterr().out


def test_target_fanuc_backup_dropped_on_the_icon_with_the_abb_one(tmp_path, fixtures_dir, monkeypatch, capsys):
    """What Windows passes when both backups are dropped on CrossArm.exe together."""
    source = tmp_path / "logic_and_io.mod"
    source.write_bytes((fixtures_dir / "rapid" / "logic_and_io.mod").read_bytes())
    target = tmp_path / "fanuc_target"
    target.mkdir()
    for ls in (fixtures_dir / "fanuc" / "roboguide_export").glob("*.LS"):
        (target / ls.name).write_bytes(ls.read_bytes())
    monkeypatch.setenv("CROSSARM_NO_GUI", "1")
    assert main([str(source), str(target)]) == 0
    out = capsys.readouterr().out
    assert "Existing FANUC programs: 6 read" in out
    assert "2 programs" in out  # the FANUC programs were read, not converted
    assert "| Taken |" in (tmp_path / "crossarm_logic_and_io" / "crossarm_report.md").read_text(encoding="utf-8")


def test_icon_data_is_valid_png_and_the_exe_icon_holds_every_size():
    """tools/make_icon.py writes both; a truncated file would only show as a blank icon."""
    import base64
    import struct

    from helpers import FIXTURES

    from crossarm._icon import PNG

    for size, data in PNG.items():
        raw = base64.b64decode(data)
        assert raw.startswith(b"\x89PNG\r\n\x1a\n")
        assert struct.unpack(">II", raw[16:24]) == (size, size)
    ico = (FIXTURES.parents[1] / "packaging" / "crossarm.ico").read_bytes()
    reserved, kind, count = struct.unpack("<HHH", ico[:6])
    assert (reserved, kind, count) == (0, 1, 7)
