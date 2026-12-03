"""Reproducible Assignment 4 (Final Project Paper) evaluation suite.

Computes and persists inspectable empirical evidence under ``docs/a4/evidence/``:
1. Us-hubs (ACM e-Energy 2024 WUE) benchmark vs. training-median baseline,
   feature importances, clipping diagnostics, and hot-drought slice metrics.
2. 2023 held-out temporal backtest across 6 U.S. hubs x 12 months x 7 capacities
   (overall, per-hub, per-capacity heteroscedasticity, and outlier breakdown).
3. Leave-One-Hub-Out (LOHO) spatial generalization study across the 6 hubs.
4. 2025-2026 observed weather/streamflow validation against 2025-2030 projections.
5. Verified state water withdrawal regulation retrieval & geographic eligibility audit.
6. SHA-256 manifest for reproducibility.
"""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.export_demo_data import CAPACITY_STEPS_MW, build_demo_bundle
from scripts.train_wue_model import (
    HUB_CITY_SPLITS,
    LITERS_PER_MILLION_GALLONS,
    build_2023_backtest_table,
    build_training_table,
    load_hub_daily_wue,
)
from src.api.app import WATERSHED_NAMES
from src.grounding.store import PermitStore
from src.models.regression import FEATURE_COLUMNS, ForecastModel, train_model
from src.rules.thermodynamic import CoolingType

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_DIR = PROJECT_ROOT / "docs" / "a4" / "evidence"
US_HUBS_DIR = PROJECT_ROOT / "data" / "processed" / "us-hubs"
PERMITS_JSONL = PROJECT_ROOT / "data" / "permits" / "us_water_regulations.jsonl"
ENV_2024_CSV = PROJECT_ROOT / "data" / "observed" / "environment_2024.csv"
ENV_2025_CSV = PROJECT_ROOT / "data" / "observed" / "environment_2025.csv"
ENV_2026_CSV = PROJECT_ROOT / "data" / "observed" / "environment_2026.csv"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git_head() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=PROJECT_ROOT, text=True
        ).strip()
        return out
    except Exception:
        return "unknown"


def evaluate_us_hubs_model() -> dict:
    """Evaluate the trained us-hubs model against baseline, clipping, and hot-drought slices."""
    train_df = pd.read_csv(US_HUBS_DIR / "training.csv")
    model = ForecastModel.load(US_HUBS_DIR / "model.joblib")
    summary: dict = {"data_kind": model.data_kind, "technologies": {}}

    for cooling in ("cooling_tower", "direct_evaporative", "air_cooled"):
        info = model.benchmark[cooling]
        selected = info["selected"]
        grp = train_df[train_df.cooling_type == cooling].copy()
        grp["date"] = pd.to_datetime(grp["date"], utc=True).dt.normalize()
        grp = grp.sort_values("date")
        split = info["split"]
        tr = grp[grp.date < pd.Timestamp(split["train_end_exclusive"])]
        te = grp[grp.date >= pd.Timestamp(split["calibration_end_exclusive"])].copy()
        te["month"] = te["date"].dt.month

        med = float(tr["consumption_mgd"].median())
        y_te = te["consumption_mgd"].to_numpy(dtype=float)
        base_mae = float(np.mean(np.abs(y_te - med)))
        base_rmse = float(np.sqrt(np.mean((y_te - med) ** 2)))

        preds = model.predict(te, cooling)
        y_raw = np.array([p.raw_mgd for p in preds], dtype=float)
        y_bnd = np.array([p.predicted_mgd for p in preds], dtype=float)
        low_clips = sum(1 for p in preds if p.raw_mgd < p.bounds.min_mgd)
        high_clips = sum(1 for p in preds if p.raw_mgd > p.bounds.max_mgd)

        hd_mask = (te["pdsi"] <= -3.0) & (te["dry_bulb_c"] >= 30.0)
        hd_y = y_te[hd_mask.to_numpy()]
        hd_p = y_bnd[hd_mask.to_numpy()]
        hd_info = {
            "n_rows": int(len(hd_y)),
            "mae_mgd": None if len(hd_y) == 0 else float(np.mean(np.abs(hd_y - hd_p))),
            "signed_bias_mgd": None if len(hd_y) == 0 else float(np.mean(hd_p - hd_y)),
            "underpredicted_count": int(np.sum(hd_p < hd_y)) if len(hd_y) else 0,
        }

        pipe = model.models[cooling].estimator
        reg = pipe.named_steps["regress"]
        importances = {
            col: round(float(val), 6)
            for col, val in zip(
                FEATURE_COLUMNS, reg.feature_importances_[: len(FEATURE_COLUMNS)], strict=True
            )
        }

        summary["technologies"][cooling] = {
            "selected": selected,
            "split": split,
            "interval90_radius_mgd": float(info["interval90_radius_mgd"]),
            "test_interval90_coverage": float(info["test_interval90_coverage"]),
            "train_median_mgd": med,
            "baseline_mae_mgd": base_mae,
            "baseline_rmse_mgd": base_rmse,
            "candidates": info["candidates"],
            "selected_test_raw_mae_mgd": float(np.mean(np.abs(y_te - y_raw))),
            "selected_test_bounded_mae_mgd": float(np.mean(np.abs(y_te - y_bnd))),
            "clipped_low_count": low_clips,
            "clipped_high_count": high_clips,
            "clipped_total_count": low_clips + high_clips,
            "hot_drought_slice": hd_info,
            "feature_importances": importances,
        }
    return summary


def evaluate_2023_backtest(bundle: dict) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    """Compute overall, per-hub, and per-capacity metrics on the 2023 held-out backtest."""
    overall: dict = {}
    hub_rows: list[dict] = []
    cap_rows: list[dict] = []

    for cooling in ("cooling_tower", "direct_evaporative"):
        all_err, all_abs, all_sq, all_act, all_pred, all_hit = [], [], [], [], [], []
        worst_outliers: list[dict] = []

        for ws in bundle["watersheds"]:
            huc = ws["huc8"]
            h_err, h_abs, h_sq, h_hit = [], [], [], []
            h40_abs, h40_hit = [], []

            for mw in CAPACITY_STEPS_MW:
                months = bundle["backtest_2023"][huc][cooling][str(mw)]
                for m_str, pt in months.items():
                    err = pt["predicted_mgd"] - pt["actual_mgd"]
                    hit = pt["interval90_min_mgd"] <= pt["actual_mgd"] <= pt["interval90_max_mgd"]
                    all_err.append(err)
                    all_abs.append(abs(err))
                    all_sq.append(err**2)
                    all_act.append(pt["actual_mgd"])
                    all_pred.append(pt["predicted_mgd"])
                    all_hit.append(hit)
                    h_err.append(err)
                    h_abs.append(abs(err))
                    h_sq.append(err**2)
                    h_hit.append(hit)
                    if mw == 40:
                        h40_abs.append(abs(err))
                        h40_hit.append(hit)
                    worst_outliers.append(
                        {
                            "huc8": huc,
                            "hub": ws["name"],
                            "cooling_type": cooling,
                            "facility_mw": mw,
                            "month": int(m_str),
                            "dry_bulb_c": pt["dry_bulb_c"],
                            "predicted_mgd": pt["predicted_mgd"],
                            "actual_mgd": pt["actual_mgd"],
                            "error_mgd": round(err, 6),
                            "abs_error_mgd": round(abs(err), 6),
                        }
                    )

            hub_rows.append(
                {
                    "cooling_type": cooling,
                    "huc8": huc,
                    "hub": ws["name"],
                    "n_points": len(h_abs),
                    "mae_mgd": round(float(np.mean(h_abs)), 6),
                    "rmse_mgd": round(float(np.sqrt(np.mean(h_sq))), 6),
                    "signed_bias_mgd": round(float(np.mean(h_err)), 6),
                    "cov90_pct": round(100.0 * float(np.mean(h_hit)), 2),
                    "cov90_hits": int(sum(h_hit)),
                    "mae_40mw_mgd": round(float(np.mean(h40_abs)), 6),
                    "cov90_40mw_hits": int(sum(h40_hit)),
                }
            )

        for mw in CAPACITY_STEPS_MW:
            c_abs, c_sq, c_err, c_hit = [], [], [], []
            for ws in bundle["watersheds"]:
                huc = ws["huc8"]
                for pt in bundle["backtest_2023"][huc][cooling][str(mw)].values():
                    err = pt["predicted_mgd"] - pt["actual_mgd"]
                    hit = pt["interval90_min_mgd"] <= pt["actual_mgd"] <= pt["interval90_max_mgd"]
                    c_abs.append(abs(err))
                    c_sq.append(err**2)
                    c_err.append(err)
                    c_hit.append(hit)
            cap_rows.append(
                {
                    "cooling_type": cooling,
                    "facility_mw": mw,
                    "n_points": len(c_abs),
                    "mae_mgd": round(float(np.mean(c_abs)), 6),
                    "rmse_mgd": round(float(np.sqrt(np.mean(c_sq))), 6),
                    "max_abs_error_mgd": round(float(np.max(c_abs)), 6),
                    "signed_bias_mgd": round(float(np.mean(c_err)), 6),
                    "cov90_pct": round(100.0 * float(np.mean(c_hit)), 2),
                    "cov90_hits": int(sum(c_hit)),
                }
            )

        y_t = np.array(all_act)
        y_p = np.array(all_pred)
        r2 = float(1.0 - np.sum((y_t - y_p) ** 2) / np.sum((y_t - np.mean(y_t)) ** 2))
        worst_outliers.sort(key=lambda r: r["abs_error_mgd"], reverse=True)
        overall[cooling] = {
            "n_points": len(all_abs),
            "mae_mgd": round(float(np.mean(all_abs)), 6),
            "rmse_mgd": round(float(np.sqrt(np.mean(all_sq))), 6),
            "signed_bias_mgd": round(float(np.mean(all_err)), 6),
            "r2": round(r2, 6),
            "cov90_hits": int(sum(all_hit)),
            "cov90_pct": round(100.0 * float(np.mean(all_hit)), 2),
            "top_5_outliers": worst_outliers[:5],
        }

    return overall, pd.DataFrame(hub_rows), pd.DataFrame(cap_rows)


def evaluate_leave_one_hub_out() -> pd.DataFrame:
    """Spatial generalization: train on 5 hubs (2019-2022) and test on unseen 6th hub (2023)."""
    daily_wue = load_hub_daily_wue()
    train_pool = daily_wue[daily_wue["date"] < pd.Timestamp("2023-01-01")].reset_index(drop=True)
    test_2023 = daily_wue[daily_wue["date"] >= pd.Timestamp("2023-01-01")].reset_index(drop=True)
    env24 = pd.read_csv(ENV_2024_CSV, dtype={"huc8": str})
    env_lookup = {
        (str(r.huc8), int(r.month)): (float(r.historical_streamflow_mgd), float(r.pdsi))
        for r in env24.itertuples(index=False)
    }

    rows: list[dict] = []
    for held_huc, (held_city, _) in HUB_CITY_SPLITS.items():
        sub_train_days = train_pool[train_pool["huc8"] != held_huc].reset_index(drop=True)
        train_tbl = build_training_table(sub_train_days, seed=42)
        loho_model = train_model(train_tbl, data_kind="synthetic", seed=42)

        sub_test_days = test_2023[test_2023["huc8"] == held_huc].reset_index(drop=True)
        monthly_gt = build_2023_backtest_table(sub_test_days)

        for cooling in (CoolingType.COOLING_TOWER, CoolingType.DIRECT_EVAPORATIVE):
            wue_col = (
                "wue_cooling_tower"
                if cooling == CoolingType.COOLING_TOWER
                else "wue_direct_evaporative"
            )
            abs_e, sq_e, errs, hits = [], [], [], []
            for mw in CAPACITY_STEPS_MW:
                feat_rows, actuals = [], []
                for row in monthly_gt.itertuples(index=False):
                    q_mgd, pdsi = env_lookup.get((held_huc, int(row.month)), (100.0, 0.0))
                    feat_rows.append(
                        {
                            "facility_mw": float(mw),
                            "dry_bulb_c": float(row.dry_bulb_c),
                            "wet_bulb_c": float(row.wet_bulb_c),
                            "historical_streamflow_mgd": q_mgd,
                            "pdsi": pdsi,
                            "month": int(row.month),
                        }
                    )
                    actuals.append(
                        mw
                        * 1000.0
                        * 24.0
                        * float(getattr(row, wue_col))
                        / LITERS_PER_MILLION_GALLONS
                    )
                preds = loho_model.predict(pd.DataFrame(feat_rows), cooling)
                for pred, act in zip(preds, actuals, strict=True):
                    e = pred.predicted_mgd - act
                    abs_e.append(abs(e))
                    sq_e.append(e**2)
                    errs.append(e)
                    hits.append(pred.interval90_min_mgd <= act <= pred.interval90_max_mgd)

            rows.append(
                {
                    "held_out_huc8": held_huc,
                    "held_out_city": held_city,
                    "hub": WATERSHED_NAMES.get(held_huc, held_city),
                    "cooling_type": cooling.value,
                    "selected_model": loho_model.models[cooling.value].name,
                    "n_points": len(abs_e),
                    "mae_mgd": round(float(np.mean(abs_e)), 6),
                    "rmse_mgd": round(float(np.sqrt(np.mean(sq_e))), 6),
                    "signed_bias_mgd": round(float(np.mean(errs)), 6),
                    "cov90_pct": round(100.0 * float(np.mean(hits)), 2),
                    "cov90_hits": int(sum(hits)),
                }
            )
    return pd.DataFrame(rows)


def evaluate_2025_2026_projections(bundle: dict) -> pd.DataFrame:
    """Compare 2025-2026 observed-weather model outputs against 2025-2030 trend projections."""
    rows: list[dict] = []
    for yr_idx, yr in ((0, "2025"), (1, "2026")):
        for cooling in ("cooling_tower", "direct_evaporative"):
            for ws in bundle["watersheds"]:
                huc = ws["huc8"]
                all_abs, all_hit, m40_abs, m40_hit = [], [], [], []
                miss_months_40: list[int] = []
                for mw in CAPACITY_STEPS_MW:
                    for m_str, series in bundle["future_series"][huc][cooling][str(mw)].items():
                        obs = series["obs"].get(yr)
                        if obs is None:
                            continue
                        p_val, p_lo, p_hi = series["proj"][yr_idx]
                        err = abs(obs - p_val)
                        hit = p_lo <= obs <= p_hi
                        all_abs.append(err)
                        all_hit.append(hit)
                        if mw == 40:
                            m40_abs.append(err)
                            m40_hit.append(hit)
                            if not hit:
                                miss_months_40.append(int(m_str))
                rows.append(
                    {
                        "year": int(yr),
                        "cooling_type": cooling,
                        "huc8": huc,
                        "hub": ws["name"],
                        "n_all_points": len(all_abs),
                        "all_cap_mae_mgd": round(float(np.mean(all_abs)), 6),
                        "all_cap_cov_pct": round(100.0 * float(np.mean(all_hit)), 2),
                        "n_40mw_months": len(m40_abs),
                        "mae_40mw_mgd": round(float(np.mean(m40_abs)), 6),
                        "cov_40mw_hits": int(sum(m40_hit)),
                        "missed_months_40mw": ",".join(str(m) for m in sorted(miss_months_40)),
                    }
                )
    return pd.DataFrame(rows)


def evaluate_permit_retrieval() -> dict:
    """Evaluate verified state water regulation retrieval and geographic eligibility filtering."""
    store = PermitStore.from_jsonl(PERMITS_JSONL)
    expected_doc_by_huc = {
        "02070008": "va-9vac25-200-30",
        "15060106": "az-ars-45-632",
        "12030102": "tx-water-code-11-121",
        "05060001": "oh-orc-1521-16",
        "07100008": "ia-567-iac-50-1",
        "17070105": "or-ors-537-130",
    }
    query = (
        "cooling tower cooling water withdrawal allocation permit "
        "drought municipal watershed reporting cap"
    )
    cases = []
    exact_hits = 0
    verbatim_ok = 0
    cross_jurisdiction_leaks = 0

    raw_texts = {}
    for line in PERMITS_JSONL.read_text(encoding="utf-8").splitlines():
        if line.strip():
            obj = json.loads(line)
            raw_texts[obj["document_id"]] = obj["text"]

    for huc, expected_id in expected_doc_by_huc.items():
        excerpts = store.retrieve(query, huc8=huc, top_k=3)
        returned_ids = [ex.chunk.permit.document_id for ex in excerpts]
        top_hit = len(returned_ids) == 1 and returned_ids[0] == expected_id
        exact_hits += int(top_hit)
        leaked = any(doc_id != expected_id for doc_id in returned_ids)
        cross_jurisdiction_leaks += int(leaked)
        verbatim = bool(excerpts) and excerpts[0].chunk.text in raw_texts[expected_id]
        verbatim_ok += int(verbatim)
        cases.append(
            {
                "huc8": huc,
                "expected_doc": expected_id,
                "returned_docs": returned_ids,
                "top_score": round(excerpts[0].score, 4) if excerpts else 0.0,
                "exact_match": top_hit,
                "verbatim_excerpt": verbatim,
                "cross_jurisdiction_leak": leaked,
            }
        )

    # Negative out-of-jurisdiction probes
    neg_hucs = ["99999999", "01010001", "18090203"]
    neg_passed = 0
    for nh in neg_hucs:
        excerpts = store.retrieve(query, huc8=nh, top_k=3)
        ok = len(excerpts) == 0
        neg_passed += int(ok)
        if not ok:
            cross_jurisdiction_leaks += 1
        cases.append(
            {
                "huc8": nh,
                "expected_doc": None,
                "returned_docs": [ex.chunk.permit.document_id for ex in excerpts],
                "top_score": round(excerpts[0].score, 4) if excerpts else 0.0,
                "exact_match": ok,
                "verbatim_excerpt": None,
                "cross_jurisdiction_leak": not ok,
            }
        )

    return {
        "corpus_size_chunks": len(store.chunks),
        "positive_hubs_total": len(expected_doc_by_huc),
        "positive_exact_matches": exact_hits,
        "verbatim_fidelity_matches": verbatim_ok,
        "negative_out_of_area_total": len(neg_hucs),
        "negative_zero_leak_passed": neg_passed,
        "cross_jurisdiction_leaks_total": cross_jurisdiction_leaks,
        "cases": cases,
    }


def main() -> None:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    bundle = build_demo_bundle(US_HUBS_DIR)

    us_hubs_summary = evaluate_us_hubs_model()
    bt_overall, bt_hubs_df, bt_caps_df = evaluate_2023_backtest(bundle)
    loho_df = evaluate_leave_one_hub_out()
    proj_df = evaluate_2025_2026_projections(bundle)
    permit_audit = evaluate_permit_retrieval()

    (EVIDENCE_DIR / "us-hubs-benchmark-summary.json").write_text(
        json.dumps(us_hubs_summary, indent=2) + "\n", encoding="utf-8"
    )
    (EVIDENCE_DIR / "backtest-2023-overall.json").write_text(
        json.dumps(bt_overall, indent=2) + "\n", encoding="utf-8"
    )
    bt_hubs_df.to_csv(EVIDENCE_DIR / "backtest-2023-by-hub.csv", index=False)
    bt_caps_df.to_csv(EVIDENCE_DIR / "backtest-2023-by-capacity.csv", index=False)
    loho_df.to_csv(EVIDENCE_DIR / "leave-one-hub-out.csv", index=False)
    proj_df.to_csv(EVIDENCE_DIR / "projections-2025-2026-validation.csv", index=False)
    (EVIDENCE_DIR / "permit-retrieval-audit.json").write_text(
        json.dumps(permit_audit, indent=2) + "\n", encoding="utf-8"
    )

    artifacts = sorted(
        p.name for p in EVIDENCE_DIR.iterdir() if p.is_file() and p.name != "manifest.json"
    )
    manifest = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "git_head": _git_head(),
        "python_version": platform.python_version(),
        "seed": 42,
        "artifacts_sha256": {name: _sha256(EVIDENCE_DIR / name) for name in artifacts},
    }
    (EVIDENCE_DIR / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )

    print("=== A4 EVALUATION COMPLETE ===")
    print("\n--- Leave-One-Hub-Out Spatial Generalization ---")
    print(loho_df.to_string(index=False))
    print("\n--- Verified State Regulation Retrieval Audit ---")
    print(
        f"Positive exact: {permit_audit['positive_exact_matches']}/"
        f"{permit_audit['positive_hubs_total']}, "
        f"Verbatim: {permit_audit['verbatim_fidelity_matches']}/"
        f"{permit_audit['positive_hubs_total']}, "
        f"Negatives clean: {permit_audit['negative_zero_leak_passed']}/"
        f"{permit_audit['negative_out_of_area_total']}, "
        f"Leaks: {permit_audit['cross_jurisdiction_leaks_total']}"
    )
    print(f"\nSaved {len(artifacts) + 1} evidence files to {EVIDENCE_DIR}")


if __name__ == "__main__":
    main()
