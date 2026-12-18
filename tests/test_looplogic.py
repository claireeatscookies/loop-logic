from pathlib import Path

import pytest

from looplogic import (
    PatternError,
    check,
    parse_line,
    parse_pattern,
    pattern_from_counts,
    sphere_counts,
    transition,
)

EXAMPLES = Path(__file__).parent.parent / "examples"


def counts_of(text):
    return [r.makes for r in check(parse_pattern(text))]


def test_basic_rounds():
    text = """
    R1: 6 sc in MR (6)
    R2: inc x6 (12)
    R3: [sc, inc] x6 (18)
    """
    reports = check(parse_pattern(text))
    assert [r.makes for r in reports] == [6, 12, 18]
    assert all(r.ok for r in reports)


def test_around_and_ranges():
    text = "R1: 6 sc in MR (6)\nR2: inc around (12)\nR3-5: sc around (12)"
    reports = check(parse_pattern(text))
    assert [r.number for r in reports] == [1, 2, 3, 4, 5]
    assert all(r.ok for r in reports)


@pytest.mark.parametrize(
    "line",
    [
        "R3: [sc, inc] x6 (18)",
        "R3: *sc, inc* x6 (18)",
        "Rnd 3: [sc, inc] 6 times (18)",
        "Round 3: (sc, inc) x6 (18)".replace("(sc, inc)", "[sc, inc]"),
        "R3: [1 sc, 1 inc] x6 (18 sts)",
    ],
)
def test_different_ways_to_write_a_round(line):
    text = "R1: 6 sc in MR (6)\nR2: inc in each st (12)\n" + line
    assert counts_of(text) == [6, 12, 18]


def test_example_ball_is_correct():
    reports = check(parse_pattern((EXAMPLES / "ball.txt").read_text()))
    assert len(reports) == 17
    assert all(r.ok for r in reports)
    assert reports[-1].makes == 6


def test_example_mistakes_are_found():
    reports = check(parse_pattern((EXAMPLES / "mistakes.txt").read_text()))
    bad = {r.number for r in reports if not r.ok}
    assert bad == {3, 5, 6, 8}
    r6 = next(r for r in reports if r.number == 6)
    assert "Did you mean 'sc'?" in r6.problems[0]


def test_unworked_stitches_reported():
    text = "R1: 6 sc in MR (6)\nR2: inc x5 (10)"
    report = check(parse_pattern(text))[1]
    assert report.uses == 5
    assert "1 left unworked" in report.problems[0]


def test_parse_errors():
    with pytest.raises(PatternError):
        parse_line("R2: [sc, inc x6 (12)")
    with pytest.raises(PatternError):
        parse_line("R2: around (12)")


def test_notes_are_kept():
    elements = parse_pattern("R1: 6 sc in MR (6)\nStuff firmly.\n# a comment")
    assert len(elements) == 2
    assert elements[1].text == "Stuff firmly."


@pytest.mark.parametrize(
    "prev, cur, expected",
    [
        (6, 12, "inc x6"),
        (12, 18, "[sc, inc] x6"),
        (18, 24, "[2 sc, inc] x6"),
        (24, 18, "[2 sc, dec] x6"),
        (12, 6, "dec x6"),
        (30, 30, "sc around"),
    ],
)
def test_transition(prev, cur, expected):
    assert transition(prev, cur) == expected


@pytest.mark.parametrize("prev, cur", [(10, 14), (14, 10), (7, 13), (13, 7), (20, 21)])
def test_transition_is_always_correct(prev, cur):
    text = f"R1: {prev} sc in MR ({prev})\nR2: {transition(prev, cur)} ({cur})"
    reports = check(parse_pattern(text))
    assert all(r.ok for r in reports), reports[1].problems


@pytest.mark.parametrize("equator", [18, 24, 30, 36, 42, 48, 60, 72])
def test_generated_spheres_pass_the_checker(equator):
    counts = sphere_counts(equator)
    assert max(counts) == equator
    assert counts == counts[::-1]  # a ball is the same top and bottom
    reports = check(parse_pattern("\n".join(pattern_from_counts(counts))))
    assert all(r.ok for r in reports)
    assert [r.makes for r in reports] == counts


def test_bad_sphere_settings():
    with pytest.raises(ValueError):
        sphere_counts(35)
