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

### Slide 2 — Problem, Importance & Evolution Story (0:20–0:55, 35s | Scott)
> Why does this matter? A single 40 to 100 MW facility can evaporate 200,000 to over a million gallons of local water per day during summer peaks—yet municipal planners rarely have access to private meters or transparent screening tools. Our core course lesson was letting empirical failures drive design across three iterations:
> - In **A2**, reusing our 20% validation split for both model selection and interval calibration dropped coverage to ~88%, and a biased donor gauge collapsed spatial imputation to 60.3%.
> - In **A3**, we refactored to disjoint chronological 60/15/10/15 dates, passed 20/20 frozen behavior contracts, and saw live Potomac river data trigger extrapolation warnings while red-team probe R02 exposed 10,000 MW warning rather than refusing.
> - By **A4**, we scaled to six real U.S. hubs across 2024–2026 with verified state statutes, ACM e-Energy WUE training, and unseen temporal and spatial audits.

### Slide 3 — Hybrid System Design (0:55–1:35, 40s | Shaun)
> Here is our three-layer architecture. **Layer 1** ingests real 2024–2026 USGS streamflow, NOAA weather and PDSI drought scores, and ERA5 backfill across six hubs alongside six verified state withdrawal statutes. **Layer 2** trains per-technology tree models on a disjoint 60/15/10/15 split—RandomForest actually overtook XGBoost on real-weather cooling towers while XGBoost won direct evaporative. Every raw estimate passes through a symbolic latent-heat ceiling—retaining the raw value and emitting a warning whenever clipped—and split conformal sizes a 90% interval from the untouched calibration split. In parallel, deterministic HUC8 filtering runs *before* TF-IDF ranking so we quote statutes verbatim with zero LLM hallucination. **Layer 3** serves FastAPI, a zero-backend static web explorer, and a human oversight gate.

### Slide 4 — Semantic Choices (1:35–2:15, 40s | Troy)
> Naming a model doesn't explain semantics—meaning lives in how representations constrain interpretation:
> 1. **Dual Provenance:** We track `observed` environmental data separately from `synthetic` modeled WUE targets so users never confuse real weather inputs with private metered facility validation.
> 2. **Units & Scope:** Capacity is IT megawatts scaled by PUE to daily on-site cooling consumption in MGD—not municipal reserves. We even removed the air-cooled toggle from the web UI so 0 MGD evaporation isn't misread as zero total site water use.
> 3. **Geospatial & Aggregation Semantics:** We preserve zero-padded HUC8 strings and station flags, and uncovered a Jensen-type aggregation loss when monthly median temperatures cross the 0 °C wet-bulb freezing cliff.
> 4. **Non-Interpretive Statutes:** Excerpts quote official reporting thresholds verbatim without claiming legal compliance.

### Slide 5 — 44-Second Live Prototype Demo (2:15–3:05, 50s | Shaun — click Play on embedded video)
> Let's watch our 44-second walkthrough of the live static web explorer. We open on Northern Virginia—40 MW cooling tower in July estimates 0.422 MGD with its 90% range and physical limit. Switching to **2023 Backtest** plots our 2019–2022 model against unseen 2023 truth. Next we scale to 100 MW, switch to Direct Evaporative, select Phoenix Metro, and view the verbatim Arizona statute (`A.R.S. § 45-632`). Clicking more than 50 km from any gauge triggers an explicit refusal banner. Switching Northern Virginia to January shows the 2025–2026 winter cold-snap cliff dropping to 0 MGD, and expanding Model Details exposes dual-provenance warnings and our benchmark table.

### Slide 6 — Evaluation Results (3:05–3:45, 40s | Scott)
> Quantitatively, across 504 unseen 2023 points per technology, ECOllateral achieves **0.0091 MGD MAE** for cooling towers (96.6% coverage) and **0.0080 MGD** for direct evaporative (85.9% coverage)—over 98% better than median baselines and well under our 0.05 MGD target. Symbolic physics actively improved accuracy: raw XGBoost violated bounds on **55 of 452 (12.2%)** direct-evaporative test rows—53 negative outputs and 2 upper overshoots—and clipping reduced MAE. State statute retrieval hit **6/6 exact verbatim matches with 0 cross-jurisdiction leaks**, and all **20/20** contracts and **59/59** CI tests pass.

### Slide 7 — Failure Discovery & Error Analysis (3:45–4:25, 40s | Troy)
> Crucially, high $R^2$ (>0.998) mostly reflects linear scaling with megawatts and hides four concrete failure modes:
> 1. **Desert Climate Shift (LOHO):** Holding out Phoenix in Leave-One-Hub-Out testing collapsed direct-evaporative coverage to **66.7%** because trees cannot extrapolate outside their training climate hull.
> 2. **Capacity Heteroscedasticity:** A single additive conformal radius over-covers 10 MW sites (98.6%) and under-covers 100–150 MW sites and a 40 MW split step (63.9%).
> 3. **Sub-Freezing Economizer Cliff:** Evaluating monthly medians across $T_{wb} \approx 0^\circ\text{C}$ caused Des Moines's February 2023 spike (+0.594 MGD at 150 MW) and every 2025–2026 winter miss in Northern Virginia and Ohio.
> 4. **Biased Donors & Open R02:** Biased gauges drop spatial imputation to 60.3%, and R02 warns on 10,000 MW instead of hard-refusing.

### Slide 8 — Limitations, Social Implications & Defensible Claim (4:25–5:00, 35s | Scott)
> Socially, transparent screening tools empower towns to ask informed questions—only when limits stay explicit. Under-monitored rural basins risk underprediction, cooling consumption is not a municipal water balance, and future private utility meters require strict consent, privacy, and human oversight. Our **defensible final claim** is scoped: ECOllateral achieves sub-0.01 MGD MAE on weather-driven WUE curves within 5–200 MW and represented climates, clips physical violations, and quotes state statutes with zero leaks—while stopping clearly short of metered-facility accuracy or legal approval. Our next steps directly address every failure: metered grouped holdouts, capacity-normalized/CQR intervals, daily-before-monthly aggregation, and hard HTTP 422 domain caps. Thank you—happy to take a question!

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
