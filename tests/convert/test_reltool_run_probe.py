# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""RelTool() of a point known now displaced by what is only known at run time, and pose parameters, run on ROBOGUIDE.

tools/make_reltool_run_probe.py converts thirty-four moves twice: displaced at run time (a FOR counter, module data
a routine sets, a num the routine is given) or turned about one axis at run time, as `PR[m]=P[k]`, its six components,
`L P[k] ... Tool_Offset,PR[m]`; a work object's oframe set from an optional pose parameter, a pose parameter's z read;
and written out. results/ holds the
poses ROBOGUIDE recorded after every move.
"""

import sys
from pathlib import Path

import pytest
from helpers import FIXTURES

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from make_reltool_run_probe import MODULE, MOVES, RESULT, conversion, gaps, programs, read_poses

PROBE = FIXTURES / "probes" / "reltoolrun"


def test_the_probe_files_are_those_the_generator_writes():
    assert (PROBE / "RelToolRun.mod").read_bytes() == MODULE.encode("ascii")
    for name, text in programs().items():
        assert (PROBE / f"{name}.LS").read_bytes() == text.encode("ascii")


def test_the_point_known_now_is_moved_to_with_tool_offset():
    result, _ = conversion()
    assert result.coverage.percent == 100.0
    text = (PROBE / "RELRUN.LS").read_text(encoding="ascii")
    assert "PR[99]=P[1]" in text and "L P[1] 200mm/sec FINE Tool_Offset,PR[99]" in text  # a copy of the point, not LPOS
    assert "PR[99,3]=R[1:nDepth]*(-1)" in text and "J P[2] 22% FINE Tool_Offset,PR[99]" in text
    assert "LPOS" not in text.split("CALL RTWITH")[0].replace("PR[R[90]]=LPOS", "")
    with_tool = (PROBE / "RTWITH.LS").read_text(encoding="ascii")
    assert "PR[99,1]=AR[2]" in with_tool and "Tool_Offset,PR[99]" in with_tool  # a routine given its tool: a PR
    shift = (PROBE / "RTSHIFT.LS").read_text(encoding="ascii")
    assert "IF (AR[1]=1) THEN" in shift and "UFRAME[2]=PR[" in shift


@pytest.mark.skipif(not RESULT.exists(), reason="reltoolrun probe not run on ROBOGUIDE yet")
def test_every_move_goes_where_the_move_written_out_goes():
    rows = gaps(read_poses(RESULT.read_text(encoding="utf-8")))
    assert len(rows) == MOVES
    assert max(mm for _, mm, _ in rows) <= 0.01 and max(deg for _, _, deg in rows) <= 0.001


def _turned(turns: str):
    from datetime import datetime

    from helpers import parse_module

    from crossarm.convert import ConversionConfig, convert

    source = ("MODULE M\nCONST robtarget p1:=[[100,0,300],[0,0,1,0],[0,0,0,0],[9E9,9E9,9E9,9E9,9E9,9E9]];\n"
              f"PROC main()\nFOR i FROM 1 TO 3 DO\nMoveL RelTool(p1,0,0,10{turns}),v100,fine,tool0;\nENDFOR\n"
              "ENDPROC\nENDMODULE\n")  # fmt: skip
    return convert([parse_module(source)], ConversionConfig(timestamp=datetime(2026, 1, 1)), sources={"M": source})


def test_a_turn_about_one_axis_known_at_run_time_only_is_its_w_p_or_r():
    for turn, component, others in (("\\Rz:=i", "PR[99,6]=R[1:i]", (4, 5)), ("\\Rx:=-i", "PR[99,4]=R[1:i]*(-1)", (5, 6)),
                                    ("\\Ry:=i*30\\Rz:=0", "PR[99,5]=R[2:Calc1]", (4, 6))):  # fmt: skip
        result = _turned(turn)
        assert not [n for n in result.notes if n.kind == "TODO"], turn
        out = [line.text for line in result.programs[0].program.lines if hasattr(line, "text")]
        assert component in out and all(f"PR[99,{k}]=0" in out for k in others), (turn, out)


def test_turns_about_more_than_one_axis_known_at_run_time_only_stay_todo():
    for turns in ("\\Rx:=i\\Rz:=i", "\\Ry:=i\\Rz:=10"):
        (todo,) = [n.message for n in _turned(turns).notes if n.kind == "TODO"]
        assert todo.startswith("RelTool rotation only known at run time") and "more than one axis" in todo
