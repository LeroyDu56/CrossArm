# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""Command-line interface.

    crossarm parse FILE [--format pseudo|json] [-o OUT]
    crossarm stats PATH [PATH ...]
    crossarm convert BACKUP|FILES [-o OUTDIR] [--map mapping.json] [--routine NAME ...] [--fanuc TARGET]
                     [--tp] [--tp-robot ROBOT] [--keep-taught PATH] [--karel] [--pack] [--kit KIT]
    crossarm diagnose BACKUP|FILES [-o OUTDIR] [--map mapping.json] [--eio EIO.cfg] [--fanuc TARGET] [--karel]
    crossarm anonymize BACKUP|FILES [-o FILE.zip] [--seed N] [--keep-geometry] [--scramble-tools]
                       [--write-mapping FILE] [--eio EIO.cfg]
    crossarm kit BACKUP|FILES [-o KITDIR] [--kit-module NAME ...] [--map mapping.json] [--eio EIO.cfg] [--karel]
                 [--task TASK]
    crossarm diff OLD NEW [--all]
    crossarm fleet BACKUP BACKUP... [-o FLEETDIR] [--kit KIT | --kit-from BACKUP] [--kit-module NAME ...]
                   [--map CELL=mapping.json ...] [--karel] [--task TASK]

`stats` parses every RAPID file under the given paths and reports what the V1
parser recognises versus what it leaves as Unsupported — the tool used to decide
what to support next.
"""

import argparse
import sys
import zipfile
from collections import Counter
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

from crossarm import __version__, anonymize, compare, diagnose, fleet, kit, pipeline
from crossarm.convert import ConversionConfig
from crossarm.fanuc.maketp import TpRequest
from crossarm.rapid import RAPID_SUFFIXES, parse_file
from crossarm.rapid import nodes as n
from crossarm.rapid.to_json import dumps, result_to_data
from crossarm.rapid.to_pseudo import to_pseudo
from crossarm.rapid.walk import module_statements
from crossarm.support import internal_error, write_error_report

EXIT_CODES = ("exit codes: 0 done; 1 a RAPID file has syntax errors; 2 usage error or input that cannot be read; "
              "3 CrossArm internal error (its details saved in crossarm_error.txt, please send that file)")  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):  # Windows consoles default to cp1252
            stream.reconfigure(encoding="utf-8", errors="replace")

    args = _build_parser().parse_args(argv)
    try:
        return args.handler(args)
    except Exception as exc:  # noqa: BLE001 - a bug in CrossArm: a message and a report, not a raw traceback
        context = {"command": " ".join(sys.argv[1:] if argv is None else argv)}
        try:
            where = f" Details saved in {write_error_report(exc, context)}: please send that file."
        except OSError:
            where = ""
        print(f"CrossArm: {internal_error(exc)}.{where}", file=sys.stderr)
        return 3


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="crossarm", description="Industrial robot program converter (ABB RAPID -> FANUC TP).",
                                     epilog=EXIT_CODES)
    parser.add_argument("--version", action="version", version=f"CrossArm {__version__}")
    sub = parser.add_subparsers(required=True, metavar="COMMAND")

    p_parse = sub.add_parser("parse", help="parse one RAPID module and print its AST")
    p_parse.add_argument("file", type=Path)
    p_parse.add_argument("--format", choices=("pseudo", "json"), default="pseudo")
    p_parse.add_argument("-o", "--output", type=Path, help="write to a file instead of stdout")
    p_parse.set_defaults(handler=_cmd_parse)

    p_stats = sub.add_parser("stats", help="coverage report over RAPID files or folders")
    p_stats.add_argument("paths", type=Path, nargs="+")
    p_stats.set_defaults(handler=_cmd_stats)

    p_conv = sub.add_parser("convert", help="convert RAPID routines to FANUC .LS programs")
    p_conv.add_argument(
        "paths", type=Path, nargs="+",
        help="ABB backup (folder or .zip), or RAPID files/folders (all modules share their data)",
    )  # fmt: skip
    p_conv.add_argument("-o", "--output", type=Path, help="output folder (default: crossarm_<name> next to the input)")
    p_conv.add_argument("--map", type=Path, help="JSON mapping file (registers, I/O, frames...)")
    p_conv.add_argument(
        "--eio", type=Path,
        help="ABB EIO.cfg giving the signal types; default: found in the given folders or a SYSPAR folder next to them",
    )  # fmt: skip
    p_conv.add_argument(
        "--routine", action="append",
        help="convert only this PROC (repeatable); default: every PROC of non-system modules",
    )  # fmt: skip
    p_conv.add_argument(
        "--fanuc", type=Path, action="append",
        help="the target controller's existing programs (backup folder, .zip or .LS files, repeatable): "
             "the frame, register and I/O numbers they use are left free. Also detected when simply "
             "given among the paths",
    )  # fmt: skip
    p_conv.add_argument(
        "--tp", action="store_true",
        help="also write the programs as binary .TP (folder TP), for a robot without the ASCII Upload option: "
             "made by FANUC MakeTP (maketp.exe, installed with ROBOGUIDE), when it is there",
    )  # fmt: skip
    p_conv.add_argument(
        "--tp-robot", type=Path, metavar="ROBOT",
        help="the robot MakeTP makes the .TP for (implies --tp): a ROBOGUIDE robot folder (...\\Robot_1) "
             "or a robot.ini made by FANUC Setrobot; default: robot.ini in the current folder",
    )  # fmt: skip
    p_conv.add_argument(
        "--keep-taught", type=Path, action="append", metavar="PATH",
        help="keep the positions touched up on the robot: its programs as they are now (folder, .zip, .LS, or .TP "
             "decoded by FANUC PrintTP, installed with ROBOGUIDE; robot as for --tp-robot) and the earlier CrossArm "
             "output folder (its crossarm_points.json, also found next to the --map file); repeatable. A point "
             "touched up there keeps its taught value unless it changed in the backup: then it is theoretical, "
             "listed to touch up again",
    )  # fmt: skip
    p_conv.add_argument(
        "--karel", action="store_true",
        help="write what TP cannot compute (PoseMult, PoseInv, RelTool, DefFrame of poses and points known at run "
             "time, and the frames loaded from them; RAPID's text files) as calls to CrossArm's KAREL "
             "programs, in a KAREL folder, compiled by FANUC ktrans (installed with ROBOGUIDE) when it is there, for "
             "the --tp-robot robot's software, else the newest version installed. The robot needs the KAREL option "
             "(R632)",
    )  # fmt: skip
    p_conv.add_argument(
        "--pack", action="store_true",
        help="also write the commissioning pack: a PACK folder to copy to a USB stick, the programs in the order "
             "the robot loads them (KAREL programs, SETUP_FRAMES, the programs, the .TP beside them with --tp), with "
             "README.txt (the order, the robot options needed, what to set before running) and CHECKLIST.html",
    )  # fmt: skip
    p_conv.add_argument(
        "--kit", type=Path, metavar="KIT",
        help="the kit of the cell's standard library (a folder written by crossarm kit, or its crossarm_kit.json): "
             "its data get the kit's numbers (the --map file keeps priority, a conflict is said), and each routine "
             "of the library whose RAPID is the kit's and which converts into the kit's program is taken from the "
             "kit as it is there; a routine that differs is said and converted with the cell",
    )  # fmt: skip
    p_conv.set_defaults(handler=_cmd_convert)

    p_diag = sub.add_parser(
        "diagnose", help="write an anonymous diagnostic report of a backup (counts only), to send to the author",
        description="Convert the backup in a temporary folder (nothing written next to it) and write "
                    "crossarm_diag.json and crossarm_diag.md: what CrossArm understood and converted, as counts "
                    "only. No name, comment, text, number or path of the backup is written: read the .md to see "
                    "exactly what the report holds. Nothing is sent anywhere: the files stay on this computer.",
        epilog=EXIT_CODES,
    )  # fmt: skip
    p_diag.add_argument("paths", type=Path, nargs="+", help="ABB backup (folder or .zip), or RAPID files/folders")
    p_diag.add_argument("-o", "--output", type=Path,
                        help="folder for the two files (default: crossarm_diag_<name> next to the input)")
    p_diag.add_argument("--map", type=Path, help="JSON mapping file, as for convert")
    p_diag.add_argument("--eio", type=Path, help="ABB EIO.cfg giving the signal types, as for convert")
    p_diag.add_argument("--fanuc", type=Path, action="append",
                        help="the target controller's existing programs, as for convert (repeatable)")
    p_diag.add_argument("--karel", action="store_true", help="convert as with convert --karel")
    p_diag.set_defaults(handler=_cmd_diagnose)

    p_anon = sub.add_parser(
        "anonymize", help="write an anonymized copy of a backup (.zip) that converts the same, to send to the author",
        description="Write a .zip holding only what CrossArm reads of the backup (RAPID modules, EIO.cfg signals, "
                    "task names, RobotWare options), every name renamed (MOD_1, PROC_12, PT_17...), every text "
                    "replaced, the comments removed and the positions moved: it converts as the backup does. "
                    "anonymize_report.md in the zip says what was changed, as counts. Nothing is sent anywhere. "
                    + anonymize.LIMIT,
        epilog=EXIT_CODES,
    )  # fmt: skip
    p_anon.add_argument("paths", type=Path, nargs="+", help="ABB backup (folder or .zip), or RAPID files/folders")
    p_anon.add_argument("-o", "--output", type=Path,
                        help="the .zip to write (default: crossarm_anonymized.zip next to the input)")
    p_anon.add_argument("--seed", type=int,
                        help="seed of the random position offsets: the same input and seed give the same bytes "
                             "(default: random, never written)")  # fmt: skip
    p_anon.add_argument("--keep-geometry", action="store_true",
                        help="keep every position as written (to check paths in ROBOGUIDE)")
    p_anon.add_argument("--scramble-tools", action="store_true", help="move the tool frames too (kept by default)")
    p_anon.add_argument("--write-mapping", type=Path, metavar="FILE",
                        help="also write the table original -> new names to FILE (outside the zip). It reverses "
                             "the anonymization: keep it, never send it")  # fmt: skip
    p_anon.add_argument("--eio", type=Path, help="ABB EIO.cfg giving the signal types, as for convert")
    p_anon.set_defaults(handler=_cmd_anonymize)

    p_kit = sub.add_parser(
        "kit", help="convert a backup's standard library once (its system modules), for the cells that use it",
        description="Convert the standard library of a backup on its own, every routine of it, and write a kit "
                    "folder: the programs written in full (PROGRAMS), those to complete by hand (TO_COMPLETE: the "
                    "programs with TODO lines, and a skeleton for each routine CrossArm does not write), "
                    "crossarm_kit.json (each routine with the fingerprint of its RAPID, the numbering of the "
                    "library's data) and README.txt (what the kit holds and why). The library is the system "
                    "modules (SYSMOD folder, SYSMODULE attribute); --kit-module adds a module of the program by "
                    "name, refused when it moves to points the cell declares (cell code).",
        epilog=EXIT_CODES,
    )  # fmt: skip
    p_kit.add_argument("paths", type=Path, nargs="+", help="ABB backup (folder or .zip), or RAPID files/folders")
    p_kit.add_argument("-o", "--output", type=Path, help="the kit folder (default: crossarm_kit_<name> next to the input)")
    p_kit.add_argument("--kit-module", action="append", default=[], metavar="NAME",
                       help="also put this module in the kit (repeatable): a module of the program that is part of "
                            "the library")  # fmt: skip
    p_kit.add_argument("--map", type=Path, help="JSON mapping file: the numbers to give the library's data")
    p_kit.add_argument("--eio", type=Path, help="ABB EIO.cfg giving the signal types, as for convert")
    p_kit.add_argument("--karel", action="store_true", help="convert as with convert --karel")
    p_kit.add_argument("--task", help="the task whose library to take, for a backup with several")
    p_kit.set_defaults(handler=_cmd_kit)

    p_diff = sub.add_parser(
        "diff", help="compare two conversions program by program: what changes on the robot",
        description="Compare two CrossArm output folders (or two commissioning packs, PACK): the programs added, "
                    "removed and changed (lines added and removed, TODO, positions), the numbering of "
                    "crossarm_mapping.json (a key renumbered is named with its two values) and the points by the "
                    "RAPID they come from (moved, renumbered). The dates and the licence mark of the programs are "
                    "not compared. Nothing is written.",
        epilog="exit codes: 0 identical; 1 different; 2 usage error or a folder that is not a CrossArm output",
    )  # fmt: skip
    p_diff.add_argument("old", type=Path, help="the earlier output folder (or its PACK folder)")
    p_diff.add_argument("new", type=Path, help="the later output folder (or its PACK folder)")
    p_diff.add_argument("--all", action="store_true", help=f"list every change (default: {compare.LINES} lines a task)")
    p_diff.set_defaults(handler=_cmd_diff)

    p_fleet = sub.add_parser(
        "fleet", help="convert the backups of several cells of one line at once, with one kit of their library",
        description="Convert every backup given with one kit of their standard library: the kit named with --kit, "
                    "or one made once in the fleet folder (kit/) from the first backup (or --kit-from). Each cell is "
                    "written in a folder of its own exactly as convert --kit writes it; fleet_report.html (and .md, "
                    "crossarm_fleet.json) counts, cell by cell, the library's routines the same as in the kit and "
                    "those differing (named), the programs taken from the kit, how much of the cell's own modules "
                    "is converted, and the TODO left by cause. Counts only. A backup that cannot be converted is "
                    "said in the report, the others are converted.",
        epilog="exit codes: 0 done; 1 a backup was not converted, or a RAPID file has syntax errors; 2 usage error, "
               "or a kit or mapping file that cannot be read; 3 internal error",
    )  # fmt: skip
    p_fleet.add_argument("paths", type=Path, nargs="+", help="the ABB backups of the cells (folders or .zip)")
    p_fleet.add_argument("-o", "--output", type=Path,
                         help="the fleet folder (default: crossarm_fleet next to the first backup)")
    source = p_fleet.add_mutually_exclusive_group()
    source.add_argument("--kit", type=Path, metavar="KIT",
                        help="a kit written by crossarm kit (its folder or crossarm_kit.json), used as it is")
    source.add_argument("--kit-from", type=Path, metavar="BACKUP",
                        help="the backup to make the kit from (default: the first backup given)")
    p_fleet.add_argument("--kit-module", action="append", default=[], metavar="NAME",
                         help="also put this module in the kit made (repeatable), as crossarm kit --kit-module")
    p_fleet.add_argument("--map", action="append", default=[], metavar="CELL=FILE",
                         help="a cell's mapping file (repeatable; CELL: the backup's folder or .zip name): its numbers "
                              "keep priority over the kit's, a conflict is said")  # fmt: skip
    p_fleet.add_argument("--karel", action="store_true", help="convert as with convert --karel (the kit made too)")
    p_fleet.add_argument("--task", help="the task whose library makes the kit, for backups with several")
    p_fleet.set_defaults(handler=_cmd_fleet)
    return parser


def _cmd_parse(args: argparse.Namespace) -> int:
    try:
        result = parse_file(args.file)
    except OSError as exc:
        print(f"CrossArm: cannot read {args.file}: {exc}", file=sys.stderr)
        return 2

    for diag in result.diagnostics:
        print(f"{args.file}:{diag}", file=sys.stderr)

    if args.format == "json":
        output = dumps(result_to_data(result)) + "\n"
    elif result.module is not None:
        output = to_pseudo(result.module)
    else:
        output = ""

    if args.output:
        args.output.write_text(output, encoding="utf-8")
    else:
        sys.stdout.write(output)
    return 0 if result.ok else 1


def iter_rapid_files(paths: list[Path]) -> Iterator[Path]:
    for path in paths:
        if path.is_dir():
            yield from sorted(p for p in path.rglob("*") if p.suffix.lower() in RAPID_SUFFIXES)
        else:
            yield path


def _cmd_stats(args: argparse.Namespace) -> int:
    nodes_count: Counter[str] = Counter()
    unsupported: Counter[str] = Counter()
    files = errors = 0
    for path in iter_rapid_files(args.paths):
        files += 1
        result = parse_file(path)
        file_errors = [d for d in result.diagnostics if d.severity.value == "error"]
        errors += len(file_errors)
        routines = len(result.module.routines) if result.module else 0
        print(f"{'OK ' if result.ok else 'ERR'}  {path}  ({routines} routines, {len(file_errors)} errors)")
        for diag in file_errors:
            print(f"       {diag}")
        for stmt in module_statements(result.module):
            nodes_count[type(stmt).__name__] += 1
            if isinstance(stmt, n.Unsupported):
                unsupported[stmt.kind] += 1

    print(f"\n{files} files, {errors} errors")
    print("\nStatements by node type:")
    for name, count in nodes_count.most_common():
        print(f"  {name:<14} {count:>6}")
    if unsupported:
        print("\nUnsupported by kind:")
        for kind, count in unsupported.most_common():
            print(f"  {kind:<18} {count:>6}")
    return 0 if errors == 0 else 1


def _cmd_convert(args: argparse.Namespace) -> int:
    try:
        config = ConversionConfig.from_mapping_file(args.map) if args.map else ConversionConfig()
    except (OSError, ValueError, TypeError) as exc:  # json.JSONDecodeError is a ValueError
        print(f"CrossArm: invalid mapping file {args.map}: {exc}", file=sys.stderr)
        return 2
    if args.karel:
        config = replace(config, karel=True)
    try:
        tp = TpRequest(args.tp_robot) if args.tp or args.tp_robot else None
        keep = pipeline.KeepTaught(args.keep_taught, args.map) if args.keep_taught else None
        output = pipeline.run(args.paths, args.output, config, args.routine, args.eio, fanuc=args.fanuc, tp=tp,
                              keep=keep, pack=args.pack, kit=args.kit)  # fmt: skip
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"CrossArm: {exc}", file=sys.stderr)
        return 2
    print(f"{output.programs} programs, {output.todo} TODO: see crossarm_report.html in each folder")
    return 1 if any(task.syntax_errors for task in output.tasks) else 0



def _cmd_diagnose(args: argparse.Namespace) -> int:
    try:
        config = ConversionConfig.from_mapping_file(args.map) if args.map else ConversionConfig()
    except (OSError, ValueError, TypeError) as exc:
        print(f"CrossArm: invalid mapping file {args.map}: {exc}", file=sys.stderr)
        return 2
    if args.karel:
        config = replace(config, karel=True)
    try:
        diag = diagnose.diagnose(args.paths, config, args.eio, args.fanuc)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"CrossArm: {exc}", file=sys.stderr)
        return 2
    as_json, as_md = diagnose.write(diag, args.output or diagnose.default_folder(args.paths))
    print(f"Diagnostic report written: {as_json} and {as_md}. Read the .md: it is exactly what the report "
          "holds. Nothing was sent: send these two files yourself if you wish.")
    return 0


def _cmd_anonymize(args: argparse.Namespace) -> int:
    try:
        result = anonymize.anonymize(args.paths, args.seed, args.keep_geometry, args.scramble_tools, args.eio)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"CrossArm: {exc}", file=sys.stderr)
        return 2
    output = anonymize.write(result, args.output or anonymize.default_output(args.paths), args.write_mapping)
    print(f"Anonymized backup written: {output}. Read {anonymize.REPORT} in it to see what was changed. Nothing was "
          "sent: send the .zip yourself if you wish.")  # fmt: skip
    if result.counts["not_anonymized"]:
        print(f"CrossArm: {result.counts['not_anonymized']} RAPID file(s) left out of the zip: CrossArm failed to "
              "anonymize them.", file=sys.stderr)  # fmt: skip
    if args.write_mapping:
        print(f"Table of correspondence written: {args.write_mapping}. {anonymize.MAPPING_WARNING}")
    if not args.keep_geometry:
        print(anonymize.LIMIT)
    return 0


def _cmd_kit(args: argparse.Namespace) -> int:
    try:
        config = ConversionConfig.from_mapping_file(args.map) if args.map else ConversionConfig()
    except (OSError, ValueError, TypeError) as exc:
        print(f"CrossArm: invalid mapping file {args.map}: {exc}", file=sys.stderr)
        return 2
    if args.karel:
        config = replace(config, karel=True)
    try:
        made = kit.make(args.paths, args.output, args.kit_module, config, args.eio, args.task)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"CrossArm: {exc}", file=sys.stderr)
        return 2
    print(f"{len(made.modules)} modules, {len(made.routines)} routines: {made.count(kit.WRITTEN)} written in full, "
          f"{made.count(kit.TODO) + made.count(kit.SKELETON)} to complete ({made.result.todo_count} TODO), "
          f"{made.count(kit.AT_CALLS)} converted where the cells call them. See README.txt in {made.folder}")  # fmt: skip
    return 1 if made.syntax_errors else 0


def _cmd_diff(args: argparse.Namespace) -> int:
    try:
        result = compare.compare_folders(args.old, args.new)
    except (OSError, ValueError) as exc:
        print(f"CrossArm: {exc}", file=sys.stderr)
        return 2
    sys.stdout.write(result.text(args.all))
    return 1 if result.different else 0


def _cmd_fleet(args: argparse.Namespace) -> int:
    maps: dict[str, Path] = {}
    for given in args.map:
        cell, sep, file = given.partition("=")
        if not sep or not cell or not file:
            print(f"CrossArm: --map {given}: give CELL=FILE (the backup's name, then its mapping file)", file=sys.stderr)
            return 2
        maps[cell] = Path(file)
    try:
        made = fleet.run(args.paths, args.output, ConversionConfig(karel=args.karel), args.kit, args.kit_from,
                         args.kit_module, maps, args.task)  # fmt: skip
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"CrossArm: {exc}", file=sys.stderr)
        return 2
    converted = [cell for cell in made.cells if not cell.error]
    print(f"{len(converted)} of {len(made.cells)} cells converted with the kit: see {fleet.REPORT_HTML} in {made.folder}")
    return 1 if made.failed or any(t.syntax_errors for cell in made.cells for t in cell.tasks) else 0


if __name__ == "__main__":  # python -m crossarm.cli used to do nothing and exit 0
    raise SystemExit(main())
