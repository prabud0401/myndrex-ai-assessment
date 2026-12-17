import React from "react";
import {
  LayoutDashboard,
  BellRing,
  History,
  Building2,
  Users,
  Wrench,
  Wallet,
  Receipt,
  Sparkles,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  LogOut,
} from "lucide-react";
import type { NavView, UserProfile } from "../types";
import { WahaLogo } from "./Logo";

interface Props {
  activeView: NavView;
  onSelect: (view: NavView) => void;
  user: UserProfile;
  collapsed: boolean;
  onToggleCollapse: () => void;
  onOpenSettings: () => void;
  onLogout: () => void;
  alertCount: number;
}

interface NavGroup {
  label: string;
  items: Array<{ id: NavView; label: string; icon: React.ComponentType<{ className?: string }>; badge?: number }>;
}

export const Sidebar: React.FC<Props> = ({
  activeView,
  onSelect,
  user,
  collapsed,
  onToggleCollapse,
  onOpenSettings,
  onLogout,
  alertCount,
}) => {
  const groups: NavGroup[] = [
    {
      label: "Overview",
      items: [
        { id: "dashboard", label: "Executive Dashboard", icon: LayoutDashboard },
        { id: "alerts", label: "Reports & Alerts", icon: BellRing, badge: alertCount > 0 ? alertCount : undefined },
        { id: "audit", label: "Audit Trail", icon: History },
      ],
    },
    {
      label: "Property Operations",
      items: [
        { id: "buildings", label: "Buildings & Rooms", icon: Building2 },
        { id: "tenants", label: "Tenants & Leases", icon: Users },
        { id: "maintenance", label: "Maintenance", icon: Wrench },
      ],
    },
    {
      label: "Finance",
      items: [
        { id: "finance", label: "Rent & Collections", icon: Wallet },
        { id: "expenses", label: "Operating Expenses", icon: Receipt },
      ],
    },
    {
      label: "Intelligence",
      items: [{ id: "assistant", label: "Portfolio Assistant", icon: Sparkles }],
    },
  ];

  const initials = user.full_name
    .split(" ")
    .map((p) => p[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

  return (
    <aside
      className={`${
        collapsed ? "w-[72px]" : "w-[248px]"
      } shrink-0 bg-white border-r border-slate-200 flex flex-col justify-between transition-all duration-200 h-screen sticky top-0`}
    >
      <div className="flex flex-col min-h-0 flex-1">
        {/* Brand Header */}
        <div className="h-14 px-4 flex items-center justify-between border-b border-slate-200">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <WahaLogo size={28} />
            {!collapsed && (
              <div className="truncate">
                <div className="text-sm font-semibold text-slate-900 leading-tight truncate">Waha Residences</div>
                <div className="text-[11px] text-slate-500 leading-tight">Property ERP</div>
              </div>
            )}
          </div>
          <button
            onClick={onToggleCollapse}
            className="p-1.5 rounded-md text-slate-400 hover:text-slate-700 hover:bg-slate-100 cursor-pointer"
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? <PanelLeftOpen className="w-4 h-4" /> : <PanelLeftClose className="w-4 h-4" />}
          </button>
        </div>

        {/* Navigation Groups */}
        <nav className="flex-1 overflow-y-auto px-2.5 py-4 space-y-5">
          {groups.map((grp) => (
            <div key={grp.label}>
              {!collapsed && (
                <div className="px-2.5 mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  {grp.label}
                </div>
              )}
              <div className="space-y-0.5">
                {grp.items.map((item) => {
                  const Icon = item.icon;
                  const active = activeView === item.id;
                  return (
                    <button
                      key={item.id}
                      onClick={() => onSelect(item.id)}
                      title={collapsed ? item.label : undefined}
                      className={`w-full flex items-center justify-between px-2.5 py-2 rounded-lg text-[13px] font-medium transition-colors cursor-pointer ${
                        active
                          ? "bg-[#0F172A] text-white"
                          : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                      }`}
                    >
                      <span className="flex items-center gap-2.5 truncate">
                        <Icon className={`w-4 h-4 shrink-0 ${active ? "text-teal-300" : "text-slate-400"}`} />
                        {!collapsed && <span className="truncate">{item.label}</span>}
                      </span>
                      {!collapsed && item.badge !== undefined && (
                        <span
                          className={`text-[11px] tabular-nums px-1.5 py-0.5 rounded-full font-semibold ${
                            active ? "bg-white/15 text-white" : "bg-red-50 text-red-700"
                          }`}
                        >
                          {item.badge}
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>
      </div>

      {/* User Profile Footer */}
      <div className="p-3 border-t border-slate-200 bg-slate-50/70">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-[#0F4C5C] text-white text-xs font-semibold flex items-center justify-center shrink-0">
            {initials}
          </div>
          {!collapsed && (
            <div className="min-w-0 flex-1">
              <div className="text-xs font-semibold text-slate-900 truncate">{user.full_name}</div>
              <div className="text-[11px] text-slate-500 truncate">
                {user.role === "Owner" ? "Business Owner" : "Property Manager"}
              </div>
            </div>
          )}
        </div>
        <div className={`mt-2.5 flex ${collapsed ? "flex-col" : "flex-row"} gap-1.5`}>
          <button
            onClick={onOpenSettings}
            title="Account & Settings"
            className="flex-1 inline-flex items-center justify-center gap-1.5 px-2 py-1.5 rounded-md border border-slate-200 bg-white text-slate-600 hover:text-slate-900 hover:bg-slate-100 text-xs font-medium cursor-pointer"
          >
            <Settings className="w-3.5 h-3.5" />
            {!collapsed && <span>Settings</span>}
          </button>
          <button
            onClick={onLogout}
            title="Sign Out"
            className="flex-1 inline-flex items-center justify-center gap-1.5 px-2 py-1.5 rounded-md border border-slate-200 bg-white text-slate-600 hover:text-red-700 hover:border-red-200 hover:bg-red-50 text-xs font-medium cursor-pointer"
          >
            <LogOut className="w-3.5 h-3.5" />
            {!collapsed && <span>Sign Out</span>}
          </button>
        </div>
      </div>
    </aside>
  );
};
