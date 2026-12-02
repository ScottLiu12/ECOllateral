import json
from pathlib import Path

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
DEMO_DIR = PROJECT_ROOT / "data" / "processed" / "demo"
OUTPUT_PATH = PROJECT_ROOT / "src" / "web" / "demo-data.js"
CAPACITY_STEPS_MW = (10, 25, 40, 60, 80, 100, 150)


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
        "watersheds": watersheds,
        "permits": permits_by_huc,
        "forecasts": forecasts,
        "backtest_2023": backtest_2023,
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
