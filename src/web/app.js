(function () {
  const WARNING_LABELS = {
    historical_monthly_conditions_not_a_weather_forecast:
      "Monthly conditions reflect historical medians, not a weather forecast.",
    synthetic_model_not_validated_for_real_facilities:
      "Model was trained on synthetic labels; not validated for real facility permitting.",
    synthetic_environment_not_observed_conditions:
      "Environmental snapshot is synthetic demo data, not live station observations.",
    coordinates_resolved_to_nearest_station_huc:
      "Coordinates were resolved to the nearest watershed station within 50 km.",
    outside_training_feature_range:
      "Input conditions fall outside the model's training range (extrapolation).",
    clamped_to_thermodynamic_bounds:
      "Raw ML prediction exceeded physical limits and was clamped to thermodynamic bounds.",
    no_regulatory_grounding:
      "No local permit excerpt matched this watershed; verify site permits independently.",
    example_permit_grounding_only:
      "Matched permit text is an example placeholder, not an official municipal permit.",
  };

  const state = {
    watersheds: [],
    selectedHuc: null,
    customCoords: null,
    facilityMw: 40,
    coolingType: "cooling_tower",
    month: 7,
    forecastsByHuc: new Map(),
    activeForecast: null,
    map: null,
  };

  const el = (id) => document.getElementById(id);

  async function apiJson(url, options) {
    const response = await fetch(url, options);
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      const detail =
        typeof body.detail === "string"
          ? body.detail
          : Array.isArray(body.detail)
          ? body.detail.map((d) => d.msg).join("; ")
          : `Request failed (${response.status})`;
      throw new Error(detail);
    }
    return body;
  }

  function showError(message) {
    const banner = el("error-banner");
    if (!message) {
      banner.classList.add("hidden");
      banner.textContent = "";
      return;
    }
    banner.textContent = message;
    banner.classList.remove("hidden");
  }

  function updateStatusBadge(health) {
    const badge = el("status-badge");
    if (health.status === "ready") {
      const kind = health.model_data_kind || "synthetic";
      badge.textContent = `Ready (${kind} model)`;
      badge.className = kind === "observed" ? "badge badge-ok" : "badge badge-warn";
    } else {
      badge.textContent = "Unconfigured";
      badge.className = "badge badge-warn";
    }
  }

  function populateWatershedSelect() {
    const select = el("watershed-select");
    select.innerHTML = "";
    for (const ws of state.watersheds) {
      const opt = document.createElement("option");
      opt.value = ws.huc8;
      opt.textContent = `${ws.huc8} — ${ws.name}`;
      select.appendChild(opt);
    }
    if (state.selectedHuc) {
      select.value = state.selectedHuc;
    }
  }

  function updateReadouts(forecast) {
    const ws = state.watersheds.find((w) => w.huc8 === forecast.huc8);
    const coordEl = el("coord-readout");
    if (state.customCoords) {
      coordEl.textContent = `Custom (${state.customCoords.lat.toFixed(3)}, ${state.customCoords.lon.toFixed(
        3
      )}) -> HUC8 ${forecast.huc8}`;
    } else if (ws) {
      coordEl.textContent = `Selected: ${ws.name} (HUC8 ${ws.huc8})`;
    }

    const cond = ws?.monthly_conditions.find((c) => c.month === state.month);
    el("env-readout").textContent = cond
      ? `Dry bulb: ${cond.dry_bulb_c.toFixed(1)}°C | Streamflow: ${cond.historical_streamflow_mgd.toFixed(
          1
        )} MGD | PDSI: ${cond.pdsi.toFixed(1)}`
      : "No monthly environmental summary";
  }

  function renderForecastOutputs(forecast) {
    const mgd = forecast.predicted_collateral_stress_mgd;
    const raw = forecast.raw_prediction_mgd;
    const iv = forecast.prediction_interval90;
    const bounds = forecast.thermodynamic_bounds;

    el("kpi-mgd").textContent = `${mgd.toFixed(3)} MGD`;
    el("kpi-gpd").textContent = `${Math.round(mgd * 1_000_000).toLocaleString()} gal / day`;
    el("kpi-interval").textContent = `${iv.min_mgd.toFixed(3)} – ${iv.max_mgd.toFixed(3)}`;
    el("kpi-raw").textContent = `${raw.toFixed(3)} MGD`;
    const clamped = Math.abs(mgd - raw) > 1e-6;
    el("kpi-clamp-note").textContent = clamped
      ? "Clamped to thermodynamic ceiling/floor"
      : "Within physical limits";
    el("kpi-model").textContent = forecast.model_name;
    el("kpi-r2").textContent =
      forecast.heldout_r2 === null
        ? "Held-out R²: N/A (constant target)"
        : `Held-out R²: ${forecast.heldout_r2.toFixed(4)}`;

    const prov = el("provenance-badges");
    prov.innerHTML = [
      `<span class="badge ${
        forecast.model_data_kind === "observed" ? "badge-ok" : "badge-warn"
      }">Model: ${forecast.model_data_kind}</span>`,
      `<span class="badge ${
        forecast.environment_data_kind === "observed" ? "badge-ok" : "badge-warn"
      }">Env: ${forecast.environment_data_kind}</span>`,
    ].join("");

    el("bounds-range").textContent = `${bounds.min_mgd.toFixed(3)} – ${bounds.max_mgd.toFixed(
      3
    )} MGD`;
    const span = Math.max(bounds.max_mgd - bounds.min_mgd, 1e-6);
    const pct = (v) => Math.max(0, Math.min(100, ((v - bounds.min_mgd) / span) * 100));
    const ivLeft = pct(iv.min_mgd);
    const ivRight = pct(iv.max_mgd);
    const markerLeft = pct(mgd);

    const ivBar = el("bounds-interval");
    ivBar.style.left = `${ivLeft}%`;
    ivBar.style.width = `${Math.max(1.5, ivRight - ivLeft)}%`;
    el("bounds-marker").style.left = `calc(${markerLeft}% - 2px)`;

    el("assumptions-grid").innerHTML = [
      ["Thermal Load", `${(bounds.thermal_load_kwh_day / 1000).toFixed(0)} MWh/day`],
      ["Max Site WUE", `${bounds.max_site_wue_l_per_it_kwh.toFixed(2)} L/IT kWh`],
      ["Max L / Thermal kWh", bounds.max_liters_per_thermal_kwh.toFixed(2)],
      ["PUE", bounds.pue.toFixed(2)],
      ["Utilization", `${Math.round(bounds.utilization * 100)}%`],
      ["Max Evap. Fraction", `${Math.round(bounds.evaporative_fraction_max * 100)}%`],
    ]
      .map(
        ([label, val]) =>
          `<div class="assumption-cell"><span>${label}</span><strong class="mono">${val}</strong></div>`
      )
      .join("");

    el("source-period").textContent = `Period: ${forecast.source_period_start} to ${forecast.source_period_end}`;

    const warningsList = el("warnings-list");
    if (!forecast.warnings.length) {
      warningsList.innerHTML = `<li class="info-note">No active warnings for this request.</li>`;
    } else {
      warningsList.innerHTML = forecast.warnings
        .map((code) => {
          const text = WARNING_LABELS[code] || code.replace(/_/g, " ");
          return `<li><strong>${code}:</strong> ${text}</li>`;
        })
        .join("");
    }

    updateReadouts(forecast);
    if (window.EcoPanels && typeof window.EcoPanels.renderCitations === "function") {
      window.EcoPanels.renderCitations(forecast);
    }
  }

  async function refreshAll() {
    if (!state.watersheds.length || !state.selectedHuc) return;
    showError("");

    const month = state.month;
    const baseReq = {
      facility_mw: state.facilityMw,
      cooling_type: state.coolingType,
      seasonal_target: month,
    };

    try {
      const results = await Promise.all(
        state.watersheds.map(async (ws) => {
          if (!ws.available_months.includes(month)) {
            return [ws.huc8, null];
          }
          const res = await apiJson("/forecast", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ...baseReq, huc8: ws.huc8 }),
          });
          return [ws.huc8, res];
        })
      );

      state.forecastsByHuc = new Map(results.filter(([, res]) => res !== null));

      let active = null;
      if (state.customCoords) {
        active = await apiJson("/forecast", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            ...baseReq,
            latitude: state.customCoords.lat,
            longitude: state.customCoords.lon,
          }),
        });
        state.selectedHuc = active.huc8;
        el("watershed-select").value = active.huc8;
      } else {
        active = state.forecastsByHuc.get(state.selectedHuc);
      }

      if (!active) {
        throw new Error(`No environmental snapshot for HUC8 ${state.selectedHuc} in month ${month}.`);
      }

      state.activeForecast = active;
      renderForecastOutputs(active);
      state.map.renderWatersheds(state.watersheds, state.forecastsByHuc, state.selectedHuc, month);

      if (window.EcoCharts && typeof window.EcoCharts.refresh === "function") {
        await window.EcoCharts.refresh(state, apiJson);
      }
    } catch (error) {
      showError(error.message || "Unable to compute forecast.");
    }
  }

  function bindControls() {
    el("watershed-select").addEventListener("change", (e) => {
      state.selectedHuc = e.target.value;
      state.customCoords = null;
      state.map.clearCustomPin();
      refreshAll();
    });

    const syncMw = (val) => {
      const parsed = Math.max(0, Math.min(10000, Number(val) || 0));
      state.facilityMw = parsed;
      el("mw-display").textContent = `${parsed} MW`;
      el("mw-number").value = String(parsed);
      el("mw-range").value = String(Math.min(200, parsed));
    };

    el("mw-range").addEventListener("input", (e) => {
      syncMw(e.target.value);
      refreshAll();
    });

    el("mw-number").addEventListener("change", (e) => {
      syncMw(e.target.value);
      refreshAll();
    });

    el("month-select").addEventListener("change", (e) => {
      state.month = Number(e.target.value);
      refreshAll();
    });

    el("cooling-group").addEventListener("click", (e) => {
      const btn = e.target.closest(".seg-btn");
      if (!btn) return;
      document.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.coolingType = btn.dataset.cooling;
      refreshAll();
    });
  }

  async function init() {
    bindControls();
    state.map = new window.WatershedMap("map", {
      onSelectWatershed: (huc8) => {
        state.selectedHuc = huc8;
        state.customCoords = null;
        el("watershed-select").value = huc8;
        refreshAll();
      },
      onSelectCoordinates: (lat, lon) => {
        state.customCoords = { lat, lon };
        refreshAll();
      },
    });

    try {
      const health = await apiJson("/health");
      updateStatusBadge(health);
      if (health.status !== "ready") {
        showError("API artifacts are not loaded. Run `python -m src.cli demo` and set ECOLLATERAL_DATA_DIR.");
        return;
      }

      state.watersheds = await apiJson("/watersheds");
      if (!state.watersheds.length) {
        showError("No watershed snapshots found in environment.csv.");
        return;
      }

      const preferred = state.watersheds.find((w) => w.huc8 === "02070008") || state.watersheds[0];
      state.selectedHuc = preferred.huc8;
      if (!preferred.available_months.includes(state.month)) {
        state.month = preferred.available_months[0];
        el("month-select").value = String(state.month);
      }

      populateWatershedSelect();
      await refreshAll();

      if (window.EcoPanels && typeof window.EcoPanels.loadBenchmark === "function") {
        await window.EcoPanels.loadBenchmark(apiJson);
      }
    } catch (error) {
      showError(error.message || "Failed to initialize ECOllateral interface.");
    }
  }

  window.addEventListener("DOMContentLoaded", init);
})();
