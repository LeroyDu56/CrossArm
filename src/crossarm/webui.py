# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""The desktop window: the page in ui/, shown by WebView2 through pywebview (`pip install crossarm[gui]`, and built
into CrossArm.exe). window_state.py holds what the window knows and does; this module only carries it to the page.

    page -> Python   pywebview.state.call = {name, args}: an action of window_state.ACTIONS, never code nor a path
    Python -> page   CrossArm.update(snapshot), at most ten times a second

The page is one string: no web server, no port, no file read by the browser. Its policy (CSP) runs nothing but its own
script and loads nothing. WebView2 is told not to resolve any host name, so that it cannot reach a server by itself,
and any navigation is cancelled. What opens elsewhere (a report, a folder, the issue form) is opened by Windows.

launch() gives a reason instead of a window where this cannot work (no WebView2, no pywebview, CROSSARM_CLASSIC=1):
app.py then opens the Tk window of gui.py. pywebview's own fallback, the old Internet Explorer engine, is never used.
"""

import base64
import hashlib
import importlib.util
import json
import logging
import os
import sys
import threading
import webbrowser  # opens a page in the user's browser on their click: CrossArm itself sends nothing
from importlib import resources
from pathlib import Path

from crossarm import __version__
from crossarm.desktop import close_splash, open_in_explorer, sharp_on_high_dpi, show_in_folder
from crossarm.window_state import ACTIONS, HOW_IT_WORKS, ISSUE_URL, LICENCE_TEXT, WindowState

SIZE = (1144, 847)  # the window with its frame: 1128 x 808 for the page
# A 1366 x 768 screen at 150 % leaves 911 x 464 beside the taskbar: the window must fit in it.
MIN_SIZE = (716, 440)
READY_S = 40  # the page answers within 3 s; much later the first time an antivirus looks at a new CrossArm.exe
PUSH_S = 0.1  # between two updates of the page
CHECK = "CROSSARM_WINDOW_CHECK"  # a file: see check_file()
LINKS = frozenset({ISSUE_URL})  # the only pages the window opens, in the user's browser
WEBVIEW2 = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"  # the WebView2 Runtime, as Edge's updater registers it
DOTNET_462 = 394802
BROWSER_ARGUMENTS = (
    '--host-resolver-rules="MAP * ~NOTFOUND"'  # no host name resolves: nothing can be fetched or sent by name
    " --disable-background-networking --disable-component-update --disable-domain-reliability --disable-sync"
    " --no-pings --disable-features=msSmartScreenProtection"
)


def unavailable() -> str:
    """Why this window cannot open on this computer, '' when it can. Looked at before anything of pywebview is
    imported: without WebView2 it would switch to the Internet Explorer engine, and set that up in the registry."""
    if os.environ.get("CROSSARM_CLASSIC") == "1":
        return "CROSSARM_CLASSIC=1"
    if sys.platform != "win32":
        return "the main one needs Windows (WebView2)"
    if not webview2_version():
        return "the Microsoft Edge WebView2 Runtime is not installed"
    if importlib.util.find_spec("webview") is None:
        return "pywebview is not installed (pip install crossarm[gui])"
    return ""


def webview2_version() -> str:
    """The version of the WebView2 Runtime, '' when it is missing or .NET Framework is too old to show it."""
    if sys.platform != "win32":
        return ""
    import winreg

    def value(root: int, key: str, name: str) -> object:
        try:
            with winreg.OpenKey(root, key) as handle:
                return winreg.QueryValueEx(handle, name)[0]
        except OSError:
            return None

    release = value(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full", "Release")
    if not isinstance(release, int) or release < DOTNET_462:
        return ""
    for root, key in ((winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{WEBVIEW2}"),
                      (winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{WEBVIEW2}"),
                      (winreg.HKEY_CURRENT_USER, rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{WEBVIEW2}")):  # fmt: skip
        version = value(root, key, "pv")
        if isinstance(version, str) and version.split(".")[0].isdigit() and int(version.split(".")[0]) >= 86:
            return version
    return ""


def page(extra_script: str = "") -> str:
    """The page as one string, its scripts allowed by their hash. `extra_script` runs after it (tests)."""
    folder = resources.files("crossarm") / "ui"
    html, style, script = ((folder / name).read_text(encoding="utf-8") for name in ("index.html", "style.css", "app.js"))

    def allowed(text: str) -> str:
        return f"'sha256-{base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()}'"

    scripts = [script, *([extra_script] if extra_script else [])]
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"style-src {allowed(style)}; script-src {' '.join(map(allowed, scripts))}")  # fmt: skip
    return (html.replace("@@POLICY@@", policy).replace("@@STYLE@@", style)
            .replace("@@SCRIPT@@", "</script>\n<script>".join(scripts)))  # fmt: skip


def texts() -> dict:
    """What the page shows that never changes."""
    help_ = [paragraph.partition("\n")[::2] for paragraph in HOW_IT_WORKS.split("\n\n")]
    return {"help": help_, "licence": LICENCE_TEXT}


class Desktop:
    """window_state.Shell on this computer: the native dialogs of the window, Explorer, the user's browser."""

    def __init__(self) -> None:
        self.window = None
        self.last_folder = ""  # where the last choice was made

    def _choose(self, kind: str, **options) -> list[Path]:
        from webview import FileDialog

        chosen = self.window.create_file_dialog(FileDialog[kind], directory=self.last_folder, **options)
        paths = [Path(p) for p in chosen or ()]
        if paths:
            self.last_folder = str(paths[0].parent)
        return paths

    def pick_folder(self) -> Path | None:
        return next(iter(self._choose("FOLDER")), None)

    def pick_files(self, label: str, patterns: tuple[str, ...], several: bool) -> list[Path]:
        types = (f"{label} ({';'.join(patterns)})", "All files (*.*)")
        return self._choose("OPEN", allow_multiple=several, file_types=types)

    def open(self, path: Path) -> None:
        open_in_explorer(path)

    def show(self, path: Path) -> None:
        show_in_folder(path)

    def browse(self, url: str) -> None:
        if url in LINKS:
            webbrowser.open(url)


class _Problems(logging.Handler):
    """pywebview only logs that WebView2 did not start, and leaves an empty window: heard here."""

    def __init__(self, heard) -> None:
        super().__init__(logging.ERROR)
        self.heard = heard

    def emit(self, record: logging.LogRecord) -> None:
        first, _, cause = record.getMessage().partition("\n")
        if "WebView2 initialization failed" in first:  # then the .NET exception and its trace
            self.heard(f"WebView2 did not start: {cause.strip().splitlines()[0].split(' --->')[0] if cause.strip() else first}")


class Window:
    """The page in its window, for one run of the application."""

    def __init__(self, paths: list[Path]) -> None:
        self.paths = paths  # dropped on the exe icon: converted once the page is there
        self.desktop = Desktop()
        self.state = WindowState(self.desktop, self._changed)
        self.view = "source"  # the input the page shows: files dropped on some of them are for them
        self.problem = ""  # why the page never came up
        self.settled = threading.Event()  # the page is up, or it never will be
        self.closed = threading.Event()
        self._news = threading.Event()

    # -- the page's calls ------------------------------------------------------

    def called(self, _kind: object, key: str, call: object) -> None:
        """An action asked by the page (pywebview runs this in a thread of its own: a dialog may block it)."""
        if key != "call" or not isinstance(call, dict):
            return
        name, args = call.get("name"), list(call.get("args") or ())
        if name == "ready":
            self._ready()
        elif name == "at":
            self.view = str(args[0]) if args else "source"
        elif name in ACTIONS:
            try:
                self.state.act(name, args)
            except (TypeError, KeyError, ValueError):  # not an action as the page makes them: ignored
                logging.getLogger("crossarm").exception("window action %s", name)

    def _ready(self) -> None:
        if self.settled.is_set():
            return
        self.window.run_js(f"CrossArm.texts({json.dumps(texts())})")
        self.settled.set()
        self._changed()
        close_splash()
        if check := check_file():
            check.write_text("ok\n", encoding="utf-8")
            self.window.destroy()
        elif self.paths:
            self.state.drop(self.paths, convert=True)

    def dropped(self, _sender: object, event: object) -> None:
        """Files dropped in the page: WebView2 gives their real paths beside the message."""
        paths = [Path(str(item.Path)) for item in event.AdditionalObjects or () if getattr(item, "Path", None)]
        if paths:  # not here: this is the thread drawing the window
            threading.Thread(target=self.state.drop, args=(paths, self.view), daemon=True).start()

    # -- to the page --------------------------------------------------------------

    def _changed(self) -> None:
        self._news.set()

    def _push(self) -> None:
        self.settled.wait()
        while not self.closed.is_set():
            self._news.wait()
            self._news.clear()
            if self.closed.is_set() or self.problem:
                return
            self.window.run_js(f"CrossArm.update({json.dumps(self.state.snapshot())})")
            self.closed.wait(PUSH_S)

    # -- the native window ----------------------------------------------------------

    def _before_show(self) -> None:
        """On the thread of the native window, once its WebView2 control exists."""
        view = self.window.native.webview

        def navigating(_sender: object, event: object) -> None:
            if not str(event.Uri).startswith(("data:text/html", "about:blank")):  # the page itself
                event.Cancel = True

        def started(_sender: object, event: object) -> None:
            if event.IsSuccess:
                settings = view.CoreWebView2.Settings
                if hasattr(settings, "IsReputationCheckingRequired"):  # SmartScreen: a request to Microsoft
                    settings.IsReputationCheckingRequired = False
                settings.IsZoomControlEnabled = False

        view.NavigationStarting += navigating
        view.WebMessageReceived += self.dropped
        view.CoreWebView2InitializationCompleted += started

    def _watch(self) -> None:
        """Close a window whose page does not come up: the Tk window opens instead."""
        if not self.settled.wait(READY_S):
            self._give_up(f"WebView2 did not show the page within {READY_S} s")
        if self.problem:
            self.window.destroy()

    def _give_up(self, why: str) -> None:
        if not self.settled.is_set():
            self.problem = why
            self.settled.set()

    def _closed(self) -> None:
        self.closed.set()
        self.settled.set()
        self._news.set()

    def run(self) -> str:
        """Show the window until it is closed; '' or why it could not open."""
        os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = BROWSER_ARGUMENTS
        import webview
        from webview.platforms import winforms

        if winforms.renderer != "edgechromium":
            return f"pywebview would use {winforms.renderer}, not WebView2"
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = False
        webview.settings["ALLOW_FILE_URLS"] = False
        width, height = fit(SIZE, work_area())
        self.window = webview.create_window(
            f"CrossArm {__version__}", html=page(), width=width, height=height, min_size=MIN_SIZE,
            background_color="#F3F4F6", text_select=True, hidden=check_file() is not None)  # fmt: skip
        self.desktop.window = self.window
        self.window.state += self.called
        self.window.events.before_show += self._before_show
        self.window.events.closed += self._closed
        problems = _Problems(self._give_up)
        logging.getLogger("pywebview").addHandler(problems)
        threading.Thread(target=self._push, daemon=True).start()
        threading.Thread(target=self._watch, daemon=True).start()
        try:
            webview.start(gui="edgechromium", http_server=False, private_mode=True)
        finally:
            logging.getLogger("pywebview").removeHandler(problems)
            self._closed()
        return self.problem


def work_area() -> tuple[int, int]:
    """(width, height) of the main screen less the taskbar, in the units of SIZE (96 to an inch)."""
    import ctypes
    from ctypes import wintypes

    rect = wintypes.RECT()
    if not ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rect), 0):  # SPI_GETWORKAREA
        return SIZE
    scale = ctypes.windll.user32.GetDpiForSystem() / 96
    return int((rect.right - rect.left) / scale), int((rect.bottom - rect.top) / scale)


def fit(size: tuple[int, int], room: tuple[int, int]) -> tuple[int, int]:
    """The window's size within the room of the screen, never under MIN_SIZE."""
    return max(MIN_SIZE[0], min(size[0], room[0])), max(MIN_SIZE[1], min(size[1], room[1]))


def check_file() -> Path | None:
    """CROSSARM_WINDOW_CHECK=<file>: open the window unseen, write "ok" in the file once its page has answered, and
    close (tests, and the release's check of CrossArm.exe). app.py writes there why the window could not open."""
    return Path(os.environ[CHECK]) if os.environ.get(CHECK) else None


def launch(paths: list[Path] | None = None) -> str:
    """Show the window until it is closed. Returns '' then, or why it could not open: nothing was converted."""
    reason = unavailable()
    if reason:
        return reason
    try:
        sharp_on_high_dpi()
        return Window(list(paths or ())).run()
    except Exception as exc:  # noqa: BLE001 - whatever stops this window, the Tk one can still open
        return f"{type(exc).__name__}: {exc}"
