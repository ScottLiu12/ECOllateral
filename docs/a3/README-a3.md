# A3 submission package

Prepared November 29, 2026 for the supplied A3 assignment. The assignment lists December 1; exact Submitty time requires the course posting.

## Deliverables

- output/pdf/ecollateral-a3-review.pdf: dossier, semantic map, risks/boundaries, red-team log, system card, and team responsibility snapshot in one PDF.
- docs/a3/dossier.md: editable review with evaluation results, failure analysis, readiness decision and evidence index.
- docs/a3/semantic-system-map.svg: current architecture, representations, sources and oversight.
- docs/a3/risk-boundaries.md, red-team-log.md, system-card.md, team-contributions.md: submission parts C-F.
- docs/evaluation/friday-plan.md and cases.csv: frozen plan and 20-case test specification.
- scripts/evaluate_a3.py, docs/a3/results.csv and evidence/: executable evaluation artifact and retained outputs.
- docs/a3/completion-audit.md: requirement-by-requirement evidence and team review handoff.

The PDF and a ZIP are generated with scripts/build_a3.py. Paths above are relative to repository root. The contribution snapshot assigns implementation/integration to Shaun, environmental data/grounding to Troy, and evaluation/readiness documentation to Scott, with AI assistance disclosed. Local automated adversarial probes provide the current red-team evidence; cross-team feedback will follow the December 1 session.

Build the PDF/ZIP using a Python environment with the project's materials dependencies (ReportLab and pypdfium2): python scripts/build_a3.py. The ZIP includes the PDF, editable sources, frozen plan/cases, code, tests, and evidence. Rendered page previews are intermediates under tmp/pdfs/a3-review and are not included. evidence/verification.txt records the final 55-test, lint, formatting, and TypeScript checks.

## Reproduce

From the repository root using the project virtual environment:

    .venv/Scripts/python -m src.cli ingest --huc8 02070008 --flow-station USGS-01646500 --noaa-station 72403093738 --climate-division 4401 --start 2024-07-01 --end 2024-07-31 --output data/processed/a3-observed --raw-output data/raw/a3
    .venv/Scripts/python -m scripts.evaluate_a3
    .venv/Scripts/python -m pytest
    .venv/Scripts/python -m ruff check src tests scripts
    .venv/Scripts/python -m ruff format --check src tests scripts
    npm run typecheck

The observed branch runs when data/processed/a3-observed/environment.csv exists. For offline reconstruction, copy evidence/environment.csv there before the harness run; preserved public-data CSVs document the original download. Without this input the harness runs synthetic evaluation only. The harness does not claim to retrain on real labels.

To run the API locally with observed environmental inputs after evaluation, copy data/processed/a3-demo/model.joblib to data/processed/a3-observed/model.joblib, set ECOLLATERAL_DATA_DIR to the absolute a3-observed directory, and start uvicorn src.api.app:app. Use HUC 02070008, month 7. The model remains synthetic and no permit corpus is configured; preserve those warnings and the course-demo restriction.

## Evidence provenance

Public flow: https://api.waterdata.usgs.gov/ogcapi/v1/collections/daily/items ; station metadata: https://api.waterdata.usgs.gov/ogcapi/v1/collections/monitoring-locations/items . Query: selected USGS station, parameter 00060, daily mean 00003, July 2024. Flow converted using 0.64631688969744 MGD/cfs; quality flags preserved.

Public weather: https://www.ncei.noaa.gov/access/services/data/v1 ; dataset global-summary-of-the-day, station 72403093738, July 2024, TEMP/DEWP/PRCP in standard units. Temperatures converted to C; wet-bulb estimated from temperature/dew point. PDSI: https://www.ncei.noaa.gov/monitoring-content/data/us/climdiv/monthly/current/ ; selected filename retained in the PDSI CSV, division 4401, July 2024. Public-data download succeeded November 29, 2026. Network sandbox DNS failed on the first attempt; the authorized public-data retry succeeded. No mocked response was substituted.

Preserved CSVs are normalized ingestion outputs, not byte-for-byte HTTP payloads. manifest.json records source-code hashes; evidence-sha256.json records hashes of retained evidence. Source URLs, IDs, observation period, and NOAA revision filename support future retrieval, though upstream revisions may differ.

Readiness is restricted to a supervised course demonstration. Environmental observations are real; consumption training targets remain synthetic and measured accuracy remains unverified.
