(function () {
  function usageColor(mgd) {
    if (mgd > 0.25) return "#b91c1c";
    if (mgd >= 0.12) return "#d97706";
    return "#0f766e";
  }

  function usageRadius(mgd) {
    const scaled = 10 + Math.sqrt(Math.max(mgd, 0)) * 22;
    return Math.max(10, Math.min(28, scaled));
  }

  class WatershedMap {
    constructor(containerId, callbacks) {
      this.container = document.getElementById(containerId);
      this.callbacks = callbacks;
      this.markers = new Map();
      this.customPin = null;
      this.leafletAvailable = typeof window.L !== "undefined";
      this.map = null;

      if (this.leafletAvailable) {
        this.map = window.L.map(containerId, {
          zoomControl: true,
          scrollWheelZoom: true,
        }).setView([38.9, -77.35], 8);

        window.L.tileLayer(
          "https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png",
          {
            attribution: "&copy; OpenStreetMap &copy; CARTO",
            maxZoom: 18,
          }
        ).addTo(this.map);

        this.map.on("click", (event) => {
          const { lat, lng } = event.latlng;
          this.setCustomPin(lat, lng);
          this.callbacks.onSelectCoordinates(lat, lng);
        });
      }
    }

    setCustomPin(lat, lon) {
      if (!this.map) return;
      if (this.customPin) {
        this.customPin.remove();
      }
      this.customPin = window.L.circleMarker([lat, lon], {
        radius: 6,
        color: "#16221f",
        weight: 2,
        fillColor: "#ffffff",
        fillOpacity: 1,
      })
        .bindTooltip(`Custom point (${lat.toFixed(3)}, ${lon.toFixed(3)})`)
        .addTo(this.map);
    }

    clearCustomPin() {
      if (this.customPin) {
        this.customPin.remove();
        this.customPin = null;
      }
    }

    renderWatersheds(watersheds, forecastsByHuc, selectedHuc, month) {
      if (!this.leafletAvailable || !this.map) {
        this.renderFallbackSvg(watersheds, forecastsByHuc, selectedHuc);
        return;
      }

      const bounds = [];
      for (const ws of watersheds) {
        const forecast = forecastsByHuc.get(ws.huc8);
        const mgd = forecast ? forecast.predicted_collateral_stress_mgd : 0;
        const isSelected = ws.huc8 === selectedHuc;
        const cond = ws.monthly_conditions.find((c) => c.month === month);
        const color = usageColor(mgd);
        const radius = usageRadius(mgd);

        const tooltipHtml = [
          `<strong>${ws.name}</strong>`,
          `<br/>HUC8: ${ws.huc8}`,
          forecast
            ? `<br/>Cooling use: <strong>${mgd.toFixed(3)} MGD</strong> (${Math.round(
                mgd * 1_000_000
              ).toLocaleString()} gal/day)`
            : "",
          cond
            ? `<br/>Streamflow: ${cond.historical_streamflow_mgd.toFixed(1)} MGD | PDSI: ${cond.pdsi.toFixed(1)}`
            : "",
        ].join("");

        let marker = this.markers.get(ws.huc8);
        if (!marker) {
          marker = window.L.circleMarker([ws.latitude, ws.longitude], {
            radius,
            color: isSelected ? "#16221f" : color,
            weight: isSelected ? 3 : 1.5,
            fillColor: color,
            fillOpacity: 0.72,
          }).addTo(this.map);

          marker.on("click", (event) => {
            window.L.DomEvent.stopPropagation(event);
            this.clearCustomPin();
            this.callbacks.onSelectWatershed(ws.huc8);
          });
          this.markers.set(ws.huc8, marker);
        } else {
          marker.setStyle({
            radius,
            color: isSelected ? "#16221f" : color,
            weight: isSelected ? 3 : 1.5,
            fillColor: color,
            fillOpacity: isSelected ? 0.88 : 0.68,
          });
        }
        marker.bindTooltip(tooltipHtml, { direction: "top", offset: [0, -6] });
        bounds.push([ws.latitude, ws.longitude]);
      }

      if (!this.didFit && bounds.length > 0) {
        this.didFit = true;
        if (bounds.length === 1) {
          this.map.setView(bounds[0], 10);
        } else {
          this.map.fitBounds(bounds, { padding: [38, 38] });
        }
      }
    }

    renderFallbackSvg(watersheds, forecastsByHuc, selectedHuc) {
      if (!watersheds.length) return;
      const lats = watersheds.map((w) => w.latitude);
      const lons = watersheds.map((w) => w.longitude);
      const minLat = Math.min(...lats) - 0.25;
      const maxLat = Math.max(...lats) + 0.25;
      const minLon = Math.min(...lons) - 0.35;
      const maxLon = Math.max(...lons) + 0.35;

      const width = 560;
      const height = 390;
      const project = (lat, lon) => ({
        x: 40 + ((lon - minLon) / Math.max(maxLon - minLon, 0.1)) * (width - 80),
        y: height - 40 - ((lat - minLat) / Math.max(maxLat - minLat, 0.1)) * (height - 80),
      });

      const circles = watersheds
        .map((ws) => {
          const p = project(ws.latitude, ws.longitude);
          const fc = forecastsByHuc.get(ws.huc8);
          const mgd = fc ? fc.predicted_collateral_stress_mgd : 0;
          const color = usageColor(mgd);
          const r = usageRadius(mgd);
          const stroke = ws.huc8 === selectedHuc ? "#16221f" : "#ffffff";
          return `
            <g class="fallback-station" data-huc="${ws.huc8}" style="cursor:pointer">
              <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${r.toFixed(1)}"
                fill="${color}" fill-opacity="0.78" stroke="${stroke}" stroke-width="${
                  ws.huc8 === selectedHuc ? 3 : 1.5
                }" />
              <text x="${(p.x + r + 5).toFixed(1)}" y="${(p.y + 4).toFixed(1)}"
                font-size="11" fill="#16221f">${ws.huc8} (${mgd.toFixed(2)} MGD)</text>
            </g>`;
        })
        .join("");

      this.container.innerHTML = `<svg viewBox="0 0 ${width} ${height}" width="100%" height="100%">
        <rect width="${width}" height="${height}" fill="#e8efee" />
        ${circles}
      </svg>`;

      this.container.querySelectorAll(".fallback-station").forEach((el) => {
        el.addEventListener("click", () => {
          this.callbacks.onSelectWatershed(el.getAttribute("data-huc"));
        });
      });
    }
  }

  window.WatershedMap = WatershedMap;
})();
