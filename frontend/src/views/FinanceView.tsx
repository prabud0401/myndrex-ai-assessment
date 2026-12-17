import React, { useEffect, useState } from "react";
import { Download, Search, ChevronLeft, ChevronRight, CreditCard, X } from "lucide-react";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, Cell } from "recharts";
import { apiRequest, downloadCsv, formatAed } from "../api";
import type { BuildingMetric, InvoiceRow } from "../types";

interface Props {
  buildings: BuildingMetric[];
  onMutated: (msg: string) => void;
}

interface AgingBucket {
  bucket: string;
  invoices_count: number;
  amount_aed: number;
}

export const FinanceView: React.FC<Props> = ({ buildings, onMutated }) => {
  const [bldFilter, setBldFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("OUTSTANDING");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalItems, setTotalItems] = useState(0);
  const [invoices, setInvoices] = useState<InvoiceRow[]>([]);
  const [aging, setAging] = useState<AgingBucket[]>([]);

  const [payTarget, setPayTarget] = useState<InvoiceRow | null>(null);
  const [payAmount, setPayAmount] = useState(0);
  const [payMethod, setPayMethod] = useState("Bank Transfer");
  const [payRef, setPayRef] = useState("");

  const load = async () => {
    const params = new URLSearchParams({ page: String(page), page_size: "20", status: statusFilter });
    if (bldFilter) params.set("building_id", bldFilter);
    if (search.trim()) params.set("search", search.trim());
    const [invRes, ageRes] = await Promise.all([
      apiRequest<{ invoices: InvoiceRow[]; total_pages: number; total_items: number }>(`/api/finance/invoices?${params}`),
      apiRequest<{ aging_buckets: AgingBucket[] }>("/api/finance/aging"),
    ]);
    setInvoices(invRes.invoices);
    setTotalPages(invRes.total_pages);
    setTotalItems(invRes.total_items);
    setAging(ageRes.aging_buckets);
  };

  useEffect(() => {
    load();
  }, [bldFilter, statusFilter, page]);

  const submitPayment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!payTarget) return;
    const res = await apiRequest<{ payment_id: string; invoice_status: string }>(
      `/api/finance/invoices/${encodeURIComponent(payTarget.invoice_id)}/payments`,
      {
        method: "POST",
        body: JSON.stringify({ amount_aed: Number(payAmount), payment_method: payMethod, reference_no: payRef }),
      }
    );
    setPayTarget(null);
    await load();
    onMutated(`Payment ${res.payment_id} (${formatAed(payAmount)}) recorded. Invoice status: ${res.invoice_status}.`);
  };

  const badgeCls = (st: InvoiceRow["status"]) => {
    if (st === "Paid") return "bg-emerald-50 text-emerald-700 border-emerald-200";
    if (st === "Overdue") return "bg-red-50 text-red-700 border-red-200";
    if (st === "Partial") return "bg-amber-50 text-amber-800 border-amber-200";
    return "bg-slate-100 text-slate-600 border-slate-200";
  };

  return (
    <div className="space-y-6">
      {/* Overdue Receivables Aging */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        <div className="xl:col-span-5 grid grid-cols-1 sm:grid-cols-3 xl:grid-cols-1 gap-3">
          {aging.map((b, i) => (
            <div key={b.bucket} className="bg-white border border-slate-200 rounded-xl p-4 flex items-center justify-between">
              <div>
                <div className="text-xs font-medium text-slate-500">Overdue Aging · {b.bucket}</div>
                <div className="mt-1 text-lg font-semibold text-slate-900 tabular-nums">{formatAed(b.amount_aed)}</div>
              </div>
              <span
                className={`px-2.5 py-1 rounded-full text-xs font-semibold tabular-nums border ${
                  i === 2
                    ? "bg-red-50 text-red-700 border-red-200"
                    : i === 1
                    ? "bg-amber-50 text-amber-800 border-amber-200"
                    : "bg-slate-100 text-slate-700 border-slate-200"
                }`}
              >
                {b.invoices_count} invoices
              </span>
            </div>
          ))}
        </div>

        <div className="xl:col-span-7 bg-white border border-slate-200 rounded-xl p-5">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">Receivables Aging Distribution</h3>
              <p className="text-xs text-slate-500">Uncollected overdue balances grouped by days past due</p>
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => downloadCsv(`/api/finance/export/overdue.csv${bldFilter ? `?building_id=${bldFilter}` : ""}`, "waha-overdue-report.csv")}
                className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700 cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" /> Export Overdue CSV
              </button>
              <button
                onClick={() => downloadCsv(`/api/finance/export/invoices.csv${bldFilter ? `?building_id=${bldFilter}` : ""}`, "waha-invoices-ledger.csv")}
                className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700 cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" /> Export Ledger CSV
              </button>
            </div>
          </div>
          <div className="h-44">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={aging}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                <XAxis dataKey="bucket" tick={{ fontSize: 12, fill: "#475569" }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 11, fill: "#64748B" }} axisLine={false} tickLine={false} tickFormatter={(v) => `${Math.round(v / 1000)}K`} />
                <Tooltip formatter={(v: number) => [formatAed(v), "Overdue Balance"]} contentStyle={{ borderRadius: 8, border: "1px solid #E2E8F0", fontSize: 12 }} />
                <Bar dataKey="amount_aed" radius={[6, 6, 0, 0]} barSize={48}>
                  {aging.map((entry, idx) => (
                    <Cell key={entry.bucket} fill={idx === 2 ? "#DC2626" : idx === 1 ? "#D97706" : "#0F4C5C"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Rent Ledger Table */}
      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <div className="p-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Rent Collection Ledger</h3>
            <p className="text-xs text-slate-500">Supports full and partial rent payments with real-time portfolio balance updates</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select value={bldFilter} onChange={(e) => { setBldFilter(e.target.value); setPage(1); }} className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white">
              <option value="">All Permitted Towers</option>
              {buildings.map((b) => <option key={b.building_id} value={b.building_id}>{b.building_id} · {b.name}</option>)}
            </select>
            <select value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }} className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white">
              <option value="OUTSTANDING">Outstanding (Overdue / Partial / Pending)</option>
              <option value="Overdue">Overdue Only</option>
              <option value="Partial">Partial Only</option>
              <option value="Paid">Settled (Paid)</option>
              <option value="ALL">All Invoices</option>
            </select>
            <form onSubmit={(e) => { e.preventDefault(); setPage(1); load(); }} className="flex items-center border border-slate-200 rounded-lg overflow-hidden">
              <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Resident, room, invoice..." className="px-2.5 py-1.5 text-xs w-44 focus:outline-none" />
              <button type="submit" className="px-2.5 py-1.5 bg-slate-50 hover:bg-slate-100 text-slate-600 cursor-pointer"><Search className="w-3.5 h-3.5" /></button>
            </form>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                <th className="py-2.5 px-4">Invoice</th>
                <th className="py-2.5 px-4">Tower / Unit</th>
                <th className="py-2.5 px-4">Resident</th>
                <th className="py-2.5 px-4">Due Date</th>
                <th className="py-2.5 px-4 text-right">Expected</th>
                <th className="py-2.5 px-4 text-right">Paid</th>
                <th className="py-2.5 px-4 text-right">Balance</th>
                <th className="py-2.5 px-4">Status</th>
                <th className="py-2.5 px-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {invoices.map((inv) => (
                <tr key={inv.invoice_id} className="hover:bg-slate-50">
                  <td className="py-2.5 px-4 font-mono text-slate-600">{inv.invoice_id}</td>
                  <td className="py-2.5 px-4 tabular-nums">
                    <span className="font-medium text-slate-900">{inv.building_name}</span> · Unit {inv.room_number}
                  </td>
                  <td className="py-2.5 px-4 text-slate-700">{inv.tenant_name}</td>
                  <td className="py-2.5 px-4 tabular-nums text-slate-600">{inv.due_date}</td>
                  <td className="py-2.5 px-4 text-right tabular-nums">{formatAed(inv.expected_amount_aed)}</td>
                  <td className="py-2.5 px-4 text-right tabular-nums text-emerald-700">{formatAed(inv.paid_amount_aed)}</td>
                  <td className="py-2.5 px-4 text-right tabular-nums font-semibold text-slate-900">{formatAed(inv.balance_aed)}</td>
                  <td className="py-2.5 px-4">
                    <span className={`px-2 py-0.5 rounded-full text-[11px] font-medium border ${badgeCls(inv.status)}`}>
                      {inv.status}
                    </span>
                  </td>
                  <td className="py-2.5 px-4 text-right">
                    {inv.balance_aed > 0 ? (
                      <button
                        onClick={() => {
                          setPayTarget(inv);
                          setPayAmount(inv.balance_aed);
                          setPayRef("");
                        }}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-[#0F4C5C] hover:bg-[#0b3b47] text-white text-[11px] font-medium cursor-pointer"
                      >
                        <CreditCard className="w-3 h-3" /> Record Payment
                      </button>
                    ) : (
                      <span className="text-slate-400">Settled</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="px-4 py-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
          <span className="tabular-nums">Page <strong>{page}</strong> of <strong>{totalPages}</strong> · {totalItems.toLocaleString()} invoices</span>
          <div className="flex gap-1.5">
            <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-slate-200 bg-white disabled:opacity-40 cursor-pointer"><ChevronLeft className="w-3.5 h-3.5" /> Prev</button>
            <button disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)} className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-slate-200 bg-white disabled:opacity-40 cursor-pointer">Next <ChevronRight className="w-3.5 h-3.5" /></button>
          </div>
        </div>
      </div>

      {/* Record Payment Modal */}
      {payTarget && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="w-full max-w-md bg-white border border-slate-200 rounded-xl shadow-xl p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900">Record Rent Payment · {payTarget.invoice_id}</h3>
              <button onClick={() => setPayTarget(null)} className="text-slate-400 hover:text-slate-700 cursor-pointer"><X className="w-4 h-4" /></button>
            </div>
            <div className="text-xs text-slate-600 tabular-nums bg-slate-50 p-3 rounded-lg border border-slate-200">
              <div><strong>{payTarget.tenant_name}</strong> · {payTarget.building_name} Unit {payTarget.room_number}</div>
              <div className="mt-1">Remaining Balance: <strong>{formatAed(payTarget.balance_aed)}</strong> (supports partial or full payment)</div>
            </div>
            <form onSubmit={submitPayment} className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Amount (AED)</label>
                <input type="number" step="0.01" min={1} max={payTarget.balance_aed} value={payAmount} onChange={(e) => setPayAmount(Number(e.target.value))} required className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg tabular-nums" />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Payment Method</label>
                <select value={payMethod} onChange={(e) => setPayMethod(e.target.value)} className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white">
                  <option>Bank Transfer</option>
                  <option>PDC Cheque</option>
                  <option>Card / POS</option>
                  <option>Cash</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Receipt / Reference Number</label>
                <input value={payRef} onChange={(e) => setPayRef(e.target.value)} placeholder="Auto-generated if left blank" className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg" />
              </div>
              <button type="submit" className="w-full py-2.5 rounded-lg bg-[#0F4C5C] hover:bg-[#0b3b47] text-white text-sm font-medium cursor-pointer">
                Post Payment to Ledger
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
