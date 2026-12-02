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
BACKTEST_2023_CSV = PROJECT_ROOT / "data" / "observed" / "wue_backtest_2023.csv"
HISTORY_2019_2023_CSV = PROJECT_ROOT / "data" / "observed" / "wue_history_2019_2023.csv"
PERMITS_JSONL = PROJECT_ROOT / "data" / "permits" / "us_water_regulations.jsonl"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "us-hubs"
RAW_WUE_DIR = PROJECT_ROOT / "data" / "raw" / "wue_splits"

WUE_BASE_URL = (
    "https://raw.githubusercontent.com/Ren-Research/Water-Sustainability-Dataset/"
    "main/data/data_split/"
)
# Exact mapping from our six U.S. hub HUC8s to ACM e-Energy 2024 dataset cities and splits.
HUB_CITY_SPLITS = {
    "02070008": ("Ashburn", "water_dataset_v_05.14.24_split_1.csv"),
    "12030102": ("Dallas", "water_dataset_v_05.14.24_split_1.csv"),
    "05060001": ("Columbus", "water_dataset_v_05.14.24_split_2.csv"),
    "17070105": ("Portland", "water_dataset_v_05.14.24_split_2.csv"),
    "07100008": ("Des-Moines", "water_dataset_v_05.14.24_split_4.csv"),
    "15060106": ("Phoenix", "water_dataset_v_05.14.24_split_7.csv"),
}
CITY_TO_HUC8 = {city: huc for huc, (city, _) in HUB_CITY_SPLITS.items()}
USECOLS = [
    "TIMESTAMP",
    "CITY",
    "TEMPERATUREF",
    "WETBULBTEMPERATUREF",
    "ONSITEWUEFIXEDAPPROACH",
    "ONSITEWUEFIXEDCOLDWATER",
]
LITERS_PER_MILLION_GALLONS = 3_785_411.784


def _ensure_split_cached(filename: str, cache_dir: Path = RAW_WUE_DIR) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / filename
    legacy_split1 = PROJECT_ROOT / "data" / "raw" / "wue_dataset_split_1.csv"
    if not target.exists() and filename.endswith("split_1.csv") and legacy_split1.exists():
        shutil.copyfile(legacy_split1, target)
    if not target.exists():
        print(f"Downloading {filename}...")
        with httpx.Client(timeout=120, follow_redirects=True) as client:
            response = client.get(WUE_BASE_URL + filename)
            response.raise_for_status()
            target.write_bytes(response.content)
    return target


def load_hub_daily_wue() -> pd.DataFrame:
    needed_splits = sorted({split for _, split in HUB_CITY_SPLITS.values()})
    target_cities = set(CITY_TO_HUC8.keys())
    frames: list[pd.DataFrame] = []

    for split_name in needed_splits:
        path = _ensure_split_cached(split_name)
        raw = pd.read_csv(path, usecols=USECOLS)
        raw = raw[raw["CITY"].isin(target_cities)].copy()
        if raw.empty:
            continue
        for col in USECOLS[2:]:
            raw[col] = pd.to_numeric(raw[col], errors="coerce")
        raw["date"] = pd.to_datetime(raw["TIMESTAMP"], errors="coerce").dt.floor("D")
        raw = raw.dropna(subset=["date", *USECOLS[2:]])
        daily = (
            raw.groupby(["CITY", "date"], as_index=False)[USECOLS[2:]]
            .median()
            .reset_index(drop=True)
        )
        frames.append(daily)

    combined = pd.concat(frames, ignore_index=True)
    combined["huc8"] = combined["CITY"].map(CITY_TO_HUC8)
    combined["dry_bulb_c"] = (combined["TEMPERATUREF"] - 32.0) * 5.0 / 9.0
    combined["wet_bulb_c"] = (combined["WETBULBTEMPERATUREF"] - 32.0) * 5.0 / 9.0
    combined["wet_bulb_c"] = np.minimum(combined["wet_bulb_c"], combined["dry_bulb_c"])
    combined = combined[
        combined["dry_bulb_c"].between(-20.0, 50.0) & (combined["wet_bulb_c"] >= -30.0)
    ]
    return combined.reset_index(drop=True)


def build_training_table(daily_2019_2022: pd.DataFrame, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    sample = daily_2019_2022.sample(
        n=min(3000, len(daily_2019_2022)), random_state=seed
    ).reset_index(drop=True)
    n = len(sample)

    frames = []
    for cooling in CoolingType:
        mw = rng.uniform(5.0, 200.0, n)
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


def build_2023_backtest_table(daily_2023: pd.DataFrame) -> pd.DataFrame:
    frame = daily_2023.copy()
    frame["month"] = frame["date"].dt.month
    monthly = (
        frame.groupby(["huc8", "CITY", "month"], as_index=False)[
            [
                "dry_bulb_c",
                "wet_bulb_c",
                "ONSITEWUEFIXEDAPPROACH",
                "ONSITEWUEFIXEDCOLDWATER",
            ]
        ]
        .median()
        .rename(
            columns={
                "CITY": "city",
                "ONSITEWUEFIXEDAPPROACH": "wue_cooling_tower",
                "ONSITEWUEFIXEDCOLDWATER": "wue_direct_evaporative",
            }
        )
        .sort_values(["huc8", "month"])
        .reset_index(drop=True)
    )
    return monthly


def build_yearly_monthly_history(daily_wue: pd.DataFrame) -> pd.DataFrame:
    frame = daily_wue.copy()
    frame["year"] = frame["date"].dt.year
    frame["month"] = frame["date"].dt.month
    return (
        frame.groupby(["huc8", "CITY", "year", "month"], as_index=False)[
            [
                "dry_bulb_c",
                "wet_bulb_c",
                "ONSITEWUEFIXEDAPPROACH",
                "ONSITEWUEFIXEDCOLDWATER",
            ]
        ]
        .median()
        .rename(
            columns={
                "CITY": "city",
                "ONSITEWUEFIXEDAPPROACH": "wue_cooling_tower",
                "ONSITEWUEFIXEDCOLDWATER": "wue_direct_evaporative",
            }
        )
        .sort_values(["huc8", "year", "month"])
        .reset_index(drop=True)
    )


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    daily_wue = load_hub_daily_wue()
    history_monthly = build_yearly_monthly_history(daily_wue)
    HISTORY_2019_2023_CSV.parent.mkdir(parents=True, exist_ok=True)
    history_monthly.to_csv(HISTORY_2019_2023_CSV, index=False)
    print(f"Saved {len(history_monthly)} 2019-2023 history rows to {HISTORY_2019_2023_CSV}")

    train_days = daily_wue[daily_wue["date"] < pd.Timestamp("2023-01-01")].reset_index(drop=True)
    heldout_2023 = daily_wue[daily_wue["date"] >= pd.Timestamp("2023-01-01")].reset_index(drop=True)
    print(
        f"Loaded {len(train_days)} daily records (2019-2022 train) and "
        f"{len(heldout_2023)} daily records (2023 held-out) across "
        f"{daily_wue['CITY'].nunique()} hubs"
    )

    backtest_monthly = build_2023_backtest_table(heldout_2023)
    BACKTEST_2023_CSV.parent.mkdir(parents=True, exist_ok=True)
    backtest_monthly.to_csv(BACKTEST_2023_CSV, index=False)
    print(f"Saved {len(backtest_monthly)} held-out 2023 rows to {BACKTEST_2023_CSV}")

    training = build_training_table(train_days)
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
    print(f"Saved 2019-2022 model, 2024 environment, and {len(store.chunks)} permit chunks")
    for cooling, info in model.benchmark.items():
        sel = info["selected"]
        m = info["candidates"][sel]["test_bounded"]
        print(
            f"  {cooling}: selected={sel}, MAE={m['mae_mgd']:.4f} MGD, "
            f"R2={m['r2']}, cov90={info['test_interval90_coverage']:.3f}"
        )


if __name__ == "__main__":
    main()
