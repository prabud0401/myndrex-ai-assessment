const state = {
  cases: [],
  selectedCaseId: null,
  deptFilter: "ALL",
  policies: [],
  selectedDocId: null,
  highlightLineStart: null,
  highlightLineEnd: null,
};

function esc(val) {
  if (val === null || val === undefined) return "";
  return String(val)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function fmtMoney(num, currency = "AED") {
  const n = Number(num || 0);
  return `${esc(currency)} ${n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function showToast(msg, isError = false) {
  const el = document.getElementById("toast-banner");
  el.textContent = msg;
  el.style.borderLeftColor = isError ? "#dc2626" : "#14b8a6";
  el.classList.remove("hidden");
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => el.classList.add("hidden"), 5500);
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = data.detail || `HTTP ${res.status}`;
    const err = new Error(detail);
    err.status = res.status;
    throw err;
  }
  return data;
}

function switchTab(tabName) {
  document.querySelectorAll(".tab-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === tabName);
  });
  document.querySelectorAll(".tab-panel").forEach((p) => {
    p.classList.toggle("hidden", p.id !== `tab-${tabName}`);
    p.classList.toggle("active", p.id === `tab-${tabName}`);
  });
  if (tabName === "erp") loadErpSnapshot();
  if (tabName === "audit") loadAuditLedger();
  if (tabName === "policies") renderPolicyVault();
}

async function refreshDashboard() {
  const dash = await api("/api/dashboard");
  const modePill = document.getElementById("mode-pill");
  const isLive = dash.agent_mode === "azure_ai_foundry_live";
  modePill.textContent = isLive
    ? `Azure AI Foundry Live${dash.foundry_deployment ? ` (${dash.foundry_deployment})` : ""}`
    : "Offline Deterministic Fallback";
  modePill.className = `badge-mode ${isLive ? "badge-mode-live" : "badge-mode-offline"}`;

  const dbPill = document.getElementById("db-pill");
  if (dbPill) {
    dbPill.textContent = dash.database_backend === "postgresql" ? "Azure PostgreSQL (UAE North)" : "SQLite Local";
  }
  const regionPill = document.getElementById("region-pill");
  if (regionPill && dash.azure_services) {
    const activeCount = Object.values(dash.azure_services).filter(Boolean).length;
    regionPill.textContent = activeCount > 0 ? `AZURE UAE NORTH (${activeCount} SERVICES LIVE)` : "UAE SYNTHETIC ERP";
  }

  const fn = dash.four_numbers;
  const t = fn.time_per_case;
  const manualMin = (t.manual_baseline_seconds / 60).toFixed(1);
  if (dash.counts.evaluated_cases > 0) {
    document.getElementById("m-time-value").textContent = `${t.assisted_total_seconds}s vs ${manualMin}m`;
    document.getElementById("m-time-sub").textContent =
      `Agent check: ${t.agent_avg_ms} ms + ${t.human_review_allowance_seconds}s human sign-off (manual baseline ${t.manual_baseline_seconds}s)`;
  } else {
    document.getElementById("m-time-value").textContent = `— vs ${manualMin}m`;
    document.getElementById("m-time-sub").textContent = "Click 'Evaluate All Open Cases' to measure live agent runtimes";
  }

  document.getElementById("m-errors-value").textContent = String(fn.errors_caught);
  document.getElementById("m-cleared-value").textContent = `${fn.items_cleared.cleared} / ${fn.items_cleared.total}`;
  document.getElementById("m-cleared-sub").textContent =
    `${fn.items_cleared.evaluated} evaluated · ${dash.counts.pending_approvals} awaiting human sign-off`;
  document.getElementById("m-hours-value").textContent = `${fn.hours_returned.measured_on_batch_hours} hrs`;
  document.getElementById("m-hours-sub").textContent =
    `~${fn.hours_returned.projected_monthly_hours_at_400_cases} hrs/mo @ 400 cases (${fn.hours_returned.formula})`;

  document.getElementById("tab-ledger-count").textContent = String(dash.counts.ledger_entries);
  document.getElementById("tab-audit-count").textContent = String(dash.counts.audit_events);
}

async function loadCases() {
  const data = await api("/api/cases");
  state.cases = data.cases;
  if (!state.selectedCaseId && state.cases.length > 0) {
    state.selectedCaseId = state.cases[0].case_id;
  }
  renderCasesSidebar();
  if (state.selectedCaseId) {
    await loadCaseDetail(state.selectedCaseId);
  }
}

function renderCasesSidebar() {
  const listEl = document.getElementById("cases-list");
  const filtered = state.cases.filter(
    (c) => state.deptFilter === "ALL" || c.department === state.deptFilter
  );

  document.querySelectorAll("#dept-filters .chip").forEach((btn) => {
    if (btn.dataset.dept === "ALL") {
      btn.textContent = `All (${state.cases.length})`;
    }
    btn.classList.toggle("active", btn.dataset.dept === state.deptFilter);
  });

  if (filtered.length === 0) {
    listEl.innerHTML = `<div class="empty-state">No cases in this filter.</div>`;
    return;
  }

  listEl.innerHTML = filtered
    .map((c) => {
      const errTag =
        c.errors_caught_count > 0
          ? `<span style="color:#dc2626;font-weight:700;">${c.errors_caught_count} error(s) caught</span>`
          : `<span>${esc(c.department)}</span>`;
      return `
        <div class="case-item ${c.case_id === state.selectedCaseId ? "selected" : ""}" data-case-id="${esc(c.case_id)}">
          <div class="case-item-top">
            <span class="case-id">${esc(c.case_id)}</span>
            <span class="status-badge st-${esc(c.status)}">${esc(c.status.replace(/_/g, " "))}</span>
          </div>
          <div class="case-title">${esc(c.title)}</div>
          <div class="case-meta">
            ${errTag}
            <strong>${fmtMoney(c.total_aed, c.currency === "AED" ? "AED" : "AED-eq")}</strong>
          </div>
        </div>
      `;
    })
    .join("");

  listEl.querySelectorAll(".case-item").forEach((el) => {
    el.addEventListener("click", () => {
      state.selectedCaseId = el.dataset.caseId;
      renderCasesSidebar();
      loadCaseDetail(state.selectedCaseId);
    });
  });
}

async function loadCaseDetail(caseId) {
  const pane = document.getElementById("case-detail-pane");
  const detail = await api(`/api/cases/${encodeURIComponent(caseId)}`);
  const c = detail.case;
  const erp = detail.linked_erp || {};
  const run = detail.latest_run;
  const prop = detail.latest_proposal;

  const canEvaluate = !["APPROVED_POSTED", "HOLD_FLAGGED", "REJECTED_DUPLICATE"].includes(c.status);

  let erpCards = "";
  if (erp.vendor) {
    erpCards += `<div class="kv-box"><strong>Vendor Master</strong>${esc(erp.vendor.name)} (${esc(erp.vendor.vendor_id)})<br/>TRN: <code>${esc(erp.vendor.trn)}</code> · Status: <b>${esc(erp.vendor.status)}</b></div>`;
  }
  if (erp.purchase_order) {
    const p = erp.purchase_order;
    erpCards += `<div class="kv-box"><strong>Purchase Order (${esc(p.po_number)})</strong>SKU: <code>${esc(p.sku)}</code> · Qty: ${esc(p.ordered_qty)}<br/>Agreed Unit: ${fmtMoney(p.agreed_unit_price_aed)}</div>`;
  }
  if (erp.goods_receipt) {
    const g = erp.goods_receipt;
    erpCards += `<div class="kv-box"><strong>Goods Receipt (${esc(g.grn_number)})</strong>Received: ${esc(g.received_qty)} · Damaged: ${esc(g.damaged_qty)}<br/>Inspector: ${esc(g.inspected_by)}</div>`;
  }
  if (erp.inventory_item) {
    const it = erp.inventory_item;
    erpCards += `<div class="kv-box"><strong>Warehouse SKU (${esc(it.sku)})</strong>On Hand: <b>${esc(it.on_hand_qty)}</b> · Reorder Point: <b>${esc(it.reorder_point_qty)}</b><br/>Catalogue Unit Cost: ${fmtMoney(it.unit_cost_aed)}</div>`;
  }

  let runHtml = "";
  if (!run) {
    runHtml = `
      <div class="panel-card">
        <h3>Governed AI Agent Evaluation</h3>
        <p class="muted">Not evaluated yet. Click <strong>Run Cited AI Agent</strong> above to retrieve company SOPs, verify every line against source clauses, and prepare an approval proposal or rule-silence escalation.</p>
      </div>
    `;
  } else {
    const silentBanner =
      run.outcome === "ESCALATED_RULE_SILENT"
        ? `
          <div class="silent-banner">
            <h3>SAFE STOP — POLICY IS SILENT (ESCALATED TO ${esc(run.required_approver_role.toUpperCase())})</h3>
            <p style="margin:0 0 8px;font-size:0.86rem;"><strong>Rule Gap Detected:</strong> ${esc(run.rule_gap_reason)}</p>
            <div style="font-size:0.79rem;color:#78350f;">
              <strong>Documents Searched (${run.searched_docs.length}):</strong> ${run.searched_docs.map((d) => `<code>${esc(d)}</code>`).join(" · ")}
              <br/><strong>ERP Mutation Guard:</strong> <code>ZERO WRITES PERFORMED</code> — routed to human leadership instead of guessing.
            </div>
          </div>
        `
        : "";

    const findingsHtml = run.findings
      .map((f) => {
        const cites = f.citations
          .map(
            (cit) => `
            <div class="citation-box">
              <button type="button" class="cite-link" data-doc="${esc(cit.doc_id)}" data-start="${cit.line_start}" data-end="${cit.line_end}">
                [${esc(cit.clause_id)}] ${esc(cit.source_file)} : L${cit.line_start}–L${cit.line_end}
              </button>
              <span class="cite-quote">"${esc(cit.quote)}"</span>
            </div>
          `
          )
          .join("");
        return `
          <div class="finding-card f-${esc(f.status)}">
            <div class="finding-head">
              <span>${esc(f.check_name)}</span>
              <span class="status-badge st-${f.status === "PASS" ? "APPROVED_POSTED" : f.status === "FAIL" ? "HOLD_FLAGGED" : f.status === "SILENT" ? "ESCALATED_RULE_SILENT" : "PENDING_APPROVAL"}">${esc(f.status)}</span>
            </div>
            <div style="font-size:0.85rem;">${esc(f.statement)}</div>
            <div style="font-size:0.76rem;color:#64748b;margin-top:4px;">ERP Evidence: <code>${esc(f.erp_evidence)}</code></div>
            ${cites}
          </div>
        `;
      })
      .join("");

    runHtml = `
      ${silentBanner}
      <div class="panel-card">
        <div class="section-head">
          <div>
            <h3>Cited AI Agent Brief (<code>${esc(run.run_id)}</code> · ${run.duration_ms} ms)</h3>
            <p class="muted">${esc(run.summary)}</p>
          </div>
          <span class="badge-env" style="background:#ecfdf5;color:#059669;border-color:#6ee7b7;">
            ${run.citations.length} Verbatim Citations Verified
          </span>
        </div>
        <div style="font-size:0.77rem;color:#475569;margin-bottom:8px;">
          <strong>ERP Records Read:</strong> ${run.records_read.map((r) => `<code>${esc(r)}</code>`).join(" ")}
        </div>
        <div class="finding-list">${findingsHtml}</div>
      </div>
    `;
  }

  let proposalHtml = "";
  if (prop) {
    const isPending = prop.status === "PENDING_APPROVAL";
    proposalHtml = `
      <div class="panel-card approval-card ${isPending ? "" : "decided"}">
        <div class="section-head">
          <div>
            <h3>Human-in-the-Loop Approval Gate (<code>${esc(prop.proposal_id)}</code>)</h3>
            <p class="muted">
              Proposed Action: <code>${esc(prop.proposed_action)}</code> · Required Tier: <strong>${esc(prop.required_approver_role)}</strong>
            </p>
          </div>
          <span class="status-badge st-${isPending ? "PENDING_APPROVAL" : prop.status === "APPROVED" ? "APPROVED_POSTED" : "REJECTED_BY_APPROVER"}">
            ${esc(prop.status)}
          </span>
        </div>

        <div class="diff-grid">
          <div>
            <div style="font-size:0.74rem;font-weight:700;color:#475569;margin-bottom:4px;">BEFORE HUMAN SIGN-OFF</div>
            <div class="diff-box">${esc(JSON.stringify(prop.before_state, null, 2))}</div>
          </div>
          <div>
            <div style="font-size:0.74rem;font-weight:700;color:#475569;margin-bottom:4px;">PROPOSED ERP STATE ON APPROVAL</div>
            <div class="diff-box">${esc(JSON.stringify(prop.after_state, null, 2))}</div>
          </div>
        </div>

        ${
          isPending
            ? `
          <div class="approval-form">
            <label>Human Approver Name
              <input type="text" id="ap-name" value="Sarah Al Maktoum" />
            </label>
            <label>Approver Role
              <input type="text" id="ap-role" value="${esc(prop.required_approver_role)}" />
            </label>
            <label>Sign-Off Note (Recorded in SHA-256 Audit Ledger)
              <input type="text" id="ap-note" value="Verified cited SOP clauses and linked ERP records." />
            </label>
          </div>
          <div class="approval-btns">
            <button class="btn btn-approve" id="btn-approve-prop" data-prop-id="${esc(prop.proposal_id)}">
              Approve &amp; Sign (Commit to ERP)
            </button>
            <button class="btn btn-reject" id="btn-reject-prop" data-prop-id="${esc(prop.proposal_id)}">
              Reject Proposal
            </button>
          </div>
        `
            : `
          <div style="font-size:0.83rem;color:#065f46;margin-top:8px;">
            <strong>Signed Decision:</strong> ${esc(prop.status)} by <strong>${esc(prop.decided_by)}</strong> (${esc(prop.decided_role)}) at <code>${esc(prop.decided_at)}</code>
            <br/><strong>Note:</strong> "${esc(prop.decision_note)}" · Idempotency Key: <code>${esc(prop.idempotency_key)}</code>
          </div>
          <div class="approval-btns">
            <button class="btn btn-secondary btn-sm" id="btn-test-idempotency" data-prop-id="${esc(prop.proposal_id)}">
              Test Double-Submit Guard (Expect HTTP 409)
            </button>
          </div>
        `
        }
      </div>
    `;
  }

  pane.innerHTML = `
    <div class="panel-card" style="margin-bottom:0;">
      <div class="detail-header">
        <div>
          <div style="display:flex;gap:8px;align-items:center;">
            <span class="case-id">${esc(c.case_id)}</span>
            <span class="status-badge st-${esc(c.status)}">${esc(c.status.replace(/_/g, " "))}</span>
            <span style="font-size:0.77rem;color:#64748b;">${esc(c.department)} · ${esc(c.case_type)}</span>
          </div>
          <h2>${esc(c.title)}</h2>
          <div class="muted">
            Submitted by: <strong>${esc(c.submitted_by)}</strong> · Net: <strong>${fmtMoney(c.amount_aed)}</strong> · VAT: <strong>${fmtMoney(c.vat_aed)}</strong> · Currency: <code>${esc(c.currency)}</code>
          </div>
        </div>
        <div>
          <button class="btn btn-primary" id="btn-eval-one" ${canEvaluate ? "" : "disabled"}>
            ${run ? "Re-Run Cited AI Agent" : "Run Cited AI Agent"}
          </button>
        </div>
      </div>

      <div class="kv-grid">
        ${erpCards}
        <div class="kv-box">
          <strong>Case Payload</strong>
          <code>${esc(JSON.stringify(c.payload))}</code>
        </div>
      </div>
    </div>

    ${proposalHtml}
    ${runHtml}
  `;

  const evalBtn = document.getElementById("btn-eval-one");
  if (evalBtn) {
    evalBtn.addEventListener("click", async () => {
      evalBtn.disabled = true;
      evalBtn.textContent = "Evaluating SOPs...";
      try {
        const res = await api(`/api/cases/${encodeURIComponent(c.case_id)}/evaluate`, {
          method: "POST",
          body: JSON.stringify({ actor: "Amina Al Zaabi", actor_role: "ERP Operations Analyst" }),
        });
        showToast(
          res.outcome === "ESCALATED_RULE_SILENT"
            ? `${c.case_id}: Agent safely stopped (Rule Silent) and escalated to ${res.required_approver_role}.`
            : `${c.case_id}: Verified ${res.citations.length} citations -> queued ${res.proposed_action} for human approval.`
        );
        await refreshAll(c.case_id);
      } catch (e) {
        showToast(`Evaluation error: ${e.message}`, true);
        evalBtn.disabled = false;
      }
    });
  }

  pane.querySelectorAll(".cite-link").forEach((link) => {
    link.addEventListener("click", () => {
      state.selectedDocId = link.dataset.doc;
      state.highlightLineStart = Number(link.dataset.start);
      state.highlightLineEnd = Number(link.dataset.end);
      switchTab("policies");
    });
  });

  const approveBtn = document.getElementById("btn-approve-prop");
  const rejectBtn = document.getElementById("btn-reject-prop");
  if (approveBtn) {
    approveBtn.addEventListener("click", () => submitDecision(approveBtn.dataset.propId, "APPROVE", c.case_id));
  }
  if (rejectBtn) {
    rejectBtn.addEventListener("click", () => submitDecision(rejectBtn.dataset.propId, "REJECT", c.case_id));
  }

  const idemBtn = document.getElementById("btn-test-idempotency");
  if (idemBtn) {
    idemBtn.addEventListener("click", async () => {
      try {
        await api(`/api/approvals/${encodeURIComponent(idemBtn.dataset.propId)}/decide`, {
          method: "POST",
          body: JSON.stringify({
            decision: "APPROVE",
            decided_by: "Duplicate Click Test",
            decided_role: "Finance Controller",
            decision_note: "Testing idempotency lock",
          }),
        });
      } catch (e) {
        showToast(`HTTP ${e.status} Double-Submit Blocked: ${e.message}`);
      }
    });
  }
}

async function submitDecision(proposalId, decision, caseId) {
  const decided_by = document.getElementById("ap-name").value.trim() || "Sarah Al Maktoum";
  const decided_role = document.getElementById("ap-role").value.trim() || "Finance Controller";
  const decision_note = document.getElementById("ap-note").value.trim();
  try {
    const res = await api(`/api/approvals/${encodeURIComponent(proposalId)}/decide`, {
      method: "POST",
      body: JSON.stringify({ decision, decided_by, decided_role, decision_note }),
    });
    const mut = res.erp_mutation;
    const suffix = mut.committed ? ` Committed to ${mut.table} (${mut.record_id}).` : " No ERP ledger mutation.";
    showToast(`Decision ${decision} signed by ${decided_by}.${suffix}`);
    await refreshAll(caseId);
  } catch (e) {
    showToast(`Approval error (${e.status || ""}): ${e.message}`, true);
  }
}

async function loadErpSnapshot() {
  const snap = await api("/api/erp/snapshot");

  document.getElementById("erp-ledger-table").innerHTML =
    snap.ledger_entries.length === 0
      ? `<p class="muted">No ledger postings yet — approve a clean proposal in the Workbench to see atomic General Ledger posting.</p>`
      : `<table>
          <thead><tr><th>Entry ID</th><th>Case</th><th>Type</th><th>GL Account</th><th>Net AED</th><th>VAT AED</th><th>Total AED</th><th>Signed By</th><th>Posted At</th></tr></thead>
          <tbody>
            ${snap.ledger_entries
              .map(
                (l) => `<tr>
                  <td><code>${esc(l.entry_id)}</code></td>
                  <td><code>${esc(l.case_id)}</code></td>
                  <td>${esc(l.entry_type)}</td>
                  <td><code>${esc(l.account_code)}</code></td>
                  <td>${fmtMoney(l.amount_aed)}</td>
                  <td>${fmtMoney(l.vat_aed)}</td>
                  <td><strong>${fmtMoney(l.total_aed)}</strong></td>
                  <td>${esc(l.approved_by)} (${esc(l.approved_role)})</td>
                  <td><code>${esc(l.posted_at)}</code></td>
                </tr>`
              )
              .join("")}
          </tbody>
        </table>`;

  document.getElementById("erp-po-table").innerHTML = `<table>
    <thead><tr><th>PO Number</th><th>Vendor</th><th>SKU</th><th>Qty</th><th>Unit AED</th><th>Total Incl. VAT</th><th>Status</th></tr></thead>
    <tbody>
      ${snap.purchase_orders
        .map(
          (p) => `<tr>
            <td><code>${esc(p.po_number)}</code></td>
            <td><code>${esc(p.vendor_id)}</code></td>
            <td><code>${esc(p.sku)}</code></td>
            <td>${esc(p.ordered_qty)}</td>
            <td>${fmtMoney(p.agreed_unit_price_aed)}</td>
            <td>${fmtMoney(p.total_aed)}</td>
            <td><span class="status-badge st-APPROVED_POSTED">${esc(p.status)}</span></td>
          </tr>`
        )
        .join("")}
    </tbody>
  </table>`;

  document.getElementById("erp-grn-table").innerHTML = `<table>
    <thead><tr><th>GRN</th><th>PO Ref</th><th>Received</th><th>Damaged</th><th>Date</th><th>Inspector</th></tr></thead>
    <tbody>
      ${snap.goods_receipts
        .map(
          (g) => `<tr>
            <td><code>${esc(g.grn_number)}</code></td>
            <td><code>${esc(g.po_number)}</code></td>
            <td>${esc(g.received_qty)}</td>
            <td>${esc(g.damaged_qty)}</td>
            <td>${esc(g.received_date)}</td>
            <td>${esc(g.inspected_by)}</td>
          </tr>`
        )
        .join("")}
    </tbody>
  </table>`;

  document.getElementById("erp-vendors-table").innerHTML = `<table>
    <thead><tr><th>Vendor ID</th><th>Name</th><th>UAE 15-Digit TRN</th><th>Emirate</th><th>Status</th></tr></thead>
    <tbody>
      ${snap.vendors
        .map(
          (v) => `<tr>
            <td><code>${esc(v.vendor_id)}</code></td>
            <td>${esc(v.name)}</td>
            <td><code>${esc(v.trn)}</code></td>
            <td>${esc(v.emirate)}</td>
            <td><span class="status-badge ${v.status === "APPROVED" ? "st-APPROVED_POSTED" : "st-HOLD_FLAGGED"}">${esc(v.status)}</span></td>
          </tr>`
        )
        .join("")}
    </tbody>
  </table>`;

  document.getElementById("erp-items-table").innerHTML = `<table>
    <thead><tr><th>SKU</th><th>Item</th><th>On Hand</th><th>Reorder Pt</th><th>Unit Cost</th><th>Warehouse</th></tr></thead>
    <tbody>
      ${snap.inventory_items
        .map(
          (i) => `<tr>
            <td><code>${esc(i.sku)}</code></td>
            <td>${esc(i.name)}</td>
            <td><strong>${esc(i.on_hand_qty)}</strong></td>
            <td>${esc(i.reorder_point_qty)}</td>
            <td>${fmtMoney(i.unit_cost_aed)}</td>
            <td><code>${esc(i.warehouse_location)}</code></td>
          </tr>`
        )
        .join("")}
    </tbody>
  </table>`;
}

async function loadPolicies() {
  const data = await api("/api/policies");
  state.policies = data.documents;
  if (!state.selectedDocId && state.policies.length > 0) {
    state.selectedDocId = state.policies[0].doc_id;
  }
}

function renderPolicyVault() {
  const listPane = document.getElementById("policy-doc-list");
  const viewPane = document.getElementById("policy-doc-viewer");
  if (!state.policies.length) return;

  listPane.innerHTML = state.policies
    .map(
      (d) => `
      <button class="policy-doc-btn ${d.doc_id === state.selectedDocId ? "active" : ""}" data-doc-id="${esc(d.doc_id)}">
        <div style="font-weight:700;font-size:0.88rem;">${esc(d.doc_id)}</div>
        <div style="font-size:0.77rem;color:#475569;margin-top:2px;">${esc(d.doc_title)}</div>
        <div style="font-size:0.72rem;color:#0f766e;margin-top:5px;"><code>${esc(d.source_file)}</code> · ${d.clauses_count} clauses</div>
      </button>
    `
    )
    .join("");

  listPane.querySelectorAll(".policy-doc-btn").forEach((b) => {
    b.addEventListener("click", () => {
      state.selectedDocId = b.dataset.docId;
      state.highlightLineStart = null;
      state.highlightLineEnd = null;
      renderPolicyVault();
    });
  });

  const doc = state.policies.find((d) => d.doc_id === state.selectedDocId) || state.policies[0];
  viewPane.innerHTML = `
    <div class="section-head">
      <div>
        <h3>${esc(doc.doc_title)}</h3>
        <p class="muted">Source File: <code>${esc(doc.source_file)}</code> (${doc.line_count} lines)</p>
      </div>
    </div>
    <div>
      ${doc.lines
        .map((ln) => {
          const hl =
            state.highlightLineStart &&
            ln.line_number >= state.highlightLineStart &&
            ln.line_number <= state.highlightLineEnd;
          return `<div class="policy-line ${hl ? "highlighted" : ""}" id="pline-${ln.line_number}">
            <span class="line-no">L${ln.line_number}</span>
            <span>${esc(ln.text) || "&nbsp;"}</span>
          </div>`;
        })
        .join("")}
    </div>
  `;

  if (state.highlightLineStart) {
    const target = document.getElementById(`pline-${state.highlightLineStart}`);
    if (target) target.scrollIntoView({ behavior: "smooth", block: "center" });
  }
}

async function loadAuditLedger() {
  const data = await api("/api/audit");
  const badge = document.getElementById("audit-chain-badge");
  const integ = data.integrity;
  badge.textContent = integ.valid
    ? `SHA-256 Chain Verified (${integ.events_checked} events · Head ${integ.head_hash.slice(0, 12)}...)`
    : `TAMPER DETECTED at seq ${integ.broken_at_seq}`;

  document.getElementById("audit-events-list").innerHTML = data.events
    .map(
      (ev) => `
      <div class="audit-item">
        <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;">
          <div>
            <strong>#${ev.seq} · ${esc(ev.event_type)}</strong>
            ${ev.case_id ? ` · Case <code>${esc(ev.case_id)}</code>` : ""}
            ${ev.proposal_id ? ` · Proposal <code>${esc(ev.proposal_id)}</code>` : ""}
          </div>
          <div style="color:#64748b;font-size:0.76rem;">
            Actor: <strong>${esc(ev.actor)}</strong> (${esc(ev.actor_role)}) · <code>${esc(ev.timestamp)}</code>
          </div>
        </div>
        <div style="margin-top:6px;font-size:0.78rem;color:#334155;">
          <strong>Records Read:</strong> ${ev.records_read.length ? ev.records_read.map((r) => `<code>${esc(r)}</code>`).join(" ") : "<em>none</em>"}
          · <strong>Citations Attached:</strong> ${ev.citations.length}
          · <strong>Payload:</strong> <code>${esc(JSON.stringify(ev.payload))}</code>
        </div>
        <div class="audit-hash">
          prev_hash: ${esc(ev.prev_hash)}<br/>
          entry_hash: <strong>${esc(ev.entry_hash)}</strong>
        </div>
      </div>
    `
    )
    .join("");
}

function initSandboxPresets() {
  const setPreset = (type, dept, currency, title, amount, vat, payload) => {
    document.getElementById("sb-type").value = type;
    document.getElementById("sb-dept").value = dept;
    document.getElementById("sb-currency").value = currency;
    document.getElementById("sb-title").value = title;
    document.getElementById("sb-amount").value = amount;
    document.getElementById("sb-vat").value = vat;
    document.getElementById("sb-payload").value = JSON.stringify(payload, null, 2);
  };

  const loadCleanHr = () =>
    setPreset(
      "HR_POLICY_REQUEST",
      "HR & Operations",
      "AED",
      "Omar Al Suwaidi — Ergonomic Monitor & Keyboard Claim (AED 950)",
      "950.00",
      "0.00",
      {
        employee_id: "EMP-DXB-115",
        employee_name: "Omar Al Suwaidi",
        request_category: "ERGONOMIC_EQUIPMENT",
        tenure_months: 14,
        claimed_amount_aed: 950.0,
        receipt_attached: true,
        manager_endorsed: true,
      }
    );

  document.getElementById("preset-clean-hr").addEventListener("click", loadCleanHr);
  document.getElementById("preset-vat-err").addEventListener("click", () =>
    setPreset(
      "VENDOR_INVOICE",
      "Finance & Procurement",
      "AED",
      "Gulf Horizon IT — Invoice INV-GH-9105 (+11.9% Unit Price Overcharge)",
      "23500.00",
      "1175.00",
      {
        vendor_id: "VND-DXB-102",
        vendor_invoice_number: "INV-GH-9105",
        invoice_trn: "100837465100003",
        po_number: "PO-2026-501",
        grn_number: "GRN-2026-901",
        sku: "SKU-IT-401",
        billed_qty: 5,
        billed_unit_price_aed: 4700.0,
        subtotal_aed: 23500.0,
        vat_aed: 1175.0,
        total_aed: 24675.0,
        special_exception: null,
      }
    )
  );
  document.getElementById("preset-silent").addEventListener("click", () =>
    setPreset(
      "HR_POLICY_REQUEST",
      "HR & Operations",
      "AED",
      "Zayd Al Falasi — Crypto-Denominated Retention Token Stipend (Rule Silent)",
      "15000.00",
      "0.00",
      {
        employee_id: "EMP-DXB-204",
        employee_name: "Zayd Al Falasi",
        request_category: "CRYPTO_TOKEN_BONUS_REQUEST",
        tenure_months: 24,
        claimed_amount_aed: 15000.0,
        receipt_attached: false,
        manager_endorsed: true,
      }
    )
  );

  loadCleanHr();

  document.getElementById("sandbox-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const payload = JSON.parse(document.getElementById("sb-payload").value);
      const res = await api("/api/cases", {
        method: "POST",
        body: JSON.stringify({
          case_type: document.getElementById("sb-type").value,
          department: document.getElementById("sb-dept").value,
          currency: document.getElementById("sb-currency").value.trim(),
          title: document.getElementById("sb-title").value.trim(),
          amount_aed: Number(document.getElementById("sb-amount").value),
          vat_aed: Number(document.getElementById("sb-vat").value),
          payload,
        }),
      });
      state.selectedCaseId = res.case.case_id;
      state.deptFilter = "ALL";
      switchTab("workbench");
      await refreshAll(state.selectedCaseId);
      showToast(`Created synthetic case ${res.case.case_id}. Click 'Run Cited AI Agent' to evaluate.`);
    } catch (err) {
      showToast(`Invalid JSON or case error: ${err.message}`, true);
    }
  });
}

async function refreshAll(keepCaseId = null) {
  if (keepCaseId) state.selectedCaseId = keepCaseId;
  await Promise.all([refreshDashboard(), loadCases()]);
}

document.addEventListener("DOMContentLoaded", async () => {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  document.querySelectorAll("#dept-filters .chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      state.deptFilter = chip.dataset.dept;
      renderCasesSidebar();
    });
  });

  document.getElementById("btn-eval-all").addEventListener("click", async () => {
    const btn = document.getElementById("btn-eval-all");
    btn.disabled = true;
    btn.textContent = "Evaluating...";
    try {
      const res = await api("/api/cases/evaluate-all", {
        method: "POST",
        body: JSON.stringify({ actor: "Amina Al Zaabi", actor_role: "ERP Operations Analyst" }),
      });
      showToast(`Evaluated ${res.evaluated_count} open case(s) with 100% verified source citations.`);
      await refreshAll(state.selectedCaseId);
    } catch (e) {
      showToast(`Batch evaluation failed: ${e.message}`, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "Evaluate All Open Cases";
    }
  });

  document.getElementById("btn-verify-audit").addEventListener("click", async () => {
    const res = await api("/api/audit/verify");
    if (res.valid) {
      showToast(`SHA-256 Audit Chain Verified: ${res.events_checked} immutable events intact (head ${res.head_hash.slice(0, 14)}...).`);
    } else {
      showToast(`Audit Chain Integrity Failure at seq ${res.broken_at_seq}: ${res.reason}`, true);
    }
  });

  document.getElementById("btn-reset-demo").addEventListener("click", async () => {
    await api("/api/demo/reset", { method: "POST" });
    state.selectedCaseId = "CASE-2026-001";
    await refreshAll("CASE-2026-001");
    showToast("Demo database reset to clean 8-case synthetic UAE seed.");
  });

  initSandboxPresets();
  await loadPolicies();
  await refreshAll();
});
