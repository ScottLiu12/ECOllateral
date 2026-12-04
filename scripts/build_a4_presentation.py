# ruff: noqa: E501
"""Build the 5-minute Final Presentation PowerPoint (.pptx) for CSCI 4150.

Creates an 8-slide 16:9 widescreen presentation with:
- Embedded 44-second 1280x720 H.264 demo video on Slide 5 (plays offline on TA laptop)
- Clickable public GitHub repository link and no-login demo URLs on Slides 1, 5, and 8
- High-DPI vector-rendered architecture, backtest/LOHO, and error-analysis figures
- Full timed speaker notes in every slide for the 5-minute talk + 1-minute Q&A

Outputs:
- ``output/ecollateral-final-presentation.pptx``
- ``docs/a4/ecollateral-final-presentation.pptx``
"""

from __future__ import annotations

import shutil
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = PROJECT_ROOT / "tmp" / "slide-figs"
DEMO_MP4 = PROJECT_ROOT / "docs" / "a4" / "demo" / "ecollateral-demo.mp4"
DEMO_POSTER = PROJECT_ROOT / "docs" / "a4" / "demo" / "demo-poster.png"
OUT_PPTX = PROJECT_ROOT / "output" / "ecollateral-final-presentation.pptx"
DOC_PPTX = PROJECT_ROOT / "docs" / "a4" / "ecollateral-final-presentation.pptx"

GITHUB_URL = "https://github.com/ScottLiu12/ECOllateral"
LIVE_DEMO_URL = "https://raw.githack.com/ScottLiu12/ECOllateral/main/src/web/index.html"
VIDEO_URL = "https://github.com/ScottLiu12/ECOllateral/blob/main/docs/a4/demo/ecollateral-demo.mp4"

# Palette matching ECOllateral paper & web explorer
NAVY_DARK = RGBColor(11, 37, 51)  # #0B2533
SLATE_DARK = RGBColor(15, 23, 42)  # #0F172A
SLATE_MUTED = RGBColor(71, 85, 105)  # #475569
TEAL = RGBColor(15, 107, 114)  # #0F6B72
TEAL_LIGHT = RGBColor(232, 245, 245)  # #E8F5F5
BLUE = RGBColor(43, 91, 132)  # #2B5B84
AMBER = RGBColor(200, 109, 31)  # #C86D1F
AMBER_LIGHT = RGBColor(254, 246, 236)  # #FEF6EC
CRIMSON = RGBColor(168, 50, 50)  # #A83232
CRIMSON_LIGHT = RGBColor(254, 242, 242)
BG_LIGHT = RGBColor(248, 250, 252)  # #F8FAFC
WHITE = RGBColor(255, 255, 255)
BORDER = RGBColor(203, 213, 225)  # #CBD5E1
LINK_CYAN = RGBColor(125, 211, 252)  # #7DD3FC
LINK_BLUE = RGBColor(14, 116, 144)  # #0E7490

FONT = "Segoe UI"


def _set_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_rect(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    fill: RGBColor = WHITE,
    line: RGBColor | None = BORDER,
    line_pt: float = 0.75,
    rounded: bool = False,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded:
        shape.adjustments[0] = 0.04
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(line_pt)
    return shape


def _add_text(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    *,
    size: float = 14,
    bold: bool = False,
    italic: bool = False,
    color: RGBColor = SLATE_DARK,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    return box


def _add_link_line(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    prefix: str,
    label: str,
    url: str,
    *,
    size: float = 11.5,
    prefix_color: RGBColor = SLATE_MUTED,
    link_color: RGBColor = LINK_BLUE,
    align: PP_ALIGN = PP_ALIGN.LEFT,
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_top = Inches(0.01)
    p = tf.paragraphs[0]
    p.alignment = align
    r1 = p.add_run()
    r1.text = prefix
    r1.font.name = FONT
    r1.font.size = Pt(size)
    r1.font.bold = True
    r1.font.color.rgb = prefix_color
    r2 = p.add_run()
    r2.text = label
    r2.font.name = FONT
    r2.font.size = Pt(size)
    r2.font.underline = True
    r2.font.color.rgb = link_color
    r2.hyperlink.address = url
    return box


def _add_bullets(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    items: list[tuple[str, str]],
    *,
    size: float = 13.0,
    lead_color: RGBColor = SLATE_DARK,
    body_color: RGBColor = SLATE_MUTED,
    space_after: float = 6,
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.15
        r0 = p.add_run()
        r0.text = "•  "
        r0.font.name = FONT
        r0.font.size = Pt(size)
        r0.font.bold = True
        r0.font.color.rgb = TEAL
        if lead:
            r1 = p.add_run()
            r1.text = lead + " "
            r1.font.name = FONT
            r1.font.size = Pt(size)
            r1.font.bold = True
            r1.font.color.rgb = lead_color
        r2 = p.add_run()
        r2.text = body
        r2.font.name = FONT
        r2.font.size = Pt(size)
        r2.font.color.rgb = body_color
    return box


def _add_header(slide, kicker: str, title: str, slide_num: int, total: int = 8) -> None:
    _set_bg(slide, BG_LIGHT)
    # Top accent bar
    _add_rect(slide, 0, 0, 13.333, 0.08, fill=TEAL, line=None)
    _add_text(slide, 0.55, 0.22, 6.0, 0.28, kicker.upper(), size=10.5, bold=True, color=TEAL)
    _add_text(slide, 0.55, 0.48, 11.4, 0.52, title, size=23, bold=True, color=SLATE_DARK)
    # Divider line
    _add_rect(slide, 0.55, 1.05, 12.23, 0.015, fill=BORDER, line=None)
    # Subtle footer
    _add_text(
        slide,
        0.55,
        7.12,
        8.5,
        0.26,
        "ECOllateral  |  CSCI 4150 Final Presentation  |  github.com/ScottLiu12/ECOllateral",
        size=9.5,
        color=SLATE_MUTED,
    )
    _add_text(
        slide,
        11.6,
        7.12,
        1.18,
        0.26,
        f"{slide_num} / {total}",
        size=9.5,
        bold=True,
        color=SLATE_MUTED,
        align=PP_ALIGN.RIGHT,
    )


def _add_card(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    accent: RGBColor = TEAL,
    bg: RGBColor = WHITE,
) -> None:
    _add_rect(slide, x, y, w, h, fill=bg, line=BORDER, line_pt=0.8, rounded=True)
    _add_rect(slide, x + 0.01, y + 0.01, w - 0.02, 0.07, fill=accent, line=None)
    _add_text(slide, x + 0.16, y + 0.14, w - 0.32, 0.34, title, size=14, bold=True, color=accent)


def _set_notes(slide, text: str) -> None:
    notes_slide = slide.notes_slide
    notes_slide.notes_text_frame.text = text


def build_presentation() -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: HERO TITLE & ACCESSIBLE LINKS (0:00 - 0:20)
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    _set_bg(s1, NAVY_DARK)
    _add_rect(s1, 0, 0, 13.333, 0.10, fill=TEAL, line=None)
    _add_rect(s1, 0.65, 0.72, 2.75, 0.34, fill=TEAL, line=None, rounded=True)
    _add_text(
        s1,
        0.65,
        0.74,
        2.75,
        0.30,
        "CSCI 4150  •  FINAL PROJECT",
        size=11,
        bold=True,
        color=WHITE,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )

    _add_text(s1, 0.65, 1.25, 6.2, 0.85, "ECOllateral", size=44, bold=True, color=WHITE)
    _add_text(
        s1,
        0.65,
        2.15,
        6.1,
        1.15,
        "A Physics-Bounded, Conformal, and Geographically Grounded Prototype for Data Center Cooling-Water Estimation",
        size=19,
        bold=False,
        color=RGBColor(226, 232, 240),
    )
    _add_text(
        s1,
        0.65,
        3.45,
        6.1,
        0.55,
        "Shaun  •  Troy  •  Scott Liu\nPath A: AI Prototype / System  |  December 3, 2026",
        size=13.5,
        color=RGBColor(148, 163, 184),
    )

    # Accessible public links box (crisp light card so native PowerPoint blue links have AAA contrast)
    _add_rect(
        s1,
        0.65,
        4.28,
        6.05,
        2.38,
        fill=TEAL_LIGHT,
        line=TEAL,
        line_pt=1.2,
        rounded=True,
    )
    _add_text(
        s1,
        0.85,
        4.40,
        5.65,
        0.30,
        "PUBLIC REPOSITORY & NO-LOGIN DEMO LINKS",
        size=10.5,
        bold=True,
        color=TEAL,
    )
    _add_link_line(
        s1,
        0.85,
        4.78,
        5.65,
        0.48,
        "GitHub Repo: ",
        "github.com/ScottLiu12/ECOllateral",
        GITHUB_URL,
        size=11.5,
        prefix_color=SLATE_DARK,
        link_color=LINK_BLUE,
    )
    _add_link_line(
        s1,
        0.85,
        5.34,
        5.65,
        0.50,
        "Live Static Web App: ",
        "raw.githack.com/.../src/web/index.html",
        LIVE_DEMO_URL,
        size=11.5,
        prefix_color=SLATE_DARK,
        link_color=LINK_BLUE,
    )
    _add_link_line(
        s1,
        0.85,
        5.90,
        5.65,
        0.50,
        "Demo Video (44s MP4): ",
        "github.com/.../docs/a4/demo/ecollateral-demo.mp4",
        VIDEO_URL,
        size=11.5,
        prefix_color=SLATE_DARK,
        link_color=LINK_BLUE,
    )

    # Right hero visual: snugly framed 16:9 screenshot of live web explorer
    _add_rect(s1, 7.05, 1.15, 5.75, 3.34, fill=WHITE, line=TEAL, line_pt=1.5, rounded=True)
    s1.shapes.add_picture(str(DEMO_POSTER), Inches(7.15), Inches(1.25), width=Inches(5.55))
    _add_text(
        s1,
        7.05,
        4.72,
        5.75,
        1.55,
        "Six U.S. data center hubs grounded in 2024–2026 USGS streamflow, NOAA weather/drought, ERA5 backfill, ACM e-Energy 2024 WUE curves, and six verified state water withdrawal statutes.",
        size=13.0,
        color=RGBColor(203, 213, 225),
    )

    _set_notes(
        s1,
        "[0:00–0:20 | Shaun] Hi everyone—we are Shaun, Troy, and Scott presenting ECOllateral. "
        "As hyperscale and AI data centers expand rapidly across the U.S., towns and utilities are "
        "asking a concrete question: how much local water will new cooling infrastructure evaporate, "
        "and what rules apply? Over the next five minutes we'll share how our system evolved from "
        "failures into a physics-bounded, conformal, and geographically grounded screening prototype.",
    )

    # =========================================================================
    # SLIDE 2: PROBLEM, IMPORTANCE & EVOLUTION STORY (0:20 - 0:55)
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    _add_header(
        s2,
        "1. Problem & Course Learning Story",
        "Why Cooling Water Matters — And How Failures Shaped ECOllateral",
        2,
    )

    # Top problem banner
    _add_rect(s2, 0.55, 1.20, 12.23, 1.42, fill=TEAL_LIGHT, line=TEAL, line_pt=1.0, rounded=True)
    _add_text(
        s2,
        0.78,
        1.30,
        11.8,
        0.28,
        "THE REAL-WORLD STAKES & EVIDENCE GAP",
        size=11.0,
        bold=True,
        color=TEAL,
    )
    _add_text(
        s2,
        0.78,
        1.60,
        11.8,
        0.96,
        "A single 40–100 MW evaporative data center can consume 200,000 to 1,000,000+ gallons/day during summer peaks. "
        "Municipal planners rarely see private facility water meters, black-box ML can output physically impossible or overconfident "
        "numbers, and LLM summaries risk hallucinating water laws. We deliberately scoped ECOllateral to what can be honestly grounded: "
        "daily on-site cooling consumption (MGD) paired with physical bounds, calibrated intervals, and verbatim state statutes.",
        size=11.8,
        color=SLATE_DARK,
    )

    # Three milestone evolution cards
    milestones = [
        (
            "Phase 1: A2 Prototype (Oct)",
            BLUE,
            [
                (
                    "Setup:",
                    "Seed-42 synthetic data (5–80 MW), 60/20/20 split, FAISS + fictional permits.",
                ),
                (
                    "Failure Found:",
                    "Selection & calibration reused the same 20% split → ~88% coverage (missed 90%).",
                ),
                (
                    "Failure Found:",
                    "Biased donor gauge dropped spatial missingness stability to 60.3%.",
                ),
                ("Decision:", "Split calibration cleanly; drop FAISS native dependency."),
            ],
        ),
        (
            "Phase 2: A3 Readiness (Nov)",
            AMBER,
            [
                (
                    "Fix:",
                    "Disjoint chronological 60/15/10/15 split + training-only imputer + date manifests.",
                ),
                (
                    "Verification:",
                    "20/20 frozen behavior contracts (F01–F20) & 4 red-team probes (R01–R04).",
                ),
                (
                    "Failure Found:",
                    "Live July 2024 Potomac flow exceeded synthetic range; R02 warned on 10,000 MW.",
                ),
                (
                    "Decision:",
                    "Separate environment vs. model provenance; keep human oversight gate.",
                ),
            ],
        ),
        (
            "Phase 3: Final A4 System (Dec)",
            TEAL,
            [
                (
                    "Real Grounding:",
                    "6 U.S. hubs (2024–2026 USGS/NOAA/ERA5) + 6 verified state statutes.",
                ),
                (
                    "Model Upgrade:",
                    "Trained on 2019–2022 ACM e-Energy WUE curves (5–200 MW); unseen 2023 backtest.",
                ),
                (
                    "New Audits:",
                    "6-fold Leave-One-Hub-Out spatial CV & 2025–2026 observed-weather check.",
                ),
                (
                    "Delivery:",
                    "Zero-backend static Leaflet web explorer; removed misleading air-cooled toggle.",
                ),
            ],
        ),
    ]
    for i, (m_title, col, bullets) in enumerate(milestones):
        cx = 0.55 + i * 4.18
        _add_card(s2, cx, 2.78, 3.88, 4.12, m_title, accent=col)
        _add_bullets(s2, cx + 0.14, 3.30, 3.60, 3.50, bullets, size=11.6, space_after=6)

    # Connecting arrows between phase cards
    for ax in (4.46, 8.64):
        arr = s2.shapes.add_shape(
            MSO_SHAPE.RIGHT_ARROW, Inches(ax), Inches(4.55), Inches(0.24), Inches(0.32)
        )
        arr.fill.solid()
        arr.fill.fore_color.rgb = TEAL
        arr.line.fill.background()

    _set_notes(
        s2,
        "[0:20–0:55 | Scott] Why does this matter? A single 40 to 100 MW facility can evaporate "
        "hundreds of thousands of gallons of local water daily—yet town planners rarely have access "
        "to private utility meters or trustworthy screening tools. Our biggest course lesson was "
        "letting empirical failures drive scope and design across three iterations: in A2, our "
        "60/20/20 split leaked calibration into selection and missed 90% coverage, and a biased "
        "donor broke spatial filling at 60.3%. In A3, we fixed the split to disjoint 60/15/10/15 "
        "dates, ran 20 behavior contracts and 4 red-team probes, and saw real Potomac flow trigger "
        "extrapolation warnings. By A4, we scaled to six real U.S. hubs across 2024–2026 with "
        "verified state statutes, ACM e-Energy WUE training, and unseen spatial/temporal audits.",
    )

    # =========================================================================
    # SLIDE 3: HYBRID SYSTEM DESIGN (0:55 - 1:35)
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    _add_header(
        s3,
        "2. System Design & Architecture",
        "Hybrid ML + Symbolic Physics + Conformal + Pre-Filtered Grounding",
        3,
    )

    # Center architecture figure
    _add_rect(s3, 0.55, 1.18, 12.23, 4.52, fill=WHITE, line=BORDER, line_pt=0.8, rounded=True)
    s3.shapes.add_picture(
        str(FIG_DIR / "fig1.png"), Inches(2.58), Inches(1.24), height=Inches(4.40)
    )

    # Bottom 4 design justification cards
    pillars = [
        (
            "1. Agency Ingestion",
            TEAL,
            "USGS discharge (cfs→MGD), NOAA GSOD + Stull wet-bulb + ERA5 backfill, NOAA PDSI.",
        ),
        (
            "2. Per-Tech Trees + PI",
            BLUE,
            "60/15/10/15 split; RF won Cooling Tower, XGBoost won Direct Evap; disjoint 10% conformal.",
        ),
        (
            "3. Symbolic Bounds",
            AMBER,
            "Latent-heat ceiling h_fg(T_wb)=2501−2.361T; clips [0, W_max], preserves raw_mgd + flags.",
        ),
        (
            "4. Zero-LLM Grounding",
            CRIMSON,
            "Deterministic HUC8/50 km filter BEFORE TF-IDF rank → verbatim quotes, 0 legal guessing.",
        ),
    ]
    for i, (ptitle, col, pbody) in enumerate(pillars):
        px = 0.55 + i * 3.10
        _add_card(s3, px, 5.82, 2.93, 1.18, ptitle, accent=col)
        _add_text(s3, px + 0.14, 6.26, 2.65, 0.68, pbody, size=10.3, color=SLATE_MUTED)

    _set_notes(
        s3,
        "[0:55–1:35 | Shaun] Here is our final three-layer architecture. Layer 1 ingests real "
        "2024–2026 USGS streamflow, NOAA weather and PDSI drought scores, and Open-Meteo ERA5 "
        "backfill across six U.S. data center hubs alongside six verified state withdrawal statutes. "
        "Layer 2 runs per-technology tree regression on six features with a disjoint chronological "
        "60/15/10/15 split—interestingly, RandomForest beat XGBoost on real-weather cooling towers "
        "while XGBoost won direct evaporative. Every raw prediction passes through a symbolic "
        "latent-heat energy ceiling—retaining the raw value and emitting a flag whenever clipped—and "
        "split conformal adds a 90% interval from the untouched calibration split. In parallel, "
        "deterministic HUC8 filtering runs BEFORE TF-IDF ranking so we quote state regulations "
        "verbatim with zero LLM hallucination. Layer 3 serves FastAPI, a static web explorer, and a "
        "human oversight gate.",
    )

    # =========================================================================
    # SLIDE 4: SEMANTIC CHOICES & LOSS BOUNDARIES (1:35 - 2:15)
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    _add_header(
        s4, "3. Making Semantics Visible", "Where Meaning Is Preserved, Transformed, or Lost", 4
    )

    sem_cards = [
        (
            "Dual Provenance Separation",
            TEAL,
            TEAL_LIGHT,
            [
                (
                    "Choice:",
                    "Track environment_data_kind ('observed') separately from model_data_kind ('synthetic').",
                ),
                (
                    "Why:",
                    "ACM e-Energy 2024 WUE curves are weather-driven physical models, NOT private utility meters.",
                ),
                (
                    "Prevents:",
                    "Mistaking real weather inputs for validated real-facility field accuracy.",
                ),
            ],
        ),
        (
            "Units, Power & Scope Boundaries",
            BLUE,
            WHITE,
            [
                (
                    "Choice:",
                    "facility_mw = IT power (scaled by PUE=1.2); output = daily on-site cooling consumption (MGD).",
                ),
                (
                    "Change:",
                    "Removed air-cooled toggle from web UI so 0.000 MGD evap isn't read as zero total site use.",
                ),
                (
                    "Hazard Flagged:",
                    "Legacy field predicted_collateral_stress_mgd ≠ municipal reserve or ecosystem stress.",
                ),
            ],
        ),
        (
            "Geospatial & Aggregation Semantics",
            AMBER,
            AMBER_LIGHT,
            [
                (
                    "Choice:",
                    "Preserve zero-padded 8-char HUC8 strings, station IDs, quality flags & explicit 50 km click radius.",
                ),
                (
                    "Semantic Loss Found:",
                    "Evaluating discontinuous trees on monthly median T breaks down near T_wb ≈ 0°C (f(med(T)) ≠ med(f(T))).",
                ),
                ("Approximation:", "One gauge ≠ allocable supply; NOAA climate division ≠ HUC8."),
            ],
        ),
        (
            "Non-Interpretive Regulatory Text",
            CRIMSON,
            CRIMSON_LIGHT,
            [
                (
                    "Choice:",
                    "Extractive verbatim quoting with statute ID, section & official URL—zero generative LLM rewriting.",
                ),
                (
                    "Guardrail:",
                    "Empty matches emit no_regulatory_grounding; never borrow an out-of-area statute.",
                ),
                (
                    "Boundary:",
                    "Quoting a reporting threshold (e.g., 10,000 gal/day in VA) is evidence, never legal approval.",
                ),
            ],
        ),
    ]
    positions = [(0.55, 1.25), (6.78, 1.25), (0.55, 4.18), (6.78, 4.18)]
    for (cx, cy), (stitle, col, bg, bullets) in zip(positions, sem_cards, strict=True):
        _add_card(s4, cx, cy, 6.00, 2.72, stitle, accent=col, bg=bg)
        _add_bullets(s4, cx + 0.16, cy + 0.56, 5.68, 2.08, bullets, size=12.0, space_after=6)

    _set_notes(
        s4,
        "[1:35–2:15 | Troy] Naming XGBoost or TF-IDF doesn't explain semantics—meaning lives in "
        "how representations constrain interpretation. Four semantic choices define ECOllateral: "
        "First, dual provenance separates observed agency weather from synthetic modeled WUE targets "
        "so users never confuse an observed-input scenario with metered facility validation. Second, "
        "we enforce strict physical units—IT megawatts converted via PUE to on-site cooling MGD—and "
        "we actually removed the air-cooled UI toggle because showing 0 MGD evaporative use risked "
        "misleading users into thinking a site uses zero water. Third, we preserve zero-padded HUC8 "
        "IDs and station flags while surfacing a real semantic loss we discovered: feeding monthly "
        "median temperatures into a discontinuous tree distorts winter transitions around 0°C wet-bulb. "
        "Fourth, our regulatory layer quotes state statutes verbatim without parsing legal caps or "
        "implying compliance.",
    )

    # =========================================================================
    # SLIDE 5: EMBEDDED 44-SECOND DEMO VIDEO (2:15 - 3:05)
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    _add_header(
        s5,
        "4. Live Prototype Walkthrough (44-Second Demo)",
        "Interactive Six-Hub Explorer — Zero Backend, Zero API Keys",
        5,
    )

    # Main video frame on left
    _add_rect(s5, 0.55, 1.20, 8.95, 5.15, fill=SLATE_DARK, line=TEAL, line_pt=1.5, rounded=False)
    s5.shapes.add_movie(
        str(DEMO_MP4),
        Inches(0.62),
        Inches(1.27),
        width=Inches(8.81),
        height=Inches(4.96),
        poster_frame_image=str(DEMO_POSTER),
        mime_type="video/mp4",
    )

    # Right sidebar walkthrough checklist
    _add_card(s5, 9.70, 1.20, 3.08, 5.15, "What You'll See (44s)", accent=TEAL)
    _add_bullets(
        s5,
        9.84,
        1.72,
        2.80,
        4.50,
        [
            ("0–6s:", "6 observed U.S. hubs; N. Virginia 40 MW Tower (Jul) = 0.422 MGD."),
            ("6–13s:", "2023 Backtest tab: AI vs. unseen 2023 truth (12/12 in 90% band)."),
            ("13–20s:", "Scale load to 100 MW & toggle Direct Evaporative."),
            ("20–27s:", "Select Phoenix AZ → verbatim A.R.S. § 45-632 statute."),
            ("27–33s:", "Click >50 km away → explicit refusal banner."),
            ("33–39s:", "N. Virginia Jan → 2025/26 cold-snap cliff (0 MGD)."),
            ("39–44s:", "Dual provenance warnings + RF/XGBoost benchmark."),
        ],
        size=10.6,
        space_after=5,
    )

    # Bottom accessible fallback bar
    _add_rect(s5, 0.55, 6.46, 12.23, 0.54, fill=TEAL_LIGHT, line=TEAL, line_pt=0.8, rounded=True)
    _add_link_line(
        s5,
        0.72,
        6.56,
        6.2,
        0.34,
        "No-Login Web App: ",
        "raw.githack.com/ScottLiu12/ECOllateral/main/src/web/index.html",
        LIVE_DEMO_URL,
        size=10.5,
        prefix_color=SLATE_DARK,
        link_color=LINK_BLUE,
    )
    _add_link_line(
        s5,
        7.15,
        6.56,
        5.5,
        0.34,
        "Video Backup: ",
        "github.com/ScottLiu12/ECOllateral/.../ecollateral-demo.mp4",
        VIDEO_URL,
        size=10.5,
        prefix_color=SLATE_DARK,
        link_color=LINK_BLUE,
    )

    _set_notes(
        s5,
        "[2:15–3:05 | Shaun — PLAY EMBEDDED 44s VIDEO] Let's watch our 44-second walkthrough of "
        "the live static web explorer. We start in Northern Virginia—40 MW cooling tower in July "
        "estimates 0.422 MGD with its 90% range and physical limit. Switching to the 2023 Backtest "
        "tab compares our 2019–2022 model against unseen 2023 ground truth. Next we scale to 100 MW, "
        "switch to Direct Evaporative, click Phoenix Metro, and scroll to the verbatim Arizona "
        "statute. Clicking more than 50 km from any USGS gauge triggers an explicit refusal banner. "
        "Finally, switching Northern Virginia to January visually shows the 2025–2026 winter cold-snap "
        "cliff at 0 MGD, followed by our dual-provenance warnings and benchmark table.",
    )

    # =========================================================================
    # SLIDE 6: EVALUATION RESULTS — WHAT WORKED (3:05 - 3:45)
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    _add_header(
        s6,
        "5. Evaluation Results",
        "Strong In-Distribution Fit, Active Physics Clipping & Zero-Leak Grounding",
        6,
    )

    kpis = [
        (
            "0.0091 / 0.0080",
            "MGD 2023 Backtest MAE",
            "CT (96.6% cov.) & DE (85.9% cov.); >98% below median baseline (<0.05 target)",
            TEAL,
        ),
        (
            "55 / 452 (12.2%)",
            "DE Test Violations Clipped",
            "53 negative (<0) + 2 upper overshoots fixed by physics; cut MAE 0.0093→0.0090",
            AMBER,
        ),
        (
            "6 / 6 Exact, 0 Leaks",
            "Verified State Statutes",
            "100% top-1 verbatim match; 3/3 out-of-area HUCs returned empty + warning",
            BLUE,
        ),
        (
            "20/20 & 59/59 PASS",
            "Contracts & CI Suite",
            "Frozen F01–F20 contracts, R01/R03/R04 HTTP 422, Ruff + TypeScript clean",
            TEAL,
        ),
    ]
    for i, (num, label, sub, col) in enumerate(kpis):
        kx = 0.55 + i * 3.10
        _add_rect(s6, kx, 1.20, 2.93, 1.48, fill=WHITE, line=BORDER, line_pt=0.8, rounded=True)
        _add_rect(s6, kx + 0.01, 1.21, 2.91, 0.07, fill=col, line=None)
        _add_text(s6, kx + 0.12, 1.32, 2.69, 0.42, num, size=18.5, bold=True, color=col)
        _add_text(s6, kx + 0.12, 1.74, 2.69, 0.28, label, size=11, bold=True, color=SLATE_DARK)
        _add_text(s6, kx + 0.12, 2.02, 2.69, 0.60, sub, size=9.6, color=SLATE_MUTED)

    # Bottom Figure 2 (Backtest + LOHO)
    _add_rect(s6, 0.55, 2.84, 12.23, 4.14, fill=WHITE, line=BORDER, line_pt=0.8, rounded=True)
    s6.shapes.add_picture(
        str(FIG_DIR / "fig2.png"), Inches(1.22), Inches(2.90), height=Inches(3.98)
    )

    _set_notes(
        s6,
        "[3:05–3:45 | Scott] Looking at the numbers: across 504 unseen 2023 test points per "
        "technology, ECOllateral achieves 0.0091 MGD MAE for cooling towers and 0.0080 MGD for "
        "direct evaporative—over 98% better than median baselines and far below our 0.05 MGD target. "
        "Crucially, symbolic physics wasn't just cosmetic: raw XGBoost violated physical bounds on "
        "55 of 452 direct-evaporative test rows—53 negative outputs and 2 upper-bound overshoots—and "
        "clipping actively reduced MAE. Our verified state regulation store achieved 6/6 exact "
        "verbatim matches with zero cross-jurisdiction leaks, and all 20 behavioral contracts and "
        "59 automated CI tests pass. Yet look at panel (b) on the right: Leave-One-Hub-Out spatial "
        "testing immediately exposed where our model breaks.",
    )

    # =========================================================================
    # SLIDE 7: FAILURE DISCOVERY & HONEST ERROR ANALYSIS (3:45 - 4:25)
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    _add_header(
        s7,
        "6. Critical Reflection & Error Analysis",
        "High R² (>0.998) Hides Four Concrete Failure Modes",
        7,
    )

    # Left visual: Figure 3 (Heteroscedasticity & Cold-Snap Cliff)
    _add_rect(s7, 0.55, 1.22, 7.65, 5.72, fill=WHITE, line=BORDER, line_pt=0.8, rounded=True)
    s7.shapes.add_picture(str(FIG_DIR / "fig3.png"), Inches(0.68), Inches(1.98), width=Inches(7.38))
    _add_text(
        s7,
        0.72,
        1.32,
        7.30,
        0.58,
        "Left: MAE grows 4.9× from 10→150 MW while split conformal uses a single constant radius.\n"
        "Right: 2025 observed cold snaps in N. Virginia drop to 0 MGD across the T_wb < 0°C cliff.",
        size=11.0,
        bold=True,
        color=SLATE_MUTED,
    )
    _add_text(
        s7,
        0.72,
        5.95,
        7.30,
        0.88,
        "Key Insight: High R² mainly reflects linear load scaling (W ∝ MW). "
        "Errors concentrate exactly at regime boundaries—extreme heat, sub-freezing transitions, "
        "large capacities, and biased river gauges—where planners need accuracy most.",
        size=11.3,
        color=CRIMSON,
        bold=True,
    )

    # Right 4 failure callout cards
    failures = [
        (
            "1. Desert Shift (LOHO: 66.7%)",
            "Holding out Phoenix collapses DE 90% coverage from 86% → 66.7% (MAE 0.020 MGD); trees can't extrapolate outside climate hull.",
        ),
        (
            "2. Capacity Heteroscedasticity",
            "Constant conformal radius (±0.021 / ±0.018 MGD) over-covers 10 MW (98.6%) and under-covers 100–150 MW & 40 MW step (63.9%).",
        ),
        (
            "3. Freezing Economizer Cliff",
            "Top-5 2023 CT errors all hit Des Moines Feb (+0.594 MGD at 150 MW); NoVA & Ohio miss exclusively in Jan/Feb/Dec 2025–26 cold snaps.",
        ),
        (
            "4. Biased Donors & Open R02",
            "Biased gauge drops spatial imputation to 60.3%; streamflow/PDSI carry <0.3% WUE importance; R02 warns on 10,000 MW instead of refusing.",
        ),
    ]
    for i, (ftitle, fbody) in enumerate(failures):
        fy = 1.22 + i * 1.46
        _add_card(s7, 8.38, fy, 4.40, 1.34, ftitle, accent=CRIMSON, bg=CRIMSON_LIGHT)
        _add_text(s7, 8.54, fy + 0.50, 4.10, 0.78, fbody, size=10.5, color=SLATE_DARK)

    _set_notes(
        s7,
        "[3:45–4:25 | Troy] One of our biggest takeaways is that R-squared above 0.998 can be "
        "deeply misleading—it mostly reflects linear scaling with facility megawatts. Digging into "
        "residuals uncovered four real failure modes: First, in Leave-One-Hub-Out testing, holding "
        "out Phoenix collapsed direct-evaporative coverage to 66.7% because trees cannot extrapolate "
        "to an unseen desert climate. Second, a single additive conformal radius over-covers 10 MW "
        "sites and under-covers 100–150 MW sites and a 40 MW split boundary. Third, evaluating "
        "monthly median temperatures across the 0°C wet-bulb free-cooling cliff caused Des Moines's "
        "February spike and every 2025–2026 winter miss in Northern Virginia and Ohio. Fourth, "
        "biased donors drop spatial imputation to 60.3%, and red-team probe R02 showed 10,000 MW "
        "still warns instead of refusing.",
    )

    # =========================================================================
    # SLIDE 8: LIMITATIONS, RISKS, SOCIAL IMPLICATIONS & FINAL CLAIM (4:25 - 5:00)
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    _add_header(
        s8,
        "7. Limitations, Social Impact & Final Claim",
        "Responsible Boundaries, Community Impact & Next Steps",
        8,
    )

    # Left card: Limitations, Risks & Social Implications
    _add_card(
        s8, 0.55, 1.22, 5.95, 5.08, "Limitations, Risks & Social Implications", accent=CRIMSON
    )
    _add_bullets(
        s8,
        0.72,
        1.76,
        5.62,
        4.45,
        [
            (
                "No Private Utility Meters Yet:",
                "ACM e-Energy WUE curves are physical models; real blowdown chemistry, cycles & partial load remain unverified.",
            ),
            (
                "Component ≠ Regional Impact:",
                "Cooling MGD excludes municipal supply, competing uses, return flows, grid water, and river ecological needs.",
            ),
            (
                "Equity & Under-Monitored Basins:",
                "Sparse rural gauges & small hot-drought slices (14 CT, 8 DE rows) mean underrepresented towns bear hidden underprediction risk.",
            ),
            (
                "Privacy & Governance:",
                "Current tool uses public data locally; any future private facility logs require consent, de-identification, auth & audit logs.",
            ),
            (
                "Human Oversight Gate:",
                "Mandatory domain review of units, extrapolation, station match & current permits before siting or legal use.",
            ),
        ],
        size=11.6,
        space_after=7,
    )

    # Right top: Defensible Final Claim
    _add_card(s8, 6.75, 1.22, 6.03, 2.48, "Defensible Final Claim", accent=TEAL, bg=TEAL_LIGHT)
    _add_text(
        s8,
        6.92,
        1.72,
        5.70,
        1.88,
        "ECOllateral demonstrates that a hybrid tree + latent-heat + split-conformal + pre-filtered "
        "TF-IDF system estimates daily on-site cooling consumption with MAE < 0.01 MGD on held-out "
        "2022–2023 weather-driven WUE curves (5–200 MW), clips physical violations (55/452 DE rows), "
        "and retrieves verbatim state statutes with 0 cross-jurisdiction leaks.\n\n"
        "Where the claim stops: it does NOT establish metered-facility accuracy, 90% coverage in "
        "unseen desert climates or freezing transitions, municipal water adequacy, or legal compliance.",
        size=11.2,
        color=SLATE_DARK,
    )

    # Right bottom: Evidence-Motivated Next Steps
    _add_card(s8, 6.75, 3.84, 6.03, 2.46, "Evidence-Motivated Next Steps", accent=BLUE)
    _add_bullets(
        s8,
        6.92,
        4.34,
        5.70,
        1.88,
        [
            (
                "Metered Grouped Holdouts:",
                "Partner for daily metered facility logs + facility IDs.",
            ),
            ("Adaptive Conformal (CQR):", "Predict WUE (L/kWh) × MW to fix heteroscedasticity."),
            ("Daily-Before-Monthly:", "Score daily weather before aggregating (no freeze cliff)."),
            ("Close R02 & Water Balance:", "Hard HTTP 422 caps + municipal supply/return flows."),
        ],
        size=10.8,
        space_after=4,
    )

    # Bottom Q&A + Links Strip (light teal card so PowerPoint hyperlinks have crisp contrast)
    _add_rect(s8, 0.55, 6.45, 12.23, 0.56, fill=TEAL_LIGHT, line=TEAL, line_pt=1.0, rounded=True)
    _add_text(
        s8,
        0.75,
        6.57,
        3.2,
        0.34,
        "Thank you! Questions?",
        size=13,
        bold=True,
        color=TEAL,
    )
    _add_link_line(
        s8,
        4.05,
        6.58,
        4.1,
        0.32,
        "GitHub: ",
        "github.com/ScottLiu12/ECOllateral",
        GITHUB_URL,
        size=10.5,
        prefix_color=SLATE_DARK,
        link_color=LINK_BLUE,
    )
    _add_link_line(
        s8,
        8.30,
        6.58,
        4.4,
        0.32,
        "Live Demo: ",
        "raw.githack.com/.../src/web/index.html",
        LIVE_DEMO_URL,
        size=10.5,
        prefix_color=SLATE_DARK,
        link_color=LINK_BLUE,
    )

    _set_notes(
        s8,
        "[4:25–5:00 | Scott] Socially, transparent screening tools empower communities and town "
        "planners to ask sharper questions about new data center proposals—but only if we stay "
        "rigorously honest about limits. Under-monitored rural basins risk underprediction, cooling "
        "consumption alone is not a watershed water balance, and any future private utility logs "
        "require strict privacy governance and human oversight. So our defensible final claim is "
        "modest and evidence-backed: ECOllateral achieves sub-0.01 MGD MAE on weather-driven WUE "
        "curves inside represented climates, catches physical violations, and grounds state statutes "
        "with zero leaks—while stopping clearly short of metered site accuracy or legal approval. "
        "Next steps directly target every failure we found: metered facility holdouts, CQR intervals, "
        "daily-before-monthly aggregation, and hard domain refusals. Thank you—happy to take your question!",
    )

    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    DOC_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPTX))
    shutil.copyfile(OUT_PPTX, DOC_PPTX)
    size_mb = OUT_PPTX.stat().st_size / (1024 * 1024)
    print(f"Saved 8-slide 16:9 presentation to {OUT_PPTX} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    build_presentation()
