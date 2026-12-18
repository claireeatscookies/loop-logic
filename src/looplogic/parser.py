"""Turn pattern text into Python objects.

A pattern line looks like this::

    R3: [sc, inc] x6 (18)

* ``R3:``        the round label (``R5-7:`` means rounds 5, 6 and 7)
* ``[sc, inc]``  a group of stitches
* ``x6``         repeat the group 6 times
* ``(18)``       how many stitches the round should end with

Lines without a round label are kept as notes ("Stuff the ball firmly.").
Anything after ``#`` is a comment and is ignored.
"""

import difflib
import re
from dataclasses import dataclass
from typing import List, Optional, Union

from .stitches import Stitch, known_names, lookup

AROUND = -1  # special repeat value meaning "repeat until the round is finished"


class PatternError(ValueError):
    """A problem in the pattern text, with the line number when we know it."""

    def __init__(self, message, line_no=None):
        self.message = message
        self.line_no = line_no
        super().__init__(f"line {line_no}: {message}" if line_no else message)


@dataclass
class Item:
    """One piece of a round: a stitch like '2 sc' or a group like '[sc, inc] x6'."""

    stitch: Optional[Stitch] = None
    group: Optional[List["Item"]] = None
    count: int = 1  # '2 sc'  -> count 2
    repeat: int = 1  # 'x6'    -> repeat 6, 'around' -> AROUND


@dataclass
class Round:
    start: int  # first round number (R5-7 -> 5)
    end: int  # last round number  (R5-7 -> 7)
    items: List[Item]
    expected: Optional[int]  # the number in brackets at the end, if any
    magic_ring: bool
    text: str
    line_no: int
    error: Optional[str] = None  # set when the round couldn't be read


@dataclass
class Note:
    text: str
    line_no: int


Element = Union[Round, Note]

LABEL_RE = re.compile(r"^(?:r|rnd|round)\s*(\d+)\s*(?:[-–]\s*(\d+))?\s*[:.]\s*(.*)$", re.I)
EXPECTED_RE = re.compile(r"\(\s*(\d+)\s*(?:sts?|stitches)?\s*\)\s*\.?\s*$", re.I)
MAGIC_RING_RE = re.compile(r"(?:\bin\s+(?:a\s+|the\s+)?)?\b(?:mr|magic\s+ring)\b", re.I)
TOKEN_RE = re.compile(
    r"(?P<open>\[)|(?P<close>\])|(?P<comma>,)"
    r"|[x×]\s*(?P<rep>\d+)\b"
    r"|(?P<num>\d+)"
    r"|(?P<word>[a-z][a-z0-9]*)",
    re.I,
)
# Words that make patterns easier to read but don't change the stitches.
FILLER = {"in", "st", "sts", "stitch", "stitches", "next", "the", "and", "then", "a"}


def _normalize(body):
    """Rewrite common phrases into the small language the parser understands."""
    body = re.sub(r"\bin\s+(?:each|every)\s+(?:st|stitch)\b", " around", body, flags=re.I)
    body = re.sub(r"\b(around)(\s+around)+\b", r"\1", body, flags=re.I)
    body = re.sub(r"(\d+)\s*times\b", r"x\1", body, flags=re.I)
    # *...* is another way to write a repeated group: turn it into [...]
    if body.count("*") % 2:
        raise PatternError("the '*' marks don't come in pairs")
    star = 0

    def swap(_):
        nonlocal star
        star += 1
        return "[" if star % 2 else "]"

    return re.sub(r"\*", swap, body)


def _tokenize(body, line_no):
    tokens = []
    pos = 0
    while pos < len(body):
        if body[pos].isspace():
            pos += 1
            continue
        m = TOKEN_RE.match(body, pos)
        if not m:
            raise PatternError(f"I don't understand '{body[pos:].strip()}'", line_no)
        kind = m.lastgroup
        value = m.group(kind)
        pos = m.end()
        if kind == "word" and value.lower() in FILLER:
            continue
        tokens.append((kind, value))
    return tokens


def _stitch(word, line_no):
    try:
        return lookup(word)
    except KeyError:
        guess = difflib.get_close_matches(word.lower(), known_names() + ["around"], n=1)
        hint = f" Did you mean '{guess[0]}'?" if guess else ""
        raise PatternError(f"unknown stitch '{word}'.{hint}", line_no) from None


def _parse_items(tokens, i, line_no, inside_brackets=False):
    items = []
    while i < len(tokens):
        kind, value = tokens[i]
        if kind == "comma":
            i += 1
        elif kind == "close":
            if not inside_brackets:
                raise PatternError("found ']' without a matching '['", line_no)
            return items, i + 1
        else:
            item, i = _parse_item(tokens, i, line_no)
            items.append(item)
    if inside_brackets:
        raise PatternError("a '[' is missing its ']'", line_no)
    return items, i


def _parse_item(tokens, i, line_no):
    count = 1
    kind, value = tokens[i]
    if kind == "num":
        count = int(value)
        i += 1
        if i >= len(tokens):
            raise PatternError(f"the number {count} is not followed by a stitch", line_no)
        kind, value = tokens[i]

    if kind == "open":
        group, i = _parse_items(tokens, i + 1, line_no, inside_brackets=True)
        if not group:
            raise PatternError("empty brackets []", line_no)
        item = Item(group=group, count=count)
    elif kind == "word":
        if value.lower() == "around":
            raise PatternError("'around' must come after a stitch, like 'sc around'", line_no)
        item = Item(stitch=_stitch(value, line_no), count=count)
        i += 1
    else:
        raise PatternError(f"unexpected '{value}'", line_no)

    if i < len(tokens):
        kind, value = tokens[i]
        if kind == "rep":
            item.repeat = int(value)
            i += 1
        elif kind == "word" and value.lower() == "around":
            item.repeat = AROUND
            i += 1
    return item, i


def parse_line(line, line_no=None, strict=True):
    """Parse one line. Returns a Round, a Note, or None for blank/comment lines.

    With strict=False a round that can't be read is returned with its
    ``error`` set instead of raising, so the checker can report every problem.
    """
    text = line.split("#", 1)[0].strip()
    if not text:
        return None
    m = LABEL_RE.match(text)
    if not m:
        return Note(text, line_no)

    start = int(m.group(1))
    end = int(m.group(2) or start)
    if end < start:
        raise PatternError(f"round range {start}-{end} goes backwards", line_no)
    body = m.group(3)

    expected = None
    em = EXPECTED_RE.search(body)
    if em:
        expected = int(em.group(1))
        body = body[: em.start()]

    magic_ring = bool(MAGIC_RING_RE.search(body))
    body = MAGIC_RING_RE.sub(" ", body)

    try:
        try:
            body = _normalize(body)
        except PatternError as e:
            raise PatternError(e.message, line_no) from None
        items, _ = _parse_items(_tokenize(body, line_no), 0, line_no)
        if not items:
            raise PatternError("no stitches found in this round", line_no)
    except PatternError as e:
        if strict:
            raise
        return Round(start, end, [], expected, magic_ring, text, line_no, error=e.message)
    return Round(start, end, items, expected, magic_ring, text, line_no)


def parse_pattern(text):
    """Parse a whole pattern (a string with one round per line)."""
    elements = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        element = parse_line(line, line_no, strict=False)
        if element is not None:
            elements.append(element)
    return elements


def parse_file(path):
    with open(path, encoding="utf-8") as f:
        return parse_pattern(f.read())
