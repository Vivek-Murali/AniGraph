"""Self-contained 2-page interactive HTML dashboard builder (standalone + artifact modes)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from scraper.models import AnimeSnapshot

DashboardMode = Literal["standalone", "artifact"]


def _safe_json_for_script(data: dict) -> str:
    """Serialize JSON safely for embedding inside an HTML <script type='application/json'> tag."""
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return (
        text.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


_STANDALONE_TOKENS_CSS = """
:root {
  --background: #0d1117;
  --content: #11161f;
  --card: #161c27;
  --card-border: #252e3f;
  --border: #2c374c;
  --foreground: #e6ecf5;
  --muted-foreground: #94a3b8;
  --placeholder: #64748b;
  --code-foreground: #93c5fd;
  --primary: #3b82f6;
  --primary-foreground: #f8fafc;
  --secondary: #1e2736;
  --secondary-foreground: #e2e8f0;
  --accent: #1d283a;
  --link: #60a5fa;
  --success: #22c55e;
  --warning: #f59e0b;
  --error: #ef4444;
  --chart-1: #3b82f6;
  --chart-2: #f97316;
  --chart-3: #10b981;
  --chart-4: #a855f7;
  --chart-5: #eab308;
  --chart-6: #ec4899;
}
html[data-theme="light"] {
  --background: #f4f6fa;
  --content: #ffffff;
  --card: #ffffff;
  --card-border: #e2e8f0;
  --border: #cbd5e1;
  --foreground: #0f172a;
  --muted-foreground: #475569;
  --placeholder: #94a3b8;
  --code-foreground: #1d4ed8;
  --primary: #2563eb;
  --primary-foreground: #ffffff;
  --secondary: #f1f5f9;
  --secondary-foreground: #0f172a;
  --accent: #e8eef7;
  --link: #2563eb;
  --success: #16a34a;
  --warning: #d97706;
  --error: #dc2626;
  --chart-1: #2563eb;
  --chart-2: #ea580c;
  --chart-3: #059669;
  --chart-4: #7c3aed;
  --chart-5: #ca8a04;
  --chart-6: #db2777;
}
"""

_CORE_STYLES_CSS = """
*, *::before, *::after { box-sizing: border-box; }
html, body {
  margin: 0;
  padding: 0;
  background: var(--background);
  color: var(--foreground);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, Helvetica, Arial, sans-serif;
  font-size: 14px;
  line-height: 1.5;
  -webkit-font-smoothing: antialiased;
}
a { color: var(--link); text-decoration: none; }
a:hover { text-decoration: underline; }
button, input, select { font: inherit; color: inherit; }
button:focus-visible, input:focus-visible, select:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}
.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-variant-numeric: tabular-nums;
}
.shell {
  max-width: 1320px;
  margin: 0 auto;
  padding: 16px 20px 44px;
}
.topbar {
  position: sticky;
  top: 0;
  z-index: 30;
  background: var(--background);
  border-bottom: 1px solid var(--border);
  margin: -16px -20px 20px;
  padding: 12px 20px;
}
.topbar-inner {
  max-width: 1320px;
  margin: 0 auto;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}
.brand-mark {
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: var(--primary);
  color: var(--primary-foreground);
  display: grid;
  place-items: center;
  font-weight: 800;
  font-size: 15px;
  flex-shrink: 0;
  letter-spacing: -0.04em;
}
.brand-title {
  font-size: 16px;
  font-weight: 700;
  letter-spacing: -0.02em;
  margin: 0;
  line-height: 1.2;
}
.brand-sub {
  font-size: 12px;
  color: var(--muted-foreground);
  margin: 0;
}
.page-nav {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px;
  background: var(--card);
  border: 1px solid var(--card-border);
  border-radius: 10px;
  overflow-x: auto;
  max-width: 100%;
}
.nav-tab {
  border: 0;
  background: transparent;
  color: var(--muted-foreground);
  font-size: 12px;
  font-weight: 600;
  padding: 7px 12px;
  border-radius: 7px;
  cursor: pointer;
  white-space: nowrap;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  transition: background 140ms ease, color 140ms ease;
}
.nav-tab:hover { color: var(--foreground); background: var(--accent); }
.nav-tab.active {
  background: var(--primary);
  color: var(--primary-foreground);
}
.nav-kbd {
  font-size: 12px;
  opacity: 0.78;
  padding: 0 5px;
  border-radius: 4px;
  border: 1px solid currentColor;
}
.topbar-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid var(--card-border);
  background: var(--card);
  color: var(--foreground);
  white-space: nowrap;
}
.dot {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  display: inline-block;
  flex-shrink: 0;
}
.theme-btn {
  border: 1px solid var(--card-border);
  background: var(--card);
  color: var(--foreground);
  padding: 5px 10px;
  border-radius: 8px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}
.theme-btn:hover { background: var(--accent); }
.page-section { display: none; }
.page-section.active { display: block; animation: fadeIn 180ms ease; }
@keyframes fadeIn { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: translateY(0); } }
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}
.card {
  background: var(--card);
  border: 1px solid var(--card-border);
  border-radius: 12px;
  padding: 16px;
  min-width: 0;
}
.kpi-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--muted-foreground);
  margin: 0 0 6px;
}
.kpi-value {
  font-size: 26px;
  font-weight: 700;
  letter-spacing: -0.03em;
  margin: 0 0 4px;
  line-height: 1.15;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.kpi-value.sm-title { font-size: 18px; line-height: 1.25; white-space: normal; }
.kpi-sub {
  font-size: 12px;
  color: var(--muted-foreground);
  margin: 0;
}
.card-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 14px;
}
.card-title {
  font-size: 15px;
  font-weight: 700;
  letter-spacing: -0.015em;
  margin: 0;
}
.card-desc {
  font-size: 12px;
  color: var(--muted-foreground);
  margin: 2px 0 0;
}
.seg-group {
  display: inline-flex;
  border: 1px solid var(--border);
  border-radius: 8px;
  overflow: hidden;
  background: var(--secondary);
}
.seg-btn {
  border: 0;
  background: transparent;
  color: var(--muted-foreground);
  font-size: 12px;
  font-weight: 600;
  padding: 5px 10px;
  cursor: pointer;
  white-space: nowrap;
}
.seg-btn:hover { color: var(--foreground); }
.seg-btn.active {
  background: var(--primary);
  color: var(--primary-foreground);
}
.grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 16px;
}
.grid-3 {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}
.legend-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 14px;
  font-size: 12px;
  color: var(--muted-foreground);
  margin-top: 8px;
}
.legend-item { display: inline-flex; align-items: center; gap: 6px; }
.scroll-x { overflow-x: auto; width: 100%; }
.svg-wrap svg { display: block; max-width: 100%; height: auto; }
.bar-list { display: flex; flex-direction: column; gap: 10px; }
.bar-row { display: flex; flex-direction: column; gap: 4px; }
.bar-meta {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
  font-size: 12px;
}
.bar-name { font-weight: 600; color: var(--foreground); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.bar-stat { color: var(--muted-foreground); white-space: nowrap; }
.bar-track {
  width: 100%;
  height: 8px;
  border-radius: 999px;
  background: var(--secondary);
  overflow: hidden;
}
.bar-fill {
  height: 100%;
  border-radius: 999px;
  transition: width 260ms ease;
}
.format-strip {
  display: flex;
  width: 100%;
  height: 14px;
  border-radius: 8px;
  overflow: hidden;
  gap: 2px;
  margin: 10px 0 8px;
}
.format-seg { height: 100%; }
.hist-row {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 8px;
  align-items: end;
  height: 92px;
  margin-top: 8px;
}
.hist-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: flex-end;
  gap: 4px;
  height: 100%;
}
.hist-bar {
  width: 100%;
  max-width: 38px;
  border-radius: 5px 5px 2px 2px;
  background: var(--chart-1);
  min-height: 4px;
}
.hist-lbl { font-size: 12px; color: var(--muted-foreground); white-space: nowrap; }
.hist-val { font-size: 12px; font-weight: 700; }
.toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}
.input, .select {
  background: var(--secondary);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 6px 10px;
  font-size: 12px;
  color: var(--foreground);
}
.input { min-width: 210px; flex: 1 1 210px; max-width: 320px; }
.input::placeholder { color: var(--placeholder); }
.chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.chip {
  border: 1px solid var(--border);
  background: var(--secondary);
  color: var(--muted-foreground);
  font-size: 12px;
  font-weight: 600;
  padding: 4px 10px;
  border-radius: 999px;
  cursor: pointer;
}
.chip:hover { color: var(--foreground); }
.chip.active {
  background: var(--primary);
  color: var(--primary-foreground);
  border-color: var(--primary);
}
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}
th {
  text-align: left;
  font-size: 12px;
  font-weight: 600;
  color: var(--muted-foreground);
  padding: 9px 10px;
  border-bottom: 1px solid var(--border);
  white-space: nowrap;
}
td {
  padding: 10px;
  border-bottom: 1px solid var(--card-border);
  vertical-align: middle;
}
tbody tr.clickable { cursor: pointer; transition: background 120ms ease; }
tbody tr.clickable:hover { background: var(--accent); }
.src-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  font-weight: 600;
  padding: 2px 7px;
  border-radius: 6px;
  border: 1px solid var(--card-border);
  background: var(--secondary);
  margin: 1px 2px 1px 0;
  white-space: nowrap;
}
.status-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 999px;
  border: 1px solid currentColor;
  white-space: nowrap;
}
.st-live { color: var(--success); }
.st-partial { color: var(--warning); }
.st-spa { color: var(--link); }
.st-archived { color: var(--muted-foreground); }
.st-blocked { color: var(--warning); }
.st-error { color: var(--error); }
.tel-card {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.tel-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
}
.tel-name { font-size: 14px; font-weight: 700; margin: 0; }
.tel-cat { font-size: 12px; color: var(--muted-foreground); margin: 2px 0 0; }
.tel-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6px;
  padding: 8px;
  background: var(--secondary);
  border-radius: 8px;
}
.tel-metric-lbl { font-size: 12px; color: var(--muted-foreground); }
.tel-metric-val { font-size: 13px; font-weight: 700; }
.tel-note { font-size: 12px; color: var(--muted-foreground); margin: 0; }
.tel-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  border-top: 1px solid var(--card-border);
  padding-top: 8px;
  margin-top: auto;
}
.kv-grid {
  display: grid;
  grid-template-columns: minmax(120px, 160px) minmax(0, 1fr);
  gap: 6px 12px;
  font-size: 12px;
}
.kv-key { color: var(--muted-foreground); font-weight: 600; }
.kv-val { color: var(--foreground); word-break: break-word; }
.pre-json {
  background: var(--secondary);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 12px;
  font-size: 12px;
  color: var(--code-foreground);
  overflow: auto;
  max-height: 360px;
  margin: 0;
  white-space: pre;
}
.news-item {
  padding: 10px 0;
  border-bottom: 1px solid var(--card-border);
}
.news-item:last-child { border-bottom: 0; padding-bottom: 0; }
.news-title { font-size: 13px; font-weight: 600; display: block; margin-bottom: 3px; }
.news-meta { font-size: 12px; color: var(--muted-foreground); display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 3px; }
.news-summary { font-size: 12px; color: var(--muted-foreground); margin: 0; }
.tooltip {
  position: fixed;
  z-index: 60;
  pointer-events: none;
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 9px;
  padding: 10px 12px;
  font-size: 12px;
  box-shadow: 0 12px 28px rgba(0, 0, 0, 0.28);
  max-width: 280px;
  display: none;
}
.modal-backdrop {
  position: fixed;
  inset: 0;
  z-index: 50;
  background: rgba(0, 0, 0, 0.56);
  display: none;
  align-items: center;
  justify-content: center;
  padding: 16px;
}
.modal-backdrop.open { display: flex; }
.modal-panel {
  width: min(760px, 100%);
  max-height: 88vh;
  overflow-y: auto;
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 20px;
}
.modal-close {
  border: 1px solid var(--border);
  background: var(--secondary);
  color: var(--foreground);
  border-radius: 8px;
  padding: 4px 10px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}
.modal-close:hover { background: var(--accent); }
.mb-4 { margin-bottom: 16px; }
.mt-3 { margin-top: 12px; }
.spacer-line { border: 0; border-top: 1px solid var(--card-border); margin: 14px 0; }
.btn-small {
  border: 1px solid var(--border);
  background: var(--secondary);
  color: var(--foreground);
  border-radius: 7px;
  padding: 4px 10px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}
.btn-small:hover { background: var(--accent); }
.footer-note {
  margin-top: 22px;
  padding-top: 12px;
  border-top: 1px solid var(--card-border);
  font-size: 12px;
  color: var(--muted-foreground);
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 8px;
}
@media (max-width: 1024px) {
  .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .grid-3 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 720px) {
  .shell { padding: 12px 12px 32px; }
  .topbar { margin: -12px -12px 14px; padding: 10px 12px; }
  .kpi-grid { grid-template-columns: 1fr; }
  .grid-2 { grid-template-columns: 1fr; }
  .grid-3 { grid-template-columns: 1fr; }
  .kv-grid { grid-template-columns: 1fr; gap: 2px; }
  .kv-key { margin-top: 6px; }
  .input { min-width: 100%; max-width: 100%; }
}
"""

_APP_JS = r"""
(function () {
  const DATA = JSON.parse(document.getElementById("snapshot-data").textContent);
  const IS_ARTIFACT = document.body.dataset.mode === "artifact";

  const SOURCE_META = {
    myanimelist: { label: "MAL", full: "MyAnimeList", colorVar: "--chart-1" },
    kitsu: { label: "Kitsu", full: "Kitsu", colorVar: "--chart-2" },
    anilist: { label: "AniList", full: "AniList", colorVar: "--chart-3" },
    ann: { label: "ANN", full: "Anime News Network", colorVar: "--chart-4" },
    anigraph: { label: "AniGraph", full: "AniGraph", colorVar: "--chart-5" },
    kissanime: { label: "KissAnime", full: "KissAnime (Archived)", colorVar: "--muted-foreground" }
  };

  const STATUS_STYLE = {
    live: { label: "LIVE", cls: "st-live" },
    live_partial: { label: "PARTIAL", cls: "st-partial" },
    spa_shell: { label: "SPA SHELL", cls: "st-spa" },
    defunct_archived: { label: "ARCHIVED", cls: "st-archived" },
    blocked_antibot: { label: "BLOCKED", cls: "st-blocked" },
    error: { label: "ERROR", cls: "st-error" }
  };

  const FORMAT_COLORS = ["--chart-1", "--chart-2", "--chart-3", "--chart-4", "--chart-5", "--chart-6"];

  const state = {
    page: "analytics",
    genreMetric: "count",
    search: "",
    sourceFilter: "all",
    sortBy: "consensus",
    perfMetric: "latency",
    inspectorSource: DATA.telemetry[0] ? DATA.telemetry[0].source_id : "myanimelist",
    inspectorView: "table"
  };

  function cssColor(varName) {
    const val = getComputedStyle(document.documentElement).getPropertyValue(varName).trim();
    return val || "#3b82f6";
  }

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtNum(n) {
    if (n == null || Number.isNaN(Number(n))) return "—";
    return Number(n).toLocaleString();
  }

  function fmtScore(n) {
    if (n == null || Number.isNaN(Number(n))) return "—";
    return Number(n).toFixed(2);
  }

  function truncate(s, len) {
    const t = String(s || "");
    return t.length > len ? t.slice(0, len - 1) + "…" : t;
  }

  // Tooltip helpers
  const tooltipEl = document.getElementById("chart-tooltip");
  function showTooltip(evt, html) {
    tooltipEl.innerHTML = html;
    tooltipEl.style.display = "block";
    positionTooltip(evt);
  }
  function positionTooltip(evt) {
    const pad = 12;
    const rect = tooltipEl.getBoundingClientRect();
    let x = evt.clientX + 14;
    let y = evt.clientY + 14;
    if (x + rect.width + pad > window.innerWidth) x = Math.max(pad, evt.clientX - rect.width - 14);
    if (y + rect.height + pad > window.innerHeight) y = Math.max(pad, evt.clientY - rect.height - 14);
    tooltipEl.style.left = x + "px";
    tooltipEl.style.top = y + "px";
  }
  function hideTooltip() {
    tooltipEl.style.display = "none";
  }

  // Navigation (2 pages)
  function switchPage(page, updateHash) {
    state.page = page === "telemetry" ? "telemetry" : "analytics";
    document.querySelectorAll(".page-section").forEach(sec => {
      sec.classList.toggle("active", sec.id === "page-" + state.page);
    });
    document.querySelectorAll(".nav-tab").forEach(btn => {
      const active = btn.dataset.page === state.page;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    if (updateHash) {
      history.replaceState(null, "", "#" + state.page);
    }
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  // Theme toggle (standalone only)
  const themeBtn = document.getElementById("theme-toggle");
  if (themeBtn && !IS_ARTIFACT) {
    themeBtn.addEventListener("click", () => {
      const cur = document.documentElement.getAttribute("data-theme") || "dark";
      const next = cur === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      themeBtn.textContent = next === "dark" ? "Light mode" : "Dark mode";
      renderAllCharts();
    });
  }

  // Header metadata
  function renderHeader() {
    const m = DATA.manifest;
    const snapTs = (m.created_at_utc || "").replace("T", " ").replace("+00:00", " UTC");
    document.getElementById("hdr-snapshot").textContent = snapTs || m.snapshot_id;
    const healthColor = m.sources_live >= 4 ? "var(--success)" : m.sources_live >= 2 ? "var(--warning)" : "var(--error)";
    document.getElementById("hdr-health").innerHTML =
      '<span class="dot" style="background:' + healthColor + '"></span>' +
      m.sources_live + " / " + m.sources_total + " live sources";
    document.getElementById("footer-left").textContent =
      "Snapshot " + m.snapshot_id + " · Schema v" + m.schema_version + " · Powered by Scrapling";
    document.getElementById("footer-right").textContent =
      m.canonical_anime_count + " canonical anime · " + m.multi_source_overlap_count + " multi-source matches";
  }

  // Page 1: KPIs
  function renderKPIs() {
    const k = DATA.analytics.kpis || {};
    const grid = document.getElementById("kpi-grid");
    grid.innerHTML = [
      {
        label: "Canonical Anime Titles",
        value: fmtNum(k.canonical_count),
        sub: fmtNum(k.multi_source_count) + " matched across 2+ sources · " + fmtNum(k.total_assertions) + " raw assertions",
        cls: ""
      },
      {
        label: "Consensus #1 Leader",
        value: k.consensus_leader_title || "—",
        sub: (k.consensus_leader_score != null ? fmtScore(k.consensus_leader_score) + "/100 consensus" : "No score") +
          " · " + (k.consensus_leader_sources || 0) + " sources",
        cls: "sm-title"
      },
      {
        label: "Live Sources & Latency",
        value: (k.live_sources || 0) + " / " + (k.total_sources || 0),
        sub: "Avg fetch " + fmtNum(k.avg_latency_ms) + " ms · Avg spread " + fmtScore(k.avg_score_spread) + " pts",
        cls: ""
      },
      {
        label: "Leading Studio / Genre",
        value: (k.top_studio_name && k.top_studio_name !== "—") ? k.top_studio_name : (k.top_genre_name || "—"),
        sub: (k.top_studio_name && k.top_studio_name !== "—" ? (k.top_studio_count + " titles · Top genre: " + (k.top_genre_name || "—")) : (k.top_genre_count + " titles")),
        cls: "sm-title"
      }
    ].map(c =>
      '<div class="card">' +
      '<p class="kpi-label">' + esc(c.label) + '</p>' +
      '<p class="kpi-value ' + c.cls + '">' + esc(c.value) + '</p>' +
      '<p class="kpi-sub">' + esc(c.sub) + '</p>' +
      '</div>'
    ).join("");
  }

  // Page 1: Dumbbell Score Divergence Chart (Interactive SVG)
  function renderDumbbellChart() {
    const container = document.getElementById("dumbbell-chart");
    const items = (DATA.analytics.top_consensus || [])
      .filter(it => Object.keys(it.scores_by_source || {}).length >= 2)
      .slice(0, 12);

    if (!items.length) {
      container.innerHTML = '<p class="card-desc">No multi-source overlap records available in this snapshot yet.</p>';
      return;
    }

    const allScores = [];
    items.forEach(it => Object.values(it.scores_by_source || {}).forEach(v => allScores.push(Number(v))));
    const minVal = Math.max(50, Math.floor((Math.min.apply(null, allScores) - 2) / 5) * 5);
    const maxVal = Math.min(100, Math.ceil((Math.max.apply(null, allScores) + 1) / 5) * 5);
    const span = Math.max(5, maxVal - minVal);

    const W = 960;
    const leftPad = 248;
    const rightPad = 92;
    const topPad = 26;
    const rowH = 34;
    const H = topPad + items.length * rowH + 34;
    const plotW = W - leftPad - rightPad;

    const xOf = v => leftPad + ((v - minVal) / span) * plotW;

    const fg = cssColor("--foreground");
    const muted = cssColor("--muted-foreground");
    const border = cssColor("--border");

    let svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="100%" role="img" aria-label="Cross-platform score divergence dumbbell chart">';

    // Vertical grid lines
    const ticks = [];
    for (let t = minVal; t <= maxVal; t += (span > 25 ? 10 : 5)) ticks.push(t);
    if (ticks[ticks.length - 1] !== maxVal) ticks.push(maxVal);

    ticks.forEach(t => {
      const x = xOf(t);
      svg += '<line x1="' + x + '" y1="' + (topPad - 8) + '" x2="' + x + '" y2="' + (H - 28) + '" stroke="' + border + '" stroke-dasharray="3,4" stroke-opacity="0.7" />';
      svg += '<text x="' + x + '" y="' + (H - 10) + '" text-anchor="middle" fill="' + muted + '" font-size="12">' + t + '</text>';
    });

    items.forEach((it, idx) => {
      const y = topPad + idx * rowH + rowH / 2;
      const entries = Object.entries(it.scores_by_source || {});
      const vals = entries.map(e => Number(e[1]));
      const lo = Math.min.apply(null, vals);
      const hi = Math.max.apply(null, vals);
      const xLo = xOf(lo);
      const xHi = xOf(hi);

      // Alternating subtle hover row band
      svg += '<rect class="db-row-hit" data-id="' + esc(it.anime_id) + '" x="0" y="' + (topPad + idx * rowH) + '" width="' + W + '" height="' + rowH + '" fill="transparent" style="cursor:pointer" />';
      svg += '<text x="' + (leftPad - 12) + '" y="' + (y + 4) + '" text-anchor="end" fill="' + fg + '" font-size="12.5" font-weight="600" style="pointer-events:none">' + esc(truncate(it.title, 30)) + '</text>';

      // Spread connector line
      svg += '<line x1="' + xLo + '" y1="' + y + '" x2="' + xHi + '" y2="' + y + '" stroke="' + muted + '" stroke-width="3" stroke-linecap="round" stroke-opacity="0.55" style="pointer-events:none" />';

      // Dots per source
      entries.forEach(([sid, val]) => {
        const meta = SOURCE_META[sid] || { label: sid, colorVar: "--chart-1" };
        const color = cssColor(meta.colorVar);
        svg += '<circle cx="' + xOf(Number(val)) + '" cy="' + y + '" r="6" fill="' + color + '" stroke="' + cssColor("--card") + '" stroke-width="2" style="pointer-events:none" />';
      });

      // Right side consensus & spread label
      const spreadTxt = it.score_spread != null ? ("Δ" + Number(it.score_spread).toFixed(1)) : "";
      svg += '<text x="' + (W - rightPad + 12) + '" y="' + (y + 4) + '" fill="' + fg + '" font-size="12" font-weight="700" style="pointer-events:none">' + fmtScore(it.consensus_score) + '</text>';
      svg += '<text x="' + (W - rightPad + 54) + '" y="' + (y + 4) + '" fill="' + muted + '" font-size="12" style="pointer-events:none">' + esc(spreadTxt) + '</text>';
    });

    svg += '</svg>';
    container.innerHTML = svg;

    // Bind tooltip & click
    const itemById = Object.fromEntries(items.map(it => [it.anime_id, it]));
    container.querySelectorAll(".db-row-hit").forEach(el => {
      const id = el.getAttribute("data-id");
      const it = itemById[id];
      if (!it) return;
      el.addEventListener("mouseenter", evt => {
        const rows = Object.entries(it.scores_by_source || {}).map(([sid, val]) => {
          const meta = SOURCE_META[sid] || { label: sid, colorVar: "--chart-1" };
          return '<div style="display:flex;justify-content:space-between;gap:14px;margin-top:3px">' +
            '<span><span class="dot" style="background:' + cssColor(meta.colorVar) + ';margin-right:6px"></span>' + esc(meta.full) + '</span>' +
            '<span class="mono" style="font-weight:700">' + fmtScore(val) + '</span></div>';
        }).join("");
        showTooltip(evt,
          '<div style="font-weight:700;margin-bottom:4px">' + esc(it.title) + '</div>' +
          rows +
          '<div style="border-top:1px solid var(--border);margin-top:6px;padding-top:4px;display:flex;justify-content:space-between">' +
          '<span style="color:var(--muted-foreground)">Consensus / Spread</span>' +
          '<span class="mono"><b>' + fmtScore(it.consensus_score) + '</b> (Δ' + fmtScore(it.score_spread) + ')</span></div>' +
          '<div style="color:var(--muted-foreground);margin-top:4px">Click row for full provenance</div>'
        );
      });
      el.addEventListener("mousemove", positionTooltip);
      el.addEventListener("mouseleave", hideTooltip);
      el.addEventListener("click", () => openDetailModal(id));
    });

    // Legend
    const activeSources = ["myanimelist", "kitsu", "anilist", "ann"].filter(sid =>
      items.some(it => it.scores_by_source && it.scores_by_source[sid] != null)
    );
    document.getElementById("dumbbell-legend").innerHTML = activeSources.map(sid => {
      const m = SOURCE_META[sid];
      return '<span class="legend-item"><span class="dot" style="background:' + cssColor(m.colorVar) + '"></span>' + esc(m.full) + '</span>';
    }).join("") + '<span class="legend-item" style="margin-left:auto">Scale: 0–100 normalized (Δ = max − min spread)</span>';
  }

  // Page 1: Genres chart
  function renderGenres() {
    const container = document.getElementById("genres-chart");
    const raw = (DATA.analytics.genre_stats || []).slice();
    if (!raw.length) {
      container.innerHTML = '<p class="card-desc">No genre metadata in this snapshot.</p>';
      return;
    }
    const metric = state.genreMetric;
    const sorted = metric === "score"
      ? raw.filter(g => g.avg_score != null).sort((a, b) => b.avg_score - a.avg_score).slice(0, 10)
      : raw.sort((a, b) => b.count - a.count).slice(0, 10);

    const maxVal = metric === "score" ? 100 : Math.max(1, sorted[0].count);
    const barColor = metric === "score" ? "var(--chart-3)" : "var(--chart-1)";

    container.innerHTML = '<div class="bar-list">' + sorted.map(g => {
      const val = metric === "score" ? g.avg_score : g.count;
      const pct = metric === "score"
        ? Math.max(8, ((val - 60) / 40) * 100)
        : Math.max(4, (val / maxVal) * 100);
      const stat = metric === "score"
        ? fmtScore(g.avg_score) + " avg (" + g.count + ")"
        : g.count + " titles · " + (g.avg_score != null ? fmtScore(g.avg_score) : "—");
      return '<div class="bar-row">' +
        '<div class="bar-meta"><span class="bar-name">' + esc(g.genre) + '</span><span class="bar-stat mono">' + esc(stat) + '</span></div>' +
        '<div class="bar-track"><div class="bar-fill" style="width:' + Math.min(100, pct).toFixed(1) + '%;background:' + barColor + '"></div></div>' +
        '</div>';
    }).join("") + '</div>';
  }

  // Page 1: Studios + Format strip + Score distribution
  function renderStudiosAndFormats() {
    const studiosEl = document.getElementById("studios-chart");
    const studios = (DATA.analytics.studio_stats || []).slice(0, 7);
    if (!studios.length) {
      studiosEl.innerHTML = '<p class="card-desc">No studio metadata in this snapshot.</p>';
    } else {
      const maxCnt = Math.max(1, studios[0].count);
      studiosEl.innerHTML = '<div class="bar-list">' + studios.map(s => {
        const pct = Math.max(8, (s.count / maxCnt) * 100);
        return '<div class="bar-row">' +
          '<div class="bar-meta">' +
          '<span class="bar-name">' + esc(s.studio) + '</span>' +
          '<span class="bar-stat mono">' + s.count + ' · ' + fmtScore(s.avg_score) + ' avg</span>' +
          '</div>' +
          '<div class="bar-track"><div class="bar-fill" style="width:' + pct.toFixed(1) + '%;background:var(--chart-4)"></div></div>' +
          '</div>';
      }).join("") + '</div>';
    }

    // Formats
    const fmtEl = document.getElementById("format-breakdown");
    const formats = DATA.analytics.format_breakdown || [];
    const totalFmt = formats.reduce((acc, f) => acc + f.count, 0) || 1;
    fmtEl.innerHTML =
      '<div class="format-strip">' +
      formats.map((f, i) => {
        const pct = (f.count / totalFmt) * 100;
        const c = FORMAT_COLORS[i % FORMAT_COLORS.length];
        return '<div class="format-seg" title="' + esc(f.format + ': ' + f.count) + '" style="width:' + pct.toFixed(2) + '%;background:var(' + c + ')"></div>';
      }).join("") +
      '</div>' +
      '<div class="legend-row" style="margin-top:4px;gap:10px">' +
      formats.map((f, i) => {
        const c = FORMAT_COLORS[i % FORMAT_COLORS.length];
        return '<span class="legend-item"><span class="dot" style="background:var(' + c + ')"></span>' +
          esc(f.format) + ' <b class="mono">' + f.count + '</b></span>';
      }).join("") +
      '</div>';

    // Score distribution histogram
    const histEl = document.getElementById("score-hist");
    const buckets = DATA.analytics.score_distribution_buckets || [];
    const maxB = Math.max(1, ...buckets.map(b => b.count));
    histEl.innerHTML = buckets.map((b, i) => {
      const h = Math.max(4, (b.count / maxB) * 60);
      const col = i === 0 ? "var(--chart-3)" : i === 1 ? "var(--chart-1)" : i === 2 ? "var(--chart-4)" : "var(--muted-foreground)";
      return '<div class="hist-col">' +
        '<span class="hist-val mono">' + b.count + '</span>' +
        '<div class="hist-bar" style="height:' + h.toFixed(1) + 'px;background:' + col + '"></div>' +
        '<span class="hist-lbl">' + esc(b.bucket) + '</span>' +
        '</div>';
    }).join("");
  }

  // Page 1: Canonical Leaderboard Table
  function renderLeaderboard() {
    const q = state.search.trim().toLowerCase();
    const sf = state.sourceFilter;
    let list = (DATA.canonical_anime || []).filter(c => {
      if (sf === "multi" && c.source_count < 2) return false;
      if (sf !== "all" && sf !== "multi" && !c.sources.includes(sf)) return false;
      if (!q) return true;
      const hay = [c.canonical_title, ...(c.aliases || []), ...(c.genres || []), ...(c.studios || [])].join(" ").toLowerCase();
      return hay.includes(q);
    });

    if (state.sortBy === "consensus") {
      list.sort((a, b) => (b.consensus_score || 0) - (a.consensus_score || 0) || b.source_count - a.source_count);
    } else if (state.sortBy === "coverage") {
      list.sort((a, b) => b.source_count - a.source_count || (b.consensus_score || 0) - (a.consensus_score || 0));
    } else if (state.sortBy === "spread") {
      list.sort((a, b) => (b.score_spread || -1) - (a.score_spread || -1) || b.source_count - a.source_count);
    } else if (state.sortBy === "popularity") {
      list.sort((a, b) => (b.total_popularity || 0) - (a.total_popularity || 0));
    }

    document.getElementById("lb-count").textContent = list.length + " titles";
    const tbody = document.getElementById("leaderboard-body");
    if (!list.length) {
      tbody.innerHTML = '<tr><td colspan="7" style="text-align:center;color:var(--muted-foreground);padding:24px">No titles match the current filter.</td></tr>';
      return;
    }

    tbody.innerHTML = list.map((c, idx) => {
      const badges = c.sources.map(sid => {
        const m = SOURCE_META[sid] || { label: sid, colorVar: "--chart-1" };
        const a = c.assertions.find(x => x.source_id === sid);
        const sc = a && a.normalized_score != null ? " " + Number(a.normalized_score).toFixed(1) : "";
        return '<span class="src-badge"><span class="dot" style="background:var(' + m.colorVar + ')"></span>' + esc(m.label) + '<span class="mono" style="color:var(--muted-foreground)">' + esc(sc) + '</span></span>';
      }).join("");

      const fmtYear = [c.media_type, c.release_year].filter(Boolean).join(" · ") || "—";
      return '<tr class="clickable" data-id="' + esc(c.anime_id) + '">' +
        '<td class="mono" style="color:var(--muted-foreground)">' + (idx + 1) + '</td>' +
        '<td><div style="font-weight:700">' + esc(c.canonical_title) + '</div>' +
        '<div style="font-size:12px;color:var(--muted-foreground)">' + esc((c.studios || []).slice(0, 2).join(", ") || (c.genres || []).slice(0, 3).join(" · ")) + '</div></td>' +
        '<td style="white-space:nowrap;color:var(--muted-foreground)">' + esc(fmtYear) + '</td>' +
        '<td class="mono" style="font-weight:700">' + fmtScore(c.consensus_score) + '</td>' +
        '<td class="mono" style="color:' + ((c.score_spread || 0) >= 8 ? 'var(--warning)' : 'var(--muted-foreground)') + '">' + (c.score_spread != null ? "Δ" + Number(c.score_spread).toFixed(1) : "—") + '</td>' +
        '<td>' + badges + '</td>' +
        '<td class="mono" style="color:var(--muted-foreground)">' + fmtNum(c.total_popularity) + '</td>' +
        '</tr>';
    }).join("");

    tbody.querySelectorAll("tr.clickable").forEach(row => {
      row.addEventListener("click", () => openDetailModal(row.getAttribute("data-id")));
    });
  }

  // Provenance Modal
  function openDetailModal(animeId) {
    const c = (DATA.canonical_anime || []).find(x => x.anime_id === animeId);
    if (!c) return;
    document.getElementById("modal-title").textContent = c.canonical_title;
    document.getElementById("modal-sub").textContent =
      [c.media_type, c.release_year, c.episodes ? c.episodes + " eps" : null, c.anime_id].filter(Boolean).join(" · ");

    const assertionRows = c.assertions.map(a => {
      const m = SOURCE_META[a.source_id] || { full: a.source_name, colorVar: "--chart-1" };
      return '<tr>' +
        '<td><span class="src-badge"><span class="dot" style="background:var(' + m.colorVar + ')"></span>' + esc(m.full) + '</span></td>' +
        '<td class="mono">' + (a.raw_score != null ? a.raw_score + ' <span style="color:var(--muted-foreground)">(' + esc(a.score_scale) + ')</span>' : "—") + '</td>' +
        '<td class="mono" style="font-weight:700">' + fmtScore(a.normalized_score) + '</td>' +
        '<td class="mono">' + (a.rank != null ? "#" + a.rank : "—") + '</td>' +
        '<td class="mono">' + fmtNum(a.popularity_count) + '</td>' +
        '<td><a href="' + esc(a.source_url) + '" target="_blank" rel="noopener noreferrer">Open source ↗</a></td>' +
        '</tr>';
    }).join("");

    document.getElementById("modal-body").innerHTML =
      '<div class="kpi-grid" style="grid-template-columns:repeat(3,minmax(0,1fr));margin-bottom:14px">' +
      '<div class="card" style="padding:10px 12px"><div class="kpi-label">Consensus Score</div><div class="kpi-value" style="font-size:20px">' + fmtScore(c.consensus_score) + '</div></div>' +
      '<div class="card" style="padding:10px 12px"><div class="kpi-label">Score Spread</div><div class="kpi-value" style="font-size:20px">' + (c.score_spread != null ? "Δ" + fmtScore(c.score_spread) : "—") + '</div></div>' +
      '<div class="card" style="padding:10px 12px"><div class="kpi-label">Source Coverage</div><div class="kpi-value" style="font-size:20px">' + c.source_count + '</div></div>' +
      '</div>' +
      '<div class="scroll-x mb-4"><table><thead><tr><th>Source</th><th>Raw Score</th><th>0–100</th><th>Rank</th><th>Popularity</th><th>Provenance Link</th></tr></thead><tbody>' + assertionRows + '</tbody></table></div>' +
      '<div class="kv-grid">' +
      '<div class="kv-key">Aliases</div><div class="kv-val">' + esc((c.aliases || []).join(" · ") || "—") + '</div>' +
      '<div class="kv-key">Studios</div><div class="kv-val">' + esc((c.studios || []).join(", ") || "—") + '</div>' +
      '<div class="kv-key">Genres</div><div class="kv-val">' + esc((c.genres || []).join(", ") || "—") + '</div>' +
      '</div>';

    document.getElementById("detail-modal").classList.add("open");
  }

  function closeModal() {
    document.getElementById("detail-modal").classList.remove("open");
  }

  // Page 2: 6-Source Telemetry Matrix
  function renderTelemetryCards() {
    const grid = document.getElementById("telemetry-grid");
    grid.innerHTML = DATA.telemetry.map(t => {
      const st = STATUS_STYLE[t.status] || { label: t.status.toUpperCase(), cls: "st-archived" };
      const kb = (t.payload_bytes / 1024).toFixed(1) + " KB";
      return '<div class="card tel-card">' +
        '<div class="tel-top">' +
        '<div style="min-width:0"><h3 class="tel-name">' + esc(t.source_name) + '</h3>' +
        '<p class="tel-cat">' + esc(t.fetcher_mode) + '</p></div>' +
        '<span class="status-badge ' + st.cls + '">' + esc(st.label) + '</span>' +
        '</div>' +
        '<div class="tel-metrics">' +
        '<div><div class="tel-metric-lbl">HTTP</div><div class="tel-metric-val mono">' + (t.http_status || "—") + '</div></div>' +
        '<div><div class="tel-metric-lbl">Latency</div><div class="tel-metric-val mono">' + Math.round(t.latency_ms) + ' ms</div></div>' +
        '<div><div class="tel-metric-lbl">Payload</div><div class="tel-metric-val mono">' + kb + '</div></div>' +
        '</div>' +
        '<div style="display:flex;gap:10px;font-size:12px;flex-wrap:wrap">' +
        '<span>Accepted: <b class="mono">' + t.accepted_records + '</b></span>' +
        '<span>Quarantined: <b class="mono">' + t.quarantined_records + '</b></span>' +
        '<span>Skipped: <b class="mono">' + t.skipped_records + '</b></span>' +
        '</div>' +
        '<p class="tel-note">' + esc(t.notes) + '</p>' +
        '<div class="tel-footer">' +
        '<a href="' + esc(t.target_url) + '" target="_blank" rel="noopener noreferrer">' + esc(truncate(t.target_url.replace(/^https?:\/\//, ""), 34)) + ' ↗</a>' +
        '<button type="button" class="btn-small inspect-jump" data-src="' + esc(t.source_id) + '">Inspect</button>' +
        '</div>' +
        '</div>';
    }).join("");

    grid.querySelectorAll(".inspect-jump").forEach(btn => {
      btn.addEventListener("click", () => {
        state.inspectorSource = btn.getAttribute("data-src");
        renderInspector();
        document.getElementById("inspector-card").scrollIntoView({ behavior: "smooth", block: "start" });
      });
    });
  }

  // Page 2: Pipeline Performance SVG Chart
  function renderPerfChart() {
    const el = document.getElementById("perf-chart");
    const list = DATA.telemetry;
    const metric = state.perfMetric;
    const valFn = t => metric === "latency" ? t.latency_ms : metric === "records" ? t.accepted_records : (t.payload_bytes / 1024);
    const unit = metric === "latency" ? " ms" : metric === "records" ? " rec" : " KB";
    const maxVal = Math.max(1, ...list.map(valFn));

    const W = 560;
    const leftPad = 148;
    const rightPad = 76;
    const topPad = 14;
    const rowH = 38;
    const H = topPad + list.length * rowH + 10;
    const plotW = W - leftPad - rightPad;

    let svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="100%" role="img" aria-label="Scraper performance chart">';
    list.forEach((t, i) => {
      const y = topPad + i * rowH;
      const v = valFn(t);
      const bw = Math.max(4, (v / maxVal) * plotW);
      const m = SOURCE_META[t.source_id] || { label: t.source_name, colorVar: "--chart-1" };
      svg += '<text x="' + (leftPad - 10) + '" y="' + (y + 21) + '" text-anchor="end" fill="' + cssColor("--foreground") + '" font-size="12" font-weight="600">' + esc(truncate(m.full, 20)) + '</text>';
      svg += '<rect x="' + leftPad + '" y="' + (y + 8) + '" width="' + plotW + '" height="18" rx="5" fill="' + cssColor("--secondary") + '" />';
      svg += '<rect x="' + leftPad + '" y="' + (y + 8) + '" width="' + bw.toFixed(1) + '" height="18" rx="5" fill="' + cssColor(m.colorVar) + '" />';
      const label = metric === "records" ? String(v) + unit : Number(v).toFixed(metric === "latency" ? 0 : 1) + unit;
      svg += '<text x="' + (leftPad + plotW + 10) + '" y="' + (y + 21) + '" fill="' + cssColor("--muted-foreground") + '" font-size="12" font-weight="700">' + esc(label) + '</text>';
    });
    svg += '</svg>';
    el.innerHTML = svg;
  }

  // Page 2: Manifest Card
  function renderManifest() {
    const m = DATA.manifest;
    const eqSum = m.total_accepted_records + m.total_quarantined_records + m.total_skipped_records;
    const balanced = eqSum === m.total_input_records;
    const checksumRows = Object.entries(m.file_checksums || {}).map(([k, v]) =>
      '<tr><td class="mono" style="font-size:12px">' + esc(k) + '</td><td class="mono" style="font-size:12px;color:var(--muted-foreground)">' + esc(String(v).slice(0, 20)) + '…</td></tr>'
    ).join("");

    document.getElementById("manifest-card-body").innerHTML =
      '<div class="kv-grid mb-4">' +
      '<div class="kv-key">Snapshot ID</div><div class="kv-val mono">' + esc(m.snapshot_id) + '</div>' +
      '<div class="kv-key">Schema Version</div><div class="kv-val mono">v' + esc(m.schema_version) + '</div>' +
      '<div class="kv-key">Created (UTC)</div><div class="kv-val mono">' + esc(m.created_at_utc) + '</div>' +
      '<div class="kv-key">Accounting Check</div><div class="kv-val">' +
      '<span class="status-badge ' + (balanced ? "st-live" : "st-error") + '">' + (balanced ? "PASS" : "MISMATCH") + '</span> ' +
      '<span class="mono" style="font-size:12px">' + m.total_input_records + ' = ' + m.total_accepted_records + ' + ' + m.total_quarantined_records + ' + ' + m.total_skipped_records + '</span>' +
      '</div>' +
      '<div class="kv-key">Deduplication</div><div class="kv-val">' + esc(m.deduplication_policy) + '</div>' +
      '</div>' +
      '<div class="scroll-x"><table><thead><tr><th>Snapshot Artifact</th><th>SHA-256 Prefix</th></tr></thead><tbody>' + checksumRows + '</tbody></table></div>';
  }

  // Page 2: Interactive Source Inspector
  function renderInspector() {
    const tabsEl = document.getElementById("inspector-tabs");
    tabsEl.innerHTML = DATA.telemetry.map(t => {
      const m = SOURCE_META[t.source_id] || { label: t.source_name };
      const active = t.source_id === state.inspectorSource;
      return '<button type="button" class="chip ' + (active ? "active" : "") + '" data-src="' + esc(t.source_id) + '">' + esc(m.label) + '</button>';
    }).join("");
    tabsEl.querySelectorAll("button").forEach(btn => {
      btn.addEventListener("click", () => {
        state.inspectorSource = btn.getAttribute("data-src");
        renderInspector();
      });
    });

    const sid = state.inspectorSource;
    const tel = DATA.telemetry.find(t => t.source_id === sid) || {};
    const rows = (DATA.raw_assertions_by_source && DATA.raw_assertions_by_source[sid]) || [];
    const payload = { telemetry: tel, assertions: rows };
    const bodyEl = document.getElementById("inspector-body");

    if (state.inspectorView === "json") {
      bodyEl.innerHTML = '<pre class="pre-json mono">' + esc(JSON.stringify(payload, null, 2)) + '</pre>';
    } else if (rows.length > 0) {
      const trs = rows.map(r =>
        '<tr>' +
        '<td class="mono">' + (r.rank != null ? "#" + r.rank : "—") + '</td>' +
        '<td style="font-weight:600">' + esc(r.raw_title) + '</td>' +
        '<td class="mono">' + (r.raw_score != null ? r.raw_score + ' (' + esc(r.score_scale) + ')' : "—") + '</td>' +
        '<td class="mono">' + fmtScore(r.normalized_score) + '</td>' +
        '<td style="color:var(--muted-foreground)">' + esc(r.media_type || "—") + '</td>' +
        '<td class="mono">' + fmtNum(r.popularity_count) + '</td>' +
        '<td><a href="' + esc(r.source_url) + '" target="_blank" rel="noopener noreferrer">Link ↗</a></td>' +
        '</tr>'
      ).join("");
      bodyEl.innerHTML = '<div class="scroll-x"><table><thead><tr><th>Rank</th><th>Raw Title</th><th>Raw Score</th><th>0–100</th><th>Type</th><th>Popularity</th><th>URL</th></tr></thead><tbody>' + trs + '</tbody></table></div>';
    } else {
      const metaEntries = Object.entries(tel.metadata || {});
      const kvRows = metaEntries.length
        ? metaEntries.map(([k, v]) =>
            '<div class="kv-key">' + esc(k) + '</div><div class="kv-val mono">' + esc(typeof v === "object" ? JSON.stringify(v) : String(v)) + '</div>'
          ).join("")
        : '<div class="kv-key">notes</div><div class="kv-val">' + esc(tel.notes || "No rows captured.") + '</div>';
      bodyEl.innerHTML = '<p class="card-desc mb-4">This source produced 0 structured anime assertion rows. Captured probe/archive metadata:</p><div class="kv-grid">' + kvRows + '</div>';
    }

    document.querySelectorAll("[data-inspector-view]").forEach(btn => {
      btn.classList.toggle("active", btn.getAttribute("data-inspector-view") === state.inspectorView);
    });
  }

  // Page 2: Industry Pulse & Special Source Reports
  function renderNewsAndSpecials() {
    const newsEl = document.getElementById("ann-news-list");
    const items = DATA.news || [];
    if (!items.length) {
      newsEl.innerHTML = '<p class="card-desc">No news headlines extracted in this run.</p>';
    } else {
      newsEl.innerHTML = items.map(n =>
        '<div class="news-item">' +
        '<a class="news-title" href="' + esc(n.url) + '" target="_blank" rel="noopener noreferrer">' + esc(n.title) + '</a>' +
        '<div class="news-meta">' +
        (n.category ? '<span class="src-badge">' + esc(n.category) + '</span>' : '') +
        (n.published_at ? '<span class="mono">' + esc(n.published_at) + '</span>' : '') +
        '</div>' +
        (n.summary ? '<p class="news-summary">' + esc(n.summary) + '</p>' : '') +
        '</div>'
      ).join("");
    }

    // AniGraph SSR Probe Report
    const ag = DATA.telemetry.find(t => t.source_id === "anigraph");
    const agEl = document.getElementById("anigraph-probe-body");
    if (ag) {
      const m = ag.metadata || {};
      const tech = (m.tech_signals || []).join(", ") || "—";
      agEl.innerHTML =
        '<div class="kv-grid">' +
        '<div class="kv-key">Target</div><div class="kv-val"><a href="' + esc(ag.target_url) + '" target="_blank" rel="noopener noreferrer">' + esc(ag.target_url) + ' ↗</a></div>' +
        '<div class="kv-key">HTTP / Status</div><div class="kv-val mono">' + (ag.http_status || "—") + ' · ' + esc(ag.status) + ' (' + Math.round(ag.latency_ms) + ' ms)</div>' +
        '<div class="kv-key">Page Title</div><div class="kv-val">' + esc(m.page_title || "—") + '</div>' +
        '<div class="kv-key">Meta Description</div><div class="kv-val">' + esc(m.meta_description || m.og_description || "—") + '</div>' +
        '<div class="kv-key">Tech Signals</div><div class="kv-val">' + esc(tech) + '</div>' +
        '<div class="kv-key">Script Bundles</div><div class="kv-val mono">' + (m.script_bundles_count != null ? m.script_bundles_count : "—") + ' bundles · ' + fmtNum(m.html_length) + ' chars HTML</div>' +
        '<div class="kv-key">Assessment</div><div class="kv-val">' + esc(ag.notes) + '</div>' +
        '</div>';
    } else {
      agEl.innerHTML = '<p class="card-desc">No AniGraph probe data found.</p>';
    }

    // KissAnime Archival Report
    const ka = DATA.telemetry.find(t => t.source_id === "kissanime");
    const kaEl = document.getElementById("kissanime-archive-body");
    if (ka) {
      const m = ka.metadata || {};
      kaEl.innerHTML =
        '<div class="kv-grid">' +
        '<div class="kv-key">Status</div><div class="kv-val"><span class="status-badge st-archived">DEFUNCT · ARCHIVED</span></div>' +
        '<div class="kv-key">Shutdown Date</div><div class="kv-val mono">' + esc(m.shutdown_date || "2020-08-14") + '</div>' +
        '<div class="kv-key">Summary</div><div class="kv-val">' + esc(m.extract || ka.notes) + '</div>' +
        '<div class="kv-key">Compliance Policy</div><div class="kv-val">' + esc(m.compliance_policy || ka.notes) + '</div>' +
        '<div class="kv-key">Clones Scraped</div><div class="kv-val mono">false (explicitly blocked by policy)</div>' +
        '<div class="kv-key">Reference</div><div class="kv-val"><a href="' + esc(m.canonical_url || ka.target_url) + '" target="_blank" rel="noopener noreferrer">Wikipedia Archive ↗</a></div>' +
        '</div>';
    } else {
      kaEl.innerHTML = '<p class="card-desc">No KissAnime archival record found.</p>';
    }
  }

  function renderAllCharts() {
    renderDumbbellChart();
    renderGenres();
    renderStudiosAndFormats();
    renderPerfChart();
  }

  // Event bindings
  document.querySelectorAll(".nav-tab").forEach(btn => {
    btn.addEventListener("click", () => switchPage(btn.dataset.page, true));
  });

  document.addEventListener("keydown", evt => {
    if (evt.target && (evt.target.tagName === "INPUT" || evt.target.tagName === "TEXTAREA" || evt.target.tagName === "SELECT")) return;
    if (evt.key === "1") switchPage("analytics", true);
    else if (evt.key === "2") switchPage("telemetry", true);
    else if (evt.key === "Escape") closeModal();
  });

  document.querySelectorAll("[data-genre-metric]").forEach(btn => {
    btn.addEventListener("click", () => {
      state.genreMetric = btn.getAttribute("data-genre-metric");
      document.querySelectorAll("[data-genre-metric]").forEach(b => b.classList.toggle("active", b === btn));
      renderGenres();
    });
  });

  document.querySelectorAll("[data-perf-metric]").forEach(btn => {
    btn.addEventListener("click", () => {
      state.perfMetric = btn.getAttribute("data-perf-metric");
      document.querySelectorAll("[data-perf-metric]").forEach(b => b.classList.toggle("active", b === btn));
      renderPerfChart();
    });
  });

  document.getElementById("lb-search").addEventListener("input", evt => {
    state.search = evt.target.value;
    renderLeaderboard();
  });
  document.getElementById("lb-sort").addEventListener("change", evt => {
    state.sortBy = evt.target.value;
    renderLeaderboard();
  });
  document.querySelectorAll("[data-src-filter]").forEach(chip => {
    chip.addEventListener("click", () => {
      state.sourceFilter = chip.getAttribute("data-src-filter");
      document.querySelectorAll("[data-src-filter]").forEach(c => c.classList.toggle("active", c === chip));
      renderLeaderboard();
    });
  });

  document.querySelectorAll("[data-inspector-view]").forEach(btn => {
    btn.addEventListener("click", () => {
      state.inspectorView = btn.getAttribute("data-inspector-view");
      renderInspector();
    });
  });

  document.getElementById("copy-json-btn").addEventListener("click", () => {
    const sid = state.inspectorSource;
    const tel = DATA.telemetry.find(t => t.source_id === sid) || {};
    const rows = (DATA.raw_assertions_by_source && DATA.raw_assertions_by_source[sid]) || [];
    const txt = JSON.stringify({ telemetry: tel, assertions: rows }, null, 2);
    const btn = document.getElementById("copy-json-btn");
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(txt).then(() => {
        btn.textContent = "Copied!";
        setTimeout(() => { btn.textContent = "Copy JSON"; }, 1400);
      }).catch(() => {
        btn.textContent = "Copy failed";
        setTimeout(() => { btn.textContent = "Copy JSON"; }, 1400);
      });
    } else {
      btn.textContent = "Clipboard N/A";
      setTimeout(() => { btn.textContent = "Copy JSON"; }, 1400);
    }
  });

  document.getElementById("modal-close-btn").addEventListener("click", closeModal);
  document.getElementById("detail-modal").addEventListener("click", evt => {
    if (evt.target.id === "detail-modal") closeModal();
  });

  window.addEventListener("themechange", renderAllCharts);
  window.addEventListener("hashchange", () => {
    const h = (location.hash || "").replace("#", "");
    if (h === "analytics" || h === "telemetry") switchPage(h, false);
  });

  // Initial render
  renderHeader();
  renderKPIs();
  renderAllCharts();
  renderLeaderboard();
  renderTelemetryCards();
  renderManifest();
  renderInspector();
  renderNewsAndSpecials();

  const initialHash = (location.hash || "").replace("#", "");
  if (initialHash === "telemetry") switchPage("telemetry", false);
})();
"""


def build_dashboard_html(
    snapshot: AnimeSnapshot,
    *,
    mode: DashboardMode = "standalone",
) -> str:
    """Render the self-contained 2-page HTML dashboard in standalone or artifact mode."""
    payload_json = _safe_json_for_script(snapshot.model_dump(mode="json"))

    if mode == "artifact":
        head_extra = '<script src="https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"></script>'
        tokens_block = ""
        theme_toggle_html = ""
        body_class = 'class="bg-[var(--background)] text-[var(--foreground)] antialiased"'
    else:
        head_extra = ""
        tokens_block = _STANDALONE_TOKENS_CSS
        theme_toggle_html = '<button type="button" id="theme-toggle" class="theme-btn">Light mode</button>'
        body_class = ""

    html_tag = '<html lang="en">' if mode == "artifact" else '<html lang="en" data-theme="dark">'

    return f"""<!DOCTYPE html>
{html_tag}
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>AniGraph · Scrapling Anime Analytics Dashboard</title>
  {head_extra}
  <style>
{tokens_block}
{_CORE_STYLES_CSS}
  </style>
</head>
<body data-mode="{mode}" {body_class}>
  <div class="shell">
    <header class="topbar">
      <div class="topbar-inner">
        <div class="brand">
          <div class="brand-mark" aria-hidden="true">AG</div>
          <div>
            <h1 class="brand-title">AniGraph · Scrapling Analytics</h1>
            <p class="brand-sub">Multi-source anime ratings, provenance &amp; pipeline telemetry</p>
          </div>
        </div>

        <nav class="page-nav" role="tablist" aria-label="Dashboard pages">
          <button type="button" class="nav-tab active" role="tab" aria-selected="true" data-page="analytics">
            Page 1 · Analytics <span class="nav-kbd">1</span>
          </button>
          <button type="button" class="nav-tab" role="tab" aria-selected="false" data-page="telemetry">
            Page 2 · Telemetry &amp; Inspector <span class="nav-kbd">2</span>
          </button>
        </nav>

        <div class="topbar-meta">
          <span id="hdr-health" class="pill">—</span>
          <span id="hdr-snapshot" class="pill mono">—</span>
          {theme_toggle_html}
        </div>
      </div>
    </header>

    <!-- PAGE 1: CROSS-PLATFORM ANALYTICS -->
    <main id="page-analytics" class="page-section active" role="tabpanel" aria-label="Cross-platform anime analytics">
      <section id="kpi-grid" class="kpi-grid" aria-label="Key performance indicators"></section>

      <section class="card mb-4">
        <div class="card-head">
          <div>
            <h2 class="card-title">Cross-Platform Score Divergence</h2>
            <p class="card-desc">Normalized 0–100 rating spread across matched anime (click any row for source provenance)</p>
          </div>
        </div>
        <div class="scroll-x svg-wrap">
          <div id="dumbbell-chart" style="min-width:640px"></div>
        </div>
        <div id="dumbbell-legend" class="legend-row"></div>
      </section>

      <section class="grid-2">
        <div class="card">
          <div class="card-head">
            <div>
              <h2 class="card-title">Top Genres</h2>
              <p class="card-desc">Aggregated across canonical anime records</p>
            </div>
            <div class="seg-group" role="group" aria-label="Genre metric toggle">
              <button type="button" class="seg-btn active" data-genre-metric="count">By Title Count</button>
              <button type="button" class="seg-btn" data-genre-metric="score">By Avg Score</button>
            </div>
          </div>
          <div id="genres-chart"></div>
        </div>

        <div class="card">
          <div class="card-head">
            <div>
              <h2 class="card-title">Top Studios &amp; Formats</h2>
              <p class="card-desc">Main production studios, format mix &amp; consensus score distribution</p>
            </div>
          </div>
          <div id="studios-chart"></div>
          <hr class="spacer-line" />
          <p class="kpi-label" style="margin-bottom:2px">Media Format Mix</p>
          <div id="format-breakdown"></div>
          <hr class="spacer-line" />
          <p class="kpi-label" style="margin-bottom:2px">Consensus Score Distribution (0–100)</p>
          <div id="score-hist" class="hist-row"></div>
        </div>
      </section>

      <section class="card">
        <div class="card-head">
          <div>
            <h2 class="card-title">Canonical Anime Leaderboard</h2>
            <p class="card-desc">Click any title to inspect every underlying source assertion, alias, and provenance URL</p>
          </div>
          <span id="lb-count" class="pill mono">0 titles</span>
        </div>

        <div class="toolbar">
          <input id="lb-search" class="input" type="search" placeholder="Search title, alias, genre, or studio..." aria-label="Search anime leaderboard" />
          <select id="lb-sort" class="select" aria-label="Sort leaderboard">
            <option value="consensus">Sort: Consensus Score</option>
            <option value="coverage">Sort: Source Coverage</option>
            <option value="spread">Sort: Biggest Spread</option>
            <option value="popularity">Sort: Popularity</option>
          </select>
        </div>

        <div class="chip-row mb-4" role="group" aria-label="Filter by source">
          <button type="button" class="chip active" data-src-filter="all">All Sources</button>
          <button type="button" class="chip" data-src-filter="multi">2+ Sources Overlap</button>
          <button type="button" class="chip" data-src-filter="myanimelist">MAL</button>
          <button type="button" class="chip" data-src-filter="kitsu">Kitsu</button>
          <button type="button" class="chip" data-src-filter="anilist">AniList</button>
          <button type="button" class="chip" data-src-filter="ann">ANN</button>
        </div>

        <div class="scroll-x">
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>Canonical Title</th>
                <th>Format · Year</th>
                <th>Consensus</th>
                <th>Spread</th>
                <th>Sources</th>
                <th>Popularity</th>
              </tr>
            </thead>
            <tbody id="leaderboard-body"></tbody>
          </table>
        </div>
      </section>
    </main>

    <!-- PAGE 2: SCRAPER TELEMETRY & INSPECTOR -->
    <main id="page-telemetry" class="page-section" role="tabpanel" aria-label="Scraper telemetry and source inspector">
      <section class="mb-4">
        <div class="card-head" style="margin-bottom:10px">
          <div>
            <h2 class="card-title">6-Source Scrapling Telemetry Matrix</h2>
            <p class="card-desc">Live HTTP statuses, fetcher strategies, payload sizes &amp; record reconciliation counts</p>
          </div>
        </div>
        <div id="telemetry-grid" class="grid-3"></div>
      </section>

      <section class="grid-2">
        <div class="card">
          <div class="card-head">
            <div>
              <h2 class="card-title">Pipeline Performance</h2>
              <p class="card-desc">Per-adapter execution metrics from this run</p>
            </div>
            <div class="seg-group" role="group" aria-label="Performance metric toggle">
              <button type="button" class="seg-btn active" data-perf-metric="latency">Latency</button>
              <button type="button" class="seg-btn" data-perf-metric="records">Records</button>
              <button type="button" class="seg-btn" data-perf-metric="payload">Payload KB</button>
            </div>
          </div>
          <div class="scroll-x svg-wrap">
            <div id="perf-chart" style="min-width:420px"></div>
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <div>
              <h2 class="card-title">Snapshot Manifest (DATA-CONTRACT)</h2>
              <p class="card-desc">Deterministic IDs, accounting balance &amp; SHA-256 checksums</p>
            </div>
          </div>
          <div id="manifest-card-body"></div>
        </div>
      </section>

      <section id="inspector-card" class="card mb-4">
        <div class="card-head">
          <div>
            <h2 class="card-title">Interactive Source Inspector</h2>
            <p class="card-desc">Browse raw extracted assertions or archival/probe metadata by adapter</p>
          </div>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
            <div class="seg-group" role="group" aria-label="Inspector view toggle">
              <button type="button" class="seg-btn active" data-inspector-view="table">Table</button>
              <button type="button" class="seg-btn" data-inspector-view="json">Raw JSON</button>
            </div>
            <button type="button" id="copy-json-btn" class="btn-small">Copy JSON</button>
          </div>
        </div>
        <div id="inspector-tabs" class="chip-row mb-4"></div>
        <div id="inspector-body"></div>
      </section>

      <section class="grid-2">
        <div class="card">
          <div class="card-head">
            <div>
              <h2 class="card-title">Industry Pulse (ANN Headlines)</h2>
              <p class="card-desc">Latest anime news extracted via Scrapling from Anime News Network</p>
            </div>
          </div>
          <div id="ann-news-list"></div>
        </div>

        <div style="display:flex;flex-direction:column;gap:14px">
          <div class="card">
            <div class="card-head">
              <div>
                <h2 class="card-title">AniGraph (anigraph.xyz) SSR Probe</h2>
                <p class="card-desc">Metadata &amp; frontend rendering architecture detected</p>
              </div>
            </div>
            <div id="anigraph-probe-body"></div>
          </div>

          <div class="card">
            <div class="card-head">
              <div>
                <h2 class="card-title">KissAnime Archival &amp; Compliance</h2>
                <p class="card-desc">Verified shutdown status — no unofficial clone scraping</p>
              </div>
            </div>
            <div id="kissanime-archive-body"></div>
          </div>
        </div>
      </section>
    </main>

    <footer class="footer-note">
      <span id="footer-left">—</span>
      <span id="footer-right">—</span>
    </footer>
  </div>

  <!-- Provenance Detail Modal -->
  <div id="detail-modal" class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="modal-title">
    <div class="modal-panel">
      <div class="card-head" style="margin-bottom:12px">
        <div>
          <h2 id="modal-title" class="card-title" style="font-size:18px">—</h2>
          <p id="modal-sub" class="card-desc">—</p>
        </div>
        <button type="button" id="modal-close-btn" class="modal-close">Close</button>
      </div>
      <div id="modal-body"></div>
    </div>
  </div>

  <div id="chart-tooltip" class="tooltip" role="status" aria-live="polite"></div>

  <script id="snapshot-data" type="application/json">{payload_json}</script>
  <script>{_APP_JS}</script>
</body>
</html>
"""


def write_dashboard_file(
    snapshot: AnimeSnapshot,
    output_path: Path,
    *,
    mode: DashboardMode = "standalone",
) -> Path:
    """Write the rendered 2-page HTML dashboard to output_path."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    html = build_dashboard_html(snapshot, mode=mode)
    output_path.write_text(html, encoding="utf-8")
    return output_path
