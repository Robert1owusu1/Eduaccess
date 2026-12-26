"""The RQ4 figure: word error rate against minutes of the speaker's own speech."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

SERIES = {
    "C": ("C: personalised, starting from general", "#257de0", "o"),
    "D": ("D: personalised, starting from shared dysarthric", "#f47230", "s"),
}
INK, SOFT, GRID = "#191919", "#666666", "#e7e7e7"


def plot_curves(table: Sequence[Mapping], path: Path, warning: str | None = None, top: float | None = None) -> None:
    """One small panel per speaker, all on the same scale. Shaded area = 95% interval.

    `top` cuts the scale, so that one extreme value does not flatten every panel. Each point above it is
    drawn as an arrow at the edge with its true value.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    names = list(dict.fromkeys(r["speaker"] for r in table))
    cols = min(3, len(names))
    n_rows = -(-len(names) // cols)
    fig, axes = plt.subplots(
        n_rows,
        cols,
        figsize=(3.4 * cols + 0.6, 2.7 * n_rows + 1.3),
        sharex=True,
        sharey=True,
        squeeze=False,
        layout="constrained",
    )
    lines = {}
    for ax, name in zip(axes.flat, names, strict=False):
        for system, (label, colour, marker) in SERIES.items():
            pts = sorted((r for r in table if r["speaker"] == name and r["system"] == system),
                         key=lambda r: r["minutes"])  # fmt: skip
            x = [r["minutes"] for r in pts]
            ax.fill_between(
                x, [r["wer_low"] for r in pts], [r["wer_high"] for r in pts], color=colour, alpha=0.13, lw=0
            )
            (lines[label],) = ax.plot(
                x, [r["wer"] for r in pts], color=colour, lw=2, marker=marker, ms=7, mec="white", mew=1.2,
                solid_capstyle="round", solid_joinstyle="round",
            )  # fmt: skip
            for r in pts:
                if top and r["wer"] > top:
                    ax.plot(r["minutes"], top * 0.965, marker="^", ms=8, color=colour, mec="white", clip_on=False)
                    ax.annotate(f"{r['wer']:.0%}", (r["minutes"], top * 0.965), xytext=(8, -3),
                                textcoords="offset points", fontsize=9, color=INK)  # fmt: skip
        ax.set_title(name, fontsize=11, color=INK, loc="left")
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
        ax.tick_params(colors=SOFT, labelsize=9, length=0, labelbottom=True)
        ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    for ax in axes.flat[len(names) :]:
        ax.set_visible(False)
    axes[0, 0].set_ylim(bottom=0, top=top)
    axes[0, 0].set_xlim(left=-0.3)
    note = f"\nArrows: above {top:.0%}, true value shown. Shaded intervals are cut there too." if top else ""
    fig.supxlabel(
        f"Minutes of the speaker's own recordings used for training (silence included){note}", fontsize=10, color=SOFT
    )
    fig.supylabel("Word error rate (lower is better)", fontsize=10, color=SOFT)
    title = "Error rate as each person records more speech"
    # The blank last line keeps room for the legend.
    heading = fig.suptitle(f"{warning}\n{title}\n" if warning else f"{title}\n", fontsize=13,
                           color="#b00020" if warning else INK)  # fmt: skip
    fig.canvas.draw()
    bottom = heading.get_window_extent().y0 / fig.bbox.height
    fig.legend(lines.values(), lines.keys(), loc="lower center", bbox_to_anchor=(0.5, bottom), ncols=2, frameon=False,
               fontsize=9, labelcolor=INK, borderaxespad=0)  # fmt: skip
    fig.savefig(path, dpi=160, facecolor="white")
    plt.close(fig)
