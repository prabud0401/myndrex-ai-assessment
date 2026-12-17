import React, { useMemo, useState } from "react";
import {
  Building2,
  Percent,
  Wallet,
  AlertTriangle,
  TrendingUp,
  Wrench,
  ArrowUpDown,
  ChevronRight,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
  Cell,
} from "recharts";
import { formatAed, formatCompactAed } from "../api";
import type { BuildingMetric, DashboardPayload } from "../types";

interface Props {
  data: DashboardPayload;
  onDrillBuilding: (buildingId: string) => void;
}

type SortKey = "building_id" | "occupancy_pct" | "actual_collections_aed" | "overdue_amount_aed" | "operating_profit_aed";

export const DashboardView: React.FC<Props> = ({ data, onDrillBuilding }) => {
  const { kpis, buildings } = data;
  const [sortKey, setSortKey] = useState<SortKey>("building_id");
  const [sortAsc, setSortAsc] = useState(true);

  const sortedBuildings = useMemo(() => {
    const arr = [...buildings];
    arr.sort((a, b) => {
      const va = a[sortKey];
      const vb = b[sortKey];
      if (typeof va === "string" && typeof vb === "string") {
        return sortAsc ? va.localeCompare(vb) : vb.localeCompare(va);
      }
      return sortAsc ? Number(va) - Number(vb) : Number(vb) - Number(va);
    });
    return arr;
  }, [buildings, sortKey, sortAsc]);

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) setSortAsc(!sortAsc);
    else {
      setSortKey(key);
      setSortAsc(key === "building_id");
    }
  };

  const chartData = buildings.map((b) => ({
    code: b.building_id,
    name: b.name.replace("Al Waha ", ""),
    Collections: Math.round(b.actual_collections_aed / 1000),
    Expenses: Math.round(b.expenses_aed / 1000),
    Occupancy: b.occupancy_pct,
  }));

  return (
    <div className="space-y-6">
      {/* KPI Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Portfolio Scale</span>
            <Building2 className="w-4 h-4 text-slate-400" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-slate-900 tabular-nums">
            {kpis.total_rooms.toLocaleString()} <span className="text-sm font-normal text-slate-500">units</span>
          </div>
          <div className="mt-1 text-xs text-slate-500 tabular-nums">
            {kpis.total_buildings} towers · {kpis.occupied_rooms.toLocaleString()} occupied · {kpis.vacant_rooms.toLocaleString()} vacant
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Portfolio Occupancy</span>
            <Percent className="w-4 h-4 text-[#0F4C5C]" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-slate-900 tabular-nums">
            {kpis.portfolio_occupancy_pct}%
          </div>
          <div className="mt-2 h-1.5 w-full bg-slate-100 rounded-full overflow-hidden">
            <div className="h-full bg-[#0F4C5C] rounded-full" style={{ width: `${kpis.portfolio_occupancy_pct}%` }} />
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Actual Collections</span>
            <Wallet className="w-4 h-4 text-emerald-600" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-slate-900 tabular-nums">
            {formatCompactAed(kpis.actual_collections_aed)}
          </div>
          <div className="mt-1 text-xs text-slate-500 tabular-nums">
            {kpis.collection_rate_pct}% of {formatCompactAed(kpis.expected_monthly_rent_aed)} expected
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Estimated Operating Profit</span>
            <TrendingUp className="w-4 h-4 text-[#0F4C5C]" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-slate-900 tabular-nums">
            {formatCompactAed(kpis.estimated_operating_profit_aed)}
          </div>
          <div className="mt-1 text-xs text-slate-500 tabular-nums">
            Expenses: {formatCompactAed(kpis.monthly_expenses_aed)} · Overdue:{" "}
            <span className="text-red-700 font-medium">{formatCompactAed(kpis.overdue_amount_aed)}</span>
          </div>
        </div>
      </div>

      {/* Secondary KPI Bar */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white border border-slate-200 rounded-xl px-5 py-3.5 flex items-center justify-between">
          <div>
            <div className="text-xs text-slate-500">Outstanding Receivables</div>
            <div className="text-lg font-semibold text-slate-900 tabular-nums">{formatAed(kpis.outstanding_payments_aed)}</div>
          </div>
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-red-50 text-red-700 text-xs font-semibold tabular-nums">
            <AlertTriangle className="w-3.5 h-3.5" /> {kpis.overdue_invoices_count} overdue
          </span>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl px-5 py-3.5 flex items-center justify-between">
          <div>
            <div className="text-xs text-slate-500">Monthly Operating Expenses</div>
            <div className="text-lg font-semibold text-slate-900 tabular-nums">{formatAed(kpis.monthly_expenses_aed)}</div>
          </div>
          <span className="text-xs text-slate-500 tabular-nums">
            {kpis.actual_collections_aed > 0
              ? `${((kpis.monthly_expenses_aed / kpis.actual_collections_aed) * 100).toFixed(1)}% OpEx ratio`
              : "—"}
          </span>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl px-5 py-3.5 flex items-center justify-between">
          <div>
            <div className="text-xs text-slate-500">Open Maintenance Work Orders</div>
            <div className="text-lg font-semibold text-slate-900 tabular-nums">{kpis.open_maintenance_tickets}</div>
          </div>
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-amber-50 text-amber-800 text-xs font-semibold tabular-nums">
            <Wrench className="w-3.5 h-3.5" /> {kpis.maintenance_rooms} units held
          </span>
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        <div className="xl:col-span-7 bg-white border border-slate-200 rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">Collections vs. Operating Expenses by Tower</h3>
              <p className="text-xs text-slate-500">Monthly financial performance in AED thousands (K)</p>
            </div>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 6, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#64748B" }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 11, fill: "#64748B" }} axisLine={false} tickLine={false} unit="K" />
                <Tooltip
                  formatter={(v: number) => [`AED ${v.toLocaleString()}K`, undefined]}
                  contentStyle={{ borderRadius: 8, border: "1px solid #E2E8F0", fontSize: 12 }}
                />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="Collections" fill="#0F4C5C" radius={[4, 4, 0, 0]} />
                <Bar dataKey="Expenses" fill="#94A3B8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="xl:col-span-5 bg-white border border-slate-200 rounded-xl p-5">
          <div className="mb-4">
            <h3 className="text-sm font-semibold text-slate-900">Occupancy Rate by Building</h3>
            <p className="text-xs text-slate-500">Towers below 75% threshold highlighted for leasing action</p>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} layout="vertical" margin={{ top: 0, right: 18, left: 10, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" horizontal={false} />
                <XAxis type="number" domain={[0, 100]} unit="%" tick={{ fontSize: 11, fill: "#64748B" }} axisLine={false} tickLine={false} />
                <YAxis type="category" dataKey="name" width={78} tick={{ fontSize: 11, fill: "#334155" }} axisLine={false} tickLine={false} />
                <Tooltip
                  formatter={(v: number) => [`${v}%`, "Occupancy"]}
                  contentStyle={{ borderRadius: 8, border: "1px solid #E2E8F0", fontSize: 12 }}
                />
                <Bar dataKey="Occupancy" radius={[0, 4, 4, 0]} barSize={16}>
                  {chartData.map((entry) => (
                    <Cell
                      key={entry.code}
                      fill={entry.Occupancy < 75 ? "#DC2626" : entry.Occupancy < 83 ? "#D97706" : "#0F4C5C"}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Building Profitability Comparison Table */}
      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Building Performance &amp; Profitability</h3>
            <p className="text-xs text-slate-500">Select any tower to drill directly into unit inventory and resident records</p>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                <th className="py-3 px-4">
                  <button onClick={() => toggleSort("building_id")} className="inline-flex items-center gap-1 cursor-pointer">
                    Building <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="py-3 px-4">Property Manager</th>
                <th className="py-3 px-4">Units</th>
                <th className="py-3 px-4">
                  <button onClick={() => toggleSort("occupancy_pct")} className="inline-flex items-center gap-1 cursor-pointer">
                    Occupancy <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="py-3 px-4 text-right">
                  <button onClick={() => toggleSort("actual_collections_aed")} className="inline-flex items-center gap-1 cursor-pointer">
                    Collections <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="py-3 px-4 text-right">
                  <button onClick={() => toggleSort("overdue_amount_aed")} className="inline-flex items-center gap-1 cursor-pointer">
                    Overdue <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="py-3 px-4 text-right">Expenses</th>
                <th className="py-3 px-4 text-right">
                  <button onClick={() => toggleSort("operating_profit_aed")} className="inline-flex items-center gap-1 cursor-pointer">
                    Est. Profit <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="py-3 px-4">Health</th>
                <th className="py-3 px-4" />
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              {sortedBuildings.map((b: BuildingMetric) => (
                <tr
                  key={b.building_id}
                  onClick={() => onDrillBuilding(b.building_id)}
                  className="hover:bg-slate-50 transition-colors cursor-pointer"
                >
                  <td className="py-3 px-4">
                    <div className="font-semibold text-slate-900">
                      <span className="font-mono text-slate-400 mr-1.5">{b.building_id}</span>
                      {b.name}
                    </div>
                    <div className="text-[11px] text-slate-500">{b.district}</div>
                  </td>
                  <td className="py-3 px-4 text-slate-700">{b.manager_name}</td>
                  <td className="py-3 px-4 tabular-nums text-slate-700">
                    {b.occupied_rooms} / {b.total_rooms}
                  </td>
                  <td className="py-3 px-4 tabular-nums">
                    <div className="flex items-center gap-2">
                      <div className="w-16 h-1.5 bg-slate-100 rounded-full overflow-hidden">
                        <div
                          className={`h-full rounded-full ${
                            b.occupancy_pct < 75 ? "bg-red-600" : b.occupancy_pct < 83 ? "bg-amber-500" : "bg-[#0F4C5C]"
                          }`}
                          style={{ width: `${b.occupancy_pct}%` }}
                        />
                      </div>
                      <span className="font-semibold text-slate-900">{b.occupancy_pct}%</span>
                    </div>
                  </td>
                  <td className="py-3 px-4 text-right tabular-nums font-medium text-slate-900">
                    {formatAed(b.actual_collections_aed)}
                  </td>
                  <td className="py-3 px-4 text-right tabular-nums">
                    <span className={b.overdue_amount_aed > 180000 ? "text-red-700 font-semibold" : "text-slate-700"}>
                      {formatAed(b.overdue_amount_aed)}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-right tabular-nums text-slate-600">{formatAed(b.expenses_aed)}</td>
                  <td className="py-3 px-4 text-right tabular-nums font-semibold text-slate-900">
                    {formatAed(b.operating_profit_aed)}
                  </td>
                  <td className="py-3 px-4">
                    <span
                      className={`inline-flex px-2 py-0.5 rounded-full text-[11px] font-medium border ${
                        b.performance_flag === "Healthy"
                          ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                          : b.performance_flag === "Watch"
                          ? "bg-amber-50 text-amber-800 border-amber-200"
                          : "bg-red-50 text-red-700 border-red-200"
                      }`}
                    >
                      {b.performance_flag}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-right">
                    <ChevronRight className="w-4 h-4 text-slate-400 inline" />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
