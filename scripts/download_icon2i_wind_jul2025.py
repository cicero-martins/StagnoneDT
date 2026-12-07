"""Gridded 10 m wind of ICON-2I over the model domain, 1-10 July 2025.

ICON-2I is the 2.2 km configuration of ICON run by ItaliaMeteo/ARPAE. Its
past runs are read from the historical forecast archive of Open-Meteo, which
stitches the first hours of the successive runs into one hourly series and
serves the model on a regular grid of 0.025 deg in longitude and 0.02 deg in
latitude. The grid points of a box that
contains the flexible mesh (11.96-12.56 E, 37.70-38.06 N) with a margin of
two cells are requested in batches, each at its own cell
(cell_selection=nearest), and written as u10/v10 on (time, latitude,
longitude) in the layout of the ERA5 and blended wind files read by the
[Meteo] blocks of the .ext (linearSpaceTime). SWAN takes its wind from FLOW
(FlowWind = 2), so this file forces both.

The wind is the actual 10 m wind of the model, whereas the ERA5 files carry
the equivalent neutral wind (u10n/v10n).

    python scripts/download_icon2i_wind_jul2025.py
Output: data/processed/wind_icon2i_{u10,v10}_20250701to20250710.nc
Cache:  data/raw/wind_icon/grid/
"""
from pathlib import Path
import json
import time
import urllib.error
import urllib.request

import netCDF4
import numpy as np
import pandas as pd
import xarray as xr

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / 'data' / 'raw' / 'wind_icon' / 'grid'
OUT = ROOT / 'data' / 'processed'
MODEL = 'italia_meteo_arpae_icon_2i'
# native grid of ICON-2I in the archive: 0.025 deg in longitude, 0.02 deg in latitude
LON = np.round(np.arange(11.900, 12.625 + 1e-9, 0.025), 3)
LAT = np.round(np.arange(37.640, 38.120 + 1e-9, 0.020), 3)
T0, T1 = pd.Timestamp('2025-07-01 00:00'), pd.Timestamp('2025-07-10 00:00')
BATCH = 50


def fetch(points, k):
    f = CACHE / f'{MODEL}_{T0:%Y%m%d}_{T1:%Y%m%d}_b{k:03d}.json'
    if not f.exists():
        url = ('https://historical-forecast-api.open-meteo.com/v1/forecast'
               '?latitude=' + ','.join(f'{la:.3f}' for _, la in points)
               + '&longitude=' + ','.join(f'{lo:.3f}' for lo, _ in points)
               + f'&start_date={T0:%Y-%m-%d}&end_date={T1:%Y-%m-%d}'
               '&hourly=wind_speed_10m,wind_direction_10m&wind_speed_unit=ms'
               f'&cell_selection=nearest&models={MODEL}')
        # the free API limits the calls per minute, a batch of points counting
        # as many calls; a refused batch waits for the next minute
        for attempt in range(6):
            try:
                with urllib.request.urlopen(url, timeout=300) as r:
                    f.write_bytes(r.read())
                break
            except urllib.error.HTTPError as e:
                if e.code != 429 or attempt == 5:
                    raise
                print(f'  batch {k}: rate limit, waiting 65 s')
                time.sleep(65)
        time.sleep(5)
    d = json.loads(f.read_text())
    return d if isinstance(d, list) else [d]


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    pts = [(lo, la) for la in LAT for lo in LON]
    print(f'{len(LON)} x {len(LAT)} = {len(pts)} points, {-(-len(pts) // BATCH)} requests')
    times = pd.date_range(T0, T1, freq='1h')
    u = np.full((len(times), len(LAT), len(LON)), np.nan, np.float32)
    v = u.copy()
    off = []
    for k in range(0, len(pts), BATCH):
        for (lo, la), d in zip(pts[k:k + BATCH], fetch(pts[k:k + BATCH], k // BATCH)):
            off.append(max(abs(d['longitude'] - lo), abs(d['latitude'] - la)))
            h = d['hourly']
            s = pd.DataFrame({'s': h['wind_speed_10m'], 'd': h['wind_direction_10m']},
                             index=pd.to_datetime(h['time']), dtype=float).reindex(times)
            r = np.radians(s.d.values)
            j, i = int(np.argmin(abs(LAT - la))), int(np.argmin(abs(LON - lo)))
            u[:, j, i] = -s.s.values * np.sin(r)
            v[:, j, i] = -s.s.values * np.cos(r)
    print(f'largest offset of the returned cell from the requested point: {max(off):.4f} deg')
    if max(off) > 1e-3:
        raise SystemExit('requested points off the native grid of the model')
    n = int(np.isnan(u).sum())
    if n:
        raise SystemExit(f'{n} missing values in the gridded wind')

    src = ('ICON-2I (ItaliaMeteo/ARPAE, 2.2 km), 10 m wind of the historical forecast '
           'archive of Open-Meteo on its 0.025 deg grid, hourly; actual (not neutral) wind')
    for name, a, lname in (('u10', u, 'eastward'), ('v10', v, 'northward')):
        ds = xr.Dataset(
            {name: (('time', 'latitude', 'longitude'), a,
                    {'units': 'm s-1', 'standard_name': f'{lname}_wind',
                     'long_name': f'10 metre {lname} wind component'})},
            coords={'time': times,
                    'latitude': ('latitude', LAT, {'units': 'degrees_north',
                                                   'standard_name': 'latitude'}),
                    'longitude': ('longitude', LON, {'units': 'degrees_east',
                                                     'standard_name': 'longitude'})},
            attrs={'Conventions': 'CF-1.8', 'source': src})
        p = OUT / f'wind_icon2i_{name}_{T0:%Y%m%d}to{T1:%Y%m%d}.nc'
        # integer hours and a unit with the time of day, as in the ERA5 and
        # blended files that the EC module of FM reads
        ds.to_netcdf(p, encoding={'time': {'units': 'hours since 2025-07-01 00:00:00',
                                           'dtype': 'int64', '_FillValue': None}})
        # xarray drops the time of day from the unit on writing
        with netCDF4.Dataset(p, 'a') as nc:
            nc['time'].units = 'hours since 2025-07-01 00:00:00'
        print(f'{p.name}: {ds[name].shape}')


if __name__ == '__main__':
    main()
