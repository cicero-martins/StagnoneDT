"""
Water level at Altavilla Est under the two boundary configurations of the
daily forecast cycles, against the station record of 26 November to
6 December 2026 (C. Nasello, extract_insitu_2026-11.py).

  pavBnd 101330  operational cycles forecast/<D>, of 27 Nov to 9 Dec 2026
  pavBnd 0       test chain forecast/pav0_<D>, cycles of 28 and 30 Nov and
                 2, 4 and 6 Dec, each restarted at D-2 from the previous one,
                 the first from the operational cycle of 27 Nov at 26 Nov

The two configurations share mesh, forcing files and restart at 26 Nov, and
differ only in pavBnd. Analysis series: days [D-1, D) of every operational
cycle, days [D-2, D) of every test cycle; both are forced by the analysis.
Lead series: days [D, D+1) and [D+1, D+2) of the five test cycles and of the
operational cycles of the same date D.

Every series is an anomaly about its mean over the instants common to all
series, since gauge and model have no common datum. Components:
  full       10 min level (gauge: 10 min running mean of the 1 min record)
  subtidal   25 h running mean
  residual   full minus subtidal (tide and seiche band)
Offshore, the model at ObservationPoint01 (bed -343 m) is compared with the
Pantelleria-Scauri gauge (JRC TAD 660) in the subtidal band.

    python scripts/compare_forecast_pavbnd_ae_2026-11.py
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
AE = ROOT / 'data' / 'processed' / 'insitu_2026-11' / 'AE_wl_UTC.csv'
PANT = ROOT / 'data' / 'raw' / 'insitu' / 'tad_2026-11' / 'tad660_20261120_20261209.csv'
OUT = ROOT / 'outputs' / 'forecast_validation_ae_2026-11'
HIS = 'Stagnone_dxy01_15m_0000_his.nc'
CFG = {'pavBnd 101330': '', 'pavBnd 0': 'pav0_'}


def his_station(fp, station):
    ds = xr.open_dataset(fp)
    names = [s.decode().strip() if isinstance(s, bytes) else str(s).strip()
             for s in ds.station_name.values]
    s = pd.Series(ds.waterlevel.isel(station=names.index(station)).values,
                  index=pd.to_datetime(ds.time.values))
    ds.close()
    return s


def days(prefix, d, a, b, station):
    """Days [D+a, D+b) of the cycle <prefix><D>, or None."""
    fp = FC / f'{prefix}{d:%Y%m%d}' / 'his' / HIS
    if not fp.exists():
        return None
    return his_station(fp, station).loc[d + pd.Timedelta(days=a):
                                        d + pd.Timedelta(days=b) - pd.Timedelta('1s')]


def pav0_dates():
    return [pd.Timestamp(p.name[5:]) for p in sorted(FC.glob('pav0_2026????'))]


def analysis(station):
    op = [days('', pd.Timestamp(p.name), -1, 0, station) for p in sorted(FC.glob('2026????'))]
    p0 = [days('pav0_', d, -2, 0, station) for d in pav0_dates()]
    return {'pavBnd 101330': pd.concat([s for s in op if s is not None]).sort_index(),
            'pavBnd 0': pd.concat([s for s in p0 if s is not None]).sort_index()}


def lead(n, station='AltaVilaEst'):
    out = {}
    for k, pre in CFG.items():
        out[k] = pd.concat([days(pre, d, n - 1, n, station) for d in pav0_dates()]).sort_index()
    return out


def read_tad(fp):
    d = pd.read_csv(fp)
    t = pd.to_datetime(d.iloc[:, 0], format='%d %b %Y %H:%M:%S')
    s = pd.Series(d.iloc[:, 1].values, index=t).sort_index()
    return s[s > -0.99]


def lowpass(s):
    return s.rolling('25h', center=True, min_periods=120).mean()


def metrics(df, gauge='gauge'):
    df = df.dropna()
    df = df - df.mean()
    rows = []
    for c in df.columns.drop(gauge):
        e = df[c] - df[gauge]
        rows.append({'series': c, 'n_days': round(len(df) / 144, 2),
                     'rmse_cm': 100 * np.sqrt((e**2).mean()),
                     'r': df[c].corr(df[gauge]),
                     'std_cm': 100 * df[c].std(), 'std_gauge_cm': 100 * df[gauge].std(),
                     'max_abs_err_cm': 100 * e.abs().max()})
    return rows


def main():
    gauge = (pd.read_csv(AE, index_col='time', parse_dates=True).h_m
             .rolling('10min', center=True).mean())
    an = analysis('AltaVilaEst')
    full = pd.DataFrame({'gauge': gauge, **an}).dropna()
    full = full.reindex(pd.date_range(full.index[0], full.index[-1], freq='10min'))
    sub = full.apply(lowpass)
    res = full - sub

    rows = []
    for comp, df in (('full', full), ('subtidal', sub), ('residual', res)):
        rows += [{'set': 'analysis', 'component': comp, **r} for r in metrics(df)]
    for n in (1, 2):
        ld = pd.DataFrame({'gauge': gauge, **lead(n)}).dropna()
        rows += [{'set': f'lead {n}', 'component': 'full', **r} for r in metrics(ld)]

    off = analysis('ObservationPoint01')
    pant = read_tad(PANT).resample('10min').mean().interpolate(limit=6)
    offd = pd.DataFrame({'gauge': pant, **off}).loc[full.index[0]:full.index[-1]]
    offs = offd.apply(lowpass)
    rows += [{'set': 'offshore vs Pantelleria', 'component': 'subtidal', **r}
             for r in metrics(offs)]

    t = pd.DataFrame(rows)
    pd.set_option('display.width', 200)
    print(f'window {full.dropna().index[0]} to {full.dropna().index[-1]}')
    print(t.round(3).to_string(index=False))
    t.to_csv(OUT / 'pavbnd_comparison.csv', float_format='%.3f', index=False,
             lineterminator='\n')

    # figure: full anomaly and subtidal anomaly, both configurations and gauge
    fa = full.dropna()
    fa = fa - fa.mean()
    sa = sub.dropna()
    sa = sa - sa.mean()
    style = {'gauge': dict(color='k', lw=1.2), 'pavBnd 101330': dict(color='C0', lw=1),
             'pavBnd 0': dict(color='C3', lw=1)}
    label = {'gauge': 'gauge, Altavilla Est', 'pavBnd 101330': 'model, pavBnd = 101330 Pa',
             'pavBnd 0': 'model, pavBnd = 0'}
    fig, ax = plt.subplots(2, 1, figsize=(12, 7), sharex=True)
    for k in fa:
        ax[0].plot(fa.index, 100 * fa[k], label=label[k], **style[k])
        ax[1].plot(sa.index, 100 * sa[k], label=label[k], **style[k])
    ax[0].set_ylabel('water level anomaly (cm)')
    ax[1].set_ylabel('25 h running mean (cm)')
    for a in ax:
        a.axhline(0, color='0.7', lw=0.8)
        a.legend(fontsize=9, ncol=3)
    ax[0].set_title('Altavilla Est, analysis days of the forecast cycles, '
                    '26 Nov to 5 Dec 2026 (UTC)')
    fig.tight_layout()
    fig.savefig(OUT / 'pavbnd_comparison_ae.png', dpi=130)
    print(f'figure in {OUT}')


if __name__ == '__main__':
    main()
