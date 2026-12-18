"""Tests for the web pages and the little web server."""
import json
import re
import threading
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

from looplogic import check, parse_pattern
from looplogic.web import DEFAULTS, make_server, read_params, render_check, render_design, steps_data

EXAMPLES = Path(__file__).parent.parent / "examples"


def guide_json(page):
    m = re.search(r'<script type="application/json" id="guide-data">(.*?)</script>', page, re.S)
    return json.loads(m.group(1).replace("<\\/", "</")) if m else None


def test_design_page_has_everything():
    page = render_design(dict(DEFAULTS))
    assert "Written pattern" in page and "<svg" in page
    data = guide_json(page)
    assert data["rounds"][0]["into"] is None  # round 1 goes into the magic ring
    assert data["rounds"][1]["steps"][-1]["made"] == data["rounds"][1]["makes"]


def test_steps_count_up_correctly():
    text = (EXAMPLES / "ball.txt").read_text()
    elements = parse_pattern(text)
    data = steps_data(elements, check(elements))
    assert len(data["rounds"]) == 17
    r3 = data["rounds"][2]
    assert [s["made"] for s in r3["steps"]][-1] == 18
    assert r3["steps"][-1]["start"] == 11  # last stitch goes into stitch 12 of round 2
    assert any("Stuff" in n for r in data["rounds"] for n in r["notes"])
    assert data["after"] == ["Fasten off and close the hole."]


def test_check_page_shows_problems_and_hides_guide():
    page = render_check((EXAMPLES / "mistakes.txt").read_text())
    assert "Did you mean" in page and "problem" in page
    assert guide_json(page) is None


def test_html_is_escaped():
    page = render_check("R1: 6 sc in MR (6)\n<script>alert(1)</script>")
    assert "<script>alert(1)</script>" not in page


def test_bad_numbers_show_an_error():
    params, errors = read_params({"size": ["abc"], "sts": ["999"]})
    assert len(errors) == 2
    assert "not a number" in render_design(params, errors)


def test_static_page_has_no_navigation():
    assert "<nav>" not in render_design(dict(DEFAULTS), interactive=False)
    assert "<nav>" not in render_check("R1: 6 sc in MR (6)", interactive=False)


@pytest.fixture
def server():
    srv = make_server(0)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def test_server_pages(server):
    with urllib.request.urlopen(server + "/?shape=egg&size=40&height=60") as r:
        assert r.status == 200 and "Written pattern" in r.read().decode()
    body = urllib.parse.urlencode({"pattern": "R1: 6 sc in MR (6)\nR2: inc x6 (12)"}).encode()
    with urllib.request.urlopen(server + "/check", data=body) as r:
        assert "All 2 rounds check out" in r.read().decode()
