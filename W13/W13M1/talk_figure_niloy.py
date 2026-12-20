#!/usr/bin/env python3
"""Talk figure for the PHYS 7440 showcase.

Reads the evaluation metrics written by run_eval_niloy.py and draws the
accuracy comparison with the retrieval ceiling marked, sized for a slide.

Usage:
    python talk_figure_niloy.py [metrics.json] [output.png]

Defaults to the evaluation metrics in the repo at
../../assignments/week12/metrics_niloy.json, and writes
talk_fig_accuracy_niloy.png next to this script.
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
DEFAULT_METRICS = HERE.parent.parent / "assignments" / "week12" / "metrics_niloy.json"
DEFAULT_OUT = HERE / "talk_fig_accuracy_niloy.png"

# Okabe-Ito colours: safe under the common colour-vision deficiencies.
BLUE = "#0072B2"
VERMILLION = "#D55E00"
GREY = "#595959"


def wilson(k, n, z=1.959963985):
    """95% Wilson score interval for a binomial proportion."""
    p = k / n
    d = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / d
    half = z * ((p * (1 - p) / n + z**2 / (4 * n**2)) ** 0.5) / d
    return centre - half, centre + half


def style():
    """Slide-sized type: base 24 pt, annotations 20 pt, ticks 18 pt."""
    plt.rcParams.update({
        "figure.dpi": 400, "savefig.dpi": 400,
        "savefig.bbox": "tight", "pdf.fonttype": 42, "ps.fonttype": 42,
        "font.size": 24, "axes.labelsize": 24, "axes.titlesize": 24,
        "legend.fontsize": 20, "xtick.labelsize": 18, "ytick.labelsize": 18,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.spines.left": False,
        "xtick.direction": "out", "ytick.direction": "out",
        "axes.titlelocation": "left", "axes.titleweight": "normal",
    })


def make_figure(metrics_path=DEFAULT_METRICS):
    m = json.loads(Path(metrics_path).read_text())
    n = m["n_questions_scored"]
    ceiling = m["gold_chunk_retrieved"] / n

    conditions = [
        ("Keyword search only", m["baseline_correct"]),
        ("Keyword search\n+ language model", m["pipeline_correct"]),
    ]

    style()
    fig, ax = plt.subplots(figsize=(9.0, 3.6))

    for y, (label, k) in zip([1, 0], conditions):
        acc = k / n
        lo, hi = wilson(k, n)
        ax.errorbar(acc, y, xerr=[[acc - lo], [hi - acc]], fmt="o",
                    color=BLUE, markersize=14, elinewidth=2.5,
                    capsize=7, capthick=2.5, zorder=3)
        ax.text(lo - 0.035, y, f"{acc:.2f}", ha="right", va="center",
                color=BLUE, fontsize=24)

    ax.axvline(ceiling, color=VERMILLION, ls="--", lw=2.5, zorder=2)
    ax.text(ceiling - 0.04, 0.5, f"retrieval ceiling {ceiling:.2f}",
            ha="right", va="center", color=VERMILLION, fontsize=20)

    ax.set_yticks([1, 0])
    ax.set_yticklabels([c[0] for c in conditions])
    ax.set_ylim(-0.55, 1.45)
    ax.set_xlim(0, 1.0)
    ax.set_xticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_xlabel(f"Fraction answered correctly (n = {n})")
    ax.tick_params(axis="y", length=0)
    fig.tight_layout()
    return fig


def main():
    metrics_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_METRICS
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_OUT
    fig = make_figure(metrics_path)
    # Methods: talk_fig_accuracy_niloy.png
    # 1. Read the frozen evaluation metrics written by run_eval_niloy.py.
    # 2. Accuracy of each condition = correct answers / questions scored.
    # 3. Error bars are 95% Wilson score intervals for a binomial proportion.
    # 4. The dashed line is the share of questions for which retrieval found
    #    the gold passage: no generation step can score above it.
    # 5. Both conditions use the same questions and the same documents.
    fig.savefig(out)
    plt.close(fig)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
