"""The stitches Loop Logic knows about.

Every stitch is described by two numbers:

* ``uses``  - how many stitches of the PREVIOUS round it is worked into
* ``makes`` - how many NEW stitches it creates for the NEXT round

With just these two numbers we can check a whole pattern.
For example an increase (``inc``) uses 1 stitch and makes 2,
so a round of ``inc x6`` uses 6 stitches and makes 12.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Stitch:
    name: str
    description: str
    uses: int
    makes: int


STITCHES = {
    s.name: s
    for s in [
        Stitch("sc", "single crochet", uses=1, makes=1),
        Stitch("hdc", "half double crochet", uses=1, makes=1),
        Stitch("dc", "double crochet", uses=1, makes=1),
        Stitch("tr", "treble crochet", uses=1, makes=1),
        Stitch("inc", "increase: 2 single crochets in the same stitch", uses=1, makes=2),
        Stitch("dec", "decrease: single crochet 2 stitches together", uses=2, makes=1),
    ]
}

# Other names people use for the same stitch.
ALIASES = {
    "sc2tog": "dec",
    "invdec": "dec",
    "hdcs": "hdc",
    "scs": "sc",
    "dcs": "dc",
}


def lookup(word):
    """Return the Stitch for a word like 'sc' or 'SC2TOG'. Raises KeyError if unknown."""
    key = word.lower()
    key = ALIASES.get(key, key)
    return STITCHES[key]


def known_names():
    return sorted(set(STITCHES) | set(ALIASES))
