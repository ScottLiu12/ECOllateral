import os
from contextlib import asynccontextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Self

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.grounding.store import CitationResponse, PermitStore, generate_summary
from src.ingestion.snapshots import EnvironmentData
from src.models.regression import ForecastModel
from src.rules.thermodynamic import CoolingType

PROJECT_ROOT = Path(__file__).resolve().parents[2]
WEB_DIR = PROJECT_ROOT / "src" / "web"

WATERSHED_NAMES = {
    "02070007": "Shenandoah",
    "02070008": "Northern Virginia — Potomac (Loudoun)",
    "02070009": "Monocacy",
    "02070010": "Middle Potomac-Anacostia-Occoquan",
    "02070011": "Lower Potomac",
    "02080104": "Upper Rappahannock",
    "05060001": "Central Ohio — Upper Scioto (Columbus)",
    "07100008": "Central Iowa — Des Moines",
    "12030102": "Dallas-Fort Worth — Trinity, TX",
    "15060106": "Phoenix Metro — Lower Salt, AZ",
    "17070105": "Mid-Columbia — The Dalles, OR",
}


class ForecastRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    facility_mw: float = Field(ge=0, le=10_000, description="Installed IT capacity, MW")
    cooling_type: CoolingType
    huc8: str | None = Field(default=None, pattern=r"^[0-9]{8}$")
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    seasonal_target: int = Field(ge=1, le=12, description="Target calendar month, 1–12")

    @model_validator(mode="after")
    def check_location(self) -> Self:
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("latitude and longitude must be supplied together")
        if self.huc8 is None and self.latitude is None:
            raise ValueError("provide huc8 or latitude and longitude")
        return self


class BoundsResponse(BaseModel):
    min_mgd: float
    max_mgd: float
    thermal_load_kwh_day: float
    max_liters_per_thermal_kwh: float
    max_site_wue_l_per_it_kwh: float
    pue: float
    utilization: float
    evaporative_fraction_max: float


class PredictionInterval(BaseModel):
    nominal_coverage: float = 0.9
    min_mgd: float
    max_mgd: float
    method: str = "split_conformal_absolute_residuals"


class ForecastResponse(BaseModel):
    huc8: str
    seasonal_target: int
    thermodynamic_bounds: BoundsResponse
    predicted_collateral_stress_mgd: float = Field(
        description="Daily on-site cooling consumption proxy; not a municipal stress index"
    )
    raw_prediction_mgd: float
    heldout_r2: float | None = Field(
        description="Held-out fit metric, not a confidence probability"
    )
    prediction_interval90: PredictionInterval
    model_name: str
    model_data_kind: str
    environment_data_kind: str
    source_period_start: str
    source_period_end: str
    regulatory_risk_summary: str
    citations: list[CitationResponse]
    warnings: list[str]


class MonthlyCondition(BaseModel):
    month: int
    dry_bulb_c: float
    wet_bulb_c: float
    historical_streamflow_mgd: float
    pdsi: float


class WatershedSummary(BaseModel):
    huc8: str
    name: str
    latitude: float
    longitude: float
    data_kind: str
    source_period_start: str
    source_period_end: str
    flow_station_id: str = ""
    noaa_station_id: str = ""
    climate_division: str = ""
    available_months: list[int]
    monthly_conditions: list[MonthlyCondition]


class SeasonalForecastRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    facility_mw: float = Field(ge=0, le=10_000, description="Installed IT capacity, MW")
    cooling_type: CoolingType
    huc8: str = Field(pattern=r"^[0-9]{8}$")


class SeasonalMonthPoint(BaseModel):
    month: int
    predicted_mgd: float
    raw_mgd: float
    interval90_min_mgd: float
    interval90_max_mgd: float
    max_bound_mgd: float
    dry_bulb_c: float
    historical_streamflow_mgd: float
    pdsi: float


class SeasonalForecastResponse(BaseModel):
    huc8: str
    cooling_type: CoolingType
    facility_mw: float
    months: list[SeasonalMonthPoint]


@dataclass
class ForecastResources:
    model: ForecastModel
    environment: EnvironmentData
    permits: PermitStore


def list_watersheds(environment: EnvironmentData) -> list[WatershedSummary]:
    summaries: list[WatershedSummary] = []
    records = environment.records.sort_values(["huc8", "month"])
    for huc8, group in records.groupby("huc8", sort=True):
        first = group.iloc[0]
        conditions = [
            MonthlyCondition(
                month=int(row.month),
                dry_bulb_c=float(row.dry_bulb_c),
                wet_bulb_c=float(row.wet_bulb_c),
                historical_streamflow_mgd=float(row.historical_streamflow_mgd),
                pdsi=float(row.pdsi) if pd.notna(row.pdsi) else 0.0,
            )
            for row in group.itertuples(index=False)
        ]
        summaries.append(
            WatershedSummary(
                huc8=str(huc8),
                name=WATERSHED_NAMES.get(str(huc8), f"HUC8 {huc8}"),
                latitude=float(first["latitude"]),
                longitude=float(first["longitude"]),
                data_kind=str(first["data_kind"]),
                source_period_start=str(first["source_period_start"]),
                source_period_end=str(first["source_period_end"]),
                flow_station_id=""
                if "flow_station_id" not in first or pd.isna(first["flow_station_id"])
                else str(first["flow_station_id"]),
                noaa_station_id=""
                if "noaa_station_id" not in first or pd.isna(first["noaa_station_id"])
                else str(first["noaa_station_id"]),
                climate_division=""
                if "climate_division" not in first or pd.isna(first["climate_division"])
                else str(first["climate_division"]).zfill(4),
                available_months=[item.month for item in conditions],
                monthly_conditions=conditions,
            )
        )
    return summaries


def seasonal_profile(
    request: SeasonalForecastRequest, resources: ForecastResources
) -> SeasonalForecastResponse:
    rows = resources.environment.records[resources.environment.records.huc8 == request.huc8]
    if rows.empty:
        raise ValueError("no environmental snapshot for this watershed")
    rows = rows.sort_values("month").copy()
    rows["facility_mw"] = request.facility_mw
    predictions = resources.model.predict(rows, request.cooling_type)
    points = [
        SeasonalMonthPoint(
            month=int(row.month),
            predicted_mgd=prediction.predicted_mgd,
            raw_mgd=prediction.raw_mgd,
            interval90_min_mgd=prediction.interval90_min_mgd,
            interval90_max_mgd=prediction.interval90_max_mgd,
            max_bound_mgd=prediction.bounds.max_mgd,
            dry_bulb_c=float(row.dry_bulb_c),
            historical_streamflow_mgd=float(row.historical_streamflow_mgd),
            pdsi=float(row.pdsi) if pd.notna(row.pdsi) else 0.0,
        )
        for row, prediction in zip(rows.itertuples(index=False), predictions, strict=True)
    ]
    return SeasonalForecastResponse(
        huc8=request.huc8,
        cooling_type=request.cooling_type,
        facility_mw=request.facility_mw,
        months=points,
    )


def forecast(request: ForecastRequest, resources: ForecastResources) -> ForecastResponse:
    row, snapshot_warnings = resources.environment.resolve(
        request.seasonal_target, request.huc8, request.latitude, request.longitude
    )
    features = pd.DataFrame([{**row, "facility_mw": request.facility_mw}])
    prediction = resources.model.predict(features, request.cooling_type)[0]
    excerpts = resources.permits.retrieve(
        f"{request.cooling_type.value.replace('_', ' ')} cooling water withdrawal allocation "
        "permit drought municipal watershed reporting cap",
        huc8=row["huc8"],
        latitude=request.latitude,
        longitude=request.longitude,
    )
    narrative = generate_summary(prediction.predicted_mgd, excerpts)
    bounds = asdict(prediction.bounds)
    assumptions = bounds.pop("assumptions")
    bounds.pop("warnings")
    warnings = list(dict.fromkeys((*snapshot_warnings, *prediction.warnings, *narrative.warnings)))
    if row["data_kind"] == "synthetic":
        warnings.append("synthetic_environment_not_observed_conditions")
    return ForecastResponse(
        huc8=row["huc8"],
        seasonal_target=request.seasonal_target,
        thermodynamic_bounds={**bounds, **assumptions},
        predicted_collateral_stress_mgd=prediction.predicted_mgd,
        raw_prediction_mgd=prediction.raw_mgd,
        heldout_r2=prediction.heldout_r2,
        prediction_interval90={
            "min_mgd": prediction.interval90_min_mgd,
            "max_mgd": prediction.interval90_max_mgd,
        },
        model_name=resources.model.models[request.cooling_type.value].name,
        model_data_kind=resources.model.data_kind,
        environment_data_kind=row["data_kind"],
        source_period_start=str(row["source_period_start"]),
        source_period_end=str(row["source_period_end"]),
        regulatory_risk_summary=narrative.summary,
        citations=list(narrative.citations),
        warnings=warnings,
    )


def create_app(
    resources: ForecastResources | None = None, *, data_dir: Path | None = None
) -> FastAPI:
    data_dir = data_dir or Path(
        os.environ.get("ECOLLATERAL_DATA_DIR", str(PROJECT_ROOT / "data" / "processed"))
    )

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        if resources is not None:
            application.state.resources = resources
        elif (data_dir / "model.joblib").exists() and (data_dir / "environment.csv").exists():
            permit_path = data_dir / "permits"
            application.state.resources = ForecastResources(
                ForecastModel.load(data_dir / "model.joblib"),
                EnvironmentData.load(data_dir / "environment.csv"),
                PermitStore.load(permit_path)
                if (permit_path / "metadata.joblib").exists()
                else PermitStore([]),
            )
        else:
            application.state.resources = None
        yield

    application = FastAPI(title="ECOllateral", version="0.1.0", lifespan=lifespan)

    @application.get("/health")
    def health() -> dict:
        available = getattr(application.state, "resources", None)
        return {
            "status": "ready" if available else "unconfigured",
            "model_data_kind": available.model.data_kind if available else None,
        }

    @application.get("/watersheds", response_model=list[WatershedSummary])
    def watersheds_endpoint() -> list[WatershedSummary]:
        available = getattr(application.state, "resources", None)
        if available is None:
            raise HTTPException(503, "Train a model and ingest environment data before forecasting")
        return list_watersheds(available.environment)

    @application.get("/benchmark")
    def benchmark_endpoint() -> dict:
        available = getattr(application.state, "resources", None)
        if available is None:
            raise HTTPException(503, "Train a model and ingest environment data before forecasting")
        return {
            "model_data_kind": available.model.data_kind,
            "benchmark": available.model.benchmark,
        }

    @application.post("/forecast/seasonal", response_model=SeasonalForecastResponse)
    def seasonal_endpoint(request: SeasonalForecastRequest) -> SeasonalForecastResponse:
        available = getattr(application.state, "resources", None)
        if available is None:
            raise HTTPException(503, "Train a model and ingest environment data before forecasting")
        try:
            return seasonal_profile(request, available)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    @application.post("/forecast", response_model=ForecastResponse)
    def forecast_endpoint(request: ForecastRequest) -> ForecastResponse:
        available = getattr(application.state, "resources", None)
        if available is None:
            raise HTTPException(503, "Train a model and ingest environment data before forecasting")
        try:
            return forecast(request, available)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    if WEB_DIR.exists():
        application.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")

    return application


app = create_app()
