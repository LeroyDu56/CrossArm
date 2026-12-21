// SPDX-FileCopyrightText: 2026 Enzo LEROY
// SPDX-License-Identifier: BUSL-1.1
//
// The window's page: shows the state window_state.py sends (update) and asks for its actions by name (send).
// Text from a backup (file, task, routine names, log lines) only ever becomes a text node: h() has no way to take HTML.
'use strict';

window.CrossArm = (() => {
  const SVG = 'http://www.w3.org/2000/svg';
  const ICONS = {  // 24 x 24, drawn as strokes
    folder: 'M3 6h6l2 2h10v11H3z M3 10h18',
    robot: 'M5 9h14v8H5z M9 13h.01 M15 13h.01 M12 9V5 M10 5h4 M8 17v3 M16 17v3',
    tag: 'M3 12V4h8l10 10-8 8z M7.5 8.5h.01',
    braces: 'M9 4c-3 0-3 2-3 4s0 4-3 4c3 0 3 2 3 4s0 4 3 4 M15 4c3 0 3 2 3 4s0 4 3 4c-3 0-3 2-3 4s0 4-3 4',
    file: 'M6 3h8l4 4v14H6z M14 3v4h4',
    chip: 'M7 7h10v10H7z M10 3v4 M14 3v4 M10 17v4 M14 17v4 M3 10h4 M3 14h4 M17 10h4 M17 14h4',
    target: 'M12 5a7 7 0 1 0 0 14 7 7 0 0 0 0-14z M12 2v5 M12 17v5 M2 12h5 M17 12h5',
    result: 'M4 20V4 M4 20h16 M8 16v-5 M12 16V8 M16 16v-8',
    list: 'M8 6h13 M8 12h13 M8 18h13 M3.5 6h.01 M3.5 12h.01 M3.5 18h.01',
    pulse: 'M3 12h4l3-7 4 14 3-7h4',
    up: 'M12 20V8 M6 13l6-6 6 6 M4 3h16',
    right: 'M9 5l7 7-7 7', down: 'M5 9l7 7 7-7', arrow: 'M4 12h15 M13 6l6 6-6 6',
    check: 'M4 12.5l5 5L20 6.5', dash: 'M6 12h12', cross: 'M6 6l12 12 M18 6L6 18',
    help: 'M9 9a3 3 0 1 1 4.5 2.6c-1 .6-1.5 1.2-1.5 2.4 M12 18h.01',
    sliders: 'M4 7h9 M17 7h3 M4 17h3 M11 17h9 M15 5v4 M9 15v4',
  };
  const INPUTS = {
    source: {
      icon: 'folder', row: 'ABB program', title: 'ABB program to convert', chip: ['required', 'req'],
      lead: 'A controller backup (folder or .zip) or RAPID modules.',
      picks: [['source_folder', 'Backup folder…', 'folder'], ['source_zip', 'Backup .zip…', 'file'], ['source_files', 'RAPID files…', 'file']],
    },
    robot: {
      icon: 'robot', row: 'FANUC robot', title: 'FANUC robot it will run on', chip: ['recommended', ''],
      lead: 'Optional, recommended. Its backup (.LS programs) tells CrossArm which tool frames, registers and I/O are already used on the robot, so the converted programs leave them alone.',
      picks: [['robot_folder', 'FANUC backup folder…', 'folder']],
    },
    mapping: {
      icon: 'tag', row: 'Your numbering', title: 'Your numbering', chip: ['not set', ''],
      lead: 'Optional. The crossarm_mapping.json written by a previous conversion, edited with your cell’s numbers. Without it, numbers are allocated automatically.',
      picks: [['mapping_file', 'Mapping file…', 'file']],
    },
    karel: {
      icon: 'braces', row: 'KAREL programs', title: 'KAREL programs', chip: ['', ''],
      lead: 'Optional, for a robot with the KAREL option (R632). What TP cannot do (poses computed at run time, text files) is done by CrossArm’s KAREL programs, written in a KAREL folder and compiled by FANUC ktrans when ROBOGUIDE is installed.',
      picks: [],
    },
    tp: {
      icon: 'chip', row: 'Binary .TP programs', title: 'Binary .TP programs', chip: ['not set', ''],
      lead: 'Optional, for a robot without the ASCII Upload option. FANUC MakeTP (installed with ROBOGUIDE) also writes the programs as .TP, to load from a USB stick. Choose the ROBOGUIDE robot they are made on.',
      picks: [['tp_folder', 'ROBOGUIDE robot folder…', 'folder'], ['tp_ini', 'robot.ini…', 'file']],
    },
    keep: {
      icon: 'target', row: 'Positions touched up', title: 'Positions touched up', chip: ['not set', ''],
      lead: 'Optional, when converting again. Give both: the robot’s programs as they are now (.LS or .TP, folder or .zip), and the CrossArm output they were converted into. The points touched up on the robot are kept where the ABB point did not change.',
      picks: [['keep_folder', 'Robot programs…', 'folder'], ['keep_files', 'Files or .zip…', 'file'], ['keep_output', 'Earlier output…', 'folder']],
    },
  };
  const OPTIONS = ['mapping', 'karel', 'tp', 'keep'];
  const LEVELS = { ready: 'ready', workable: 'workable', 'not ready': 'not', empty: 'empty' };

  let S = null;  // the last state sent
  let about = { help: [], licence: '' };  // texts that never change
  const ui = { view: 'source', tab: 'summary', more: false, seen: -1, dialog: '', menu: false, licenceNote: '', over: 0 };
  const $ = (id) => document.getElementById(id);

  // -- building blocks ---------------------------------------------------------------------------------------------

  function icon(name) {
    const svg = document.createElementNS(SVG, 'svg');
    svg.setAttribute('class', 'i');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('aria-hidden', 'true');
    const path = document.createElementNS(SVG, 'path');
    path.setAttribute('d', ICONS[name]);
    svg.append(path);
    return svg;
  }

  // h('p.small', {title: 'x', onclick: f}, 'text', node, [nodes], null)
  function h(tag, props, ...children) {
    const [name, ...classes] = tag.split('.');
    const node = document.createElement(name);
    if (classes.length) node.className = classes.join(' ');
    for (const [key, value] of Object.entries(props || {})) {
      if (value === undefined || value === false || value === null) continue;
      if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value === true ? '' : String(value));
    }
    node.append(...children.flat(3).filter((c) => c !== null && c !== undefined && c !== false && c !== ''));
    return node;
  }
  // `k` names a control, so that the focus stays on it when its pane is drawn again.
  const button = (label, onclick, { kind = '', image = '', k = label, off = false, ...more } = {}) =>
    h('button.btn' + kind, { type: 'button', onclick, disabled: off, 'data-k': k, ...more }, image && icon(image), label);
  const link = (label, onclick, off = false) => h('button.link', { type: 'button', onclick, disabled: off, 'data-k': label }, label);
  const chip = (label, kind = '') => h('span.chip' + (kind && '.' + kind), null, label);
  const toggle = (label, on, action, k) =>
    h('button.sw', { type: 'button', role: 'switch', 'aria-checked': String(on), 'aria-label': label, disabled: !!S.busy, 'data-k': k, onclick: () => send(action, !on) });

  // Draw a part again only when what it shows changed: the focus, the scroll and a text selection stay otherwise.
  const drawn = {};
  function draw(id, shows, build) {
    const key = JSON.stringify(shows);
    if (drawn[id] === key) return;
    const box = $(id);
    const focused = box.contains(document.activeElement) ? document.activeElement.dataset.k : null;
    const same = id !== 'pane' || (drawn[id] && JSON.parse(drawn[id])[0] === shows[0]);
    const top = same ? box.scrollTop : 0;
    drawn[id] = key;
    box.replaceChildren(...[build()].flat(3).filter(Boolean));
    box.scrollTop = top;
    if (focused) {
      const again = [...box.querySelectorAll('[data-k]')].find((n) => n.dataset.k === focused && !n.disabled);
      if (again) again.focus({ preventScroll: true });
    }
  }

  // -- talking to Python -------------------------------------------------------------------------------------------

  const sent = [];
  function send(name, ...args) {
    const call = { id: sent.length + 1, name, args };
    sent.push(call);
    if (window.pywebview && window.pywebview.state) window.pywebview.state.call = call;
  }

  function update(state) {
    const first = !S;
    S = state;
    const moved = S.view[1] !== ui.seen;
    if (moved) {
      ui.seen = S.view[1];
      go(S.view[0] === 'failure' ? 'result' : S.view[0], false);
      ui.tab = 'summary';
    }
    if (S.licence.note !== ui.licenceNote) {
      ui.licenceNote = S.licence.note;
      if (S.licence.note) ui.dialog = 'licence';
    }
    render();
    if ((moved || first) && !$('dialog').open) focusNext();
    if (S.busy === null && ui.await) { ui.await = false; focusNext(); }
    if (S.busy && ['source', 'drop', 'convert'].includes(S.busy.stage)) ui.await = true;
  }

  function go(view, tell = true) {
    ui.view = view;
    ui.menu = false;
    if (OPTIONS.includes(view)) ui.more = true;
    send('at', view);
    if (tell) render();
  }

  // The one next thing to do has the focus: Enter does it.
  function focusNext() {
    const next = [...document.querySelectorAll('.btn.primary')].find((b) => !b.disabled && b.offsetParent);
    if (next) next.focus({ preventScroll: true });
  }

  // -- the parts of the window ---------------------------------------------------------------------------------------

  const converting = () => S.busy && S.busy.stage === 'convert';
  const showsResult = () => ui.view === 'result' && (converting() || S.failure || S.result);
  const convertLabel = () => {
    if (S.busy) return { convert: 'Converting…', diagnose: 'Writing…', anonymize: 'Writing…' }[S.busy.stage] || 'Reading…';
    return S.result ? 'Convert again' : 'Convert';
  };
  // One dark button at a time: Convert until there is a result to read, again once an option changed.
  const convertIsNext = () => S.ready && !(S.result && !S.outdated);

  function render() {
    if (!S) return;
    if (ui.view === 'result' && !showsResult()) ui.view = 'source';
    const narrow = window.matchMedia('(max-width: 879px)').matches;
    if (ui.view === 'options' && !narrow) { ui.view = 'source'; ui.more = true; }
    $('activity').hidden = !S.busy;
    document.body.setAttribute('aria-busy', String(!!S.busy));
    draw('top', [S.version, S.licence.licensed], top);
    draw('inputs', [S.inputs, S.busy, S.karel, S.options_on, S.result && S.result.level, S.failure, ui.view, ui.more], inputs);
    draw('act', [S.pack, S.busy && S.busy.stage, S.ready, S.status, !!S.result, S.outdated], act);
    draw('strip', [S.inputs, S.busy && S.busy.stage, S.ready, S.options_on, S.pack, S.result && S.result.level, S.failure, S.outdated, ui.view], strip);
    const shown = showsResult() ? (S.busy ? 'busy' : S.failure ? 'failure' : ui.tab) : ui.view;
    draw('tabs', [shown, ui.menu, S.outdated, S.result && !S.busy && S.result.id], () => (['summary', 'actions', 'files'].includes(shown) ? tabs() : []));
    draw('pane', [shown, S.inputs, S.busy, S.failure, S.result && S.result.id, S.plan, S.karel, S.pack, S.outdated], () => {
      const views = { summary, actions, files, failure, busy: working, options: optionsView };
      return h('div.wrap', null, (views[shown] || (() => inspector(shown)))());
    });
    dialog();
  }

  function top() {
    return [
      h('span.mark', null, icon('arrow')), h('span.name', null, 'CrossArm'), h('span.sub', null, 'ABB RAPID → FANUC TP'),
      h('div.end', null,
        h('span', null, 'v' + S.version),
        h('button' + (S.licence.licensed ? '' : '.eval'), { type: 'button', 'data-k': 'licence', onclick: () => openDialog('licence') }, S.licence.licensed ? 'Licensed' : 'Evaluation copy'),
        h('button', { type: 'button', 'data-k': 'help', onclick: () => openDialog('help') }, icon('help'), 'How it works', h('kbd', null, 'F1'))),
    ];
  }

  function stateChip(key) {
    const state = S.inputs[key].state;
    if (state === 'ok') return chip([icon('check'), 'set'], 'set');
    if (state === 'busy') return chip('reading…');
    if (state === 'fail') return chip('check', 'check');
    return chip(...INPUTS[key].chip);
  }

  function row(key, sub) {
    const about_ = INPUTS[key];
    const line = S.inputs[key].line;
    return h('div.row' + (sub ? '.sub' : '') + (ui.view === key ? '.sel' : ''), null,
      h('button.go', { type: 'button', 'data-k': 'row-' + key, 'aria-current': ui.view === key ? 'true' : null, onclick: () => go(key) },
        icon(about_.icon), h('span.t.one', null, about_.row), key === 'karel' ? h('span') : stateChip(key), h('span.l.one', { title: line }, line)),
      key === 'karel' && toggle('KAREL programs', S.karel, 'set_karel', 'sw-karel'));
  }

  function resultChip() {
    if (converting()) return chip('running');
    if (S.failure) return chip('failed', 'check');
    return chip(S.result.level, LEVELS[S.result.level]);
  }

  function inputs() {
    const result = (converting() || S.failure || S.result) && h('div.after', null,
      h('div.row' + (ui.view === 'result' ? '.sel' : ''), null,
        h('button.go', { type: 'button', 'data-k': 'row-result', 'aria-current': ui.view === 'result' ? 'true' : null, onclick: () => go('result') },
          icon('result'), h('span.t', null, 'Result'), resultChip(),
          h('span.l.one', null, converting() ? 'Converting…' : S.failure ? 'See what happened' : `${count(S.result.programs)} program${S.result.programs === 1 ? '' : 's'} · ${count(S.result.review)} to review`))));
    return [
      h('h2', null, 'Cell inputs'), row('source'), row('robot'),
      h('button.group', { type: 'button', 'aria-expanded': String(ui.more), 'data-k': 'more', onclick: () => { ui.more = !ui.more; render(); } },
        icon('right'), 'More options', S.options_on ? chip(`${S.options_on} of 4 on`, 'set') : chip('none on')),
      ui.more && OPTIONS.map((key) => row(key, true)),
      result,
    ];
  }

  const pack = () => h('div.pack', null, toggle('Commissioning pack: a PACK folder for the USB stick', S.pack, 'set_pack', 'sw-pack'), 'Commissioning pack', h('span.muted.small', null, '(PACK folder)'));
  const convertButton = (kind) => button(convertLabel(), () => send('convert'), { kind: kind + (convertIsNext() || !S.ready ? '.primary' : ''), k: 'convert', off: !S.ready });

  function act() {
    const status = S.status;
    return [pack(), convertButton('.big'),
      h('div.state' + ({ ok: '.ok', warn: '.amber', fail: '.fail' }[status.kind] || ''), { role: 'status' }, status.text, status.kind === 'ready' && [' ', h('kbd', null, 'Ctrl+Enter')])];
  }

  function strip() {
    const pill = (key, label, state, image) => h('button.pill' + (state ? '.' + state : '') + (ui.view === key ? '.sel' : '') + (INPUTS[key] ? '' : '.keep'),
      { type: 'button', title: label, 'data-k': 'pill-' + key, onclick: () => go(key) }, image && icon(image), h('span.one', null, label));
    const input = (key) => {
      const { state, name } = S.inputs[key];
      return pill(key, state === 'ok' ? name : INPUTS[key].row, { ok: 'set', fail: 'check' }[state] || (key === 'source' ? 'req' : ''), state === 'ok' ? 'check' : '');
    };
    const inOptions = OPTIONS.includes(ui.view) || ui.view === 'options';
    const options = pill('options', S.options_on ? `Options: ${S.options_on} of 4 on` : 'Options: none on', S.options_on ? 'set' : '', 'sliders');
    options.classList.toggle('sel', inOptions);
    return [input('source'), input('robot'), options,
      (converting() || S.failure || S.result) && pill('result', 'Result', S.failure ? 'check' : ''), convertButton('')];
  }

  // -- the panel of an input ------------------------------------------------------------------------------------------

  function inspector(key) {
    const input = S.inputs[key];
    const about_ = INPUTS[key];
    const busy = !!S.busy;
    if (key === 'source' && ['none', 'fail'].includes(input.state)) return empty(input);
    const nothing = input.state === 'none' || input.state === 'fail';
    const picks = about_.picks.map(([what, label, image], i) => button(label, () => send('pick', what), {
      image, k: what, off: busy, kind: nothing && i === 0 && !S.ready && !busy ? '.primary' : '',
    }));
    const removable = ['source', 'keep'].includes(key) && input.entries.length > 1;
    const card = [];
    if (key === 'karel') {
      card.push(h('div.head', null, toggle('Use KAREL programs', S.karel, 'set_karel', 'karel'), h('b', null, 'Use KAREL programs')), h('p.lead', null, input.text));
    } else if (input.state === 'busy') {
      card.push(h('div.head', null, h('b', null, input.name || about_.row), chip('reading…')), h('div.bar.run'));
    } else if (input.state === 'ok') {
      card.push(h('div.head', null, h('b.copy', null, input.name), chip([icon('check'), 'read'], 'set')));
    }
    if (input.facts.length && input.state !== 'busy') {
      card.push(h('dl.kv', null, input.facts.map(([label, value]) => [
        h('dt', null, label), h('dd', null, Array.isArray(value) ? h('div.chips', null, value.map((v) => chip(v, 'mono'))) : value)])));
    } else if (input.text && key !== 'karel') card.push(h('p.lead', null, input.text));
    if (input.entries.length && input.state !== 'busy') {
      card.push(h('ul.entries.scroll', { tabindex: input.entries.length > 5 ? 0 : null, 'aria-label': 'Files' }, input.entries.map((entry, i) => h('li', null,
        h('span.path.copy', null, entry.path),
        removable && h('button', { type: 'button', title: `Remove ${entry.name}`, 'aria-label': `Remove ${entry.name}`, disabled: busy, 'data-k': 'remove' + i, onclick: () => send('remove', key, i) }, icon('cross'))))));
    }
    if (key !== 'karel') {
      card.push(h('div.buttons', null,
        !nothing && h('span.muted.small', null, key === 'keep' ? 'Add:' : 'Change:'),
        picks,
        !nothing && input.files && button('Add files…', () => send('pick', 'source_more'), { image: 'file', k: 'more-files', off: busy }),
        !nothing && button('Clear', () => send('clear', key), { kind: '.quiet', k: 'clear', off: busy })));
    }
    return [
      h('h1', null, icon(about_.icon), about_.title), h('p.lead', null, about_.lead),
      input.problem && h('div.card.note.bad', { role: 'alert' }, h('div.copy', null, input.problem)),
      h('div.card', null, card),
      key === 'source' && S.ready && S.inputs.robot.state === 'none' && h('div.card.note', null,
        h('div', null, 'Recommended: give the FANUC robot’s backup too, so that the numbers it already uses stay free.'),
        button('FANUC backup folder…', () => send('pick', 'robot_folder'), { image: 'robot', k: 'tip-robot', off: busy })),
      S.plan.length > 0 && !busy && plan(),
      key === 'source' && !busy && h('p.foot', null, 'To help improve CrossArm: ', link('Create diagnostic report…', () => send('create_diagnostic'), !S.ready), ' (counts only, nothing is sent).'),
    ];
  }

  function plan() {
    return h('div.card', null, h('h2', null, 'What Convert will do'), h('ul.plan', null, S.plan.map((step) =>
      h('li' + (step.on ? '' : '.muted'), null, h('span' + (step.on ? '.ok' : ''), null, icon(step.on ? 'check' : 'dash')), h('span', null, step.text)))));
  }

  function empty(input) {
    const get = [
      ['.LS programs', 'One FANUC program per RAPID routine, for ROBOGUIDE or the controller.'],
      ['Conversion report', 'What was converted, what needs review, the frames and I/O to set up.'],
      ['SETUP_FRAMES.LS', 'Sets the tool and user frames on the robot: run it once.'],
      ['crossarm_mapping.json', 'The numbers the programs use. Edit it, convert again.'],
    ];
    return [
      h('h1', null, 'Convert an ABB cell to FANUC TP'), h('p.lead', null, 'Choose the ABB program: CrossArm says what it finds in it, nothing is converted yet.'),
      input.problem && h('div.card.note.bad', { role: 'alert' }, h('div.copy', null, input.problem)),
      h('div.zone', null, icon('up'), h('b', null, 'Drop the ABB backup here'), h('span.muted', null, 'folder, .zip or RAPID modules (.mod, .modx, .sys)'),
        h('div.buttons', null, INPUTS.source.picks.map(([what, label, image], i) =>
          button(label, () => send('pick', what), { image, k: what, off: !!S.busy, kind: i ? '' : '.primary', title: i ? null : 'Ctrl+O' })))),
      h('div.get', null, get.map(([title, text]) => h('div', null, h('b', null, title), h('span', null, text)))),
      h('p.foot', null, 'Written next to your backup, in a new crossarm_<name> folder. Nothing is sent anywhere. ',
        h('span.amber', null, 'The programs are a starting point for commissioning: check every TODO and touch up the points before running a robot.')),
    ];
  }

  function optionsView() {
    return [h('h1', null, icon('sliders'), 'Options'), h('p.lead', null, 'All optional: without them, CrossArm converts with automatic numbers and writes .LS programs.'),
      h('div.card', null, pack()), h('div.card.files', null, OPTIONS.map((key) => row(key)))];
  }

  // -- converting, result, failure --------------------------------------------------------------------------------------

  function working() {
    const slow = S.inputs.tp.state === 'ok';
    return [h('h1', null, `Converting ${S.inputs.source.name}`),
      h('p.lead', null, slow ? 'FANUC MakeTP takes about 20 s a program to write the .TP files.' : 'A few seconds for most backups, up to a minute for a large one.'),
      h('div.bar.run', { role: 'progressbar', 'aria-label': 'Converting' }),
      h('pre.lines', { 'aria-hidden': 'true' }, S.busy.lines.join('\n'))];
  }

  function failure() {
    const failed = S.failure;
    return [h('div.card.verdict.v-not', { role: 'alert' }, h('div', null, h('span.pill', null, 'Failed'), h('h1', null, `${failed.what} failed.`), h('p.copy.any', null, failed.message))),
      h('div.card', null, h('h2', null, 'What to do'),
        h('p', null, failed.file ? 'This is a fault in CrossArm, not in your backup. The details are saved in crossarm_error.txt: please send that file to ' + failed.contact + '. Your input files were not changed.'
          : 'Check the input it names on the left, then convert again. Your input files were not changed.'),
        h('div.buttons', null, failed.file && button('Show the error file', () => send('open', 'error'), { image: 'file' }),
          button('Show the log', () => send('show_log'), { image: 'list' }), S.result && button('Back to the result', () => send('dismiss_failure'))))];
  }

  function tabs() {
    const result = S.result;
    const names = [['summary', 'Summary'], ['actions', 'Actions'], ['files', 'Files']];
    const pick = (name) => { ui.tab = name; ui.menu = false; render(); };
    const keys = (event) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
      if (!step) return;
      const at = names.findIndex(([name]) => name === ui.tab);
      pick(names[(at + step + names.length) % names.length][0]);
      document.querySelector('#tabs [aria-selected=true]').focus();
    };
    const kind = S.outdated ? '' : '.primary';
    const several = result.reports.length > 1;
    const report = several
      ? h('div.menu', null,
        button(['Open report', icon('down')], () => { ui.menu = !ui.menu; render(); }, { kind, image: 'file', k: 'report', 'aria-expanded': String(ui.menu) }),
        ui.menu && h('ul', null, result.reports.map((r) => h('li', null, h('button', { type: 'button', 'data-k': 'report-' + r.id, onclick: () => { ui.menu = false; send('open', r.id); render(); } }, r.task)))))
      : button('Open report', () => send('open', result.reports[0].id), { kind, image: 'file', k: 'report', off: !result.reports.length });
    return h('div.wrap', null,
      h('div', { role: 'tablist', 'aria-label': 'Result', onkeydown: keys }, names.map(([name, label]) => h('button', {
        type: 'button', role: 'tab', 'aria-selected': String(ui.tab === name), tabindex: ui.tab === name ? 0 : -1, 'data-k': 'tab-' + name, onclick: () => pick(name) },
      label, name === 'actions' && result.to_do > 0 && chip(String(result.to_do))))),
      h('div.buttons', null, report, button('Open folder', () => send('open', 'folder'), { image: 'folder', k: 'folder' })));
  }

  const outdated = () => S.outdated && h('div.card.note.warn', null, h('div', null, 'Options changed since this conversion: convert again to apply them.'));

  const count = (value) => value.toLocaleString('en-US');

  function mark(item, number) {
    return h('span.m.' + item.level, null, number || (item.level === 'good' ? icon('check') : item.level === 'warn' ? '!' : 'i'));
  }

  function summary() {
    const r = S.result;
    const level = LEVELS[r.level];
    const next = r.attention.filter((item) => item.act);
    const fill = h('i');
    fill.style.width = `${Math.max(0, Math.min(100, r.share))}%`;
    const limit = h('u');
    limit.style.left = `${r.needed}%`;
    const from = h('span', null, `workable from ${r.needed} %`);
    from.style.right = `${100 - r.needed}%`;
    const tile = (value, label, kind) => h('div', null, h('b' + (kind ? '.' + kind : ''), null, count(value)), h('span', null, label));
    return [
      outdated(),
      h('div.card.verdict.v-' + level, null,
        h('div', null, h('span.pill', null, r.level === 'empty' ? 'nothing converted' : r.level), h('h1', null, r.headline),
          r.path && h('p', null, r.path), h('p.muted.small', null, r.rule)),
        r.percent !== null && h('div.pct', null, h('b', null, r.percent), h('span.muted', null, 'converted'))),
      r.percent !== null && [h('div.bar.v-' + level, null, fill, limit), h('div.ticks', null, h('span', null, '0 %'), from, h('span', null, '100 %'))],
      h('div.tiles', null, tile(r.programs, r.programs === 1 ? 'program' : 'programs'), tile(r.clean, 'ready as is', 'ok'),
        tile(r.review, 'items to review', r.review ? 'amber' : 'ok'), tile(r.blocking, 'blocking causes', r.blocking ? 'fail' : 'ok')),
      (r.taught || r.since) && h('div.card', null,
        r.taught && h('p', null, h('b.' + (r.taught.level === 'warn' ? 'amber' : 'ok'), null, `Positions touched up: ${r.taught.text}`), r.taught.detail && ` (${r.taught.detail.replace(/\.$/, '')}).`),
        r.since && h('p', null, r.since)),
      h('div.card', null,
        h('div.titled', null, h('h2', null, next.length > 3 ? 'Next 3 things to do' : next.length ? 'What to do next' : 'Nothing left to do here'),
          next.length > 3 && link(`All ${next.length} in Actions`, () => { ui.tab = 'actions'; render(); })),
        next.length ? h('ul.todo', null, next.slice(0, 3).map((item, i) => h('li', null, mark(item, String(i + 1)), h('div', null, item.text))))
          : h('p', null, 'Load the programs in ROBOGUIDE and touch up the points before running a robot.')),
      h('p.foot', null, 'Saved in ', h('b.copy', null, r.folder), r.pack && `. Its ${r.pack} folder is the commissioning pack: copy it to a USB stick, its README.txt gives the loading order`, '.'),
    ];
  }

  function actions() {
    const r = S.result;
    const ticks = new Map();
    const moves = r.moves.length > 0 && h('div.card', null, h('h2', null, 'Moves inside routines'),
      h('p.muted.small', null, 'These routines of the backup make one move with the point, speed, zone and tool they are given, but also do something else. Converted as the plain move, that part is left out: the robot goes to the point as written. Tick a routine only if that is right for the new cell.'),
      r.moves.map((m) => {
        const box = h('input', { type: 'checkbox', checked: m.converted, disabled: !!S.busy, 'data-k': 'move-' + m.key });
        ticks.set(m.key, box);
        return h('label.move', null, box, h('span', null, h('b', null, `${m.name} → ${m.instruction}`), ` (${m.calls})`), h('span.muted.small', null, `Also: ${m.also}`));
      }),
      h('div.buttons', null, button('Convert again with these choices', () => send('convert_moves', Object.fromEntries([...ticks].map(([key, box]) => [key, box.checked]))), { k: 'moves', off: !!S.busy })));
    const list = (title, items, kind = '') => items.length > 0 && h('div.card', null, h('h2', null, title),
      h('ul.todo' + kind, null, items.map((item) => h('li', null, mark(item), h('div', null, item.text)))));
    return [outdated(), list('To do', r.attention.filter((item) => item.act), '.act'), moves, list('Good to know', r.attention.filter((item) => !item.act)), 
      h('p.foot', null, 'Every TODO, program by program, and the commissioning checklist are in the report.')];
  }

  function files() {
    const r = S.result;
    const line = (image, name, text, label, onclick, k) =>
      h('div.f', null, icon(image), h('div', null, h('b', null, name), h('span.muted.small', null, text)), button(label, onclick, { k, off: !!S.busy }));
    const rows = [];
    let group = '';
    for (const f of r.files) {
      if (f.group !== group) {
        group = f.group;
        rows.push(h('h2', null, group || 'All tasks'));
      }
      rows.push(line(f.icon, f.name, f.about, f.action === 'open' ? 'Open' : 'Show in folder', () => send('open', f.id), f.id));
    }
    if (group) rows.push(h('h2', null, 'All tasks'));
    return [
      h('div.card.files', null, rows,
        line('list', 'crossarm_log.txt', 'what the conversion did, line by line', 'Show', () => send('show_log'), 'log'),
        line('pulse', 'Diagnostic report', 'to help improve CrossArm: counts only, nothing is sent', 'Create…', () => send('create_diagnostic'), 'diagnostic')),
      h('p.foot', null, 'All in ', h('b.copy', null, r.folder), ', next to the input.')];
  }

  // -- dialogs ------------------------------------------------------------------------------------------------------

  function openDialog(name) {
    ui.dialog = name;
    render();
  }

  const DIALOGS = {
    help: () => ({ title: 'How CrossArm works', body: about.help.map(([title, text]) => [h('h2', null, title), paragraphs(text)]) }),
    licence: () => ({
      title: 'Licence', slim: true,
      body: [h('p', null, h('b' + (S.licence.licensed ? '.ok' : ''), null, S.licence.status)),
        S.licence.note && h('p' + (S.licence.failed ? '.fail' : '.ok'), { role: 'alert' }, S.licence.note),
        S.licence.licensed ? h('p.muted.copy', null, `Licence file: ${S.licence.path}`) : h('p.muted.copy', null, about.licence)],
      buttons: [button('Install a licence file…', () => send('pick', 'licence_file'), { image: 'file' })],
    }),
    log: () => ({ title: 'Conversion log', body: [h('pre.copy', null, S.dialog.text)] }),
    diagnostic: () => ({
      title: 'Diagnostic report',
      body: [h('p.muted', null, `Written in ${S.dialog.folder}, next to your input: ${S.dialog.files[0]} (below, exactly as written) and ${S.dialog.files[1]}. Counts only: no name, comment, text, position or path of your backup. Nothing has been sent. To help improve CrossArm, open a GitHub issue and attach both files.`),
        h('pre.copy', null, S.dialog.text)],
      buttons: [button('Open a GitHub issue', () => send('report_issue'), { kind: '.primary' }), button('Open folder', () => send('open', 'diagnostic'), { image: 'folder' }),
        button('Anonymized copy…', () => { closeDialog(); send('create_anonymized'); }, {})],
    }),
    anonymized: () => ({
      title: 'Anonymized copy written', slim: true,
      body: [h('p', null, `${S.dialog.file} is next to your input. It converts as your backup does; every name, text and comment is replaced (${S.dialog.report} in the zip says what changed, as counts).`),
        h('p', null, `Nothing has been sent. To share it without publishing it, e-mail it to ${S.dialog.contact}.`), h('p.muted', null, S.dialog.limit)],
      buttons: [button('Show the file', () => send('open', 'anonymized'), { image: 'folder', kind: '.primary' })],
    }),
  };

  function paragraphs(text) {  // lines starting with "  - " are a list
    const out = [];
    for (const line of text.split('\n')) {
      if (!line.startsWith('  - ')) out.push(h('p', null, line));
      else {
        if (!out.length || out[out.length - 1].tagName !== 'UL') out.push(h('ul'));
        out[out.length - 1].append(h('li', null, line.slice(4)));
      }
    }
    return out;
  }

  function dialog() {
    const box = $('dialog');
    if (S.dialog) ui.dialog = S.dialog.kind;
    else if (['log', 'diagnostic', 'anonymized'].includes(ui.dialog)) ui.dialog = '';
    if (!ui.dialog) {
      if (box.open) box.close();
      drawn.dialog = null;
      return;
    }
    const top_ = box.querySelector('.body');
    const scroll = top_ && drawn.dialog && JSON.parse(drawn.dialog)[0] === ui.dialog ? top_.scrollTop : 0;
    draw('dialog', [ui.dialog, S.dialog, S.licence], () => {
      const { title, body, buttons = [], slim } = DIALOGS[ui.dialog]();
      box.className = slim ? 'slim' : '';
      box.setAttribute('aria-label', title);
      return [h('h1', null, title), h('div.body', { tabindex: 0 }, body), h('div.buttons', null, buttons, button('Close', closeDialog, { kind: '.last', k: 'close' }))];
    });
    if (!box.open) {
      box.showModal();
      (box.querySelector('.btn.primary') || box.querySelector('.last')).focus();
    }
    box.querySelector('.body').scrollTop = scroll;
  }

  function closeDialog() {
    const fromPython = !!S.dialog;
    ui.dialog = '';
    S.dialog = null;
    render();
    if (fromPython) send('close_dialog');
  }

  // -- events ----------------------------------------------------------------------------------------------------------

  $('dialog').addEventListener('cancel', (event) => { event.preventDefault(); closeDialog(); });
  $('dialog').addEventListener('click', (event) => { if (event.target === $('dialog')) closeDialog(); });
  window.addEventListener('resize', render);
  window.addEventListener('click', (event) => { if (ui.menu && !event.target.closest('.menu')) { ui.menu = false; render(); } });
  window.addEventListener('keydown', (event) => {
    if (!S) return;
    if (event.key === 'F1') { event.preventDefault(); openDialog('help'); return; }
    if ($('dialog').open) return;
    if (event.key === 'Escape' && ui.menu) { ui.menu = false; render(); }
    if (event.ctrlKey && event.key.toLowerCase() === 'o') { event.preventDefault(); if (!S.busy) send('pick', 'source_folder'); }
    if (event.ctrlKey && event.key === 'Enter') { event.preventDefault(); if (S.ready) send('convert'); }
  });

  // Files dropped: the page never sees their paths. The files themselves go to webui.py, which reads the paths.
  const holdsFiles = (event) => event.dataTransfer && [...event.dataTransfer.types].includes('Files');
  function over(shown) {
    const box = $('drop');
    if (shown === !box.hidden) return;
    if (shown) {
      const to = ['keep', 'tp'].includes(ui.view) ? `Goes to “${INPUTS[ui.view].row}”` : 'ABB program, FANUC backup, mapping file: each goes to its place';
      box.replaceChildren(h('div', null, icon('up'), h('b', null, 'Drop it here'), h('span.muted', null, to)));
    }
    box.hidden = !shown;
  }
  window.addEventListener('dragenter', (event) => { event.preventDefault(); ui.over += 1; over(S && !S.busy && !$('dialog').open && holdsFiles(event)); });
  window.addEventListener('dragleave', () => { ui.over = Math.max(0, ui.over - 1); if (!ui.over) over(false); });
  window.addEventListener('dragover', (event) => { event.preventDefault(); if (event.dataTransfer) event.dataTransfer.dropEffect = $('drop').hidden ? 'none' : 'copy'; });
  window.addEventListener('drop', (event) => {
    event.preventDefault();
    ui.over = 0;
    const wanted = !$('drop').hidden;
    over(false);
    if (wanted && event.dataTransfer.files.length && window.chrome && window.chrome.webview) window.chrome.webview.postMessageWithAdditionalObjects('FilesDropped', event.dataTransfer.files);
  });
  window.addEventListener('contextmenu', (event) => event.preventDefault());
  window.addEventListener('pywebviewready', () => send('ready'));

  return { update, texts: (texts) => { about = texts; }, sent, go, show: (tab) => { ui.tab = tab; render(); }, openDialog, ui };
})();
