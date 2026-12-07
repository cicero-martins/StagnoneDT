"""Publish the WetWise portal to EDITO S3 as a public static site.

The portal is plain HTML/JS plus binary field files, so it needs object storage
and nothing else -- no Streamlit, no server.  This uploads index.html and the
data/ payload under a prefix and makes that prefix anonymously readable, which
is what turns it into a shareable link.

Credentials come from .env (gitignored), in either of two forms.  The access
keys created under User > Access Keys of the MinIO console
(https://minio-console.dive.edito.eu, login with SSO) carry no session token
and do not expire, which suits the daily unattended publication.  The
temporary credentials of the Datalab (account > storage) add AWS_SESSION_TOKEN
and expire in about a day; they only gate *uploading*, so an already published
portal keeps working after they lapse.

    python scripts/publish_wetwise_edito.py
    python scripts/publish_wetwise_edito.py --html-only   # after a front-end tweak
    python scripts/publish_wetwise_edito.py --sections WV- v04AE
    python scripts/publish_wetwise_edito.py --forecast    # page of build_wetwise_forecast.py

The --sections form publishes only the perspective views of the vertical
sections, outputs/wetwise_tab/sections_<member>/{index,particles}.html with
their *_data.json payloads, to
<prefix>/sections/<member>/, leaving the portal itself untouched.
"""
from pathlib import Path
import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
PORTAL = ROOT / 'outputs' / 'wetwise_tab' / 'demo_hydrodynamics'
BUCKET = 'oidc-cmartinsjr'
PREFIX = 'wetwise-portal'
ALIAS = 'edpub'          # transient, defined through the environment only
# Pages go up with no-cache, since without a header the browser kept serving
# the previous index.html after a republish; the data files keep the default.
NO_CACHE = '--attr=Cache-Control=no-cache'


def load_env():
    env = {}
    path = ROOT / '.env'
    if not path.exists():
        sys.exit('.env not found')
    for line in path.read_text(encoding='utf-8', errors='ignore').splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        k, v = line.split('=', 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    # A session token comes with the temporary credentials of the Datalab; the
    # access keys created in the MinIO console have none and do not expire.
    missing = [k for k in ('AWS_ACCESS_KEY_ID', 'AWS_SECRET_ACCESS_KEY',
                           'AWS_S3_ENDPOINT')
               if not env.get(k)]
    if missing:
        sys.exit('missing in .env: ' + ', '.join(missing))
    return env


def token_expiry(tok):
    if tok.count('.') != 2:
        return None
    try:
        p = tok.split('.')[1]
        p += '=' * (-len(p) % 4)
        return json.loads(base64.urlsafe_b64decode(p)).get('exp')
    except Exception:
        return None


def mc_env(env):
    host = env['AWS_S3_ENDPOINT'].split('://', 1)[-1]
    out = dict(os.environ)
    keys = [env['AWS_ACCESS_KEY_ID'], env['AWS_SECRET_ACCESS_KEY']]
    if env.get('AWS_SESSION_TOKEN'):
        keys.append(env['AWS_SESSION_TOKEN'])
    out['MC_HOST_' + ALIAS] = 'https://{}@{}'.format(':'.join(keys), host)
    return out


def run(args, environ, **kw):
    mc = shutil.which('mc') or shutil.which('mc.exe')
    if not mc:
        sys.exit('mc not on PATH')
    return subprocess.run([mc] + args, env=environ, text=True, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--html-only', action='store_true',
                    help='push index.html only, skipping the data payload')
    ap.add_argument('--sections', nargs='+', metavar='MEMBER',
                    help='publish the section views of these members instead')
    ap.add_argument('--forecast', action='store_true',
                    help='publish the forecast page (build_wetwise_forecast.py) '
                         'under forecast/ instead of the hindcast page')
    args = ap.parse_args()
    global PORTAL
    if args.forecast:
        PORTAL = PORTAL.parent / 'forecast'

    if args.sections:
        pages = {m: sorted((PORTAL.parent / f'sections_{m}').glob('*.html')) +
                 sorted((PORTAL.parent / f'sections_{m}').glob('*_data.json'))
                 for m in args.sections}
        empty = [m for m, p in pages.items() if not p]
        if empty:
            sys.exit('no section pages for: ' + ', '.join(empty))
    # the hindcast page is hindcast.html beside the index.html that redirects
    # to the forecast page; the forecast page is index.html of forecast/
    pages_html = ['index.html'] if args.forecast else ['hindcast.html', 'index.html']
    if not args.sections and not all((PORTAL / n).exists() for n in pages_html):
        sys.exit(f'no portal at {PORTAL} -- run the build first')

    env = load_env()
    exp = token_expiry(env.get('AWS_SESSION_TOKEN', ''))
    if exp:
        left = (exp - time.time()) / 3600
        if left <= 0:
            sys.exit('EDITO session token expired -- refresh AWS_* in .env')
        print(f'token valid for {left:.1f} h')

    environ = mc_env(env)
    dest = f'{ALIAS}/{BUCKET}/{PREFIX}'
    sub = '/forecast' if args.forecast else ''
    page = dest + sub
    base = '{}/{}/{}'.format(env['AWS_S3_ENDPOINT'].rstrip('/'), BUCKET, PREFIX)

    if args.sections:
        for m, files in pages.items():
            for p in files:
                print(f'uploading sections/{m}/{p.name} ...')
                run(['cp', NO_CACHE, str(p), f'{dest}/sections/{m}/{p.name}'],
                    environ, check=True)
        run(['anonymous', 'set', 'download', dest], environ, check=True)
        print('\npublic URLs:')
        for m, files in pages.items():
            for p in files:
                print(f'  {base}/sections/{m}/{p.name}')
        return

    for n in pages_html:
        print(f'uploading {n} ...')
        run(['cp', NO_CACHE, str(PORTAL / n), f'{page}/{n}'], environ, check=True)

    if not args.html_only:
        size = sum(p.stat().st_size for p in (PORTAL / 'data').rglob('*')
                   if p.is_file()) / 1e6
        print(f'uploading data/ ({size:.0f} MB) ...')
        # mirror, not `cp --recursive`: cp appends the source directory name to
        # the destination, which silently produces data/data/... and a portal
        # that 404s on every field file.
        run(['mirror', '--overwrite', '--quiet',
             str(PORTAL / 'data'), f'{page}/data'], environ, check=True)

    print('making the prefix anonymously readable ...')
    run(['anonymous', 'set', 'download', dest], environ, check=True)

    url = '{}/{}/{}{}/index.html'.format(
        env['AWS_S3_ENDPOINT'].rstrip('/'), BUCKET, PREFIX, sub)
    # mc mirror --quiet exits 0 when the keys lack write permission, so the
    # page and the newest small data files are read back from the public URL
    # and compared with the local copies.
    files = [PORTAL / n for n in pages_html]
    if not args.html_only:
        files += sorted((p for p in (PORTAL / 'data').rglob('*')
                         if p.is_file() and p.stat().st_size < 2_000_000),
                        key=lambda p: p.stat().st_mtime)[-3:]
    stale = []
    for p in files:
        rel = p.relative_to(PORTAL).as_posix()
        try:
            with urllib.request.urlopen(f'{url.rsplit("/", 1)[0]}/{rel}?v={int(time.time())}',
                                        timeout=60) as r:
                same = r.read() == p.read_bytes()
        except OSError:
            same = False
        if not same:
            stale.append(rel)
    if stale:
        sys.exit('published copy differs from the local one for ' + ', '.join(stale)
                 + '; the upload did not take effect (check the write permission of the keys)')
    print(f'{len(files)} files read back and identical')
    print('\npublic URL:\n  ' + url)


if __name__ == '__main__':
    main()
