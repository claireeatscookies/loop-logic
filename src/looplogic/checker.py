"""Check a pattern round by round.

For every round we count:

* how many stitches of the previous round it USES   (should equal the previous round's size)
* how many new stitches it MAKES                     (should equal the number in brackets)

If either number is off, the pattern has a mistake.
"""

from dataclasses import dataclass, field
from typing import List, Optional

from .parser import AROUND, Note, PatternError, Round


@dataclass
class RoundReport:
    number: int
    line_no: int
    text: str
    previous: Optional[int]  # stitches in the previous round (None before round 1)
    uses: Optional[int]  # stitches used from the previous round (None for a magic ring)
    makes: Optional[int]  # stitches this round really makes
    expected: Optional[int]  # what the pattern says it makes
    stitches: list = field(default_factory=list)  # the round written out stitch by stitch
    problems: List[str] = field(default_factory=list)

    @property
    def ok(self):
        return not self.problems


def expand(items, available=None):
    """Write a round out as a flat list of stitches.

    ``available`` is the number of stitches in the previous round. It is needed
    for 'around', which means "keep repeating until you get back to the start".
    """
    out = []
    for item in items:
        if item.stitch is not None:
            unit = [item.stitch] * item.count
        else:
            unit = expand(item.group, None) * item.count

        if item.repeat == AROUND:
            if available is None:
                raise PatternError("'around' can't be used here: there is no previous round to go around")
            remaining = available - sum(s.uses for s in out)
            per_repeat = sum(s.uses for s in unit)
            if per_repeat == 0 or remaining <= 0 or remaining % per_repeat:
                raise PatternError(
                    f"can't repeat that evenly around the {remaining} stitches that are left"
                )
            out.extend(unit * (remaining // per_repeat))
        else:
            out.extend(unit * item.repeat)
    return out


def check(elements):
    """Check every round. Returns one RoundReport per round (R5-7 gives three reports)."""
    reports = []
    previous = None
    last_number = 0

    for element in elements:
        if isinstance(element, Note):
            continue
        assert isinstance(element, Round)
        for number in range(element.start, element.end + 1):
            report = RoundReport(
                number=number,
                line_no=element.line_no,
                text=element.text,
                previous=previous,
                uses=None,
                makes=None,
                expected=element.expected,
            )
            if number != last_number + 1:
                report.problems.append(f"round numbers jump from {last_number} to {number}")
            last_number = number

            try:
                if element.error:
                    raise PatternError(element.error)
                stitches = expand(element.items, None if element.magic_ring else previous)
            except PatternError as e:
                report.problems.append(e.message)
                reports.append(report)
                if element.expected is not None:
                    previous = element.expected
                continue

            report.stitches = stitches
            report.makes = sum(s.makes for s in stitches)
            uses = sum(s.uses for s in stitches)

            if not element.magic_ring:
                report.uses = uses
                if previous is None:
                    report.problems.append(
                        "the first round should start in a magic ring, like 'R1: 6 sc in MR (6)'"
                    )
                elif uses < previous:
                    report.problems.append(
                        f"uses only {uses} of the {previous} stitches from the last round "
                        f"({previous - uses} left unworked)"
                    )
                elif uses > previous:
                    report.problems.append(
                        f"needs {uses} stitches, but the last round only has {previous}"
                    )

            if element.expected is not None and report.makes != element.expected:
                report.problems.append(
                    f"makes {report.makes} stitches, but the pattern says ({element.expected})"
                )

            reports.append(report)
            # The next round is worked into the stitches this round really made.
            previous = report.makes

    return reports
