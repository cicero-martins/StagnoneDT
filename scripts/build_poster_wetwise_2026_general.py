"""WETWISE poster for a general audience, 60 x 80 cm portrait.

Companion of build_poster_wetwise_2026.py (technical version), whose helpers,
palette, funding strip and partner logos it reuses. The hero image is the same,
the result panels come from scripts/figure_poster_general.py and the text
addresses readers outside coastal engineering.

Output: docs/poster/wetwise_poster_stagnone_2026_general.pptx
"""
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
            picture(slide, A / fn, x, y, w, h)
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
    pic = picture(slide, A / "hero_currents.png", M, y0, w=HERO_W)
    cap = box(slide, M + 0.5, y0 + 0.5, 8.4, 7.7, NAVY)
    alpha(cap, 0.72)
    text(slide, M + 1.0, y0 + 0.9, 7.4, 8.0,
         [[("Currents at the surface", 22, WHITE, True)],
          [("Computed by the model for the night of 9 July 2025, under "
            "north-westerly wind, over a Sentinel-2 satellite image of the lagoon "
            "(modified Copernicus Sentinel data). Brighter and thicker lines "
            "mark faster water.", 17, PALE)]], space_after=4, line=0.95)
    return pic.height / 360000


def loop_diagram(slide, x, y, w):
    """Measure, simulate, compare and forecast as a chain of four boxes."""
    steps = [("Measure", "water level, wind, drifters and satellite images", GREEN),
             ("Simulate", "a 3D model of currents and waves that includes the "
              "seagrass", DEEP),
             ("Compare", "the model against the measurements, every day", AMBER),
             ("Forecast", "two days ahead, published on the web", CANOPY)]
    gap = 0.9
    bw = (w - 3 * gap) / 4
    bh = 4.4
    for i, (head, body, col) in enumerate(steps):
        bx = x + i * (bw + gap)
        box(slide, bx, y, bw, 1.3, col, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.18)
        text(slide, bx, y + 0.08, bw, 1.2, [(head, 22, WHITE, True)],
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        box(slide, bx, y + 1.45, bw, bh - 1.45, MIST, line=EDGE,
            shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08)
        text(slide, bx + 0.35, y + 1.75, bw - 0.7, bh - 1.9, [(body, 19, BODY)],
             align=PP_ALIGN.CENTER, line=0.95)
        if i < 3:
            a = box(slide, bx + bw + 0.12, y + 0.3, gap - 0.24, 0.7, MUTED,
                    shape=MSO_SHAPE.RIGHT_ARROW)
    return y + bh


def right_column(slide, x, y0, w, y1):
    section(slide, y0, "The lagoon and the project", x=x, w=w)
    y = y0 + 2.3
    sg_h = 17.0
    sg = picture(slide, A / "seagrass_rf.png", x, y, h=sg_h)
    sgw = sg.width / 360000
    sg.left = Cm(x + w - sgw)
    tw = w - sgw - 0.9
    text(slide, x, y, tw, sg_h,
         [[("The Stagnone di Marsala, on the western tip of Sicily, is a lagoon of "
            "about 20 km² and about 1 m mean depth, sheltered from the open sea by "
            "Isola Grande and connected to it by two inlets. It surrounds the "
            "island of Mozia, site of a Phoenician settlement, is bordered by salt "
            "pans and is protected as a nature reserve and a Natura 2000 site.",
            19, BODY)],
          [("Meadows of the seagrasses ", 21, BODY),
           ("Posidonia oceanica", 21, BODY, False, True),
           (" and ", 21, BODY), ("Cymodocea nodosa", 21, BODY, False, True),
           (" cover most of its floor. Satellite monitoring by Maltese and "
            "co-authors (2025) records a reduction of about 75% in the extent of "
            "the Posidonia atolls and reefs of the lagoon between 2003 and 2024.",
            19, BODY)],
          [("Within the Interreg VI-A Italia–Malta project WETWISE, the "
            "Dipartimento di Ingegneria of the Università degli Studi di Palermo "
            "is building a digital twin of the lagoon, a numerical model kept in "
            "step with field measurements and run every day to forecast its water "
            "level, currents and waves.", 21, BODY)]],
         space_after=10, line=1.0)
    facts = [("20 km²", "lagoon area"), ("~1 m", "mean depth"),
             ("35", "GPS drifters, July 2025"), ("daily", "forecasts since 27 Nov 2026")]
    fw = (tw - 0.8) / 2
    for i, (big, lab) in enumerate(facts):
        fx = x + (i % 2) * (fw + 0.8)
        fy = y + 12.9 + (i // 2) * 5.0
        box(slide, fx, fy, fw, 4.4, MIST, line=EDGE, shape=MSO_SHAPE.ROUNDED_RECTANGLE,
            radius=0.08)
        text(slide, fx, fy + 0.45, fw, 2.2, [(big, 46, DEEP, True, False, HEAD)],
             align=PP_ALIGN.CENTER)
        text(slide, fx + 0.4, fy + 2.85, fw - 0.8, 1.3, [(lab, 19, BODY)],
             align=PP_ALIGN.CENTER)
    ly = y + sg_h + 0.3
    for i, (lab, col) in enumerate((("Posidonia", RGBColor(0x1B, 0x7A, 0x52)),
                                    ("Cymodocea", RGBColor(0x7F, 0xC9, 0xA0)),
                                    ("sand", RGBColor(0xE3, 0xD3, 0xA8)),
                                    ("rock", RGBColor(0x9D, 0x9A, 0x94)))):
        cx = x + w - sgw + (i % 2) * 4.6
        cy = ly + (i // 2) * 0.8
        box(slide, cx, cy + 0.12, 0.5, 0.5, col)
        text(slide, cx + 0.7, cy, 3.8, 0.8, [(lab, 16, BODY, False, i < 2)])
    text(slide, x + w - sgw, ly + 1.7, sgw, 1.6,
         [("Seabed of the lagoon mapped from PlanetScope satellite images "
           "(August 2023).", 15, MUTED, False, True)], line=0.95)
    yd = y1 - 1.3 - 4.4
    text(slide, x, yd, w, 1.0, [("How the digital twin works", 24, NAVY, True,
                                 False, HEAD)])
    loop_diagram(slide, x, yd + 1.3, w)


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
    ph = 4.3
    qx = W - M - q
    pwid = ph * 1254 / 846
    px = qx - 0.6 - pwid
    tw = px - 0.9 - M
    text(slide, M, y - 0.05, tw, 5.4,
         [[("Every day the model runs automatically with the latest sea forecast of "
            "the Copernicus Marine Service and a high-resolution weather forecast, "
            "and publishes two days of water level, currents and waves on the "
            "WetWise portal.", 19, BODY)],
          [("The same tools serve studies of how long the lagoon takes to renew "
            "its water (about 30 to 45 days), of the origin of turbid water, and "
            "the extension of the approach to the harbours of Valletta, Malta.",
            19, BODY)]],
         space_after=8, line=0.98)
    picture(slide, A / "portal_map.png", px, y, h=ph)
    picture(slide, A / "qr_portal.png", qx, y, w=q)
    text(slide, qx - 0.4, y + q + 0.1, q + 0.8, 0.8,
         [("WetWise portal", 15, MUTED, False, True)], align=PP_ALIGN.CENTER)


def main():
    lay = base.prepare_assets()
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
    base.footer(slide, lay)
    prs.save(str(OUT))
    print(OUT, f"hero ends at {y0 + hh:.1f} cm, results end at {yb:.1f} cm")


if __name__ == "__main__":
    main()
