import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.api.app import (
    ForecastRequest,
    ForecastResources,
    forecast,
    list_watersheds,
)
from src.demo import create_demo
from src.grounding.store import PermitStore
from src.ingestion.snapshots import EnvironmentData
from src.models.regression import ForecastModel
from src.rules.thermodynamic import LITERS_PER_MILLION_GALLONS, CoolingType

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REAL_HUBS_DIR = PROJECT_ROOT / "data" / "processed" / "us-hubs"
BACKTEST_2023_CSV = PROJECT_ROOT / "data" / "observed" / "wue_backtest_2023.csv"
HISTORY_2019_2023_CSV = PROJECT_ROOT / "data" / "observed" / "wue_history_2019_2023.csv"
OBSERVED_2025_CSV = PROJECT_ROOT / "data" / "observed" / "environment_2025.csv"
OBSERVED_2026_CSV = PROJECT_ROOT / "data" / "observed" / "environment_2026.csv"
DEMO_DIR = PROJECT_ROOT / "data" / "processed" / "demo"
OUTPUT_PATH = PROJECT_ROOT / "src" / "web" / "demo-data.js"
CAPACITY_STEPS_MW = (10, 25, 40, 60, 80, 100, 150)
HISTORICAL_YEARS = (2019, 2020, 2021, 2022, 2023, 2024)
PROJECTION_YEARS = (2025, 2026, 2027, 2028, 2029, 2030)


def resolve_data_dir(data_dir: Path | None = None) -> Path:
    if data_dir is not None:
        return data_dir
    if (REAL_HUBS_DIR / "model.joblib").exists() and (REAL_HUBS_DIR / "environment.csv").exists():
        return REAL_HUBS_DIR
    return DEMO_DIR


def _build_backtest_2023(
    resources: ForecastResources, watersheds: list[dict], backtest_path: Path = BACKTEST_2023_CSV
) -> dict[str, dict]:
    if not backtest_path.exists():
        return {}

    gt_frame = pd.read_csv(backtest_path, dtype={"huc8": str})
    env_lookup = {
        (ws["huc8"], c["month"]): c for ws in watersheds for c in ws["monthly_conditions"]
    }
    backtest: dict[str, dict] = {}

    for huc8, group in gt_frame.groupby("huc8", sort=True):
        group = group.sort_values("month")
        backtest[str(huc8)] = {}
        for cooling in (CoolingType.COOLING_TOWER, CoolingType.DIRECT_EVAPORATIVE):
            cooling_key = cooling.value
            wue_col = (
                "wue_cooling_tower"
                if cooling == CoolingType.COOLING_TOWER
                else "wue_direct_evaporative"
            )
            backtest[str(huc8)][cooling_key] = {}
            for mw in CAPACITY_STEPS_MW:
                feature_rows = []
                actuals = []
                months = []
                temps = []
                for row in group.itertuples(index=False):
                    month = int(row.month)
                    env = env_lookup.get((str(huc8), month), {})
                    feature_rows.append(
                        {
                            "facility_mw": float(mw),
                            "dry_bulb_c": float(row.dry_bulb_c),
                            "wet_bulb_c": float(row.wet_bulb_c),
                            "historical_streamflow_mgd": float(
                                env.get("historical_streamflow_mgd", 100.0)
                            ),
                            "pdsi": float(env.get("pdsi", 0.0)),
                            "month": month,
                        }
                    )
                    wue = float(getattr(row, wue_col))
                    actual_mgd = mw * 1000.0 * 24.0 * wue / LITERS_PER_MILLION_GALLONS
                    actuals.append(actual_mgd)
                    months.append(month)
                    temps.append(float(row.dry_bulb_c))

                preds = resources.model.predict(pd.DataFrame(feature_rows), cooling)
                monthly_bt: dict[str, dict] = {}
                for month, pred, actual_mgd, temp_c in zip(
                    months, preds, actuals, temps, strict=True
                ):
                    monthly_bt[str(month)] = {
                        "predicted_mgd": round(pred.predicted_mgd, 6),
                        "interval90_min_mgd": round(pred.interval90_min_mgd, 6),
                        "interval90_max_mgd": round(pred.interval90_max_mgd, 6),
                        "actual_mgd": round(actual_mgd, 6),
                        "dry_bulb_c": round(temp_c, 2),
                    }
                backtest[str(huc8)][cooling_key][str(mw)] = monthly_bt

    return backtest


def _build_future_trends(
    resources: ForecastResources,
    watersheds: list[dict],
    forecasts: dict[str, dict],
    history_path: Path = HISTORY_2019_2023_CSV,
) -> tuple[dict[str, dict], dict[str, dict]]:
    if not history_path.exists():
        return {}, {}

    hist_df = pd.read_csv(history_path, dtype={"huc8": str})
    obs_env_by_year: dict[int, dict[tuple[str, int], dict]] = {}
    for yr, csv_path in ((2025, OBSERVED_2025_CSV), (2026, OBSERVED_2026_CSV)):
        if csv_path.exists():
            df_yr = pd.read_csv(csv_path, dtype={"huc8": str})
            obs_env_by_year[yr] = {
                (str(r.huc8), int(r.month)): {
                    "dry_bulb_c": float(r.dry_bulb_c),
                    "wet_bulb_c": float(r.wet_bulb_c),
                    "historical_streamflow_mgd": float(r.historical_streamflow_mgd),
                    "pdsi": float(r.pdsi) if pd.notna(r.pdsi) else 0.0,
                }
                for r in df_yr.itertuples(index=False)
            }

    trends_meta: dict[str, dict] = {}
    future_series: dict[str, dict] = {}

    for ws in watersheds:
        huc8 = ws["huc8"]
        hub_hist = hist_df[hist_df["huc8"] == huc8].copy()
        if hub_hist.empty:
            continue

        env24_rows = pd.DataFrame(
            [
                {
                    "year": 2024,
                    "month": c["month"],
                    "dry_bulb_c": c["dry_bulb_c"],
                    "wet_bulb_c": c["wet_bulb_c"],
                }
                for c in ws["monthly_conditions"]
            ]
        )
        comb = pd.concat(
            [hub_hist[["year", "month", "dry_bulb_c", "wet_bulb_c"]], env24_rows],
            ignore_index=True,
        )
        comb["dry_anom"] = comb["dry_bulb_c"] - comb.groupby("month")["dry_bulb_c"].transform(
            "mean"
        )
        comb["wet_anom"] = comb["wet_bulb_c"] - comb.groupby("month")["wet_bulb_c"].transform(
            "mean"
        )
        t = comb["year"] + (comb["month"] - 0.5) / 12.0 - 2019.0
        raw_dry_slope = float(np.polyfit(t, comb["dry_anom"], 1)[0])
        raw_wet_slope = float(np.polyfit(t, comb["wet_anom"], 1)[0])
        # Clamp 6-year local trend slopes to a plausible decadal warming range.
        dry_slope = float(np.clip(raw_dry_slope, -0.15, 0.35))
        wet_slope = float(np.clip(raw_wet_slope, -0.10, 0.25))

        trends_meta[huc8] = {
            "dry_slope_c_yr": round(dry_slope, 3),
            "wet_slope_c_yr": round(wet_slope, 3),
            "raw_dry_slope_c_yr": round(raw_dry_slope, 3),
        }

        monthly_baseline = (
            comb.groupby("month")[["dry_bulb_c", "wet_bulb_c"]].mean().to_dict("index")
        )
        env24_by_month = {c["month"]: c for c in ws["monthly_conditions"]}
        hist_lookup = {(int(r.year), int(r.month)): r for r in hub_hist.itertuples(index=False)}

        future_series[huc8] = {}
        for cooling in (CoolingType.COOLING_TOWER, CoolingType.DIRECT_EVAPORATIVE):
            cooling_key = cooling.value
            wue_col = (
                "wue_cooling_tower"
                if cooling == CoolingType.COOLING_TOWER
                else "wue_direct_evaporative"
            )
            future_series[huc8][cooling_key] = {}

            for mw in CAPACITY_STEPS_MW:
                proj_feature_rows = []
                proj_keys: list[tuple[int, int]] = []
                for month in ws["available_months"]:
                    base = monthly_baseline[month]
                    env24 = env24_by_month[month]
                    for year in PROJECTION_YEARS:
                        # Advance from 2019-2024 midpoint (2021.5) to target year.
                        dt_years = year - 2021.5
                        dry_c = float(
                            np.clip(base["dry_bulb_c"] + dry_slope * dt_years, -19.5, 49.5)
                        )
                        wet_c = float(
                            np.clip(
                                min(dry_c, base["wet_bulb_c"] + wet_slope * dt_years),
                                -29.5,
                                dry_c,
                            )
                        )
                        proj_feature_rows.append(
                            {
                                "facility_mw": float(mw),
                                "dry_bulb_c": dry_c,
                                "wet_bulb_c": wet_c,
                                "historical_streamflow_mgd": float(
                                    env24["historical_streamflow_mgd"]
                                ),
                                "pdsi": float(env24["pdsi"]),
                                "month": month,
                            }
                        )
                        proj_keys.append((month, year))

                preds = resources.model.predict(pd.DataFrame(proj_feature_rows), cooling)
                proj_by_month: dict[int, list[list[float]]] = {
                    m: [] for m in ws["available_months"]
                }
                for (month, year), pred in zip(proj_keys, preds, strict=True):
                    horizon = year - 2024
                    half = max(
                        pred.interval90_max_mgd - pred.predicted_mgd,
                        pred.predicted_mgd - pred.interval90_min_mgd,
                    )
                    # Widen uncertainty with forecast horizon while respecting physical bounds.
                    widened = half * float(np.sqrt(1.0 + 0.22 * horizon))
                    lo = max(pred.bounds.min_mgd, pred.predicted_mgd - widened)
                    hi = min(pred.bounds.max_mgd, pred.predicted_mgd + widened)
                    proj_by_month[month].append(
                        [round(pred.predicted_mgd, 4), round(lo, 4), round(hi, 4)]
                    )

                obs_feature_rows = []
                obs_keys: list[tuple[int, int]] = []
                for yr, lookup in obs_env_by_year.items():
                    for month in ws["available_months"]:
                        row_env = lookup.get((huc8, month))
                        if row_env is None:
                            continue
                        obs_feature_rows.append(
                            {
                                "facility_mw": float(mw),
                                **row_env,
                                "month": month,
                            }
                        )
                        obs_keys.append((month, yr))

                obs_by_month: dict[int, dict[str, float]] = {m: {} for m in ws["available_months"]}
                if obs_feature_rows:
                    obs_preds = resources.model.predict(pd.DataFrame(obs_feature_rows), cooling)
                    for (month, yr), pred in zip(obs_keys, obs_preds, strict=True):
                        obs_by_month[month][str(yr)] = round(pred.predicted_mgd, 4)

                monthly_out: dict[str, dict] = {}
                for month in ws["available_months"]:
                    hist_vals: list[float] = []
                    for year in (2019, 2020, 2021, 2022, 2023):
                        row = hist_lookup.get((year, month))
                        if row is not None:
                            wue = float(getattr(row, wue_col))
                            mgd = mw * 1000.0 * 24.0 * wue / LITERS_PER_MILLION_GALLONS
                        else:
                            mgd = forecasts[huc8][cooling_key][str(mw)][str(month)]["predicted_mgd"]
                        hist_vals.append(round(mgd, 4))
                    hist_vals.append(
                        round(forecasts[huc8][cooling_key][str(mw)][str(month)]["predicted_mgd"], 4)
                    )
                    monthly_out[str(month)] = {
                        "hist": hist_vals,
                        "proj": proj_by_month[month],
                        "obs": obs_by_month[month],
                    }
                future_series[huc8][cooling_key][str(mw)] = monthly_out

    return trends_meta, future_series


def build_demo_bundle(data_dir: Path | None = None) -> dict:
    resolved = resolve_data_dir(data_dir)
    if not (resolved / "model.joblib").exists() or not (resolved / "environment.csv").exists():
        create_demo(resolved)

    resources = ForecastResources(
        model=ForecastModel.load(resolved / "model.joblib"),
        environment=EnvironmentData.load(resolved / "environment.csv"),
        permits=PermitStore.load(resolved / "permits"),
    )

    watersheds = [item.model_dump() for item in list_watersheds(resources.environment)]
    env_kinds = sorted({ws["data_kind"] for ws in watersheds})
    forecasts: dict[str, dict] = {}
    permits_by_huc: dict[str, list[dict]] = {}

    for ws in watersheds:
        huc8 = ws["huc8"]
        forecasts[huc8] = {}
        for cooling in CoolingType:
            cooling_key = cooling.value
            forecasts[huc8][cooling_key] = {}
            for mw in CAPACITY_STEPS_MW:
                monthly: dict[str, dict] = {}
                for month in ws["available_months"]:
                    result = forecast(
                        ForecastRequest(
                            facility_mw=mw,
                            cooling_type=cooling,
                            huc8=huc8,
                            seasonal_target=month,
                        ),
                        resources,
                    )
                    if huc8 not in permits_by_huc:
                        permits_by_huc[huc8] = result.model_dump()["citations"]
                    monthly[str(month)] = {
                        "predicted_mgd": round(result.predicted_collateral_stress_mgd, 6),
                        "raw_mgd": round(result.raw_prediction_mgd, 6),
                        "interval90_min_mgd": round(result.prediction_interval90.min_mgd, 6),
                        "interval90_max_mgd": round(result.prediction_interval90.max_mgd, 6),
                        "max_bound_mgd": round(result.thermodynamic_bounds.max_mgd, 6),
                        "thermal_load_kwh_day": round(
                            result.thermodynamic_bounds.thermal_load_kwh_day, 2
                        ),
                        "max_site_wue": round(
                            result.thermodynamic_bounds.max_site_wue_l_per_it_kwh, 3
                        ),
                        "pue": result.thermodynamic_bounds.pue,
                        "utilization": result.thermodynamic_bounds.utilization,
                        "model_name": result.model_name,
                        "heldout_r2": None
                        if result.heldout_r2 is None
                        else round(result.heldout_r2, 4),
                        "warnings": result.warnings,
                    }
                forecasts[huc8][cooling_key][str(mw)] = monthly

    backtest_2023 = _build_backtest_2023(resources, watersheds)
    trends_meta, future_series = _build_future_trends(resources, watersheds, forecasts)

    benchmark_summary: dict[str, dict] = {}
    for cooling_key, info in resources.model.benchmark.items():
        candidates = {}
        for model_name, metrics in info["candidates"].items():
            test = metrics.get("test_bounded") or metrics.get("test_raw") or {}
            candidates[model_name] = {
                "mae_mgd": round(float(test.get("mae_mgd", 0.0)), 4),
                "rmse_mgd": round(float(test.get("rmse_mgd", 0.0)), 4),
                "r2": None if test.get("r2") is None else round(float(test["r2"]), 4),
            }
        benchmark_summary[cooling_key] = {
            "selected": info["selected"],
            "candidates": candidates,
        }

    return {
        "environment_data_kind": env_kinds[0] if len(env_kinds) == 1 else "mixed",
        "model_data_kind": resources.model.data_kind,
        "model_source": "Trained on 2019-2022 ACM e-Energy WUE; backtested on unseen 2023",
        "capacity_steps_mw": list(CAPACITY_STEPS_MW),
        "historical_years": list(HISTORICAL_YEARS),
        "projection_years": list(PROJECTION_YEARS),
        "watersheds": watersheds,
        "permits": permits_by_huc,
        "forecasts": forecasts,
        "backtest_2023": backtest_2023,
        "trends_meta": trends_meta,
        "future_series": future_series,
        "benchmark": benchmark_summary,
    }


def main() -> None:
    bundle = build_demo_bundle()
    payload = "window.DEMO_DATA = " + json.dumps(bundle, separators=(",", ":")) + ";\n"
    OUTPUT_PATH.write_text(payload, encoding="utf-8")
    size_kb = OUTPUT_PATH.stat().st_size / 1024
    print(f"Wrote static web bundle to {OUTPUT_PATH} ({size_kb:.1f} KB)")
    for ws in bundle["watersheds"]:
        huc = ws["huc8"]
        for cooling in ("cooling_tower", "direct_evaporative"):
            bt = bundle["backtest_2023"].get(huc, {}).get(cooling, {}).get("40", {})
            if not bt:
                continue
            hits = sum(
                1
                for pt in bt.values()
                if pt["interval90_min_mgd"] <= pt["actual_mgd"] <= pt["interval90_max_mgd"]
            )
            mae = sum(abs(pt["actual_mgd"] - pt["predicted_mgd"]) for pt in bt.values()) / len(bt)
            print(
                f"  {ws['name']} ({huc}) [{cooling}]: "
                f"2023 held-out MAE={mae:.4f} MGD, in-90%-band={hits}/{len(bt)}"
            )


if __name__ == "__main__":
    main()
