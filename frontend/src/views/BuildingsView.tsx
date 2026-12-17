import React, { useEffect, useState } from "react";
import { LayoutGrid, Table as TableIcon, Search, ChevronLeft, ChevronRight, UserCog } from "lucide-react";
import { apiRequest, formatAed } from "../api";
import type { BuildingMetric, RoomRow, UserProfile } from "../types";

interface Props {
  user: UserProfile;
  initialBuildingId: string | null;
  onOpenRoom: (roomId: string) => void;
  onMutated: (msg: string) => void;
}

interface ManagerOption {
  user_id: string;
  full_name: string;
  email: string;
}

interface FloorSummary {
  floor_number: number;
  total: number;
  occupied: number;
  available: number;
  maintenance: number;
}

export const BuildingsView: React.FC<Props> = ({ user, initialBuildingId, onOpenRoom, onMutated }) => {
  const [buildings, setBuildings] = useState<BuildingMetric[]>([]);
  const [managers, setManagers] = useState<ManagerOption[]>([]);
  const [selectedBld, setSelectedBld] = useState<string | null>(initialBuildingId);
  const [floors, setFloors] = useState<FloorSummary[]>([]);
  const [selectedFloor, setSelectedFloor] = useState<number | null>(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [search, setSearch] = useState("");
  const [viewMode, setViewMode] = useState<"grid" | "table">("grid");
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalItems, setTotalItems] = useState(0);
  const [rooms, setRooms] = useState<RoomRow[]>([]);

  const loadBuildings = async () => {
    const res = await apiRequest<{ buildings: BuildingMetric[]; managers: ManagerOption[] }>("/api/buildings");
    setBuildings(res.buildings);
    setManagers(res.managers);
    if (!selectedBld && res.buildings.length > 0) {
      setSelectedBld(res.buildings[0].building_id);
    }
  };

  useEffect(() => {
    loadBuildings();
  }, []);

  useEffect(() => {
    if (initialBuildingId) setSelectedBld(initialBuildingId);
  }, [initialBuildingId]);

  useEffect(() => {
    if (!selectedBld) return;
    apiRequest<{ building: BuildingMetric; floors: FloorSummary[] }>(`/api/buildings/${encodeURIComponent(selectedBld)}`)
      .then((res) => setFloors(res.floors))
      .catch(() => {});
  }, [selectedBld]);

  const loadRooms = async () => {
    if (!selectedBld) return;
    const params = new URLSearchParams({
      page: String(page),
      page_size: viewMode === "grid" ? "60" : "25",
    });
    if (selectedFloor !== null) params.set("floor", String(selectedFloor));
    if (statusFilter) params.set("status", statusFilter);
    if (typeFilter) params.set("room_type", typeFilter);
    if (search.trim()) params.set("search", search.trim());

    const res = await apiRequest<{
      rooms: RoomRow[];
      total_pages: number;
      total_items: number;
    }>(`/api/buildings/${encodeURIComponent(selectedBld)}/rooms?${params}`);
    setRooms(res.rooms);
    setTotalPages(res.total_pages);
    setTotalItems(res.total_items);
  };

  useEffect(() => {
    loadRooms();
  }, [selectedBld, selectedFloor, statusFilter, typeFilter, viewMode, page]);

  const handleReassign = async (buildingId: string, managerId: string) => {
    const res = await apiRequest<{ building_name: string; new_manager: { full_name: string } }>(
      `/api/buildings/${encodeURIComponent(buildingId)}/manager`,
      { method: "PATCH", body: JSON.stringify({ manager_id: managerId }) }
    );
    await loadBuildings();
    onMutated(`Reassigned ${res.building_name} to ${res.new_manager.full_name}.`);
  };

  const activeBldObj = buildings.find((b) => b.building_id === selectedBld);

  const tileColor = (st: RoomRow["status"]) => {
    if (st === "Available") return "border-emerald-300 bg-emerald-50/80 hover:bg-emerald-100 text-emerald-900";
    if (st === "Occupied") return "border-slate-200 bg-white hover:border-[#0F4C5C] text-slate-900";
    if (st === "Under maintenance") return "border-red-300 bg-red-50/80 hover:bg-red-100 text-red-900";
    return "border-amber-300 bg-amber-50/80 hover:bg-amber-100 text-amber-900";
  };

  return (
    <div className="space-y-6">
      {/* 9 Building Selector Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {buildings.map((b) => {
          const active = b.building_id === selectedBld;
          return (
            <div
              key={b.building_id}
              onClick={() => {
                setSelectedBld(b.building_id);
                setPage(1);
              }}
              className={`rounded-xl p-4 border transition-all cursor-pointer ${
                active
                  ? "bg-white border-[#0F4C5C] ring-2 ring-[#0F4C5C]/15"
                  : "bg-white border-slate-200 hover:border-slate-300"
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-xs font-mono text-slate-400">{b.building_id}</div>
                  <div className="text-sm font-semibold text-slate-900">{b.name}</div>
                  <div className="text-xs text-slate-500">{b.district}</div>
                </div>
                <span
                  className={`text-xs font-semibold tabular-nums px-2 py-0.5 rounded-full border ${
                    b.occupancy_pct < 75
                      ? "bg-red-50 text-red-700 border-red-200"
                      : "bg-emerald-50 text-emerald-700 border-emerald-200"
                  }`}
                >
                  {b.occupancy_pct}%
                </span>
              </div>

              <div className="mt-3 grid grid-cols-3 gap-2 text-xs tabular-nums border-t border-slate-100 pt-2.5">
                <div>
                  <div className="text-[11px] text-slate-400">Units</div>
                  <div className="font-semibold text-slate-900">{b.total_rooms}</div>
                </div>
                <div>
                  <div className="text-[11px] text-slate-400">Available</div>
                  <div className="font-semibold text-emerald-700">{b.vacant_rooms}</div>
                </div>
                <div>
                  <div className="text-[11px] text-slate-400">Overdue</div>
                  <div className="font-semibold text-red-700">{b.overdue_invoices_count}</div>
                </div>
              </div>

              <div className="mt-3 pt-2.5 border-t border-slate-100 flex items-center justify-between gap-2" onClick={(e) => e.stopPropagation()}>
                {user.role === "Owner" ? (
                  <div className="flex items-center gap-1.5 w-full">
                    <UserCog className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                    <select
                      value={b.manager_id}
                      onChange={(e) => handleReassign(b.building_id, e.target.value)}
                      className="flex-1 text-xs bg-slate-50 border border-slate-200 rounded-md px-2 py-1 text-slate-700 focus:outline-none focus:border-[#0F4C5C]"
                    >
                      {managers.map((m) => (
                        <option key={m.user_id} value={m.user_id}>
                          {m.full_name}
                        </option>
                      ))}
                    </select>
                  </div>
                ) : (
                  <div className="text-xs text-slate-500">Manager: <span className="font-medium text-slate-700">{b.manager_name}</span></div>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Room Explorer Workspace */}
      {activeBldObj && (
        <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                {activeBldObj.name} ({activeBldObj.building_id}) — Unit Explorer
              </h3>
              <p className="text-xs text-slate-500 tabular-nums">
                {activeBldObj.total_rooms} total units · {activeBldObj.occupied_rooms} occupied ·{" "}
                {activeBldObj.vacant_rooms} available · {activeBldObj.maintenance_rooms} under maintenance
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <div className="inline-flex rounded-lg border border-slate-200 p-0.5 bg-slate-50">
                <button
                  onClick={() => {
                    setViewMode("grid");
                    if (selectedFloor === null) setSelectedFloor(1);
                    setPage(1);
                  }}
                  className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium cursor-pointer ${
                    viewMode === "grid" ? "bg-white text-slate-900 shadow-xs" : "text-slate-500"
                  }`}
                >
                  <LayoutGrid className="w-3.5 h-3.5" /> Floor Grid
                </button>
                <button
                  onClick={() => {
                    setViewMode("table");
                    setPage(1);
                  }}
                  className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium cursor-pointer ${
                    viewMode === "table" ? "bg-white text-slate-900 shadow-xs" : "text-slate-500"
                  }`}
                >
                  <TableIcon className="w-3.5 h-3.5" /> Data Table
                </button>
              </div>

              <select
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setPage(1);
                }}
                className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white"
              >
                <option value="">All Statuses</option>
                <option value="Available">Available</option>
                <option value="Occupied">Occupied</option>
                <option value="Reserved">Reserved</option>
                <option value="Under maintenance">Under maintenance</option>
              </select>

              <select
                value={typeFilter}
                onChange={(e) => {
                  setTypeFilter(e.target.value);
                  setPage(1);
                }}
                className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white"
              >
                <option value="">All Types</option>
                <option value="Studio">Studio</option>
                <option value="1BR">1BR</option>
                <option value="2BR">2BR</option>
              </select>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  setPage(1);
                  loadRooms();
                }}
                className="flex items-center border border-slate-200 rounded-lg overflow-hidden bg-white"
              >
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Room # or resident..."
                  className="px-2.5 py-1.5 text-xs w-36 focus:outline-none"
                />
                <button type="submit" className="px-2.5 py-1.5 bg-slate-50 hover:bg-slate-100 text-slate-600 cursor-pointer">
                  <Search className="w-3.5 h-3.5" />
                </button>
              </form>
            </div>
          </div>

          {/* Floor Selector Pills */}
          <div className="flex flex-wrap gap-1.5 pb-2 border-b border-slate-100">
            <button
              onClick={() => {
                setSelectedFloor(null);
                setPage(1);
              }}
              className={`px-2.5 py-1 rounded-md text-xs font-medium cursor-pointer ${
                selectedFloor === null ? "bg-[#0F172A] text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              }`}
            >
              All Floors
            </button>
            {floors.map((f) => (
              <button
                key={f.floor_number}
                onClick={() => {
                  setSelectedFloor(f.floor_number);
                  setPage(1);
                }}
                className={`px-2.5 py-1 rounded-md text-xs font-medium tabular-nums cursor-pointer ${
                  selectedFloor === f.floor_number
                    ? "bg-[#0F4C5C] text-white"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                }`}
              >
                F{f.floor_number} <span className="opacity-70">({f.available})</span>
              </button>
            ))}
          </div>

          {/* Floor Unit Grid vs Paginated Data Table */}
          {viewMode === "grid" ? (
            <>
              <div className="flex items-center gap-4 text-[11px] text-slate-500">
                <span className="inline-flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-xs bg-emerald-400" /> Available</span>
                <span className="inline-flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-xs bg-slate-300" /> Occupied</span>
                <span className="inline-flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-xs bg-amber-400" /> Reserved</span>
                <span className="inline-flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-xs bg-red-400" /> Under maintenance</span>
                <span className="ml-auto text-slate-400">Click any unit tile to open full dossier &amp; actions</span>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-6 lg:grid-cols-8 gap-2">
                {rooms.map((r) => (
                  <button
                    key={r.room_id}
                    onClick={() => onOpenRoom(r.room_id)}
                    className={`p-2.5 rounded-lg border text-left transition-all cursor-pointer ${tileColor(r.status)}`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold tabular-nums">{r.room_number}</span>
                      <span className="text-[10px] opacity-75">{r.room_type}</span>
                    </div>
                    <div className="mt-1 text-[11px] tabular-nums font-medium">{formatAed(r.monthly_rent_aed)}</div>
                    <div className="mt-0.5 text-[10px] truncate opacity-75">
                      {r.tenant_name || r.status}
                    </div>
                  </button>
                ))}
              </div>
            </>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    <th className="py-2.5 px-3">Unit</th>
                    <th className="py-2.5 px-3">Floor</th>
                    <th className="py-2.5 px-3">Type</th>
                    <th className="py-2.5 px-3 text-right">Monthly Rent</th>
                    <th className="py-2.5 px-3">Status</th>
                    <th className="py-2.5 px-3">Resident</th>
                    <th className="py-2.5 px-3">Lease End</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {rooms.map((r) => (
                    <tr
                      key={r.room_id}
                      onClick={() => onOpenRoom(r.room_id)}
                      className="hover:bg-slate-50 cursor-pointer"
                    >
                      <td className="py-2.5 px-3 font-semibold tabular-nums text-slate-900">
                        {r.room_number} <span className="font-mono text-[11px] text-slate-400 ml-1">{r.room_id}</span>
                      </td>
                      <td className="py-2.5 px-3 tabular-nums">Floor {r.floor_number}</td>
                      <td className="py-2.5 px-3">{r.room_type}</td>
                      <td className="py-2.5 px-3 text-right tabular-nums font-medium">{formatAed(r.monthly_rent_aed)}</td>
                      <td className="py-2.5 px-3">
                        <span className={`px-2 py-0.5 rounded-full text-[11px] font-medium border ${tileColor(r.status)}`}>
                          {r.status}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 text-slate-700">{r.tenant_name || "—"}</td>
                      <td className="py-2.5 px-3 tabular-nums text-slate-500">{r.lease_end_date || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Pagination */}
          <div className="pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
            <span className="tabular-nums">
              Page <strong>{page}</strong> of <strong>{totalPages}</strong> · {totalItems.toLocaleString()} matching units
            </span>
            <div className="flex items-center gap-1.5">
              <button
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-slate-200 bg-white disabled:opacity-40 cursor-pointer"
              >
                <ChevronLeft className="w-3.5 h-3.5" /> Prev
              </button>
              <button
                disabled={page >= totalPages}
                onClick={() => setPage((p) => p + 1)}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-slate-200 bg-white disabled:opacity-40 cursor-pointer"
              >
                Next <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
