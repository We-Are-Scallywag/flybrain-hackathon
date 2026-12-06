"""Draw the two-choice confusion curve from the published summary CSV."""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import MultipleLocator, PercentFormatter

HERE = Path(__file__).resolve().parent
# Different line and marker shapes also distinguish traces in grayscale.
STYLES = {
    "connectome": ("Fly wiring", "#005b80", "-", "o"),
    "class_mean": ("Receptor-class mean", "#af4707", "-", "^"),
    "mlp": ("Trained network", "#794489", "-", "s"),
    "rewired": ("Rewired", "#65705e", "--", "x"),
    "random": ("Random wiring", "#6b6761", ":", "+"),
}


def main():
    with (HERE / "summary.csv").open() as f:
        rows = list(csv.DictReader(f))
    data = {}
    for method in STYLES:
        values = sorted(
            (float(row["fraction"]) * 100, float(row["error_pct"]),
             float(row["lo_pct"]), float(row["hi_pct"]))
            for row in rows if row["method"] == method
        )
        if not values or len({x for x, *_ in values}) != len(values):
            raise ValueError(f"Missing or duplicated fractions for {method}")
        data[method] = values
    fractions = [x for x, *_ in data["connectome"]]
    if any([x for x, *_ in values] != fractions for values in data.values()):
        raise ValueError("Methods have different perturbation levels")

    fig, axes = plt.subplots(1, 2, figsize=(11.8, 6.25), sharey=True,
                             gridspec_kw={"width_ratios": [1.48, 1]})
    fig.patch.set_facecolor("white")
    fig.subplots_adjust(left=.085, right=.976, top=.725, bottom=.235, wspace=.115)
    fig.text(.085, .922, "Can Fly Nose tell two similar odor profiles apart?",
             fontsize=21, fontweight="bold", color="#162a36")
    fig.text(.085, .863, "Two-choice identification from noisy, independent presentations"
             "   ·   20 odors   ·   3,040 decisions per level",
             fontsize=11.5, color="#344853")

    upper = max(max(value[1] for value in values) for values in data.values())
    upper = max(60, (int(upper) // 10 + 1) * 10)
    for ax, cutoff, title in zip(axes, [100, 20], ["Full perturbation range", "Small changes, enlarged"]):
        ax.set_title(title, loc="left", fontsize=12, fontweight="bold", pad=10, color="#243640")
        ax.grid(axis="y", color="#e5e9e8", linewidth=.85)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color("#abb6ba")
        ax.tick_params(axis="both", colors="#42555c", labelsize=10, length=0, pad=6)
        ax.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
        ax.yaxis.set_major_locator(MultipleLocator(10))
        ax.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
        ax.set_xticks([0, 25, 50, 75, 100] if cutoff == 100 else [0, 5, 10, 15, 20])
        ax.set_xlim(-.015 * cutoff, cutoff * 1.015)
        ax.set_ylim(-1, upper)
        ax.axhline(50, color="#8a969b", lw=1.1, ls=(0, (6, 3)))
        ax.annotate("Chance", (cutoff*.99, 50), xytext=(-1, 10), textcoords="offset points",
                    ha="right", fontsize=9, color="#596970")
        for method, (label, color, line, marker) in STYLES.items():
            subset = [row for row in data[method] if row[0] <= cutoff]
            x, y, low, high = zip(*subset)
            if method == "connectome":
                ax.fill_between(x, low, high, color=color, alpha=.13, linewidth=0, zorder=2)
            ax.plot(x, y, label=label, color=color, ls=line, marker=marker,
                    markersize=5 if method == "connectome" else 4.4,
                    lw=2.45 if method == "connectome" else 1.75,
                    zorder=4 if method == "connectome" else 3)
    axes[0].set_ylabel("Wrong choices", fontsize=12, labelpad=8)
    fig.text(.535, .145, "Fraction of the receptor-profile change from odor A toward odor B",
             fontsize=12, color="#283c45", ha="center")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center",
               bbox_to_anchor=(.53, .052), ncol=5, frameon=False, fontsize=10.1,
               handlelength=2.4, columnspacing=1.65)
    fig.text(.085, .028, "Shading shows the 95% interval for fly wiring. "
             "Percent change is interpolation in receptor activity space.",
             fontsize=9.5, color="#4b5f65")
    fig.savefig(HERE / "confusion.png", dpi=160, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
