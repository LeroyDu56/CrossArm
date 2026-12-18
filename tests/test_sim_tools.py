# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""tools/bg.py, tools/cells.py and the bridge part of tools/robotstudio.py: what can be checked without a simulator."""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import bg
import cells
import robotstudio

# --- tools/bg.py -----------------------------------------------------------------------------------------------------


def _logs(tmp_path, monkeypatch):
    monkeypatch.setenv("CROSSARM_LOGS", str(tmp_path))  # for the process started in the background
    monkeypatch.setattr(bg, "LOGS", tmp_path)
    monkeypatch.delenv(bg.ENV_TAG, raising=False)


def test_a_command_in_the_background_gives_its_steps_its_log_and_its_end(tmp_path, monkeypatch):
    _logs(tmp_path, monkeypatch)
    code = ("import sys, time; sys.path.insert(0, sys.argv[1]); import bg; print('first'); bg.step('half way'); "
            "time.sleep(1); print('last')")  # fmt: skip
    told = bg.spawn("t1", [sys.executable, "-c", code, str(Path(bg.__file__).parent)])
    assert told.startswith("started t1 (process ") and "bg.py wait t1" in told
    state, text = bg.wait("t1", 60)
    assert state == "done" and text.startswith("exit 0 after ") and text.splitlines()[1:] == ["first", "last"]
    steps = (tmp_path / "t1.etape").read_text("utf-8").splitlines()
    assert " start " in steps[0] and " pid " in steps[1] and steps[2].endswith(" half way") and steps[3].endswith(" end, exit 0")
    assert (tmp_path / "t1.log").read_text("utf-8").split() == ["first", "last"]


def test_a_failing_command_says_its_exit_code(tmp_path, monkeypatch):
    _logs(tmp_path, monkeypatch)
    bg.spawn("t2", [sys.executable, "-c", "import sys; print('broken'); sys.exit(3)"])
    state, text = bg.wait("t2", 60)
    assert state == "done" and text.startswith("exit 3 ") and "broken" in text
    assert bg.main(["wait", "t2", "0"]) == 1


def test_running_dead_and_unknown_tasks(tmp_path, monkeypatch):
    _logs(tmp_path, monkeypatch)
    assert bg.status("none")[0] == "unknown"
    started = int(time.time()) - 600
    (tmp_path / "gone.etape").write_text(f"10:00:00 start {started}: python x\n10:00:00 pid 999999\n10:01:00 probe 2/7\n", "utf-8")
    state, text = bg.status("gone")
    assert state == "dead" and "10:01:00 probe 2/7" in text and "10 min" in text
    import os

    (tmp_path / "here.etape").write_text(f"10:00:00 start {started}: python x\n10:00:00 pid {os.getpid()}\n10:02:00 pose (3/7)\n", "utf-8")
    assert bg.status("here") == ("running", "here running for 10 min, step: 10:02:00 pose (3/7)")
    assert bg.main(["wait", "here", "0"]) == 3


def test_a_tool_given_bg_starts_itself_without_it(monkeypatch):
    started = []
    monkeypatch.setattr(bg, "spawn", lambda tag, command: started.append((tag, command)) or "started")
    assert not bg.detach(["--summary", "data"], "tools/probe_all.py")
    assert bg.detach(["--summary", "--bg", "data", "data"], "tools/probe_all.py")
    tag, command = started[0]
    assert tag == "data" and command[0] == sys.executable and command[1].endswith("probe_all.py")
    assert command[2:] == ["--summary", "data"]


def test_a_step_outside_the_background_does_nothing(tmp_path, monkeypatch):
    _logs(tmp_path, monkeypatch)
    bg.step("nothing")
    assert list(tmp_path.iterdir()) == []


# --- tools/cells.py --------------------------------------------------------------------------------------------------


def test_the_controller_own_programs_are_not_foreign():
    programs = {"GETDATA", "REQMENU", "SENDDATA", "SENDEVNT", "SENDSYSV", "-BCKED8-", "-BCKEDT-", "CA_RUN", "MAIN"}
    assert cells.foreign(programs) == ["CA_RUN", "MAIN"]


def test_options_read_in_version_dg():
    version = "KAREL                 R632\nRemote TCP            J624\nSocket Messaging      R636\n"
    assert cells.missing_options(version) == ["R648 User Socket Msg"]
    assert cells.missing_options(version + "User Socket Msg       R648\n") == []


def test_a_cell_on_another_web_port_is_said_with_the_setting():
    assert cells.port_problem("80", cells.MODEL, {}) == ""
    told = cells.port_problem("80", None, {"9000": cells.MODEL})
    assert "nothing answers there" in told and "set CROSSARM_RG_WEB=9000" in told
    assert "a M-20iD/25 answers there" in cells.port_problem("80", "M-20iD/25", {"9000": None})


def test_the_com_interface_refusing_its_licence_says_what_to_do():
    assert cells.com_problem("ok\t200\t512\t1024") == ""
    told = cells.com_problem("error\tThe Robot Server run-time license is not valid.")
    assert "license is not valid" in told and "ROBOGUIDE's licence" in told


def test_restore_puts_back_what_changed_only():
    photo = ["R\t1\t16\t5\t5", "R\t2\t16\t0\t0", "PR\t1\tTrue\t1\t2\t3\t0\t0\t0\tN U T", "PR\t2\tFalse\t0\t0\t0\t0\t0\t0\t",
             "DO\t3\tFalse"]  # fmt: skip
    now = ["R\t1\t16\t7\t7", "R\t2\t16\t0\t0", "PR\t1\tTrue\t9\t2\t3\t0\t0\t0\tN U T", "PR\t2\tTrue\t4\t0\t0\t0\t0\t0\tN U T",
           "DO\t3\tTrue"]  # fmt: skip
    back, unset = cells.changed_lines(photo, now)
    assert back == [photo[0], photo[2], photo[4]] and unset == ["PR[2]"]


# --- tools/robotstudio.py (the bridge) -------------------------------------------------------------------------------


def _event(seq, time_, kind, number, title, description=""):
    body = f"<Body><Title>{title}</Title><Description>{description}</Description></Body>"
    return {"seq": seq, "time": time_, "type": kind, "number": number, "title": title, "body": body}


def test_only_the_events_after_the_request_are_kept():
    messages = [_event(5, "10:00:01.000", "Error", 194, "old"), _event(7, "10:00:05.000", "Error", 194, "new"),
                _event(8, "09:59:00.000", "Error", 194, "replayed by a restart")]  # fmt: skip
    assert [e["title"] for e in robotstudio.events_since(6, "10:00:02", messages)] == ["new"]


def test_errors_are_said_before_warnings_and_the_server_unload_warning_never():
    unload = _event(1, "t", "Warning", robotstudio.UNLOAD_WARNING, "Unload error", "HOME:/crossarm/X.mod")
    load = _event(2, "t", "Warning", 322, "Load error", "Syntax <b>errors</b> in X.mod")
    stop = _event(3, "t", "Error", 194, "Value error", "Division by zero.")
    assert robotstudio.describe_events([unload, load, stop]) == "194 Value error: Division by zero."
    assert robotstudio.describe_events([unload, load]) == "322 Load error: Syntax errors in X.mod"
    assert robotstudio.describe_events([unload]) == ""


def test_the_server_runs_when_its_loop_does():
    running = {"execution": "Running", "programPointer": {"module": "CrossArmServer", "routine": "main"}}
    assert robotstudio.server_running(running)
    assert not robotstudio.server_running({**running, "execution": "Stopped"})
    assert not robotstudio.server_running({**running, "programPointer": {"module": "PoseProbe"}})


def _fake_bridge(monkeypatch, states, started):
    monkeypatch.setattr(robotstudio, "bridge_up", lambda: {"status": "ok", "stationOpen": True})
    monkeypatch.setattr(robotstudio, "state", lambda: states.pop(0) if len(states) > 1 else states[0])
    monkeypatch.setattr(robotstudio, "last_seq", lambda: 10)
    stop = [_event(11, "23:59:59.000", "Error", 194, "Value error", "Division by zero.")]
    monkeypatch.setattr(robotstudio, "events_since", lambda seq, second: stop)
    monkeypatch.setattr(robotstudio, "start_server", lambda: started.append(1) or "")


def test_a_request_that_stops_the_server_is_said_and_the_server_started_again(tmp_path, monkeypatch):
    running = {"execution": "Running", "programPointer": {"module": "CrossArmServer"}}
    started = []
    _fake_bridge(monkeypatch, [running, {"execution": "Stopped", "programPointer": {"module": "Bad"}}], started)
    module = tmp_path / "Bad.mod"
    module.write_text("MODULE Bad\nENDMODULE\n", "utf-8")
    answer = robotstudio.run(module, "Probe", 10, tmp_path)
    assert answer == "error in Probe: 194 Value error: Division by zero.; server started again" and started == [1]
    assert not (tmp_path / "crossarm" / "request.txt").exists()


def test_a_request_with_no_answer_stops_and_starts_the_server(tmp_path, monkeypatch):
    running = {"execution": "Running", "programPointer": {"module": "CrossArmServer"}}
    started = []
    _fake_bridge(monkeypatch, [running], started)
    monkeypatch.setattr(robotstudio, "events_since", lambda seq, second: [])
    module = tmp_path / "Loop.mod"
    module.write_text("MODULE Loop\nENDMODULE\n", "utf-8")
    answer = robotstudio.run(module, "Probe", 0.5, tmp_path)
    assert answer == "timeout, error in Probe: no answer in 0 s; server started again" and started == [1]


def test_a_server_not_running_is_started_before_the_request(tmp_path, monkeypatch):
    stopped = {"execution": "Stopped", "programPointer": {"module": "CrossArmServer"}}
    started = []
    _fake_bridge(monkeypatch, [stopped], started)
    monkeypatch.setattr(robotstudio, "start_server", lambda: started.append(1) or "CrossArmServer is not in T_ROB1")
    module = tmp_path / "P.mod"
    module.write_text("MODULE P\nENDMODULE\n", "utf-8")
    assert robotstudio.run(module, "Probe", 1, tmp_path) == "server not running: CrossArmServer is not in T_ROB1"


def test_a_tag_cannot_take_the_name_of_a_log_the_tools_write(tmp_path, monkeypatch):
    _logs(tmp_path, monkeypatch)
    import pytest

    with pytest.raises(SystemExit, match="written by the tools themselves"):
        bg.spawn("real", [sys.executable, "-c", "pass"])
