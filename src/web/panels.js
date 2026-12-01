(function () {
  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function safeUrl(url) {
    try {
      const parsed = new URL(url);
      return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed.href : "#";
    } catch {
      return "#";
    }
  }

  function renderCitations(forecast) {
    const summaryEl = document.getElementById("risk-summary");
    const countEl = document.getElementById("citation-count");
    const listEl = document.getElementById("citations-list");

    summaryEl.textContent = forecast.regulatory_risk_summary;
    const citations = forecast.citations || [];
    countEl.textContent = `${citations.length} ${citations.length === 1 ? "citation" : "citations"}`;
    countEl.className = citations.length ? "badge badge-ok" : "badge badge-warn";

    if (!citations.length) {
      listEl.innerHTML = `
        <div class="citation-card">
          <p class="citation-excerpt">
            No local permit passage matched HUC8 <span class="mono">${escapeHtml(
              forecast.huc8
            )}</span>. Index permit sections with <span class="mono">python -m src.cli index-permits</span> to ground forecasts for this watershed.
          </p>
        </div>`;
      return;
    }

    listEl.innerHTML = citations
      .map((item) => {
        const badgeClass = item.is_example ? "badge-warn" : "badge-ok";
        const badgeLabel = item.is_example ? "Example permit" : "Indexed permit";
        return `
          <article class="citation-card">
            <div class="citation-meta">
              <strong>${escapeHtml(item.title)} — Section ${escapeHtml(item.section)}</strong>
              <span class="badge ${badgeClass}">${badgeLabel}</span>
            </div>
            <p class="citation-excerpt">${escapeHtml(item.excerpt)}</p>
            <a class="citation-link mono" href="${escapeHtml(
              safeUrl(item.source_url)
            )}" target="_blank" rel="noreferrer">${escapeHtml(item.source_url)}</a>
          </article>`;
      })
      .join("");
  }

  async function loadBenchmark(apiJson) {
    const kindEl = document.getElementById("benchmark-kind");
    const bodyEl = document.getElementById("benchmark-body");
    const payload = await apiJson("/benchmark");
    const kind = payload.model_data_kind || "synthetic";
    kindEl.textContent = `${kind} labels`;
    kindEl.className = kind === "observed" ? "badge badge-ok" : "badge badge-warn";

    const rows = [];
    for (const [cooling, info] of Object.entries(payload.benchmark || {})) {
      const selected = info.selected;
      for (const [modelName, metrics] of Object.entries(info.candidates || {})) {
        const test = metrics.test_bounded || metrics.test_raw || {};
        const isWinner = modelName === selected;
        const r2 = test.r2 === null || test.r2 === undefined ? "N/A" : Number(test.r2).toFixed(4);
        rows.push(`
          <tr>
            <td>${escapeHtml(cooling.replace(/_/g, " "))}</td>
            <td class="mono">${escapeHtml(modelName)}</td>
            <td class="mono">${Number(test.mae_mgd ?? 0).toFixed(4)}</td>
            <td class="mono">${Number(test.rmse_mgd ?? 0).toFixed(4)}</td>
            <td class="mono">${r2}</td>
            <td>${
              isWinner
                ? '<span class="badge badge-ok">Selected</span>'
                : '<span class="badge badge-neutral">Candidate</span>'
            }</td>
          </tr>`);
      }
    }

    bodyEl.innerHTML = rows.join("");
  }

  window.EcoPanels = { renderCitations, loadBenchmark };
})();
