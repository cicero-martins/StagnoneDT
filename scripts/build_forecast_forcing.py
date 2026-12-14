"""Forcing of one daily forecast cycle, from CMEMS analysis-forecast and ECMWF open data.

A cycle of date D runs from S to E (set by run_forecast_cycle.py) and its
forcing spans S - 1 day to E + 1 day. The files keep the layout of those of
the July 2025 runs, so that the WAV+VEG configuration reads them after a
renaming in its two .ext files.

  cmems     zos at 15 min (analysis-forecast, carrying the tide), and uo, vo,
            so, thetao as daily means of the analysis-forecast;
  waves     VHM0, VTPK, VMDR hourly of the analysis-forecast, written as the
            TPAR files of the nine SWAN boundary segments, at the sample points
            of build_swan_bnd_jul13jul20.py;
  met       hourly meteo forcing on the grid of ICON-2I (0.025 deg in longitude,
            0.02 deg in latitude), from the 00 UTC run of each past day (steps
            0-23 h) and the 00 UTC run of D for D onwards (to +72 h):
              met_u10n / met_v10n   10 m wind (the anemometer blend of the
                                    hindcasts is not available in real time);
              met_msl               mean sea level pressure;
              met_mer               rainfall_rate, the ERA5 mean evaporation
                                    of the same calendar month in the last
                                    year available, since neither model
                                    distributes evaporation, plus the model
                                    precipitation with RAIN = True; rain on
                                    the land cells of the mesh (bed at +10 m,
                                    Marettimo included) requires the epsHu of
                                    0.01 m set by forecast_cycle_simit.sh,
                                    since with 1e-4 m the thin films exceed
                                    10 m/s and abort the run;
              met_chnk              ERA5 mean Charnock of that month, for the
                                    same reason.
            ICON-2I, the 2.2 km configuration of ICON run by ItaliaMeteo, is
            read from the open data of MeteoHub (CC BY 4.0). Against the
            stations of the lagoon in July 2025 its 10 m wind has a speed bias
            of -0.2 m/s and a vector correlation of 0.93, against -1.0 m/s and
            0.86 for ERA5 (compare_wind_icon_era5_jul2025.py). MeteoHub keeps
            about three days of runs, so each run is cropped to the meteo box
            and kept in data/forecast/icon2i_cache, from which later cycles
            take their past days. A day whose run is in neither place, and a
            run not yet complete, falls back to the ECMWF IFS 0.25 degree open
            data, interpolated to the hours and to the grid of ICON-2I; the
            attribute met_model of the files names the model of each day.
  ifs       the same files from IFS alone (the 00 UTC run of each past day,
            steps 0-21 h, and that of D onwards, every 3 h), on its own grid.
  bc, nudge, ic, laterals
            as build_forcing_renewal.py, on the window of the cycle.

data.ecmwf.int keeps three days of IFS runs only, so older days come from the
Azure or Google mirror of the open data, which keep an archive.

Usage:
    python build_forecast_forcing.py --start 2026-11-25 --stop 2026-11-29 \
        --cycle 2026-11-27 --out data/forecast/20261127/forcing
"""
from __future__ import annotations

try:
    import pip_system_certs.wrapt_requests  # noqa: F401
except ImportError:
    pass

import argparse
import os
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_forcing_renewal as fr  # noqa: E402
from build_swan_bnd_jul13jul20 import DIR_SPREAD, SAMPLE_POINTS  # noqa: E402

ROOT = fr.ROOT
BBOX = dict(minimum_longitude=11.70, maximum_longitude=12.70,
            minimum_latitude=37.55, maximum_latitude=38.20)
WAVE_BBOX = dict(minimum_longitude=11.85, maximum_longitude=12.60,
                 minimum_latitude=37.65, maximum_latitude=38.10)
MAX_DEPTH = 1200.0
# grid of the ERA5 meteo files of the hindcasts, which the IFS 0.25 degree grid shares
MET_LON = (11.5, 13.0)
MET_LAT = (37.25, 38.5)
# data.ecmwf.int first, which has the run of the day earliest and answers 404 at
# once beyond its three days, then the mirrors that keep the archive
IFS_SOURCES = ('ecmwf', 'azure', 'google')
RAIN = True    # model precipitation in rainfall_rate; see the module docstring
ICON_URL = 'https://meteohub.agenziaitaliameteo.it/nwp/ICON-2I_SURFACE_PRESSURE_LEVELS'
ICON_VARS = (('U_10M', 'heightAboveGround-10', 'u10'), ('V_10M', 'heightAboveGround-10', 'v10'),
             ('PMSL', 'meanSea-0', 'msl'), ('TOT_PREC', 'surface-0', 'tp'))
ICON_STEPS = 73    # hourly to +72 h
ICON_CACHE = ROOT / 'data' / 'forecast' / 'icon2i_cache'
PHY = (('zos', 'cmems_mod_med_phy-ssh_anfc_4.2km_PT15M-i'),
       ('uo', 'cmems_mod_med_phy-cur_anfc_4.2km_P1D-m'),
       ('vo', 'cmems_mod_med_phy-cur_anfc_4.2km_P1D-m'),
       ('so', 'cmems_mod_med_phy-sal_anfc_4.2km_P1D-m'),
       ('thetao', 'cmems_mod_med_phy-tem_anfc_4.2km_P1D-m'))
WAV_ID = 'cmems_mod_med_wav_anfc_4.2km_PT1H-i'


def load_env():
    for raw in (ROOT / '.env').read_text(encoding='utf-8').splitlines():
        line = raw.strip()
        if line and not line.startswith('#') and '=' in line:
            k, v = line.split('=', 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def cmems(raw, f0, f1):
    import copernicusmarine
    auth = dict(username=os.environ['CMEMS_USERNAME'], password=os.environ['CMEMS_PASSWORD'])
    # files of another window (an earlier attempt of the same cycle, cold or
    # restarted) overlap in time and break the merge of dfm_tools in the bc step
    keep = f'_{f0:%Y-%m-%d}_{f1:%Y-%m-%d}.nc'
    for old in raw.glob('cmems_*.nc'):
        if not old.name.endswith(keep):
            print(f'removing {old.name}, another window', flush=True)
            old.unlink()
    for var, ds_id in PHY:
        out = raw / f'cmems_{var}_{f0:%Y-%m-%d}_{f1:%Y-%m-%d}.nc'
        if out.exists():
            continue
        kw = {} if var == 'zos' else dict(maximum_depth=MAX_DEPTH)
        copernicusmarine.subset(dataset_id=ds_id, variables=[var],
                                start_datetime=f'{f0:%Y-%m-%d}T00:00:00',
                                end_datetime=f'{f1:%Y-%m-%d}T00:00:00',
                                output_directory=str(raw), output_filename=out.name,
                                **BBOX, **kw, **auth)
        with xr.open_dataset(out) as ds:
            t = pd.to_datetime(ds.time.values)
        print(f'{out.name}: {t[0]} to {t[-1]}', flush=True)
        # the bc step needs the window up to f1 itself; a short file is removed so
        # that the retry downloads it again (on 13 Dec 2026 zos came back ending
        # at 23:45 of the day before f1, and every retry reused that file)
        if t[0] > f0 or t[-1] < f1:
            out.unlink()
            sys.exit(f'{var} does not cover {f0} to {f1}')
    out = raw / f'cmems_waves_{f0:%Y-%m-%d}_{f1:%Y-%m-%d}.nc'
    if not out.exists():
        copernicusmarine.subset(dataset_id=WAV_ID, variables=['VHM0', 'VTPK', 'VMDR'],
                                start_datetime=f'{f0:%Y-%m-%d}T00:00:00',
                                end_datetime=f'{f1:%Y-%m-%d}T00:00:00',
                                output_directory=str(raw), output_filename=out.name,
                                **WAVE_BBOX, **auth)
    return out


def waves(nc, wave_dir):
    ds = xr.open_dataset(nc)
    if 'longitude' in ds.coords:
        ds = ds.rename({'longitude': 'lon', 'latitude': 'lat'})
    wave_dir.mkdir(parents=True, exist_ok=True)
    for boundary, pts in SAMPLE_POINTS.items():
        for name, lo, la in pts:
            pt = ds.sel(lon=lo, lat=la, method='nearest')
            t = pd.to_datetime(pt.time.values)
            hs, tp, dr = pt['VHM0'].values, pt['VTPK'].values, pt['VMDR'].values
            ok = ~(np.isnan(hs) | np.isnan(tp) | np.isnan(dr))
            if ok.mean() < 0.9:
                sys.exit(f'{boundary}_{name}: {100 * (1 - ok.mean()):.0f}% of the wave series missing')
            with open(wave_dir / f'{boundary}_{name}.bnd', 'w') as f:
                f.write('TPAR\n')
                for a, h, p, d in zip(t[ok], hs[ok], tp[ok], dr[ok]):
                    f.write(f'{a:%Y%m%d.%H%M}  {h:.3f}  {p:.2f}  {d:.2f}  {DIR_SPREAD:.2f}\n')
    print(f'TPAR for {sum(len(p) for p in SAMPLE_POINTS.values())} segments, '
          f'{str(ds.time.values[0])[:13]} to {str(ds.time.values[-1])[:13]}', flush=True)


# -- ECMWF open data ------------------------------------------------------------

def ifs_run(date, steps, raw):
    """The 00 UTC run of `date` at `steps` h, over the meteo grid, as one Dataset."""
    from ecmwf.opendata import Client
    f = raw / f'ifs_{date:%Y%m%d}00_{steps[0]}-{steps[-1]}.grib2'
    if not f.exists():
        err = None
        for src in IFS_SOURCES:
            try:
                Client(source=src).retrieve(date=f'{date:%Y-%m-%d}', time=0, type='fc', stream='oper',
                                            step=list(steps), param=['10u', '10v', 'msl', 'tp'],
                                            target=str(f))
                break
            except Exception as e:  # next mirror
                err = e
                print(f'IFS {date:%Y-%m-%d} from {src}: {str(e)[:120]}', flush=True)
                f.unlink(missing_ok=True)
        else:
            sys.exit(f'IFS {date:%Y-%m-%d} unavailable: {err}')
    out = {}
    for short, name in (('10u', 'u10'), ('10v', 'v10'), ('msl', 'msl'), ('tp', 'tp')):
        d = xr.open_dataset(f, engine='cfgrib', backend_kwargs={
            'filter_by_keys': {'shortName': short}, 'indexpath': ''})
        a = d[name].sel(latitude=slice(MET_LAT[1], MET_LAT[0]),
                        longitude=slice(MET_LON[0], MET_LON[1]))
        a = a.assign_coords(time=('step', pd.to_datetime(d.valid_time.values))).swap_dims({'step': 'time'})
        out[name] = a.drop_vars([c for c in a.coords if c not in ('time', 'latitude', 'longitude')])
    return xr.Dataset(out)


def ifs_series(cycle, f0, f1, raw):
    """Instantaneous fields every 3 h from f0 to f1, and the precipitation rate."""
    parts = []
    for day in pd.date_range(f0, cycle - pd.Timedelta('1D'), freq='D'):
        d = ifs_run(day, range(0, 25, 3), raw)
        parts.append(d)
    n = int((f1 - cycle) / pd.Timedelta('3h'))
    parts.append(ifs_run(cycle, range(0, 3 * n + 4, 3), raw))
    fields, rate = [], []
    for k, d in enumerate(parts):
        # tp is accumulated from the start of each run, in m: rate over each
        # 3 h interval, assigned to its start, in mm/day
        r = d['tp'].diff('time', label='lower') * 1000.0 * 86400.0 / 10800.0
        t = d.time.values
        past = k < len(parts) - 1
        keep = np.flatnonzero(t < t[0] + np.timedelta64(24, 'h')) if past \
            else np.flatnonzero(t <= np.datetime64(f1))
        fields.append(d[['u10', 'v10', 'msl']].isel(time=keep))
        rate.append(r.clip(min=0).reindex(time=t[keep], method='ffill'))
    ds = xr.concat(fields, 'time')
    ds['tp_rate'] = xr.concat(rate, 'time').ffill('time')
    t = pd.to_datetime(ds.time.values)
    if t[0] > f0 or t[-1] < f1 or (np.diff(t) != pd.Timedelta('3h')).any():
        sys.exit(f'IFS series {t[0]} to {t[-1]} does not cover {f0} to {f1} every 3 h')
    return ds


def icon_run(date):
    """The 00 UTC ICON-2I run of `date` over the meteo box, hourly to +72 h, or None.

    None when the run is neither in the cache nor complete on MeteoHub. The
    fields are u10, v10, msl (Pa) and tp, precipitation accumulated from the
    start of the run (kg m-2).
    """
    f = ICON_CACHE / f'icon2i_{date:%Y%m%d}00.nc'
    if not f.exists():
        run = f'{date:%Y%m%d}00'
        parts = {}
        with tempfile.TemporaryDirectory() as tmp:
            for var, level, name in ICON_VARS:
                g = Path(tmp) / f'{var}.grib'
                url = f'{ICON_URL}/{run}/{var}/ICON_2I_SURFACE_PRESSURE_LEVELS_{run}_{level}.grib'
                try:
                    urllib.request.urlretrieve(url, g)
                except (urllib.error.URLError, OSError) as e:
                    print(f'ICON-2I {run} {var}: {str(e)[:120]}', flush=True)
                    return None
                d = xr.open_dataset(g, engine='cfgrib', backend_kwargs={'indexpath': ''})
                a = d[list(d.data_vars)[0]].sel(latitude=slice(*MET_LAT), longitude=slice(*MET_LON))
                a = a.assign_coords(time=('step', pd.to_datetime(d.valid_time.values))).swap_dims({'step': 'time'})
                parts[name] = a.drop_vars([c for c in a.coords
                                           if c not in ('time', 'latitude', 'longitude')]).load()
                d.close()
        ds = xr.Dataset(parts)
        if ds.sizes['time'] != ICON_STEPS or not all(np.isfinite(ds[v]).all() for v in ds):
            print(f'ICON-2I {run}: incomplete ({ds.sizes["time"]} of {ICON_STEPS} steps)', flush=True)
            return None
        ICON_CACHE.mkdir(parents=True, exist_ok=True)
        part = f.with_suffix('.part')
        ds.attrs = {'source': f'ICON-2I run {run}, ItaliaMeteo open data on MeteoHub (CC BY 4.0)'}
        ds.to_netcdf(part, encoding={v: {'zlib': True, 'complevel': 4} for v in ds})
        part.replace(f)
    with xr.open_dataset(f) as ds:
        return ds.load()


def met_series(cycle, f0, f1, raw, icon=True):
    """Hourly u10, v10, msl and tp_rate (mm/day) from f0 to f1, and the model of each day.

    Each past day takes the first 24 h of its own 00 UTC run and the day of the
    cycle onwards the run of the cycle, from ICON-2I where the run is at hand,
    from IFS otherwise. With icon=False the series is the 3-hourly IFS on its
    own grid, as built before ICON-2I was introduced.
    """
    if not icon:
        ds = ifs_series(cycle, f0, f1, raw)
        days = list(pd.date_range(f0, cycle, freq='D'))
        return ds, {d: 'IFS' for d in days}
    hours = pd.date_range(f0, f1, freq='1h')
    days = list(pd.date_range(f0, cycle, freq='D'))
    segs, model = {}, {}
    for day in days:
        end = f1 if day == cycle else day + pd.Timedelta('23h')
        d = icon_run(day)
        if d is None or pd.Timestamp(d.time.values[-1]) < end:
            continue
        # tp accumulates from the start of the run: rate over each hour,
        # assigned to its start, in mm/day; the last hour repeats the one before
        r = d['tp'].diff('time', label='lower') * 24.0
        x = d[['u10', 'v10', 'msl']].sel(time=slice(day, end))
        x['tp_rate'] = r.clip(min=0).reindex(time=x.time).ffill('time')
        segs[day], model[day] = x, 'ICON-2I'
    missing = [d for d in days if d not in segs]
    if missing:
        print('IFS for ' + ', '.join(f'{d:%Y-%m-%d}' for d in missing), flush=True)
        ifs3 = ifs_series(cycle, f0, f1, raw).sortby('latitude')
        ref = next(iter(segs.values()), None)
        lat = ref.latitude if ref is not None else ifs3.latitude
        lon = ref.longitude if ref is not None else ifs3.longitude
        h = ifs3[['u10', 'v10', 'msl']].interp(time=hours).interp(latitude=lat, longitude=lon)
        h['tp_rate'] = (ifs3['tp_rate'].reindex(time=hours, method='ffill')
                        .interp(latitude=lat, longitude=lon))
        for day in missing:
            end = f1 if day == cycle else day + pd.Timedelta('23h')
            segs[day], model[day] = h.sel(time=slice(day, end)), 'IFS'
    ds = xr.concat([segs[d] for d in days], 'time')
    t = pd.to_datetime(ds.time.values)
    if len(t) != len(hours) or (t != hours).any() or not all(np.isfinite(ds[v]).all() for v in ds):
        sys.exit(f'meteo series {t[0]} to {t[-1]} does not cover {f0} to {f1} hourly')
    return ds, model


def era5_month_mean(var, month):
    """Time mean of an ERA5 field over the same calendar month, latest year available."""
    for year in range(month.year, month.year - 4, -1):
        p = fr.RAW_ERA5 / f'era5_{var}_{year}-{month.month:02d}.nc'
        if p.exists():
            ds = xr.open_dataset(p)
            name = var if var in ds else list(ds.data_vars)[0]
            tdim = 'valid_time' if 'valid_time' in ds.dims else 'time'
            return ds[name].mean(tdim), year
    sys.exit(f'no ERA5 {var} for month {month.month:02d}')


def met(cycle, f0, f1, raw, out, tag, icon=True):
    ds, model = met_series(cycle, f0, f1, raw, icon)
    # latitude decreasing, as in the IFS and ERA5 files that the old-format .ext
    # (rainfall_rate) has read, ICON-2I coming south to north
    ds = ds.sortby('latitude', ascending=False)
    times = pd.to_datetime(ds.time.values)
    lat, lon = ds.latitude, ds.longitude
    used_models = sorted(set(model.values()), key=['ICON-2I', 'IFS'].index)
    met_model = ' and '.join(used_models)

    def write(name, arr, attrs, source):
        da = xr.DataArray(arr.astype('float32'), dims=('time', 'latitude', 'longitude'),
                          coords={'time': times, 'latitude': lat, 'longitude': lon}, attrs=attrs)
        x = xr.Dataset({name: da}, attrs={'Conventions': 'CF-1.8', 'source': source,
                                          'met_model': met_model,
                                          'history': f'scripts/build_forecast_forcing.py cycle {cycle:%Y-%m-%d}'})
        p = out / f'met_{name}_{tag}.nc'
        x.to_netcdf(p, encoding={name: {'zlib': True, 'complevel': 4}})
        return p

    names = {'ICON-2I': 'ICON-2I of ItaliaMeteo, MeteoHub open data (CC BY 4.0)',
             'IFS': 'ECMWF IFS open data 0.25 deg'}
    src = (f'00 UTC runs, cycle {cycle:%Y-%m-%d}; ' + '; '.join(
        f'{names[m]} for ' + ', '.join(f'{d:%d %b}' for d in model if model[d] == m)
        for m in used_models))
    write('u10n', ds['u10'].values, {'standard_name': 'eastward_wind', 'units': 'm s-1',
                                     'long_name': f'10 m eastward wind, {met_model}'}, src)
    write('v10n', ds['v10'].values, {'standard_name': 'northward_wind', 'units': 'm s-1',
                                     'long_name': f'10 m northward wind, {met_model}'}, src)
    write('msl', ds['msl'].values, {'standard_name': 'air_pressure_at_mean_sea_level',
                                    'long_name': 'Mean sea level pressure', 'units': 'Pa'}, src)
    # monthly ERA5 means for the fields the open data lack, by calendar month of each time
    evap = np.empty(ds['msl'].shape, np.float32)
    chnk = np.empty(ds['msl'].shape, np.float32)
    used = set()
    for m in sorted({(t.year, t.month) for t in times}):
        sel = (times.year == m[0]) & (times.month == m[1])
        e, ye = era5_month_mean('mer', pd.Timestamp(m[0], m[1], 1))
        c, yc = era5_month_mean('chnk', pd.Timestamp(m[0], m[1], 1))
        evap[sel] = e.interp(latitude=lat, longitude=lon).values * 86400.0
        chnk[sel] = c.interp(latitude=lat, longitude=lon).values
        used.add(f'{m[1]:02d}/{ye}')
    if not (np.isfinite(evap).all() and np.isfinite(chnk).all()):
        sys.exit('ERA5 monthly means do not cover the meteo grid')
    mer = ds['tp_rate'].values + evap if RAIN else evap
    write('mer', mer, {'standard_name': 'rainfall_rate', 'long_name': 'rainfall_rate',
                       'units': 'mm day-1'},
          (src + '; precipitation of the model plus the' if RAIN else 'ERA5') +
          f' mean evaporation of {", ".join(sorted(used))}')
    write('chnk', chnk, {'standard_name': 'unknown', 'long_name': 'Charnock', 'units': 'Numeric'},
          f'ERA5 mean Charnock of {", ".join(sorted(used))}')
    c = ds.sel(latitude=37.75, longitude=12.5, method='nearest')
    print(f'{met_model} {times[0]} to {times[-1]}, {len(times)} times; near the lagoon wind '
          f'{float(np.hypot(c.u10, c.v10).mean()):.1f} m/s, precipitation '
          f'{float(c.tp_rate.mean()):.2f} mm/day, ERA5 evaporation {float(evap.mean()):.2f} mm/day',
          flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--start', required=True, help='start of the run')
    ap.add_argument('--stop', required=True, help='end of the run')
    ap.add_argument('--cycle', required=True, help='date of the cycle (latest model run)')
    ap.add_argument('--out', required=True)
    ap.add_argument('--steps', nargs='*', default=['cmems', 'waves', 'met', 'bc', 'nudge', 'ic', 'laterals'])
    a = ap.parse_args()
    load_env()
    s, e, cycle = pd.Timestamp(a.start), pd.Timestamp(a.stop), pd.Timestamp(a.cycle)
    f0, f1 = s - pd.Timedelta('1D'), e + pd.Timedelta('1D')
    out = Path(a.out)
    raw = out.parent / 'raw'
    out.mkdir(parents=True, exist_ok=True)
    raw.mkdir(parents=True, exist_ok=True)
    tag = f'{f0:%Y%m%d}to{f1:%Y%m%d}'
    # the renewal builder works on module globals: point them at this window
    fr.SEASON, fr.D0, fr.D1, fr.TAG = f'cycle {cycle:%Y-%m-%d}', f'{f0:%Y-%m-%d}', f'{f1:%Y-%m-%d}', tag
    fr.T_START, fr.RAW_CMEMS, fr.OUT = s, raw, out
    wav_nc = None
    for step in a.steps:
        print(f'=== {step}', flush=True)
        if step == 'cmems':
            wav_nc = cmems(raw, f0, f1)
        elif step == 'waves':
            waves(wav_nc or raw / f'cmems_waves_{f0:%Y-%m-%d}_{f1:%Y-%m-%d}.nc', out / 'wave')
        elif step in ('met', 'ifs'):
            met(cycle, f0, f1, raw, out, tag, icon=step == 'met')
        else:
            getattr(fr, step)()
    (out / 'TAG').write_text(f'{tag}\n{f0:%Y-%m-%d}\n', encoding='utf-8')
    print(f'forcing of cycle {cycle:%Y-%m-%d} in {out}', flush=True)


if __name__ == '__main__':
    main()
