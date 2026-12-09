"""
Summary figures of the pavBnd comparison at Altavilla Est, 26 November to
5 December 2026, for docs/forecast_validation_altavilla_2026-11.md.

  pavbnd_fig1_series.png      level anomaly and 25 h mean, gauge and both runs
  pavbnd_fig2_mechanism.png   subtidal model error against the inverse barometer
  pavbnd_fig3_rmse.png        RMSE by component and forecast day

Series and metrics come from compare_forecast_pavbnd_ae_2026-11.py.

    python scripts/plot_forecast_pavbnd_summary_2026-11.py
"""
import importlib.util
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('cmp', HERE / 'compare_forecast_pavbnd_ae_2026-11.py')
cmp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cmp)

OUT = cmp.OUT
PAV_BND, RHO, G = 101330.0, 1023.0, 9.81
COL = {'gauge': '#1a1a1a', 'pavBnd 101330': '#f47230', 'pavBnd 0': '#257de0'}
LAB = {'gauge': 'gauge', 'pavBnd 101330': 'model, pavBnd = 101330 Pa (before)',
       'pavBnd 0': 'model, pavBnd = 0 (after)'}
plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.edgecolor': '0.6', 'xtick.color': '0.3', 'ytick.color': '0.3',
                     'axes.labelcolor': '0.2'})


def patm_ae():
    out = []
    for p in sorted(cmp.FC.glob('2026????')):
        fp = p / 'his' / cmp.HIS
        if not fp.exists():
            continue
        d = pd.Timestamp(p.name)
        ds = xr.open_dataset(fp)
        names = [s.decode().strip() if isinstance(s, bytes) else str(s).strip()
                 for s in ds.station_name.values]
        s = pd.Series(ds.patm.isel(station=names.index('AltaVilaEst')).values,
                      index=pd.to_datetime(ds.time.values))
        ds.close()
        out.append(s.loc[d - pd.Timedelta('1D'):d - pd.Timedelta('1s')])
    return pd.concat(out).sort_index()


def series():
    gauge = (pd.read_csv(cmp.AE, index_col='time', parse_dates=True).h_m
             .rolling('10min', center=True).mean())
    full = pd.DataFrame({'gauge': gauge, **cmp.analysis('AltaVilaEst')}).dropna()
    full = full.reindex(pd.date_range(full.index[0], full.index[-1], freq='10min'))
    return full


def fig_series(full):
    sub = full.apply(cmp.lowpass)
    fa = 100 * (full.dropna() - full.dropna().mean())
    sa = 100 * (sub.dropna() - sub.dropna().mean())
    fig, ax = plt.subplots(2, 1, figsize=(11, 6.2), sharex=True,
                           gridspec_kw={'height_ratios': [1.3, 1]})
    for k in ('pavBnd 101330', 'pavBnd 0', 'gauge'):
        lw = 1.6 if k == 'gauge' else 2
        ax[0].plot(fa.index, fa[k], color=COL[k], lw=lw, label=LAB[k])
        ax[1].plot(sa.index, sa[k], color=COL[k], lw=lw)
    ax[0].set_ylabel('level anomaly (cm)')
    ax[1].set_ylabel('25 h mean (cm)')
    ax[0].legend(frameon=False, ncol=3, loc='upper right', fontsize=9)
    for a in ax:
        a.axhline(0, color='0.85', lw=0.8, zorder=0)
        a.grid(axis='y', color='0.93')
    ax[1].xaxis.set_major_formatter(matplotlib.dates.DateFormatter('%d %b'))
    fig.tight_layout()
    fig.savefig(OUT / 'pavbnd_fig1_series.png', dpi=140)


def fig_mechanism(full):
    sub = full.apply(cmp.lowpass)
    ib = cmp.lowpass(((PAV_BND - patm_ae()) / (RHO * G)).reindex(full.index).interpolate())
    df = pd.concat([sub, ib.rename('ib')], axis=1).dropna()
    df = 100 * (df - df.mean())
    fig, ax = plt.subplots(figsize=(6.4, 5))
    x = np.array([df.ib.min(), df.ib.max()])
    for k in ('pavBnd 101330', 'pavBnd 0'):
        err = df[k] - df.gauge
        b, a = np.polyfit(df.ib, err, 1)
        ax.scatter(df.ib[::6], err[::6], s=14, color=COL[k], alpha=0.55, lw=0)
        ax.plot(x, a + b * x, color=COL[k], lw=2,
                label=f"{LAB[k]}, slope {b:.2f}")
    ax.plot(x, x, color='0.5', lw=1, ls='--')
    ax.annotate('slope 1 = correction\ncounted twice', (x[1], x[1]), ha='left',
                va='top', fontsize=8.5, color='0.35', xytext=(-62, -14),
                textcoords='offset points')
    ax.axhline(0, color='0.85', lw=0.8, zorder=0)
    ax.set_xlabel('inverse barometer added by pavBnd, 25 h mean (cm)')
    ax.set_ylabel('model minus gauge, 25 h mean (cm)')
    ax.legend(frameon=False, fontsize=8.5, loc='upper left')
    ax.grid(color='0.93')
    fig.tight_layout()
    fig.savefig(OUT / 'pavbnd_fig2_mechanism.png', dpi=140)
    print('mechanism slopes:', {k: round(np.polyfit(df.ib, df[k] - df.gauge, 1)[0], 2)
                                for k in ('pavBnd 101330', 'pavBnd 0')})


def fig_rmse():
    t = pd.read_csv(OUT / 'pavbnd_comparison.csv')
    t = t[t['set'] != 'offshore vs Pantelleria']
    names = {('analysis', 'full'): 'full level',
             ('analysis', 'subtidal'): 'subtidal (25 h mean)',
             ('analysis', 'residual'): 'tide and seiche band',
             ('lead 1', 'full'): 'forecast day 1',
             ('lead 2', 'full'): 'forecast day 2'}
    rows = list(names)
    y = np.arange(len(rows))[::-1]
    h = 0.36
    fig, ax = plt.subplots(figsize=(7.4, 3.9))
    for j, k in enumerate(('pavBnd 101330', 'pavBnd 0')):
        v = [t[(t['set'] == s) & (t.component == c) & (t.series == k)].rmse_cm.iloc[0]
             for s, c in rows]
        yy = y + (h / 2 + 0.02) * (1 if j == 0 else -1)
        ax.barh(yy, v, height=h, color=COL[k], label=LAB[k])
        for yi, vi in zip(yy, v):
            ax.text(vi + 0.12, yi, f'{vi:.1f}', va='center', fontsize=9, color='0.2')
    ax.set_yticks(y, [names[r] for r in rows])
    ax.set_xlabel('RMSE against the gauge (cm)')
    ax.axhline(1.5, color='0.8', lw=0.8)
    ax.text(ax.get_xlim()[1], 1.55, 'analysis days', ha='right', va='bottom',
            fontsize=8, color='0.45')
    ax.legend(frameon=False, fontsize=8.5, loc='lower center', ncol=2,
              bbox_to_anchor=(0.45, 1.0))
    ax.spines['left'].set_visible(False)
    ax.tick_params(axis='y', length=0)
    fig.tight_layout()
    fig.savefig(OUT / 'pavbnd_fig3_rmse.png', dpi=140)


def main():
    full = series()
    fig_series(full)
    fig_mechanism(full)
    fig_rmse()
    print(f'figures in {OUT}')


if __name__ == '__main__':
    main()
