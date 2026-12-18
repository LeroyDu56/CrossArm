# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""What a user can send when something goes wrong: the conversion log and the error report."""

import platform
import sys

import pytest

from crossarm import __version__, diagnose
from crossarm.pipeline import run
from crossarm.support import environment, operating_system, write_error_report


def test_every_conversion_leaves_a_log_next_to_its_report(tmp_path, fixtures_dir):
    source = tmp_path / "pick_and_place.mod"
    source.write_bytes((fixtures_dir / "rapid" / "pick_and_place.mod").read_bytes())
    result = run([source], log=lambda _: None)
    log = (result.folder / "crossarm_log.txt").read_text(encoding="utf-8")
    assert f"CrossArm {__version__}" in log
    assert f"input: {source}" in log
    assert "target FANUC backup: none" in log
    assert "files: 3 programs, 3 TODO, 5 warnings" in log  # what the conversion said, as it said it


def test_a_backup_log_sits_above_the_task_folders(tmp_path):
    from test_backup import make_backup

    result = run([make_backup(tmp_path / "Cell")], log=lambda _: None)
    assert (result.folder / "crossarm_log.txt").exists()
    assert "T_ROB2: 1 programs" in (result.folder / "crossarm_log.txt").read_text(encoding="utf-8")


def test_an_error_report_keeps_the_whole_traceback(tmp_path):
    def inner():
        raise KeyError("missing piece")

    try:
        inner()
    except KeyError as exc:
        path = write_error_report(exc, {"stage": "convert", "input": "cell.mod"}, tmp_path)
    text = path.read_text(encoding="utf-8")
    assert path.name == "crossarm_error.txt"
    assert environment() in text
    assert "stage: convert" in text and "input: cell.mod" in text
    assert "in inner" in text and "KeyError: 'missing piece'" in text


def test_environment_names_the_version_and_the_system():
    text = environment()
    assert text.startswith(f"CrossArm {__version__} · Python ")


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_the_system_is_named_without_a_wmi_query(monkeypatch):
    """platform asks WMI, in a thread CPython leaves running past its timeouts: the log and the diagnostic read
    sys.getwindowsversion() instead, and name the system and its release as platform does."""
    system, release = platform.system(), platform.release()  # before WMI is barred: platform caches them
    if sys.version_info < (3, 12):  # platform asks no WMI before 3.12, and names Windows 11 "10" (its 10.0 kernel)
        system, release = "Windows", operating_system()[1]

    def no_wmi(*_args):
        raise AssertionError("WMI queried")

    monkeypatch.setattr(platform, "_wmi_query", no_wmi, raising=False)  # Python 3.12 on
    monkeypatch.setattr(platform, "uname", no_wmi)
    monkeypatch.setattr(platform, "platform", no_wmi)
    assert operating_system() == (system, release)
    windows = sys.getwindowsversion()
    assert f" · {system}-{release}-{windows.major}.{windows.minor}.{windows.build}-SP" in environment()
    diag = diagnose.environment()
    assert (diag["os"], diag["os_release"]) == (system, release)
