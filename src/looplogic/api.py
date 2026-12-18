"""The phone app's connection to Python.

The phone app (the ``app/`` folder) runs this Python code inside the phone's
browser using Pyodide. JavaScript calls these two functions with a JSON string
and gets a JSON string back, so the two languages only ever exchange text.

    design(params_json) -> pattern, pictures and step-by-step data for a shape
    check_pattern(text) -> check results and step-by-step data for a pattern
"""

import json

from .checker import check
from .parser import PatternError, parse_pattern
from .render import side_view_svg, steps_data, top_chart_svg
from .solver import SHAPES, design_shape

LIMITS = {  # name: (default, smallest, largest)
    "size": (54.0, 10, 400),
    "height": (70.0, 10, 600),
    "sts": (16.0, 4, 60),
    "rnds": (18.0, 4, 60),
    "ring": (6, 3, 12),
}

NAMES = {"size": "Size", "height": "Height", "sts": "Stitches per 10 cm",
         "rnds": "Rounds per 10 cm", "ring": "Magic ring"}


def _read(params, key):
    default, lo, hi = LIMITS[key]
    raw = params.get(key, default)
    if raw in (None, ""):
        return default
    try:
        value = float(raw)
    except (TypeError, ValueError):
        raise ValueError(f"{NAMES[key]}: '{raw}' is not a number") from None
    if not lo <= value <= hi:
        raise ValueError(f"{NAMES[key]} should be between {lo} and {hi}")
    return int(value) if key == "ring" else value


def design(params_json):
    """Shape + gauge -> everything the Make screen shows."""
    try:
        p = json.loads(params_json)
        shape = p.get("shape", "ball")
        if shape not in SHAPES:
            raise ValueError(f"unknown shape '{shape}'")
        d = design_shape(shape, _read(p, "size"), _read(p, "height"), _read(p, "sts"),
                         _read(p, "rnds"), _read(p, "ring"), str(p.get("points", ""))[:4000])
    except ValueError as e:
        return json.dumps({"error": str(e)})

    text = d.pattern_text()
    elements = parse_pattern(text)
    reports = check(elements)
    g = d.gauge
    return json.dumps({
        "text": text,
        "warnings": d.warnings,
        "ok": all(r.ok for r in reports),
        "stats": {
            "rounds": len(d.rounds),
            "stitches": d.total_stitches,
            "width_mm": round(2 * d.profile.max_radius),
            "height_mm": round(d.profile.height),
            "grow": round(g.flat_disc_increase, 2),
        },
        "rounds": [{"n": R.n, "r": round(R.r, 1), "N": R.N, "delta": R.delta, "text": R.text}
                   for R in d.rounds],
        "side_svg": side_view_svg(d),
        "chart_svg": top_chart_svg(reports),
        "guide": steps_data(elements, reports),
    })


def check_pattern(text):
    """Pattern text -> everything the Check screen shows."""
    try:
        elements = parse_pattern(text[:20000])
        reports = check(elements)
    except PatternError as e:
        return json.dumps({"error": str(e)})
    if not reports:
        return json.dumps({"error": "No rounds found. Start each round with R1:, R2: and so on."})
    problems = sum(len(r.problems) for r in reports)
    return json.dumps({
        "problems": problems,
        "rounds": [{"n": r.number, "line": r.line_no, "text": r.text, "uses": r.uses,
                    "makes": r.makes, "expected": r.expected, "ok": r.ok, "problems": r.problems}
                   for r in reports],
        "chart_svg": top_chart_svg(reports) if not problems else "",
        "guide": steps_data(elements, reports) if not problems else None,
    })
