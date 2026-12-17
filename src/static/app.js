const state = {
  token: localStorage.getItem("waha_token") || null,
  user: null,
  buildings: [],
  managers: [],
  selectedBuildingId: null,
  selectedFloor: null,
  roomPage: 1,
  tenantPage: 1,
  invoicePage: 1,
};

function esc(v) {
  if (v === null || v === undefined) return "";
  return String(v).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function aed(n) {
  return "AED " + Number(n || 0).toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: 0 });
}

function toast(msg, isErr = false) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.style.borderLeftColor = isErr ? "#dc2626" : "#14b8a6";
  el.classList.remove("hidden");
  clearTimeout(window.__tt);
  window.__tt = setTimeout(() => el.classList.add("hidden"), 5000);
}

async function api(path, opts = {}) {
  const headers = { "Content-Type": "application/json", ...(opts.headers || {}) };
  if (state.token) headers["Authorization"] = `Bearer ${state.token}`;
  const res = await fetch(path, { ...opts, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401 && state.token) {
      logout();
    }
    const err = new Error(data.detail || `HTTP ${res.status}`);
    err.status = res.status;
    throw err;
  }
  return data;
}

function openModal(title, html) {
  document.getElementById("modal-title").textContent = title;
  document.getElementById("modal-body").innerHTML = html;
  document.getElementById("modal-backdrop").classList.remove("hidden");
}
function closeModal() {
  document.getElementById("modal-backdrop").classList.add("hidden");
}

async function loadDemoAccounts() {
  const data = await api("/api/auth/demo-accounts");
  const grid = document.getElementById("demo-accounts-grid");
  grid.innerHTML = data.accounts
    .map(
      (a) => `
      <button type="button" class="demo-acct-btn" data-email="${esc(a.email)}" data-pwd="${esc(a.password)}">
        <div class="demo-acct-name">${esc(a.full_name)} <span class="pill-status ${a.role === "Owner" ? "ps-info" : "ps-ok"}">${esc(a.role)}</span></div>
        <div class="demo-acct-cred">${esc(a.email)} / ${esc(a.password)}</div>
        <div class="demo-acct-blds">${esc(a.assigned_buildings.join(" · "))}</div>
      </button>
    `
    )
    .join("");
  grid.querySelectorAll(".demo-acct-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("login-email").value = btn.dataset.email;
      document.getElementById("login-password").value = btn.dataset.pwd;
      doLogin(btn.dataset.email, btn.dataset.pwd);
    });
  });
}

async function doLogin(email, password) {
  const errEl = document.getElementById("login-error");
  errEl.classList.add("hidden");
  try {
    const res = await api("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    state.token = res.access_token;
    state.user = res.user;
    localStorage.setItem("waha_token", state.token);
    await bootAuthenticatedApp();
  } catch (e) {
    errEl.textContent = e.message;
    errEl.classList.remove("hidden");
  }
}

function logout() {
  state.token = null;
  state.user = null;
  state.selectedBuildingId = null;
  localStorage.removeItem("waha_token");
  document.getElementById("app-shell").classList.add("hidden");
  document.getElementById("login-view").classList.remove("hidden");
  loadDemoAccounts();
}

async function bootAuthenticatedApp() {
  const [me, health] = await Promise.all([api("/api/auth/me"), api("/api/health")]);
  state.user = me.user;

  document.getElementById("login-view").classList.add("hidden");
  document.getElementById("app-shell").classList.remove("hidden");

  document.getElementById("role-badge").textContent = state.user.role === "Owner" ? "Business Owner (All 9 Buildings)" : "Property Manager (Scoped RBAC)";
  document.getElementById("user-greeting").textContent = `${state.user.full_name} (${state.user.email}) · ${me.accessible_buildings.length} permitted building(s)`;

  const aiBadge = document.getElementById("ai-mode-badge");
  const isLive = health.ai_mode === "azure_ai_foundry_live";
  aiBadge.textContent = health.ai_mode_label;
  aiBadge.className = `badge ${isLive ? "badge-live" : "badge-offline"}`;

  const dbBadge = document.getElementById("db-mode-badge");
  dbBadge.textContent = health.database_backend === "postgresql" ? "Azure PostgreSQL (UAE North)" : "SQLite Local";

  document.getElementById("btn-reset-portfolio").classList.toggle("hidden", state.user.role !== "Owner");

  await refreshDashboard();
  switchView("dashboard");
}

function switchView(viewName) {
  document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.view === viewName));
  document.querySelectorAll(".view-panel").forEach((p) => {
    p.classList.toggle("hidden", p.id !== `view-${viewName}`);
    p.classList.toggle("active", p.id === `view-${viewName}`);
  });
  if (viewName === "dashboard") refreshDashboard();
  if (viewName === "buildings") loadBuildingsView();
  if (viewName === "tenants") loadTenantsView();
  if (viewName === "finance") loadFinanceView();
  if (viewName === "maintenance") loadMaintenanceView();
  if (viewName === "alerts") loadAlertsView();
}

function populateBuildingFilters() {
  const opts = `<option value="">All Permitted Buildings (${state.buildings.length})</option>` +
    state.buildings.map((b) => `<option value="${esc(b.building_id)}">${esc(b.building_id)} — ${esc(b.name)}</option>`).join("");
  ["tnt-bld-filter", "fin-bld-filter", "mnt-bld-filter"].forEach((id) => {
    const el = document.getElementById(id);
    const cur = el.value;
    el.innerHTML = opts;
    if (cur) el.value = cur;
  });
}

async function refreshDashboard() {
  const d = await api("/api/dashboard");
  const k = d.kpis;
  state.buildings = d.buildings;
  populateBuildingFilters();

  document.getElementById("dash-heading").textContent =
    state.user.role === "Owner"
      ? "Executive Portfolio Dashboard (All 9 Waha Residences Buildings)"
      : `Property Manager Dashboard (${k.total_buildings} Assigned Buildings)`;

  document.getElementById("kpi-grid").innerHTML = `
    <div class="kpi-card teal"><div class="kpi-lbl">Portfolio Scale</div><div class="kpi-val">${k.total_buildings} Bldgs · ${k.total_rooms.toLocaleString()}</div><div class="kpi-sub">Total synthetic residential rooms</div></div>
    <div class="kpi-card ok"><div class="kpi-lbl">Occupancy Rate</div><div class="kpi-val">${k.portfolio_occupancy_pct}%</div><div class="kpi-sub">${k.occupied_rooms.toLocaleString()} occupied · ${k.vacant_rooms.toLocaleString()} vacant · ${k.maintenance_rooms} maint.</div></div>
    <div class="kpi-card"><div class="kpi-lbl">Expected Monthly Rent</div><div class="kpi-val">${aed(k.expected_monthly_rent_aed)}</div><div class="kpi-sub">Current billing cycle (Dec 2026)</div></div>
    <div class="kpi-card ok"><div class="kpi-lbl">Actual Collections</div><div class="kpi-val">${aed(k.actual_collections_aed)}</div><div class="kpi-sub">${k.collection_rate_pct}% collection rate</div></div>
    <div class="kpi-card err"><div class="kpi-lbl">Outstanding Payments</div><div class="kpi-val">${aed(k.outstanding_payments_aed)}</div><div class="kpi-sub">${k.overdue_invoices_count} overdue/partial (${aed(k.overdue_amount_aed)})</div></div>
    <div class="kpi-card warn"><div class="kpi-lbl">Monthly Operating Expenses</div><div class="kpi-val">${aed(k.monthly_expenses_aed)}</div><div class="kpi-sub">DEWA, chiller, security, cleaning, maintenance</div></div>
    <div class="kpi-card teal"><div class="kpi-lbl">Est. Operating Profit</div><div class="kpi-val">${aed(k.estimated_operating_profit_aed)}</div><div class="kpi-sub">Actual collections minus operating expenses</div></div>
    <div class="kpi-card warn"><div class="kpi-lbl">Open Maintenance</div><div class="kpi-val">${k.open_maintenance_tickets}</div><div class="kpi-sub">${k.maintenance_rooms} rooms marked Under maintenance</div></div>
  `;

  const a = d.alerts_summary;
  document.getElementById("dash-alerts-strip").innerHTML = `
    <div class="alert-mini"><strong style="color:#dc2626">${a.overdue_invoices}</strong><span>Overdue / Partial Rent</span></div>
    <div class="alert-mini"><strong style="color:#b45309">${a.expiring_agreements_30d}</strong><span>Leases Expiring (30d)</span></div>
    <div class="alert-mini"><strong>${a.vacant_rooms}</strong><span>Vacant Available Rooms</span></div>
    <div class="alert-mini"><strong style="color:#b45309">${a.unresolved_maintenance}</strong><span>Unresolved Maintenance</span></div>
    <div class="alert-mini"><strong style="color:#dc2626">${a.underperforming_buildings}</strong><span>Buildings &lt;75% Occ.</span></div>
  `;

  document.getElementById("dash-buildings-table").innerHTML = `
    <table>
      <thead>
        <tr>
          <th>Building</th><th>Assigned Manager</th><th>Rooms</th><th>Occupancy</th>
          <th>Expected Rent</th><th>Collected</th><th>Overdue</th><th>Expenses</th><th>Est. Profit</th><th>Status</th><th></th>
        </tr>
      </thead>
      <tbody>
        ${d.buildings
          .map((b) => {
            const cls = b.occupancy_pct < 75 ? "low" : b.occupancy_pct < 83 ? "mid" : "";
            const flagCls = b.performance_flag === "Healthy" ? "ps-ok" : b.performance_flag === "Watch" ? "ps-warn" : "ps-err";
            return `
              <tr class="clickable" onclick="drillIntoBuilding('${esc(b.building_id)}')">
                <td><strong>${esc(b.building_id)}</strong> ${esc(b.name)}<br/><span class="muted">${esc(b.district)}</span></td>
                <td>${esc(b.manager_name)}</td>
                <td>${b.occupied_rooms} / ${b.total_rooms}</td>
                <td><span class="occ-bar-bg"><span class="occ-bar-fill ${cls}" style="width:${b.occupancy_pct}%"></span></span><strong>${b.occupancy_pct}%</strong></td>
                <td>${aed(b.expected_rent_aed)}</td>
                <td>${aed(b.actual_collections_aed)}</td>
                <td style="color:${b.overdue_amount_aed > 180000 ? "#dc2626" : "inherit"};font-weight:700;">${aed(b.overdue_amount_aed)} (${b.overdue_invoices_count})</td>
                <td>${aed(b.expenses_aed)}</td>
                <td><strong>${aed(b.operating_profit_aed)}</strong></td>
                <td><span class="pill-status ${flagCls}">${esc(b.performance_flag)}</span></td>
                <td><button class="btn btn-secondary btn-sm">Inspect →</button></td>
              </tr>
            `;
          })
          .join("")}
      </tbody>
    </table>
  `;
}

function drillIntoBuilding(buildingId) {
  state.selectedBuildingId = buildingId;
  state.selectedFloor = null;
  state.roomPage = 1;
  switchView("buildings");
}

async function loadBuildingsView() {
  const data = await api("/api/buildings");
  state.buildings = data.buildings;
  state.managers = data.managers;
  populateBuildingFilters();

  if (!state.selectedBuildingId && state.buildings.length > 0) {
    state.selectedBuildingId = state.buildings[0].building_id;
  }

  document.getElementById("buildings-cards-grid").innerHTML = state.buildings
    .map((b) => {
      const reassignHtml =
        state.user.role === "Owner"
          ? `
            <div style="display:flex;gap:6px;align-items:center;margin-top:4px;">
              <select class="mgr-select" data-bld="${esc(b.building_id)}" style="flex:1;font-size:0.76rem;padding:4px 6px;">
                ${state.managers.map((m) => `<option value="${esc(m.user_id)}" ${m.user_id === b.manager_id ? "selected" : ""}>${esc(m.full_name)}</option>`).join("")}
              </select>
              <button class="btn btn-secondary btn-sm btn-reassign" data-bld="${esc(b.building_id)}">Reassign</button>
            </div>
          `
          : `<div class="muted">Manager: <strong>${esc(b.manager_name)}</strong></div>`;

      return `
        <div class="bld-card ${b.building_id === state.selectedBuildingId ? "selected" : ""}">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <strong>${esc(b.building_id)} · ${esc(b.name)}</strong>
            <span class="pill-status ${b.occupancy_pct < 75 ? "ps-err" : "ps-ok"}">${b.occupancy_pct}%</span>
          </div>
          <div class="muted">${esc(b.district)} · ${b.total_rooms} rooms (${b.vacant_rooms} available · ${b.maintenance_rooms} maint.)</div>
          <div style="font-size:0.78rem;">Collected: <strong>${aed(b.actual_collections_aed)}</strong> · Overdue: <strong style="color:#dc2626;">${aed(b.overdue_amount_aed)}</strong></div>
          ${reassignHtml}
          <button class="btn btn-primary btn-sm" onclick="selectBuildingExplorer('${esc(b.building_id)}')">Open ${b.total_rooms}-Room Explorer</button>
        </div>
      `;
    })
    .join("");

  document.querySelectorAll(".btn-reassign").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const bid = btn.dataset.bld;
      const mgrId = document.querySelector(`.mgr-select[data-bld="${bid}"]`).value;
      try {
        const res = await api(`/api/buildings/${encodeURIComponent(bid)}/manager`, {
          method: "PATCH",
          body: JSON.stringify({ manager_id: mgrId }),
        });
        toast(`Reassigned ${res.building_name} to ${res.new_manager.full_name}.`);
        await loadBuildingsView();
      } catch (e) {
        toast(e.message, true);
      }
    });
  });

  if (state.selectedBuildingId) {
    await loadRoomExplorer();
  }
}

function selectBuildingExplorer(bid) {
  state.selectedBuildingId = bid;
  state.selectedFloor = null;
  state.roomPage = 1;
  loadBuildingsView();
}

async function loadRoomExplorer() {
  const card = document.getElementById("room-explorer-card");
  card.classList.remove("hidden");
  const detail = await api(`/api/buildings/${encodeURIComponent(state.selectedBuildingId)}`);
  const b = detail.building;

  document.getElementById("explorer-title").textContent = `${b.building_id} — ${b.name} (${b.total_rooms} Rooms)`;
  document.getElementById("explorer-sub").textContent = `Manager: ${b.manager_name} · Occupied: ${b.occupied_rooms} · Available: ${b.vacant_rooms} · Under maintenance: ${b.maintenance_rooms}`;

  const chips = [
    `<button class="chip ${state.selectedFloor === null ? "active" : ""}" onclick="pickFloor(null)">All Floors (${b.floors_count})</button>`,
    ...detail.floors.map(
      (f) =>
        `<button class="chip ${state.selectedFloor === f.floor_number ? "active" : ""}" onclick="pickFloor(${f.floor_number})">F${f.floor_number} (${f.available} avail)</button>`
    ),
  ];
  document.getElementById("floor-chips").innerHTML = chips.join("");

  const params = new URLSearchParams({ page: String(state.roomPage), page_size: "30" });
  if (state.selectedFloor !== null) params.set("floor", String(state.selectedFloor));
  const st = document.getElementById("rm-status-filter").value;
  const rt = document.getElementById("rm-type-filter").value;
  const q = document.getElementById("rm-search").value.trim();
  if (st) params.set("status", st);
  if (rt) params.set("room_type", rt);
  if (q) params.set("search", q);

  const data = await api(`/api/buildings/${encodeURIComponent(state.selectedBuildingId)}/rooms?${params}`);
  document.getElementById("rooms-table-wrap").innerHTML = `
    <table>
      <thead><tr><th>Room #</th><th>Floor</th><th>Type</th><th>Monthly Rent</th><th>Status</th><th>Active Tenant</th><th>Lease End</th><th>Actions</th></tr></thead>
      <tbody>
        ${data.rooms
          .map((r) => {
            const stCls = r.status === "Available" ? "ps-ok" : r.status === "Occupied" ? "ps-info" : r.status === "Under maintenance" ? "ps-err" : "ps-warn";
            const onboardBtn =
              r.status === "Available"
                ? `<button class="btn btn-approve btn-sm" onclick="openOnboardModal('${esc(r.building_id)}','${esc(r.room_id)}','${esc(r.room_number)}',${r.monthly_rent_aed})">Onboard Tenant</button>`
                : "";
            const maintBtn = `<button class="btn btn-secondary btn-sm" onclick="openMaintModal('${esc(r.building_id)}','${esc(r.room_id)}','${esc(r.room_number)}')">+ Maint</button>`;
            return `
              <tr>
                <td><strong>${esc(r.room_number)}</strong> <code>${esc(r.room_id)}</code></td>
                <td>Floor ${r.floor_number}</td>
                <td>${esc(r.room_type)}</td>
                <td>${aed(r.monthly_rent_aed)}</td>
                <td><span class="pill-status ${stCls}">${esc(r.status)}</span></td>
                <td>${r.tenant_name ? esc(r.tenant_name) : "<span class='muted'>—</span>"}</td>
                <td>${r.lease_end_date ? esc(r.lease_end_date) : "—"}</td>
                <td style="display:flex;gap:6px;">${onboardBtn}${maintBtn}</td>
              </tr>
            `;
          })
          .join("")}
      </tbody>
    </table>
  `;
  document.getElementById("rooms-pagination").innerHTML = `
    <span>Showing page <strong>${data.page}</strong> of <strong>${data.total_pages}</strong> (${data.total_items} matching rooms)</span>
    <div style="display:flex;gap:8px;">
      <button class="btn btn-secondary btn-sm" ${data.page <= 1 ? "disabled" : ""} onclick="changeRoomPage(${data.page - 1})">← Prev</button>
      <button class="btn btn-secondary btn-sm" ${data.page >= data.total_pages ? "disabled" : ""} onclick="changeRoomPage(${data.page + 1})">Next →</button>
    </div>
  `;
}

function pickFloor(f) { state.selectedFloor = f; state.roomPage = 1; loadRoomExplorer(); }
function changeRoomPage(p) { state.roomPage = p; loadRoomExplorer(); }

function openOnboardModal(buildingId, roomId, roomNumber, rent) {
  openModal(
    `Onboard New Tenant — Room ${roomNumber} (${buildingId})`,
    `
    <form id="onboard-form" class="modal-form">
      <div class="modal-row">
        <label>Tenant Full Name <input id="ob-name" value="Khalid Al Qasimi" required /></label>
        <label>Nationality <input id="ob-nat" value="UAE" required /></label>
      </div>
      <div class="modal-row">
        <label>Email <input id="ob-email" type="email" value="khalid.alqasimi@example.ae" required /></label>
        <label>Phone <input id="ob-phone" value="+971 50 778 9912" required /></label>
      </div>
      <div class="modal-row">
        <label>Monthly Rent (AED) <input id="ob-rent" type="number" value="${rent}" required /></label>
        <label>Security Deposit (AED) <input id="ob-dep" type="number" value="${rent}" required /></label>
      </div>
      <div class="modal-row">
        <label>Lease Start <input id="ob-start" type="date" value="2026-12-17" required /></label>
        <label>Lease End <input id="ob-end" type="date" value="2027-12-16" required /></label>
      </div>
      <div class="modal-row">
        <label>Payment Frequency
          <select id="ob-freq"><option>Monthly</option><option>Quarterly</option><option>Semi-Annual</option><option>Annual</option></select>
        </label>
        <label>Initial Rent Payment Now (AED) <input id="ob-pay" type="number" value="${rent}" required /></label>
      </div>
      <button type="submit" class="btn btn-approve">Create Lease, Assign Room &amp; Record Payment</button>
    </form>
  `
  );
  document.getElementById("onboard-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await api("/api/tenants/onboard", {
        method: "POST",
        body: JSON.stringify({
          building_id: buildingId,
          room_id: roomId,
          full_name: document.getElementById("ob-name").value.trim(),
          nationality: document.getElementById("ob-nat").value.trim(),
          email: document.getElementById("ob-email").value.trim(),
          phone: document.getElementById("ob-phone").value.trim(),
          monthly_rent_aed: Number(document.getElementById("ob-rent").value),
          security_deposit_aed: Number(document.getElementById("ob-dep").value),
          start_date: document.getElementById("ob-start").value,
          end_date: document.getElementById("ob-end").value,
          payment_frequency: document.getElementById("ob-freq").value,
          initial_payment_aed: Number(document.getElementById("ob-pay").value),
        }),
      });
      closeModal();
      toast(`Tenant onboarded (${res.agreement_id})! Room ${roomNumber} is now Occupied and financials updated.`);
      await Promise.all([refreshDashboard(), loadBuildingsView()]);
    } catch (err) {
      toast(err.message, true);
    }
  });
}

async function loadTenantsView() {
  const params = new URLSearchParams({
    page: String(state.tenantPage),
    page_size: "25",
    status: document.getElementById("tnt-status-filter").value,
  });
  const bid = document.getElementById("tnt-bld-filter").value;
  const q = document.getElementById("tnt-search").value.trim();
  if (bid) params.set("building_id", bid);
  if (q) params.set("search", q);

  const data = await api(`/api/tenants?${params}`);
  document.getElementById("tenants-table-wrap").innerHTML = `
    <table>
      <thead><tr><th>Agreement</th><th>Tenant</th><th>Building / Room</th><th>Rent / Freq</th><th>Term</th><th>Status</th><th>Actions</th></tr></thead>
      <tbody>
        ${data.agreements
          .map(
            (a) => `
          <tr>
            <td><code>${esc(a.agreement_id)}</code></td>
            <td><strong>${esc(a.tenant_name)}</strong><br/><span class="muted">${esc(a.tenant_phone)}</span></td>
            <td>${esc(a.building_name)} · Room <strong>${esc(a.room_number)}</strong> (${esc(a.room_type)})</td>
            <td>${aed(a.monthly_rent_aed)} / ${esc(a.payment_frequency)}</td>
            <td>${esc(a.start_date)} → ${esc(a.end_date)}</td>
            <td><span class="pill-status ${a.status === "Active" ? "ps-ok" : "ps-warn"}">${esc(a.status)}</span></td>
            <td>
              ${
                a.status === "Active"
                  ? `<button class="btn btn-secondary btn-sm" onclick="renewLease('${esc(a.agreement_id)}')">Renew +1yr</button>
                     <button class="btn btn-danger btn-sm" onclick="checkoutLease('${esc(a.agreement_id)}')">Check Out</button>`
                  : "—"
              }
            </td>
          </tr>
        `
          )
          .join("")}
      </tbody>
    </table>
  `;
  document.getElementById("tenants-pagination").innerHTML = `
    <span>Page <strong>${data.page}</strong> of <strong>${data.total_pages}</strong> (${data.total_items} agreements)</span>
    <div style="display:flex;gap:8px;">
      <button class="btn btn-secondary btn-sm" ${data.page <= 1 ? "disabled" : ""} onclick="state.tenantPage--;loadTenantsView()">← Prev</button>
      <button class="btn btn-secondary btn-sm" ${data.page >= data.total_pages ? "disabled" : ""} onclick="state.tenantPage++;loadTenantsView()">Next →</button>
    </div>
  `;
}

async function renewLease(agId) {
  await api(`/api/agreements/${encodeURIComponent(agId)}/renew`, {
    method: "POST",
    body: JSON.stringify({ new_end_date: "2027-12-31" }),
  });
  toast(`Agreement ${agId} renewed through 2027-12-31.`);
  loadTenantsView();
}

async function checkoutLease(agId) {
  const res = await api(`/api/agreements/${encodeURIComponent(agId)}/checkout`, { method: "POST" });
  toast(`Tenant checked out (${agId}). Room ${res.room_id} is now Available.`);
  await Promise.all([refreshDashboard(), loadTenantsView()]);
}

async function loadFinanceView() {
  const params = new URLSearchParams({
    page: String(state.invoicePage),
    page_size: "25",
    status: document.getElementById("fin-status-filter").value,
  });
  const bid = document.getElementById("fin-bld-filter").value;
  const q = document.getElementById("fin-search").value.trim();
  if (bid) params.set("building_id", bid);
  if (q) params.set("search", q);

  const [invData, expData] = await Promise.all([
    api(`/api/finance/invoices?${params}`),
    api(`/api/finance/expenses${bid ? `?building_id=${encodeURIComponent(bid)}` : ""}`),
  ]);

  document.getElementById("invoices-table-wrap").innerHTML = `
    <table>
      <thead><tr><th>Invoice</th><th>Building / Room</th><th>Tenant</th><th>Due Date</th><th>Expected</th><th>Paid</th><th>Balance</th><th>Status</th><th>Action</th></tr></thead>
      <tbody>
        ${invData.invoices
          .map((i) => {
            const cls = i.status === "Paid" ? "ps-ok" : i.status === "Overdue" ? "ps-err" : "ps-warn";
            return `
              <tr>
                <td><code>${esc(i.invoice_id)}</code></td>
                <td>${esc(i.building_name)} · <strong>${esc(i.room_number)}</strong></td>
                <td>${esc(i.tenant_name)}</td>
                <td>${esc(i.due_date)}</td>
                <td>${aed(i.expected_amount_aed)}</td>
                <td>${aed(i.paid_amount_aed)}</td>
                <td><strong>${aed(i.balance_aed)}</strong></td>
                <td><span class="pill-status ${cls}">${esc(i.status)}</span></td>
                <td>
                  ${
                    i.balance_aed > 0
                      ? `<button class="btn btn-approve btn-sm" onclick="openPayModal('${esc(i.invoice_id)}','${esc(i.tenant_name)}',${i.balance_aed})">Record Payment</button>`
                      : "Settled"
                  }
                </td>
              </tr>
            `;
          })
          .join("")}
      </tbody>
    </table>
  `;
  document.getElementById("invoices-pagination").innerHTML = `
    <span>Page <strong>${invData.page}</strong> of <strong>${invData.total_pages}</strong> (${invData.total_items} invoices)</span>
    <div style="display:flex;gap:8px;">
      <button class="btn btn-secondary btn-sm" ${invData.page <= 1 ? "disabled" : ""} onclick="state.invoicePage--;loadFinanceView()">← Prev</button>
      <button class="btn btn-secondary btn-sm" ${invData.page >= invData.total_pages ? "disabled" : ""} onclick="state.invoicePage++;loadFinanceView()">Next →</button>
    </div>
  `;

  document.getElementById("expenses-table-wrap").innerHTML = `
    <table>
      <thead><tr><th>Expense ID</th><th>Building</th><th>Category</th><th>Description</th><th>Date</th><th>Amount</th></tr></thead>
      <tbody>
        ${expData.expenses
          .map(
            (e) => `<tr>
              <td><code>${esc(e.expense_id)}</code></td>
              <td>${esc(e.building_name)}</td>
              <td>${esc(e.category)}</td>
              <td>${esc(e.description)}</td>
              <td>${esc(e.expense_date)}</td>
              <td><strong>${aed(e.amount_aed)}</strong></td>
            </tr>`
          )
          .join("")}
      </tbody>
    </table>
  `;
}

function openPayModal(invoiceId, tenantName, balance) {
  openModal(
    `Record Rent Payment — ${invoiceId}`,
    `
    <form id="pay-form" class="modal-form">
      <p class="muted">Tenant: <strong>${esc(tenantName)}</strong> · Remaining Balance: <strong>${aed(balance)}</strong></p>
      <label>Payment Amount (AED) <input id="pay-amt" type="number" step="0.01" value="${balance}" max="${balance}" required /></label>
      <label>Payment Method
        <select id="pay-method"><option>Bank Transfer</option><option>PDC Cheque</option><option>Card / POS</option><option>Cash</option></select>
      </label>
      <label>Reference Number <input id="pay-ref" placeholder="Auto-generated if blank" /></label>
      <button type="submit" class="btn btn-approve">Confirm Payment &amp; Update Balance</button>
    </form>
  `
  );
  document.getElementById("pay-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await api(`/api/finance/invoices/${encodeURIComponent(invoiceId)}/payments`, {
        method: "POST",
        body: JSON.stringify({
          amount_aed: Number(document.getElementById("pay-amt").value),
          payment_method: document.getElementById("pay-method").value,
          reference_no: document.getElementById("pay-ref").value.trim(),
        }),
      });
      closeModal();
      toast(`Payment ${res.payment_id} (${aed(res.amount_paid_aed)}) recorded! Invoice is now ${res.invoice_status}.`);
      await Promise.all([refreshDashboard(), loadFinanceView()]);
    } catch (err) {
      toast(err.message, true);
    }
  });
}

function openMaintModal(buildingId = "", roomId = "", roomNumber = "") {
  const bOpts = state.buildings
    .map((b) => `<option value="${esc(b.building_id)}" ${b.building_id === buildingId ? "selected" : ""}>${esc(b.building_id)} — ${esc(b.name)}</option>`)
    .join("");
  const defaultRoomId = roomId || (state.buildings[0] ? `${state.buildings[0].building_id}-R0102` : "BLD-01-R0102");
  openModal(
    `Create Maintenance Request ${roomNumber ? `(Room ${roomNumber})` : ""}`,
    `
    <form id="maint-form" class="modal-form">
      <div class="modal-row">
        <label>Building <select id="mt-bld">${bOpts}</select></label>
        <label>Room ID <input id="mt-room" value="${esc(defaultRoomId)}" required /></label>
      </div>
      <label>Issue Title <input id="mt-title" value="Chiller AC compressor fan replacement" required /></label>
      <label>Description <input id="mt-desc" value="Cooling fault reported during routine room inspection." required /></label>
      <div class="modal-row">
        <label>Assigned Team <input id="mt-team" value="CoolTech Facilities UAE" required /></label>
        <label>Priority <select id="mt-prio"><option>Urgent</option><option selected>High</option><option>Medium</option><option>Low</option></select></label>
      </div>
      <div class="modal-row">
        <label>Estimated Cost (AED) <input id="mt-est" type="number" value="1450" required /></label>
        <label style="flex-direction:row;align-items:center;gap:8px;margin-top:20px;">
          <input type="checkbox" id="mt-unavail" checked style="width:auto;" /> Mark Room 'Under maintenance'
        </label>
      </div>
      <button type="submit" class="btn btn-primary">Create Maintenance Ticket</button>
    </form>
  `
  );
  document.getElementById("maint-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await api("/api/maintenance", {
        method: "POST",
        body: JSON.stringify({
          building_id: document.getElementById("mt-bld").value,
          room_id: document.getElementById("mt-room").value.trim(),
          title: document.getElementById("mt-title").value.trim(),
          description: document.getElementById("mt-desc").value.trim(),
          assigned_to: document.getElementById("mt-team").value.trim(),
          priority: document.getElementById("mt-prio").value,
          estimated_cost_aed: Number(document.getElementById("mt-est").value),
          mark_room_unavailable: document.getElementById("mt-unavail").checked,
        }),
      });
      closeModal();
      toast(`Ticket ${res.ticket_id} created. Room status is now '${res.room_status}'.`);
      await Promise.all([refreshDashboard(), loadMaintenanceView()]);
    } catch (err) {
      toast(err.message, true);
    }
  });
}

async function loadMaintenanceView() {
  const params = new URLSearchParams();
  const bid = document.getElementById("mnt-bld-filter").value;
  const st = document.getElementById("mnt-status-filter").value;
  if (bid) params.set("building_id", bid);
  if (st && st !== "ALL") params.set("status", st);

  const data = await api(`/api/maintenance?${params}`);
  document.getElementById("maint-table-wrap").innerHTML = `
    <table>
      <thead><tr><th>Ticket</th><th>Building / Room</th><th>Issue</th><th>Assigned Team</th><th>Priority</th><th>Est / Actual Cost</th><th>Status</th><th>Action</th></tr></thead>
      <tbody>
        ${data.tickets
          .map((t) => {
            const pCls = t.priority === "Urgent" || t.priority === "High" ? "ps-err" : "ps-warn";
            const sCls = t.status === "Completed" ? "ps-ok" : "ps-info";
            return `
              <tr>
                <td><code>${esc(t.ticket_id)}</code></td>
                <td>${esc(t.building_name)} · <strong>${esc(t.room_number)}</strong><br/><span class="muted">Room: ${esc(t.room_status)}</span></td>
                <td><strong>${esc(t.title)}</strong></td>
                <td>${esc(t.assigned_to)}</td>
                <td><span class="pill-status ${pCls}">${esc(t.priority)}</span></td>
                <td>Est: ${aed(t.estimated_cost_aed)}<br/>Act: ${t.actual_cost_aed !== null ? `<strong>${aed(t.actual_cost_aed)}</strong>` : "—"}</td>
                <td><span class="pill-status ${sCls}">${esc(t.status)}</span></td>
                <td>
                  ${
                    t.status !== "Completed"
                      ? `<button class="btn btn-approve btn-sm" onclick="openCompleteMaintModal('${esc(t.ticket_id)}','${esc(t.title)}',${t.estimated_cost_aed})">Complete &amp; Book Cost</button>`
                      : "Closed"
                  }
                </td>
              </tr>
            `;
          })
          .join("")}
      </tbody>
    </table>
  `;
}

function openCompleteMaintModal(ticketId, title, estCost) {
  openModal(
    `Complete Maintenance Ticket — ${ticketId}`,
    `
    <form id="comp-maint-form" class="modal-form">
      <p class="muted">${esc(title)} — Completing records the actual cost into building operating expenses and restores room availability.</p>
      <label>Actual Cost (AED) <input id="cm-cost" type="number" step="0.01" value="${estCost}" required /></label>
      <button type="submit" class="btn btn-approve">Mark Completed, Book Expense &amp; Restore Room</button>
    </form>
  `
  );
  document.getElementById("comp-maint-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await api(`/api/maintenance/${encodeURIComponent(ticketId)}`, {
        method: "PATCH",
        body: JSON.stringify({
          status: "Completed",
          actual_cost_aed: Number(document.getElementById("cm-cost").value),
        }),
      });
      closeModal();
      toast(`Ticket ${ticketId} completed! Booked expense ${res.expense_id || ""} and restored room to '${res.restored_room_status}'.`);
      await Promise.all([refreshDashboard(), loadMaintenanceView()]);
    } catch (err) {
      toast(err.message, true);
    }
  });
}

async function loadAlertsView() {
  const a = await api("/api/reports/alerts");
  document.getElementById("alerts-grid").innerHTML = `
    <div class="panel-card">
      <h3>1. Overdue &amp; Partial Rent Payments (${a.overdue_payments.length} shown)</h3>
      <div class="table-wrap"><table>
        <thead><tr><th>Building / Room</th><th>Tenant</th><th>Balance</th><th>Action</th></tr></thead>
        <tbody>${a.overdue_payments.slice(0, 10).map((i) => `<tr><td>${esc(i.building_name)} · ${esc(i.room_number)}</td><td>${esc(i.tenant_name)}</td><td style="color:#dc2626;font-weight:700;">${aed(i.balance_aed)}</td><td><button class="btn btn-approve btn-sm" onclick="openPayModal('${esc(i.invoice_id)}','${esc(i.tenant_name)}',${i.balance_aed})">Pay</button></td></tr>`).join("")}</tbody>
      </table></div>
    </div>
    <div class="panel-card">
      <h3>2. Agreements Expiring Next 30 Days (${a.expiring_agreements.length})</h3>
      <div class="table-wrap"><table>
        <thead><tr><th>Building / Room</th><th>Tenant</th><th>End Date</th><th>Rent</th></tr></thead>
        <tbody>${a.expiring_agreements.slice(0, 10).map((x) => `<tr><td>${esc(x.building_name)} · ${esc(x.room_number)}</td><td>${esc(x.tenant_name)}</td><td><strong>${esc(x.end_date)}</strong></td><td>${aed(x.monthly_rent_aed)}</td></tr>`).join("")}</tbody>
      </table></div>
    </div>
    <div class="panel-card">
      <h3>3. Underperforming Buildings (&lt;75% Occ. or High Overdue)</h3>
      <div class="table-wrap"><table>
        <thead><tr><th>Building</th><th>Manager</th><th>Occupancy</th><th>Overdue</th></tr></thead>
        <tbody>${a.underperforming_buildings.map((b) => `<tr class="clickable" onclick="drillIntoBuilding('${esc(b.building_id)}')"><td><strong>${esc(b.name)}</strong></td><td>${esc(b.manager_name)}</td><td style="color:#dc2626;font-weight:700;">${b.occupancy_pct}%</td><td>${aed(b.overdue_amount_aed)}</td></tr>`).join("") || "<tr><td colspan='4'>All permitted buildings performing above threshold.</td></tr>"}</tbody>
      </table></div>
    </div>
    <div class="panel-card">
      <h3>4. Unresolved Maintenance Requests (${a.unresolved_maintenance.length})</h3>
      <div class="table-wrap"><table>
        <thead><tr><th>Ticket</th><th>Building / Room</th><th>Priority</th><th>Status</th></tr></thead>
        <tbody>${a.unresolved_maintenance.slice(0, 10).map((m) => `<tr><td><code>${esc(m.ticket_id)}</code></td><td>${esc(m.building_name)} · ${esc(m.room_number)}</td><td><span class="pill-status ps-err">${esc(m.priority)}</span></td><td>${esc(m.status)}</td></tr>`).join("")}</tbody>
      </table></div>
    </div>
    <div class="panel-card">
      <h3>5. Vacant Rooms Summary by Building</h3>
      <div class="table-wrap"><table>
        <thead><tr><th>Building</th><th>Manager</th><th>Vacant Rooms</th><th>Occupancy</th></tr></thead>
        <tbody>${a.vacant_rooms_by_building.map((v) => `<tr><td>${esc(v.building_name)}</td><td>${esc(v.manager_name)}</td><td><strong>${v.vacant_rooms}</strong> / ${v.total_rooms}</td><td>${v.occupancy_pct}%</td></tr>`).join("")}</tbody>
      </table></div>
    </div>
    <div class="panel-card">
      <h3>6. Significant Operational Expenses (&ge; AED 25,000)</h3>
      <div class="table-wrap"><table>
        <thead><tr><th>Building</th><th>Category</th><th>Date</th><th>Amount</th></tr></thead>
        <tbody>${a.significant_expenses.slice(0, 10).map((e) => `<tr><td>${esc(e.building_name)}</td><td>${esc(e.category)}</td><td>${esc(e.expense_date)}</td><td><strong>${aed(e.amount_aed)}</strong></td></tr>`).join("")}</tbody>
      </table></div>
    </div>
  `;
}

document.addEventListener("DOMContentLoaded", async () => {
  document.getElementById("login-form").addEventListener("submit", (e) => {
    e.preventDefault();
    doLogin(document.getElementById("login-email").value.trim(), document.getElementById("login-password").value);
  });
  document.getElementById("btn-logout").addEventListener("click", logout);
  document.getElementById("modal-close").addEventListener("click", closeModal);

  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  document.getElementById("btn-rm-search").addEventListener("click", () => { state.roomPage = 1; loadRoomExplorer(); });
  document.getElementById("btn-tnt-filter").addEventListener("click", () => { state.tenantPage = 1; loadTenantsView(); });
  document.getElementById("btn-fin-filter").addEventListener("click", () => { state.invoicePage = 1; loadFinanceView(); });
  document.getElementById("btn-mnt-filter").addEventListener("click", loadMaintenanceView);
  document.getElementById("btn-open-maint").addEventListener("click", () => openMaintModal());

  document.getElementById("btn-open-expense").addEventListener("click", () => {
    const bOpts = state.buildings.map((b) => `<option value="${esc(b.building_id)}">${esc(b.building_id)} — ${esc(b.name)}</option>`).join("");
    openModal("Record Building Operating Expense", `
      <form id="exp-form" class="modal-form">
        <label>Building <select id="ex-bld">${bOpts}</select></label>
        <label>Category <input id="ex-cat" value="Utilities (DEWA & Chiller)" required /></label>
        <label>Description <input id="ex-desc" value="Additional water pump maintenance & electrical inspection" required /></label>
        <div class="modal-row">
          <label>Amount (AED) <input id="ex-amt" type="number" step="0.01" value="4500" required /></label>
          <label>Date <input id="ex-date" type="date" value="2026-12-17" required /></label>
        </div>
        <button type="submit" class="btn btn-primary">Record Expense</button>
      </form>
    `);
    document.getElementById("exp-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      await api("/api/finance/expenses", {
        method: "POST",
        body: JSON.stringify({
          building_id: document.getElementById("ex-bld").value,
          category: document.getElementById("ex-cat").value.trim(),
          description: document.getElementById("ex-desc").value.trim(),
          amount_aed: Number(document.getElementById("ex-amt").value),
          expense_date: document.getElementById("ex-date").value,
        }),
      });
      closeModal();
      toast("Building operating expense recorded.");
      await Promise.all([refreshDashboard(), loadFinanceView()]);
    });
  });

  document.getElementById("btn-reset-portfolio").addEventListener("click", async () => {
    await api("/api/demo/reset", { method: "POST" });
    toast("Reset complete: restored 9 buildings & 5,850 synthetic rooms.");
    await refreshDashboard();
  });

  document.querySelectorAll(".prompt-chips .chip").forEach((c) => {
    c.addEventListener("click", () => {
      document.getElementById("ai-question").value = c.dataset.q;
      document.getElementById("ai-form").dispatchEvent(new Event("submit"));
    });
  });

  document.getElementById("ai-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const q = document.getElementById("ai-question").value.trim();
    const box = document.getElementById("ai-response-box");
    const btn = document.getElementById("btn-ai-ask");
    btn.disabled = true;
    btn.textContent = "Analyzing live DB...";
    try {
      const res = await api("/api/ai/ask", { method: "POST", body: JSON.stringify({ question: q }) });
      box.innerHTML = `<div style="font-size:0.75rem;font-weight:750;color:#0f766e;margin-bottom:6px;">${esc(res.mode_label)} · Grounded on ${res.scope_buildings} permitted building(s)</div>${esc(res.answer)}`;
      box.classList.remove("hidden");
    } catch (err) {
      toast(err.message, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "Ask Assistant";
    }
  });

  await loadDemoAccounts();
  if (state.token) {
    try {
      await bootAuthenticatedApp();
    } catch {
      logout();
    }
  }
});
