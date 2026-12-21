# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""crossarm fleet: the backups of several cells converted at once with one kit, and the fleet report (counts)."""

import json
import re
from pathlib import Path

import pytest
from test_kit import LIBRARY, backup

from crossarm import app, fleet, pipeline
from crossarm.cli import main

QUIET = lambda line: None

FLEET_LIBRARY = LIBRARY.replace("""    FUNC num LibTwice""", """    PROC LibEnd()
        LibCount;
        CellDone nLibCount;
    ENDPROC

    FUNC num LibTwice""")
CHANGED_LIBRARY = FLEET_LIBRARY.replace("nLibCount:=nLibCount+nStep;", "nLibCount:=nLibCount+nStep+1;")
MAIN = """MODULE CellMain
    PROC main()
        LibApproach pPick,50,tGrip;
        LibPark;
        LibEnd;
    ENDPROC
ENDMODULE
"""


def hook(action: str) -> str:
    return f"MODULE CellHook\n    PROC CellDone(num nCount)\n        {action}\n    ENDPROC\nENDMODULE\n"


@pytest.fixture(autouse=True)
def evaluation(tmp_path, monkeypatch):
    monkeypatch.setenv("CROSSARM_LICENCE", str(tmp_path / "none.licence"))


@pytest.fixture
def cells(tmp_path) -> list[Path]:
    """Three cells of one line: the same library in the first two, one routine changed in the third; each writes
    the routine the library calls its own way."""
    return [backup(tmp_path / "LINE_1", FLEET_LIBRARY, {"CellMain.mod": MAIN, "CellHook.mod": hook("SetDO doLibDone,1;")}),
            backup(tmp_path / "LINE_2", FLEET_LIBRARY, {"CellMain.mod": MAIN, "CellHook.mod": hook("WaitTime 1;")}),
            backup(tmp_path / "LINE_3", CHANGED_LIBRARY, {"CellMain.mod": MAIN, "CellHook.mod": hook("Stop;")})]  # fmt: skip


def written(folder: Path) -> dict[str, str]:
    """The programs, mapping and points of an output, without the programs' dates."""
    out = {}
    for path in sorted(folder.rglob("*")):
        if path.suffix in (".LS", ".json") and path.name != "crossarm_summary.json":
            text = path.read_text("utf-8", errors="replace")
            out[path.relative_to(folder).as_posix()] = re.sub(r"(?m)^(CREATE|MODIFIED)\s*=.*$", "", text)
    return out


def test_a_fleet_shares_one_kit_and_counts_each_cell(tmp_path, cells):
    made = fleet.run(cells, tmp_path / "fleet", log=QUIET)
    assert (tmp_path / "fleet" / "kit" / "crossarm_kit.json").is_file()
    assert [p.parent.name for p in (tmp_path / "fleet").rglob("crossarm_kit.json")] == ["kit"]  # written once
    assert [c.name for c in made.cells] == ["LINE_1", "LINE_2", "LINE_3"] and not made.failed
    first, second, third = (c.tasks[0] for c in made.cells)
    assert first.differing == second.differing == [] and third.differing == ["LibBase.LibCount"]
    assert "LibBase.LibCount" in second.taken and "LibBase.LibCount" not in third.taken
    assert "LibBase.LibEnd" in third.taken  # its RAPID and its program are the kit's: LibCount is called by name
    assert sorted(second.own_modules) == ["CellData", "CellHook", "CellMain", "CellTools"]
    assert second.own_instructions > 0 and 0 < second.own_percent <= 100
    data = json.loads((tmp_path / "fleet" / fleet.FLEET_FILE).read_text("utf-8"))
    assert data["schema_version"] == 1 and data["kit"]["made_here"] and data["kit"]["cell_routines"] == ["CellDone"]
    row = next(r for r in data["library"] if r["routine"] == "LibBase.LibCount")
    assert row["differs_in"] == ["LINE_3"] and row["taken_in"] == ["LINE_1", "LINE_2"]
    report = (tmp_path / "fleet" / fleet.REPORT_MD).read_text("utf-8")
    assert "| `LibBase.LibCount` | LINE_3 |" in report
    for text in (report, json.dumps(data), (tmp_path / "fleet" / fleet.REPORT_HTML).read_text("utf-8")):
        assert not re.search(r"hour|day|effort|cost", text, re.IGNORECASE)  # counts only


def test_each_cell_is_what_convert_kit_writes(tmp_path, cells):
    fleet.run(cells, tmp_path / "fleet", log=QUIET)
    pipeline.run([cells[2]], tmp_path / "alone", log=QUIET, kit=tmp_path / "fleet" / "kit")
    assert written(tmp_path / "fleet" / "LINE_3") == written(tmp_path / "alone")


def test_a_cells_mapping_keeps_priority_and_the_conflict_is_counted(tmp_path, cells):
    fleet.run(cells[:1], tmp_path / "first", log=QUIET)
    mapping = json.loads((tmp_path / "first" / "LINE_1" / "TASK1" / "crossarm_mapping.json").read_text("utf-8"))
    key = next(iter(mapping["registers"]))
    mapping["registers"][key] = 77
    (tmp_path / "cell2.json").write_text(json.dumps(mapping), encoding="utf-8")
    made = fleet.run(cells, tmp_path / "fleet", maps={"line_2": tmp_path / "cell2.json"}, log=QUIET)
    second = made.cells[1].tasks[0]
    assert any(f"registers.{key}" in text for text in second.conflicts)
    numbers = json.loads((tmp_path / "fleet" / "LINE_2" / "TASK1" / "crossarm_mapping.json").read_text("utf-8"))
    assert numbers["registers"][key] == 77
    assert made.cells[0].tasks[0].conflicts == []
    with pytest.raises(ValueError, match="no backup of that name"):
        fleet.run(cells, tmp_path / "other", maps={"LINE_9": tmp_path / "cell2.json"}, log=QUIET)


def test_a_backup_that_cannot_be_converted_is_said_and_the_others_are(tmp_path, cells, capsys):
    empty = tmp_path / "EMPTY"
    empty.mkdir()
    code = main(["fleet", str(cells[0]), str(empty), str(cells[1]), "-o", str(tmp_path / "fleet")])
    assert code == 1
    data = json.loads((tmp_path / "fleet" / fleet.FLEET_FILE).read_text("utf-8"))
    assert [c["name"] for c in data["cells"]] == ["LINE_1", "EMPTY", "LINE_2"]
    assert "error" in data["cells"][1] and data["cells"][2]["tasks"]
    assert "1 of 3 backups not converted" in (tmp_path / "fleet" / fleet.REPORT_MD).read_text("utf-8")
    assert "2 of 3 cells converted" in capsys.readouterr().out


def test_fleet_on_the_command_line(tmp_path, cells, capsys):
    assert "fleet" in app.CLI_COMMANDS
    assert main(["fleet", *map(str, cells[:2]), "-o", str(tmp_path / "fleet")]) == 0
    assert main(["fleet", str(cells[2]), "--kit", str(tmp_path / "fleet" / "kit"), "-o", str(tmp_path / "f2")]) == 0
    assert not (tmp_path / "f2" / "kit").exists()  # a kit given is used where it is
    assert main(["fleet", str(cells[0]), "--kit", str(tmp_path / "fleet" / "kit"), "--kit-module", "CellMain"]) == 2
    assert main(["fleet", str(cells[0]), "--map", "nofile"]) == 2
    capsys.readouterr()
