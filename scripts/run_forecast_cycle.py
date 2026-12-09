"""Daily forecast cycle: forcing on this machine, run on simit.

The cycle of date D (UTC) runs from D - 2 days to D + 2 days, restarted from
the cycle of an earlier date whose run passed through D - 2 days with a
restart written there. With no such cycle the run starts cold on D - 5 days,
and the first days are spin-up. The forcing is built here (the forecast
products need the Python environment of this machine), copied to simit, and
forecast_cycle_simit.sh is launched there in the background; the machine here
does not wait for the run.

When the products of the day are not yet out (CMEMS publishes around 06 UTC,
the 00 UTC IFS run is complete around 08 UTC), the forcing step is retried
every 30 min for up to 6 h.

Log in data/forecast/logs/<cycle>.log.

    python run_forecast_cycle.py              # cycle of today (UTC)
    python run_forecast_cycle.py --cycle 2026-11-27 [--cold]
"""
from __future__ import annotations

import argparse
import datetime as dt
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
REMOTE = 'simit'
FC = '/storage/ciceromartinsjr/StagnoneDT/forecast'
BEFORE, AFTER, COLD_BEFORE = 2, 2, 5
RETRY_EVERY_S, RETRY_FOR_H = 1800, 6
LOG = None


def log(msg):
    line = f'{dt.datetime.now(dt.timezone.utc):%Y-%m-%dT%H:%M:%SZ} {msg}'
    print(line, flush=True)
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(line + '\n')


def ssh(cmd, check=True):
    r = subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=30', REMOTE, cmd],
                       capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f'ssh failed ({r.returncode}): {cmd}\n{r.stderr.strip()}')
    return r.stdout.strip()


def earlier_cycle(start):
    """The latest earlier cycle whose run wrote a restart at `start` under
    pavBnd = 0, the value of forecast_cycle_simit.sh. A restart from a run
    with pavBnd = 101330 Pa would carry its level, lowered or raised by the
    inverse barometer counted twice. The test chain forecast/pav0_<D> of
    26 Nov to 8 Dec 2026 is a candidate as well, ranked by its date D."""
    s8 = f'{start:%Y%m%d}'
    out = ssh(f'for c in $(ls -1d {FC}/2* {FC}/pav0_2* 2>/dev/null '
              f"| awk -F/ '{{n=$NF; sub(/^pav0_/, \"\", n); print n, $0}}' | sort -r | cut -d' ' -f2); do "
              f'[ "$(cat $c/STATUS 2>/dev/null)" = ok ] && '
              f'ls $c/run/DFM_OUTPUT_*/Stagnone_dxy01_15m_0000_{s8}_000000_rst.nc >/dev/null 2>&1 '
              f"&& grep -qE '^pavBnd += *0(\\.0*)? ' $c/run/Stagnone_dxy01_15m_0000.mdu "
              f'&& {{ echo $c; break; }}; done', check=False)
    return out.splitlines()[0] if out else None


def main():
    global LOG
    ap = argparse.ArgumentParser()
    ap.add_argument('--cycle', default=f'{dt.datetime.now(dt.timezone.utc):%Y-%m-%d}')
    ap.add_argument('--cold', action='store_true', help='start cold even if a restart exists')
    a = ap.parse_args()
    cycle = dt.date.fromisoformat(a.cycle)
    c8 = f'{cycle:%Y%m%d}'
    (ROOT / 'data/forecast/logs').mkdir(parents=True, exist_ok=True)
    LOG = ROOT / f'data/forecast/logs/{c8}.log'

    state = ssh(f'cat {FC}/{c8}/STATUS 2>/dev/null', check=False)
    if state in ('ok', 'running'):
        log(f'cycle {cycle} already {state} on simit, nothing to do')
        return 0
    start = cycle - dt.timedelta(days=BEFORE)
    stop = cycle + dt.timedelta(days=AFTER)
    prev = None if a.cold else earlier_cycle(start)
    if prev is None:
        start = cycle - dt.timedelta(days=COLD_BEFORE)
    log(f'cycle {cycle}: run {start} to {stop}, ' + (f'restart from {prev}' if prev else 'cold start'))

    out = ROOT / f'data/forecast/{c8}/forcing'
    t_end = time.time() + RETRY_FOR_H * 3600
    while True:
        r = subprocess.run([PY, '-u', str(ROOT / 'scripts/build_forecast_forcing.py'),
                            '--start', f'{start}', '--stop', f'{stop}', '--cycle', f'{cycle}',
                            '--out', str(out)], capture_output=True, text=True, cwd=ROOT)
        with open(LOG, 'a', encoding='utf-8') as f:
            f.write(r.stdout[-20000:] + r.stderr[-5000:])
        if r.returncode == 0 and (out / 'TAG').exists():
            log('forcing built')
            break
        tail = (r.stderr.strip() or r.stdout.strip()).splitlines()[-1:] or ['?']
        if time.time() > t_end:
            log(f'forcing failed for {RETRY_FOR_H} h, giving up: {tail[0]}')
            return 2
        log(f'forcing not ready ({tail[0][:200]}), retry in {RETRY_EVERY_S // 60} min')
        time.sleep(RETRY_EVERY_S)

    ssh(f'mkdir -p {FC}/{c8}')
    for cmd in (['scp', '-q', '-o', 'BatchMode=yes', '-r', str(out), f'{REMOTE}:{FC}/{c8}/'],
                ['scp', '-q', '-o', 'BatchMode=yes', str(ROOT / 'scripts/forecast_cycle_simit.sh'),
                 str(ROOT / 'scripts/regrid_wetwise_source.py'), f'{REMOTE}:StagnoneDT/scripts/']):
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            log(f'copy to simit failed: {r.stderr.strip()}')
            return 3
    ssh(f"sed -i 's/\\r$//' ~/StagnoneDT/scripts/forecast_cycle_simit.sh")
    # the subshell detaches the job from the ssh session, which otherwise waits for the run
    ssh(f'cd {FC}/{c8} && (setsid nohup bash ~/StagnoneDT/scripts/forecast_cycle_simit.sh '
        f'{c8} {start} {stop} {prev or "cold"} > {FC}/{c8}/cycle.log 2>&1 < /dev/null &)')
    time.sleep(20)
    log('launched on simit: ' + ssh(f'tail -n 3 {FC}/{c8}/cycle.log; cat {FC}/{c8}/STATUS', check=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
