"""Result panels of the WETWISE poster, drawn at their printed size so that the
font sizes in points are the sizes on paper.

Inputs (fixed-bed members of the stratified-start ensemble)
    data/processed/drifter_metrics_<tag>.csv      Liu-Weisberg skill per drifter
    data/processed/layer_profile_lagoon_ic3d.csv  mean speed per sigma layer
    data/processed/wl_metrics_ensemble_ic3d.csv   water-level metrics per gauge

Outputs
    docs/poster/assets/res_skill.png, res_discretisation.png,
    res_profile.png, res_waterlevel.png
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
OUT = ROOT / "docs" / "poster" / "assets"

BARE = "#eb6834"
CANOPY = "#4a3aa7"
INK = "#1b2a38"
GRID = "#dde4ea"
STONE = "#8a9bb0"

W_CM, H_CM = 13.4, 8.4
FS = 17

FIXED = [("nowaves", "v04AE_nowaves_ic3d", False),
         ("nowaves_veg", "v04AE_veg_hv040_ic3d", True),
         ("nodm", "v04AE_nodm_ic3d", False),
         ("nodm_veg", "v04AE_veg_waves_ic3d", True)]

plt.rcParams.update({"font.family": "Calibri", "font.size": FS,
                     "axes.labelcolor": INK, "xtick.color": INK,
                     "ytick.color": INK})


def new_fig():
    fig, ax = plt.subplots(figsize=(W_CM / 2.54, H_CM / 2.54), dpi=300)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(STONE)
    ax.tick_params(labelsize=FS - 1, length=4)
    ax.set_axisbelow(True)
    return fig, ax


def save(fig, name):
    fig.tight_layout(pad=0.3)
    fig.savefig(OUT / name, facecolor="white")
    plt.close(fig)


def lw(tag):
    return pd.read_csv(PROC / f"drifter_metrics_{tag}.csv")["LW_skill"].values


def fig_skill():
    rng = np.random.default_rng(7)
    fig, ax = new_fig()
    means = []
    for i, (_, tag, veg) in enumerate(FIXED):
        v = lw(tag)
        means.append(v.mean())
        col = CANOPY if veg else BARE
        ax.scatter(i + rng.uniform(-0.14, 0.14, v.size), v, s=22, color=col,
                   alpha=0.45, linewidths=0)
        ax.plot([i - 0.3, i + 0.3], [v.mean()] * 2, color=col, lw=4,
                solid_capstyle="butt")
        ax.text(i, v.max() + 0.035, f"{v.mean():.2f}", ha="center",
                fontsize=FS + 1, color=col, fontweight="bold")
    ax.set_xticks(range(4))
    ax.set_xticklabels(["bare", "canopy", "bare", "canopy"])
    for x, lab in ((0.5, "no waves"), (2.5, "with waves")):
        ax.text(x, -0.13, lab, ha="center", va="top", fontsize=FS - 1,
                color=STONE, transform=ax.get_xaxis_transform())
    ax.set_ylabel("Liu–Weisberg skill")
    ax.set_ylim(0.1, 1.12)
    ax.set_xlim(-0.6, 3.6)
    ax.grid(axis="y", color=GRID, lw=0.8)
    save(fig, "res_skill.png")
    return means


def fig_discretisation():
    rows = [("20 against\n10 layers", 0.0003, STONE),
            ("15 m against\n60 m mesh", 0.002, STONE),
            ("canopy\nagainst bare", 0.120, CANOPY)]
    fig, ax = new_fig()
    for i, (lab, v, col) in enumerate(rows):
        ax.barh(i, v, height=0.55, color=col)
        ax.text(v + 0.003, i, f"+{v:g}", va="center", fontsize=FS + 1,
                color=col, fontweight="bold")
    ax.set_yticks(range(3))
    ax.set_yticklabels([r[0] for r in rows])
    ax.invert_yaxis()
    ax.set_xlim(0, 0.15)
    ax.set_xticks([0, 0.05, 0.10, 0.15])
    ax.set_xlabel("Change in Liu–Weisberg skill")
    ax.grid(axis="x", color=GRID, lw=0.8)
    save(fig, "res_discretisation.png")


def fig_profile():
    d = pd.read_csv(PROC / "layer_profile_lagoon_ic3d.csv")
    p = d.pivot(index="layer", columns="member", values="mean_speed")
    z = (p.index.values + 0.5) / p.index.size
    fig, ax = new_fig()
    for key, _, veg in FIXED:
        col = CANOPY if veg else BARE
        ls = "-" if key.startswith("nowaves") else (0, (4, 2))
        ax.plot(p[key].values * 100, z, color=col, lw=3, ls=ls)
    r_bare = np.mean([p[k].iloc[-1] / p[k].iloc[0] for k in ("nowaves", "nodm")])
    r_veg = np.mean([p[k].iloc[-1] / p[k].iloc[0] for k in ("nowaves_veg", "nodm_veg")])
    ax.text(0.98, 0.29, "surface / bed", ha="right", transform=ax.transAxes,
            color=INK, fontsize=FS - 1)
    ax.text(0.98, 0.16, f"{r_bare:.1f}× bare", ha="right",
            transform=ax.transAxes, color=BARE, fontsize=FS, fontweight="bold")
    ax.text(0.98, 0.03, f"{r_veg:.1f}× canopy", ha="right",
            transform=ax.transAxes, color=CANOPY, fontsize=FS, fontweight="bold")
    ax.plot([], [], color=INK, lw=2.5, label="no waves")
    ax.plot([], [], color=INK, lw=2.5, ls=(0, (4, 2)), label="with waves")
    ax.legend(frameon=False, fontsize=FS - 2, loc="center right",
              bbox_to_anchor=(1.0, 0.62), handlelength=1.8)
    ax.set_xlabel("Mean speed in the lagoon (cm/s)")
    ax.set_ylabel("σ (bed 0, surface 1)")
    ax.set_ylim(0, 1)
    ax.set_xlim(0, 10.5)
    ax.grid(color=GRID, lw=0.8)
    save(fig, "res_profile.png")
    return r_bare, r_veg


def fig_waterlevel():
    d = pd.read_csv(PROC / "wl_metrics_ensemble_ic3d.csv")
    stations = [("BocaNord", "northern\ninlet"), ("BocaSud", "southern\ninlet"),
                ("AltaVilaEst", "inside the\nmeadow")]
    pairs = [("nowaves", "nowaves_veg"), ("nodm", "nodm_veg")]
    fig, ax = new_fig()
    w = 0.18
    for si, (st, _) in enumerate(stations):
        for pi, (a, b) in enumerate(pairs):
            va = float(d[(d.member == a) & (d.station == st)].rmse_anom.iloc[0]) * 1000
            vb = float(d[(d.member == b) & (d.station == st)].rmse_anom.iloc[0]) * 1000
            x = si + (pi - 0.5) * 2.3 * w
            ax.bar(x - w / 2, va, w, color=BARE)
            ax.bar(x + w / 2, vb, w, color=CANOPY)
            if st == "AltaVilaEst":
                for xx, vv, cc in ((x - w / 2, va, BARE), (x + w / 2, vb, CANOPY)):
                    ax.text(xx, vv + 1.5, f"{vv:.0f}", ha="center",
                            fontsize=FS - 2, color=cc, fontweight="bold")
    ax.set_xticks(range(3))
    ax.set_xticklabels([s[1] for s in stations])
    ax.set_ylabel("Anomaly RMSE (mm)")
    ax.set_ylim(0, 66)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.bar(0, 0, 0, color=BARE, label="bare")
    ax.bar(0, 0, 0, color=CANOPY, label="canopy")
    ax.legend(frameon=False, fontsize=FS - 1, loc="upper left")
    save(fig, "res_waterlevel.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    means = fig_skill()
    fig_discretisation()
    ratios = fig_profile()
    fig_waterlevel()
    print("LW means", np.round(means, 3), "canopy contrasts",
          round(means[1] - means[0], 3), round(means[3] - means[2], 3))
    print("surface/bed ratios bare, canopy", np.round(ratios, 2))


if __name__ == "__main__":
    main()
