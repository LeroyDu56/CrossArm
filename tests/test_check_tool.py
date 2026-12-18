# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""tools/check.py: what its one-line verdicts say of the pytest output."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import check

FAULT = """........
Windows fatal exception: access violation

Current thread 0x00004a10 (most recent call first):
  File "C:\\x\\Lib\\platform.py", line 340 in _wmi_query
  File "C:\\x\\tests\\test_diagnose.py", line 60 in test_the_conversion_counts_are_those_of_convert
........
"""


def test_a_native_exception_printed_by_faulthandler_is_said_even_when_every_test_passed():
    """pytest's faulthandler prints a Windows exception raised in native code even when that code handles it and
    the tests go on: said on the verdict line (the test running then), not taken for a failure."""
    verdict, detail = check._summary("pytest", 0, FAULT + "===== 12 passed in 3.00s =====\n")
    assert verdict.startswith("12 passed in 3.00s") and "access violation" in verdict
    assert "test_the_conversion_counts_are_those_of_convert" in verdict and detail == []


def test_a_crash_that_stopped_pytest_is_shown_with_the_test_running():
    verdict, detail = check._summary("pytest", 3221225477, FAULT)
    assert verdict.startswith("crashed: Windows fatal exception: access violation")
    assert detail == ["Windows fatal exception: access violation in test_the_conversion_counts_are_those_of_convert"]


def test_a_clean_run_says_only_the_totals():
    assert check._summary("pytest", 0, "....\n===== 4 passed in 1.00s =====\n") == ("4 passed in 1.00s", [])
