# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""The window's page (ui/) as one string, how it opens, and how it looks at every size (in a headless Edge)."""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import window_page

from crossarm import webui
from crossarm.window_state import ACTIONS, PICKS

UI = Path(webui.__file__).parent / "ui"


def test_the_page_is_one_string_that_loads_nothing():
    page = webui.page()
    assert "@@" not in page
    policy = re.search(r'Content-Security-Policy" content="([^"]+)"', page)[1]
    assert "default-src 'none'" in policy and "unsafe" not in policy and "http" not in policy and "*" not in policy
    addresses = set(re.findall(r"""https?://[^\s'"<]+""", page))
    assert addresses == {"http://www.w3.org/2000/svg"}  # a name, not an address
    assert not re.search(r"<(?:link|img|iframe|script src)|@import|url\(|fetch\(|XMLHttpRequest|WebSocket", page)


def test_text_of_a_backup_can_only_be_shown_as_text():
    script = (UI / "app.js").read_text(encoding="utf-8")
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|DOMParser|srcdoc|eval\(|new Function", script)


def test_the_page_only_asks_for_what_exists():
    script = (UI / "app.js").read_text(encoding="utf-8")
    asked = set(re.findall(r"send\('(\w+)'", script)) | set(re.findall(r"'(set_\w+)'", script))
    assert asked - {"ready", "at"} == set(ACTIONS)
    picks = set(re.findall(r"\['(\w+)', '[^']+…'", script)) | set(re.findall(r"send\('pick', '(\w+)'\)", script))
    assert picks == set(PICKS)


@pytest.mark.parametrize(("platform", "webview2", "found", "reason"), [
    ("linux", "", True, "needs Windows"), ("win32", "", True, "WebView2 Runtime is not installed"),
    ("win32", "120.0", False, "pywebview is not installed"), ("win32", "120.0", True, ""),
])  # fmt: skip
def test_the_window_gives_a_reason_where_it_cannot_open(monkeypatch, platform, webview2, found, reason):
    monkeypatch.delenv("CROSSARM_CLASSIC", raising=False)
    monkeypatch.setattr(webui.sys, "platform", platform)
    monkeypatch.setattr(webui, "webview2_version", lambda: webview2)
    monkeypatch.setattr(webui.importlib.util, "find_spec", lambda name: object() if found else None)
    assert reason in webui.unavailable() and bool(webui.unavailable()) == bool(reason)
    monkeypatch.setenv("CROSSARM_CLASSIC", "1")
    assert webui.launch([]) == "CROSSARM_CLASSIC=1"


def test_any_error_opening_the_window_is_a_reason_too(monkeypatch):
    def fail(_self):
        raise RuntimeError("no .NET")

    monkeypatch.setattr(webui, "unavailable", lambda: "")
    monkeypatch.setattr(webui, "sharp_on_high_dpi", lambda: None)
    monkeypatch.setattr(webui.Window, "run", fail)
    assert webui.launch([]) == "RuntimeError: no .NET"


def test_the_window_fits_a_small_screen():
    assert webui.fit(webui.SIZE, (1920, 1032)) == webui.SIZE
    assert webui.fit(webui.SIZE, (911, 464)) == (911, 464)  # 1366 x 768 at 150 %, less the taskbar
    assert webui.fit(webui.SIZE, (640, 400)) == webui.MIN_SIZE


def test_only_the_issue_form_opens_in_the_browser(monkeypatch):
    opened = []
    monkeypatch.setattr(webui.webbrowser, "open", opened.append)
    desktop = webui.Desktop()
    desktop.browse("https://example.com/")
    desktop.browse(webui.ISSUE_URL)
    assert opened == [webui.ISSUE_URL] and webui.ISSUE_URL.endswith("?template=diagnostic_report.yml")  # no data in it


@pytest.mark.skipif(bool(webui.unavailable()), reason=f"no main window here: {webui.unavailable()}")
def test_the_real_window_opens_and_a_broken_webview2_is_said(tmp_path):
    """Unseen: CROSSARM_WINDOW_CHECK. Its page answers through the bridge, then it closes."""
    import os

    def run(name: str, **env: str) -> tuple[int, str]:
        done = subprocess.run([sys.executable, "-m", "crossarm.app"], timeout=60, check=False, capture_output=True, env={
            **os.environ, webui.CHECK: str(tmp_path / name), "PYTHONPATH": str(UI.parents[1]), **env})  # fmt: skip
        return done.returncode, (tmp_path / name).read_text(encoding="utf-8").strip()

    assert run("opened") == (0, "ok")
    code, reason = run("broken", WEBVIEW2_BROWSER_EXECUTABLE_FOLDER=str(tmp_path / "nothing"))
    assert code == 1 and reason.startswith("WebView2 did not start: ")


@pytest.fixture(scope="module")
def states(tmp_path_factory, request):
    if window_page.edge() is None:
        pytest.skip("Microsoft Edge is not installed")
    folder = tmp_path_factory.mktemp("cells")
    fixtures = Path(__file__).parent / "fixtures"
    robot = shutil.copytree(fixtures / "fanuc" / "roboguide_export", folder / "fanuc_robot")
    return window_page.states(Path(shutil.copy(fixtures / "rapid" / "pick_and_place.mod", folder)), Path(robot))


@pytest.mark.parametrize("scale", [1, 1.25, 1.5])
def test_nothing_is_cut_or_out_of_view_at_any_size(states, scale, tmp_path):
    found = window_page.problems(states, window_page.SIZES, scale, tmp_path)
    assert not found, "\n".join(found[:20])


def test_the_check_sees_a_text_that_does_not_fit(states, tmp_path):
    """The check above is worth something only if it fails when it should."""
    broken = {"wide": {"state": {**states["empty"]["state"], "version": "1.18.0" * 40}},
              "tall": {"state": {**states["empty"]["state"], "status": {"kind": "idle", "text": "word " * 900}}}}  # fmt: skip
    found = window_page.problems(broken, [(1128, 808)], 1, tmp_path)
    assert any("wide: past the side" in problem for problem in found) and any("tall: past the bottom" in problem for problem in found)
