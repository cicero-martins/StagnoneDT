"""
Extract the Altavilla Est and Mulino record of 25 November to 6 December 2026
from data/raw/insitu/Livelli Vento nov-dic 2026.xlsx into UTC-indexed CSVs
under data/processed/insitu_2026-11/.

Source: C. Nasello (Universita di Palermo), sent 9 December 2026. Two sheets:
  'Vento nov-dic'      wind at Altavilla Est and Mulino, 10 min, 2 m above ground
  'Livelli AE nov-dic' water level at Altavilla Est, 1 min

Outputs, in the format of extract_insitu_2025-26.py so that readers of
data/processed/insitu_2025-26/ accept them unchanged:
  AE_wl_UTC.csv       h_m (m above sensor zero)
  AE_wind_UTC.csv     u10, v10, speed (m/s)
  Mulino_wind_UTC.csv u10, v10, speed (m/s)

Conventions carried over from the 2025-26 record:
  - 'CET solare' is CET without daylight saving, UTC+1 throughout; -1 h to UTC.
  - 'Vest' and 'Vnord' are the eastward and northward components of the wind
    vector, positive towards east and north.
  - The wind is measured 2 m above ground. The column names u10/v10 follow
    the 2025-26 files and do not imply a 10 m height; a comparison with 10 m
    model wind requires a height correction.
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'data' / 'raw' / 'insitu' / 'Livelli Vento nov-dic 2026.xlsx'
DST = ROOT / 'data' / 'processed' / 'insitu_2026-11'

CET_TO_UTC = pd.Timedelta(hours=-1)


def _write(df, name, fmt):
    fp = DST / name
    df.to_csv(fp, float_format=fmt, lineterminator='\n')
    print(f'wrote {fp}  ({len(df)} rows, {df.index.min()} -> {df.index.max()})')


def main():
    DST.mkdir(parents=True, exist_ok=True)

    wind = pd.read_excel(SRC, sheet_name='Vento nov-dic')
    t_ae = pd.to_datetime(wind['CET solare'])
    t_mu = pd.to_datetime(wind['CET solare.1'])
    if not (t_ae == t_mu).all():
        raise ValueError('time columns of AE and Mulino wind differ')
    for st in ('AE', 'Mulino'):
        out = pd.DataFrame({
            'u10': wind[f'{st} Vest (m/s)'].astype('float32').values,
            'v10': wind[f'{st} Vnord (m/s)'].astype('float32').values,
        }, index=pd.DatetimeIndex(t_ae + CET_TO_UTC, name='time'))
        out['speed'] = (out['u10']**2 + out['v10']**2)**0.5
        _write(out, f'{st}_wind_UTC.csv', '%.4f')

    wl = pd.read_excel(SRC, sheet_name='Livelli AE nov-dic')
    out = pd.DataFrame({'h_m': wl['AE h (m)'].astype('float32').values},
                       index=pd.DatetimeIndex(pd.to_datetime(wl['CET solare'])
                                              + CET_TO_UTC, name='time'))
    _write(out, 'AE_wl_UTC.csv', '%.4f')


if __name__ == '__main__':
    main()
