"""Open-boundary variants of a model directory, for the boundary checkerboard test.

The v04 open boundary is one polyline (south, west and north sides) on which
every node carries a water level, CMEMS zos plus a per-node offset. Two
variants are written in place, in a copy of a model directory.

A   Water level on the west (offshore) side only, and a Neumann condition, the
    gradient of the water level normal to the boundary, on the south and north
    (cross-shore) sides, the configuration of Roelvink and Walstra (2004)
    described in the Delft3D-FLOW User Manual (section 9, Figure 9.4). The
    gradient is the alongshore (northward) gradient of the imposed level on
    the west side, a least-squares fit over its nodes at each time of the
    CMEMS series. D-Flow FM takes the gradient along the inward normal
    (Technical Reference Manual, Eq. 6.168), so the south side receives
    d(zeta)/dy and the north side -d(zeta)/dy. The polyline is split into
    three files, south (nodes 1-17), west (17-30) and north (30-49), as in R.
    Salinity, temperature, advection velocity and tracer conditions are
    repeated on the three sides.

    In a partitioned run D-Flow FM 2026.01 handles Neumann boundaries as
    discharge boundaries and stops when one spans several partitions ("One
    or more discharge boundaries are partitioned"), so A runs only serially
    or with partitions drawn around the south and north sides.

R   Water level on the west side and a Riemann (weakly reflective) condition
    on the south and north sides, with the same reference level, CMEMS zos
    plus the per-node offset (Technical Reference Manual, section 6.4.2.2).
    Each side has its own .bc files, since D-Flow FM finds the signal of a
    support point by the polyline name and the point index; on the south and
    north sides the Riemann reference level is one series, zos plus the offset
    of the point. Riemann boundaries are of water-level type and may span
    partitions.

C   The per-node offset reduced to its anchor at Marettimo, uniform along the
    boundary. The offset of build_v04_offset_bc.py adds
    MDT(node) - MDT(Marettimo) from the CMEMS altimetric mean dynamic
    topography, while zos, the height above the rest state of NEMO, already
    carries the dynamic topography of the model; the dfm_tools model builder
    imposes zos without such a term.

S3  The polyline split as in R, with the water level on every side, which
    separates the effect of the split from that of the Riemann condition.

2D  A depth-averaged copy over the first three days from the cold start,
    without waves, salinity, temperature, nudging, tracers and lateral
    discharges, to be run serially, where a Neumann condition is allowed.
    It isolates the barotropic flow that the open boundary drives, and A can
    be applied on top of it.

    python build_bnd_variant_tests.py <model dir> A|R|R0|S3|C|2D
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np

PLI = 'Stagnone_dxy01_15m.pli'
OFFSET_BC = 'waterlevelbnd_offset_pernode_Stagnone_dxy01_15m.bc'
CMEMS_BC = 'waterlevelbnd_CMEMS_Stagnone_dxy01_15m.bc'
EXT = 'Stagnone_dxy01_15m_new.ext'
SIDES = {'S': (1, 17), 'W': (17, 30), 'N': (30, 49)}
LAT0 = 37.88
M_PER_DEG = 111_132.0


def read_pli(path: Path):
    lines = [l for l in path.read_text().splitlines() if l.strip()]
    name = lines[0].strip()
    pts = [l.split() for l in lines[2:]]
    return name, [(float(p[0]), float(p[1]), p[2]) for p in pts]


def write_pli(path: Path, name: str, pts) -> None:
    out = [name, f'    {len(pts)}    2']
    out += [f'{x:.15E}  {y:.15E} {n}' for x, y, n in pts]
    path.write_text('\n'.join(out) + '\n', newline='\n')


def bc_blocks(text: str):
    """(name, header lines, data rows) of every [Forcing] block."""
    out = []
    for b in re.split(r'\n\s*\[forcing\]\s*\n', text, flags=re.I)[1:]:
        hdr, rows = [], []
        for ln in b.splitlines():
            s = ln.split('#')[0].strip()
            if not s:
                continue
            (hdr if '=' in s else rows).append(s)
        name = next(h.split('=', 1)[1].strip() for h in hdr if h.lower().startswith('name'))
        out.append((name, hdr, rows))
    return out


def ext_blocks(text: str):
    parts = re.split(r'(?m)^(?=\[)', text)
    return [p for p in parts if p.strip()]


def side_bc(d: Path, bc: str, side: str, pts, rename_quantity: str | None = None,
            add: dict | None = None) -> str:
    """Copy of a .bc file with the blocks of one side, renamed to the side polyline.

    D-Flow FM finds the signal of a support point by the polyline name and the
    point index (bnd_W_0001, ...), not by the label of the point.
    """
    i0, i1 = SIDES[side]
    labels = {p[2]: f'bnd_{side}_{k + 1:04d}' for k, p in enumerate(pts[i0 - 1:i1])}
    text = (d / bc).read_text()
    head, *blocks = re.split(r'(?mi)^(?=[ \t]*\[forcing\][ \t]*\r?$)', text)
    if len(blocks) == 1:   # one signal for the first point only, as tracer_zero.bc
        m = re.search(r'(?mi)^(\s*name\s*=\s*)(\S+)', blocks[0])
        b = blocks[0][:m.start(2)] + f'bnd_{side}_0001' + blocks[0][m.end(2):]
        out = f'{side}_{bc}'
        (d / out).write_text(head + b, newline='\n')
        return out
    keep = []
    for b in blocks:
        m = re.search(r'(?mi)^(\s*name\s*=\s*)(\S+)', b)
        if m and m.group(2) in labels:
            if add:
                c = add[m.group(2)]
                b = re.sub(r'(?m)^(\s*[0-9.eE+-]+\s+)([+-]?[0-9.eE+-]+)\s*$',
                           lambda r: f'{r.group(1)}{float(r.group(2)) + c:.6f}', b)
            b = b[:m.start(2)] + labels[m.group(2)] + b[m.end(2):]
            if rename_quantity:
                b = re.sub(r'(?mi)^(\s*quantity\s*=\s*)waterlevelbnd\b', rf'\g<1>{rename_quantity}', b)
            keep.append(b)
    assert len(keep) == len(labels), (bc, side, len(keep), len(labels))
    out = f'{side}_{rename_quantity + "_" if rename_quantity else ""}{bc}'
    (d / out).write_text(head + ''.join(keep), newline='\n')
    return out


def neumann_bc(d: Path, pts) -> str:
    """Neumann signals of the south and north sides, from the gradient along the west side."""
    offset = {n: float(r[0]) for n, _, r in bc_blocks((d / OFFSET_BC).read_text())}
    cmems = {n: (h, np.array([[float(v) for v in r.split()] for r in rows]))
             for n, h, rows in bc_blocks((d / CMEMS_BC).read_text())}
    west = pts[SIDES['W'][0]:SIDES['W'][1] - 1]          # nodes 18-29, on x = 11.96
    y = np.array([(p[1] - LAT0) * M_PER_DEG for p in west])
    t = cmems[west[0][2]][1][:, 0]
    z = np.stack([cmems[p[2]][1][:, 1] + offset[p[2]] for p in west], axis=1)
    for p in west:
        assert np.array_equal(cmems[p[2]][1][:, 0], t), p[2]
    yc = y - y.mean()
    grad = (z - z.mean(axis=1, keepdims=True)) @ yc / (yc @ yc)   # d(zeta)/dy, m per m
    print(f'west-side northward gradient: mean {grad.mean():.2e}, '
          f'range {grad.min():.2e} to {grad.max():.2e} (x 40 km: {grad.mean() * 4e4 * 100:.1f} cm)')
    unit = next(h for h in cmems[west[0][2]][0] if h.lower().startswith('unit') and 'since' in h)
    blocks = ['[General]\nfileVersion = 1.01\nfileType    = boundConds\n']
    for side, sign in (('S', 1.0), ('N', -1.0)):
        i0, i1 = SIDES[side]
        rows = '\n'.join(f'{tt:.0f}  {sign * g:.6e}' for tt, g in zip(t, grad))
        for k in range(i1 - i0 + 1):
            blocks.append(f'[Forcing]\nname              = bnd_{side}_{k + 1:04d}\nfunction          = timeSeries\n'
                          f'timeInterpolation = linear\nquantity          = time\n{unit}\n'
                          f'quantity          = neumannbnd\nunit              = -\n{rows}\n')
    out = 'neumannbnd_SN.bc'
    (d / out).write_text('\n'.join(blocks), newline='\n')
    return out


def split_variant(d: Path, cross: str = 'riemann', no_adv_cross: bool = False) -> None:
    """Split the open boundary into south, west and north polylines.

    cross is the condition of the south and north sides: 'riemann', 'neumann'
    or 'wl' (the water level, as on the west).
    """
    name, pts = read_pli(d / PLI)
    assert len(pts) == 49, len(pts)
    for side, (i0, i1) in SIDES.items():
        write_pli(d / f'bnd_{side}.pli', f'bnd_{side}', pts[i0 - 1:i1])

    # one Riemann signal per side point: CMEMS zos plus the offset of the point
    offset = {n: float(r[0]) for n, _, r in bc_blocks((d / OFFSET_BC).read_text())}
    out = []
    for b in ext_blocks((d / EXT).read_text()):
        if b.lstrip().lower().startswith('[boundary]') and re.search(rf'locationFile\s*=\s*{re.escape(PLI)}', b):
            q = re.search(r'quantity\s*=\s*(\S+)', b).group(1)
            bc = re.search(r'forcingFile\s*=\s*(\S+)', b).group(1)
            # the water-level type boundaries keep the order of the points along
            # the original polyline (south, west, north), so that the boundary
            # links keep their numbering as far as the split allows
            if q == 'waterlevelbnd' and cross == 'riemann':
                order = {OFFSET_BC: ('S', 'W'), CMEMS_BC: ('W', 'N')}[bc]
            elif q == 'waterlevelbnd' and cross == 'neumann':
                order = ('W',)
            elif q == 'uxuyadvectionvelocitybnd' and no_adv_cross:
                order = ('W',)
            else:
                order = tuple(SIDES)
            for s in order:
                riemann = cross == 'riemann' and q == 'waterlevelbnd' and s != 'W'
                src = CMEMS_BC if riemann else bc
                new_bc = side_bc(d, src, s, pts, 'riemannbnd' if riemann else None,
                                 offset if riemann else None)
                r = b.replace(PLI, f'bnd_{s}.pli').replace(bc, new_bc)
                if riemann:
                    r = re.sub(r'(quantity\s*=\s*)waterlevelbnd', r'\1riemannbnd', r)
                out.append(r)
        else:
            out.append(b)
    if cross == 'neumann':
        nbc = neumann_bc(d, pts)
        for s in ('S', 'N'):
            out.append(f'[Boundary]\nquantity     = neumannbnd\nlocationFile = bnd_{s}.pli\n'
                       f'forcingFile  = {nbc}\n\n')
    (d / EXT).write_text(''.join(b if b.endswith('\n') else b + '\n' for b in out), newline='\n')
    n_wl = sum(re.search(r'quantity\s*=\s*waterlevelbnd', b) is not None and 'bnd_W.pli' in b for b in out)
    n_x = sum(re.search(r'quantity\s*=\s*(riemannbnd|neumannbnd)', b) is not None for b in out)
    left = sum(PLI in b for b in out)
    print(f'ext: {n_wl} water-level blocks on the west, {n_x} {cross} blocks on the cross-shore sides, '
          f'{left} blocks left on {PLI}')
    assert n_wl == 2 and n_x == (0 if cross == 'wl' else 2) and left == 0


def make_2d(d: Path, days: int = 3) -> None:
    """Depth-averaged copy without waves, salinity, temperature and tracers, run serially.

    The 2D runs isolate the barotropic response to the open boundary over the
    first days from the cold start of 1 July.
    """
    mdu = d / 'Stagnone_dxy01_15m.mdu'
    text = mdu.read_text()
    edits = {'kmx': '0', 'waveModelNr': '0', 'salinity': '0', 'temperature': '0',
             'iniFieldFile': '', 'tStop': f'{days * 86400:.1f}',
             'stopDateTime': f'202507{1 + days:02d}000000'}
    for k, v in edits.items():
        text, n = re.subn(rf'(?mi)^(\s*{k}\s*=)[^#\n]*', lambda m: f'{m.group(1)} {v}  ', text, count=1)
        assert n == 1, k
    mdu.write_text(text, newline='\n')

    keep = []
    for b in ext_blocks((d / EXT).read_text()):
        h = b.lstrip().lower()
        q = re.search(r'(?mi)^\s*quantity\s*=\s*(\S+)', b)
        q = q.group(1).lower() if q else ''
        if h.startswith('[lateral]') or (h.startswith('[boundary]') and (
                q in ('salinitybnd', 'temperaturebnd') or q.startswith('tracerbnd'))):
            continue
        keep.append(b)
    (d / EXT).write_text(''.join(b if b.endswith('\n') else b + '\n' for b in keep), newline='\n')

    old = d / 'Stagnone_dxy01_15m_old.ext'
    lines, out, skip = old.read_text().splitlines(), [], False
    for ln in lines:
        if re.match(r'^\s*QUANTITY\s*=', ln):
            skip = 'nudge' in ln.lower()
        if not skip:
            out.append(ln)
    old.write_text('\n'.join(out) + '\n', newline='\n')
    left = sorted(set(re.findall(r'(?mi)^\s*quantity\s*=\s*(\S+)', (d / EXT).read_text())))
    old_q = re.findall(r'(?m)^QUANTITY=(\S+)', old.read_text())
    print(f'2D: {days} days, boundary and forcing quantities left {left}; old ext quantities {old_q}')


def variant_c(d: Path) -> None:
    text = (d / OFFSET_BC).read_text()
    anchor = float(re.search(r'delta_anchor[^=]*=\s*([+-]?[0-9.]+)', text).group(1))
    vals = [float(r[0]) for _, _, r in bc_blocks(text)]
    new, n = re.subn(r'(?m)^(\s*)[+-]?\d+\.\d+\s*$', lambda m: f'{m.group(1)}{anchor:.4f}', text)
    assert n == len(vals) == 49, (n, len(vals))
    new = re.sub(r'(?m)^# v04: per-node waterlevel offset.*\n#\s+\+ \[MDT.*$',
                 '# boundary test C: offset uniform at the Marettimo anchor', new, count=1)
    (d / OFFSET_BC).write_text(new, newline='\n')
    print(f'offset: per-node {min(vals):.4f} to {max(vals):.4f} replaced by {anchor:.4f} on {n} nodes')


if __name__ == '__main__':
    d, v = Path(sys.argv[1]), sys.argv[2]
    {'A': lambda p: split_variant(p, 'neumann'), 'R': split_variant,
     'R0': lambda p: split_variant(p, no_adv_cross=True),
     'S3': lambda p: split_variant(p, 'wl'), 'C': variant_c, '2D': make_2d}[v](d)
