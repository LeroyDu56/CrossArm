# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""convert --kit (crossarm.kit_use): a cell taking its standard library's programs and numbers from the kit."""

import json
import shutil
from pathlib import Path

import pytest
from test_kit import LIBRARY, backup

from crossarm import kit, kit_use, pipeline
from crossarm.cli import main
from crossarm.convert import ConversionConfig

QUIET = lambda line: None


@pytest.fixture(autouse=True)
def evaluation(tmp_path, monkeypatch):
    monkeypatch.setenv("CROSSARM_LICENCE", str(tmp_path / "none.licence"))


CALLS_CHECK = """MODULE CellMain
    PROC main()
        LibApproach pPick,50,tGrip;
        LibCount;
        LibPark;
        LibCheck;
    ENDPROC
ENDMODULE
"""


def make_kit(tmp_path: Path, library: str = LIBRARY) -> Path:
    kit.make([backup(tmp_path / "KIT_SOURCE", library)], tmp_path / "kit", log=QUIET)
    return tmp_path / "kit"


def convert(source: Path, out: Path, kit_folder: Path | None = None, config: ConversionConfig | None = None,
            lines: list[str] | None = None) -> pipeline.RunOutput:  # fmt: skip
    return pipeline.run([source], out, config, log=(lines.append if lines is not None else QUIET), kit=kit_folder)


def mapping(out: Path) -> dict:
    return json.loads((out / "TASK1" / "crossarm_mapping.json").read_text("utf-8"))


def program_lines(text: str) -> list[str]:
    """The /MN lines of a .LS, without the licence mark."""
    body = text.split("/MN", 1)[1].split("/POS", 1)[0]
    return [line.split(":", 1)[1] for line in body.splitlines() if ":" in line][2:]


# --- the kit's programs and numbers -------------------------------------------------------------------------


def test_a_cell_with_the_same_library_takes_the_kits_programs_and_numbers(tmp_path):
    kit_folder = make_kit(tmp_path)
    cell = backup(tmp_path / "CELL2", extra={"CellMain.mod": CALLS_CHECK})
    alone = convert(cell, tmp_path / "alone").tasks[0]
    lines: list[str] = []
    out = convert(cell, tmp_path / "with", kit_folder, lines=lines)
    task = out.tasks[0]
    data = kit.read(kit_folder)
    summary = json.loads((tmp_path / "with" / "TASK1" / "crossarm_summary.json").read_text("utf-8"))
    assert summary["kit"]["routines_taken"] == 5  # LibApproach, LibCount, LibPark, LibHelp, LibCheck
    assert summary["kit"]["routines_differing"] == [] and summary["kit"]["numbering_conflicts"] == 0
    assert any("5 programs of the library taken from the kit" in line for line in lines)
    # Every program of a routine taken is the kit's file, line for line.
    routines = {r["program"]: r for r in data["routines"] if r["program"]}
    for name in ("LIBAPPROACH", "LIBCOUNT", "LIBPARK", "LIBHELP", "LIBCHECK"):
        written = (tmp_path / "with" / "TASK1" / f"{name}.LS").read_text("ascii")
        assert program_lines(written) == program_lines((kit_folder / routines[name]["file"]).read_text("ascii"))
    # The library's data have the kit's numbers.
    numbers = mapping(tmp_path / "with")
    for table, entries in data["numbering"].items():
        for entry in entries:
            if entry["key"] in numbers.get(table, {}):
                assert numbers[table][entry["key"]] == entry.get("name", entry.get("number")), (table, entry)
    # The library's TODO and warnings are the kit's: the cell keeps its own only.
    assert task.todo <= alone.todo
    report = (tmp_path / "with" / "TASK1" / "crossarm_report.md").read_text("utf-8")
    assert "## Standard library taken from its kit" in report and "5 programs taken from the kit" in report
    assert " hour" not in report.split("## Standard library taken from its kit")[1]


def test_a_program_completed_by_hand_in_the_kit_is_the_one_written(tmp_path):
    kit_folder = make_kit(tmp_path)
    data = kit.read(kit_folder)
    count = next(r for r in data["routines"] if r["name"] == "LibCount")
    path = kit_folder / count["file"]
    text = path.read_text("ascii")
    assert "!RAPID LibBase.LibCount ;" in text
    path.write_text(text.replace("!RAPID LibBase.LibCount ;", "!completed by hand ;"), encoding="ascii")
    out = tmp_path / "with"
    convert(backup(tmp_path / "CELL2"), out, kit_folder)
    assert "!completed by hand ;" in (out / "TASK1" / "LIBCOUNT.LS").read_text("ascii")
    # A file the kit holds that is no longer a program: said, the cell's conversion kept.
    path.write_text(text.replace("/MN", "/MN\n  9:  oops ;"), encoding="ascii")
    lines: list[str] = []
    convert(backup(tmp_path / "CELL3"), tmp_path / "broken", kit_folder, lines=lines)
    assert any("LibBase.LibCount (the kit's RAPID) the kit's file PROGRAMS/LIBCOUNT.LS is not a program CrossArm"
               in line for line in lines)  # fmt: skip


def test_a_routine_that_differs_from_the_kit_is_said_and_converted_with_the_cell(tmp_path):
    kit_folder = make_kit(tmp_path)
    changed = LIBRARY.replace("nLibCount:=nLibCount+nStep;", "nLibCount:=nLibCount+nStep+1;")
    lines: list[str] = []
    out = tmp_path / "with"
    convert(backup(tmp_path / "CELL3", changed), out, kit_folder, lines=lines)
    summary = json.loads((out / "TASK1" / "crossarm_summary.json").read_text("utf-8"))
    assert summary["kit"]["routines_differing"] == ["LibBase.LibCount"]
    assert any("not the kit's, converted here: LibBase.LibCount" in line for line in lines)
    written = (out / "TASK1" / "LIBCOUNT.LS").read_text("ascii")
    assert "+1" in written  # the cell's own RAPID, converted
    report = (out / "TASK1" / "crossarm_report.md").read_text("utf-8")
    assert "LibBase.LibCount differs from the kit" in report


def test_a_routine_the_cell_converts_otherwise_is_said_and_not_taken(tmp_path):
    kit_folder = make_kit(tmp_path)
    data = json.loads((kit_folder / kit.KIT_FILE).read_text("utf-8"))
    for entry in data["routines"]:  # as if the kit's conversion had written another program
        if entry["name"] == "LibCount":
            entry["digest"] = "0" * 64
    (kit_folder / kit.KIT_FILE).write_text(json.dumps(data), encoding="utf-8")
    lines: list[str] = []
    convert(backup(tmp_path / "CELL2"), tmp_path / "with", kit_folder, lines=lines)
    summary = json.loads((tmp_path / "with" / "TASK1" / "crossarm_summary.json").read_text("utf-8"))
    assert summary["kit"]["converted_here"] == ["LibBase.LibCount"]
    assert any("LibBase.LibCount (the kit's RAPID) converted otherwise in this cell" in line for line in lines)


# --- the cell's mapping file keeps priority -----------------------------------------------------------------


def test_a_cells_mapping_given_again_with_the_kit_gives_the_same_numbers(tmp_path):
    kit_folder = make_kit(tmp_path)
    cell = backup(tmp_path / "CELL2", extra={"CellMain.mod": CALLS_CHECK})
    convert(cell, tmp_path / "first")
    given = tmp_path / "first" / "TASK1" / "crossarm_mapping.json"
    lines: list[str] = []
    convert(cell, tmp_path / "again", kit_folder, ConversionConfig.from_mapping_file(given), lines)
    before, after = json.loads(given.read_text("utf-8")), mapping(tmp_path / "again")
    for table, numbers in before.items():
        if isinstance(numbers, dict) and not table.startswith("_"):
            for key, number in numbers.items():
                assert after[table][key] == number, (table, key)
    # Where the kit numbers a key otherwise, it is said: never the cell renumbered silently.
    kit_numbers = {(t, e["key"]): e.get("name", e.get("number")) for t, entries in kit.read(kit_folder)["numbering"].items()
                   for e in entries}  # fmt: skip
    differing = [(t, k) for t, numbers in before.items() if isinstance(numbers, dict) for k, v in numbers.items()
                 if (t, k) in kit_numbers and kit_numbers[(t, k)] != v]  # fmt: skip
    assert differing, "the test needs a key the cell numbers otherwise than the kit"
    report = (tmp_path / "again" / "TASK1" / "crossarm_report.md").read_text("utf-8")
    for table, key in differing:
        assert f"{table}.{key}: the cell's mapping file gives" in report
        assert any(f"kit numbering conflict: {table}.{key}:" in line for line in lines)


def test_a_kit_number_the_cells_mapping_gives_another_key_is_said(tmp_path):
    kit_folder = make_kit(tmp_path)
    numbering = kit.read(kit_folder)["numbering"]
    count = next(e for e in numbering["registers"] if e["key"] == "nLibCount")
    config = ConversionConfig(registers={"NCELLOWN": count["number"]})
    lines: list[str] = []
    convert(backup(tmp_path / "CELL2"), tmp_path / "with", kit_folder, config, lines)
    assert any(f"registers.nLibCount: the kit gives it {count['number']}, which the cell's mapping file gives NCELLOWN"
               in line for line in lines)  # fmt: skip
    assert mapping(tmp_path / "with")["registers"]["nLibCount"] != count["number"]


def test_impose_numbers_only_the_keys_the_cell_uses():
    data = {"numbering": {"registers": [{"key": "nUsed", "number": 7}, {"key": "nUnused", "number": 8}],
                          "programs": [{"key": "LibX", "name": "LIBX"}]}}  # fmt: skip
    found = kit_use.Kit(Path("."), "K", data, {}, set(), {})
    config, conflicts = kit_use.impose(ConversionConfig(), found, {"registers": {"NUSED"}, "programs": {"LIBX"}})
    assert config.registers == {"NUSED": 7} and config.programs == {"LIBX": "LIBX"} and conflicts == []
    config, conflicts = kit_use.impose(ConversionConfig(registers={"NUSED": 3}), found, {"registers": {"NUSED"}})
    assert config.registers == {"NUSED": 3} and [c.text() for c in conflicts] == [
        "registers.nUsed: the cell's mapping file gives 3, the kit 7: the cell's kept"]


# --- the kit itself -----------------------------------------------------------------------------------------


def test_a_kit_of_another_fingerprint_scheme_is_worked_out_again_from_its_rapid(tmp_path):
    kit_folder = make_kit(tmp_path)
    data = json.loads((kit_folder / kit.KIT_FILE).read_text("utf-8"))
    data["fingerprint"] = "rapid-ast-0"
    for entry in data["routines"]:
        entry["fingerprint"] = "x"
    (kit_folder / kit.KIT_FILE).write_text(json.dumps(data), encoding="utf-8")
    convert(backup(tmp_path / "CELL2"), tmp_path / "again", kit_folder)
    summary = json.loads((tmp_path / "again" / "TASK1" / "crossarm_summary.json").read_text("utf-8"))
    assert summary["kit"]["routines_taken"] == 4 and summary["kit"]["routines_differing"] == []
    shutil.rmtree(kit_folder / kit.RAPID)
    lines: list[str] = []
    convert(backup(tmp_path / "CELL3"), tmp_path / "none", kit_folder, lines=lines)
    summary = json.loads((tmp_path / "none" / "TASK1" / "crossarm_summary.json").read_text("utf-8"))
    assert summary["kit"]["routines_taken"] == 0 and len(summary["kit"]["routines_differing"]) == 4
    assert any("its RAPID folder is missing" in line for line in lines)


def test_without_kit_nothing_is_said_of_one(tmp_path):
    convert(backup(tmp_path / "CELL2"), tmp_path / "out")
    summary = json.loads((tmp_path / "out" / "TASK1" / "crossarm_summary.json").read_text("utf-8"))
    assert "kit" not in summary and "kit" not in summary["options"]
    assert "Standard library taken" not in (tmp_path / "out" / "TASK1" / "crossarm_report.md").read_text("utf-8")


def test_convert_kit_on_the_command_line(tmp_path, capsys):
    kit_folder = make_kit(tmp_path)
    out = tmp_path / "with"
    assert main(["convert", str(backup(tmp_path / "CELL2")), "-o", str(out), "--kit",
                 str(kit_folder / kit.KIT_FILE)]) == 0  # fmt: skip
    assert "programs of the library taken from the kit" in capsys.readouterr().out
    assert main(["convert", str(backup(tmp_path / "CELL3")), "-o", str(tmp_path / "x"), "--kit",
                 str(tmp_path)]) == 2  # fmt: skip
    assert "not a CrossArm kit" in capsys.readouterr().err


# --- crossarm kit: the cell's data, the room on the controller ----------------------------------------------


CELL_READ = """MODULE CellData
    CONST robtarget pPick:=[[400,100,300],[0,1,0,0],[0,0,0,0],[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]];
    PERS tooldata tGrip:=[TRUE,[[0,0,120],[1,0,0,0]],[2,[0,0,50],[1,0,0,0],0,0,0]];
    PERS num nCellParts:=0;
ENDMODULE
"""
LIBRARY_READING_THE_CELL = LIBRARY.replace("""    FUNC num LibTwice""", """    PROC LibCellReady()
        IF nCellParts>=1000 THEN
            nCellParts:=0;
        ENDIF
    ENDPROC

    FUNC num LibTwice""")


def test_the_kit_reads_the_data_the_cell_declares(tmp_path):
    made = kit.make([backup(tmp_path / "A", LIBRARY_READING_THE_CELL, {"CellData.mod": CELL_READ})], tmp_path / "kit",
                    log=QUIET)  # fmt: skip
    ready = next(r for r in made.routines if r.name == "LibCellReady")
    assert ready.status == kit.WRITTEN and ready.todo == []
    entry = next(e for e in kit.read(tmp_path / "kit")["numbering"]["registers"] if e["key"] == "nCellParts")
    assert entry["kind"] == "cell data" and entry["type"] == "num" and entry["data"] is None
    assert not (tmp_path / "kit" / "PROGRAMS" / "MAIN.LS").exists()  # the cell's routines are not converted


def big_library(routines: int) -> str:
    lines = ["MODULE LibBig(SYSMODULE,NOSTEPIN)"]
    for k in range(routines):
        lines += [f'    PERS string sLibMsg{k}:="";', f"    PROC LibBig{k}(num nValue)",
                  f'        TPWrite "Station {k} ready";', f'        sLibMsg{k}:="STATE{k}";',
                  f'        IF sLibMsg{k}="STOP{k}" nValue:=0;', "    ENDPROC"]  # fmt: skip
    return "\n".join([*lines, "ENDMODULE", ""])


def test_a_large_library_says_the_room_it_uses_and_its_todo_for_lack_of_room_apart(tmp_path):
    made = kit.make([backup(tmp_path / "BIG", big_library(110))], tmp_path / "kit", log=QUIET)
    assert len(made.routines) == 110 and all(r.program for r in made.routines)
    data = kit.read(tmp_path / "kit")
    strings = next(c for c in data["capacity"] if c["resource"] == "SR")
    assert strings["used"] == strings["limit"] == 25
    assert data["todo_for_capacity"] > 0
    assert data["todo_for_capacity"] == data["todo_by_cause"]["more numbers used than the controller holds"]
    readme = (tmp_path / "kit" / "README.txt").read_text("utf-8")
    assert "SR: 25 of 25 used, full" in readme and "only for lack of room on the controller" in readme


# --- routines of the cell the library calls -----------------------------------------------------------------

LIBRARY_CALLING_THE_CELL = LIBRARY.replace("""    FUNC num LibTwice""", """    PROC LibEnd()
        LibCount;
        CellDone nLibCount;
    ENDPROC

    FUNC num LibTwice""")
CELL_DONE = """MODULE CellHook
    PROC CellDone(num nCount)
        IF nCount>2 SetDO doLibDone,0;
    ENDPROC
ENDMODULE
"""
CALLS_END = CALLS_CHECK.replace("        LibCheck;\n", "        LibEnd;\n")


def test_a_routine_of_the_cell_the_library_calls_is_called_and_never_written_in_the_kit(tmp_path):
    made = kit.make([backup(tmp_path / "A", LIBRARY_CALLING_THE_CELL, {"CellHook.mod": CELL_DONE})], tmp_path / "kit",
                    log=QUIET)  # fmt: skip
    end = next(r for r in made.routines if r.name == "LibEnd")
    assert end.status == kit.WRITTEN and end.todo == []
    assert any("CALL CELLDONE(" in line for line in (tmp_path / "kit" / end.file).read_text("ascii").splitlines())
    assert not (tmp_path / "kit" / "PROGRAMS" / "CELLDONE.LS").exists()
    data = kit.read(tmp_path / "kit")
    assert data["cell_routines"] == [{"name": "CellDone", "program": "CELLDONE", "parameters": "num nCount",
                                      "called_by": ["LibBase.LibEnd"], "read_from": "CellHook"}]  # fmt: skip
    entry = next(e for e in data["numbering"]["programs"] if e["key"] == "CellDone")
    assert entry["kind"] == "cell routine" and entry["name"] == "CELLDONE"
    assert "not in the backup" not in (tmp_path / "kit" / "README.txt").read_text("utf-8")


def test_a_cell_writing_the_routine_takes_the_caller_and_a_cell_without_it_is_told(tmp_path):
    kit.make([backup(tmp_path / "A", LIBRARY_CALLING_THE_CELL, {"CellHook.mod": CELL_DONE})], tmp_path / "kit",
             log=QUIET)  # fmt: skip
    other_hook = CELL_DONE.replace("IF nCount>2 SetDO doLibDone,0;", "SetDO doLibDone,1;")
    cell = backup(tmp_path / "B", LIBRARY_CALLING_THE_CELL, {"CellMain.mod": CALLS_END, "CellHook.mod": other_hook})
    convert(cell, tmp_path / "with", tmp_path / "kit")
    summary = json.loads((tmp_path / "with" / "TASK1" / "crossarm_summary.json").read_text("utf-8"))
    assert "LibBase.LibEnd" not in summary["kit"]["converted_here"] and summary["kit"]["cell_routines_missing"] == []
    assert (tmp_path / "with" / "TASK1" / "CELLDONE.LS").exists()  # the cell's own, written by the cell
    lacking = backup(tmp_path / "C", LIBRARY_CALLING_THE_CELL, {"CellMain.mod": CALLS_END})
    lines: list[str] = []
    out = convert(lacking, tmp_path / "without", tmp_path / "kit", lines=lines)
    summary = json.loads((tmp_path / "without" / "TASK1" / "crossarm_summary.json").read_text("utf-8"))
    assert summary["kit"]["cell_routines_missing"] == ["CellDone"]
    assert "LibBase.LibEnd" in summary["kit"]["converted_here"]
    notes = out.tasks[0].result.notes
    assert any(n.kind == "WARNING" and "CellDone(num nCount), a routine each cell writes" in n.message for n in notes)
    assert any(n.kind == "TODO" and "CellDone" in n.message for n in notes)
    assert any("CellDone, a routine each cell writes, is not in this cell" in line for line in lines)
    assert "CALL CELLDONE" not in (tmp_path / "without" / "TASK1" / "LIBEND.LS").read_text("ascii")
