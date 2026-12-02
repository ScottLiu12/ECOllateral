from datetime import date
from pathlib import Path

import httpx
import pandas as pd

from src.ingestion.noaa_client import fetch_daily_weather, fetch_pdsi
from src.ingestion.snapshots import monthly_snapshots
from src.ingestion.usgs_client import fetch_huc_observations

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OBSERVED_DIR = PROJECT_ROOT / "data" / "observed"
RAW_DIR = PROJECT_ROOT / "data" / "raw" / "us-hubs-2024"

REAL_HUBS = (
    {
        "name": "Northern Virginia — Potomac (Loudoun)",
        "huc8": "02070008",
        "flow_station": "USGS-01646500",
        "noaa_station": "72403093738",
        "climate_division": "4404",
    },
    {
        "name": "Phoenix Metro — Lower Salt, AZ",
        "huc8": "15060106",
        "flow_station": "USGS-09512165",
        "noaa_station": "72278023183",
        "climate_division": "0206",
    },
    {
        "name": "Dallas-Fort Worth — Trinity, TX",
        "huc8": "12030102",
        "flow_station": "USGS-08049500",
        "noaa_station": "72259003927",
        "climate_division": "4103",
    },
    {
        "name": "Central Ohio — Upper Scioto (Columbus)",
        "huc8": "05060001",
        "flow_station": "USGS-03227500",
        "noaa_station": "72428014821",
        "climate_division": "3305",
    },
    {
        "name": "Central Iowa — Des Moines, IA",
        "huc8": "07100008",
        "flow_station": "USGS-05485500",
        "noaa_station": "72546014933",
        "climate_division": "1305",
    },
    {
        "name": "Mid-Columbia — The Dalles, OR",
        "huc8": "17070105",
        "flow_station": "USGS-14105700",
        "noaa_station": "72698024229",
        "climate_division": "3506",
    },
)


def ingest_hubs(
    start: date = date(2024, 1, 1),
    end: date = date(2024, 12, 31),
    output_dir: Path = OBSERVED_DIR,
    raw_dir: Path | None = None,
    filename: str | None = None,
) -> Path:
    year = start.year
    raw_dir = raw_dir or (PROJECT_ROOT / "data" / "raw" / f"us-hubs-{year}")
    filename = filename or f"environment_{year}.csv"
    output_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)
    frames: list[pd.DataFrame] = []

    with httpx.Client(timeout=60, follow_redirects=True) as client:
        for hub in REAL_HUBS:
            huc8 = hub["huc8"]
            station = hub["flow_station"]
            water = fetch_huc_observations(client, huc8, start, end, station_ids=(station,))
            weather = fetch_daily_weather(client, hub["noaa_station"], start, end)
            pdsi = fetch_pdsi(client, hub["climate_division"], start, end)

            prefix = raw_dir / f"{huc8}_{start}_{end}"
            water.to_csv(str(prefix) + "_water.csv", index=False)
            weather.to_csv(str(prefix) + "_weather.csv", index=False)
            pdsi.to_csv(str(prefix) + "_pdsi.csv", index=False)

            daily, monthly = monthly_snapshots(water, weather, pdsi, huc8, station)
            daily.to_csv(raw_dir / f"{huc8}_daily.csv", index=False)
            frames.append(monthly)
            print(
                f"Ingested {year} {hub['name']} ({huc8}): {len(monthly)} months, "
                f"median flow {monthly.historical_streamflow_mgd.median():.1f} MGD, "
                f"temp {monthly.dry_bulb_c.min():.1f}..{monthly.dry_bulb_c.max():.1f} C"
            )

    combined = pd.concat(frames, ignore_index=True).sort_values(["huc8", "month"])
    out_path = output_dir / filename
    combined.to_csv(out_path, index=False)
    print(f"Saved {len(combined)} observed monthly snapshots to {out_path}")
    return out_path


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Ingest observed USGS/NOAA data for six U.S. hubs")
    parser.add_argument("--year", type=int, default=2024)
    args = parser.parse_args()
    ingest_hubs(start=date(args.year, 1, 1), end=date(args.year, 12, 31))
