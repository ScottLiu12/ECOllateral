# ECOllateral - Risk register and oversight

November 29, 2026 | Severity reflects potential consequences in the intended context, not a numerical probability.

| Risk / failure | Who/what affected | Evidence | Severity | Mitigation / boundary | Status |
| --- | --- | --- | --- | --- | --- |
| R1. Error and extrapolation | Planners, utilities, water users | R02: 10,000 MW accepted; observed flow exceeds training range | High | Show raw/bounded estimates and warnings. Keep demo-only use; require domain review. A physical ceiling does not prove accuracy. | RESTRICT; measured-domain policy needed |
| R2. Misleading uncertainty | Users treating intervals as guarantees | Benchmark: 88.76% direct-evaporative coverage vs nominal 90% | High | Separate selection/calibration; report actual coverage. Assess future revisions on new data. | FIXED partition reuse; DOCUMENT remaining shift |
| R3. Geographic/legal mismatch | Permit holders, regulators, downstream users/ecosystems | F14-F18, R04; observed/demo HUCs differ | High | Filter eligible permits; quote exact sources. Verify station, HUC, utility area, division and current permit. The 50-km match is approximate. | RESTRICT legal/regional conclusions |
| R4. Synthetic fit mistaken for field evidence | Researchers, instructors, public audiences | Observed forecast: real inputs, synthetic model; no measured labels | High | Keep model/environment provenance separate. Collect independent consumption labels before claiming field accuracy. | DOCUMENT; field accuracy unverified |
| R5. Missingness and biased donors | Drought-scenario users; poorly monitored regions | F07/F08 imputation, F20 outage; missingness summary | Med/high | Warn on imputation; stop unresolved gaps. Validate measured donor errors. Keep time interpolation retrospective. | RESTRICT; measured donor study needed |
| R6. Unequal cohort performance | Small facilities; regions with sparse monitoring or water stress | One observed HUC/month; synthetic 5-80 MW generator; no measured cohorts | High in deployment | Report technology/drought slices. Collect representative facilities and regions; examine who bears underprediction risk. | UNRESOLVED data gap |
| R7. Leakage/generalization | Research validity; downstream decisions | Earlier partition reuse; current manifest has dates but no facility groups | Med/high | Keep dates disjoint and imputer training-only. Use measured facility/watershed holdouts for corresponding claims. | FIXED date separation; grouped test pending |
| R8. Private operational data | Facility owners; future data providers | Public/synthetic inputs now; no API access control | Medium now; high with private data | Run locally. Obtain permission and minimize identifiers before sharing private records; set retention rules. | RESTRICT local access |
| R9. Artifact trust/availability | Host operator; API consumers | joblib loading; F19 returns 503 without artifacts | Med/high | Load trusted artifacts only. Add authentication, rate limits, audit logging and monitoring before exposure. | RESTRICT deployment |
| R10. Instruction-like source text | Reviewers of retrieved passages | R01 rejects extra field; retrieval quotes text without executing it | Medium | Treat quotations as evidence and curate sources. Eligible text can still be inaccurate or malicious. | DOCUMENT; source review required |

## Oversight procedure and refusal rules

Before presenting a scenario, the operator checks facility units/scope, observation dates, station/HUC/climate-division mapping, provenance, missingness, training-range warnings, and physical assumptions. Show all warnings and raw/clipped estimates. Escalate extrapolation, disputed geography, missing measurements, or permit ambiguity to the data owner and a water-domain reviewer; do not turn such outputs into operational recommendations.

Implemented API refusals: 422 for invalid or extra fields, incomplete location, unsupported geography/month, and coordinates beyond the configured radius; 503 for missing model/environment artifacts. Analysis refuses unresolved donor gaps. Warning paths: optional feature imputation, extrapolation, fictional permits, missing permit evidence, historical scenarios, and synthetic models. These warning paths are not hard refusals.

Human approval is required for siting, withdrawal/allocation changes, legal claims, public operational forecasts, and any external release of private data. The prototype has no workflow that grants such approval. For the course demo, the operator can proceed after checking provenance and showing limitations; no automatic operational action follows the result.

Evaluation logs retain inputs, case/protocol, timestamps, source hashes, outputs, warnings, reference checks, and judgments in docs/a3/evidence. Production logging, access control, incident handling, model/data version rollout, and monitoring are not implemented. Any later deployment requires those controls, appropriate retention rules, and a named reviewer for incident escalation.
