"""Tests for the Stitch Solver (shape -> pattern)."""
import math

import pytest

from looplogic import check, parse_pattern
from looplogic.solver import (
    Gauge, Profile, ball_profile, cone_profile, design_shape, dome_profile, egg_profile,
    make_pattern, notation, ops_for, tally,
)


def gap_spread(ops, tok):
    idx = [i for i, o in enumerate(ops) if o == tok]
    if len(idx) < 2:
        return 0
    gaps = [(idx[(i + 1) % len(idx)] - v) % len(ops) for i, v in enumerate(idx)]
    return max(gaps) - min(gaps)


@pytest.mark.parametrize("prev, new", [(6, 12), (12, 18), (30, 36), (28, 34), (36, 30), (24, 13), (20, 20), (41, 47)])
def test_stitch_conservation(prev, new):
    assert tally(ops_for(prev, new, 3)) == (prev, new)


@pytest.mark.parametrize("prev, new, tok", [(30, 36, "inc"), (28, 34, "inc"), (42, 55, "inc"), (36, 30, "dec"), (50, 33, "dec")])
def test_even_spacing(prev, new, tok):
    assert gap_spread(ops_for(prev, new, 0), tok) <= 1


def test_flat_circle_grows_by_two_pi():
    assert math.isclose(Gauge.from_swatch(16, 16).flat_disc_increase, 2 * math.pi)
    assert math.isclose(Gauge.from_swatch(16, 18).flat_disc_increase, 2 * math.pi * 16 / 18)


def test_same_counts_as_the_original_solver():
    # Numbers produced by the original C++/JavaScript/Python Stitch Solver.
    d = make_pattern(Profile(ball_profile(54)), Gauge.from_swatch(16, 18), 6)
    assert [r.N for r in d.rounds] == [6, 11, 16, 20, 23, 25, 27, 27, 26, 23, 20, 16, 12, 6, 3]
    assert d.warnings == []
    d = make_pattern(Profile(ball_profile(80, 16)), Gauge.from_swatch(20, 22), 6)
    assert [r.N for r in d.rounds] == [6, 11, 17, 22, 27, 32, 36, 40, 43, 45, 48, 49, 50, 50, 50,
                                       49, 47, 44, 42, 38, 34, 30, 25, 20, 15, 9, 5]


def test_crease_warning():
    corner = Profile([(0, 0), (45, 3), (45, 80)])  # flat brim meeting a straight wall
    assert any("crease" in w for w in make_pattern(corner, Gauge.from_swatch(16, 18)).warnings)
    assert make_pattern(Profile(ball_profile(60, 16)), Gauge.from_swatch(16, 18)).warnings == []


def test_pointy_tip_warning():
    d = design_shape("cone", 60, 70)
    assert any("pointy" in w for w in d.warnings)


@pytest.mark.parametrize("ops, text", [
    (ops_for(30, 36, 0), "[inc, 4 sc] x6"),
    (ops_for(24, 24, 0), "sc around"),
    (ops_for(6, 12, 0), "inc x6"),
    (ops_for(12, 6, 0), "dec x6"),
])
def test_notation(ops, text):
    assert notation(ops) == text


@pytest.mark.parametrize("shape, size, height, sts, rnds", [
    ("ball", 54, 0, 16, 18), ("ball", 100, 0, 22, 24), ("ball", 30, 0, 14, 14),
    ("egg", 40, 60, 16, 18), ("cone", 50, 90, 18, 20), ("dome", 80, 0, 16, 18),
])
def test_every_generated_pattern_passes_the_checker(shape, size, height, sts, rnds):
    d = design_shape(shape, size, height or 70, sts, rnds)
    reports = check(parse_pattern(d.pattern_text()))
    assert all(r.ok for r in reports), [r.problems for r in reports if not r.ok]
    assert [r.makes for r in reports] == [r.N for r in d.rounds]


def test_custom_points_and_errors():
    d = design_shape("custom", points="0,0\n20,10\n20,40\n0,50")
    assert len(d.rounds) > 5
    with pytest.raises(ValueError):
        design_shape("custom", points="0,0 oops")
    with pytest.raises(ValueError):
        design_shape("triangle")
    with pytest.raises(ValueError):
        design_shape(ring=1)


def test_shapes_have_points():
    for pts in (ball_profile(50), egg_profile(40, 60), cone_profile(40, 60), dome_profile(60)):
        assert len(pts) >= 3 and all(r >= 0 for r, _ in pts)
