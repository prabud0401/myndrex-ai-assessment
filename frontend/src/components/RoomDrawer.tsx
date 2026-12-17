import React, { useEffect, useState } from "react";
import { X, UserPlus, RefreshCw, LogOut, Wrench, Wallet, Building2, CheckCircle2 } from "lucide-react";
import { apiRequest, formatAed } from "../api";
import type { RoomDetailPayload } from "../types";

interface Props {
  roomId: string | null;
  onClose: () => void;
  onMutated: (msg: string) => void;
}

export const RoomDrawer: React.FC<Props> = ({ roomId, onClose, onMutated }) => {
  const [data, setData] = useState<RoomDetailPayload | null>(null);
  const [loading, setLoading] = useState(false);
  const [subMode, setSubMode] = useState<"none" | "onboard" | "checkout" | "maintenance">("none");

  // Onboard form state
  const [obName, setObName] = useState("Khalid Al Qasimi");
  const [obEmail, setObEmail] = useState("khalid.alqasimi@waharesident.ae");
  const [obPhone, setObPhone] = useState("+971 50 778 9912");
  const [obNat, setObNat] = useState("UAE");
  const [obRent, setObRent] = useState(3400);
  const [obFreq, setObFreq] = useState<"Monthly" | "Quarterly" | "Annual">("Monthly");
  const [obDeposit, setObDeposit] = useState(3400);
  const [obInitialPay, setObInitialPay] = useState(3400);

  // Checkout state
  const [deduction, setDeduction] = useState(0);
  const [settleNote, setSettleNote] = useState("Unit inspection cleared; deposit refunded.");

  // Maintenance state
  const [mtTitle, setMtTitle] = useState("Chiller AC compressor inspection");
  const [mtTeam, setMtTeam] = useState("CoolTech Facilities UAE");
  const [mtPrio, setMtPrio] = useState<"Low" | "Medium" | "High" | "Urgent">("High");
  const [mtEst, setMtEst] = useState(1450);
  const [mtHold, setMtHold] = useState(true);

  const load = async (rid: string) => {
    setLoading(true);
    try {
      const res = await apiRequest<RoomDetailPayload>(`/api/buildings/rooms/${encodeURIComponent(rid)}/detail`);
      setData(res);
      setObRent(res.room.monthly_rent_aed);
      setObDeposit(res.room.monthly_rent_aed);
      setObInitialPay(res.room.monthly_rent_aed);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (roomId) {
      setSubMode("none");
      load(roomId);
    } else {
      setData(null);
    }
  }, [roomId]);

  if (!roomId) return null;

  const handleOnboard = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!data) return;
    await apiRequest("/api/tenants/onboard", {
      method: "POST",
      body: JSON.stringify({
        building_id: data.room.building_id,
        room_id: data.room.room_id,
        full_name: obName,
        email: obEmail,
        phone: obPhone,
        nationality: obNat,
        monthly_rent_aed: Number(obRent),
        payment_frequency: obFreq,
        security_deposit_aed: Number(obDeposit),
        start_date: "2026-12-17",
        end_date: "2027-12-16",
        initial_payment_aed: Number(obInitialPay),
      }),
    });
    setSubMode("none");
    await load(roomId);
    onMutated(`Onboarded ${obName} into Room ${data.room.room_number}.`);
  };

  const handleRenew = async () => {
    if (!data?.active_lease) return;
    await apiRequest(`/api/agreements/${encodeURIComponent(data.active_lease.agreement_id)}/renew`, {
      method: "POST",
      body: JSON.stringify({ new_end_date: "2027-12-31" }),
    });
    await load(roomId);
    onMutated(`Renewed lease ${data.active_lease.agreement_id} through 2027-12-31.`);
  };

  const handleCheckout = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!data?.active_lease) return;
    const res = await apiRequest<{ deposit_refund_aed: number }>(
      `/api/agreements/${encodeURIComponent(data.active_lease.agreement_id)}/checkout`,
      {
        method: "POST",
        body: JSON.stringify({
          deposit_deduction_aed: Number(deduction),
          settlement_note: settleNote,
        }),
      }
    );
    setSubMode("none");
    await load(roomId);
    onMutated(`Tenant checked out. Deposit refund: ${formatAed(res.deposit_refund_aed)}. Unit is now Available.`);
  };

  const handleCreateMaint = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!data) return;
    await apiRequest("/api/maintenance", {
      method: "POST",
      body: JSON.stringify({
        building_id: data.room.building_id,
        room_id: data.room.room_id,
        title: mtTitle,
        description: `Logged from unit drawer for Room ${data.room.room_number}.`,
        assigned_to: mtTeam,
        priority: mtPrio,
        estimated_cost_aed: Number(mtEst),
        mark_room_unavailable: mtHold,
      }),
    });
    setSubMode("none");
    await load(roomId);
    onMutated(`Maintenance ticket created for Room ${data.room.room_number}.`);
  };

  const handlePayInvoice = async (invoiceId: string, balance: number) => {
    await apiRequest(`/api/finance/invoices/${encodeURIComponent(invoiceId)}/payments`, {
      method: "POST",
      body: JSON.stringify({ amount_aed: balance, payment_method: "Bank Transfer" }),
    });
    await load(roomId);
    onMutated(`Recorded ${formatAed(balance)} payment for ${invoiceId}.`);
  };

  const statusBadge = (st: string) => {
    if (st === "Available" || st === "Paid" || st === "Completed") return "bg-emerald-50 text-emerald-700 border-emerald-200";
    if (st === "Occupied" || st === "Active" || st === "In Progress") return "bg-sky-50 text-sky-700 border-sky-200";
    if (st === "Under maintenance" || st === "Overdue") return "bg-red-50 text-red-700 border-red-200";
    return "bg-amber-50 text-amber-700 border-amber-200";
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-[1px]">
      <div className="w-full max-w-lg bg-white h-full border-l border-slate-200 shadow-2xl flex flex-col">
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
          <div>
            <div className="flex items-center gap-2">
              <Building2 className="w-4 h-4 text-[#0F4C5C]" />
              <h3 className="text-base font-semibold text-slate-900 tabular-nums">
                {data ? `Unit ${data.room.room_number}` : "Loading unit..."}
              </h3>
              {data && (
                <span className={`text-[11px] font-medium px-2 py-0.5 rounded-full border ${statusBadge(data.room.status)}`}>
                  {data.room.status}
                </span>
              )}
            </div>
            {data && (
              <p className="text-xs text-slate-500 mt-0.5 tabular-nums">
                {data.room.building_name} ({data.room.building_id}) · Floor {data.room.floor_number} · {data.room.room_type} ·{" "}
                {formatAed(data.room.monthly_rent_aed)}/mo
              </p>
            )}
          </div>
          <button onClick={onClose} className="p-1.5 rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700 cursor-pointer">
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {loading && !data && <div className="text-sm text-slate-400">Loading unit dossier...</div>}

          {data && (
            <>
              {/* Quick Actions */}
              <div className="flex flex-wrap gap-2">
                {data.room.status === "Available" && (
                  <button
                    onClick={() => setSubMode(subMode === "onboard" ? "none" : "onboard")}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#0F4C5C] text-white text-xs font-medium hover:bg-[#0b3b47] cursor-pointer"
                  >
                    <UserPlus className="w-3.5 h-3.5" /> Onboard Tenant
                  </button>
                )}
                {data.active_lease && (
                  <>
                    <button
                      onClick={handleRenew}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 text-xs font-medium cursor-pointer"
                    >
                      <RefreshCw className="w-3.5 h-3.5" /> Renew Lease (+1yr)
                    </button>
                    <button
                      onClick={() => setSubMode(subMode === "checkout" ? "none" : "checkout")}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-red-200 bg-red-50 text-red-700 hover:bg-red-100 text-xs font-medium cursor-pointer"
                    >
                      <LogOut className="w-3.5 h-3.5" /> Checkout Tenant
                    </button>
                  </>
                )}
                <button
                  onClick={() => setSubMode(subMode === "maintenance" ? "none" : "maintenance")}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 text-xs font-medium cursor-pointer"
                >
                  <Wrench className="w-3.5 h-3.5" /> Log Maintenance
                </button>
              </div>

              {/* Inline Sub-forms */}
              {subMode === "onboard" && (
                <form onSubmit={handleOnboard} className="p-4 rounded-xl border border-slate-200 bg-slate-50 space-y-3">
                  <div className="text-xs font-semibold text-slate-900">Tenant Onboarding &amp; Lease Agreement</div>
                  <div className="grid grid-cols-2 gap-2.5">
                    <input value={obName} onChange={(e) => setObName(e.target.value)} placeholder="Full name" required className="px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-md" />
                    <input value={obNat} onChange={(e) => setObNat(e.target.value)} placeholder="Nationality" required className="px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-md" />
                    <input value={obEmail} onChange={(e) => setObEmail(e.target.value)} placeholder="Email" type="email" required className="px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-md" />
                    <input value={obPhone} onChange={(e) => setObPhone(e.target.value)} placeholder="Phone" required className="px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-md" />
                    <label className="text-[11px] text-slate-500">
                      Monthly Rent (AED)
                      <input type="number" value={obRent} onChange={(e) => setObRent(Number(e.target.value))} required className="mt-0.5 w-full px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-md tabular-nums" />
                    </label>
                    <label className="text-[11px] text-slate-500">
                      Frequency
                      <select value={obFreq} onChange={(e) => setObFreq(e.target.value as "Monthly" | "Quarterly" | "Annual")} className="mt-0.5 w-full px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-md">
                        <option>Monthly</option>
                        <option>Quarterly</option>
                        <option>Annual</option>
                      </select>
                    </label>
                    <label className="text-[11px] text-slate-500">
                      Security Deposit (AED)
                      <input type="number" value={obDeposit} onChange={(e) => setObDeposit(Number(e.target.value))} required className="mt-0.5 w-full px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-md tabular-nums" />
                    </label>
                    <label className="text-[11px] text-slate-500">
                      Initial Payment (AED)
                      <input type="number" value={obInitialPay} onChange={(e) => setObInitialPay(Number(e.target.value))} required className="mt-0.5 w-full px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-md tabular-nums" />
                    </label>
                  </div>
                  <button type="submit" className="w-full py-2 rounded-lg bg-[#0F172A] text-white text-xs font-medium hover:bg-slate-800 cursor-pointer">
                    Confirm Onboarding &amp; Assign Unit
                  </button>
                </form>
              )}

              {subMode === "checkout" && data.active_lease && (
                <form onSubmit={handleCheckout} className="p-4 rounded-xl border border-red-200 bg-red-50/50 space-y-3">
                  <div className="text-xs font-semibold text-slate-900">Checkout &amp; Security Deposit Settlement</div>
                  <div className="text-xs text-slate-600 tabular-nums">
                    Held Deposit: <strong>{formatAed(data.active_lease.security_deposit_aed)}</strong> · Refund:{" "}
                    <strong>{formatAed(Math.max(data.active_lease.security_deposit_aed - deduction, 0))}</strong>
                  </div>
                  <input type="number" min={0} max={data.active_lease.security_deposit_aed} value={deduction} onChange={(e) => setDeduction(Number(e.target.value))} placeholder="Deduction (AED)" className="w-full px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-md tabular-nums" />
                  <input value={settleNote} onChange={(e) => setSettleNote(e.target.value)} placeholder="Settlement note" className="w-full px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-md" />
                  <button type="submit" className="w-full py-2 rounded-lg bg-red-700 text-white text-xs font-medium hover:bg-red-800 cursor-pointer">
                    Complete Checkout &amp; Release Unit
                  </button>
                </form>
              )}

              {subMode === "maintenance" && (
                <form onSubmit={handleCreateMaint} className="p-4 rounded-xl border border-slate-200 bg-slate-50 space-y-3">
                  <div className="text-xs font-semibold text-slate-900">New Maintenance Work Order</div>
                  <input value={mtTitle} onChange={(e) => setMtTitle(e.target.value)} placeholder="Issue summary" required className="w-full px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-md" />
                  <div className="grid grid-cols-2 gap-2.5">
                    <input value={mtTeam} onChange={(e) => setMtTeam(e.target.value)} placeholder="Assigned team" required className="px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-md" />
                    <select value={mtPrio} onChange={(e) => setMtPrio(e.target.value as "Low" | "Medium" | "High" | "Urgent")} className="px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-md">
                      <option>Urgent</option>
                      <option>High</option>
                      <option>Medium</option>
                      <option>Low</option>
                    </select>
                  </div>
                  <div className="flex items-center justify-between gap-3">
                    <input type="number" value={mtEst} onChange={(e) => setMtEst(Number(e.target.value))} placeholder="Est. cost AED" className="w-36 px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-md tabular-nums" />
                    <label className="flex items-center gap-2 text-xs text-slate-700">
                      <input type="checkbox" checked={mtHold} onChange={(e) => setMtHold(e.target.checked)} />
                      Set unit Under maintenance
                    </label>
                  </div>
                  <button type="submit" className="w-full py-2 rounded-lg bg-[#0F172A] text-white text-xs font-medium hover:bg-slate-800 cursor-pointer">
                    Create Work Order
                  </button>
                </form>
              )}

              {/* Active Lease */}
              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">Active Tenancy</h4>
                {data.active_lease ? (
                  <div className="p-4 rounded-xl border border-slate-200 bg-white space-y-2 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-slate-900 text-sm">{data.active_lease.tenant_name}</span>
                      <span className="font-mono text-slate-500">{data.active_lease.agreement_id}</span>
                    </div>
                    <div className="text-slate-500">
                      {data.active_lease.tenant_email} · {data.active_lease.tenant_phone} · {data.active_lease.nationality}
                    </div>
                    <div className="grid grid-cols-3 gap-2 pt-2 border-t border-slate-100 tabular-nums">
                      <div>
                        <div className="text-[11px] text-slate-400">Rent</div>
                        <div className="font-semibold text-slate-900">{formatAed(data.active_lease.monthly_rent_aed)}</div>
                      </div>
                      <div>
                        <div className="text-[11px] text-slate-400">Deposit</div>
                        <div className="font-semibold text-slate-900">{formatAed(data.active_lease.security_deposit_aed)}</div>
                      </div>
                      <div>
                        <div className="text-[11px] text-slate-400">Term End</div>
                        <div className="font-semibold text-slate-900">{data.active_lease.end_date}</div>
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="p-4 rounded-xl border border-dashed border-slate-200 text-xs text-slate-500">
                    No active lease assigned to this unit.
                  </div>
                )}
              </div>

              {/* Payment Ledger */}
              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2 flex items-center gap-1.5">
                  <Wallet className="w-3.5 h-3.5" /> Payment Ledger ({data.invoices.length})
                </h4>
                <div className="space-y-2">
                  {data.invoices.length === 0 && <div className="text-xs text-slate-400">No invoices recorded.</div>}
                  {data.invoices.map((inv) => (
                    <div key={inv.invoice_id} className="p-3 rounded-lg border border-slate-200 flex items-center justify-between text-xs">
                      <div>
                        <div className="font-semibold text-slate-900 tabular-nums">
                          {inv.invoice_id} · {inv.billing_month}
                        </div>
                        <div className="text-slate-500 tabular-nums">
                          Due {inv.due_date} · Paid {formatAed(inv.paid_amount_aed)} / {formatAed(inv.expected_amount_aed)}
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className={`px-2 py-0.5 rounded-full text-[11px] font-medium border ${statusBadge(inv.status)}`}>
                          {inv.status}
                        </span>
                        {inv.balance_aed > 0 && (
                          <button
                            onClick={() => handlePayInvoice(inv.invoice_id, inv.balance_aed)}
                            className="px-2 py-1 rounded bg-emerald-700 hover:bg-emerald-800 text-white text-[11px] font-medium cursor-pointer"
                          >
                            Pay
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Maintenance History */}
              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2 flex items-center gap-1.5">
                  <Wrench className="w-3.5 h-3.5" /> Maintenance History ({data.maintenance.length})
                </h4>
                <div className="space-y-2">
                  {data.maintenance.length === 0 && <div className="text-xs text-slate-400">No work orders logged for this unit.</div>}
                  {data.maintenance.map((m) => (
                    <div key={m.ticket_id} className="p-3 rounded-lg border border-slate-200 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-slate-900">{m.title}</span>
                        <span className={`px-2 py-0.5 rounded-full text-[11px] font-medium border ${statusBadge(m.status)}`}>
                          {m.status}
                        </span>
                      </div>
                      <div className="mt-1 text-slate-500 flex items-center justify-between tabular-nums">
                        <span>{m.assigned_to} · {m.priority}</span>
                        <span>{m.actual_cost_aed !== null ? `Actual: ${formatAed(m.actual_cost_aed)}` : `Est: ${formatAed(m.estimated_cost_aed)}`}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
