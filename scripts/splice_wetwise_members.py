"""Join two regridded members into one portal source, at a given instant.

The vegetated member of the stratified ensemble used by the portal covers
2-10 July 2025, restarted on 2 July from the bare wave-coupled member of the
same start. The portal source for 1-10 July is therefore the bare member up
to a joint and the vegetated member from it on.

The joint is not the restart instant. The canopy damps and delays the tide in
the lagoon, so the difference in lagoon water level between the two members
does not decay after the restart but oscillates with the tide, reaching 0.094 m
(median) at 06:00 on 2 July on the ebb. The joint is placed at 14:00 on 2 July,
where the two members differ by 0.006 m (median, 0.015 m p95).

Both inputs are the demo_coarse.nc / demo_fine.nc caches written by
regrid_wetwise_source.py; the output takes the same names.

    python splice_wetwise_members.py --first <dir> --second <dir>
        --at 2025-07-07T06:00 --out <dir>
"""
from pathlib import Path
import argparse

import numpy as np
import pandas as pd
import xarray as xr


def splice(a, b, at):
    """Frames of `a` before `at`, then every frame of `b` from `at` on."""
    t_a = pd.to_datetime(a['time'].values)
    t_b = pd.to_datetime(b['time'].values)
    assert t_b[0] <= at <= t_b[-1], (t_b[0], at, t_b[-1])
    head = a.isel(time=np.flatnonzero(t_a < at))
    tail = b.isel(time=np.flatnonzero(t_b >= at))
    assert np.array_equal(a['lon'].values, b['lon'].values)
    assert np.array_equal(a['lat'].values, b['lat'].values)
    out = xr.concat([head, tail], dim='time', data_vars='minimal',
                    coords='minimal', compat='override', join='override')
    step = np.diff(pd.to_datetime(out['time'].values)).astype('timedelta64[s]')
    assert (step == step[0]).all(), 'uneven time step across the joint'
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--first', required=True)
    ap.add_argument('--second', required=True)
    ap.add_argument('--at', required=True, help='instant of the joint (UTC)')
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    at = pd.Timestamp(args.at)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in ('demo_coarse.nc', 'demo_fine.nc'):
        with xr.open_dataset(Path(args.first) / name) as a, \
             xr.open_dataset(Path(args.second) / name) as b:
            out = splice(a.load(), b.load(), at)
        out.attrs['splice'] = (f'{Path(args.first).name} before {at.isoformat()}, '
                               f'{Path(args.second).name} from it on')
        enc = {v: {'zlib': True, 'complevel': 4} for v in out.data_vars}
        out.to_netcdf(out_dir / name, encoding=enc)
        t = pd.to_datetime(out['time'].values)
        print(f'{name}: {t.size} frames, {t[0]} to {t[-1]}')


if __name__ == '__main__':
    main()
