"""Show patterns in a web browser.

Two ways to use it:

* ``looplogic serve``  starts a small web app on your own computer
  (nothing is sent to the internet). It has two pages:
    - Design: pick a shape and your gauge, get a pattern
    - Check:  paste any pattern, find mistakes
  Both pages include a step-by-step guide that shows one stitch at a time.

* ``looplogic design ... --html ball.html`` or ``looplogic steps pattern.txt --html out.html``
  saves a single HTML file you can open, print or share.

Python does all the math. The page only uses a little JavaScript to move
through the steps.
"""

import html
import json
import math
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .checker import check
from .parser import Note, PatternError, parse_pattern
from .solver import SHAPES, design_shape

STITCH_HELP = {
    "sc": ("Single crochet", "Insert the hook, yarn over and pull up a loop (2 loops on the hook). "
                             "Yarn over and pull through both loops."),
    "hdc": ("Half double crochet", "Yarn over, insert the hook, yarn over and pull up a loop (3 loops). "
                                   "Yarn over and pull through all 3 loops."),
    "dc": ("Double crochet", "Yarn over, insert the hook, pull up a loop (3 loops). "
                             "Yarn over, pull through 2 loops. Yarn over, pull through the last 2."),
    "tr": ("Treble crochet", "Yarn over twice, insert the hook, pull up a loop. "
                             "Then (yarn over, pull through 2 loops) three times."),
    "inc": ("Increase", "Make 2 single crochets in the same stitch. One stitch becomes two."),
    "dec": ("Decrease", "Crochet the next 2 stitches together. For an invisible decrease, put the hook "
                        "through the front loops of both stitches, then finish like a single crochet."),
}

EXAMPLE_PATTERN = """R1: 6 sc in MR (6)
R2: inc x6 (12)
R3: [sc, inc] x6 (18)
R4: [2 sc, inc] x6 (24)
R5-7: sc around (24)
R8: [2 sc, dec] x6 (18)
R9: [sc, dec] x6 (12)
Stuff the ball firmly.
R10: dec x6 (6)
Fasten off and close the hole."""

DEFAULTS = {"shape": "ball", "size": 54.0, "height": 70.0, "sts": 16.0, "rnds": 18.0, "ring": 6,
            "points": "0,0\n15,8\n24,25\n24,45\n15,62\n0,70"}

e = html.escape


# --------------------------------------------------------------- step data


def steps_data(elements, reports):
    """Everything the step-by-step guide needs, as plain lists and dicts (turned into JSON)."""
    notes_before = {}
    pending = []
    trailing = []
    for el in elements:
        if isinstance(el, Note):
            pending.append(el.text)
        else:
            if pending:
                notes_before[el.line_no] = pending
                pending = []
    trailing = pending

    rounds = []
    seen_lines = set()
    for r in reports:
        if not r.ok:
            continue
        steps = []
        made = 0
        pos = 0
        for s in r.stitches:
            made += s.makes
            title, how = STITCH_HELP.get(s.name, (s.name, s.description))
            steps.append({"name": s.name, "title": title, "how": how,
                          "uses": s.uses, "makes": s.makes, "start": pos, "made": made})
            pos += s.uses
        notes = []
        if r.line_no not in seen_lines:
            notes = notes_before.get(r.line_no, [])
            seen_lines.add(r.line_no)
        body = r.text.split(":", 1)[1].strip() if ":" in r.text else r.text
        rounds.append({"n": r.number, "into": r.uses, "prev": r.previous, "makes": r.makes,
                       "text": body, "notes": notes, "steps": steps})
    return {"rounds": rounds, "after": trailing}


def _glyphs(stitches):
    """The stitches a round MAKES, for drawing: an increase draws two marks."""
    out = []
    for s in stitches:
        if s.name == "inc":
            out += ["inc", "inc"]
        elif s.name == "dec":
            out.append("dec")
        else:
            out.append("sc")
    return out


# ------------------------------------------------------------------ SVGs


def top_chart_svg(reports, step=11.0, r0=13.0):
    """Top-down chart: one ring per round, one X per stitch (red = increase, green = decrease)."""
    rows = [_glyphs(r.stitches) for r in reports if r.ok]
    if not rows:
        return ""
    outer = r0 + len(rows) * step + 12.0
    size = outer * 2
    parts = []
    for i, glyphs in enumerate(rows):
        rho = r0 + i * step
        n = len(glyphs)
        arc = 2 * math.pi * rho / n
        ln = max(1.1, min(step * 0.40, arc * 0.44))
        for k, g in enumerate(glyphs):
            a = 2 * math.pi * k / n - math.pi / 2
            cx, cy = outer + rho * math.cos(a), outer + rho * math.sin(a)
            ux, uy = math.cos(a), math.sin(a)
            vx, vy = -uy, ux
            d = (f"M{cx - ux*ln - vx*ln*0.62:.2f} {cy - uy*ln - vy*ln*0.62:.2f}"
                 f"L{cx + ux*ln + vx*ln*0.62:.2f} {cy + uy*ln + vy*ln*0.62:.2f}"
                 f"M{cx - ux*ln + vx*ln*0.62:.2f} {cy - uy*ln + vy*ln*0.62:.2f}"
                 f"L{cx + ux*ln - vx*ln*0.62:.2f} {cy + uy*ln - vy*ln*0.62:.2f}")
            parts.append(f'<path class="st st-{g}" d="{d}"/>')
    return (f'<svg class="chart" viewBox="0 0 {size:.0f} {size:.0f}" role="img" '
            f'aria-label="Top-down chart of every round">{"".join(parts)}</svg>')


def side_view_svg(design, width=280, height=300, pad=18):
    """Side view: the outline, mirrored, with a line where each round sits."""
    pts = design.profile.pts
    max_r = max(1e-6, max(r for r, _ in pts))
    z0 = pts[0][1]
    max_z = max(1e-6, pts[-1][1] - z0)
    scale = min((width / 2 - pad) / max_r, (height - 2 * pad) / max_z)
    cx = width / 2

    def X(r, side=1):
        return cx + side * r * scale

    def Y(z):
        return pad + (z - z0) * scale

    right = " ".join(f"{X(r):.1f},{Y(z):.1f}" for r, z in pts)
    left = " ".join(f"{X(r, -1):.1f},{Y(z):.1f}" for r, z in reversed(pts))
    rings = "".join(
        f'<line class="ring" x1="{X(R.r, -1):.1f}" y1="{Y(R.z):.1f}" x2="{X(R.r):.1f}" y2="{Y(R.z):.1f}"/>'
        for R in design.rounds if R.r > 0.3)
    h = Y(pts[-1][1]) + pad
    return (f'<svg class="side" viewBox="0 0 {width} {h:.0f}" role="img" aria-label="Side view of the shape">'
            f'<line class="axis" x1="{cx}" y1="4" x2="{cx}" y2="{h - 4:.0f}"/>'
            f'<polygon class="outline" points="{right} {left}"/>{rings}</svg>')


# ------------------------------------------------------------- page parts


CSS = """
:root{--bg:#f6f4f1;--card:#fff;--ink:#1d2329;--muted:#5f6b76;--line:#dfe3e7;--accent:#2f6f9f;
--accent-soft:#e3eef6;--inc:#c2410c;--inc-soft:#fde9df;--dec:#0f766e;--dec-soft:#dcf2ef;
--warn:#8a5a00;--warn-soft:#fbf0da;--ok:#2e7d32;--bad:#b3261e}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:68rem;margin:0 auto;padding:20px 16px 60px}
header.top{display:flex;align-items:baseline;gap:18px;flex-wrap:wrap;margin-bottom:18px}
header.top h1{margin:0;font-size:1.6rem}
nav a{margin-right:14px;color:var(--accent);text-decoration:none;font-weight:600}
nav a.on{border-bottom:2px solid var(--accent)}
.lede{color:var(--muted);margin:4px 0 0;max-width:46rem}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:18px;margin-bottom:18px}
.card h2{margin:0 0 12px;font-size:1.05rem}
.grid2{display:grid;grid-template-columns:minmax(0,320px) minmax(0,1fr);gap:18px;align-items:start}
@media (max-width:820px){.grid2{grid-template-columns:1fr}}
form .row{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:10px}
label{display:block;font-size:.8rem;color:var(--muted);margin-bottom:3px}
input,select,textarea{width:100%;font:inherit;padding:7px 9px;border:1px solid #c5ccd3;border-radius:6px;background:#fff}
textarea{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:.9rem}
button{font:inherit;font-weight:600;padding:9px 16px;border-radius:8px;border:1px solid var(--accent);
background:var(--accent);color:#fff;cursor:pointer}
button.ghost{background:#fff;color:var(--accent)}
button:disabled{opacity:.4;cursor:default}
button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible{outline:3px solid #9cc3e0;outline-offset:2px}
.stats{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:12px}
.stat{background:var(--accent-soft);border-radius:8px;padding:8px 12px;min-width:90px}
.stat b{display:block;font-size:1.2rem}
.stat span{font-size:.75rem;color:var(--muted)}
.warn{background:var(--warn-soft);border:1px solid var(--warn);border-radius:8px;padding:10px 14px;margin-bottom:14px}
.error{background:#fde8e7;border:1px solid var(--bad);border-radius:8px;padding:10px 14px;margin-bottom:14px}
.pics{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.3fr);gap:16px;align-items:center}
@media (max-width:640px){.pics{grid-template-columns:1fr}}
svg.side{width:100%;max-width:280px;display:block;margin:auto}
svg.side .outline{fill:var(--accent-soft);stroke:var(--accent);stroke-width:1.2}
svg.side .ring{stroke:#8aa4b8;stroke-width:.6}
svg.side .axis{stroke:#b8c2cb;stroke-dasharray:3 3}
svg.chart{width:100%;max-width:440px;display:block;margin:auto}
.st{fill:none;stroke-width:1.1;stroke-linecap:round}
.st-sc{stroke:#7b8893}.st-inc{stroke:var(--inc)}.st-dec{stroke:var(--dec)}
.legend{display:flex;gap:14px;justify-content:center;font-size:.8rem;color:var(--muted);margin-top:6px}
.legend i{display:inline-block;width:11px;height:11px;border-radius:2px;margin-right:5px;vertical-align:-1px}
table{border-collapse:collapse;width:100%;font-size:.9rem}
th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th{font-size:.75rem;color:var(--muted);text-transform:uppercase;letter-spacing:.04em}
td.l,th.l{text-align:left;white-space:normal;font-family:ui-monospace,Menlo,Consolas,monospace}
td.ok{color:var(--ok);font-weight:600}td.bad{color:var(--bad);font-weight:600}
.plus{color:var(--inc);font-weight:600}.minus{color:var(--dec);font-weight:600}
.scroll{overflow:auto;max-height:460px}
pre.pattern{background:#f3f5f7;border:1px solid var(--line);border-radius:8px;padding:12px;white-space:pre-wrap;font-size:.9rem}
.problems{margin:4px 0 0;padding-left:18px;color:var(--bad);text-align:left;white-space:normal}
/* step-by-step guide */
.guide{display:grid;grid-template-columns:minmax(0,1fr) 260px;gap:18px;align-items:start}
@media (max-width:760px){.guide{grid-template-columns:1fr}}
.stepcard{border:2px solid var(--line);border-radius:14px;padding:18px 20px;min-height:250px}
.stepcard .where{color:var(--muted);font-size:.95rem}
.stepcard .big{font-size:2.3rem;font-weight:700;margin:6px 0 2px}
.stepcard .code{font-family:ui-monospace,Menlo,monospace;font-size:1rem;color:var(--muted)}
.stepcard .how{font-size:1.1rem;margin:10px 0}
.stepcard .count{font-size:1.1rem;font-weight:600}
.stepcard.k-inc{border-color:var(--inc);background:var(--inc-soft)}
.stepcard.k-dec{border-color:var(--dec);background:var(--dec-soft)}
.stepcard.done{border-color:var(--ok);background:#e8f4ea}
.note{background:var(--warn-soft);border-radius:8px;padding:8px 12px;margin-top:10px}
.bar{height:10px;background:#e7ebef;border-radius:6px;overflow:hidden;margin:12px 0}
.bar div{height:100%;background:var(--accent)}
.controls{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:12px}
.controls select{width:auto}
.chips{display:flex;flex-wrap:wrap;gap:4px;margin-top:12px}
.chip{font:12px ui-monospace,Menlo,monospace;padding:3px 6px;border-radius:5px;border:1px solid var(--line);
background:#fff;color:var(--ink);cursor:pointer}
.chip.inc{color:var(--inc)}.chip.dec{color:var(--dec)}
.chip.past{background:#eef1f4}
.chip.now{background:var(--accent);border-color:var(--accent);color:#fff}
svg.ringview{width:100%;max-width:260px;display:block;margin:auto}
.hint{font-size:.8rem;color:var(--muted)}
@media print{nav,form,.controls,.chips,#guide-card{display:none}body{background:#fff}}
"""

GUIDE_JS = r"""
(function(){
  var D = JSON.parse(document.getElementById('guide-data').textContent);
  var R = D.rounds; if(!R.length) return;
  var ri = 0, si = 0;
  var $ = function(id){ return document.getElementById(id); };
  var sel = $('g-round');
  R.forEach(function(r, i){ var o = document.createElement('option'); o.value = i; o.textContent = 'Round ' + r.n; sel.appendChild(o); });
  sel.onchange = function(){ ri = +sel.value; si = 0; draw(); };
  $('g-prev').onclick = back; $('g-next').onclick = next;
  document.addEventListener('keydown', function(ev){
    if(ev.target.tagName === 'TEXTAREA' || ev.target.tagName === 'INPUT' || ev.target.tagName === 'SELECT') return;
    if(ev.key === 'ArrowRight' || ev.key === ' '){ ev.preventDefault(); next(); }
    if(ev.key === 'ArrowLeft'){ ev.preventDefault(); back(); }
  });
  function next(){ var r = R[ri]; if(si < r.steps.length){ si++; } else if(ri < R.length - 1){ ri++; si = 0; } draw(); }
  function back(){ if(si > 0){ si--; } else if(ri > 0){ ri--; si = R[ri].steps.length; } draw(); }
  function esc(t){ return String(t).replace(/[&<>"]/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }

  function ring(r, s){
    var W = 260, C = W/2, out = '';
    if(r.into === null){
      out += '<circle cx="'+C+'" cy="'+C+'" r="34" fill="none" stroke="#2f6f9f" stroke-width="3"/>';
      out += '<text x="'+C+'" y="'+(C+4)+'" text-anchor="middle" font-size="10" fill="#5f6b76">magic ring</text>';
      var n = r.makes, made = s ? s.made : r.makes;
      for(var i=0;i<n;i++){
        var a = 2*Math.PI*i/n - Math.PI/2, x = C + 70*Math.cos(a), y = C + 70*Math.sin(a);
        var fill = i < made - (s ? s.makes : 0) ? '#7b8893' : (i < made ? '#2f6f9f' : '#fff');
        out += '<circle cx="'+x.toFixed(1)+'" cy="'+y.toFixed(1)+'" r="9" fill="'+fill+'" stroke="#7b8893" stroke-width="1.5"/>';
      }
    } else {
      var n = r.prev, lo = s ? s.start : n, hi = s ? s.start + s.uses : n;
      var rad = Math.min(105, Math.max(60, n*3.2)), dot = Math.max(3, Math.min(9, 2*Math.PI*rad/n*0.33));
      for(var i=0;i<n;i++){
        var a = 2*Math.PI*i/n - Math.PI/2, x = C + rad*Math.cos(a), y = C + rad*Math.sin(a);
        var fill = i < lo ? '#7b8893' : (i < hi ? (s && s.name==='inc' ? '#c2410c' : (s && s.name==='dec' ? '#0f766e' : '#2f6f9f')) : '#fff');
        var big = (i >= lo && i < hi) ? dot*1.5 : dot;
        out += '<circle cx="'+x.toFixed(1)+'" cy="'+y.toFixed(1)+'" r="'+big.toFixed(1)+'" fill="'+fill+'" stroke="#7b8893" stroke-width="1.2"/>';
      }
      out += '<text x="'+C+'" y="'+(C-4)+'" text-anchor="middle" font-size="26" font-weight="700" fill="#1d2329">'+(s ? s.made : r.makes)+'</text>';
      out += '<text x="'+C+'" y="'+(C+16)+'" text-anchor="middle" font-size="12" fill="#5f6b76">of '+r.makes+' made</text>';
    }
    return '<svg class="ringview" viewBox="0 0 '+W+' '+W+'" role="img" aria-label="Stitches of the last round">'+out+'</svg>';
  }

  function draw(){
    var r = R[ri], n = r.steps.length, s = si < n ? r.steps[si] : null, card = $('g-card'), h = '';
    sel.value = ri;
    if(s){
      card.className = 'stepcard k-' + s.name;
      h += '<div class="where">Round ' + r.n + ' &middot; step ' + (si+1) + ' of ' + n + '</div>';
      h += '<div class="big">' + esc(s.title) + '</div><div class="code">' + esc(s.name) + '</div>';
      h += '<div class="how">' + esc(s.how) + '</div>';
      if(r.into === null) h += '<div class="where">Work into the magic ring.</div>';
      else if(s.uses === 1) h += '<div class="where">Work into stitch ' + (s.start+1) + ' of the last round.</div>';
      else h += '<div class="where">Work into stitches ' + (s.start+1) + ' and ' + (s.start+s.uses) + ' of the last round.</div>';
      h += '<p class="count">Stitches made this round: ' + s.made + ' of ' + r.makes + '</p>';
      if(si === 0 && r.notes.length) h += '<div class="note"><b>Before this round:</b> ' + r.notes.map(esc).join(' ') + '</div>';
    } else {
      card.className = 'stepcard done';
      h += '<div class="where">Round ' + r.n + '</div><div class="big">Round done!</div>';
      h += '<div class="how">Count your stitches: you should have <b>' + r.makes + '</b>.</div>';
      if(ri === R.length - 1){
        h += '<div class="how">That was the last round. Well done!</div>';
        if(D.after.length) h += '<div class="note">' + D.after.map(esc).join(' ') + '</div>';
      } else h += '<div class="where">Next: round ' + R[ri+1].n + '.</div>';
    }
    card.innerHTML = h;
    $('g-bar').style.width = (100 * si / n).toFixed(1) + '%';
    $('g-ring').innerHTML = ring(r, s);
    $('g-text').textContent = 'R' + r.n + ': ' + r.text;
    var chips = '';
    r.steps.forEach(function(t, i){
      var c = 'chip ' + t.name + (i < si ? ' past' : '') + (i === si ? ' now' : '');
      chips += '<button type="button" class="' + c + '" data-i="' + i + '">' + esc(t.name) + '</button>';
    });
    $('g-chips').innerHTML = chips;
    [].forEach.call($('g-chips').children, function(b){ b.onclick = function(){ si = +b.dataset.i; draw(); }; });
    $('g-prev').disabled = (ri === 0 && si === 0);
    $('g-next').disabled = (ri === R.length - 1 && si === n);
  }
  draw();
})();
"""


def guide_html(data):
    if not data["rounds"]:
        return ""
    payload = json.dumps(data).replace("</", "<\\/")
    return f"""
<section class="card" id="guide">
  <h2>Step by step</h2>
  <p class="hint">One stitch at a time. Use the buttons, or the arrow keys and space bar.
  The circle shows the stitches of the last round: grey = done, coloured = work into these now.</p>
  <div class="bar"><div id="g-bar"></div></div>
  <div class="guide">
    <div>
      <div class="stepcard" id="g-card" aria-live="polite"></div>
      <div class="controls">
        <button type="button" class="ghost" id="g-prev">&larr; Back</button>
        <button type="button" id="g-next">Next &rarr;</button>
        <select id="g-round" aria-label="Jump to round"></select>
      </div>
      <p class="hint" id="g-text"></p>
      <div class="chips" id="g-chips"></div>
    </div>
    <div id="g-ring"></div>
  </div>
</section>
<script type="application/json" id="guide-data">{payload}</script>
<script>{GUIDE_JS}</script>"""


def page(title, body, active=None, nav=True):
    links = ""
    if nav:
        links = ("<nav>"
                 f'<a href="/" class="{"on" if active == "design" else ""}">Design a shape</a>'
                 f'<a href="/check" class="{"on" if active == "check" else ""}">Check a pattern</a>'
                 "</nav>")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} - Loop Logic</title><style>{CSS}</style></head>
<body><div class="wrap">
<header class="top"><h1>Loop Logic</h1>{links}</header>
{body}
</div></body></html>"""


def _legend():
    return ('<div class="legend"><span><i style="background:#7b8893"></i>single crochet</span>'
            '<span><i style="background:var(--inc)"></i>increase</span>'
            '<span><i style="background:var(--dec)"></i>decrease</span></div>')


# --------------------------------------------------------------- design page


def _num(q, key, default, lo, hi, cast=float, errors=None):
    raw = q.get(key, [None])[0]
    if raw in (None, ""):
        return default
    try:
        v = cast(float(raw))
    except ValueError:
        errors.append(f"'{raw}' is not a number ({key})")
        return default
    if not lo <= v <= hi:
        errors.append(f"{key} should be between {lo} and {hi}")
        return default
    return v


def read_params(q):
    errors = []
    p = dict(DEFAULTS)
    shape = q.get("shape", [DEFAULTS["shape"]])[0]
    p["shape"] = shape if shape in SHAPES else DEFAULTS["shape"]
    p["size"] = _num(q, "size", DEFAULTS["size"], 10, 400, errors=errors)
    p["height"] = _num(q, "height", DEFAULTS["height"], 10, 600, errors=errors)
    p["sts"] = _num(q, "sts", DEFAULTS["sts"], 4, 60, errors=errors)
    p["rnds"] = _num(q, "rnds", DEFAULTS["rnds"], 4, 60, errors=errors)
    p["ring"] = _num(q, "ring", DEFAULTS["ring"], 3, 12, cast=int, errors=errors)
    p["points"] = q.get("points", [DEFAULTS["points"]])[0][:4000]
    return p, errors


def design_form(p):
    opts = "".join(f'<option value="{k}"{" selected" if k == p["shape"] else ""}>{e(v)}</option>'
                   for k, v in SHAPES.items())
    return f"""
<form class="card" method="get" action="/">
  <h2>Shape and gauge</h2>
  <label for="shape">Shape</label><select id="shape" name="shape">{opts}</select>
  <div class="row" style="margin-top:10px">
    <div><label for="size">Size (mm)</label><input id="size" name="size" type="number" step="1" value="{p['size']:g}"></div>
    <div><label for="height">Height (mm, egg/cone)</label><input id="height" name="height" type="number" step="1" value="{p['height']:g}"></div>
  </div>
  <div class="row">
    <div><label for="sts">Stitches per 10 cm</label><input id="sts" name="sts" type="number" step="0.5" value="{p['sts']:g}"></div>
    <div><label for="rnds">Rounds per 10 cm</label><input id="rnds" name="rnds" type="number" step="0.5" value="{p['rnds']:g}"></div>
  </div>
  <div class="row">
    <div><label for="ring">Magic ring stitches</label><input id="ring" name="ring" type="number" step="1" value="{p['ring']}"></div>
  </div>
  <label for="points">Custom outline: r,z points in mm (only for "Custom")</label>
  <textarea id="points" name="points" rows="5">{e(p['points'])}</textarea>
  <p style="margin:12px 0 0"><button type="submit">Make pattern</button></p>
  <p class="hint">Gauge: crochet a small swatch, then count how many stitches and rounds fit in 10 cm.</p>
</form>"""


def render_design(p, errors=(), interactive=True):
    errors = list(errors)
    design = None
    if not errors:
        try:
            design = design_shape(p["shape"], p["size"], p["height"], p["sts"], p["rnds"], p["ring"], p["points"])
        except ValueError as ex:
            errors.append(str(ex))

    left = design_form(p) if interactive else (
        f'<section class="card"><h2>Settings</h2><p>{e(SHAPES[p["shape"]])}<br>'
        f'size {p["size"]:g} mm, height {p["height"]:g} mm<br>gauge {p["sts"]:g} stitches and '
        f'{p["rnds"]:g} rounds per 10 cm<br>magic ring {p["ring"]}</p></section>')

    if errors:
        right = '<div class="error">' + "<br>".join(e(x) for x in errors) + "</div>"
        return page("Design", f'<div class="grid2"><div>{left}</div><div>{right}</div></div>', "design", interactive)

    text = design.pattern_text()
    elements = parse_pattern(text)
    reports = check(elements)
    g = design.gauge
    stats = "".join(
        f'<div class="stat"><b>{v}</b><span>{k}</span></div>'
        for k, v in [("rounds", len(design.rounds)), ("stitches", design.total_stitches),
                     ("widest", f"{2 * design.profile.max_radius:.0f} mm"),
                     ("tall", f"{design.profile.height:.0f} mm"),
                     ("circle grows by", f"{g.flat_disc_increase:.2f}")])
    warns = ""
    if design.warnings:
        warns = '<div class="warn"><b>Check the shape</b><ul>' + "".join(
            f"<li>{e(w)}</li>" for w in design.warnings) + "</ul></div>"
    if not all(r.ok for r in reports):  # should never happen; the solver output is always checked
        warns += '<div class="error">The generated pattern failed its own check. Please report this.</div>'

    rows = "".join(
        f'<tr><td>{R.n}</td><td>{R.r:.1f}</td><td>{R.N}</td>'
        f'<td class="{"plus" if R.delta > 0 else "minus" if R.delta < 0 else ""}">'
        f'{"" if i == 0 else f"{R.delta:+d}" if R.delta else "0"}</td><td class="l">{e(R.text)}</td></tr>'
        for i, R in enumerate(design.rounds))

    right = f"""
<section class="card"><h2>Result</h2><div class="stats">{stats}</div>{warns}
  <div class="pics"><div>{side_view_svg(design)}<p class="hint" style="text-align:center">side view: one line per round</p></div>
  <div>{top_chart_svg(reports)}{_legend()}</div></div>
</section>
<section class="card"><h2>Written pattern</h2>
  <p class="hint">Worked in a continuous spiral in single crochet. Gauge {p['sts']:g} sts and {p['rnds']:g} rounds per 10 cm.</p>
  <pre class="pattern">{e(text)}</pre></section>
<section class="card"><h2>Round table</h2><div class="scroll"><table>
  <tr><th>Rnd</th><th>radius mm</th><th>sts</th><th>change</th><th class="l">instruction</th></tr>{rows}
</table></div></section>"""

    body = f'<div class="grid2"><div>{left}</div><div>{right}</div></div>' + guide_html(steps_data(elements, reports))
    return page("Design", body, "design", interactive)


# ---------------------------------------------------------------- check page


def render_check(text, interactive=True):
    form = ""
    if interactive:
        form = f"""
<form class="card" method="post" action="/check">
  <h2>Paste a pattern</h2>
  <p class="hint">One round per line, like <code>R3: [sc, inc] x6 (18)</code>. Lines without a round number are notes.</p>
  <textarea name="pattern" rows="12">{e(text)}</textarea>
  <p style="margin:12px 0 0"><button type="submit">Check it</button></p>
</form>"""
    try:
        elements = parse_pattern(text)
        reports = check(elements)
    except PatternError as ex:
        return page("Check", form + f'<div class="error">{e(str(ex))}</div>', "check", interactive)

    if not reports:
        return page("Check", form + '<div class="error">No rounds found. Start lines with R1:, R2: ...</div>',
                    "check", interactive)

    problems = sum(len(r.problems) for r in reports)
    verdict = (f'<p class="hint" style="color:var(--ok);font-weight:600">All {len(reports)} rounds check out.</p>'
               if not problems else
               f'<div class="error">Found {problems} problem(s). Fix them to see the step-by-step guide.</div>')

    def cell(v):
        return "-" if v is None else str(v)

    rows = ""
    for r in reports:
        status = '<td class="ok">OK</td>' if r.ok else '<td class="bad">problem</td>'
        probs = "" if r.ok else '<ul class="problems">' + "".join(f"<li>{e(p)}</li>" for p in r.problems) + "</ul>"
        rows += (f"<tr><td>R{r.number}</td><td>{cell(r.uses)}</td><td>{cell(r.makes)}</td>"
                 f"<td>{cell(r.expected)}</td>{status}<td class='l'>{e(r.text)}{probs}</td></tr>")

    results = f"""
<section class="card"><h2>Check results</h2>{verdict}
<div class="scroll"><table><tr><th>Round</th><th>uses</th><th>makes</th><th>says</th><th>result</th><th class="l">line</th></tr>
{rows}</table></div></section>"""
    chart = ""
    if all(r.ok for r in reports):
        chart = f'<section class="card"><h2>Chart</h2>{top_chart_svg(reports)}{_legend()}</section>'
    if not interactive:
        form = f'<section class="card"><h2>Pattern</h2><pre class="pattern">{e(text)}</pre></section>'
    guide = guide_html(steps_data(elements, reports)) if not problems else ""
    body = f'<div class="grid2"><div>{form}</div><div>{results}{chart}</div></div>' + guide
    return page("Check", body, "check", interactive)


# --------------------------------------------------------------- web server


class Handler(BaseHTTPRequestHandler):
    def _send(self, body, status=200):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        if url.path == "/":
            self._send(render_design(*read_params(q)))
        elif url.path == "/check":
            self._send(render_check(q.get("pattern", [EXAMPLE_PATTERN])[0]))
        else:
            self._send(page("Not found", "<p>Page not found. <a href='/'>Go home</a></p>"), 404)

    def do_POST(self):
        if urlparse(self.path).path != "/check":
            self._send(page("Not found", "<p>Page not found.</p>"), 404)
            return
        length = min(int(self.headers.get("Content-Length") or 0), 200_000)
        form = parse_qs(self.rfile.read(length).decode("utf-8", "replace"))
        self._send(render_check(form.get("pattern", [""])[0]))

    def log_message(self, *args):  # keep the terminal quiet
        pass


def make_server(port=8000):
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def serve(port=8000, open_browser=True):
    server = make_server(port)
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"Loop Logic is running at {url}")
    print("Press Ctrl+C to stop.")
    if open_browser:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
