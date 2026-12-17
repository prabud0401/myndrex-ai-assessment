import React, { useEffect, useState } from "react";
import { X, RotateCcw, CheckCircle2 } from "lucide-react";
import { apiRequest, getToken, setToken } from "./api";
import type { DashboardPayload, NavView, SystemHealth, UserProfile } from "./types";
import { LoginPage } from "./components/LoginPage";
import { Sidebar } from "./components/Sidebar";
import { TopBar } from "./components/TopBar";
import { CommandPalette } from "./components/CommandPalette";
import { RoomDrawer } from "./components/RoomDrawer";
import { DashboardView } from "./views/DashboardView";
import { BuildingsView } from "./views/BuildingsView";
import { TenantsView } from "./views/TenantsView";
import { FinanceView } from "./views/FinanceView";
import { ExpensesView } from "./views/ExpensesView";
import { MaintenanceView } from "./views/MaintenanceView";
import { AlertsView } from "./views/AlertsView";
import { AuditView } from "./views/AuditView";
import { AssistantView } from "./views/AssistantView";

export const App: React.FC = () => {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [booting, setBooting] = useState(true);
  const [activeView, setActiveView] = useState<NavView>("dashboard");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [dashboard, setDashboard] = useState<DashboardPayload | null>(null);
  const [selectedBuildingId, setSelectedBuildingId] = useState<string | null>(null);
  const [drawerRoomId, setDrawerRoomId] = useState<string | null>(null);
  const [cmdOpen, setCmdOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [toastMsg, setToastMsg] = useState<string | null>(null);

  const [expenseCreateTick, setExpenseCreateTick] = useState(0);
  const [maintCreateTick, setMaintCreateTick] = useState(0);

  const showToast = (msg: string) => {
    setToastMsg(msg);
    setTimeout(() => setToastMsg((cur) => (cur === msg ? null : cur)), 4500);
  };

  const loadPortfolio = async () => {
    const [d, h] = await Promise.all([
      apiRequest<DashboardPayload>("/api/dashboard"),
      apiRequest<SystemHealth>("/api/health"),
    ]);
    setDashboard(d);
    setHealth(h);
  };

  useEffect(() => {
    const init = async () => {
      if (!getToken()) {
        setBooting(false);
        return;
      }
      try {
        const me = await apiRequest<{ user: UserProfile }>("/api/auth/me");
        setUser(me.user);
        await loadPortfolio();
      } catch {
        setToken(null);
      } finally {
        setBooting(false);
      }
    };
    init();
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCmdOpen((v) => !v);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const handleAuthenticated = async (u: UserProfile) => {
    setUser(u);
    setActiveView("dashboard");
    setSelectedBuildingId(null);
    await loadPortfolio();
  };

  const handleLogout = () => {
    setToken(null);
    setUser(null);
    setDashboard(null);
    setDrawerRoomId(null);
    setSettingsOpen(false);
  };

  const handleMutated = async (msg: string) => {
    showToast(msg);
    await loadPortfolio();
  };

  const handlePrimaryAction = (view: NavView) => {
    if (view === "expenses") setExpenseCreateTick((n) => n + 1);
    else if (view === "maintenance" || view === "buildings") {
      setActiveView("maintenance");
      setMaintCreateTick((n) => n + 1);
    } else if (view === "tenants") {
      setActiveView("buildings");
      showToast("Select any Available unit tile to open the Tenant Onboarding workflow.");
    }
  };

  const handleAdminReset = async () => {
    await apiRequest("/api/demo/reset", { method: "POST" });
    setSettingsOpen(false);
    await loadPortfolio();
    showToast("Portfolio baseline data restored across all 9 buildings.");
  };

  if (booting) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F8FAFC] text-sm text-slate-500">
        Loading Waha Residences ERP...
      </div>
    );
  }

  if (!user) {
    return <LoginPage onAuthenticated={handleAuthenticated} />;
  }

  const totalAlerts =
    (dashboard?.alerts_summary.overdue_invoices || 0) +
    (dashboard?.alerts_summary.unresolved_maintenance || 0);

  return (
    <div className="min-h-screen flex bg-[#F8FAFC] text-[#0F172A]">
      <Sidebar
        activeView={activeView}
        onSelect={setActiveView}
        user={user}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((v) => !v)}
        onOpenSettings={() => setSettingsOpen(true)}
        onLogout={handleLogout}
        alertCount={totalAlerts}
      />

      <div className="flex-1 flex flex-col min-w-0">
        <TopBar
          activeView={activeView}
          health={health}
          alertsSummary={dashboard?.alerts_summary || null}
          onOpenCommandSearch={() => setCmdOpen(true)}
          onSelectView={setActiveView}
          onPrimaryAction={handlePrimaryAction}
        />

        <main className="flex-1 p-6 max-w-[1440px] w-full mx-auto">
          {activeView === "dashboard" && dashboard && (
            <DashboardView
              data={dashboard}
              onDrillBuilding={(bid) => {
                setSelectedBuildingId(bid);
                setActiveView("buildings");
              }}
            />
          )}
          {activeView === "buildings" && (
            <BuildingsView
              user={user}
              initialBuildingId={selectedBuildingId}
              onOpenRoom={setDrawerRoomId}
              onMutated={handleMutated}
            />
          )}
          {activeView === "tenants" && dashboard && (
            <TenantsView
              buildings={dashboard.buildings}
              onOpenRoom={setDrawerRoomId}
              onMutated={handleMutated}
            />
          )}
          {activeView === "finance" && dashboard && (
            <FinanceView buildings={dashboard.buildings} onMutated={handleMutated} />
          )}
          {activeView === "expenses" && dashboard && (
            <ExpensesView
              buildings={dashboard.buildings}
              openCreateTrigger={expenseCreateTick}
              onMutated={handleMutated}
            />
          )}
          {activeView === "maintenance" && dashboard && (
            <MaintenanceView
              buildings={dashboard.buildings}
              openCreateTrigger={maintCreateTick}
              onMutated={handleMutated}
            />
          )}
          {activeView === "alerts" && (
            <AlertsView
              onDrillBuilding={(bid) => {
                setSelectedBuildingId(bid);
                setActiveView("buildings");
              }}
            />
          )}
          {activeView === "audit" && dashboard && <AuditView buildings={dashboard.buildings} />}
          {activeView === "assistant" && <AssistantView health={health} />}
        </main>
      </div>

      <CommandPalette open={cmdOpen} onClose={() => setCmdOpen(false)} onOpenRoom={setDrawerRoomId} />
      <RoomDrawer roomId={drawerRoomId} onClose={() => setDrawerRoomId(null)} onMutated={handleMutated} />

      {/* Settings Modal */}
      {settingsOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="w-full max-w-md bg-white border border-slate-200 rounded-xl shadow-xl p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900">Account &amp; Workspace Settings</h3>
              <button onClick={() => setSettingsOpen(false)} className="text-slate-400 hover:text-slate-700 cursor-pointer">
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="text-xs space-y-1.5 text-slate-600 bg-slate-50 p-3.5 rounded-lg border border-slate-200">
              <div><strong>Signed in as:</strong> {user.full_name}</div>
              <div><strong>Email:</strong> {user.email}</div>
              <div><strong>Role:</strong> {user.role === "Owner" ? "Business Owner (All 9 Towers)" : "Property Manager (Scoped Access)"}</div>
              <div><strong>Database:</strong> {health?.database_backend === "postgresql" ? "Azure PostgreSQL Flexible Server (UAE North)" : "Local SQLite"}</div>
              <div><strong>Intelligence:</strong> {health?.ai_mode_label}</div>
            </div>
            {user.role === "Owner" && (
              <div className="pt-3 border-t border-slate-200 flex items-center justify-between">
                <div className="text-xs text-slate-500">Restore baseline portfolio dataset</div>
                <button
                  onClick={handleAdminReset}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700 cursor-pointer"
                >
                  <RotateCcw className="w-3.5 h-3.5" /> Restore Baseline
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Toast Notification */}
      {toastMsg && (
        <div className="fixed bottom-5 right-6 z-50 flex items-center gap-2.5 bg-[#0F172A] text-white px-4 py-3 rounded-lg shadow-xl border border-slate-700 text-xs font-medium">
          <CheckCircle2 className="w-4 h-4 text-teal-400 shrink-0" />
          <span>{toastMsg}</span>
        </div>
      )}
    </div>
  );
};
