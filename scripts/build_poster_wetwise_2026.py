"""WETWISE poster, 60 x 80 cm portrait, alternative to docs/DeMarchis_poster_2_.pptx.

The funding strip and the partner logos are lifted from that poster, so that
the institutional elements stay identical. Figures come from

    scripts/figure_poster_hero.py      hero_currents_0706_23.png
    scripts/figure_poster_results.py   res_*.png

and the crops below. The QR code needs `segno` (generated once, kept in the
assets folder).

Output: docs/poster/wetwise_poster_stagnone_2026.pptx
"""
import io
import json
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Cm, Pt

ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "docs" / "poster" / "assets"
SRC_POSTER = ROOT / "docs" / "DeMarchis_poster_2_.pptx"
OUT = ROOT / "docs" / "poster" / "wetwise_poster_stagnone_2026.pptx"
PORTAL_URL = "https://minio.dive.edito.eu/oidc-cmartinsjr/wetwise-portal/index.html"

NAVY = RGBColor(0x0D, 0x21, 0x37)
TEAL = RGBColor(0x2B, 0xA3, 0xA8)
DEEP = RGBColor(0x1A, 0x6B, 0x8A)
MIST = RGBColor(0xEF, 0xF4, 0xF8)
EDGE = RGBColor(0xDA, 0xE5, 0xED)
BODY = RGBColor(0x33, 0x45, 0x55)
MUTED = RGBColor(0x6B, 0x7D, 0x8C)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BARE = RGBColor(0xEB, 0x68, 0x34)
CANOPY = RGBColor(0x4A, 0x3A, 0xA7)
GREEN = RGBColor(0x2E, 0x8B, 0x61)
AMBER = RGBColor(0xC2, 0x6B, 0x2E)
STONE = RGBColor(0x8A, 0x9B, 0xB0)

HEAD = "Cambria"
TEXT = "Calibri"

M = 1.5          # outer margin (cm)
W = 60.0
H = 80.0
HERO_W = 23.0  # must match WIDTH_CM in figure_poster_hero.py


# ----------------------------------------------------------------- assets
def prepare_assets():
    """Logos from the source poster, crops of the portal and the seagrass map."""
    lay_f = A / "logos_layout.json"
    if not lay_f.exists():
        src = Presentation(str(SRC_POSTER))
        lay = {}
        for sh in src.slides[0].shapes:
            if sh.shape_type == 13 and (sh.name == "Immagine 1" or sh.top / 360000 > 76):
                fn = f"logo_{sh.name.split()[-1]}.png"
                im = Image.open(io.BytesIO(sh.image.blob))
                w, h = im.size
                # the source poster crops some logos in place, apply the crop
                im.crop((round(sh.crop_left * w), round(sh.crop_top * h),
                         round((1 - sh.crop_right) * w),
                         round((1 - sh.crop_bottom) * h))).save(A / fn)
                lay[fn] = [round(v / 360000, 3) for v in (sh.left, sh.top, sh.width, sh.height)]
        lay_f.write_text(json.dumps(lay, indent=1))
    if not (A / "portal_map.png").exists():
        im = Image.open(ROOT / "manuscript_v3/figures/figS8_portal.png")
        w, h = im.size
        im.crop((int(0.160 * w), int(0.075 * h), int(0.652 * w), int(0.995 * h))).save(A / "portal_map.png")
    if not (A / "seagrass_rf.png").exists():
        im = Image.open(ROOT / "docs/dsd2026/assets/seagrass_ab.png")
        w, h = im.size
        im.crop((int(0.537 * w), int(0.035 * h), w, int(0.955 * h))).save(A / "seagrass_rf.png")
    if not (A / "qr_portal.png").exists():
        import segno
        segno.make(PORTAL_URL, error="m").save(str(A / "qr_portal.png"), scale=20,
                                                border=1, dark="#0d2137")
    return json.loads(lay_f.read_text())


# ----------------------------------------------------------------- helpers
def box(slide, x, y, w, h, fill, line=None, shape=MSO_SHAPE.RECTANGLE, radius=None):
    s = slide.shapes.add_shape(shape, Cm(x), Cm(y), Cm(w), Cm(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(1.5)
    s.shadow.inherit = False
    if radius is not None:
        s.adjustments[0] = radius
    return s


def alpha(shape, opacity):
    sf = shape.fill._xPr.find(qn("a:solidFill"))
    clr = sf[0]
    a = clr.makeelement(qn("a:alpha"), {"val": str(int(opacity * 100000))})
    clr.append(a)


def text(slide, x, y, w, h, paras, *, anchor=MSO_ANCHOR.TOP, align=PP_ALIGN.LEFT,
         space_after=6, line=1.0):
    """paras: list of paragraphs, each a list of runs (str, size, color, bold,
    italic, font). A bare tuple is one run."""
    tb = slide.shapes.add_textbox(Cm(x), Cm(y), Cm(w), Cm(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for side in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, side, 0)
    for i, para in enumerate(paras):
        if isinstance(para, tuple):
            para = [para]
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        p.line_spacing = line
        for run in para:
            s, size, color, *rest = run
            bold = rest[0] if len(rest) > 0 else False
            italic = rest[1] if len(rest) > 1 else False
            font = rest[2] if len(rest) > 2 else TEXT
            r = p.add_run()
            r.text = s
            r.font.size = Pt(size)
            r.font.color.rgb = color
            r.font.bold = bold
            r.font.italic = italic
            r.font.name = font
    return tb


def picture(slide, path, x, y, w=None, h=None):
    kw = {}
    if w is not None:
        kw["width"] = Cm(w)
    if h is not None:
        kw["height"] = Cm(h)
    return slide.shapes.add_picture(str(path), Cm(x), Cm(y), **kw)


def section(slide, y, title, x=M, w=W - 2 * M):
    text(slide, x, y, w, 1.4, [(title, 34, NAVY, True, False, HEAD)])
    box(slide, x, y + 1.45, w, 0.12, TEAL)


# ----------------------------------------------------------------- blocks
def header(slide, lay):
    for fn, (x, y, w, h) in lay.items():
        if fn == "logo_1.png":
            logo(slide, fn, x, y, w, h)
    box(slide, 0, 6.8, W, 8.6, NAVY)
    text(slide, M, 7.35, W - 2 * M, 4.6,
         [("Seagrass canopy drag as the first-order control of surface transport "
           "in a shallow coastal lagoon", 54, WHITE, True, False, HEAD)],
         line=0.92, space_after=0)
    text(slide, M, 11.75, W - 2 * M, 1.4,
         [("Towards a digital twin of the Stagnone di Marsala, Sicily", 34, TEAL,
           False, False, HEAD)], space_after=0)
    text(slide, M, 13.3, W - 2 * M, 1.9,
         [[("Mauro De Marchis, Cicero Martins Jr., Giuseppe Ciraolo", 28, WHITE, True)],
          [("Dipartimento di Ingegneria, Università degli Studi di Palermo", 22,
            RGBColor(0xC9, 0xD6, 0xE2))]], space_after=2)


def hero(slide, y0):
    pic = picture(slide, A / "hero_currents_0706_23.png", M, y0, w=HERO_W)
    h = pic.height / 360000
    cap = box(slide, M + 0.5, y0 + 0.5, 7.8, 8.6, NAVY)
    alpha(cap, 0.72)
    text(slide, M + 1.0, y0 + 0.9, 6.8, 8.0,
         [[("Surface currents", 22, WHITE, True)],
          [("6 July 2025, 23:00 UTC, under wind of about 1 m/s. Speed in the "
            "lagoon (colour) and flow direction (white lines) from D-Flow FM "
            "coupled with SWAN and the seagrass canopy, over Sentinel-2 imagery "
            "of 8 July 2025 (modified Copernicus Sentinel data).", 17,
            RGBColor(0xE6, 0xEE, 0xF4))]], space_after=4, line=0.95)
    return h


def right_column(slide, x, y0, w, y1):
    section(slide, y0, "Site, observations and model", x=x, w=w)
    y = y0 + 2.2
    # study area and seagrass map side by side, the seagrass map at its height
    sg_w = 7.4
    gap = 0.6
    pic = picture(slide, ROOT / "manuscript_v3/figures/study_area_stagnone.png",
                  x, y, w=w - sg_w - gap)
    ph = pic.height / 360000
    sg = picture(slide, A / "seagrass_rf.png", x + w - sg_w, y, h=ph)
    sgw = sg.width / 360000
    sg.left = Cm(x + w - sgw)
    ly = y + ph + 0.25
    for i, (lab, col) in enumerate((("Posidonia", RGBColor(0x1B, 0x7A, 0x52)),
                                    ("Cymodocea", RGBColor(0x7F, 0xC9, 0xA0)),
                                    ("sand", RGBColor(0xE3, 0xD3, 0xA8)),
                                    ("rock", RGBColor(0x9D, 0x9A, 0x94)))):
        cx = x + w - sgw + (i % 2) * 3.9
        cy = ly + (i // 2) * 0.8
        box(slide, cx, cy + 0.12, 0.5, 0.5, col)
        text(slide, cx + 0.7, cy, 3.2, 0.8, [(lab, 16, BODY, False, i < 2)])
    text(slide, x, ly, w - sgw - gap, 1.6,
         [("Model domain and lagoon, with the water-level gauges at the northern "
           "mouth (NM), the southern mouth (SM) and AltaVilaEst (AE) inside the "
           "meadow and the drifter releases. Right, seabed classes from PlanetScope "
           "imagery of August 2023.", 16, MUTED, False, True)], line=0.95)
    y = ly + 2.0
    items = [
        ("Field campaign, July 2025",
         "35 GPS surface drifters in twelve deployments over two days, water level "
         "at three gauges and wind at the lagoon stations."),
        ("Hydrodynamics and waves",
         "D-Flow FM coupled online with SWAN. 25 212 cells, median 68 m in the "
         "lagoon and about 880 m offshore, ten uniform σ layers. Open boundary "
         "from the CMEMS Mediterranean reanalysis, ERA5 wind blended with the "
         "lagoon station."),
        ("Seagrass canopy",
         "Meadows of Posidonia oceanica and Cymodocea nodosa mapped by random-forest "
         "classification of PlanetScope imagery, imposed as a drag resolved per "
         "σ layer in the vegetation module (0.40 m canopy)."),
        ("Experimental design",
         "Factorial in wave coupling and canopy on a fixed bed, scored against the "
         "gauges and against drifters withheld from every model decision by the "
         "Liu–Weisberg skill (1 for a perfect track)."),
    ]
    cw = (w - 1.0) / 2
    for c in range(2):
        paras = []
        for head, body in items[2 * c:2 * c + 2]:
            paras.append([(head, 22, DEEP, True)])
            paras.append([(body, 19, BODY)])
        text(slide, x + c * (cw + 1.0), y, cw, y1 - y, paras, space_after=5, line=0.98)


RESULTS = [
    ("+0.12", CANOPY, "Drifter skill gained with the canopy", "res_skill.png",
     "Mean skill over 35 drifters rises from 0.62 to 0.74 without waves and "
     "from 0.60 to 0.71 with waves. Wave coupling alone changes it by "
     "−0.02 to −0.03."),
    ("< 0.003", STONE, "Effect of the mesh and the layers",
     "res_discretisation.png",
     "Twenty against ten σ layers and a 15 m against a 60 m lagoon mesh leave "
     "the skill within 0.003, a fortieth of the canopy effect."),
    ("2.0× → 4.8×", CANOPY, "Surface-to-bed speed ratio in the lagoon",
     "res_profile.png",
     "The canopy retards the lower layers and leaves the surface layer free, so "
     "that surface drifters follow a flow that a uniform bed friction does not "
     "produce."),
    ("54 → 28 mm", BARE, "Water-level error inside the meadow",
     "res_waterlevel.png",
     "Near the inlets the configurations differ by at most 4 mm. Inside the "
     "meadow the canopy raises the correlation from 0.79–0.81 to 0.94–0.95."),
]


def results(slide, y0):
    section(slide, y0, "Canopy, waves and resolution in the July 2025 hindcast")
    n = len(RESULTS)
    gap = 0.9
    pw = (W - 2 * M - (n - 1) * gap) / n
    y = y0 + 2.2
    for i, (big, col, title, fig, body) in enumerate(RESULTS):
        x = M + i * (pw + gap)
        box(slide, x, y, pw, 14.2, MIST, line=EDGE, shape=MSO_SHAPE.ROUNDED_RECTANGLE,
            radius=0.04)
        text(slide, x + 0.6, y + 0.35, pw - 1.2, 1.7, [(big, 40, col, True, False, HEAD)])
        text(slide, x + 0.6, y + 2.05, pw - 1.2, 1.0, [(title, 20, NAVY, True)])
        pic = picture(slide, A / fig, x + (pw - 13.4) / 2, y + 3.25, w=13.4)
        text(slide, x + 0.6, y + 3.35 + pic.height / 360000, pw - 1.2, 3.4,
             [(body, 17, BODY)], line=0.97)
    return y + 14.2


def operations(slide, y0):
    section(slide, y0, "Daily forecast cycle and digital-twin maturity")
    y = y0 + 2.2
    # maturity ladder
    steps = [("L1", "Calibrated model", "reached", GREEN),
             ("L2", "Executable replica", "reached", GREEN),
             ("L3", "Continuous comparison with data", "under way", AMBER),
             ("L4", "Operational forecast", "daily since 27 Nov 2026", DEEP)]
    for i, (lv, lab, st, col) in enumerate(steps):
        yy = y + i * 1.45
        d = box(slide, M, yy, 1.2, 1.2, col, shape=MSO_SHAPE.OVAL)
        tf = d.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = lv
        r.font.size = Pt(16)
        r.font.bold = True
        r.font.color.rgb = WHITE
        r.font.name = TEXT
        text(slide, M + 1.6, yy + 0.08, 9.6, 1.2, [(lab, 19, NAVY, True)])
        text(slide, M + 11.3, yy + 0.12, 6.5, 1.2, [(st, 17, col, True)])
    # chain
    q = 5.0
    ph = 5.9
    qx = W - M - q
    shot = A / "portal_wetwise_2026-12.png"
    iw, ih = Image.open(shot).size
    px = qx - 0.5 - ph * iw / ih
    tx = M + 18.4
    text(slide, tx, y - 0.1, px - 0.7 - tx, 6.2,
         [[("A daily cycle, forced by the CMEMS Mediterranean forecast and a "
            "numerical weather forecast, runs the canopy and wave configuration from "
            "two days back to two days ahead in about 45 min on eight partitions and "
            "publishes the fields on the WetWise portal (EDITO).", 17, BODY)],
          [("Water level at AltaVilaEst, 26 November to 5 December 2026, has a "
            "correlation of 0.90 and an RMSE of 3.9 cm.", 17, BODY)],
          [("Further applications include lagoon renewal (e-folding time 31–44 d), "
            "the sources of turbidity events and the transfer of the chain to the "
            "harbours of Valletta, Malta.", 17, BODY)]],
         space_after=5, line=0.96)
    picture(slide, shot, px, y, h=ph)
    picture(slide, A / "qr_portal.png", qx, y, w=q)
    text(slide, qx, y + q + 0.15, q, 0.8,
         [("WetWise portal", 15, MUTED, False, True)], align=PP_ALIGN.CENTER)


def logo(slide, fn, x, y, w, h):
    """Logo fitted inside its box of the source poster, aspect preserved."""
    iw, ih = Image.open(A / fn).size
    if iw / ih > w / h:
        picture(slide, A / fn, x, y + (h - w * ih / iw) / 2, w=w)
    else:
        picture(slide, A / fn, x + (w - h * iw / ih) / 2, y, h=h)


def footer(slide, lay):
    box(slide, 0, 76.0, W, 0.08, EDGE)
    for fn, (x, y, w, h) in lay.items():
        if fn != "logo_1.png":
            logo(slide, fn, x, y, w, h)


def main():
    lay = prepare_assets()
    prs = Presentation()
    prs.slide_width = Cm(W)
    prs.slide_height = Cm(H)
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    header(slide, lay)
    y0 = 16.2
    hh = hero(slide, y0)
    right_column(slide, M + HERO_W + 1.2, y0, W - 2 * M - HERO_W - 1.2, y0 + hh)
    yb = results(slide, y0 + hh + 0.8)
    operations(slide, yb + 0.8)
    footer(slide, lay)
    prs.save(str(OUT))
    print(OUT, f"hero ends at {y0 + hh:.1f} cm, results end at {yb:.1f} cm")


if __name__ == "__main__":
    main()
