# Loop Logic 🧶

**Crochet patterns are programs.** A pattern line like

```
R3: [sc, inc] x6 (18)
```

has a loop (`x6`), a block of instructions (`[sc, inc]`) and a value you can check (`18`).
Loop Logic reads crochet patterns the way a computer reads code. It can:

- **check** a pattern and find mistakes, such as wrong stitch counts, unworked stitches, typos and missing rounds
- **explain** a pattern stitch by stitch, which helps beginners and younger crocheters
- **design** patterns with math (the *Stitch Solver*): choose a shape and your gauge, and it works out every round
- **show** all of this in a **web app** with pictures and a one-stitch-at-a-time guide
- **go with you** as a **phone app**: free, works offline, nothing to download from an app store

## 📱 Phone app

**Open it here: <https://claireeatscookies.github.io/loop-logic/>**

<img src="docs/qr-code.png" width="160" alt="QR code for the Loop Logic phone app">

Scan the QR code with a phone camera, then add the app to the home screen:

- **iPhone / iPad:** in Safari, tap **Share** → **Add to Home Screen**
- **Android:** in Chrome, tap **⋮** → **Install app**

<img src="docs/phone-make.png" width="260" alt="Making a pattern on a phone"> <img src="docs/phone-steps.png" width="260" alt="Crocheting step by step on a phone">

It is made for crocheting with the phone next to you:

- **tap anywhere on the big card** for the next stitch, since your hands are busy
- the circle shows the last round's stitches: grey = done, coloured = work into these now
- the **screen stays on**, the phone **buzzes** when a round is done (Android), and the app **remembers where you stopped**
- after the first visit it **works without the internet**, and nothing is uploaded

How it works: the app runs the same Python code in `src/looplogic/` inside the phone's browser,
using [Pyodide](https://pyodide.org). There is no separate phone version of the math, so any change
to the Python code shows up in the app too.

<img src="docs/web-design.png" width="760" alt="The Loop Logic web app on a computer">

## Quick start

You need Python 3.9 or newer.

```bash
git clone https://github.com/claireeatscookies/loop-logic.git
cd loop-logic
pip install -e ".[plot]"      # the [plot] part installs matplotlib (only needed for `sphere --plot`)
```

### Open the web app

```bash
looplogic serve
```

This opens `http://127.0.0.1:8000/` in your browser. It runs only on your computer.

- **Design a shape:** pick a ball, egg, cone, dome or your own outline, enter your gauge, and get a written pattern, a side view, a top-down stitch chart and a round table.
- **Check a pattern:** paste any pattern to find mistakes.
- **Step by step:** both pages end with a guide that shows **one stitch at a time**: what to do, which stitch of the last round to work into, and how many stitches you have made so far. Use the buttons or the arrow keys.

<img src="docs/web-steps.png" width="640" alt="The step-by-step guide">

Press `Ctrl+C` in the terminal to stop the app.

To make a single web page you can save, print or share (no app needed to open it):

```bash
looplogic design --shape egg --size 40 --height 60 --html egg.html
looplogic steps examples/ball.txt --html ball.html
```

### Publish the phone app (GitHub Pages)

The phone app is just files in this repository (`index.html` and the `app/` folder), so GitHub can host it for free:

1. On GitHub, open the repository → **Settings** → **Pages**.
2. Under **Build and deployment**, set **Source** to *Deploy from a branch*, **Branch** to `main` and the folder to `/ (root)`. Click **Save**.
3. Wait a minute or two. The app is then live at `https://claireeatscookies.github.io/loop-logic/`.

Every `git push` updates the app automatically. Phones get the new version the next time they open it online.

To try the phone app on your computer before pushing:

```bash
python -m http.server 8000
```

then open <http://localhost:8000/app/>. (Opening `app/index.html` by double-clicking doesn't work, because browsers block loading the Python files from a plain file.)

### Design a pattern from a shape (Stitch Solver)

```bash
looplogic design --shape ball --size 54 --sts 16 --rnds 18
```

```
# ball, size 54 mm, gauge 16 sts / 18 rounds per 10 cm
# stitch width 6.25 mm, round height 5.56 mm, a flat circle grows by 5.59 stitches per round
# 15 rounds, 261 stitches
R1: 6 sc in MR (6)
R2: inc x5, sc (11)
R3: [sc, inc] x4, 2 sc, inc (16)
R4: [2 sc, inc, sc] x4 (20)
...
R14: dec x6 (6)
Stuff the piece firmly before the last round.
R15: dec x3 (3)
Fasten off, weave the tail through the last stitches and pull the hole closed.
```

| Option | Meaning |
|---|---|
| `--shape` | `ball`, `egg`, `cone`, `dome` or `custom` |
| `--size` | diameter in mm (for a cone: the open end) |
| `--height` | height in mm (egg and cone) |
| `--sts`, `--rnds` | your gauge: stitches and rounds in 10 cm |
| `--ring` | stitches in the magic ring (default 6) |
| `--points file.txt` | for `custom`: your outline as `r,z` points in mm, one per line |
| `--save`, `--html` | save the pattern as text, or as a web page |

It also warns you when a shape has a sharp corner (the fabric will crease) or a very pointy tip.
Every pattern it writes is run through the checker, so the stitch counts are always right.

### Check a pattern

```bash
looplogic check examples/mistakes.txt
```

```
Round    Uses  Makes  Says   Result
R1          -      6     6   OK
R2          6     12    12   OK
R3         12     18    16   PROBLEM
         -> line 5: makes 18 stitches, but the pattern says (16)
R4         18     24    24   OK
R5         20     25    30   PROBLEM
         -> line 7: uses only 20 of the 24 stitches from the last round (4 left unworked)
         -> line 7: makes 25 stitches, but the pattern says (30)
R6          -      -    30   PROBLEM
         -> line 8: unknown stitch 'scc'. Did you mean 'sc'?
R8         30     30    30   PROBLEM
         -> line 9: round numbers jump from 6 to 8

Found 5 problem(s) in 7 rounds.
```

### Walk through a round stitch by stitch

```bash
looplogic steps examples/ball.txt --round 3
```

```
Round 3: work into 12 stitches, end with 18 stitches
    1. sc   single crochet                                   total so far: 1
    2. inc  increase: 2 single crochets in the same stitch   total so far: 3
    3. sc   single crochet                                   total so far: 4
   ...
   12. inc  increase: 2 single crochets in the same stitch   total so far: 18
```

Leave out `--round` to see the whole pattern, including notes like "Stuff the ball firmly."

### A simpler ball generator

`sphere` is a beginner version of the Stitch Solver. It counts in stitch widths instead of millimetres and rounds every count to a multiple of 6, like most printed patterns.

```bash
looplogic sphere --equator 36 --plot ball.png --save ball_pattern.txt
```

```
R1: 6 sc in MR (6)
R2: inc x6 (12)
R3: [sc, inc] x6 (18)
R4: sc around (18)
R5: [2 sc, inc] x6 (24)
R6: [3 sc, inc] x6 (30)
R7: sc around (30)
R8: [4 sc, inc] x6 (36)
R9-11: sc around (36)
R12: [4 sc, dec] x6 (30)
...
R18: dec x6 (6)
Stuff firmly, fasten off and close the hole.
```

<img src="docs/sphere36.png" width="380" alt="Side view of the generated ball">

## Writing patterns

One round per line. Lines without a round label are notes. Anything after `#` is a comment.

| You write | It means |
|---|---|
| `R3:` or `Rnd 3:` or `Round 3:` | round 3 |
| `R7-12:` | the same instructions for rounds 7 to 12 |
| `6 sc in MR` | 6 single crochets in a magic ring (first round) |
| `2 sc` | 2 single crochets |
| `inc x6` or `inc in each st` or `inc around` | repeat until the round is finished |
| `[sc, inc] x6` or `*sc, inc* x6` or `[sc, inc] 6 times` | repeat a group 6 times |
| `(18)` | the round should end with 18 stitches |

Stitches it knows:

| Stitch | Meaning | Uses | Makes |
|---|---|---|---|
| `sc` | single crochet | 1 | 1 |
| `hdc` | half double crochet | 1 | 1 |
| `dc` | double crochet | 1 | 1 |
| `tr` | treble crochet | 1 | 1 |
| `inc` | 2 sc in the same stitch | 1 | 2 |
| `dec` (also `sc2tog`, `invdec`) | sc 2 stitches together | 2 | 1 |

## How it works

### Checking: two numbers per stitch

Every stitch is described by just two numbers:

- **uses**: how many stitches of the *previous* round it is worked into
- **makes**: how many *new* stitches it creates

A round is correct when

1. the stitches it **uses** add up to the size of the previous round (nothing skipped, nothing extra), and
2. the stitches it **makes** add up to the number in brackets.

For example, `[2 sc, inc] x6` uses (1+1+1) × 6 = 18 and makes (1+1+2) × 6 = 24.

### Generating a ball: geometry

Think of a ball as a stack of rings. A ring with `c` stitches has circumference `c` (in stitch widths), so its radius is `c / (2π)`.

For a ball whose widest round (the *equator*) has `E` stitches:

| Quantity | Formula |
|---|---|
| radius of the ball | r = E / (2π) |
| distance from top to bottom along the surface | π · r |
| number of rounds | n ≈ π · r / row height |
| angle of round i (0 = top, π = bottom) | θᵢ = π (i − ½) / n |
| stitches in round i | E · sin θᵢ, rounded to a multiple of 6 |

Rounding to multiples of 6 lets the increases and decreases be spread evenly (`[4 sc, inc] x6`).

The picture uses the **Pythagorean theorem**: each row of stitches is one row-height long along the surface. When the radius changes by `dr` between two rounds, the row is slanted, so it only rises `√(h² − dr²)`.

Real stitches are often a little taller than they are wide. Try `--row-height 1.2` and compare the shapes.

### The Stitch Solver: why circles grow by 6

The Stitch Solver uses the same idea with real measurements. Your gauge gives the stitch width `w` and the round height `h` in millimetres. The shape is an outline (`r` = distance from the centre line, `z` = height), and the number of stitches in a round is

```
N(s) = 2π · r(s) / w
```

The key is **where** each round sits: at `s = n · h`, measured **along the surface** of the shape (its arc length), not straight up. That's because each round of stitches is one stitch-height further along the fabric.

Near the start, every shape is almost a flat circle, where the radius grows exactly as fast as you move along the surface. So each round adds

```
ΔN = 2π · h / w
```

stitches. When a stitch is as tall as it is wide, that is **2π ≈ 6.28**, which is why almost every amigurumi circle increases by 6 stitches a round. Taller stitches give bigger numbers: half double crochet is about 8, and double crochet is about 12.

Three more pieces of math turn the counts into instructions:

- **Spreading increases evenly** uses *Bresenham's line algorithm*, the same algorithm computers use to draw straight lines on a grid of pixels.
- **Shifting each round's starting point** (a "phase") stops the increases from stacking up, which would make a ball look like a hexagon.
- **Finding the repeat** in a round (`[inc, 4 sc] x6`) is a search for the repeating block that gives the shortest instruction.

The crease warning looks at `dr/ds`, the slope of the outline. It is the cosine of the angle of the surface, so it is always between −1 and 1, whatever your gauge. A sudden jump of more than 0.6 between rounds means a sharp corner.

## Use it from Python

```python
from looplogic import parse_pattern, check, design_shape

reports = check(parse_pattern("R1: 6 sc in MR (6)\nR2: inc x6 (12)"))
print([r.makes for r in reports])          # [6, 12]

design = design_shape("egg", size=40, height=60, sts=16, rnds=18)
print(design.pattern_text())
print(design.warnings)
```

## Project layout

```
src/looplogic/
    stitches.py    the stitches and their uses/makes numbers
    parser.py      turns pattern text into Python objects
    checker.py     counts stitches round by round and finds problems
    shapes.py      the simple ball generator (`sphere`)
    solver.py      the Stitch Solver: any shape + gauge -> pattern
    render.py      drawings and step-by-step data (shared by both apps)
    api.py         what the phone app calls (JSON in, JSON out)
    web.py         the desktop web app (`looplogic serve`)
    visualize.py   draws the side view for `sphere`
    cli.py         the `looplogic` command
app/               the phone app: index.html, app.js, app.css, sw.js (offline), icons
index.html         sends visitors from the site's front page to app/
tools/             make_icons.py draws the app icons and the QR code
examples/          sample patterns (one correct, one with mistakes)
tests/             automated tests (run with `pytest`)
```

## Running the tests

```bash
pip install -e ".[dev]"
pytest
```

## Ideas for what to build next

- [ ] **Staggered increases in `sphere`.** The Stitch Solver already shifts its increases; the simple generator doesn't yet.
- [ ] **More shapes:** cylinders (for arms and legs), a teardrop, a heart.
- [ ] **Multi-part toys:** a head, a body, arms and legs, each with its own size.
- [ ] **Rows**, not just rounds, for flat pieces like scarves and blankets.
- [ ] **Teaching mode for younger children** (including autistic learners): photos or short videos for each stitch, an option to turn off colours and counters, and finger knitting lessons.
- [ ] **AI stitch recognition:** train an image classifier to tell `sc`, `hdc` and `dc` apart from photos.
- [ ] **Hyperbolic crochet:** generate patterns where every round grows by a fixed ratio, then crochet a hyperbolic plane.

## License

MIT. See [LICENSE](LICENSE).
