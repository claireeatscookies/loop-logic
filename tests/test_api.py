"""Tests for the functions the phone app calls (looplogic.api)."""
import json
from pathlib import Path

from looplogic import api

EXAMPLES = Path(__file__).parent.parent / "examples"


def test_design_returns_everything_the_app_needs():
    r = json.loads(api.design(json.dumps({"shape": "egg", "size": "40", "height": "60"})))
    assert r["ok"] and r["text"].startswith("R1: 6 sc in MR (6)")
    assert set(r["stats"]) == {"rounds", "stitches", "width_mm", "height_mm", "grow"}
    assert r["side_svg"].startswith("<svg") and r["chart_svg"].startswith("<svg")
    assert len(r["guide"]["rounds"]) == r["stats"]["rounds"]


def test_design_rejects_bad_input():
    assert "not a number" in json.loads(api.design(json.dumps({"size": "big"})))["error"]
    assert "between" in json.loads(api.design(json.dumps({"sts": 500})))["error"]
    assert "unknown shape" in json.loads(api.design(json.dumps({"shape": "star"})))["error"]
    assert "error" in json.loads(api.design(json.dumps({"shape": "custom", "points": "nope"})))


def test_check_pattern_good_and_bad():
    good = json.loads(api.check_pattern((EXAMPLES / "ball.txt").read_text()))
    assert good["problems"] == 0 and good["guide"]["rounds"]
    bad = json.loads(api.check_pattern((EXAMPLES / "mistakes.txt").read_text()))
    assert bad["problems"] == 5 and bad["guide"] is None
    assert "error" in json.loads(api.check_pattern("just some words"))


def test_phone_app_lists_every_python_file_it_needs():
    """The app loads Python files by name; make sure the list matches what api.py imports."""
    root = Path(__file__).parent.parent
    app_js = (root / "app" / "app.js").read_text()
    sw_js = (root / "app" / "sw.js").read_text()
    needed = ["__init__", "stitches", "parser", "checker", "shapes", "solver", "render", "api"]
    for name in needed:
        assert f"'{name}'" in app_js and f"'{name}'" in sw_js
        assert (root / "src" / "looplogic" / f"{name}.py").exists()
