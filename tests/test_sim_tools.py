# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""tools/bg.py, tools/cells.py and the bridge part of tools/robotstudio.py: what can be checked without a simulator."""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import bg
import cells
import roboguide
import robotstudio
import run_all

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


def test_a_position_register_in_joints_is_put_back_too():
    photo = ["PR\t3\tJoint\t0\t0\t0\t0\t-90\t0"]
    back, unset = cells.changed_lines(photo, ["PR\t3\tJoint\t1\t0\t0\t0\t-90\t0"])
    assert back == photo and unset == []


def test_a_tiny_value_a_few_units_off_in_its_twelfth_decimal_is_the_same():
    photo = ["PR\t82\tTrue\t1009.39691\t3.42\t840\t180\t-.000001204765\t-160\tN U T, 0, 0, 0", "R\t5\tr\t1.25000000"]
    now = ["PR\t82\tTrue\t1009.39691\t3.42\t840\t180\t-.000001204763\t-160\tN U T, 0, 0, 0", "R\t5\tr\t1.25000100"]
    back, unset = cells.changed_lines(photo, now)
    assert back == [photo[1]] and unset == []
    assert not cells.same_line("PR\t1\tTrue\t1\tN U T", "PR\t1\tTrue\t1\tF U T")


def test_the_robot_is_reached_by_its_address_not_localhost():
    # localhost tries IPv6 first: two seconds lost on each call (measured), as many as CA_WEB calls
    assert "localhost" not in roboguide.WEB


# --- tools/roboguide.py and tools/run_all.py: the web channel (CA_WEB) ----------------------------------------------

PRGSTATE = """TASK STATES:

1      ATSHELL RUNNING @ 1071 in ATSHELL of ATSHELL

2       CA_WEB status = ABORTED

3        CA_RUN PAUSED @ 5 in MAIN of CA_RUN

PROGRAM STATES:
-BCKED8-      TP
"""


def test_the_tasks_are_read_in_prgstate():
    assert roboguide.parse_tasks(PRGSTATE) == {"ATSHELL": ("RUNNING", 1071, "ATSHELL"), "CA_WEB": ("ABORTED", 0, ""),
                                               "CA_RUN": ("PAUSED", 5, "MAIN")}  # fmt: skip


def test_a_task_as_ca_web_gives_it():
    assert roboguide.parse_task("task CA_RUN  1  12 MAIN") == (1, 12, "MAIN")
    assert roboguide.parse_task("task CA_RUN none  7056") is None
    assert roboguide.parse_task("") is None


class _Answer:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self):
        return self.body.encode("utf-8")


def test_every_variable_goes_with_each_call_and_the_answer_ends_with_its_status(monkeypatch):
    asked = []
    monkeypatch.setattr(roboguide.urllib.request, "urlopen",
                        lambda url, timeout: asked.append(url) or _Answer("R  1 i  5\nend getr  0\n"))  # fmt: skip
    assert roboguide.web("getr", n=1, m=1) == (0, ["R  1 i  5"])
    assert all(f"&{key}=" in asked[0] for key in ("s", "k", "n", "m", "t", "x", "c")) and "n=1&m=1" in asked[0]


def test_a_karel_error_page_and_a_silent_server_are_told_apart(monkeypatch):
    import pytest

    monkeypatch.setattr(roboguide.urllib.request, "urlopen", lambda url, timeout: _Answer("<HTML>ERROR: Unable to run program</HTML>"))
    with pytest.raises(OSError, match="Unable to run program") as error:
        roboguide.web("version")
    assert not isinstance(error.value, roboguide.WebDown)

    def silent(url, timeout):
        raise TimeoutError

    monkeypatch.setattr(roboguide.urllib.request, "urlopen", silent)
    with pytest.raises(roboguide.WebDown, match="restart the controller"):
        roboguide.web("version")


def test_ca_web_aborted_by_the_program_it_started_is_a_start_and_a_read_is_asked_again(monkeypatch):
    import pytest

    answers = iter(["", "R  1 i  5\nend getr  0\n"])
    monkeypatch.setattr(roboguide.urllib.request, "urlopen", lambda url, timeout: _Answer(next(answers)))
    monkeypatch.setattr(roboguide.time, "sleep", lambda s: None)
    assert roboguide.web("getr", n=1, m=1) == (0, ["R  1 i  5"])
    monkeypatch.setattr(roboguide.urllib.request, "urlopen", lambda url, timeout: _Answer(""))
    assert roboguide.start("KRERRRNG") == 0
    with pytest.raises(roboguide.HelperAborted):
        roboguide.web("setr", n=1, k="i", s=0)


def test_the_channel_is_the_web_one_first_and_com_only_when_ca_web_cannot_run(monkeypatch):
    import pytest

    monkeypatch.setattr(roboguide, "CHANNEL", "")
    for ready, com, chosen in (("", "", "web"), ("ktrans.exe not found", "", "com")):
        monkeypatch.setattr(roboguide, "_chosen", None)
        monkeypatch.setattr(roboguide, "helper_ready", lambda ready=ready: ready)
        monkeypatch.setattr(roboguide, "com_connects", lambda com=com: com)
        assert roboguide.channel() == chosen
    monkeypatch.setattr(roboguide, "_chosen", None)
    monkeypatch.setattr(roboguide, "com_connects", lambda: "The Robot Server run-time license is not valid.")
    with pytest.raises(OSError, match="web: ktrans.exe not found; COM: The Robot Server"):
        roboguide.channel()
    monkeypatch.setattr(roboguide, "CHANNEL", "com")
    assert roboguide.channel() == "com"


def test_ca_web_answers_become_the_photo_lines():
    assert run_all.parse_web_lines("R", ["R  1 i  5", "R  2 r  1.47200000"]) == ["R\t1\ti\t5", "R\t2\tr\t1.47200000"]
    assert run_all.parse_web_lines("SR", ["SR  4  5 |a|b c|"]) == ["SR\t4\tYXxiIGM="]
    assert run_all.parse_web_lines("PR", ["PR  1 c 1137.35791 -189.10700 1040.00000 -180.000000 0.0 10.0000000 |N U T, 0, 0, 0|",
                                          "PR  2 j 0.0 0.0 0.0 0.0 -90.0000000 0.0", "PR  3 u"]) == [
        "PR\t1\tTrue\t1137.35791\t-189.10700\t1040.00000\t-180.000000\t0.0\t10.0000000\tN U T, 0, 0, 0",
        "PR\t2\tJoint\t0.0\t0.0\t0.0\t0.0\t-90.0000000\t0.0", "PR\t3\tFalse"]  # fmt: skip
    assert run_all.parse_web_lines("UT", ["PR  97 c 1 2 3 4 5 6 |N U T, 0, 0, 0|"])[0].startswith("UT\t97\tTrue\t1\t2")
    assert run_all.parse_web_lines("DO", ["IO  1  0", "IO  2  1"]) == ["DO\t1\tFalse", "DO\t2\tTrue"]


def test_the_frames_are_counted_in_frame_dg():
    text = ("DATE:     18-DEC-26 10:27 \n\nTool Frame\n   0.0     0.0     0.0     0.0     0.0     0.0 Grip\n"
            "  40.0     -.0    85.0  -180.0     -.0  -160.0 Eoat8\n\nJog Frame\n   0.0     0.0     0.0     0.0     0.0     0.0 \n\n"
            "User Frame\n1100.0   100.0   700.0     5.0    10.0  -135.0 UFrame1\n 943.2   -41.2   820.0  -180.0      .0   170.0 U2\n"
            " 950.0   -60.0   820.0  -180.0     -.0  -160.0 U3\n\n\n")  # fmt: skip
    assert run_all.frame_counts(text) == (2, 3)
    assert run_all._ranges([1, 2, 3, 7, 9, 10]) == [(1, 3), (7, 7), (9, 10)]
    copy = run_all._frames_program([("UT", 1, 98), ("UF", 2, 99)], to_frames=False)
    assert "PR[98]=UTOOL[1] ;" in copy and "PR[99]=UFRAME[2] ;" in copy and "DEFAULT_GROUP\t= 1," in copy
    assert "UFRAME[2]=PR[99] ;" in run_all._frames_program([("UF", 2, 99)], to_frames=True)


def test_the_frames_pass_through_registers_that_are_set():
    registers = ["PR\t1\tTrue\t0\t0\t0\t0\t0\t0\t", "PR\t2\tFalse", "PR\t3\tJoint\t0\t0\t0\t0\t0\t0", "PR\t4\tTrue\t1\t1\t1\t0\t0\t0\t"]
    assert run_all._scratch(registers, 2) == [3, 4]
    assert run_all._scratch(registers, 4) == []


class _Cell:
    """A fake robot for the supervision loop: the task states it goes through, and what was asked of it."""

    def __init__(self, states):
        self.states, self.asked = list(states), []

    def task(self, name):
        return self.states.pop(0) if len(self.states) > 1 else self.states[0]


def test_the_web_supervision_continues_a_written_pause_and_ends_on_the_last_pause(monkeypatch):
    cell = _Cell([None, (0, 3, "CA_RUN"), (0, 2, "MAIN"), (1, 5, "MAIN"), (0, 6, "MAIN"), (1, 7, "CA_RUN"), (2, 0, "")])
    monkeypatch.setattr(roboguide, "task", cell.task)
    for name in ("reset", "abort_all"):
        monkeypatch.setattr(roboguide, name, lambda name=name: cell.asked.append(name) or [])
    monkeypatch.setattr(roboguide, "start", lambda name: cell.asked.append(f"start {name}") or 0)
    monkeypatch.setattr(roboguide, "cont", lambda name: cell.asked.append(f"cont {name}") or 0)
    monkeypatch.setattr(roboguide, "set_port", lambda *a, **k: cell.asked.append(f"port {a}") or 0)
    monkeypatch.setattr(run_all.time, "sleep", lambda s: None)
    lines = run_all._supervise_web({}, {"MAIN|4"}, set(), [("DI", 8, "ON")], timeout=30, stall=15, end=7)
    outcome = run_all.parse_run(lines)
    assert outcome.state == "done" and outcome.continued == 1 and outcome.seen == ["CA_RUN", "MAIN"]
    assert cell.asked[:3] == ["reset", "port ('DI', 8, True)", "start CA_RUN"] and "cont CA_RUN" in cell.asked


def test_watch_samples_until_the_task_ends(monkeypatch):
    answers = iter(["task P none 7056", "task P  0  2 P", "task P  0  3 P", "task P  2  0 "])
    seen = []

    def web(op, **values):
        if op in ("kcl", "run"):
            return 0, []
        return 0, ["POS 1.0 2.0 3.0 0 0 0 |N U T, 0, 0, 0|", next(answers), "IO  1  1"]

    monkeypatch.setattr(roboguide, "web", web)
    status = roboguide.watch("P", 10, lambda ms, pose, status, ports: seen.append((pose[1], status, ports)), ports=("DO", 1, 1))
    assert status == "done" and seen[0] == (2.0, -1, {1: 1}) and [s[1] for s in seen] == [-1, 0, 0, 2]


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
