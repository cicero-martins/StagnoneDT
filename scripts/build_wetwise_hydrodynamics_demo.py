"""Build the WetWise Hydrodynamics portal from the regridded caches.

Consumes demo_coarse.nc / demo_fine.nc as written by regrid_wetwise_source.py
(which is the step that talks to the 37 GB of partitioned FM output, and which
normally runs on the compute server).  This script only turns those caches into
the browser payload, so it is cheap to re-run while iterating on the front end.

Payload
    data/meta.json                 times, grids, colour ranges, station series
    data/<grid>_<var>.u16          scalar fields, uint16 + scale/offset
    data/vel/<grid>_d<nn>.i16      velocity by calendar day, int16 mm/s
    data/land.geojson              land boundary, all four lagoon islands
    hindcast.html                  the hindcast page
    index.html                     redirect to forecast/index.html, the landing page

Run
    python scripts/build_wetwise_hydrodynamics_demo.py
    python -m http.server 8080 --directory outputs/wetwise_tab/demo_hydrodynamics
"""
from pathlib import Path
import collections
import json

import numpy as np
import pandas as pd
import xarray as xr

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / 'outputs' / 'wetwise_tab' / 'demo_hydrodynamics'
DATA_DIR = OUT_DIR / 'data'
VEL_DIR = DATA_DIR / 'vel'
CACHE = {'coarse': OUT_DIR / 'demo_coarse.nc', 'fine': OUT_DIR / 'demo_fine.nc'}
# The turbidity layer is a scenario of its own, on a shorter window and from
# another run, so it keeps its own cache and its own provenance line.
TRACER_CACHE = {'coarse': OUT_DIR / 'demo_tracer_coarse.nc',
                'fine': OUT_DIR / 'demo_tracer_fine.nc'}
TRACER_LABEL = '_veg_hv040_3d_tracer'
TRACER_DESC = ('canopy member started 1 July from stratified profiles, '
               'instantaneous unit patch at Birgi and at the Trapani saltpans')
LDB = ROOT / 'data' / 'processed' / 'sicily_v05_manualEdited.ldb'
INSITU = ROOT / 'data' / 'processed' / 'insitu_2025-26'
# the hindcast page is hindcast.html, and index.html at the root of the portal
# sends the visitor to the forecast page, which is the landing page
HTML = OUT_DIR / 'hindcast.html'
LANDING = 'forecast/index.html'

# WAV+VEG of the stratified ensemble of Paper 1 runs 2-10 July, restarted from
# the WAV member of the same start, so the source is that WAV member up to
# 14:00 on 2 July, a tidal phase at which the two members agree in lagoon
# water level within 0.006 m (median) (splice_wetwise_members.py).
SRC_LABEL = 'WAV+VEG'
SRC_DESC = ('waves and seagrass canopy, fixed bed, stratified initial state '
            '(canopy from 2 July 14:00, waves alone before)')
# Window kept out of the choice of the opening frame (None for no window).
START_AVOID = ('2025-07-02T00:00', '2025-07-03T00:00')
# Frames dropped at the start of the run: the first day carries the adjustment
# of the model to its initial state (or to the restart in the forecast).
SKIP_FRAMES = 48
# Opening frame forced to this instant (None: the liveliest frame).
START_AT = None
# Page of the portal built here: 'hindcast' at the root of the published
# prefix, 'forecast' under forecast/ (build_wetwise_forecast.py).
PAGE_KIND = 'hindcast'
# First instant of the forecast part of the run (None in the hindcast); the
# timeline labels the frames before it as analysis.
FC_START = None
# Panel of the wind (and rain, when the loader returns it) at the top right.
MET_LABEL = 'Wind, Altavilla Est'
MET_TITLE = 'Wind at the Altavilla Est station, 30 min mean'

ZOOM_FINE = 12
# Automatic range of the currents [m/s] by zoom above the opening view, in
# pairs (zoom steps above the minimum zoom, range); below the first step the
# range is that of the grid on screen. The opening view keeps the offshore p95
# (~1.5 m/s), and the lagoon p95 (~0.13 m/s) one step in made the particles
# race across the coarse field still in view, so an intermediate range covers
# the next two steps. The particles advance in proportion to the range, so it
# sets their speed as well as their colour. None leaves the range to the grid.
VEL_AUTO_ZOOM = [[0.5, 0.7], [1.5, 0.15]]
FRAMES_PER_DAY = 48
U16_NAN = 65535
I16_NAN = -32768

# The fine grid overshoots the lagoon so the detail view has a margin, but that
# margin is open sea west of Isola Grande and it dominates the statistics: over
# the whole fine grid the p95 current is 0.61 m/s, while inside the lagoon it is
# 0.16.  Colour ranges and the particle anchor for the detail view are therefore
# derived over the lagoon proper, not over the whole grid.
LAGOON_STATS_BOX = (12.435, 12.490, 37.832, 37.903)   # lon0, lon1, lat0, lat1

# Gauge positions of the observation file of the model (Stagnone_dxy01_15m_obs.xyn).
STATIONS = {
    'BocaNord':    {'csv': 'BN_wl_UTC.csv', 'lon': 12.457240, 'lat': 37.905274},
    'BocaSud':     {'csv': 'BS_wl_UTC.csv', 'lon': 12.449667, 'lat': 37.842221},
    'AltaVilaEst': {'csv': 'AE_wl_UTC.csv', 'lon': 12.451652, 'lat': 37.891785},
}
# Names shown on the page; the keys above remain those of the in-situ files.
STATION_LABELS = {'BocaNord': 'North Mouth', 'BocaSud': 'South Mouth',
                  'AltaVilaEst': 'Altavilla Est'}
# Wind of the arrow at the top right: eastward and northward components [m/s]
# of the Altavilla Est station, 10 min record.
WIND_CSV = 'AE_wind_UTC.csv'
# Station series drawn as anomalies about their means after the first day,
# since the gauges have no datum in common with the model.
STA_ANOMALY = True

def _cmap_stops(name, k=13):
    """Sample a real matplotlib / cmocean colormap instead of eyeballing hex."""
    import matplotlib
    import matplotlib.colors as mcolors
    import cmocean  # noqa: F401  (registers the cmo.* names)
    cm = matplotlib.colormaps[name]
    return [mcolors.to_hex(cm(x)) for x in np.linspace(0, 1, k)]


def build_cmaps():
    """The palette the front end offers, Copernicus-style names first.

    'wetwise-*' are the ramps validated with the dataviz skill's ordinal
    checker against this dark basemap (monotone lightness, adjacent dL >= 0.06,
    extreme step clearing 2:1 on the surface, single hue per arm).  The
    scientific colormaps below are perceptually uniform by construction.
    """
    return {
        'viridis': _cmap_stops('viridis'),
        'balance': _cmap_stops('cmo.balance'),
        'thermal': _cmap_stops('cmo.thermal'),
        'haline': _cmap_stops('cmo.haline'),
        'amp': _cmap_stops('cmo.amp'),
        'wetwise-div': ['#b8e2f7', '#74c2e8', '#3f9ad1', '#2f6f9e',
                        '#3a3f46',
                        '#a35a34', '#d1803f', '#e8a860', '#f7d3a0'],
        'wetwise-teal': ['#1a6b80', '#2a8ba1', '#45a9bd', '#79cdda', '#c2eef6'],
        'wetwise-amber': ['#8a5410', '#b8720f', '#d9911c',
                          '#e8ae3d', '#f3ca70', '#ffe9a8'],
    }


DEFAULT_CMAP = {'wl': 'viridis', 'hwav': 'balance', 'vel': 'wetwise-amber',
                'turbidity': 'amp'}


# -- land boundary ----------------------------------------------------------

def _read_ldb(path):
    polys = collections.OrderedDict()
    cur, skip = None, 0
    for line in path.read_text(errors='ignore').splitlines():
        s = line.split()
        if not s:
            continue
        if s[0][0].isalpha():
            cur = s[0]
            polys[cur] = []
            skip = 1
            continue
        if skip:
            skip = 0
            continue
        try:
            x, y = float(s[0]), float(s[1])
        except ValueError:
            continue
        if cur and np.isfinite(x) and np.isfinite(y):
            polys[cur].append((x, y))
    return polys


def _rdp(pts, tol):
    """Ramer-Douglas-Peucker, iterative so long coastlines can't blow the stack."""
    pts = np.asarray(pts)
    if len(pts) < 3:
        return pts
    keep = np.zeros(len(pts), bool)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i0, i1 = stack.pop()
        if i1 <= i0 + 1:
            continue
        a, b = pts[i0], pts[i1]
        seg = b - a
        L = np.hypot(*seg)
        chunk = pts[i0 + 1:i1]
        if L == 0:
            d = np.hypot(*(chunk - a).T)
        else:
            d = np.abs(np.cross(seg, chunk - a)) / L
        k = int(np.argmax(d))
        if d[k] > tol:
            idx = i0 + 1 + k
            keep[idx] = True
            stack.append((i0, idx))
            stack.append((idx, i1))
    return pts[keep]


def build_land_geojson():
    """GeoJSON of the land boundary.

    Only long coastlines get simplified.  The old build ran a single 0.0003 deg
    tolerance over everything, which is wider than Isola della Scuola is across
    (~83 m), so a blanket tolerance would erase the very island we are trying
    to restore.
    """
    polys = _read_ldb(LDB)
    feats = []
    for name, pts in polys.items():
        if len(pts) < 4:
            continue
        arr = np.asarray(pts)
        arr = _rdp(arr, 0.0003) if len(arr) > 1500 else arr
        if len(arr) < 4:
            continue
        ring = arr.tolist()
        if ring[0] != ring[-1]:
            ring.append(ring[0])
        feats.append({'type': 'Feature',
                      'properties': {'name': name},
                      'geometry': {'type': 'Polygon', 'coordinates': [ring]}})
        print(f'  {name:22s} {len(pts):6d} -> {len(arr):6d} pts')
    return {'type': 'FeatureCollection', 'features': feats}


# -- payload ----------------------------------------------------------------

# The point-in-face mask leaves a strip between the outermost mesh faces and
# the drawn coastline, up to one face wide, and the cells that fall dry along
# the shore leave patches of their own; both showed as dark bands along every
# coast.  The outermost ring of cells is also unreliable: the barycentric
# interpolation of regrid_wetwise_source.py takes part of its value from
# neighbouring dry faces, whose water level is their bed level, so a ring one
# cell wide stood out in bright colours along every shore and around the
# islands.  The scalar fields therefore lose EDGE_TRIM_CELLS cells along every
# edge of the wet area, and the empty cells within reach of the remaining ones
# take the value of the nearest of them, frame by frame.  The reach is the
# larger of COAST_FILL_M and COAST_FILL_CELLS cells, so that the 270 m grid
# also reaches the coastline where the mesh stops short of it (Marettimo and
# the other Egadi islands).  The land overlay is drawn above the fields, so the
# extension shows only on the water side of the coastline.  The velocity is
# left as regridded, since the particles are seeded only where it is defined.
COAST_FILL_M = 400.0
COAST_FILL_CELLS = 5
EDGE_TRIM_CELLS = 1
UNFILLED = ('mesh2d_ucx', 'mesh2d_ucy')


def fill_coast(ds):
    """Edge trim and nearest-valid-cell extension of the scalar fields."""
    from scipy.ndimage import binary_erosion, distance_transform_edt
    lons, lats = ds['lon'].values, ds['lat'].values
    dy = abs(lats[1] - lats[0]) * 111320.0
    dx = abs(lons[1] - lons[0]) * 111320.0 * np.cos(np.radians(lats.mean()))
    reach = max(COAST_FILL_M, COAST_FILL_CELLS * max(dx, dy))
    ring = np.ones((3, 3), bool)
    n_trim = n_fill = 0
    for v in ds.data_vars:
        if ds[v].dims != ('time', 'lat', 'lon') or v in UNFILLED:
            continue
        a = ds[v].values
        for t in range(a.shape[0]):
            valid = np.isfinite(a[t])
            if not valid.any() or valid.all():
                continue
            core = binary_erosion(valid, structure=ring,
                                  iterations=EDGE_TRIM_CELLS, border_value=1)
            if not core.any():
                continue
            dist, (ii, jj) = distance_transform_edt(
                ~core, sampling=(dy, dx), return_indices=True)
            fill = ~core & (dist <= reach)
            out = np.where(core, a[t], np.nan)
            out[fill] = a[t][ii[fill], jj[fill]]
            a[t] = out
            n_trim += int((valid & ~core).sum())
            n_fill += int(fill.sum())
        ds[v].values = a
    n_t = max(ds.sizes['time'], 1)
    print(f'  coastal strip: reach {reach:.0f} m, {n_trim / n_t:.0f} edge cells '
          f'replaced and {n_fill / n_t:.0f} cells filled per frame, all scalar fields')
    return ds

def write_scalar(ds, var, grid, vmax_hint=None):
    """uint16 with scale/offset; U16_NAN marks dry / outside the mesh."""
    a = ds[var].values.astype(np.float32)
    finite = np.isfinite(a)
    lo = float(np.nanmin(a)) if finite.any() else 0.0
    hi = float(np.nanmax(a)) if finite.any() else 1.0
    if hi <= lo:
        hi = lo + 1e-6
    scale = (hi - lo) / (U16_NAN - 1)
    q = np.full(a.shape, U16_NAN, np.uint16)
    q[finite] = np.round((a[finite] - lo) / scale).astype(np.uint16)

    path = DATA_DIR / f'{grid}_{var}.u16'
    path.write_bytes(q.tobytes())
    print(f'  {path.name:34s} {path.stat().st_size/1e6:7.1f} MB')
    return {'offset': lo, 'scale': scale, 'file': f'data/{path.name}'}


def write_velocity(ds, grid, n_days):
    """int16 mm/s per calendar day, rows already flipped north-first."""
    u = ds['mesh2d_ucx'].values.astype(np.float32)
    v = ds['mesh2d_ucy'].values.astype(np.float32)
    u = u[:, ::-1, :]
    v = v[:, ::-1, :]
    n_t = u.shape[0]
    for d in range(n_days):
        t0, t1 = d * FRAMES_PER_DAY, min((d + 1) * FRAMES_PER_DAY, n_t)
        if t0 >= n_t:
            break
        out = []
        for arr in (u[t0:t1], v[t0:t1]):
            q = np.full(arr.shape, I16_NAN, np.int16)
            ok = np.isfinite(arr)
            q[ok] = np.clip(np.round(arr[ok] * 1000), -32767, 32767).astype(np.int16)
            out.append(q)
        path = VEL_DIR / f'{grid}_d{d:02d}.i16'
        path.write_bytes(np.concatenate(out).tobytes())
    print(f'  vel/{grid}_d*.i16  {n_days} days, '
          f'{sum(p.stat().st_size for p in VEL_DIR.glob(f"{grid}_d*.i16"))/1e6:.1f} MB')


def frame_stats(a, cut):
    """Per-timestep p2 / p98 / mean over the focus area.

    The colour range normally comes from the pooled distribution over ALL
    times, but within any single frame the field occupies only a fraction of
    it -- in a 3 km window of the lagoon the tide moves the whole water body
    almost in phase, so the instantaneous spread is ~12% of the temporal one
    and 88% of the ramp goes unused.  These let the front end rescale to the
    frame, or show the departure from the frame mean.
    """
    sub = cut(a).reshape(a.shape[0], -1) if cut is not None else a.reshape(a.shape[0], -1)
    with np.errstate(all='ignore'):
        lo = np.nanpercentile(sub, 2, axis=1)
        hi = np.nanpercentile(sub, 98, axis=1)
        mn = np.nanmean(sub, axis=1)
    f = lambda v: [None if not np.isfinite(x) else round(float(x), 4) for x in v]
    return {'lo': f(lo), 'hi': f(hi), 'mean': f(mn)}


def load_station_obs(times):
    T0, T1 = times[0], times[-1]
    out = {}
    for name, info in STATIONS.items():
        fp = INSITU / info['csv']
        if not fp.exists():
            out[name] = None
            continue
        df = (pd.read_csv(fp, parse_dates=['time'], index_col='time')
                .sort_index().loc[T0:T1])
        if df.empty:
            out[name] = None
            continue
        cols = [c for c in df.columns
                if any(k in c.lower() for k in
                       ('wl', 'waterlevel', 'water_level', 'h_m', 'level'))]
        col = cols[0] if cols else df.columns[0]
        s = df[col].resample('30min').mean().reindex(times)
        out[name] = [None if not np.isfinite(x) else round(float(x), 3)
                     for x in s.values]
    return out


def load_wind(times):
    """Wind of the Altavilla Est station, as 30 min means of the eastward and
    northward components at the frames of the portal.

    The station stands inside the lagoon and is the source of the wind blend
    that forces the model over it. Frames without record carry None."""
    fp = INSITU / WIND_CSV
    if not fp.exists():
        return None
    df = pd.read_csv(fp, parse_dates=['time'], index_col='time').sort_index()
    half = pd.Timedelta(minutes=15)
    df = df.loc[times[0] - half:times[-1] + half, ['u10', 'v10']]
    # centred means, so the arrow of a frame describes the 30 min around it
    m = df.resample('30min', offset='15min').mean()
    m.index = m.index + half
    m = m.reindex(times)
    f = lambda v: [None if not np.isfinite(x) else round(float(x), 2) for x in v]
    return {'u': f(m['u10'].values), 'v': f(m['v10'].values)}


def station_model(dsf, dsc):
    """Sample the model at each station, preferring the fine grid."""
    out = {}
    for name, info in STATIONS.items():
        series = None
        for ds in (dsf, dsc):
            lons, lats = ds['lon'].values, ds['lat'].values
            if not (lons[0] <= info['lon'] <= lons[-1] and
                    lats[0] <= info['lat'] <= lats[-1]):
                continue
            i = int(np.abs(lons - info['lon']).argmin())
            j = int(np.abs(lats - info['lat']).argmin())
            col = ds['mesh2d_s1'].values[:, j, i]
            if np.isfinite(col).any():
                series = col
                break
        out[name] = (None if series is None else
                     [None if not np.isfinite(x) else round(float(x), 3)
                      for x in series])
    return out


def station_anomaly(obs, mod, times, skip):
    """Observed and modelled series as anomalies about their own means.

    The gauges of the lagoon share no common datum with each other or with the
    model, so the absolute levels differ by an offset that carries no dynamic
    information. Each mean is taken over the same instants, those after the
    first `skip` frames (the model leaving its initial state) at which both
    series exist, so that the two anomalies are directly comparable. The means
    are returned with the series, since their difference is the datum offset.
    """
    o_out, m_out, means = {}, {}, {}
    for name in mod:
        o = np.array([np.nan if v is None else v for v in (obs.get(name) or [])], float)
        m = np.array([np.nan if v is None else v for v in (mod.get(name) or [])], float)
        n = len(times)
        o = o[:n] if o.size else np.full(n, np.nan)
        m = m[:n] if m.size else np.full(n, np.nan)
        o = np.pad(o, (0, n - o.size), constant_values=np.nan)
        m = np.pad(m, (0, n - m.size), constant_values=np.nan)
        win = np.zeros(n, bool)
        win[skip:] = True
        both = win & np.isfinite(m) & (np.isfinite(o) if np.isfinite(o).any() else True)
        mo = float(np.nanmean(o[both])) if np.isfinite(o[both]).any() else None
        mm = float(np.nanmean(m[both])) if np.isfinite(m[both]).any() else None
        means[name] = {'obs': None if mo is None else round(mo, 3),
                       'model': None if mm is None else round(mm, 3)}

        def ser(a, mu, raw):
            if raw is None or mu is None:
                return raw
            return [None if not np.isfinite(x) else round(float(x - mu), 3) for x in a]
        o_out[name] = ser(o, mo, obs.get(name))
        m_out[name] = ser(m, mm, mod.get(name))
    return o_out, m_out, means


def pad_tracer(tracer, host):
    """The tracer run is shorter than the portal axis, so the tail is empty.

    Frames are matched by position, both caches starting at the same instant
    on the same half-hour grid, which is asserted rather than assumed.
    """
    assert tracer['time'].values[0] == host['time'].values[0]
    assert tracer['time'].values[1] == host['time'].values[1]
    a = tracer['turbidity'].values
    out = np.full((host.sizes['time'],) + a.shape[1:], np.nan, np.float32)
    out[:a.shape[0]] = a
    return xr.DataArray(out, dims=['time', 'lat', 'lon'])


def build():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    VEL_DIR.mkdir(parents=True, exist_ok=True)

    ds = {}
    n_tracer = 0
    for g, path in CACHE.items():
        d = xr.open_dataset(path).load()
        tp = TRACER_CACHE[g]
        if tp.exists():
            t = xr.open_dataset(tp).load()
            d = d.assign(turbidity=pad_tracer(t, d))
            n_tracer = max(int(t.sizes['time']) - SKIP_FRAMES, 0)
            t.close()
        ds[g] = fill_coast(d.isel(time=slice(SKIP_FRAMES, None)))
    times = pd.to_datetime(ds['coarse']['time'].values)
    n_t = len(times)
    n_days = int(np.ceil(n_t / FRAMES_PER_DAY))
    print(f'{n_t} timesteps, {n_days} days, source {SRC_LABEL}')

    meta = {
        'source': SRC_LABEL,
        'source_desc': SRC_DESC,
        'times': [t.strftime('%Y-%m-%d %H:%M') for t in times],
        'n_t': n_t,
        'n_days': n_days,
        'frames_per_day': FRAMES_PER_DAY,
        'u16_nan': U16_NAN,
        'i16_nan': I16_NAN,
        'zoom_fine': ZOOM_FINE,
        'vel_auto_zoom': VEL_AUTO_ZOOM,
        'turbidity_src': TRACER_LABEL if n_tracer else None,
        'turbidity_desc': TRACER_DESC if n_tracer else None,
        'turbidity_n_t': n_tracer,
        'cmaps': build_cmaps(),
        'default_cmap': DEFAULT_CMAP,
        'grids': {},
    }

    for g in ('coarse', 'fine'):
        d = ds[g]
        lons, lats = d['lon'].values, d['lat'].values
        print(f'[{g}] {lons.size}x{lats.size}')

        s1 = d['mesh2d_s1'].values
        hw = d['mesh2d_hwav'].values if 'mesh2d_hwav' in d else None
        tb = d['turbidity'].values if 'turbidity' in d else None
        spd = np.hypot(d['mesh2d_ucx'].values, d['mesh2d_ucy'].values)

        if g == 'fine':
            b = LAGOON_STATS_BOX
            si = (lons >= b[0]) & (lons <= b[1])
            sj = (lats >= b[2]) & (lats <= b[3])
            cut = lambda a: None if a is None else a[:, sj, :][:, :, si]
            print(f'[{g}] statistics over the lagoon box '
                  f'({int(si.sum())}x{int(sj.sum())} of {lons.size}x{lats.size})')
        else:
            cut = lambda a: a
        s1_s, hw_s, spd_s, tb_s = cut(s1), cut(hw), cut(spd), cut(tb)

        def pct(a, q):
            a = a[np.isfinite(a)]
            return float(np.percentile(a, q)) if a.size else 1.0

        def pct_above(a, floor, q):
            if a is None:
                return 1.0
            a = a[np.isfinite(a) & (a > floor)]
            return float(np.percentile(a, q)) if a.size else 1.0

        # Per-view defaults: the lagoon runs an order of magnitude slower than
        # the open sea, so one shared range leaves one of the two views flat.
        meta['grids'][g] = {
            'lon0': float(lons[0]), 'lat0': float(lats[0]),
            'lon1': float(lons[-1]), 'lat1': float(lats[-1]),
            'nx': int(lons.size), 'ny': int(lats.size),
            'dx': float(lons[1] - lons[0]), 'dy': float(lats[1] - lats[0]),
            'wl': write_scalar(d, 'mesh2d_s1', g),
            'hwav': write_scalar(d, 'mesh2d_hwav', g) if hw is not None else None,
            'turbidity': write_scalar(d, 'turbidity', g) if tb is not None else None,
            'range': {
                'wl': round(max(pct(np.abs(s1_s), 98), 0.05), 3),
                'hwav': round(max(pct(hw_s, 98), 0.05), 3) if hw is not None else 1.0,
                'vel': round(max(pct(spd_s, 95), 0.02), 3),
                # the tracer is zero over most of the domain at any instant,
                # so the range comes from the part of it that is coloured
                'turbidity': round(max(pct_above(tb_s, 0.002, 98), 0.02), 3)
                               if tb is not None else 1.0,
            },
            # Representative current for this view.  Particle motion is scaled
            # against this rather than against the p95 ceiling: the lagoon's
            # median is only ~7% of its p95, so anchoring on the ceiling leaves
            # ordinary currents sub-pixel and invisible.
            'vel_typ': round(max(pct(spd_s, 50), 0.005), 4),
            'frames': {
                'wl': frame_stats(s1, cut),
                'hwav': frame_stats(hw, cut) if hw is not None else None,
                'turbidity': frame_stats(tb, cut) if tb is not None else None,
            },
            # Slider ceiling: the raw maximum is a rare spike, and anchoring
            # the travel to it leaves the useful band squeezed into the first
            # few percent of the slider.  Cap at 4x the default instead.
            'range_max': {
                'wl': round(min(pct(np.abs(s1_s), 100) * 1.05,
                                4 * max(pct(np.abs(s1_s), 98), 0.05)), 3),
                'hwav': round(min(pct(hw_s, 100) * 1.05,
                                  4 * max(pct(hw_s, 98), 0.05)), 3) if hw is not None else 2.0,
                'vel': round(min(pct(spd_s, 100) * 1.05,
                                 4 * max(pct(spd_s, 95), 0.02)), 3),
                'turbidity': 1.0,
            },
        }
        write_velocity(d, g, n_days)

    print('Stations ...')
    meta['sta_obs'] = load_station_obs(times)
    meta['sta_model'] = station_model(ds['fine'], ds['coarse'])
    if STA_ANOMALY:
        meta['sta_obs'], meta['sta_model'], meta['sta_mean'] = station_anomaly(
            meta['sta_obs'], meta['sta_model'], times, max(FRAMES_PER_DAY - SKIP_FRAMES, 0))
        meta['sta_anom'] = True
    meta['sta_info'] = {k: {'lon': v['lon'], 'lat': v['lat']}
                        for k, v in STATIONS.items()}
    meta['sta_label'] = {k: STATION_LABELS.get(k, k) for k in STATIONS}
    met = load_wind(times)
    meta['wind'] = met and {'u': met['u'], 'v': met['v']}
    meta['rain'] = met.get('rain') if met else None
    meta['met_label'] = MET_LABEL
    meta['met_title'] = MET_TITLE
    meta['fc_start'] = FC_START

    # Open on a lively instant rather than on t=0, which is the flat initial
    # condition: currents are still zero there and the lagoon is level, so the
    # portal looks broken before you touch the timeline.  Pick the frame with
    # the widest instantaneous water-level spread inside the lagoon, ignoring
    # the first and last quarter of the run.
    fr = meta['grids']['fine']['frames']['wl']
    spread = np.array([np.nan if (lo is None or hi is None) else hi - lo
                       for lo, hi in zip(fr['lo'], fr['hi'])])
    win = spread.copy()
    win[:n_t // 4] = np.nan
    win[3 * n_t // 4:] = np.nan
    # nor the residual oscillation of the canopy restart, whose spread would
    # otherwise win
    if START_AVOID is not None:
        win[(times >= pd.Timestamp(START_AVOID[0])) &
            (times < pd.Timestamp(START_AVOID[1]))] = np.nan
    meta['start_t'] = int(np.nanargmax(win))
    if START_AT is not None:
        meta['start_t'] = int(np.abs(times - pd.Timestamp(START_AT)).argmin())
    print(f"start_t = {meta['start_t']} ({meta['times'][meta['start_t']]}), "
          f"lagoon WL spread {spread[meta['start_t']]:.3f} m "
          f"vs {np.nanmedian(win):.3f} m median")

    (DATA_DIR / 'meta.json').write_text(json.dumps(meta), encoding='utf-8')
    print(f"  meta.json  {(DATA_DIR/'meta.json').stat().st_size/1e3:.0f} kB")

    print('Land boundary ...')
    gj = build_land_geojson()
    (DATA_DIR / 'land.geojson').write_text(json.dumps(gj), encoding='utf-8')
    print(f"  land.geojson  {(DATA_DIR/'land.geojson').stat().st_size/1e3:.0f} kB")

    write_html()

    for d in ds.values():
        d.close()
    total = sum(p.stat().st_size for p in DATA_DIR.rglob('*')) / 1e6
    print(f'\nPayload {total:.0f} MB -> {OUT_DIR}')


# -- front end --------------------------------------------------------------
# Plain string, substituted with .replace(); no f-string brace doubling.

PAGE = r"""<meta charset="utf-8">
<title>Stagnone Hydrodynamics</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script src="https://cdn.plot.ly/plotly-2.32.0.min.js"></script>
<style>
:root{
  --bg:#0d1117; --panel:#131a24; --line:#1f2937;
  --ink:#e6edf3; --ink2:#9aa7b4; --ink3:#6b7785; --accent:#58c8d9;
}
*{box-sizing:border-box}
html,body{margin:0;height:100%;background:var(--bg);color:var(--ink);
  font:13px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
#app{display:flex;flex-direction:column;height:100%}
#main{flex:1;display:flex;min-height:0}
#panel{width:288px;flex:none;background:var(--panel);border-right:1px solid var(--line);
  overflow-y:auto;overflow-x:hidden}
#map-wrap{flex:1;position:relative;min-width:0}
#map{position:absolute;inset:0;background:var(--bg)}
.ph{padding:14px 16px 12px;border-bottom:1px solid var(--line)}
.ph h1{margin:0;font-size:15px;font-weight:600;letter-spacing:.2px}
.ph .sub{color:var(--ink2);font-size:11.5px;margin-top:3px}
.ph .src{color:var(--accent);font-size:11px;margin-top:6px;font-weight:500}
.ph-res{color:var(--ink3);font-size:11px;margin-top:8px}
#base-btn{margin-top:9px;border:1px solid var(--line);background:#0f1620;
  color:var(--ink2);border-radius:6px;font-size:10.5px;padding:4px 10px;
  cursor:pointer;font-family:inherit}
#base-btn:hover{color:var(--accent);border-color:var(--accent)}

/* Light theme: only the tokens change, so every rule above follows. */
body.light{
  --bg:#eef1f5; --panel:#ffffff; --line:#d8dde5;
  --ink:#16202c; --ink2:#4c5966; --ink3:#78848f; --accent:#0b7c8c;
}
body.light .eye,body.light #base-btn,body.light .expand,
body.light .rst,body.light .opts select,body.light #play-btn,
body.light #modal-x{background:#f3f5f8}
body.light .eye.on{background:#dff1f4}
body.light #modal{background:rgba(230,234,240,.86)}
.li{padding:12px 16px;border-bottom:1px solid var(--line)}
.li.disabled{opacity:.38}
.li-row1{display:flex;align-items:center;gap:9px}
.eye{width:24px;height:24px;flex:none;border:1px solid var(--line);border-radius:6px;
  background:#0f1620;color:var(--ink3);cursor:pointer;font-size:11px;line-height:1;padding:0}
.eye.on{background:#0e2b33;border-color:var(--accent);color:var(--accent)}
.li-name{font-weight:600;font-size:12.5px}
.li-meta{color:var(--ink3);font-size:10.5px;margin:5px 0 0 33px}
.cb-wrap{margin:9px 0 0 33px}
.cb{height:9px;border-radius:5px;border:1px solid var(--line)}
.cb-labels{display:flex;justify-content:space-between;color:var(--ink2);
  font-size:10px;margin-top:3px;font-variant-numeric:tabular-nums}
.scale{margin:9px 0 0 33px;display:flex;align-items:center;gap:8px}
.scale input{flex:1;min-width:0;accent-color:var(--accent);height:15px}
.scale .val{color:var(--ink2);font-size:10px;width:56px;text-align:right;
  font-variant-numeric:tabular-nums}
.scale .rst{border:1px solid var(--line);background:#0f1620;color:var(--ink3);
  border-radius:5px;font-size:9.5px;padding:2px 5px;cursor:pointer}
.scale .rst.dirty{color:var(--accent);border-color:var(--accent)}
.scale input:disabled{opacity:.35}
.opts{margin:8px 0 0 33px;display:flex;gap:6px}
.opts select{flex:1;min-width:0;background:#0f1620;color:var(--ink2);
  border:1px solid var(--line);border-radius:5px;font-size:10px;padding:3px 4px;
  font-family:inherit;cursor:pointer}
.vel-load{margin:6px 0 0 33px;color:var(--accent);font-size:10px}
/* menu of the vertical sections, opened from the button in the top right */
#sec3d{display:none;position:absolute;top:calc(100% + 6px);right:0;width:300px;
  padding:11px 14px 13px;background:var(--panel);border:1px solid var(--line);
  border-radius:9px;box-shadow:0 4px 16px rgba(0,0,0,.35);font-size:11.5px;
  line-height:1.5;font-weight:400}
#sec3d.open{display:block}
#sec3d .s3-h{font-size:12px;font-weight:600;color:var(--ink)}
#sec3d .s3-m{color:var(--ink3);font-size:10.5px;margin-top:7px}
#sec3d .s3-r{display:flex;gap:6px;margin-top:3px}
#sec3d a{flex:1;text-align:center;padding:5px 0;border-radius:6px;font-weight:600;
  border:1px solid var(--accent);color:var(--accent);text-decoration:none;box-shadow:none}
#sec3d a:first-child{background:var(--accent);color:var(--bg)}
#sec3d a:hover{filter:brightness(1.12)}
.expand{border:1px solid var(--line);background:#0f1620;color:var(--ink3);
  border-radius:5px;font-size:11px;padding:1px 7px;cursor:pointer;line-height:1.4}
.expand:hover{color:var(--accent);border-color:var(--accent)}
/* station series, in a box over the bottom left corner of the map */
#sta-box{position:absolute;left:10px;bottom:10px;z-index:1000;width:430px;
  max-width:calc(100% - 20px);background:var(--panel);border:1px solid var(--line);
  border-radius:9px;box-shadow:0 2px 12px rgba(0,0,0,.3);padding:7px 10px 6px}
#sta-box .top{display:flex;align-items:center;gap:6px}
#sta-box .ttl{font-weight:600;font-size:11.5px;color:var(--ink2);margin-right:2px;white-space:nowrap}
#sta-tabs{display:flex;flex:1;min-width:0;border:1px solid var(--line);border-radius:6px;overflow:hidden}
#sta-tabs button{flex:1;background:transparent;color:var(--ink2);border:0;padding:4px 6px;
  font:inherit;font-size:11px;cursor:pointer;white-space:nowrap}
#sta-tabs button+button{border-left:1px solid var(--line)}
#sta-tabs button.on{background:var(--accent);color:var(--bg);font-weight:600}
#sta-plot{height:150px;margin-top:4px}
#sta-open{position:absolute;left:10px;bottom:10px;z-index:1000;display:none;
  background:var(--panel);color:var(--ink);border:1px solid var(--accent);border-radius:8px;
  padding:7px 12px;font:inherit;font-size:12px;font-weight:600;cursor:pointer}
.sta-lbl{background:var(--panel);color:var(--ink);border:1px solid var(--line);
  border-radius:5px;font-size:11px;font-weight:600;padding:1px 6px;box-shadow:none}
#modal{display:none;position:fixed;inset:0;z-index:10000;
  background:rgba(4,7,12,.82);align-items:center;justify-content:center;padding:32px}
#modal-box{width:min(1000px,94vw);height:min(620px,84vh);background:var(--panel);
  border:1px solid var(--line);border-radius:11px;display:flex;flex-direction:column;
  overflow:hidden}
#modal-head{display:flex;align-items:center;justify-content:space-between;
  padding:12px 16px;border-bottom:1px solid var(--line);font-weight:600;font-size:13px}
#modal-x{border:1px solid var(--line);background:#0f1620;color:var(--ink2);
  border-radius:6px;padding:4px 12px;cursor:pointer;font-size:12px;font-family:inherit}
#modal-plot{flex:1;min-height:0;padding:6px 10px 10px}
#tbar{flex:none;display:flex;align-items:center;gap:14px;padding:9px 16px;
  background:var(--panel);border-top:1px solid var(--line)}
#play-btn{border:1px solid var(--line);background:#0f1620;color:var(--ink);
  border-radius:7px;padding:6px 14px;cursor:pointer;font-size:12px;font-family:inherit}
#tlabel{font-variant-numeric:tabular-nums;color:var(--ink2);min-width:132px;font-size:12px}
#tslider{flex:1;accent-color:var(--accent)}
#loader{position:fixed;inset:0;background:var(--bg);z-index:9999;display:flex;
  flex-direction:column;align-items:center;justify-content:center;gap:11px}
.ld-sub{color:var(--ink2);font-size:12px}
.ld-bar-wrap{width:260px;height:3px;background:var(--line);border-radius:2px;overflow:hidden}
.ld-bar{height:100%;background:var(--accent);transition:width .25s}
.note{padding:11px 16px;color:var(--ink3);font-size:10px;line-height:1.5}
.leaflet-container{background:var(--bg)}
#vel-readout{position:absolute;right:10px;bottom:26px;z-index:1000;
  background:var(--panel);border:1px solid var(--line);border-radius:7px;
  padding:5px 11px;font-size:11.5px;color:var(--ink);pointer-events:none;
  font-variant-numeric:tabular-nums;box-shadow:0 2px 10px rgba(0,0,0,.28)}
#vel-readout .ro-g{color:var(--ink3);font-size:10px;margin-left:5px}
.vel-cv{position:absolute;left:0;top:0;pointer-events:none}
@media (max-width:760px){
  #main{flex-direction:column-reverse}
  #panel{width:100%;max-height:38vh;border-right:0;border-top:1px solid var(--line)}
  #map-wrap{flex:1;min-height:0}
  #sta-box{width:calc(100% - 20px)}
  #sta-box .ttl{display:none}
  #sta-plot{height:120px}
}
/* portal-nav */
.pnav{position:absolute;top:10px;right:10px;z-index:1100;display:flex;gap:6px;
  font:600 12.5px/1 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.pnav a{padding:8px 14px;border-radius:8px;text-decoration:none;color:#e6edf3;
  background:rgba(13,17,23,.86);border:1px solid #58c8d9;box-shadow:0 2px 10px rgba(0,0,0,.35)}
.pnav a:hover{background:#0e2b33}
.pnav a.on{background:#58c8d9;color:#0d1117;cursor:default}
body.light .pnav a{background:rgba(255,255,255,.92);color:#16202c;border-color:#0b7c8c}
body.light .pnav a.on{background:#0b7c8c;color:#fff}
.pnav .dd{position:relative;display:flex}
.playbig{min-width:96px;padding:9px 18px!important;border-radius:9px!important;font-weight:700!important;
  font-size:14px!important;background:#58c8d9!important;color:#0d1117!important;border:0!important;
  box-shadow:0 2px 10px rgba(88,200,217,.35);cursor:pointer}
.playbig:hover{filter:brightness(1.1)}
body.light .playbig{background:#0b7c8c!important;color:#fff!important}
@media (max-width:760px){.pnav{top:8px;right:8px;gap:4px}.pnav a{padding:7px 9px;font-size:11.5px}}
#wind-box{position:absolute;top:52px;right:10px;z-index:1000;display:flex;align-items:center;gap:8px;
  padding:6px 10px 6px 6px;border-radius:8px;background:rgba(13,17,23,.86);border:1px solid #30363d;
  color:#e6edf3;font:12px/1.25 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
  box-shadow:0 2px 10px rgba(0,0,0,.35);pointer-events:none}
#wind-box svg{width:52px;height:52px;flex:none}
#wind-box .wv{font-weight:700;font-size:14px}
#wind-box .wl{color:#8b949e;font-size:11px}
#wind-box .ring{fill:none;stroke:#30363d}
#wind-box .tick{fill:#8b949e;font-size:8px;text-anchor:middle}
#wind-box .arr{fill:#f0b429;stroke:#f0b429}
body.light #wind-box{background:rgba(255,255,255,.92);border-color:#c9d1d9;color:#16202c}
body.light #wind-box .ring{stroke:#c9d1d9}
body.light #wind-box .arr{fill:#b7791f;stroke:#b7791f}
@media (max-width:760px){#wind-box{top:46px;right:8px}#wind-box svg{width:42px;height:42px}}
/* /portal-nav */
</style>

<div id="loader">
  <div style="font-size:15px;font-weight:600">Stagnone Hydrodynamics</div>
  <div id="ld-status" class="ld-sub">Initialising...</div>
  <div class="ld-bar-wrap"><div class="ld-bar" id="ld-bar" style="width:2%"></div></div>
</div>

<div id="app">
  <div id="main">
    <div id="panel">
      <div class="ph">
        <h1>WetWise Hydrodynamics</h1>
        <div class="sub">Stagnone di Marsala Digital Twin</div>
        <div class="src" id="src-badge">-</div>
        <div class="ph-res" id="res-badge">Coarse view</div>
        <button id="base-btn" onclick="toggleBasemap()">light basemap</button>
      </div>
      <div id="layer-list"></div>
      <div id="modal" onclick="closeSta(event)">
        <div id="modal-box">
          <div id="modal-head"><span id="modal-title"></span>
            <button id="modal-x" onclick="closeSta()">close</button></div>
          <div id="modal-plot"></div>
        </div>
      </div>
      <div class="note" id="foot-note"></div>
    </div>
    <div id="map-wrap"><div id="map"></div><!-- portal-nav --><nav class="pnav">
      __NAV_PAGES__
      <!-- perspective views of the vertical sections, published under
           sections/<member>/ by publish_wetwise_edito.py --sections -->
      <div class="dd"><a href="__ROOT__sections/WV-/particles.html" id="sec-btn" onclick="return toggleSecMenu(event)">3D sections &#9662;</a>
      <div id="sec3d">
        <div class="s3-h">Vertical sections in 3D</div>
        <div class="s3-m">WV- &middot; waves and canopy, fixed bed, stratified initial state</div>
        <div class="s3-r"><a href="__ROOT__sections/WV-/particles.html">Particles</a><a href="__ROOT__sections/WV-/index.html">Arrows</a></div>
        <div class="s3-m">v04AE &middot; uniform initial state, outside the Paper 1 ensemble</div>
        <div class="s3-r"><a href="__ROOT__sections/v04AE/particles.html">Particles</a><a href="__ROOT__sections/v04AE/index.html">Arrows</a></div>
      </div></div></nav><!-- /portal-nav -->
      <div id="wind-box" style="display:none">
        <svg viewBox="-26 -26 52 52"><circle class="ring" r="22"/>
          <text class="tick" y="-14.5">N</text>
          <g id="wind-arr"><line x1="0" y1="0" x2="0" y2="0" stroke-width="2.6" stroke-linecap="round"/>
            <path d="M0,0 l-5,-1 l5,8 l5,-8 z"/></g></svg>
        <div><div class="wl" id="wind-l">Wind</div><div class="wv" id="wind-v">-</div>
          <div class="wl" id="wind-d">-</div><div class="wl" id="wind-r"></div></div>
      </div>
      <div id="vel-readout" style="display:none"></div>
      <div id="sta-box">
        <div class="top"><span class="ttl">Water level</span>
          <div id="sta-tabs"></div>
          <button class="expand" onclick="openSta(staSel)" title="open large">&#9974;</button>
          <button class="expand" onclick="toggleSta()" title="hide the station series">hide</button></div>
        <div id="sta-plot"></div>
      </div>
      <button id="sta-open" onclick="toggleSta()">Station time series</button>
    </div>
  </div>
  <div id="tbar">
    <button id="play-btn" class="playbig" onclick="togglePlay()">&#9654; Play</button>
    <span id="tlabel">-</span>
    <input type="range" id="tslider" min="0" max="0" value="0" oninput="seek(+this.value)">
  </div>
</div>

<script>
const ZOOM_FINE = __ZOOM_FINE__;
let META=null, TIMES=[], N_DAYS=0, U16_NAN=65535, I16_NAN=-32768;
let map=null, LAYERS=null, currentT=0, activeGrid='coarse';
let playing=false, playTimer=null, staBuilt=false;
const G={};                     // grid -> {meta, wl:{raw,..}, hwav:{...}}
const velCache={coarse:{}, fine:{}};
let velLoaded=0;

const setLoad=(p,t)=>{document.getElementById('ld-bar').style.width=p+'%';
  if(t)document.getElementById('ld-status').textContent=t;};

async function fetchJSON(u){const r=await fetch(u);if(!r.ok)throw new Error(u+' '+r.status);return r.json();}
async function fetchBuf(u){const r=await fetch(u);if(!r.ok)throw new Error(u+' '+r.status);return r.arrayBuffer();}

/* ---- colour ------------------------------------------------------------ */
const hexRgb=h=>[parseInt(h.slice(1,3),16),parseInt(h.slice(3,5),16),parseInt(h.slice(5,7),16)];

function ramp(stops,vmin,vmax,fadeLow){
  const cs=stops.map(hexRgb), n=cs.length;
  return v=>{
    let t=(v-vmin)/(vmax-vmin);
    t=t<0?0:t>1?1:t;
    const x=t*(n-1), k=Math.min(Math.floor(x),n-2), f=x-k;
    const a=cs[k], b=cs[k+1];
    // Fade the bottom of a sequential ramp so a near-zero field reads as the
    // basemap rather than as a flat wash of the ramp's darkest step.
    let al=210;
    if(fadeLow) al=Math.round(30+180*Math.min(t*3.2,1));
    return [Math.round(a[0]+f*(b[0]-a[0])),
            Math.round(a[1]+f*(b[1]-a[1])),
            Math.round(a[2]+f*(b[2]-a[2])), al];
  };
}
const cssRamp=stops=>'linear-gradient(to right,'+stops.join(',')+')';

/* ---- scalar field layer ------------------------------------------------
   One overlay per grid, both alive at once.  The coarse overlay is the base
   and never leaves the map, so zooming into the lagoon no longer blanks the
   offshore; the fine overlay just paints on top of it.                     */
class FieldLayer{
  constructor(key,cmap,fadeLow){
    this.key=key; this.cmap=cmap; this.fadeLow=fadeLow;
    this.on=false; this.ov={}; this.vmax=1; this.vmin=0; this.auto=true;
    /* Range mode. 'view' holds one range across the whole run, so colours are
       comparable between frames.  But the tide lifts the lagoon almost in
       phase: inside a 3 km window the instantaneous spread is only ~12% of the
       range pooled over time, so 88% of the ramp goes unused and every frame
       looks flat.  'frame' rescales to each instant, 'anom' shows the
       departure from that instant's spatial mean -- both trade cross-time
       comparability for actually seeing the gradient.  'frame' is the default
       precisely because the pooled range leaves 12-19% of the ramp in use. */
    this.mode='frame';
  }
  stops(){return META.cmaps[this.cmap]||META.cmaps.viridis;}
  setCmap(name){this.cmap=name;this.render(currentT);}
  setMode(m){this.mode=m;if(m==='anom')this.applyAnomDefault();this.render(currentT);}
  frames(){const f=G[activeGrid].meta.frames;return f?f[this.key]:null;}
  applyAnomDefault(){
    // Half the median instantaneous spread is a sane starting amplitude.
    const fr=this.frames();
    if(!fr)return;
    const sp=[];
    for(let i=0;i<fr.lo.length;i+=7)
      if(fr.lo[i]!==null&&fr.hi[i]!==null)sp.push(fr.hi[i]-fr.lo[i]);
    if(!sp.length)return;
    sp.sort((a,b)=>a-b);
    this.vmax=Math.max(sp[Math.floor(sp.length/2)]/2,1e-4);
    this.vmin=-this.vmax;
  }
  effRange(t){
    if(this.mode==='frame'){
      const fr=this.frames();
      if(fr&&fr.lo[t]!==null&&fr.hi[t]!==null&&fr.hi[t]>fr.lo[t])
        return [fr.lo[t],fr.hi[t],0];
    }
    if(this.mode==='anom'){
      const fr=this.frames();
      const m=(fr&&fr.mean[t]!==null)?fr.mean[t]:0;
      return [-this.vmax,this.vmax,m];
    }
    return [this.vmin,this.vmax,0];
  }
  _bounds(g){return [[g.lat0,g.lon0],[g.lat1,g.lon1]];}
  _mk(grid){
    const g=G[grid].meta;
    const ov=L.imageOverlay('',this._bounds(g),
      {opacity:1,interactive:false,className:'fld',
       zIndex: grid==='coarse'?200:210});
    return ov;
  }
  show(){
    if(this.on)return;
    this.on=true; this._ensure(); this._sync(); this.render(currentT);
  }
  _ensure(){   // fine data arrives after the map is live, so attach on demand
    if(!this.on)return;
    for(const grid of ['coarse','fine']){
      if(!G[grid]||!G[grid][this.key])continue;
      if(!this.ov[grid]){this.ov[grid]=this._mk(grid);this.ov[grid].addTo(map);}
    }
  }
  hide(){
    // Drop the references too, not just the map membership: _ensure() only
    // builds an overlay when the slot is empty, so keeping a detached object
    // here meant a hidden layer could never be shown again.
    for(const k in this.ov)if(this.ov[k])this.ov[k].remove();
    this.ov={};
    this.on=false;
  }
  _sync(){    // fine overlay only carries pixels while it is the active view
    if(!this.ov.fine)return;
    this.ov.fine.setOpacity(activeGrid==='fine'?1:0);
  }
  setRange(vmax){
    this.vmax=vmax;
    this.vmin=(this.key==='wl')?-vmax:0;
    this.render(currentT);
  }
  applyAuto(){
    if(this.mode==='anom'){this.applyAnomDefault();return;}
    if(this.mode==='frame')return;      // range comes from the frame itself
    if(!this.auto)return;
    const r=G[activeGrid].meta.range[this.key];
    this.setRange(r);
    return r;
  }
  /* a in [0,1) blends frame t with the next one, for the sub-frames drawn
     between two outputs while the animation plays; a cell dry in one of the
     two frames takes the nearer frame. */
  render(t,a=0){
    if(!this.on)return;
    this._ensure(); this._sync();
    const t1=Math.min(t+1,TIMES.length-1);
    if(t1===t)a=0;
    let [vmin,vmax,off]=this.effRange(t);
    if(a>0){
      const [v0,v1,o1]=this.effRange(t1);
      vmin+=a*(v0-vmin); vmax+=a*(v1-vmax); off+=a*(o1-off);
    }
    const cf=ramp(this.stops(),vmin,vmax,this.fadeLow&&this.mode==='view');
    for(const grid of ['coarse','fine']){
      const gd=G[grid]&&G[grid][this.key];
      if(!gd||!this.ov[grid])continue;
      if(grid==='fine'&&activeGrid!=='fine')continue;
      const g=G[grid].meta, nx=g.nx, ny=g.ny, base=t*nx*ny, base1=t1*nx*ny;
      const cv=document.createElement('canvas');
      cv.width=nx; cv.height=ny;
      const ctx=cv.getContext('2d'), img=ctx.createImageData(nx,ny);
      for(let j=0;j<ny;j++){
        const r=ny-1-j, ro=base+r*nx, ro1=base1+r*nx, jo=j*nx;
        for(let i=0;i<nx;i++){
          let q=gd.raw[ro+i];
          const idx=(jo+i)*4;
          if(a>0){
            const q1=gd.raw[ro1+i];
            if(q===U16_NAN||q1===U16_NAN){if(a>=0.5)q=q1;}
            else q+=a*(q1-q);
          }
          if(q===U16_NAN){img.data[idx+3]=0;continue;}
          const c=cf(gd.offset+q*gd.scale-off);
          img.data[idx]=c[0];img.data[idx+1]=c[1];img.data[idx+2]=c[2];img.data[idx+3]=c[3];
        }
      }
      ctx.putImageData(img,0,0);
      this.ov[grid].setUrl(cv.toDataURL('image/png'));
    }
    syncScaleUI();
  }
}

/* ---- velocity ----------------------------------------------------------
   Particles advected on a canvas of their own, in place of leaflet-velocity.
   That library rebuilds its field pixel by pixel and seeds every particle
   anew on each call of start(), so feeding it a new frame every step of the
   animation scattered the particles to random positions twice a second: they
   jumped instead of following the change of the currents.  Here the particles
   persist from frame to frame, the velocity is read from the regular grids at
   each particle's position, and while the animation plays it is interpolated
   linearly in time between the current output and the next one, so the paths
   bend continuously as the flow and the waves change.  Positions are kept in
   layer pixels of Leaflet, which do not change on a pan; a zoom reseeds them. */
// Px a REPRESENTATIVE current advances per animation tick (see vel_typ in meta).
const TARGET_PX = 1.5;
const VEL_FPS = 30;                 // animation ticks per second
const PART_AREA = 520;              // px^2 of visible water per particle
const PART_AGE = [40, 90];          // lifetime of a particle in ticks
const TRAIL_KEEP = 0.86;            // share of a trail kept from one tick to the next
const STEP_MS = 320;                // ms per model output while playing
let stepAt = 0;                     // time of the last step of the timeline
const SUB_FRAMES = 4;               // drawings of the scalar fields per output while playing
let subTimer = null;

/* Velocity [u,v] in m/s at lon/lat, output t, fraction f towards output t+1,
   on the fine grid where it is the active view and covers the point, on the
   coarse grid elsewhere.  Bilinear inside the wet area; next to the edge, where
   a corner is empty, the nearest wet corner. */
const _va=[0,0], _vb=[0,0], _vk=[0,0,0,0], _vw=[0,0,0,0];
function velOn(grid,lon,lat,t,out){
  const gm=G[grid]&&G[grid].meta;
  if(!gm)return null;
  const fi=(lon-gm.lon0)/gm.dx, fj=(gm.lat1-lat)/gm.dy;        // rows north-first
  if(fi<0||fj<0||fi>gm.nx-1||fj>gm.ny-1)return null;
  const day=Math.floor(t/META.frames_per_day), ft=t%META.frames_per_day;
  const raw=velCache[grid][day];
  if(!raw)return null;
  const n=gm.nx*gm.ny, nf=raw.length/(2*n);
  if(ft>=nf)return null;
  const i0=Math.min(Math.floor(fi),gm.nx-2), j0=Math.min(Math.floor(fj),gm.ny-2);
  const a=fi-i0, b=fj-j0, uo=ft*n, vo=nf*n+ft*n;
  _vk[0]=j0*gm.nx+i0; _vk[1]=_vk[0]+1; _vk[2]=_vk[0]+gm.nx; _vk[3]=_vk[2]+1;
  _vw[0]=(1-a)*(1-b); _vw[1]=a*(1-b); _vw[2]=(1-a)*b; _vw[3]=a*b;
  let u=0,v=0,ws=0,best=-1,bw=-1;
  for(let c=0;c<4;c++){
    const qu=raw[uo+_vk[c]];
    if(qu===I16_NAN)continue;
    u+=_vw[c]*qu; v+=_vw[c]*raw[vo+_vk[c]]; ws+=_vw[c];
    if(_vw[c]>bw){bw=_vw[c];best=c;}
  }
  if(best<0)return null;
  if(ws<0.999){                     // edge of the wet area
    if(bw<0.25)return null;
    out[0]=raw[uo+_vk[best]]/1000; out[1]=raw[vo+_vk[best]]/1000;
    return out;
  }
  out[0]=u/1000; out[1]=v/1000;
  return out;
}
/* The result is a shared buffer, valid until the next call. */
function velAtT(lon,lat,t,f){
  let grid='coarse';
  const fg=G.fine&&G.fine.meta;
  if(activeGrid==='fine'&&fg&&lon>=fg.lon0&&lon<=fg.lon1&&lat>=fg.lat0&&lat<=fg.lat1
     &&velCache.fine[Math.floor(t/META.frames_per_day)])grid='fine';
  const a=velOn(grid,lon,lat,t,_va);
  if(!a)return null;
  if(!(f>0)||t+1>=TIMES.length)return a;
  const b=velOn(grid,lon,lat,t+1,_vb);
  if(!b)return a;
  a[0]+=f*(b[0]-a[0]); a[1]+=f*(b[1]-a[1]);
  return a;
}

class VelLayer{
  constructor(){this.on=false;this.vmax=1;this.auto=true;this.cv=null;this.P=[];
    this.raf=0;this.last=0;this.zoom=null;}
  show(){
    if(this.on)return;
    this.on=true;
    if(!this.cv){
      this.cv=document.createElement('canvas');
      this.cv.className='vel-cv leaflet-zoom-hide';
      map.getPane('velPane').appendChild(this.cv);
      this.ctx=this.cv.getContext('2d');
    }
    this.cv.style.display='';
    this._fit(true);
    this._loop();
  }
  hide(){
    this.on=false;
    if(this.raf)cancelAnimationFrame(this.raf);
    this.raf=0;
    if(this.cv){this.ctx.clearRect(0,0,this.cv.width,this.cv.height);this.cv.style.display='none';}
  }
  /* Canvas over the visible map, in layer pixels.  Mercator conversion done
     here rather than through Leaflet calls, which allocate an object per call
     and would run thousands of times per tick. */
  _fit(reseed){
    if(!this.cv||!map)return;
    const size=map.getSize(), dpr=window.devicePixelRatio||1;
    const o=map.containerPointToLayerPoint([0,0]);
    this.o={x:o.x,y:o.y}; this.w=size.x; this.h=size.y; this.dpr=dpr;
    L.DomUtil.setPosition(this.cv,o);
    this.cv.width=Math.round(size.x*dpr); this.cv.height=Math.round(size.y*dpr);
    this.cv.style.width=size.x+'px'; this.cv.style.height=size.y+'px';
    this.ctx.setTransform(dpr,0,0,dpr,0,0);
    const po=map.getPixelOrigin(), z=map.getZoom();
    this.po={x:po.x,y:po.y}; this.scale=256*Math.pow(2,z);
    if(reseed||z!==this.zoom){this.zoom=z;this._seed();}
  }
  _lon(x){return ((x+this.po.x)/this.scale-0.5)*360;}
  _lat(y){const m=(0.5-(y+this.po.y)/this.scale)*2*Math.PI;
    return (2*Math.atan(Math.exp(m))-Math.PI/2)*180/Math.PI;}
  _spawn(p){
    for(let k=0;k<24;k++){
      const x=this.o.x+Math.random()*this.w, y=this.o.y+Math.random()*this.h;
      if(velAtT(this._lon(x),this._lat(y),currentT,0)){
        p.x=x;p.y=y;p.age=0;p.max=PART_AGE[0]+Math.random()*(PART_AGE[1]-PART_AGE[0]);
        p.dead=false;return p;
      }
    }
    p.dead=true;p.age=0;return p;
  }
  _seed(){
    // particle count from the share of the view that is wet
    let wet=0;
    for(let k=0;k<300;k++)
      if(velAtT(this._lon(this.o.x+Math.random()*this.w),
                this._lat(this.o.y+Math.random()*this.h),currentT,0))wet++;
    // no velocity loaded yet for this output: seed again once it arrives
    this.dry=(wet===0);
    const n=Math.round(Math.max(wet/300,0.02)*this.w*this.h/PART_AREA);
    this.P=[];
    for(let k=0;k<n;k++){
      const p=this._spawn({});
      p.age=Math.random()*p.max||0;   // staggered, so they do not all respawn together
      this.P.push(p);
    }
    if(this.ctx)this.ctx.clearRect(0,0,this.w,this.h);
  }
  _loop(){
    const step=now=>{
      if(!this.on)return;
      this.raf=requestAnimationFrame(step);
      if(now-this.last<1000/VEL_FPS-2)return;
      this.last=now;
      this._tick(now);
    };
    this.raf=requestAnimationFrame(step);
  }
  _tick(now){
    const ctx=this.ctx, P=this.P;
    if(!ctx||!P.length)return;
    const gm=G[activeGrid].meta;
    const ref=Math.max(gm.vel_typ*(this.vmax/gm.range.vel),1e-4);
    const kpx=TARGET_PX/ref;
    const f=playing?Math.min((now-stepAt)/STEP_MS,1):0;
    const stops=META.cmaps[META.default_cmap.vel], nb=stops.length;
    const B=stops.map(()=>[]);
    for(const p of P){
      if(p.dead||p.age>p.max){this._spawn(p);if(p.dead)continue;}
      const s=velAtT(this._lon(p.x),this._lat(p.y),currentT,f);
      if(!s){this._spawn(p);continue;}
      const nx=p.x+s[0]*kpx, ny=p.y-s[1]*kpx;
      const c=Math.min(nb-1,Math.floor(Math.hypot(s[0],s[1])/this.vmax*nb));
      B[c].push(p.x-this.o.x,p.y-this.o.y,nx-this.o.x,ny-this.o.y);
      p.x=nx;p.y=ny;p.age++;
    }
    // fade the trails, then draw this tick's segments by colour
    ctx.globalCompositeOperation='destination-in';
    ctx.fillStyle='rgba(0,0,0,'+TRAIL_KEEP+')';
    ctx.fillRect(0,0,this.w,this.h);
    ctx.globalCompositeOperation='source-over';
    ctx.lineWidth=1.7; ctx.lineCap='round'; ctx.globalAlpha=0.95;
    for(let c=0;c<nb;c++){
      const s=B[c];
      if(!s.length)continue;
      ctx.beginPath(); ctx.strokeStyle=stops[c];
      for(let k=0;k<s.length;k+=4){ctx.moveTo(s[k],s[k+1]);ctx.lineTo(s[k+2],s[k+3]);}
      ctx.stroke();
    }
    ctx.globalAlpha=1;
  }
  // after a pan or zoom: new canvas extent, and new particles if the zoom changed
  refreshScale(){if(this.on)this._fit(false);}
  setRange(vmax){this.vmax=vmax;}
  applyAuto(){
    if(!this.auto)return;
    const r=velAutoRange();
    this.setRange(r);
    return r;
  }
  // the particles read currentT at every tick, so a new output needs nothing
  // here unless they were seeded before any velocity had loaded
  render(t){if(this.on&&this.dry)this._fit(true);}
}

// Automatic range of the currents: that of the grid at the opening view, then
// the steps of META.vel_auto_zoom counted in zoom levels above the minimum.
function velAutoRange(){
  let r=G[activeGrid].meta.range.vel;
  const st=META.vel_auto_zoom;
  if(st&&map&&map.getMinZoom){
    const dz=map.getZoom()-map.getMinZoom();
    for(const [d,v] of st)if(dz>=d-0.01)r=v;
  }
  return r;
}

/* ---- current readout ---------------------------------------------------
   Samples the finest grid that covers the cursor, so the lagoon reports its
   own 45 m value rather than the 270 m one.                                */
function sampleVel(lon,lat,t){
  const day=Math.floor(t/META.frames_per_day), ft=t%META.frames_per_day;
  for(const grid of ['fine','coarse']){
    const gm=G[grid]&&G[grid].meta;
    if(!gm)continue;
    if(lon<gm.lon0||lon>gm.lon1||lat<gm.lat0||lat>gm.lat1)continue;
    const raw=velCache[grid][day];
    if(!raw)continue;
    const n=gm.nx*gm.ny, nf=raw.length/(2*n);
    if(ft>=nf)continue;
    const i=Math.round((lon-gm.lon0)/gm.dx);
    const j=Math.round((gm.lat1-lat)/gm.dy);          // rows are north-first
    if(i<0||i>=gm.nx||j<0||j>=gm.ny)continue;
    const k=j*gm.nx+i;
    const a=raw[ft*n+k], b=raw[nf*n+ft*n+k];
    if(a===I16_NAN||b===I16_NAN)continue;
    return {u:a/1000, v:b/1000, grid};
  }
  return null;
}

// Same maths as leaflet-velocity's bearingCCW, so the numbers stay comparable
// with what the built-in control used to print.
function bearingCCW(u,v){
  const vv=v>0?-v:Math.abs(v);
  const abs=Math.hypot(u,vv);
  if(!abs)return 0;
  return Math.atan2(u/abs,vv/abs)*180/Math.PI+180;
}

function updateReadout(e){
  const el=document.getElementById('vel-readout');
  if(!el)return;
  if(!e){el.style.display='none';return;}
  const s=sampleVel(e.latlng.lng,e.latlng.lat,currentT);
  if(!s){el.style.display='none';return;}
  el.style.display='';
  el.innerHTML='<b>Current</b> '+bearingCCW(s.u,s.v).toFixed(1)+'&deg;'
    +' &middot; '+Math.hypot(s.u,s.v).toFixed(3)+' m/s'
    +' <span class="ro-g">'+(s.grid==='fine'?'45 m':'270 m')+'</span>';
}

/* ---- load -------------------------------------------------------------- */
async function loadScalar(grid,key){
  const info=META.grids[grid][key];
  if(!info)return null;
  const buf=await fetchBuf(info.file);
  return {raw:new Uint16Array(buf),offset:info.offset,scale:info.scale};
}

async function loadAll(){
  setLoad(4,'Metadata...');
  META=await fetchJSON('data/meta.json');
  TIMES=META.times; N_DAYS=META.n_days;
  DEFS=DEFS_ALL.filter(d=>d.key!=='turbidity'||META.turbidity_src);
  U16_NAN=META.u16_nan; I16_NAN=META.i16_nan;
  // t=0 is the flat initial condition -- no currents, level lagoon.  Open on
  // the liveliest instant instead (picked at build time).
  currentT=Math.min(META.start_t||0,TIMES.length-1);

  G.coarse={meta:META.grids.coarse};
  G.fine={meta:META.grids.fine};

  setLoad(14,'Water level...');
  G.coarse.wl=await loadScalar('coarse','wl');
  setLoad(34,'Wave height...');
  G.coarse.hwav=await loadScalar('coarse','hwav');
  setLoad(46,'Turbidity...');
  G.coarse.turbidity=await loadScalar('coarse','turbidity');

  setLoad(58,'Land boundary...');
  let land=null;
  try{land=await fetchJSON('data/land.geojson');}catch(e){console.warn('no land.geojson');}

  setLoad(74,'Map...');
  initMap(land);
  setLoad(100,'Ready');
  setTimeout(()=>document.getElementById('loader').style.display='none',180);

  // Lagoon detail and the velocity days stream in behind the live map.
  loadFine();
  loadVel();
}

async function loadFine(){
  try{
    G.fine.wl=await loadScalar('fine','wl');
    G.fine.hwav=await loadScalar('fine','hwav');
    G.fine.turbidity=await loadScalar('fine','turbidity');
    if(activeGrid==='fine'&&LAYERS)
      Object.values(LAYERS).forEach(l=>l.render&&l.render(currentT));
  }catch(e){console.warn('fine',e);}
}

async function loadVel(){
  // Fetch the opening day first, otherwise the map sits there currentless
  // until the sequential load happens to reach it.
  const first=Math.floor(currentT/META.frames_per_day);
  const order=[first];
  for(let d=0;d<N_DAYS;d++)if(d!==first)order.push(d);
  for(const d of order){
    for(const grid of ['coarse','fine']){
      try{
        const b=await fetchBuf('data/vel/'+grid+'_d'+String(d).padStart(2,'0')+'.i16');
        velCache[grid][d]=new Int16Array(b);
      }catch(e){}
    }
    velLoaded++;
    badgeVel();
    if(LAYERS&&LAYERS.vel.on&&Math.floor(currentT/META.frames_per_day)===d)
      LAYERS.vel.render(currentT);
  }
}
function badgeVel(){
  const el=document.getElementById('vel-load-badge');
  if(!el)return;
  if(velLoaded>=N_DAYS){el.style.display='none';}
  else el.textContent='loading currents '+velLoaded+'/'+N_DAYS+' days';
}

/* ---- map --------------------------------------------------------------- */
/* CARTO now requires an API key for its basemaps and serves a placeholder tile
   stamped "API key required" to anonymous requests, which is what the published
   portal was showing. The Esri grey canvases need no key and read the same way
   behind the data layers. Their tile path is {z}/{y}/{x}, not {z}/{x}/{y}, they
   take no {s} subdomain or {r} retina suffix, and they stop at native zoom 16,
   so maxNativeZoom lets Leaflet upsample the last level instead of asking for
   tiles that do not exist. */
const ESRI='https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/';
const BASEMAPS={
  dark:{tiles:ESRI+'World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}',
        land:{fillColor:'#0a0f18',fillOpacity:.95,color:'#28323f',weight:.6}},
  light:{tiles:ESRI+'World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}',
         land:{fillColor:'#e6e2da',fillOpacity:.95,color:'#a8a49b',weight:.6}},
};
// The light basemap is the default; the button in the panel switches to the dark one.
let baseTheme='light', tileLyr=null, landLyr=null, landGJ=null;

function applyBasemap(name){
  baseTheme=name;
  const b=BASEMAPS[name];
  if(tileLyr)map.removeLayer(tileLyr);
  tileLyr=L.tileLayer(b.tiles,{attribution:'Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ',
    maxNativeZoom:16,maxZoom:19}).addTo(map);
  if(landLyr)map.removeLayer(landLyr);
  if(landGJ)landLyr=L.geoJSON(landGJ,{pane:'landPane',style:b.land}).addTo(map);
  document.body.className=(name==='light')?'light':'';
  const btn=document.getElementById('base-btn');
  if(btn)btn.textContent=(name==='dark')?'light basemap':'dark basemap';
}
function toggleBasemap(){
  applyBasemap(baseTheme==='dark'?'light':'dark');
  if(staBuilt&&staSel)drawSta(staSel,currentT);
  if(modalSta)drawStaBig(modalSta,currentT);
}

function initMap(land){
  landGJ=land;
  // Quarter-level zoom so there are usable steps between the far-out views,
  // instead of one integer jump from the whole domain to half of it.
  map=L.map('map',{zoomControl:true,preferCanvas:true,
                   zoomSnap:0.25,zoomDelta:0.5});

  // Open framed on the model domain, and never let the view leave it: outside
  // the domain there is no data at all, only black.  getBoundsZoom(b,true)
  // returns the zoom at which the bounds COVER the viewport rather than fit
  // inside it, so no empty margin is visible at the opening view.
  const g=META.grids.coarse;
  const dom=L.latLngBounds([[g.lat0,g.lon0],[g.lat1,g.lon1]]);
  map.setView(dom.getCenter(),map.getBoundsZoom(dom,true));
  map.setMinZoom(map.getBoundsZoom(dom,true));
  map.setMaxBounds(dom.pad(0.02));

  // Panes first: applyBasemap draws the coastline into landPane.  Field
  // overlays stay in overlayPane (400); particles get their own pane above
  // them so the painted water level cannot wash them out, and the coastline
  // sits on top of both.
  map.createPane('velPane');
  map.getPane('velPane').style.zIndex=430;
  map.getPane('velPane').style.pointerEvents='none';
  map.createPane('landPane');
  map.getPane('landPane').style.zIndex=450;
  map.getPane('landPane').style.pointerEvents='none';
  map.createPane('staPane');                 // station markers, above the coastline
  map.getPane('staPane').style.zIndex=460;

  applyBasemap(baseTheme);

  LAYERS={
    wl:  new FieldLayer('wl',  META.default_cmap.wl,  false),
    hwav:new FieldLayer('hwav',META.default_cmap.hwav,true),
    turbidity:new FieldLayer('turbidity',META.default_cmap.turbidity,true),
    vel: new VelLayer(),
  };
  LAYERS.wl.vmax=META.grids.coarse.range.wl;
  LAYERS.wl.vmin=-LAYERS.wl.vmax;
  LAYERS.hwav.vmax=META.grids.coarse.range.hwav;
  LAYERS.turbidity.vmax=META.grids.coarse.range.turbidity;
  LAYERS.vel.vmax=META.grids.coarse.range.vel;

  LAYERS.wl.show();
  LAYERS.vel.show();

  map.on('zoomend',()=>{
    const need=map.getZoom()>=ZOOM_FINE?'fine':'coarse';
    if(need===activeGrid){                // same grid: only the range of the currents follows the zoom
      if(LAYERS.vel.auto){LAYERS.vel.applyAuto();syncScaleUI();}
      return;
    }
    activeGrid=need;
    document.getElementById('res-badge').textContent=
      need==='fine'?'Lagoon detail - '+META.grids.fine.nx+'x'+META.grids.fine.ny+' cells'
                   :'Coarse view - zoom in for lagoon detail';
    for(const k in LAYERS){
      const l=LAYERS[k];
      if(l._sync)l._sync();
      l.applyAuto();
      if(l.render)l.render(currentT);
    }
    syncScaleUI();
  });
  // The particle canvas follows the visible extent, so it is refitted after
  // any pan, zoom or resize of the map.
  map.on('moveend',()=>{if(LAYERS&&LAYERS.vel)LAYERS.vel.refreshScale();});
  map.on('resize',()=>{if(LAYERS&&LAYERS.vel)LAYERS.vel.refreshScale();});
  map.on('mousemove',updateReadout);
  map.on('mouseout',()=>updateReadout(null));

  buildPanel();
  buildSta();           // stations visible from the start, in the box over the map
  const sl=document.getElementById('tslider');
  sl.max=TIMES.length-1;
  sl.value=currentT;
  document.getElementById('tlabel').textContent=tLabel(currentT);
  updateWind(currentT);
  document.getElementById('src-badge').textContent=META.source+' - '+META.source_desc;
  document.getElementById('res-badge').textContent='Coarse view - zoom in for lagoon detail';
  document.getElementById('foot-note').textContent=
    'Fields regridded from the FM mesh with an exact point-in-face mask, so the '
    +'island holes (including Isola della Scuola) and the offshore coverage are '
    +'the mesh’s own. Colour ranges follow the view and can be overridden below each layer.'
    +(META.turbidity_src?' The turbidity tracer is a separate scenario, run on '
      +META.turbidity_src+' ('+META.turbidity_desc+'), and it covers the first '
      +(META.turbidity_n_t/48).toFixed(0)+' days of the window only.':'');
}

/* ---- panel ------------------------------------------------------------- */
const eyeOn={wl:true,vel:true,hwav:false,turbidity:false};
const DEFS_ALL=[
  {key:'wl',  label:'Water Level',      unit:'m',   sym:true},
  {key:'vel', label:'Surface Velocity', unit:'m/s', sym:false},
  {key:'hwav',label:'Wave Height',      unit:'m',   sym:false},
  {key:'turbidity',label:'Turbidity Tracer',unit:'',sym:false},
];
// the turbidity layer is listed only when the page carries a tracer scenario
let DEFS=DEFS_ALL;

function buildPanel(){
  const el=document.getElementById('layer-list');
  el.innerHTML='';
  DEFS.forEach(d=>{
    const on=eyeOn[d.key];
    const l=LAYERS[d.key];
    const stops=l.stops?l.stops():META.cmaps[META.default_cmap[d.key]];
    el.insertAdjacentHTML('beforeend',
      '<div class="li">'
      +'<div class="li-row1">'
      +'<button class="eye'+(on?' on':'')+'" id="eye-'+d.key+'" onclick="toggleLayer(\''+d.key+'\')">&#9679;</button>'
      +'<span class="li-name">'+d.label+'</span></div>'
      +'<div class="li-meta">'+META.source+' &middot; surface &middot; 30 min</div>'
      +(d.key==='vel'?'<div class="vel-load" id="vel-load-badge"></div>':'')
      +'<div class="cb-wrap"><div class="cb" id="cb-'+d.key+'" style="background:'+cssRamp(stops)+'"></div>'
      +'<div class="cb-labels"><span id="cb-min-'+d.key+'"></span>'
      +'<span id="cb-max-'+d.key+'"></span></div></div>'
      +'<div class="scale">'
      +'<input type="range" id="sc-'+d.key+'" min="1" max="1000" value="500" '
      +'oninput="onScale(\''+d.key+'\',+this.value)">'
      +'<span class="val" id="scv-'+d.key+'"></span>'
      +'<button class="rst" id="rst-'+d.key+'" onclick="resetScale(\''+d.key+'\')">auto</button>'
      +'</div>'
      +(d.key==='vel'?'':
        '<div class="opts">'
        +'<select id="cm-'+d.key+'" onchange="onCmap(\''+d.key+'\',this.value)">'
        +Object.keys(META.cmaps).map(n=>'<option value="'+n+'">'+n+'</option>').join('')
        +'</select>'
        +'<select id="md-'+d.key+'" onchange="onMode(\''+d.key+'\',this.value)" '
        +'title="view: one range for the whole run. frame: rescale to each instant. anom: departure from the frame mean.">'
        +'<option value="frame">range: per frame</option>'
        +'<option value="view">range: whole run</option>'
        +'<option value="anom">range: anomaly</option>'
        +'</select></div>')
      +'</div>');
  });
  DEFS.forEach(d=>{
    if(d.key==='vel')return;
    const cs=document.getElementById('cm-'+d.key);
    if(cs)cs.value=LAYERS[d.key].cmap;
    const ms=document.getElementById('md-'+d.key);
    if(ms)ms.value=LAYERS[d.key].mode;
  });
  el.insertAdjacentHTML('beforeend',
    '<div class="li disabled"><div class="li-row1">'
    +'<button class="eye">&#9679;</button><span class="li-name">Turbidity</span></div>'
    +'<div class="li-meta">not available in this run</div></div>');
  syncScaleUI();
}

// Slider position <-> value, quadratic so the low end (where the lagoon lives)
// gets most of the travel.
// The ceiling of the currents never falls below their automatic range, which
// at the intermediate zoom exceeds the ceiling of the lagoon grid.
const scMax=k=>{const m=G[activeGrid].meta.range_max[k];
  return k==='vel'?Math.max(m,velAutoRange()):m;};
// Floor at 1.5% of the ceiling: below that the range stops meaning anything
// (the old floor bottomed out at 0.001 m/s, which just saturated the ramp).
function posToVal(k,p){const m=scMax(k),f=p/1000;return Math.max(m*f*f,m*0.015);}
function valToPos(k,v){return Math.round(1000*Math.sqrt(Math.min(v/scMax(k),1)));}

function onScale(key,pos){
  const l=LAYERS[key];
  l.auto=false;
  l.setRange(posToVal(key,pos));
  syncScaleUI();
}
function resetScale(key){
  const l=LAYERS[key];
  l.auto=true;
  l.applyAuto();
  syncScaleUI();
}
function onCmap(key,name){
  const l=LAYERS[key];
  l.setCmap(name);
  const cb=document.getElementById('cb-'+key);
  if(cb)cb.style.background=cssRamp(l.stops());
}
function onMode(key,m){
  LAYERS[key].setMode(m);
  syncScaleUI();
}
function fmt(v,u){return (Math.abs(v)<1?v.toFixed(3):v.toFixed(2))+' '+u;}

function syncScaleUI(){
  DEFS.forEach(d=>{
    const l=LAYERS[d.key];
    const [vmin,vmax]=l.effRange?l.effRange(currentT):[0,l.vmax];
    const sl=document.getElementById('sc-'+d.key);
    // Leave the slider alone while it has focus, or dragging fights the redraw.
    if(sl&&document.activeElement!==sl)sl.value=valToPos(d.key,l.vmax);
    if(sl)sl.disabled=(l.mode==='frame');
    const sv=document.getElementById('scv-'+d.key);
    if(sv)sv.textContent=(l.mode==='frame')?'per frame':fmt(l.vmax,d.unit);
    const mn=document.getElementById('cb-min-'+d.key);
    const mx=document.getElementById('cb-max-'+d.key);
    if(mn)mn.textContent=fmt(vmin,'').trim();
    if(mx)mx.textContent=fmt(vmax,d.unit);
    const rb=document.getElementById('rst-'+d.key);
    if(rb)rb.classList.toggle('dirty',!l.auto&&l.mode==='view');
  });
}

function toggleLayer(key){
  const l=LAYERS[key];
  if(!l)return;
  if(l.on){l.hide();eyeOn[key]=false;}
  else{l.show();l.render&&l.render(currentT);eyeOn[key]=true;}
  document.getElementById('eye-'+key).classList.toggle('on',eyeOn[key]);
}

/* ---- timeline ---------------------------------------------------------- */
/* frames before META.fc_start come from the analysis forcing, the others
   from the forecast (same 'YYYY-MM-DD HH:MM' form, so strings compare) */
function tLabel(t){
  const s=TIMES[t];
  if(!s)return '-';
  if(!META.fc_start)return s;
  return s+(s<META.fc_start?' · analysis':' · forecast');
}
function seek(v){
  currentT=+v;
  document.getElementById('tlabel').textContent=tLabel(currentT);
  if(LAYERS)for(const k in LAYERS)LAYERS[k].render&&LAYERS[k].render(currentT);
  if(staBuilt)updateSta(currentT);
  updateWind(currentT);
}
/* wind arrow: points where the wind blows, length by speed up to 12 m/s */
const WIND_DIRS=['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW'];
function updateWind(t){
  const W=META&&META.wind, box=document.getElementById('wind-box');
  if(!W){box.style.display='none';return;}
  box.style.display='flex';
  box.title=META.met_title||'';
  document.getElementById('wind-l').textContent=META.met_label||'Wind';
  const R=META.rain, rr=R?R[t]:null;
  document.getElementById('wind-r').textContent=
    R?(rr==null?'rain: no data':'rain '+(rr<0.05?'0':rr.toFixed(1))+' mm/h'):'';
  const u=W.u[t], v=W.v[t], g=document.getElementById('wind-arr');
  if(u==null||v==null){g.style.display='none';
    document.getElementById('wind-v').textContent='no record';
    document.getElementById('wind-d').textContent='';return;}
  g.style.display='';
  const s=Math.hypot(u,v);
  const len=4+14*Math.min(s,12)/12;            // tip at 4-18 px from the centre
  const ang=Math.atan2(u,v)*180/Math.PI;       // compass bearing toward which it blows
  const from=(ang+180+360)%360;
  g.setAttribute('transform',`rotate(${ang+180})`);
  // drawn pointing down (+y) in the rotated frame: shaft from the tail, head at the tip
  g.querySelector('line').setAttribute('y1',(-len).toFixed(1));
  g.querySelector('line').setAttribute('y2',(len-7).toFixed(1));
  g.querySelector('path').setAttribute('d',`M0,${len.toFixed(1)} l-5,-8 l10,0 z`);
  g.setAttribute('class','arr');
  document.getElementById('wind-v').textContent=s.toFixed(1)+' m/s';
  document.getElementById('wind-d').textContent='from '+WIND_DIRS[Math.round(from/22.5)%16]+' ('+Math.round(from)+'°)';
}
function togglePlay(){
  playing=!playing;
  document.getElementById('play-btn').innerHTML=playing?'&#10074;&#10074; Pause':'&#9654; Play';
  if(playing){
    stepAt=performance.now();
    playTimer=setInterval(()=>{
      currentT=(currentT+1)%TIMES.length;
      stepAt=performance.now();       // the particles interpolate from here to the next output
      document.getElementById('tslider').value=currentT;
      seek(currentT);
    },STEP_MS);
    // sub-frames of the scalar fields between two outputs, blended in time
    subTimer=setInterval(()=>{
      const a=Math.min((performance.now()-stepAt)/STEP_MS,0.95);
      if(a<0.15||!LAYERS)return;
      for(const k in LAYERS)if(LAYERS[k] instanceof FieldLayer)LAYERS[k].render(currentT,a);
    },STEP_MS/SUB_FRAMES);
  }else{clearInterval(playTimer);clearInterval(subTimer);}
}

/* ---- menu of the vertical sections ------------------------------------- */
function toggleSecMenu(ev){
  const m=document.getElementById('sec3d');
  if(!m)return true;                  // no menu: follow the link itself
  if(ev&&ev.stopPropagation)ev.stopPropagation();
  m.classList.toggle('open');
  return false;
}
document.addEventListener('click',ev=>{
  const m=document.getElementById('sec3d');
  if(m&&m.classList.contains('open')&&!m.contains(ev.target))m.classList.remove('open');
});

/* ---- stations ----------------------------------------------------------
   One chart in a box over the bottom left corner of the map, one tab per
   station, and a marker on the map that selects its tab.                  */
let staSel=null;
const staLabel=n=>(META.sta_label&&META.sta_label[n])||n;
function buildSta(){
  const names=Object.keys(META.sta_info||{});
  if(!names.length){document.getElementById('sta-box').style.display='none';return;}
  staBuilt=true;
  document.getElementById('sta-tabs').innerHTML=names.map(n=>
    '<button data-n="'+n+'" onclick="selectSta(this.dataset.n)">'+staLabel(n)+'</button>').join('');
  names.forEach(n=>{
    const s=META.sta_info[n];
    const mk=L.circleMarker([s.lat,s.lon],{pane:'staPane',radius:6,weight:2,
      color:'#ffffff',fillColor:'#e0457b',fillOpacity:1});
    mk.bindTooltip(staLabel(n),{direction:'top',offset:[0,-6],className:'sta-lbl'});
    mk.on('click',()=>{if(document.getElementById('sta-box').style.display==='none')toggleSta();
      selectSta(n);});
    mk.addTo(map);
  });
  selectSta(names[0]);
}
function selectSta(n){
  staSel=n;
  document.querySelectorAll('#sta-tabs button').forEach(b=>
    b.classList.toggle('on',b.dataset.n===n));
  drawSta(n,currentT);
}
function toggleSta(){
  const box=document.getElementById('sta-box'), btn=document.getElementById('sta-open');
  if(!staBuilt){buildSta();return;}
  const hidden=box.style.display==='none';
  box.style.display=hidden?'':'none';
  btn.style.display=hidden?'none':'block';
  if(hidden&&staSel)drawSta(staSel,currentT);
}

/* ---- enlarged station chart -------------------------------------------- */
let modalSta=null;
function openSta(name){
  if(!name)return;
  modalSta=name;
  document.getElementById('modal-title').textContent=staLabel(name)+' - water level'+staAnomNote(name);
  document.getElementById('modal').style.display='flex';
  drawStaBig(name,currentT);
}
function closeSta(ev){
  if(ev&&ev.target&&ev.target.id!=='modal'&&ev.target.id!=='modal-x')return;
  document.getElementById('modal').style.display='none';
  modalSta=null;
}
// Plotly gets no CSS, so the theme has to be handed to it explicitly.
function plotTheme(){
  return (baseTheme==='light')
    ? {tick:'#4c5966',grid:'#d8dde5',ink:'#16202c',cursor:'#16202c'}
    : {tick:'#6b7785',grid:'#1f2937',ink:'#9aa7b4',cursor:'#e6edf3'};
}
// The anomaly removes each series' own mean, so the title states both means.
function staAnomNote(name){
  const mu=META.sta_anom&&META.sta_mean&&META.sta_mean[name];
  if(!mu)return '';
  const f=v=>(v===null||v===undefined)?'-':(v>=0?'+':'')+v.toFixed(3);
  return ' anomaly (means removed: observed '+f(mu.obs)+' m, model '+f(mu.model)+' m)';
}
function staTraces(name){
  const obs=META.sta_obs[name], mod=META.sta_model[name], tr=[];
  const light=baseTheme==='light';
  if(obs)tr.push({x:TIMES,y:obs,type:'scatter',mode:'lines',name:'Observed',
                  line:{color:light?'#0b7c8c':'#58c8d9',width:1.7}});
  if(mod)tr.push({x:TIMES,y:mod,type:'scatter',mode:'lines',name:'Model',
                  line:{color:light?'#c05a17':'#e8a860',width:1.7,dash:'dot'}});
  return tr;
}
/* Vertical range of the series without the first 12 hours, where the model
   leaves its initial state with a transient that flattens the rest. */
function staRange(name){
  const skip=Math.round(META.frames_per_day/2);
  let lo=Infinity, hi=-Infinity;
  for(const s of [META.sta_obs[name],META.sta_model[name]]){
    if(!s)continue;
    for(let i=skip;i<s.length;i++){const v=s[i];
      if(v===null||!isFinite(v))continue; if(v<lo)lo=v; if(v>hi)hi=v;}
  }
  if(!isFinite(lo))return null;
  const pad=Math.max((hi-lo)*0.08,0.01);
  return [lo-pad,hi+pad];
}
function drawStaBig(name,t){
  const th=plotTheme();
  const ax={color:th.ink,gridcolor:th.grid,zerolinecolor:th.grid,
            tickfont:{size:11},showgrid:true};
  const ax0={...ax}, yr=staRange(name);
  if(yr)ax.range=yr;
  Plotly.react('modal-plot',staTraces(name),{
    margin:{l:56,r:18,t:10,b:44},paper_bgcolor:'rgba(0,0,0,0)',
    plot_bgcolor:'rgba(0,0,0,0)',font:{color:th.ink,size:11},
    showlegend:true,legend:{orientation:'h',y:1.1},
    xaxis:ax0,yaxis:{...ax,title:{text:(META.sta_anom?'anomaly of ':'')+'water level (m)',font:{size:11}}},
    shapes:[{type:'line',x0:TIMES[t],x1:TIMES[t],y0:0,y1:1,yref:'paper',
             line:{color:th.cursor,width:1.2,dash:'dot'}}],
  },{displayModeBar:true,responsive:true,
     modeBarButtonsToRemove:['lasso2d','select2d']});
}
function drawSta(name,t){
  const th=plotTheme();
  const ax={color:th.tick,gridcolor:th.grid,zerolinecolor:th.grid,
            tickfont:{size:9},showgrid:true};
  const ax0={...ax}, yr=staRange(name);
  if(yr)ax.range=yr;
  Plotly.react('sta-plot',staTraces(name),{
    margin:{l:34,r:8,t:16,b:22},paper_bgcolor:'rgba(0,0,0,0)',
    plot_bgcolor:'rgba(0,0,0,0)',font:{color:th.ink,size:9},
    showlegend:true,legend:{orientation:'h',x:1,xanchor:'right',y:1.02,yanchor:'bottom',font:{size:9}},
    xaxis:ax0,yaxis:{...ax,title:{text:'m',font:{size:9}}},
    shapes:[{type:'line',x0:TIMES[t],x1:TIMES[t],y0:0,y1:1,yref:'paper',
             line:{color:th.cursor,width:1,dash:'dot'}}],
  },{displayModeBar:false,responsive:true});
}
// Moving the cursor is a relayout, not a redraw: a full Plotly.react every
// step of the animation was enough to stutter it.
function updateSta(t){
  const el=document.getElementById('sta-plot');
  if(el&&el.data&&document.getElementById('sta-box').style.display!=='none')
    Plotly.relayout(el,{'shapes[0].x0':TIMES[t],'shapes[0].x1':TIMES[t]});
  if(modalSta){
    const m=document.getElementById('modal-plot');
    if(m&&m.data)Plotly.relayout(m,{'shapes[0].x0':TIMES[t],'shapes[0].x1':TIMES[t]});
  }
}

loadAll().catch(e=>{
  document.getElementById('ld-status').textContent='Failed: '+e.message;
  console.error(e);
});
</script>
"""


def write_html():
    root = '../' if PAGE_KIND == 'forecast' else ''
    nav = ''.join(f'<a class="on" href="{HTML.name}">{name}</a>' if kind == PAGE_KIND else
                  f'<a href="{root}{href}">{name}</a>'
                  for kind, name, href in (('hindcast', 'Hindcast', 'hindcast.html'),
                                           ('forecast', 'Forecast', 'forecast/index.html')))
    html = (PAGE.replace('__ZOOM_FINE__', str(ZOOM_FINE))
                .replace('__NAV_PAGES__', nav)
                .replace('__ROOT__', root))
    HTML.write_text(html, encoding='utf-8')
    print(f'  {HTML.name}  {HTML.stat().st_size/1e3:.0f} kB')
    if PAGE_KIND == 'hindcast' and HTML.name != 'index.html':
        (HTML.parent / 'index.html').write_text(REDIRECT.replace('__TO__', LANDING),
                                                encoding='utf-8')
        print(f'  index.html  redirect to {LANDING}')


# landing page of the portal; query and hash are carried over to the target
REDIRECT = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>WetWise portal</title>
<meta http-equiv="refresh" content="0; url=__TO__">
<script>location.replace('__TO__'+location.search+location.hash)</script>
</head><body><p><a href="__TO__">WetWise forecast</a> &middot;
<a href="hindcast.html">WetWise hindcast</a></p></body></html>
"""


if __name__ == '__main__':
    import sys
    if '--html-only' in sys.argv:
        write_html()          # front-end iteration without rewriting 147 MB
    else:
        build()
