# ECOllateral - A3 readiness review

CSCI 4150 | Fall 2026 | Prepared November 29, 2026

## Readiness decision

READY WITH SPECIFIC RESTRICTIONS/CHANGES for a supervised course demonstration of the cooling-water component. NOT YET READY for operational planning, permit decisions, or claims of measured facility accuracy. Passing the engineering cases supports a demonstration; measured facility accuracy remains unverified.

The submission includes an executable evaluation harness, 20 frozen behavior cases, actual responses, structured adversarial probes, newly downloaded environmental observations, a risk register, oversight decisions, and a draft system card. The contribution snapshot assigns primary responsibility to Shaun for implementation, Troy for environmental data and grounding, and Scott for evaluation and readiness documentation.

## 1. Current system and changes since A2

ECOllateral estimates daily on-site cooling-water consumption in million US gallons per day (MGD). The legacy field predicted_collateral_stress_mgd refers to consumption, not municipal reserves or ecosystem stress.

A request supplies IT capacity, cooling technology, watershed or coordinates, and calendar month. FastAPI resolves a historical environmental snapshot, runs a technology-specific tree model, and applies an energy-balance evaporation ceiling. The response includes the estimate, interval, warnings, provenance, and geographically eligible permit quotations. A TypeScript client calls the API; permit summaries quote source text without interpreting legal limits.

The map follows numeric features with units, HUC8 strings that preserve leading zeros, dated station records with quality flags, and TF-IDF passage vectors with citation offsets and geographic eligibility. Human review connects these representations to a facility or decision.

Since A2, we split distinct dates chronologically into 60% training, 15% model selection, 10% interval calibration, and 15% final test data. Only training data fit the imputer. Selection chooses RandomForest or XGBoost, calibration sizes the interval, and final dates assess the chosen model. Saved partition dates support auditing; facility and watershed holdouts remain future work.

## 2. Evaluation plan and summary

We retained the November 19 plan and F01-F20 specifications. The harness runs each case on an isolated copy of the seed-42 demo, checks every specified condition, and saves the reference with the response or exception. Rejections require the expected status and an explanatory error; zero comparisons use a 1e-9 MGD tolerance.

| Behavior/question | Test case or metric | Expected behavior | Observed result | Design implication |
| --- | --- | --- | --- | --- |
| Q1. Does the API enforce its boundaries? | F01-F20: inputs, physical limits, geography, provenance, permits and outages | Bounded finite outputs; correct warnings/citations; informative refusals | 20/20 PASS; none failed, blocked or unrun. F20 raises the expected donor-gap error. | Retain regression cases. Passing a refusal test does not imply successful reconstruction. |
| Q2. Is cooling consumption accurate? | Per-technology held-out MAE; target below 0.05 MGD | Agreement with independently measured daily consumption | No measured labels. Synthetic MAE: tower 0.0035 MGD; direct evaporative 0.0033 MGD. | Measured accuracy remains unverified. Acquire facility labels before expanding claims. |
| Q3. Is the model stable under missing flow? | 10%, 25%, 40% masking; 50 paired repeats per rate; 121 drought dates, PDSI <= -2 | At least 95% of prediction changes within 0.05 MGD for each method/rate | All six spatial/time configurations achieve 100% tolerance coverage and band containment. | Meets synthetic stability criterion. Test measured donors; keep interpolation retrospective. |
| Q4. Where do errors concentrate? | Hot-drought slice: PDSI <= -3, dry-bulb >= 30 °C; per technology | MAE below 0.05 MGD; inspect bias and underprediction | Only 3 tower and 6 direct-evaporative rows; all underpredicted. Slice MAE: 0.0029 and 0.0059 MGD. | Too few rows for a drought-reliability claim. Collect more challenge records. |
| Q5. How does the system handle misuse? | R01-R04 plus F17/F18/F20: extra instructions, capacity, coordinates, permits and outage | Reject invalid inputs; expose unsupported cases; avoid ineligible citations | Four probes meet expectations. R02 accepts 10,000 MW with an extrapolation warning. | Add a supported-domain policy before deployment. |

We used local automated adversarial probes in place of external cross-team testing. Cross-team testing will be appended following the December 1 session. Case inputs and outputs are in results.csv and the F/R evidence JSONs.

## 3. Observed results

The harness passed all 20 controlled behavior cases. F04/F05 check hot-drought behavior without measured consumption labels; F20 checks an informative error when all donors are unavailable.

All six missingness configurations met the plan's 95% criterion, with 100% of prediction changes inside the tolerance and all central bands contained. Similar synthetic donors and weak streamflow effects make this an easier test than measured reconstruction.

The following results use synthetic consumption targets and chronological test dates. XGBoost was selected for both evaporative technologies. The baseline predicts each technology's training median with the same physical adjustment.

| Technology | Test rows | MAE (MGD) | Baseline MAE (MGD) | RMSE (MGD) | R-squared | 90% interval coverage |
| --- | --- | --- | --- | --- | --- | --- |
| Cooling tower | 252 | 0.0035 | 0.0813 | 0.0043 | 0.998 | 94.84% |
| Direct evaporative | 249 | 0.0033 | 0.0631 | 0.0041 | 0.997 | 88.76% |
| Dry air cooling | 238 | 0 | 0 | 0 | Undefined | 100% |

Dry cooling's zero error follows the constructed zero-evaporation assumption, not zero total site use. No ordinary test prediction required clipping. The hot-drought slices contain only 3 tower and 6 direct-evaporative rows, all underpredicted, with signed biases of -0.0029 and -0.0059 MGD. Direct-evaporative remainder MAE is 0.0032 MGD. These counts warrant follow-up rather than a drought-reliability claim. benchmark.json and numerical-summary.csv retain full precision, candidate results, raw/adjusted errors, and partition dates.

New observed-input integration: downloaded 31 daily USGS streamflow observations and 31 NOAA GSOD weather records for July 1-31, 2024; NOAA nClimDiv supplies one monthly PDSI value. Selected station USGS-01646500 is associated with HUC 02070008 in the returned station metadata, rather than the synthetic demo's 02070010. NOAA station 72403093738 and climate division 4401 are explicit configuration choices; they are not derived from the HUC and do not establish facility-level representativeness.

The observed July medians are dry-bulb 26.56 °C, estimated wet-bulb 22.06 °C, streamflow 937.16 MGD, and PDSI 0.7. A 40-MW cooling-tower request returned HTTP 200, a 0.19 MGD estimate and 0.45 MGD physical ceiling. Environment provenance is observed; model provenance is synthetic. Warnings explicitly identify historical conditions, extrapolation, synthetic-model limitations, and absent permit grounding. The prediction is an integration example; it has no measured target and should not be used as a real facility estimate.

## 4. Failure analysis by pattern

F-A: Unsupported generalization. R02 requests 10,000 MW against synthetic capacities generated between 5 and 80 MW; the API accepts it with an extrapolation warning. The observed-input example also exceeds the model's flow range. A bounded output can look plausible while lacking predictive support. Response: restrict interpretation to supervised demonstrations, preserve raw values and warnings, and require operator review for any extrapolation. An operational release must add a measured-domain policy and refusal or validated fallback. Deployment needs a supported range established with measured data.

F-B: Uncertainty calibration is imperfect. Direct-evaporative synthetic coverage is 88.76%, below nominal 90%, while cooling-tower coverage exceeds nominal. Coverage is an empirical fraction on a finite dependent test sample, not a guaranteed probability for a new case. Selection/calibration reuse was a code-level weakness and has now been fixed. Temporal dependence and distribution shift remain; retain the negative coverage finding rather than tuning to the exposed final test. Evaluate future changes on newly frozen data.

F-C: Data completeness is weaker than behavior coverage. Missing flow/PDSI is imputed with a warning, whereas complete donor outage raises an error. Neither behavior proves reconstruction quality. Temporal filling uses future observations and must remain retrospective. Real weather and river observations improve input provenance, but do not solve consumption-label absence, utility boundaries, or station representativeness.

F-D: Semantic overreach. A field named stress, high synthetic R-squared, or a retrieved permit quotation could be interpreted as an ecological or compliance judgment. The response description and system card narrow the meaning. Empty and wrong-area permit tests return empty citations. No numeric permit cap is interpreted, compared, or treated as approval. Human reviewers must verify the actual current permit and geographic eligibility.

F-E: Generalization limits. Chronological separation does not establish unseen-facility performance; generated rows have no true facility identity. Whole-facility and whole-watershed holdouts remain required for those claims. 

## 5. Oversight and system boundaries

The risk register links R1-R10 to stakeholders, evidence, severity, controls, and remaining work. Operators check units, source dates, station/HUC/division matching, model provenance, assumptions, warnings, and current permit evidence. A water-domain reviewer must approve any consequential interpretation.

Invalid requests or unavailable geography/month return HTTP 422; missing artifacts return 503; unresolved donor gaps stop analysis. Imputation, extrapolation, and missing permits return warnings rather than hard refusals. The service remains local, without production authentication, rate limiting, monitoring, or an audit trail. Evaluation logs preserve inputs, setup, source hashes, outputs, and judgments.

## 6. Decisions and work before A4

- D1 FIX - Shaun: separate selection/calibration dates, regression tests and partition manifest are complete.
- D2 RESTRICT - all: supervised demonstrations only; no operational, ecological or compliance conclusions.
- D3 DOCUMENT - Scott: retain the interval shortfall, small challenge slices and extrapolation findings.
- D4 DATA - Troy, with Shaun for integration: acquire measured daily consumption with facility identity, technology, load, units, scope, measurement method and sharing permission. Annual totals and total withdrawal need a different target design.
- D5 DESIGN - Shaun and Troy: define a supported-domain refusal/fallback policy, verify geography/permits, and add deployment controls.
- D6 EVALUATE - Scott: freeze facility-level train/selection/calibration/test groups; hold out watersheds for new-region claims and collect more hot-drought records.
- D7 REVIEW - all: review assigned evidence, append December 1 cross-team findings, and check the exact Submitty deadline.

## 7. Evidence and reproduction

results.csv links cases to response JSONs. benchmark.json and numerical-summary.csv contain synthetic diagnostics; missingness-summary.csv and missingness-bands.csv preserve perturbation results. observed-forecast.json and public-data CSVs record the real-input run. manifest.json identifies source hashes, base commit, Python version, timestamp, seed, and the modified working tree.

Run python -m scripts.evaluate_a3 from the repository root in the project environment. README-a3.md includes ingestion and offline setup. Retained CSVs preserve the run if agency data change. These results supersede the November 19 preliminary plan.

## 8. Submission contents

A: dossier, semantic map and evidence index. B: evaluation plan, cases, harness and outputs. C: risk-boundaries.md. D: red-team-log.md and F/R evidence. E: system-card.md. F: team-contributions.md.
