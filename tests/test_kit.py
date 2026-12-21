# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""crossarm.kit: the standard library of a backup converted once (crossarm kit), its scope and fingerprints."""

import json
from pathlib import Path

import pytest
from helpers import parse_module

from crossarm import kit
from crossarm.cli import main
from crossarm.rapid import parse_text

LIBRARY = """MODULE LibBase(SYSMODULE,NOSTEPIN)
    ! Library: shared data and routines.
    CONST num nLibMax:=3;
    PERS num nLibCount:=0;
    CONST robtarget pLibPark:=[[600,0,600],[0,1,0,0],[0,0,0,0],[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]];
    LOCAL CONST num nStep:=2;
    VAR errnum ERR_LIB_PART:=-1;

    PROC LibCount()
        nLibCount:=nLibCount+nStep;
        IF nLibCount>nLibMax THEN
            nLibCount:=0;
        ENDIF
    ENDPROC

    PROC LibApproach(robtarget pAt,num nDist,PERS tooldata tUse)
        MoveJ RelTool(pAt,0,0,-nDist),v1000,z20,tUse;
        MoveL pAt,v200,fine,tUse;
    ENDPROC

    PROC LibPark()
        MoveJ pLibPark,v1000,fine,tool0;
        LibHelp;
    ENDPROC

    LOCAL PROC LibHelp()
        SetDO doLibDone,1;
    ENDPROC

    PROC LibCheck()
        IF diLibPart=0 THEN
            RAISE ERR_LIB_PART;
        ENDIF
    ERROR
        IF ERRNO=ERR_LIB_PART AND nLibCount<3 THEN
            RETRY;
        ENDIF
        RAISE;
    ENDPROC

    PROC LibGrip(loaddata lPart)
        GripLoad lPart;
    ENDPROC

    FUNC num LibTwice(num x)
        RETURN 2*x;
    ENDFUNC
ENDMODULE
"""
CELL_DATA = """MODULE CellData
    CONST robtarget pPick:=[[400,100,300],[0,1,0,0],[0,0,0,0],[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]];
    PERS tooldata tGrip:=[TRUE,[[0,0,120],[1,0,0,0]],[2,[0,0,50],[1,0,0,0],0,0,0]];
ENDMODULE
"""
CELL_MAIN = """MODULE CellMain
    PROC main()
        LibApproach pPick,50,tGrip;
        LibCount;
        LibPark;
    ENDPROC
ENDMODULE
"""
CELL_TOOLS = """MODULE CellTools
    PROC ToolCheck()
        SetDO doLibDone,0;
    ENDPROC
ENDMODULE
"""


@pytest.fixture(autouse=True)
def evaluation(tmp_path, monkeypatch):
    monkeypatch.setenv("CROSSARM_LICENCE", str(tmp_path / "none.licence"))


def backup(root: Path, library: str = LIBRARY, extra: dict[str, str] | None = None) -> Path:
    """An ABB backup: the library in SYSMOD, the cell in PROGMOD."""
    task = root / "RAPID" / "TASK1"
    (task / "SYSMOD").mkdir(parents=True)
    (task / "PROGMOD").mkdir(parents=True)
    (task / "SYSMOD" / "LibBase.sys").write_text(library, encoding="utf-8")
    for name, text in {"CellData.mod": CELL_DATA, "CellMain.mod": CELL_MAIN, "CellTools.mod": CELL_TOOLS,
                       **(extra or {})}.items():  # fmt: skip
        (task / "PROGMOD" / name).write_text(text, encoding="utf-8")
    return root


def prints(*sources: str) -> dict[str, str]:
    """Module.ROUTINE -> fingerprint, the modules taken together."""
    modules = [parse_module(source) for source in sources]
    found = kit.Fingerprints(modules)
    return {f"{m.name}.{r.name}": found.of(m, r) for m in modules for r in m.routines}


# --- fingerprints: what does not change them ----------------------------------------------------------------


def test_a_fingerprint_ignores_spaces_case_comments_and_where_the_routine_is():
    reformatted = """MODULE LibBase(SYSMODULE,NOSTEPIN)
    ! a header added
    proc LibGrip(LOADDATA LPART)
      gripload LPART; ! a comment
    endproc
    FUNC num LibTwice(num X)
        ! twice
        return 2 * X;
    ENDFUNC
    PROC LibCheck()
        IF dilibpart = 0 RAISE err_lib_part;
    ERROR
        ! retried at most three times
        IF errno = ERR_LIB_PART  AND  NLIBCOUNT < 3.0 THEN
            RETRY;
        ENDIF
        RAISE;
    ENDPROC
    LOCAL PROC LibHelp()
        SetDO doLibDone, 1;
    ENDPROC
    PROC LibPark()
        MoveJ pLibPark, v1000, fine, tool0;
        LibHelp;
    ENDPROC
    PROC LibApproach(robtarget pAt, num nDist, PERS tooldata tUse)
        MoveJ RelTool(pAt, 0, 0, -nDist), v1000, z20, tUse;

        MoveL pAt, v200, fine, tUse;
    ENDPROC
    PROC LibCount()
        nLibCount := nLibCount + nStep;
        IF nLibCount > nLibMax THEN
            ! wrap
            nLibCount := 0;
        ENDIF
    ENDPROC
    LOCAL CONST num nStep:=2;
    VAR errnum ERR_LIB_PART:=-1;
    CONST robtarget pLibPark:=[[600,0,600],[0,1,0,0],[0,0,0,0],[9E9,9E9,9E9,9E9,9E9,9E9]];
    PERS num nLibCount:=17;
    CONST num nLibMax:=3;
ENDMODULE
"""
    assert prints(reformatted) == prints(LIBRARY)  # PERS nLibCount saved at 17: a value the cell saved, not code


def test_a_local_renamed_the_same_everywhere_keeps_the_fingerprint():
    renamed = LIBRARY.replace("nStep", "nIncrement").replace("LibHelp", "SignalDone")
    before, after = prints(LIBRARY), prints(renamed)
    assert after["LibBase.LibCount"] == before["LibBase.LibCount"]
    assert after["LibBase.LibPark"] == before["LibBase.LibPark"]
    assert after["LibBase.SignalDone"] == before["LibBase.LibHelp"]


def test_two_locals_of_one_name_in_two_modules_are_two():
    first = "MODULE M1(SYSMODULE)\n LOCAL CONST num k:=1;\n PROC Use1()\n  reg1:=k;\n ENDPROC\nENDMODULE\n"
    second = "MODULE M2(SYSMODULE)\n LOCAL CONST num k:=2;\n PROC Use2()\n  reg1:=k;\n ENDPROC\nENDMODULE\n"
    same = "MODULE M2(SYSMODULE)\n LOCAL CONST num k:=1;\n PROC Use2()\n  reg1:=k;\n ENDPROC\nENDMODULE\n"
    found = prints(first, second)
    assert found["M1.Use1"] != found["M2.Use2"]  # each reads its own module's k
    assert prints(first, same)["M2.Use2"] == found["M1.Use1"]


# --- fingerprints: what changes them ------------------------------------------------------------------------


@pytest.mark.parametrize(("routine", "old", "new"), [
    ("LibCount", "    nLibCount:=0;", "    nLibCount:=1;"),  # a constant
    ("LibApproach", "PERS tooldata tUse)", "PERS tooldata tUse,num nMore)"),  # an argument more
    ("LibApproach", "num nDist,", "INOUT num nDist,"),  # a mode
    ("LibApproach", "PERS tooldata tUse)", "PERS tooldata tUse\\switch Fast)"),  # an optional one
    ("LibCount", "IF nLibCount>nLibMax THEN", "IF nLibCount<=nLibMax THEN"),  # an IF turned round
    ("LibApproach", "MoveL pAt,v200,fine,tUse;", "MoveL pAt,v200,fine,tUse;\n        WaitTime 0.1;"),  # one more
    ("LibCheck", "nLibCount<3 THEN", "nLibCount<5 THEN"),  # in the error handler
    ("LibPark", "pLibPark:=[[600,", "pLibPark:=[[650,"),  # a CONST of the library it reads
    ("LibCount", "LOCAL CONST num nStep:=2;", "LOCAL CONST num nStep:=4;"),  # a LOCAL it reads
    ("LibPark", "LibHelp;\n    ENDPROC\n\n    LOCAL", "LibHelp;\n        LibHelp;\n    ENDPROC\n\n    LOCAL"),
])  # fmt: skip
def test_a_change_of_what_the_routine_does_changes_its_fingerprint(routine, old, new):
    assert LIBRARY.count(old) == 1
    before, after = prints(LIBRARY), prints(LIBRARY.replace(old, new))
    changed = {name for name in before if before[name] != after.get(name)}
    assert f"LibBase.{routine}" in changed
    assert changed <= {f"LibBase.{r}" for r in ("LibCount", "LibApproach", "LibCheck", "LibPark")}


def test_a_datum_of_the_library_is_named_by_its_module():
    """The same routine reading a datum of another module of the library: another fingerprint."""
    here = "MODULE A(SYSMODULE)\n VAR num nX:=0;\n PROC Use()\n  nX:=1;\n ENDPROC\nENDMODULE\n"
    moved = ("MODULE A(SYSMODULE)\n PROC Use()\n  nX:=1;\n ENDPROC\nENDMODULE\n",
             "MODULE B(SYSMODULE)\n VAR num nX:=0;\nENDMODULE\n")  # fmt: skip
    assert prints(here)["A.Use"] != prints(*moved)["A.Use"]


# --- scope ---------------------------------------------------------------------------------------------------


def parsed_task(*sources: tuple[str, bool]) -> list:
    return [(parse_text(text, path=f"{i}.mod"), system) for i, (text, system) in enumerate(sources)]


def test_the_kit_takes_the_system_modules_and_the_modules_named():
    task = parsed_task((LIBRARY, True), (CELL_DATA, False), (CELL_MAIN, False), (CELL_TOOLS, False))
    modules, refused = kit.scope(task, [])
    assert [(m.name, m.why) for m in modules] == [("LibBase", kit.SYSTEM)] and not refused
    modules, refused = kit.scope(task, ["celltools"])
    assert [(m.name, m.why) for m in modules] == [("LibBase", kit.SYSTEM), ("CellTools", kit.NAMED)]
    with pytest.raises(ValueError, match="--kit-module Nowhere: no module of that name"):
        kit.scope(task, ["Nowhere"])


def test_a_module_moving_to_the_cells_points_is_refused():
    moving = "MODULE CellMoves\n PROC Go()\n  MoveL RelTool(pPick,0,0,-10),v100,fine,tool0;\n ENDPROC\nENDMODULE\n"
    task = parsed_task((LIBRARY, True), (CELL_DATA, False), (CELL_MAIN, False), (moving, False))
    modules, refused = kit.scope(task, ["CellMain", "CellMoves"])
    assert [m.name for m in modules] == ["LibBase"]
    assert [r.name for r in refused] == ["CellMain", "CellMoves"]
    assert "pPick (CellData)" in refused[0].why and "cell code" in refused[0].why  # passed to LibApproach
    own = "MODULE Own\n PROC Go(robtarget pPick)\n  MoveL pPick,v100,fine,tool0;\n ENDPROC\nENDMODULE\n"
    modules, refused = kit.scope(parsed_task((LIBRARY, True), (CELL_DATA, False), (own, False)), ["Own"])
    assert [m.name for m in modules] == ["LibBase", "Own"] and not refused  # its parameter, not the cell's point


def test_the_sysmodule_attribute_makes_a_system_module_among_loose_files():
    modules, _ = kit.scope(parsed_task((LIBRARY, False), (CELL_MAIN, False)), [])
    assert [m.name for m in modules] == ["LibBase"]


# --- the kit folder ------------------------------------------------------------------------------------------


def test_the_kit_folder_holds_the_programs_skeletons_and_its_json(tmp_path, capsys):
    source = backup(tmp_path / "CELL1_BACKUP")
    out = tmp_path / "kit"
    assert main(["kit", str(source), "-o", str(out), "--kit-module", "CellTools", "--kit-module", "CellMain"]) == 0
    printed = capsys.readouterr().out
    assert "CellMain refused" in printed and "written in full" in printed
    data = kit.read(out)
    assert data["schema_version"] == kit.SCHEMA_VERSION and data["fingerprint"] == kit.FINGERPRINT
    assert [(m["name"], m["why"]) for m in data["modules"]] == [("LibBase", kit.SYSTEM), ("CellTools", kit.NAMED)]
    assert [r["name"] for r in data["refused"]] == ["CellMain"]
    routines = {r["key"]: r for r in data["routines"]}
    assert set(routines) == {"LibCount", "LibApproach", "LibPark", "LibBase.LibHelp", "LibCheck", "LibGrip",
                             "LibTwice", "ToolCheck"}  # fmt: skip
    assert routines["LibCount"]["status"] == kit.WRITTEN  # no cell program calls it: written all the same
    assert routines["LibCount"]["file"] == "PROGRAMS/LIBCOUNT.LS"
    assert routines["LibGrip"]["status"] == kit.SKELETON and routines["LibGrip"]["file"] == "TO_COMPLETE/LIBGRIP.LS"
    assert routines["LibTwice"]["status"] == kit.AT_CALLS and routines["LibTwice"]["file"] is None
    assert routines["LibApproach"]["arguments"][0].startswith("AR[1] nDist")
    for entry in routines.values():
        assert len(entry["fingerprint"]) == 64
        if entry["file"]:
            assert (out / entry["file"]).is_file()
    skeleton = (out / "TO_COMPLETE" / "LIBGRIP.LS").read_text("ascii")
    assert "!CROSSARM KIT: TO COMPLETE ;" in skeleton and "!GripLoad lPart, ;" in skeleton
    numbering = data["numbering"]
    registers = {e["key"]: e for e in numbering["registers"]}
    assert registers["nLibCount"]["data"] == "LibBase.nLibCount" and registers["nLibCount"]["kind"] == "module data"
    outputs = {e["key"]: e for e in numbering["digital_outputs"]}
    assert outputs["doLibDone"]["kind"] == "signal"
    programs = {e["key"]: e["name"] for e in numbering["programs"]}
    assert programs["LibCount"] == "LIBCOUNT"
    assert sorted(p.name for p in (out / "RAPID").iterdir()) == ["CellTools.mod", "LibBase.sys"]
    readme = (out / "README.txt").read_text("utf-8")
    assert "MODULES REFUSED" in readme and "CellMain" in readme and "LIBGRIP.LS" in readme
    assert " hour" not in readme and "effort" not in readme.lower()  # counts only
    assert (out / "crossarm_report.html").is_file()


def test_two_cells_with_the_same_library_give_the_same_kit_and_a_change_is_seen(tmp_path):
    quiet = lambda line: None
    first = kit.make([backup(tmp_path / "A")], tmp_path / "kitA", log=quiet)
    second = kit.make([backup(tmp_path / "B", extra={"Other.mod": "MODULE Other\nENDMODULE\n"})], tmp_path / "kitB",
                      log=quiet)  # fmt: skip
    changed = LIBRARY.replace("nLibCount<3 THEN", "nLibCount<5 THEN").replace("PERS num nLibCount:=0;",
                                                                             "PERS num nLibCount:=8;")  # fmt: skip
    third = kit.make([backup(tmp_path / "C", changed)], tmp_path / "kitC", log=quiet)
    prints_of = [{r.key: r.fingerprint for r in k.routines} for k in (first, second, third)]
    assert prints_of[0] == prints_of[1]
    assert sorted(r for r in prints_of[0] if prints_of[0][r] != prints_of[2][r]) == ["LibCheck"]
    numbering = [json.loads((tmp_path / f"kit{c}" / kit.KIT_FILE).read_text("utf-8"))["numbering"] for c in "AB"]
    assert numbering[0] == numbering[1]


def test_a_kit_needs_a_library(tmp_path, capsys):
    loose = tmp_path / "cell.mod"
    loose.write_text(CELL_TOOLS, encoding="utf-8")
    assert main(["kit", str(loose), "-o", str(tmp_path / "kit")]) == 2
    assert "no module for a kit" in capsys.readouterr().err
    with pytest.raises(ValueError, match="not a CrossArm kit"):
        kit.read(tmp_path)
