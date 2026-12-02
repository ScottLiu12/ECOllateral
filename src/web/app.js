(function () {
  const MONTHS = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const COOLING_TYPES = [
    { key: "cooling_tower", label: "Cooling Tower", color: "#0f766e" },
    { key: "direct_evaporative", label: "Direct Evaporative", color: "#2b8a8a" },
    { key: "air_cooled", label: "Air Cooled", color: "#64748b" },
  ];
  const WARNING_TEXT = {
    historical_monthly_conditions_not_a_weather_forecast:
      "Monthly conditions use historical medians, not a weather forecast.",
    synthetic_model_not_validated_for_real_facilities:
      "Model trained on synthetic labels; not validated for real facility permitting.",
    synthetic_environment_not_observed_conditions:
      "Environmental snapshot uses synthetic demo data.",
    coordinates_resolved_to_nearest_station_huc:
      "Coordinates resolved to the nearest watershed station within 50 km.",
    outside_training_feature_range:
      "Inputs fall outside the model's training feature range.",
    clamped_to_thermodynamic_bounds:
      "Raw prediction was clamped to physical thermodynamic bounds.",
    no_regulatory_grounding:
      "No local permit excerpt matched this watershed.",
    example_permit_grounding_only:
      "Matched permit text is an example placeholder, not an official permit.",
  };

  const data = window.DEMO_DATA;
  const el = (id) => document.getElementById(id);

  const state = {
    huc8: "02070008",
    mwIndex: 2,
    month: 7,
    cooling: "cooling_tower",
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

  function usageColor(mgd) {
    if (mgd > 0.25) return "#b91c1c";
    if (mgd >= 0.12) return "#d97706";
    return "#0f766e";
  }

  function usageRadius(mgd) {
    return Math.max(9, Math.min(24, 9 + Math.sqrt(Math.max(0, mgd)) * 19));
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

  function initMap() {
    if (typeof window.L === "undefined") return;
    state.map = window.L.map("map").setView([38.9, -77.4], 8);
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
        color: "#18201e",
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
      const tip = `<strong>${escapeHtml(ws.name)}</strong><br/>${fc.predicted_mgd.toFixed(3)} MGD`;

      let marker = state.markers.get(ws.huc8);
      if (!marker) {
        marker = window.L.circleMarker([ws.latitude, ws.longitude], {
          radius,
          color: selected ? "#18201e" : color,
          weight: selected ? 3 : 1.5,
          fillColor: color,
          fillOpacity: 0.78,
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
          color: selected ? "#18201e" : color,
          weight: selected ? 3 : 1.5,
          fillColor: color,
          fillOpacity: selected ? 0.92 : 0.72,
        });
      }
      marker.bindTooltip(tip, { direction: "top", offset: [0, -6] });
      bounds.push([ws.latitude, ws.longitude]);
    }

    if (!state.didFit && bounds.length) {
      state.didFit = true;
      state.map.fitBounds(bounds, { padding: [36, 36] });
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
        const stroke = ws.huc8 === state.huc8 ? "#18201e" : "#ffffff";
        return `<g data-huc="${ws.huc8}" style="cursor:pointer">
          <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${r.toFixed(1)}"
            fill="${color}" fill-opacity="0.82" stroke="${stroke}" stroke-width="${ws.huc8 === state.huc8 ? 3 : 1.5}" />
          <text x="${(p.x + r + 5).toFixed(1)}" y="${(p.y + 4).toFixed(1)}" font-size="11" fill="#18201e">${ws.huc8} (${fc.predicted_mgd.toFixed(2)})</text>
        </g>`;
      })
      .join("");

    const box = el("map");
    box.innerHTML = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="100%"><rect width="${w}" height="${h}" fill="#e9efee"/>${nodes}</svg>`;
    box.querySelectorAll("g[data-huc]").forEach((node) => {
      node.addEventListener("click", () => {
        state.huc8 = node.getAttribute("data-huc");
        state.customCoords = null;
        render();
      });
    });
  }

  function renderSeasonalChart(mw) {
    const ws = data.watersheds.find((item) => item.huc8 === state.huc8);
    const points = ws.available_months.map((m) => ({
      month: m,
      ...getForecast(state.huc8, state.cooling, mw, m),
    }));

    const vals = points.map((p) => p.predicted_mgd);
    const lo = Math.min(...vals);
    const hi = Math.max(...vals);
    el("seasonal-range").textContent = `${lo.toFixed(3)}–${hi.toFixed(3)} MGD`;

    const width = 420;
    const height = 108;
    const pad = { top: 10, right: 12, bottom: 20, left: 12 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    const minY = Math.max(0, Math.min(...points.map((p) => p.interval90_min_mgd)) * 0.9);
    const maxY = Math.max(minY + 0.02, Math.max(...points.map((p) => p.interval90_max_mgd)) * 1.08);

    const x = (i) => pad.left + (i / Math.max(1, points.length - 1)) * plotW;
    const y = (v) => pad.top + plotH - ((v - minY) / (maxY - minY)) * plotH;

    const upper = points.map((p, i) => `${x(i).toFixed(1)},${y(p.interval90_max_mgd).toFixed(1)}`);
    const lower = points
      .slice()
      .reverse()
      .map((p, rev) => `${x(points.length - 1 - rev).toFixed(1)},${y(p.interval90_min_mgd).toFixed(1)}`);
    const band = `M ${upper.join(" L ")} L ${lower.join(" L ")} Z`;
    const line = points.map((p, i) => `${i === 0 ? "M" : "L"} ${x(i).toFixed(1)},${y(p.predicted_mgd).toFixed(1)}`).join(" ");

    const dots = points
      .map((p, i) => {
        const active = p.month === state.month;
        return `<g>
          <circle cx="${x(i).toFixed(1)}" cy="${y(p.predicted_mgd).toFixed(1)}" r="${active ? 4.5 : 2.5}"
            fill="${active ? "#18201e" : "#0f766e"}" stroke="#fff" stroke-width="1.2">
            <title>${MONTHS[p.month]}: ${p.predicted_mgd.toFixed(3)} MGD</title>
          </circle>
          <text x="${x(i).toFixed(1)}" y="${height - 4}" text-anchor="middle" font-size="9"
            font-weight="${active ? "700" : "400"}" fill="${active ? "#18201e" : "#5d6a66"}">${MONTHS[p.month]}</text>
        </g>`;
      })
      .join("");

    el("seasonal-chart").innerHTML = `<svg viewBox="0 0 ${width} ${height}" width="100%" height="108">
      <path d="${band}" fill="rgba(15, 118, 110, 0.16)" />
      <path d="${line}" fill="none" stroke="#0f766e" stroke-width="2" />
      ${dots}
    </svg>`;
  }

  function renderComparison(mw) {
    const items = COOLING_TYPES.map((ct) => ({
      ...ct,
      fc: getForecast(state.huc8, ct.key, mw, state.month),
    }));
    const maxVal = Math.max(0.05, ...items.map((item) => item.fc.predicted_mgd));

    el("comparison-chart").innerHTML = items
      .map((item) => {
        const mgd = item.fc.predicted_mgd;
        const pct = Math.min(100, (mgd / maxVal) * 100);
        return `<div class="bar-row">
          <div class="bar-head">
            <span>${item.label}${item.key === state.cooling ? " (active)" : ""}</span>
            <span class="mono">${mgd.toFixed(3)} MGD</span>
          </div>
          <div class="bar-track">
            <div class="bar-fill" style="width:${pct.toFixed(1)}%; background:${item.color};"></div>
          </div>
        </div>`;
      })
      .join("");
  }

  function renderBenchmark() {
    const rows = [];
    for (const [cooling, info] of Object.entries(data.benchmark)) {
      for (const [modelName, metrics] of Object.entries(info.candidates)) {
        const selected = modelName === info.selected ? " *" : "";
        rows.push(`<tr>
          <td>${escapeHtml(cooling.replace(/_/g, " "))}</td>
          <td class="mono">${escapeHtml(modelName)}${selected}</td>
          <td class="mono">${metrics.mae_mgd.toFixed(4)}</td>
          <td class="mono">${metrics.r2 === null ? "N/A" : metrics.r2.toFixed(4)}</td>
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

    el("mw-label").textContent = `${mw} MW`;
    el("site-name").textContent = ws.name;
    el("site-meta").textContent = cond
      ? `HUC8 ${ws.huc8} · ${cond.dry_bulb_c.toFixed(1)}°C · Flow ${cond.historical_streamflow_mgd.toFixed(1)} MGD · PDSI ${cond.pdsi.toFixed(1)}`
      : `HUC8 ${ws.huc8}`;

    el("mgd-value").textContent = `${fc.predicted_mgd.toFixed(3)} MGD`;
    el("gpd-value").textContent = `${Math.round(fc.predicted_mgd * 1e6).toLocaleString()} gal/day`;
    el("interval-text").textContent = `${fc.interval90_min_mgd.toFixed(3)}–${fc.interval90_max_mgd.toFixed(3)} MGD`;
    el("bound-text").textContent = `${fc.max_bound_mgd.toFixed(3)} MGD`;

    const span = Math.max(fc.max_bound_mgd, 1e-6);
    const pct = (v) => Math.max(0, Math.min(100, (v / span) * 100));
    el("track-interval").style.left = `${pct(fc.interval90_min_mgd)}%`;
    el("track-interval").style.width = `${Math.max(1.5, pct(fc.interval90_max_mgd) - pct(fc.interval90_min_mgd))}%`;
    el("track-point").style.left = `calc(${pct(fc.predicted_mgd)}% - 2px)`;

    if (citations.length) {
      const c = citations[0];
      el("permit-box").innerHTML = `<strong>${escapeHtml(c.title)} (${escapeHtml(c.section)})</strong>
        <p>${escapeHtml(c.excerpt)}</p>`;
    } else {
      el("permit-box").innerHTML = `<p>No local permit excerpt matched HUC8 ${escapeHtml(state.huc8)}.</p>`;
    }

    const r2 = fc.heldout_r2 === null ? "N/A" : fc.heldout_r2.toFixed(4);
    el("model-line").textContent =
      `Model: ${fc.model_name} | Raw: ${fc.raw_mgd.toFixed(3)} MGD | R²: ${r2} | Max WUE: ${fc.max_site_wue.toFixed(2)} L/kWh`;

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

    el("data-badge").textContent = `${data.model_data_kind} demo`;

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
      document.querySelectorAll("#cooling-group button").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.cooling = btn.dataset.cooling;
      render();
    });

    initMap();
    renderBenchmark();
    render();
  }

  window.addEventListener("DOMContentLoaded", init);
})();
