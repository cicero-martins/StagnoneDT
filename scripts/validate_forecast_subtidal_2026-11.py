"""
Subtidal water level of the daily forecast cycles, 26 November to 6 December
2026: the CMEMS boundary, the model at Altavilla Est, the Altavilla Est gauge
and the Pantelleria-Scauri gauge.

The Marettimo gauge (JRC TAD 658) returns only its fill value of -1.000 in
2026 and has no record in this window. The nearest JRC gauge with a record is
Pantelleria-Scauri (TAD 660, about 110 km SW of the lagoon), downloaded to
data/raw/insitu/tad_2026-11/ (Pantelleria-Mole, TAD 659, reads about -3.3 m
with a standard deviation of 0.35 m and is discarded). Subtidal sea level in
the Strait of Sicily is coherent over that distance, so Pantelleria tests the
subtidal signal of the CMEMS zos imposed at the boundary.

Series, all as the last analysis day of each cycle [D-1, D) concatenated
over consecutive cycles, except the gauges:
  boundary   waterlevelbnd of the cycle, mean over the 49 boundary nodes
  model AE   waterlevel at the station AltaVilaEst of the his.nc
Subtidal means a 25 h running mean. Every series is drawn as an anomaly
about its mean over the common window, since the four have no datum in
common.

    python scripts/validate_forecast_subtidal_2026-11.py
"""
from pathlib import Path
import re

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
T0, T1 = pd.Timestamp('2026-11-26'), pd.Timestamp('2026-12-06 15:00')
BC = 'waterlevelbnd_CMEMS_Stagnone_dxy01_15m.bc'
PAV_BND, RHO = 101330.0, 1023.0  # pavBnd and rhomean of the cycle MDUs


def read_bc_mean(fp):
    """Mean over the boundary nodes of a HYDROLIB-written timeseries .bc."""
    txt = fp.read_text()
    ref = pd.Timestamp(re.search(r'minutes since (\S+ \S+)', txt).group(1))
    series = []
    for block in txt.split('[Forcing]')[1:]:
        rows = [ln.split() for ln in block.splitlines()
                if re.match(r'^\s*-?\d', ln) and len(ln.split()) == 2]
        a = np.array(rows, dtype=float)
        series.append(pd.Series(a[:, 1], index=ref + pd.to_timedelta(a[:, 0], 'min')))
    return pd.concat(series, axis=1).mean(axis=1)


def his_station(fp, station, var='waterlevel'):
    ds = xr.open_dataset(fp)
    names = [s.decode().strip() if isinstance(s, bytes) else str(s).strip()
             for s in ds.station_name.values]
    s = pd.Series(ds[var].isel(station=names.index(station)).values,
                  index=pd.to_datetime(ds.time.values))
    ds.close()
    return s


def analysis_days():
    """Boundary mean, model level at Altavilla Est and at the offshore point
    ObservationPoint01 (bed -343 m), and air pressure at Altavilla Est."""
    out = {'bnd': [], 'mod': [], 'off': [], 'patm': []}
    for d in sorted(p.name for p in FC.glob('2026????')):
        day = pd.Timestamp(d)
        a, b = day - pd.Timedelta('1D'), day - pd.Timedelta('1s')
        fb = FC / d / 'forcing' / BC
        fh = FC / d / 'his' / 'Stagnone_dxy01_15m_0000_his.nc'
        if fb.exists() and fh.exists():
            out['bnd'].append(read_bc_mean(fb).loc[a:b])
            out['mod'].append(his_station(fh, 'AltaVilaEst').loc[a:b])
            out['off'].append(his_station(fh, 'ObservationPoint01').loc[a:b])
            out['patm'].append(his_station(fh, 'AltaVilaEst', 'patm').loc[a:b])
    return {k: pd.concat(v).sort_index() for k, v in out.items()}


def pav0_days():
    """Test chain with pavBnd = 0 (forecast/pav0_<D>, PAVBND=0 in
    forecast_cycle_simit.sh): cycles of 28 and 30 Nov and 2, 4 and 6 Dec, each
    restarted from the previous one at D-2, the first from the operational
    cycle of 27 Nov at 26 Nov. Days [D-2, D) of each cycle tile the window."""
    out = {'mod': [], 'off': []}
    for p in sorted(FC.glob('pav0_2026????')):
        day = pd.Timestamp(p.name[5:])
        a, b = day - pd.Timedelta('2D'), day - pd.Timedelta('1s')
        fh = p / 'his' / 'Stagnone_dxy01_15m_0000_his.nc'
        if fh.exists():
            out['mod'].append(his_station(fh, 'AltaVilaEst').loc[a:b])
            out['off'].append(his_station(fh, 'ObservationPoint01').loc[a:b])
    if not out['mod']:
        return None
    return {k: pd.concat(v).sort_index() for k, v in out.items()}


def read_tad(fp):
    d = pd.read_csv(fp)
    t = pd.to_datetime(d.iloc[:, 0], format='%d %b %Y %H:%M:%S')
    s = pd.Series(d.iloc[:, 1].values, index=t).sort_index()
    return s[s > -0.99]


def lowpass(s):
    s = s.resample('10min').mean().interpolate(limit=6)
    return s.rolling('25h', center=True, min_periods=120).mean()


def ib_test(s, p0=None):
    """pavBnd = 101330 Pa in the cycle MDUs makes FM add the inverse barometer
    (pavBnd - patm) / (rho g) to the prescribed level. If the CMEMS zos already
    carries the pressure response, the boundary counts it twice. The gauges
    decide between zos alone and zos plus the correction."""
    ib = (PAV_BND - s['patm']) / (RHO * 9.81)
    src = {'zos': s['bnd'], 'ib': ib, 'model offshore': s['off'], 'model AE': s['mod'],
           'gauge AE': pd.read_csv(AE, index_col='time', parse_dates=True).h_m,
           'gauge Pantelleria': read_tad(PANT)}
    series = ['zos', 'zos + ib', 'model offshore', 'model AE']
    if p0 is not None:
        src.update({'model offshore, pavBnd 0': p0['off'], 'model AE, pavBnd 0': p0['mod']})
        series += ['model offshore, pavBnd 0', 'model AE, pavBnd 0']
    lp = pd.DataFrame({k: lowpass(v) for k, v in src.items()}).loc[T0:T1].dropna()
    lp = lp - lp.mean()
    lp['zos + ib'] = lp['zos'] + lp['ib']
    rms = lambda x: 100 * np.sqrt((x**2).mean())  # noqa: E731
    print(f"model offshore against zos + ib: RMS difference "
          f"{rms(lp['model offshore'] - lp['zos + ib']):.2f} cm")
    if p0 is not None:
        print(f"model offshore with pavBnd 0 against zos: RMS difference "
              f"{rms(lp['model offshore, pavBnd 0'] - lp['zos']):.2f} cm")
    print(f"correlation of zos and ib: {lp['zos'].corr(lp['ib']):.2f}")
    print('subtidal standard deviation (cm)')
    print((100 * lp.std()).round(2).to_string())
    rows = []
    for gauge in ('gauge Pantelleria', 'gauge AE'):
        a, b = np.linalg.lstsq(lp[['zos', 'ib']].values, lp[gauge].values, rcond=None)[0]
        for c in series:
            rows.append({'gauge': gauge, 'series': c,
                         'rmse_cm': rms(lp[gauge] - lp[c]), 'r': lp[gauge].corr(lp[c]),
                         'fit_a_zos': a, 'fit_b_ib': b})
    t = pd.DataFrame(rows)
    print(t.round(2).to_string(index=False))
    t.to_csv(OUT / 'subtidal_ib_test.csv', float_format='%.3f', index=False,
             lineterminator='\n')


def main():
    s = analysis_days()
    p0 = pav0_days()
    ib_test(s, p0)
    ser = {
        'boundary (CMEMS zos)': s['bnd'],
        'model, Altavilla Est': s['mod'],
        **({'model, Altavilla Est, pavBnd 0': p0['mod']} if p0 else {}),
        'gauge, Altavilla Est': pd.read_csv(AE, index_col='time', parse_dates=True).h_m,
        'gauge, Pantelleria-Scauri': read_tad(PANT),
    }
    lp = pd.DataFrame({k: lowpass(v) for k, v in ser.items()}).loc[T0:T1].dropna()
    lp = lp - lp.mean()
    daily = 100 * lp.resample('1D').mean()
    print('subtidal anomaly, daily means (cm)')
    print(daily.round(1).to_string())
    stats = pd.DataFrame({
        'range_cm': 100 * (lp.max() - lp.min()),
        'std_cm': 100 * lp.std(),
        'slope_cm_per_day': [100 * np.polyfit((lp.index - lp.index[0]).total_seconds() / 86400,
                                              lp[c].values, 1)[0] for c in lp],
    })
    stats['r_vs_pantelleria'] = lp.corr()['gauge, Pantelleria-Scauri']
    print(stats.round(2).to_string())
    stats.to_csv(OUT / 'subtidal_stats.csv', float_format='%.3f', lineterminator='\n')

    fig, ax = plt.subplots(figsize=(12, 4.5))
    colours = {'boundary (CMEMS zos)': 'C2', 'model, Altavilla Est': 'C0',
               'model, Altavilla Est, pavBnd 0': 'C4', 'gauge, Altavilla Est': 'k',
               'gauge, Pantelleria-Scauri': 'C1'}
    for k in lp:
        ax.plot(lp.index, 100 * lp[k], color=colours[k], lw=1.6, label=k,
                ls='--' if 'pavBnd 0' in k else '-')
    ax.axhline(0, color='0.7', lw=0.8)
    ax.set_ylabel('subtidal anomaly (cm)')
    ax.set_title('25 h running mean of water level, analysis day of each cycle, '
                 '26 Nov to 6 Dec 2026 (UTC)')
    ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / 'subtidal_boundary_ae_pantelleria.png', dpi=130)
    print(f'figure in {OUT}')


if __name__ == '__main__':
    main()
