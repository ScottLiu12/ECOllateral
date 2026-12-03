# ECOllateral — Assignment 4 Final Project Paper & Evidence Package

This directory contains the final Springer Nature LNCS research paper (Path A: AI Prototype/System), IEEE bibliography, publication-grade vector figures, and SHA-256-manifested empirical evidence for CSCI 4150 Assignment 4.

## Key Artifacts

- **Compiled submission PDF**: [output/pdf/ecollateral-a4-paper.pdf](../../output/pdf/ecollateral-a4-paper.pdf) (also at `docs/a4/paper.pdf`)
  - Pages 1–12: Main paper body (Abstract, GitHub Repository URL, Keywords, Sections 1–8, Acknowledgements & Generative AI Disclosure) — strictly within the 10–12 page LNCS limit.
  - Pages 13–15: Individual Contributions and IEEE-formatted References (excluded from the 10–12 page limit).
- **LaTeX source & IEEE bibliography**: `docs/a4/paper.tex`, `docs/a4/references.bib`
- **Vector PDF figures**: `docs/a4/figures/fig1_architecture.pdf`, `fig2_backtest_and_loho.pdf`, `fig3_heteroscedasticity_and_cliff.pdf`, `fig4_missingness_and_evolution.pdf`
- **Reproducible evidence**: `docs/a4/evidence/`
  - `us-hubs-benchmark-summary.json`: A4 ACM e-Energy 2024 WUE benchmark vs. median baselines, feature importances, clipping counts (55/452 DE test rows), and hot-drought slice metrics.
  - `backtest-2023-overall.json`, `backtest-2023-by-hub.csv`, `backtest-2023-by-capacity.csv`: Unseen 2023 temporal backtest across 6 U.S. hubs × 12 months × 7 capacities ($n=504$/technology).
  - `leave-one-hub-out.csv`: 6-fold Leave-One-Hub-Out spatial generalization audit.
  - `projections-2025-2026-validation.csv`: 2025–2030 trend projections checked against observed 2025 (12 mo) and 2026 (11 mo) weather/streamflow snapshots.
  - `permit-retrieval-audit.json`: Verified state water withdrawal regulation retrieval audit (6 eligible hubs + 3 out-of-jurisdiction negative probes).
  - `manifest.json`: Timestamp, Git HEAD, Python version, seed, and SHA-256 checksums for all A4 evidence files.

## Reproducing All A4 Results, Figures, and PDF

From the repository root using the project virtual environment:

```powershell
# 1. Regenerate all A4 empirical evidence (including 6-fold LOHO spatial CV)
.venv\Scripts\python -m scripts.evaluate_a4

# 2. Regenerate all four vector PDF paper figures
.venv\Scripts\python -m scripts.generate_a4_figures

# 3. Compile Springer LNCS PDF with IEEE references (requires TeX Live / pdflatex + bibtex)
Push-Location docs/a4
pdflatex -interaction=nonstopmode paper.tex
bibtex paper
pdflatex -interaction=nonstopmode paper.tex
pdflatex -interaction=nonstopmode paper.tex
Copy-Item -Force paper.pdf ..\..\output\pdf\ecollateral-a4-paper.pdf
Pop-Location
```

To rebuild the full multi-hub observed datasets, model, and static web demo bundle from scratch:

```powershell
.venv\Scripts\python -m scripts.ingest_real_hubs --year 2024
.venv\Scripts\python -m scripts.ingest_real_hubs --year 2025
.venv\Scripts\python -m scripts.ingest_real_hubs --year 2026 --end-date 2026-11-30
.venv\Scripts\python -m scripts.train_wue_model
.venv\Scripts\python -m scripts.export_demo_data
```
