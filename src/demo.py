from pathlib import Path

import numpy as np
import pandas as pd

from src.grounding.chunking import PermitSection, chunk_section
from src.grounding.store import PermitStore
from src.models.regression import seasonal_factor, train_model
from src.rules.thermodynamic import CoolingType


def training_data(rows_per_type: int = 1600, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    frames = []
    for cooling in CoolingType:
        dates = pd.Timestamp("2018-01-01") + pd.to_timedelta(
            rng.integers(0, 6 * 365, rows_per_type), unit="D"
        )
        months = pd.Series(dates.month)
        season = seasonal_factor(months).to_numpy()
        dry = 14 + 15 * season + rng.normal(0, 2, rows_per_type)
        flow = rng.uniform(15, 250, rows_per_type)
        pdsi = rng.uniform(-5, 3, rows_per_type)
        mw = rng.uniform(5, 80, rows_per_type)
        # An invented response surface for exercising training; no measured facility labels.
        target = (
            mw
            * 0.0045
            * (0.8 + dry / 100)
            * (1 + np.maximum(-pdsi, 0) / 100)
            * (1 + 0.08 * np.exp(-flow / 100))
        )
        if cooling == CoolingType.DIRECT_EVAPORATIVE:
            target *= 0.75
        if cooling == CoolingType.AIR_COOLED:
            target = np.zeros(rows_per_type)
        else:
            target = np.maximum(0, target + rng.normal(0, 0.003, rows_per_type))
        frames.append(
            pd.DataFrame(
                {
                    "date": dates,
                    "facility_mw": mw,
                    "dry_bulb_c": dry,
                    "wet_bulb_c": dry - rng.uniform(4, 12, rows_per_type),
                    "historical_streamflow_mgd": flow,
                    "pdsi": pdsi,
                    "cooling_type": cooling.value,
                    "consumption_mgd": target,
                }
            )
        )
    return pd.concat(frames, ignore_index=True).sort_values("date").reset_index(drop=True)


def hydrology_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    dates = pd.date_range("2023-01-01", periods=365)
    time = np.arange(len(dates))
    drought = (time >= 150) & (time <= 270)
    flow = 85 + 10 * np.sin(time / 14) - 35 * drought
    stations = pd.DataFrame(
        {
            "target": flow,
            "adjacent_a": flow + 0.8 * np.sin(time / 7),
            "adjacent_b": flow + 1.2 * np.cos(time / 9),
        },
        index=dates,
    )
    coordinates = pd.DataFrame(
        {
            "latitude": [38.9, 38.92, 39.0],
            "longitude": [-77.1, -77.12, -77.2],
        },
        index=stations.columns,
    )
    season = seasonal_factor(pd.Series(dates.month, index=dates))
    features = pd.DataFrame(
        {
            "facility_mw": 40.0,
            "dry_bulb_c": 14 + 15 * season,
            "wet_bulb_c": 6 + 15 * season,
            "historical_streamflow_mgd": flow,
            "pdsi": np.where(drought, -3.0, 0.0),
            "month": dates.month,
        },
        index=dates,
    )
    return stations, coordinates, features


DEMO_WATERSHEDS = (
    {
        "huc8": "02070010",
        "latitude": 38.9,
        "longitude": -77.1,
        "dry_offset": 0.0,
        "wet_offset": 0.0,
        "flow_scale": 1.0,
        "pdsi_offset": 0.0,
    },
    {
        "huc8": "02070008",
        "latitude": 39.0438,
        "longitude": -77.4874,
        "dry_offset": 1.1,
        "wet_offset": 0.8,
        "flow_scale": 0.72,
        "pdsi_offset": -0.7,
    },
    {
        "huc8": "02070009",
        "latitude": 39.4143,
        "longitude": -77.4105,
        "dry_offset": -0.8,
        "wet_offset": -0.6,
        "flow_scale": 0.85,
        "pdsi_offset": 0.3,
    },
    {
        "huc8": "02070011",
        "latitude": 38.4812,
        "longitude": -77.0154,
        "dry_offset": 0.7,
        "wet_offset": 1.1,
        "flow_scale": 1.45,
        "pdsi_offset": 0.4,
    },
    {
        "huc8": "02080104",
        "latitude": 38.3032,
        "longitude": -77.4605,
        "dry_offset": 1.4,
        "wet_offset": 1.0,
        "flow_scale": 0.58,
        "pdsi_offset": -1.1,
    },
    {
        "huc8": "02070007",
        "latitude": 38.9182,
        "longitude": -78.1944,
        "dry_offset": -1.5,
        "wet_offset": -1.2,
        "flow_scale": 0.65,
        "pdsi_offset": -0.2,
    },
)


def _demo_permits() -> list[PermitSection]:
    return [
        PermitSection(
            document_id="demo-permit",
            title="Fictional municipal cooling-water permit",
            section="IV.B",
            text="Example only: cooling-water withdrawals require monthly "
            "reporting to the municipal utility. This text is not an actual permit or water cap.",
            source_url="https://example.org/ecollateral-demo-permit",
            huc8=("02070010",),
            is_example=True,
        ),
        PermitSection(
            document_id="demo-loudoun-permit",
            title="Fictional Loudoun corridor cooling allocation notice",
            section="2.4",
            text="Example only: evaporative cooling tower operators above 0.15 MGD must file "
            "seasonal drought contingency plans and monthly withdrawal logs.",
            source_url="https://example.org/ecollateral-loudoun-example",
            huc8=("02070008",),
            is_example=True,
        ),
        PermitSection(
            document_id="demo-monocacy-permit",
            title="Fictional Monocacy basin surface-water guidance",
            section="III.A",
            text="Example only: industrial cooling allocations are reviewed annually against "
            "summer low-flow thresholds in the watershed.",
            source_url="https://example.org/ecollateral-monocacy-example",
            huc8=("02070009",),
            is_example=True,
        ),
        PermitSection(
            document_id="demo-lower-potomac-permit",
            title="Fictional Lower Potomac industrial intake note",
            section="5.1",
            text="Example only: cooling water intakes must meter daily consumptive losses "
            "separately from returned blowdown discharge.",
            source_url="https://example.org/ecollateral-lower-potomac-example",
            huc8=("02070011",),
            is_example=True,
        ),
        PermitSection(
            document_id="demo-rappahannock-permit",
            title="Fictional Rappahannock drought-watch advisory",
            section="1.3",
            text="Example only: when watershed PDSI drops below -2.0, evaporative cooling "
            "facilities receive voluntary conservation notices from the regional authority.",
            source_url="https://example.org/ecollateral-rappahannock-example",
            huc8=("02080104",),
            is_example=True,
        ),
    ]


def create_demo(directory: Path) -> None:
    import json

    directory.mkdir(parents=True, exist_ok=True)
    data = training_data()
    data.to_csv(directory / "training.csv", index=False)
    model = train_model(data, data_kind="synthetic")
    model.save(directory / "model.joblib")
    (directory / "benchmark.json").write_text(
        json.dumps(
            {"data_kind": "synthetic", "benchmark": model.benchmark}, indent=2, allow_nan=False
        )
        + "\n",
        encoding="utf-8",
    )
    stations, coordinates, features = hydrology_data()
    stations.rename_axis("date").to_csv(directory / "stations.csv")
    coordinates.rename_axis("station_id").to_csv(directory / "coordinates.csv")
    features.rename_axis("date").to_csv(directory / "daily_features.csv")
    base_environment = (
        features.groupby("month")[["dry_bulb_c", "wet_bulb_c", "historical_streamflow_mgd", "pdsi"]]
        .median()
        .reset_index()
    )
    frames = []
    for watershed in DEMO_WATERSHEDS:
        frame = base_environment.copy()
        frame["dry_bulb_c"] = frame["dry_bulb_c"] + watershed["dry_offset"]
        frame["wet_bulb_c"] = frame["wet_bulb_c"] + watershed["wet_offset"]
        frame["historical_streamflow_mgd"] = (
            frame["historical_streamflow_mgd"] * watershed["flow_scale"]
        )
        frame["pdsi"] = np.clip(frame["pdsi"] + watershed["pdsi_offset"], -5.0, 4.0)
        frame["huc8"] = watershed["huc8"]
        frame["latitude"] = watershed["latitude"]
        frame["longitude"] = watershed["longitude"]
        frame["data_kind"] = "synthetic"
        frame["source_period_start"] = "2023-01-01"
        frame["source_period_end"] = "2023-12-31"
        frames.append(frame)
    pd.concat(frames, ignore_index=True).to_csv(directory / "environment.csv", index=False)
    chunks = [chunk for section in _demo_permits() for chunk in chunk_section(section)]
    PermitStore(chunks).save(directory / "permits")
