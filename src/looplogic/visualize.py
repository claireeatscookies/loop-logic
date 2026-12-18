"""Draw the side view (profile) of a shape from its stitch counts.

Each round is a ring. A ring with ``c`` stitches has radius ``c / (2*pi)``
stitch widths. Neighbouring rings are joined by one row of stitches, which is
``row_height`` long along the surface. If the radius changes by ``dr`` between
two rounds, the row is slanted, so it only rises ``sqrt(row_height**2 - dr**2)``
(Pythagoras!). Stacking the rings this way shows the real shape.
Needs matplotlib:  pip install matplotlib
"""

import math


def plot_profile(counts, path, row_height=1.0, title=None):
    import matplotlib

    matplotlib.use("Agg")  # draw to a file, no window needed
    import matplotlib.pyplot as plt

    radii = [c / (2 * math.pi) for c in counts]
    heights = [0.0]
    for prev, cur in zip(radii, radii[1:]):
        rise = math.sqrt(max(0.0, row_height**2 - (cur - prev) ** 2))
        heights.append(heights[-1] + rise)

    fig, ax = plt.subplots(figsize=(5, 6))
    ax.fill_betweenx(heights, [-r for r in radii], radii, color="#f4a6c0", alpha=0.6)
    ax.plot(radii, heights, "o-", color="#b03060")
    ax.plot([-r for r in radii], heights, "o-", color="#b03060")
    for h, r, c in zip(heights, radii, counts):
        ax.text(r + 0.4, h, str(c), va="center", fontsize=8)

    ax.set_aspect("equal")
    ax.set_xlabel("radius (stitch widths)")
    ax.set_ylabel("height (stitch widths)")
    ax.set_title(title or f"{len(counts)} rounds, widest round {max(counts)} stitches")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path
