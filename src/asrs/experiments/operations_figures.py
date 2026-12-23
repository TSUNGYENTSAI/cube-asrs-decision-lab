"""Static figures for the operating-mode report. Every value comes from saved studies."""

import json
from pathlib import Path

import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.transforms import offset_copy

INK, MUTED, GRID, CONTEXT = "#191919", "#666666", "#e4e4e4", "#b9b9b9"
SERIES = ("#257de0", "#f47230", "#00b894", "#f2a600")
BLUES = LinearSegmentedColormap.from_list(
    "blues", ("#f3f8fe", "#9dc8f7", "#338ced", "#0f4a96")
)

STYLE = {
    "font.family": ["Noto Sans CJK JP", "DejaVu Sans"],
    "font.size": 11,
    "axes.edgecolor": GRID,
    "axes.labelcolor": MUTED,
    "axes.titlesize": 12,
    "axes.titlelocation": "left",
    "axes.titlecolor": INK,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.axisbelow": True,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "text.color": INK,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "xtick.major.size": 0,
    "ytick.major.size": 0,
    "legend.frameon": False,
    "figure.facecolor": "white",
    "figure.dpi": 130,
    "savefig.bbox": "tight",
}


def latest_study(name, root):
    """Newest finished run of a study: (directory, configuration, report)."""
    finished = sorted(
        Path(root, name).glob("*/report.json"), key=lambda path: path.stat().st_mtime
    )
    if not finished:
        raise FileNotFoundError(f"no finished study: {name}")
    directory = finished[-1].parent
    return (
        directory,
        json.loads((directory / "config.json").read_text())["config"],
        json.loads(finished[-1].read_text()),
    )


def ranked_minutes(axis, entries, *, limit=60, highlight=()):
    """Horizontal bars of day length in minutes; `entries` are (label, seconds)."""
    labels, seconds = zip(*entries)
    minutes = np.array(seconds) / 60
    rows = np.arange(len(entries))[::-1]
    colors = [SERIES[0] if label in highlight else CONTEXT for label in labels]
    axis.barh(rows, minutes, height=0.56, color=colors)
    for row, value in zip(rows, minutes):
        axis.text(value + 0.6, row, f"{value:.1f}", va="center", fontsize=10)
    axis.axvline(limit, color=MUTED, lw=1.5, dashes=(6, 4), ls="--", zorder=3)
    axis.text(limit, len(entries) - 0.35, f"一小時 {limit}", color=MUTED, ha="center")
    axis.set_yticks(rows, labels, color=INK)
    axis.set_xlabel("完成 100 張訂單的平均時間（分鐘）")
    axis.grid(axis="y", visible=False)
    axis.spines["left"].set_visible(False)


def seed_strip(axis, groups, *, reference):
    """One dot per training seed. `groups` are (label, seconds list, highlighted)."""
    rows = np.arange(len(groups))[::-1]
    for row, (_, seconds, highlighted) in zip(rows, groups):
        axis.scatter(
            seconds,
            np.full(len(seconds), row),
            s=52,
            color=SERIES[0] if highlighted else CONTEXT,
            edgecolor="white",
            linewidth=1.2,
            zorder=3,
        )
        left = max(seconds) < reference[1]
        axis.annotate(
            f"{np.mean(seconds):,.0f}",
            (min(seconds) if left else max(seconds), row),
            xytext=(-9 if left else 9, 0),
            textcoords="offset points",
            ha="right" if left else "left",
            va="center",
            fontsize=10,
        )
    label, value = reference
    axis.axvline(value, color=MUTED, lw=1.5, ls="--", dashes=(6, 4))
    axis.set_ylim(-0.6, len(groups) - 0.2)
    axis.margins(x=0.09)
    axis.text(value + 3, len(groups) - 0.55, f"{label} {value:,.0f}", color=MUTED)
    axis.set_yticks(rows, [label for label, _, _ in groups], color=INK)
    axis.set_xlabel("完成 100 個任務的精確期望時間（秒），越左越好")
    axis.grid(axis="y", visible=False)
    axis.spines["left"].set_visible(False)


def lines_with_end_labels(axis, x, series, *, spread=0.0, log=False):
    """`series` are (label, values, standard errors or None); at most four."""
    ends = []
    for color, (label, values, errors) in zip(SERIES, series):
        axis.plot(x, values, color=color, lw=2, marker="o", ms=6, mec="white", mew=1.2)
        if errors is not None:
            axis.fill_between(
                x,
                np.subtract(values, errors),
                np.add(values, errors),
                color=color,
                alpha=0.12,
                lw=0,
            )
        ends.append((values[-1], label))
    if log:
        axis.set_xscale("log")
    # Push end labels apart from the bottom up; a thin leader keeps moved ones attached.
    beside = offset_copy(axis.transData, fig=axis.figure, x=16, y=0, units="points")
    position = -np.inf
    for value, label in sorted(ends):
        position = max(value, position + spread)
        axis.annotate(
            label,
            (x[-1], value),
            xytext=(x[-1], position),
            textcoords=beside,
            va="center",
            fontsize=10,
            annotation_clip=False,
            arrowprops={"arrowstyle": "-", "color": CONTEXT, "lw": 0.8, "shrinkB": 5},
        )


def savings_bars(axis, entries, *, highlight=(), unit="秒"):
    """Savings against a reference, with one standard error. Entries: (label, delta)."""
    rows = np.arange(len(entries))[::-1]
    for row, (label, delta) in zip(rows, entries):
        saved, error = -delta["mean"], delta["standard_error"]
        axis.barh(
            row,
            saved,
            height=0.56,
            color=SERIES[0] if label in highlight else CONTEXT,
        )
        axis.plot([saved - error, saved + error], [row, row], color=INK, lw=1.2)
        edge = max(saved + error, 0)
        axis.text(edge, row, f"  {saved:,.0f}", va="center", fontsize=9.5)
    axis.axvline(0, color=MUTED, lw=1)
    axis.set_yticks(rows, [label for label, _ in entries], color=INK)
    axis.set_xlabel(f"每 100 張訂單省下的{unit}")
    axis.grid(axis="y", visible=False)
    axis.spines["left"].set_visible(False)


def rule_grid(axis, values, labels, rows, columns, *, vmax):
    """Heatmap of extra cost with the cell winner written inside."""
    axis.imshow(values, cmap=BLUES, vmin=0, vmax=vmax, aspect="auto")
    for (row, column), value in np.ndenumerate(values):
        color = "white" if value > 0.55 * vmax else INK
        axis.text(
            column,
            row,
            f"{labels[row][column]}\n{round(value, 1) + 0.0:+.1f}%",
            ha="center",
            va="center",
            fontsize=9.5,
            linespacing=1.5,
            color=color,
        )
    axis.set_xticks(range(len(columns)), columns)
    axis.set_yticks(range(len(rows)), rows, color=INK)
    axis.set_xticks(np.arange(len(columns) + 1) - 0.5, minor=True)
    axis.set_yticks(np.arange(len(rows) + 1) - 0.5, minor=True)
    axis.grid(which="major", visible=False)
    axis.grid(which="minor", color="white", linewidth=2)
    axis.tick_params(which="minor", length=0)
    for spine in axis.spines.values():
        spine.set_visible(False)
