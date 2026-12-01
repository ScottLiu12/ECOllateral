import pandas as pd
import pytest
from fastapi.testclient import TestClient

from src.api.app import ForecastResources, create_app
from src.grounding.store import PermitStore
from src.ingestion.snapshots import EnvironmentData


@pytest.fixture
def web_resources(fitted_model):
    rows = []
    for huc8, lat, lon, flow_scale in (
        ("02070010", 38.9, -77.1, 1.0),
        ("02070008", 39.0438, -77.4874, 0.72),
    ):
        for month in (1, 4, 7, 10):
            rows.append(
                {
                    "huc8": huc8,
                    "month": month,
                    "latitude": lat,
                    "longitude": lon,
                    "dry_bulb_c": 10.0 + month * 2.0,
                    "wet_bulb_c": 5.0 + month * 1.6,
                    "historical_streamflow_mgd": 90.0 * flow_scale,
                    "pdsi": -1.5 if month == 7 else 0.2,
                    "data_kind": "synthetic",
                    "source_period_start": "2023-01-01",
                    "source_period_end": "2023-12-31",
                }
            )
    return ForecastResources(fitted_model, EnvironmentData(pd.DataFrame(rows)), PermitStore([]))


def test_web_index_and_static_assets_are_served(web_resources):
    with TestClient(create_app(web_resources)) as client:
        index = client.get("/")
        assert index.status_code == 200
        assert "ECOllateral" in index.text
        for asset in ("styles.css", "map.js", "charts.js", "panels.js", "app.js"):
            response = client.get(f"/static/{asset}")
            assert response.status_code == 200, asset


def test_watersheds_and_benchmark_endpoints(web_resources):
    with TestClient(create_app(web_resources)) as client:
        watersheds = client.get("/watersheds")
        assert watersheds.status_code == 200
        items = watersheds.json()
        assert [item["huc8"] for item in items] == ["02070008", "02070010"]
        assert items[0]["available_months"] == [1, 4, 7, 10]
        assert "Loudoun" in items[0]["name"]

        benchmark = client.get("/benchmark")
        assert benchmark.status_code == 200
        payload = benchmark.json()
        assert payload["model_data_kind"] == "synthetic"
        assert "cooling_tower" in payload["benchmark"]


def test_seasonal_profile_endpoint(web_resources):
    with TestClient(create_app(web_resources)) as client:
        response = client.post(
            "/forecast/seasonal",
            json={"facility_mw": 40, "cooling_type": "cooling_tower", "huc8": "02070008"},
        )
        assert response.status_code == 200
        body = response.json()
        assert [point["month"] for point in body["months"]] == [1, 4, 7, 10]
        for point in body["months"]:
            assert 0 <= point["predicted_mgd"] <= point["max_bound_mgd"]
            assert point["interval90_min_mgd"] <= point["predicted_mgd"]
            assert point["predicted_mgd"] <= point["interval90_max_mgd"]

        missing = client.post(
            "/forecast/seasonal",
            json={"facility_mw": 40, "cooling_type": "cooling_tower", "huc8": "99999999"},
        )
        assert missing.status_code == 422


def test_web_endpoints_return_503_when_unconfigured(tmp_path):
    with TestClient(create_app(data_dir=tmp_path)) as client:
        assert client.get("/watersheds").status_code == 503
        assert client.get("/benchmark").status_code == 503
        response = client.post(
            "/forecast/seasonal",
            json={"facility_mw": 40, "cooling_type": "cooling_tower", "huc8": "02070010"},
        )
        assert response.status_code == 503
