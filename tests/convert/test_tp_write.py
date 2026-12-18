# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""TPWrite (crossarm.convert.tp_write): MESSAGE for a fixed text, a value known at conversion time written into it as
RAPID writes it, a value known at run time shown with --karel by CALL CA_TPWRITE on the USER screen. Measured:
tools/make_tpwrite_probe.py (RAPID's texts on RobotStudio, the lines CA_TPWRITE writes on ROBOGUIDE)."""

import sys
from datetime import datetime
from pathlib import Path

import pytest
from helpers import parse_module

from crossarm.convert import ConversionConfig, convert
from crossarm.convert.blockers import Blocker
from crossarm.convert.tp_write import rapid_fixed, rapid_num, value_text
from crossarm.karel import PROGRAMS, called

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import make_tpwrite_probe as probe

STAMP = datetime(2026, 1, 1)
DATA = ("VAR num nParts:=0;\nVAR num nGap:=0;\nVAR bool bOk:=FALSE;\nVAR string sName:=\"x\";\nVAR robtarget pAt;\n"
        "CONST num nLimit:=250;\nCONST robtarget pHome:=[[1817.3,905.17,-879.11],[1,0,0,0],[0,0,0,0],"
        "[9E9,9E9,9E9,9E9,9E9,9E9]];")  # fmt: skip
CHANGES = ("PROC Change()\n  nParts:=nParts+1;\n  nGap:=nGap/3;\n  bOk:=NOT bOk;\n  sName:=sName+\"y\";\n"
           "  pAt:=CRobT(\\Tool:=tool0);\nENDPROC")  # fmt: skip


def run(body: str, karel: bool = False, values: str = "text"):
    source = f"MODULE M\n{DATA}\nPROC main()\n{body}\nENDPROC\n{CHANGES}\nENDMODULE\n"
    config = ConversionConfig(timestamp=STAMP, karel=karel, tpwrite_values=values)
    return convert([parse_module(source)], config, routines=["main"], sources={"M": source})


def lines(result) -> list[str]:
    return [line.text for line in result.programs[0].program.lines[1:]]


def notes(result, kind: str) -> list[str]:
    return [note.message for note in result.notes if note.kind == kind]


# -- RAPID's texts (measured on RobotStudio: tests/fixtures/probes/tpwrite/results/tpwrite_robotstudio.txt) -------


def test_numbers_are_written_as_rapid_writes_them():
    written = probe.stored(probe.RAPID_RESULT)
    assert written["run"] == "done"
    for key, _expr, kind, value in probe.RAPID_CASES:
        assert probe.crossarm_text(kind, value) == written[key], key


@pytest.mark.parametrize(("value", "text"), [(13, "13"), (-2.5, "-2.5"), (3.14159265, "3.14159"), (1 / 3, "0.333333"),
                                             (123456.7, "123457"), (1234567, "1234567"), (1234567.8, "1.23457E+6"),
                                             (0.0000123, "1.23E-5"), (99.99999, "100"), (0.1 + 0.2, "0.3"),
                                             (2.0000001, "2")])  # fmt: skip
def test_rapid_num(value, text):
    assert rapid_num(value) == text


def test_rapid_fixed_rounds_a_half_to_the_even_digit():
    assert [rapid_fixed(v, d) for v, d in ((2.5, 0), (-2.5, 0), (3.5, 0), (0.125, 2), (13, 2), (-0.5, 1))] == \
        ["2", "-2", "4", "0.12", "13.00", "-0.5"]  # fmt: skip


def test_value_text_of_each_kind():
    assert value_text("bool", True) == "TRUE"
    assert value_text("pos", [1817.3, 905.17, -879.11]) == "[1817.3,905.17,-879.11]"
    assert value_text("orient", [1, 0, 0, 0]) == "[1,0,0,0]"
    assert value_text("dnum", 4294967295) == "4294967295"
    assert value_text("pos", [1, 2]) is None


# -- without --karel ---------------------------------------------------------------------------------------------


def test_a_value_known_at_conversion_time_is_written_into_the_message():
    result = run('TPWrite "Limit "\\Num:=nLimit;\nTPWrite "On "\\Bool:=nLimit>9;\nTPWrite "Bits "\\Num:=nLimit*4+0.5;')
    assert lines(result) == ["MESSAGE[Limit 250]", "MESSAGE[On TRUE]", "MESSAGE[Bits 1000.5]"]
    assert not notes(result, "TODO") and not notes(result, "WARNING")


def test_a_point_is_never_written_as_known_it_is_touched_up_at_commissioning():
    result = run('TPWrite "Home "\\Pos:=pHome.trans;\nTPWrite "X "\\Num:=pHome.trans.x;')
    assert lines(result) == ["MESSAGE[Home]", "MESSAGE[X]"]
    assert len([w for w in notes(result, "WARNING") if "value not shown" in w]) == 2


def test_a_value_known_at_run_time_is_left_out_and_said_to_convert_with_karel():
    result = run('TPWrite "Parts: "\\Num:=nParts;\nTPWrite "Gap "+NumToStr(nGap,2);')
    assert lines(result) == ["MESSAGE[Parts:]", "MESSAGE[Gap]"]
    warned = notes(result, "WARNING")
    assert all("converts with --karel" in w for w in warned) and len(warned) == 2
    assert called(lines(result)) == []


def test_only_a_value_stays_a_todo_that_karel_converts():
    result = run("TPWrite ValToStr(nParts);")
    assert lines(result)[0].startswith("!TODO")
    assert "only a value" in notes(result, "TODO")[0] and "converts with --karel" in notes(result, "TODO")[0]
    assert result.karel_todo == 1


# -- with --karel ------------------------------------------------------------------------------------------------


def test_karel_shows_a_number_a_bool_and_a_text_on_the_user_screen():
    result = run('TPWrite "Parts: "\\Num:=nParts;\nTPWrite "Gap "+NumToStr(nGap,2)+" mm";\nTPWrite "Ok "\\Bool:=bOk;\n'
                 'TPWrite "Cell "+sName+" #"+ValToStr(nParts);', karel=True)  # fmt: skip
    assert lines(result) == [
        "CALL CA_TPWRITE(1,10,'Parts: ',R[1])",
        "CALL CA_TPWRITE(1,2,'Gap ',R[200],' mm')",
        "IF (F[1]) THEN", "R[2:Calc1]=1", "ELSE", "R[2:Calc1]=0", "ENDIF",
        "CALL CA_TPWRITE(1,11,'Ok ',R[2])",
        "CALL CA_TPWRITE(1,10,'Cell ',SR[1],' #',R[1])",
    ]  # fmt: skip
    assert not notes(result, "WARNING") and not notes(result, "TODO")
    assert result.karel_programs == ["CA_TPWRITE"]


def test_karel_writes_a_position_from_its_register_and_a_comparison_as_a_bool():
    result = run('TPWrite "At "\\Pos:=pAt.trans;\nTPWrite "Over "\\Bool:=nParts>nLimit;', karel=True)
    text = lines(result)
    assert text[:4] == ["R[1:Calc1]=PR[99,1]", "R[2:Calc2]=PR[99,2]", "R[3:Calc3]=PR[99,3]",
                        "CALL CA_TPWRITE(1,10,'At [',R[1],',',R[2],',',R[3],']')"]
    assert "IF (R[4]>250) THEN" in text and text[-1] == "CALL CA_TPWRITE(1,11,'Over ',R[1])"


def test_formats_or_parts_past_one_call_take_several_whose_first_argument_says_which_part():
    result = run('TPWrite "P"+NumToStr(nParts,1)+" G"+NumToStr(nGap,3)+" "+ValToStr(nGap)+" it\'s";', karel=True)
    assert lines(result) == ["CALL CA_TPWRITE(2,1,'P',R[200],' G')", "CALL CA_TPWRITE(3,3,R[199],' ')",
                             "CALL CA_TPWRITE(4,10,R[199],' it`s')"]  # fmt: skip


def test_karel_writes_a_long_fixed_text_and_warns_past_the_screen_width():
    result = run('TPWrite "A text longer than the 24 characters MESSAGE shows";\nTPWrite "Short";', karel=True)
    assert lines(result) == ["CALL CA_TPWRITE(1,10,'A text longer than the 24 characters M','ESSAGE shows')",
                             "MESSAGE[Short]"]  # fmt: skip
    cut = "TPWrite line of 50 characters or more: the USER screen shows the first 40 of a line"
    assert notes(result, "WARNING") == [cut]


def test_an_orientation_at_run_time_stays_a_warning_with_karel():
    result = run('TPWrite "Rot "\\Orient:=pAt.rot;', karel=True)
    assert lines(result) == ["MESSAGE[Rot]"]
    assert "quaternion" in notes(result, "WARNING")[0]
    assert [n.category for n in result.notes] == [Blocker.MESSAGE_VALUE]


def test_karel_converts_what_the_todo_setting_keeps():
    result = run('TPWrite "Parts: "\\Num:=nParts;', karel=True, values="todo")
    assert lines(result) == ["CALL CA_TPWRITE(1,10,'Parts: ',R[1])"]
    result = run('TPWrite "Parts: "\\Num:=nParts;', values="todo")
    assert lines(result)[0].startswith("!TODO") and "converts with --karel" in notes(result, "TODO")[0]


def test_the_library_program_is_described():
    assert PROGRAMS["CA_TPWRITE"].source == "ca_tpwrite.kl"
    assert called(["CALL CA_TPWRITE(1,10,'x',R[1])"]) == ["CA_TPWRITE"]
