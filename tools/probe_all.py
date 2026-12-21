# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""Run every controller probe again, on ROBOGUIDE and RobotStudio, and check what each one leaves.

The probes of tests/fixtures/probes were each run once by hand, their results stored as fixtures. This
runs them all from the files CrossArm writes today (tools/roboguide.py: FTP, the robot's web pages, the
KAREL program CA_WEB through them, or the FANUC COM interface when licensed; tools/robotstudio.py: the probe server on the ABB virtual controller), so that a
change to CrossArm is checked on a controller and not only on text (--summary: one short line per
probe, everything else in local/logs/probe_all.log):

    negative     load only: the forms the controller refuses are still the ones it refuses
    args         calls with arguments: registers as RAPID computes them
    conditions   conditions from the backup's bool functions: registers as RAPID computes them
    waits        waits with MaxTime and their ERROR handler: registers, and how long the waits took
    setup        SETUP_FRAMES.LS, then the frames read back: those of the report
    pose         16 moves: the flange where RobotStudio puts it
    pin          the same moves, tool's pin in the +x hole: the flange half a turn about z, the TCP in place
    abb          RobotStudio: the ABB probe modules write what RobotStudio measured before (needs
                 tools/CrossArmServer.mod running; skipped when RobotStudio is not)
    banks        the same moves with frames past the limit loaded from registers: the same flanges
    compute      frames and points the programs compute, worked out by CrossArm: the flanges RobotStudio computes
    select       TEST/CASE converted to SELECT: the totals RobotStudio computes
    points       routines given their points (Offs, RelTool), arrays of points: the poses of the moves written out
    reltoolrun   RelTool() of a point known now displaced, or turned about one axis, at run time (P[k]
                 Tool_Offset,PR[m]): the poses of the moves written out
    arrays       arrays of numbers indexed at run time: the totals RobotStudio computes
    interrupts   ISignalDO, IPers, ISleep/IWatch/IDelete as condition monitors: the TRAP calls RAPID makes
    params       records passed as their components, nums passed by reference, Incr/Add: the totals RobotStudio computes
    records      data of RECORD types kept field by field (a state machine, a routine's own record, a whole copy):
                 the totals RobotStudio computes, the speed and zone of a record field as constants and from registers
    arraywrite   arrays of numbers the programs write (R[R[n]], R[base+k]): the totals RobotStudio computes
    flags        bools set to a condition, kept in flags (F[n]=(R[1]<5 AND F[2]=OFF)): the totals RobotStudio
                 computes
    flagarrays   arrays of bools kept in blocks of flags (F[base+k], F[R[n]]): the totals RobotStudio computes
    pointref     points passed by reference (VAR, INOUT robtarget) changed by the routine, read back after the
                 CALL: the values RobotStudio computes, after the moves
    joints       jointtargets read on the robot (CJointT -> PR[k]=JPOS), their axes and a MoveAbsJ back to one
                 (J PR[k], another tool selected): the ABB axes RobotStudio reads, within 0.01 deg
    movedo       an output set on the line after a FINE move (MoveLDO to a fine point): it switches with the TCP
                 on the point
    timeflag     waits with \\MaxTime and \\TimeFlag: the flags RobotStudio sets
    speedargs    a routine given its speed and zone (speeddata, zonedata): the time of the same moves written
                 with constants
    search       SearchL as a skip, the input switched (simulated) as the TCP passes a point: the point found
                 where it switched, a move above it, \\Sup going on to the point, a pause when the input is on at
                 the start; moves with a skip latching the position not slowed down up to the speed converted
    strings      strings kept in string registers (texts compared, worked out, passed on): the totals RobotStudio
                 computes
    pallet       points worked out at run time (Offs of loop counters, RelTool, CRobT): the poses of the moves written out
    io           PulseDO, InvertDO, clocks, SetAO, GripLoad: registers as RAPID computes them, the clock within
                 50 ms, the payload schedule of the tool with the part active
    external     calls to programs the integrator provides (external_routines): the caller loads without them and
                 stops on the CALL (INTP-222); with them, the arguments and the num given back as RAPID passes them
    taught       a point touched up on the robot (touch-up), the program read back (.LS, and .TP through PrintTP), the
                 backup changed and converted again keeping what was taught: the robot reaches the taught point and
                 the new theoretical one of the point changed in the backup
    maketp       the .LS made binary .TP by FANUC MakeTP (SETUP_FRAMES too): loaded, run, registers as RAPID
                 computes them, decoded back by PrintTP to the lines of the .LS (skipped without MakeTP)
    karel        --karel: CrossArm's KAREL library compiled by ktrans and loaded; a CALL before the .pc stops (INTP-222);
                 PoseMult of poses kept in position registers as RAPID computes it; wrong calls abort on the CALL
    karelpose    --karel: PoseInv, RelTool, DefFrame by the KAREL library as RAPID computes them; a work object's
                 uframe set to DefFrame of points read on the robot, a tool's tframe to PoseMult/PoseInv, RelTool of
                 a point read: loaded into UFRAME / UTOOL, the moves after them where RAPID puts the flange
    karelfile    --karel: Open, Write, Close by CA_FILE: the files written on UD1:, read back by FTP, byte for byte
                 as RAPID writes them (CR LF, its numbers, appended, written again); wrong calls abort
    stopmove     --karel: StopMove / StartMove by CA_STOPMOVE, in line after a CNT move and in TRAPs on inputs switched
                 while the robot moves (a TRAP resuming itself, one waiting for another TRAP's input, one
                 on any change): the robot stops on its line, then goes on to the point; the TRAP counts as RAPID's
    exitcycle    --karel: ExitCycle by CA_EXITCYCLE, from a TRAP that stopped the robot (input switched)
                 and in line after a zone move: the program aborted and run again from its first line, three
                 cycles, the counts as RAPID's (data kept, the line after ExitCycle never run)
    tpwrite      --karel: TPWrite of a value known at run time by CA_TPWRITE: 25 lines on the USER screen as RAPID
                 writes them (\\Num, NumToStr with a half to the even digit, \\Bool, \\Pos, a text register, a line
                 in three CALLs), RAPID's texts measured on RobotStudio (stored, `make_tpwrite_probe.py rapid`)
    waitrob      WaitRob \\InPos / \\ZeroSpeed after a move through a zone, in the program and after a call (a zero
                 incremental FINE move): the position read on the next line is the point, 9 mm before it without
    framefield   a tool's tframe.trans and a work object's uframe.trans / .rot set from points read on the robot
                 (PR[F]=UTOOL/UFRAME, PR[F,i]=PR[k,i], UTOOL/UFRAME=PR[F]), that uframe copied to nine work objects
                 (banks, oframe by CA_POSEMULT): the moves after them where RAPID puts the flange
    branchframe  --karel: a work object's uframe from a pose chosen in the branches of an IF (both write its register),
                 turned by OrientZYX of a parameter (PR[k,4..6]), PoseMult by CA_POSEMULT, copied to two work
                 objects: the moves in the copies where RAPID puts the flange, two calls
    toolarg      a routine given a tool by reference sets its tframe (PR[F]=UTOOL[AR[1]], UTOOL[AR[1]]=PR[F]) for two
                 tools, a bool passed by reference read back into a flag, an optional point: where RAPID puts the flange
    funcinline   FUNCs of the backup building tools and work objects from base frames calibrated at run time,
                 copied into each call: TP (PR[F,i]=PR[F,i]+d) where the base's orientation is known, else
                 CA_POSEMULT: the moves with each tool, in each work object, where RAPID puts the flange
    funcresult   functions the backup does not declare provided as TP programs (external_routines "returns"): points
                 passed as PR numbers, results written in R[AR[n]] / PR[AR[n]] / PR[AR[n],i] and read back after the
                 CALL; a move to the point, a frame's trans, a uframe, a tframe's trans from them, as RAPID puts the flange
    funcbody     FUNCs of the backup known at run time only, written by CrossArm as TP programs: num, bool (1 / 0),
                 robtarget results in R[AR[n]] / PR[AR[n]], RETURN inside an IF (END), called in an IF, ELSEIF, WHILE
                 test, a move, a FUNC calling a FUNC: twelve values as RAPID works them out
    functext     FUNCs of the backup giving a text known at run time only, written as TP programs whose result
                 is SR[AR[n]]: padding loop, optional text, FUNCs in a FUNC's arguments, compared; six values as
                 RAPID; a string register doubled from 152 to 304 characters stops the program (INTP-323)
    raise        errors the program raises itself (RAISE of its own errnum) as a register set before END and tested
                 after the CALL, the caller's handler written there: RETRY (at most 4, then ABORT), TRYNEXT, RETURN,
                 RAISE up two levels, ERRNO: eight values as RAPID works them out
    sysvars      load and run only: a TP program reads no system variable (the active UTOOL / UFRAME / payload,
                 the mode select key: VARS-034), so GetSysData and OpMode() stay TODO; UTOOL_NUM=R[n] loads

    condgate     conditions CrossArm cannot convert, left to the integrator in a reserved flag (a register for a
                 TEST), the blocks written: as converted, nothing of the instructions runs (the JMP skips them);
                 with each JMP replaced by the line setting the flag, what RAPID runs
    forbound     FOR loops to a register (TP reads it again at each turn: an end the loop changes is copied
                 first), to a bound worked out before the FOR, nested, with no turn, with a STEP (labels); a bound
                 CrossArm cannot write left to the integrator in a reserved register, the FOR skipped until set
    optargs      optional num, bool and string parameters: 1 / 0 whether given, then the value; Present() reads the
                 first, a \\INOUT num comes back only when given, \\Speed?Speed passes it on, a FUNC program too
    rtcp         a stationary tool and a robot-held work object as the Remote TCP option (J624): the tool a UFRAME,
                 the work object a UTOOL, each point inverted, L / C with RTCP: the flange where RAPID puts it, the
                 stationary TCP on RAPID's line and circle in the part (sampled while it moves), J RTCP refused

Every register a probe reads is set to 0 first, so that no result can be left over from an earlier run.
The programs loaded are deleted at the end. The probes overwrite tool frames 1 to 10, user frames 1 to 9, and
position registers: use a test cell. The virtual pendant must be OFF, the speed override at 100 % (the times of
GROUPS and of the timing probes are taken at 100 %; a program's OVERRIDE=n% stays on the controller after it).

Usage:  python tools/probe_all.py [--summary] [probe | group ...]      (default: all of them, ~35 min)
        python tools/probe_all.py --groups                             (the groups, the time each takes)
        python tools/probe_all.py --summary data --bg data             (in the background: python tools/bg.py wait data)

The simulators are checked first (tools/cells.py preflight: the FANUC cell is the R-1000iA/80F with its options, no
program but its own and CA_WEB, a channel running programs; RobotStudio's bridge and CrossArmServer for abb): a FANUC cell not ready stops
here with what to do, RobotStudio not ready skips abb. At the end everything is put back as the photo taken then
(programs deleted, registers, frames, outputs and flags as they were, override 100 %). --no-preflight: neither.

A group runs in less than 10 minutes (GROUPS, times measured on ROBOGUIDE V10.10): motion, data, timing, calls,
library (--karel), frames, robotstudio.
"""

import contextlib
import math
import sys
import time
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import bg
import cells
import make_arg_probe
import make_array_probe
import make_array_write_probe
import make_bank_probe
import make_branch_frame_probe
import make_compute_probe
import make_condition_gate_probe
import make_condition_probe
import make_exitcycle_probe
import make_external_probe
import make_flag_array_probe
import make_flag_probe
import make_for_bound_probe
import make_frame_field_probe
import make_func_body_probe
import make_func_inline_probe
import make_func_result_probe
import make_func_text_probe
import make_interrupt_probe
import make_io_probe
import make_joint_probe
import make_karel_file_probe
import make_karel_pose_probe
import make_karel_probe
import make_maketp_probe
import make_move_do_probe
import make_optional_arg_probe
import make_pallet_probe
import make_param_probe
import make_point_probe
import make_point_ref_probe
import make_raise_probe
import make_record_probe
import make_reltool_run_probe
import make_rtcp_probe
import make_search_probe
import make_select_probe
import make_setup_probe
import make_speed_arg_probe
import make_stopmove_probe
import make_string_probe
import make_sysvar_probe
import make_taught_probe
import make_time_flag_probe
import make_tool_arg_probe
import make_tpwrite_probe
import make_ufmec_probe
import make_wait_probe
import make_waitrob_probe
import roboguide
import robotstudio
from make_pose_probe import FLANGE_PR, compare, read_posreg, read_robotstudio

from crossarm.geometry import quat_to_matrix, wpr_to_matrix

PROBES = ROOT / "tests" / "fixtures" / "probes"
ROBOTSTUDIO = PROBES / "pose" / "results" / "poseprobe_robotstudio.txt"
PIN_ROBOTSTUDIO = PROBES / "pin" / "results" / "pinprobe_robotstudio.txt"
# ABB modules the RobotStudio server runs: (module, routine, file it writes in HOME:, stored measurement).
ABB_PROBES = [
    (PROBES / "CfgProbe.mod", "Probe", "cfgprobe.txt", PROBES / "results" / "cfgprobe_robotstudio.txt"),
    (PROBES / "ElbowProbe.mod", "ProbeElbow", "elbowprobe.txt", PROBES / "results" / "elbowprobe_robotstudio.txt"),
    (PROBES / "pose" / "PoseProbe.mod", "Probe", "poseprobe.txt", ROBOTSTUDIO),
    (PROBES / "pin" / "PinProbe.mod", "Probe", "pinprobe.txt", PIN_ROBOTSTUDIO),
    (PROBES / "compute" / "ComputeProbe.mod", "Probe", "computeprobe.txt", make_compute_probe.ABB_RESULT),
    (PROBES / "select" / "SelectProbe.mod", "Probe", "selectprobe.txt", make_select_probe.ABB_RESULT),
    (PROBES / "arrays" / "ArrayProbe.mod", "Probe", "arrayprobe.txt", make_array_probe.ABB_RESULT),
    (PROBES / "params" / "ParamProbe.mod", "Probe", "paramprobe.txt", make_param_probe.ABB_RESULT),
    (PROBES / "records" / "RecordProbe.mod", "Probe", "recordprobe.txt", make_record_probe.ABB_RESULT),
    (PROBES / "strings" / "StringProbe.mod", "Probe", "stringprobe.txt", make_string_probe.ABB_RESULT),
    (PROBES / "arraywrite" / "ArrayWriteProbe.mod", "Probe", "arraywriteprobe.txt", make_array_write_probe.ABB_RESULT),
    (PROBES / "flags" / "FlagProbe.mod", "Probe", "flagprobe.txt", make_flag_probe.ABB_RESULT),
    (PROBES / "flagarrays" / "FlagArrayProbe.mod", "Probe", "flagarrayprobe.txt", make_flag_array_probe.ABB_RESULT),
    (PROBES / "pointref" / "PointRefProbe.mod", "Probe", "pointrefprobe.txt", make_point_ref_probe.ABB_RESULT),
    (PROBES / "timeflag" / "TimeFlagProbe.mod", "Probe", "timeflagprobe.txt", make_time_flag_probe.ABB_RESULT),
    (PROBES / "speedargs" / "SpeedArgProbe.mod", "Probe", "speedargprobe.txt", make_speed_arg_probe.ABB_RESULT),
    (PROBES / "ufmec" / "UfmecProbe.mod", "Probe", "ufmecprobe.txt", make_ufmec_probe.ABB_RESULT),
]
REFUSED = {"NEG_FOR_B"}  # the negative-constant probe: the one form the controller does not load


def flange_check(max_mm: float = 0.05, max_deg: float = 0.01) -> str:
    abb = read_robotstudio(ROBOTSTUDIO.read_text(encoding="utf-8", errors="replace"))
    rows = compare(abb, read_posreg(roboguide.page("md/POSREG.VA")))
    if len(rows) != len(abb):
        return f"{len(rows)} of {len(abb)} moves measured"
    gap, turn = max(r[1] for r in rows), max(r[2] for r in rows)
    verdict = "" if gap <= max_mm and turn <= max_deg else "FAIL "
    return f"{verdict}flanges within {gap:.4f} mm, {turn:.4f} deg of RobotStudio over {len(rows)} moves"


def registers_check(expected: dict[str, float], numbers: dict[str, int]) -> str:
    values = roboguide.numreg()
    found = {name: values.get(number) for name, number in numbers.items()}
    wrong = {name: (found[name], value) for name, value in expected.items() if found[name] != value}
    return f"FAIL {wrong} (found, expected)" if wrong else f"{len(expected)} registers as RAPID computes"


def probe_negative() -> str:
    refused = []
    for path in sorted((PROBES / "negative").glob("*.LS")):
        if roboguide.load(path):
            refused.append(path.stem)
        else:
            LOADED.append(path.stem)
    unexpected = set(refused) ^ REFUSED
    return f"FAIL refused {sorted(refused)}" if unexpected else f"refused only {sorted(refused)}, as measured"


def probe_args() -> str:
    numbers = make_arg_probe.registers(make_arg_probe.conversion())
    return _run("args", "ARGPROBE", list(numbers.values()),
                lambda: registers_check(make_arg_probe.EXPECTED, numbers))  # fmt: skip


def probe_conditions() -> str:
    numbers = make_condition_probe.registers(make_condition_probe.conversion())
    return _run("conditions", "CONDPROBE", list(numbers.values()),
                lambda: registers_check(make_condition_probe.EXPECTED, numbers))  # fmt: skip


def probe_waits() -> str:
    numbers = make_wait_probe.registers(make_wait_probe.conversion())

    def check() -> str:
        text = registers_check(make_wait_probe.EXPECTED, numbers)
        waited = roboguide.numreg().get(42, 0.0)
        ok = abs(waited - make_wait_probe.WAITED_S) <= 0.2
        return f"{text}; waits took {waited:.3f} s for {make_wait_probe.WAITED_S:g}" if ok else f"FAIL waits took {waited}"

    return _run("waits", "WAITTIME", [*numbers.values(), 41, 42], check)


def probe_setup() -> str:
    frames = make_setup_probe.setup()

    def check() -> str:
        registers = read_posreg(roboguide.page("md/POSREG.VA"))
        worst_mm = worst_deg = 0.0
        for kind, frame in frames.written:
            base = make_setup_probe.TOOL_PR if kind == "UTOOL" else make_setup_probe.FRAME_PR
            if base + frame.number not in registers:
                return f"FAIL {kind}[{frame.number}] not read back"
            x, y, z, w, p, r = registers[base + frame.number]
            worst_mm = max(worst_mm, math.dist((x, y, z), frame.frame.pose.pos))
            from make_pose_probe import angle_between

            worst_deg = max(worst_deg, angle_between(quat_to_matrix(frame.frame.pose.rot), wpr_to_matrix(w, p, r)))
        verdict = "" if worst_mm < 0.01 and worst_deg < 0.01 else "FAIL "
        return f"{verdict}{len(frames.written)} frames set within {worst_mm:.4f} mm, {worst_deg:.4f} deg"

    status = _run("setup", "SETUP_FRAMES", [], None, resumes=1)  # it starts with a PAUSE, on purpose
    if status:
        return status
    return _run("setup", "FRAMECHK", [], check, load=False)


def probe_pose() -> str:
    return _run("pose", "POSEPROBE", [], flange_check, timeout=300)


def probe_pin() -> str:
    def check() -> str:
        abb = read_robotstudio(PIN_ROBOTSTUDIO.read_text(encoding="utf-8", errors="replace"))
        rows = compare(abb, read_posreg(roboguide.page("md/POSREG.VA")), tool_pin="+x")
        if len(rows) != len(abb):
            return f"FAIL {len(rows)} of {len(abb)} moves measured"
        gap, turn = max(r[1] for r in rows), max(r[2] for r in rows)
        verdict = "" if gap <= 0.05 and turn <= 0.01 else "FAIL "
        return f"{verdict}flanges within {gap:.4f} mm, {turn:.4f} deg of RobotStudio's turned, over {len(rows)} moves"

    return _run("pin", "POSEPIN", [], check, timeout=300)


def probe_abb() -> str:
    """Every ABB module, one after the other: a module that fails is said, the next one runs (with the bridge, a
    module that stops the server is followed by the server started again)."""
    try:
        folder = robotstudio.home()
    except RuntimeError as exc:
        return f"skipped: {exc}"
    failed = []
    for number, (module, routine, output, stored) in enumerate(ABB_PROBES, 1):
        bg.step(f"abb {module.stem} ({number}/{len(ABB_PROBES)})")
        (folder / output).unlink(missing_ok=True)  # what the check reads must be this run's
        status = robotstudio.run(module, routine, 120, folder)
        print(f"  RobotStudio {module.name}: {status}")
        if status.startswith("server not running"):
            return f"skipped: {status}"
        if status != "done":
            failed.append(f"{module.name}: {status}")
            continue
        written = (folder / output).read_text(encoding="utf-8", errors="replace").split()
        if written != stored.read_text(encoding="utf-8", errors="replace").split():
            failed.append(f"{output} is not {stored.name}")
    if failed:
        return f"FAIL {len(failed)} of {len(ABB_PROBES)} modules: " + "; ".join(failed)
    via = "the bridge watching the server" if robotstudio.bridge_up() else "the server"
    return f"{len(ABB_PROBES)} modules write what RobotStudio measured, number for number ({via})"


def probe_maketp() -> str:
    verdict = make_maketp_probe.run()
    return verdict or f"{len(make_maketp_probe.programs())} .TP made by MakeTP: loaded, run, decoded to their .LS lines"


def probe_banks() -> str:
    def check() -> str:
        if roboguide.numreg().get(make_bank_probe.MARKER) != make_bank_probe.DONE:
            return "FAIL the probe did not reach its end"
        return flange_check()

    return _run("banks", "BANKPROBE", [make_bank_probe.MARKER], check, timeout=300)


def probe_compute() -> str:
    def check() -> str:
        abb = read_robotstudio(make_compute_probe.ABB_RESULT.read_text(encoding="utf-8"))
        registers = read_posreg(roboguide.page("md/POSREG.VA"))
        rows = compare(abb, registers)
        if len(rows) != len(abb) or FLANGE_PR + make_compute_probe.MOVES not in registers:
            return f"FAIL {len(rows)} of {len(abb)} moves measured"
        gap, turn = max(r[1] for r in rows), max(r[2] for r in rows)
        verdict = "" if gap <= 0.05 and turn <= 0.01 else "FAIL "
        return f"{verdict}flanges within {gap:.4f} mm, {turn:.4f} deg of RobotStudio over {len(rows)} moves"

    return _run("compute", make_compute_probe.PROGRAM, [], check, timeout=300)


def probe_select() -> str:
    numbers = make_select_probe.registers(make_select_probe.conversion())
    return _run("select", make_select_probe.PROGRAM, list(numbers.values()),
                lambda: registers_check(make_select_probe.EXPECTED, numbers))  # fmt: skip


def probe_io() -> str:
    numbers = make_io_probe.registers(make_io_probe.conversion())

    def check() -> str:
        values = roboguide.numreg()
        found = {name: values.get(number) for name, number in numbers.items()}
        if not make_io_probe.matches(found):
            return f"FAIL {found}"
        payload = make_io_probe.active_payload(roboguide.page("md/SYSVARS.VA"))
        expected = make_io_probe.payload_schedule(make_io_probe.conversion())
        if payload != expected:
            return f"FAIL payload schedule {payload}, expected {expected}"
        return f"{len(found)} registers as RAPID computes, PAYLOAD[{payload}] active"

    return _run("io", "IOPROBE", list(numbers.values()), check)


def probe_points() -> str:
    def check() -> str:
        rows = make_point_probe.gaps(make_point_probe.read_poses(make_point_probe.poses(roboguide.page("md/POSREG.VA"))))
        if len(rows) != make_point_probe.MOVES:
            return f"FAIL {len(rows)} of {make_point_probe.MOVES} moves measured"
        gap, turn = max(r[1] for r in rows), max(r[2] for r in rows)
        verdict = "" if gap <= 0.01 and turn <= 0.001 else "FAIL "
        return f"{verdict}{len(rows)} moves within {gap:.4f} mm, {turn:.4f} deg of the moves written out"

    return _run("points", make_point_probe.PROGRAM, [make_point_probe.COUNTER], check, timeout=300)


def probe_reltoolrun() -> str:
    probe = make_reltool_run_probe

    def check() -> str:
        measured = probe.poses(roboguide.page("md/POSREG.VA"))
        probe.RESULT.parent.mkdir(parents=True, exist_ok=True)
        probe.RESULT.write_text(measured, encoding="utf-8")  # what tests/convert/test_reltool_run_probe.py reads
        rows = probe.gaps(probe.read_poses(measured))
        if len(rows) != probe.MOVES:
            return f"FAIL {len(rows)} of {probe.MOVES} moves measured"
        gap, turn = max(r[1] for r in rows), max(r[2] for r in rows)
        verdict = "" if gap <= 0.01 and turn <= 0.001 else "FAIL "
        return f"{verdict}{len(rows)} moves within {gap:.4f} mm, {turn:.4f} deg of the moves written out"

    return _run("reltoolrun", probe.PROGRAM, [probe.COUNTER], check, timeout=300)


def probe_arrays() -> str:
    numbers = make_array_probe.registers(make_array_probe.conversion()[0])
    return _run("arrays", make_array_probe.RUNNER, list(numbers.values()),
                lambda: registers_check(make_array_probe.EXPECTED, numbers))  # fmt: skip


def probe_interrupts() -> str:
    numbers = make_interrupt_probe.registers(make_interrupt_probe.conversion())
    return _run("interrupts", make_interrupt_probe.PROGRAM, list(numbers.values()),
                lambda: registers_check(make_interrupt_probe.EXPECTED, numbers))  # fmt: skip


def probe_params() -> str:
    numbers = make_param_probe.registers(make_param_probe.conversion())
    return _run("params", make_param_probe.PROGRAM, list(numbers.values()),
                lambda: registers_check(make_param_probe.EXPECTED, numbers))  # fmt: skip


def probe_records() -> str:
    numbers = make_record_probe.registers(make_record_probe.conversion())
    expected = make_record_probe.EXPECTED
    verdicts = []
    for program in (make_record_probe.PROGRAM, *make_record_probe.VARIANTS):  # constants, then from registers
        verdicts.append(_run("records", program, list(numbers.values()),
                             lambda: registers_check(expected, {k: numbers[k] for k in expected}),
                             load=program == make_record_probe.PROGRAM))  # fmt: skip
        if verdicts[-1].startswith("FAIL"):
            return f"{program}: {verdicts[-1]}"
    return f"{verdicts[0]}, in 3 programs (speed and zone as constants, from registers)"


def probe_strings() -> str:
    numbers = make_string_probe.registers(make_string_probe.conversion())
    return _run("strings", make_string_probe.PROGRAM, list(numbers.values()),
                lambda: registers_check(make_string_probe.EXPECTED, numbers))  # fmt: skip


def probe_arraywrite() -> str:
    numbers = make_array_write_probe.registers(make_array_write_probe.conversion())
    return _run("arraywrite", make_array_write_probe.PROGRAM, list(numbers.values()),
                lambda: registers_check(make_array_write_probe.EXPECTED, numbers))  # fmt: skip


def probe_flagarrays() -> str:
    numbers = make_flag_array_probe.registers(make_flag_array_probe.conversion())
    return _run("flagarrays", make_flag_array_probe.PROGRAM, list(numbers.values()),
                lambda: registers_check(make_flag_array_probe.EXPECTED, numbers))  # fmt: skip


def probe_flags() -> str:
    numbers = make_flag_probe.registers(make_flag_probe.conversion())
    return _run("flags", make_flag_probe.PROGRAM, list(numbers.values()),
                lambda: registers_check(make_flag_probe.EXPECTED, numbers))  # fmt: skip


def probe_pointref() -> str:
    numbers = make_point_ref_probe.registers(make_point_ref_probe.conversion())
    return _run("pointref", make_point_ref_probe.PROGRAM, list(numbers.values()),
                lambda: registers_check(make_point_ref_probe.EXPECTED, numbers))  # fmt: skip


def probe_joints() -> str:
    probe = make_joint_probe
    numbers = probe.registers(probe.conversion())

    def check() -> str:
        values = roboguide.numreg()
        wrong = {name: (values.get(numbers[name]), value) for name, value in probe.EXPECTED.items()
                 if not probe.same(str(values.get(numbers[name])), value)}  # fmt: skip
        return f"FAIL {wrong} (found, expected)" if wrong else \
            f"{len(probe.EXPECTED)} registers within {probe.TOLERANCE} deg of the ABB axes"  # fmt: skip

    return _run("joints", probe.PROGRAM, list(numbers.values()), check)


def probe_movedo() -> str:
    try:
        distance, delay = make_move_do_probe.measure()
    except RuntimeError as exc:
        return f"FAIL {exc}"
    verdict = "" if distance <= 0.01 else "FAIL "
    return f"{verdict}DO set {distance:.3f} mm from the FINE point, {delay:.0f} ms after the TCP is within 0.5 mm"


def probe_external() -> str:
    try:
        found = make_external_probe.measure()
    except RuntimeError as exc:
        return f"FAIL {exc}"
    problem = make_external_probe.verdict(found)
    if problem:
        return f"FAIL {problem}"
    return (f"caller loads alone, stops on the CALL ({found['alone_alarm']}); with the provided programs"
            f" {len(make_external_probe.EXPECTED)} registers as RAPID passes them")


def probe_karel() -> str:
    try:
        problem = make_karel_probe.run()  # stores the result, as the probe's own run does
    except RuntimeError as exc:
        return f"FAIL {exc}"
    return f"FAIL {problem}" if problem else make_karel_probe.summary(make_karel_probe.stored())


def probe_karelpose() -> str:
    try:
        problem = make_karel_pose_probe.run()  # stores the result, as the probe's own run does
    except RuntimeError as exc:
        return f"FAIL {exc}"
    return f"FAIL {problem}" if problem else make_karel_pose_probe.summary(make_karel_pose_probe.stored())


def probe_karelfile() -> str:
    try:
        problem = make_karel_file_probe.run()  # stores the result, as the probe's own run does
    except RuntimeError as exc:
        return f"FAIL {exc}"
    return f"FAIL {problem}" if problem else make_karel_file_probe.summary(make_karel_file_probe.stored())


def probe_stopmove() -> str:
    try:
        problem = make_stopmove_probe.run()  # stores the result, as the probe's own run does
    except RuntimeError as exc:
        return f"FAIL {exc}"
    return f"FAIL {problem}" if problem else make_stopmove_probe.summary(make_stopmove_probe.stored())


def probe_toolarg() -> str:
    try:
        problem = make_tool_arg_probe.run()  # stores the result, as the probe's own run does
    except RuntimeError as exc:
        return f"FAIL {exc}"
    return f"FAIL {problem}" if problem else make_tool_arg_probe.summary(make_tool_arg_probe.stored())


def probe_branchframe() -> str:
    try:
        problem = make_branch_frame_probe.run()  # stores the result, as the probe's own run does
    except RuntimeError as exc:
        return f"FAIL {exc}"
    return f"FAIL {problem}" if problem else make_branch_frame_probe.summary(make_branch_frame_probe.stored())


def probe_tpwrite() -> str:
    try:
        problem = make_tpwrite_probe.run()  # stores the result, as the probe's own run does
    except RuntimeError as exc:
        return f"FAIL {exc}"
    return f"FAIL {problem}" if problem else make_tpwrite_probe.summary(make_tpwrite_probe.stored())


def probe_exitcycle() -> str:
    try:
        problem = make_exitcycle_probe.run()  # stores the result, as the probe's own run does
    except RuntimeError as exc:
        return f"FAIL {exc}"
    return f"FAIL {problem}" if problem else make_exitcycle_probe.summary(make_exitcycle_probe.stored())


def probe_waitrob() -> str:
    try:
        problem = make_waitrob_probe.run()  # stores the result, as the probe's own run does
    except RuntimeError as exc:
        return f"FAIL {exc}"
    return f"FAIL {problem}" if problem else make_waitrob_probe.summary(make_waitrob_probe.stored())


def probe_framefield() -> str:
    try:
        problem = make_frame_field_probe.run()  # stores the result, as the probe's own run does
    except RuntimeError as exc:
        return f"FAIL {exc}"
    return f"FAIL {problem}" if problem else make_frame_field_probe.summary(make_frame_field_probe.stored())


def probe_funcinline() -> str:
    try:
        problem = make_func_inline_probe.run()  # stores the result, as the probe's own run does
    except RuntimeError as exc:
        return f"FAIL {exc}"
    return f"FAIL {problem}" if problem else make_func_inline_probe.summary(make_func_inline_probe.stored())


def probe_functext() -> str:
    try:
        problem = make_func_text_probe.run()  # stores the result, as the probe's own run does
    except RuntimeError as exc:
        return f"FAIL {exc}"
    return f"FAIL {problem}" if problem else make_func_text_probe.summary(make_func_text_probe.stored())


def probe_funcbody() -> str:
    try:
        problem = make_func_body_probe.run()  # stores the result, as the probe's own run does
    except RuntimeError as exc:
        return f"FAIL {exc}"
    return f"FAIL {problem}" if problem else make_func_body_probe.summary(make_func_body_probe.stored())


def probe_raise() -> str:
    try:
        problem = make_raise_probe.run()  # stores the result, as the probe's own run does
    except RuntimeError as exc:
        return f"FAIL {exc}"
    return f"FAIL {problem}" if problem else make_raise_probe.summary(make_raise_probe.stored())


def probe_optargs() -> str:
    problem = make_optional_arg_probe.run(PROBES / "optargs")
    return (f"FAIL {problem}" if problem else
            "optional num / bool / string given or not, Present(), \\INOUT num read back when given, passed on,"
            " in a FUNC program: as RAPID")


def probe_rtcp() -> str:
    try:
        problem = make_rtcp_probe.run()  # stores the result, as the probe's own run does
    except RuntimeError as exc:
        return f"FAIL {exc}"
    return f"FAIL {problem}" if problem else make_rtcp_probe.summary(make_rtcp_probe.stored())


def probe_forbound() -> str:
    problem = make_for_bound_probe.run(PROBES / "forbound")
    return (f"FAIL {problem}" if problem else
            "FOR to a register, a computed bound, nested, an end changed by the loop (copied), zero turns, STEP: as RAPID;"
            " a bound left to the integrator: skipped, then 3 turns once set")


def probe_condgate() -> str:
    problem = make_condition_gate_probe.run(PROBES / "condgate")
    return (f"FAIL {problem}" if problem else
            "as converted nothing of the gated instructions runs; with the conditions set, what they select")


def probe_sysvars() -> str:
    problem = make_sysvar_probe.run()
    return f"FAIL {problem}" if problem else "reads stop on VARS-034, selections from registers load, as measured"


def probe_funcresult() -> str:
    try:
        problem = make_func_result_probe.run()  # stores the result, as the probe's own run does
    except RuntimeError as exc:
        return f"FAIL {exc}"
    return f"FAIL {problem}" if problem else make_func_result_probe.summary(make_func_result_probe.stored())


def probe_taught() -> str:
    try:
        problem = make_taught_probe.run()
    except RuntimeError as exc:
        return f"FAIL {exc}"
    return problem or make_taught_probe.summary()


def probe_search() -> str:
    try:
        found = make_search_probe.read_results("\n".join(make_search_probe.measure()))
    except RuntimeError as exc:
        return f"FAIL {exc}"
    ok, _ = make_search_probe.verdict(found)
    return (f"{'' if ok else 'FAIL '}point found at y={found.get('nFoundY')} for the input switched at"
            f" y={found.get('SPSTOP_switched_y')}, \\Sup ends at {found.get('nSupEndY')}, input on at the start:"
            f" {found.get('SPEARLY_status')}")


def probe_timeflag() -> str:
    numbers = make_time_flag_probe.registers(make_time_flag_probe.conversion())
    expected = make_time_flag_probe.EXPECTED
    return _run("timeflag", make_time_flag_probe.PROGRAM, list(numbers.values()),
                lambda: registers_check(expected, {k: numbers[k] for k in expected}))  # fmt: skip


def probe_pallet() -> str:
    def check() -> str:
        found = make_pallet_probe.read_poses(make_pallet_probe.poses(roboguide.page("md/POSREG.VA")))
        rows = make_pallet_probe.gaps(found)
        if len(rows) != make_pallet_probe.MOVES:
            return f"FAIL {len(rows)} of {make_pallet_probe.MOVES} moves measured"
        gap, turn = max(r[1] for r in rows), max(r[2] for r in rows)
        verdict = "" if gap <= 0.01 and turn <= 0.001 else "FAIL "
        return f"{verdict}{len(rows)} moves within {gap:.4f} mm, {turn:.4f} deg of the moves written out"

    return _run("pallet", make_pallet_probe.PROGRAM, [], check, timeout=300)


LOADED: list[str] = []


def probe_speedargs() -> str:
    probe = make_speed_arg_probe
    numbers = probe.registers(probe.conversion())

    def check() -> str:
        values = roboguide.numreg()
        found = registers_check(probe.EXPECTED, {k: numbers[k] for k in probe.EXPECTED})
        if found.startswith("FAIL"):
            return found
        for given, written in probe.PAIRS:
            a, b = values.get(numbers[given], float("nan")), values.get(numbers[written], float("nan"))
            if not abs(a - b) <= probe.TOLERANCE * b:
                return f"FAIL {given} {a:.3f} s with arguments, {written} {b:.3f} s with constants"
        return f"{found}, the times of the moves written with constants"

    return _run("speedargs", probe.PROGRAM, list(numbers.values()), check)


def _run(folder: str, program: str, zero: list[int], check: Callable[[], str] | None, *, resumes: int = 0,
         timeout: float = 180, load: bool = True) -> str:  # fmt: skip
    """Load the probe's programs, zero its registers, run it, check it. '' when `check` is None and all went well."""
    if load:
        for path in sorted((PROBES / folder).glob("*.LS")):
            try:
                roboguide.delete(path.stem)  # a copy from an earlier run
            except Exception:  # noqa: BLE001, S110 - not there: nothing to delete
                pass
            reason = roboguide.load(path)
            if reason:
                return f"FAIL {path.name} not loaded: {reason}"
            LOADED.append(path.stem)
    if zero:
        roboguide.zero(zero)
    status = roboguide.run(program, timeout, resumes)
    if status != "done":
        return f"FAIL {program}: {status}"
    return check() if check else ""


# Probes run together in less than 10 minutes: (seconds each took on ROBOGUIDE V10.10, R-1000iA/80F).
GROUPS: dict[str, dict[str, float]] = {
    "motion": {"pose": 85, "pin": 79, "banks": 86, "compute": 54, "points": 54, "pallet": 32, "waitrob": 40,
               "reltoolrun": 96},
    "data": {"negative": 8, "args": 15, "conditions": 11, "waits": 18, "setup": 16, "select": 13, "arrays": 13,
             "interrupts": 27, "params": 14, "records": 70, "strings": 15, "arraywrite": 13, "flags": 12,
             "flagarrays": 13, "pointref": 22, "joints": 20, "condgate": 63,
             "forbound": 50},
    "timing": {"movedo": 72, "timeflag": 12, "speedargs": 132, "search": 250, "io": 20},
    "calls": {"external": 39, "taught": 74, "maketp": 43, "funcresult": 65, "funcbody": 60, "raise": 72,
              "sysvars": 60, "optargs": 45, "functext": 50, "tpwrite": 60},
    "library": {"karel": 140, "karelpose": 136, "karelfile": 120, "stopmove": 87, "exitcycle": 55},
    "frames": {"framefield": 100, "funcinline": 100, "rtcp": 150, "branchframe": 90, "toolarg": 40},
    "robotstudio": {"abb": 265},  # 263 s with UfmecProbe (SpeedArgProbe alone: 100 s)
}  # fmt: skip
GROUP_LIMIT_S = 600


def expand(names: list[str], probes: list[str]) -> list[str]:
    """Probe names, groups replaced by their probes, in order and once each; [] -> every probe."""
    if not names:
        return list(probes)
    out = []
    for name in names:
        if name in GROUPS:
            out += GROUPS[name]
        elif name in probes:
            out.append(name)
        else:
            raise SystemExit(f"unknown probe or group {name!r}: probes {', '.join(probes)}; groups {', '.join(GROUPS)}")
    return list(dict.fromkeys(out))


def main() -> int:
    probes = {"negative": probe_negative, "args": probe_args, "conditions": probe_conditions, "waits": probe_waits,
              "setup": probe_setup, "pose": probe_pose, "pin": probe_pin, "banks": probe_banks,
              "compute": probe_compute, "select": probe_select, "io": probe_io, "points": probe_points, "reltoolrun": probe_reltoolrun, "arrays": probe_arrays,
              "interrupts": probe_interrupts, "params": probe_params, "records": probe_records, "strings": probe_strings,
              "arraywrite": probe_arraywrite, "flags": probe_flags, "flagarrays": probe_flagarrays, "pointref": probe_pointref, "joints": probe_joints, "movedo": probe_movedo, "search": probe_search, "timeflag": probe_timeflag, "speedargs": probe_speedargs,
              "external": probe_external, "taught": probe_taught,
              "pallet": probe_pallet, "maketp": probe_maketp, "karel": probe_karel, "karelpose": probe_karelpose,
              "karelfile": probe_karelfile, "stopmove": probe_stopmove, "framefield": probe_framefield,
              "funcinline": probe_funcinline, "funcresult": probe_funcresult, "funcbody": probe_funcbody, "functext": probe_functext, "raise": probe_raise,
              "sysvars": probe_sysvars, "condgate": probe_condgate, "forbound": probe_forbound,
              "optargs": probe_optargs, "rtcp": probe_rtcp, "waitrob": probe_waitrob, "exitcycle": probe_exitcycle, "tpwrite": probe_tpwrite, "branchframe": probe_branchframe,
              "toolarg": probe_toolarg, "abb": probe_abb}  # fmt: skip
    # --summary: one short line per probe; what the probes print and the full verdicts go to local/logs/probe_all.log
    grouped = [probe for group in GROUPS.values() for probe in group]
    assert sorted(grouped) == sorted(probes), "every probe in exactly one group"
    # an option misspelled or asked for help must not run every probe on the cells
    if "-h" in sys.argv[1:] or "--help" in sys.argv[1:]:
        print(__doc__ or "python tools/probe_all.py [--summary] [--no-preflight] [--groups] [--bg TAG] [probe|group ...]")
        return 0
    unknown = [a for a in sys.argv[1:] if a.startswith("-") and a not in ("--summary", "--groups", "--no-preflight", "--bg")]
    if unknown:
        print(f"probe_all: unknown option {' '.join(unknown)} (nothing run); --help for the usage", file=sys.stderr)
        return 2
    if "--groups" in sys.argv:
        for group, times in GROUPS.items():
            print(f"{group:12s} {sum(times.values()) / 60:4.1f} min  {' '.join(times)}")
        return 0
    if bg.detach(sys.argv[1:], __file__):
        return 0
    summary = "--summary" in sys.argv
    chosen = expand([name for name in sys.argv[1:] if not name.startswith("--")], list(probes))
    check = None
    if "--no-preflight" not in sys.argv:
        bg.step("preflight")
        check = cells.preflight(rg=any(n != "abb" for n in chosen), rs="abb" in chosen, registers=True)
        for line in check.lines():
            print(line, flush=True)
        if not check.ok("roboguide"):
            return 2
    failed = 0
    log = None
    if summary:
        (ROOT / "local" / "logs").mkdir(parents=True, exist_ok=True)
        log = (ROOT / "local" / "logs" / "probe_all.log").open("w", encoding="utf-8")
    try:
        for number, name in enumerate(chosen, 1):
            bg.step(f"{name} ({number}/{len(chosen)})")
            start = time.monotonic()
            with contextlib.redirect_stdout(log) if log else contextlib.nullcontext():
                verdict = probes[name]()
            failed += verdict.startswith("FAIL")
            line = f"{name:11s} {time.monotonic() - start:5.1f} s  {verdict}"
            if log:
                print(line, file=log, flush=True)
                first = verdict.splitlines()[0] if verdict else ""
                line = f"{name:11s} {time.monotonic() - start:5.1f} s  " + (first[:60] + "..." if len(first) > 60 else first)
            print(line, flush=True)
    finally:
        for program in dict.fromkeys(LOADED):
            try:
                roboguide.delete(program)
            except Exception:  # noqa: BLE001, S110 - already gone
                pass
        if log:
            log.close()
        if check:
            bg.step("restore")
            for line in cells.restore(check.photo):
                print(f"restore {line}", flush=True)
    print("all probes pass" if not failed else f"{failed} probe(s) FAILED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
