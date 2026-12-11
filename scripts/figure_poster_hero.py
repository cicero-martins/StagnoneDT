"""Surface currents of the WV member (coupled D-Flow FM and SWAN, Posidonia
canopy in the vegetation module) over a Sentinel-2 true-colour scene of the
Stagnone di Marsala, for the WETWISE poster.

Input
    data/processed/poster_hero_wv.npz, written on simit by
    scripts/extract_poster_hero_simit.py from the map files of
    model/_veg_waves_ic3d (instant of largest mean surface speed after 36 h)
    data/raw/satellite/s2_cogs_july2025/S2C_33STB_20250708_0_L2A_B0[234].tif

Output
    docs/poster/assets/hero_currents.png

Another instant and output name can be given, as for the general-audience
poster, which uses 6 July 2025 00:30 from the run restarted on 2 July:
    python figure_poster_hero.py data/processed/poster_hero_wv_0706.npz hero_currents_0706.png 0.10
The optional third argument fixes the top of the colour scale (m/s), and a
fourth argument `field` draws speed as a colour field under short white
streamlines (general poster, 6 July 2025 23:00):
    python figure_poster_hero.py data/processed/poster_hero_wv_0706_23.npz hero_currents_0706_23.png 0.08 field
"""
import sys
from pathlib import Path

import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.path import Path as Path2D
import rasterio
from matplotlib.colors import LinearSegmentedColormap
from pyproj import Transformer
from rasterio.windows import from_bounds
from scipy.interpolate import griddata
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
S2 = ROOT / "data/raw/satellite/s2_cogs_july2025/S2C_33STB_20250708_0_L2A_B0{}.tif"
NPZ = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "data/processed/poster_hero_wv.npz")
OUT = ROOT / "docs/poster/assets" / (sys.argv[2] if len(sys.argv) > 2 else "hero_currents.png")
FIELD = len(sys.argv) > 4 and sys.argv[4] == "field"

LON = (12.408, 12.482)
LAT = (37.826, 37.912)
STEP = 20.0  # m, interpolation grid for the streamlines
WIDTH_CM = 23.0  # printed width on the poster, so that font sizes are true

PLACES = [("Isola Grande", 12.4435, 37.8775, "center"),
          ("Mozia", 12.4675, 37.8735, "center"),
          ("northern inlet", 12.4515, 37.9085, "right"),
          ("southern inlet", 12.4440, 37.8392, "left"),
          ("Marsala", 12.477, 37.833, "center")]

to_utm = Transformer.from_crs("EPSG:4326", "EPSG:32633", always_xy=True)


def bounds_utm():
    xs, ys = to_utm.transform([LON[0], LON[1], LON[0], LON[1]],
                              [LAT[0], LAT[0], LAT[1], LAT[1]])
    return min(xs), min(ys), max(xs), max(ys)


def s2_rgb(b):
    bands = []
    for n in (4, 3, 2):
        with rasterio.open(str(S2).format(n)) as src:
            win = from_bounds(*b, transform=src.transform)
            a = src.read(1, window=win).astype(float)
        bands.append(a)
    rgb = np.dstack(bands)
    lo, hi = np.percentile(rgb[rgb > 0], (1, 99.3))
    rgb = np.clip((rgb - lo) / (hi - lo), 0, 1) ** 0.85
    return rgb


def legend_wide(fig, ax, b, mappable, smax, halo):
    """Colour bar above, scale bar and north arrow below, in the open sea."""
    x0, y0 = b[0] + 700, b[1] + 700
    ax.plot([x0, x0 + 1000], [y0, y0], color="white", lw=4, solid_capstyle="butt")
    ax.text(x0 + 500, y0 + 180, "1 km", ha="center", color="white", fontsize=16,
            path_effects=halo)
    ax.annotate("N", xy=(x0 + 1600, y0 + 700), xytext=(x0 + 1600, y0 - 50),
                ha="center", color="white", fontsize=17, fontweight="bold",
                arrowprops=dict(arrowstyle="-|>", color="white", lw=2.5),
                path_effects=halo)
    cax = ax.inset_axes([0.06, 0.22, 0.30, 0.016])
    cb = fig.colorbar(mappable, cax=cax, orientation="horizontal")
    cb.outline.set_visible(False)
    step = 0.1 if smax > 0.25 else 0.05
    cb.set_ticks(np.arange(0, smax + 1e-9, step))
    cax.tick_params(colors="white", labelsize=15, length=0, pad=6)
    cb.set_label("surface speed (m/s)", color="white", fontsize=16, labelpad=8)
    cax.xaxis.set_label_position("top")


def legend_compact(fig, ax, b, mappable, halo):
    """Colour bar, scale bar and north arrow in one small box, lower left."""
    from matplotlib.patches import FancyBboxPatch
    W, H = b[2] - b[0], b[3] - b[1]
    ax.add_patch(FancyBboxPatch((0.02, 0.02), 0.30, 0.125,
                                boxstyle="round,pad=0,rounding_size=0.008",
                                transform=ax.transAxes, facecolor="#0d2137",
                                alpha=0.85, edgecolor="none", zorder=4))
    cax = ax.inset_axes([0.045, 0.098, 0.19, 0.010])
    cax.set_zorder(6)
    cb = fig.colorbar(mappable, cax=cax, orientation="horizontal")
    cb.outline.set_visible(False)
    vmax = mappable.norm.vmax
    cb.set_ticks([0, vmax / 2, vmax])
    cb.set_ticklabels([f"{t:g}" for t in (0, vmax / 2, vmax)])
    cax.tick_params(colors="white", labelsize=14, length=0, pad=4)
    cb.set_label("surface speed (m/s)", color="white", fontsize=15, labelpad=5)
    cax.xaxis.set_label_position("top")
    x0, y0 = b[0] + 0.045 * W, b[1] + 0.038 * H
    ax.plot([x0, x0 + 1000], [y0, y0], color="white", lw=3.5,
            solid_capstyle="butt", zorder=5)
    ax.text(x0 + 500, y0 + 0.008 * H, "1 km", ha="center", va="bottom",
            color="white", fontsize=14, zorder=5)
    xn = b[0] + 0.285 * W
    ax.annotate("N", xy=(xn, b[1] + 0.125 * H), xytext=(xn, b[1] + 0.032 * H),
                ha="center", va="bottom", color="white", fontsize=15,
                fontweight="bold", zorder=5,
                arrowprops=dict(arrowstyle="-|>", color="white", lw=2.2))


def main():
    b = bounds_utm()
    rgb = s2_rgb(b)
    d = np.load(NPZ)
    fx, fy = to_utm.transform(d["x"], d["y"])
    wet = d["mesh2d_waterdepth"] > 0.05
    fx, fy, u, v = fx[wet], fy[wet], d["u"][wet], d["v"][wet]

    gx = np.arange(b[0], b[2], STEP)
    gy = np.arange(b[1], b[3], STEP)
    GX, GY = np.meshgrid(gx, gy)
    U = griddata((fx, fy), u, (GX, GY), method="linear")
    V = griddata((fx, fy), v, (GX, GY), method="linear")
    tree = cKDTree(np.c_[fx, fy])
    dist, idx = tree.query(np.c_[GX.ravel(), GY.ravel()])
    # mask by the local cell size, so that the coarse offshore cells (about
    # 880 m) stay covered while the lagoon field stops at the shore
    spacing = tree.query(np.c_[fx, fy], k=2)[0][:, 1]
    far = (dist > np.maximum(90.0, 0.8 * spacing[idx])).reshape(GX.shape)
    U[far] = np.nan
    V[far] = np.nan
    S = np.hypot(U, V)

    w_cm, h_cm = WIDTH_CM, WIDTH_CM * (b[3] - b[1]) / (b[2] - b[0])
    fig = plt.figure(figsize=(w_cm / 2.54, h_cm / 2.54), dpi=400)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.imshow(rgb * 0.78, extent=(b[0], b[2], b[1], b[3]), origin="upper",
              interpolation="bicubic")
    smax = float(sys.argv[3]) if len(sys.argv) > 3 else np.nanpercentile(S, 99)
    if FIELD:
        # speed as a translucent colour field, flow direction as short white
        # streamlines, so that the lines do not read as contours
        cmap = plt.get_cmap("turbo")
        cmap = LinearSegmentedColormap.from_list(
            "hero", cmap(np.linspace(0.12, 0.98, 256)))
        # colour inside the lagoon only, the open sea keeps the satellite image
        poly = pd.read_csv(ROOT / "data/processed/lagoon_polygon_wgs84.csv")
        px, py = to_utm.transform(poly.lon.values, poly.lat.values)
        inside = Path2D(np.c_[px, py]).contains_points(
            np.c_[GX.ravel(), GY.ravel()], radius=-120.0).reshape(GX.shape)
        # the polygon reaches past the southern inlet onto the shallow bank
        # offshore, where the colour fades out over 750 m
        bx, by = to_utm.transform(12.4455, 37.845)
        fade = np.where(GY < by, np.clip((GX - (bx - 250.0)) / 750.0, 0, 1), 1.0)
        Sc = np.where(inside & (fade > 0), S, np.nan)
        mappable = ax.imshow(np.ma.masked_invalid(Sc), extent=(b[0], b[2], b[1], b[3]),
                             origin="lower", cmap=cmap, norm=plt.Normalize(0, smax),
                             alpha=0.72 * fade, interpolation="bilinear")
        sp = ax.streamplot(gx, gy, U, V, density=2.6, color="white", linewidth=1.1,
                           arrowsize=1.1, minlength=0.05, maxlength=0.9,
                           integration_direction="both")
        sp.lines.set_alpha(0.85)
    else:
        cmap = LinearSegmentedColormap.from_list(
            "hero", ["#8fd8f0", "#f4f1a6", "#ffc23d", "#ff7a3d"])
        lw = 0.5 + 2.4 * np.clip(S / smax, 0, 1)
        sp = ax.streamplot(gx, gy, U, V, density=4.2, color=S, cmap=cmap,
                           norm=plt.Normalize(0, smax), linewidth=lw, arrowsize=0.7,
                           minlength=0.12, maxlength=6.0, integration_direction="both")
        sp.lines.set_alpha(0.95)
        mappable = sp.lines

    halo = [pe.withStroke(linewidth=4, foreground="#0d2137", alpha=0.85)]
    for name, lon, lat, ha in PLACES:
        px, py = to_utm.transform(lon, lat)
        ax.text(px, py, name, ha=ha, va="center", color="white", fontsize=17,
                fontstyle="italic", path_effects=halo)

    if FIELD:
        legend_compact(fig, ax, b, mappable, halo)
    else:
        legend_wide(fig, ax, b, mappable, smax, halo)

    ax.set_xlim(b[0], b[2])
    ax.set_ylim(b[1], b[3])
    ax.set_axis_off()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=400)
    plt.close(fig)
    print(OUT, d["time"], f"smax {smax:.3f} m/s", f"{w_cm:.1f} x {h_cm:.1f} cm")


if __name__ == "__main__":
    main()
