# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""tools/load_all.py: what it loads, in which order, and the CALLs it checks (the robot itself is not needed)."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import load_all


def _program(folder: Path, name: str, *lines: str) -> Path:
    body = "".join(f"{n:4d}:  {line} ;\n" for n, line in enumerate(lines, 1))
    path = folder / f"{name}.LS"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(f"/PROG  {name}\n/ATTR\n/MN\n{body}/POS\n/END\n".encode("ascii"))
    return path


def test_order_karel_then_setup_frames_then_every_task(tmp_path):
    _program(tmp_path / "T_ROB1", "MAIN", "CALL PICK")
    _program(tmp_path / "T_ROB1", "SETUP_FRAMES", "UFRAME_NUM=1")
    _program(tmp_path / "T_PLC", "MAIN_2", "R[1]=1")
    _program(tmp_path / "TP", "IGNORED", "R[1]=1")  # the .TP folder MakeTP writes: not .LS to load
    (tmp_path / "KAREL").mkdir()
    for name in ("ca_posemult", "ca_text"):
        (tmp_path / "KAREL" / f"{name}.kl").write_text("PROGRAM x\n")
    (tmp_path / "KAREL" / "ca_posemult.pc").write_bytes(b"\0")
    (tmp_path / "KAREL" / "ca_lib.kl").write_text("-- included\n")
    plan = load_all.plan([tmp_path])
    assert [p.name for p in plan.files] == ["ca_posemult.pc", "SETUP_FRAMES.LS", "MAIN.LS", "MAIN_2.LS"]
    assert [p.name for p in plan.missing_pc] == ["ca_text.kl"]


def test_two_different_programs_of_one_name_are_refused(tmp_path):
    _program(tmp_path / "T_ROB1", "MAIN", "R[1]=1")
    _program(tmp_path / "T_ROB2", "MAIN", "R[1]=2")
    with pytest.raises(ValueError, match="two different programs named MAIN"):
        load_all.plan([tmp_path])


def test_calls_read_from_the_program_body_only(tmp_path):
    path = _program(tmp_path, "MAIN", "CALL PICK", "CALL CA_POSEMULT(81,82,83)", "IF R[1]=1,CALL PLACE",
                    "RUN MAIN_2", "!CALL NOT_A_CALL", "R[2]=3")  # fmt: skip
    assert load_all.calls(path) == {"PICK", "CA_POSEMULT", "PLACE", "MAIN_2"}


def test_read_back_ignores_what_the_robot_shows_its_own_way(tmp_path):
    # As the robot gave them back (ROBOGUIDE R-1000iA/80F V10.10): register comments, padding before ';',
    # an empty text argument shown '...', a constant kept as a 32-bit float.
    path = _program(tmp_path, "P", "IF (R[11]>.5) THEN", "SR[AR[1]]=AR[2]", "CALL X(SR[25],3,0,'',3)",
                    "PR[29,3]=262.4+R[60]")  # fmt: skip
    stored = ("/PROG  P\n/MN\n   1:  IF (R[11:Bead]>.5) THEN ;\n   2:  SR[AR[1]]=AR[2]    ;\n"
              "   3:  CALL X(SR[25],3,0,'...',3) ;\n   4:  PR[29,3]=262.399+R[60] ;\n/POS\n/END\n")  # fmt: skip
    assert load_all.stored_differs(path, stored) == ""
    changed = "robot `4:  PR[29,3]=262.3+R[60] ;`, file `4:  PR[29,3]=262.4+R[60] ;`"
    assert load_all.stored_differs(path, stored.replace("262.399", "262.3")) == changed
    inserted = stored.replace("   4:", "   4:  !cut ;\n   5:")
    assert load_all.stored_differs(path, inserted).startswith("robot `4:  !cut")
    shorter = stored.replace("   4:  PR[29,3]=262.399+R[60] ;\n", "")
    assert "lines on the robot" in load_all.stored_differs(path, shorter)
    assert not load_all.same_line("R[1]=262", "R[1]=263")  # integers: register numbers, labels, kept exactly
    # Listed cut to 6 significant digits (measured: R[90]=1234.567 runs to 1234.567017, listed 1234.56).
    assert load_all.same_line("R[90]=1234.56 ;", "R[90]=1234.567 ;")
    assert not load_all.same_line("R[90]=1234.54 ;", "R[90]=1234.567 ;")
    assert load_all.instructions("/MN\n   5:  PR[61,1:Base]=(-100)    ;\n/POS\n") == ["5:  PR[61,1]=(-100) ;"]


def test_unresolved_calls_apart_from_the_programs_to_provide(tmp_path):
    main = _program(tmp_path, "MAIN", "CALL PICK", "CALL GAUGE(1,2)", "CALL LOST")
    pick = _program(tmp_path, "PICK", "CALL LOST")
    (tmp_path / "crossarm_mapping.json").write_text(json.dumps({"external_routines": {
        "Gauge": {"program": "gauge", "arguments": ["num", "num"]},
        "Other": {"program": None},
    }}))  # fmt: skip
    plan = load_all.plan([tmp_path])
    assert plan.provided == {"GAUGE"}
    missing, expected = load_all.unresolved([main, pick], {"MAIN", "PICK"}, plan.provided)
    assert missing == {"LOST": ["MAIN", "PICK"]}
    assert expected == {"GAUGE": ["MAIN"]}
