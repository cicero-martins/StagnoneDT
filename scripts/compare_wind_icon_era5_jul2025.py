"""Wind of ERA5 and of two ICON configurations against the stations of the lagoon.

Window 1-10 July 2025, which holds the drifter campaign of 8-9 July. The
sources compared at the two meteorological stations, AltaVilla Est (AE) and
Mulino, are
  ERA5        0.25 deg reanalysis, u10n/v10n of the v04rE5 forcing, bilinear;
  ICON-EU     DWD, about 7 km, from the historical forecast archive of
              Open-Meteo (the first hours of the successive runs);
  ICON-2I     ItaliaMeteo/ARPAE, 2.2 km, same archive.
The ICON series are taken at the grid cell nearest to each station
(cell_selection=nearest) and cached in data/raw/wind_icon/. The stations give
10-min wind reduced to 10 m (speed_10m), averaged here to hourly vectors.

ERA5 carries the equivalent neutral wind and ICON the actual 10 m wind; the
difference is of a few per cent in stable summer conditions and is not
corrected.

Outputs:
  data/processed/wind_icon_era5_metrics_jul2025.csv
  figures/wind_icon_era5_speed_jul2025.png
  figures/wind_icon_era5_direction_jul2025.png
"""
from pathlib import Path
import json
import urllib.request

import numpy as np
import pandas as pd
import xarray as xr
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / 'data' / 'processed'
RAW = ROOT / 'data' / 'raw' / 'wind_icon'
FIG = ROOT / 'figures'
E5 = ROOT / 'model' / 'dflowfm_v04rE5'

T0, T1 = pd.Timestamp('2025-07-01 00:00'), pd.Timestamp('2025-07-10 00:00')
CAMP = (pd.Timestamp('2025-07-08 06:00'), pd.Timestamp('2025-07-09 20:00'))
STATIONS = {'AE': (12.447, 37.890), 'Mulino': (12.482, 37.868)}
ICON = {'ICON-EU': 'icon_eu', 'ICON-2I': 'italia_meteo_arpae_icon_2i'}
SOURCES = ['ERA5', 'ICON-EU', 'ICON-2I']
COLORS = {'obs': 'k', 'ERA5': '#1f77b4', 'ICON-EU': '#d62728', 'ICON-2I': '#2ca02c'}
CALM = 2.0      # m/s, below which direction is left out of the direction metrics


def uv(speed, dir_from):
    r = np.radians(dir_from)
    return -speed * np.sin(r), -speed * np.cos(r)


def frame(u, v):
    df = pd.DataFrame({'u': u, 'v': v})
    df['speed'] = np.hypot(df.u, df.v)
    df['dir_from'] = np.degrees(np.arctan2(-df.u, -df.v)) % 360
    return df


def station(name):
    s = pd.read_csv(PROC / f'wind_{name}_10min_UTC.csv', index_col=0, parse_dates=True)
    s = s.loc[T0 - pd.Timedelta('30min'):T1 + pd.Timedelta('30min')]
    u, v = uv(s.speed_10m, s.dir_deg)
    # hourly vector mean centred on the hour, as the model outputs are instantaneous
    h = pd.DataFrame({'u': u, 'v': v}).resample('1h', offset='30min').mean()
    h.index = h.index + pd.Timedelta('30min')
    h = h.loc[T0:T1]
    return frame(h.u, h.v)


def era5(lon, lat):
    u = xr.open_dataset(E5 / 'wind_era5raw_u10n_20250701to20250710.nc').u10n
    v = xr.open_dataset(E5 / 'wind_era5raw_v10n_20250701to20250710.nc').v10n
    f = lambda a: a.sel(time=slice(T0, T1)).interp(longitude=lon, latitude=lat).to_pandas()
    return frame(f(u), f(v))


def icon(model, name, lon, lat):
    RAW.mkdir(parents=True, exist_ok=True)
    cache = RAW / f'{model}_{name}_20250701_20250710.json'
    if not cache.exists():
        url = ('https://historical-forecast-api.open-meteo.com/v1/forecast'
               f'?latitude={lat}&longitude={lon}&start_date={T0:%Y-%m-%d}&end_date={T1:%Y-%m-%d}'
               '&hourly=wind_speed_10m,wind_direction_10m&wind_speed_unit=ms'
               f'&cell_selection=nearest&models={model}')
        with urllib.request.urlopen(url, timeout=120) as r:
            cache.write_bytes(r.read())
    d = json.loads(cache.read_text())
    h = d['hourly']
    t = pd.to_datetime(h['time'])
    u, v = uv(np.array(h['wind_speed_10m'], float), np.array(h['wind_direction_10m'], float))
    df = frame(pd.Series(u, t), pd.Series(v, t)).loc[T0:T1]
    df.attrs['cell'] = (d['longitude'], d['latitude'])
    return df


def metrics(obs, mod):
    j = obs.join(mod, lsuffix='_o', rsuffix='_m', how='inner').dropna()
    ds = j.speed_m - j.speed_o
    w = (j.speed_o > CALM) & (j.speed_m > CALM)
    dd = ((j.dir_from_m - j.dir_from_o + 180) % 360 - 180)[w]
    wo, wm = j.u_o + 1j * j.v_o, j.u_m + 1j * j.v_m
    # complex (vector) correlation: magnitude and the mean veering of the model
    c = np.sum(np.conj(wo - wo.mean()) * (wm - wm.mean())) / np.sqrt(
        np.sum(abs(wo - wo.mean()) ** 2) * np.sum(abs(wm - wm.mean()) ** 2))
    return {'n': len(j), 'obs_mean_speed': j.speed_o.mean(), 'mod_mean_speed': j.speed_m.mean(),
            'speed_bias': ds.mean(), 'speed_rmse': np.sqrt((ds ** 2).mean()),
            'speed_r': np.corrcoef(j.speed_o, j.speed_m)[0, 1],
            'dir_bias_deg': dd.mean(), 'dir_mae_deg': dd.abs().mean(), 'n_dir': int(w.sum()),
            'vec_corr': abs(c), 'vec_veer_deg': -np.degrees(np.angle(c)),
            'vec_rmse': np.sqrt(np.mean(abs(wm - wo) ** 2))}


def main():
    data, rows = {}, []
    for st, (lon, lat) in STATIONS.items():
        data[st] = {'obs': station(st), 'ERA5': era5(lon, lat)}
        for lab, m in ICON.items():
            data[st][lab] = icon(m, st, lon, lat)
            print(f'{st} {lab}: cell {data[st][lab].attrs["cell"]}')
        for win, (a, b) in {'1-10 Jul': (T0, T1), 'campaign 8-9 Jul': CAMP}.items():
            for src in SOURCES:
                m = metrics(data[st]['obs'].loc[a:b], data[st][src].loc[a:b])
                rows.append({'station': st, 'window': win, 'source': src, **m})
    tab = pd.DataFrame(rows)
    out = PROC / 'wind_icon_era5_metrics_jul2025.csv'
    tab.round(3).to_csv(out, index=False)
    cols = ['station', 'window', 'source', 'n', 'obs_mean_speed', 'mod_mean_speed', 'speed_bias',
            'speed_rmse', 'speed_r', 'dir_bias_deg', 'dir_mae_deg', 'vec_corr', 'vec_veer_deg',
            'vec_rmse']
    with pd.option_context('display.width', 250, 'display.max_columns', 30):
        print(tab[cols].round(2).to_string(index=False))

    for key, ylab, fn in (('speed', 'speed (m/s)', 'speed'),
                          ('dir_from', 'direction from (deg)', 'direction')):
        fig, axs = plt.subplots(2, 1, figsize=(13, 7), sharex=True)
        for ax, st in zip(axs, STATIONS):
            for src in ['obs'] + SOURCES:
                s = data[st][src][key]
                if key == 'dir_from':
                    s = s.where(data[st][src].speed > CALM)
                ax.plot(s.index, s.values, '.' if key == 'dir_from' else '-',
                        color=COLORS[src], ms=3, lw=1.6 if src == 'obs' else 1.1,
                        label='station' if src == 'obs' else src)
            ax.axvspan(*CAMP, color='0.9', zorder=0)
            ax.set_ylabel(ylab)
            ax.set_title(st, loc='left')
            if key == 'dir_from':
                ax.set_ylim(0, 360)
                ax.set_yticks(range(0, 361, 90))
        axs[0].legend(ncol=4, fontsize=8, loc='upper right')
        axs[-1].xaxis.set_major_formatter(mdates.DateFormatter('%d %b'))
        fig.suptitle(f'10 m wind, stations against ERA5, ICON-EU and ICON-2I, July 2025 '
                     f'(grey: drifter campaign{"; direction only above 2 m/s" if key == "dir_from" else ""})')
        fig.tight_layout()
        fig.savefig(FIG / f'wind_icon_era5_{fn}_jul2025.png', dpi=150)
        plt.close(fig)
    print(f'metrics in {out}')


if __name__ == '__main__':
    main()
