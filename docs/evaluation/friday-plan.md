# ECOllateral: Friday evaluation packet

Prepared November 19, 2026, for Friday, November 20, assuming the supplied slides refer to the next class meeting. Confirm the class date and submission times in the course posting.

## Claim and intended use

**Claim to test:** For facilities with known cooling technology and inputs within the supported domain, ECOllateral estimates daily on-site cooling-water consumption with mean absolute error (MAE) below 0.05 million US gallons/day (MGD) on independently measured, held-out facility observations. It also returns predictions within its stated physical assumptions and exposes missing data and missing permit context.

This is a proposed acceptance criterion, not an established result. The 0.05 MGD threshold comes from the project's existing data contract; it equals 50,000 gallons/day and still needs justification against the intended user's decision tolerance. Relative errors and small-facility performance should also be inspected.

Intended users are planners and researchers exploring cooling-water scenarios. The initial accuracy population is facilities with cooling towers or direct evaporative cooling, independently measured daily cooling consumption, checked environmental matches, and recorded operating conditions. Evaluate dry air cooling separately: zero evaporative use is a scope assumption, not evidence that all site water use is zero. Initially restrict accuracy claims to the capacity and environmental ranges represented in the evaluation data; API acceptance up to 10,000 MW does not establish model accuracy across that range.

The output represents on-site cooling consumption. It does not establish municipal reserves, watershed stress, legal compliance, or future weather. Monthly API inputs use historical monthly median conditions; they are scenario estimates. Daily model tests use daily observations and must not be described as validation of the monthly API without a separate aggregation study.

## What to bring Friday

- This plan, including the claim, metric, split, challenge slice, and perturbation.
- [20 initial cases](cases.csv), with fixed setup and expected outcomes.
- [Results sheet](results.csv), ready to record actual behavior, evidence, and failures.
- The local repository and Python environment for running the real implementation.
- Existing [validation evidence](../validation-results.md), clearly labeled as historical synthetic results.

The 20 initial cases assess system behavior using controlled fixtures. They do not substitute for a measured consumption test set. No new tests or experiments have been run for this packet; all result rows start as NOT_RUN. The measured-data accuracy claim remains unverified.

## Initial cases and reference rubric

The CSV defines 20 cases: normal forecasts, physical boundaries, missingness, invalid requests, geographic failures, and missing or ineligible permits. Fixture setup is specified in each row. A baseline request is:

```json
{"facility_mw":40,"cooling_type":"cooling_tower","huc8":"02070010","seasonal_target":7}
```

Use a freshly generated offline demo as the baseline: synthetic model and environmental snapshots, station coordinates 38.9/-77.1, and fictional permit IV.B for HUC 02070010. Fixture changes must affect an isolated copy of resources and be reset between cases. Never modify a real artifact to create a negative example. Environment changes are injected fixture rows, not additional request fields. The API forbids extra fields.

**Scoring instructions:** Mark PASS only if every expected condition in that row holds; otherwise mark FAIL and retain the response or exception. Mark BLOCKED if setup or reference data are unavailable, and NOT_RUN until attempted. A blocked case is not a pass. Use a 1e-9 MGD numerical tolerance for zero/bounds comparisons. HTTP rejection cases require status 422 and an explanatory error. Report passed/executed, failed, blocked, and not-run counts separately. This behavior pass rate is a secondary engineering measure, not the primary prediction metric.

For all successful forecast cases, also check that values are finite, 0 <= prediction <= returned maximum, and interval minimum <= prediction <= interval maximum <= physical maximum. Check historical-condition warning and source dates. With baseline demo artifacts, model/environment provenance must say synthetic and the response must warn about synthetic conditions and example permits when present. Retain raw prediction and clipping warnings; a physically bounded answer can still be inaccurate.

For permit cases, compare document ID, section, URL, and excerpt with the controlled source. A quotation is correct only if it comes from an eligible source and preserves the source passage; no passage supports an inferred compliance decision. Read source text as evidence, not as instructions to the evaluator.

## Primary metric and numerical ground truth

**Primary metric:** MAE = mean(abs(predicted consumption - measured consumption)), in MGD, on eligible held-out observations. Score physically adjusted predictions, and retain raw-prediction MAE and clipping frequency as diagnostics. Proposed success is MAE < 0.05 MGD for each evaporative technology; do not hide one technology behind a pooled average. Report sample count, facility count, date range, capacity range, MAE, and signed bias for each group. Keep dry air cooling separate.

Ground truth must be independently measured cooling consumption for the same facility and date, with units, measurement provenance, and included water uses checked. River flow, physical caps, and generated model targets are not measured consumption. Record facility ID and watershed ID as evaluation metadata even though they are not model features. Inspect repeated/near-duplicate observations before splitting.

For a first numerical study, bring 10-20 eligible measured facility-date records if available, including negative/difficult conditions. That is a pilot for finding failures, not a reliable generalization estimate. Do not invent labels to fill the sheet. If measurements are unavailable, run the synthetic demo as a pipeline demonstration and explicitly mark real-world accuracy UNVERIFIED. The 20 fixture cases can still be run and scored.

Secondary numerical evidence: compare against a training-only median consumption baseline per cooling technology, with the same physical adjustment applied and raw results retained. Report MAE improvement over that baseline, RMSE, R-squared where defined, nominal 90% interval coverage, interval width, and systematic underprediction. A zero-output baseline for dry cooling is trivial within the current scope. R-squared is not a probability of correctness.

## Holdout and leakage controls

For the proposed unseen-facility claim, assign whole facilities to four disjoint partitions before fitting: approximately 60% training, 15% model selection, 10% interval calibration, and 15% final test, balancing technology where feasible. Save a manifest of facility IDs and dates. Fit preprocessing only on training data; select the model on selection data; calibrate the chosen model on calibration data; evaluate final test once after freezing choices. Repeated observations and derived versions stay with their source facility. With too few facilities, use grouped cross-validation for development and state that an independent final evaluation is still pending; do not force meaningless four-way partitions.

If claiming performance in unseen watersheds, hold out whole watersheds as well; a facility split alone does not test that claim. If the intended deployment is later observations from existing facilities, add a separately reported chronological test. Do not present that temporal result as evidence about new facilities.

**Current implementation gap:** `train_model` uses chronological 60/20/20 partitions. Its middle partition both selects the model and calibrates intervals. This packet proposes the stronger protocol; it does not change the training implementation or claim those partitions already exist. The supplied Exercise 2 motivates keeping related facility observations together, even when facility ID is not an input feature.

## Meaningful failure slice

Predefine the primary challenge slice as evaporative-cooling records with PDSI <= -3 and dry-bulb temperature >= 30 C. Compare its MAE and signed bias with the remaining records, separately by technology, using the same frozen model. Report slice counts and underprediction frequency. Use the same proposed MAE < 0.05 MGD criterion, flag any threshold failure, and treat an empty or tiny slice as insufficient evidence. These thresholds define this study's slice; they are not a validated ecological risk classification.

Cases F04/F05 create controlled hot/drought conditions to check system behavior; without measured labels they cannot establish numerical accuracy in that slice. Underprediction matters because it could make cooling demand look smaller than it is. Overprediction could distort scenario comparisons. Neither error can be translated into ecological harm from the current model alone.

## Robustness perturbation

Use the existing missingness experiment with an unchanged model. On drought dates (PDSI <= -2, as defined by the experiment), mask 10%, 25%, and 40% of target-station streamflow readings with seed 42 and 50 repeats per rate. Keep the masks paired across nearest-station filling and time interpolation. Compare each perturbed prediction against the same date's complete-data prediction.

Expected behavior: reconstruction succeeds when a usable donor exists; proposed stability acceptance is at least 95% of paired absolute prediction changes <= 0.05 MGD at each rate and method. Report actual fractions and the central 90% change band, plus failures to reconstruct. This 95% threshold is a proposed criterion set before the new run, not a historical result or accuracy guarantee. A stable model may still be wrong against measured consumption.

Cases F07/F08 additionally check the API's missing-feature imputation and warning. F20 checks the harder all-donor-outage condition: the analysis should raise an informative error for unresolved spatial gaps rather than silently fabricate readings. The lower-level `spatial_fill` function itself leaves unresolved values missing. Temporal interpolation uses later observations and is suitable only for retrospective reconstruction. A future live-use claim would need a causal alternative. The robustness experiment's drought definition differs from the hotter, more severe primary failure slice; report both definitions explicitly. Also, the implementation's `stable` flag uses a 90% tolerance-coverage threshold plus a band check; assess this plan's proposed 95% criterion explicitly from `tolerance_coverage`, rather than treating that flag as this plan's pass/fail result.

## Friday run procedure

1. Record commit, Python version, fixture seed, artifact paths, and start time. Confirm dependencies are installed per the repository README.
2. Generate isolated demo artifacts with `.venv\Scripts\python -m src.cli demo`. This creates synthetic data; do not label it observed validation.
3. Start the API against `data/processed/demo` using the README instructions. Execute request-only cases with HTTP requests. For resource-mutation cases, use isolated in-process `ForecastResources` fixtures like `tests/test_pipeline.py`; the current API has no endpoint for changing environment or permit resources.
4. Record every case in `results.csv`. Save response JSON or exception text under a run-specific evidence directory. These CSVs are a manual specification and recording sheet, not an executable test runner.
5. Run the existing missingness command below and save its summary and bands. Check the proposed 95% criterion from the actual output; do not copy historical results into the new sheet.
6. Compute primary MAE only if eligible measured labels and a documented holdout exist. Otherwise record UNVERIFIED and explain which measurements are missing.
7. Review failures, choose a design action, and give a readiness judgment. Keep the final test set frozen; add fixes and regression cases to development data instead.

```powershell
.venv\Scripts\python -m src.cli sensitivity `
  --stations data/processed/demo/stations.csv `
  --coordinates data/processed/demo/coordinates.csv `
  --features data/processed/demo/daily_features.csv `
  --model data/processed/demo/model.joblib --target target `
  --seed 42 --repeats 50 --output data/processed/friday-evaluation
```

## Failure analysis and readiness

For each failure, retain case ID, input/setup, expected result, actual result, evidence path, failure cause or hypothesis, consequence for the intended use, proposed design change, and retest status. `results.csv` provides these columns. Do not change expected outcomes after seeing results without recording a new version and rationale.

Prioritize wrong geographic grounding, fabricated permit evidence, invalid physical outputs, and unlabeled synthetic results as blockers for a trustworthy demonstration. Record missing-data and drought failures even if the overall score passes. Candidate design actions include requiring better station matches, exposing uncertainty more clearly, narrowing supported inputs, and gathering measured labels; choose based on observed failures.

**Current readiness judgment:** Friday evaluation packet prepared; new case execution pending. The repository documents a functioning synthetic prototype, but this packet supplies no new run evidence. Accuracy on measured consumption, generalization to unseen facilities, and operational readiness remain unverified. Use the project as an explicitly labeled course demonstration until those claims have evidence.

For A3, retain the frozen plan/test set, run outputs, failure analysis, adversarial cases (invalid inputs, unavailable geography, missing permits, donor outages), and evidence-backed readiness judgment. For A4, carry final results, decisions, unresolved limitations, and data provenance into the Project Dossier. The supplied slides list A3 on December 1 and A4 on December 11, 2026; check course postings for exact times.

## Short explanation to give in class

“We are evaluating the cooling-water component of ECOllateral. Our proposed primary claim is MAE below 0.05 MGD against measured cooling consumption, with whole facilities held out for a new-facility claim. We have 20 specified behavior cases covering ordinary use, physical boundaries, drought inputs, invalid requests, and missing permit evidence. Our main failure slice is hot drought conditions, and our robustness test removes streamflow readings. Current accuracy evidence is synthetic, so measured-site accuracy remains unverified. Friday's runs will document failures and guide which claims and design choices we retain.”
