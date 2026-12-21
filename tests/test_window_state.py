# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""What the desktop window knows and does, without its page (window_state.py)."""

import json
import shutil
from pathlib import Path

import pytest
from test_backup import make_backup
from window_page import NoShell

from crossarm import window_state
from crossarm.window_state import ACTIONS, ISSUE_URL, PICKS, WindowState


@pytest.fixture
def window():
    return WindowState(NoShell())


@pytest.fixture
def module(tmp_path, fixtures_dir):
    return Path(shutil.copy(fixtures_dir / "rapid" / "pick_and_place.mod", tmp_path))


@pytest.fixture
def robot(tmp_path, fixtures_dir):
    return Path(shutil.copytree(fixtures_dir / "fanuc" / "roboguide_export", tmp_path / "fanuc_robot"))


def shown(window: WindowState) -> dict:
    """The snapshot once nothing runs any more, as the page gets it."""
    assert window.wait()
    return json.loads(json.dumps(window.snapshot()))


def pick(window: WindowState, what: str, *paths: Path) -> dict:
    window.shell.answers.append(list(paths) if PICKS[what][2] else paths[0] if paths else None)
    window.act("pick", [what])
    return shown(window)


def convert(window: WindowState) -> dict:
    window.act("convert", [])
    return shown(window)


def test_nothing_starts_without_an_abb_program(window):
    state = convert(window)
    assert not state["ready"] and state["result"] is None and state["plan"] == []
    assert state["status"]["text"] == "Start with the ABB program."
    assert pick(window, "source_folder") == state  # the dialog was cancelled


def test_an_input_is_read_then_converted_on_request_only(window, module, robot):
    state = pick(window, "source_files", module)
    source = state["inputs"]["source"]
    assert (source["state"], source["line"]) == ("ok", "pick_and_place · 1 RAPID module")
    assert state["ready"] and state["status"]["text"] == "Ready to convert." and state["view"][0] == "source"
    assert not list(module.parent.glob("crossarm_*"))
    state = pick(window, "robot_folder", robot)
    assert ["In use, left alone", ["UFRAME 1", "UTOOL 2", "R 6", "PR 1", "F 1", "DO 2", "DI 3", "GO 2", "GI 1"]] in state["inputs"]["robot"]["facts"]
    assert "Leave the numbers already used on fanuc_robot free." in [step["text"] for step in state["plan"] if step["on"]]
    state = convert(window)
    result = state["result"]
    assert (result["programs"], result["clean"], result["review"], result["level"]) == (3, 2, 3, "workable")
    assert any(item["text"].startswith("Numbers already used on the FANUC robot were left free") for item in result["attention"])
    # To do: what asks for something. The rest (programs renamed, numbers left free) only informs.
    to_do = [item["text"] for item in result["attention"] if item["act"]]
    assert result["to_do"] == len(to_do) == 3
    assert [text.split(" ")[0] for text in to_do] == ["Set", "SETUP_FRAMES.LS", "Review"]
    assert any("renamed" in item["text"] for item in result["attention"] if not item["act"])
    assert state["view"][0] == "result" and state["status"]["text"] == "Done: 3 programs written."
    assert result["folder"] == str(module.parent / "crossarm_pick_and_place") and not result["pack"]
    names = [f["name"] for f in result["files"]]
    assert names == ["crossarm_report.html", "3 programs (.LS)", "SETUP_FRAMES.LS", "crossarm_report_summary.md", "crossarm_mapping.json"]


def test_only_what_the_conversion_wrote_can_be_opened(window, module):
    pick(window, "source_files", module)
    result = convert(window)["result"]
    for key in ("folder", *(f["id"] for f in result["files"]), str(module), "nope"):
        window.act("open", [key])
    assert len(window.shell.opened) == 1 + len(result["files"])
    assert all(path.exists() and path.is_relative_to(result["folder"]) for _, path in window.shell.opened)
    with pytest.raises(ValueError, match="no action"):
        window.act("snapshot", [])
    assert "drop" not in ACTIONS  # it takes paths: only webui.py calls it, with those Windows gives


def test_a_file_no_program_opens_is_shown_in_its_folder(window, module, monkeypatch):
    pick(window, "source_files", module)
    convert(window)

    def refuse(_path):
        raise OSError("no application is associated")

    monkeypatch.setattr(window.shell, "open", refuse)
    window.act("open", ["f0"])
    assert [how for how, _ in window.shell.opened] == ["show"]


def test_files_dropped_together_go_each_to_its_input(window, module, robot, tmp_path):
    window.drop([robot, module])
    state = shown(window)
    assert state["result"] is None  # dropped in the window: read, not converted
    assert window.source == [module] and window.robot == [robot] and state["view"][0] == "source"
    mapping = tmp_path / "numbers.json"
    mapping.write_text('{"task": "T_ROB1", "registers": {"nCount": 40}}', encoding="utf-8")
    window.drop([mapping])
    state = shown(window)
    assert state["inputs"]["mapping"]["line"] == "numbers.json · 1 pinned" and state["view"][0] == "mapping"
    assert window.source == [module]


def test_files_dropped_on_the_exe_icon_are_converted_straight_away(window, module, robot):
    window.drop([module, robot], convert=True)
    state = shown(window)
    assert state["result"]["programs"] == 3 and window.last.controller is not None


def test_an_input_without_rapid_is_refused_and_says_why(window, tmp_path, robot):
    (tmp_path / "empty").mkdir()
    state = pick(window, "source_folder", tmp_path / "empty")
    source = state["inputs"]["source"]
    assert source["state"] == "fail" and source["problem"].startswith("No RAPID module found") and not state["ready"]
    # a folder that is not a FANUC backup: the one chosen before stays, and the panel says so
    pick(window, "robot_folder", robot)
    state = pick(window, "robot_folder", tmp_path / "empty")
    assert window.robot == [robot] and state["inputs"]["robot"]["state"] == "ok"
    assert state["inputs"]["robot"]["problem"].endswith("What was chosen before is kept.")


def test_files_are_added_and_taken_out_one_by_one(window, module, fixtures_dir, tmp_path):
    second = Path(shutil.copy(fixtures_dir / "rapid" / "logic_and_io.mod", tmp_path))
    pick(window, "source_files", module)
    state = pick(window, "source_more", second, module)
    assert window.source == [module, second] and state["inputs"]["source"]["line"] == "pick_and_place and 1 more · 2 RAPID modules"
    window.act("remove", ["source", 0])
    shown(window)
    assert window.source == [second]
    window.act("remove", ["source", 5])
    window.act("remove", ["source", 0])
    assert window.source == [] and not shown(window)["ready"]


def test_an_option_changed_after_a_conversion_asks_to_convert_again(window, module):
    pick(window, "source_files", module)
    assert not convert(window)["outdated"]
    window.act("set_pack", [True])
    state = shown(window)
    assert state["outdated"] and state["status"]["text"].startswith("Options changed") and state["result"]
    state = convert(window)
    assert not state["outdated"] and state["result"]["pack"] == "PACK"
    assert state["result"]["folder"].endswith("crossarm_pick_and_place_2")  # the first output is never overwritten
    assert (Path(state["result"]["folder"]) / "PACK" / "README.txt").is_file()
    assert state["result"]["since"]
    pick(window, "source_files", module)  # a new input: the result was not its own
    assert shown(window)["result"] is None


def test_karel_programs(window, tmp_path, monkeypatch):
    from crossarm.fanuc import ktrans

    monkeypatch.setattr(window_state, "find_ktrans", lambda: None)
    monkeypatch.setattr(ktrans, "find_ktrans", lambda: None)
    rapid = tmp_path / "KP.mod"
    rapid.write_text("MODULE KP\n  VAR pose pA;\n  VAR num n:=5;\n  PROC Main()\n    n:=n+1;\n"
                     "    pA:=[[n,0,100],[1,0,0,0]];\n    pA:=PoseMult(pA,pA);\n  ENDPROC\nENDMODULE\n", encoding="ascii")  # fmt: skip
    pick(window, "source_files", rapid)
    window.act("set_karel", [True])
    state = shown(window)
    assert state["options_on"] == 1 and "ktrans, installed with ROBOGUIDE, was not found" in state["inputs"]["karel"]["text"]
    result = convert(window)["result"]
    assert (tmp_path / "crossarm_KP" / "KAREL" / "ca_posemult.kl").is_file()
    assert "KAREL\\" in [f["name"] for f in result["files"]]


def test_moves_inside_routines_are_chosen_after_a_conversion(window, tmp_path):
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
    pick(window, "source_files", source)
    result = convert(window)["result"]
    [move] = result["moves"]
    assert result["review"] == 3 and (move["key"], move["instruction"], move["calls"], move["converted"]) == ("MOVELSIDE", "MoveL", "3 moves", False)
    window.act("convert_moves", [{"MOVELSIDE": True, "NOT_ONE": True}])
    result = shown(window)["result"]
    assert result["review"] == 0 and result["moves"][0]["converted"] and window.move_choices == {"MOVELSIDE": True}


def test_a_backup_with_several_tasks_offers_each_report(window, tmp_path):
    pick(window, "source_folder", make_backup(tmp_path / "Cell"))
    result = convert(window)["result"]
    assert [r["task"] for r in result["reports"]] == ["T_ROB1", "T_ROB2"]
    assert {f["group"] for f in result["files"]} >= {"T_ROB1", "T_ROB2"}


def test_a_robot_for_tp_files_is_checked_at_once(window, tmp_path, monkeypatch):
    monkeypatch.setattr(window_state, "find_maketp", lambda: None)
    assert "FANUC MakeTP not found" in pick(window, "tp_folder", tmp_path)["inputs"]["tp"]["problem"]
    monkeypatch.setattr(window_state, "find_maketp", lambda: tmp_path / "maketp.exe")
    assert "nor a robot.ini" in pick(window, "tp_folder", tmp_path)["inputs"]["tp"]["problem"]
    robot = tmp_path / "cell" / "Robot_1"
    robot.mkdir(parents=True)
    (robot / "frvirt.dat").write_text("V10.10270\n", encoding="ascii")
    state = pick(window, "tp_folder", robot)
    assert window.tp_robot == robot and state["inputs"]["tp"]["state"] == "ok" and state["options_on"] == 1
    window.act("clear", ["tp"])
    assert window.tp_robot is None and shown(window)["inputs"]["tp"]["line"] == "Only .LS are written"


def test_positions_touched_up_need_the_robot_and_the_earlier_output(window, tmp_path):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    from make_taught_probe import PROBE, PROGRAM, module

    robot = tmp_path / "robot"
    robot.mkdir()
    shutil.copy(PROBE / "results" / f"{PROGRAM}.robot.LS", robot / f"{PROGRAM}.LS")
    keep = pick(window, "keep_folder", robot)["inputs"]["keep"]
    assert keep["state"] == "fail" and "No crossarm_points.json" in keep["problem"]
    window.drop([PROBE / "v1"], "keep")  # on that panel, what is dropped is added to it
    keep = shown(window)["inputs"]["keep"]
    assert keep["state"] == "ok" and window.keep == [robot, PROBE / "v1"]
    source = tmp_path / "KeepProbe.mod"
    source.write_bytes(module(2).encode("ascii"))
    pick(window, "source_files", source)
    assert convert(window)["result"]["taught"]["text"] == "1 point kept, 1 to touch up again"


def test_a_mapping_file_that_cannot_be_used_is_refused(window, tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("[1, 2", encoding="utf-8")
    state = pick(window, "mapping_file", bad)
    assert window.mapping is None and state["inputs"]["mapping"]["state"] == "fail" and state["view"][0] == "mapping"
    bad.write_text("[1, 2]", encoding="utf-8")
    assert pick(window, "mapping_file", bad)["inputs"]["mapping"]["state"] == "fail"


def test_a_failed_conversion_says_so_and_an_unexpected_error_keeps_its_traceback(window, module, monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "appdata"))
    pick(window, "source_files", module)
    monkeypatch.setattr(window_state.pipeline, "run", lambda *_a, **_k: (_ for _ in ()).throw(OSError("the disk is full")))
    failure = convert(window)["failure"]
    assert failure["message"] == "The disk is full" and not failure["file"]
    monkeypatch.setattr(window_state.pipeline, "run", lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("simulated bug")))
    state = convert(window)
    assert state["failure"]["file"] and "unexpected error (RuntimeError): simulated bug" in state["failure"]["message"].lower().replace("runtimeerror", "RuntimeError")
    assert state["view"][0] == "failure" and state["ready"]  # it can be tried again
    window.act("open", ["error"])
    [(how, path)] = window.shell.opened
    assert how == "show" and "simulated bug" in path.read_text(encoding="utf-8")
    monkeypatch.undo()
    assert convert(window)["failure"] is None


def test_the_diagnostic_report_and_the_anonymized_copy(window, module):
    window.act("create_diagnostic", [])
    assert shown(window)["dialog"] is None  # nothing to diagnose yet
    pick(window, "source_files", module)
    window.act("create_diagnostic", [])
    dialog = shown(window)["dialog"]
    folder = module.parent / "crossarm_diag_pick_and_place"
    assert dialog["kind"] == "diagnostic" and dialog["text"] == (folder / dialog["files"][0]).read_text(encoding="utf-8")
    assert "pick_and_place" not in dialog["text"] and (folder / dialog["files"][1]).is_file()
    assert window.shell.opened == []  # nothing opened on its own
    window.act("report_issue", [])
    assert window.shell.opened == [("browse", ISSUE_URL)]
    window.act("close_dialog", [])
    window.act("create_anonymized", [])
    assert shown(window)["dialog"]["file"] == "crossarm_anonymized.zip" and (module.parent / "crossarm_anonymized.zip").is_file()


def test_the_log_can_be_read_while_converting(window, module):
    window.act("show_log", [])
    assert shown(window)["dialog"]["text"] == "Nothing converted yet."
    pick(window, "source_files", module)
    seen = []
    window.changed = lambda: seen.append((window.snapshot()["busy"] or {}).get("lines"))
    state = convert(window)
    assert "RAPID files 'pick_and_place': 1 task(s)" in state["dialog"]["text"]
    assert any(lines and "RAPID files" in lines[-1] for lines in seen)


def test_a_licence_file_is_installed(window, tmp_path, monkeypatch):
    from datetime import date

    from crossarm import licence as lic

    secret = bytes(range(32))  # test key: licences signed with it are only valid while patched in
    monkeypatch.setattr(lic, "PUBLIC_KEY", lic.public_key(secret))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "appdata"))
    monkeypatch.delenv("CROSSARM_LICENCE", raising=False)
    file = tmp_path / "crossarm.licence"
    file.write_text("nothing", encoding="utf-8")
    state = pick(window, "licence_file", file)["licence"]
    assert state["failed"] and state["note"] == "Not installed: not a crossarm licence file." and not state["licensed"]
    file.write_text(lic.issue(secret, "ACME Robotics", "RC-1", date(2099, 1, 1)), encoding="utf-8")
    state = pick(window, "licence_file", file)["licence"]
    assert state["licensed"] and "ACME Robotics" in state["status"] and state["note"].startswith("Installed in")
    assert (tmp_path / "appdata" / "CrossArm" / "crossarm.licence").is_file()
