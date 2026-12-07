"""Forecast page of the WetWise portal, from the latest cycle of the daily chain.

The cycle of date D runs WAV+VEG from D-2 to D+2 (forecast_cycle_simit.sh) and
writes the regridded caches of the portal in its regrid/ directory on simit.
This script copies them, with the STATUS of the cycle, and builds the page
with build_wetwise_hydrodynamics_demo.py under outputs/wetwise_tab/forecast,
published under <prefix>/forecast/ by publish_wetwise_edito.py --forecast.

Against the hindcast page (both drop the first day of the run, SKIP_FRAMES):
  the frames before D 00:00 come from the analysis forcing of the cycle and
    are labelled as analysis, the others as forecast, and the page opens at
    the frame nearest to the build time;
  the wind and rain panel shows the meteo forcing of the cycle (ICON-2I,
    with IFS on the days whose ICON-2I run was missing), interpolated
    bilinearly at the centre of the lagoon and linearly in time to the frames,
    as the model reads it; the rain is the rainfall_rate of the forcing less
    the ERA5 monthly mean evaporation it carries, so it is zero when the
    forcing was written without precipitation;
  the station panel carries the model only, since the gauges of the lagoon
    are not available in real time.

    python scripts/build_wetwise_forecast.py                 # latest ok cycle
    python scripts/build_wetwise_forecast.py --cycle 20261130
"""
from pathlib import Path
import argparse
import subprocess
import sys

import numpy as np
import pandas as pd
import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_wetwise_hydrodynamics_demo as bw  # noqa: E402
import build_forecast_forcing as bff           # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
REMOTE = 'simit'
FC = '/storage/ciceromartinsjr/StagnoneDT/forecast'
LOCAL_FC = ROOT / 'data' / 'forecast'
OUT = ROOT / 'outputs' / 'wetwise_tab' / 'forecast'
LAGOON = (12.46, 37.87)        # lon, lat of the point of the wind and rain panel


def ssh(cmd):
    return subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'LogLevel=ERROR', REMOTE, cmd],
                          capture_output=True, text=True, check=True).stdout


def latest_ok():
    out = ssh(f'cd {FC} && for d in [0-9]*; do [[ $d =~ ^[0-9]{{8}}$ ]] && '
              f'grep -qx ok $d/STATUS 2>/dev/null && echo $d; done | sort | tail -1').strip()
    if not out:
        sys.exit('no cycle with STATUS ok on simit')
    return out


def fetch(cycle):
    status = ssh(f'cat {FC}/{cycle}/STATUS').strip()
    if status != 'ok':
        sys.exit(f'cycle {cycle} has STATUS {status!r}')
    dst = LOCAL_FC / cycle / 'regrid'
    dst.mkdir(parents=True, exist_ok=True)
    for f in ('demo_coarse.nc', 'demo_fine.nc'):
        subprocess.run(['scp', '-q', '-o', 'BatchMode=yes', '-o', 'LogLevel=ERROR',
                        f'{REMOTE}:{FC}/{cycle}/regrid/{f}', str(dst / f)], check=True)
    return dst


def met_at_lagoon(forcing, name):
    # met_* since ICON-2I was introduced, ifs_* in the cycles built before
    p = sorted(forcing.glob(f'met_{name}_*.nc')) or sorted(forcing.glob(f'ifs_{name}_*.nc'))
    if len(p) != 1:
        sys.exit(f'expected one met_{name} or ifs_{name} file in {forcing}, found {len(p)}')
    ds = xr.open_dataset(p[0])
    return ds[name].interp(longitude=LAGOON[0], latitude=LAGOON[1]).to_series(), ds.attrs


def met_loader(forcing):
    """Wind and rain of the meteo forcing at the lagoon, at the frames of the page."""
    def load(times):
        u, _ = met_at_lagoon(forcing, 'u10n')
        v, _ = met_at_lagoon(forcing, 'v10n')
        mer, attrs = met_at_lagoon(forcing, 'mer')
        # evaporation added by build_forecast_forcing.py, by calendar month
        evap = pd.Series(np.nan, index=mer.index)
        for y, m in sorted({(t.year, t.month) for t in mer.index}):
            e, _ = bff.era5_month_mean('mer', pd.Timestamp(y, m, 1))
            sel = (mer.index.year == y) & (mer.index.month == m)
            evap[sel] = float(e.interp(longitude=LAGOON[0], latitude=LAGOON[1])) * 86400.0
        rain = 'precipitation' in attrs.get('source', '')
        tp = ((mer - evap).clip(lower=0) / 24.0) if rain else mer * 0.0   # mm/day -> mm/h

        def at(s):
            x = np.interp(times.values.astype('int64'), s.index.values.astype('int64'), s.values,
                          left=np.nan, right=np.nan)
            return [None if not np.isfinite(a) else round(float(a), 2) for a in x]
        return {'u': at(u), 'v': at(v), 'rain': at(tp)}
    return load


def met_model(forcing):
    """Name of the meteo model of the forcing, as the attribute met_model gives it."""
    _, attrs = met_at_lagoon(forcing, 'u10n')
    return {'ICON-2I': 'ICON-2I (ItaliaMeteo)', 'IFS': 'ECMWF IFS',
            'ICON-2I and IFS': 'ICON-2I (ItaliaMeteo) and ECMWF IFS'}.get(
        attrs.get('met_model', 'IFS'), attrs.get('met_model'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cycle', help='YYYYMMDD; default the latest cycle with STATUS ok')
    a = ap.parse_args()
    cycle = a.cycle or latest_ok()
    d = pd.Timestamp(cycle)
    forcing = LOCAL_FC / cycle / 'forcing'
    if not forcing.is_dir():
        sys.exit(f'no local forcing of cycle {cycle} in {forcing}')
    reg = fetch(cycle)

    bw.OUT_DIR = OUT
    bw.DATA_DIR = OUT / 'data'
    bw.VEL_DIR = OUT / 'data' / 'vel'
    bw.HTML = OUT / 'index.html'
    bw.CACHE = {'coarse': reg / 'demo_coarse.nc', 'fine': reg / 'demo_fine.nc'}
    bw.TRACER_CACHE = {'coarse': OUT / 'none', 'fine': OUT / 'none'}
    bw.PAGE_KIND = 'forecast'
    bw.SRC_LABEL = 'Forecast'
    model = met_model(forcing)
    bw.SRC_DESC = (f'cycle of {d:%d %b %Y}, WAV+VEG forced by CMEMS analysis-forecast '
                   f'and {model}; analysis before {d:%d %b} 00:00 UTC')
    bw.START_AVOID = None
    bw.START_AT = min(pd.Timestamp.utcnow().tz_localize(None).floor('30min'),
                      d + pd.Timedelta('2D'))
    bw.FC_START = f'{d:%Y-%m-%d} 00:00'
    bw.MET_LABEL = f'Wind and rain, {model}'
    bw.MET_TITLE = (f'{model} forcing of the cycle at the centre of the lagoon '
                    f'({LAGOON[0]} E, {LAGOON[1]} N)')
    bw.load_station_obs = lambda times: {k: None for k in bw.STATIONS}
    bw.load_wind = met_loader(forcing)
    # payload of an earlier cycle: velocity files are per day and the run
    # length is fixed, but clear them so a shorter run leaves nothing stale
    for p in (OUT / 'data' / 'vel').glob('*.i16'):
        p.unlink()
    bw.build()
    print(f'forecast page of cycle {cycle} in {OUT}')


if __name__ == '__main__':
    main()
