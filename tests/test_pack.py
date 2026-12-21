# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""crossarm.pack: the commissioning pack (convert --pack), its loading order, README and checklist."""

import json
from datetime import date, datetime
from pathlib import Path

import pytest
from helpers import parse_module

from crossarm import licence as lic
from crossarm import pack, pipeline
from crossarm.cli import main
from crossarm.convert import ConversionConfig, convert
from crossarm.fanuc import ktrans

KAREL_MODULE = """MODULE KP
  VAR pose pA;
  VAR pose pC;
  VAR num n:=5;
  PROC Main()
    n:=n+1;
    pA:=[[n,0,100],[1,0,0,0]];
    pC:=PoseMult(pA,[[10,20,30],[1,0,0,0]]);
  ENDPROC
ENDMODULE
"""
TASK_MODULE = """MODULE CELL
  CONST robtarget pA:=[[500,0,600],[0,0,1,0],[0,0,0,0],[9E9,9E9,9E9,9E9,9E9,9E9]];
  PROC {name}()
    MoveJ pA,v500,fine,tool0;
  ENDPROC
ENDMODULE
"""
TEST_SECRET = bytes(range(32))  # a key for the tests only (as test_licence.py)


@pytest.fixture(autouse=True)
def evaluation(tmp_path, monkeypatch):
    """No licence file: an evaluation copy, whatever is installed on this computer."""
    monkeypatch.setenv("CROSSARM_LICENCE", str(tmp_path / "none.licence"))


def listing(folder: Path) -> list[str]:
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())


def test_the_pack_holds_the_programs_in_loading_order_with_a_one_page_readme(fixtures_dir, tmp_path, capsys):
    out = tmp_path / "out"
    assert main(["convert", str(fixtures_dir / "rapid" / "pick_and_place.mod"), "-o", str(out), "--pack"]) == 0
    assert "Commissioning pack: " in capsys.readouterr().out
    folder = out / "PACK"
    assert listing(folder) == ["1_SETUP/SETUP_FRAMES.LS", "2_PROGRAMS/MAIN.LS", "2_PROGRAMS/PICK.LS",
                               "2_PROGRAMS/PLACE.LS", "CHECKLIST.html", "README.txt", "crossarm_pack.json"]  # fmt: skip
    for name in ("SETUP_FRAMES", "MAIN", "PICK", "PLACE"):  # copies, byte for byte: the names the robot gives them
        copied = next(folder.rglob(f"{name}.LS"))
        assert copied.read_bytes() == (out / f"{name}.LS").read_bytes()
    order = pack.load_order([folder])  # as tools/load_all.py reads the pack: the README's order
    assert [p.name for p in order.files] == ["SETUP_FRAMES.LS", "MAIN.LS", "PICK.LS", "PLACE.LS"]
    assert order.setups == [folder / "1_SETUP" / "SETUP_FRAMES.LS"]
    readme = (folder / "README.txt").read_text(encoding="utf-8")
    lines = readme.splitlines()
    assert len(lines) <= 60 and max(map(len, lines)) <= pack.WIDTH
    assert readme.index("1. 1_SETUP/") < readme.index("2. 2_PROGRAMS/")
    assert "R507 ASCII Upload" in readme and "convert again with --tp" in readme and "R632" not in readme
    assert "Evaluation copy" in readme and "'CrossArm EVALUATION copy'" in readme
    assert "CHECKLIST.html" in readme and "Points to touch up: " in readme and "TODO lines to finish by hand" in readme
    assert (folder / "README.txt").read_bytes().count(b"\r\n") == len(lines)  # Windows' Notepad, as on site
    page = (folder / "CHECKLIST.html").read_text(encoding="utf-8")
    assert '<section id="checklist">' in page and "Commissioning checklist" in page and "Verdict: " in page
    assert 'href="#' not in page  # the report is not in the pack: its links are left as text


def test_without_pack_the_output_is_the_same(fixtures_dir, tmp_path, monkeypatch):
    class OneMoment(datetime):  # the programs carry the time of the conversion, to the second: the same for both
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 1, 2, 3, 4, 5)

    monkeypatch.setattr("crossarm.convert.config.datetime", OneMoment)
    source = fixtures_dir / "rapid" / "pick_and_place.mod"
    assert main(["convert", str(source), "-o", str(tmp_path / "off")]) == 0
    assert main(["convert", str(source), "-o", str(tmp_path / "on"), "--pack"]) == 0
    off, on = listing(tmp_path / "off"), listing(tmp_path / "on")
    assert [name for name in on if not name.startswith("PACK/")] == off
    for name in off:
        if name != "crossarm_log.txt":  # the log names its output folder, and says the pack was written
            assert (tmp_path / "on" / name).read_bytes() == (tmp_path / "off" / name).read_bytes(), name


def _karel_run(tmp_path, monkeypatch):
    monkeypatch.setattr(ktrans, "find_ktrans", lambda: None)
    (tmp_path / "KP.mod").write_text(KAREL_MODULE, encoding="ascii")
    return pipeline.run([tmp_path / "KP.mod"], tmp_path / "out", ConversionConfig(karel=True), log=lambda _: None,
                        pack=True)  # fmt: skip


def test_karel_programs_come_first_as_kl_to_compile_when_ktrans_was_not_there(tmp_path, monkeypatch):
    run = _karel_run(tmp_path, monkeypatch)
    folder = run.pack
    assert folder == tmp_path / "out" / "PACK"
    assert [name for name in listing(folder) if "/" in name] == [
        "1_KAREL/ca_lib.kl", "1_KAREL/ca_posemult.kl", "2_PROGRAMS/MAIN.LS"]  # fmt: skip
    manifest = json.loads((folder / "crossarm_pack.json").read_text(encoding="utf-8"))
    assert manifest["to_compile"] == ["1_KAREL/ca_posemult.kl"] and manifest["karel"] == []
    assert [p.name for p in pack.load_order([folder]).missing_pc] == ["ca_posemult.kl"]
    readme = (folder / "README.txt").read_text(encoding="utf-8")
    assert "R632 KAREL: runs CrossArm's KAREL programs (1_KAREL)" in readme
    assert "ktrans ca_posemult.kl ca_posemult.pc /ver <version>" in " ".join(readme.split())
    assert "1. 1_KAREL/" in readme and "2. 2_PROGRAMS/" in readme and "SETUP" not in readme


def test_compiled_karel_programs_are_loaded_first_and_tp_files_go_beside_their_ls(tmp_path, monkeypatch):
    run = _karel_run(tmp_path, monkeypatch)
    (run.folder / "KAREL" / "ca_posemult.pc").write_bytes(b"\0pc")  # as ktrans writes it
    (run.folder / "TP").mkdir()
    (run.folder / "TP" / "MAIN.TP").write_bytes(b"\0tp")  # as MakeTP writes it (--tp)
    parts = [pack.TaskPart(t.task, t.result, t.tp, t.karel) for t in run.tasks]
    folder = pack.write(run.folder, "KP", parts, run.config, run.licence, log=lambda _: None)
    assert [name for name in listing(folder) if "/" in name] == [
        "1_KAREL/ca_posemult.pc", "2_PROGRAMS/MAIN.LS", "2_PROGRAMS/MAIN.TP"]  # fmt: skip
    order = pack.load_order([folder])
    assert [p.name for p in order.files] == ["ca_posemult.pc", "MAIN.LS"] and not order.missing_pc
    readme = (folder / "README.txt").read_text(encoding="utf-8")
    assert "load the .TP files beside them" in readme and "1 KAREL program: ca_posemult.pc" in readme
    assert "ktrans" not in readme


def test_each_task_has_its_folder_and_its_checklist(tmp_path):
    for folder, name in (("ROB1", "Main"), ("ROB2", "Feed")):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "CELL.mod").write_text(TASK_MODULE.format(name=name), encoding="ascii")
    run = pipeline.run([tmp_path / "ROB1", tmp_path / "ROB2"], tmp_path / "out", log=lambda _: None, pack=True)
    assert run.pack is not None
    names = listing(run.pack)
    tasks = [t.task for t in run.tasks]
    assert len(tasks) == 2 and all(f"CHECKLIST_{t}.html" in names for t in tasks)
    assert {name.split("/")[1] for name in names if name.startswith("2_PROGRAMS/")} == set(tasks)
    readme = (run.pack / "README.txt").read_text(encoding="utf-8")
    assert all(f"  {t}: " in readme for t in tasks)  # each task's verdict, then its settings


RTCP_MODULE = """MODULE M
PERS tooldata tNozzle:=[FALSE,[[1250,-80,640],[1,0,0,0]],[1,[0,0,1],[1,0,0,0],0,0,0]];
PERS wobjdata wPanel:=[TRUE,TRUE,"",[[15,-25,180],[1,0,0,0]],[[0,0,0],[1,0,0,0]]];
CONST robtarget pA:=[[40,30,0],[0,0,1,0],[0,0,0,0],[9E9,9E9,9E9,9E9,9E9,9E9]];
PROC main()
MoveL pA,v100,fine,tNozzle\\WObj:=wPanel;
ENDPROC
ENDMODULE
"""


def test_the_options_the_programs_need():
    source = RTCP_MODULE
    result = convert([parse_module(source)], ConversionConfig(), sources={"M": source})
    assert result.remote_tcp
    lines = pack.needed_options([pack.TaskPart("T_ROB1", result)], ConversionConfig(), tp_made=False)
    assert lines[0].startswith("R507 ASCII Upload") and any(line.startswith("J624 Remote TCP") for line in lines)
    assert not any(line.startswith("R632") for line in lines)


def test_a_licensed_copy_says_no_evaluation(fixtures_dir, tmp_path, monkeypatch):
    monkeypatch.setattr(lic, "PUBLIC_KEY", lic.public_key(TEST_SECRET))
    path = tmp_path / "crossarm.licence"
    path.write_text(lic.issue(TEST_SECRET, "ACME Robotics", "RC-2026-0001", date(2099, 1, 1)), encoding="utf-8")
    monkeypatch.setenv("CROSSARM_LICENCE", str(path))
    run = pipeline.run([fixtures_dir / "rapid" / "pick_and_place.mod"], tmp_path / "out", log=lambda _: None,
                       pack=True)  # fmt: skip
    assert run.licence.licensed
    readme = (run.pack / "README.txt").read_text(encoding="utf-8")
    assert "Evaluation" not in readme and "EVALUATION" not in readme


def test_a_pack_written_again_replaces_the_earlier_one(fixtures_dir, tmp_path):
    out = tmp_path / "out"
    (out / "PACK" / "OLD").mkdir(parents=True)
    (out / "PACK" / "OLD" / "GONE.LS").write_text("old")
    pipeline.run([fixtures_dir / "rapid" / "pick_and_place.mod"], out, log=lambda _: None, pack=True)
    assert not (out / "PACK" / "OLD").exists() and (out / "PACK" / "README.txt").is_file()
    order = pack.load_order([out])  # the output folder itself: its PACK is not taken for a task
    assert [p.name for p in order.files] == ["SETUP_FRAMES.LS", "MAIN.LS", "PICK.LS", "PLACE.LS"]
