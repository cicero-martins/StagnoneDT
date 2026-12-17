"""Regenerate SWAN .dep bathymetry files from the FM unstructured mesh.

The original outer SWAN bathymetry was sourced from an external dataset (likely
GEBCO or EMODnet) with a 500-m clamp on offshore depths and shows up to ~100 m
disagreement against the FM mesh in the same physical cells. Both grids are
therefore derived from the FM mesh, as a single explicit source.

The depths are computed at the points of the existing SWAN grids, read from
`wave/swan_grid_outer.grd` and `wave/swan_grid.grd`, and written in the
Delft3D layout of (n+1) x (m+1) values whose last row and column are dummies
(edge copies here). FM bathy convention: z is bedlevel, negative below MSL.
SWAN convention: depth, positive below MSL. Points where the FM bed is above
MSL are marked with the SWAN dry flag -99.

The FM mesh represents an island as a hole, and the linear interpolator works
on the convex hull of the nodes, so the holes (Isola Lunga, Mozia, Santa
Maria, Favignana, Levanzo, Marettimo) would receive depths interpolated from
the surrounding water. A SWAN point inside the bounding box of the mesh that
no FM face contains is therefore dry. The outer grid starts 0.01 degree west
and south of the mesh and ends north of it, beyond the open FM boundaries, and
its rows and columns there copy the first row or column inside the mesh, so
that the open SWAN boundaries stay wet where the sea is and dry where Sicily
reaches them.

These dry points act only with `FlowBedLevel = 1` in the MDW. With
`FlowBedLevel = 2` D-Waves extends the FM bed over every SWAN point outside
the FM mesh, and the islands become water whatever the .dep holds.

Usage:
    python scripts/regen_swan_bathy_from_fm.py <model_dir> [--no-mask]

`--no-mask` drops the containment test (convex-hull interpolation only).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import scipy.interpolate as si
import xarray as xr
from matplotlib.path import Path as MplPath
from scipy.spatial import cKDTree

GRIDS = {
    'outer': ('swan_grid_outer.grd', 'swan_bathy_outer.dep'),
    'inner': ('swan_grid.grd', 'swan_bathy.dep'),
}

DRY_FLAG = -99.0


def read_grd(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """Read a Delft3D/RGFGRID .grd file and return x, y of shape (n, m)."""
    lines = path.read_text().splitlines()
    k = 0
    while not re.match(r'^\s*\d+\s+\d+\s*$', lines[k]):
        k += 1
    m, n = map(int, lines[k].split())
    body = ' '.join(lines[k + 2:])
    body = re.sub(r'ETA=\s*\d+', ' ', body)
    vals = np.array(body.split(), float)
    x = vals[:m * n].reshape(n, m)
    y = vals[m * n:2 * m * n].reshape(n, m)
    return x, y


def inside_fm_mesh(ds: xr.Dataset, px: np.ndarray, py: np.ndarray) -> np.ndarray:
    """True where the point (px, py) lies inside at least one FM face."""
    nx = ds['mesh2d_node_x'].values
    ny = ds['mesh2d_node_y'].values
    fnc = ds['mesh2d_face_nodes']
    start = int(fnc.attrs.get('start_index', 0))
    conn = fnc.values
    if conn.dtype.kind == 'f':
        conn = np.where(np.isnan(conn), -1, conn).astype(int)
    valid = conn >= start
    idx = np.where(valid, conn - start, 0)
    fx = np.where(valid, nx[idx], np.nan)
    fy = np.where(valid, ny[idx], np.nan)
    cx, cy = np.nanmean(fx, axis=1), np.nanmean(fy, axis=1)
    rmax = np.nanmax(np.hypot(fx - cx[:, None], fy - cy[:, None]))
    tree = cKDTree(np.column_stack([cx, cy]))
    pts = np.column_stack([px.ravel(), py.ravel()])
    inside = np.zeros(len(pts), bool)
    for k, cand in enumerate(tree.query_ball_point(pts, r=rmax)):
        for f in cand:
            v = valid[f]
            if MplPath(np.column_stack([fx[f, v], fy[f, v]])).contains_point(
                    pts[k], radius=1e-9):
                inside[k] = True
                break
    return inside.reshape(px.shape)


def regen_bathy(net_file: Path, model_dir: Path, mask: bool = True) -> dict:
    """Regenerate both SWAN .dep files in model_dir/wave/ from the FM net file."""
    print(f'Reading FM mesh from {net_file} ...')
    ds = xr.open_dataset(net_file)
    fmx = ds['mesh2d_node_x'].values
    fmy = ds['mesh2d_node_y'].values
    fmz = ds['mesh2d_node_z'].values
    valid = ~np.isnan(fmz) & ~np.isnan(fmx) & ~np.isnan(fmy)
    fmx, fmy, fmz = fmx[valid], fmy[valid], fmz[valid]
    print(f'  {valid.sum()} valid nodes (dropped {(~valid).sum()} NaN), '
          f'z range [{fmz.min():.2f}, {fmz.max():.2f}], median {np.median(fmz):.2f} m')
    interp = si.LinearNDInterpolator(np.column_stack([fmx, fmy]), fmz)
    x0, x1, y0, y1 = fmx.min(), fmx.max(), fmy.min(), fmy.max()

    wave_dir = model_dir / 'wave'
    stats = {}
    for grid_name, (grd_name, dep_name) in GRIDS.items():
        gx, gy = read_grd(wave_dir / grd_name)
        z = interp(gx, gy)
        n_beyond = n_hole = 0
        if mask:
            hole = ~inside_fm_mesh(ds, gx, gy)
            n_hole = int((hole & ~np.isnan(z) & (z < 0)).sum())
            z[hole] = np.nan
            # West, south and north are open FM boundaries; east is Sicily.
            # Rows and columns entirely beyond them copy the first row or
            # column inside, land included.
            w = np.where(gx.max(axis=0) < x0)[0]
            s = np.where(gy.max(axis=1) < y0)[0]
            nn = np.where(gy.min(axis=1) > y1)[0]
            if w.size:
                z[:, w] = z[:, [w.max() + 1]]
            if s.size:
                z[s, :] = z[[s.max() + 1], :]
            if nn.size:
                z[nn, :] = z[[nn.min() - 1], :]
            n_beyond = int(w.size * gx.shape[0] + (s.size + nn.size) * gx.shape[1])
        depth = -z
        depth = np.where(np.isnan(depth) | (depth <= 0), DRY_FLAG, depth)
        out = np.pad(depth, ((0, 1), (0, 1)), mode='edge')

        out_path = wave_dir / dep_name
        write_swan_dep(out, out_path)
        wet = depth[depth != DRY_FLAG]
        stats[grid_name] = {'shape': out.shape, 'n_wet': int(wet.size),
                            'n_dry': int((depth == DRY_FLAG).sum()),
                            'n_beyond_fm': n_beyond, 'n_hole_dry': n_hole}
        print(f'  {grid_name} -> {out_path}: grid {gx.shape}, written {out.shape}, '
              f'{wet.size} wet, {(depth == DRY_FLAG).sum()} dry '
              f'({n_hole} wet points of the hull set dry, {n_beyond} beyond FM extended)')
    return stats


def write_swan_dep(depth: np.ndarray, path: Path, ncols_per_line: int = 12) -> None:
    """Write a 2D depth array to a SWAN .dep file in the standard 12-col format."""
    ny, nx = depth.shape
    with open(path, 'w', newline='\n') as f:
        for j in range(ny):
            for i in range(nx):
                f.write(f' {depth[j, i]:16.7e}')
                if (i + 1) % ncols_per_line == 0:
                    f.write('\n')
            if nx % ncols_per_line != 0:
                f.write('\n')


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    model_dir = Path(args[0]) if args else Path('model/dflowfm_v03d')
    net_file = model_dir / 'Stagnone_dxy01_15m_net.nc'
    if not net_file.exists():
        raise FileNotFoundError(f'FM net file not found at {net_file}')
    regen_bathy(net_file, model_dir, mask='--no-mask' not in sys.argv)


if __name__ == '__main__':
    main()
