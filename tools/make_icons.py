"""Draw the app icons (a ball of yarn) and the QR code. Run:  python tools/make_icons.py

Needs:  pip install cairocffi qrcode
"""
import math
from pathlib import Path

import cairocffi as cairo

ROOT = Path(__file__).resolve().parent.parent
ICONS = ROOT / "app" / "icons"
BLUE = (0x2F / 255, 0x6F / 255, 0x9F / 255)
YARN = (0xF2 / 255, 0x8C / 255, 0x6B / 255)
YARN_DARK = (0xC2 / 255, 0x41 / 255, 0x0C / 255)
CREAM = (0xF6 / 255, 0xF4 / 255, 0xF1 / 255)


def draw(size, path, padding):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    c = cairo.Context(s)
    c.scale(size / 100, size / 100)
    c.set_source_rgb(*BLUE)
    c.rectangle(0, 0, 100, 100)
    c.fill()

    r = 50 - padding
    cx, cy = 50, 50
    c.set_source_rgb(*YARN)
    c.arc(cx, cy, r, 0, 2 * math.pi)
    c.fill()

    # strands of yarn wrapped around the ball
    c.save()
    c.arc(cx, cy, r, 0, 2 * math.pi)
    c.clip()
    c.set_source_rgb(*YARN_DARK)
    c.set_line_width(r * 0.07)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for k in range(-3, 4):
        off = k * r * 0.3
        c.move_to(cx - r, cy + off - r * 0.5)
        c.curve_to(cx - r * 0.3, cy + off + r * 0.25, cx + r * 0.3, cy + off + r * 0.25, cx + r, cy + off - r * 0.5)
        c.stroke()
    c.restore()

    # loose end of the yarn
    c.set_source_rgb(*CREAM)
    c.set_line_width(r * 0.07)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(cx + r * 0.7, cy + r * 0.72)
    c.curve_to(cx + r * 1.0, cy + r * 0.95, cx + r * 0.75, cy + r * 1.05, cx + r * 1.05, cy + r * 1.1)
    c.stroke()
    s.write_to_png(str(path))


def main():
    ICONS.mkdir(parents=True, exist_ok=True)
    draw(192, ICONS / "icon-192.png", padding=12)
    draw(512, ICONS / "icon-512.png", padding=12)
    draw(180, ICONS / "apple-touch-icon.png", padding=14)
    draw(512, ICONS / "maskable-512.png", padding=24)  # extra room: phones may crop it to a circle

    import qrcode

    url = "https://claireeatscookies.github.io/loop-logic/"
    img = qrcode.make(url, box_size=12, border=3)
    img.save(ROOT / "docs" / "qr-code.png")
    print("icons and QR code written")


if __name__ == "__main__":
    main()
