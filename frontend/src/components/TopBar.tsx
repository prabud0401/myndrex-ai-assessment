import React, { useState } from "react";
import { Bell, Search, ChevronRight, Plus, Cloud, HardDrive } from "lucide-react";
import type { AlertsSummary, NavView, SystemHealth } from "../types";

const VIEW_META: Record<NavView, { section: string; title: string; ctaLabel?: string }> = {
  dashboard: { section: "Overview", title: "Executive Dashboard" },
  alerts: { section: "Overview", title: "Reports & Alerts" },
  audit: { section: "Overview", title: "Audit Trail" },
  buildings: { section: "Property Operations", title: "Buildings & Rooms", ctaLabel: "New Ticket" },
  tenants: { section: "Property Operations", title: "Tenants & Leases", ctaLabel: "Onboard Tenant" },
  maintenance: { section: "Property Operations", title: "Maintenance", ctaLabel: "New Ticket" },
  finance: { section: "Finance", title: "Rent & Collections" },
  expenses: { section: "Finance", title: "Operating Expenses", ctaLabel: "Log Expense" },
  assistant: { section: "Intelligence", title: "Portfolio Assistant" },
};

interface Props {
  activeView: NavView;
  health: SystemHealth | null;
  alertsSummary: AlertsSummary | null;
  onOpenCommandSearch: () => void;
  onSelectView: (v: NavView) => void;
  onPrimaryAction: (view: NavView) => void;
}

export const TopBar: React.FC<Props> = ({
  activeView,
  health,
  alertsSummary,
  onOpenCommandSearch,
  onSelectView,
  onPrimaryAction,
}) => {
  const [alertsOpen, setAlertsOpen] = useState(false);
  const meta = VIEW_META[activeView];
  const totalAlerts =
    (alertsSummary?.overdue_invoices || 0) +
    (alertsSummary?.unresolved_maintenance || 0) +
    (alertsSummary?.underperforming_buildings || 0);

  return (
    <header className="h-14 bg-white border-b border-slate-200 px-6 flex items-center justify-between gap-4 sticky top-0 z-20">
      {/* Breadcrumbs */}
      <div className="flex items-center gap-2 text-sm min-w-0">
        <span className="text-slate-400 font-medium hidden sm:inline">{meta.section}</span>
        <ChevronRight className="w-3.5 h-3.5 text-slate-300 hidden sm:inline" />
        <span className="font-semibold text-slate-900 truncate">{meta.title}</span>
      </div>

      {/* Right Controls */}
      <div className="flex items-center gap-2.5">
        {/* Global Command Search Trigger */}
        <button
          onClick={onOpenCommandSearch}
          className="inline-flex items-center gap-2.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-slate-50 hover:bg-slate-100 text-xs text-slate-500 transition-colors cursor-pointer"
        >
          <Search className="w-3.5 h-3.5 text-slate-400" />
          <span className="hidden md:inline">Search rooms, tenants, invoices...</span>
          <kbd className="px-1.5 py-0.5 text-[10px] font-semibold bg-white border border-slate-200 rounded text-slate-500">
            ⌘K
          </kbd>
        </button>

        {/* Runtime Infrastructure Pill */}
        {health && (
          <div className="hidden xl:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md border border-slate-200 bg-slate-50 text-[11px] font-medium text-slate-600">
            {health.database_backend === "postgresql" ? (
              <Cloud className="w-3.5 h-3.5 text-[#0F4C5C]" />
            ) : (
              <HardDrive className="w-3.5 h-3.5 text-slate-500" />
            )}
            <span>
              {health.database_backend === "postgresql" ? "UAE North Cloud" : "Local Storage"}
            </span>
          </div>
        )}

        {/* Live Alerts Popover */}
        <div className="relative">
          <button
            onClick={() => setAlertsOpen((v) => !v)}
            className="relative p-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-600 cursor-pointer"
            title="Operational alerts"
          >
            <Bell className="w-4 h-4" />
            {totalAlerts > 0 && (
              <span className="absolute -top-1 -right-1 w-2.5 h-2.5 rounded-full bg-red-600 ring-2 ring-white" />
            )}
          </button>

          {alertsOpen && alertsSummary && (
            <div className="absolute right-0 mt-2 w-80 bg-white border border-slate-200 rounded-xl shadow-lg p-4 z-40">
              <div className="flex items-center justify-between pb-2.5 mb-2.5 border-b border-slate-100">
                <span className="text-xs font-semibold text-slate-900">Operational Alerts</span>
                <button
                  onClick={() => {
                    setAlertsOpen(false);
                    onSelectView("alerts");
                  }}
                  className="text-xs font-medium text-[#0F4C5C] hover:underline cursor-pointer"
                >
                  View all
                </button>
              </div>
              <div className="space-y-2 text-xs">
                <div className="flex items-center justify-between py-1">
                  <span className="text-slate-600">Overdue / partial invoices</span>
                  <span className="font-semibold tabular-nums text-red-700">{alertsSummary.overdue_invoices}</span>
                </div>
                <div className="flex items-center justify-between py-1">
                  <span className="text-slate-600">Leases expiring (30 days)</span>
                  <span className="font-semibold tabular-nums text-amber-700">{alertsSummary.expiring_agreements_30d}</span>
                </div>
                <div className="flex items-center justify-between py-1">
                  <span className="text-slate-600">Unresolved maintenance</span>
                  <span className="font-semibold tabular-nums text-amber-700">{alertsSummary.unresolved_maintenance}</span>
                </div>
                <div className="flex items-center justify-between py-1">
                  <span className="text-slate-600">Underperforming towers (&lt;75%)</span>
                  <span className="font-semibold tabular-nums text-red-700">{alertsSummary.underperforming_buildings}</span>
                </div>
                <div className="flex items-center justify-between py-1">
                  <span className="text-slate-600">Available vacant units</span>
                  <span className="font-semibold tabular-nums text-slate-900">{alertsSummary.vacant_rooms}</span>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Contextual Primary Action */}
        {meta.ctaLabel && (
          <button
            onClick={() => onPrimaryAction(activeView)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#0F4C5C] hover:bg-[#0b3b47] text-white text-xs font-medium transition-colors cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>{meta.ctaLabel}</span>
          </button>
        )}
      </div>
    </header>
  );
};
