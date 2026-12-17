export type UserRole = "Owner" | "PropertyManager";

export type NavView =
  | "dashboard"
  | "alerts"
  | "audit"
  | "buildings"
  | "tenants"
  | "maintenance"
  | "finance"
  | "expenses"
  | "assistant";

export interface UserProfile {
  user_id: string;
  full_name: string;
  email: string;
  role: UserRole;
  phone: string;
}

export interface DemoAccount {
  user_id: string;
  full_name: string;
  email: string;
  password: string;
  role: UserRole;
  phone: string;
  assigned_buildings: string[];
}

export interface SystemHealth {
  status: string;
  service: string;
  version: string;
  total_buildings: number;
  total_rooms: number;
  active_leases: number;
  database_backend: "postgresql" | "sqlite";
  ai_mode: "azure_ai_foundry_live" | "deterministic_offline";
  ai_mode_label: string;
  region: string;
  azure_services: {
    ai_foundry: boolean;
    postgresql: boolean;
    key_vault: boolean;
    app_insights: boolean;
    blob_storage: boolean;
  };
}

export interface BuildingMetric {
  building_id: string;
  code: string;
  name: string;
  district: string;
  floors_count: number;
  manager_id: string;
  manager_name: string;
  manager_email: string;
  total_rooms: number;
  occupied_rooms: number;
  vacant_rooms: number;
  reserved_rooms: number;
  maintenance_rooms: number;
  occupancy_pct: number;
  expected_rent_aed: number;
  actual_collections_aed: number;
  outstanding_aed: number;
  overdue_invoices_count: number;
  overdue_amount_aed: number;
  expenses_aed: number;
  operating_profit_aed: number;
  open_maintenance_tickets: number;
  performance_flag: "Healthy" | "Watch" | "Needs Attention";
}

export interface DashboardKPIs {
  total_buildings: number;
  total_rooms: number;
  occupied_rooms: number;
  vacant_rooms: number;
  reserved_rooms: number;
  maintenance_rooms: number;
  portfolio_occupancy_pct: number;
  expected_monthly_rent_aed: number;
  actual_collections_aed: number;
  collection_rate_pct: number;
  outstanding_payments_aed: number;
  overdue_invoices_count: number;
  overdue_amount_aed: number;
  monthly_expenses_aed: number;
  estimated_operating_profit_aed: number;
  open_maintenance_tickets: number;
}

export interface AlertsSummary {
  overdue_invoices: number;
  expiring_agreements_30d: number;
  vacant_rooms: number;
  unresolved_maintenance: number;
  underperforming_buildings: number;
}

export interface DashboardPayload {
  user: UserProfile;
  kpis: DashboardKPIs;
  alerts_summary: AlertsSummary;
  buildings: BuildingMetric[];
}

export interface RoomRow {
  room_id: string;
  building_id: string;
  room_number: string;
  floor_number: number;
  room_type: "Studio" | "1BR" | "2BR";
  monthly_rent_aed: number;
  status: "Available" | "Occupied" | "Reserved" | "Under maintenance";
  agreement_id: string | null;
  lease_end_date: string | null;
  tenant_id: string | null;
  tenant_name: string | null;
  tenant_phone: string | null;
}

export interface RoomDetailPayload {
  room: RoomRow & { building_name: string; district: string };
  active_lease: {
    agreement_id: string;
    tenant_id: string;
    tenant_name: string;
    tenant_email: string;
    tenant_phone: string;
    nationality: string;
    id_reference: string;
    monthly_rent_aed: number;
    payment_frequency: string;
    security_deposit_aed: number;
    start_date: string;
    end_date: string;
    status: string;
  } | null;
  lease_history: Array<{
    agreement_id: string;
    start_date: string;
    end_date: string;
    monthly_rent_aed: number;
    status: string;
    tenant_name: string;
  }>;
  invoices: Array<{
    invoice_id: string;
    billing_month: string;
    due_date: string;
    expected_amount_aed: number;
    paid_amount_aed: number;
    balance_aed: number;
    status: string;
    tenant_name: string;
  }>;
  maintenance: Array<{
    ticket_id: string;
    title: string;
    category: string;
    assigned_to: string;
    priority: string;
    status: string;
    estimated_cost_aed: number;
    actual_cost_aed: number | null;
    created_at: string;
    completed_at: string | null;
  }>;
}

export interface AgreementRow {
  agreement_id: string;
  building_id: string;
  building_name: string;
  room_id: string;
  room_number: string;
  floor_number: number;
  room_type: string;
  tenant_id: string;
  tenant_name: string;
  tenant_email: string;
  tenant_phone: string;
  nationality: string;
  monthly_rent_aed: number;
  payment_frequency: string;
  security_deposit_aed: number;
  start_date: string;
  end_date: string;
  status: string;
}

export interface InvoiceRow {
  invoice_id: string;
  agreement_id: string;
  building_id: string;
  building_name: string;
  room_id: string;
  room_number: string;
  tenant_id: string;
  tenant_name: string;
  tenant_phone: string;
  billing_month: string;
  due_date: string;
  expected_amount_aed: number;
  paid_amount_aed: number;
  balance_aed: number;
  status: "Paid" | "Partial" | "Overdue" | "Pending";
}

export interface ExpenseRow {
  expense_id: string;
  building_id: string;
  building_name: string;
  category: string;
  description: string;
  amount_aed: number;
  expense_date: string;
  maintenance_id: string | null;
  recorded_by_name: string;
}

export interface MaintenanceTicket {
  ticket_id: string;
  building_id: string;
  building_name: string;
  room_id: string;
  room_number: string;
  room_status: string;
  title: string;
  description: string;
  category: string;
  assigned_to: string;
  priority: "Low" | "Medium" | "High" | "Urgent";
  status: "Open" | "In Progress" | "Completed";
  mark_room_unavailable: number;
  estimated_cost_aed: number;
  actual_cost_aed: number | null;
  created_by_name: string;
  created_at: string;
  completed_at: string | null;
}

export interface AuditLogRow {
  log_id: string;
  actor_id: string;
  actor_name: string;
  actor_role: string;
  action: string;
  entity_type: string;
  entity_id: string;
  building_id: string | null;
  summary: string;
  details: Record<string, unknown>;
  created_at: string;
}
