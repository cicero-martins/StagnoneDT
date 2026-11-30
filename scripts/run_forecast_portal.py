"""Daily update of the forecast page of the portal, after the cycle of the day.

Waits for the STATUS of the cycle of today (UTC) on simit to leave 'running',
polling every 10 min for up to 6 h, then builds the page from that cycle with
build_wetwise_forecast.py and publishes it with publish_wetwise_edito.py
--forecast. A cycle that ends failed, or that does not end in time, leaves
the published page on the previous cycle. The upload needs the EDITO session
token in .env, which lasts about a day; with the token expired the page is
built here and the publication is reported as failed in the log.

Log in data/forecast/logs/<cycle>_portal.log.

    python run_forecast_portal.py                  # cycle of today (UTC)
    python run_forecast_portal.py --cycle 20261130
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
POLL_S, WAIT_H = 600, 6
LOG = None


def log(msg):
    line = f'{dt.datetime.now(dt.timezone.utc):%Y-%m-%dT%H:%M:%SZ} {msg}'
    print(line, flush=True)
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(line + '\n')


def status(c8):
    r = subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'LogLevel=ERROR', REMOTE,
                        f'cat {FC}/{c8}/STATUS 2>/dev/null'],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ''


def step(args, name):
    with open(LOG, 'a', encoding='utf-8') as f:
        r = subprocess.run([PY, '-u'] + args, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        log(f'{name} failed (exit {r.returncode})')
        sys.exit(r.returncode)
    log(f'{name} done')


def main():
    global LOG
    ap = argparse.ArgumentParser()
    ap.add_argument('--cycle', help='YYYYMMDD; default today (UTC)')
    a = ap.parse_args()
    c8 = a.cycle or f'{dt.datetime.now(dt.timezone.utc):%Y%m%d}'
    (ROOT / 'data/forecast/logs').mkdir(parents=True, exist_ok=True)
    LOG = ROOT / f'data/forecast/logs/{c8}_portal.log'

    t_end = time.time() + WAIT_H * 3600
    s = status(c8)
    while not (s == 'ok' or s.startswith('failed')):
        if time.time() > t_end:
            log(f'cycle {c8} not finished after {WAIT_H} h (STATUS {s!r}); page left on the previous cycle')
            sys.exit(2)
        log(f'cycle {c8} STATUS {s or "absent"!r}, waiting')
        time.sleep(POLL_S)
        s = status(c8)
    if s != 'ok':
        log(f'cycle {c8} {s}; page left on the previous cycle')
        sys.exit(3)

    log(f'cycle {c8} ok, building the forecast page')
    step(['scripts/build_wetwise_forecast.py', '--cycle', c8], 'build')
    step(['scripts/publish_wetwise_edito.py', '--forecast'], 'publication')


if __name__ == '__main__':
    main()
