import React, { useEffect, useState } from "react";
import { Download, Plus, X } from "lucide-react";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid } from "recharts";
import { apiRequest, downloadCsv, formatAed } from "../api";
import type { BuildingMetric, ExpenseRow } from "../types";

interface Props {
  buildings: BuildingMetric[];
  openCreateTrigger: number;
  onMutated: (msg: string) => void;
}

export const ExpensesView: React.FC<Props> = ({ buildings, openCreateTrigger, onMutated }) => {
  const [bldFilter, setBldFilter] = useState("");
  const [expenses, setExpenses] = useState<ExpenseRow[]>([]);
  const [byCategory, setByCategory] = useState<Array<{ category: string; entries_count: number; total_aed: number }>>([]);
  const [modalOpen, setModalOpen] = useState(false);

  const [exBld, setExBld] = useState("");
  const [exCat, setExCat] = useState("Utilities");
  const [exDesc, setExDesc] = useState("");
  const [exAmt, setExAmt] = useState(5000);
  const [exDate, setExDate] = useState("2026-12-17");

  const load = async () => {
    const [expRes, ageRes] = await Promise.all([
      apiRequest<{ expenses: ExpenseRow[] }>(`/api/finance/expenses${bldFilter ? `?building_id=${bldFilter}` : ""}`),
      apiRequest<{ expenses_by_category: Array<{ category: string; entries_count: number; total_aed: number }> }>("/api/finance/aging"),
    ]);
    setExpenses(expRes.expenses);
    setByCategory(ageRes.expenses_by_category);
    if (!exBld && buildings.length > 0) setExBld(buildings[0].building_id);
  };

  useEffect(() => {
    load();
  }, [bldFilter, buildings.length]);

  useEffect(() => {
    if (openCreateTrigger > 0) setModalOpen(true);
  }, [openCreateTrigger]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/api/finance/expenses", {
      method: "POST",
      body: JSON.stringify({
        building_id: exBld || buildings[0]?.building_id,
        category: exCat,
        description: exDesc,
        amount_aed: Number(exAmt),
        expense_date: exDate,
      }),
    });
    setModalOpen(false);
    setExDesc("");
    await load();
    onMutated(`Logged ${exCat} operating expense (${formatAed(exAmt)}).`);
  };

  return (
    <div className="space-y-6">
      {/* Category Chart */}
      <div className="bg-white border border-slate-200 rounded-xl p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Operating Expenses by Category</h3>
            <p className="text-xs text-slate-500">Utilities, Maintenance, Security, Cleaning, and Staffing across permitted towers</p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => downloadCsv(`/api/finance/export/expenses.csv${bldFilter ? `?building_id=${bldFilter}` : ""}`, "waha-expenses-report.csv")}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700 cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" /> Export CSV
            </button>
            <button
              onClick={() => setModalOpen(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#0F4C5C] hover:bg-[#0b3b47] text-white text-xs font-medium cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" /> Log Expense
            </button>
          </div>
        </div>
        <div className="h-52">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={byCategory}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
              <XAxis dataKey="category" tick={{ fontSize: 12, fill: "#475569" }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fontSize: 11, fill: "#64748B" }} axisLine={false} tickLine={false} tickFormatter={(v) => `${Math.round(v / 1000)}K`} />
              <Tooltip formatter={(v: number) => [formatAed(v), "Total Spend"]} contentStyle={{ borderRadius: 8, border: "1px solid #E2E8F0", fontSize: 12 }} />
              <Bar dataKey="total_aed" fill="#0F172A" radius={[6, 6, 0, 0]} barSize={46} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Expense Register */}
      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <div className="p-4 border-b border-slate-200 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-900">Building Expense Register</h3>
          <select value={bldFilter} onChange={(e) => setBldFilter(e.target.value)} className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white">
            <option value="">All Permitted Towers</option>
            {buildings.map((b) => <option key={b.building_id} value={b.building_id}>{b.building_id} · {b.name}</option>)}
          </select>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                <th className="py-2.5 px-4">ID</th>
                <th className="py-2.5 px-4">Building</th>
                <th className="py-2.5 px-4">Category</th>
                <th className="py-2.5 px-4">Description</th>
                <th className="py-2.5 px-4">Date</th>
                <th className="py-2.5 px-4">Recorded By</th>
                <th className="py-2.5 px-4 text-right">Amount</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {expenses.map((e) => (
                <tr key={e.expense_id} className="hover:bg-slate-50">
                  <td className="py-2.5 px-4 font-mono text-slate-500">{e.expense_id}</td>
                  <td className="py-2.5 px-4 font-medium text-slate-900">{e.building_name}</td>
                  <td className="py-2.5 px-4"><span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-medium">{e.category}</span></td>
                  <td className="py-2.5 px-4 text-slate-700">{e.description}</td>
                  <td className="py-2.5 px-4 tabular-nums text-slate-500">{e.expense_date}</td>
                  <td className="py-2.5 px-4 text-slate-600">{e.recorded_by_name}</td>
                  <td className="py-2.5 px-4 text-right tabular-nums font-semibold text-slate-900">{formatAed(e.amount_aed)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="w-full max-w-md bg-white border border-slate-200 rounded-xl shadow-xl p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900">Log Building Operating Expense</h3>
              <button onClick={() => setModalOpen(false)} className="text-slate-400 hover:text-slate-700 cursor-pointer"><X className="w-4 h-4" /></button>
            </div>
            <form onSubmit={handleCreate} className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Building</label>
                <select value={exBld} onChange={(e) => setExBld(e.target.value)} className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white">
                  {buildings.map((b) => <option key={b.building_id} value={b.building_id}>{b.building_id} · {b.name}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Category</label>
                <select value={exCat} onChange={(e) => setExCat(e.target.value)} className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white">
                  <option>Utilities</option>
                  <option>Maintenance</option>
                  <option>Cleaning</option>
                  <option>Security</option>
                  <option>Staffing</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Description</label>
                <input value={exDesc} onChange={(e) => setExDesc(e.target.value)} placeholder="e.g. Booster pump preventive service" required className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg" />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Amount (AED)</label>
                  <input type="number" min={1} step="0.01" value={exAmt} onChange={(e) => setExAmt(Number(e.target.value))} required className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg tabular-nums" />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Date</label>
                  <input type="date" value={exDate} onChange={(e) => setExDate(e.target.value)} required className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg" />
                </div>
              </div>
              <button type="submit" className="w-full py-2.5 rounded-lg bg-[#0F4C5C] hover:bg-[#0b3b47] text-white text-sm font-medium cursor-pointer">
                Save Expense Entry
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
