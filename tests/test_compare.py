# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""crossarm.compare: two conversions compared program by program (crossarm diff, and the report's "Since the
previous conversion")."""

import json
from pathlib import Path

import pytest

from crossarm import compare, pipeline
from crossarm.cli import main
from crossarm.convert import ConversionConfig
from crossarm.convert.taught import difference
from crossarm.fanuc.ls_writer import write_ls
from crossarm.fanuc.tp import CartesianPosition, Instruction, JointPosition, Motion, Position, Program

CELL = """MODULE Cell
  CONST robtarget pHome:=[[600,0,900],[0,0,1,0],[0,0,0,0],[9E9,9E9,9E9,9E9,9E9,9E9]];
  CONST robtarget pPick:=[[800,-200,300],[0,0,1,0],[0,0,0,0],[9E9,9E9,9E9,9E9,9E9,9E9]];
  VAR num nCount:=0;
  PROC main()
    MoveJ pHome,v1000,z50,tool0;
    Pick;
    nCount:=nCount+1;
  ENDPROC
  PROC Pick()
    MoveL pPick,v200,fine,tool0;
    Set DO_Grip;
    WaitTime 0.3;
  ENDPROC
  PROC Spare()
    MoveJ pHome,v500,fine,tool0;
  ENDPROC
ENDMODULE
"""
# The same cell, changed: pPick moved 12 mm, a line changed in Pick, Spare removed, Extra added.
CHANGED = (CELL.replace("[[800,-200,300]", "[[800,-200,312]").replace("WaitTime 0.3;", "WaitTime 0.5;")
           .replace("PROC Spare()", "PROC Extra()"))  # fmt: skip


@pytest.fixture(autouse=True)
def evaluation(tmp_path, monkeypatch):
    """No licence file: an evaluation copy, whatever is installed on this computer."""
    monkeypatch.setenv("CROSSARM_LICENCE", str(tmp_path / "none.licence"))


def _convert(tmp_path: Path, text: str, out: str, config: ConversionConfig | None = None, pack: bool = False,
             source: str = "src") -> Path:  # fmt: skip
    folder = tmp_path / source
    folder.mkdir(exist_ok=True)
    (folder / "Cell.mod").write_text(text, encoding="ascii")
    run = pipeline.run([folder / "Cell.mod"], tmp_path / out, config or ConversionConfig(), log=lambda _: None,
                       pack=pack)  # fmt: skip
    return run.folder


def _diff(old: Path, new: Path, capsys, *more: str) -> tuple[int, str]:
    code = main(["diff", str(old), str(new), *more])
    return code, capsys.readouterr().out


def test_the_same_backup_converted_twice_is_identical_dates_and_licence_mark_aside(tmp_path, capsys):
    a, b = _convert(tmp_path, CELL, "a"), _convert(tmp_path, CELL, "b")
    main_ls = b / "MAIN.LS"
    text = main_ls.read_text(encoding="ascii")
    assert "!CrossArm EVALUATION copy" in text
    text = text.replace("!CrossArm EVALUATION copy", "!crossarm licence CA-0001").replace(
        "!production use needs a licence", "!Some Company")  # a licensed copy's mark
    lines = text.split("\r\n")
    lines = [line[:9] + "DATE 30-01-02  TIME 03:04:05;" if line.startswith(("CREATE", "MODIFIED")) else line
             for line in lines]  # fmt: skip
    main_ls.write_text("\r\n".join(lines), encoding="ascii", newline="")
    code, out = _diff(a, b, capsys)
    assert code == 0, out
    assert "identical: 4 programs, numbering and points (same RAPID files)" in out
    assert out.rstrip().endswith("Identical: the same programs, numbering and points.")


def test_a_mapping_changed_says_each_key_renumbered_and_the_programs_renamed(tmp_path, capsys):
    a = _convert(tmp_path, CELL, "a")
    mapping = json.loads((a / "crossarm_mapping.json").read_text(encoding="utf-8"))
    mapping["registers"]["nCount"] = 7
    mapping["programs"]["Pick"] = "PICKPART"
    (tmp_path / "map.json").write_text(json.dumps(mapping), encoding="utf-8")
    b = _convert(tmp_path, CELL, "b", ConversionConfig.from_mapping_file(tmp_path / "map.json"))
    code, out = _diff(a, b, capsys)
    assert code == 1
    assert "~ PICK -> PICKPART: renamed" in out and "- PICK" not in out and "+ PICKPART" not in out
    assert "~ MAIN: " in out  # it calls PICKPART, and counts in R[7]
    assert "numbering: 2 renumbered" in out
    assert "program of Pick: PICK -> PICKPART" in out and "nCount: R[1] -> R[7]" in out
    assert "pPick (Cell.Pick): PICK P[1] -> PICKPART P[1]" in out
    assert out.rstrip().endswith("Different.")


def test_a_changed_backup_says_the_programs_added_removed_changed_and_the_points_moved(tmp_path, capsys):
    a, b = _convert(tmp_path, CELL, "a"), _convert(tmp_path, CHANGED, "b")
    code, out = _diff(a, b, capsys)
    assert code == 1
    assert "programs 1 changed, 1 added, 1 removed, 2 identical (1 RAPID file differs)" in out
    assert "~ PICK: 1 line added, 1 removed; 1 position (P[n]) changed" in out
    assert "+ EXTRA: new, " in out and "- SPARE: no longer written" in out
    assert "points: 1 changed, 1 new, 1 gone" in out and "pPick (Cell.Pick), PICK P[1]: moved 12.0 mm" in out
    assert "numbering: 1 key added, 1 removed" in out  # the programs table: Extra now, Spare then


def test_the_report_lists_the_programs_changed_since_the_previous_conversion(tmp_path):
    folder = _convert(tmp_path, CELL, "out")
    again = _convert(tmp_path, CELL, "out")
    summary = (again / "crossarm_report_summary.md").read_text(encoding="utf-8")
    assert "Programs: all 4 identical, numbering and points unchanged." in summary
    _convert(tmp_path, CHANGED, "out")
    for name in ("crossarm_report_summary.md", "crossarm_report.md"):
        text = (folder / name).read_text(encoding="utf-8")
        assert "Programs: 1 changed, 1 added, 1 removed, 2 identical." in text, name
        assert "  - `~ PICK: 1 line added, 1 removed; 1 position (P[n]) changed`" in text, name
        assert "`points: 1 changed, 1 new, 1 gone; pPick (Cell.Pick), PICK P[1]: moved 12.0 mm`" in text, name
    page = (folder / "crossarm_report.html").read_text(encoding="utf-8")
    assert '<ul class="since-programs"><li><code>~ PICK: 1 line added' in page
    log = (folder / "crossarm_log.txt").read_text(encoding="utf-8")
    assert "programs: 1 changed, 1 added, 1 removed." in log


def test_another_backup_in_the_folder_is_not_compared_program_by_program(tmp_path):
    _convert(tmp_path, CELL, "out")
    other = CELL.replace("MODULE Cell", "MODULE Other")
    folder = tmp_path / "other"
    folder.mkdir()
    (folder / "Other.mod").write_text(other, encoding="ascii")
    run = pipeline.run([folder / "Other.mod"], tmp_path / "out", ConversionConfig(), log=lambda _: None)
    assert run.tasks[0].result.since is None  # no RAPID file in common: another backup (run_summary.compare)


TASK = """MODULE CELL
  CONST robtarget pA:=[[500,0,{z}],[0,0,1,0],[0,0,0,0],[9E9,9E9,9E9,9E9,9E9,9E9]];
  PROC {name}()
    MoveJ pA,v500,fine,tool0;
  ENDPROC
ENDMODULE
"""


def _tasks(tmp_path: Path, out: str, z: int, third: bool = False, pack: bool = False) -> Path:
    tasks = [("ROB1", "Main", 600), ("ROB2", "Feed", z)] + ([("ROB3", "Load", 600)] if third else [])
    folders = []
    for folder, name, height in tasks:
        (tmp_path / out / "in" / folder).mkdir(parents=True, exist_ok=True)
        (tmp_path / out / "in" / folder / "CELL.mod").write_text(TASK.format(name=name, z=height), encoding="ascii")
        folders.append(tmp_path / out / "in" / folder)
    return pipeline.run(folders, tmp_path / out / "out", log=lambda _: None, pack=pack).folder


def test_an_output_of_several_tasks_is_compared_task_by_task(tmp_path, capsys):
    a, b = _tasks(tmp_path, "a", 600), _tasks(tmp_path, "b", 650, third=True)
    names = sorted(p.name for p in a.iterdir() if p.is_dir())
    code, out = _diff(a, b, capsys)
    assert code == 1
    first, second = names
    assert f"Task {first}: identical: 2 programs, numbering and points" in out
    assert f"Task {second}: programs 1 changed, 1 identical" in out and "moved 50.0 mm" in out
    assert "only in the new conversion (2 programs)" in out
    code, out = _diff(a, _tasks(tmp_path, "c", 600), capsys)
    assert code == 0, out


def test_two_packs_compare_their_programs_and_a_pack_compares_with_an_output(tmp_path, capsys):
    a = _tasks(tmp_path, "a", 600, pack=True)
    b = _tasks(tmp_path, "b", 650, pack=True)
    code, out = _diff(a / "PACK", b / "PACK", capsys)
    assert code == 1
    assert "(commissioning pack: CrossArm " in out and "every task's programs compared as one set" in out
    assert "Programs: 1 changed, 3 identical" in out and "numbering: not compared" not in out
    code, out = _diff(a, a / "PACK", capsys)
    assert code == 0, out
    assert "Programs: identical: 4 programs" in out and out.rstrip().endswith("Identical: the same programs.")


def test_what_is_not_an_output_is_a_usage_error(tmp_path, capsys):
    a = _convert(tmp_path, CELL, "a")
    (tmp_path / "empty").mkdir()
    assert main(["diff", str(a), str(tmp_path / "empty")]) == 2
    assert "not a CrossArm output folder" in capsys.readouterr().err
    assert main(["diff", str(a), str(tmp_path / "missing")]) == 2
    assert "not a folder" in capsys.readouterr().err


def _ls(name: str, lines: list, positions: list | None = None) -> str:
    return write_ls(Program(name, lines, positions or []))


def test_a_program_is_compared_as_the_robot_runs_it():
    p = Position(1, 1, 1, CartesianPosition(100, 0, 50, 180, 0, 0))
    base = [Instruction("!TODO l.12 Spot"), Motion("L", "P[1]", "100mm/sec", "FINE")]
    old = _ls("A", base, [p])
    assert compare.compare_program("A", old, _ls("A", [Instruction("!TODO l.40 Spot"), base[1]], [p])) is None
    near = Position(1, 1, 1, CartesianPosition(100.004, 0, 50, 180, 0, 0))
    assert compare.compare_program("A", old, _ls("A", base, [near])) is None  # within 0.01 mm: the same point
    moved = compare.compare_program("A", old, _ls("A", base, [Position(1, 1, 2, p.value)]))
    assert moved is not None and moved.positions == 1 and not (moved.lines or moved.removed)
    longer = compare.compare_program("A", old, _ls("A", [*base, Instruction("!TODO l.13 More")], [p]))
    assert longer.text() == "~ A: 1 line added, 0 removed; TODO 1 -> 2"


def test_a_task_says_at_most_30_lines_and_all_of_them_with_all(tmp_path):
    old = compare.Unit("T_ROB1", {f"P{i:02d}": _ls(f"P{i:02d}", [Instruction("WAIT 1.00(sec)")]) for i in range(40)})
    new = compare.Unit("T_ROB1", {f"P{i:02d}": _ls(f"P{i:02d}", [Instruction("WAIT 2.00(sec)")]) for i in range(40)})
    diff = compare.compare_units(old, new)
    assert len(diff.changes) == 40 and len(diff.lines()) <= compare.LINES
    assert "... and 26 more programs (crossarm diff --all lists them)" in diff.lines()[-2]
    assert len(diff.lines(every=True)) == 42  # the title, every program, numbering not compared


def test_a_point_change_in_words():
    a, b = CartesianPosition(0, 0, 0, 0, 0, 0), CartesianPosition(3, 4, 0, 0, 0, 90)
    assert difference(a, b) == "moved 5.0 mm, turned 90.0 deg"
    assert difference(JointPosition((0,) * 6), JointPosition((0, 0, 0, 0, 2, 0))) == "joints moved up to 2.0 deg"
    assert difference(a, JointPosition((0,) * 6)) == "now in joints"
