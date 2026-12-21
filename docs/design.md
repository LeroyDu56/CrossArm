# Design notes

How CrossArm is built, for contributors. Pure Python, no runtime dependency.

```mermaid
flowchart LR
    subgraph ABB["ABB backup"]
        MOD[".mod / .modx / .sys"]
        EIO["SYSPAR/EIO.cfg"]
    end
    MOD --> LEX["lexer"] --> PAR["parser<br/>(error recovery)"] --> AST["RAPID AST"]
    AST --> EVAL["static evaluation<br/>robtargets, Offs, RelTool,<br/>speed / zone / tool / wobj"]
    EIO --> TR
    subgraph FANUC["target FANUC backup (optional)"]
        OLD["existing .LS"]
    end
    OLD --> LSP[".LS parser"] --> USED["numbers and names<br/>already used"] --> TR
    EVAL --> TR["translation<br/>+ measured conventions<br/>(W,P,R, CONFIG, joints)"]
    TR --> LS[".LS programs"]
    TR --> REP["report<br/>frames, payloads, registers, I/O, TODO"]
    TR --> MAP["crossarm_mapping.json<br/>edit, then --map"]
    MAP -. "next run" .-> TR
    TR --> PTS["crossarm_points.json<br/>points written"]
    PTS -. "--keep-taught, with the<br/>robot's programs" .-> TR
    LS --> RG["ROBOGUIDE / controller"]
```

## Where things are

Under `src/crossarm/`:

| Files | Role |
|---|---|
| `cli.py` | the commands: `parse`, `stats`, `convert`, `diagnose`, `anonymize`, `kit`, `diff`, `fleet` |
| `pipeline.py`, `backup.py` | the input recognised (backup, `.zip` or files), one conversion per task, the output folder |
| `rapid/source.py` | bytes to text: UTF-8 (RobotWare 7) or Windows-1252 (older exports), CRLF normalised |
| `rapid/tokens.py`, `rapid/lexer.py` | text to tokens; comments kept in a side list; never raises |
| `rapid/nodes.py` | the RAPID program as immutable nodes; no FANUC concept in it |
| `rapid/parser.py` | recursive descent, one method per rule of [the grammar](rapid_grammar_v1.ebnf) |
| `rapid/to_json.py`, `rapid/to_pseudo.py` | the parsed program as JSON or as a readable listing |
| `geometry.py` | quaternions, matrices, FANUC W,P,R (fixed XYZ), poses, `Offs`, `RelTool` |
| `convert/values.py` | RAPID data known at conversion time; anything else raises `Unresolvable` |
| `convert/config.py`, `convert/mapping.py` | the settings and the mapping file |
| `convert/motion.py` | speeds and zones, from the profile measured on both robots |
| `convert/translate.py` | statement-by-statement translation, numbers given, TODO and warnings |
| `convert/analysis.py`, `convert/report.py`, `convert/html_report.py` | the decision and the report, in Markdown and HTML |
| `fanuc/tp.py`, `fanuc/ls_writer.py`, `fanuc/ls_parser.py` | the TP program, written and read as `.LS` |
| `karel/` | CrossArm's KAREL programs |
| `kit.py`, `kit_use.py`, `fleet.py`, `compare.py`, `pack.py`, `diagnose.py`, `anonymize.py` | the other commands |

## Reading RAPID

**Hand-written parser.** Industrial programs use far more of RAPID than any grammar subset (records, error handlers, late
binding). A hand-written parser can skip a construct as a whole and keep going, with precise error positions. Grammar generators
make that kind of recovery much harder.

**Parse generically, then specialise.** Every instruction is parsed as a procedure call (`name args;`). Only then are moves,
`Set` / `Reset` and `WaitTime` turned into typed nodes, their arguments named by role (`to_point`, `speed`, `zone`, `tool`,
`wobj`). A call with an unexpected shape stays a generic `ProcCall` and gets a warning, so nothing is guessed.

**Nothing is lost silently.** A construct out of scope becomes an `Unsupported` node with a stable `kind` and its exact source.
`crossarm stats` counts them across a backup.

**Error recovery**, at three levels:

1. Statement: skip one statement (balancing `IF…ENDIF` etc., never crossing the parent's closing keyword) and report a
   `SYNTAX_ERROR`.
2. Routine: when the block structure itself is broken, skip to its `ENDPROC` / `ENDFUNC` / `ENDTRAP`. Other routines are
   unaffected.
3. Module: a missing `MODULE` header returns no module and an error.

**Comments** are put back between statements by source position. A trailing comment follows its statement; comments inside a
skipped construct stay in its raw text.

## Writing TP

**Never guess.** A statement that cannot be translated faithfully becomes a `!TODO l.<rapid line> <rapid source>` remark and a
report entry. A statement that fails half-way leaves nothing behind: no orphan `P[n]`, no half-written `IF`.

**Work positions out at conversion time.** `Offs()` and `RelTool()` of known targets become plain `P[n]`. A `VAR` counts as a
constant only if nothing ever assigns it.

**Constants and variables.** `CONST num` values are written in place. `VAR` and `PERS num` become registers: their value may change
at run time or from the pendant.

**Measure what has no exact equivalent, and say it.** Joint speeds and `CNT` come from a motion profile measured on both robots
([tools/probe_motion.py](../tools/probe_motion.py)). They can be set in the mapping file, and every report states them.

**Every form is measured before it is written.** The `.LS` layout was checked byte for byte on controller exports, and each
instruction loaded on a controller ([the forms CrossArm writes](fanuc_ls_format.md)).

## Testing

- **Unit tests** for each layer.
- **Golden tests**: each `tests/fixtures/rapid/*.mod` has its expected parse (`.expected.json`), and most have their
  expected programs and report in `tests/fixtures/fanuc/`. The fixtures are written from scratch.
- **Local corpus**: controller backups written for testing, kept out of the repository. `test_corpus.py` parses every file under
  `$CROSSARM_RAPID_CORPUS` (default `./abb`, git-ignored) and asserts zero syntax errors. It is skipped when no corpus is present.
- **Controller probes**: programs loaded and run in ROBOGUIDE and RobotStudio, their results kept as fixtures
  ([validation](validation.md)).
