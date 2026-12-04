# ECOllateral — 5-Minute Final Presentation Script & 1-Minute Q&A Guide

CSCI 4150 | Fall 2026 | Shaun, Troy, Scott Liu  
**Total Talk Time:** 5:00 (including embedded 44-second demo video on Slide 5) + 1:00 Q&A

**Public Links (accessible from any account, no login required):**
- **GitHub Repository:** https://github.com/ScottLiu12/ECOllateral
- **Interactive Static Web Demo:** https://raw.githack.com/ScottLiu12/ECOllateral/main/src/web/index.html
- **Demo Video (44s MP4, also embedded in Slide 5):** https://github.com/ScottLiu12/ECOllateral/blob/main/docs/a4/demo/ecollateral-demo.mp4

---

## Timed 5-Minute Script

### Slide 1 — Title & Hook (0:00–0:20, 20s | Shaun)
> Hi everyone—we are Shaun, Troy, and Scott presenting **ECOllateral**. As hyperscale and AI data centers expand across the U.S., towns and utilities are asking a concrete question: *how much local water will new cooling infrastructure evaporate, and what rules apply?* Over the next five minutes we'll share how our system evolved from real failures into a physics-bounded, conformal, and geographically grounded screening prototype.

### Slide 2 — One 100 MW Data Center Can Evaporate ~1M gal/day (0:20–0:55, 35s | Scott)
> Look at that number: **0.93 MGD**—925,000 gallons evaporated every single day for a 100 MW Phoenix direct-evaporative site in July. Municipal planners rarely see private facility water meters, yet unconstrained ML can emit physically impossible numbers and LLM summaries risk fabricating legal caps. Our core course lesson was letting empirical failures drive design across three iterations:
> - In **A2**, reusing our validation split for both model selection and conformal calibration dropped coverage to ~88%, and a biased donor gauge collapsed spatial imputation to 60.3%.
> - In **A3**, we enforced disjoint chronological 60/15/10/15 dates and 20/20 behavior contracts; live Potomac river data triggered extrapolation warnings, and red-team probe R02 exposed 10,000 MW warning rather than hard-refusing.
> - By **A4**, we scaled to six real U.S. hubs across 2024–2026 with verified state statutes, 2019–2022 ACM e-Energy WUE training, and unseen temporal and spatial audits.

### Slide 3 — Tree Regression + Latent-Heat Physics + Pre-Filtered Statutes, Never an LLM (0:55–1:35, 40s | Shaun)
> Our pipeline runs in four explicit stages. **01 Ingest** pulls real 2024–2026 USGS streamflow, NOAA weather and PDSI drought scores, ERA5 backfill, and six verified state withdrawal statutes. **02 Estimate** trains per-technology tree models on a disjoint 60/15/10/15 split—RandomForest won cooling towers while XGBoost won direct evaporative—and sizes 90% conformal intervals on the untouched 10% calibration split. **03 Constrain** enforces a latent-heat physical ceiling `[0, W_max]`, always preserving `raw_mgd` and logging `constraint_violation` when clipped. **04 Ground** runs deterministic HUC8 and 50 km filtering *before* TF-IDF ranking so we quote statutes verbatim with zero LLM hallucination—delivered through strict FastAPI schemas, an offline Leaflet web app, and a human oversight gate.

### Slide 4 — Four Semantic Guardrails (1:35–2:15, 40s | Troy)
> Naming an algorithm doesn't explain semantics—meaning lives in how representations prevent misinterpretation:
> 1. **Dual provenance:** We separate `observed` environmental data from `synthetic` modeled WUE targets so nobody mistakes real weather inputs for private metered validation.
> 2. **Units & UI scope:** `facility_mw` is IT power scaled by PUE 1.2 to daily on-site cooling MGD—not municipal reserves. We even removed the air-cooled toggle from the web UI so 0 MGD evaporation isn't misread as zero total water use.
> 3. **Monthly medians:** Preserving zero-padded HUC8 IDs and monthly median scenarios uncovered a nonlinear aggregation loss when median temperatures cross the 0 °C wet-bulb freezing cliff.
> 4. **Verbatim statutes:** Deterministic HUC8 masking quotes official statutory text and URLs verbatim; empty results emit `no_regulatory_grounding` rather than implying legal approval.

### Slide 5 — 44-Second Live Prototype Demo (2:15–3:05, 50s | Shaun — click Play on embedded video)
> Let's watch our 44-second walkthrough of the live static web explorer. We open on Northern Virginia—40 MW cooling tower in July estimates 0.422 MGD with its 90% range and physical limit. Switching to **2023 Backtest** plots our 2019–2022 model against unseen 2023 truth. Next we scale to 100 MW, switch to Direct Evaporative, select Phoenix Metro, and view the verbatim Arizona statute (`A.R.S. § 45-632`). Clicking more than 50 km from any gauge triggers an explicit refusal banner. Switching Northern Virginia to January shows the 2025–2026 winter cold-snap cliff dropping to 0 MGD, and expanding Model Details exposes dual-provenance warnings and our benchmark table.

### Slide 6 — Sub-0.01 MGD 2023 MAE & Active Physics Clipping (3:05–3:45, 40s | Scott)
> On our unseen 2023 temporal backtest across 504 points per technology, pooled MAE is **0.0091 MGD** for cooling towers (96.6% coverage) and **0.0080 MGD** for direct evaporative (85.9% coverage)—over 98% better than median baselines and well under our 0.05 MGD target. Three proof points show the hybrid design earning its keep: symbolic bounds caught **55 of 452 (12.2%)** raw XGBoost violations on 2022 test rows (53 negative, 2 ceiling overshoots) and lowered MAE from 0.0093 to 0.0090 MGD; deterministic HUC8 filtering matched **6/6 verbatim statutes with 0 leaks**; and all **20/20** frozen contracts and **59/59** CI tests pass. Notice Des Moines's 0.026 MGD spike on the left—which leads directly to our failure analysis.

### Slide 7 — High R² (0.999) Hides Three Boundary Failures (3:45–4:25, 40s | Troy)
> Global $R^2$ above 0.998 mostly reflects linear scaling with megawatts—it hides real boundary failures. Look at the rust bars in our Leave-One-Hub-Out chart on the left: holding out Phoenix collapses direct-evaporative 90% coverage to **66.7%** (MAE 0.020 MGD) because trees cannot extrapolate to an unseen desert climate, while holding out Des Moines drops cooling towers to **81.0%** and Dallas direct-evap to **86.9%**. Three other verified failures matter just as much:
> 1. **Heteroscedastic capacity scaling:** MAE grows 4.9× from 10 to 150 MW, so one constant conformal radius over-covers 10 MW (98.6%) and under-covers 100–150 MW and 40 MW DE (63.9%).
> 2. **Sub-freezing economizer cliff:** Evaluating monthly medians across $T_{wb} \approx 0^\circ\text{C}$ caused Des Moines's February 2023 spike (+0.594 MGD at 150 MW) and every 2025–2026 winter miss in Northern Virginia and Ohio.
> 3. **Biased donors & open probe R02:** A biased gauge drops spatial filling to 60.3%, streamflow/PDSI carry <0.3% WUE importance, and R02 still warns on 10,000 MW instead of hard-refusing.

### Slide 8 — Limitations, Social Implications & Defensible Final Claim (4:25–5:00, 35s | Scott)
> Socially, transparent screening tools empower towns to ask informed questions—only when limits stay explicit. Under-monitored rural basins and tiny hot-drought slices risk hidden underprediction, on-site cooling MGD excludes municipal supply and competing users, and any future private utility meters require consent, de-identification, and mandatory human review. Our **defensible final claim** is scoped: ECOllateral achieves MAE < 0.01 MGD on held-out 2022–2023 weather-driven WUE curves (5–200 MW), clips physical violations (55/452 DE rows), and quotes verified state statutes with 0 leaks—while stopping clearly short of metered site accuracy, unseen desert/freezing coverage, municipal water adequacy, or legal compliance. Our four next steps directly fix every failure we found. Thank you—happy to take your question!

---

## 1-Minute Q&A Rapid-Fire Prep

- **Q: Why didn't you use an LLM to summarize the state water permits?**  
  *A:* Water withdrawal statutes contain numeric thresholds and legal exemptions where hallucination or jurisdiction blending causes real harm. Deterministic HUC8 pre-filtering + verbatim TF-IDF quoting gave 6/6 exact matches, 0 cross-jurisdiction leaks, and zero hallucination risk.
- **Q: Why is `model_data_kind` still `"synthetic"` if you trained on the ACM e-Energy 2024 dataset?**  
  *A:* The ACM e-Energy dataset pairs real city weather with physics-modeled WUE curves, not private utility-metered facility water bills. Keeping `"synthetic"` separate from `"observed"` USGS/NOAA inputs prevents epistemic overclaiming.
- **Q: How would you fix the 66.7% Phoenix LOHO drop and heteroscedastic coverage?**  
  *A:* Predict dimensionless WUE (L/kWh) directly and scale intervals multiplicatively by IT MW—or use Conformalized Quantile Regression (CQR)—and add an explicit out-of-envelope climate/capacity refusal check.
- **Q: Why did streamflow and PDSI have <0.3% feature importance?**  
  *A:* Published WUE curves depend on weather and IT load, not river drought curtailment policies. Capturing real drought-driven operational curtailment requires independently metered facility logs paired with drought periods.
