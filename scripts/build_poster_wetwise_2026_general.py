"""WETWISE poster for a general audience, 60 x 80 cm portrait.

Companion of build_poster_wetwise_2026.py (technical version), whose helpers,
palette, funding strip and partner logos it reuses. The result panels come from scripts/figure_poster_general.py and the text
addresses readers outside coastal engineering. The hero shows 6 July 2025
23:00 (hero_currents_0706_23.png, see figure_poster_hero.py), and the portal
screenshot is portal_wetwise_2026-12.png.

Output: docs/poster/wetwise_poster_stagnone_2026_general.pptx
"""
from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Cm, Pt

import build_poster_wetwise_2026 as base
from build_poster_wetwise_2026 import (A, BODY, CANOPY, DEEP, EDGE, GREEN, AMBER,
                                       HEAD, HERO_W, M, MIST, MUTED, NAVY, TEAL,
                                       TEXT, WHITE, H, W, alpha, box, picture,
                                       section, text)

OUT = base.ROOT / "docs" / "poster" / "wetwise_poster_stagnone_2026_general.pptx"
SKY = RGBColor(0x1F, 0x8F, 0xC4)
PALE = RGBColor(0xE6, 0xEE, 0xF4)


def header(slide, lay):
    for fn, (x, y, w, h) in lay.items():
        if fn == "logo_1.png":
            base.logo(slide, fn, x, y, w, h)
    box(slide, 0, 6.8, W, 8.6, NAVY)
    text(slide, M, 7.5, W - 2 * M, 2.6,
         [("A digital twin of the Stagnone di Marsala lagoon", 60, WHITE, True,
           False, HEAD)], space_after=0)
    text(slide, M, 10.2, W - 2 * M, 2.0,
         [("Seagrass meadows, currents and daily forecasts in a protected "
           "lagoon of western Sicily", 34, TEAL, False, False, HEAD)],
         space_after=0)
    text(slide, M, 12.4, W - 2 * M, 2.4,
         [[("Mauro De Marchis, Cicero Martins Jr., Giuseppe Ciraolo", 28, WHITE, True)],
          [("Dipartimento di Ingegneria, Università degli Studi di Palermo", 22,
            RGBColor(0xC9, 0xD6, 0xE2))]], space_after=2)


def hero(slide, y0):
    pic = picture(slide, A / "hero_currents_0706_23.png", M, y0, w=HERO_W)
    cap = box(slide, M + 0.5, y0 + 0.5, 8.4, 9.2, NAVY)
    alpha(cap, 0.72)
    text(slide, M + 1.0, y0 + 0.9, 7.4, 8.6,
         [[("Currents at the surface", 22, WHITE, True)],
          [("Computed by the model for 6 July 2025 at 23:00 UTC, under a light "
            "wind, over a Sentinel-2 satellite image (modified Copernicus "
            "Sentinel data). Colour gives the speed inside the lagoon and white "
            "lines the direction of the flow, which turns around Mozia and "
            "speeds up between Isola Grande and the mainland.", 17, PALE)]],
         space_after=4, line=0.95)
    return pic.height / 360000


def locator_map():
    """Panel (a) of the study-area figure of the manuscript, with its Italy
    inset, without the axes and without the label of the panel (b) box."""
    out = A / "locator_domain.png"
    if not out.exists():
        im = Image.open(base.ROOT / "manuscript_v3/figures/study_area_stagnone.png").convert("RGB")
        ImageDraw.Draw(im).rectangle((1585, 712, 1700, 785), fill=(231, 230, 225))
        im.crop((202, 89, 1746, 1276)).save(out)
    return out


def chain(slide, x, y, w, h):
    """Measure, simulate, compare and forecast as a column of four boxes."""
    steps = [("Measure", "water level, wind, drifters and satellite images", GREEN),
             ("Simulate", "currents and waves in 3D, with the seagrass meadows", DEEP),
             ("Compare", "the model against the measurements", AMBER),
             ("Forecast", "two days ahead, every day, on the web portal", CANOPY)]
    gap = 0.45
    bh = (h - 3 * gap) / 4
    for i, (head, body, col) in enumerate(steps):
        by = y + i * (bh + gap)
        box(slide, x, by, w, bh, col, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12)
        text(slide, x + 0.5, by + 0.3, w - 1.0, bh - 0.5,
             [[(head, 22, WHITE, True)], [(body, 17, WHITE)]], space_after=2,
             line=0.95, anchor=MSO_ANCHOR.MIDDLE)


def right_column(slide, x, y0, w, y1):
    section(slide, y0, "The lagoon", x=x, w=w)
    y = y0 + 2.3
    ih = 11.3
    sg = picture(slide, A / "seagrass_rf.png", x, y, h=ih)
    sgw = sg.width / 360000
    sg.left = Cm(x + w - sgw)
    loc = picture(slide, locator_map(), x, y, h=ih)
    lw = loc.width / 360000
    loc.left = Cm(x + w - sgw - 0.5 - lw)
    tw = w - sgw - lw - 1.4
    text(slide, x, y - 0.1, tw, ih,
         [[("The Stagnone di Marsala, at the western tip of Sicily, is a shallow "
            "lagoon of about 20 km² around the island of Mozia, protected as a "
            "nature reserve and a Natura 2000 site.", 19, BODY)],
          [("Meadows of the seagrasses ", 19, BODY),
           ("Posidonia oceanica", 19, BODY, False, True),
           (" and ", 19, BODY), ("Cymodocea nodosa", 19, BODY, False, True),
           (" cover most of its floor.", 19, BODY)]],
         space_after=10, line=1.0)
    ly = y + ih - 2.75
    text(slide, x, ly, tw, 0.9,
         [("Seabed classes, right, mapped from PlanetScope images (2023)", 15,
           MUTED, False, True)], line=0.95)
    for i, (lab, col) in enumerate((("Posidonia", RGBColor(0x1B, 0x7A, 0x52)),
                                    ("Cymodocea", RGBColor(0x7F, 0xC9, 0xA0)),
                                    ("sand", RGBColor(0xE3, 0xD3, 0xA8)),
                                    ("rock", RGBColor(0x9D, 0x9A, 0x94)))):
        cx = x + (i % 2) * 5.6
        cy = ly + 1.15 + (i // 2) * 0.85
        box(slide, cx, cy + 0.12, 0.5, 0.5, col)
        text(slide, cx + 0.7, cy, 4.6, 0.8, [(lab, 17, BODY, False, i < 2)])
    yd = y + ih + 0.8
    section(slide, yd, "The digital twin", x=x, w=w)
    yy = yd + 2.3
    cw = 8.4
    sw = w - cw - 0.6
    shot = picture(slide, A / "portal_wetwise_2026-12.png", x, yy, w=sw)
    sh = shot.height / 360000
    chain(slide, x + sw + 0.6, yy, cw, sh)
    text(slide, x, yy + sh + 0.2, sw, 1.4,
         [("WetWise portal with the July 2025 hindcast, showing water level and "
           "surface currents over the lagoon and the record of the northern inlet "
           "gauge against the model.", 15, MUTED, False, True)], line=0.95)
    return yy + sh + 1.4


CARDS = [
    ("Seagrass steers the currents", CANOPY, "gen_drifter.png",
     "In July 2025, 35 GPS drifters were released in the lagoon and followed for "
     "up to seven hours. The model that includes the seagrass reproduces their "
     "paths more closely, and the agreement score rises on average from 0.62 to "
     "0.74 on a scale where 1 is a perfect track. The map shows one drifter "
     "north of Mozia."),
    ("Slower water under the canopy", CANOPY, "gen_profile.png",
     "The leaves hold back the lower part of the water column while the surface "
     "keeps moving. Without seagrass the model gives a surface current about "
     "twice as fast as the current near the bed, and with the meadow almost five "
     "times as fast. Floating material follows the surface layer, so the meadow "
     "shapes the paths it takes."),
    ("Forecasts checked against measurements", SKY, "gen_forecast.png",
     "Water level at the AltaVilaEst station inside the lagoon, 26 November to "
     "5 December 2026, measured and computed in the configuration of the daily "
     "cycle. The model follows the tide and the slower changes driven by the "
     "weather, with a root-mean-square difference of 3.9 cm."),
]


def results(slide, y0):
    section(slide, y0, "What the measurements and the model show")
    n = len(CARDS)
    gap = 0.9
    pw = (W - 2 * M - (n - 1) * gap) / n
    y = y0 + 2.3
    ch = 15.6
    for i, (title, col, fig, body) in enumerate(CARDS):
        cx = M + i * (pw + gap)
        box(slide, cx, y, pw, ch, MIST, line=EDGE, shape=MSO_SHAPE.ROUNDED_RECTANGLE,
            radius=0.03)
        text(slide, cx + 0.7, y + 0.45, pw - 1.4, 1.2, [(title, 25, col, True, False, HEAD)])
        pic = picture(slide, A / fig, cx + (pw - 17.0) / 2, y + 1.9, w=17.0)
        text(slide, cx + 0.7, y + 2.25 + pic.height / 360000, pw - 1.4, 7.0,
             [(body, 19, BODY)], line=0.98)
    return y + ch


def operations(slide, y0):
    section(slide, y0, "From research to a daily service")
    y = y0 + 2.3
    q = 4.3
    qx = W - M - q
    text(slide, M, y - 0.05, qx - 1.0 - M, q,
         [[("Every day the model runs automatically with the latest sea forecast of "
            "the Copernicus Marine Service and a high-resolution weather forecast, "
            "and publishes two days of water level, currents and waves on the "
            "WetWise portal (QR code).", 19, BODY)],
          [("The same tools serve studies of how long the lagoon takes to renew "
            "its water (about 30 to 45 days), of the origin of turbid water, and "
            "the extension of the approach to the harbours of Valletta, Malta.",
            19, BODY)]],
         space_after=8, line=0.98)
    picture(slide, A / "qr_portal.png", qx, y, w=q)


def main():
    lay = base.prepare_assets()
    prs = Presentation()
    prs.slide_width = Cm(W)
    prs.slide_height = Cm(H)
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    header(slide, lay)
    y0 = 16.2
    hh = hero(slide, y0)
    yr = right_column(slide, M + HERO_W + 1.2, y0, W - 2 * M - HERO_W - 1.2, y0 + hh)
    yb = results(slide, max(y0 + hh, yr) + 0.8)
    operations(slide, yb + 0.8)
    base.footer(slide, lay)
    prs.save(str(OUT))
    print(OUT, f"hero ends at {y0 + hh:.1f} cm, right column at {yr:.1f} cm, results end at {yb:.1f} cm")


if __name__ == "__main__":
    main()
