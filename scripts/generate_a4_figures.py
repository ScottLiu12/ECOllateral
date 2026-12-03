"""Generate publication-grade vector PDF figures (and PNG previews) for the A4 LNCS paper.

Reads persisted evidence from ``docs/a4/evidence/``, ``docs/a2/evidence/``,
``docs/a3/evidence/``, and ``src/web/demo-data.js`` so every plotted point matches
the saved tables and text identically.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.patches as patches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = PROJECT_ROOT / "docs" / "a4" / "figures"
PREVIEW_DIR = PROJECT_ROOT / "tmp" / "a4-figures-preview"
A4_EV = PROJECT_ROOT / "docs" / "a4" / "evidence"
A3_EV = PROJECT_ROOT / "docs" / "a3" / "evidence"
A2_EV = PROJECT_ROOT / "docs" / "a2" / "evidence"

# Colorblind-friendly muted scientific palette
TEAL = "#0F6B72"
BLUE = "#2B5B84"
AMBER = "#C86D1F"
CRIMSON = "#A83232"
SLATE = "#334155"

mpl.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 8.0,
        "axes.titlesize": 8.3,
        "axes.titleweight": "bold",
        "axes.labelsize": 8.0,
        "xtick.labelsize": 7.3,
        "ytick.labelsize": 7.3,
        "legend.fontsize": 6.8,
        "axes.edgecolor": "#475569",
        "axes.linewidth": 0.75,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.05,
    }
)


def _save(fig: plt.Figure, stem: str) -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_DIR / f"{stem}.pdf", format="pdf")
    fig.savefig(PREVIEW_DIR / f"{stem}.png", format="png", dpi=240)
    plt.close(fig)


def _box(
    ax: plt.Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    body: str,
    *,
    fc: str = "#FFFFFF",
    ec: str = SLATE,
    title_color: str = SLATE,
    lw: float = 1.0,
    ls: str = "-",
) -> None:
    rect = patches.FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.008,rounding_size=0.014",
        facecolor=fc,
        edgecolor=ec,
        linewidth=lw,
        linestyle=ls,
    )
    ax.add_patch(rect)
    ax.text(
        x + w / 2,
        y + h - 0.018,
        title,
        ha="center",
        va="top",
        fontsize=6.9,
        fontweight="bold",
        color=title_color,
    )
    ax.text(
        x + w / 2,
        y + h - 0.054,
        body,
        ha="center",
        va="top",
        fontsize=5.95,
        color="#1E293B",
        linespacing=1.28,
    )


def _arrow(
    ax: plt.Axes,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    label: str = "",
    *,
    lx_off: float = 0.0,
    ly_off: float = 0.015,
    color: str = SLATE,
    rad: float = 0.0,
) -> None:
    ax.annotate(
        "",
        xy=(x2, y2),
        xytext=(x1, y1),
        arrowprops={
            "arrowstyle": "-|>,head_length=0.45,head_width=0.24",
            "color": color,
            "lw": 1.0,
            "connectionstyle": f"arc3,rad={rad}",
        },
    )
    if label:
        mx = (x1 + x2) / 2 + lx_off
        my = (y1 + y2) / 2 + ly_off
        ax.text(
            mx,
            my,
            label,
            ha="center",
            va="center",
            fontsize=5.7,
            color=color,
            bbox={"boxstyle": "round,pad=0.14", "fc": "#FFFFFF", "ec": "none", "alpha": 0.92},
        )


def make_fig1_architecture() -> None:
    """Original ECOllateral System Architecture and Semantic Flow Diagram."""
    fig, ax = plt.subplots(figsize=(8.6, 4.75))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    lanes = [
        (0.01, 0.715, 0.98, 0.27, "#EEF6F7", "1. DATA INGESTION & PROVENANCE LAYER"),
        (
            0.01,
            0.36,
            0.98,
            0.325,
            "#F1F5F9",
            "2. HYBRID ML, SYMBOLIC PHYSICS, CONFORMAL CALIBRATION & PERMIT GROUNDING",
        ),
        (
            0.01,
            0.015,
            0.98,
            0.315,
            "#FFF8F1",
            "3. DELIVERY INTERFACES, VERIFICATION HARNESS & HUMAN OVERSIGHT GATE",
        ),
    ]
    for lx, ly, lw, lh, lfc, ltitle in lanes:
        bg = patches.FancyBboxPatch(
            (lx, ly),
            lw,
            lh,
            boxstyle="round,pad=0.004,rounding_size=0.012",
            facecolor=lfc,
            edgecolor="#CBD5E1",
            linewidth=0.75,
        )
        ax.add_patch(bg)
        ax.text(
            lx + 0.012,
            ly + lh - 0.013,
            ltitle,
            fontsize=6.4,
            fontweight="bold",
            color="#475569",
            va="top",
        )

    # Lane 1: three well-spaced boxes
    _box(
        ax,
        0.025,
        0.735,
        0.285,
        0.20,
        "Agency Observations (6 Hubs)",
        "USGS OGC API: streamflow (cfs->MGD)\n"
        "NOAA GSOD + ERA5: T_db, Stull T_wb\n"
        "NOAA nClimDiv: monthly PDSI\n"
        "Retains station IDs & quality flags",
        ec=TEAL,
        title_color=TEAL,
    )
    _box(
        ax,
        0.355,
        0.735,
        0.29,
        0.20,
        "Snapshots & WUE Dataset",
        "environment_{2024,2025,2026}.csv\n"
        "Zero-padded HUC8 strings, lat/lon\n"
        "ACM e-Energy 2024 WUE (2019-2022)\n"
        "Chronological 60/15/10/15 dates",
        ec=TEAL,
        title_color=TEAL,
    )
    _box(
        ax,
        0.69,
        0.735,
        0.285,
        0.20,
        "State Regulations Corpus",
        "6 verified state withdrawal statutes\n"
        "(VA, AZ, TX, OH, IA, OR)\n"
        "JSONL: doc_id, section, URL,\n"
        "explicit HUC8 / radius eligibility",
        ec=BLUE,
        title_color=BLUE,
    )

    # Lane 2: four well-spaced boxes
    _box(
        ax,
        0.025,
        0.382,
        0.225,
        0.245,
        "Per-Tech Regression",
        "6 features: MW, T_db, T_wb,\n"
        "flow, PDSI, seasonal_factor\n"
        "Train-only median imputer\n"
        "RF vs XGB on 15% select\n"
        "(CT: RF, DE: XGBoost)",
        ec=BLUE,
        title_color=BLUE,
    )
    _box(
        ax,
        0.275,
        0.382,
        0.21,
        0.245,
        "Symbolic Physics",
        "Latent-heat ceiling:\n"
        "h_fg(T_wb)=2501-2.361T\n"
        "Envelope [0, max_mgd]\n"
        "Clips & retains raw_mgd\n"
        "+ constraint_violation",
        ec=AMBER,
        title_color=AMBER,
    )
    _box(
        ax,
        0.51,
        0.382,
        0.21,
        0.245,
        "Split Conformal (10%)",
        "Disjoint calibration split\n"
        "90% abs-residual radius\n"
        "CT: +/-0.0209 MGD\n"
        "DE: +/-0.0179 MGD\n"
        "Intersected w/ bounds",
        ec=AMBER,
        title_color=AMBER,
    )
    _box(
        ax,
        0.745,
        0.382,
        0.23,
        0.245,
        "TF-IDF Permit Grounding",
        "1-2 gram TF-IDF cosine\n"
        "Deterministic HUC8 / 50km\n"
        "filter BEFORE ranking\n"
        "Verbatim cited excerpts\n"
        "(no legal interpretation)",
        ec=TEAL,
        title_color=TEAL,
    )

    # Lane 3: three well-spaced boxes
    _box(
        ax,
        0.025,
        0.038,
        0.30,
        0.235,
        "FastAPI, TS Client & Static UI",
        "Strict Pydantic schema (extra='forbid')\n"
        "Dual provenance: model_data_kind vs\n"
        "environment_data_kind; warning codes\n"
        "Static Leaflet map, 2023 backtest &\n"
        "2019-2030 projections (no API keys)",
        ec=SLATE,
        title_color=SLATE,
    )
    _box(
        ax,
        0.355,
        0.038,
        0.29,
        0.235,
        "Evaluation & Audit Harness",
        "F01-F20 behavior contracts (20/20)\n"
        "R01-R04 adversarial probes\n"
        "Missingness masking (10/25/40%)\n"
        "2023 backtest + LOHO spatial CV\n"
        "59 pytest + Ruff + tsc CI checks",
        ec=BLUE,
        title_color=BLUE,
    )
    _box(
        ax,
        0.675,
        0.038,
        0.30,
        0.235,
        "Human Oversight & Scope Gate",
        "Output = on-site cooling MGD only\n"
        "NOT municipal reserve or compliance\n"
        "Operator checks units, extrapolation,\n"
        "station match & current permit before\n"
        "any consequential interpretation",
        fc="#FEF2F2",
        ec=CRIMSON,
        title_color=CRIMSON,
        lw=1.2,
        ls="--",
    )

    # Clean non-overlapping arrows
    _arrow(ax, 0.312, 0.835, 0.352, 0.835, "units", ly_off=0.028, color=TEAL)
    _arrow(
        ax, 0.45, 0.732, 0.16, 0.632, "60/15/10/15 dates", lx_off=-0.02, ly_off=0.015, color=BLUE
    )
    _arrow(ax, 0.835, 0.732, 0.86, 0.632, "chunks", lx_off=0.042, ly_off=0.008, color=TEAL)
    _arrow(ax, 0.252, 0.505, 0.273, 0.505, "", color=BLUE)
    _arrow(ax, 0.487, 0.505, 0.508, 0.505, "", color=AMBER)
    _arrow(
        ax,
        0.60,
        0.378,
        0.21,
        0.278,
        "MGD + 90% PI + warnings",
        lx_off=-0.06,
        ly_off=0.018,
        color=SLATE,
    )
    _arrow(
        ax, 0.84, 0.378, 0.315, 0.278, "verbatim citations", lx_off=0.05, ly_off=0.016, color=TEAL
    )
    _arrow(ax, 0.328, 0.155, 0.352, 0.155, "", color=BLUE)
    _arrow(ax, 0.648, 0.155, 0.672, 0.155, "", color=CRIMSON)

    _save(fig, "fig1_architecture")


def make_fig2_backtest_and_loho() -> None:
    """Two-panel figure: (a) 2023 backtest MAE & coverage by hub, (b) LOHO spatial shift."""
    bt_hub = pd.read_csv(A4_EV / "backtest-2023-by-hub.csv", dtype={"huc8": str})
    loho = pd.read_csv(A4_EV / "leave-one-hub-out.csv", dtype={"held_out_huc8": str})

    short_names = {
        "02070008": "N. VA",
        "05060001": "Ohio",
        "07100008": "Iowa",
        "12030102": "Dallas",
        "15060106": "Phoenix",
        "17070105": "Oregon",
    }
    hucs = ["02070008", "05060001", "07100008", "12030102", "15060106", "17070105"]
    x = np.arange(len(hucs))
    w = 0.38

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.2, 3.0), gridspec_kw={"wspace": 0.27})

    # Panel (a): 2023 Backtest MAE with coverage labels
    ct_bt = bt_hub[bt_hub.cooling_type == "cooling_tower"].set_index("huc8").loc[hucs]
    de_bt = bt_hub[bt_hub.cooling_type == "direct_evaporative"].set_index("huc8").loc[hucs]

    b1 = ax1.bar(x - w / 2, ct_bt["mae_mgd"], w, color=TEAL, label="Cooling Tower (RF)")
    b2 = ax1.bar(x + w / 2, de_bt["mae_mgd"], w, color=AMBER, label="Direct Evap. (XGB)")
    ax1.axhline(0.05, color=CRIMSON, linestyle="--", linewidth=0.9, label="0.05 MGD target")
    ax1.set_ylim(0, 0.036)
    ax1.set_ylabel("2023 Held-Out MAE (MGD)")
    ax1.set_title("(a) 2023 Backtest MAE & Coverage")
    ax1.set_xticks(x)
    ax1.set_xticklabels([short_names[h] for h in hucs])
    ax1.grid(axis="y", linestyle=":", alpha=0.5)
    ax1.legend(loc="upper right", frameon=True, framealpha=0.92, fontsize=6.4)

    for rect, cov in zip(b1, ct_bt["cov90_pct"], strict=True):
        ax1.text(
            rect.get_x() + rect.get_width() / 2 - 0.03,
            rect.get_height() + 0.0008,
            f"{cov:.0f}%",
            ha="center",
            va="bottom",
            fontsize=5.8,
            color=TEAL,
            fontweight="bold",
        )
    for rect, cov in zip(b2, de_bt["cov90_pct"], strict=True):
        ax1.text(
            rect.get_x() + rect.get_width() / 2 + 0.03,
            rect.get_height() + 0.0008,
            f"{cov:.0f}%",
            ha="center",
            va="bottom",
            fontsize=5.8,
            color=AMBER,
            fontweight="bold",
        )

    ax1.annotate(
        "Feb freeze cliff",
        xy=(2 - w / 2, ct_bt.loc["07100008", "mae_mgd"] + 0.0022),
        xytext=(0.15, 0.0305),
        fontsize=6.3,
        color=CRIMSON,
        arrowprops={"arrowstyle": "->", "color": CRIMSON, "lw": 0.85},
    )

    # Panel (b): LOHO Spatial Generalization 90% Coverage
    ct_loho = loho[loho.cooling_type == "cooling_tower"].set_index("held_out_huc8").loc[hucs]
    de_loho = loho[loho.cooling_type == "direct_evaporative"].set_index("held_out_huc8").loc[hucs]

    b3 = ax2.bar(x - w / 2, ct_loho["cov90_pct"], w, color=TEAL, label="Cooling Tower")
    b4 = ax2.bar(x + w / 2, de_loho["cov90_pct"], w, color=AMBER, label="Direct Evap.")
    ax2.axhline(90.0, color=CRIMSON, linestyle="--", linewidth=0.9, label="Nominal 90%")
    ax2.set_ylim(50, 112)
    ax2.set_ylabel("Unseen-Hub 90% Coverage (%)")
    ax2.set_title("(b) Leave-One-Hub-Out Coverage")
    ax2.set_xticks(x)
    ax2.set_xticklabels([short_names[h] for h in hucs])
    ax2.grid(axis="y", linestyle=":", alpha=0.5)
    ax2.legend(loc="lower left", frameon=True, framealpha=0.94, fontsize=6.4)

    for rect in b3:
        ax2.text(
            rect.get_x() + rect.get_width() / 2 - 0.03,
            rect.get_height() + 1.1,
            f"{rect.get_height():.0f}%",
            ha="center",
            va="bottom",
            fontsize=5.7,
            color=TEAL,
        )
    for rect in b4:
        ax2.text(
            rect.get_x() + rect.get_width() / 2 + 0.03,
            rect.get_height() + 1.1,
            f"{rect.get_height():.0f}%",
            ha="center",
            va="bottom",
            fontsize=5.7,
            color=AMBER,
        )

    ax2.annotate(
        "Hot-desert shift\n(66.7%, MAE 0.020)",
        xy=(4 + w / 2, de_loho.loc["15060106", "cov90_pct"] + 0.8),
        xytext=(2.65, 57.5),
        fontsize=6.2,
        color=CRIMSON,
        bbox={
            "boxstyle": "round,pad=0.18",
            "fc": "#FFFFFF",
            "ec": CRIMSON,
            "lw": 0.6,
            "alpha": 0.92,
        },
        arrowprops={"arrowstyle": "->", "color": CRIMSON, "lw": 0.85},
    )

    _save(fig, "fig2_backtest_and_loho")


def make_fig3_heteroscedasticity_and_cliff() -> None:
    """Two-panel error-analysis figure: (a) capacity heteroscedasticity, (b) 2025 freezing cliff."""
    bt_cap = pd.read_csv(A4_EV / "backtest-2023-by-capacity.csv")
    raw_js = (PROJECT_ROOT / "src/web/demo-data.js").read_text(encoding="utf-8")
    bundle = json.loads(raw_js.removeprefix("window.DEMO_DATA = ").rstrip(";\n"))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.4, 3.0), gridspec_kw={"wspace": 0.44})

    # Panel (a): Capacity-stratified MAE & 90% Coverage
    ct = bt_cap[bt_cap.cooling_type == "cooling_tower"].sort_values("facility_mw")
    de = bt_cap[bt_cap.cooling_type == "direct_evaporative"].sort_values("facility_mw")
    mws = ct["facility_mw"].to_numpy()

    l1 = ax1.plot(mws, ct["mae_mgd"], "o-", color=TEAL, lw=1.45, ms=4, label="CT MAE (MGD)")
    l2 = ax1.plot(mws, de["mae_mgd"], "s-", color=AMBER, lw=1.45, ms=4, label="DE MAE (MGD)")
    ax1.set_xlabel("Facility IT Capacity (MW)")
    ax1.set_ylabel("2023 Backtest MAE (MGD)", color=SLATE)
    ax1.set_ylim(0, 0.023)
    ax1.set_xticks(mws)
    ax1.grid(True, linestyle=":", alpha=0.45)

    ax1r = ax1.twinx()
    l3 = ax1r.plot(
        mws, ct["cov90_pct"], "o--", color=TEAL, lw=1.0, ms=3.3, alpha=0.75, label="CT 90% Cov."
    )
    l4 = ax1r.plot(
        mws, de["cov90_pct"], "s--", color=AMBER, lw=1.0, ms=3.3, alpha=0.75, label="DE 90% Cov."
    )
    ax1r.axhline(90.0, color=CRIMSON, linestyle=":", linewidth=0.9)
    ax1r.set_ylabel("90% Interval Coverage (%)", color=CRIMSON)
    ax1r.set_ylim(55, 105)
    ax1r.tick_params(axis="y", colors=CRIMSON)
    ax1.set_title("(a) Heteroscedasticity vs. Constant Radius")

    lines = l1 + l2 + l3 + l4
    labels = [line.get_label() for line in lines]
    ax1.legend(lines, labels, loc="lower left", fontsize=6.0, ncol=2, frameon=True, framealpha=0.94)

    # Panel (b): 2025 Observed vs Projected Monthly Cooling Tower (40 MW)
    months = np.arange(1, 13)
    month_lbl = ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"]
    for huc, name, col in (("02070008", "N. VA", BLUE), ("15060106", "Phoenix", AMBER)):
        proj_mid, proj_lo, proj_hi, obs25 = [], [], [], []
        for m in months:
            s = bundle["future_series"][huc]["cooling_tower"]["40"][str(m)]
            p, lo, hi = s["proj"][0]
            proj_mid.append(p)
            proj_lo.append(lo)
            proj_hi.append(hi)
            obs25.append(s["obs"]["2025"])
        ax2.fill_between(months, proj_lo, proj_hi, color=col, alpha=0.16)
        ax2.plot(months, proj_mid, "-", color=col, lw=1.35, label=f"{name} '25 proj.")
        ax2.plot(
            months, obs25, "o", color=col, ms=4.0, mfc="#FFFFFF", mew=1.25, label=f"{name} '25 obs."
        )

    ax2.annotate(
        "Jan/Feb/Dec cold snaps\n(T_wb < 0°C cliff)",
        xy=(1.05, 0.008),
        xytext=(3.2, 0.145),
        fontsize=6.2,
        color=CRIMSON,
        bbox={
            "boxstyle": "round,pad=0.18",
            "fc": "#FFFFFF",
            "ec": CRIMSON,
            "lw": 0.6,
            "alpha": 0.92,
        },
        arrowprops={"arrowstyle": "->", "color": CRIMSON, "lw": 0.85},
    )
    ax2.set_xlabel("Calendar Month (2025, 40 MW Cooling Tower)")
    ax2.set_ylabel("Cooling Consumption (MGD)")
    ax2.set_title("(b) 2025 Observed Weather vs. Projection")
    ax2.set_xticks(months)
    ax2.set_xticklabels(month_lbl)
    ax2.set_ylim(-0.025, 0.45)
    ax2.grid(True, linestyle=":", alpha=0.45)
    ax2.legend(
        loc="lower center",
        bbox_to_anchor=(0.56, 0.01),
        fontsize=6.0,
        ncol=2,
        frameon=True,
        framealpha=0.94,
    )

    _save(fig, "fig3_heteroscedasticity_and_cliff")


def make_fig4_missingness_and_evolution() -> None:
    """Two-panel figure: (a) missingness & biased-donor audit, (b) A2->A4 progression."""
    miss = pd.read_csv(A3_EV / "missingness-summary.csv")
    biased = pd.read_csv(A2_EV / "biased-donor-diagnostic.csv")
    a4_bm = json.loads((A4_EV / "us-hubs-benchmark-summary.json").read_text())

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.2, 2.95), gridspec_kw={"wspace": 0.30})

    # Panel (a): Within-tolerance fraction
    cats = ["Unbiased\n10%", "Unbiased\n25%", "Unbiased\n40%", "Biased Donor\n40%"]
    x = np.arange(len(cats))
    w = 0.36

    sp_vals = [
        100.0
        * miss[(miss.strategy == "spatial_nearest") & (miss.missing_rate == r)][
            "tolerance_coverage"
        ].iloc[0]
        for r in (0.1, 0.25, 0.4)
    ] + [100.0 * biased[biased.strategy == "spatial_nearest"]["tolerance_coverage"].iloc[0]]
    lt_vals = [
        100.0
        * miss[(miss.strategy == "linear_time") & (miss.missing_rate == r)][
            "tolerance_coverage"
        ].iloc[0]
        for r in (0.1, 0.25, 0.4)
    ] + [100.0 * biased[biased.strategy == "linear_time"]["tolerance_coverage"].iloc[0]]

    b1 = ax1.bar(x - w / 2, sp_vals, w, color=TEAL, label="Spatial nearest donor")
    b2 = ax1.bar(x + w / 2, lt_vals, w, color=BLUE, label="Retrospective linear time")
    ax1.axhline(95.0, color=CRIMSON, linestyle="--", linewidth=0.9, label="95% stability criterion")
    ax1.set_ylim(45, 111)
    ax1.set_ylabel("Changes within ±0.05 MGD (%)")
    ax1.set_title("(a) Missingness & Biased-Donor Audit")
    ax1.set_xticks(x)
    ax1.set_xticklabels(cats, fontsize=6.8)
    ax1.grid(axis="y", linestyle=":", alpha=0.45)
    ax1.legend(loc="lower left", fontsize=6.3, frameon=True, framealpha=0.94)

    for rect in list(b1) + list(b2):
        h = rect.get_height()
        lbl = "100%" if h >= 99.95 else f"{h:.1f}%"
        ax1.text(
            rect.get_x() + rect.get_width() / 2,
            h + 1.2,
            lbl,
            ha="center",
            va="bottom",
            fontsize=6.0,
            fontweight="bold" if h < 95 else "normal",
            color=CRIMSON if h < 95 else SLATE,
        )

    # Panel (b): Milestone progression (RF vs XGBoost bounded test MAE across A2, A3, A4)
    groups = ["A2\nCT", "A3\nCT", "A4 WUE\nCT", "A2\nDE", "A3\nDE", "A4 WUE\nDE"]
    xg = np.arange(len(groups))
    rf_mae = [
        0.004890,
        0.004737,
        a4_bm["technologies"]["cooling_tower"]["candidates"]["random_forest"]["test_bounded"][
            "mae_mgd"
        ],
        0.003842,
        0.003967,
        a4_bm["technologies"]["direct_evaporative"]["candidates"]["random_forest"]["test_bounded"][
            "mae_mgd"
        ],
    ]
    xgb_mae = [
        0.003668,
        0.003497,
        a4_bm["technologies"]["cooling_tower"]["candidates"]["xgboost"]["test_bounded"]["mae_mgd"],
        0.003191,
        0.003284,
        a4_bm["technologies"]["direct_evaporative"]["candidates"]["xgboost"]["test_bounded"][
            "mae_mgd"
        ],
    ]

    b3 = ax2.bar(xg - w / 2, [v * 1000 for v in rf_mae], w, color=TEAL, label="RandomForest")
    b4 = ax2.bar(xg + w / 2, [v * 1000 for v in xgb_mae], w, color=AMBER, label="XGBoost")
    ax2.set_ylabel("Held-Out Test MAE (k gal/day)")
    ax2.set_title("(b) Model Selection (A2 → A3 → A4)")
    ax2.set_xticks(xg)
    ax2.set_xticklabels(groups, fontsize=6.7)
    ax2.set_ylim(0, 12.6)
    ax2.grid(axis="y", linestyle=":", alpha=0.45)
    ax2.legend(loc="upper left", fontsize=6.4, frameon=True, framealpha=0.94)

    winners = [1, 1, 0, 1, 1, 1]
    for idx, win in enumerate(winners):
        bar = b3[idx] if win == 0 else b4[idx]
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.22,
            "★",
            ha="center",
            va="bottom",
            fontsize=7.5,
            color=CRIMSON,
        )
    ax2.annotate(
        "RF beats XGB on\nreal-weather WUE",
        xy=(2 - w / 2, rf_mae[2] * 1000 + 0.9),
        xytext=(2.55, 10.6),
        fontsize=6.1,
        color=TEAL,
        bbox={"boxstyle": "round,pad=0.16", "fc": "#FFFFFF", "ec": TEAL, "lw": 0.6, "alpha": 0.92},
        arrowprops={"arrowstyle": "->", "color": TEAL, "lw": 0.85},
    )

    _save(fig, "fig4_missingness_and_evolution")


def main() -> None:
    make_fig1_architecture()
    make_fig2_backtest_and_loho()
    make_fig3_heteroscedasticity_and_cliff()
    make_fig4_missingness_and_evolution()
    print(f"Generated 4 refined vector PDF figures in {FIG_DIR}")


if __name__ == "__main__":
    main()
