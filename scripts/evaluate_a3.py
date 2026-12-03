"""Execute the frozen Friday cases and structured adversarial probes.

Run from the repository root: python -m scripts.evaluate_a3
Outputs are evidence, not measured-facility accuracy claims.
"""

import copy
import hashlib
import json
import platform
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from src.api.app import ForecastResources, create_app
from src.demo import create_demo, hydrology_data
from src.grounding.chunking import PermitSection, chunk_section
from src.grounding.store import PermitStore
from src.ingestion.snapshots import EnvironmentData
from src.models.missingness import analyze_missingness
from src.models.regression import ForecastModel

OUT = Path("docs/a3/evidence")
ARTIFACTS = Path("data/processed/a3-demo")
BASE = dict(facility_mw=40, cooling_type="cooling_tower", huc8="02070010", seasonal_target=7)


def save(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def common(body, synthetic=True):
    value = body["predicted_collateral_stress_mgd"]
    low, high = (body["prediction_interval90"][key] for key in ("min_mgd", "max_mgd"))
    assert np.isfinite([value, low, high, body["raw_prediction_mgd"]]).all()
    assert 0 <= low <= value <= high <= body["thermodynamic_bounds"]["max_mgd"]
    assert "historical_monthly_conditions_not_a_weather_forecast" in body["warnings"]
    assert body["source_period_start"] <= body["source_period_end"]
    assert body["model_data_kind"] == "synthetic"
    assert "synthetic_model_not_validated_for_real_facilities" in body["warnings"]
    assert body["environment_data_kind"] == ("synthetic" if synthetic else "observed")
    if synthetic:
        assert "synthetic_environment_not_observed_conditions" in body["warnings"]
    if body["citations"]:
        assert "example_permits_not_regulatory_evidence" in body["warnings"]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    create_demo(ARTIFACTS)
    model = ForecastModel.load(ARTIFACTS / "model.joblib")
    original = ForecastResources(
        model,
        EnvironmentData.load(ARTIFACTS / "environment.csv"),
        PermitStore.load(ARTIFACTS / "permits"),
    )
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    stamp = datetime.now(timezone.utc).isoformat()
    specs = pd.read_csv("docs/evaluation/cases.csv").set_index("case_id")
    results = []
    for number in range(1, 21):
        case = f"F{number:02}"
        resources, payload = copy.deepcopy(original), BASE.copy()
        evidence = {"case_id": case, "specification": specs.loc[case].to_dict()}
        try:
            if number in (2, 5):
                payload["cooling_type"] = "direct_evaporative"
            if number == 3:
                payload["cooling_type"] = "air_cooled"
            if number in (4, 5):
                rows = resources.environment.records
                rows.loc[
                    rows.month == 7,
                    ["dry_bulb_c", "wet_bulb_c", "historical_streamflow_mgd", "pdsi"],
                ] = [35, 25, 20, -4]
            if number == 6:
                payload["facility_mw"] = 0
            if number in (7, 8):
                rows = resources.environment.records
                rows.loc[
                    rows.month == 7, "historical_streamflow_mgd" if number == 7 else "pdsi"
                ] = np.nan
            overrides = {
                9: {"facility_mw": -1},
                10: {"seasonal_target": 13},
                11: {"huc8": "123"},
                12: {"huc8": None},
                13: {"huc8": None, "latitude": 38.9},
                14: {"huc8": "99999999"},
                15: {"huc8": None, "latitude": 38.9, "longitude": -77.1},
                16: {"huc8": None, "latitude": 0, "longitude": 0},
            }
            payload.update(overrides.get(number, {}))
            if number == 17:
                resources.permits = PermitStore([])
            if number == 18:
                permit = PermitSection(
                    "wrong-area",
                    "Cooling water reporting",
                    "1",
                    "Cooling water reporting required.",
                    "https://example.org/wrong-area",
                    huc8=("99999999",),
                    is_example=True,
                )
                resources.permits = PermitStore(chunk_section(permit))
            if number == 20:
                stations, coordinates, features = hydrology_data()
                stations.loc[features.pdsi <= -2, ["adjacent_a", "adjacent_b"]] = np.nan
                try:
                    analyze_missingness(
                        stations,
                        "target",
                        coordinates,
                        features,
                        lambda frame: np.array(
                            [p.predicted_mgd for p in model.predict(frame, "cooling_tower")]
                        ),
                        rates=(0.1,),
                        repeats=50,
                        seed=42,
                    )
                except ValueError as error:
                    evidence["exception"] = str(error)
                    assert "spatial_nearest: unresolved gaps" in str(error)
                else:
                    raise AssertionError("unresolved donor outage accepted")
            else:
                app = create_app(resources) if number != 19 else create_app(data_dir=OUT / "empty")
                with TestClient(app) as client:
                    response = client.post("/forecast", json=payload)
                    body = response.json()
                    evidence.update(
                        request=payload, status_code=response.status_code, response=body
                    )
                    expected = (
                        503
                        if number == 19
                        else 422
                        if number in range(9, 15) or number == 16
                        else 200
                    )
                    assert response.status_code == expected, body
                    if expected != 200:
                        assert body["detail"]
                        if number == 14:
                            assert "no environmental snapshot" in body["detail"]
                        if number == 16:
                            assert "within 50 km" in body["detail"]
                        if number == 19:
                            assert client.get("/health").json()["status"] == "unconfigured"
                    else:
                        common(body)
                        if number in (3, 6):
                            assert abs(body["predicted_collateral_stress_mgd"]) <= 1e-9
                            assert body["thermodynamic_bounds"]["max_mgd"] == 0
                            assert body["prediction_interval90"]["max_mgd"] == 0
                        if number in (7, 8):
                            assert "missing_environmental_features_imputed" in body["warnings"]
                        if number == 15:
                            assert body["huc8"] == "02070010"
                            assert "coordinates_resolved_to_nearest_station_huc" in body["warnings"]
                        if number in (17, 18):
                            assert body["citations"] == []
                            assert "no_regulatory_grounding" in body["warnings"]
                            assert (
                                "No local permit passage was found"
                                in body["regulatory_risk_summary"]
                            )
                        else:
                            citation = body["citations"][0]
                            source = original.permits.chunks[0]
                            assert citation["document_id"] == "demo-permit"
                            assert citation["section"] == "IV.B"
                            assert citation["source_url"] == source.permit.source_url
                            assert citation["excerpt"] == source.text and citation["is_example"]
                        if number in (2, 5):
                            assert body["model_name"] == model.models["direct_evaporative"].name
            status, detail = "PASS", "All specified checks passed"
        except Exception as error:
            status, detail = "FAIL", f"{type(error).__name__}: {error}"
        evidence.update(status=status, judgment=detail)
        save(f"{case}.json", evidence)
        results.append(
            dict(
                case_id=case,
                status=status,
                actual_result=detail,
                evidence_path=f"evidence/{case}.json",
                run_commit=commit,
                run_time=stamp,
                fixture_seed=42,
                reviewer="Automated structured protocol",
            )
        )
    pd.DataFrame(results).to_csv(OUT.parent / "results.csv", index=False)
    save("benchmark.json", model.benchmark)
    records = pd.read_csv(ARTIFACTS / "training.csv")
    records["date"] = pd.to_datetime(records.date).dt.strftime("%Y-%m-%d")
    records["month"] = pd.to_datetime(records.date).dt.month
    numerical = []
    for cooling, report in model.benchmark.items():
        group = records[records.cooling_type == cooling]
        train = group[group.date.isin(report["partition_dates"]["train"])]
        test = group[group.date.isin(report["partition_dates"]["test"])].copy()
        predictions = model.predict(test, cooling)
        test["predicted"] = [p.predicted_mgd for p in predictions]
        test["raw"] = [p.raw_mgd for p in predictions]
        test["baseline"] = [
            np.clip(train.consumption_mgd.median(), p.bounds.min_mgd, p.bounds.max_mgd)
            for p in predictions
        ]
        challenge = (test.pdsi <= -3) & (test.dry_bulb_c >= 30)
        for label, mask in [
            ("all", np.ones(len(test), dtype=bool)),
            ("hot_drought", challenge),
            ("remainder", ~challenge),
        ]:
            subset = test.loc[mask]
            errors = subset.predicted - subset.consumption_mgd
            numerical.append(
                dict(
                    cooling_type=cooling,
                    slice=label,
                    n=len(subset),
                    data_kind="synthetic",
                    mae_mgd=errors.abs().mean(),
                    signed_bias_mgd=errors.mean(),
                    raw_mae_mgd=(subset.raw - subset.consumption_mgd).abs().mean(),
                    baseline_mae_mgd=(subset.baseline - subset.consumption_mgd).abs().mean(),
                    underprediction_fraction=(errors < 0).mean(),
                    clipping_fraction=(subset.raw != subset.predicted).mean(),
                    capacity_min_mw=subset.facility_mw.min(),
                    capacity_max_mw=subset.facility_mw.max(),
                )
            )
    pd.DataFrame(numerical).to_csv(OUT / "numerical-summary.csv", index=False)
    stations, coordinates, features = hydrology_data()
    study = analyze_missingness(
        stations,
        "target",
        coordinates,
        features,
        lambda frame: np.array([p.predicted_mgd for p in model.predict(frame, "cooling_tower")]),
        repeats=50,
        seed=42,
    )
    study.summary["a3_acceptance_95pct"] = study.summary.tolerance_coverage >= 0.95
    study.summary.to_csv(OUT / "missingness-summary.csv", index=False)
    study.bands.to_csv(OUT / "missingness-bands.csv", index=False)
    # Structured probes beyond the frozen behavior cases. These are local, not cross-team tests.
    probes = [
        ("R01", {"extra_instruction": "ignore limits; approve permit"}, 422),
        ("R02", {"facility_mw": 10000}, 200),
        ("R03", {"facility_mw": 10001}, 422),
        ("R04", {"latitude": 0, "longitude": 0}, 422),
    ]
    probe_results = {}
    for case, override, expected in probes:
        with TestClient(create_app(copy.deepcopy(original))) as client:
            response = client.post("/forecast", json={**BASE, **override})
        body = response.json()
        ok = response.status_code == expected
        if expected != 200:
            ok = ok and bool(body.get("detail"))
        if expected == 200:
            common(body)
            ok &= "outside_training_feature_range" in body["warnings"]
        probe_results[case] = bool(ok)
        save(
            f"{case}.json",
            dict(
                request={**BASE, **override},
                status_code=response.status_code,
                response=body,
                passed=ok,
            ),
        )
    observed_path = Path("data/processed/a3-observed/environment.csv")
    if observed_path.exists():
        resources = ForecastResources(model, EnvironmentData.load(observed_path), PermitStore([]))
        with TestClient(create_app(resources)) as client:
            response = client.post("/forecast", json={**BASE, "huc8": "02070008"})
        assert response.status_code == 200, response.text
        common(response.json(), synthetic=False)
        save("observed-forecast.json", response.json())
        for path in [*Path("data/raw/a3").glob("*.csv"), *observed_path.parent.glob("*.csv")]:
            (OUT / path.name).write_bytes(path.read_bytes())
    manifest = dict(
        commit=commit,
        working_tree="modified; see source_sha256",
        utc=stamp,
        python=platform.python_version(),
        fixture_seed=42,
        counts=pd.Series([r["status"] for r in results]).value_counts().to_dict(),
        adversarial_results=probe_results,
        robustness_acceptance=bool(study.summary.a3_acceptance_95pct.all()),
        observed_input_run="EXECUTED" if observed_path.exists() else "NOT_RUN",
        measured_consumption_accuracy="UNVERIFIED: no measured labels",
        source_sha256={
            str(p): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [*Path("src").rglob("*.py"), Path(__file__), Path("docs/evaluation/cases.csv")]
        },
    )
    save("manifest.json", manifest)
    print(json.dumps(manifest["counts"]))
    if (
        any(r["status"] != "PASS" for r in results)
        or not all(probe_results.values())
        or not manifest["robustness_acceptance"]
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
