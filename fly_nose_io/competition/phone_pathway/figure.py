"""Create the slide-sized pathway figure from the saved numerical evidence."""

import base64
import json
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
BG, INK, MUTED, LINE = "#10202c", "#f3f6f4", "#bdcbd0", "#49616a"
COLORS = {"16": "#62d9c4", "17": "#ffbd68"}
MATCH, OTHER, UNASSIGNED = "#76d5c5", "#65859f", "#3d4d5b"
matplotlib.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "svg.fonttype": "none",
        "svg.hashsalt": "fly-nose-pathway",
    }
)


def main():
    report = json.loads((HERE / "pathway.json").read_text())
    real = report["controls"]["connectome"]
    fig = plt.figure(figsize=(15, 9), facecolor=BG)

    def text(x, y, s, size=12, color=INK, bold=False, **kw):
        fig.text(
            x,
            y,
            s,
            fontsize=size,
            color=color,
            weight="bold" if bold else "normal",
            va="center",
            **kw,
        )

    def rule(y):
        fig.add_artist(
            Line2D(
                [0.045, 0.955],
                [y, y],
                transform=fig.transFigure,
                linewidth=0.9,
                color=LINE,
            )
        )

    text(0.045, 0.944, "How two phone signals activate a fly circuit", 30, bold=True)
    text(
        0.045,
        0.889,
        "Same input strength (−54 dBm)  ·  Different session UUIDs  ·  4,337 simulated neurons from the right hemisphere",
        14,
        MUTED,
    )
    rule(0.850)
    for i, phone in enumerate(("16", "17")):
        x = 0.045 + 0.482 * i
        r = real["handsets"][phone]
        color = COLORS[phone]
        label = "iPhone 16 Pro" if phone == "16" else "iPhone 17 Pro Max"
        source = (
            "Measured RSSI replay" if phone == "16" else "Counterfactual RSSI input"
        )
        text(x, 0.811, label, 18, bold=True)
        text(x, 0.772, source, 12, color, bold=True)
        text(x, 0.744, "Three input glomeruli selected by the session UUID", 9.3, MUTED)
        text(x, 0.713, "  ·  ".join(r["glomeruli"]), 16, bold=True)
        text(
            x,
            0.676,
            f"{r['orn']['active']} receptor neurons at 0.92 drive",
            11.5,
            MUTED,
        )
        text(
            x,
            0.622,
            f"{r['kc']['active']:,} / 2,597 Kenyon cells active",
            13,
            bold=True,
        )
        text(
            x,
            0.582,
            f"{r['mbons']['active']} / 48 mushroom-body output neurons active",
            10.8,
            MUTED,
        )
        mask = np.unpackbits(
            np.frombuffer(base64.b64decode(r["kc_bits_le"]), np.uint8),
            bitorder="little",
        )[:2597]
        ax = fig.add_axes([x + 0.282, 0.604, 0.146, 0.187], facecolor=BG)
        ax.imshow(
            mask.reshape(49, 53),
            interpolation="nearest",
            cmap=ListedColormap(["#273b48", color]),
            vmin=0,
            vmax=1,
        )
        ax.axis("off")
    similarity = real["handsets"]["17"]["score_to_16"]
    text(
        0.045,
        0.526,
        f"Each square is one Kenyon cell in the same array order.  {real['kc_shared']} cells respond to both.  Weighted pattern similarity is {similarity:.3f} on a 0–1 scale.",
        12.2,
    )
    rule(0.491)
    text(0.045, 0.449, "Which projection neurons respond?", 16, bold=True)
    text(
        0.045,
        0.412,
        "Share of the summed rates of all 344 projection neurons (PNs)",
        11,
        MUTED,
    )
    for x, color, label in (
        (0.045, MATCH, "Input glomeruli"),
        (0.181, OTHER, "Other labelled"),
        (0.311, UNASSIGNED, "Unassigned"),
    ):
        text(x, 0.369, "■", 15, color)
        text(x + 0.017, 0.369, label, 10.5)
    ax = fig.add_axes([0.207, 0.120, 0.317, 0.226], facecolor=BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(-0.55, 6.25)
    ax.axis("off")
    for j, variant in enumerate(("connectome", "rewired", "random")):
        display = ("FlyWire", "Rewired", "Random")[j]
        for i, phone in enumerate(("16", "17")):
            r = report["controls"][variant]["handsets"][phone]
            y = 5.65 - j * 2.15 - i * 0.77
            v = r["pn_total"]["sum"]
            matching = r["pn_matching"]["sum"] / v
            labelled = r["pn_annotated"]["sum"] / v
            ax.text(
                -0.51, y, f"{display} · {phone}", va="center", fontsize=10.5, color=INK
            )
            ax.barh(y, [matching], height=0.53, color=MATCH)
            ax.barh(y, [labelled - matching], left=matching, height=0.53, color=OTHER)
            ax.barh(y, [1 - labelled], left=labelled, height=0.53, color=UNASSIGNED)
            percent = f"{100 * matching:.1f}%" if matching >= 0.001 else "<0.1%"
            ax.text(1.024, y, percent, va="center", fontsize=9.8, color=MATCH)
    text(
        0.045,
        0.098,
        "139 PNs have a glomerulus label; the other 205 remain in each denominator.",
        9.6,
        MUTED,
    )
    cut = report["controls"]["blocked_direct_orn_pn"]
    text(0.601, 0.449, "Cut the direct receptor → PN route", 16, bold=True)
    text(
        0.601,
        0.406,
        "Same calibration and input; 2,100 direct connections removed.",
        10.6,
        MUTED,
    )
    text(0.601, 0.345, "Input", 10, MUTED, bold=True)
    text(0.702, 0.345, "Total PN rate", 10, MUTED, bold=True)
    text(0.854, 0.345, "Active KCs", 10, MUTED, bold=True)
    for i, phone in enumerate(("16", "17")):
        a = real["handsets"][phone]
        b = cut["handsets"][phone]
        y = 0.30 - i * 0.049
        text(
            0.601,
            y,
            f"{phone} Pro" + (" Max" if phone == "17" else ""),
            11.2,
            COLORS[phone],
            bold=True,
        )
        text(0.702, y, f"{a['pn_total']['sum']:.2f}  →  {b['pn_total']['sum']:.2f}", 13)
        text(0.854, y, f"{a['kc']['active']}  →  {b['kc']['active']}", 13)
    text(0.601, 0.183, "Other routes still carry a small PN response.", 11.5)
    text(0.601, 0.144, "Both Kenyon-cell patterns disappear after this cut.", 11.5)
    rule(0.071)
    text(
        0.045,
        0.037,
        "Circuit replay • Rates in model units • Rewired and random controls use seed 0 • Neural activity and routing are simulated.",
        10.5,
        MUTED,
    )
    fig.savefig(HERE / "phone-pathway.png", dpi=140, facecolor=BG)
    fig.savefig(HERE / "phone-pathway.svg", facecolor=BG, metadata={"Date": None})
    svg = HERE / "phone-pathway.svg"
    svg.write_text(
        "\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n"
    )
    plt.close(fig)


if __name__ == "__main__":
    main()
