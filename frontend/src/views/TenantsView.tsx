import React, { useEffect, useState } from "react";
import { Search, ChevronLeft, ChevronRight, RefreshCw, LogOut } from "lucide-react";
import { apiRequest, formatAed } from "../api";
import type { AgreementRow, BuildingMetric } from "../types";

interface Props {
  buildings: BuildingMetric[];
  onOpenRoom: (roomId: string) => void;
  onMutated: (msg: string) => void;
}

export const TenantsView: React.FC<Props> = ({ buildings, onOpenRoom, onMutated }) => {
  const [bldFilter, setBldFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("Active");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalItems, setTotalItems] = useState(0);
  const [agreements, setAgreements] = useState<AgreementRow[]>([]);

  const load = async () => {
    const params = new URLSearchParams({ page: String(page), page_size: "20", status: statusFilter });
    if (bldFilter) params.set("building_id", bldFilter);
    if (search.trim()) params.set("search", search.trim());
    const res = await apiRequest<{ agreements: AgreementRow[]; total_pages: number; total_items: number }>(
      `/api/tenants?${params}`
    );
    setAgreements(res.agreements);
    setTotalPages(res.total_pages);
    setTotalItems(res.total_items);
  };

  useEffect(() => {
    load();
  }, [bldFilter, statusFilter, page]);

  const handleRenew = async (agId: string) => {
    await apiRequest(`/api/agreements/${encodeURIComponent(agId)}/renew`, {
      method: "POST",
      body: JSON.stringify({ new_end_date: "2027-12-31" }),
    });
    await load();
    onMutated(`Agreement ${agId} renewed through 2027-12-31.`);
  };

  const handleCheckout = async (agId: string) => {
    const res = await apiRequest<{ room_id: string; deposit_refund_aed: number }>(
      `/api/agreements/${encodeURIComponent(agId)}/checkout`,
      { method: "POST", body: JSON.stringify({ deposit_deduction_aed: 0 }) }
    );
    await load();
    onMutated(`Checked out ${agId}. Deposit refund ${formatAed(res.deposit_refund_aed)}; unit ${res.room_id} released.`);
  };

  return (
    <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
      <div className="p-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">Resident Directory &amp; Lease Agreements</h3>
          <p className="text-xs text-slate-500">Click any row to open the unit dossier, or manage renewals and checkouts inline</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select value={bldFilter} onChange={(e) => { setBldFilter(e.target.value); setPage(1); }} className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white">
            <option value="">All Permitted Towers</option>
            {buildings.map((b) => <option key={b.building_id} value={b.building_id}>{b.building_id} · {b.name}</option>)}
          </select>
          <select value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }} className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white">
            <option value="Active">Active Leases</option>
            <option value="Ended">Ended Leases</option>
            <option value="ALL">All Statuses</option>
          </select>
          <form onSubmit={(e) => { e.preventDefault(); setPage(1); load(); }} className="flex items-center border border-slate-200 rounded-lg overflow-hidden">
            <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search resident, room..." className="px-2.5 py-1.5 text-xs w-44 focus:outline-none" />
            <button type="submit" className="px-2.5 py-1.5 bg-slate-50 hover:bg-slate-100 text-slate-600 cursor-pointer"><Search className="w-3.5 h-3.5" /></button>
          </form>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse text-xs">
          <thead>
            <tr className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              <th className="py-2.5 px-4">Agreement</th>
              <th className="py-2.5 px-4">Resident</th>
              <th className="py-2.5 px-4">Tower / Unit</th>
              <th className="py-2.5 px-4 text-right">Rent / Frequency</th>
              <th className="py-2.5 px-4">Term</th>
              <th className="py-2.5 px-4">Status</th>
              <th className="py-2.5 px-4 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {agreements.map((a) => (
              <tr key={a.agreement_id} onClick={() => onOpenRoom(a.room_id)} className="hover:bg-slate-50 cursor-pointer">
                <td className="py-2.5 px-4 font-mono text-slate-600">{a.agreement_id}</td>
                <td className="py-2.5 px-4">
                  <div className="font-semibold text-slate-900">{a.tenant_name}</div>
                  <div className="text-[11px] text-slate-500">{a.nationality} · {a.tenant_phone}</div>
                </td>
                <td className="py-2.5 px-4 tabular-nums">
                  <div className="font-medium text-slate-900">{a.building_name}</div>
                  <div className="text-[11px] text-slate-500">Unit {a.room_number} · {a.room_type}</div>
                </td>
                <td className="py-2.5 px-4 text-right tabular-nums">
                  <div className="font-semibold text-slate-900">{formatAed(a.monthly_rent_aed)}</div>
                  <div className="text-[11px] text-slate-500">{a.payment_frequency}</div>
                </td>
                <td className="py-2.5 px-4 tabular-nums text-slate-600">{a.start_date} → {a.end_date}</td>
                <td className="py-2.5 px-4">
                  <span className={`px-2 py-0.5 rounded-full text-[11px] font-medium border ${a.status === "Active" ? "bg-emerald-50 text-emerald-700 border-emerald-200" : "bg-slate-100 text-slate-600 border-slate-200"}`}>
                    {a.status}
                  </span>
                </td>
                <td className="py-2.5 px-4 text-right" onClick={(e) => e.stopPropagation()}>
                  {a.status === "Active" && (
                    <div className="inline-flex gap-1.5">
                      <button onClick={() => handleRenew(a.agreement_id)} className="inline-flex items-center gap-1 px-2 py-1 rounded border border-slate-200 bg-white hover:bg-slate-50 text-[11px] font-medium cursor-pointer">
                        <RefreshCw className="w-3 h-3" /> Renew
                      </button>
                      <button onClick={() => handleCheckout(a.agreement_id)} className="inline-flex items-center gap-1 px-2 py-1 rounded border border-red-200 bg-red-50 hover:bg-red-100 text-red-700 text-[11px] font-medium cursor-pointer">
                        <LogOut className="w-3 h-3" /> Checkout
                      </button>
                    </div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="px-4 py-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
        <span className="tabular-nums">Page <strong>{page}</strong> of <strong>{totalPages}</strong> · {totalItems.toLocaleString()} agreements</span>
        <div className="flex gap-1.5">
          <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-slate-200 bg-white disabled:opacity-40 cursor-pointer"><ChevronLeft className="w-3.5 h-3.5" /> Prev</button>
          <button disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)} className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-slate-200 bg-white disabled:opacity-40 cursor-pointer">Next <ChevronRight className="w-3.5 h-3.5" /></button>
        </div>
      </div>
    </div>
  );
};
