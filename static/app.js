/* GateFlow ERP — RGP/NRGP Gate Pass Frontend Controller */

const state = {
  activeTab: "dashboard",
  settings: { currency_symbol: "₹", company_name: "GateFlow ERP" },
  parties: [],
  passFilters: {
    pass_type: "ALL",
    status: "ALL",
    date_from: "",
    date_to: "",
    search: "",
  },
  reportView: "register",
  reportFilters: {
    pass_type: "ALL",
    status: "ALL",
    date_from: "",
    date_to: "",
    search: "",
  },
  formType: "RGP",
  formItems: [],
  currentViewPass: null,
  confirmCallback: null,
};

const TAB_META = {
  dashboard: ["Dashboard", "Real-time overview of returnable & non-returnable material movement"],
  passes: ["Gate Pass Register", "Create, track returns, view details, and print official PDF challans"],
  reports: ["Reports & Exports", "Filterable ERP analytics with multi-sheet Excel (.xlsx) & PDF export"],
  gallery: ["Scanned Documents Gallery", "All scanned gate pass images and PDFs saved automatically"],
  parties: ["Parties & Vendors", "Manage vendors, job workers, service centers, and transporters"],
  settings: ["Settings & Backup", "Organization profile, gate pass numbering, and database backup"],
  "inv-dashboard": ["Inventory Dashboard", "Real-time overview of store stock, low-stock alerts & movement"],
  "inv-items": ["Inventory Stock Items", "Manage store materials, opening balances, and stock IN / OUT"],
  "inv-txns": ["Stock In / Out Ledger", "Complete movement history of inward & outward store stock"],
};

// ---------------- Utilities ----------------
async function api(url, opts = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    ...opts,
  });
  const text = await res.text();
  let data = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { error: text };
  }
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function curSym() {
  return state.settings.currency_symbol || "₹";
}

function fmtMoney(val) {
  const n = Number(val || 0);
  return `${curSym()}${n.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function fmtQty(val) {
  const n = Number(val || 0);
  return Number.isInteger(n) ? String(n) : n.toFixed(2);
}

function statusBadge(status, overdueDays = 0) {
  const map = {
    Open: "badge-open",
    "Partial Return": "badge-partial",
    Overdue: "badge-overdue",
    Returned: "badge-returned",
    Dispatched: "badge-dispatched",
    Cancelled: "badge-cancelled",
  };
  const cls = map[status] || "";
  const label = status === "Overdue" && overdueDays > 0 ? `Overdue (${overdueDays}d)` : status;
  return `<span class="badge ${cls}">${esc(label)}</span>`;
}

function typeBadge(ptype) {
  return `<span class="badge ${ptype === "RGP" ? "badge-type-rgp" : "badge-type-nrgp"}">${esc(ptype)}</span>`;
}

function showToast(msg, isError = false) {
  const box = document.getElementById("toastContainer");
  const el = document.createElement("div");
  el.className = `toast ${isError ? "error" : ""}`;
  el.textContent = msg;
  box.appendChild(el);
  setTimeout(() => el.remove(), 3200);
}

function openModal(id) {
  document.getElementById(id).classList.add("open");
}

function closeModal(id) {
  document.getElementById(id).classList.remove("open");
}

function buildFilterQS(f, extra = {}) {
  const p = new URLSearchParams();
  Object.entries({ ...f, ...extra }).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") p.set(k, v);
  });
  return p.toString();
}

function todayStr() {
  return new Date().toISOString().slice(0, 10);
}

// ---------------- Navigation ----------------
function switchTab(tab) {
  state.activeTab = tab;
  document.querySelectorAll(".nav-item").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === tab);
  });
  document.querySelectorAll(".view").forEach((v) => {
    v.classList.toggle("active", v.id === `view-${tab}`);
  });
  const [title, sub] = TAB_META[tab] || ["GateFlow ERP", ""];
  document.getElementById("pageTitle").textContent = title;
  document.getElementById("pageSubtitle").textContent = sub;

  if (tab === "dashboard") loadDashboard();
  if (tab === "passes") loadPassesRegister();
  if (tab === "reports") loadReports();
  if (tab === "gallery") renderGallery();
  if (tab === "parties") loadParties();
  if (tab === "settings") loadSettingsForm();
  if (tab === "inv-dashboard") loadInvDashboard();
  if (tab === "inv-items") loadInvItems();
  if (tab === "inv-txns") loadInvTxns();
}

// ---------------- Dashboard (Aviro Layout & Visuals, Same ERP Data) ----------------
function buildSparklineSvg(values, isDeep = false, idSuffix = "1") {
  const pts = (values && values.length >= 2) ? values : [2, 3, 2, 5, 4, 6];
  const max = Math.max(...pts, 1);
  const min = Math.min(...pts, 0);
  const range = Math.max(1, max - min);
  const w = 240;
  const h = 44;
  const coords = pts.map((v, i) => {
    const x = (i / (pts.length - 1)) * w;
    const y = h - 4 - ((v - min) / range) * (h - 12);
    return [x, y];
  });
  let d = `M ${coords[0][0].toFixed(1)} ${coords[0][1].toFixed(1)}`;
  for (let i = 1; i < coords.length; i++) {
    const prev = coords[i - 1];
    const curr = coords[i];
    const cx = ((prev[0] + curr[0]) / 2).toFixed(1);
    d += ` C ${cx} ${prev[1].toFixed(1)}, ${cx} ${curr[1].toFixed(1)}, ${curr[0].toFixed(1)} ${curr[1].toFixed(1)}`;
  }
  const areaD = `${d} L ${w} ${h} L 0 ${h} Z`;
  const palette = {
    p: ["#2563eb", "rgba(37,99,235,0.22)"],
    t: ["#7c3aed", "rgba(124,58,237,0.22)"],
    r: ["#d97706", "rgba(217,119,6,0.24)"],
    v: ["#16a34a", "rgba(22,163,74,0.22)"],
    st_blue: ["#2563eb", "rgba(37,99,235,0.24)"],
    st_red: ["#dc2626", "rgba(220,38,38,0.24)"],
    st_green: ["#16a34a", "rgba(22,163,74,0.24)"],
  };
  const [strokeColor, stopTop] = palette[idSuffix] || ["#2563eb", "rgba(37,99,235,0.22)"];
  const gradId = `sparkGrad-${idSuffix}`;
  const stopBot = "rgba(255,255,255,0.0)";
  return `
    <svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none">
      <defs>
        <linearGradient id="${gradId}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="${stopTop}"/>
          <stop offset="100%" stop-color="${stopBot}"/>
        </linearGradient>
      </defs>
      <path d="${areaD}" fill="url(#${gradId})"/>
      <path d="${d}" fill="none" stroke="${strokeColor}" stroke-width="2" stroke-linecap="round"/>
    </svg>`;
}

function fmtDateTile(dateStr) {
  if (!dateStr) return { day: "--", mon: "DUE" };
  const d = new Date(dateStr + "T00:00:00");
  if (Number.isNaN(d.getTime())) return { day: dateStr.slice(8, 10) || "--", mon: "DUE" };
  const months = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];
  return { day: String(d.getDate()).padStart(2, "0"), mon: months[d.getMonth()] || "" };
}

function buildSingleHeroHtml(focus, mode) {
  if (!focus) return "";
  const isRgp = mode === "RGP";
  const isOverdue = isRgp && focus.effective_status === "Overdue";
  const isPartial = isRgp && focus.effective_status === "Partial Return";
  const isReturned = isRgp && focus.effective_status === "Returned";
  const isDispatched = !isRgp;

  const centerNum = isOverdue
    ? focus.overdue_days
    : (isRgp ? fmtQty(focus.pending_qty || focus.total_qty) : fmtQty(focus.total_qty));
  const centerLabel = isOverdue
    ? "Days Overdue"
    : (isRgp ? "Pending Units" : "Units Dispatched");

  const topLabel = isRgp
    ? (isOverdue ? "Priority Overdue RGP" : "Active Returnable Pass")
    : "Latest Non-Returnable Pass";

  const defaultStage = isRgp
    ? (isReturned ? 4 : (isPartial ? 3 : (isOverdue ? 2 : 1)))
    : 2;
  const activeStage = Math.max(1, Math.min(4, Number(focus.tracking_stage || defaultStage)));
  const fillPct = ((activeStage - 1) / 3) * 100;

  const step2Label = isRgp ? (isOverdue ? "Overdue Check" : "In Transit") : "Packed";
  const step3Label = isRgp ? "Partial Return" : "Security Exit";
  const step4Label = isRgp ? "Closed" : "Dispatched";
  const stepLabels = ["Issued", step2Label, step3Label, step4Label];

  const stepsHtml = stepLabels
    .map((lbl, idx) => {
      const n = idx + 1;
      const cls = n < activeStage ? "done" : (n === activeStage ? "active" : "pending");
      return `<button type="button" class="hstep ${cls}" onclick="setPassStage(${focus.id}, ${n}, '${esc(lbl)}')" title="Click to set stage: ${esc(lbl)}">
        <span class="hstep-dot"></span>
        <span>${esc(lbl)}</span>
      </button>`;
    })
    .join("");

  return `
    <article class="hero-card">
      <div class="hero-top">
        <span class="hero-label">${topLabel}</span>
        <span class="hero-badge-right">${esc(focus.effective_status)}${focus.vehicle_no ? ` &bull; ${esc(focus.vehicle_no)}` : ""}</span>
      </div>
      <div class="hero-route">
        <div class="hero-endpoint">
          <small>Gate Pass No</small>
          <b>${esc(focus.pass_no)}</b>
          <span>${esc(focus.party_name)}</span>
        </div>
        <div class="hero-center">
          <div class="hero-big-num">${centerNum}</div>
          <div class="hero-big-label">${centerLabel}</div>
        </div>
        <div class="hero-endpoint right">
          <small>Material Type</small>
          <b>${esc(focus.pass_type)}</b>
          <span>${esc(focus.purpose || focus.department || "Material Movement")}</span>
        </div>
      </div>
      <div class="hero-meta-grid">
        <div class="hero-meta-item"><small>Issue Date</small><span>${esc(focus.issue_date)}</span></div>
        <div class="hero-meta-item"><small>${isRgp ? "Expected Return" : "Concern Person"}</small><span>${esc(isRgp ? (focus.expected_return_date || "N/A") : (focus.consume_person || "-"))}</span></div>
        <div class="hero-meta-item"><small>Department</small><span>${esc(focus.department || "-")}</span></div>
        <div class="hero-meta-item"><small>Vehicle No</small><span>${esc(focus.vehicle_no || "-")}</span></div>
        <div class="hero-meta-item"><small>PO / Ref</small><span>${esc(focus.po_reference || "-")}</span></div>
        <div class="hero-meta-item"><small>Pass Value</small><span>${fmtMoney(focus.total_value)}</span></div>
      </div>
      <div class="hero-bottom">
        <div class="hero-stepper" data-pass-id="${focus.id}">
          <div class="hero-stepper-track">
            <div class="hero-stepper-fill" style="width:${fillPct.toFixed(1)}%"></div>
          </div>
          ${stepsHtml}
        </div>
        <button class="btn btn-primary btn-caps" onclick="openViewModal(${focus.id})">View ${isDispatched ? "NRGP" : "Pass"} &rarr;</button>
      </div>
    </article>`;
}

let heroSlideIdx = 0;
let heroSlideTimer = null;
let heroSlidePaused = false;
let heroSlideCount = 0;

window.setHeroSlide = function (idx) {
  if (heroSlideCount <= 1) return;
  heroSlideIdx = ((idx % heroSlideCount) + heroSlideCount) % heroSlideCount;
  const track = document.getElementById("heroTrack");
  if (track) track.style.transform = `translateX(-${heroSlideIdx * 100}%)`;
  document.querySelectorAll(".hero-tab-btn").forEach((b, i) => {
    b.classList.toggle("active", i === heroSlideIdx);
  });
  const pf = document.getElementById("heroProgressFill");
  if (pf) {
    pf.classList.remove("running");
    void pf.offsetWidth;
    pf.classList.add("running");
  }
  restartHeroTimer();
};

window.stepHeroSlide = function (delta) {
  window.setHeroSlide(heroSlideIdx + delta);
};

window.setPassStage = async function (passId, stage, label) {
  try {
    await api(`/api/passes/${passId}/stage`, {
      method: "POST",
      body: JSON.stringify({ stage }),
    });
    showToast(`Stage updated to "${label}"`);
    await loadDashboard();
  } catch (err) {
    showToast(err.message, true);
  }
};

function restartHeroTimer() {
  if (heroSlideTimer) {
    clearInterval(heroSlideTimer);
    heroSlideTimer = null;
  }
  if (heroSlideCount <= 1) return;
  heroSlideTimer = setInterval(() => {
    if (!heroSlidePaused && state.activeTab === "dashboard") {
      heroSlideIdx = (heroSlideIdx + 1) % heroSlideCount;
      const track = document.getElementById("heroTrack");
      if (track) track.style.transform = `translateX(-${heroSlideIdx * 100}%)`;
      document.querySelectorAll(".hero-tab-btn").forEach((b, i) => {
        b.classList.toggle("active", i === heroSlideIdx);
      });
    }
  }, 5500);
}

function renderHeroCard(data) {
  const host = document.getElementById("dashboardHero");
  if (!host) return;
  const k = data.kpis;
  const rgpFocus = (data.overdue_list && data.overdue_list[0])
    || (data.pending_list && data.pending_list[0])
    || (data.recent_passes || []).find((p) => p.pass_type === "RGP");
  const nrgpFocus = data.latest_nrgp
    || (data.recent_passes || []).find((p) => p.pass_type === "NRGP");

  const slides = [];
  if (rgpFocus) slides.push({ label: "RGP", html: buildSingleHeroHtml(rgpFocus, "RGP") });
  if (nrgpFocus) slides.push({ label: "NRGP", html: buildSingleHeroHtml(nrgpFocus, "NRGP") });

  if (!slides.length) {
    heroSlideCount = 0;
    if (heroSlideTimer) clearInterval(heroSlideTimer);
    host.innerHTML = `
      <article class="hero-card">
        <div class="hero-top">
          <span class="hero-label">RGP / NRGP Control Center</span>
          <span class="hero-badge-right">All Clear</span>
        </div>
        <div class="hero-route">
          <div class="hero-endpoint"><small>Total Passes</small><b>${k.total_passes}</b><span>${k.rgp_count} RGP &bull; ${k.nrgp_count} NRGP</span></div>
          <div class="hero-center"><div class="hero-big-num">0</div><div class="hero-big-label">Pending Returns</div></div>
          <div class="hero-endpoint right"><small>Total Value</small><b>${fmtMoney(k.total_outward_value)}</b><span>Outward material value</span></div>
        </div>
      </article>`;
    return;
  }

  heroSlideCount = slides.length;
  heroSlideIdx = heroSlideIdx % heroSlideCount;

  const controlsHtml = slides.length > 1
    ? `
      <div class="hero-carousel-controls" role="tablist" aria-label="Switch Gate Pass Card">
        ${slides.map((s, i) => `<button type="button" class="hero-tab-btn ${i === heroSlideIdx ? "active" : ""}" onclick="setHeroSlide(${i})">${s.label}</button>`).join("")}
      </div>
      <button type="button" class="hero-nav-arrow prev" onclick="stepHeroSlide(-1)" aria-label="Previous pass">&#8249;</button>
      <button type="button" class="hero-nav-arrow next" onclick="stepHeroSlide(1)" aria-label="Next pass">&#8250;</button>
      <div class="hero-progress-bar"><div class="hero-progress-fill running" id="heroProgressFill"></div></div>
    `
    : "";

  host.innerHTML = `
    <div class="hero-carousel" id="heroCarousel">
      ${controlsHtml}
      <div class="hero-track" id="heroTrack" style="transform:translateX(-${heroSlideIdx * 100}%)">
        ${slides.map((s) => `<div class="hero-slide">${s.html}</div>`).join("")}
      </div>
    </div>`;

  const carouselEl = document.getElementById("heroCarousel");
  if (carouselEl) {
    carouselEl.addEventListener("mouseenter", () => { heroSlidePaused = true; });
    carouselEl.addEventListener("mouseleave", () => { heroSlidePaused = false; });
  }
  restartHeroTimer();
}

async function loadDashboard() {
  try {
    const data = await api("/api/dashboard");
    const k = data.kpis;
    document.getElementById("navPendingBadge").textContent = k.pending_rgp_count;
    const bellBadge = document.getElementById("sideBellBadge");
    if (bellBadge) bellBadge.textContent = k.pending_rgp_count;

    renderHeroCard(data);

    const trend = data.monthly_trend || [];
    const rgpSeries = trend.map((m) => Number(m.rgp || 0));
    const nrgpSeries = trend.map((m) => Number(m.nrgp || 0));
    const totalSeries = trend.map((m) => Number(m.rgp || 0) + Number(m.nrgp || 0));
    const valSeries = trend.map((m) => Number(m.value || 0));

    const partnerStatusWrap = document.getElementById("partnerStatusCardWrap");
    if (partnerStatusWrap) {
      const totalPartners = k.party_count ?? 0;
      const rgpCount = k.rgp_count ?? 0;
      const nrgpCount = k.nrgp_count ?? 0;
      const partnerWave = [1, 2, 3, 3, Math.max(1, totalPartners - 1), totalPartners];
      partnerStatusWrap.innerHTML = `
        <div class="status-pair-grid">
          <div class="card rgp-status-card partner-status-card">
            <div class="card-head rgp-status-head">
              <h2 class="card-title">Partner RGP / NRGP Status</h2>
              <p class="card-desc">Total saved partners with returnable and non-returnable gate passes</p>
              <span class="rgp-status-head-spacer" aria-hidden="true"></span>
            </div>
            <div class="rgp-status-split">
              <button type="button" class="rgp-status-item is-total" data-dash-tile="partner_total" onclick="selectDashboardTile('partner_total', this)">
                <div class="rgp-status-label">
                  <span class="rgp-status-dot total"></span>
                  <span>Total Partners</span>
                </div>
                <div class="rgp-status-val">${totalPartners}</div>
                <div class="rgp-status-spark">${buildSparklineSvg(partnerWave, false, "st_blue")}</div>
                <div class="rgp-status-meta">Active vendors &amp; parties</div>
              </button>
              <div class="rgp-status-divider" aria-hidden="true"></div>
              <button type="button" class="rgp-status-item is-open" data-dash-tile="partner_open" onclick="selectDashboardTile('partner_open', this)">
                <div class="rgp-status-label">
                  <span class="rgp-status-dot open"></span>
                  <span>Open / In</span>
                </div>
                <div class="rgp-status-val">${rgpCount}</div>
                <div class="rgp-status-spark">${buildSparklineSvg(rgpSeries, false, "st_red")}</div>
                <div class="rgp-status-meta">${k.pending_rgp_count} open &bull; ${k.returned_rgp_count} closed</div>
              </button>
              <div class="rgp-status-divider" aria-hidden="true"></div>
              <button type="button" class="rgp-status-item is-close" data-dash-tile="partner_close" onclick="selectDashboardTile('partner_close', this)">
                <div class="rgp-status-label">
                  <span class="rgp-status-dot close"></span>
                  <span>Close / Out</span>
                </div>
                <div class="rgp-status-val">${nrgpCount}</div>
                <div class="rgp-status-spark">${buildSparklineSvg(nrgpSeries, false, "st_green")}</div>
                <div class="rgp-status-meta">${k.nrgp_open_count ?? 0} open &bull; ${k.nrgp_closed_count ?? 0} closed</div>
              </button>
            </div>
          </div>
        </div>
      `;
    }

    const rgpStatusWrap = document.getElementById("rgpStatusCardWrap");
    if (rgpStatusWrap) {
      const rgpTotal = k.rgp_count ?? (Number(k.pending_rgp_count || 0) + Number(k.returned_rgp_count || 0));
      const nrgpOpen = k.nrgp_open_count ?? 0;
      const nrgpClosed = k.nrgp_closed_count ?? 0;
      const nrgpTotal = k.nrgp_count ?? (Number(nrgpOpen) + Number(nrgpClosed));
      const rgpOpenWave = [1, 2, 1, 3, Math.max(1, k.pending_rgp_count - 1), k.pending_rgp_count];
      const rgpCloseWave = [0, 1, 1, 2, Math.max(1, k.returned_rgp_count - 1), k.returned_rgp_count];
      const nrgpOpenWave = [1, 1, 2, 1, Math.max(1, nrgpOpen), nrgpOpen];
      const nrgpCloseWave = [0, 1, 2, 2, Math.max(1, nrgpClosed - 1), nrgpClosed];
      rgpStatusWrap.innerHTML = `
        <div class="status-pair-grid">
          <div class="card rgp-status-card">
            <div class="card-head rgp-status-head">
              <h2 class="card-title">RGP Status</h2>
              <p class="card-desc">Total, open and closed returnable gate passes</p>
              <span class="rgp-status-head-spacer" aria-hidden="true"></span>
            </div>
            <div class="rgp-status-split">
              <button type="button" class="rgp-status-item is-total" data-dash-tile="rgp_total" onclick="selectDashboardTile('rgp_total', this)">
                <div class="rgp-status-label">
                  <span class="rgp-status-dot total"></span>
                  <span>Total</span>
                </div>
                <div class="rgp-status-val">${rgpTotal}</div>
                <div class="rgp-status-spark">${buildSparklineSvg(rgpSeries, false, "st_blue")}</div>
                <div class="rgp-status-meta">All RGP passes</div>
              </button>
              <div class="rgp-status-divider" aria-hidden="true"></div>
              <button type="button" class="rgp-status-item is-open" data-dash-tile="rgp_open" onclick="selectDashboardTile('rgp_open', this)">
                <div class="rgp-status-label">
                  <span class="rgp-status-dot open"></span>
                  <span>Open</span>
                </div>
                <div class="rgp-status-val">${k.pending_rgp_count}</div>
                <div class="rgp-status-spark">${buildSparklineSvg(rgpOpenWave, false, "st_red")}</div>
                <div class="rgp-status-meta">${k.overdue_rgp_count > 0 ? `${k.overdue_rgp_count} overdue` : "Pending inward return"}</div>
              </button>
              <div class="rgp-status-divider" aria-hidden="true"></div>
              <button type="button" class="rgp-status-item is-close" data-dash-tile="rgp_close" onclick="selectDashboardTile('rgp_close', this)">
                <div class="rgp-status-label">
                  <span class="rgp-status-dot close"></span>
                  <span>Close</span>
                </div>
                <div class="rgp-status-val">${k.returned_rgp_count}</div>
                <div class="rgp-status-spark">${buildSparklineSvg(rgpCloseWave, false, "st_green")}</div>
                <div class="rgp-status-meta">Returned &amp; closed</div>
              </button>
            </div>
          </div>

          <div class="card rgp-status-card">
            <div class="card-head rgp-status-head">
              <h2 class="card-title">NRGP Status</h2>
              <p class="card-desc">Total, open and closed non-returnable gate passes</p>
              <span class="rgp-status-head-spacer" aria-hidden="true"></span>
            </div>
            <div class="rgp-status-split">
              <button type="button" class="rgp-status-item is-total" data-dash-tile="nrgp_total" onclick="selectDashboardTile('nrgp_total', this)">
                <div class="rgp-status-label">
                  <span class="rgp-status-dot total"></span>
                  <span>Total</span>
                </div>
                <div class="rgp-status-val">${nrgpTotal}</div>
                <div class="rgp-status-spark">${buildSparklineSvg(nrgpSeries, false, "st_blue")}</div>
                <div class="rgp-status-meta">All NRGP passes</div>
              </button>
              <div class="rgp-status-divider" aria-hidden="true"></div>
              <button type="button" class="rgp-status-item is-open" data-dash-tile="nrgp_open" onclick="selectDashboardTile('nrgp_open', this)">
                <div class="rgp-status-label">
                  <span class="rgp-status-dot open"></span>
                  <span>Open</span>
                </div>
                <div class="rgp-status-val">${nrgpOpen}</div>
                <div class="rgp-status-spark">${buildSparklineSvg(nrgpOpenWave, false, "st_red")}</div>
                <div class="rgp-status-meta">In dispatch process</div>
              </button>
              <div class="rgp-status-divider" aria-hidden="true"></div>
              <button type="button" class="rgp-status-item is-close" data-dash-tile="nrgp_close" onclick="selectDashboardTile('nrgp_close', this)">
                <div class="rgp-status-label">
                  <span class="rgp-status-dot close"></span>
                  <span>Close</span>
                </div>
                <div class="rgp-status-val">${nrgpClosed}</div>
                <div class="rgp-status-spark">${buildSparklineSvg(nrgpCloseWave, false, "st_green")}</div>
                <div class="rgp-status-meta">Dispatched &amp; closed</div>
              </button>
            </div>
          </div>
        </div>
      `;
    }

    // Load default or last-selected tile in the right-side detail panel
    const activeTile = state.selectedDashboardTile || "rgp_total";
    const activeBtn = document.querySelector(`[data-dash-tile="${activeTile}"]`);
    selectDashboardTile(activeTile, activeBtn);

  } catch (err) {
    showToast(err.message, true);
  }
}

window.selectDashboardTile = async function (key, btnEl) {
  state.selectedDashboardTile = key;
  document.querySelectorAll("[data-dash-tile]").forEach((b) => b.classList.remove("is-selected"));
  if (btnEl) btnEl.classList.add("is-selected");

  const panel = document.getElementById("dashboardDetailPanel");
  if (!panel) return;

  const meta = {
    rgp_total: { title: "RGP — Total Passes", sub: "All returnable gate passes", tone: "total", tab: "passes", ptype: "RGP", status: "ALL" },
    rgp_open: { title: "RGP — Open Passes", sub: "Pending inward return / overdue", tone: "open", tab: "passes", ptype: "RGP", status: "PENDING_RGP" },
    rgp_close: { title: "RGP — Closed Passes", sub: "Returned & closed RGP entries", tone: "close", tab: "passes", ptype: "RGP", status: "Returned" },
    nrgp_total: { title: "NRGP — Total Passes", sub: "All non-returnable gate passes", tone: "total", tab: "passes", ptype: "NRGP", status: "ALL" },
    nrgp_open: { title: "NRGP — Open Passes", sub: "In dispatch process", tone: "open", tab: "passes", ptype: "NRGP", status: "ALL" },
    nrgp_close: { title: "NRGP — Closed Passes", sub: "Dispatched & closed NRGP entries", tone: "close", tab: "passes", ptype: "NRGP", status: "Dispatched" },
    partner_total: { title: "All Partners / Vendors", sub: "Saved parties in GateFlow ERP", tone: "total", tab: "parties", ptype: "ALL", status: "ALL" },
    partner_open: { title: "Partner — Open / In (RGP)", sub: "Returnable gate passes by partner", tone: "open", tab: "passes", ptype: "RGP", status: "ALL" },
    partner_close: { title: "Partner — Close / Out (NRGP)", sub: "Non-returnable gate passes by partner", tone: "close", tab: "passes", ptype: "NRGP", status: "ALL" },
  }[key] || { title: "Details", sub: "", tone: "total", tab: "passes", ptype: "ALL", status: "ALL" };

  panel.innerHTML = `<div class="ddp-head"><div><h3 class="ddp-title">${esc(meta.title)}</h3><p class="ddp-sub">Loading...</p></div></div>`;

  try {
    if (key === "partner_total") {
      const res = await api("/api/parties");
      const parties = res.parties || [];
      const rowsHtml = parties.length
        ? parties.map((p) => `
          <div class="ddp-row" onclick="switchTab('parties')">
            <div class="ddp-row-main">
              <div class="ddp-row-title">${esc(p.name)}</div>
              <div class="ddp-row-sub">${esc(p.gstin || "-")} &bull; ${esc(p.phone || "-")}</div>
            </div>
            <div class="ddp-row-right">
              <div class="ddp-amount">${fmtMoney(p.total_value || 0)}</div>
              <span class="ddp-count-pill">${p.pass_count || 0} passes</span>
            </div>
          </div>`).join("")
        : `<div class="empty-state">No partners saved yet.</div>`;

      panel.innerHTML = `
        <div class="ddp-head">
          <div class="ddp-title-wrap">
            <span class="rgp-status-dot ${meta.tone}"></span>
            <div>
              <h3 class="ddp-title">${esc(meta.title)}</h3>
              <p class="ddp-sub">${esc(meta.sub)}</p>
            </div>
          </div>
          <div style="display:flex;align-items:center;gap:8px;">
            <span class="ddp-count-pill ${meta.tone}">${parties.length}</span>
            <button type="button" class="btn btn-secondary btn-sm" onclick="switchTab('parties')">Full Page &rarr;</button>
          </div>
        </div>
        <div class="ddp-list">${rowsHtml}</div>`;
      return;
    }

    const qs = new URLSearchParams();
    if (meta.ptype !== "ALL") qs.set("pass_type", meta.ptype);
    if (meta.status !== "ALL") qs.set("status", meta.status);
    const res = await api(`/api/passes?${qs.toString()}`);
    let rows = res.passes || [];
    if (key === "nrgp_open") {
      rows = rows.filter((r) => (r.effective_status || "") !== "Dispatched" && (r.effective_status || "") !== "Cancelled");
    }

    const rowsHtml = rows.length
      ? rows.map((r) => {
          const st = r.effective_status || r.status || "Open";
          const stCls = /overdue/i.test(st) ? "open" : /return|dispatch/i.test(st) ? "close" : "total";
          return `
            <div class="ddp-row" onclick="openViewModal(${r.id})">
              <div class="ddp-row-main">
                <div class="ddp-row-title mono">${esc(r.pass_no)} &bull; ${esc(r.party_name || "-")}</div>
                <div class="ddp-row-sub">${esc(r.issue_date || "-")}${r.department ? ` &bull; ${esc(r.department)}` : ""}${r.purpose ? ` &bull; ${esc(r.purpose)}` : ""}</div>
              </div>
              <div class="ddp-row-right">
                <div class="ddp-amount">${fmtMoney(r.total_value || 0)}</div>
                <span class="ddp-count-pill ${stCls}">${esc(st)}</span>
              </div>
            </div>`;
        }).join("")
      : `<div class="empty-state">No records found in this category.</div>`;

    const jumpJs = `state.passFilters.pass_type='${meta.ptype}';state.passFilters.status='${meta.status}';document.getElementById('passStatusFilter').value='${meta.status}';document.querySelectorAll('#passTypeSegments .seg-btn').forEach(x=>x.classList.toggle('active',x.dataset.type==='${meta.ptype}'));switchTab('passes');`;
    panel.innerHTML = `
      <div class="ddp-head">
        <div class="ddp-title-wrap">
          <span class="rgp-status-dot ${meta.tone}"></span>
          <div>
            <h3 class="ddp-title">${esc(meta.title)}</h3>
            <p class="ddp-sub">${esc(meta.sub)}</p>
          </div>
        </div>
        <div style="display:flex;align-items:center;gap:8px;">
          <span class="ddp-count-pill ${meta.tone}">${rows.length}</span>
          <button type="button" class="btn btn-secondary btn-sm" onclick="${jumpJs}">Full Page &rarr;</button>
        </div>
      </div>
      <div class="ddp-list">${rowsHtml}</div>`;
  } catch (err) {
    panel.innerHTML = `<div class="empty-state">${esc(err.message)}</div>`;
  }
};

function buildHeartbeatPath(values, baseY, amp, w, maxVal) {
  const n = Math.max(2, values.length);
  const segW = w / n;
  let d = `M 0 ${baseY}`;
  for (let i = 0; i < n; i++) {
    const val = Number(values[i] || 0);
    const ratio = val > 0 ? Math.max(0.28, val / Math.max(1, maxVal)) : 0.08;
    const peak = amp * ratio;
    const sx = i * segW;
    // Classic ECG heartbeat wave (P -> Q -> R spike -> S dip -> T wave -> baseline)
    const x1 = (sx + segW * 0.18).toFixed(1);
    const x2 = (sx + segW * 0.28).toFixed(1);
    const x3 = (sx + segW * 0.38).toFixed(1);
    const x4 = (sx + segW * 0.46).toFixed(1);
    const x5 = (sx + segW * 0.55).toFixed(1);
    const x6 = (sx + segW * 0.68).toFixed(1);
    const x7 = (sx + segW * 0.78).toFixed(1);
    const xEnd = (sx + segW).toFixed(1);
    const pY = (baseY - peak * 0.18).toFixed(1);
    const qY = (baseY + peak * 0.16).toFixed(1);
    const rY = (baseY - peak).toFixed(1);
    const sY = (baseY + peak * 0.34).toFixed(1);
    const tY = (baseY - peak * 0.26).toFixed(1);
    d += ` L ${x1} ${baseY} L ${x2} ${pY} L ${x3} ${baseY} L ${x4} ${qY} L ${x5} ${rY} L ${x6} ${sY} L ${x7} ${tY} L ${xEnd} ${baseY}`;
  }
  return d;
}

function renderMonthlyChart(months) {
  const wrap = document.getElementById("monthlyChartWrap");
  if (!months.length) {
    wrap.innerHTML = `<div class="empty-state">No monthly data yet.</div>`;
    return;
  }
  const maxVal = Math.max(1, ...months.map((m) => Math.max(Number(m.rgp || 0), Number(m.nrgp || 0))));
  const w = 720;
  const rgpValues = months.map((m) => Number(m.rgp || 0));
  const nrgpValues = months.map((m) => Number(m.nrgp || 0));

  const rgpPath = buildHeartbeatPath(rgpValues, 92, 66, w, maxVal);
  const nrgpPath = buildHeartbeatPath(nrgpValues, 158, 48, w, maxVal);

  const monthLabels = months
    .map((m) => {
      const shortLbl = String(m.label || "").split(" ")[0] || m.label;
      return `
        <div class="ecg-month-chip" title="${esc(m.label)} — RGP: ${m.rgp}, NRGP: ${m.nrgp}">
          <span>${esc(shortLbl)}</span>
          <span class="ecg-val-sub">
            <span style="color:#16a34a">${m.rgp}</span> / <span style="color:#dc2626">${m.nrgp}</span>
          </span>
        </div>`;
    })
    .join("");

  wrap.innerHTML = `
    <div class="ecg-wrap">
      <div class="ecg-scanner"></div>
      <svg class="ecg-svg" viewBox="0 0 ${w} 200" preserveAspectRatio="none">
        <defs>
          <linearGradient id="ecgAreaG" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="rgba(22,163,74,0.18)"/>
            <stop offset="100%" stop-color="rgba(22,163,74,0)"/>
          </linearGradient>
          <linearGradient id="ecgAreaR" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="rgba(220,38,38,0.14)"/>
            <stop offset="100%" stop-color="rgba(220,38,38,0)"/>
          </linearGradient>
        </defs>
        <path d="${rgpPath} L ${w} 118 L 0 118 Z" fill="url(#ecgAreaG)"/>
        <path d="${rgpPath}" class="ecg-line-green"/>
        <path d="${nrgpPath} L ${w} 184 L 0 184 Z" fill="url(#ecgAreaR)"/>
        <path d="${nrgpPath}" class="ecg-line-red"/>
      </svg>
    </div>
    <div class="ecg-months">${monthLabels}</div>
  `;
}

function renderStatusBreakdown(counts, total) {
  const el = document.getElementById("statusBreakdown");
  const order = [
    ["Overdue", "#dc2626"],
    ["Open", "#d97706"],
    ["Partial Return", "#0284c7"],
    ["Returned", "#16a34a"],
    ["Dispatched", "#4f46e5"],
    ["Cancelled", "#64748b"],
  ];
  const denom = Math.max(1, total);
  el.innerHTML = order
    .map(([label, color]) => {
      const cnt = counts[label] || 0;
      const pct = Math.round((cnt / denom) * 100);
      return `
        <div class="sbar-row">
          <div class="sbar-top">
            <span>${label}</span>
            <span class="mono">${cnt} (${pct}%)</span>
          </div>
          <div class="sbar-track">
            <div class="sbar-fill" style="width:${pct}%;background:${color}"></div>
          </div>
        </div>
      `;
    })
    .join("");
}

function renderPendingDashboardTable(rows) {
  const el = document.getElementById("pendingReturnsTable");
  if (!rows.length) {
    el.innerHTML = `<div class="empty-state">All RGP gate passes have been returned.</div>`;
    return;
  }
  el.innerHTML = rows
    .slice(0, 5)
    .map((r) => {
      const dt = fmtDateTile(r.expected_return_date);
      const pill = r.effective_status === "Overdue"
        ? `<span class="badge badge-overdue">&bull; ${r.overdue_days}d overdue</span>`
        : `<span class="badge badge-dispatched">&bull; ${fmtQty(r.pending_qty)} pend</span>`;
      const subDetail = r.purpose || r.department;
      return `
        <div class="aviro-row" onclick="openReturnModal(${r.id})" title="Click to record inward return">
          <div class="date-tile"><b>${esc(dt.day)}</b><span>${esc(dt.mon)}</span></div>
          <div class="row-body">
            <div class="row-title">${esc(r.party_name)}</div>
            <div class="row-sub">${esc(r.pass_no)}${subDetail ? ` &bull; ${esc(subDetail)}` : ""}</div>
          </div>
          <div class="row-right">${pill}</div>
        </div>`;
    })
    .join("");
}

function renderRecentDashboardTable(rows) {
  const el = document.getElementById("recentPassesTable");
  if (!rows.length) {
    el.innerHTML = `<div class="empty-state">No gate passes created yet.</div>`;
    return;
  }
  el.innerHTML = rows
    .slice(0, 5)
    .map(
      (r) => `
        <div class="aviro-row" onclick="openViewModal(${r.id})" title="Click to view challan details">
          <div class="ico-circle ${r.pass_type === "RGP" ? "rgp" : "nrgp"}">${esc(r.pass_type)}</div>
          <div class="row-body">
            <div class="row-title">${esc(r.party_name)}</div>
            <div class="row-sub">${esc(r.pass_no)} &bull; ${esc(r.issue_date)}</div>
          </div>
          <div class="row-right">
            <div class="row-val">${fmtMoney(r.total_value)}</div>
            ${statusBadge(r.effective_status, r.overdue_days)}
          </div>
        </div>`
    )
    .join("");
}

function renderAuditLogs(logs) {
  const el = document.getElementById("auditLogList");
  if (!logs.length) {
    el.innerHTML = `<div class="empty-state">No audit logs recorded.</div>`;
    return;
  }
  el.innerHTML = logs
    .map(
      (l) => `
      <div class="audit-row">
        <div><span class="badge">${esc(l.action)}</span> &nbsp;${esc(l.details)}</div>
        <div class="cell-sub mono">${esc(l.created_at)}</div>
      </div>`
    )
    .join("");
}

// ---------------- Gate Passes Register ----------------
async function loadPassesRegister() {
  try {
    const qs = buildFilterQS(state.passFilters);
    const data = await api(`/api/passes?${qs}`);
    const rows = data.passes || [];
    document.getElementById("registerCountLabel").textContent = `Showing ${rows.length} gate pass record(s)`;

    const wrap = document.getElementById("passesRegisterTable");
    if (!rows.length) {
      wrap.innerHTML = `<div class="empty-state">No gate passes match the selected filters.</div>`;
      return;
    }

    wrap.innerHTML = `
      <table class="erp-table">
        <thead>
          <tr>
            <th>Pass No</th>
            <th>Type</th>
            <th>Issue Date</th>
            <th>Exp. Return</th>
            <th>Party / Vendor</th>
            <th>Dept / Vehicle</th>
            <th class="num">Qty (Pend)</th>
            <th class="num">Value</th>
            <th>Status</th>
            <th class="num">Actions</th>
          </tr>
        </thead>
        <tbody>
          ${rows
        .map((r) => {
          const canReturn = r.pass_type === "RGP" && r.effective_status !== "Returned" && r.effective_status !== "Cancelled";
          return `
              <tr>
                <td class="mono">
                  <a href="#" onclick="openViewModal(${r.id});return false;" style="color:inherit;font-weight:650;text-decoration:none;">${esc(r.pass_no)}</a>
                  <div class="cell-sub">${esc(r.po_reference || "")}</div>
                </td>
                <td>${typeBadge(r.pass_type)}</td>
                <td class="mono">${esc(r.issue_date)}</td>
                <td class="mono">${esc(r.expected_return_date || "-")}</td>
                <td>
                  <div class="cell-main">${esc(r.party_name)}</div>
                  <div class="cell-sub">${esc(r.purpose || "-")}</div>
                </td>
                <td>
                  <div>${esc(r.department || "-")}</div>
                  <div class="cell-sub mono">${esc(r.vehicle_no || "")}</div>
                </td>
                <td class="num">
                  ${fmtQty(r.total_qty)}
                  ${r.pass_type === "RGP" ? `<div class="cell-sub">Pend: ${fmtQty(r.pending_qty)}</div>` : ""}
                </td>
                <td class="num">${fmtMoney(r.total_value)}</td>
                <td>${statusBadge(r.effective_status, r.overdue_days)}</td>
                <td class="num">
                  <div class="row-actions">
                    <button class="act-btn" onclick="openViewModal(${r.id})">View</button>
                    ${canReturn ? `<button class="act-btn" onclick="openReturnModal(${r.id})">Return</button>` : ""}
                    <button class="act-btn" onclick="downloadChallanPdf(${r.id})">PDF</button>
                  </div>
                </td>
              </tr>`;
        })
        .join("")}
        </tbody>
      </table>
    `;
  } catch (err) {
    showToast(err.message, true);
  }
}

// ---------------- Create / Edit Gate Pass ----------------
const INDIAN_STATES = [
  ["Jammu and Kashmir", "01"],
  ["Himachal Pradesh", "02"],
  ["Punjab", "03"],
  ["Chandigarh", "04"],
  ["Uttarakhand", "05"],
  ["Haryana", "06"],
  ["Delhi", "07"],
  ["Rajasthan", "08"],
  ["Uttar Pradesh", "09"],
  ["Bihar", "10"],
  ["Sikkim", "11"],
  ["Arunachal Pradesh", "12"],
  ["Nagaland", "13"],
  ["Manipur", "14"],
  ["Mizoram", "15"],
  ["Tripura", "16"],
  ["Meghalaya", "17"],
  ["Assam", "18"],
  ["West Bengal", "19"],
  ["Jharkhand", "20"],
  ["Odisha", "21"],
  ["Chhattisgarh", "22"],
  ["Madhya Pradesh", "23"],
  ["Gujarat", "24"],
  ["Dadra and Nagar Haveli and Daman and Diu", "26"],
  ["Maharashtra", "27"],
  ["Karnataka", "29"],
  ["Goa", "30"],
  ["Lakshadweep", "31"],
  ["Kerala", "32"],
  ["Tamil Nadu", "33"],
  ["Puducherry", "34"],
  ["Andaman and Nicobar Islands", "35"],
  ["Telangana", "36"],
  ["Andhra Pradesh", "37"],
  ["Ladakh", "38"],
];

function populateStateOptions() {
  const sel = document.getElementById("fPartyStateName");
  if (!sel || sel.options.length > 2) return;
  sel.innerHTML =
    `<option value="">-- Select State --</option>` +
    INDIAN_STATES.map(([name, code]) => `<option value="${esc(name)}" data-code="${code}">${esc(name)}</option>`).join("");
}

function syncStateCodeFromName() {
  const sel = document.getElementById("fPartyStateName");
  const codeInp = document.getElementById("fPartyStateCode");
  if (!sel || !codeInp) return;
  const match = INDIAN_STATES.find(([name]) => name.toLowerCase() === String(sel.value || "").trim().toLowerCase());
  codeInp.value = match ? match[1] : "";
}

function syncStateFromGstin(gstin) {
  const code = String(gstin || "").trim().slice(0, 2);
  if (!/^\d{2}$/.test(code)) return;
  const match = INDIAN_STATES.find(([, c]) => c === code);
  const sel = document.getElementById("fPartyStateName");
  const codeInp = document.getElementById("fPartyStateCode");
  if (match && sel && codeInp) {
    sel.value = match[0];
    codeInp.value = match[1];
  }
}

function applyPartyFields(party) {
  document.getElementById("fPartyId").value = party.id;
  document.getElementById("fPartyName").value = party.name || "";
  document.getElementById("fPartyAddress").value = party.address || "";
  document.getElementById("fPartyGstin").value = party.gstin || "";
  document.getElementById("fPartyEmail").value = party.email || "";
  document.getElementById("fPartyKindAttend").value = party.contact_person || "";
  document.getElementById("fPartyPhone").value = party.phone || "";
  populateStateOptions();
  syncStateFromGstin(party.gstin || "");
  document.getElementById("fSaveParty").checked = false;
}

async function refreshPartiesCache() {
  populateStateOptions();
  const res = await api("/api/parties");
  state.parties = res.parties || [];
  const dl = document.getElementById("partnerOptionsList");
  if (dl) {
    dl.innerHTML = state.parties
      .map((p) => `<option value="${esc(p.name)}">${esc(p.gstin || p.party_type || "Partner")}</option>`)
      .join("");
  }
  const gstDl = document.getElementById("partnerGstinList");
  if (gstDl) {
    gstDl.innerHTML = state.parties
      .filter((p) => (p.gstin || "").trim())
      .map((p) => `<option value="${esc(p.gstin)}">${esc(p.name)}</option>`)
      .join("");
  }
}

function setFormType(ptype, fetchNumber = true) {
  state.formType = ptype;
  document.querySelectorAll("#formTypeSegments .seg-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.ftype === ptype);
  });
  document.getElementById("expReturnField").style.display = ptype === "RGP" ? "flex" : "none";
  const expInp = document.getElementById("fExpReturnDate");
  if (expInp) expInp.required = ptype === "RGP";
  if (fetchNumber && !document.getElementById("passFormId").value) {
    api(`/api/passes/next-number?type=${ptype}`).then((res) => {
      document.getElementById("fPassNo").value = res.pass_no;
    });
  }
}

function renderItemEditorRows() {
  const tbody = document.getElementById("itemRowsBody");
  tbody.innerHTML = state.formItems
    .map(
      (it, idx) => `
      <tr>
        <td><input type="text" value="${esc(it.item_code)}" oninput="updateFormItem(${idx}, 'item_code', this.value)" placeholder="Code" /></td>
        <td><input type="text" value="${esc(it.item_name)}" oninput="updateFormItem(${idx}, 'item_name', this.value)" placeholder="Item name *" required /></td>
        <td><input type="text" value="${esc(it.hsn_sac)}" oninput="updateFormItem(${idx}, 'hsn_sac', this.value)" placeholder="HSN" /></td>
        <td><input type="text" value="${esc(it.unit)}" oninput="updateFormItem(${idx}, 'unit', this.value)" placeholder="PCS" /></td>
        <td><input type="number" step="any" min="0.01" value="${it.qty}" oninput="updateFormItem(${idx}, 'qty', this.value)" required /></td>
        <td><input type="number" step="any" min="0" value="${it.rate}" oninput="updateFormItem(${idx}, 'rate', this.value)" /></td>
        <td class="num mono" id="rowAmt-${idx}">${fmtMoney((Number(it.qty) || 0) * (Number(it.rate) || 0))}</td>
        <td><input type="text" value="${esc(it.remarks)}" oninput="updateFormItem(${idx}, 'remarks', this.value)" placeholder="Note" /></td>
        <td class="num"><button type="button" class="icon-btn" onclick="removeFormItem(${idx})" title="Remove">&times;</button></td>
      </tr>`
    )
    .join("");
  recalcFormTotals();
}

window.updateFormItem = function (idx, field, val) {
  state.formItems[idx][field] = field === "qty" || field === "rate" ? Number(val || 0) : val;
  if (field === "qty" || field === "rate") {
    const amtEl = document.getElementById(`rowAmt-${idx}`);
    if (amtEl) {
      amtEl.textContent = fmtMoney((Number(state.formItems[idx].qty) || 0) * (Number(state.formItems[idx].rate) || 0));
    }
    recalcFormTotals();
  }
};

window.removeFormItem = function (idx) {
  if (state.formItems.length <= 1) {
    showToast("At least one item row is required", true);
    return;
  }
  state.formItems.splice(idx, 1);
  renderItemEditorRows();
};

function recalcFormTotals() {
  const totalQty = state.formItems.reduce((s, it) => s + (Number(it.qty) || 0), 0);
  const grandTotal = state.formItems.reduce((s, it) => s + (Number(it.qty) || 0) * (Number(it.rate) || 0), 0);
  document.getElementById("formTotalSummary").textContent = `${state.formItems.length} Item(s) • Total Qty: ${fmtQty(totalQty)}`;
  document.getElementById("formGrandTotal").textContent = fmtMoney(grandTotal);
}

const DEPT_OPTIONS = [
  "Design",
  "Accountant and Admin Maintenance",
  "Production",
  "Store",
  "Assembly",
];

function syncDepartmentOtherVisibility(focusOther = false) {
  const sel = document.getElementById("fDepartment");
  const wrap = document.getElementById("fDepartmentOtherWrap");
  const otherInp = document.getElementById("fDepartmentOther");
  if (!sel || !wrap || !otherInp) return;
  const isOther = sel.value === "Other";
  wrap.style.display = isOther ? "block" : "none";
  otherInp.required = isOther;
  if (isOther && focusOther) {
    otherInp.focus();
  }
}

function setDepartmentValue(rawDept) {
  const sel = document.getElementById("fDepartment");
  const otherInp = document.getElementById("fDepartmentOther");
  if (!sel || !otherInp) return;
  const val = String(rawDept || "").trim();
  const matched = DEPT_OPTIONS.find((opt) => opt.toLowerCase() === val.toLowerCase());
  if (!val) {
    sel.value = "Design";
    otherInp.value = "";
  } else if (matched) {
    sel.value = matched;
    otherInp.value = "";
  } else {
    sel.value = "Other";
    otherInp.value = val;
  }
  syncDepartmentOtherVisibility(false);
}

function getDepartmentValue() {
  const sel = document.getElementById("fDepartment");
  const otherInp = document.getElementById("fDepartmentOther");
  if (!sel) return "";
  if (sel.value === "Other") {
    return (otherInp?.value || "").trim() || "Other";
  }
  return sel.value;
}

async function openNewPassModal() {
  await refreshPartiesCache();
  document.getElementById("passForm").reset();
  document.getElementById("passFormId").value = "";
  const scanStatusEl = document.getElementById("docScanStatus");
  if (scanStatusEl) {
    scanStatusEl.style.display = "none";
    scanStatusEl.innerHTML = "";
  }
  document.getElementById("passModalTitle").textContent = "Create New Gate Pass";
  document.getElementById("savePassSubmitBtn").textContent = "Save Gate Pass";
  document.getElementById("editStatusWrap").style.display = "none";
  document.getElementById("savePartyCheckWrap").style.display = "inline-flex";
  document.getElementById("fIssueDate").value = todayStr();
  setDepartmentValue("Design");

  const due = new Date();
  due.setDate(due.getDate() + 15);
  document.getElementById("fExpReturnDate").value = due.toISOString().slice(0, 10);

  state.formItems = [{ item_code: "", item_name: "", hsn_sac: "", unit: "PCS", qty: 1, rate: 0, remarks: "" }];
  renderItemEditorRows();
  setFormType("RGP", true);
  openModal("passModal");
}

window.openEditPassModal = async function (id) {
  try {
    await refreshPartiesCache();
    const gp = await api(`/api/passes/${id}`);
    document.getElementById("passFormId").value = gp.id;
    document.getElementById("passModalTitle").textContent = `Edit Gate Pass — ${gp.pass_no}`;
    document.getElementById("savePassSubmitBtn").textContent = "Update Gate Pass";
    document.getElementById("editStatusWrap").style.display = "flex";
    document.getElementById("passFormStatus").value = gp.status === "Cancelled" ? "Cancelled" : "Active";
    document.getElementById("savePartyCheckWrap").style.display = "none";

    setFormType(gp.pass_type, false);
    document.getElementById("fPassNo").value = gp.pass_no;
    document.getElementById("fIssueDate").value = gp.issue_date;
    document.getElementById("fExpReturnDate").value = gp.expected_return_date || "";
    setDepartmentValue(gp.department || "");
    document.getElementById("fConsumePerson").value = gp.consume_person || "";
    document.getElementById("fPartyId").value = gp.party_id || "";
    document.getElementById("fPartyName").value = gp.party_name || "";
    document.getElementById("fPartyAddress").value = gp.party_address || "";
    document.getElementById("fPartyGstin").value = gp.party_gstin || "";
    document.getElementById("fPartyEmail").value = gp.party_email || "";
    document.getElementById("fPartyKindAttend").value = gp.party_kind_attend || "";
    document.getElementById("fPartyPhone").value = gp.party_phone || "";
    document.getElementById("fPartyStateName").value = gp.party_state_name || "";
    document.getElementById("fPartyStateCode").value = gp.party_state_code || "";
    document.getElementById("fPurpose").value = gp.purpose || "";
    document.getElementById("fPoRef").value = gp.po_reference || "";
    document.getElementById("fVehicleNo").value = gp.vehicle_no || "";
    document.getElementById("fEwayNo").value = gp.eway_bill_no || "";
    document.getElementById("fDriverName").value = gp.driver_name || "";
    document.getElementById("fDriverPhone").value = gp.driver_phone || "";

    state.formItems = (gp.items || []).map((i) => ({
      id: i.id,
      item_code: i.item_code || "",
      item_name: i.item_name || "",
      hsn_sac: i.hsn_sac || "",
      unit: i.unit || "PCS",
      qty: Number(i.qty || 1),
      rate: Number(i.rate || 0),
      returned_qty: Number(i.returned_qty || 0),
      remarks: i.remarks || "",
    }));
    renderItemEditorRows();
    closeModal("viewModal");
    openModal("passModal");
  } catch (err) {
    showToast(err.message, true);
  }
};

async function submitPassForm(e) {
  e.preventDefault();
  const id = document.getElementById("passFormId").value;
  const cleanItems = state.formItems.filter((i) => String(i.item_name || "").trim() !== "");
  if (!cleanItems.length) {
    showToast("Please enter at least one item description", true);
    return;
  }

  const payload = {
    pass_type: state.formType,
    pass_no: document.getElementById("fPassNo").value.trim(),
    issue_date: document.getElementById("fIssueDate").value,
    expected_return_date: state.formType === "RGP" ? document.getElementById("fExpReturnDate").value : "",
    department: getDepartmentValue(),
    consume_person: document.getElementById("fConsumePerson").value.trim(),
    party_id: document.getElementById("fPartyId").value || null,
    party_name: document.getElementById("fPartyName").value.trim(),
    party_address: document.getElementById("fPartyAddress").value.trim(),
    party_gstin: document.getElementById("fPartyGstin").value.trim(),
    party_email: document.getElementById("fPartyEmail").value.trim(),
    party_kind_attend: document.getElementById("fPartyKindAttend").value.trim(),
    party_phone: document.getElementById("fPartyPhone").value.trim(),
    party_state_name: document.getElementById("fPartyStateName").value.trim(),
    party_state_code: document.getElementById("fPartyStateCode").value.trim(),
    save_party: !id && document.getElementById("fSaveParty").checked,
    purpose: document.getElementById("fPurpose").value.trim(),
    po_reference: document.getElementById("fPoRef").value.trim(),
    vehicle_no: document.getElementById("fVehicleNo").value.trim(),
    eway_bill_no: document.getElementById("fEwayNo").value.trim(),
    driver_name: document.getElementById("fDriverName").value.trim(),
    driver_phone: document.getElementById("fDriverPhone").value.trim(),
    prepared_by: "",
    approved_by: "",
    security_out_by: "",
    notes: "",
    status: id && document.getElementById("passFormStatus").value === "Cancelled" ? "Cancelled" : "Active",
    items: cleanItems,
  };

  try {
    if (id) {
      await api(`/api/passes/${id}`, { method: "PUT", body: JSON.stringify(payload) });
      showToast("Gate pass updated successfully");
    } else {
      await api("/api/passes", { method: "POST", body: JSON.stringify(payload) });
      showToast("Gate pass created successfully");
    }
    closeModal("passModal");
    refreshActiveView();
  } catch (err) {
    showToast(err.message, true);
  }
}

// ---------------- Return Recording ----------------
window.openReturnModal = async function (id) {
  try {
    const gp = await api(`/api/passes/${id}`);
    document.getElementById("returnPassId").value = gp.id;
    document.getElementById("returnModalTitle").textContent = `Record Inward Return — ${gp.pass_no}`;
    document.getElementById("returnModalSub").textContent = `${gp.party_name} • Issued ${gp.issue_date}`;
    document.getElementById("rDate").value = todayStr();
    document.getElementById("rChallanNo").value = "";
    document.getElementById("rReceivedBy").value = "Store Keeper";
    document.getElementById("rRemarks").value = "";

    const tbody = document.getElementById("returnItemsBody");
    tbody.innerHTML = (gp.items || [])
      .map((it) => {
        const pend = Math.max(0, Number(it.qty) - Number(it.returned_qty));
        return `
        <tr>
          <td>
            <div class="cell-main">${esc(it.item_name)}</div>
            <div class="cell-sub">${esc(it.item_code || "")} &bull; ${esc(it.unit)}</div>
          </td>
          <td class="num">${fmtQty(it.qty)}</td>
          <td class="num">${fmtQty(it.returned_qty)}</td>
          <td class="num"><strong>${fmtQty(pend)}</strong></td>
          <td>
            <input type="number" step="any" min="0" max="${pend}" class="ret-qty-input"
              data-item-id="${it.id}" data-pending="${pend}" value="${pend > 0 ? pend : 0}" ${pend <= 0 ? "disabled" : ""} />
          </td>
        </tr>`;
      })
      .join("");

    closeModal("viewModal");
    openModal("returnModal");
  } catch (err) {
    showToast(err.message, true);
  }
};

async function submitReturnForm(e) {
  e.preventDefault();
  const id = document.getElementById("returnPassId").value;
  const items = Array.from(document.querySelectorAll(".ret-qty-input"))
    .map((inp) => ({
      item_id: Number(inp.dataset.itemId),
      return_qty: Number(inp.value || 0),
    }))
    .filter((x) => x.return_qty > 0);

  if (!items.length) {
    showToast("Enter at least one return quantity", true);
    return;
  }

  try {
    await api(`/api/passes/${id}/return`, {
      method: "POST",
      body: JSON.stringify({
        return_date: document.getElementById("rDate").value,
        return_challan_no: document.getElementById("rChallanNo").value.trim(),
        received_by: document.getElementById("rReceivedBy").value.trim(),
        remarks: document.getElementById("rRemarks").value.trim(),
        items,
      }),
    });
    showToast("Inward return recorded");
    closeModal("returnModal");
    refreshActiveView();
  } catch (err) {
    showToast(err.message, true);
  }
}

// ---------------- View Challan Modal ----------------
window.openViewModal = async function (id) {
  try {
    const gp = await api(`/api/passes/${id}`);
    state.currentViewPass = gp;
    document.getElementById("viewModalTitle").textContent = `${gp.pass_no} — ${gp.pass_type === "RGP" ? "Returnable Gate Pass" : "Non-Returnable Gate Pass"}`;
    document.getElementById("viewModalSub").textContent = `Issued on ${gp.issue_date} • ${gp.party_name}`;

    const canReturn = gp.pass_type === "RGP" && gp.effective_status !== "Returned" && gp.effective_status !== "Cancelled";
    const retBtn = document.getElementById("viewReturnBtn");
    retBtn.style.display = canReturn ? "inline-flex" : "none";
    retBtn.onclick = () => openReturnModal(gp.id);
    const viewEditBtn = document.getElementById("viewEditBtn");
    if (viewEditBtn) viewEditBtn.onclick = () => openEditPassModal(gp.id);
    document.getElementById("viewPdfBtn").onclick = () => downloadChallanPdf(gp.id);

    const logsHtml = (gp.return_logs || []).length
      ? `
      <div class="section-divider">Inward Return History</div>
      <div class="table-wrap">
        <table class="erp-table">
          <thead><tr><th>Date</th><th>Item</th><th class="num">Qty Returned</th><th>Challan</th><th>Received By</th><th>Remarks</th></tr></thead>
          <tbody>
            ${gp.return_logs
        .map(
          (l) => `<tr>
                <td class="mono">${esc(l.return_date)}</td>
                <td>${esc(l.item_name)}</td>
                <td class="num">${fmtQty(l.returned_qty)} ${esc(l.unit)}</td>
                <td class="mono">${esc(l.return_challan_no || "-")}</td>
                <td>${esc(l.received_by || "-")}</td>
                <td>${esc(l.remarks || "-")}</td>
              </tr>`
        )
        .join("")}
          </tbody>
        </table>
      </div>`
      : "";

    document.getElementById("viewModalBody").innerHTML = `
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:12px;">
        <div>${typeBadge(gp.pass_type)} &nbsp; ${statusBadge(gp.effective_status, gp.overdue_days)}</div>
        <div class="mono" style="font-weight:700;font-size:15px;">Total Value: ${fmtMoney(gp.total_value)}</div>
      </div>

      <div class="challan-grid">
        <div class="challan-box">
          <h4>Partner Details</h4>
          <div class="kv-line"><span>Partner Name</span><strong>${esc(gp.party_name)}</strong></div>
          <div class="kv-line"><span>Address</span><span style="text-align:right">${esc(gp.party_address || "-")}</span></div>
          <div class="kv-line"><span>GST No.</span><span class="mono">${esc(gp.party_gstin || "-")}</span></div>
          <div class="kv-line"><span>E-mail</span><span>${esc(gp.party_email || "-")}</span></div>
          <div class="kv-line"><span>Kind Attend</span><span>${esc(gp.party_kind_attend || "-")}</span></div>
          <div class="kv-line"><span>Contact No.</span><span class="mono">${esc(gp.party_phone || "-")}</span></div>
          <div class="kv-line"><span>State</span><span>${esc(gp.party_state_name || "-")}${gp.party_state_code ? ` (${esc(gp.party_state_code)})` : ""}</span></div>
        </div>
        <div class="challan-box">
          <h4>Dispatch &amp; Transport</h4>
          <div class="kv-line"><span>Department</span><span>${esc(gp.department || "-")}</span></div>
          <div class="kv-line"><span>Concern Person</span><span>${esc(gp.consume_person || "-")}</span></div>
          <div class="kv-line"><span>Purpose</span><span>${esc(gp.purpose || "-")}</span></div>
          <div class="kv-line"><span>Ref No. (PO/Challan)</span><span class="mono">${esc(gp.po_reference || "-")}</span></div>
          <div class="kv-line"><span>Vehicle No</span><span class="mono">${esc(gp.vehicle_no || "-")}</span></div>
          <div class="kv-line"><span>E-Way No</span><span class="mono">${esc(gp.eway_bill_no || "-")}</span></div>
          <div class="kv-line"><span>Transport</span><span>${esc(gp.driver_name || "-")}${gp.driver_phone ? ` (${esc(gp.driver_phone)})` : ""}</span></div>
          ${gp.pass_type === "RGP" ? `<div class="kv-line"><span>Exp. Return</span><strong class="mono">${esc(gp.expected_return_date || "-")}</strong></div>` : ""}
        </div>
      </div>

      <div class="table-wrap" style="border:1px solid var(--border);border-radius:7px;">
        <table class="erp-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Code</th>
              <th>Item Description</th>
              <th>Unit</th>
              <th class="num">Qty</th>
              <th class="num">Rate</th>
              <th class="num">Amount</th>
              ${gp.pass_type === "RGP" ? `<th class="num">Returned</th><th class="num">Pending</th>` : ""}
            </tr>
          </thead>
          <tbody>
            ${(gp.items || [])
        .map((it, idx) => {
          const pend = Math.max(0, Number(it.qty) - Number(it.returned_qty));
          return `
                <tr>
                  <td>${idx + 1}</td>
                  <td class="mono">${esc(it.item_code || "-")}</td>
                  <td><div class="cell-main">${esc(it.item_name)}</div><div class="cell-sub">${esc(it.remarks || "")}</div></td>
                  <td>${esc(it.unit)}</td>
                  <td class="num">${fmtQty(it.qty)}</td>
                  <td class="num">${fmtMoney(it.rate)}</td>
                  <td class="num"><strong>${fmtMoney(it.amount)}</strong></td>
                  ${gp.pass_type === "RGP" ? `<td class="num">${fmtQty(it.returned_qty)}</td><td class="num"><strong>${fmtQty(pend)}</strong></td>` : ""}
                </tr>`;
        })
        .join("")}
          </tbody>
        </table>
      </div>

      ${gp.notes ? `<p class="muted-text" style="margin-top:10px;"><strong>Remarks:</strong> ${esc(gp.notes)}</p>` : ""}
      ${logsHtml}
    `;
    openModal("viewModal");
  } catch (err) {
    showToast(err.message, true);
  }
};

window.downloadChallanPdf = function (id) {
  window.location.href = `/api/passes/${id}/pdf?t=${Date.now()}`;
};

window.confirmDeletePass = function (id, passNo) {
  document.getElementById("confirmTitle").textContent = "Delete Gate Pass";
  document.getElementById("confirmMessage").textContent = `Are you sure you want to permanently delete ${passNo} along with its line items and return history?`;
  state.confirmCallback = async () => {
    await api(`/api/passes/${id}`, { method: "DELETE" });
    showToast(`Deleted ${passNo}`);
    closeModal("confirmModal");
    refreshActiveView();
  };
  openModal("confirmModal");
};

// ---------------- Reports ----------------
async function loadReports() {
  try {
    const qs = buildFilterQS(state.reportFilters, { view: state.reportView });
    const data = await api(`/api/reports?${qs}`);
    const s = data.summary || {};

    document.getElementById("reportSummaryKpis").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">Filtered Gate Passes</div><div class="kpi-value">${s.total_passes || 0}</div></div>
      <div class="kpi-card"><div class="kpi-label">Total Line Items</div><div class="kpi-value">${s.total_items || 0}</div></div>
      <div class="kpi-card"><div class="kpi-label">Total Material Value</div><div class="kpi-value">${fmtMoney(s.total_value || 0)}</div></div>
      <div class="kpi-card"><div class="kpi-label">Pending RGP Value</div><div class="kpi-value">${fmtMoney(s.pending_value || 0)}</div></div>
    `;

    const titles = {
      register: "Gate Pass Register Preview",
      items: "Item-Wise Movement Preview",
      parties: "Party-Wise Summary Preview",
    };
    document.getElementById("reportTableTitle").textContent = titles[state.reportView];

    const wrap = document.getElementById("reportTableWrap");
    if (state.reportView === "items") {
      const items = data.items || [];
      wrap.innerHTML = items.length
        ? `<table class="erp-table">
            <thead><tr><th>Pass No</th><th>Type</th><th>Date</th><th>Party</th><th>Item</th><th>Unit</th><th class="num">Qty</th><th class="num">Ret.</th><th class="num">Pend.</th><th class="num">Amount</th></tr></thead>
            <tbody>${items
          .map(
            (it) => `<tr>
                <td class="mono">${esc(it.pass_no)}</td>
                <td>${typeBadge(it.pass_type)}</td>
                <td class="mono">${esc(it.issue_date)}</td>
                <td>${esc(it.party_name)}</td>
                <td><div class="cell-main">${esc(it.item_name)}</div><div class="cell-sub mono">${esc(it.item_code || "")}</div></td>
                <td>${esc(it.unit)}</td>
                <td class="num">${fmtQty(it.qty)}</td>
                <td class="num">${fmtQty(it.returned_qty)}</td>
                <td class="num">${fmtQty(it.pending_qty)}</td>
                <td class="num">${fmtMoney(it.amount)}</td>
              </tr>`
          )
          .join("")}</tbody></table>`
        : `<div class="empty-state">No item records match these filters.</div>`;
    } else if (state.reportView === "parties") {
      const parties = data.parties || [];
      wrap.innerHTML = parties.length
        ? `<table class="erp-table">
            <thead><tr><th>Party Name</th><th>GSTIN</th><th class="num">Total Passes</th><th class="num">RGP</th><th class="num">NRGP</th><th class="num">Pending RGP</th><th class="num">Total Value</th><th class="num">Pending Value</th></tr></thead>
            <tbody>${parties
          .map(
            (pt) => `<tr>
                <td class="cell-main">${esc(pt.party_name)}</td>
                <td class="mono">${esc(pt.party_gstin || "-")}</td>
                <td class="num">${pt.total_passes}</td>
                <td class="num">${pt.rgp_count}</td>
                <td class="num">${pt.nrgp_count}</td>
                <td class="num">${pt.pending_passes}</td>
                <td class="num">${fmtMoney(pt.total_value)}</td>
                <td class="num">${fmtMoney(pt.pending_value)}</td>
              </tr>`
          )
          .join("")}</tbody></table>`
        : `<div class="empty-state">No party records match these filters.</div>`;
    } else {
      const passes = data.passes || [];
      wrap.innerHTML = passes.length
        ? `<table class="erp-table">
            <thead><tr><th>Pass No</th><th>Type</th><th>Issue Date</th><th>Exp. Return</th><th>Party</th><th>Dept</th><th class="num">Qty</th><th class="num">Pend.</th><th class="num">Value</th><th>Status</th></tr></thead>
            <tbody>${passes
          .map(
            (p) => `<tr>
                <td class="mono">${esc(p.pass_no)}</td>
                <td>${typeBadge(p.pass_type)}</td>
                <td class="mono">${esc(p.issue_date)}</td>
                <td class="mono">${esc(p.expected_return_date || "-")}</td>
                <td>${esc(p.party_name)}</td>
                <td>${esc(p.department || "-")}</td>
                <td class="num">${fmtQty(p.total_qty)}</td>
                <td class="num">${p.pass_type === "RGP" ? fmtQty(p.pending_qty) : "-"}</td>
                <td class="num">${fmtMoney(p.total_value)}</td>
                <td>${statusBadge(p.effective_status, p.overdue_days)}</td>
              </tr>`
          )
          .join("")}</tbody></table>`
        : `<div class="empty-state">No gate passes match these filters.</div>`;
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

// ---------------- Parties Master ----------------
async function loadParties() {
  try {
    const q = document.getElementById("partySearchInput").value.trim();
    const data = await api(`/api/parties?search=${encodeURIComponent(q)}`);
    state.parties = data.parties || [];
    const wrap = document.getElementById("partiesTableWrap");
    if (!state.parties.length) {
      wrap.innerHTML = `<div class="empty-state">No parties found. Add a vendor, job worker, or buyer to speed up gate pass entry.</div>`;
      return;
    }
    wrap.innerHTML = `
      <table class="erp-table">
        <thead>
          <tr>
            <th>Party Name</th>
            <th>Category</th>
            <th>Contact</th>
            <th>GSTIN</th>
            <th class="num">Passes</th>
            <th class="num">Total Value</th>
          </tr>
        </thead>
        <tbody>
          ${state.parties
        .map(
          (p) => `
            <tr>
              <td><div class="cell-main">${esc(p.name)}</div><div class="cell-sub">${esc(p.address || "-")}</div></td>
              <td><span class="badge">${esc(p.party_type)}</span></td>
              <td><div>${esc(p.contact_person || "-")}</div><div class="cell-sub mono">${esc(p.phone || "")}</div></td>
              <td class="mono">${esc(p.gstin || "-")}</td>
              <td class="num">${p.pass_count || 0}</td>
              <td class="num">${fmtMoney(p.total_value || 0)}</td>
            </tr>`
        )
        .join("")}
        </tbody>
      </table>
    `;
  } catch (err) {
    showToast(err.message, true);
  }
}

function openAddPartyModal() {
  document.getElementById("partyForm").reset();
  document.getElementById("pId").value = "";
  document.getElementById("partyModalTitle").textContent = "Add Party / Vendor";
  openModal("partyModal");
}

window.openEditPartyModal = function (id) {
  const p = state.parties.find((x) => x.id === id);
  if (!p) return;
  document.getElementById("pId").value = p.id;
  document.getElementById("partyModalTitle").textContent = `Edit Party — ${p.name}`;
  document.getElementById("pName").value = p.name || "";
  document.getElementById("pType").value = p.party_type || "Vendor";
  document.getElementById("pContact").value = p.contact_person || "";
  document.getElementById("pPhone").value = p.phone || "";
  document.getElementById("pEmail").value = p.email || "";
  document.getElementById("pGstin").value = p.gstin || "";
  document.getElementById("pAddress").value = p.address || "";
  openModal("partyModal");
};

async function submitPartyForm(e) {
  e.preventDefault();
  const id = document.getElementById("pId").value;
  const payload = {
    name: document.getElementById("pName").value.trim(),
    party_type: document.getElementById("pType").value,
    contact_person: document.getElementById("pContact").value.trim(),
    phone: document.getElementById("pPhone").value.trim(),
    email: document.getElementById("pEmail").value.trim(),
    gstin: document.getElementById("pGstin").value.trim(),
    address: document.getElementById("pAddress").value.trim(),
  };
  try {
    if (id) {
      await api(`/api/parties/${id}`, { method: "PUT", body: JSON.stringify(payload) });
      showToast("Party updated");
    } else {
      await api("/api/parties", { method: "POST", body: JSON.stringify(payload) });
      showToast("Party added");
    }
    closeModal("partyModal");
    loadParties();
  } catch (err) {
    showToast(err.message, true);
  }
}

window.confirmDeleteParty = function (id, name) {
  document.getElementById("confirmTitle").textContent = "Delete Party";
  document.getElementById("confirmMessage").textContent = `Delete "${name}" from Parties Master? Existing gate passes will keep their printed party text.`;
  state.confirmCallback = async () => {
    await api(`/api/parties/${id}`, { method: "DELETE" });
    showToast(`Deleted party ${name}`);
    closeModal("confirmModal");
    loadParties();
  };
  openModal("confirmModal");
};

// ---------------- Settings ----------------
async function loadSettings() {
  try {
    state.settings = await api("/api/settings");
    const brandEl = document.getElementById("sidebarCompanyName");
    if (brandEl) brandEl.textContent = state.settings.company_name || "GateFlow ERP";
  } catch {
    // keep defaults
  }
}

async function loadSettingsForm() {
  await loadSettings();
  const form = document.getElementById("settingsForm");
  Object.entries(state.settings).forEach(([k, v]) => {
    if (form.elements[k]) form.elements[k].value = v ?? "";
  });
}

async function submitSettingsForm(e) {
  e.preventDefault();
  const fd = new FormData(e.target);
  const payload = Object.fromEntries(fd.entries());
  try {
    state.settings = await api("/api/settings", { method: "PUT", body: JSON.stringify(payload) });
    const brandEl = document.getElementById("sidebarCompanyName");
    if (brandEl) brandEl.textContent = state.settings.company_name;
    showToast("ERP settings saved");
  } catch (err) {
    showToast(err.message, true);
  }
}

function refreshActiveView() {
  if (state.activeTab === "dashboard") loadDashboard();
  else if (state.activeTab === "passes") loadPassesRegister();
  else if (state.activeTab === "reports") loadReports();
  else if (state.activeTab === "parties") loadParties();
}

// ---------------- Event Bindings ----------------
function initEvents() {
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  document.querySelectorAll("[data-goto]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.dataset.filterStatus) {
        state.passFilters.status = btn.dataset.filterStatus;
        document.getElementById("passStatusFilter").value = btn.dataset.filterStatus;
      }
      switchTab(btn.dataset.goto);
    });
  });

  document.querySelectorAll("[data-close]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.dataset.close));
  });

  document.querySelectorAll(".modal-backdrop").forEach((bd) => {
    bd.addEventListener("click", (e) => {
      if (e.target === bd) bd.classList.remove("open");
    });
  });

  // Unified RGP / NRGP sidebar group toggle
  const navGroupToggle = document.getElementById("rgpNrgpGroupToggle");
  const navGroup = document.getElementById("rgpNrgpNavGroup");
  if (navGroupToggle && navGroup) {
    navGroupToggle.addEventListener("click", () => {
      const isOpen = navGroup.classList.toggle("open");
      navGroupToggle.setAttribute("aria-expanded", isOpen ? "true" : "false");
    });
  }

  // Separate Inventory sidebar group toggle
  const invGroupToggle = document.getElementById("inventoryGroupToggle");
  const invGroup = document.getElementById("inventoryNavGroup");
  if (invGroupToggle && invGroup) {
    invGroupToggle.addEventListener("click", () => {
      const isOpen = invGroup.classList.toggle("open");
      invGroupToggle.setAttribute("aria-expanded", isOpen ? "true" : "false");
    });
  }

  initInventoryEvents();

  // Gallery scan button
  const galleryScanBtn = document.getElementById("galleryScanBtn");
  if (galleryScanBtn) {
    galleryScanBtn.addEventListener("click", () => {
      const inp = document.getElementById("docScanInput");
      if (inp) {
        inp.value = "";
        inp.click();
      }
    });
  }

  document.getElementById("newPassBtn").addEventListener("click", openNewPassModal);
  document.getElementById("addPartyBtn").addEventListener("click", openAddPartyModal);

  // Report Generate dropdown menus
  const closeAllReportMenus = () => {
    document.querySelectorAll("[data-report-menu].open").forEach((m) => {
      m.classList.remove("open");
      const btn = m.querySelector(".report-dropdown-trigger");
      if (btn) btn.setAttribute("aria-expanded", "false");
    });
  };
  document.querySelectorAll("[data-report-menu]").forEach((menu) => {
    const trigger = menu.querySelector(".report-dropdown-trigger");
    if (!trigger) return;
    trigger.addEventListener("click", (e) => {
      e.stopPropagation();
      const willOpen = !menu.classList.contains("open");
      closeAllReportMenus();
      if (willOpen) {
        menu.classList.add("open");
        trigger.setAttribute("aria-expanded", "true");
      }
    });
    menu.querySelectorAll(".report-dropdown-item").forEach((item) => {
      item.addEventListener("click", () => closeAllReportMenus());
    });
  });
  document.addEventListener("click", closeAllReportMenus);

  // Document Scan (OCR Auto-Fill) — both Dashboard Topbar & inside New Gate Pass modal
  const docScanBtn = document.getElementById("docScanBtn");
  const topbarScanBtn = document.getElementById("topbarScanBtn");
  const docScanInput = document.getElementById("docScanInput");
  if (docScanInput) {
    const triggerScanPicker = () => {
      docScanInput.value = "";
      docScanInput.click();
    };
    if (docScanBtn) docScanBtn.addEventListener("click", triggerScanPicker);
    if (topbarScanBtn) topbarScanBtn.addEventListener("click", triggerScanPicker);
    docScanInput.addEventListener("change", async (e) => {
      const file = e.target.files && e.target.files[0];
      if (!file) return;
      const modalEl = document.getElementById("passModal");
      if (modalEl && !modalEl.classList.contains("open")) {
        await openNewPassModal();
      }
      await scanDocumentImage(file);
    });
  }

  // Quick exports from topbar
  document.getElementById("quickExcelBtn").addEventListener("click", () => {
    const f = state.activeTab === "reports" ? state.reportFilters : state.passFilters;
    window.location.href = `/api/export/excel?${buildFilterQS(f, { t: Date.now() })}`;
  });
  document.getElementById("quickPdfBtn").addEventListener("click", () => {
    const f = state.activeTab === "reports" ? state.reportFilters : state.passFilters;
    const view = state.activeTab === "reports" ? state.reportView : "register";
    window.location.href = `/api/export/pdf?${buildFilterQS(f, { view, t: Date.now() })}`;
  });

  // Register filters
  document.querySelectorAll("#passTypeSegments .seg-btn").forEach((b) => {
    b.addEventListener("click", () => {
      document.querySelectorAll("#passTypeSegments .seg-btn").forEach((x) => x.classList.remove("active"));
      b.classList.add("active");
      state.passFilters.pass_type = b.dataset.type;
      loadPassesRegister();
    });
  });
  document.getElementById("passStatusFilter").addEventListener("change", (e) => {
    state.passFilters.status = e.target.value;
    loadPassesRegister();
  });
  document.getElementById("passDateFrom").addEventListener("change", (e) => {
    state.passFilters.date_from = e.target.value;
    loadPassesRegister();
  });
  document.getElementById("passDateTo").addEventListener("change", (e) => {
    state.passFilters.date_to = e.target.value;
    loadPassesRegister();
  });
  document.getElementById("passSearchInput").addEventListener("input", (e) => {
    state.passFilters.search = e.target.value;
    loadPassesRegister();
  });
  document.getElementById("clearPassFiltersBtn").addEventListener("click", () => {
    state.passFilters = { pass_type: "ALL", status: "ALL", date_from: "", date_to: "", search: "" };
    document.querySelectorAll("#passTypeSegments .seg-btn").forEach((x) => x.classList.toggle("active", x.dataset.type === "ALL"));
    document.getElementById("passStatusFilter").value = "ALL";
    document.getElementById("passDateFrom").value = "";
    document.getElementById("passDateTo").value = "";
    document.getElementById("passSearchInput").value = "";
    loadPassesRegister();
  });
  document.getElementById("registerExcelBtn").addEventListener("click", () => {
    window.location.href = `/api/export/excel?${buildFilterQS(state.passFilters, { t: Date.now() })}`;
  });
  document.getElementById("registerPdfBtn").addEventListener("click", () => {
    window.location.href = `/api/export/pdf?${buildFilterQS(state.passFilters, { view: "register", t: Date.now() })}`;
  });

  // Report filters
  document.querySelectorAll("#reportViewSegments .seg-btn").forEach((b) => {
    b.addEventListener("click", () => {
      document.querySelectorAll("#reportViewSegments .seg-btn").forEach((x) => x.classList.remove("active"));
      b.classList.add("active");
      state.reportView = b.dataset.rview;
      loadReports();
    });
  });
  ["repTypeFilter", "repStatusFilter", "repDateFrom", "repDateTo"].forEach((id) => {
    document.getElementById(id).addEventListener("change", () => {
      state.reportFilters.pass_type = document.getElementById("repTypeFilter").value;
      state.reportFilters.status = document.getElementById("repStatusFilter").value;
      state.reportFilters.date_from = document.getElementById("repDateFrom").value;
      state.reportFilters.date_to = document.getElementById("repDateTo").value;
      loadReports();
    });
  });
  document.getElementById("repSearch").addEventListener("input", (e) => {
    state.reportFilters.search = e.target.value;
    loadReports();
  });
  document.getElementById("repDownloadExcelBtn").addEventListener("click", () => {
    window.location.href = `/api/export/excel?${buildFilterQS(state.reportFilters, { t: Date.now() })}`;
  });
  document.getElementById("repDownloadPdfBtn").addEventListener("click", () => {
    window.location.href = `/api/export/pdf?${buildFilterQS(state.reportFilters, { view: state.reportView, t: Date.now() })}`;
  });

  // Pass Form events
  document.querySelectorAll("#formTypeSegments .seg-btn").forEach((b) => {
    b.addEventListener("click", () => setFormType(b.dataset.ftype, true));
  });
  const partnerNameInp = document.getElementById("fPartyName");
  if (partnerNameInp) {
    const syncPartnerFromList = () => {
      const typed = partnerNameInp.value.trim().toLowerCase();
      const party = state.parties.find((p) => String(p.name || "").trim().toLowerCase() === typed);
      if (party) {
        applyPartyFields(party);
      } else {
        document.getElementById("fPartyId").value = "";
      }
    };
    partnerNameInp.addEventListener("change", syncPartnerFromList);
    partnerNameInp.addEventListener("input", syncPartnerFromList);
  }

  const partnerGstinInp = document.getElementById("fPartyGstin");
  if (partnerGstinInp) {
    const syncPartnerFromGstin = () => {
      const typedGst = partnerGstinInp.value.trim().toUpperCase();
      const party = state.parties.find((p) => String(p.gstin || "").trim().toUpperCase() === typedGst && typedGst.length >= 6);
      if (party) {
        applyPartyFields(party);
      } else if (typedGst.length >= 2) {
        syncStateFromGstin(typedGst);
      }
    };
    partnerGstinInp.addEventListener("change", syncPartnerFromGstin);
    partnerGstinInp.addEventListener("input", syncPartnerFromGstin);
  }

  const stateNameSel = document.getElementById("fPartyStateName");
  if (stateNameSel) {
    stateNameSel.addEventListener("change", syncStateCodeFromName);
  }
  document.getElementById("addItemRowBtn").addEventListener("click", () => {
    state.formItems.push({ item_code: "", item_name: "", hsn_sac: "", unit: "PCS", qty: 1, rate: 0, remarks: "" });
    renderItemEditorRows();
  });
  document.getElementById("passForm").addEventListener("submit", submitPassForm);

  // Return Form
  document.getElementById("fillAllPendingBtn").addEventListener("click", () => {
    document.querySelectorAll(".ret-qty-input").forEach((inp) => {
      if (!inp.disabled) inp.value = inp.dataset.pending;
    });
  });
  document.getElementById("returnForm").addEventListener("submit", submitReturnForm);

  // Parties
  document.getElementById("partySearchInput").addEventListener("input", loadParties);
  document.getElementById("partyForm").addEventListener("submit", submitPartyForm);

  // Settings & Backup
  document.getElementById("settingsForm").addEventListener("submit", submitSettingsForm);
  document.getElementById("downloadBackupBtn").addEventListener("click", () => {
    window.location.href = "/api/export/backup";
  });
  document.getElementById("backupExcelBtn").addEventListener("click", () => {
    window.location.href = "/api/export/excel";
  });

  // Delete confirm
  document.getElementById("confirmProceedBtn").addEventListener("click", async () => {
    if (state.confirmCallback) {
      try {
        await state.confirmCallback();
      } catch (err) {
        showToast(err.message, true);
      }
    }
  });

  // Aviro pill search bar + sidebar utility icons
  const todayEl = document.getElementById("topbarTodayDate");
  if (todayEl) {
    const dt = new Date();
    todayEl.textContent = dt.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
  }

  const gForm = document.getElementById("globalSearchForm");
  const gInput = document.getElementById("globalSearchInput");
  if (gForm && gInput) {
    gForm.addEventListener("submit", (e) => {
      e.preventDefault();
      state.passFilters.search = gInput.value.trim();
      document.getElementById("passSearchInput").value = state.passFilters.search;
      switchTab("passes");
    });
  }

  const sideSearchBtn = document.getElementById("sideSearchBtn");
  if (sideSearchBtn) {
    sideSearchBtn.addEventListener("click", () => {
      switchTab("passes");
      setTimeout(() => {
        const inp = document.getElementById("passSearchInput");
        if (inp) {
          inp.focus();
          inp.select();
        }
      }, 120);
    });
  }

  const deptSelect = document.getElementById("fDepartment");
  if (deptSelect) {
    deptSelect.addEventListener("change", () => syncDepartmentOtherVisibility(true));
  }

  const sideBellBtn = document.getElementById("sideBellBtn");
  if (sideBellBtn) {
    sideBellBtn.addEventListener("click", async () => {
      try {
        const data = await api("/api/dashboard");
        const overdue = data.overdue_list || [];
        const pending = data.pending_list || [];
        const logs = (data.audit_logs || []).slice(0, 6);
        const body = document.getElementById("notifModalBody");
        const sub = document.getElementById("notifModalSub");
        sub.textContent = `${overdue.length} Overdue • ${pending.length} Pending RGP • ${logs.length} Recent events`;

        let html = "";

        // Red alert: 15-day data update reminder
        if (isUpdateReminderDue()) {
          html += `
            <div class="notif-item notif-row is-red-alert" onclick="ackUpdateReminder();closeModal('notifModal');">
              <span class="notif-dot red-pulse"></span>
              <div class="row-body">
                <div class="row-title">Data Update Reminder (15 Days)</div>
                <div class="row-sub">Please review &amp; update RGP/NRGP data. Click to mark reviewed.</div>
              </div>
            </div>`;
        }

        // Red alert: Gallery / image storage full
        const storagePct = getGalleryStoragePct();
        if (storagePct >= 80) {
          html += `
            <div class="notif-item notif-row is-red-alert" onclick="closeModal('notifModal');switchTab('gallery');">
              <span class="notif-dot red-pulse"></span>
              <div class="row-body">
                <div class="row-title">Image / Gallery Storage Almost Full (${storagePct}%)</div>
                <div class="row-sub">Open Gallery to check your saved scanned images &amp; PDFs.</div>
              </div>
            </div>`;
        }

        overdue.forEach((p) => {
          html += `
            <div class="notif-item notif-row is-red-alert" onclick="closeModal('notifModal');openReturnModal(${p.id});">
              <span class="notif-dot red-pulse"></span>
              <div class="row-body">
                <div class="row-title">Overdue RGP: ${esc(p.pass_no)} — ${esc(p.party_name)}</div>
                <div class="row-sub">${p.overdue_days}d overdue • ${fmtQty(p.pending_qty)} pending units</div>
              </div>
            </div>`;
        });
        pending
          .filter((p) => p.effective_status !== "Overdue")
          .forEach((p) => {
            html += `
              <div class="notif-item" onclick="closeModal('notifModal');openReturnModal(${p.id});">
                <span class="notif-dot amber"></span>
                <div class="row-body">
                  <div class="row-title">Pending Return: ${esc(p.pass_no)}</div>
                  <div class="row-sub">${esc(p.party_name)} • Due ${esc(p.expected_return_date || "-")}</div>
                </div>
              </div>`;
          });
        logs.forEach((l) => {
          html += `
            <div class="notif-item" onclick="closeModal('notifModal');">
              <span class="notif-dot green"></span>
              <div class="row-body">
                <div class="row-title">${esc(l.action)} — ${esc(l.details)}</div>
                <div class="row-sub mono">${esc(l.created_at)}</div>
              </div>
            </div>`;
        });

        body.innerHTML = html || `<div class="empty-state">No alerts right now. All caught up!</div>`;
        openModal("notifModal");
      } catch (err) {
        showToast(err.message, true);
      }
    });
  }

  const notifViewReg = document.getElementById("notifViewRegisterBtn");
  if (notifViewReg) {
    notifViewReg.addEventListener("click", () => {
      closeModal("notifModal");
      state.passFilters.status = "PENDING_RGP";
      document.getElementById("passStatusFilter").value = "PENDING_RGP";
      switchTab("passes");
    });
  }

  const themeBtn = document.getElementById("themeToggleBtn");
  if (themeBtn) {
    const applyThemeMeta = (mode) => {
      const meta = document.querySelector('meta[name="theme-color"]');
      if (meta) meta.setAttribute("content", mode === "dark" ? "#0a0a0c" : "#ffffff");
    };
    const savedTheme = localStorage.getItem("gateflow_theme") || "light";
    if (savedTheme === "dark") document.documentElement.setAttribute("data-theme", "dark");
    applyThemeMeta(savedTheme);
    themeBtn.addEventListener("click", () => {
      const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      if (next === "dark") document.documentElement.setAttribute("data-theme", "dark");
      else document.documentElement.removeAttribute("data-theme");
      localStorage.setItem("gateflow_theme", next);
      applyThemeMeta(next);
    });
  }
}

let _tesseractPromise = null;
function loadTesseractJs() {
  if (window.Tesseract) return Promise.resolve(window.Tesseract);
  if (_tesseractPromise) return _tesseractPromise;
  _tesseractPromise = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/tesseract.min.js";
    script.async = true;
    script.onload = () => (window.Tesseract ? resolve(window.Tesseract) : reject(new Error("OCR library failed to initialize")));
    script.onerror = () => {
      _tesseractPromise = null;
      reject(new Error("Could not load OCR scanner. Check internet connection."));
    };
    document.head.appendChild(script);
  });
  return _tesseractPromise;
}

function loadImageElement(file) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      resolve(img);
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("Could not read this image file."));
    };
    img.src = url;
  });
}

function buildEnhancedOcrCanvases(img) {
  const targetMax = 2400;
  const targetMin = 1800;
  let w = img.naturalWidth || img.width;
  let h = img.naturalHeight || img.height;
  if (w < targetMin && h < targetMin) {
    const scale = Math.min(3.2, targetMin / Math.max(w, h));
    w = Math.round(w * scale);
    h = Math.round(h * scale);
  } else if (w > targetMax || h > targetMax) {
    const scale = targetMax / Math.max(w, h);
    w = Math.round(w * scale);
    h = Math.round(h * scale);
  }

  // Pass 1: Enhanced grayscale + percentile contrast stretch + mild sharpen
  const grayCanvas = document.createElement("canvas");
  grayCanvas.width = w;
  grayCanvas.height = h;
  const gCtx = grayCanvas.getContext("2d", { willReadFrequently: true });
  gCtx.fillStyle = "#ffffff";
  gCtx.fillRect(0, 0, w, h);
  gCtx.drawImage(img, 0, 0, w, h);

  const imgData = gCtx.getImageData(0, 0, w, h);
  const data = imgData.data;
  const n = w * h;
  const gray = new Uint8Array(n);
  const hist = new Uint32Array(256);

  for (let i = 0; i < n; i++) {
    const p = i * 4;
    const lum = Math.round(0.299 * data[p] + 0.587 * data[p + 1] + 0.114 * data[p + 2]);
    gray[i] = lum;
    hist[lum]++;
  }

  // Percentile contrast stretch (2% dark to 98% light)
  let acc = 0;
  let lo = 0;
  let hi = 255;
  for (let v = 0; v < 256; v++) {
    acc += hist[v];
    if (acc >= n * 0.02) { lo = v; break; }
  }
  acc = 0;
  for (let v = 255; v >= 0; v--) {
    acc += hist[v];
    if (acc >= n * 0.02) { hi = v; break; }
  }
  const span = Math.max(18, hi - lo);
  const stretched = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    const val = Math.round(((gray[i] - lo) / span) * 255);
    stretched[i] = val < 0 ? 0 : val > 255 ? 255 : val;
  }

  // Gentle 3x3 unsharp kernel for blurry photos
  const sharp = new Uint8Array(n);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const idx = y * w + x;
      if (x === 0 || y === 0 || x === w - 1 || y === h - 1) {
        sharp[idx] = stretched[idx];
        continue;
      }
      const center = stretched[idx] * 5
        - stretched[idx - 1]
        - stretched[idx + 1]
        - stretched[idx - w]
        - stretched[idx + w];
      sharp[idx] = center < 0 ? 0 : center > 255 ? 255 : center;
    }
  }

  for (let i = 0; i < n; i++) {
    const p = i * 4;
    const v = sharp[i];
    data[p] = v;
    data[p + 1] = v;
    data[p + 2] = v;
    data[p + 3] = 255;
  }
  gCtx.putImageData(imgData, 0, 0);

  // Pass 2: Adaptive black-and-white binarization (great for shadowed / dark phone photos)
  const bwCanvas = document.createElement("canvas");
  bwCanvas.width = w;
  bwCanvas.height = h;
  const bwCtx = bwCanvas.getContext("2d", { willReadFrequently: true });
  const bwData = bwCtx.createImageData(w, h);
  const bwd = bwData.data;

  // Integral image for fast local mean threshold
  const stride = w + 1;
  const integral = new Float64Array(stride * (h + 1));
  for (let y = 1; y <= h; y++) {
    let rowSum = 0;
    const rowOff = (y - 1) * w;
    for (let x = 1; x <= w; x++) {
      rowSum += stretched[rowOff + x - 1];
      integral[y * stride + x] = integral[(y - 1) * stride + x] + rowSum;
    }
  }

  const radius = Math.max(12, Math.round(Math.min(w, h) / 36));
  const cBias = 10;
  for (let y = 0; y < h; y++) {
    const y0 = Math.max(0, y - radius);
    const y1 = Math.min(h, y + radius + 1);
    for (let x = 0; x < w; x++) {
      const x0 = Math.max(0, x - radius);
      const x1 = Math.min(w, x + radius + 1);
      const area = (x1 - x0) * (y1 - y0);
      const sum = integral[y1 * stride + x1]
        - integral[y0 * stride + x1]
        - integral[y1 * stride + x0]
        + integral[y0 * stride + x0];
      const localMean = sum / area;
      const v = stretched[y * w + x] < localMean - cBias ? 0 : 255;
      const p = (y * w + x) * 4;
      bwd[p] = v;
      bwd[p + 1] = v;
      bwd[p + 2] = v;
      bwd[p + 3] = 255;
    }
  }
  bwCtx.putImageData(bwData, 0, 0);

  // Pass 3: Otsu global threshold (best for clean screenshots & faded PDFs)
  const oHist = new Uint32Array(256);
  for (let i = 0; i < n; i++) oHist[stretched[i]]++;
  let oSum = 0;
  for (let t = 0; t < 256; t++) oSum += t * oHist[t];
  let sumB = 0, wB = 0, maxVar = -1, otsuT = 160;
  for (let t = 0; t < 256; t++) {
    wB += oHist[t];
    if (wB === 0) continue;
    const wF = n - wB;
    if (wF === 0) break;
    sumB += t * oHist[t];
    const mB = sumB / wB;
    const mF = (oSum - sumB) / wF;
    const varBetween = wB * wF * (mB - mF) * (mB - mF);
    if (varBetween > maxVar) {
      maxVar = varBetween;
      otsuT = t;
    }
  }
  const otsuCanvas = document.createElement("canvas");
  otsuCanvas.width = w;
  otsuCanvas.height = h;
  const oCtx = otsuCanvas.getContext("2d", { willReadFrequently: true });
  const oData = oCtx.createImageData(w, h);
  const od = oData.data;
  for (let i = 0; i < n; i++) {
    const v = stretched[i] < otsuT ? 0 : 255;
    const p = i * 4;
    od[p] = v;
    od[p + 1] = v;
    od[p + 2] = v;
    od[p + 3] = 255;
  }
  oCtx.putImageData(oData, 0, 0);

  return {
    grayDataUrl: grayCanvas.toDataURL("image/png"),
    otsuDataUrl: otsuCanvas.toDataURL("image/png"),
    bwDataUrl: bwCanvas.toDataURL("image/png"),
  };
}

function normalizeDateToIso(raw) {
  if (!raw) return "";
  const s = raw.trim().replace(/[Oo]/g, "0").replace(/[Il]/g, "1").replace(/\./g, "-").replace(/\//g, "-");
  let m = s.match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/);
  if (m) return `${m[1]}-${m[2].padStart(2, "0")}-${m[3].padStart(2, "0")}`;
  m = s.match(/^(\d{1,2})-(\d{1,2})-(\d{4})$/);
  if (m) return `${m[3]}-${m[2].padStart(2, "0")}-${m[1].padStart(2, "0")}`;
  return "";
}

function parseScannedDocumentText(rawText, fileName = "") {
  const combinedSource = `${fileName ? `${fileName}\n` : ""}${String(rawText || "")}`;
  const text = combinedSource.replace(/\r/g, "\n").replace(/[|¦]/g, " ");
  const cleanLines = text.split("\n").map((l) => l.replace(/\s+/g, " ").trim()).filter(Boolean);
  const out = {};

  const setIf = (key, val) => {
    const v = String(val || "").replace(/^[:\-=\s.]+/, "").replace(/[\s]+$/, "").trim();
    if (v && !out[key]) out[key] = v;
  };

  // Gate Pass No (supports RGP-2026-0005, RGP007892, NRGP00123, etc.)
  const rawPassNorm = text
    .replace(/\bR[O0CG68Q]P\b/gi, "RGP")
    .replace(/\bNR[O0CG68Q]P\b/gi, "NRGP")
    .replace(/([A-Z]{3,4}[-\s/:]*20\d{2}[-\s/:]*)[O]/gi, "$10");
  const passMatch =
    rawPassNorm.match(/\b((?:RGP|NRGP)[-\s/:]*20\d{2}[-\s/:]*\d{2,6})\b/i) ||
    rawPassNorm.match(/\b((?:RGP|NRGP)[-\s/:]*\d{4,10})\b/i);
  if (passMatch) {
    setIf("pass_no", passMatch[1].replace(/[\s/:]+/g, "-").replace(/--+/g, "-").toUpperCase());
  }
  if (!out.pass_no) {
    const yearSeqMatch = rawPassNorm.match(/\b(20\d{2}[-\/]\d{4})\b/);
    if (yearSeqMatch) out.pass_no_suffix = yearSeqMatch[1].replace("/", "-");
  }

  // Gate Pass Type (detect explicit "Non-Returnable" / "Returnable" anywhere!)
  if (/gate\s*pass\s*type[:\s\-]*non[\s-]*returnable/i.test(text) || /non[\s-]*returnable/i.test(text)) {
    out.detected_type = "NRGP";
  } else if (/gate\s*pass\s*type[:\s\-]*returnable/i.test(text) || /returnable\s+gate\s+pass/i.test(text)) {
    out.detected_type = "RGP";
  } else if (out.pass_no && out.pass_no.startsWith("NRGP")) {
    out.detected_type = "NRGP";
  } else if (out.pass_no && out.pass_no.startsWith("RGP")) {
    out.detected_type = "RGP";
  }

  // GSTIN (allow slight OCR noise; exclude IMET's own GSTIN if another exists)
  const gstCandidates = [...text.matchAll(/\b([0-9O]{2}[A-Z]{5}[0-9O]{4}[A-Z][1-9A-Z]Z[0-9A-Z])\b/gi)]
    .map((m) => m[1].toUpperCase().replace(/^O/, "0"));
  const partnerGst = gstCandidates.find((g) => g !== "06BPUPM2794D1ZG") || "";
  if (partnerGst) setIf("party_gstin", partnerGst);

  // Email (exclude IMET emails)
  const emailMatches = [...text.matchAll(/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi)].map((m) => m[0].toLowerCase());
  const partnerEmail = emailMatches.find((e) => !e.includes("imetfbd")) || "";
  if (partnerEmail) setIf("party_email", partnerEmail);

  // Phone / Tel (mobile 10-digit OR landline like Tel: 01275711500, exclude IMET's 8802006482)
  const telLabelMatch = text.match(/(?:tel(?:ephone)?|ph(?:one)?|mob(?:ile)?|contact(?:\s*no\.?)?)[:\s\-]*([+0-9][0-9\-\s]{7,14})/i);
  if (telLabelMatch) {
    const telDigits = telLabelMatch[1].replace(/[^0-9]/g, "");
    if (telDigits.length >= 8 && !telDigits.includes("8802006482")) {
      setIf("party_phone", telDigits);
    }
  }
  if (!out.party_phone) {
    const phoneMatches = [...text.matchAll(/(?:\+91[\s-]?)?([6-9]\d{9})\b/g)].map((m) => m[1]);
    const partnerPhone = phoneMatches.find((p) => p !== "8802006482") || "";
    if (partnerPhone) setIf("party_phone", partnerPhone);
  }

  // Vehicle No (standard reg OR labelled like "Vehicle No : By Hand")
  const vehLabelMatch = text.match(/vehicle\s*(?:no\.?|number)[:\s\-]+([^\n\r]+)/i);
  if (vehLabelMatch) {
    const vh = vehLabelMatch[1].replace(/^[:\-\s]+/, "").trim().split(/\s{2,}/)[0];
    if (vh && vh.length <= 28) setIf("vehicle_no", vh);
  }
  if (!out.vehicle_no) {
    const vehMatch = text.match(/\b([A-Z]{2}[-\s]?\d{2}[-\s]?[A-Z]{1,2}[-\s]?\d{4})\b/i);
    if (vehMatch) setIf("vehicle_no", vehMatch[1].replace(/\s+/g, "-").toUpperCase());
  }

  // E-Way Bill No
  const ewayMatch = text.match(/(?:e[-\s]?way(?:\s*bill)?(?:\s*no\.?)?|ewb)[:\s\-]*([A-Z0-9\-\/]{6,20})/i);
  if (ewayMatch) setIf("eway_bill_no", ewayMatch[1].toUpperCase());

  // Dates (labelled first, then fallback to first date found in document)
  const issueMatch = text.match(/(?:issue\s*date|challan\s*date|bill\s*date|invoice\s*date|date)[:\s\-]*(\d{4}[-\/.]\d{1,2}[-\/.]\d{1,2}|\d{1,2}[-\/.]\d{1,2}[-\/.]\d{4})/i);
  if (issueMatch) setIf("issue_date", normalizeDateToIso(issueMatch[1]));
  const expMatch = text.match(/(?:exp(?:ected)?\.?\s*ret(?:urn)?(?:\s*date)?|return\s*date|due\s*date)[:\s\-]*(\d{4}[-\/.]\d{1,2}[-\/.]\d{1,2}|\d{1,2}[-\/.]\d{1,2}[-\/.]\d{4})/i);
  if (expMatch) setIf("expected_return_date", normalizeDateToIso(expMatch[1]));
  if (!out.issue_date) {
    const anyDate = text.match(/\b(20\d{2}[-\/.]\d{1,2}[-\/.]\d{1,2}|\d{1,2}[-\/.]\d{1,2}[-\/.]20\d{2})\b/);
    if (anyDate) setIf("issue_date", normalizeDateToIso(anyDate[1]));
  }

  // Labelled single-line fields (supports next-line value too)
  for (let i = 0; i < cleanLines.length; i++) {
    const line = cleanLines[i];
    const nextLine = cleanLines[i + 1] || "";
    const grab = (re) => {
      const m = line.match(re);
      if (!m) return null;
      const val = (m[1] || "").trim();
      return val || (nextLine && !nextLine.includes(":") ? nextLine : "");
    };
    let v;
    if ((v = grab(/(?:partner\s*name|vendor\s*name|party\s*name|consignee|buyer|supplier|seller|from|bill\s*to|ship\s*to|m\/s)[:\s\-]*(.*)$/i))) {
      if (!v.toLowerCase().includes("international mechatronics")) setIf("party_name", v);
    } else if ((v = grab(/(?:^|\s)(?:address|addr\.?)[:\s\-]*(.*)$/i))) {
      if (!v.toLowerCase().includes("khewat")) setIf("party_address", v);
    } else if ((v = grab(/(?:kind\s*attend|kind\s*attn|attn|attention|contact\s*person)[:\s\-]*(.*)$/i))) {
      setIf("party_kind_attend", v);
    } else if ((v = grab(/(?:concern\s*person(?:\s*name)?|consume\s*person(?:\s*name)?|requested\s*by|prepared\s*by)[:\s\-]*(.*)$/i))) {
      setIf("consume_person", v);
    } else if ((v = grab(/(?:ref(?:erence)?\s*(?:no\.?)?(?:\s*\([^)]*\))?|po\s*(?:no\.?)?|challan\s*(?:no\.?)?|invoice\s*(?:no\.?)?)[:\s\-]*(.*)$/i))) {
      const cleanedRef = v.replace(/^([A-Z]{2,4})O(\d{3,})/i, "$10$2").split(/\s+/)[0];
      if (cleanedRef && cleanedRef.length >= 3) setIf("po_reference", cleanedRef);
    } else if ((v = grab(/(?:purpose|reason|remarks?)[:\s\-]*(.*)$/i))) {
      if (v && v.length <= 80 && !/^sr\.?$/i.test(v)) setIf("purpose", v);
    } else if ((v = grab(/(?:department|dept\.?)[:\s\-]*(.*)$/i))) {
      setIf("department", v);
    } else if ((v = grab(/(?:driver\s*name|transport\s*name|transporter)[:\s\-]*(.*)$/i))) {
      setIf("driver_name", v);
    } else if ((v = grab(/(?:driver\s*(?:no\.?|phone|contact|mobile)|transport\s*(?:no\.?|phone|contact|mobile))[:\s\-]*(.*)$/i))) {
      setIf("driver_phone", v);
    } else if ((v = grab(/(?:^|\s)(?:state\s*name|state)[:\s\-]+([A-Za-z ]{3,28})/i))) {
      setIf("state_name", v.trim());
    } else if ((v = grab(/(?:mode\s*of\s*transport)[:\s\-]*(.*)$/i))) {
      if (!out.driver_name && v.length <= 28) setIf("driver_name", v);
    }

    // Detect "Initiator" footer line (e.g. "Amit Kumar Tripathi" above "Initiator")
    if (/^initiator$/i.test(line) && i > 0 && !out.consume_person) {
      const prev = cleanLines[i - 1];
      if (prev && prev.length >= 3 && prev.length <= 36 && /^[A-Za-z.\s]+$/.test(prev)) {
        setIf("consume_person", prev);
      }
    }
  }

  // Fallback Sender Company Name & Address for 3rd-party Delivery Challans (e.g. TRINITY TOUCH PRIVATE LTD)
  if (!out.party_name) {
    for (let i = 0; i < Math.min(cleanLines.length, 25); i++) {
      const ln = cleanLines[i];
      if (/international\s+mechatronics|delivery\s+challan|^for\s+|original\s+for|duplicate\s+for|triplicate\s+for/i.test(ln)) continue;
      if (/\b(private\s+ltd|pvt\.?\s*ltd|limited|llp|enterprises|industries|engineering|traders|works)\b/i.test(ln)) {
        setIf("party_name", ln.replace(/^for\s+/i, "").trim());
        // Grab next 1-3 address lines until CIN / GSTIN / Tel / Details
        const addrParts = [];
        for (let j = i + 1; j < Math.min(i + 5, cleanLines.length); j++) {
          const al = cleanLines[j];
          if (/^(cin|gst|gstin|tel|ph|phone|website|email|details\s+of|challan\s+no|gate\s+pass)/i.test(al)) break;
          if (al.length >= 4) addrParts.push(al);
        }
        if (addrParts.length && !out.party_address) {
          setIf("party_address", addrParts.join(", "));
        }
        break;
      }
    }
  }

  // Also grab "Website:" email fallback if no email on challan (skip if invalid)
  // Parse numbered line items (supports optional unit token & commas in rates/amounts)
  const scannedItems = [];
  for (let i = 0; i < cleanLines.length; i++) {
    const ln = cleanLines[i];
    const mItem = ln.match(/^(\d{1,2})\s+([A-Za-z0-9][A-Za-z0-9\s\-xX\/().]{3,65}?)\s+(\d+(?:,\d{3})*(?:\.\d{1,3})?)\s+(?:(EA|NOS|PCS|SET|KG|KGS|MTR|M|BOX|LOT|PAIR|UNIT)\s+)?(\d+(?:,\d{3})*(?:\.\d{1,4})?)\s+(\d+(?:,\d{3})*(?:\.\d{1,2})?)/i);
    if (mItem) {
      scannedItems.push({
        item_code: "",
        item_name: mItem[2].trim(),
        hsn_sac: "",
        unit: (mItem[4] || "PCS").toUpperCase(),
        qty: parseFloat(mItem[3].replace(/,/g, "")) || 1,
        rate: parseFloat(mItem[5].replace(/,/g, "")) || 0,
        remarks: "",
      });
    }
  }
  if (scannedItems.length) out.items = scannedItems;

  // Fallback state detection from document text if GSTIN wasn't clear
  if (!out.party_gstin && !out.state_name && typeof INDIAN_STATES !== "undefined") {
    const lowerText = text.toLowerCase();
    const matchedState = INDIAN_STATES.find((st) => st.name && lowerText.includes(st.name.toLowerCase()));
    if (matchedState) setIf("state_name", matchedState.name);
  }

  return out;
}

async function runOcrPass(Tesseract, imageSource, label, showStatus) {
  const res = await Tesseract.recognize(imageSource, "eng", {
    logger: (m) => {
      if (m.status === "recognizing text" && typeof m.progress === "number") {
        showStatus(`${label}... ${Math.round(m.progress * 100)}%`);
      }
    },
  });
  const text = (res && res.data && res.data.text) || "";
  const confidence = Number((res && res.data && res.data.confidence) || 0);
  const parsed = parseScannedDocumentText(text);
  const fieldCount = Object.keys(parsed).length;
  return { text, confidence, parsed, fieldCount };
}

// ---------------- Gallery (Scanned Images & PDFs) & Red Alert Helpers ----------------
const GALLERY_STORAGE_KEY = "gateflow_scanned_gallery_v1";
const UPDATE_REMINDER_KEY = "gateflow_last_update_reminder";
const GALLERY_MAX_BYTES = 4.2 * 1024 * 1024; // ~4.2 MB safe localStorage quota

function loadGalleryItems() {
  try {
    const raw = localStorage.getItem(GALLERY_STORAGE_KEY);
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}

function getGalleryStorageBytes() {
  try {
    const raw = localStorage.getItem(GALLERY_STORAGE_KEY) || "";
    return raw.length * 2;
  } catch {
    return 0;
  }
}

function getGalleryStoragePct() {
  return Math.min(100, Math.round((getGalleryStorageBytes() / GALLERY_MAX_BYTES) * 100));
}

function updateGalleryBadge() {
  const items = loadGalleryItems();
  const badge = document.getElementById("navGalleryBadge");
  if (badge) badge.textContent = String(items.length);
}

function isUpdateReminderDue() {
  const last = Number(localStorage.getItem(UPDATE_REMINDER_KEY) || 0);
  if (!last) {
    localStorage.setItem(UPDATE_REMINDER_KEY, String(Date.now()));
    return false;
  }
  const days15 = 15 * 24 * 60 * 60 * 1000;
  return Date.now() - last >= days15;
}

function ackUpdateReminder() {
  localStorage.setItem(UPDATE_REMINDER_KEY, String(Date.now()));
  showToast("Data update reminder reset for next 15 days");
}

function showRedPopupAlert(msg) {
  const wrap = document.getElementById("toastContainer");
  if (!wrap) return showToast(msg, true);
  const el = document.createElement("div");
  el.className = "toast alert-red";
  el.textContent = msg;
  wrap.appendChild(el);
  setTimeout(() => el.remove(), 6000);
}

function saveToGallery({ name, fileType, passNo, filledCount, dataUrl }) {
  const items = loadGalleryItems();
  const entry = {
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    name: name || "Scanned Document",
    fileType: fileType || "image",
    passNo: passNo || "-",
    filledCount: filledCount || 0,
    createdAt: new Date().toISOString().slice(0, 16).replace("T", " "),
    dataUrl: dataUrl || "",
  };
  items.unshift(entry);
  try {
    localStorage.setItem(GALLERY_STORAGE_KEY, JSON.stringify(items.slice(0, 60)));
  } catch {
    showRedPopupAlert("Gallery storage is FULL! Cannot save more scanned images.");
  }
  updateGalleryBadge();
  const pct = getGalleryStoragePct();
  if (pct >= 80) {
    showRedPopupAlert(`Alert: Gallery image storage is ${pct}% full!`);
  }
  if (state.activeTab === "gallery") renderGallery();
}

window.deleteGalleryItem = function (id) {
  const items = loadGalleryItems().filter((it) => String(it.id) !== String(id));
  localStorage.setItem(GALLERY_STORAGE_KEY, JSON.stringify(items));
  updateGalleryBadge();
  renderGallery();
  showToast("Deleted from Gallery");
};

function renderGallery() {
  const grid = document.getElementById("galleryGrid");
  const pill = document.getElementById("galleryStoragePill");
  if (!grid) return;
  const items = loadGalleryItems();
  const pct = getGalleryStoragePct();
  if (pill) {
    pill.textContent = `Storage: ${pct}% used (${items.length} file${items.length === 1 ? "" : "s"})`;
    pill.classList.toggle("is-full", pct >= 80);
  }
  updateGalleryBadge();
  if (!items.length) {
    grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1;">No scanned documents yet. Click <strong>Scan Image / PDF</strong> to scan &amp; save your first document.</div>`;
    return;
  }
  grid.innerHTML = items.map((it) => `
    <div class="gallery-card">
      <div class="gallery-thumb">
        ${it.fileType === "pdf"
          ? `<div class="gallery-pdf-badge">PDF</div>`
          : `<img src="${it.dataUrl}" alt="${esc(it.name)}" />`}
      </div>
      <div class="gallery-meta">
        <div class="gallery-name" title="${esc(it.name)}">${esc(it.name)}</div>
        <div class="gallery-sub mono">${esc(it.passNo)} &bull; ${it.filledCount} fields</div>
        <div class="gallery-sub">${esc(it.createdAt)}</div>
        <div class="gallery-actions">
          ${it.dataUrl ? `
            <a class="act-btn" href="${it.dataUrl}" target="_blank" rel="noopener">View</a>
            <a class="act-btn" href="${it.dataUrl}" download="${esc(it.name)}">Download</a>` : ""}
          <button type="button" class="act-btn danger" onclick="deleteGalleryItem('${esc(it.id).replace(/'/g, "\\'")}')">Delete</button>
        </div>
      </div>
    </div>
  `).join("");
}

// PDF.js loader for scanning PDF files directly
let _pdfJsPromise = null;
function loadPdfJs() {
  if (window.pdfjsLib) return Promise.resolve(window.pdfjsLib);
  if (_pdfJsPromise) return _pdfJsPromise;
  _pdfJsPromise = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.min.js";
    script.async = true;
    script.onload = () => {
      if (window.pdfjsLib) {
        window.pdfjsLib.GlobalWorkerOptions.workerSrc = "https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.worker.min.js";
        resolve(window.pdfjsLib);
      } else {
        reject(new Error("PDF reader failed to load"));
      }
    };
    script.onerror = () => {
      _pdfJsPromise = null;
      reject(new Error("Could not load PDF scanner. Check internet connection."));
    };
    document.head.appendChild(script);
  });
  return _pdfJsPromise;
}

async function makeCompressedThumb(file) {
  if (file.type === "application/pdf") return "";
  try {
    const img = await loadImageElement(file);
    const maxW = 520;
    const scale = img.width > maxW ? maxW / img.width : 1;
    const c = document.createElement("canvas");
    c.width = Math.round(img.width * scale);
    c.height = Math.round(img.height * scale);
    c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
    return c.toDataURL("image/jpeg", 0.68);
  } catch {
    return "";
  }
}

async function lookupExistingPassSmart(parsed, rawText = "", fileName = "") {
  try {
    const res = await api("/api/passes");
    const rows = res.passes || res.rows || [];
    if (!rows.length) return null;

    const norm = (s) => String(s || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
    const hay = norm(`${fileName} ${rawText}`);
    const targetPass = norm(parsed.pass_no);
    const targetSuffix = norm(parsed.pass_no_suffix);
    const targetVeh = norm(parsed.vehicle_no);
    const targetPo = norm(parsed.po_reference);
    const targetEway = norm(parsed.eway_bill_no);

    let hit = null;
    if (targetPass) {
      hit = rows.find((r) => norm(r.pass_no) === targetPass);
    }
    if (!hit && targetSuffix) {
      hit = rows.find((r) => norm(r.pass_no).endsWith(targetSuffix));
    }
    if (!hit && targetPo.length >= 5) {
      hit = rows.find((r) => norm(r.po_reference) && norm(r.po_reference) === targetPo);
    }
    if (!hit && targetVeh.length >= 6) {
      hit = rows.find((r) => norm(r.vehicle_no) && norm(r.vehicle_no) === targetVeh);
    }
    if (!hit && targetEway.length >= 6) {
      hit = rows.find((r) => norm(r.eway_bill_no) && norm(r.eway_bill_no) === targetEway);
    }
    // Last fallback: check if any existing pass_no (or its numeric suffix) appears in the OCR text/filename
    if (!hit && hay.length >= 6) {
      hit = rows.find((r) => {
        const pNorm = norm(r.pass_no);
        return pNorm.length >= 8 && hay.includes(pNorm);
      });
    }
    if (!hit) return null;
    const full = await api(`/api/passes/${hit.id}`);
    return full && full.id ? full : null;
  } catch {
    return null;
  }
}

function fillFormFromPassObject(gp) {
  const ptype = gp.pass_type === "NRGP" ? "NRGP" : "RGP";
  setFormType(ptype, false);

  const setVal = (id, val) => {
    const el = document.getElementById(id);
    if (!el || val === undefined || val === null || val === "") return 0;
    el.value = String(val);
    el.dispatchEvent(new Event("change", { bubbles: true }));
    return 1;
  };

  let count = 0;
  count += setVal("fPassNo", gp.pass_no);
  count += setVal("fIssueDate", gp.issue_date);
  if (ptype === "RGP") count += setVal("fExpReturnDate", gp.expected_return_date);
  if (gp.department) {
    setDepartmentValue(gp.department);
    count += 1;
  }
  count += setVal("fConsumePerson", gp.consume_person);
  count += setVal("fPoRef", gp.po_reference);
  count += setVal("fPurpose", gp.purpose);
  count += setVal("fPartyName", gp.party_name);
  count += setVal("fPartyAddress", gp.party_address);
  count += setVal("fPartyGstin", gp.party_gstin);
  count += setVal("fPartyEmail", gp.party_email);
  count += setVal("fPartyKindAttend", gp.party_kind_attend);
  count += setVal("fPartyPhone", gp.party_phone);
  if (gp.party_state_name) count += setVal("fPartyStateName", gp.party_state_name);
  if (gp.party_state_code) count += setVal("fPartyStateCode", gp.party_state_code);
  count += setVal("fVehicleNo", gp.vehicle_no);
  count += setVal("fEwayNo", gp.eway_bill_no);
  count += setVal("fDriverName", gp.driver_name);
  count += setVal("fDriverPhone", gp.driver_phone);
  if (gp.notes) setVal("fNotes", gp.notes);

  if (Array.isArray(gp.items) && gp.items.length > 0) {
    state.formItems = gp.items.map((it) => ({
      item_code: it.item_code || "",
      item_name: it.item_name || "",
      hsn_sac: it.hsn_sac || "",
      unit: it.unit || "PCS",
      qty: Number(it.qty || 1),
      rate: Number(it.rate || 0),
      remarks: it.remarks || "",
    }));
    renderItemEditorRows();
  }
  return count;
}

async function scanDocumentImage(file) {
  const statusEl = document.getElementById("docScanStatus");
  const btn = document.getElementById("docScanBtn");
  const topBtn = document.getElementById("topbarScanBtn");
  const isPdf = file.type === "application/pdf" || /\.pdf$/i.test(file.name || "");
  const thumbUrl = isPdf ? "" : URL.createObjectURL(file);

  const showStatus = (msg, cls = "") => {
    if (!statusEl) return;
    statusEl.className = `doc-scan-status${cls ? ` ${cls}` : ""}`;
    statusEl.style.display = "block";
    const thumbHtml = thumbUrl ? `<img src="${thumbUrl}" class="doc-scan-preview-thumb" alt="Scanned doc" />` : `<span class="rd-badge pdf" style="margin-right:8px;">PDF</span>`;
    statusEl.innerHTML = `${thumbHtml}<span>${esc(msg)}</span>`;
  };

  if (btn) btn.disabled = true;
  if (topBtn) topBtn.disabled = true;
  showStatus(isPdf ? `Reading PDF "${file.name}"...` : `Scanning "${file.name}"...`);

  try {
    let best = { text: "", confidence: 0, parsed: {}, fieldCount: 0 };

    if (isPdf) {
      const pdfjsLib = await loadPdfJs();
      const buf = await file.arrayBuffer();
      const pdf = await pdfjsLib.getDocument({ data: buf }).promise;
      let extracted = "";
      for (let i = 1; i <= Math.min(2, pdf.numPages); i++) {
        const page = await pdf.getPage(i);
        const content = await page.getTextContent();
        // Reconstruct lines using Y-coordinate so label/value regexes work properly
        const rowsMap = new Map();
        for (const it of content.items) {
          const s = String(it.str || "").trim();
          if (!s) continue;
          const yKey = Math.round((it.transform && it.transform[5] ? it.transform[5] : 0) / 3) * 3;
          if (!rowsMap.has(yKey)) rowsMap.set(yKey, []);
          rowsMap.get(yKey).push({ x: (it.transform && it.transform[4]) || 0, s });
        }
        const sortedYs = [...rowsMap.keys()].sort((a, b) => b - a);
        for (const yKey of sortedYs) {
          const rowItems = rowsMap.get(yKey).sort((a, b) => a.x - b.x);
          extracted += rowItems.map((r) => r.s).join(" ") + "\n";
        }
      }
      best = {
        text: extracted,
        confidence: extracted.trim().length > 25 ? 95 : 0,
        parsed: parseScannedDocumentText(extracted, file.name),
        fieldCount: 0,
      };
      best.fieldCount = Object.keys(best.parsed).length;

      // Fallback to OCR if PDF is scanned/image-only
      if (best.text.trim().length < 25) {
        const page1 = await pdf.getPage(1);
        const vp = page1.getViewport({ scale: 2.0 });
        const c = document.createElement("canvas");
        c.width = vp.width;
        c.height = vp.height;
        await page1.render({ canvasContext: c.getContext("2d"), viewport: vp }).promise;
        const Tesseract = await loadTesseractJs();
        best = await runOcrPass(Tesseract, c.toDataURL("image/png"), "Scanning image PDF", showStatus);
        best.parsed = parseScannedDocumentText(best.text, file.name);
        best.fieldCount = Object.keys(best.parsed).length;
      }
    } else {
      const [Tesseract, img] = await Promise.all([loadTesseractJs(), loadImageElement(file)]);
      const { grayDataUrl, otsuDataUrl, bwDataUrl } = buildEnhancedOcrCanvases(img);

      best = await runOcrPass(Tesseract, grayDataUrl, "Scanning document (Pass 1/3)", showStatus);
      best.parsed = parseScannedDocumentText(best.text, file.name);
      best.fieldCount = Object.keys(best.parsed).length;

      const mergePass = (p) => {
        const parsedP = parseScannedDocumentText(p.text, file.name);
        const mergedParsed = { ...best.parsed };
        Object.entries(parsedP).forEach(([k, v]) => {
          if (!mergedParsed[k] && v) mergedParsed[k] = v;
        });
        best = {
          text: `${best.text}\n${p.text}`.trim(),
          confidence: Math.max(best.confidence, p.confidence),
          parsed: mergedParsed,
          fieldCount: Object.keys(mergedParsed).length,
        };
      };

      if (best.fieldCount < 4 || best.confidence < 78) {
        const p2 = await runOcrPass(Tesseract, otsuDataUrl, "Cleaning image & re-scanning (Pass 2/3)", showStatus);
        mergePass(p2);
      }
      if (best.fieldCount < 3 || best.confidence < 70) {
        const p3 = await runOcrPass(Tesseract, bwDataUrl, "Enhancing low-quality photo (Pass 3/3)", showStatus);
        mergePass(p3);
      }
      if (best.fieldCount === 0 && best.text.trim().length < 20) {
        const p4 = await runOcrPass(Tesseract, file, "Trying direct scan", showStatus);
        mergePass(p4);
      }
    }

    if (!best.text.trim()) {
      showStatus("No readable text found. Please upload a clearer photo or PDF.", "error");
      return;
    }

    const parsed = best.parsed;
    let filledCount = 0;
    let targetType = "RGP";

    // Step 1: Smart match existing RGP/NRGP pass in database (pass_no, suffix, PO ref, vehicle, e-way, filename)
    const existingPass = await lookupExistingPassSmart(parsed, best.text, file.name);
    if (existingPass) {
      targetType = existingPass.pass_type === "NRGP" ? "NRGP" : "RGP";
      filledCount = fillFormFromPassObject(existingPass);
    } else {
      // Step 2: Switch RGP / NRGP BEFORE filling fields so nothing gets cleared
      if (parsed.detected_type === "NRGP") {
        targetType = "NRGP";
      } else if (parsed.detected_type === "RGP") {
        targetType = "RGP";
      } else if (parsed.pass_no && parsed.pass_no.startsWith("NRGP")) {
        targetType = "NRGP";
      } else if (parsed.pass_no && parsed.pass_no.startsWith("RGP")) {
        targetType = "RGP";
      }
      setFormType(targetType, false);

      const fieldMap = {
        pass_no: "fPassNo",
        issue_date: "fIssueDate",
        expected_return_date: "fExpReturnDate",
        consume_person: "fConsumePerson",
        po_reference: "fPoRef",
        purpose: "fPurpose",
        party_name: "fPartyName",
        party_address: "fPartyAddress",
        party_gstin: "fPartyGstin",
        party_email: "fPartyEmail",
        party_kind_attend: "fPartyKindAttend",
        party_phone: "fPartyPhone",
        vehicle_no: "fVehicleNo",
        eway_bill_no: "fEwayNo",
        driver_name: "fDriverName",
        driver_phone: "fDriverPhone",
      };

      Object.entries(fieldMap).forEach(([key, elId]) => {
        if (!parsed[key]) return;
        const el = document.getElementById(elId);
        if (!el) return;
        el.value = parsed[key];
        el.dispatchEvent(new Event("change", { bubbles: true }));
        filledCount += 1;
      });

      // Match saved partner from cache if any GSTIN/email/phone/name matches
      const matchedParty = (state.parties || []).find((pt) => {
        if (parsed.party_gstin && String(pt.gstin || "").toUpperCase() === parsed.party_gstin.toUpperCase()) return true;
        if (parsed.party_email && String(pt.email || "").toLowerCase() === parsed.party_email.toLowerCase()) return true;
        if (parsed.party_phone && String(pt.phone || "").replace(/\D/g, "").endsWith(parsed.party_phone)) return true;
        if (parsed.party_name && String(pt.name || "").toLowerCase().includes(parsed.party_name.toLowerCase())) return true;
        return false;
      });
      if (matchedParty) {
        applyPartyFields(matchedParty);
        filledCount = Math.max(filledCount, 6);
      }

      if (parsed.state_name && !parsed.party_gstin) {
        const stateSel = document.getElementById("fPartyStateName");
        if (stateSel) {
          const opt = [...stateSel.options].find((o) =>
            o.value.toLowerCase().includes(parsed.state_name.toLowerCase()) ||
            parsed.state_name.toLowerCase().includes(o.value.toLowerCase())
          );
          if (opt && opt.value) {
            stateSel.value = opt.value;
            stateSel.dispatchEvent(new Event("change", { bubbles: true }));
            filledCount += 1;
          }
        }
      }

      if (parsed.department) {
        setDepartmentValue(parsed.department);
        filledCount += 1;
      }

      if (Array.isArray(parsed.items) && parsed.items.length > 0) {
        state.formItems = parsed.items;
        renderItemEditorRows();
        filledCount += parsed.items.length;
      }
    }

    // Save scanned image / PDF to Gallery automatically
    const savedThumb = await makeCompressedThumb(file);
    saveToGallery({
      name: file.name,
      fileType: isPdf ? "pdf" : "image",
      passNo: (existingPass && existingPass.pass_no) || parsed.pass_no || document.getElementById("fPassNo")?.value || "-",
      filledCount,
      dataUrl: savedThumb,
    });

    if (filledCount > 0) {
      showStatus(`${targetType} form auto-filled (${filledCount} fields) & saved to Gallery.`, "success");
      showToast(`${targetType} auto-filled (${filledCount} fields)`);
    } else {
      showStatus("Saved to Gallery. Please upload a clearer photo so details can fill into the form.", "error");
    }
  } catch (err) {
    showStatus(err.message || "Document scan failed.", "error");
    showToast(err.message || "Document scan failed", true);
  } finally {
    if (btn) btn.disabled = false;
    if (topBtn) topBtn.disabled = false;
  }
}

function highlightRequiredStars() {
  document.querySelectorAll(".field label, .items-editor-table th").forEach((el) => {
    if (el.dataset.starStyled) return;
    if (el.textContent.includes("*")) {
      el.innerHTML = el.innerHTML.replace(/\*/g, '<span class="req-star">*</span>');
    }
    el.dataset.starStyled = "1";
  });
}

// ---------------- Offline PWA Install & Service Worker ----------------
let _deferredInstallPrompt = null;
function initOfflinePwa() {
  const installBtn = document.getElementById("installAppBtn");
  const isStandalone =
    window.matchMedia("(display-mode: standalone)").matches ||
    window.matchMedia("(display-mode: window-controls-overlay)").matches ||
    window.navigator.standalone === true;
  const fromDesktopApp = new URLSearchParams(window.location.search).get("installed") === "1";

  if (fromDesktopApp) {
    try { localStorage.setItem("gateflow_desktop_installed", "1"); } catch {}
  }

  const isInstalled = isStandalone || fromDesktopApp;

  if (installBtn) {
    installBtn.style.display = isInstalled ? "none" : "inline-flex";
  }

  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    _deferredInstallPrompt = e;
  });
  if (installBtn) {
    installBtn.addEventListener("click", async () => {
      if (_deferredInstallPrompt) {
        _deferredInstallPrompt.prompt();
        try {
          const choice = await _deferredInstallPrompt.userChoice;
          if (choice && choice.outcome === "accepted") {
            installBtn.style.display = "none";
          }
        } finally {
          _deferredInstallPrompt = null;
        }
      } else {
        openModal("installHelpModal");
      }
    });
  }
  window.addEventListener("appinstalled", () => {
    _deferredInstallPrompt = null;
    if (installBtn) installBtn.style.display = "none";
    showToast("GateFlow ERP installed! You can now open it offline.");
  });
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }
}

// ---------------- Inventory Module ----------------
state.invFilters = { stock_filter: "ALL", category: "ALL", search: "" };
state.invTxnFilters = { txn_type: "ALL", search: "" };
state.selectedInvTile = "inv_total";

function updateInvBadge(lowCount) {
  const b = document.getElementById("navInvLowBadge");
  if (b) b.textContent = String(lowCount || 0);
}

async function loadInvDashboard() {
  try {
    const data = await api("/api/inventory/dashboard");
    const k = data.kpis || {};
    updateInvBadge(k.low_or_out_count || 0);

    const statusWrap = document.getElementById("invStatusCardWrap");
    if (statusWrap) {
      const totalWave = [2, 3, 4, 5, Math.max(1, k.total_items - 1), k.total_items || 0];
      const lowWave = [0, 1, 1, 2, Math.max(0, k.low_or_out_count - 1), k.low_or_out_count || 0];
      const okWave = [1, 2, 2, 3, Math.max(0, k.in_stock_count - 1), k.in_stock_count || 0];
      statusWrap.innerHTML = `
        <div class="status-pair-grid">
          <div class="card rgp-status-card">
            <div class="card-head rgp-status-head">
              <h2 class="card-title">Inventory Status</h2>
              <p class="card-desc">Total, low stock and healthy in-stock store items</p>
            </div>
            <div class="rgp-status-split">
              <button type="button" class="rgp-status-item is-total" data-inv-tile="inv_total" onclick="selectInvTile('inv_total', this)">
                <div class="rgp-status-label">
                  <span class="rgp-status-dot total"></span>
                  <span>Total Items</span>
                </div>
                <div class="rgp-status-val">${k.total_items ?? 0}</div>
                <div class="rgp-status-spark">${buildSparklineSvg(totalWave, false, "inv_b")}</div>
                <div class="rgp-status-meta">${fmtQty(k.total_qty || 0)} total units</div>
              </button>
              <div class="rgp-status-divider" aria-hidden="true"></div>
              <button type="button" class="rgp-status-item is-open" data-inv-tile="inv_low" onclick="selectInvTile('inv_low', this)">
                <div class="rgp-status-label">
                  <span class="rgp-status-dot open"></span>
                  <span>Low / Out</span>
                </div>
                <div class="rgp-status-val">${k.low_or_out_count ?? 0}</div>
                <div class="rgp-status-spark">${buildSparklineSvg(lowWave, false, "inv_r")}</div>
                <div class="rgp-status-meta">${k.out_of_stock_count ?? 0} out of stock</div>
              </button>
              <div class="rgp-status-divider" aria-hidden="true"></div>
              <button type="button" class="rgp-status-item is-close" data-inv-tile="inv_ok" onclick="selectInvTile('inv_ok', this)">
                <div class="rgp-status-label">
                  <span class="rgp-status-dot close"></span>
                  <span>In Stock</span>
                </div>
                <div class="rgp-status-val">${k.in_stock_count ?? 0}</div>
                <div class="rgp-status-spark">${buildSparklineSvg(okWave, false, "inv_g")}</div>
                <div class="rgp-status-meta">Healthy level</div>
              </button>
            </div>
          </div>
        </div>
      `;
    }

    const moveWrap = document.getElementById("invMovementCardWrap");
    if (moveWrap) {
      const allWave = [1, 2, 3, 4, Math.max(1, (k.total_txn_count || 0) - 1), k.total_txn_count || 0];
      const outWave = [0, 1, 1, 2, Math.max(0, (k.out_txn_count || 0) - 1), k.out_txn_count || 0];
      const inWave = [1, 1, 2, 2, Math.max(0, (k.in_txn_count || 0) - 1), k.in_txn_count || 0];
      moveWrap.innerHTML = `
        <div class="status-pair-grid">
          <div class="card rgp-status-card">
            <div class="card-head rgp-status-head">
              <h2 class="card-title">Stock Movement</h2>
              <p class="card-desc">Live stock valuation with inward &amp; outward entries</p>
            </div>
            <div class="rgp-status-split">
              <button type="button" class="rgp-status-item is-total" data-inv-tile="inv_txn_all" onclick="selectInvTile('inv_txn_all', this)">
                <div class="rgp-status-label">
                  <span class="rgp-status-dot total"></span>
                  <span>All Logs</span>
                </div>
                <div class="rgp-status-val">${k.total_txn_count ?? 0}</div>
                <div class="rgp-status-spark">${buildSparklineSvg(allWave, false, "inv_tb")}</div>
                <div class="rgp-status-meta">${fmtMoney(k.total_value || 0)}</div>
              </button>
              <div class="rgp-status-divider" aria-hidden="true"></div>
              <button type="button" class="rgp-status-item is-open" data-inv-tile="inv_txn_out" onclick="selectInvTile('inv_txn_out', this)">
                <div class="rgp-status-label">
                  <span class="rgp-status-dot open"></span>
                  <span>Stock Out</span>
                </div>
                <div class="rgp-status-val">${k.out_txn_count ?? 0}</div>
                <div class="rgp-status-spark">${buildSparklineSvg(outWave, false, "inv_tr")}</div>
                <div class="rgp-status-meta">Issued to dept.</div>
              </button>
              <div class="rgp-status-divider" aria-hidden="true"></div>
              <button type="button" class="rgp-status-item is-close" data-inv-tile="inv_txn_in" onclick="selectInvTile('inv_txn_in', this)">
                <div class="rgp-status-label">
                  <span class="rgp-status-dot close"></span>
                  <span>Stock In</span>
                </div>
                <div class="rgp-status-val">${k.in_txn_count ?? 0}</div>
                <div class="rgp-status-spark">${buildSparklineSvg(inWave, false, "inv_tg")}</div>
                <div class="rgp-status-meta">Received in store</div>
              </button>
            </div>
          </div>
        </div>
      `;
    }

    const activeTile = state.selectedInvTile || "inv_total";
    const activeBtn = document.querySelector(`[data-inv-tile="${activeTile}"]`);
    selectInvTile(activeTile, activeBtn);
  } catch (err) {
    showToast(err.message, true);
  }
}

window.selectInvTile = async function (key, btnEl) {
  state.selectedInvTile = key;
  document.querySelectorAll("[data-inv-tile]").forEach((b) => b.classList.remove("is-selected"));
  if (btnEl) btnEl.classList.add("is-selected");

  const panel = document.getElementById("invDetailPanel");
  if (!panel) return;

  const isTxn = key.startsWith("inv_txn_");
  const meta = {
    inv_total: { title: "All Stock Items", sub: "Complete store inventory", tone: "total", filter: "ALL" },
    inv_low: { title: "Low / Out of Stock", sub: "Items needing reorder", tone: "open", filter: "LOW" },
    inv_ok: { title: "Healthy In-Stock Items", sub: "Above minimum stock alert", tone: "close", filter: "OK" },
    inv_txn_all: { title: "All Stock Movements", sub: "Latest IN & OUT store ledger", tone: "total", filter: "ALL" },
    inv_txn_out: { title: "Stock Out Entries", sub: "Material issued from store", tone: "open", filter: "OUT" },
    inv_txn_in: { title: "Stock In Entries", sub: "Material received into store", tone: "close", filter: "IN" },
  }[key] || { title: "Inventory Details", sub: "", tone: "total", filter: "ALL" };

  try {
    if (isTxn) {
      const res = await api(`/api/inventory/txns?txn_type=${encodeURIComponent(meta.filter)}`);
      const rows = res.txns || [];
      const rowsHtml = rows.length
        ? rows.map((t) => `
          <div class="ddp-row" onclick="switchTab('inv-txns')">
            <div class="ddp-row-main">
              <div class="ddp-row-title">${esc(t.item_code)} &bull; ${esc(t.item_name)}</div>
              <div class="ddp-row-sub">${esc(t.txn_date || "-")}${t.department ? ` &bull; ${esc(t.department)}` : ""}${t.ref_no ? ` &bull; ${esc(t.ref_no)}` : ""}</div>
            </div>
            <div class="ddp-row-right">
              <div class="ddp-amount">${t.txn_type === "IN" ? "+" : "-"}${fmtQty(t.qty)} ${esc(t.unit || "")}</div>
              <span class="ddp-count-pill ${t.txn_type === "IN" ? "close" : "open"}">${esc(t.txn_type)}</span>
            </div>
          </div>`).join("")
        : `<div class="empty-state">No movement entries yet.</div>`;

      panel.innerHTML = `
        <div class="ddp-head">
          <div class="ddp-title-wrap">
            <span class="rgp-status-dot ${meta.tone}"></span>
            <div>
              <h3 class="ddp-title">${esc(meta.title)}</h3>
              <p class="ddp-sub">${esc(meta.sub)}</p>
            </div>
          </div>
          <div style="display:flex;align-items:center;gap:8px;">
            <span class="ddp-count-pill ${meta.tone}">${rows.length}</span>
            <button type="button" class="btn btn-secondary btn-sm" onclick="switchTab('inv-txns')">Full Ledger &rarr;</button>
          </div>
        </div>
        <div class="ddp-list">${rowsHtml}</div>`;
      return;
    }

    const res = await api(`/api/inventory/items?stock_filter=${encodeURIComponent(meta.filter)}`);
    const items = res.items || [];
    const rowsHtml = items.length
      ? items.map((it) => {
          const stCls = it.stock_status === "In Stock" ? "close" : "open";
          return `
            <div class="ddp-row" onclick="openInvTxnModal(${it.id}, '${esc(it.item_code).replace(/'/g, "\\'")}', '${esc(it.item_name).replace(/'/g, "\\'")}', '${esc(it.unit).replace(/'/g, "\\'")}', ${Number(it.current_qty || 0)})">
              <div class="ddp-row-main">
                <div class="ddp-row-title mono">${esc(it.item_code)} &bull; ${esc(it.item_name)}</div>
                <div class="ddp-row-sub">${esc(it.category || "General")} &bull; ${esc(it.location || "Main Store")} &bull; Min ${fmtQty(it.min_qty)}</div>
              </div>
              <div class="ddp-row-right">
                <div class="ddp-amount">${fmtQty(it.current_qty)} ${esc(it.unit)}</div>
                <span class="ddp-count-pill ${stCls}">${esc(it.stock_status)}</span>
              </div>
            </div>`;
        }).join("")
      : `<div class="empty-state">No inventory items found in this category.</div>`;

    panel.innerHTML = `
      <div class="ddp-head">
        <div class="ddp-title-wrap">
          <span class="rgp-status-dot ${meta.tone}"></span>
          <div>
            <h3 class="ddp-title">${esc(meta.title)}</h3>
            <p class="ddp-sub">${esc(meta.sub)}</p>
          </div>
        </div>
        <div style="display:flex;align-items:center;gap:8px;">
          <span class="ddp-count-pill ${meta.tone}">${items.length}</span>
          <button type="button" class="btn btn-primary btn-sm" onclick="openAddInvItemModal()">+ Add Item</button>
        </div>
      </div>
      <div class="ddp-list">${rowsHtml}</div>`;
  } catch (err) {
    panel.innerHTML = `<div class="empty-state">${esc(err.message)}</div>`;
  }
};

async function loadInvItems() {
  try {
    const qs = new URLSearchParams({
      search: state.invFilters.search || "",
      category: state.invFilters.category || "ALL",
      stock_filter: state.invFilters.stock_filter || "ALL",
    });
    const res = await api(`/api/inventory/items?${qs.toString()}`);
    const items = res.items || [];
    const label = document.getElementById("invCountLabel");
    if (label) label.textContent = `Showing ${items.length} item${items.length === 1 ? "" : "s"}`;

    const catSel = document.getElementById("invCategoryFilter");
    if (catSel && catSel.options.length <= 1) {
      const cats = [...new Set(items.map((i) => i.category || "General"))].sort();
      cats.forEach((c) => {
        const opt = document.createElement("option");
        opt.value = c;
        opt.textContent = c;
        catSel.appendChild(opt);
      });
    }

    const wrap = document.getElementById("invItemsTableWrap");
    if (!wrap) return;
    if (!items.length) {
      wrap.innerHTML = `<div class="empty-state">No inventory items match the selected filter.</div>`;
      return;
    }
    wrap.innerHTML = `
      <table class="data-table">
        <thead>
          <tr>
            <th>Code</th>
            <th>Item Name</th>
            <th>Category</th>
            <th>Location</th>
            <th class="num">Qty</th>
            <th class="num">Min</th>
            <th class="num">Value</th>
            <th>Status</th>
            <th class="num">Action</th>
          </tr>
        </thead>
        <tbody>
          ${items.map((it) => {
            const pillCls = it.stock_status === "In Stock" ? "st-returned" : "st-overdue";
            return `
              <tr>
                <td class="mono">${esc(it.item_code)}</td>
                <td><strong>${esc(it.item_name)}</strong></td>
                <td>${esc(it.category || "General")}</td>
                <td>${esc(it.location || "-")}</td>
                <td class="num"><strong>${fmtQty(it.current_qty)}</strong> ${esc(it.unit)}</td>
                <td class="num">${fmtQty(it.min_qty)}</td>
                <td class="num">${fmtMoney(it.stock_value || 0)}</td>
                <td><span class="status-pill ${pillCls}">${esc(it.stock_status)}</span></td>
                <td class="num">
                  <button class="act-btn" onclick="openInvTxnModal(${it.id}, '${esc(it.item_code).replace(/'/g, "\\'")}', '${esc(it.item_name).replace(/'/g, "\\'")}', '${esc(it.unit).replace(/'/g, "\\'")}', ${Number(it.current_qty || 0)})">In / Out</button>
                </td>
              </tr>`;
          }).join("")}
        </tbody>
      </table>`;
  } catch (err) {
    showToast(err.message, true);
  }
}

async function loadInvTxns() {
  try {
    const qs = new URLSearchParams({
      search: state.invTxnFilters.search || "",
      txn_type: state.invTxnFilters.txn_type || "ALL",
    });
    const res = await api(`/api/inventory/txns?${qs.toString()}`);
    const txns = res.txns || [];
    const label = document.getElementById("invTxnCountLabel");
    if (label) label.textContent = `Showing ${txns.length} movement entr${txns.length === 1 ? "y" : "ies"}`;

    const wrap = document.getElementById("invTxnsTableWrap");
    if (!wrap) return;
    if (!txns.length) {
      wrap.innerHTML = `<div class="empty-state">No stock movements recorded yet.</div>`;
      return;
    }
    wrap.innerHTML = `
      <table class="data-table">
        <thead>
          <tr>
            <th>Date</th>
            <th>Type</th>
            <th>Code</th>
            <th>Item Name</th>
            <th class="num">Qty</th>
            <th>Ref No</th>
            <th>Department</th>
            <th>Person</th>
            <th>Remarks</th>
          </tr>
        </thead>
        <tbody>
          ${txns.map((t) => `
            <tr>
              <td class="mono">${esc(t.txn_date || "-")}</td>
              <td><span class="status-pill ${t.txn_type === "IN" ? "st-returned" : "st-overdue"}">${esc(t.txn_type)}</span></td>
              <td class="mono">${esc(t.item_code)}</td>
              <td><strong>${esc(t.item_name)}</strong></td>
              <td class="num"><strong>${t.txn_type === "IN" ? "+" : "-"}${fmtQty(t.qty)}</strong> ${esc(t.unit || "")}</td>
              <td class="mono">${esc(t.ref_no || "-")}</td>
              <td>${esc(t.department || "-")}</td>
              <td>${esc(t.person_name || "-")}</td>
              <td>${esc(t.remarks || "-")}</td>
            </tr>`).join("")}
        </tbody>
      </table>`;
  } catch (err) {
    showToast(err.message, true);
  }
}

window.openAddInvItemModal = function () {
  const form = document.getElementById("invItemForm");
  if (form) form.reset();
  document.getElementById("invCategory").value = "General";
  document.getElementById("invUnit").value = "PCS";
  document.getElementById("invQty").value = "0";
  document.getElementById("invMinQty").value = "5";
  document.getElementById("invLocation").value = "Main Store";
  openModal("invItemModal");
};

window.openInvTxnModal = function (itemId, code, name, unit, curQty) {
  document.getElementById("invTxnForm").reset();
  document.getElementById("invTxnItemId").value = String(itemId);
  document.getElementById("invTxnDate").value = todayStr();
  document.getElementById("invTxnModalTitle").textContent = "Record Stock In / Out";
  document.getElementById("invTxnModalSub").textContent = `${code} — ${name} (Available: ${fmtQty(curQty)} ${unit})`;
  openModal("invTxnModal");
};

function initInventoryEvents() {
  document.getElementById("addInvItemBtn")?.addEventListener("click", openAddInvItemModal);

  document.querySelectorAll("#invStockSegments .seg-btn").forEach((b) => {
    b.addEventListener("click", () => {
      document.querySelectorAll("#invStockSegments .seg-btn").forEach((x) => x.classList.remove("active"));
      b.classList.add("active");
      state.invFilters.stock_filter = b.dataset.invfilter || "ALL";
      loadInvItems();
    });
  });

  document.getElementById("invCategoryFilter")?.addEventListener("change", (e) => {
    state.invFilters.category = e.target.value;
    loadInvItems();
  });
  document.getElementById("invSearchInput")?.addEventListener("input", (e) => {
    state.invFilters.search = e.target.value;
    loadInvItems();
  });

  document.querySelectorAll("#invTxnSegments .seg-btn").forEach((b) => {
    b.addEventListener("click", () => {
      document.querySelectorAll("#invTxnSegments .seg-btn").forEach((x) => x.classList.remove("active"));
      b.classList.add("active");
      state.invTxnFilters.txn_type = b.dataset.txntype || "ALL";
      loadInvTxns();
    });
  });
  document.getElementById("invTxnSearchInput")?.addEventListener("input", (e) => {
    state.invTxnFilters.search = e.target.value;
    loadInvTxns();
  });

  document.getElementById("invItemForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api("/api/inventory/items", {
        method: "POST",
        body: JSON.stringify({
          item_code: document.getElementById("invCode").value.trim(),
          item_name: document.getElementById("invName").value.trim(),
          category: document.getElementById("invCategory").value.trim(),
          hsn_sac: document.getElementById("invHsn").value.trim(),
          unit: document.getElementById("invUnit").value.trim(),
          current_qty: Number(document.getElementById("invQty").value || 0),
          min_qty: Number(document.getElementById("invMinQty").value || 0),
          rate: Number(document.getElementById("invRate").value || 0),
          location: document.getElementById("invLocation").value.trim(),
          remarks: document.getElementById("invRemarks").value.trim(),
        }),
      });
      closeModal("invItemModal");
      showToast("Inventory item saved!");
      if (state.activeTab === "inv-dashboard") loadInvDashboard();
      if (state.activeTab === "inv-items") loadInvItems();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("invTxnForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const itemId = document.getElementById("invTxnItemId").value;
    try {
      await api(`/api/inventory/items/${itemId}/txn`, {
        method: "POST",
        body: JSON.stringify({
          txn_type: document.getElementById("invTxnType").value,
          qty: Number(document.getElementById("invTxnQty").value || 0),
          txn_date: document.getElementById("invTxnDate").value,
          ref_no: document.getElementById("invTxnRef").value.trim(),
          department: document.getElementById("invTxnDept").value.trim(),
          person_name: document.getElementById("invTxnPerson").value.trim(),
          remarks: document.getElementById("invTxnRemarks").value.trim(),
        }),
      });
      closeModal("invTxnModal");
      showToast("Stock movement recorded!");
      if (state.activeTab === "inv-dashboard") loadInvDashboard();
      if (state.activeTab === "inv-items") loadInvItems();
      if (state.activeTab === "inv-txns") loadInvTxns();
    } catch (err) {
      showToast(err.message, true);
    }
  });
}

(async function boot() {
  initOfflinePwa();
  populateStateOptions();
  highlightRequiredStars();
  updateGalleryBadge();
  initEvents();
  await loadSettings();
  await loadDashboard();
  api("/api/inventory/dashboard").then((d) => updateInvBadge(d?.kpis?.low_or_out_count || 0)).catch(() => {});
  // Fire red popup alerts on startup when needed
  if (isUpdateReminderDue()) {
    showRedPopupAlert("Reminder: 15 days completed — please update your RGP/NRGP data!");
  } else if (getGalleryStoragePct() >= 80) {
    showRedPopupAlert(`Alert: Gallery image storage is ${getGalleryStoragePct()}% full!`);
  }
})();
