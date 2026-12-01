(function () {
  const MONTH_SHORT = [
    "",
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
  ];

  const COOLING_META = [
    { key: "cooling_tower", label: "Cooling Tower", color: "#0f6e6e" },
    { key: "direct_evaporative", label: "Direct Evaporative", color: "#2b8a8a" },
    { key: "air_cooled", label: "Air Cooled", color: "#64748b" },
  ];

  function renderSeasonalChart(container, data, activeMonth) {
    const points = data.months || [];
    if (!points.length) {
      container.innerHTML = `<p class="panel-note">No monthly snapshots available.</p>`;
      return;
    }

    const width = 560;
    const height = 230;
    const pad = { top: 20, right: 20, bottom: 32, left: 48 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    const maxVal = Math.max(
      0.05,
      ...points.map((p) => Math.max(p.predicted_mgd, p.interval90_max_mgd, p.max_bound_mgd * 0.65))
    );
    const yMax = maxVal * 1.15;

    const xPos = (idx) =>
      points.length === 1
        ? pad.left + plotW / 2
        : pad.left + (idx / (points.length - 1)) * plotW;
    const yPos = (val) => pad.top + plotH - (Math.max(0, val) / yMax) * plotH;

    const gridTicks = [0, 0.25, 0.5, 0.75, 1].map((t) => yMax * t);
    const gridSvg = gridTicks
      .map((val) => {
        const y = yPos(val).toFixed(1);
        return `
          <line x1="${pad.left}" y1="${y}" x2="${width - pad.right}" y2="${y}" stroke="#e6ecea" />
          <text x="${pad.left - 8}" y="${(Number(y) + 4).toFixed(1)}" text-anchor="end" font-size="10" fill="#53635e">${val.toFixed(
            2
          )}</text>`;
      })
      .join("");

    const upper = points.map((p, i) => `${xPos(i).toFixed(1)},${yPos(p.interval90_max_mgd).toFixed(1)}`);
    const lower = points
      .slice()
      .reverse()
      .map((p, revIdx) => {
        const i = points.length - 1 - revIdx;
        return `${xPos(i).toFixed(1)},${yPos(p.interval90_min_mgd).toFixed(1)}`;
      });
    const bandPath = `M ${upper.join(" L ")} L ${lower.join(" L ")} Z`;

    const predLine = points
      .map((p, i) => `${i === 0 ? "M" : "L"} ${xPos(i).toFixed(1)},${yPos(p.predicted_mgd).toFixed(1)}`)
      .join(" ");

    const boundCap = points[0].max_bound_mgd;
    const boundY = yPos(Math.min(boundCap, yMax));
    const boundSvg =
      boundCap > 0 && boundCap <= yMax
        ? `<line x1="${pad.left}" y1="${boundY.toFixed(1)}" x2="${width - pad.right}" y2="${boundY.toFixed(
            1
          )}" stroke="#d97706" stroke-dasharray="4 4" stroke-width="1.5" />
           <text x="${width - pad.right}" y="${(boundY - 5).toFixed(
             1
           )}" text-anchor="end" font-size="10" fill="#9a5204">Physical max (${boundCap.toFixed(2)} MGD)</text>`
        : "";

    const dotsSvg = points
      .map((p, i) => {
        const cx = xPos(i).toFixed(1);
        const cy = yPos(p.predicted_mgd).toFixed(1);
        const isActive = p.month === activeMonth;
        const tip = `${MONTH_SHORT[p.month]}: ${p.predicted_mgd.toFixed(3)} MGD (90% CI ${p.interval90_min_mgd.toFixed(
          3
        )}–${p.interval90_max_mgd.toFixed(3)}) | Dry bulb ${p.dry_bulb_c.toFixed(
          1
        )}°C | Streamflow ${p.historical_streamflow_mgd.toFixed(1)} MGD | PDSI ${p.pdsi.toFixed(1)}`;
        return `
          <g>
            <circle cx="${cx}" cy="${cy}" r="${isActive ? 5.5 : 3.5}"
              fill="${isActive ? "#16221f" : "#0f6e6e"}" stroke="#ffffff" stroke-width="1.5">
              <title>${tip}</title>
            </circle>
            <text x="${cx}" y="${height - 10}" text-anchor="middle" font-size="10"
              font-weight="${isActive ? "700" : "400"}" fill="${isActive ? "#16221f" : "#53635e"}">
              ${MONTH_SHORT[p.month]}
            </text>
          </g>`;
      })
      .join("");

    container.innerHTML = `
      <svg viewBox="0 0 ${width} ${height}" width="100%" height="230" role="img" aria-label="Seasonal cooling consumption chart">
        ${gridSvg}
        ${boundSvg}
        <path d="${bandPath}" fill="rgba(15, 110, 110, 0.16)" />
        <path d="${predLine}" fill="none" stroke="#0f6e6e" stroke-width="2.2" />
        ${dotsSvg}
      </svg>`;
  }

  function renderComparisonChart(container, comparisons, activeCooling) {
    const maxVal = Math.max(
      0.05,
      ...comparisons.map((c) => Math.max(c.forecast.predicted_collateral_stress_mgd, c.forecast.prediction_interval90.max_mgd))
    );
    const tower = comparisons.find((c) => c.key === "cooling_tower");
    const towerMgd = tower ? tower.forecast.predicted_collateral_stress_mgd : 0;

    const rows = comparisons
      .map((item) => {
        const mgd = item.forecast.predicted_collateral_stress_mgd;
        const pct = Math.min(100, (mgd / maxVal) * 100);
        const isActive = item.key === activeCooling;
        const delta =
          towerMgd > 1e-6 && item.key !== "cooling_tower"
            ? ` (${Math.round(((mgd - towerMgd) / towerMgd) * 100)}% vs tower)`
            : "";

        return `
          <div style="margin-bottom:14px; padding:10px 12px; border-radius:8px; border:1px solid ${
            isActive ? "#0f6e6e" : "#dce2df"
          }; background:${isActive ? "#f4fbfa" : "#ffffff"};">
            <div style="display:flex; justify-content:space-between; align-items:baseline; margin-bottom:6px; gap:8px;">
              <strong style="font-size:0.86rem;">${item.label}${isActive ? " (Selected)" : ""}</strong>
              <span class="mono" style="font-size:0.84rem;">${mgd.toFixed(3)} MGD${delta}</span>
            </div>
            <div style="height:10px; background:#e9efed; border-radius:999px; overflow:hidden; margin-bottom:5px;">
              <div style="height:100%; width:${pct.toFixed(1)}%; background:${item.color}; border-radius:999px;"></div>
            </div>
            <div class="mono" style="font-size:0.74rem; color:#53635e; display:flex; justify-content:space-between;">
              <span>${Math.round(mgd * 1_000_000).toLocaleString()} gal/day</span>
              <span>Max bound: ${item.forecast.thermodynamic_bounds.max_mgd.toFixed(3)} MGD</span>
            </div>
          </div>`;
      })
      .join("");

    container.innerHTML = rows;
  }

  async function refresh(state, apiJson) {
    const seasonalEl = document.getElementById("seasonal-chart");
    const comparisonEl = document.getElementById("comparison-chart");
    const captionEl = document.getElementById("seasonal-caption");

    const seasonal = await apiJson("/forecast/seasonal", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        huc8: state.selectedHuc,
        facility_mw: state.facilityMw,
        cooling_type: state.coolingType,
      }),
    });

    captionEl.textContent = `HUC8 ${state.selectedHuc} · ${state.facilityMw} MW`;
    renderSeasonalChart(seasonalEl, seasonal, state.month);

    const comparisons = await Promise.all(
      COOLING_META.map(async (meta) => {
        const forecast = await apiJson("/forecast", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            huc8: state.selectedHuc,
            facility_mw: state.facilityMw,
            cooling_type: meta.key,
            seasonal_target: state.month,
          }),
        });
        return { ...meta, forecast };
      })
    );

    renderComparisonChart(comparisonEl, comparisons, state.coolingType);
  }

  window.EcoCharts = { refresh };
})();
