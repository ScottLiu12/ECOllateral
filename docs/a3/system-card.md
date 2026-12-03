# ECOllateral - Draft system card

A3 | November 29, 2026 | Maintainers: Shaun (implementation), Troy (data/grounding), Scott (evaluation/readiness). Version and source hashes: evidence/manifest.json.

## Intended use and scope

A supervised course prototype for exploring daily on-site cooling consumption, physical limits, environmental inputs and local permit passages. Outputs use million US gallons/day (MGD). The legacy stress field means consumption. Operational allocation, siting, legal compliance, municipal balances, ecosystem stress and future weather are outside scope. Dry cooling assumes no evaporative assistance, not zero total site use.

## Model, data and knowledge

FastAPI combines a technology-specific RandomForest/XGBoost model, training-median imputation, physical heat-balance clipping and TF-IDF permit retrieval. We use chronological 60/15/10/15 train/selection/calibration/test dates. Default physical assumptions are PUE 1.2, utilization 1.0 and maximum evaporative fraction 1.0. These are screening assumptions, not universal limits. No language model or autonomous operational action is used.

Consumption labels and the standard demo environment are synthetic. The observed example uses July 2024 USGS-01646500 flow (HUC 02070008), NOAA GSOD 72403093738 weather and nClimDiv 4401 PDSI. Wet-bulb is estimated; monthly medians describe historical conditions. Station/division choices need facility-specific review. The demo permit is fictional; the observed run has no permit corpus.

## Evaluation and limitations

All 20 behavior cases and four local adversarial probes meet their engineering expectations. Six 50-repeat missingness configurations meet the synthetic stability criterion. Tower test MAE is 0.0035 MGD (n=252), with 94.84% interval coverage; direct evaporative MAE is 0.0033 MGD (n=249), with 88.76% coverage against nominal 90%. Measured consumption accuracy remains unverified because no eligible labels are available.

API-valid capacities extend beyond training support, and observed flow exceeds the synthetic range. Extrapolation warns rather than refuses. Temporal dependence, tiny hot-drought slices and absent facility/watershed holdouts limit generalization. Sparse-monitoring regions and unrepresented facilities remain untested. Permit quotations do not establish compliance; nearest-station matching is approximate. Interpolation is retrospective and donor outages stop reconstruction.

## Oversight and operation

Show provenance, dates, assumptions, raw/bounded output, intervals and warnings. Reject invalid inputs/unavailable geography; return 503 for missing artifacts. Escalate extrapolation, disputed mapping and incomplete evidence to a domain reviewer. Current permits and measurements require independent checking before consequential use.

Run locally with trusted joblib artifacts. Production access control, rate limits, monitoring and audit logging are not implemented. Current evidence is public/synthetic; obtain permission and minimize identifiers before sharing future private facility records.

## Readiness

READY WITH SPECIFIC RESTRICTIONS/CHANGES for the supervised demonstration; NOT YET READY for operational use. Before A4, prioritize measured consumption, verified geography/permits, grouped evaluation and meaningful drought slices. Deployment also requires a supported-domain policy and operational controls.
