import json
from pathlib import Path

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
from src.rules.thermodynamic import CoolingType

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEMO_DIR = PROJECT_ROOT / "data" / "processed" / "demo"
OUTPUT_PATH = PROJECT_ROOT / "src" / "web" / "demo-data.js"
CAPACITY_STEPS_MW = (10, 25, 40, 60, 80, 100, 150)


def build_demo_bundle(data_dir: Path = DEMO_DIR) -> dict:
    if not (data_dir / "model.joblib").exists() or not (data_dir / "environment.csv").exists():
        create_demo(data_dir)

    resources = ForecastResources(
        model=ForecastModel.load(data_dir / "model.joblib"),
        environment=EnvironmentData.load(data_dir / "environment.csv"),
        permits=PermitStore.load(data_dir / "permits"),
    )

    watersheds = [item.model_dump() for item in list_watersheds(resources.environment)]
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
        "model_data_kind": resources.model.data_kind,
        "capacity_steps_mw": list(CAPACITY_STEPS_MW),
        "watersheds": watersheds,
        "permits": permits_by_huc,
        "forecasts": forecasts,
        "benchmark": benchmark_summary,
    }


def main() -> None:
    bundle = build_demo_bundle()
    payload = "window.DEMO_DATA = " + json.dumps(bundle, separators=(",", ":")) + ";\n"
    OUTPUT_PATH.write_text(payload, encoding="utf-8")
    size_kb = OUTPUT_PATH.stat().st_size / 1024
    print(f"Wrote static demo bundle to {OUTPUT_PATH} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
