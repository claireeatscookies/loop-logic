"""Generate patterns from math.

The idea: a crocheted ball is made of rings (rounds) stacked on top of each
other. If we know how big each ring should be, we know how many stitches it
needs, because the number of stitches is the ring's circumference measured in
stitch widths.

For a sphere whose widest round (the equator) has ``E`` stitches:

* radius                    r = E / (2*pi)                 (in stitch widths)
* half the way around it    pi * r                         (top to bottom)
* number of rounds          n = pi * r / row_height
* round i sits at angle     theta_i = pi * (i - 0.5) / n   (0 = top, pi = bottom)
* stitches in round i       E * sin(theta_i)

We then round each count to a multiple of 6, because increases and decreases
are easiest to spread evenly that way.
"""

import math


def _round_half_up(x):
    return int(math.floor(x + 0.5))


def sphere_counts(equator=36, row_height=1.0, step=6, start=6):
    """Stitch count of every round of a ball. Returns a list like [6, 12, 18, ...]."""
    if equator < start or equator % step:
        raise ValueError(f"equator must be a multiple of {step} and at least {start}")
    if row_height <= 0:
        raise ValueError("row_height must be positive")

    radius = equator / (2 * math.pi)
    n = max(3, _round_half_up(math.pi * radius / row_height))
    counts = []
    for i in range(1, n + 1):
        j = min(i, n + 1 - i)  # count from the nearer end so top and bottom match exactly
        theta = math.pi * (j - 0.5) / n
        exact = equator * math.sin(theta)
        counts.append(max(start, _round_half_up(exact / step) * step))
    check_workable(counts)
    return counts


def check_workable(counts):
    """A round can at most double (inc in every stitch) or halve (dec all around)."""
    for i in range(1, len(counts)):
        prev, cur = counts[i - 1], counts[i]
        if cur > 2 * prev or 2 * cur < prev:
            raise ValueError(
                f"round {i + 1} jumps from {prev} to {cur} stitches, which can't be crocheted; "
                "try a smaller row height"
            )


def _spread(total, groups):
    """Split `total` stitches into `groups` pieces whose sizes differ by at most 1,
    with the bigger pieces spread out instead of bunched together."""
    base, extra = divmod(total, groups)
    return [base + ((g + 1) * extra // groups - g * extra // groups) for g in range(groups)]


def _piece(sc_count, special):
    if sc_count == 0:
        return special
    if sc_count == 1:
        return f"sc, {special}"
    return f"{sc_count} sc, {special}"


def transition(prev, cur):
    """Instructions that turn a round of `prev` stitches into one of `cur` stitches.

    >>> transition(18, 24)
    '[2 sc, inc] x6'
    """
    if cur == prev:
        return "sc around"
    if cur > prev:
        changes = cur - prev
        if changes > prev:
            raise ValueError(f"can't grow from {prev} to {cur} stitches in one round")
        pieces = [_piece(size - 1, "inc") for size in _spread(prev, changes)]
    else:
        changes = prev - cur
        if 2 * changes > prev:
            raise ValueError(f"can't shrink from {prev} to {cur} stitches in one round")
        pieces = [_piece(size - 2, "dec") for size in _spread(prev, changes)]

    # Squash identical pieces that follow each other: "inc, inc, inc" -> "inc x3"
    parts = []
    i = 0
    while i < len(pieces):
        j = i
        while j < len(pieces) and pieces[j] == pieces[i]:
            j += 1
        run = j - i
        if run == 1:
            parts.append(pieces[i])
        elif "," in pieces[i]:
            parts.append(f"[{pieces[i]}] x{run}")
        else:
            parts.append(f"{pieces[i]} x{run}")
        i = j
    return ", ".join(parts)


def pattern_from_counts(counts, closing_note="Stuff firmly, fasten off and close the hole."):
    """Write a full pattern (a list of lines) from a list of stitch counts."""
    check_workable(counts)
    lines = [f"R1: {counts[0]} sc in MR ({counts[0]})"]
    i = 1
    while i < len(counts):
        prev, cur = counts[i - 1], counts[i]
        if cur == prev:
            j = i
            while j + 1 < len(counts) and counts[j + 1] == cur:
                j += 1
            label = f"R{i + 1}" if j == i else f"R{i + 1}-{j + 1}"
            lines.append(f"{label}: sc around ({cur})")
            i = j + 1
        else:
            lines.append(f"R{i + 1}: {transition(prev, cur)} ({cur})")
            i += 1
    if closing_note:
        lines.append(closing_note)
    return lines


def sphere_pattern(equator=36, row_height=1.0):
    return pattern_from_counts(sphere_counts(equator, row_height))
