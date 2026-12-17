import React, { useEffect, useState } from "react";
import { apiRequest, formatAed } from "../api";
import type { BuildingMetric } from "../types";

interface AlertsData {
  overdue_payments: Array<{ invoice_id: string; building_name: string; room_number: string; tenant_name: string; due_date: string; balance_aed: number }>;
  expiring_agreements: Array<{ agreement_id: string; building_name: string; room_number: string; tenant_name: string; end_date: string; monthly_rent_aed: number }>;
  vacant_rooms_by_building: Array<{ building_id: string; building_name: string; manager_name: string; total_rooms: number; vacant_rooms: number; occupancy_pct: number }>;
  unresolved_maintenance: Array<{ ticket_id: string; building_name: string; room_number: string; title: string; priority: string; status: string }>;
  underperforming_buildings: BuildingMetric[];
  significant_expenses: Array<{ expense_id: string; building_name: string; category: string; description: string; amount_aed: number; expense_date: string }>;
}

interface Props {
  onDrillBuilding: (buildingId: string) => void;
}

export const AlertsView: React.FC<Props> = ({ onDrillBuilding }) => {
  const [data, setData] = useState<AlertsData | null>(null);

  useEffect(() => {
    apiRequest<AlertsData>("/api/reports/alerts").then(setData).catch(() => {});
  }, []);

  if (!data) return <div className="text-sm text-slate-400">Loading operational alerts...</div>;

  return (
    <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
      <div className="bg-white border border-slate-200 rounded-xl p-5">
        <h3 className="text-sm font-semibold text-slate-900 mb-3">Overdue Rent Payments ({data.overdue_payments.length} shown)</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead><tr className="border-b border-slate-200 text-[11px] text-slate-500 uppercase"><th className="py-2">Tower / Unit</th><th className="py-2">Resident</th><th className="py-2">Due</th><th className="py-2 text-right">Balance</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {data.overdue_payments.slice(0, 8).map((i) => (
                <tr key={i.invoice_id}><td className="py-2 tabular-nums">{i.building_name} · {i.room_number}</td><td className="py-2">{i.tenant_name}</td><td className="py-2 tabular-nums text-slate-500">{i.due_date}</td><td className="py-2 text-right tabular-nums font-semibold text-red-700">{formatAed(i.balance_aed)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl p-5">
        <h3 className="text-sm font-semibold text-slate-900 mb-3">Agreements Expiring Next 30 Days ({data.expiring_agreements.length})</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead><tr className="border-b border-slate-200 text-[11px] text-slate-500 uppercase"><th className="py-2">Tower / Unit</th><th className="py-2">Resident</th><th className="py-2">End Date</th><th className="py-2 text-right">Monthly Rent</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {data.expiring_agreements.slice(0, 8).map((a) => (
                <tr key={a.agreement_id}><td className="py-2 tabular-nums">{a.building_name} · {a.room_number}</td><td className="py-2">{a.tenant_name}</td><td className="py-2 tabular-nums font-semibold text-amber-700">{a.end_date}</td><td className="py-2 text-right tabular-nums">{formatAed(a.monthly_rent_aed)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl p-5">
        <h3 className="text-sm font-semibold text-slate-900 mb-3">Underperforming Towers (&lt;75% Occupancy or High Overdue)</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead><tr className="border-b border-slate-200 text-[11px] text-slate-500 uppercase"><th className="py-2">Tower</th><th className="py-2">Manager</th><th className="py-2">Occupancy</th><th className="py-2 text-right">Overdue</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {data.underperforming_buildings.map((b) => (
                <tr key={b.building_id} onClick={() => onDrillBuilding(b.building_id)} className="hover:bg-slate-50 cursor-pointer">
                  <td className="py-2 font-semibold text-slate-900">{b.name}</td>
                  <td className="py-2 text-slate-600">{b.manager_name}</td>
                  <td className="py-2 tabular-nums font-semibold text-red-700">{b.occupancy_pct}%</td>
                  <td className="py-2 text-right tabular-nums font-semibold">{formatAed(b.overdue_amount_aed)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl p-5">
        <h3 className="text-sm font-semibold text-slate-900 mb-3">Unresolved Maintenance Requests ({data.unresolved_maintenance.length})</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead><tr className="border-b border-slate-200 text-[11px] text-slate-500 uppercase"><th className="py-2">Ticket</th><th className="py-2">Tower / Unit</th><th className="py-2">Issue</th><th className="py-2">Priority</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {data.unresolved_maintenance.slice(0, 8).map((m) => (
                <tr key={m.ticket_id}><td className="py-2 font-mono text-slate-500">{m.ticket_id}</td><td className="py-2 tabular-nums">{m.building_name} · {m.room_number}</td><td className="py-2 truncate max-w-[200px]">{m.title}</td><td className="py-2 font-semibold text-amber-700">{m.priority}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl p-5">
        <h3 className="text-sm font-semibold text-slate-900 mb-3">Vacant Units by Tower</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead><tr className="border-b border-slate-200 text-[11px] text-slate-500 uppercase"><th className="py-2">Tower</th><th className="py-2">Manager</th><th className="py-2 text-right">Vacant / Total</th><th className="py-2 text-right">Occupancy</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {data.vacant_rooms_by_building.map((v) => (
                <tr key={v.building_id} onClick={() => onDrillBuilding(v.building_id)} className="hover:bg-slate-50 cursor-pointer">
                  <td className="py-2 font-medium text-slate-900">{v.building_name}</td>
                  <td className="py-2 text-slate-600">{v.manager_name}</td>
                  <td className="py-2 text-right tabular-nums font-semibold">{v.vacant_rooms} / {v.total_rooms}</td>
                  <td className="py-2 text-right tabular-nums">{v.occupancy_pct}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl p-5">
        <h3 className="text-sm font-semibold text-slate-900 mb-3">Significant Operating Expenses (&ge; AED 25,000)</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead><tr className="border-b border-slate-200 text-[11px] text-slate-500 uppercase"><th className="py-2">Tower</th><th className="py-2">Category</th><th className="py-2">Date</th><th className="py-2 text-right">Amount</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {data.significant_expenses.slice(0, 8).map((e) => (
                <tr key={e.expense_id}><td className="py-2 font-medium text-slate-900">{e.building_name}</td><td className="py-2">{e.category}</td><td className="py-2 tabular-nums text-slate-500">{e.expense_date}</td><td className="py-2 text-right tabular-nums font-semibold">{formatAed(e.amount_aed)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
