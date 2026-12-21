# SPDX-FileCopyrightText: 2026 Enzo LEROY
# SPDX-License-Identifier: BUSL-1.1

"""The window's page in a headless Edge, with made-up states: used by test_window_page.py, and by hand for captures.

One Edge shows every state at every size, each in a frame of that size, so that a run takes seconds. A script then looks
for what a person would see as broken: a text cut or past the edge, a button out of the window, two of them on top of
each other, a part that scrolls where it should not.
"""

import base64
import copy
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from crossarm import webui
from crossarm.window_state import WindowState

SIZES = [(700, 400), (700, 480), (820, 560), (879, 520), (880, 430), (911, 512), (1128, 808), (1366, 768), (1920, 1080),
         (2560, 1440)]  # fmt: skip
LONG = "Assembly_line_cell_number_twelve_with_a_very_long_backup_name_that_nobody_shortened_BACKUP_2026-11-02"


def edge() -> str | None:
    if sys.platform != "win32":
        return None
    places = [Path(os.environ.get(v, "C:/")) / "Microsoft/Edge/Application/msedge.exe" for v in ("ProgramFiles(x86)", "ProgramFiles")]
    return next((str(p) for p in places if p.is_file()), None)


class NoShell:
    """window_state.Shell for the tests: what it was asked to open is kept, its dialogs answer what `answers` holds."""

    def __init__(self) -> None:
        self.answers: list = []
        self.opened: list[tuple[str, object]] = []

    def pick_folder(self):
        return self.answers.pop(0)

    def pick_files(self, _label, _patterns, _several):
        return self.answers.pop(0)

    def open(self, path) -> None:
        self.opened.append(("open", path))

    def show(self, path) -> None:
        self.opened.append(("show", path))

    def browse(self, url) -> None:
        self.opened.append(("browse", url))


def states(source: Path, robot: Path) -> dict[str, dict]:
    """name -> {state, view, tab, dialog, more}: real snapshots of a small conversion, then the extremes made from them."""
    window = WindowState(NoShell())
    out: dict[str, dict] = {"empty": {"state": window.snapshot()}}
    window.problems["source"] = "No RAPID module found (.mod, .modx, .sys, .sysx, .prg)."
    out["refused"] = {"state": window.snapshot()}
    window.set_pack(True)
    window.drop([source, robot])
    assert window.wait()
    ready = window.snapshot()
    for snapshot in (ready,):  # paths as a user's, whatever the test folder is
        _rename(snapshot, str(source.parent), r"C:\Cells")
    out["inputs"] = {"state": ready}
    for view in ("robot", "mapping", "karel", "tp", "keep", "options"):
        out[f"input {view}"] = {"state": ready, "view": view}
    lines = ["Evaluation copy: production use needs a commercial licence", "RAPID files 'pick_and_place': 1 task(s)",
             "  pick_and_place.mod: 2 routines", "  MAIN: 41 lines"]  # fmt: skip
    busy = {**copy.deepcopy(ready), "ready": False, "busy": {"stage": "convert", "text": "Converting...", "lines": lines},
            "status": {"kind": "busy", "text": "The result opens here when it is done."}}  # fmt: skip
    out["converting"] = {"state": busy, "view": "result"}
    window.convert()
    assert window.wait()
    done = window.snapshot()
    _rename(done, str(source.parent), r"C:\Cells")
    for tab in ("summary", "actions", "files"):
        out[f"result {tab}"] = {"state": done, "view": "result", "tab": tab}
    changed = {**done, "outdated": True, "status": {"kind": "warn", "text": "Options changed: convert again to apply them."}}
    out["outdated"] = {"state": changed, "view": "result"}
    for message, file in (("The disk is full.", False), ("Unexpected error (RuntimeError): something nobody expected", True)):
        failure = {"what": "The conversion", "message": message, "file": file, "contact": "someone@example.com"}
        out[f"failed {file}"] = {"state": {**ready, "result": None, "failure": failure, "status": {"kind": "fail", "text": "Conversion failed."}},
                                 "view": "result"}  # fmt: skip

    big = copy.deepcopy(done)
    big["inputs"]["source"].update(name=LONG, line=f"{LONG} · 340 RAPID modules", files=True,
                                   entries=[{"name": f"{LONG}_{i}.mod", "path": rf"C:\Cells\{LONG}\RAPID\TASK{i}\{LONG}_{i}.mod"} for i in range(30)],
                                   facts=[["Read as", "ABB controller backup"], ["Robot tasks", [f"T_ROB{i}_{LONG} · 40 modules" for i in range(8)]]])  # fmt: skip
    big["inputs"]["robot"].update(name=LONG, line=f"{LONG} · 6 programs")
    big["inputs"]["mapping"].update(state="fail", line="Not usable: see why", problem=f"{LONG}.json is not usable: {'x' * 180}.")
    big["inputs"]["keep"].update(state="ok", name=LONG, line=f"{LONG} · 12 programs", entries=big["inputs"]["source"]["entries"])
    big["options_on"] = 4
    big["result"].update(
        level="not ready", headline="Not ready for production without major work.", percent="100.0 %", share=61.4, programs=12345,
        clean=10234, review=98765, blocking=17,
        path="Path to workable: solve 14 of the 17 blocking causes (3 are allowed), the fewest TODO first: " + "; ".join(
            f"cause number {i}: {i} TODO" for i in range(14)) + ". Then convert 12,345 more of the 98,765 RAPID instructions (85 % at least).",
        since="Backup changed (12 files differ) since the previous conversion: TODO 12,345 -> 98,765 in 8 tasks, 1,234 programs changed.",
        taught={"text": "1234 points kept, 567 to touch up again", "detail": "12 programs not read on the robot: see the report.", "level": "warn"},
        attention=[{"level": ("warn", "info", "good")[i % 3], "act": i < 133, "text": f"{i}. {LONG if i % 7 == 0 else ''} Set the payload of the tools on the robot"
                    " before running: mass and centre of gravity are in the report."} for i in range(200)],
        to_do=133, folder=rf"C:\Cells\{LONG}\crossarm_{LONG}",
        moves=[{"key": f"M{i}", "name": f"MoveL{LONG if i == 1 else i}", "instruction": "MoveL", "calls": f"{i} moves", "also": f"changes the point: {'Target:=Flip(ToPoint) ' * 9}",
                "converted": i == 0} for i in range(12)],
        reports=[{"id": f"f{i}", "task": f"T_ROB{i}{LONG if i == 1 else ''}"} for i in range(8)],
        files=[{**f, "group": f"T_ROB{i}{LONG if i == 1 else ''}", "name": f["name"] + (LONG if j == 1 else "")} for i in range(8)
               for j, f in enumerate(done["result"]["files"][:5])])  # fmt: skip
    for tab in ("summary", "actions", "files"):
        out[f"big {tab}"] = {"state": big, "view": "result", "tab": tab, "more": True}
    out["big menu"] = {"state": big, "view": "result", "tab": "summary", "menu": True}
    for view in ("source", "mapping", "keep"):
        out[f"big input {view}"] = {"state": big, "view": view}
    out["dialog help"] = {"state": done, "view": "result", "dialog": "help"}
    out["dialog licence"] = {"state": {**done, "licence": {**done["licence"], "note": f"Not installed: {LONG}.", "failed": True}}, "dialog": "licence"}
    text = "\n".join(f"line {i} {LONG if i % 9 == 0 else 'of the report'}" for i in range(300))
    out["dialog diagnostic"] = {"state": {**done, "dialog": {"kind": "diagnostic", "folder": "crossarm_diag_x", "files": ["a.md", "b.json"], "text": text}}}
    out["dialog anonymized"] = {"state": {**done, "dialog": {"kind": "anonymized", "file": "crossarm_anonymized.zip", "report": "r.md",
                                                             "contact": "someone@example.com", "limit": "A limit. " * 40}}}  # fmt: skip
    out["dialog log"] = {"state": {**done, "dialog": {"kind": "log", "text": text}}}
    return out


def _rename(node: object, old: str, new: str) -> None:
    items = node.items() if isinstance(node, dict) else enumerate(node) if isinstance(node, list) else ()
    for key, value in list(items):
        if isinstance(value, str):
            node[key] = value.replace(old, new)  # type: ignore[index]
        else:
            _rename(value, old, new)


# Put the page in a state, as a user would have.
SET = """
function setPage(win, texts, s) {
  const app = win.CrossArm;
  app.texts(texts);
  app.update(s.state);
  app.ui.view = s.view || 'source';
  if (s.more !== undefined) app.ui.more = s.more;
  if (['mapping', 'karel', 'tp', 'keep'].includes(app.ui.view)) app.ui.more = true;
  app.ui.menu = !!s.menu;
  if (s.dialog !== undefined) app.ui.dialog = s.dialog;
  app.show(s.tab || 'summary');
}
"""

CHECK = """
function check(win, state) {
  const doc = win.document, W = win.innerWidth, H = win.innerHeight, bad = [];
  const SCROLLS = '#inputs, #pane, .scroll, dialog > .body, .menu ul';
  const say = (what, el) => bad.push(what + ': ' + el.tagName + '.' + (el.getAttribute('class') || el.id) + ' "' + (el.textContent || '').slice(0, 50) + '"');
  const modal = doc.querySelector('dialog[open]');
  const seen = (el) => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && win.getComputedStyle(el).visibility !== 'hidden'; };
  const own = (el) => [...el.childNodes].some((n) => n.nodeType === 3 && n.data.trim());
  const e = 1.5;
  for (const el of doc.body.querySelectorAll('*')) {
    if (el.closest('svg') || ['SCRIPT', 'STYLE'].includes(el.tagName) || !seen(el)) continue;
    const r = el.getBoundingClientRect(), style = win.getComputedStyle(el);
    const scroller = el.parentElement.closest(SCROLLS);
    const box = scroller ? scroller.getBoundingClientRect() : { left: 0, right: W, top: 0, bottom: H };
    if (r.left < box.left - e || r.right > box.right + e) say('past the side', el);
    if (!scroller && (r.top < -e || r.bottom > H + e)) say('past the bottom', el);
    if (el.matches(SCROLLS)) { if (el.scrollWidth > el.clientWidth + e) say('scrolls sideways', el); continue; }
    if (el.id === 'activity' || el.matches('.bar')) continue;
    if (style.overflowX !== 'visible' && el.scrollWidth > el.clientWidth + e && !(el.matches('.one') && (el.title || el.parentElement.title))) say('cut', el);
    if (style.overflowY !== 'visible' && el.scrollHeight > el.clientHeight + e && !['HTML', 'BODY'].includes(el.tagName)) say('cut below', el);
    if (own(el) && style.overflowX === 'visible' && el.parentElement.getBoundingClientRect().right < r.right - e && !el.closest('.ticks')) say('out of its box', el);
  }
  const buttons = [...doc.querySelectorAll(modal ? 'dialog button' : 'button, input')].filter((b) => seen(b) && (modal || !b.closest('dialog')));
  const hit = (a, b) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > e && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > e;
  const apart = buttons.filter((b) => !b.closest(SCROLLS) || b.closest('#pane') && !b.closest('.scroll'));
  const menu = doc.querySelector('.menu ul');
  for (let i = 0; i < apart.length && !menu; i += 1) for (let j = i + 1; j < apart.length; j += 1) {
    const inPane = [apart[i], apart[j]].filter((b) => b.closest('#pane')).length;
    if (inPane !== 1 && hit(apart[i].getBoundingClientRect(), apart[j].getBoundingClientRect())) say('on top of ' + apart[j].textContent, apart[i]);
  }
  if (!modal) {
    const convert = [...doc.querySelectorAll('[data-k=convert]')].filter(seen);
    if (convert.length !== 1) bad.push(convert.length + ' Convert buttons in view');
    const primary = buttons.filter((b) => b.matches('.primary') && !b.disabled);
    if (primary.length > 1) bad.push('two main buttons: ' + primary.map((b) => b.textContent).join(' / '));
    // Looking at an input beside a result that is up to date asks for nothing.
    const quiet = doc.body.matches('[aria-busy=true]') || (win.CrossArm.ui.view !== 'result' && [...doc.querySelectorAll('[data-k=convert]')].some((b) => b.textContent === 'Convert again'));
    if (!primary.length && !quiet) bad.push('no main button');
    // The wide and the narrow layout count the options the same way.
    const said = state.options_on ? state.options_on + ' of 4 on' : 'none on';
    const options = doc.querySelectorAll('[data-k=more], [data-k=pill-options]');
    if (![...options].filter(seen).every((b) => b.textContent.endsWith(said)) || !options.length) bad.push('the options do not say ' + said);
    // The count on the Actions tab is the number of things to do listed there.
    const tab = doc.querySelector('[data-k=tab-actions] .chip'), listed = doc.querySelector('.todo.act');
    if (listed && listed.children.length !== Number(tab && tab.textContent)) bad.push(listed.children.length + ' things to do, the tab says ' + (tab && tab.textContent));
  }
  return bad;
}
"""


def problems(shown: dict[str, dict], sizes: list[tuple[int, int]], scale: float, folder: Path, timeout: float = 120) -> list[str]:
    """'820x560 result summary: cut: SPAN.t ...' for everything wrong, every state at every size, at a display scale."""
    page = base64.b64encode(webui.page().encode()).decode()
    html = f"""<!DOCTYPE html><meta charset="utf-8"><body><pre id="out">not run</pre><script>
{SET}{CHECK}
const PAGE = new TextDecoder().decode(Uint8Array.from(atob('{page}'), (c) => c.charCodeAt(0)));
const STATES = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob('{base64.b64encode(json.dumps(shown).encode()).decode()}'), (c) => c.charCodeAt(0))));
const TEXTS = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob('{base64.b64encode(json.dumps(webui.texts()).encode()).decode()}'), (c) => c.charCodeAt(0))));
const found = [];
let left = 0, checked = 0;
for (const [w, h] of {json.dumps(sizes)}) {{
  left += 1;
  const frame = document.createElement('iframe');
  frame.style.cssText = `width:${{w}}px;height:${{h}}px;border:0;display:block`;
  frame.onload = () => {{
    for (const [name, s] of Object.entries(STATES)) {{
      try {{
        setPage(frame.contentWindow, TEXTS, s);
        for (const p of check(frame.contentWindow, s.state)) found.push(`${{w}}x${{h}} ${{name}}: ${{p}}`);
        checked += 1;
      }} catch (error) {{ found.push(`${{w}}x${{h}} ${{name}}: ${{error.stack}}`); }}
    }}
    left -= 1;
    if (!left) document.getElementById('out').textContent = 'checked ' + checked + '\\n' + JSON.stringify(found);
  }};
  frame.srcdoc = PAGE;
  document.body.append(frame);
}}
</script></body>"""
    file = folder / f"window_{scale}.html"
    file.write_text(html, encoding="utf-8")
    run = subprocess.run([edge(), "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={folder / f'edge_{scale}'}",
                          "--window-size=2600,1500", f"--force-device-scale-factor={scale}", "--virtual-time-budget=20000", "--dump-dom",
                          file.as_uri()], capture_output=True, timeout=timeout, check=False)  # fmt: skip
    dom = run.stdout.decode("utf-8", "replace")
    out = re.search(r'<pre id="out">(.*?)</pre>', dom, re.DOTALL)
    assert out and out[1].startswith("checked "), (out[1] if out else run.stderr.decode("utf-8", "replace"))[:2000]
    count, _, text = out[1].partition("\n")
    assert int(count.split()[1]) == len(shown) * len(sizes) or json.loads(_unescape(text)), count
    return json.loads(_unescape(text))


def _unescape(text: str) -> str:
    return text.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


def capture(shown: dict, size: tuple[int, int], target: Path, folder: Path, scale: float = 1) -> None:
    """A picture of the page in one state, at a size."""
    script = f"{SET}\nsetPage(window, {json.dumps(webui.texts())}, {json.dumps(shown)}); document.activeElement.blur();"
    file = folder / "capture.html"
    file.write_text(webui.page(script), encoding="utf-8")
    subprocess.run([edge(), "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars", f"--user-data-dir={folder / 'edge_shot'}",
                    f"--window-size={size[0]},{size[1]}", f"--force-device-scale-factor={scale}", "--virtual-time-budget=1500",
                    f"--screenshot={target}", file.as_uri()], capture_output=True, timeout=60, check=True)  # fmt: skip
