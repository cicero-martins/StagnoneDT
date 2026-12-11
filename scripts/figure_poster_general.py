"""Figures of the general-audience WETWISE poster, drawn at their printed size.

    gen_drifter.png    one drifter of deployment 2 (9 July 2025) against the
                       bare and the canopy fixed-bed members
    gen_profile.png    mean lagoon speed per sigma layer, bare against canopy,
                       drawn as arrows over a schematic water column
    gen_forecast.png   water level at AltaVilaEst, gauge against the model in
                       the configuration of the daily cycle (pavBnd = 0)

Inputs
    data/processed/drifter_tracks_Jul2025.csv, drifter_sim_<tag>.csv,
    drifter_metrics_<tag>.csv, layer_profile_lagoon_ic3d.csv
    data/forecast/pav0_<date>/his (through compare_forecast_pavbnd_ae_2026-11.py)
"""
import importlib.util
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrow, Rectangle

from plot_drifter_trajectories_paper1 import (clip_track, parse_ldb, pick_drifter,
                                              split_long_segments)

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
PROC = ROOT / "data" / "processed"
OUT = ROOT / "docs" / "poster" / "assets"
MODEL = ROOT / "model" / "dflowfm_v04AE"

BARE = "#eb6834"
CANOPY = "#4a3aa7"
INK = "#1b2a38"
GRID = "#dde4ea"
STONE = "#8a9bb0"
LAND = "#efece6"
LAND_EDGE = "#c9c7c1"
WATER = "#e8f3f8"
SEAGRASS = "#2e8b61"
FS = 17

plt.rcParams.update({"font.family": "Calibri", "font.size": FS,
                     "axes.labelcolor": INK, "xtick.color": INK,
                     "ytick.color": INK})


def cm(w, h):
    return w / 2.54, h / 2.54


def fig_drifter(w_cm=17.0, h_cm=8.4, dep=2):
    members = [("v04AE_nowaves_ic3d", "model, bare seabed", BARE),
               ("v04AE_veg_hv040_ic3d", "model, seagrass canopy", CANOPY)]
    obs = pd.read_csv(PROC / "drifter_tracks_Jul2025.csv", parse_dates=["time"])
    full = pd.read_csv(PROC / f"drifter_metrics_{members[-1][0]}.csv")
    did = pick_drifter(full, dep)
    o = obs[(obs.deploy == dep) & (obs.source == did)].sort_values("time")
    t0, t1 = o.time.min(), o.time.max()
    tracks = {k: clip_track(pd.read_csv(PROC / f"drifter_sim_{k}.csv",
                                        parse_dates=["time"]), dep, did, t0, t1)
              for k, _, _ in members}
    land = parse_ldb(MODEL / "Stagnone_dxy01_15m.ldb") + parse_ldb(MODEL / "sicily2.ldb")

    lo = np.concatenate([o.lon.values] + [g.lon.values for g in tracks.values()])
    la = np.concatenate([o.lat.values] + [g.lat.values for g in tracks.values()])
    cy = (la.min() + la.max()) / 2
    asp = 1.0 / np.cos(np.radians(cy))
    cx = (lo.min() + lo.max()) / 2
    half_x = (lo.max() - lo.min()) / 2 * 1.24
    half_y = half_x / asp * h_cm / w_cm
    # the tracks sit low in the frame, leaving the top band to the legend
    cy += 0.24 * half_y

    fig = plt.figure(figsize=cm(w_cm, h_cm), dpi=300)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_facecolor(WATER)
    for poly in land:
        ax.fill(poly[:, 0], poly[:, 1], color=LAND, ec="none", zorder=1)
    for poly in split_long_segments(land):
        ax.plot(poly[:, 0], poly[:, 1], "-", color=LAND_EDGE, lw=0.8, zorder=2)
    ax.plot(o.lon, o.lat, "-", color=INK, lw=4.2, zorder=5, solid_capstyle="round")
    ax.plot(o.lon.iloc[-1], o.lat.iloc[-1], "o", ms=11, mfc=INK, mec="white",
            mew=2, zorder=8)
    for k, _, col in members:
        g = tracks[k]
        ax.plot(g.lon, g.lat, "-", color=col, lw=3.6, zorder=4,
                solid_capstyle="round")
        ax.plot(g.lon.iloc[-1], g.lat.iloc[-1], "o", ms=11, mfc=col, mec="white",
                mew=2, zorder=7)
    ax.plot(o.lon.iloc[0], o.lat.iloc[0], "o", ms=13, mfc="white", mec=INK,
            mew=2.6, zorder=9)
    ax.text(o.lon.iloc[0] + 0.03 * half_x, o.lat.iloc[0] - 0.08 * half_y, "release", ha="left",
            va="top", fontsize=FS - 1, color=INK, zorder=9)
    ax.text(12.4675, max(37.8665, cy - 0.72 * half_y), "Mozia", ha="center", va="center", fontsize=FS - 1,
            color="#6b6a66", fontstyle="italic", zorder=3)
    hours = (t1 - t0).total_seconds() / 3600
    ax.text(0.98, 0.04, f"{hours:.1f} hours, 9 July 2025", transform=ax.transAxes,
            ha="right", va="bottom", fontsize=FS - 1, color=INK)
    # 500 m scale bar, upper left below the legend
    x0 = cx - half_x * 0.92
    y0 = cy + half_y * 0.56
    dlon = 500.0 / (111320.0 * np.cos(np.radians(cy)))
    ax.plot([x0, x0 + dlon], [y0, y0], color=INK, lw=3, solid_capstyle="butt")
    ax.text(x0 + dlon / 2, y0 + 0.04 * half_y, "500 m", ha="center", va="bottom",
            fontsize=FS - 2, color=INK)
    handles = [Line2D([], [], color=INK, lw=4.2, label="observed drifter")]
    handles += [Line2D([], [], color=c, lw=3.6, label=lab) for _, lab, c in members]
    ax.legend(handles=handles, loc="upper center", ncol=3, frameon=False,
              fontsize=FS - 3, handlelength=1.2, columnspacing=1.0,
              handletextpad=0.5, borderaxespad=0.3)
    ax.set_xlim(cx - half_x, cx + half_x)
    ax.set_ylim(cy - half_y, cy + half_y)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    fig.savefig(OUT / "gen_drifter.png", facecolor="white")
    plt.close(fig)
    m_bare = pd.read_csv(PROC / f"drifter_metrics_{members[0][0]}.csv")
    print("drifter", did, f"{hours:.1f} h", "skill bare / canopy",
          float(m_bare.loc[m_bare.drifter_id == did, "LW_skill"].iloc[0]),
          float(full.loc[full.drifter_id == did, "LW_skill"].iloc[0]))


def fig_profile(w_cm=17.0, h_cm=8.4):
    d = pd.read_csv(PROC / "layer_profile_lagoon_ic3d.csv")
    p = d.pivot(index="layer", columns="member", values="mean_speed")
    n = p.index.size
    z = (p.index.values + 0.5) / n
    p["bare"] = (p["nowaves"] + p["nodm"]) / 2
    p["veg"] = (p["nowaves_veg"] + p["nodm_veg"]) / 2
    vmax = max(p["bare"].max(), p["veg"].max())
    fig, axes = plt.subplots(1, 2, figsize=cm(w_cm, h_cm), dpi=300)
    rng = np.random.default_rng(3)
    for ax, key, col, title in ((axes[0], "bare", BARE, "bare seabed"),
                                (axes[1], "veg", CANOPY, "seagrass meadow")):
        ax.add_patch(Rectangle((0, 0), 1.0, 1.0, color=WATER, zorder=0))
        ax.add_patch(Rectangle((0, -0.06), 1.0, 0.06, color="#d8c9a3", zorder=1))
        if key == "veg":
            for xb in np.linspace(0.03, 0.97, 34):
                hb = 0.40 * rng.uniform(0.75, 1.05)
                bend = rng.uniform(0.02, 0.06)
                yy = np.linspace(0, hb, 12)
                ax.plot(xb + bend * (yy / hb) ** 2, yy, color=SEAGRASS, lw=2.0,
                        alpha=0.85, zorder=2, solid_capstyle="round")
        for zi, v in zip(z, p[key].values):
            L = 0.88 * v / vmax
            ax.add_patch(FancyArrow(0.04, zi, L, 0, width=0.022,
                                    head_width=0.055, head_length=min(0.06, L * 0.5),
                                    length_includes_head=True, color=col, zorder=3))
        r = p[key].iloc[-1] / p[key].iloc[0]
        ax.set_title(title, fontsize=FS + 1, color=col, fontweight="bold", pad=6)
        ax.text(0.5, -0.11, f"surface {r:.1f}× faster than bed", ha="center",
                va="top", fontsize=FS - 1, color=INK, transform=ax.transData)
        ax.set_xlim(0, 1)
        ax.set_ylim(-0.06, 1.0)
        ax.set_axis_off()
    axes[0].text(-0.04, 0.97, "surface", ha="right", va="center", fontsize=FS - 2,
                 color=STONE, rotation=90)
    axes[0].text(-0.04, 0.03, "seabed", ha="right", va="center", fontsize=FS - 2,
                 color=STONE, rotation=90)
    fig.subplots_adjust(left=0.05, right=0.99, top=0.90, bottom=0.14, wspace=0.08)
    fig.savefig(OUT / "gen_profile.png", facecolor="white")
    plt.close(fig)


def fig_forecast(w_cm=17.0, h_cm=8.4):
    spec = importlib.util.spec_from_file_location(
        "cmp", HERE / "compare_forecast_pavbnd_ae_2026-11.py")
    cmp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cmp)
    gauge = (pd.read_csv(cmp.AE, index_col="time", parse_dates=True).h_m
             .rolling("10min", center=True).mean())
    df = pd.DataFrame({"gauge": gauge,
                       "model": cmp.analysis("AltaVilaEst")["pavBnd 0"]}).dropna()
    df = 100 * (df - df.mean())
    r = df.model.corr(df.gauge)
    rmse = np.sqrt(((df.model - df.gauge) ** 2).mean())
    fig, ax = plt.subplots(figsize=cm(w_cm, h_cm), dpi=300)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(STONE)
    ax.plot(df.index, df.gauge, color=INK, lw=2.2, label="measured")
    ax.plot(df.index, df.model, color="#1f8fc4", lw=2.6, label="model")
    ax.set_ylabel("water level (cm)")
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.tick_params(labelsize=FS - 1, length=4)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_ylim(-24, 28)
    ax.legend(frameon=False, ncol=2, loc="upper right", fontsize=FS - 1)
    fig.tight_layout(pad=0.3)
    fig.savefig(OUT / "gen_forecast.png", facecolor="white")
    plt.close(fig)
    print(f"forecast window {df.index[0]} to {df.index[-1]}: r {r:.2f}, RMSE {rmse:.1f} cm")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fig_drifter()
    fig_profile()
    fig_forecast()


if __name__ == "__main__":
    main()
