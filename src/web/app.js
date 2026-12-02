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
    return Math.max(9, Math.min(25, 9 + Math.sqrt(Math.max(0, mgd)) * 20));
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
    window.L.tileLayer("https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png", {
      attribution: "&copy; OpenStreetMap &copy; CARTO",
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
        showNotice("No representative station within 50 km of that point.");
        return;
      }
      showNotice("");
      state.huc8 = nearest.huc8;
      state.customCoords = { lat, lon: lng, dist: bestDist };
      el("watershed-select").value = nearest.huc8;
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
      const cond = ws.monthly_conditions.find((c) => c.month === state.month);
      const color = usageColor(fc.predicted_mgd);
      const radius = usageRadius(fc.predicted_mgd);
      const selected = ws.huc8 === state.huc8;
      const tip = `<strong>${escapeHtml(ws.name)}</strong><br/>HUC8 ${ws.huc8}<br/>${fc.predicted_mgd.toFixed(
        3
      )} MGD (${Math.round(fc.predicted_mgd * 1e6).toLocaleString()} gal/day)` +
        (cond ? `<br/>Streamflow ${cond.historical_streamflow_mgd.toFixed(1)} MGD | PDSI ${cond.pdsi.toFixed(1)}` : "");

      let marker = state.markers.get(ws.huc8);
      if (!marker) {
        marker = window.L.circleMarker([ws.latitude, ws.longitude], {
          radius,
          color: selected ? "#18201e" : color,
          weight: selected ? 3 : 1.5,
          fillColor: color,
          fillOpacity: 0.76,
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
          el("watershed-select").value = ws.huc8;
          render();
        });
        state.markers.set(ws.huc8, marker);
      } else {
        marker.setStyle({
          radius,
          color: selected ? "#18201e" : color,
          weight: selected ? 3 : 1.5,
          fillColor: color,
          fillOpacity: selected ? 0.9 : 0.7,
        });
      }
      marker.bindTooltip(tip, { direction: "top", offset: [0, -6] });
      bounds.push([ws.latitude, ws.longitude]);
    }

    if (!state.didFit && bounds.length) {
      state.didFit = true;
      state.map.fitBounds(bounds, { padding: [32, 32] });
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
    const h = 340;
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
            fill="${color}" fill-opacity="0.8" stroke="${stroke}" stroke-width="${ws.huc8 === state.huc8 ? 3 : 1.5}" />
          <text x="${(p.x + r + 5).toFixed(1)}" y="${(p.y + 4).toFixed(1)}" font-size="11" fill="#18201e">${ws.huc8} (${fc.predicted_mgd.toFixed(2)})</text>
        </g>`;
      })
      .join("");

    const box = el("map");
    box.innerHTML = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="100%"><rect width="${w}" height="${h}" fill="#eef3f2"/>${nodes}</svg>`;
    box.querySelectorAll("g[data-huc]").forEach((node) => {
      node.addEventListener("click", () => {
        state.huc8 = node.getAttribute("data-huc");
        state.customCoords = null;
        el("watershed-select").value = state.huc8;
        render();
      });
    });
  }

  function renderSeasonalChart(mw) {
    const ws = data.watersheds.find((item) => item.huc8 === state.huc8);
    const months = ws.available_months;
    const points = months.map((m) => ({
      month: m,
      ...getForecast(state.huc8, state.cooling, mw, m),
    }));

    el("seasonal-meta").textContent = `HUC8 ${state.huc8} · ${mw} MW`;

    const width = 520;
    const height = 200;
    const pad = { top: 18, right: 16, bottom: 26, left: 42 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;
    const maxY =
      Math.max(0.05, ...points.map((p) => Math.max(p.predicted_mgd, p.interval90_max_mgd, p.max_bound_mgd * 0.65))) *
      1.15;

    const x = (i) => pad.left + (i / Math.max(1, points.length - 1)) * plotW;
    const y = (v) => pad.top + plotH - (Math.max(0, v) / maxY) * plotH;

    const grid = [0, 0.5, 1]
      .map((t) => {
        const val = maxY * t;
        const yy = y(val).toFixed(1);
        return `<line x1="${pad.left}" y1="${yy}" x2="${width - pad.right}" y2="${yy}" stroke="#ecefed" />
          <text x="${pad.left - 6}" y="${(Number(yy) + 3).toFixed(1)}" text-anchor="end" font-size="10" fill="#5d6a66">${val.toFixed(2)}</text>`;
      })
      .join("");

    const upper = points.map((p, i) => `${x(i).toFixed(1)},${y(p.interval90_max_mgd).toFixed(1)}`);
    const lower = points
      .slice()
      .reverse()
      .map((p, rev) => `${x(points.length - 1 - rev).toFixed(1)},${y(p.interval90_min_mgd).toFixed(1)}`);
    const band = `M ${upper.join(" L ")} L ${lower.join(" L ")} Z`;
    const line = points.map((p, i) => `${i === 0 ? "M" : "L"} ${x(i).toFixed(1)},${y(p.predicted_mgd).toFixed(1)}`).join(" ");

    const cap = points[0].max_bound_mgd;
    const capSvg =
      cap > 0 && cap <= maxY
        ? `<line x1="${pad.left}" y1="${y(cap).toFixed(1)}" x2="${width - pad.right}" y2="${y(cap).toFixed(
            1
          )}" stroke="#d97706" stroke-dasharray="4 4" />
           <text x="${width - pad.right}" y="${(y(cap) - 4).toFixed(1)}" text-anchor="end" font-size="9.5" fill="#b45309">Max ${cap.toFixed(2)} MGD</text>`
        : "";

    const dots = points
      .map((p, i) => {
        const active = p.month === state.month;
        return `<g>
          <circle cx="${x(i).toFixed(1)}" cy="${y(p.predicted_mgd).toFixed(1)}" r="${active ? 5 : 3}"
            fill="${active ? "#18201e" : "#0f766e"}" stroke="#fff" stroke-width="1.4">
            <title>${MONTHS[p.month]}: ${p.predicted_mgd.toFixed(3)} MGD (90% CI ${p.interval90_min_mgd.toFixed(
          3
        )}–${p.interval90_max_mgd.toFixed(3)})</title>
          </circle>
          <text x="${x(i).toFixed(1)}" y="${height - 8}" text-anchor="middle" font-size="9.5"
            font-weight="${active ? "700" : "400"}" fill="${active ? "#18201e" : "#5d6a66"}">${MONTHS[p.month]}</text>
        </g>`;
      })
      .join("");

    el("seasonal-chart").innerHTML = `<svg viewBox="0 0 ${width} ${height}" width="100%" height="200">
      ${grid}${capSvg}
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
    const towerMgd = items[0].fc.predicted_mgd;

    el("comparison-chart").innerHTML = items
      .map((item) => {
        const mgd = item.fc.predicted_mgd;
        const pct = Math.min(100, (mgd / maxVal) * 100);
        const delta =
          towerMgd > 1e-6 && item.key !== "cooling_tower"
            ? ` (${Math.round(((mgd - towerMgd) / towerMgd) * 100)}%)`
            : "";
        return `<div class="bar-row">
          <div class="bar-head">
            <span>${item.label}${item.key === state.cooling ? " *" : ""}</span>
            <span class="mono">${mgd.toFixed(3)} MGD${delta}</span>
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
          <td class="mono">${metrics.rmse_mgd.toFixed(4)}</td>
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
    el("model-tag").textContent = fc.model_name;
    el("mgd-value").textContent = `${fc.predicted_mgd.toFixed(3)} MGD`;
    el("gpd-value").textContent = `${Math.round(fc.predicted_mgd * 1e6).toLocaleString()} gal/day`;
    el("interval-text").textContent = `${fc.interval90_min_mgd.toFixed(3)}–${fc.interval90_max_mgd.toFixed(3)} MGD`;
    el("bound-text").textContent = `${fc.max_bound_mgd.toFixed(3)} MGD`;

    const span = Math.max(fc.max_bound_mgd, 1e-6);
    const pct = (v) => Math.max(0, Math.min(100, (v / span) * 100));
    el("track-interval").style.left = `${pct(fc.interval90_min_mgd)}%`;
    el("track-interval").style.width = `${Math.max(1.5, pct(fc.interval90_max_mgd) - pct(fc.interval90_min_mgd))}%`;
    el("track-point").style.left = `calc(${pct(fc.predicted_mgd)}% - 2px)`;

    el("fact-raw").textContent = `${fc.raw_mgd.toFixed(3)} MGD`;
    el("fact-r2").textContent = fc.heldout_r2 === null ? "N/A" : fc.heldout_r2.toFixed(4);
    el("fact-wue").textContent = `${fc.max_site_wue.toFixed(2)} L/kWh`;
    el("fact-load").textContent = `${Math.round(fc.thermal_load_kwh_day / 1000)} MWh/d`;

    const gpd = Math.round(fc.predicted_mgd * 1e6).toLocaleString();
    if (citations.length) {
      const first = citations[0];
      el("risk-summary").textContent =
        `Estimated cooling water use: ${gpd} gal/day (${fc.predicted_mgd.toFixed(4)} MGD). ` +
        `Matched ${first.title} (${first.section}).`;
      el("citations").innerHTML = citations
        .map(
          (c) => `<div class="citation">
            <strong>${escapeHtml(c.title)} — Section ${escapeHtml(c.section)}</strong>
            <p>${escapeHtml(c.excerpt)}</p>
            <a href="${escapeHtml(c.source_url)}" target="_blank" rel="noreferrer">${escapeHtml(c.source_url)}</a>
          </div>`
        )
        .join("");
    } else {
      el("risk-summary").textContent =
        `Estimated cooling water use: ${gpd} gal/day (${fc.predicted_mgd.toFixed(4)} MGD). ` +
        `No local permit passage matched HUC8 ${state.huc8}.`;
      el("citations").innerHTML = "";
    }

    const warnings = [...fc.warnings];
    if (state.customCoords) {
      warnings.unshift("coordinates_resolved_to_nearest_station_huc");
    }
    el("warnings-toggle").textContent = `Warnings & assumptions (${warnings.length})`;
    el("warnings-list").innerHTML = warnings
      .map((code) => `<li>${escapeHtml(WARNING_TEXT[code] || code.replace(/_/g, " "))}</li>`)
      .join("");

    const prefix = state.customCoords
      ? `Point (${state.customCoords.lat.toFixed(2)}, ${state.customCoords.lon.toFixed(2)}) -> ${ws.name}`
      : `${ws.name} (HUC8 ${ws.huc8})`;
    el("map-caption").textContent = cond
      ? `${prefix} | ${cond.dry_bulb_c.toFixed(1)}°C | Flow ${cond.historical_streamflow_mgd.toFixed(1)} MGD | PDSI ${cond.pdsi.toFixed(1)}`
      : prefix;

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
    const select = el("watershed-select");
    for (const ws of data.watersheds) {
      const opt = document.createElement("option");
      opt.value = ws.huc8;
      opt.textContent = `${ws.huc8} — ${ws.name}`;
      select.appendChild(opt);
    }
    select.value = state.huc8;

    select.addEventListener("change", (e) => {
      state.huc8 = e.target.value;
      state.customCoords = null;
      if (state.customPin) {
        state.customPin.remove();
        state.customPin = null;
      }
      showNotice("");
      render();
    });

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
