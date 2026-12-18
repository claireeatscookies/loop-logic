"""Drawings and step-by-step data, shared by the desktop web app and the phone app.

Pure Python with no web-server code, so it also runs inside a phone's browser (Pyodide).
"""

import math

from .parser import Note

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
