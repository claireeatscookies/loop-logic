"""Loop Logic: crochet patterns are programs. Check them, explain them, and generate them with math."""

from .checker import RoundReport, check, expand
from .parser import Note, PatternError, Round, parse_file, parse_line, parse_pattern
from .shapes import pattern_from_counts, sphere_counts, sphere_pattern, transition
from .solver import Design, Gauge, Profile, design_shape, make_pattern
from .stitches import STITCHES, Stitch

__version__ = "0.2.0"

__all__ = [
    "check", "expand", "RoundReport",
    "parse_pattern", "parse_file", "parse_line", "PatternError", "Round", "Note",
    "sphere_counts", "sphere_pattern", "pattern_from_counts", "transition",
    "Stitch", "STITCHES",
    "Gauge", "Profile", "Design", "make_pattern", "design_shape",
]
