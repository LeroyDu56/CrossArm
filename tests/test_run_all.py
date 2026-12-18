# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""tools/run_all.py: what it answers on its own during a run, what it reads of a conversion, and how it tells the
stops apart (the robot itself is not needed)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import run_all


def _program(folder: Path, name: str, *lines: str) -> Path:
    body = "".join(f"{n:4d}:  {line} ;\n" for n, line in enumerate(lines, 1))
    path = folder / f"{name}.LS"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(f"/PROG  {name}\n/ATTR\n/MN\n{body}/POS\n/END\n".encode("ascii"))
    return path


def test_waits_on_inputs_are_answered_and_others_are_not(tmp_path):
    program = run_all.read_program(_program(
        tmp_path, "CELL", "WAIT DI[10]=ON    ", "WAIT (DI[1:Door]=ON AND DI[2]=OFF)    ", "WAIT DO[7]=ON    ",
        "WAIT (DI[1]=ON OR DI[2]=ON)    ", "WAIT DI[3]=ON TIMEOUT,LBL[1]", "WAIT    .50(sec)", "PAUSE"))  # fmt: skip
    assert run_all.input_waits([program]) == {"CELL|1": [(10, True)], "CELL|2": [(1, True), (2, False)]}
    assert run_all.pauses([program]) == {"CELL|7"}


def test_outputs_and_flags_written_are_put_back(tmp_path):
    program = run_all.read_program(_program(tmp_path, "P", "DO[5]=ON", "F[1:Ready]=(DI[8]=ON)", "IF DO[6]=ON,JMP LBL[1]"))
    assert run_all.written_io([program]) == {"DO": {5, 6}, "F": {1}}  # one only compared is saved too: harmless


def test_the_starting_program_goes_home_then_frames_then_main_and_ends_on_a_pause():
    text = run_all.wrapper("deburrpart('COVER-60',1)", setup=True, override=30)
    body = text.split("/MN\n")[1].split("/POS")[0].splitlines()
    assert [line.split(":", 1)[1].strip() for line in body] == [
        "OVERRIDE=30% ;", "UFRAME_NUM=0 ;", "UTOOL_NUM=1 ;", "J P[1] 100% FINE ;", "CALL SETUP_FRAMES ;",
        "CALL DEBURRPART('COVER-60',1) ;", "PAUSE ;"]  # fmt: skip
    assert "LINE_COUNT\t= 7;" in text and "J5=   -90.000 deg" in text
    bare = run_all.wrapper("MAIN", setup=False, override=10, home=False)
    assert "CALL SETUP_FRAMES" not in bare and "P[1]{" not in bare and "LINE_COUNT\t= 3;" in bare


def test_the_override_is_set_back_at_the_end():
    """OVERRIDE=30% stays on the controller after the run (the probes then ran 2.7 times slower): a program with no
    motion group sets it back to 100 %, and is deleted with the others."""
    text = run_all.override_reset()
    assert text.startswith("/PROG  CA_OVR\n") and "   1:  OVERRIDE=100% ;" in text
    assert "DEFAULT_GROUP\t= *,*,*,*,*;" in text and "LINE_COUNT\t= 1;" in text and "/POS\n/END" in text


def test_presets_and_their_mistakes():
    assert run_all.presets("R2=10 F1=ON, DI[8]=on do3=OFF R4=-2.5") == [
        ("R", 2, "10"), ("F", 1, "ON"), ("DI", 8, "ON"), ("DO", 3, "OFF"), ("R", 4, "-2.5")]  # fmt: skip
    with pytest.raises(ValueError):
        run_all.presets("SR1=abc")


def test_initial_values_come_from_the_report(tmp_path):
    (tmp_path / "T_ROB1").mkdir()
    (tmp_path / "T_ROB1" / "crossarm_report.md").write_text(
        "| R[20] | nRows | automatic | RAPID PERS initial value 4: set it on the controller |\n"
        "| R[8] | nStep | automatic | RAPID VAR initial value 0.1: set it on the controller |\n"
        "| PR[20] | PPIN | automatic |  |\n", "utf-8")  # fmt: skip
    assert run_all.initial_values([tmp_path]) == [("R", 8, "0.1"), ("R", 20, "4")]


def test_the_run_output_is_read_back():
    outcome = run_all.parse_run(["continued\tSETUP_FRAMES|8", "input\tDI[10]=ON\tCELL|4", "seen\tCA_RUN,CELL",
                                 "last\tCELL|9", "elapsed\t12", "aborted\tCELL|9"])  # fmt: skip
    assert (outcome.state, outcome.where, outcome.continued, outcome.inputs, outcome.seen, outcome.seconds) == (
        "aborted", "CELL|9", 1, ["DI[10]=ON at CELL|4"], ["CA_RUN", "CELL"], 12)  # fmt: skip


@pytest.mark.parametrize(("error", "kind"), [
    ("MOTN-018 Position not reachable (G:1)", "robot reach"),
    ("SRVO-115 Limit error (G:1, A:6)", "robot reach"),
    ("INTP-207 (INIT, 14) Group I/O port access error  PRIO-023 No ports of this type", "I/O not configured"),
    ("MOTN-056 Speed limits used (G:1)", "warning"),
    ("INTP-672 (GLAZEPANE, 8) Value type is not integer", "program"),
])  # fmt: skip
def test_stops_are_told_apart(error, kind):
    assert kind in run_all.classify(error)


def test_restoring_puts_back_registers_frames_and_io():
    lines = ["R\t1\t16\t7\t", "R\t2\t17\t\t1.472", "SR\t1\t" + "aXQncw==", "PR\t3\tTrue\t1\t2\t3\t180\t0\t90\tN U T, 0, 0, 0",
             "PR\t4\tFalse\t0\t0\t0\t0\t0\t0\tN U T, 0, 0, 0", "UT\t1\tTrue\t0\t0\t100\t0\t0\t0\tN U T, 0, 0, 0",
             "DO\t5\tFalse", "F\t1\tTrue"]  # fmt: skip
    script = run_all.restore_script(lines, simulated={8})
    assert "$v = $r.RegNumerics.Item(1).Value; $v.RegLong = 7" in script
    assert "$v.RegFloat = 1.472" in script and "Item(2)" in script
    assert "$r.RegStrings.Item(1).Value.Value = 'it''s'" in script
    assert "$i = $r.RegPositions.Item(3)" in script and "Item(4)" not in script.split("RegPositions")[-1].split("\n")[0]
    assert "$i = $r.ToolFrames.Item(1)" in script and "$x.Config.Text = 'N U T, 0, 0, 0'; $i.Update()" in script
    assert "$do.Signals.Item(5).Value = $false" in script and "$fl.Signals.Item(1).Value = $true" in script
    assert "$s = $di.Signals.Item(8); $s.Value = $false; $s.Simulate = $false" in script
