"""Stitch Solver: turn a shape into a crochet pattern.

    N(s) = 2*pi*r(s) / w

A crocheted round is a circle, so the number of stitches in it is its
circumference divided by the width of one stitch.

The important part is ``s``. Rounds are placed along the SURFACE of the shape
(its arc length), not along the vertical axis, because each round of stitches
is one stitch-height further along the fabric. Near the start of a ball the
surface is almost flat, so ``r(s) ~ s`` and each round grows by

    dN = 2*pi*h / w

stitches. When a stitch is about as tall as it is wide (h == w) that is
2*pi = 6.28..., which is why amigurumi circles increase by 6 every round.

Pipeline:  Gauge + Profile -> solve() -> ops_for() -> notation() -> pattern lines

This is a Python port of the C++/JavaScript Stitch Solver. It produces the
same stitch counts and the same stitch order; only the written notation is
changed to the style the Loop Logic checker reads, so every generated pattern
can be checked automatically.
"""

import bisect
import math
from dataclasses import dataclass, field
from typing import List, Tuple

MAX_ROUNDS = 90

# Crease threshold, as a jump in dr/ds between consecutive rounds. dr/ds is the
# cosine of the profile angle, so this does not depend on the gauge. Measured:
# smooth spheres peak around 0.18-0.25; a flat brim meeting a vertical wall
# hits 0.88. 0.6 separates them with room on both sides.
#
# Don't test the integer stitch changes instead: rounding alone makes them
# wobble (5, 6, 5, 6 on a perfectly smooth cone), so that would be noise.
CREASE_SLOPE_JUMP = 0.6

Point = Tuple[float, float]  # (r, z): radius from the centre line, height


# ------------------------------------------------------------------ gauge


@dataclass(frozen=True)
class Gauge:
    w: float  # stitch width, mm
    h: float  # round height, mm

    @classmethod
    def from_swatch(cls, sts_per_10cm, rnds_per_10cm):
        """From a swatch: stitches and rounds counted over 10 cm."""
        if sts_per_10cm <= 0 or rnds_per_10cm <= 0:
            raise ValueError("gauge numbers must be positive")
        return cls(100.0 / sts_per_10cm, 100.0 / rnds_per_10cm)

    @property
    def flat_disc_increase(self):
        """Stitches a FLAT circle gains per round. Equals 2*pi when h == w."""
        return 2.0 * math.pi * self.h / self.w


# --------------------------------------------------------------- geometry


class Profile:
    """The outline of half the shape, measured along its surface (arc length)."""

    def __init__(self, pts):
        pts = [(float(r), float(z)) for r, z in pts]
        if len(pts) < 2:
            raise ValueError("a profile needs at least 2 points")
        if any(r < 0 for r, _ in pts):
            raise ValueError("radius can't be negative")
        self.pts = sorted(pts, key=lambda p: p[1])  # (r, z), by height
        self.cum = [0.0]
        for (r0, z0), (r1, z1) in zip(self.pts, self.pts[1:]):
            self.cum.append(self.cum[-1] + math.hypot(z1 - z0, r1 - r0))
        self.length = self.cum[-1]

    def at(self, s):
        """Radius and height at arc length s along the surface."""
        if s <= 0.0:
            return self.pts[0]
        if s >= self.length:
            return self.pts[-1]
        i = bisect.bisect_right(self.cum, s) - 1
        seg = self.cum[i + 1] - self.cum[i]
        t = (s - self.cum[i]) / seg if seg > 0 else 0.0
        (r0, z0), (r1, z1) = self.pts[i], self.pts[i + 1]
        return (r0 + (r1 - r0) * t, z0 + (z1 - z0) * t)

    @property
    def max_radius(self):
        return max(r for r, _ in self.pts)

    @property
    def height(self):
        return self.pts[-1][1] - self.pts[0][1]


# ----------------------------------------------------------------- solver


@dataclass
class SolvedRound:
    n: int
    s: float  # arc length where the round sits, mm
    r: float  # radius there, mm
    z: float  # height there, mm
    N: int  # stitches in this round
    ideal: float  # 2*pi*r/w before rounding
    delta: int = 0  # N minus the previous round's N
    clamped: bool = False
    ops: List[str] = field(default_factory=list)  # 'sc' / 'inc' / 'dec'
    text: str = ""  # written instruction, e.g. "[inc, 4 sc] x6"


@dataclass
class Design:
    rounds: List[SolvedRound]
    warnings: List[str]
    gauge: Gauge
    profile: Profile
    ring: int

    @property
    def total_stitches(self):
        return sum(r.N for r in self.rounds)

    @property
    def closes(self):
        """True when the shape narrows back down at the end (like a ball)."""
        if len(self.rounds) < 3:
            return False
        peak = max(r.N for r in self.rounds)
        return self.rounds[-1].N <= 2 * self.ring and self.rounds[-1].N < peak / 2

    def pattern_lines(self):
        """The written pattern, one line per round (plain rounds merged into ranges)."""
        lines = []
        rounds = self.rounds
        i = 0
        while i < len(rounds):
            R = rounds[i]
            if i == 0:
                lines.append(f"R1: {R.N} sc in MR ({R.N})")
                i += 1
                continue
            if R.text == "sc around":
                j = i
                while j + 1 < len(rounds) and rounds[j + 1].text == "sc around":
                    j += 1
                label = f"R{R.n}" if j == i else f"R{R.n}-{rounds[j].n}"
                lines.append(f"{label}: sc around ({R.N})")
                i = j + 1
                continue
            lines.append(f"R{R.n}: {R.text} ({R.N})")
            i += 1
        if self.closes and len(lines) > 2:
            lines.insert(len(lines) - 1, "Stuff the piece firmly before the last round.")
            lines.append("Fasten off, weave the tail through the last stitches and pull the hole closed.")
        else:
            lines.append("Fasten off, leaving a tail for sewing.")
        return lines

    def pattern_text(self):
        return "\n".join(self.pattern_lines())


def solve(prof, g, ring=6):
    """Stitch count for every round, plus warnings about the shape."""
    rounds = []
    warnings = []
    prev_n = None
    prev_r = 0.0
    prev_slope = None

    n = 1
    while n * g.h <= prof.length + 1e-9 and n <= MAX_ROUNDS:
        r, z = prof.at(n * g.h)
        ideal = 2.0 * math.pi * r / g.w
        N = ring if n == 1 else max(3, _round_half_even(ideal))
        clamped = False

        # The hook cap: at most every stitch an increase (doubles the count),
        # at most every pair a decrease (halves it). Clamping at the closing
        # end is normal; that's how a ball finishes.
        if prev_n is not None:
            max_up, max_down = prev_n, prev_n // 2
            if N - prev_n > max_up:
                N, clamped = prev_n + max_up, True
            if prev_n - N > max_down:
                N, clamped = prev_n - max_down, True

        rd = SolvedRound(n=n, s=n * g.h, r=r, z=z, N=N, ideal=ideal, clamped=clamped,
                         delta=0 if prev_n is None else N - prev_n)

        if prev_n is not None:
            slope = (r - prev_r) / g.h  # dr/ds, between -1 and 1
            if prev_slope is not None and abs(slope - prev_slope) > CREASE_SLOPE_JUMP:
                warnings.append(
                    f"Round {n}: the shape turns sharply here (dr/ds goes {prev_slope:.2f} "
                    f"to {slope:.2f}), so the fabric will crease. Round the corner off.")
            prev_slope = slope

        prev_r, prev_n = r, N
        rounds.append(rd)
        n += 1

    if len(rounds) > 1 and rounds[1].N < ring and rounds[1].r > rounds[0].r:
        warnings.append(
            f"Round 2 needs only {rounds[1].N} stitches, fewer than the {ring}-stitch magic ring: "
            f"the tip is very pointy. Try a smaller magic ring.")
    hard = [r.n for r in rounds if r.clamped and r.ideal > ring]
    if hard:
        warnings.append("Hook limit reached at round(s) " + ", ".join(map(str, hard)) +
                        ": the shape can't be crocheted at this gauge.")
    if len(rounds) >= MAX_ROUNDS:
        warnings.append(f"The shape needs more than {MAX_ROUNDS} rounds at this gauge; it was cut off.")

    return Design(rounds=rounds, warnings=warnings, gauge=g, profile=prof, ring=ring)


def _round_half_even(x):
    # Python's round() rounds halves to even, like the original solver.py.
    return int(round(x))


# ------------------------------------------------- spreading inc and dec


def ops_for(prev_n, N, phase=0):
    """The stitches of one round, with increases or decreases spread evenly.

    Uses Bresenham's line algorithm (marks at floor(i * total / d)). ``phase``
    rotates the start so increases don't stack in a column; stacked increases
    turn a circle into a hexagon.
    """
    d = N - prev_n
    if d == 0:
        return ["sc"] * N
    if d > 0:
        marks = {i * prev_n // d for i in range(d)}
        return ["inc" if (j + phase) % prev_n in marks else "sc" for j in range(prev_n)]
    dd = -d
    op_count = prev_n - dd
    marks = {k * op_count // dd for k in range(dd)}
    return ["dec" if (j + phase) % op_count in marks else "sc" for j in range(op_count)]


def tally(ops):
    """(stitches used from the last round, stitches made)."""
    cost = {"sc": (1, 1), "inc": (1, 2), "dec": (2, 1)}
    return sum(cost[o][0] for o in ops), sum(cost[o][1] for o in ops)


# ------------------------------------------------------- written notation


def _runs(ops):
    out = []
    for o in ops:
        if out and out[-1][0] == o:
            out[-1][1] += 1
        else:
            out.append([o, 1])
    return out


def _fmt(ops):
    parts = []
    for op, k in _runs(ops):
        if k == 1:
            parts.append(op)
        elif op == "sc":
            parts.append(f"{k} sc")
        else:
            parts.append(f"{op} x{k}")
    return parts


def notation(ops):
    """Write a round in short form, e.g. "sc, [inc, 4 sc] x5, inc, 3 sc".

    Looks for the repeating block that makes the shortest instruction,
    allowing a few stitches before and after it.
    """
    if not ops:
        return ""
    if all(o == "sc" for o in ops):
        return "sc around"
    best = ", ".join(_fmt(ops))
    n = len(ops)
    for p in range(2, n // 2 + 1):
        for a in range(p):
            core = ops[a:a + p]
            if len(_runs(core)) < 2:
                continue
            k = 1
            while a + (k + 1) * p <= n and ops[a + k * p:a + (k + 1) * p] == core:
                k += 1
            if k < 2:
                continue
            parts = _fmt(ops[:a]) + [f"[{', '.join(_fmt(core))}] x{k}"] + _fmt(ops[a + k * p:])
            text = ", ".join(parts)
            if len(text) < len(best):
                best = text
    return best


# ------------------------------------------------------- whole pipeline


def make_pattern(prof, g, ring=6):
    """Solve the shape and write out every round."""
    design = solve(prof, g, ring)
    phase = 0
    for i, R in enumerate(design.rounds):
        if i == 0:
            R.ops = ["sc"] * R.N
            R.text = f"{R.N} sc in MR"
            continue
        prev = design.rounds[i - 1].N
        changes = abs(R.delta)
        base = prev if R.delta >= 0 else prev - changes
        R.ops = ops_for(prev, R.N, phase % base if base > 0 else 0)
        R.text = notation(R.ops)
        phase += max(1, base // (2 * changes)) if changes else 1
    return design


# ----------------------------------------------------------------- shapes


def ball_profile(diameter, n=8):
    R = diameter / 2.0
    return [(R * math.sin(math.pi * i / n), R - R * math.cos(math.pi * i / n)) for i in range(n + 1)]


def egg_profile(width, height, n=12):
    """An egg: a stretched ball that is a little fatter at the bottom."""
    pts = []
    for i in range(n + 1):
        t = math.pi * i / n
        r = (width / 2.0) * math.sin(t) * (1 + 0.12 * math.cos(t))
        z = (height / 2.0) * (1 - math.cos(t))
        pts.append((max(0.0, r), z))
    return pts


def cone_profile(base_diameter, height, n=6):
    """Starts at the tip and opens out (a hat, an ear, a carrot)."""
    R = base_diameter / 2.0
    return [(R * i / n, height * i / n) for i in range(n + 1)]


def dome_profile(diameter, wall=8.0, n=6):
    """Half a ball with a short straight wall: a bowl, a hat, a jellyfish."""
    R = diameter / 2.0
    pts = [(R * math.sin(math.pi / 2 * i / n), R - R * math.cos(math.pi / 2 * i / n)) for i in range(n + 1)]
    if wall > 0:
        pts.append((R, R + wall))
    return pts


def parse_points(text):
    """Read 'r,z' pairs, one per line or separated by spaces/semicolons."""
    pts = []
    for chunk in text.replace(";", "\n").split():
        try:
            r, z = (float(v) for v in chunk.split(","))
        except ValueError:
            raise ValueError(f"can't read point '{chunk}', write it like 10,25") from None
        pts.append((r, z))
    return pts


SHAPES = {
    "ball": "Ball: size = diameter",
    "egg": "Egg: size = width, plus height",
    "cone": "Cone: size = diameter of the open end, plus height",
    "dome": "Dome / bowl: size = diameter",
    "custom": "Custom: your own outline points (r,z) in mm",
}


def shape_profile(shape, size=54.0, height=70.0, points=""):
    if shape == "ball":
        return ball_profile(size)
    if shape == "egg":
        return egg_profile(size, height)
    if shape == "cone":
        return cone_profile(size, height)
    if shape == "dome":
        return dome_profile(size)
    if shape == "custom":
        return parse_points(points)
    raise ValueError(f"unknown shape '{shape}'; choose from {', '.join(SHAPES)}")


def design_shape(shape="ball", size=54.0, height=70.0, sts=16.0, rnds=18.0, ring=6, points=""):
    """One call that does everything: shape name + gauge -> Design."""
    if not 3 <= ring <= 12:
        raise ValueError("the magic ring should have 3 to 12 stitches")
    return make_pattern(Profile(shape_profile(shape, size, height, points)),
                        Gauge.from_swatch(sts, rnds), ring)
