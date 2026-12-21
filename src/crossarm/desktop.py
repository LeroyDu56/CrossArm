# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""What both windows (webui.py, and gui.py where WebView2 is missing) ask of the desktop: no interface code here."""

import os
import subprocess
import sys
from pathlib import Path


def open_in_explorer(path: Path) -> None:
    """Open a folder, or a file with the program the user opens it with."""
    if sys.platform == "win32":
        os.startfile(path)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])


def show_in_folder(path: Path) -> None:
    """Open the folder of a file with the file selected."""
    if sys.platform == "win32":
        # One string: Explorer parses its own command line, and quotes around "/select,..." as a whole break it.
        subprocess.Popen(f'explorer /select,"{path}"')
    else:
        open_in_explorer(path.parent)


def sharp_on_high_dpi() -> None:
    """Without this, Windows scales the window as a bitmap on 125-150 % displays: blurry text."""
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
            # Own taskbar entry and icon, instead of being grouped under python.exe.
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("crossarm.desktop")
        except (AttributeError, OSError):
            pass


def close_splash() -> None:
    """CrossArm.exe shows a splash image the moment it is launched, while it unpacks (2 to 3 s
    with nothing on screen otherwise, and users launch it again). Close it once the window
    is up. pyi_splash only exists in an executable built with PyInstaller --splash."""
    try:
        import pyi_splash  # type: ignore[import-not-found]
    except ImportError:
        return
    pyi_splash.close()
