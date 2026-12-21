# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""SetDataVal of the value GetDataVal read from the same name changes only the fields set in between
(crossarm.convert.data_by_name): the tools' tframe stays known when a loop over every tooldata sets their load."""

from datetime import datetime

import pytest
from helpers import parse_module

from crossarm.convert import ConversionConfig, convert
from crossarm.convert.compute import Written

STAMP = datetime(2026, 1, 1)
DATA = """PERS tooldata tGun:=[TRUE,[[0,0,200],[1,0,0,0]],[5,[0,0,100],[1,0,0,0],0,0,0]];
PERS tooldata tCup:=[TRUE,[[0,10,150],[1,0,0,0]],[2,[0,0,50],[1,0,0,0],0,0,0]];
CONST robtarget p1:=[[100,0,300],[0,0,1,0],[0,0,0,0],[9E9,9E9,9E9,9E9,9E9,9E9]];
VAR robtarget pX;"""
LOOP = """PROC SetLoads(num nMass)
    VAR tooldata t;
    VAR string sName;
    VAR datapos block;
    SetDataSearch "tooldata"\\Object:="^t", block;
    WHILE GetNextSym(sName, block) DO
        GetDataVal sName\\Block:=block, t;
        IF t.robhold THEN
            t.tload.mass := nMass;
        ENDIF
        SetDataVal sName\\Block:=block, t;
    ENDWHILE
ENDPROC"""
MAIN = """SetLoads 3;
pX := RelTool(p1, 0, 0, -tGun.tframe.trans.z);
MoveL pX, v100, fine, tCup;"""


def module(procs: str) -> str:
    return f"MODULE M\n{DATA}\nPROC main()\n{MAIN}\nENDPROC\n{procs}\nENDMODULE\n"


def written(procs: str) -> Written:
    return Written.of([parse_module(module(procs))])


def todo_in_main(procs: str) -> list[str]:
    source = module(procs)
    result = convert([parse_module(source)], ConversionConfig(timestamp=STAMP), sources={"M": source})
    return [n.message for n in result.notes if n.kind == "TODO" and n.program == "MAIN"]


def test_only_the_fields_changed_between_get_and_set_change():
    found = written(LOOP)
    assert found.type_fields == {"tooldata": frozenset({"TLOAD"})}
    assert found.where(("TGUN", "TFRAME", "TRANS", "Z"), "tooldata") is None
    assert "can change any tooldata (tload)" in found.where(("TGUN", "TLOAD", "MASS"), "tooldata")
    assert found.where(("TGUN",), "tooldata") is not None  # the whole tool: its load changes
    assert todo_in_main(LOOP) == []  # tGun's tframe known: RelTool worked out now


@pytest.mark.parametrize("procs", [
    # another data read into it: SetDataVal copies that one
    LOOP.replace("GetDataVal sName\\Block:=block, t;", 'GetDataVal "tCup", t;'),
    # the name changes between GetDataVal and SetDataVal
    LOOP.replace("        SetDataVal", '        sName := "tGun";\n        SetDataVal'),
    # the whole value set
    LOOP.replace("t.tload.mass := nMass;", "t := tCup;"),
    # given to a routine that may change it
    LOOP.replace("t.tload.mass := nMass;", "Change t;") + "\nPROC Change(INOUT tooldata x)\n    x.tframe.trans.z := 1;\nENDPROC",
    # no GetDataVal before it in the same statement list
    LOOP.replace("        GetDataVal sName\\Block:=block, t;\n", ""),
    # other options
    LOOP.replace("SetDataVal sName\\Block:=block, t;", "SetDataVal sName, t;"),
])  # fmt: skip
def test_any_field_may_change_otherwise(procs):
    found = written(procs)
    assert "tooldata" not in found.type_fields
    assert found.where(("TGUN", "TFRAME", "TRANS", "Z"), "tooldata") is not None
    assert any("changed by the programs" in m for m in todo_in_main(procs))


def test_a_tool_built_from_one_whose_load_is_set_by_name_says_why_it_is_not_known():
    func = """FUNC tooldata Longer(tooldata tFrom,num dz)
    VAR tooldata tOut;
    tOut:=tFrom;
    tOut.tframe.trans.z:=tOut.tframe.trans.z+dz;
    RETURN tOut;
ENDFUNC"""
    source = module(LOOP + "\n" + func).replace("SetLoads 3;", "SetLoads 3;\ntCup:=Longer(tGun,20);")
    result = convert([parse_module(source)], ConversionConfig(timestamp=STAMP), sources={"M": source})
    found = [n.message for n in result.notes if n.kind == "TODO" and n.program == "MAIN"]
    assert found and all("Hole(" not in m and "is not a value" not in m for m in found), found
    assert any("'tGun.tload' is changed by the programs" in m for m in found), found
