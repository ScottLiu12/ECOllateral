import io
import json
import shutil
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

from src.grounding.store import PermitStore
from src.models.regression import train_model
from src.rules.thermodynamic import CoolingType

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OBSERVED_ENV = PROJECT_ROOT / "data" / "observed" / "environment_2024.csv"
PERMITS_JSONL = PROJECT_ROOT / "data" / "permits" / "us_water_regulations.jsonl"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "us-hubs"
RAW_WUE_CACHE = PROJECT_ROOT / "data" / "raw" / "wue_dataset_split_1.csv"

WUE_DATASET_URL = (
    "https://raw.githubusercontent.com/Ren-Research/Water-Sustainability-Dataset/"
    "main/data/data_split/water_dataset_v_05.14.24_split_1.csv"
)
LITERS_PER_MILLION_GALLONS = 3_785_411.784


def load_daily_wue(cache_path: Path = RAW_WUE_CACHE) -> pd.DataFrame:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    if cache_path.exists():
        raw = pd.read_csv(
            cache_path,
            usecols=[
                "TIMESTAMP",
                "CITY",
                "TEMPERATUREF",
                "WETBULBTEMPERATUREF",
                "ONSITEWUEFIXEDAPPROACH",
                "ONSITEWUEFIXEDCOLDWATER",
            ],
        )
    else:
        with httpx.Client(timeout=90, follow_redirects=True) as client:
            response = client.get(WUE_DATASET_URL)
            response.raise_for_status()
            cache_path.write_bytes(response.content)
        raw = pd.read_csv(
            io.BytesIO(response.content),
            usecols=[
                "TIMESTAMP",
                "CITY",
                "TEMPERATUREF",
                "WETBULBTEMPERATUREF",
                "ONSITEWUEFIXEDAPPROACH",
                "ONSITEWUEFIXEDCOLDWATER",
            ],
        )

    for col in (
        "TEMPERATUREF",
        "WETBULBTEMPERATUREF",
        "ONSITEWUEFIXEDAPPROACH",
        "ONSITEWUEFIXEDCOLDWATER",
    ):
        raw[col] = pd.to_numeric(raw[col], errors="coerce")

    raw["date"] = pd.to_datetime(raw["TIMESTAMP"], errors="coerce").dt.floor("D")
    raw = raw.dropna(
        subset=[
            "date",
            "TEMPERATUREF",
            "WETBULBTEMPERATUREF",
            "ONSITEWUEFIXEDAPPROACH",
            "ONSITEWUEFIXEDCOLDWATER",
        ]
    )
    daily = (
        raw.groupby(["CITY", "date"], as_index=False)[
            [
                "TEMPERATUREF",
                "WETBULBTEMPERATUREF",
                "ONSITEWUEFIXEDAPPROACH",
                "ONSITEWUEFIXEDCOLDWATER",
            ]
        ]
        .median()
        .reset_index(drop=True)
    )
    daily["dry_bulb_c"] = (daily["TEMPERATUREF"] - 32.0) * 5.0 / 9.0
    daily["wet_bulb_c"] = (daily["WETBULBTEMPERATUREF"] - 32.0) * 5.0 / 9.0
    daily["wet_bulb_c"] = np.minimum(daily["wet_bulb_c"], daily["dry_bulb_c"])
    daily = daily[daily["dry_bulb_c"].between(-20.0, 50.0) & (daily["wet_bulb_c"] >= -30.0)]
    return daily.reset_index(drop=True)


def build_training_table(daily_wue: pd.DataFrame, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    sample = daily_wue.sample(n=min(2400, len(daily_wue)), random_state=seed).reset_index(drop=True)
    n = len(sample)

    frames = []
    for cooling in CoolingType:
        mw = rng.uniform(5.0, 200.0, n)
        # Span observed U.S. streamflow (from dry desert riverbed to Columbia River) and PDSI.
        flow = np.where(rng.random(n) < 0.1, 0.0, np.exp(rng.uniform(0.0, np.log(135_000.0), n)))
        pdsi = rng.uniform(-4.5, 4.0, n)

        if cooling == CoolingType.COOLING_TOWER:
            wue = sample["ONSITEWUEFIXEDAPPROACH"].to_numpy(dtype=float)
            target = mw * 1000.0 * 24.0 * wue / LITERS_PER_MILLION_GALLONS
        elif cooling == CoolingType.DIRECT_EVAPORATIVE:
            wue = sample["ONSITEWUEFIXEDCOLDWATER"].to_numpy(dtype=float)
            target = mw * 1000.0 * 24.0 * wue / LITERS_PER_MILLION_GALLONS
        else:
            target = np.zeros(n, dtype=float)

        frames.append(
            pd.DataFrame(
                {
                    "date": sample["date"],
                    "facility_mw": mw,
                    "dry_bulb_c": sample["dry_bulb_c"].to_numpy(dtype=float),
                    "wet_bulb_c": sample["wet_bulb_c"].to_numpy(dtype=float),
                    "historical_streamflow_mgd": flow,
                    "pdsi": pdsi,
                    "cooling_type": cooling.value,
                    "consumption_mgd": np.maximum(0.0, target),
                }
            )
        )

    return pd.concat(frames, ignore_index=True).sort_values("date").reset_index(drop=True)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    daily_wue = load_daily_wue()
    print(f"Loaded {len(daily_wue)} daily city-weather WUE records from ACM e-Energy 2024 dataset")
    training = build_training_table(daily_wue)
    training.to_csv(OUTPUT_DIR / "training.csv", index=False)

    # Keep data_kind="synthetic" because published WUE curves are modeled from real weather,
    # not utility-metered private facility water logs.
    model = train_model(training, data_kind="synthetic")
    model.save(OUTPUT_DIR / "model.joblib")
    (OUTPUT_DIR / "benchmark.json").write_text(
        json.dumps(
            {"data_kind": model.data_kind, "benchmark": model.benchmark}, indent=2, allow_nan=False
        )
        + "\n",
        encoding="utf-8",
    )

    shutil.copyfile(OBSERVED_ENV, OUTPUT_DIR / "environment.csv")
    store = PermitStore.from_jsonl(PERMITS_JSONL)
    store.save(OUTPUT_DIR / "permits")
    print(f"Saved model, 2024 observed environment, and {len(store.chunks)} real permit chunks")
    for cooling, info in model.benchmark.items():
        sel = info["selected"]
        m = info["candidates"][sel]["test_bounded"]
        print(
            f"  {cooling}: selected={sel}, MAE={m['mae_mgd']:.4f} MGD, "
            f"R2={m['r2']}, cov90={info['test_interval90_coverage']:.3f}"
        )


if __name__ == "__main__":
    main()
