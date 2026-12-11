"""Surface velocity, wave height and bed level of the WV member over the lagoon
at the instant of largest mean lagoon surface speed after spin-up, or at the
instant given as third argument (e.g. 2025-07-06T00:30).

Usage: python extract_poster_hero_simit.py <run dir> <out.npz> [time]"""
import glob
import sys

import numpy as np
import xarray as xr

run = sys.argv[1]
out = sys.argv[2]
BOX = (12.36, 12.50, 37.80, 37.94)

files = sorted(glob.glob(f"{run}/DFM_OUTPUT_*/*_map.nc"))
parts = []
for f in files:
    ds = xr.open_dataset(f, decode_times=True)
    x = ds["mesh2d_face_x"].values
    y = ds["mesh2d_face_y"].values
    ip = int(f.split("_map.nc")[0][-4:])
    own = ds["mesh2d_flowelem_domain"].values == ip if "mesh2d_flowelem_domain" in ds else np.ones_like(x, bool)
    sel = own & (x > BOX[0]) & (x < BOX[1]) & (y > BOX[2]) & (y < BOX[3])
    if sel.sum() == 0:
        ds.close()
        continue
    parts.append((ds, np.where(sel)[0]))
    print(f, sel.sum(), flush=True)

times = parts[0][0]["time"].values
t0 = times[0] + np.timedelta64(36, "h")
cand = np.where(times >= t0)[0]

# lagoon interior speed per time from the partitions inside the box
spd = np.zeros(cand.size)
n = 0
for ds, idx in parts:
    u = ds["mesh2d_ucx"].isel(time=cand, mesh2d_nFaces=idx).values[..., -1]
    v = ds["mesh2d_ucy"].isel(time=cand, mesh2d_nFaces=idx).values[..., -1]
    spd += np.nansum(np.hypot(u, v), axis=1)
    n += idx.size
spd /= n
it = cand[int(np.argmax(spd))]
if len(sys.argv) > 3:  # explicit instant, e.g. 2025-07-06T00:30
    it = int(np.argmin(np.abs(times - np.datetime64(sys.argv[3]))))
print("time", times[it], "mean speed", spd.max(), flush=True)

keep = {}
for ds, idx in parts:
    d = {"x": ds["mesh2d_face_x"].values[idx], "y": ds["mesh2d_face_y"].values[idx],
         "bl": ds["mesh2d_flowelem_bl"].values[idx]}
    d["u"] = ds["mesh2d_ucx"].isel(time=it, mesh2d_nFaces=idx).values[..., -1]
    d["v"] = ds["mesh2d_ucy"].isel(time=it, mesh2d_nFaces=idx).values[..., -1]
    d["ub"] = ds["mesh2d_ucx"].isel(time=it, mesh2d_nFaces=idx).values[..., 0]
    d["vb"] = ds["mesh2d_ucy"].isel(time=it, mesh2d_nFaces=idx).values[..., 0]
    d["s1"] = ds["mesh2d_s1"].isel(time=it, mesh2d_nFaces=idx).values
    for k in ("mesh2d_hwav", "mesh2d_waterdepth"):
        if k in ds:
            d[k] = ds[k].isel(time=it, mesh2d_nFaces=idx).values
    for k, v in d.items():
        keep.setdefault(k, []).append(v)
np.savez_compressed(out, time=str(times[it]), **{k: np.concatenate(v) for k, v in keep.items()})
print("saved", out)
