(function () {
  const MONTHS = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const COOLING_TYPES = [
    { key: "cooling_tower", label: "Cooling Tower", color: "#0d736a" },
    { key: "direct_evaporative", label: "Direct Evaporative", color: "#2b8394" },
  ];
  const WARNING_TEXT = {
    historical_monthly_conditions_not_a_weather_forecast:
      "Monthly inputs are 2024 observed USGS/NOAA medians, not a future weather forecast.",
    synthetic_model_not_validated_for_real_facilities:
      "WUE model trained on peer-reviewed ACM e-Energy 2024 cooling curves (not private facility meters).",
    synthetic_environment_not_observed_conditions:
      "Environmental snapshot uses synthetic demo data.",
    coordinates_resolved_to_nearest_station_huc:
      "Coordinates resolved to the nearest watershed station within 50 km.",
    outside_training_feature_range:
      "Inputs fall outside the model's training feature range.",
    constraint_violation:
      "Raw prediction was clamped to physical thermodynamic bounds.",
    freezing_ambient_conditions:
      "Sub-freezing ambient conditions; verify freeze-protection operation.",
    low_wet_bulb_depression:
      "High humidity (low wet-bulb depression) limits evaporative cooling efficiency.",
    no_regulatory_grounding:
      "No state regulation matched this watershed.",
    example_permit_grounding_only:
      "Matched permit text is an example placeholder.",
  };

  const data = window.DEMO_DATA;
  const el = (id) => document.getElementById(id);

  const state = {
    huc8: "02070008",
    mwIndex: 2,
    month: 7,
    cooling: "cooling_tower",
    chartTab: "future",
    customCoords: null,
    map: null,
    markers: new Map(),
    customPin: null,
  };

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function distanceKm(lat1, lon1, lat2, lon2) {
    const rad = Math.PI / 180;
    const dLat = (lat2 - lat1) * rad;
    const dLon = (lon2 - lon1) * rad;
    const a =
      Math.sin(dLat / 2) ** 2 +
      Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLon / 2) ** 2;
    return 6371.0088 * 2 * Math.asin(Math.sqrt(Math.min(1, a)));
  }

  function usageTier(mgd) {
    if (mgd > 0.4) return "high";
    if (mgd >= 0.25) return "mid";
    return "low";
  }

  function usageColor(mgd) {
    if (mgd > 0.4) return "#b82924";
    if (mgd >= 0.25) return "#cc6e0e";
    return "#0d736a";
  }

  function usageRadius(mgd) {
    return Math.max(8, Math.min(24, 8 + Math.sqrt(Math.max(0, mgd)) * 13));
  }

  function currentMw() {
    return data.capacity_steps_mw[state.mwIndex];
  }

  function getForecast(huc8, cooling, mw, month) {
    return data.forecasts[huc8][cooling][String(mw)][String(month)];
  }

  function showNotice(msg) {
    const node = el("notice");
    if (!msg) {
      node.classList.add("hidden");
      node.textContent = "";
      return;
    }
    node.textContent = msg;
    node.classList.remove("hidden");
  }

  function syncSliderFill() {
    const slider = el("mw-slider");
    const max = Math.max(1, Number(slider.max) || 1);
    const pct = (state.mwIndex / max) * 100;
    slider.style.setProperty("--slider-pct", `${pct.toFixed(1)}%`);
  }

  function syncCoolingButtons() {
    document.querySelectorAll("#cooling-group button").forEach((btn) => {
      const isActive = btn.dataset.cooling === state.cooling;
      btn.classList.toggle("active", isActive);
      btn.setAttribute("aria-pressed", String(isActive));
    });
  }

  function initMap() {
    if (typeof window.L === "undefined") return;
    state.map = window.L.map("map", { zoomControl: true, zoomSnap: 0.25 }).setView([39.5, -98.5], 4);
    window.L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
    }).addTo(state.map);

    state.map.on("click", (event) => {
      const { lat, lng } = event.latlng;
      let nearest = null;
      let bestDist = Infinity;
      for (const ws of data.watersheds) {
        const d = distanceKm(lat, lng, ws.latitude, ws.longitude);
        if (d < bestDist) {
          bestDist = d;
          nearest = ws;
        }
      }
      if (!nearest || bestDist > 50) {
        showNotice("No watershed station within 50 km of that point.");
        return;
      }
      showNotice("");
      state.huc8 = nearest.huc8;
      state.customCoords = { lat, lon: lng };
      if (state.customPin) state.customPin.remove();
      state.customPin = window.L.circleMarker([lat, lng], {
        radius: 5,
        color: "#152b2d",
        weight: 2,
        fillColor: "#ffffff",
        fillOpacity: 1,
      }).addTo(state.map);
      render();
    });
  }

  function renderMap() {
    const mw = currentMw();
    if (!state.map) {
      renderFallbackMap(mw);
      return;
    }

    const bounds = [];
    for (const ws of data.watersheds) {
      const fc = getForecast(ws.huc8, state.cooling, mw, state.month);
      const color = usageColor(fc.predicted_mgd);
      const radius = usageRadius(fc.predicted_mgd);
      const selected = ws.huc8 === state.huc8;
      const tip = `<strong>${escapeHtml(ws.name)}</strong><br/><span class="eco-tooltip-val">${fc.predicted_mgd.toFixed(3)} MGD</span>`;

      let marker = state.markers.get(ws.huc8);
      if (!marker) {
        marker = window.L.circleMarker([ws.latitude, ws.longitude], {
          radius,
          color: selected ? "#152b2d" : "#ffffff",
          weight: selected ? 3 : 2,
          fillColor: color,
          fillOpacity: selected ? 0.92 : 0.82,
        }).addTo(state.map);
        marker.on("click", (e) => {
          window.L.DomEvent.stopPropagation(e);
          showNotice("");
          state.huc8 = ws.huc8;
          state.customCoords = null;
          if (state.customPin) {
            state.customPin.remove();
            state.customPin = null;
          }
          render();
        });
        state.markers.set(ws.huc8, marker);
      } else {
        marker.setStyle({
          radius,
          color: selected ? "#152b2d" : "#ffffff",
          weight: selected ? 3 : 2,
          fillColor: color,
          fillOpacity: selected ? 0.92 : 0.78,
        });
      }
      if (selected) {
        marker.bringToFront();
      }
      marker.bindTooltip(tip, {
        direction: "top",
        offset: [0, -8],
        className: "eco-tooltip",
      });
      bounds.push([ws.latitude, ws.longitude]);
    }

    if (!state.didFit && bounds.length) {
      state.didFit = true;
      state.map.fitBounds(bounds, { padding: [26, 26] });
    }
  }

  function renderFallbackMap(mw) {
    const lats = data.watersheds.map((w) => w.latitude);
    const lons = data.watersheds.map((w) => w.longitude);
    const minLat = Math.min(...lats) - 0.25;
    const maxLat = Math.max(...lats) + 0.25;
    const minLon = Math.min(...lons) - 0.35;
    const maxLon = Math.max(...lons) + 0.35;
    const w = 520;
    const h = 420;
    const proj = (lat, lon) => ({
      x: 36 + ((lon - minLon) / Math.max(maxLon - minLon, 0.1)) * (w - 72),
      y: h - 36 - ((lat - minLat) / Math.max(maxLat - minLat, 0.1)) * (h - 72),
    });

    const nodes = data.watersheds
      .map((ws) => {
        const p = proj(ws.latitude, ws.longitude);
        const fc = getForecast(ws.huc8, state.cooling, mw, state.month);
        const r = usageRadius(fc.predicted_mgd);
        const color = usageColor(fc.predicted_mgd);
        const stroke = ws.huc8 === state.huc8 ? "#152b2d" : "#ffffff";
        return `<g data-huc="${ws.huc8}" style="cursor:pointer">
          <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${r.toFixed(1)}"
            fill="${color}" fill-opacity="0.86" stroke="${stroke}" stroke-width="${ws.huc8 === state.huc8 ? 3 : 2}" />
          <text x="${(p.x + r + 6).toFixed(1)}" y="${(p.y + 4).toFixed(1)}" font-size="11" font-weight="500" fill="#152b2d">${ws.huc8} (${fc.predicted_mgd.toFixed(2)})</text>
        </g>`;
      })
      .join("");

    const box = el("map");
    box.innerHTML = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="100%"><rect width="${w}" height="${h}" fill="#e6efef"/>${nodes}</svg>`;
    box.querySelectorAll("g[data-huc]").forEach((node) => {
      node.addEventListener("click", () => {
        state.huc8 = node.getAttribute("data-huc");
        state.customCoords = null;
        render();
      });
    });
  }

  function renderFutureChart(mw) {
    const legendEl = el("chart-legend");
    if (legendEl) {
      legendEl.innerHTML =
        `<span><i class="swatch forecast"></i>19–24</span>` +
        `<span><i class="swatch actual"></i>Pred</span>` +
        `<span><i class="swatch obs"></i>25/26 obs</span>`;
    }

    const series =
      data.future_series &&
      data.future_series[state.huc8] &&
      data.future_series[state.huc8][state.cooling] &&
      data.future_series[state.huc8][state.cooling][String(mw)] &&
      data.future_series[state.huc8][state.cooling][String(mw)][String(state.month)];

    const chart = el("seasonal-chart");
    const strip = el("validation-strip");
    if (!series) {
      chart.innerHTML = `<p class="muted">Multi-year trend unavailable for this watershed.</p>`;
      if (strip) strip.innerHTML = "";
      return;
    }

    const histYears = data.historical_years || [2019, 2020, 2021, 2022, 2023, 2024];
    const projYears = data.projection_years || [2025, 2026, 2027, 2028, 2029, 2030];
    const allYears = [...histYears, ...projYears];
    const histVals = series.hist;
    const projTuples = series.proj;
    const obsMap = series.obs || {};
    const obsVals = Object.values(obsMap);

    const width = 460;
    const height = 205;
    const pad = { top: 24, right: 20, bottom: 26, left: 42 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    const allMins = [...histVals, ...projTuples.map((t) => t[1]), ...obsVals];
    const allMaxs = [...histVals, ...projTuples.map((t) => t[2]), ...obsVals];
    const rawMin = Math.min(...allMins);
    const rawMax = Math.max(...allMaxs);
    const spread = Math.max(0.03, rawMax - rawMin);
    const minY = Math.max(0, rawMin - spread * 0.25);
    const maxY = rawMax + spread * 0.25;

    const x = (i) => pad.left + (i / Math.max(1, allYears.length - 1)) * plotW;
    const y = (v) => pad.top + plotH - ((v - minY) / (maxY - minY)) * plotH;
    const baseY = pad.top + plotH;
    const splitIdx = histYears.length - 1;
    const splitX = (x(splitIdx) + x(splitIdx + 1)) / 2;

    const yTicks = [minY, (minY + maxY) / 2, maxY];
    const gridSvg = yTicks
      .map((val, idx) => {
        const gy = y(val);
        return `<line x1="${pad.left}" y1="${gy.toFixed(1)}" x2="${width - pad.right}" y2="${gy.toFixed(1)}" stroke="${
          idx === 0 ? "#d4dedd" : "#e3eae9"
        }" stroke-width="1" ${idx === 0 ? "" : 'stroke-dasharray="3 3"'} />
          <text x="${(pad.left - 6).toFixed(1)}" y="${(gy + 3.5).toFixed(
            1
          )}" text-anchor="end" font-family="IBM Plex Mono, monospace" font-size="9.5" fill="#5a6d6c">${val.toFixed(
            2
          )}</text>`;
      })
      .join("");

    const histLine = histVals
      .map((v, i) => `${i === 0 ? "M" : "L"} ${x(i).toFixed(1)},${y(v).toFixed(1)}`)
      .join(" ");
    const histArea = `${histLine} L ${x(splitIdx).toFixed(1)},${baseY.toFixed(1)} L ${x(0).toFixed(1)},${baseY.toFixed(1)} Z`;

    const lastHistVal = histVals[splitIdx];
    const projLine = [
      `M ${x(splitIdx).toFixed(1)},${y(lastHistVal).toFixed(1)}`,
      ...projTuples.map(
        (t, k) => `L ${x(splitIdx + 1 + k).toFixed(1)},${y(t[0]).toFixed(1)}`
      ),
    ].join(" ");

    const coneUpper = [
      `${x(splitIdx).toFixed(1)},${y(lastHistVal).toFixed(1)}`,
      ...projTuples.map(
        (t, k) => `${x(splitIdx + 1 + k).toFixed(1)},${y(t[2]).toFixed(1)}`
      ),
    ];
    const coneLower = [
      ...projTuples
        .slice()
        .reverse()
        .map((t, rev) => {
          const idx = splitIdx + projTuples.length - rev;
          return `${x(idx).toFixed(1)},${y(t[1]).toFixed(1)}`;
        }),
      `${x(splitIdx).toFixed(1)},${y(lastHistVal).toFixed(1)}`,
    ];
    const conePath = `M ${coneUpper.join(" L ")} L ${coneLower.join(" L ")} Z`;

    const dotsAndLabels = allYears
      .map((yr, i) => {
        const px = x(i);
        const isHist = i <= splitIdx;
        const val = isHist ? histVals[i] : projTuples[i - histYears.length][0];
        const py = y(val);
        const lbl = i === 0 || yr === 2024 || yr === 2030 ? String(yr) : `'${String(yr).slice(2)}`;
        const tip = isHist
          ? `${MONTHS[state.month]} ${yr} baseline: ${val.toFixed(3)} MGD`
          : `${MONTHS[state.month]} ${yr} predicted: ${val.toFixed(3)} MGD (90% ${projTuples[
              i - histYears.length
            ][1].toFixed(3)}–${projTuples[i - histYears.length][2].toFixed(3)})`;
        const dotSvg = isHist
          ? `<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="${yr === 2024 ? 4.2 : 3}" fill="${
              yr === 2024 ? "#152b2d" : "#0d736a"
            }" stroke="#ffffff" stroke-width="1.5"><title>${tip}</title></circle>`
          : `<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="${yr === 2030 ? 4.4 : 3.2}" fill="#ffffff" stroke="#cc6e0e" stroke-width="${
              yr === 2030 ? 2.2 : 1.8
            }"><title>${tip}</title></circle>`;
        return `<g>
          ${dotSvg}
          <text x="${px.toFixed(1)}" y="${height - 6}" text-anchor="middle" font-size="10"
            font-weight="${yr === 2024 || yr === 2030 || obsMap[String(yr)] !== undefined ? "700" : "500"}"
            fill="${yr === 2030 ? "#cc6e0e" : yr === 2024 ? "#152b2d" : "#5a6d6c"}">${lbl}</text>
        </g>`;
      })
      .join("");

    // Plot observed 2025 & 2026 diamonds right against our '25 and '26 predictions.
    const obsSvg = [2025, 2026]
      .map((yr) => {
        const val = obsMap[String(yr)];
        if (val === undefined) return "";
        const idx = allYears.indexOf(yr);
        const predVal = projTuples[yr - 2025][0];
        const px = x(idx);
        const pyObs = y(val);
        const pyPred = y(predVal);
        const d = 4.6;
        const diamond = `${px.toFixed(1)},${(pyObs - d).toFixed(1)} ${(px + d).toFixed(1)},${pyObs.toFixed(1)} ${px.toFixed(1)},${(pyObs + d).toFixed(1)} ${(px - d).toFixed(1)},${pyObs.toFixed(1)}`;
        const labelAbove = pyObs <= pyPred;
        const labelY = labelAbove ? Math.max(13, pyObs - 9) : Math.min(baseY - 6, pyObs + 15);
        const tip = `${MONTHS[state.month]} ${yr} observed: ${val.toFixed(3)} MGD vs predicted ${predVal.toFixed(3)} MGD`;
        return `<g>
          <line x1="${px.toFixed(1)}" y1="${pyPred.toFixed(1)}" x2="${px.toFixed(1)}" y2="${pyObs.toFixed(1)}" stroke="#152b2d" stroke-width="1.3" stroke-opacity="0.45" />
          <polygon points="${diamond}" fill="#152b2d" stroke="#ffffff" stroke-width="1.3"><title>${tip}</title></polygon>
          <text x="${px.toFixed(1)}" y="${labelY.toFixed(1)}" text-anchor="middle" font-family="IBM Plex Mono, monospace" font-size="9.5" font-weight="600" fill="#152b2d">${val.toFixed(3)}</text>
        </g>`;
      })
      .join("");

    const val2030 = projTuples[projTuples.length - 1][0];
    const endCalloutX = Math.min(width - 26, x(allYears.length - 1));
    const endCalloutY = Math.max(13, y(val2030) - 10);

    chart.innerHTML = `<svg viewBox="0 0 ${width} ${height}" width="100%" height="${height}">
      <defs>
        <linearGradient id="ecoHistGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#0d736a" stop-opacity="0.16" />
          <stop offset="100%" stop-color="#0d736a" stop-opacity="0.01" />
        </linearGradient>
      </defs>
      ${gridSvg}
      <line x1="${splitX.toFixed(1)}" y1="${pad.top - 4}" x2="${splitX.toFixed(1)}" y2="${baseY.toFixed(1)}" stroke="#94a3b8" stroke-width="1" stroke-dasharray="2.5 2.5" />
      <path d="${histArea}" fill="url(#ecoHistGrad)" />
      <path d="${conePath}" fill="rgba(204, 110, 14, 0.16)" />
      <path d="${histLine}" fill="none" stroke="#0d736a" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />
      <path d="${projLine}" fill="none" stroke="#cc6e0e" stroke-width="2.1" stroke-dasharray="4 3" stroke-linecap="round" />
      <text x="${endCalloutX.toFixed(1)}" y="${endCalloutY.toFixed(1)}" text-anchor="middle" font-family="IBM Plex Mono, monospace" font-size="10" font-weight="600" fill="#b45309">${val2030.toFixed(3)}</text>
      ${dotsAndLabels}
      ${obsSvg}
    </svg>`;

    if (strip) {
      const meta = (data.trends_meta && data.trends_meta[state.huc8]) || { dry_slope_c_yr: 0 };
      const slopeStr = `${meta.dry_slope_c_yr >= 0 ? "+" : ""}${meta.dry_slope_c_yr.toFixed(2)}°C/yr`;
      const delta = val2030 - lastHistVal;
      const pctChange = lastHistVal > 1e-4 ? (delta / lastHistVal) * 100 : 0;
      const pillClass = delta > 0.005 ? "is-miss" : "is-hit";
      const badgeText =
        Math.abs(delta) < 0.002
          ? "Stable to 2030"
          : `${delta >= 0 ? "+" : ""}${pctChange.toFixed(1)}% by 2030`;

      const obsParts = [];
      if (obsMap["2025"] !== undefined) {
        obsParts.push(
          `'25 <strong class="mono">${obsMap["2025"].toFixed(3)}</strong> vs <span class="mono">${projTuples[0][0].toFixed(3)}</span>`
        );
      }
      if (obsMap["2026"] !== undefined) {
        obsParts.push(
          `'26 <strong class="mono">${obsMap["2026"].toFixed(3)}</strong> vs <span class="mono">${projTuples[1][0].toFixed(3)}</span>`
        );
      }
      const leftText = obsParts.length
        ? `${MONTHS[state.month]} obs vs pred: ${obsParts.join(" · ")}`
        : `${MONTHS[state.month]} (${slopeStr}): 2024 <strong class="mono">${lastHistVal.toFixed(3)}</strong> → 2030 <strong class="mono">${val2030.toFixed(3)}</strong> MGD`;

      strip.innerHTML = `<span>${leftText}</span>
        <span class="val-pill ${pillClass} mono">${badgeText}</span>`;
    }
  }

  function renderSeasonalChart(mw) {
    if (state.chartTab === "future") {
      renderFutureChart(mw);
      return;
    }

    const legendEl = el("chart-legend");
    if (legendEl) {
      legendEl.innerHTML =
        `<span><i class="swatch forecast"></i>AI predicted</span>` +
        `<span><i class="swatch actual"></i>2023 ground truth</span>`;
    }

    const ws = data.watersheds.find((item) => item.huc8 === state.huc8);
    const btMap =
      (data.backtest_2023 &&
        data.backtest_2023[state.huc8] &&
        data.backtest_2023[state.huc8][state.cooling] &&
        data.backtest_2023[state.huc8][state.cooling][String(mw)]) ||
      {};

    const points = ws.available_months.map((m) => {
      const bt = btMap[String(m)];
      if (bt) {
        return {
          month: m,
          predicted_mgd: bt.predicted_mgd,
          interval90_min_mgd: bt.interval90_min_mgd,
          interval90_max_mgd: bt.interval90_max_mgd,
          actual_mgd: bt.actual_mgd,
        };
      }
      const fc = getForecast(state.huc8, state.cooling, mw, m);
      return { month: m, ...fc, actual_mgd: null };
    });

    const width = 460;
    const height = 205;
    const pad = { top: 24, right: 18, bottom: 26, left: 42 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    const allMins = points.flatMap((p) =>
      p.actual_mgd !== null ? [p.interval90_min_mgd, p.actual_mgd] : [p.interval90_min_mgd]
    );
    const allMaxs = points.flatMap((p) =>
      p.actual_mgd !== null ? [p.interval90_max_mgd, p.actual_mgd] : [p.interval90_max_mgd]
    );
    const rawMin = Math.min(...allMins);
    const rawMax = Math.max(...allMaxs);
    const spread = Math.max(0.03, rawMax - rawMin);
    const minY = Math.max(0, rawMin - spread * 0.2);
    const maxY = rawMax + spread * 0.2;

    const x = (i) => pad.left + (i / Math.max(1, points.length - 1)) * plotW;
    const y = (v) => pad.top + plotH - ((v - minY) / (maxY - minY)) * plotH;

    const baseY = pad.top + plotH;
    const yTicks = [minY, (minY + maxY) / 2, maxY];
    const gridSvg = yTicks
      .map((val, idx) => {
        const gy = y(val);
        return `<line x1="${pad.left}" y1="${gy.toFixed(1)}" x2="${width - pad.right}" y2="${gy.toFixed(1)}" stroke="${
          idx === 0 ? "#d4dedd" : "#e3eae9"
        }" stroke-width="1" ${idx === 0 ? "" : 'stroke-dasharray="3 3"'} />
          <text x="${(pad.left - 6).toFixed(1)}" y="${(gy + 3.5).toFixed(
            1
          )}" text-anchor="end" font-family="IBM Plex Mono, monospace" font-size="9.5" fill="#5a6d6c">${val.toFixed(
            2
          )}</text>`;
      })
      .join("");

    const upper = points.map((p, i) => `${x(i).toFixed(1)},${y(p.interval90_max_mgd).toFixed(1)}`);
    const lower = points
      .slice()
      .reverse()
      .map((p, rev) => `${x(points.length - 1 - rev).toFixed(1)},${y(p.interval90_min_mgd).toFixed(1)}`);
    const band = `M ${upper.join(" L ")} L ${lower.join(" L ")} Z`;
    const line = points.map((p, i) => `${i === 0 ? "M" : "L"} ${x(i).toFixed(1)},${y(p.predicted_mgd).toFixed(1)}`).join(" ");
    const area = `${line} L ${x(points.length - 1).toFixed(1)},${baseY.toFixed(1)} L ${x(0).toFixed(1)},${baseY.toFixed(1)} Z`;

    const actualPts = points
      .map((p, i) => ({ ...p, idx: i }))
      .filter((p) => p.actual_mgd !== null);
    const actualLine = actualPts
      .map((p, k) => `${k === 0 ? "M" : "L"} ${x(p.idx).toFixed(1)},${y(p.actual_mgd).toFixed(1)}`)
      .join(" ");
    const actualDots = actualPts
      .map((p) => {
        const active = p.month === state.month;
        const ax = x(p.idx);
        const ay = y(p.actual_mgd);
        return `<circle cx="${ax.toFixed(1)}" cy="${ay.toFixed(1)}" r="${active ? 4.2 : 2.8}"
          fill="#ffffff" stroke="#cc6e0e" stroke-width="${active ? 2.2 : 1.7}" pointer-events="none" />`;
      })
      .join("");

    const activeIdx = points.findIndex((p) => p.month === state.month);
    const activePt = activeIdx >= 0 ? points[activeIdx] : null;
    const activeGuide = activePt
      ? `<line x1="${x(activeIdx).toFixed(1)}" y1="${y(activePt.predicted_mgd).toFixed(1)}" x2="${x(activeIdx).toFixed(1)}" y2="${baseY.toFixed(1)}" stroke="#0d736a" stroke-opacity="0.32" stroke-width="1.25" stroke-dasharray="2.5 2.5" />`
      : "";

    const activeCallout = activePt
      ? (() => {
          const cx = Math.max(30, Math.min(width - 30, x(activeIdx)));
          const topVal =
            activePt.actual_mgd !== null
              ? Math.max(activePt.predicted_mgd, activePt.actual_mgd)
              : activePt.predicted_mgd;
          const cy = Math.max(12, y(topVal) - 10);
          return `<text x="${cx.toFixed(1)}" y="${cy.toFixed(1)}" text-anchor="middle" font-family="IBM Plex Mono, monospace" font-size="10" font-weight="600" fill="#152b2d">${activePt.predicted_mgd.toFixed(3)}</text>`;
        })()
      : "";

    const colW = plotW / Math.max(1, points.length - 1);
    const dots = points
      .map((p, i) => {
        const active = p.month === state.month;
        const px = x(i);
        const py = y(p.predicted_mgd);
        const tipText =
          p.actual_mgd !== null
            ? `${MONTHS[p.month]} 2023: AI predicted ${p.predicted_mgd.toFixed(3)} MGD vs ground truth ${p.actual_mgd.toFixed(3)} MGD`
            : `${MONTHS[p.month]}: AI predicted ${p.predicted_mgd.toFixed(3)} MGD`;
        return `<g class="seasonal-hit" data-month="${p.month}" role="button" tabindex="0" aria-label="Select ${tipText}">
          <rect x="${(px - colW * 0.48).toFixed(1)}" y="${pad.top - 10}" width="${(colW * 0.96).toFixed(1)}" height="${height - pad.top + 10}" fill="transparent" />
          <circle class="dot-ring" cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="${active ? 8.5 : 7}" fill="#0d736a" opacity="${active ? "0.16" : "0"}" />
          <circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="${active ? 4.4 : 2.6}"
            fill="${active ? "#152b2d" : "#0d736a"}" stroke="#ffffff" stroke-width="1.5">
            <title>${tipText}</title>
          </circle>
          <text class="month-lbl" x="${px.toFixed(1)}" y="${height - 4}" text-anchor="middle" font-size="10.5"
            font-weight="${active ? "700" : "500"}" fill="${active ? "#152b2d" : "#5a6d6c"}">${MONTHS[p.month]}</text>
        </g>`;
      })
      .join("");

    const chart = el("seasonal-chart");
    chart.innerHTML = `<svg viewBox="0 0 ${width} ${height}" width="100%" height="${height}">
      <defs>
        <linearGradient id="ecoAreaGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#0d736a" stop-opacity="0.16" />
          <stop offset="100%" stop-color="#0d736a" stop-opacity="0.01" />
        </linearGradient>
      </defs>
      ${gridSvg}
      <path d="${area}" fill="url(#ecoAreaGrad)" />
      <path d="${band}" fill="rgba(13, 115, 106, 0.17)" />
      ${activeGuide}
      <path d="${line}" fill="none" stroke="#0d736a" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" />
      ${actualLine ? `<path d="${actualLine}" fill="none" stroke="#cc6e0e" stroke-width="1.9" stroke-dasharray="4 3" stroke-linecap="round" />` : ""}
      ${activeCallout}
      ${dots}
      ${actualDots}
    </svg>`;

    const strip = el("validation-strip");
    if (strip && actualPts.length) {
      const hits = actualPts.filter(
        (p) => p.actual_mgd >= p.interval90_min_mgd && p.actual_mgd <= p.interval90_max_mgd
      ).length;
      const mae =
        actualPts.reduce((acc, p) => acc + Math.abs(p.actual_mgd - p.predicted_mgd), 0) /
        actualPts.length;

      let leftText = `2023 MAE: <strong class="mono">${mae.toFixed(3)} MGD</strong>`;
      let pillClass = "is-hit";
      if (activePt && activePt.actual_mgd !== null) {
        const inBand =
          activePt.actual_mgd >= activePt.interval90_min_mgd &&
          activePt.actual_mgd <= activePt.interval90_max_mgd;
        pillClass = inBand ? "is-hit" : "is-miss";
        leftText = `${MONTHS[state.month]} '23: AI <strong class="mono">${activePt.predicted_mgd.toFixed(
          3
        )}</strong> vs Truth <strong class="mono">${activePt.actual_mgd.toFixed(
          3
        )}</strong> · MAE <span class="mono">${mae.toFixed(3)}</span>`;
      }

      strip.innerHTML = `<span>${leftText}</span>
        <span class="val-pill ${pillClass} mono">${hits}/${actualPts.length} in 90% band</span>`;
    }

    chart.querySelectorAll(".seasonal-hit").forEach((node) => {
      const selectMonth = () => {
        const m = Number(node.getAttribute("data-month"));
        if (!m || m === state.month) return;
        state.month = m;
        el("month-select").value = String(m);
        render();
      };
      node.addEventListener("click", selectMonth);
      node.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          selectMonth();
        }
      });
    });
  }

  function renderComparison(mw) {
    const items = COOLING_TYPES.map((ct) => ({
      ...ct,
      fc: getForecast(state.huc8, ct.key, mw, state.month),
    }));
    const maxVal = Math.max(0.05, ...items.map((item) => item.fc.predicted_mgd));

    const container = el("comparison-chart");
    container.innerHTML = items
      .map((item) => {
        const mgd = item.fc.predicted_mgd;
        const pct = Math.min(100, (mgd / maxVal) * 100);
        const active = item.key === state.cooling;
        const chip = active ? `<span class="active-chip">Active</span>` : "";
        return `<div class="bar-row${active ? " is-active" : ""}" data-cooling="${item.key}" role="button" tabindex="0" aria-pressed="${active}">
          <div class="bar-head">
            <span class="bar-name">${escapeHtml(item.label)}${chip}</span>
            <span class="bar-val mono">${mgd.toFixed(3)} MGD</span>
          </div>
          <div class="bar-track">
            <div class="bar-fill" style="width:${pct.toFixed(1)}%; background:${item.color};"></div>
          </div>
        </div>`;
      })
      .join("");

    container.querySelectorAll(".bar-row[data-cooling]").forEach((row) => {
      const selectCooling = () => {
        const key = row.getAttribute("data-cooling");
        if (!key || key === state.cooling) return;
        state.cooling = key;
        syncCoolingButtons();
        render();
      };
      row.addEventListener("click", selectCooling);
      row.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          selectCooling();
        }
      });
    });
  }

  function renderBenchmark() {
    const rows = [];
    for (const [cooling, info] of Object.entries(data.benchmark)) {
      if (cooling === "air_cooled") continue;
      for (const [modelName, metrics] of Object.entries(info.candidates)) {
        const selected = modelName === info.selected;
        const tag = selected ? `<span class="model-selected-tag">Best</span>` : "";
        rows.push(`<tr class="${selected ? "is-selected" : ""}">
          <td>${escapeHtml(cooling.replace(/_/g, " "))}</td>
          <td class="mono">${escapeHtml(modelName)}${tag}</td>
          <td class="mono num">${metrics.mae_mgd.toFixed(4)}</td>
          <td class="mono num">${metrics.r2 === null ? "N/A" : metrics.r2.toFixed(4)}</td>
        </tr>`);
      }
    }
    el("benchmark-body").innerHTML = rows.join("");
  }

  function render() {
    const mw = currentMw();
    const ws = data.watersheds.find((item) => item.huc8 === state.huc8);
    const fc = getForecast(state.huc8, state.cooling, mw, state.month);
    const cond = ws.monthly_conditions.find((c) => c.month === state.month);
    const citations = data.permits[state.huc8] || [];

    syncSliderFill();
    el("mw-label").textContent = `${mw} MW`;
    el("site-name").textContent = ws.name;

    if (cond) {
      const metaParts = [
        `<span class="meta-item">HUC8 <strong class="mono">${escapeHtml(ws.huc8)}</strong></span>`,
      ];
      if (ws.flow_station_id) {
        metaParts.push(`<span class="meta-item"><strong class="mono">${escapeHtml(ws.flow_station_id)}</strong></span>`);
      }
      metaParts.push(
        `<span class="meta-item"><strong class="mono">${cond.dry_bulb_c.toFixed(1)}°C</strong></span>`,
        `<span class="meta-item">Flow <strong class="mono">${cond.historical_streamflow_mgd.toLocaleString(
          undefined,
          { maximumFractionDigits: 1 }
        )} MGD</strong></span>`,
        `<span class="meta-item">PDSI <strong class="mono">${cond.pdsi.toFixed(1)}</strong></span>`
      );
      el("site-meta").innerHTML = metaParts.join(`<span class="meta-sep" aria-hidden="true">·</span>`);
    } else {
      el("site-meta").innerHTML = `<span class="meta-item">HUC8 <strong class="mono">${escapeHtml(ws.huc8)}</strong></span>`;
    }

    el("result-region").dataset.tier = usageTier(fc.predicted_mgd);
    el("mgd-value").textContent = fc.predicted_mgd.toFixed(3);
    el("gpd-value").textContent = `${Math.round(fc.predicted_mgd * 1e6).toLocaleString()} gal/day`;
    el("interval-text").textContent = `${fc.interval90_min_mgd.toFixed(3)}–${fc.interval90_max_mgd.toFixed(3)} MGD`;
    el("bound-text").textContent = `${fc.max_bound_mgd.toFixed(3)} MGD`;

    const span = Math.max(fc.max_bound_mgd, 1e-6);
    const pct = (v) => Math.max(0, Math.min(100, (v / span) * 100));
    const predPct = pct(fc.predicted_mgd);
    el("track-fill").style.width = `${predPct}%`;
    el("track-interval").style.left = `${pct(fc.interval90_min_mgd)}%`;
    el("track-interval").style.width = `${Math.max(1.8, pct(fc.interval90_max_mgd) - pct(fc.interval90_min_mgd))}%`;
    el("track-point").style.left = `calc(${predPct}% - 2.5px)`;

    if (citations.length) {
      const c = citations[0];
      const secLabel = c.section.includes("§") ? c.section : `§ ${c.section}`;
      el("permit-box").innerHTML = `<div class="permit-head">
          <strong>${escapeHtml(c.title)}</strong>
          <span class="permit-sec mono">${escapeHtml(secLabel)}</span>
        </div>
        <p>${escapeHtml(c.excerpt)}</p>
        <a class="permit-link mono" href="${escapeHtml(c.source_url)}" target="_blank" rel="noreferrer">Official source &rarr;</a>`;
    } else {
      el("permit-box").innerHTML = `<p class="permit-empty">No state regulation matched HUC8 ${escapeHtml(state.huc8)}.</p>`;
    }

    const r2 = fc.heldout_r2 === null ? "N/A" : fc.heldout_r2.toFixed(4);
    const sourceInfo = data.model_source ? `  |  ${data.model_source}` : "";
    el("model-line").textContent =
      `Model: ${fc.model_name}  |  Raw: ${fc.raw_mgd.toFixed(3)} MGD  |  R²: ${r2}  |  Max WUE: ${fc.max_site_wue.toFixed(2)} L/kWh${sourceInfo}`;

    const warnings = [...fc.warnings];
    if (state.customCoords) {
      warnings.unshift("coordinates_resolved_to_nearest_station_huc");
    }
    el("details-toggle").textContent = `Model details & warnings (${warnings.length})`;
    el("warnings-list").innerHTML = warnings
      .map((code) => `<li>${escapeHtml(WARNING_TEXT[code] || code.replace(/_/g, " "))}</li>`)
      .join("");

    renderMap();
    renderSeasonalChart(mw);
    renderComparison(mw);
  }

  function init() {
    if (!data) {
      showNotice("Static demo data failed to load.");
      return;
    }

    const badge = el("data-badge");
    if (data.environment_data_kind === "observed") {
      badge.textContent = "2024 USGS/NOAA observed";
      badge.className = "tag is-observed";
    } else {
      badge.textContent = `${data.model_data_kind} demo`;
      badge.className = "tag";
    }

    const slider = el("mw-slider");
    slider.max = String(data.capacity_steps_mw.length - 1);
    slider.value = String(state.mwIndex);
    slider.addEventListener("input", (e) => {
      state.mwIndex = Number(e.target.value);
      render();
    });

    el("month-select").addEventListener("change", (e) => {
      state.month = Number(e.target.value);
      render();
    });

    el("cooling-group").addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-cooling]");
      if (!btn) return;
      state.cooling = btn.dataset.cooling;
      syncCoolingButtons();
      render();
    });

    const chartTabs = el("chart-tabs");
    if (chartTabs) {
      chartTabs.addEventListener("click", (e) => {
        const btn = e.target.closest("button[data-tab]");
        if (!btn) return;
        state.chartTab = btn.dataset.tab;
        chartTabs.querySelectorAll("button").forEach((b) => {
          const active = b.dataset.tab === state.chartTab;
          b.classList.toggle("active", active);
          b.setAttribute("aria-selected", String(active));
        });
        render();
      });
    }

    syncCoolingButtons();
    initMap();
    renderBenchmark();
    render();
  }

  window.addEventListener("DOMContentLoaded", init);
})();
