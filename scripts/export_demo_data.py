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
REAL_HUBS_DIR = PROJECT_ROOT / "data" / "processed" / "us-hubs"
OBSERVED_2025_CSV = PROJECT_ROOT / "data" / "observed" / "environment_2025.csv"
DEMO_DIR = PROJECT_ROOT / "data" / "processed" / "demo"
OUTPUT_PATH = PROJECT_ROOT / "src" / "web" / "demo-data.js"
CAPACITY_STEPS_MW = (10, 25, 40, 60, 80, 100, 150)


def resolve_data_dir(data_dir: Path | None = None) -> Path:
    if data_dir is not None:
        return data_dir
    if (REAL_HUBS_DIR / "model.joblib").exists() and (REAL_HUBS_DIR / "environment.csv").exists():
        return REAL_HUBS_DIR
    return DEMO_DIR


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

    actual_2025: dict[str, dict] = {}
    if OBSERVED_2025_CSV.exists():
        env_2025 = EnvironmentData.load(OBSERVED_2025_CSV)
        resources_2025 = ForecastResources(
            model=resources.model,
            environment=env_2025,
            permits=resources.permits,
        )
        watersheds_2025 = {
            item.huc8: item.model_dump() for item in list_watersheds(resources_2025.environment)
        }
        for ws in watersheds:
            huc8 = ws["huc8"]
            ws25 = watersheds_2025.get(huc8)
            if not ws25:
                continue
            cond_by_month = {c["month"]: c for c in ws25["monthly_conditions"]}
            actual_2025[huc8] = {}
            for cooling in (CoolingType.COOLING_TOWER, CoolingType.DIRECT_EVAPORATIVE):
                cooling_key = cooling.value
                actual_2025[huc8][cooling_key] = {}
                for mw in CAPACITY_STEPS_MW:
                    monthly_25: dict[str, dict] = {}
                    for month in ws25["available_months"]:
                        res25 = forecast(
                            ForecastRequest(
                                facility_mw=mw,
                                cooling_type=cooling,
                                huc8=huc8,
                                seasonal_target=month,
                            ),
                            resources_2025,
                        )
                        c25 = cond_by_month[month]
                        monthly_25[str(month)] = {
                            "mgd": round(res25.predicted_collateral_stress_mgd, 6),
                            "dry_bulb_c": round(c25["dry_bulb_c"], 2),
                            "streamflow_mgd": round(c25["historical_streamflow_mgd"], 1),
                            "pdsi": round(c25["pdsi"], 2),
                        }
                    actual_2025[huc8][cooling_key][str(mw)] = monthly_25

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
        "model_source": "ACM e-Energy 2024 Water Sustainability WUE Dataset (2019-2023)",
        "capacity_steps_mw": list(CAPACITY_STEPS_MW),
        "watersheds": watersheds,
        "permits": permits_by_huc,
        "forecasts": forecasts,
        "actual_2025": actual_2025,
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
        jan = bundle["forecasts"][huc]["cooling_tower"]["40"]["1"]["predicted_mgd"]
        jul = bundle["forecasts"][huc]["cooling_tower"]["40"]["7"]["predicted_mgd"]
        evap_jul = bundle["forecasts"][huc]["direct_evaporative"]["40"]["7"]["predicted_mgd"]
        a25 = bundle["actual_2025"].get(huc, {}).get("cooling_tower", {}).get("40", {})
        hits = sum(
            1
            for m, pt in a25.items()
            if bundle["forecasts"][huc]["cooling_tower"]["40"][m]["interval90_min_mgd"]
            <= pt["mgd"]
            <= bundle["forecasts"][huc]["cooling_tower"]["40"][m]["interval90_max_mgd"]
        )
        print(
            f"  {ws['name']} ({huc}): Jan24={jan:.3f}, Jul24={jul:.3f}, "
            f"JulEvap={evap_jul:.3f}, 2025-in-90%-band={hits}/{len(a25)}"
        )


if __name__ == "__main__":
    main()
