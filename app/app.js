// Loop Logic phone app.
//
// The math lives in Python (../src/looplogic/). This file loads Python into the
// browser with Pyodide, sends it JSON, and draws what comes back. Nothing is
// sent to a server: after the first visit everything works offline.

'use strict';

var PYODIDE_VERSION = '0.29.5';
var PYODIDE_URL = new URLSearchParams(location.search).get('pyodide') ||
  'https://cdn.jsdelivr.net/pyodide/v' + PYODIDE_VERSION + '/full/';
var PY_BASE = '../src/looplogic/';
var PY_FILES = ['__init__', 'stitches', 'parser', 'checker', 'shapes', 'solver', 'render', 'api'];

var EXAMPLE = [
  'R1: 6 sc in MR (6)',
  'R2: inc x6 (12)',
  'R3: [sc, inc] x6 (18)',
  'R4: [2 sc, inc] x6 (24)',
  'R5-7: sc around (24)',
  'R8: [2 sc, dec] x6 (18)',
  'R9: [sc, dec] x6 (12)',
  'Stuff the ball firmly.',
  'R10: dec x6 (6)',
  'Fasten off and close the hole.'
].join('\n');

var api = null;          // the Python module looplogic.api, once loaded
var guide = null;        // {title, text, data, ri, si}
var wakeLock = null;
var $ = function (id) { return document.getElementById(id); };

function esc(t) {
  return String(t).replace(/[&<>"']/g, function (c) {
    return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
  });
}

function store(key, value) {
  try {
    if (value === undefined) return JSON.parse(localStorage.getItem(key));
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, JSON.stringify(value));
  } catch (e) { return null; }
}

/* ------------------------------------------------------------ Python */

function loadScript(src) {
  return new Promise(function (resolve, reject) {
    var s = document.createElement('script');
    s.src = src; s.onload = resolve; s.onerror = reject;
    document.head.appendChild(s);
  });
}

async function startPython() {
  var status = $('status');
  try {
    status.textContent = 'Loading Python…';
    await loadScript(PYODIDE_URL + 'pyodide.js');
    var py = await loadPyodide({ indexURL: PYODIDE_URL });
    status.textContent = 'Loading Loop Logic…';
    py.FS.mkdirTree('/home/pyodide/looplogic');
    await Promise.all(PY_FILES.map(async function (name) {
      var res = await fetch(PY_BASE + name + '.py', { cache: 'no-cache' });
      if (!res.ok) throw new Error('could not load ' + name + '.py');
      py.FS.writeFile('/home/pyodide/looplogic/' + name + '.py', await res.text());
    }));
    api = py.pyimport('looplogic.api');
    status.textContent = 'Ready';
    status.className = 'status ready';
    ['make-btn', 'check-btn', 'try-ball'].forEach(function (id) { $(id).disabled = false; });
    resumeIfSaved();
  } catch (err) {
    console.error(err);
    status.textContent = navigator.onLine ? 'Could not start. Reload to try again.' :
      'Connect to the internet once to finish setting up.';
    status.className = 'status error';
  }
}

function callPython(fn, arg) {
  return JSON.parse(api[fn](arg));
}

/* ----------------------------------------------------------- screens */

function showScreen() {
  var name = (location.hash || '#make').slice(1);
  if (!$(name) || !$(name).hasAttribute('data-screen')) name = 'make';
  document.querySelectorAll('[data-screen]').forEach(function (s) { s.hidden = s.id !== name; });
  document.querySelectorAll('.tabs a').forEach(function (a) {
    a.classList.toggle('on', a.dataset.tab === name);
    if (a.dataset.tab === name) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
  });
  if (name === 'crochet') keepAwake(); else releaseAwake();
  window.scrollTo(0, 0);
}
window.addEventListener('hashchange', showScreen);

/* -------------------------------------------------------------- make */

function currentShape() { return document.querySelector('input[name=shape]:checked').value; }

function updateShapeFields() {
  var shape = currentShape();
  $('height-field').hidden = !(shape === 'egg' || shape === 'cone');
  $('points-field').hidden = shape !== 'custom';
}
document.querySelectorAll('input[name=shape]').forEach(function (r) { r.addEventListener('change', updateShapeFields); });

function statsHtml(s) {
  return '<div class="stats">' + [
    [s.rounds, 'rounds'], [s.stitches, 'stitches'], [s.width_mm + ' mm', 'wide'],
    [s.height_mm + ' mm', 'tall'], [s.grow, 'circle grows by']
  ].map(function (x) { return '<div class="stat"><b>' + esc(x[0]) + '</b><span>' + x[1] + '</span></div>'; }).join('') + '</div>';
}

var LEGEND = '<div class="legend"><span><i style="background:#7b8893"></i>sc</span>' +
  '<span><i style="background:var(--inc)"></i>increase</span><span><i style="background:var(--dec)"></i>decrease</span></div>';

$('make-btn').addEventListener('click', function () {
  var params = { shape: currentShape(), size: $('size').value, height: $('height').value,
    sts: $('sts').value, rnds: $('rnds').value, ring: $('ring').value, points: $('points').value };
  store('ll-make', params);
  var r = callPython('design', JSON.stringify(params));
  var out = $('make-out');
  if (r.error) { out.innerHTML = '<div class="error">' + esc(r.error) + '</div>'; return; }

  var warn = r.warnings.length ? '<div class="warn"><b>Check the shape</b><ul>' +
    r.warnings.map(function (w) { return '<li>' + esc(w) + '</li>'; }).join('') + '</ul></div>' : '';
  var rows = r.rounds.map(function (R, i) {
    var cls = R.delta > 0 ? 'plus' : (R.delta < 0 ? 'minus' : '');
    var d = i === 0 ? '' : (R.delta > 0 ? '+' + R.delta : String(R.delta));
    return '<tr><td>' + R.n + '</td><td>' + R.r + '</td><td>' + R.N + '</td><td class="' + cls + '">' + d +
      '</td><td class="l">' + esc(R.text) + '</td></tr>';
  }).join('');

  out.innerHTML =
    '<div class="card">' + statsHtml(r.stats) + warn +
      '<div class="pics"><div>' + r.side_svg + '</div><div>' + r.chart_svg + LEGEND + '</div></div>' +
    '</div>' +
    '<div class="card"><div class="pattern-head"><h3>Pattern</h3>' +
      '<button type="button" class="ghost" id="copy-btn">Copy</button></div>' +
      '<pre class="pattern" id="made-text"></pre>' +
      '<details class="table"><summary>Round table</summary><table><tr><th>Rnd</th><th>r mm</th><th>sts</th><th>±</th>' +
      '<th class="l">instruction</th></tr>' + rows + '</table></details>' +
    '</div>' +
    '<button type="button" class="primary wide" id="start-made">Start crocheting →</button>';
  $('made-text').textContent = r.text;
  $('copy-btn').onclick = function () { copyText(r.text, $('copy-btn')); };
  $('start-made').onclick = function () {
    var shape = document.querySelector('input[name=shape]:checked').parentNode.textContent.trim();
    startGuide(shape + ', ' + params.size + ' mm', r.text, r.guide);
  };
  out.scrollIntoView({ behavior: 'smooth', block: 'start' });
});

function copyText(text, btn) {
  var done = function () { btn.textContent = 'Copied'; setTimeout(function () { btn.textContent = 'Copy'; }, 1500); };
  if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, function () {});
}

/* ------------------------------------------------------------- check */

$('example-btn').onclick = function () { $('pattern').value = EXAMPLE; };
$('clear-btn').onclick = function () { $('pattern').value = ''; $('check-out').innerHTML = ''; };

$('check-btn').addEventListener('click', function () {
  var text = $('pattern').value;
  store('ll-check', text);
  var r = callPython('check_pattern', text);
  var out = $('check-out');
  if (r.error) { out.innerHTML = '<div class="error">' + esc(r.error) + '</div>'; return; }

  var head = r.problems
    ? '<div class="error">Found ' + r.problems + ' problem' + (r.problems > 1 ? 's' : '') +
      '. Fix ' + (r.problems > 1 ? 'them' : 'it') + ' to crochet step by step.</div>'
    : '<div class="good">All ' + r.rounds.length + ' rounds check out!</div>';
  var items = r.rounds.map(function (R) {
    var probs = R.ok ? '' : '<ul>' + R.problems.map(function (p) { return '<li>' + esc(p) + '</li>'; }).join('') + '</ul>';
    var meta = 'uses ' + (R.uses === null ? '-' : R.uses) + ' · makes ' + (R.makes === null ? '-' : R.makes) +
      (R.expected === null ? '' : ' · says ' + R.expected);
    return '<li class="' + (R.ok ? '' : 'bad') + '"><div class="line">' + esc(R.text) +
      '</div><div class="meta">Round ' + R.n + ' · ' + meta + '</div>' + probs + '</li>';
  }).join('');
  var chart = r.chart_svg ? '<div class="card">' + r.chart_svg + LEGEND + '</div>' : '';
  var start = r.guide ? '<button type="button" class="primary wide" id="start-checked">Start crocheting →</button>' : '';
  out.innerHTML = head + start + '<ul class="rounds">' + items + '</ul>' + chart;
  if (r.guide) $('start-checked').onclick = function () { startGuide('My pattern', text, r.guide); };
});

/* ----------------------------------------------------- step by step */

function startGuide(title, text, data, ri, si) {
  guide = { title: title, text: text, data: data, ri: ri || 0, si: si || 0 };
  var sel = $('g-round');
  sel.innerHTML = data.rounds.map(function (r, i) { return '<option value="' + i + '">Round ' + r.n + '</option>'; }).join('');
  $('guide-empty').hidden = true;
  $('guide').hidden = false;
  drawGuide();
  if (location.hash !== '#crochet') location.hash = '#crochet';
}

function resumeIfSaved() {
  var saved = store('ll-progress');
  if (!saved || !saved.text) return;
  var r = callPython('check_pattern', saved.text);
  if (r.error || !r.guide) return;
  var ri = Math.min(saved.ri || 0, r.guide.rounds.length - 1);
  var si = Math.min(saved.si || 0, r.guide.rounds[ri].steps.length);
  guide = null;
  var box = document.createElement('div');
  box.className = 'card resume';
  box.innerHTML = '<b>Continue where you stopped?</b><div class="small">' + esc(saved.title) + ' · round ' +
    r.guide.rounds[ri].n + '</div><div class="row"><button type="button" class="primary" id="resume-yes">Continue</button>' +
    '<button type="button" class="ghost" id="resume-no">No thanks</button></div>';
  $('make').insertBefore(box, $('make').children[2]);
  $('resume-yes').onclick = function () { box.remove(); startGuide(saved.title, saved.text, r.guide, ri, si); };
  $('resume-no').onclick = function () { box.remove(); store('ll-progress', null); };
}

function ringSvg(r, s) {
  var W = 260, C = W / 2, out = '', i, a, x, y, fill;
  if (r.into === null) {
    out += '<circle cx="' + C + '" cy="' + C + '" r="34" fill="none" stroke="#2f6f9f" stroke-width="3"/>';
    out += '<text x="' + C + '" y="' + (C + 4) + '" text-anchor="middle" font-size="12" fill="#5f6b76">ring</text>';
    var made = s ? s.made : r.makes;
    for (i = 0; i < r.makes; i++) {
      a = 2 * Math.PI * i / r.makes - Math.PI / 2; x = C + 80 * Math.cos(a); y = C + 80 * Math.sin(a);
      fill = i < made - (s ? s.makes : 0) ? '#7b8893' : (i < made ? '#2f6f9f' : '#fff');
      out += '<circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="12" fill="' + fill + '" stroke="#7b8893" stroke-width="2"/>';
    }
  } else {
    var n = r.prev, lo = s ? s.start : n, hi = s ? s.start + s.uses : n;
    var rad = 100, dot = Math.max(3.5, Math.min(12, 2 * Math.PI * rad / n * 0.33));
    var now = s && s.name === 'inc' ? '#c2410c' : (s && s.name === 'dec' ? '#0f766e' : '#2f6f9f');
    for (i = 0; i < n; i++) {
      a = 2 * Math.PI * i / n - Math.PI / 2; x = C + rad * Math.cos(a); y = C + rad * Math.sin(a);
      fill = i < lo ? '#7b8893' : (i < hi ? now : '#fff');
      out += '<circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="' + ((i >= lo && i < hi) ? dot * 1.5 : dot).toFixed(1) +
        '" fill="' + fill + '" stroke="#7b8893" stroke-width="1.5"/>';
    }
    out += '<text x="' + C + '" y="' + (C + 2) + '" text-anchor="middle" font-size="40" font-weight="700" fill="#1d2329">' +
      (s ? s.made : r.makes) + '</text>';
    out += '<text x="' + C + '" y="' + (C + 26) + '" text-anchor="middle" font-size="16" fill="#5f6b76">of ' + r.makes + '</text>';
  }
  return '<svg viewBox="0 0 ' + W + ' ' + W + '" aria-hidden="true">' + out + '</svg>';
}

function drawGuide() {
  var g = guide, R = g.data.rounds, r = R[g.ri], n = r.steps.length, s = g.si < n ? r.steps[g.si] : null;
  var card = $('g-card'), h = '';
  $('g-round').value = g.ri;
  $('g-title').textContent = g.title;
  $('g-text').textContent = 'R' + r.n + ': ' + r.text;

  if (s) {
    card.className = 'stepcard k-' + s.name;
    h += '<span class="where">Round ' + r.n + ' · stitch ' + (g.si + 1) + ' of ' + n + '</span>';
    h += '<span class="big">' + esc(s.title) + '</span><span class="code">' + esc(s.name) + '</span>';
    h += ringSvg(r, s);
    h += '<span class="how">' + esc(s.how) + '</span>';
    if (r.into === null) h += '<span class="where">Work into the magic ring.</span>';
    else if (s.uses === 1) h += '<span class="where">Work into stitch ' + (s.start + 1) + ' of the last round.</span>';
    else h += '<span class="where">Work into stitches ' + (s.start + 1) + ' and ' + (s.start + s.uses) + ' of the last round.</span>';
    if (g.si === 0 && r.notes.length) h += '<span class="note"><b>Before this round:</b> ' + r.notes.map(esc).join(' ') + '</span>';
    h += '<span class="tap">Tap here for the next stitch</span>';
  } else {
    card.className = 'stepcard done';
    h += '<span class="where">Round ' + r.n + '</span><span class="big">Round done!</span>';
    h += ringSvg(r, null);
    h += '<span class="how">Count your stitches: you should have <b>' + r.makes + '</b>.</span>';
    if (g.ri === R.length - 1) {
      h += '<span class="how">That was the last round. Well done!</span>';
      if (g.data.after.length) h += '<span class="note">' + g.data.after.map(esc).join(' ') + '</span>';
    } else {
      h += '<span class="where">Next: round ' + R[g.ri + 1].n + '. Tap to start it.</span>';
    }
  }
  card.innerHTML = h;
  $('g-bar').style.width = (100 * g.si / n).toFixed(1) + '%';
  $('g-count').textContent = s ? (s.made + ' of ' + r.makes + ' made') : 'Round ' + r.n + ' done';
  $('g-chips').innerHTML = r.steps.map(function (t, i) {
    return '<button type="button" class="chip ' + t.name + (i < g.si ? ' past' : '') + (i === g.si ? ' now' : '') +
      '" data-i="' + i + '">' + esc(t.name) + '</button>';
  }).join('');
  $('g-prev').disabled = g.ri === 0 && g.si === 0;
  $('g-next').disabled = g.ri === R.length - 1 && g.si === n;
  store('ll-progress', { title: g.title, text: g.text, ri: g.ri, si: g.si });
}

function next() {
  if (!guide) return;
  var r = guide.data.rounds[guide.ri];
  if (guide.si < r.steps.length) {
    guide.si++;
    if (guide.si === r.steps.length && $('opt-buzz').checked && navigator.vibrate) navigator.vibrate([60, 60, 60]);
  } else if (guide.ri < guide.data.rounds.length - 1) {
    guide.ri++; guide.si = 0;
  }
  drawGuide();
}

function back() {
  if (!guide) return;
  if (guide.si > 0) guide.si--;
  else if (guide.ri > 0) { guide.ri--; guide.si = guide.data.rounds[guide.ri].steps.length; }
  drawGuide();
}

$('g-card').addEventListener('click', next);
$('g-next').addEventListener('click', next);
$('g-prev').addEventListener('click', back);
$('g-round').addEventListener('change', function () { guide.ri = +this.value; guide.si = 0; drawGuide(); });
$('g-chips').addEventListener('click', function (e) {
  var b = e.target.closest('.chip');
  if (b) { guide.si = +b.dataset.i; drawGuide(); }
});
document.addEventListener('keydown', function (e) {
  if ($('crochet').hidden || /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
  if (e.key === 'ArrowRight' || e.key === ' ') { e.preventDefault(); next(); }
  if (e.key === 'ArrowLeft') { e.preventDefault(); back(); }
});
$('try-ball').addEventListener('click', function () {
  var r = callPython('check_pattern', EXAMPLE);
  startGuide('Simple ball', EXAMPLE, r.guide);
});

/* ------------------------------------------------- screen stays on */

async function keepAwake() {
  if (!('wakeLock' in navigator) || !$('opt-awake').checked || wakeLock) return;
  try {
    wakeLock = await navigator.wakeLock.request('screen');
    wakeLock.addEventListener('release', function () { wakeLock = null; });
  } catch (e) { wakeLock = null; }
}
function releaseAwake() { if (wakeLock) { wakeLock.release(); wakeLock = null; } }
$('opt-awake').addEventListener('change', function () { if (this.checked) keepAwake(); else releaseAwake(); });
document.addEventListener('visibilitychange', function () {
  if (document.visibilityState === 'visible' && !$('crochet').hidden) keepAwake();
});

/* ------------------------------------------------------- installing */

var deferredPrompt = null;
var standalone = window.matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
var isIOS = /iPad|iPhone|iPod/.test(navigator.userAgent) ||
  (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);

window.addEventListener('beforeinstallprompt', function (e) {
  e.preventDefault();
  deferredPrompt = e;
  $('install-btn').hidden = false;
  if (!store('ll-tip-closed')) {
    $('install-text').textContent = 'Open Help and tap "Install app".';
    $('install-tip').hidden = false;
  }
});
$('install-btn').addEventListener('click', async function () {
  if (!deferredPrompt) return;
  deferredPrompt.prompt();
  await deferredPrompt.userChoice;
  deferredPrompt = null;
  this.hidden = true;
});
if (isIOS && !standalone && !store('ll-tip-closed')) {
  $('install-text').textContent = 'In Safari, tap Share, then "Add to Home Screen".';
  $('install-tip').hidden = false;
}
$('install-close').addEventListener('click', function () { $('install-tip').hidden = true; store('ll-tip-closed', true); });

/* ------------------------------------------------------------ start */

(function restoreInputs() {
  var p = store('ll-make');
  if (p) {
    ['size', 'height', 'sts', 'rnds', 'ring', 'points'].forEach(function (k) { if (p[k] !== undefined) $(k).value = p[k]; });
    var radio = document.querySelector('input[name=shape][value="' + p.shape + '"]');
    if (radio) radio.checked = true;
  }
  var t = store('ll-check');
  $('pattern').value = t || EXAMPLE;
  updateShapeFields();
})();

if ('serviceWorker' in navigator && location.protocol !== 'file:') {
  navigator.serviceWorker.register('sw.js').catch(function () {});
}
showScreen();
startPython();
