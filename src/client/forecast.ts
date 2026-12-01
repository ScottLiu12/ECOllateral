export type CoolingType = "direct_evaporative" | "air_cooled" | "cooling_tower";

type Location =
  | { huc8: string; latitude?: never; longitude?: never }
  | { huc8?: string; latitude: number; longitude: number };

export type ForecastRequest = Location & {
  facility_mw: number;
  cooling_type: CoolingType;
  /** Calendar month, 1–12. Conditions come from historical monthly observations. */
  seasonal_target: number;
};

export interface ForecastResponse {
  huc8: string;
  seasonal_target: number;
  thermodynamic_bounds: {
    min_mgd: number;
    max_mgd: number;
    thermal_load_kwh_day: number;
    max_liters_per_thermal_kwh: number;
    max_site_wue_l_per_it_kwh: number;
    pue: number;
    utilization: number;
    evaporative_fraction_max: number;
  };
  /** On-site cooling consumption proxy, not a municipal water-stress index. */
  predicted_collateral_stress_mgd: number;
  raw_prediction_mgd: number;
  /** Held-out fit metric; null for constant targets. */
  heldout_r2: number | null;
  prediction_interval90: {
    nominal_coverage: number;
    min_mgd: number;
    max_mgd: number;
    method: string;
  };
  model_name: string;
  model_data_kind: "observed" | "synthetic";
  environment_data_kind: "observed" | "synthetic";
  source_period_start: string;
  source_period_end: string;
  regulatory_risk_summary: string;
  citations: Array<{
    document_id: string;
    title: string;
    section: string;
    source_url: string;
    excerpt: string;
    is_example: boolean;
  }>;
  warnings: string[];
}

export interface MonthlyCondition {
  month: number;
  dry_bulb_c: number;
  wet_bulb_c: number;
  historical_streamflow_mgd: number;
  pdsi: number;
}

export interface WatershedSummary {
  huc8: string;
  name: string;
  latitude: number;
  longitude: number;
  data_kind: "observed" | "synthetic";
  source_period_start: string;
  source_period_end: string;
  available_months: number[];
  monthly_conditions: MonthlyCondition[];
}

export interface SeasonalForecastRequest {
  facility_mw: number;
  cooling_type: CoolingType;
  huc8: string;
}

export interface SeasonalMonthPoint {
  month: number;
  predicted_mgd: number;
  raw_mgd: number;
  interval90_min_mgd: number;
  interval90_max_mgd: number;
  max_bound_mgd: number;
  dry_bulb_c: number;
  historical_streamflow_mgd: number;
  pdsi: number;
}

export interface SeasonalForecastResponse {
  huc8: string;
  cooling_type: CoolingType;
  facility_mw: number;
  months: SeasonalMonthPoint[];
}

export class ForecastError extends Error {
  constructor(public readonly status: number, public readonly detail: unknown) {
    super(`ECOllateral forecast failed (${status})`);
    this.name = "ForecastError";
  }
}

async function parseJsonOrThrow<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const detail: unknown = response.headers.get("content-type")?.includes("application/json")
      ? await response.json()
      : await response.text();
    throw new ForecastError(response.status, detail);
  }
  return response.json() as Promise<T>;
}

export async function forecastFacility(
  baseUrl: string,
  request: ForecastRequest,
  signal?: AbortSignal,
): Promise<ForecastResponse> {
  const response = await fetch(`${baseUrl.replace(/\/$/, "")}/forecast`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    signal: signal ?? null,
  });
  return parseJsonOrThrow<ForecastResponse>(response);
}

export async function listWatersheds(
  baseUrl: string,
  signal?: AbortSignal,
): Promise<WatershedSummary[]> {
  const response = await fetch(`${baseUrl.replace(/\/$/, "")}/watersheds`, {
    signal: signal ?? null,
  });
  return parseJsonOrThrow<WatershedSummary[]>(response);
}

export async function forecastSeasonal(
  baseUrl: string,
  request: SeasonalForecastRequest,
  signal?: AbortSignal,
): Promise<SeasonalForecastResponse> {
  const response = await fetch(`${baseUrl.replace(/\/$/, "")}/forecast/seasonal`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    signal: signal ?? null,
  });
  return parseJsonOrThrow<SeasonalForecastResponse>(response);
}
