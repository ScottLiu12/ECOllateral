# ruff: noqa: E501
"""Build a simplified, editorial-grade 5-minute Final Presentation (.pptx) for CSCI 4150.

Design principles:
- Pure white canvas, generous whitespace, zero decorative top bars or card stripes
- Two deliberate classic typefaces: Georgia (action titles & focal figures) + Calibri (body/data)
- One deliberate brand accent (Hydrologic Navy #1B3B5A) + semantic Rust (#B44C2D) for failures only
- Every slide uses a distinct content-driven layout and carries an insight-led action title
- Native, editable PowerPoint charts on Slides 6 and 7 backed by persisted A4 CSV evidence
- Explicit source line on every content slide; embedded 44-second HD MP4 demo video on Slide 5
"""

from __future__ import annotations

import shutil
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEMO_MP4 = PROJECT_ROOT / "docs" / "a4" / "demo" / "ecollateral-demo.mp4"
DEMO_POSTER = PROJECT_ROOT / "docs" / "a4" / "demo" / "demo-poster.png"
OUT_PPTX = PROJECT_ROOT / "output" / "ecollateral-final-presentation.pptx"
DOC_PPTX = PROJECT_ROOT / "docs" / "a4" / "ecollateral-final-presentation.pptx"

GITHUB_URL = "https://github.com/ScottLiu12/ECOllateral"
LIVE_DEMO_URL = "https://raw.githack.com/ScottLiu12/ECOllateral/main/src/web/index.html"
VIDEO_URL = "https://github.com/ScottLiu12/ECOllateral/blob/main/docs/a4/demo/ecollateral-demo.mp4"

# Restrained editorial palette: pure white, ink charcoal, hydrologic navy, semantic rust
WHITE = RGBColor(255, 255, 255)
INK = RGBColor(17, 24, 39)  # #111827
BODY = RGBColor(55, 65, 81)  # #374151
MUTED = RGBColor(107, 114, 128)  # #6B7280
RULE = RGBColor(209, 213, 219)  # #D1D5DB
NAVY = RGBColor(27, 59, 90)  # #1B3B5A (primary brand)
NAVY_SOFT = RGBColor(238, 243, 248)  # #EEF3F8 (subtle editorial tint)
STEEL = RGBColor(115, 147, 179)  # #7393B3 (secondary chart series)
RUST = RGBColor(180, 76, 45)  # #B44C2D (semantic failure / warning only)
RUST_SOFT = RGBColor(251, 242, 239)

FONT_HEAD = "Georgia"
FONT_BODY = "Calibri"


def _set_bg(slide, color: RGBColor = WHITE) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _rect(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    fill: RGBColor | None = None,
    line: RGBColor | None = None,
    line_pt: float = 0.75,
):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.shadow.inherit = False
    style_el = shape._element.find(
        "{http://schemas.openxmlformats.org/presentationml/2006/main}style"
    )
    if style_el is not None:
        eff_ref = style_el.find("{http://schemas.openxmlformats.org/drawingml/2006/main}effectRef")
        if eff_ref is not None:
            eff_ref.set("idx", "0")
    if fill is None:
        shape.fill.background()
    else:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(line_pt)
    return shape


def _text(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    *,
    font: str = FONT_BODY,
    size: float = 14,
    bold: bool = False,
    color: RGBColor = BODY,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
    line_spacing: float = 1.15,
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        r = p.add_run()
        r.text = line
        r.font.name = font
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
    return box


def _link(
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
    prefix_color: RGBColor = BODY,
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_top = Inches(0.01)
    p = tf.paragraphs[0]
    r1 = p.add_run()
    r1.text = prefix
    r1.font.name = FONT_BODY
    r1.font.size = Pt(size)
    r1.font.bold = True
    r1.font.color.rgb = prefix_color
    r2 = p.add_run()
    r2.text = label
    r2.font.name = FONT_BODY
    r2.font.size = Pt(size)
    r2.font.underline = True
    r2.hyperlink.address = url
    return box


def _lead_para(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    lead: str,
    body: str,
    *,
    size: float = 13.5,
    lead_color: RGBColor = INK,
    body_color: RGBColor = BODY,
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_top = Inches(0.02)
    p = tf.paragraphs[0]
    p.line_spacing = 1.18
    r1 = p.add_run()
    r1.text = lead + "  "
    r1.font.name = FONT_BODY
    r1.font.size = Pt(size)
    r1.font.bold = True
    r1.font.color.rgb = lead_color
    r2 = p.add_run()
    r2.text = body
    r2.font.name = FONT_BODY
    r2.font.size = Pt(size)
    r2.font.color.rgb = body_color
    return box


def _chrome(slide, action_title: str, source: str, num: int, total: int = 8) -> None:
    """Minimal editorial slide frame: Georgia action title, thin divider, source + page number."""
    _set_bg(slide, WHITE)
    _text(
        slide,
        0.65,
        0.38,
        12.0,
        0.92,
        action_title,
        font=FONT_HEAD,
        size=22.5,
        bold=True,
        color=INK,
        line_spacing=1.12,
    )
    _rect(slide, 0.65, 1.36, 12.03, 0.014, fill=RULE)
    _text(slide, 0.65, 7.06, 10.9, 0.30, source, font=FONT_BODY, size=9.5, color=MUTED)
    _text(
        slide,
        11.8,
        7.06,
        0.88,
        0.30,
        f"{num} / {total}",
        font=FONT_BODY,
        size=9.5,
        bold=True,
        color=MUTED,
        align=PP_ALIGN.RIGHT,
    )


def _set_notes(slide, notes: str) -> None:
    slide.notes_slide.notes_text_frame.text = notes


def build_presentation() -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: EDITORIAL COVER — CLEAN ASYMMETRIC SPLIT (0:00 - 0:20)
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    _set_bg(s1, WHITE)
    # Left solid navy spine strip (subtle brand anchor, not a top bar)
    _rect(s1, 0, 0, 0.28, 7.5, fill=NAVY)

    _text(
        s1,
        0.80,
        0.72,
        5.5,
        0.32,
        "CSCI 4150  |  FINAL PRESENTATION",
        font=FONT_BODY,
        size=11.5,
        bold=True,
        color=NAVY,
    )
    _text(s1, 0.78, 1.18, 5.8, 0.95, "ECOllateral", font=FONT_HEAD, size=44, bold=True, color=INK)
    _text(
        s1,
        0.80,
        2.15,
        5.6,
        1.15,
        "Physics-bounded cooling-water estimates and state withdrawal statutes for six U.S. data center hubs",
        font=FONT_BODY,
        size=18,
        color=BODY,
        line_spacing=1.22,
    )
    _rect(s1, 0.80, 3.50, 1.4, 0.03, fill=NAVY)
    _text(
        s1,
        0.80,
        3.70,
        5.5,
        0.72,
        "Shaun, Troy, and Scott Liu\nPath A: AI Prototype / System  ·  December 3, 2026",
        font=FONT_BODY,
        size=13.5,
        color=MUTED,
        line_spacing=1.30,
    )

    # Clean light-tinted link block (high contrast native links, no login required)
    _rect(s1, 0.80, 4.78, 5.65, 1.98, fill=NAVY_SOFT, line=RULE, line_pt=0.75)
    _text(
        s1,
        1.00,
        4.92,
        5.2,
        0.28,
        "PUBLIC LINKS (NO LOGIN REQUIRED)",
        font=FONT_BODY,
        size=10,
        bold=True,
        color=NAVY,
    )
    _link(
        s1,
        1.00,
        5.28,
        5.3,
        0.36,
        "GitHub: ",
        "github.com/ScottLiu12/ECOllateral",
        GITHUB_URL,
        size=11.5,
    )
    _link(
        s1,
        1.00,
        5.72,
        5.3,
        0.36,
        "Live Web App: ",
        "raw.githack.com/.../src/web/index.html",
        LIVE_DEMO_URL,
        size=11.5,
    )
    _link(
        s1,
        1.00,
        6.16,
        5.3,
        0.36,
        "44s Demo Video: ",
        "github.com/.../ecollateral-demo.mp4",
        VIDEO_URL,
        size=11.5,
    )

    # Right clean visual: crisp framed live map screenshot
    _rect(s1, 6.80, 1.35, 5.95, 3.45, fill=WHITE, line=RULE, line_pt=1.0)
    s1.shapes.add_picture(str(DEMO_POSTER), Inches(6.88), Inches(1.43), width=Inches(5.79))
    _text(
        s1,
        6.80,
        5.02,
        5.95,
        1.10,
        "Built on 2024–2026 USGS streamflow, NOAA weather & drought, ERA5 backfill, ACM e-Energy 2024 WUE curves, and six verified state statutes.",
        font=FONT_BODY,
        size=12.5,
        color=MUTED,
        line_spacing=1.25,
    )

    _set_notes(
        s1,
        "[0:00–0:20 | Shaun] Hi everyone—we are Shaun, Troy, and Scott presenting ECOllateral. "
        "As data centers expand across the U.S., towns and utilities need open, honest ways to "
        "screen local cooling-water demand and check state withdrawal rules. Today we'll walk "
        "through our problem, how failures reshaped our architecture, our semantic choices, a "
        "44-second demo, and where our system succeeds—and still breaks.",
    )

    # =========================================================================
    # SLIDE 2: PROBLEM & EVOLUTION — BIG FOCAL NUMBER + CLEAN 3-STEP ARC (0:20 - 0:55)
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    _chrome(
        s2,
        "One 100 MW data center can evaporate ~1M gal/day, yet planners lack open, honest screening tools",
        "Source: ECOllateral A4 bundle (environment_2024.csv, ACM e-Energy 2024 WUE); A2/A3/A4 evaluation logs.",
        2,
    )

    # Left focal stat column (clean editorial contrast, no box)
    _text(s2, 0.65, 1.80, 4.1, 0.95, "0.93 MGD", font=FONT_HEAD, size=54, bold=True, color=NAVY)
    _text(
        s2,
        0.65,
        2.82,
        4.1,
        0.75,
        "925,000 gallons evaporated per day for a 100 MW Phoenix direct-evaporative site in July",
        font=FONT_BODY,
        size=14,
        bold=True,
        color=INK,
        line_spacing=1.2,
    )
    _text(
        s2,
        0.65,
        3.82,
        4.1,
        2.45,
        "Municipal planners rarely see private facility water meters. Unconstrained ML can emit physically impossible numbers, and LLM summaries risk fabricating legal caps.\n\nWe narrowed ECOllateral to what public scientific data can responsibly ground: daily on-site cooling consumption (MGD), physical bounds, calibrated intervals, and verbatim state statutes.",
        font=FONT_BODY,
        size=13,
        color=BODY,
        line_spacing=1.25,
    )

    # Vertical hairline divider
    _rect(s2, 5.10, 1.75, 0.015, 4.85, fill=RULE)

    # Right column: clean 3-stage course evolution (no bullet cards!)
    _text(
        s2,
        5.48,
        1.72,
        7.0,
        0.35,
        "HOW FAILURES SHAPED OUR SYSTEM ACROSS THREE ITERATIONS",
        font=FONT_BODY,
        size=11,
        bold=True,
        color=NAVY,
    )

    stages = [
        (
            "A2  ·  Oct",
            "Synthetic single-hub prototype",
            "Exposed calibration reuse (~88% vs. 90% target) and biased-donor collapse (60.3% stability). Triggered split redesign and dropping FAISS.",
        ),
        (
            "A3  ·  Nov",
            "Adversarial readiness review",
            "Enforced disjoint 60/15/10/15 dates and 20/20 behavior contracts. Live Potomac flow triggered extrapolation warnings; R02 exposed 10,000 MW warning.",
        ),
        (
            "A4  ·  Dec",
            "Six-hub U.S. system & audits",
            "Ingested 2024–2026 USGS/NOAA/ERA5 for 6 hubs + 6 verified state statutes; trained on 2019–2022 WUE curves; added 2023 backtest & spatial LOHO.",
        ),
    ]
    for i, (tag, head, desc) in enumerate(stages):
        sy = 2.28 + i * 1.48
        _text(s2, 5.48, sy, 1.45, 0.35, tag, font=FONT_HEAD, size=13.5, bold=True, color=NAVY)
        _text(s2, 7.05, sy, 5.6, 0.34, head, font=FONT_BODY, size=14.5, bold=True, color=INK)
        _text(
            s2,
            7.05,
            sy + 0.36,
            5.6,
            0.88,
            desc,
            font=FONT_BODY,
            size=12.5,
            color=BODY,
            line_spacing=1.20,
        )
        if i < 2:
            _rect(s2, 5.48, sy + 1.32, 7.15, 0.012, fill=RULE)

    _set_notes(
        s2,
        "[0:20–0:55 | Scott] Why does this work matter? A single 100 MW evaporative facility in "
        "Phoenix can consume 925,000 gallons per day in July—nearly a million gallons daily—yet "
        "town planners rarely have private meter data or open, honest screening tools. Our biggest "
        "lesson in CSCI 4150 was letting failures drive the architecture. In A2, reusing our "
        "validation split for calibration caused 88% coverage and biased gauges dropped stability to "
        "60.3%. In A3, we fixed that with disjoint 60/15/10/15 chronological splits, 20 behavior "
        "contracts, and red-team probes. By A4, we scaled to six real U.S. hubs across 2024–2026 "
        "with verified state statutes and unseen temporal and spatial audits.",
    )

    # =========================================================================
    # SLIDE 3: SYSTEM DESIGN — CLEAN 4-STAGE NATIVE ARCHITECTURE FLOW (0:55 - 1:35)
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    _chrome(
        s3,
        "ECOllateral pairs tree regression with latent-heat physics and pre-filtered statutes—never an LLM",
        "Source: src/ingestion/, src/models/regression.py, src/rules/thermodynamic.py, src/grounding/store.py, src/web/.",
        3,
    )

    # Clean 4-stage horizontal pipeline built natively (spacious, readable from back row)
    steps = [
        (
            "01",
            "Ingest",
            "6 U.S. hubs (2024–2026)\n\nUSGS discharge (cfs→MGD), NOAA GSOD wet-bulb + ERA5 backfill, NOAA PDSI, and 6 verified state withdrawal statutes.",
        ),
        (
            "02",
            "Estimate",
            "Disjoint 60/15/10/15\n\nPer-technology tree models on 6 features. RF won Cooling Tower; XGBoost won Direct Evap. Untouched 10% split sizes 90% conformal interval.",
        ),
        (
            "03",
            "Constrain",
            "Latent-heat envelope\n\nh_fg(T_wb) = 2501 − 2.361·T sets physical ceiling [0, W_max]. Always preserves raw_mgd and logs constraint_violation when clipped.",
        ),
        (
            "04",
            "Ground",
            "Zero-LLM retrieval\n\nDeterministic HUC8 / 50 km filter runs BEFORE TF-IDF ranking. Returns verbatim statutory text and URL—never interprets compliance.",
        ),
    ]
    for i, (num_str, heading, detail) in enumerate(steps):
        sx = 0.65 + i * 3.08
        _text(s3, sx, 1.75, 0.8, 0.55, num_str, font=FONT_HEAD, size=28, bold=True, color=NAVY)
        _text(s3, sx, 2.38, 2.75, 0.42, heading, font=FONT_HEAD, size=18, bold=True, color=INK)
        _rect(s3, sx, 2.86, 2.75, 0.025, fill=NAVY)
        _text(
            s3,
            sx,
            3.02,
            2.75,
            2.45,
            detail,
            font=FONT_BODY,
            size=12.8,
            color=BODY,
            line_spacing=1.22,
        )
        if i < 3:
            _text(
                s3,
                sx + 2.80,
                2.32,
                0.30,
                0.45,
                "→",
                font=FONT_BODY,
                size=22,
                bold=True,
                color=MUTED,
                align=PP_ALIGN.CENTER,
            )

    # Bottom clean delivery & oversight callout band (no stripes)
    _rect(s3, 0.65, 5.72, 12.03, 1.05, fill=NAVY_SOFT, line=None)
    _lead_para(
        s3,
        0.90,
        5.90,
        11.55,
        0.72,
        "Delivery & Human Oversight Gate:",
        "FastAPI enforces strict schemas (extra='forbid') while a static Leaflet explorer runs offline with zero API keys. Outputs remain on-site cooling MGD only—human review is required before siting or legal interpretation.",
        size=13,
        lead_color=NAVY,
        body_color=INK,
    )

    _set_notes(
        s3,
        "[0:55–1:35 | Shaun] Rather than throwing an LLM at water engineering, we built a transparent "
        "four-stage hybrid pipeline. First, we ingest real 2024–2026 USGS streamflow, NOAA weather "
        "and drought, and ERA5 backfill across six U.S. hubs alongside six verified state statutes. "
        "Second, per-technology tree models train on disjoint chronological 60/15/10/15 splits—with "
        "RandomForest winning cooling towers and XGBoost winning direct evaporative—and split "
        "conformal sizes 90% intervals from the untouched 10% split. Third, a latent-heat energy "
        "balance clips impossible predictions while always exposing raw values and flags. Fourth, "
        "deterministic HUC8 filtering runs before TF-IDF ranking so we quote statutes verbatim. "
        "Everything ships via strict FastAPI schemas and a zero-backend static web explorer gated "
        "by human oversight.",
    )

    # =========================================================================
    # SLIDE 4: SEMANTIC CHOICES — CLEAN BORDERLESS EDITORIAL TABLE (1:35 - 2:15)
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    _chrome(
        s4,
        "Four semantic guardrails keep weather inputs, modeled demand, and legal text from blurring",
        "Source: docs/data-contracts.md, src/api/app.py, data/permits/us_water_regulations.jsonl, docs/a4/paper.pdf (Table 2).",
        4,
    )

    # Column headers
    cols = [
        (0.65, 2.55, "SEMANTIC CHOICE"),
        (3.40, 4.30, "HOW MEANING IS ENCODED"),
        (7.90, 4.78, "MISINTERPRETATION OR LOSS ADDRESSED"),
    ]
    for cx, cw, clbl in cols:
        _text(s4, cx, 1.62, cw, 0.34, clbl, font=FONT_BODY, size=10.5, bold=True, color=NAVY)
    _rect(s4, 0.65, 1.98, 12.03, 0.02, fill=INK)

    rows = [
        (
            "Dual provenance",
            "Separate environment_data_kind ('observed') from model_data_kind ('synthetic').",
            "ACM e-Energy WUE curves are physical models, not private meters—prevents mistaking real weather inputs for field-validated accuracy.",
        ),
        (
            "Units & UI scope",
            "facility_mw = IT power (scaled by PUE 1.2) → on-site cooling MGD. Removed air-cooled toggle from web UI.",
            "Prevents reading 0 MGD evaporative cooling as zero total facility water use, or reading legacy 'stress_mgd' as municipal reserves.",
        ),
        (
            "Monthly medians",
            "Zero-padded HUC8 IDs, 50 km click radius, and monthly median weather scenarios (not forecasts).",
            "Exposes nonlinear aggregation loss near T_wb ≈ 0°C: evaluating a tree at median(T) ≠ median(tree(T)) during mixed freezing months.",
        ),
        (
            "Verbatim statutes",
            "Deterministic HUC8 mask before TF-IDF ranking; exact statutory quote + official agency URL.",
            "Eliminates LLM legal hallucination and cross-state leakage; empty results emit no_regulatory_grounding rather than implying approval.",
        ),
    ]
    for i, (c1, c2, c3) in enumerate(rows):
        ry = 2.16 + i * 1.18
        _text(s4, 0.65, ry, 2.55, 0.95, c1, font=FONT_HEAD, size=14, bold=True, color=INK)
        _text(
            s4, 3.40, ry, 4.30, 0.98, c2, font=FONT_BODY, size=12.8, color=BODY, line_spacing=1.20
        )
        _text(
            s4, 7.90, ry, 4.78, 0.98, c3, font=FONT_BODY, size=12.8, color=BODY, line_spacing=1.20
        )
        _rect(s4, 0.65, ry + 1.06, 12.03, 0.012, fill=RULE)

    _set_notes(
        s4,
        "[1:35–2:15 | Troy] Naming an algorithm doesn't explain semantics—meaning lives in how "
        "representations prevent misinterpretation. Four semantic choices anchor ECOllateral: "
        "First, dual provenance keeps observed USGS/NOAA weather distinct from synthetic modeled "
        "WUE targets so nobody mistakes real weather inputs for metered facility validation. "
        "Second, capacity strictly means IT megawatts converted via PUE to on-site cooling MGD—and "
        "we removed the air-cooled toggle from the web UI so 0 MGD evaporation isn't misread as "
        "zero total water use. Third, preserving HUC8 IDs and monthly medians surfaced a real "
        "semantic loss: evaluating discontinuous trees on monthly median temperatures distorts "
        "winter freezing transitions. Fourth, quoting state statutes verbatim prevents legal "
        "hallucination and never implies permit compliance.",
    )

    # =========================================================================
    # SLIDE 5: DEMO VIDEO — CLEAN CINEMA FOCUS (2:15 - 3:05)
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    _chrome(
        s5,
        "Live prototype: six U.S. hubs, 2023 backtesting, verbatim statutes, and explicit refusals",
        "Source: Static web explorer (src/web/index.html); plays offline in slide + accessible online with zero login.",
        5,
    )

    # Large crisp 16:9 embedded video (9.45" x 5.32") with clean thin border
    _rect(s5, 0.65, 1.54, 9.53, 5.40, fill=INK, line=RULE, line_pt=1.0)
    s5.shapes.add_movie(
        str(DEMO_MP4),
        Inches(0.69),
        Inches(1.58),
        width=Inches(9.45),
        height=Inches(5.32),
        poster_frame_image=str(DEMO_POSTER),
        mime_type="video/mp4",
    )

    # Minimal right-side index + backup links (no heavy card)
    _text(
        s5,
        10.42,
        1.58,
        2.30,
        0.34,
        "44-SECOND WALKTHROUGH",
        font=FONT_BODY,
        size=10.5,
        bold=True,
        color=NAVY,
    )
    _text(
        s5,
        10.42,
        1.98,
        2.30,
        3.15,
        "0–6s   Six observed U.S. hubs\n"
        "6–13s  Unseen 2023 backtest\n"
        "13–20s 100 MW + Direct Evap\n"
        "20–27s Phoenix AZ statute\n"
        "27–33s >50 km refusal banner\n"
        "33–39s Jan cold-snap cliff\n"
        "39–44s Provenance & table",
        font=FONT_BODY,
        size=11.8,
        color=BODY,
        line_spacing=1.42,
    )
    _rect(s5, 10.42, 5.32, 2.25, 0.015, fill=RULE)
    _link(
        s5,
        10.42,
        5.48,
        2.35,
        0.50,
        "Live App:\n",
        "raw.githack.com/.../index.html",
        LIVE_DEMO_URL,
        size=10.5,
    )
    _link(
        s5,
        10.42,
        6.18,
        2.35,
        0.50,
        "Video Backup:\n",
        "github.com/.../demo.mp4",
        VIDEO_URL,
        size=10.5,
    )

    _set_notes(
        s5,
        "[2:15–3:05 | Shaun — CLICK PLAY ON VIDEO] Here is a 44-second walkthrough of the live "
        "prototype. We open on Northern Virginia—40 MW cooling tower in July estimates 0.422 MGD "
        "inside its physical limit. Switching to the 2023 Backtest tab compares AI predictions "
        "against unseen 2023 ground truth. Next we scale to 100 MW, toggle Direct Evaporative, "
        "select Phoenix Metro, and inspect the verbatim Arizona statute. Clicking over 50 km from "
        "any gauge triggers an explicit refusal banner. Finally, Northern Virginia in January shows "
        "the 2025–2026 winter cold-snap cliff at 0 MGD, followed by our dual-provenance warnings "
        "and RF/XGBoost benchmark table.",
    )

    # =========================================================================
    # SLIDE 6: EVALUATION RESULTS — NATIVE EDITABLE COLUMN CHART + 3 SHARP NUMBERS (3:05 - 3:45)
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    _chrome(
        s6,
        "Inside represented climates, 2023 MAE stays under 0.01 MGD—and physics clipping cuts real errors",
        "Source: docs/a4/evidence/backtest-2023-by-hub.csv (n=504/tech), us-hubs-benchmark-summary.json, permit-retrieval-audit.json.",
        6,
    )

    # Left: NATIVE EDITABLE PowerPoint Clustered Column Chart (2023 Held-Out MAE by Hub)
    _text(
        s6,
        0.65,
        1.54,
        7.6,
        0.34,
        "2023 Held-Out Temporal Backtest MAE by Hub (MGD, lower is better; target < 0.05 MGD)",
        font=FONT_BODY,
        size=11.5,
        bold=True,
        color=INK,
    )
    chart_data = CategoryChartData()
    chart_data.categories = [
        "N. Virginia",
        "C. Ohio",
        "Des Moines*",
        "Dallas-FW",
        "Phoenix",
        "Mid-Col.",
    ]
    chart_data.add_series("Cooling Tower (RF)", (0.0057, 0.0060, 0.0263, 0.0071, 0.0052, 0.0044))
    chart_data.add_series("Direct Evap (XGB)", (0.0059, 0.0052, 0.0059, 0.0137, 0.0119, 0.0057))

    chart_shape = s6.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED,
        Inches(0.58),
        Inches(1.92),
        Inches(7.75),
        Inches(4.75),
        chart_data,
    )
    chart = chart_shape.chart
    chart.has_legend = True
    chart.legend.position = XL_LEGEND_POSITION.TOP
    chart.legend.include_in_layout = False
    chart.legend.font.name = FONT_BODY
    chart.legend.font.size = Pt(11)

    plot = chart.plots[0]
    plot.gap_width = 85
    plot.overlap = -15
    plot.series[0].format.fill.solid()
    plot.series[0].format.fill.fore_color.rgb = NAVY
    plot.series[1].format.fill.solid()
    plot.series[1].format.fill.fore_color.rgb = STEEL

    for s in plot.series:
        s.has_data_labels = True
        s.data_labels.show_value = True
        s.data_labels.number_format = "0.000"
        s.data_labels.font.name = FONT_BODY
        s.data_labels.font.size = Pt(8.5)
        s.data_labels.font.color.rgb = BODY
        s.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END

    val_axis = chart.value_axis
    val_axis.minimum_scale = 0.0
    val_axis.maximum_scale = 0.032
    val_axis.major_unit = 0.01
    val_axis.tick_labels.number_format = "0.00"
    val_axis.tick_labels.font.name = FONT_BODY
    val_axis.tick_labels.font.size = Pt(10)
    val_axis.has_major_gridlines = True
    val_axis.major_gridlines.format.line.color.rgb = RULE

    cat_axis = chart.category_axis
    cat_axis.tick_labels.font.name = FONT_BODY
    cat_axis.tick_labels.font.size = Pt(10.5)
    cat_axis.format.line.color.rgb = RULE

    _text(
        s6,
        0.65,
        6.66,
        7.6,
        0.28,
        "*Des Moines spike is driven entirely by February's sub-freezing transition (next slide). Pooled MAE: 0.0091 CT, 0.0080 DE.",
        font=FONT_BODY,
        size=9.8,
        color=MUTED,
    )

    # Vertical hairline divider
    _rect(s6, 8.58, 1.62, 0.015, 5.15, fill=RULE)

    # Right: Three clean hairline-separated proof points (no boxes!)
    stats = [
        (
            "55 / 452",
            "DE test violations caught by physics",
            "53 negative (<0 MGD) and 2 ceiling overshoots clipped on 2022 test rows, cutting XGBoost MAE from 0.0093 to 0.0090 MGD.",
        ),
        (
            "6 / 6  (0 leaks)",
            "Verbatim state statutes matched",
            "100% top-1 exact statutory retrieval across all 6 hubs; 3/3 out-of-area HUC8 probes returned empty with warning.",
        ),
        (
            "20/20  &  59/59",
            "Contracts & CI checks passing",
            "All frozen F01–F20 behavior contracts, R01/R03/R04 HTTP 422 guards, Ruff lint/format, and TypeScript checks pass.",
        ),
    ]
    for i, (big, sub, note) in enumerate(stats):
        sy = 1.65 + i * 1.75
        _text(s6, 8.85, sy, 3.85, 0.52, big, font=FONT_HEAD, size=26, bold=True, color=NAVY)
        _text(s6, 8.85, sy + 0.52, 3.85, 0.30, sub, font=FONT_BODY, size=12.5, bold=True, color=INK)
        _text(
            s6,
            8.85,
            sy + 0.84,
            3.85,
            0.72,
            note,
            font=FONT_BODY,
            size=11.0,
            color=BODY,
            line_spacing=1.18,
        )
        if i < 2:
            _rect(s6, 8.85, sy + 1.62, 3.80, 0.012, fill=RULE)

    _set_notes(
        s6,
        "[3:05–3:45 | Scott] On our unseen 2023 backtest across 504 points per technology, pooled "
        "MAE is 0.0091 MGD for cooling towers and 0.0080 MGD for direct evaporative—more than 98% "
        "below median baselines and well under our 0.05 MGD contract target. Three checks confirm "
        "our hybrid architecture earns its keep: symbolic bounds actively corrected 55 of 452 raw "
        "XGBoost violations on 2022 test rows and lowered MAE; deterministic HUC8 filtering hit "
        "6/6 exact verbatim statutes with zero cross-state leaks; and all 20 frozen contracts and "
        "59 CI tests pass. Notice Des Moines's February spike on the left—which leads directly to "
        "the failures we uncovered.",
    )

    # =========================================================================
    # SLIDE 7: FAILURE ANALYSIS — NATIVE EDITABLE LOHO CHART + 3 MECHANISMS (3:45 - 4:25)
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    _chrome(
        s7,
        "High R² (0.999) hides three boundary failures: desert shift, winter cliffs, and biased gauges",
        "Source: docs/a4/evidence/leave-one-hub-out.csv, backtest-2023-by-capacity.csv, docs/a2/evidence/biased-donor-diagnostic.csv, docs/a3/red-team-log.md.",
        7,
    )

    # Left: NATIVE EDITABLE Horizontal Bar Chart of Leave-One-Hub-Out 90% Coverage (%)
    _text(
        s7,
        0.65,
        1.54,
        7.5,
        0.34,
        "Leave-One-Hub-Out Unseen-Watershed 90% Interval Coverage (%) — Target = 90%",
        font=FONT_BODY,
        size=11.5,
        bold=True,
        color=INK,
    )
    loho_data = CategoryChartData()
    loho_data.categories = [
        "Phoenix (AZ)",
        "Des Moines (IA)",
        "Dallas-FW (TX)",
        "N. Virginia (VA)",
        "C. Ohio (OH)",
        "Mid-Col. (OR)",
    ]
    loho_data.add_series("Cooling Tower", (91.7, 81.0, 97.6, 90.5, 95.2, 100.0))
    loho_data.add_series("Direct Evap", (66.7, 100.0, 86.9, 98.8, 100.0, 100.0))

    c7_shape = s7.shapes.add_chart(
        XL_CHART_TYPE.BAR_CLUSTERED,
        Inches(0.58),
        Inches(1.92),
        Inches(7.70),
        Inches(4.75),
        loho_data,
    )
    c7 = c7_shape.chart
    c7.has_legend = True
    c7.legend.position = XL_LEGEND_POSITION.TOP
    c7.legend.include_in_layout = False
    c7.legend.font.name = FONT_BODY
    c7.legend.font.size = Pt(11)

    p7 = c7.plots[0]
    p7.gap_width = 75
    p7.overlap = -15
    p7.series[0].format.fill.solid()
    p7.series[0].format.fill.fore_color.rgb = NAVY
    p7.series[1].format.fill.solid()
    p7.series[1].format.fill.fore_color.rgb = STEEL

    # Semantically highlight ONLY bars falling below the 90% conformal target in Rust
    for series_idx, pt_idx in ((0, 1), (1, 0), (1, 2)):
        pt = p7.series[series_idx].points[pt_idx]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = RUST

    for s in p7.series:
        s.has_data_labels = True
        s.data_labels.show_value = True
        s.data_labels.number_format = '0.0"%"'
        s.data_labels.font.name = FONT_BODY
        s.data_labels.font.size = Pt(8.5)
        s.data_labels.font.bold = True
        s.data_labels.font.color.rgb = WHITE
        s.data_labels.position = XL_LABEL_POSITION.INSIDE_END

    va7 = c7.value_axis
    va7.minimum_scale = 50.0
    va7.maximum_scale = 100.0
    va7.major_unit = 10.0
    va7.tick_labels.number_format = '0"%"'
    va7.tick_labels.font.name = FONT_BODY
    va7.tick_labels.font.size = Pt(10)
    va7.has_major_gridlines = True
    va7.major_gridlines.format.line.color.rgb = RULE

    ca7 = c7.category_axis
    ca7.tick_labels.font.name = FONT_BODY
    ca7.tick_labels.font.size = Pt(10.5)
    ca7.format.line.color.rgb = RULE

    _text(
        s7,
        0.65,
        6.66,
        7.7,
        0.28,
        "Rust bars highlight below-90% coverage (Phoenix DE 66.7%, Des Moines CT 81.0%, Dallas DE 86.9%); trees fail outside training climates.",
        font=FONT_BODY,
        size=9.5,
        color=RUST,
    )

    # Vertical hairline divider
    _rect(s7, 8.52, 1.62, 0.015, 5.15, fill=RULE)

    # Right: 3 other verified failure mechanisms (clean rust-accented headlines, zero boxes)
    fails = [
        (
            "Heteroscedastic capacity scaling",
            "MAE grows 4.9× from 10 to 150 MW, yet split conformal uses one constant radius—over-covering 10 MW (98.6%) and under-covering 100–150 MW & 40 MW DE (63.9%).",
        ),
        (
            "Sub-freezing economizer cliff",
            "Evaluating monthly medians across T_wb ≈ 0°C caused Des Moines's Feb 2023 error (+0.594 MGD at 150 MW) and every NoVA/Ohio winter miss in 2025–2026 cold snaps.",
        ),
        (
            "Biased donors & open probe R02",
            "A biased gauge drops spatial filling to 60.3% (fail vs. 95% target); streamflow/PDSI carry <0.3% WUE importance; R02 still warns on 10,000 MW instead of hard-refusing.",
        ),
    ]
    for i, (ftitle, fdesc) in enumerate(fails):
        fy = 1.68 + i * 1.72
        _text(s7, 8.80, fy, 3.88, 0.36, ftitle, font=FONT_HEAD, size=13.5, bold=True, color=RUST)
        _text(
            s7,
            8.80,
            fy + 0.40,
            3.88,
            1.15,
            fdesc,
            font=FONT_BODY,
            size=11.8,
            color=BODY,
            line_spacing=1.20,
        )
        if i < 2:
            _rect(s7, 8.80, fy + 1.58, 3.85, 0.012, fill=RULE)

    _set_notes(
        s7,
        "[3:45–4:25 | Troy] Global R-squared above 0.998 mostly reflects linear scaling with IT "
        "megawatts—it hides real boundary failures. Look at our Leave-One-Hub-Out chart on the "
        "left: when we train on five hubs and hold out Phoenix, direct-evaporative 90% coverage "
        "collapses to 66.7% because trees cannot extrapolate to an unseen desert climate; holding "
        "out Des Moines drops cooling towers to 81%. Three other failures stood out: one constant "
        "conformal radius breaks down across 10 to 150 MW; monthly median temperatures distort the "
        "0°C wet-bulb freezing cliff in Des Moines and Northern Virginia's 2025–2026 winters; and "
        "biased donor gauges drop spatial imputation to 60.3%, while R02 still accepts 10,000 MW "
        "with a warning instead of refusing.",
    )

    # =========================================================================
    # SLIDE 8: LIMITATIONS, SOCIAL IMPACT & DEFENSIBLE FINAL CLAIM (4:25 - 5:00)
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    _chrome(
        s8,
        "ECOllateral screens cooling demand—communities still need meters, equity checks, and human review",
        "Source: docs/a3/risk-boundaries.md, docs/a3/system-card.md, docs/a4/paper.pdf (Sections 7–8).",
        8,
    )

    # Left column: Social Implications, Limitations & Risks (clean editorial typography)
    _text(
        s8,
        0.65,
        1.62,
        5.75,
        0.34,
        "LIMITATIONS, RISKS & SOCIAL IMPLICATIONS",
        font=FONT_BODY,
        size=11,
        bold=True,
        color=RUST,
    )
    impacts = [
        (
            "No private meters yet:",
            "Published WUE curves are weather-driven models; real blowdown chemistry, cycles of concentration, and partial loads remain unverified.",
        ),
        (
            "Equity & rural basins:",
            "Under-monitored watersheds and tiny hot-drought slices (14 CT, 8 DE test rows) leave smaller communities exposed to hidden underprediction.",
        ),
        (
            "Scope honesty:",
            "Daily on-site cooling MGD excludes municipal supply, competing users, return flows, grid water, and ecological instream needs.",
        ),
        (
            "Privacy & governance:",
            "Local-only prototype with no auth or audit log; any future private utility data require consent, de-identification, and mandatory human review.",
        ),
    ]
    for i, (lead, text_body) in enumerate(impacts):
        iy = 2.04 + i * 1.02
        _lead_para(
            s8, 0.65, iy, 5.75, 0.96, lead, text_body, size=12.4, lead_color=INK, body_color=BODY
        )

    # Right column top: Pure editorial pull-quote (thin left navy rule on pure white, zero box fill)
    _text(
        s8,
        6.85,
        1.62,
        5.80,
        0.34,
        "DEFENSIBLE FINAL CLAIM",
        font=FONT_BODY,
        size=11,
        bold=True,
        color=NAVY,
    )
    _rect(s8, 6.85, 2.04, 0.05, 2.08, fill=NAVY)
    _text(
        s8,
        7.08,
        2.06,
        5.55,
        2.04,
        "ECOllateral achieves MAE < 0.01 MGD on held-out 2022–2023 weather-driven WUE curves (5–200 MW), clips physical violations (55/452 DE rows), and quotes verified state statutes with 0 leaks.\n\nWhere it stops: does NOT prove metered site accuracy, 90% coverage in unseen desert/freezing regimes, municipal water adequacy, or legal compliance.",
        font=FONT_BODY,
        size=12.2,
        color=INK,
        line_spacing=1.22,
    )

    # Right column bottom: 4 crisp evidence-driven next steps
    _text(
        s8,
        6.85,
        4.46,
        5.80,
        0.32,
        "NEXT STEPS DRIVEN BY OUR FAILURES",
        font=FONT_BODY,
        size=11,
        bold=True,
        color=NAVY,
    )
    _text(
        s8,
        6.85,
        4.84,
        5.80,
        1.40,
        "1.  Acquire permissioned metered facility logs for whole-facility holdouts\n"
        "2.  Predict WUE (L/kWh) × MW or use CQR to fix capacity heteroscedasticity\n"
        "3.  Score daily weather before monthly aggregation to remove the 0°C cliff\n"
        "4.  Add hard HTTP 422 domain refusals (R02) and municipal water balances",
        font=FONT_BODY,
        size=11.8,
        color=BODY,
        line_spacing=1.32,
    )

    # Subtle bottom link line above source footer
    _rect(s8, 0.65, 6.38, 12.03, 0.50, fill=NAVY_SOFT)
    _text(
        s8, 0.85, 6.49, 2.8, 0.30, "Thank you — Q&A", font=FONT_HEAD, size=13, bold=True, color=NAVY
    )
    _link(
        s8,
        3.85,
        6.50,
        4.1,
        0.30,
        "GitHub: ",
        "github.com/ScottLiu12/ECOllateral",
        GITHUB_URL,
        size=10.8,
    )
    _link(
        s8,
        8.15,
        6.50,
        4.4,
        0.30,
        "Live Demo: ",
        "raw.githack.com/.../src/web/index.html",
        LIVE_DEMO_URL,
        size=10.8,
    )

    _set_notes(
        s8,
        "[4:25–5:00 | Scott] Socially, open screening tools empower towns and planners to ask "
        "sharper questions about new data centers—only if we stay honest about where evidence "
        "ends. Under-monitored rural basins face hidden underprediction risk, cooling consumption "
        "is not a full municipal water balance, and any future private utility logs require strict "
        "privacy governance and human review. Our defensible claim is therefore deliberately "
        "scoped: sub-0.01 MGD MAE on weather-driven WUE curves within 5–200 MW and represented "
        "climates, active physical clipping, and zero-leak verbatim state statutes—stopping clearly "
        "before metered site accuracy or legal approval. Every next step directly fixes a failure "
        "we documented. Thank you—we'd love to take your question!",
    )

    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    DOC_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPTX))
    shutil.copyfile(OUT_PPTX, DOC_PPTX)
    size_mb = OUT_PPTX.stat().st_size / (1024 * 1024)
    print(f"Saved editorial 8-slide 16:9 presentation to {OUT_PPTX} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    build_presentation()
