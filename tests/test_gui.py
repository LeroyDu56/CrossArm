# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""The desktop window, driven through its states.

What the window says is tested without a display in test_summary_text.py; this drives
the window itself — steps, conversion, result panel, errors — where a display exists
(Windows CI, a developer machine). A name clash that would have crashed the result
panel on its first warning was found by reading the code: these tests would have
caught it. Skipped where Tk cannot open a window.
"""

import gc
import os
import shutil
import time
import tkinter as tk
from pathlib import Path

import pytest
from test_backup import make_backup
from test_summary_text import tool_rack


@pytest.fixture(scope="module")
def window():
    """One window for the module, as the application has one per process. Creating and
    destroying a Tcl interpreter per test fails now and then on Windows ("invalid command
    name tcl_findLibrary"), which would make these tests flaky for no fault of crossarm."""
    from crossarm import gui

    try:
        app = gui.App()
    except tk.TclError as exc:
        if os.environ.get("CROSSARM_REQUIRE_GUI") == "1":  # set on Windows CI: skipping there would hide a gap
            raise
        pytest.skip(f"no display for Tk: {exc}")
    app.withdraw()
    yield app
    # Free the Tk images on the main thread: left to the garbage collector, they may be
    # deleted later from a worker thread, which Tk refuses.
    app._icons, app._logo = [], None
    gc.collect()
    app.destroy()


@pytest.fixture
def app(window, monkeypatch):
    """The window as it is when it has just opened."""
    from crossarm import gui

    errors: list[str] = []
    monkeypatch.setattr(gui.messagebox, "showerror", lambda _title, message: errors.append(message))
    opened: list[str] = []  # no test opens a browser: the URLs the window would open are recorded instead
    monkeypatch.setattr(gui.webbrowser, "open", lambda url, *_args, **_kw: opened.append(url))
    window.opened = opened  # type: ignore[attr-defined]
    while not window.messages.empty():
        window.messages.get()
    for child in window.winfo_children():
        if isinstance(child, tk.Toplevel):
            child.destroy()
    window.source = window.target = window.mapping = window.last = window.log_window = window.tp_robot = None
    window.move_choices = {}
    window.keep, window.keep_check = [], None
    window.karel.set(False)
    window.with_pack.set(False)
    window.busy = window.convert_after_inspection = False
    window.step_source.status.config(text="")
    window._show_what_you_get()
    window._refresh()
    window.errors = errors  # type: ignore[attr-defined]
    return window


def settle(app, timeout: float = 30) -> None:
    """Let the background thread finish and the window process its messages."""
    end = time.time() + timeout
    while time.time() < end:
        app.update()
        if not app.busy and app.messages.empty():
            break
        time.sleep(0.02)
    for _ in range(3):
        app.update()
    assert not app.busy, "the window is still busy"


def texts(widget: tk.Misc) -> list[str]:
    found = []
    for child in widget.winfo_children():
        if "text" in child.keys() and child.cget("text"):  # noqa: SIM118 - a Tk widget, not a dict
            found.append(str(child.cget("text")))
        found += texts(child)
    return found


@pytest.fixture
def fanuc_robot(tmp_path, fixtures_dir):
    folder = tmp_path / "fanuc_robot"
    shutil.copytree(fixtures_dir / "fanuc" / "roboguide_export", folder)
    return folder


@pytest.fixture
def module(tmp_path, fixtures_dir):
    path = tmp_path / "pick_and_place.mod"
    path.write_bytes((fixtures_dir / "rapid" / "pick_and_place.mod").read_bytes())
    return path


def test_nothing_can_start_before_step_1(app):
    assert str(app.convert_button["state"]) == "disabled"
    assert "○  Nothing chosen yet." in app.step_source.status.cget("text")
    assert "What you will get" in texts(app.right)


def test_choosing_the_abb_input_says_what_was_found_and_enables_convert(app, module):
    app.choose_source([module])
    settle(app)
    assert app.step_source.status.cget("text").startswith("✔  1 RAPID module (pick_and_place).")
    assert str(app.convert_button["state"]) == "normal"
    assert app.last is None  # nothing converted yet


def test_convert_shows_the_result_in_plain_words(app, module, fanuc_robot):
    app.choose_source([module])
    settle(app)
    app._set_target([fanuc_robot])
    settle(app)
    assert app.step_target.status.cget("text").startswith("✔  fanuc_robot: 6 programs read.")
    app.convert()
    settle(app)
    shown = texts(app.right)
    assert "Conversion done" in shown and "Saved in crossarm_pick_and_place, next to your input." in shown
    assert ["3", "2", "3"] == [t for t in shown if t.isdigit()]  # programs, ready as is, items to review
    assert any(t.startswith("Numbers already used on the FANUC robot were left free") for t in shown)
    assert app.convert_button.cget("text") == "Convert again"


def test_the_karel_step_is_a_box_converting_with_karel(app, tmp_path, monkeypatch):
    from crossarm import gui
    from crossarm.fanuc import ktrans

    assert app.step_karel.status.cget("text").startswith("○  Off: what TP cannot compute stays TODO")
    monkeypatch.setattr(gui, "find_ktrans", lambda: None)
    monkeypatch.setattr(ktrans, "find_ktrans", lambda: None)
    app.karel.set(True)
    app._refresh()
    assert app.step_karel.status.cget("text") == "✖  On: the KAREL folder holds the programs called, as .kl to compile" \
                                                  " (FANUC ktrans not found)."  # fmt: skip
    rapid = tmp_path / "KP.mod"
    rapid.write_text("MODULE KP\n  VAR pose pA;\n  VAR num n:=5;\n  PROC Main()\n    n:=n+1;\n"
                     "    pA:=[[n,0,100],[1,0,0,0]];\n    pA:=PoseMult(pA,pA);\n  ENDPROC\nENDMODULE\n", encoding="ascii")
    app.choose_source([rapid])
    settle(app)
    app.convert()
    settle(app)
    assert (tmp_path / "crossarm_KP" / "KAREL" / "ca_posemult.kl").is_file()
    assert any(t.startswith("KAREL programs CA_POSEMULT in the KAREL folder") for t in texts(app.right))


def test_warnings_are_drawn_without_error(app, tmp_path):
    """The result path that a name clash (a colour called WARN) would have crashed."""
    app.choose_source([tool_rack(tmp_path, 12, broken=True)])
    settle(app)
    app.convert()
    settle(app)
    shown = texts(app.right)
    assert "⚠" in shown
    assert any(t.startswith("Set the payload of 12 tools") for t in shown)


def test_moves_inside_routines_are_chosen_in_the_window(app, tmp_path):
    """Ticking a routine converts its calls as moves, without editing the mapping file by hand."""
    source = tmp_path / "cell.mod"
    source.write_text("\n".join([
        "MODULE M",
        "CONST robtarget pHome:=[[600,0,900],[0,1,0,0],[0,0,0,0],[9E9,9E9,9E9,9E9,9E9,9E9]];",
        "VAR bool bSideB;",
        "PROC main()", *["  MoveLSide pHome,v500,z10,tool0;"] * 3, "ENDPROC",
        "PROC MoveLSide(robtarget ToPoint,speeddata Speed,zonedata Zone,PERS tooldata Tool,\\PERS wobjdata WObj)",
        "  VAR robtarget Target;", "  Target:=ToPoint;",
        "  IF bSideB Target:=Flip(ToPoint);",
        "  MoveL Target,Speed,Zone,Tool\\WObj?WObj;",
        "ENDPROC", "ENDMODULE", "",
    ]), encoding="utf-8")  # fmt: skip
    app.choose_source([source])
    settle(app)
    app.convert()
    settle(app)
    assert app.last.todo == 3
    assert "Moves inside routines: choose which to convert..." in texts(app.right)
    app.choose_move_routines()
    app.update()
    shown = texts(app.move_dialog)
    assert "MoveLSide  →  MoveL    (3 moves)" in shown
    assert any(t.startswith("Also: changes the point: Target:=Flip(ToPoint)") for t in shown)
    checkbox = next(w for w in app.move_dialog.winfo_children()[0].winfo_children() if isinstance(w, tk.Checkbutton))
    checkbox.invoke()
    next(w for w in texts_widgets(app.move_dialog) if w.cget("text") == "Convert again").invoke()
    settle(app)
    assert app.move_choices == {"MOVELSIDE": True}
    assert app.last.todo == 0
    # The choice is kept in the mapping file written with the result, for the next run.
    mapping = app.last.folder / "crossarm_mapping.json"
    assert '"MoveLSide": true' in mapping.read_text(encoding="utf-8")


def texts_widgets(widget: tk.Misc) -> list[tk.Misc]:
    found = []
    for child in widget.winfo_children():
        if "text" in child.keys():  # noqa: SIM118 - a Tk widget, not a dict
            found.append(child)
        found += texts_widgets(child)
    return found


def test_a_backup_with_several_tasks_offers_each_report(app, tmp_path):
    app.choose_source([make_backup(tmp_path / "Cell")])
    settle(app)
    app.convert()
    settle(app)
    button = app.report_button
    assert isinstance(button, tk.Menubutton) and button.cget("text") == "Open report ▾"
    menu = app.nametowidget(button["menu"])
    assert [menu.entrycget(i, "label") for i in range(menu.index("end") + 1)] == ["T_ROB1", "T_ROB2"]


def test_an_input_without_rapid_is_refused_on_its_step(app, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    app.choose_source([empty])
    settle(app)
    assert app.step_source.status.cget("text").startswith("✖  No RAPID module found")
    assert str(app.convert_button["state"]) == "disabled"


def test_both_backups_dropped_on_the_icon_are_converted_straight_away(app, module, fanuc_robot):
    app.choose_source([module, fanuc_robot], True)
    settle(app)
    assert app.target == [fanuc_robot]
    assert app.last is not None and app.last.controller is not None


def test_an_unexpected_error_keeps_its_traceback_and_says_where(app, module, monkeypatch, tmp_path):
    from crossarm import pipeline

    def boom(*args, **kwargs):
        raise RuntimeError("simulated bug")

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "appdata"))
    app.choose_source([module])
    settle(app)
    monkeypatch.setattr(pipeline, "run", boom)
    app.convert()
    settle(app)
    [message] = app.errors
    report = tmp_path / "appdata" / "CrossArm" / "crossarm_error.txt"
    assert "unexpected error (RuntimeError): simulated bug" in message
    assert str(report) in message
    assert "RuntimeError: simulated bug" in report.read_text(encoding="utf-8")


def test_log_and_help_windows_open(app, module):
    app.choose_source([module])
    settle(app)
    app.convert()
    settle(app)
    app.show_log()
    app.show_help()
    app.update()
    titles = [w.title() for w in app.winfo_children() if isinstance(w, tk.Toplevel)]
    assert titles == ["CrossArm - conversion log", "How CrossArm works"]
    assert "RAPID files 'pick_and_place': 1 task(s)" in app.log_window.view.get("1.0", "end")  # type: ignore[union-attr]


def test_the_output_folder_is_written_next_to_the_input(app, module):
    app.choose_source([module])
    settle(app)
    app.convert()
    settle(app)
    folder = Path(app.last.folder)
    assert folder.parent == module.parent
    assert (folder / "crossarm_log.txt").exists()
    assert not (folder / "PACK").exists() and app.last.pack is None  # the box is off by default


def test_the_commissioning_pack_box_writes_the_pack(app, module):
    assert app.pack_box in app.inputs
    app.with_pack.set(True)
    app.choose_source([module])
    settle(app)
    app.convert()
    settle(app)
    pack = Path(app.last.folder) / "PACK"
    assert app.last.pack == pack and (pack / "README.txt").is_file() and (pack / "CHECKLIST.html").is_file()
    assert any(t.startswith("Commissioning pack: the PACK folder in it") for t in texts(app.right))


def test_a_licence_file_is_installed_from_the_window(app, tmp_path, monkeypatch):
    from datetime import date

    from crossarm import gui
    from crossarm import licence as lic

    secret = bytes(range(32))  # test key: licences signed with it are only valid while patched in
    monkeypatch.setattr(lic, "PUBLIC_KEY", lic.public_key(secret))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "appdata"))
    monkeypatch.delenv("CROSSARM_LICENCE", raising=False)
    app.licence = lic.current()
    app._show_licence_status()
    assert app.licence_link.cget("text") == "Evaluation copy"
    source = tmp_path / "crossarm.licence"
    source.write_text(lic.issue(secret, "ACME Robotics", "RC-1", date(2099, 1, 1)), encoding="utf-8")
    monkeypatch.setattr(gui.filedialog, "askopenfilename", lambda **_: str(source))
    app.show_licence()
    app.update()
    assert "Evaluation copy" in texts(app.licence_dialog)[0]
    next(w for w in texts_widgets(app.licence_dialog) if w.cget("text") == "Install a licence file...").invoke()
    app.update()
    assert app.licence_link.cget("text") == "Licensed"
    assert (tmp_path / "appdata" / "CrossArm" / "crossarm.licence").is_file()
    assert any(t.startswith("Installed in") for t in texts(app.licence_dialog))
    app.licence = lic.LicenceStatus(None)  # the window is shared by the module's tests
    app._show_licence_status()


def test_the_tp_step_says_at_once_when_maketp_or_the_robot_is_missing(app, tmp_path, monkeypatch):
    from crossarm import gui
    from crossarm.fanuc import maketp

    assert app.step_tp.status.cget("text") == "○  Not set: only .LS programs are written."
    monkeypatch.setattr(gui, "find_maketp", lambda: None)
    app.set_tp_robot(tmp_path)
    assert app.tp_robot is None and app.step_tp.status.cget("text").startswith("✖  Not usable: FANUC MakeTP not found")
    monkeypatch.setattr(gui, "find_maketp", lambda: tmp_path / "maketp.exe")
    app.set_tp_robot(tmp_path)
    assert app.tp_robot is None and "nor a robot.ini" in app.step_tp.status.cget("text")
    (tmp_path / "Robot_1").mkdir()
    (tmp_path / "Robot_1" / "frvirt.dat").write_text("V10.10270\n", encoding="ascii")
    app.set_tp_robot(tmp_path / "Robot_1")
    assert app.tp_robot == tmp_path / "Robot_1" and app.step_tp.status.cget("text").startswith("✔  Robot_1: .TP files")
    assert maketp.check_robot(tmp_path) == ""
    app.forget_tp_robot()
    assert app.tp_robot is None


def test_step_5_says_what_it_found_and_the_result_how_many_points_were_kept(app, tmp_path):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    from make_taught_probe import PROBE, PROGRAM, module

    robot = tmp_path / "robot"
    robot.mkdir()
    shutil.copy(PROBE / "results" / f"{PROGRAM}.robot.LS", robot / f"{PROGRAM}.LS")
    source = tmp_path / "KeepProbe.mod"
    source.write_bytes(module(2).encode("ascii"))
    assert app.step_keep.status.cget("text") == "○  Not set: every point is written as the ABB's, theoretical."
    app.add_keep([robot])
    settle(app)
    assert app.step_keep.status.cget("text").startswith("✖  robot: 1 robot program read. No crossarm_points.json")
    app.add_keep([PROBE / "v1"])  # added to what step 5 holds
    settle(app)
    assert app.keep == [robot, PROBE / "v1"]
    assert app.step_keep.status.cget("text") == (
        "✔  robot, v1: 1 robot program read. Earlier conversion: crossarm_points.json found (3 points).")
    app.choose_source([source])
    settle(app)
    app.convert()
    settle(app)
    shown = texts(app.right)
    assert "1 point kept, 1 to touch up again" in shown
    assert app.last is not None and app.last.tasks[0].result.taught is not None
    app.forget_keep()
    assert app.keep == [] and "Not set" in app.step_keep.status.cget("text")


def test_the_steps_scroll_and_convert_stays_in_view_on_a_short_window(app):
    from crossarm import gui

    assert gui.fit_height(720, 200, 1150, 1.0) == 924  # grown to every step
    assert gui.fit_height(720, 200, 728, 1.0) == 688  # a 1366 x 768 screen: within it, the steps scroll
    assert gui.fit_height(720, -30, 1150, 1.0) == 720
    app.deiconify()  # withdrawn for the other tests: nothing is laid out unless shown
    try:
        app.geometry("1000x520")
        app.update()
        assert app.steps.bar.winfo_ismapped()  # the five steps do not fit: they scroll
        button = app.convert_button
        assert button.winfo_ismapped()
        assert button.winfo_rooty() + button.winfo_height() <= app.winfo_rooty() + app.winfo_height()
    finally:
        app.withdraw()



def test_every_step_title_and_tag_fit_on_a_narrow_window(app):
    """At 820 x 560, the smallest window the steps are drawn for, no step's tag is cut (step 5's was, up to 1.7)."""
    app.deiconify()
    try:
        app.geometry("820x560")
        for _ in range(5):
            app.update()
        steps = [app.step_source, app.step_target, app.step_mapping, app.step_tp, app.step_keep, app.step_karel]
        for step in steps:
            head = step.frame.winfo_children()[0].winfo_children()[0]
            tag = [w for w in head.winfo_children() if isinstance(w, tk.Label)][-1]
            assert tag.winfo_x() + tag.winfo_reqwidth() <= head.winfo_width(), tag.cget("text")
    finally:
        app.withdraw()


def test_the_diagnostic_report_is_written_shown_and_only_the_issue_form_is_opened(app, module):
    from crossarm import diagnose, gui

    assert not app.diag_link.winfo_manager()  # nothing to diagnose before step 1
    app.choose_source([module])
    settle(app)
    assert app.diag_link.winfo_manager() == "pack" and app.diag_link.cget("text") == "Create diagnostic report..."
    app.create_diagnostic()
    settle(app)
    folder = module.parent / "crossarm_diag_pick_and_place"
    md = folder / diagnose.DIAG_MD
    assert md.exists() and (folder / diagnose.DIAG_JSON).exists()
    assert not list(module.parent.glob("crossarm_pick_and_place*"))  # no program written next to the input
    dialog = app.diag_dialog
    assert dialog.title() == "Diagnostic report"
    shown = dialog.view.get("1.0", "end-1c")
    assert shown == md.read_text(encoding="utf-8") and "pick_and_place" not in shown  # what is sent, as written
    assert app.opened == []  # nothing opened on its own
    app.open_issue()
    assert app.opened == [gui.ISSUE_URL]
    assert gui.ISSUE_URL.endswith("/issues/new?template=diagnostic_report.yml")  # no data in the URL
    assert "Diagnostic report written in crossarm_diag_pick_and_place" in app.state_label.cget("text")


def test_an_anonymized_copy_is_written_from_the_diagnostic_window(app, module, monkeypatch):
    from crossarm import anonymize, gui

    shown: list[str] = []
    monkeypatch.setattr(gui.messagebox, "showinfo", lambda _title, message: shown.append(message))
    app.choose_source([module])
    settle(app)
    app.create_anonymized()
    settle(app)
    archive = module.parent / "crossarm_anonymized.zip"
    assert archive.exists() and app.errors == []
    assert len(shown) == 1 and anonymize.LIMIT in shown[0] and "Nothing has been sent" in shown[0]
    assert app.opened == []


def test_the_result_panel_offers_the_diagnostic_report(app, module):
    app.choose_source([module])
    settle(app)
    app.convert()
    settle(app)
    assert "Create diagnostic report..." in texts(app.right)
    assert app.diag_link.winfo_manager() == "pack"
