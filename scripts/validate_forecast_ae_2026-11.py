"""
Water level and wind of the daily forecast cycles at Altavilla Est, against
the station record of 25 November to 6 December 2026 (C. Nasello,
extract_insitu_2026-11.py).

Model series come from the station AltaVilaEst of the his.nc of each cycle,
copied from simit to data/forecast/<cycle>/his/. A cycle of date D runs
D-2 to D+2; its days are classed by lead with respect to D 00:00 UTC:
  analysis  [D-1, D)   last day forced by the analysis
  lead 1    [D, D+1)   first forecast day
  lead 2    [D+1, D+2) second forecast day
Concatenating one class over consecutive cycles gives a continuous series.

Water level: the gauge has no datum in common with the model, so both series
are compared as anomalies about their means over the common window, and the
skill is the RMSE of the anomalies, the correlation and the ratio of standard
deviations. The gauge (1 min) is averaged to the 10 min output of the model.

Wind: the gauge is 3 m above ground, the forcing (windx, windy at the
station) is the 10 m wind of IFS open data, or of ICON-2I from the cycle of
8 December. Speeds are compared as a ratio without height correction, the
direction by the circular mean difference, weighted to records above 2 m/s.

    python scripts/validate_forecast_ae_2026-11.py
"""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr

ROOT = Path(__file__).resolve().parents[1]
FC = ROOT / 'data' / 'forecast'
OBS = ROOT / 'data' / 'processed' / 'insitu_2026-11'
OUT = ROOT / 'outputs' / 'forecast_validation_ae_2026-11'
STATION = 'AltaVilaEst'
LEADS = {'analysis': -1, 'lead 1': 0, 'lead 2': 1}


def station_series(cycle):
    fp = FC / cycle / 'his' / 'Stagnone_dxy01_15m_0000_his.nc'
    ds = xr.open_dataset(fp)
    names = [s.decode().strip() if isinstance(s, bytes) else str(s).strip()
             for s in ds.station_name.values]
    i = names.index(STATION)
    df = pd.DataFrame({
        'wl': ds.waterlevel.isel(station=i).values,
        'u': ds.windx.isel(station=i).values,
        'v': ds.windy.isel(station=i).values,
    }, index=pd.to_datetime(ds.time.values))
    ds.close()
    return df


def lead_series():
    cycles = sorted(p.parent.parent.name for p in FC.glob('2026????/his/*_his.nc'))
    out = {k: [] for k in LEADS}
    for c in cycles:
        d = pd.Timestamp(c)
        df = station_series(c)
        for k, off in LEADS.items():
            t0 = d + pd.Timedelta(days=off)
            out[k].append(df.loc[t0:t0 + pd.Timedelta('1D') - pd.Timedelta('1s')])
    return {k: pd.concat(v).sort_index() for k, v in out.items()}


def wl_metrics(mod, obs):
    j = pd.concat([mod, obs], axis=1, keys=['m', 'o']).dropna()
    a = j - j.mean()
    return {'n_days': round(len(j) / 144, 1),
            'rmse_anom_cm': 100 * np.sqrt(((a.m - a.o)**2).mean()),
            'r': a.m.corr(a.o),
            'std_ratio': a.m.std() / a.o.std(),
            'std_obs_cm': 100 * a.o.std()}


def wind_metrics(mod, obs):
    j = pd.concat([mod, obs], axis=1, keys=['m', 'o']).dropna()
    sm = np.hypot(j.m.u, j.m.v)
    so = np.hypot(j.o.u10, j.o.v10)
    ok = (sm > 2) & (so > 2)
    dm = np.arctan2(j.m.u, j.m.v)
    do = np.arctan2(j.o.u10, j.o.v10)
    dd = np.angle(np.mean(np.exp(1j * (dm - do)[ok])), deg=True)
    abs_dd = np.degrees(np.abs(np.angle(np.exp(1j * (dm - do)[ok])))).mean()
    return {'n_days': round(len(j) / 144, 1),
            'speed_obs': so.mean(), 'speed_mod': sm.mean(),
            'ratio_mod_obs': sm.mean() / so.mean(),
            'r_speed': sm.corr(so),
            'r_u': j.m.u.corr(j.o.u10), 'r_v': j.m.v.corr(j.o.v10),
            'dir_mean_diff_deg': dd, 'dir_mean_absdiff_deg': abs_dd}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    # 10 min running mean centred on each minute, read at the model instants
    wl_obs =(pd.read_csv(OBS / 'AE_wl_UTC.csv', index_col='time', parse_dates=True)
              .h_m.rolling('10min', center=True).mean())
    wind_obs = pd.read_csv(OBS / 'AE_wind_UTC.csv', index_col='time', parse_dates=True)

    leads = lead_series()
    rows_wl, rows_w = [], []
    for k, df in leads.items():
        rows_wl.append({'class': k, **wl_metrics(df.wl, wl_obs)})
        rows_w.append({'class': k, **wind_metrics(df[['u', 'v']], wind_obs)})
    twl = pd.DataFrame(rows_wl).set_index('class')
    tw = pd.DataFrame(rows_w).set_index('class')
    twl.to_csv(OUT / 'wl_metrics.csv', float_format='%.3f', lineterminator='\n')
    tw.to_csv(OUT / 'wind_metrics.csv', float_format='%.3f', lineterminator='\n')
    pd.set_option('display.width', 200)
    print(twl.round(3).to_string())
    print(tw.round(3).to_string())

    # figure: anomalies of water level, wind speed and direction
    T0, T1 = wind_obs.index.min(), wind_obs.index.max()
    fig, ax = plt.subplots(3, 1, figsize=(13, 9), sharex=True)
    o = wl_obs.loc[T0:T1]
    ref = leads['analysis'].wl.loc[T0:T1]
    common = pd.concat([ref, o], axis=1).dropna().index
    ax[0].plot(o.index, 100 * (o - o.loc[common].mean()), 'k', lw=1, label='gauge')
    sp_o = wind_obs.speed.loc[T0:T1]
    ax[1].plot(sp_o.index, sp_o, 'k', lw=1, label='gauge (3 m)')
    dir_o = (np.degrees(np.arctan2(-wind_obs.u10, -wind_obs.v10)) % 360).loc[T0:T1]
    ax[2].plot(dir_o.index, dir_o, 'k.', ms=1.5, label='gauge')
    for (k, df), c in zip(leads.items(), ['C0', 'C1', 'C3']):
        m = df.loc[T0:T1]
        ax[0].plot(m.index, 100 * (m.wl - m.wl.loc[m.index.intersection(common)].mean()),
                   c, lw=1, label=f'model, {k}')
        ax[1].plot(m.index, np.hypot(m.u, m.v), c, lw=1, label=f'forcing 10 m, {k}')
        ax[2].plot(m.index, np.degrees(np.arctan2(-m.u, -m.v)) % 360, '.', color=c, ms=1.5)
    ax[0].set_ylabel('water level anomaly (cm)')
    ax[1].set_ylabel('wind speed (m/s)')
    ax[2].set_ylabel('wind from (deg)')
    ax[2].set_ylim(0, 360)
    ax[2].set_yticks([0, 90, 180, 270, 360])
    for a in ax[:2]:
        a.legend(fontsize=8, ncol=4)
    ax[0].set_title('Altavilla Est, daily forecast cycles against the station, '
                    '25 Nov to 6 Dec 2026 (UTC)')
    fig.tight_layout()
    fig.savefig(OUT / 'ae_wl_wind_by_lead.png', dpi=130)
    print(f'figure in {OUT}')


if __name__ == '__main__':
    main()
