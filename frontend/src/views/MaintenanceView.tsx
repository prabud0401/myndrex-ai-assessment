import React, { useEffect, useState } from "react";
import { Columns3, Table as TableIcon, Plus, CheckCircle2, X } from "lucide-react";
import { apiRequest, formatAed } from "../api";
import type { BuildingMetric, MaintenanceTicket } from "../types";

interface Props {
  buildings: BuildingMetric[];
  openCreateTrigger: number;
  onMutated: (msg: string) => void;
}

export const MaintenanceView: React.FC<Props> = ({ buildings, openCreateTrigger, onMutated }) => {
  const [bldFilter, setBldFilter] = useState("");
  const [viewMode, setViewMode] = useState<"kanban" | "table">("kanban");
  const [tickets, setTickets] = useState<MaintenanceTicket[]>([]);

  const [createOpen, setCreateOpen] = useState(false);
  const [cBld, setCBld] = useState("");
  const [cRoom, setCRoom] = useState("BLD-01-R0102");
  const [cTitle, setCTitle] = useState("Chiller AC compressor inspection");
  const [cTeam, setCTeam] = useState("CoolTech Facilities UAE");
  const [cPrio, setCPrio] = useState<"Low" | "Medium" | "High" | "Urgent">("High");
  const [cEst, setCEst] = useState(1450);
  const [cHold, setCHold] = useState(true);

  const [completeTarget, setCompleteTarget] = useState<MaintenanceTicket | null>(null);
  const [actualCost, setActualCost] = useState(0);

  const load = async () => {
    const res = await apiRequest<{ tickets: MaintenanceTicket[] }>(
      `/api/maintenance${bldFilter ? `?building_id=${bldFilter}` : ""}`
    );
    setTickets(res.tickets);
    if (!cBld && buildings.length > 0) {
      setCBld(buildings[0].building_id);
      setCRoom(`${buildings[0].building_id}-R0102`);
    }
  };

  useEffect(() => {
    load();
  }, [bldFilter, buildings.length]);

  useEffect(() => {
    if (openCreateTrigger > 0) setCreateOpen(true);
  }, [openCreateTrigger]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await apiRequest<{ ticket_id: string; room_status: string }>("/api/maintenance", {
      method: "POST",
      body: JSON.stringify({
        building_id: cBld,
        room_id: cRoom.trim(),
        title: cTitle,
        description: `Work order created for ${cRoom}.`,
        assigned_to: cTeam,
        priority: cPrio,
        estimated_cost_aed: Number(cEst),
        mark_room_unavailable: cHold,
      }),
    });
    setCreateOpen(false);
    await load();
    onMutated(`Created ${res.ticket_id}. Unit status: ${res.room_status}.`);
  };

  const handleComplete = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!completeTarget) return;
    const res = await apiRequest<{ expense_id: string | null; restored_room_status: string }>(
      `/api/maintenance/${encodeURIComponent(completeTarget.ticket_id)}`,
      { method: "PATCH", body: JSON.stringify({ status: "Completed", actual_cost_aed: Number(actualCost) }) }
    );
    setCompleteTarget(null);
    await load();
    onMutated(
      `Completed ${completeTarget.ticket_id}. Posted ${formatAed(actualCost)} to expenses (${res.expense_id || "—"}); unit restored to ${res.restored_room_status}.`
    );
  };

  const handleMoveInProgress = async (ticketId: string) => {
    await apiRequest(`/api/maintenance/${encodeURIComponent(ticketId)}`, {
      method: "PATCH",
      body: JSON.stringify({ status: "In Progress" }),
    });
    await load();
    onMutated(`Moved ${ticketId} to In Progress.`);
  };

  const prioCls = (p: MaintenanceTicket["priority"]) => {
    if (p === "Urgent") return "bg-red-50 text-red-700 border-red-200";
    if (p === "High") return "bg-amber-50 text-amber-800 border-amber-200";
    if (p === "Medium") return "bg-sky-50 text-sky-700 border-sky-200";
    return "bg-slate-100 text-slate-600 border-slate-200";
  };

  const columns: Array<MaintenanceTicket["status"]> = ["Open", "In Progress", "Completed"];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <div className="inline-flex rounded-lg border border-slate-200 p-0.5 bg-white">
            <button onClick={() => setViewMode("kanban")} className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium cursor-pointer ${viewMode === "kanban" ? "bg-[#0F172A] text-white" : "text-slate-600"}`}>
              <Columns3 className="w-3.5 h-3.5" /> Kanban Board
            </button>
            <button onClick={() => setViewMode("table")} className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium cursor-pointer ${viewMode === "table" ? "bg-[#0F172A] text-white" : "text-slate-600"}`}>
              <TableIcon className="w-3.5 h-3.5" /> Table View
            </button>
          </div>
          <select value={bldFilter} onChange={(e) => setBldFilter(e.target.value)} className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white">
            <option value="">All Permitted Towers</option>
            {buildings.map((b) => <option key={b.building_id} value={b.building_id}>{b.building_id} · {b.name}</option>)}
          </select>
        </div>
        <button onClick={() => setCreateOpen(true)} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#0F4C5C] hover:bg-[#0b3b47] text-white text-xs font-medium cursor-pointer">
          <Plus className="w-3.5 h-3.5" /> New Work Order
        </button>
      </div>

      {viewMode === "kanban" ? (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 items-start">
          {columns.map((col) => {
            const colTickets = tickets.filter((t) => t.status === col);
            return (
              <div key={col} className="bg-slate-100/70 border border-slate-200 rounded-xl p-3 space-y-2.5">
                <div className="flex items-center justify-between px-1">
                  <span className="text-xs font-semibold text-slate-800">{col}</span>
                  <span className="text-[11px] font-semibold tabular-nums px-2 py-0.5 rounded-full bg-white border border-slate-200 text-slate-600">
                    {colTickets.length}
                  </span>
                </div>
                <div className="space-y-2.5 max-h-[620px] overflow-y-auto pr-0.5">
                  {colTickets.map((t) => (
                    <div key={t.ticket_id} className="bg-white border border-slate-200 rounded-lg p-3.5 space-y-2 shadow-2xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[11px] text-slate-400">{t.ticket_id}</span>
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold border ${prioCls(t.priority)}`}>
                          {t.priority}
                        </span>
                      </div>
                      <div className="text-xs font-semibold text-slate-900">{t.title}</div>
                      <div className="text-[11px] text-slate-500 tabular-nums">
                        {t.building_name} · Unit {t.room_number} ({t.room_status})
                      </div>
                      <div className="flex items-center justify-between text-[11px] text-slate-500 pt-2 border-t border-slate-100 tabular-nums">
                        <span>{t.assigned_to}</span>
                        <span className="font-semibold text-slate-800">
                          {t.actual_cost_aed !== null ? formatAed(t.actual_cost_aed) : `Est. ${formatAed(t.estimated_cost_aed)}`}
                        </span>
                      </div>
                      {t.status !== "Completed" && (
                        <div className="flex gap-1.5 pt-1">
                          {t.status === "Open" && (
                            <button onClick={() => handleMoveInProgress(t.ticket_id)} className="flex-1 py-1 rounded border border-slate-200 bg-slate-50 hover:bg-slate-100 text-[11px] font-medium text-slate-700 cursor-pointer">
                              Start Work
                            </button>
                          )}
                          <button
                            onClick={() => {
                              setCompleteTarget(t);
                              setActualCost(t.estimated_cost_aed);
                            }}
                            className="flex-1 inline-flex items-center justify-center gap-1 py-1 rounded bg-emerald-700 hover:bg-emerald-800 text-white text-[11px] font-medium cursor-pointer"
                          >
                            <CheckCircle2 className="w-3 h-3" /> Complete
                          </button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <th className="py-2.5 px-4">Ticket</th>
                  <th className="py-2.5 px-4">Tower / Unit</th>
                  <th className="py-2.5 px-4">Issue</th>
                  <th className="py-2.5 px-4">Assigned Team</th>
                  <th className="py-2.5 px-4">Priority</th>
                  <th className="py-2.5 px-4 text-right">Est / Actual</th>
                  <th className="py-2.5 px-4">Status</th>
                  <th className="py-2.5 px-4 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {tickets.map((t) => (
                  <tr key={t.ticket_id} className="hover:bg-slate-50">
                    <td className="py-2.5 px-4 font-mono text-slate-500">{t.ticket_id}</td>
                    <td className="py-2.5 px-4 tabular-nums">{t.building_name} · Unit {t.room_number}</td>
                    <td className="py-2.5 px-4 font-medium text-slate-900">{t.title}</td>
                    <td className="py-2.5 px-4 text-slate-600">{t.assigned_to}</td>
                    <td className="py-2.5 px-4"><span className={`px-2 py-0.5 rounded-full text-[11px] font-medium border ${prioCls(t.priority)}`}>{t.priority}</span></td>
                    <td className="py-2.5 px-4 text-right tabular-nums">{formatAed(t.actual_cost_aed ?? t.estimated_cost_aed)}</td>
                    <td className="py-2.5 px-4">{t.status}</td>
                    <td className="py-2.5 px-4 text-right">
                      {t.status !== "Completed" ? (
                        <button onClick={() => { setCompleteTarget(t); setActualCost(t.estimated_cost_aed); }} className="px-2.5 py-1 rounded bg-emerald-700 hover:bg-emerald-800 text-white text-[11px] font-medium cursor-pointer">
                          Complete &amp; Post Cost
                        </button>
                      ) : "Closed"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Create Ticket Modal */}
      {createOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="w-full max-w-md bg-white border border-slate-200 rounded-xl shadow-xl p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900">Create Maintenance Work Order</h3>
              <button onClick={() => setCreateOpen(false)} className="text-slate-400 hover:text-slate-700 cursor-pointer"><X className="w-4 h-4" /></button>
            </div>
            <form onSubmit={handleCreate} className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Building</label>
                  <select value={cBld} onChange={(e) => { setCBld(e.target.value); setCRoom(`${e.target.value}-R0102`); }} className="w-full px-2.5 py-2 text-xs border border-slate-300 rounded-lg bg-white">
                    {buildings.map((b) => <option key={b.building_id} value={b.building_id}>{b.building_id} · {b.name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Unit ID</label>
                  <input value={cRoom} onChange={(e) => setCRoom(e.target.value)} required className="w-full px-2.5 py-2 text-xs font-mono border border-slate-300 rounded-lg" />
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Issue Title</label>
                <input value={cTitle} onChange={(e) => setCTitle(e.target.value)} required className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg" />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Assigned Team</label>
                  <input value={cTeam} onChange={(e) => setCTeam(e.target.value)} required className="w-full px-2.5 py-2 text-xs border border-slate-300 rounded-lg" />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Priority</label>
                  <select value={cPrio} onChange={(e) => setCPrio(e.target.value as "Low" | "Medium" | "High" | "Urgent")} className="w-full px-2.5 py-2 text-xs border border-slate-300 rounded-lg bg-white">
                    <option>Urgent</option><option>High</option><option>Medium</option><option>Low</option>
                  </select>
                </div>
              </div>
              <div className="flex items-center justify-between gap-3">
                <div className="w-36">
                  <label className="block text-xs font-medium text-slate-700 mb-1">Est. Cost (AED)</label>
                  <input type="number" value={cEst} onChange={(e) => setCEst(Number(e.target.value))} required className="w-full px-2.5 py-2 text-xs border border-slate-300 rounded-lg tabular-nums" />
                </div>
                <label className="flex items-center gap-2 text-xs text-slate-700 mt-4">
                  <input type="checkbox" checked={cHold} onChange={(e) => setCHold(e.target.checked)} />
                  Hold unit Under maintenance
                </label>
              </div>
              <button type="submit" className="w-full py-2.5 rounded-lg bg-[#0F4C5C] hover:bg-[#0b3b47] text-white text-sm font-medium cursor-pointer">
                Submit Work Order
              </button>
            </form>
          </div>
        </div>
      )}

      {/* Complete Ticket Modal */}
      {completeTarget && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="w-full max-w-md bg-white border border-slate-200 rounded-xl shadow-xl p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900">Complete Work Order · {completeTarget.ticket_id}</h3>
              <button onClick={() => setCompleteTarget(null)} className="text-slate-400 hover:text-slate-700 cursor-pointer"><X className="w-4 h-4" /></button>
            </div>
            <p className="text-xs text-slate-600">
              Completing <strong>{completeTarget.title}</strong> posts the actual cost into building operating expenses and restores unit availability.
            </p>
            <form onSubmit={handleComplete} className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Actual Cost (AED)</label>
                <input type="number" min={0} step="0.01" value={actualCost} onChange={(e) => setActualCost(Number(e.target.value))} required className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg tabular-nums" />
              </div>
              <button type="submit" className="w-full py-2.5 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white text-sm font-medium cursor-pointer">
                Mark Completed &amp; Post Expense
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
