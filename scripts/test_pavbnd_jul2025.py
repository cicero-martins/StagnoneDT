"""
Inverse barometer test of the July 2025 hindcast boundary (v04AE, 1 to
10 July 2025), without a model run.

The boundary level of v04AE is the CMEMS zos of MEDSEA_ANALYSISFORECAST_PHY_006_013
(waterlevelbnd_CMEMS_Stagnone_dxy01_15m.bc, 15 min, tide included) plus a
constant per-node offset, under pavBnd = 101330 Pa and ERA5 mean sea level
pressure. As in validate_forecast_subtidal_2026-11.py, the subtidal level of
the gauges (Marettimo, JRC TAD 658, and Altavilla Est) is compared with zos
alone and with zos plus the inverse barometer (pavBnd - msl)/(rho g), all as
anomalies about the mean of the common window.

    python scripts/test_pavbnd_jul2025.py
"""
from pathlib import Path
import re

import numpy as np
import pandas as pd
import xarray as xr

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'model' / 'dflowfm_v04AE'
MAR = ROOT / 'data' / 'raw' / 'insitu' / 'marettimo_wl_2025_2026_10min.csv'
AE = ROOT / 'data' / 'raw' / 'insitu' / 'boundaries_AE.csv'
T0, T1 = pd.Timestamp('2025-07-01'), pd.Timestamp('2025-07-10')
PAV_BND, RHO, G = 101330.0, 1023.0, 9.81
AE_LON, AE_LAT = 12.447, 37.890


def read_bc_mean(fp):
    txt = fp.read_text()
    ref = pd.Timestamp(re.search(r'seconds since (\S+ \S+)', txt).group(1))
    series = []
    for block in txt.split('[Forcing]')[1:]:
        rows = [ln.split() for ln in block.splitlines()
                if re.match(r'^\s*-?\d', ln) and len(ln.split()) == 2]
        a = np.array(rows, dtype=float)
        series.append(pd.Series(a[:, 1], index=ref + pd.to_timedelta(a[:, 0], 's')))
    return pd.concat(series, axis=1).mean(axis=1)


def lowpass(s):
    s = s.resample('10min').mean().interpolate(limit=6)
    return s.rolling('25h', center=True, min_periods=120).mean()


def main():
    zos = read_bc_mean(MOD / 'waterlevelbnd_CMEMS_Stagnone_dxy01_15m.bc')
    ds = xr.open_dataset(MOD / 'era5_msl_20250701to20250710_ERA5.nc')
    msl = ds.msl.sel(longitude=AE_LON, latitude=AE_LAT, method='nearest').to_series()
    ds.close()
    ib = (PAV_BND - msl) / (RHO * G)
    mar = pd.read_csv(MAR, index_col=0, parse_dates=True).iloc[:, 0]
    ae = pd.read_csv(AE, encoding='utf-8-sig')
    ae = pd.Series(pd.to_numeric(ae.iloc[:, 1], errors='coerce').values,
                   index=pd.to_datetime(ae.iloc[:, 0], format='mixed', dayfirst=False) - pd.Timedelta('1h'))
    lp = pd.DataFrame({k: lowpass(v.loc[T0 - pd.Timedelta('1D'):T1 + pd.Timedelta('1D')])
                       for k, v in {'zos': zos, 'ib': ib, 'gauge Marettimo': mar,
                                    'gauge AE': ae}.items()}).loc[T0:T1].dropna()
    lp = lp - lp.mean()
    lp['zos + ib'] = lp['zos'] + lp['ib']
    rms = lambda x: 100 * np.sqrt((x**2).mean())  # noqa: E731
    print(f'window {lp.index[0]} to {lp.index[-1]} ({len(lp) / 144:.1f} d)')
    print(f'msl range {msl.loc[T0:T1].min() / 100:.1f} to {msl.loc[T0:T1].max() / 100:.1f} hPa, '
          f'mean {msl.loc[T0:T1].mean() / 100:.1f} hPa')
    print('subtidal standard deviation (cm)')
    print((100 * lp.std()).round(2).to_string())
    for gauge in ('gauge Marettimo', 'gauge AE'):
        a, b = np.linalg.lstsq(lp[['zos', 'ib']].values, lp[gauge].values, rcond=None)[0]
        print(f'{gauge}: fit a_zos {a:.2f}, b_ib {b:.2f}')
        for c in ('zos', 'zos + ib'):
            print(f'  {c:9s} RMSE {rms(lp[gauge] - lp[c]):.2f} cm, r {lp[gauge].corr(lp[c]):.2f}')
    # mean of the inverse barometer over the run: enters the level offset
    print(f'mean inverse barometer over the run: {100 * ib.loc[T0:T1].mean():.2f} cm')


if __name__ == '__main__':
    main()
