"""Charts for the memo. Colors match the workbook."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

INK = "#1B3A4B"
INK_SOFT = "#4E6A78"
COPPER = "#C4784A"
GREEN = "#2F6F4E"
SAND = "#F4E7DC"
PAPER = "#F7F4EF"
LINE = "#E4D9CC"
NAVY = "#1B3A4B"

CMAP = LinearSegmentedColormap.from_list("harbor", ["#F4E7DC", "#7FA38A", "#1B3A4B"])


def _font() -> None:
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Avenir Next", "Avenir", "Helvetica Neue", "Helvetica", "DejaVu Sans"],
            "axes.edgecolor": INK_SOFT,
            "axes.labelcolor": INK,
            "xtick.color": INK,
            "ytick.color": INK,
            "text.color": INK,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.titleweight": "medium",
            "axes.titlesize": 13,
            "axes.labelsize": 10,
        }
    )


def _month_label(value) -> str:
    ts = pd.Timestamp(value)
    return ts.strftime("%b %Y")


def tenure_chart(tenure: pd.DataFrame, path: Path) -> None:
    _font()
    fig, ax = plt.subplots(figsize=(8.6, 5.1))
    for cohort, g in tenure.groupby("cohort_month"):
        g = g.sort_values("tenure_period")
        ax.plot(
            g["tenure_period"],
            g["logo_retention"] * 100,
            color=LINE,
            linewidth=1.0,
            zorder=1,
        )
    pooled = (
        tenure.groupby("tenure_period")
        .apply(lambda x: x["retained_users"].sum() / x["signups"].sum(), include_groups=False)
        .rename("retention")
    )
    # Periods mature for every signup cohort. Later periods drop the youngest cohorts.
    full = tenure.groupby("tenure_period")["cohort_month"].nunique()
    n_cohorts = tenure["cohort_month"].nunique()
    common = pooled[full[full == n_cohorts].index]
    ax.plot(pooled.index, pooled.values * 100, color=NAVY, linewidth=2.4, zorder=3, label="Signup-weighted, mature cells")
    ax.plot(common.index, common.values * 100, color=COPPER, linewidth=2.4, zorder=4, label="Periods observed for every cohort")
    ax.set_xlabel("30-day period since signup")
    ax.set_ylabel("Share of the signup cohort with a completed booking")
    ax.set_title("Retention breaks between the first month and the second")
    ax.set_xlim(-0.2, pooled.index.max() + 0.2)
    ax.set_ylim(0, max(55, pooled.max() * 100 + 8))
    ax.yaxis.grid(True, color=LINE, linewidth=0.8)
    ax.set_axisbelow(True)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    ax.legend(frameon=False, loc="upper right")
    fig.text(
        0.01,
        0.01,
        "Faint lines are signup-month cohorts. A period is plotted only when that cohort has lived through it by 31 Mar 2025.",
        color=INK_SOFT,
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, dpi=160)
    plt.close(fig)


def cohort_heatmap(calendar: pd.DataFrame, path: Path) -> None:
    _font()
    pivot = calendar.pivot(index="cohort_month", columns="month_index", values="logo_retention").sort_index()
    data = pivot.to_numpy(dtype=float) * 100
    fig_w = max(8.8, 0.62 * data.shape[1] + 2.2)
    fig_h = max(4.8, 0.42 * data.shape[0] + 1.6)
    fig, ax = plt.subplots(figsize=(fig_w, fig_h))
    im = ax.imshow(data, aspect="auto", cmap=CMAP, vmin=8, vmax=48)
    ax.set_xticks(range(data.shape[1]))
    ax.set_xticklabels([f"M{c}" for c in pivot.columns])
    ax.set_yticks(range(data.shape[0]))
    ax.set_yticklabels([_month_label(i) for i in pivot.index])
    ax.set_title("Signup-month cohorts: share with a completed booking")
    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            val = data[i, j]
            if np.isnan(val):
                continue
            color = "white" if val >= 30 else INK
            ax.text(j, i, f"{val:.0f}", ha="center", va="center", fontsize=7.5, color=color)
    cbar = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cbar.ax.set_ylabel("% of signups", rotation=90)
    ax.tick_params(length=0)
    fig.text(
        0.01,
        0.01,
        "Blank cells are not yet mature at the 1 Apr 2025 snapshot. Month 0 is the signup month, not a full 30 days for late-month signups.",
        color=INK_SOFT,
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(path, dpi=160)
    plt.close(fig)


def category_churn_chart(categories: list[dict], path: Path) -> None:
    _font()
    rows = sorted(categories, key=lambda r: r["churn_no"], reverse=True)
    labels = [r["category"] for r in rows]
    y = np.arange(len(rows))
    no = np.array([r["churn_no"] * 100 for r in rows])
    yes = np.array([r["churn_yes"] * 100 for r in rows])
    no_err = np.array([[r["churn_no"] * 100 - r["churn_no_lo"] * 100, r["churn_no_hi"] * 100 - r["churn_no"] * 100] for r in rows]).T
    yes_err = np.array([[r["churn_yes"] * 100 - r["churn_yes_lo"] * 100, r["churn_yes_hi"] * 100 - r["churn_yes"] * 100] for r in rows]).T
    fig, ax = plt.subplots(figsize=(8.6, 5.0))
    h = 0.36
    ax.barh(y + h / 2, no, height=h, color=COPPER, label="No second booking within 14 days", xerr=no_err, capsize=2, ecolor=INK_SOFT)
    ax.barh(y - h / 2, yes, height=h, color=GREEN, label="Second booking within 14 days", xerr=yes_err, capsize=2, ecolor=INK_SOFT)
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.set_xlabel("90-day churn")
    ax.set_title("The gap shows up in every category. The levels do not.")
    ax.set_xlim(0, 100)
    ax.xaxis.grid(True, color=LINE, linewidth=0.8)
    ax.set_axisbelow(True)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    ax.legend(frameon=False, loc="upper right")
    fig.text(
        0.01,
        0.01,
        "Primary sample: first completed job by day 10. Bars are Wilson 95% intervals. Churn means no completed job on days 31–90.",
        color=INK_SOFT,
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(path, dpi=160)
    plt.close(fig)
