#!/usr/bin/env python3
"""
Shared visual language for the PDF report pack and the demo video.

Both artefacts are generated from the same cleaned data and the same palette, so
a number that appears in the video also appears, identically, in the PDF.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import FancyBboxPatch, Rectangle

INK = "#0f172a"
SOFT = "#334155"
MUTED = "#64748b"
LINE = "#e2e8f0"
PAGE_BG = "#f4f6fb"
CARD = "#ffffff"
ACCENT = "#2563eb"
ACCENT_DARK = "#1d4ed8"
TEAL = "#0f766e"
AMBER = "#f59e0b"
RED = "#b91c1c"
GREEN = "#15803d"
NAVY = "#0b1b33"
NAVY_2 = "#15325c"

HEAT_CMAP = LinearSegmentedColormap.from_list("apex_heat", ["#eef2f7", "#bfd4fb", "#3b82f6", "#1d4ed8"])

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 9.5,
        "axes.edgecolor": LINE,
        "axes.linewidth": 0.9,
        "axes.labelcolor": MUTED,
        "axes.titlecolor": INK,
        "axes.titlesize": 10.5,
        "axes.titleweight": "bold",
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "xtick.labelsize": 8.2,
        "ytick.labelsize": 8.2,
        "text.color": INK,
        "figure.facecolor": PAGE_BG,
        "savefig.facecolor": PAGE_BG,
        "legend.frameon": False,
        "legend.fontsize": 8.2,
    }
)


# --------------------------------------------------------------------------- #
# page scaffolding
# --------------------------------------------------------------------------- #
def new_page(figsize: tuple[float, float] = (11.69, 8.27)):
    """A4 landscape page with the project background."""
    fig = plt.figure(figsize=figsize, dpi=110)
    fig.patch.set_facecolor(PAGE_BG)
    return fig


def page_header(fig, kicker: str, title: str, subtitle: str | None = None) -> None:
    fig.text(0.055, 0.935, kicker.upper(), fontsize=7.9, color=MUTED, weight="bold")
    fig.text(0.055, 0.885, title, fontsize=19, color=INK, weight="bold")
    if subtitle:
        fig.text(0.055, 0.845, subtitle, fontsize=9.2, color=SOFT)
    fig.add_artist(
        plt.Line2D([0.055, 0.945], [0.822, 0.822], color=LINE, linewidth=1.2, transform=fig.transFigure)
    )


def page_footer(fig, page: int, total: int, note: str = "Apex Arena Media · Social Media Engagement Analysis") -> None:
    fig.add_artist(
        plt.Line2D([0.055, 0.945], [0.055, 0.055], color=LINE, linewidth=1, transform=fig.transFigure)
    )
    fig.text(0.055, 0.028, note, fontsize=7.6, color=MUTED)
    fig.text(0.945, 0.028, f"{page} / {total}", fontsize=7.6, color=MUTED, ha="right")


def card(fig, x: float, y: float, w: float, h: float, accent: str = ACCENT, face: str = CARD) -> None:
    """Rounded card in figure coordinates (0..1)."""
    fig.patches.append(
        FancyBboxPatch(
            (x, y), w, h,
            boxstyle="round,pad=0,rounding_size=0.012",
            linewidth=1, edgecolor=LINE, facecolor=face,
            transform=fig.transFigure, zorder=1,
        )
    )
    fig.add_artist(
        Rectangle((x, y + 0.012), 0.0035, h - 0.024, facecolor=accent, edgecolor="none",
                  transform=fig.transFigure, zorder=2)
    )


def kpi_cards(fig, items: list[dict], y: float = 0.66, height: float = 0.135,
              left: float = 0.055, right: float = 0.945, gap: float = 0.013,
              label_size: float = 7.1, value_size: float = 19.5, note_size: float = 7.3) -> None:
    n = len(items)
    width = (right - left - gap * (n - 1)) / n
    for i, item in enumerate(items):
        x = left + i * (width + gap)
        card(fig, x, y, width, height, item.get("accent", ACCENT))
        fig.text(x + 0.016, y + height - 0.027, item["k"].upper(), fontsize=label_size,
                 color=MUTED, weight="bold")
        fig.text(x + 0.016, y + height - 0.075, item["v"], fontsize=value_size,
                 color=INK, weight="bold")
        if item.get("n"):
            fig.text(x + 0.016, y + 0.018, item["n"], fontsize=note_size, color=MUTED)


# --------------------------------------------------------------------------- #
# charts
# --------------------------------------------------------------------------- #
def style_axes(ax, grid_axis: str = "y", hide_y: bool = False) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_visible(False if hide_y else True)
    ax.spines["left"].set_color(LINE)
    ax.spines["bottom"].set_color("#cbd5e1")
    if grid_axis:
        ax.grid(axis=grid_axis, color="#eef2f7", linewidth=1)
        ax.set_axisbelow(True)
    if hide_y:
        ax.tick_params(axis="y", length=0, pad=8)


def barh(ax, labels, values, color: str = ACCENT, fmt: str = "{:.2f}%",
         highlight_idx: int | None = 0, xmax: float | None = None,
         sublabels: list[str] | None = None, label_size: float = 9.0) -> None:
    y = np.arange(len(labels))[::-1]
    top = max(values) * 1.24 if xmax is None else xmax
    for i, (lab, val, yy) in enumerate(zip(labels, values, y)):
        is_hi = highlight_idx is not None and i == highlight_idx
        ax.barh(yy, val, height=0.56, color=color if is_hi else "#93b4f5", edgecolor="none", zorder=2)
        ax.text(val + top * 0.012, yy, fmt.format(val), va="center", ha="left",
                fontsize=label_size, color=INK, weight="bold" if is_hi else "normal", zorder=3)
        if sublabels:
            ax.text(-top * 0.015, yy, sublabels[i], va="center", ha="right",
                    fontsize=7.6, color=MUTED, zorder=3)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=9.2, color=INK)
    ax.set_xlim(0, top)
    ax.set_xticks([])
    style_axes(ax, grid_axis="x", hide_y=True)
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(axis="x", length=0)


def line_with_area(ax, x, y, color: str = ACCENT, ylabel: str = "", fill: bool = True) -> None:
    ax.plot(x, y, color=color, linewidth=2.1, zorder=3, solid_capstyle="round")
    if fill:
        ax.fill_between(range(len(y)), y, min(y) - (max(y) - min(y)) * 0.35,
                        color=color, alpha=0.10, zorder=1)
    ax.set_ylabel(ylabel, fontsize=8, labelpad=6)
    style_axes(ax, grid_axis="y")
    ax.tick_params(axis="x", length=0)


def heatmap(ax, matrix, row_labels, col_labels, min_posts=None, cmap=HEAT_CMAP,
            vmax_percentile: float = 97.0) -> None:
    masked = np.ma.masked_invalid(matrix)
    # Colour the 3rd-97th percentile band so one thin cell cannot wash out the
    # rest of the grid; the printed values remain the true pooled rates.
    vmin = float(np.nanmin(matrix))
    vmax = float(np.nanpercentile(matrix, vmax_percentile))
    ax.imshow(masked, cmap=cmap, aspect="auto", vmin=vmin, vmax=vmax)
    ax.set_xticks(range(len(col_labels)))
    ax.set_xticklabels(col_labels, fontsize=7.6)
    ax.set_yticks(range(len(row_labels)))
    ax.set_yticklabels(row_labels, fontsize=8.4)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks(np.arange(-0.5, len(col_labels), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(row_labels), 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=2)
    ax.tick_params(which="minor", length=0)
    norm = (matrix - vmin) / (vmax - vmin) if vmax > vmin else np.zeros_like(matrix)
    for r in range(matrix.shape[0]):
        for c in range(matrix.shape[1]):
            val = matrix[r, c]
            if np.isnan(val):
                ax.text(c, r, "·", ha="center", va="center", fontsize=8, color="#cbd5e1")
                continue
            ax.text(c, r, f"{val:.1f}", ha="center", va="center", fontsize=6.9,
                    color="white" if norm[r, c] > 0.55 else SOFT)


def data_table(ax, headers, rows, col_widths, fontsize: float = 8.2,
               align: list[str] | None = None, row_height: float = 0.075,
               max_rows: int | None = None, highlight: str | None = None) -> None:
    """Hand-drawn table: predictable widths, no matplotlib table quirks."""
    rows = rows[:max_rows] if max_rows else rows
    align = align or ["left"] * len(headers)
    x0, total_w = 0.0, sum(col_widths)
    ax.set_xlim(0, total_w)
    ax.set_ylim(0, row_height * (len(rows) + 1.4))
    ax.axis("off")
    ys = len(rows) + 0.5
    x = x0
    for head, w, al in zip(headers, col_widths, align):
        ax.text(x + (0.012 if al == "left" else w - 0.012), ys,
                head.upper(), fontsize=fontsize - 1.3, color=MUTED, weight="bold",
                ha=al, va="center")
        x += w
    ax.plot([0, total_w], [ys - 0.42, ys - 0.42], color=LINE, linewidth=1)
    for i, row in enumerate(rows):
        y = ys - (i + 0.95)
        if i % 2 == 0:
            # Rows are spaced 1.0 apart in data units, so the zebra band must be
            # ~0.86 tall. Scaling it by row_height made a thin stripe that read
            # as a strikethrough across the row text.
            ax.add_patch(Rectangle((0, y - 0.43), total_w, 0.86,
                                   facecolor="#f8fafc", edgecolor="none", zorder=0))
        x = x0
        for cell, w, al in zip(row, col_widths, align):
            weight = "bold" if highlight and highlight in str(cell) else "normal"
            ax.text(x + (0.012 if al == "left" else w - 0.012), y, str(cell),
                    fontsize=fontsize, color=SOFT if al == "left" else INK,
                    ha=al, va="center", weight=weight, zorder=2)
            x += w
    ax.set_ylim(ys - len(rows) - 0.9, ys + 0.7)


def note_block(fig, x, y, w, h, title: str, body: str, accent: str = AMBER,
               chars_per_line: int | None = None) -> None:
    """Callout box. The body is wrapped to the box width so it can never bleed
    off the page — the defect that clipped page 2 in the first render."""
    import textwrap

    fig.patches.append(
        FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.01",
                       linewidth=0, facecolor="#fffbeb" if accent == AMBER else "#f8fafc",
                       transform=fig.transFigure, zorder=1)
    )
    fig.add_artist(Rectangle((x, y), 0.004, h, facecolor=accent, edgecolor="none",
                             transform=fig.transFigure, zorder=2))
    # ~0.030 figure-width per character at 7.4pt on an A4 page.
    width_chars = chars_per_line or max(48, int(w * 155))
    fig.text(x + 0.014, y + h - 0.022, title, fontsize=8.4,
             color="#78350f" if accent == AMBER else INK, weight="bold", va="top")
    fig.text(x + 0.014, y + h - 0.05, textwrap.fill(body, width_chars), fontsize=7.4,
             color="#7c2d12" if accent == AMBER else SOFT, va="top", linespacing=1.5)


def fmt_int(n) -> str:
    return f"{int(n):,}"


def fmt_compact(n) -> str:
    n = float(n)
    if n >= 1e9:
        return f"{n / 1e9:.2f}B"
    if n >= 1e6:
        return f"{n / 1e6:.2f}M"
    if n >= 1e3:
        return f"{n / 1e3:.1f}k"
    return f"{n:.0f}"
