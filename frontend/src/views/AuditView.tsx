import React, { useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { apiRequest } from "../api";
import type { AuditLogRow, BuildingMetric } from "../types";

interface Props {
  buildings: BuildingMetric[];
}

export const AuditView: React.FC<Props> = ({ buildings }) => {
  const [bldFilter, setBldFilter] = useState("");
  const [logs, setLogs] = useState<AuditLogRow[]>([]);

  useEffect(() => {
    apiRequest<{ logs: AuditLogRow[] }>(`/api/audit${bldFilter ? `?building_id=${bldFilter}` : ""}`)
      .then((res) => setLogs(res.logs))
      .catch(() => {});
  }, [bldFilter]);

  return (
    <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
      <div className="p-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <ShieldCheck className="w-4 h-4 text-[#0F4C5C]" />
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Operational &amp; Financial Audit Trail</h3>
            <p className="text-xs text-slate-500">Immutable record of lease assignments, payments, expenses, maintenance completions, and manager reassignments</p>
          </div>
        </div>
        <select value={bldFilter} onChange={(e) => setBldFilter(e.target.value)} className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white">
          <option value="">All Permitted Towers</option>
          {buildings.map((b) => <option key={b.building_id} value={b.building_id}>{b.building_id} · {b.name}</option>)}
        </select>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse text-xs">
          <thead>
            <tr className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              <th className="py-2.5 px-4">Timestamp (UTC)</th>
              <th className="py-2.5 px-4">Actor</th>
              <th className="py-2.5 px-4">Action</th>
              <th className="py-2.5 px-4">Building / Entity</th>
              <th className="py-2.5 px-4">Summary</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {logs.map((l) => (
              <tr key={l.log_id} className="hover:bg-slate-50">
                <td className="py-2.5 px-4 font-mono text-[11px] text-slate-500 whitespace-nowrap">{l.created_at}</td>
                <td className="py-2.5 px-4">
                  <div className="font-medium text-slate-900">{l.actor_name}</div>
                  <div className="text-[11px] text-slate-400">{l.actor_role}</div>
                </td>
                <td className="py-2.5 px-4">
                  <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-800 font-mono text-[11px] font-medium">
                    {l.action}
                  </span>
                </td>
                <td className="py-2.5 px-4 font-mono text-[11px] text-slate-600">
                  {l.building_id || "PORTFOLIO"} · {l.entity_id}
                </td>
                <td className="py-2.5 px-4 text-slate-700">{l.summary}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
