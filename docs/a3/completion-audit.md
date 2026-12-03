# A3 requirement audit

Reviewed November 29, 2026 against the supplied CSCI4150 A3 PDF. This audit distinguishes review deliverables from deployment work the review intentionally leaves unresolved.

| Required item | Current evidence | Completion |
| --- | --- | --- |
| 1. Updated system and semantic map | src implementation, semantic-system-map.svg, dossier section 1; separate observation/model/retrieval/physical/human paths | Prepared and rendered |
| 2. Risk register | risk-boundaries.md R1-R10 links evidence, affected stakeholders, severity, controls, residual risk and action | Prepared |
| 3. Evaluation plan and test set | Frozen docs/evaluation plan/cases, scripts/evaluate_a3.py, results.csv, response evidence, numerical and missingness summaries | Executed: 20/20 behavior cases; measured accuracy explicitly unverified |
| 4. Failure analysis | Dossier section 4 and numerical-summary.csv; extrapolation, interval undercoverage, missing data, semantic overreach, grouping limits | Evidence-backed findings recorded |
| 5. Oversight and boundaries | risk-boundaries.md oversight procedure; actual API refusals distinguished from warnings and proposed deployment controls | Prepared; proposed controls are not claimed implemented |
| 6. Red-team evidence | red-team-log.md, R01-R04 and F17/F18/F20 JSON; structured local protocol, responses and design decisions | Executed; no cross-team attribution claimed |
| 7. Draft system card | system-card.md | Prepared |
| 8. Readiness decisions | Dossier readiness statement and D1-D7 actions | Prepared with use-specific restrictions |
| Submission A: dossier snapshot | dossier.md plus combined review PDF and indexed evidence | Packaged |
| Submission B: evaluation artifact | Runnable harness, frozen plan/cases, response logs and tables included in ZIP | Packaged |
| Submission C: risk/boundary artifact | risk-boundaries.md plus combined PDF | Packaged |
| Submission D: red-team log | red-team-log.md and actual structured test outputs | Packaged |
| Submission E: draft system card | system-card.md plus combined PDF | Packaged |
| Submission F: contribution snapshot | team-contributions.md assigns implementation/integration to Shaun, environmental data/grounding to Troy, and evaluation/readiness documentation to Scott with a concise tool disclosure | Assigned and packaged |
| Assignment understanding by all members | Specific review handoff in team-contributions.md for each member | Team presentation/submission handoff; no claim a discussion already occurred |
| Project changes needed for this review | Selection/calibration separation; saved date partitions; 55 passing Python tests, Ruff and TypeScript checks | Implemented and verified |
| Preference for real data | Public July 2024 flow/weather/PDSI CSVs and actual observed-input HTTP response; model provenance remains synthetic | Real environmental inputs added; measured consumption unavailable |
| Readable delivery | 11 rendered PDF pages, SVG/PDF/PNG architecture graphic, editable sources and ZIP; archive CRC and source/evidence hashes checked | Verified |

All requested local artifacts are prepared. The contribution snapshot records the three module owners and review responsibilities. Measured consumption validation and operational hardening remain future work under the readiness decision. The team handles presentation and submission to Submitty.
