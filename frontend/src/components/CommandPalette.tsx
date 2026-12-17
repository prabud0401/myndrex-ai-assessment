import React, { useEffect, useState } from "react";
import { Search, DoorOpen, Users, FileText, X } from "lucide-react";
import { apiRequest, formatAed } from "../api";

interface SearchResult {
  rooms: Array<{
    room_id: string;
    building_id: string;
    building_name: string;
    room_number: string;
    floor_number: number;
    room_type: string;
    status: string;
    monthly_rent_aed: number;
  }>;
  tenants: Array<{
    agreement_id: string;
    building_id: string;
    building_name: string;
    room_id: string;
    room_number: string;
    full_name: string;
    phone: string;
  }>;
  invoices: Array<{
    invoice_id: string;
    building_name: string;
    room_id: string;
    room_number: string;
    tenant_name: string;
    status: string;
    balance_aed: number;
  }>;
}

interface Props {
  open: boolean;
  onClose: () => void;
  onOpenRoom: (roomId: string) => void;
}

export const CommandPalette: React.FC<Props> = ({ open, onClose, onOpenRoom }) => {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResult | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!open) {
      setQuery("");
      setResults(null);
      return;
    }
  }, [open]);

  useEffect(() => {
    if (!open || query.trim().length < 2) {
      setResults(null);
      return;
    }
    const timer = setTimeout(async () => {
      setLoading(true);
      try {
        const res = await apiRequest<SearchResult>(`/api/search?q=${encodeURIComponent(query.trim())}`);
        setResults(res);
      } catch {
        setResults(null);
      } finally {
        setLoading(false);
      }
    }, 150);
    return () => clearTimeout(timer);
  }, [query, open]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-[1px] flex items-start justify-center pt-24 px-4">
      <div className="w-full max-w-xl bg-white border border-slate-200 rounded-xl shadow-2xl overflow-hidden">
        <div className="flex items-center gap-3 px-4 py-3 border-b border-slate-200">
          <Search className="w-4 h-4 text-slate-400" />
          <input
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search room number (e.g. 0402), tenant name, or invoice ID..."
            className="flex-1 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none"
          />
          <button onClick={onClose} className="p-1 text-slate-400 hover:text-slate-700 cursor-pointer">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="max-h-[420px] overflow-y-auto p-3 space-y-4">
          {query.trim().length < 2 && (
            <div className="py-10 text-center text-xs text-slate-400">
              Type at least 2 characters to search across all permitted units, active leases, and invoices.
            </div>
          )}

          {loading && <div className="py-6 text-center text-xs text-slate-400">Searching portfolio...</div>}

          {results && !loading && (
            <>
              {results.rooms.length > 0 && (
                <div>
                  <div className="px-2 mb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Units ({results.rooms.length})
                  </div>
                  {results.rooms.map((r) => (
                    <button
                      key={r.room_id}
                      onClick={() => {
                        onOpenRoom(r.room_id);
                        onClose();
                      }}
                      className="w-full flex items-center justify-between px-2.5 py-2 rounded-lg hover:bg-slate-100 text-left cursor-pointer"
                    >
                      <div className="flex items-center gap-2.5">
                        <DoorOpen className="w-4 h-4 text-slate-400" />
                        <div>
                          <div className="text-xs font-semibold text-slate-900 tabular-nums">
                            Room {r.room_number} · {r.building_name}
                          </div>
                          <div className="text-[11px] text-slate-500">
                            Floor {r.floor_number} · {r.room_type} · {formatAed(r.monthly_rent_aed)}/mo
                          </div>
                        </div>
                      </div>
                      <span className="text-[11px] font-medium px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                        {r.status}
                      </span>
                    </button>
                  ))}
                </div>
              )}

              {results.tenants.length > 0 && (
                <div>
                  <div className="px-2 mb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Active Tenants ({results.tenants.length})
                  </div>
                  {results.tenants.map((t) => (
                    <button
                      key={t.agreement_id}
                      onClick={() => {
                        onOpenRoom(t.room_id);
                        onClose();
                      }}
                      className="w-full flex items-center justify-between px-2.5 py-2 rounded-lg hover:bg-slate-100 text-left cursor-pointer"
                    >
                      <div className="flex items-center gap-2.5">
                        <Users className="w-4 h-4 text-slate-400" />
                        <div>
                          <div className="text-xs font-semibold text-slate-900">{t.full_name}</div>
                          <div className="text-[11px] text-slate-500 tabular-nums">
                            {t.building_name} · Room {t.room_number} · {t.phone}
                          </div>
                        </div>
                      </div>
                      <span className="text-[11px] font-mono text-slate-500">{t.agreement_id}</span>
                    </button>
                  ))}
                </div>
              )}

              {results.invoices.length > 0 && (
                <div>
                  <div className="px-2 mb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Invoices ({results.invoices.length})
                  </div>
                  {results.invoices.map((inv) => (
                    <button
                      key={inv.invoice_id}
                      onClick={() => {
                        onOpenRoom(inv.room_id);
                        onClose();
                      }}
                      className="w-full flex items-center justify-between px-2.5 py-2 rounded-lg hover:bg-slate-100 text-left cursor-pointer"
                    >
                      <div className="flex items-center gap-2.5">
                        <FileText className="w-4 h-4 text-slate-400" />
                        <div>
                          <div className="text-xs font-semibold text-slate-900 tabular-nums">
                            {inv.invoice_id} · {inv.tenant_name}
                          </div>
                          <div className="text-[11px] text-slate-500">
                            {inv.building_name} · Room {inv.room_number}
                          </div>
                        </div>
                      </div>
                      <span className="text-xs font-semibold tabular-nums text-slate-800">
                        {inv.status === "Paid" ? "Paid" : formatAed(inv.balance_aed)}
                      </span>
                    </button>
                  ))}
                </div>
              )}

              {results.rooms.length === 0 && results.tenants.length === 0 && results.invoices.length === 0 && (
                <div className="py-8 text-center text-xs text-slate-400">No matching records in your permitted portfolio.</div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
};
