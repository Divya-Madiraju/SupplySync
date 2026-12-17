import React, { useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { AuditLog, PaginatedResponse, ReadinessResponse } from "../types/api";

export const DashboardPage: React.FC = () => {
  const { organization, hasPermission } = useAuth();
  const [readiness, setReadiness] = useState<ReadinessResponse | null>(null);
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const ready = await apiRequest<ReadinessResponse>("/ready", { skipAuth: true });
        if (active) setReadiness(ready);
        if (hasPermission("audit:read")) {
          const logs = await apiRequest<PaginatedResponse<AuditLog>>(
            "/organizations/audit-logs?page=1&page_size=8"
          );
          if (active) setAuditLogs(logs.items);
        }
      } catch {
        // Handled cleanly via fallback state
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [hasPermission]);

  const auditColumns: ColumnDef<AuditLog>[] = [
    {
      key: "action",
      header: "Event Action",
      render: (row) => <span className="font-mono text-xs text-slate-800">{row.action}</span>,
    },
    {
      key: "entity_type",
      header: "Entity",
      render: (row) => <StatusBadge status={row.entity_type} tone="info" />,
    },
    {
      key: "created_at",
      header: "Timestamp (UTC)",
      render: (row) => (
        <span className="text-xs text-slate-600 tabular-nums">
          {new Date(row.created_at).toLocaleString()}
        </span>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Executive Operations Overview"
        subtitle={`Live tenant telemetry and platform status for ${organization?.name ?? "your organization"}`}
        actions={
          readiness ? (
            <div className="flex items-center gap-2 text-xs">
              <span className="text-slate-500">API Status:</span>
              <StatusBadge status={readiness.status} />
              <span className="text-slate-500">DB:</span>
              <StatusBadge status={readiness.checks.database} />
            </div>
          ) : null
        }
      />

      <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          label="Tenant Environment"
          value={readiness?.environment?.toUpperCase() ?? "—"}
          sublabel={`Base Currency: ${organization?.base_currency ?? "USD"}`}
          accent="success"
        />
        <KpiCard
          label="Database Engine"
          value={readiness?.checks.database === "up" ? "Connected" : "Checking"}
          sublabel="PostgreSQL / SQLAlchemy 2.0"
        />
        <KpiCard
          label="Cache Backend"
          value={readiness?.checks.cache === "up" ? "Redis Active" : "In-Memory Fallback"}
          sublabel="Session & rate-limit store"
        />
        <KpiCard
          label="Recent Audit Events"
          value={auditLogs.length}
          sublabel="Tenant-isolated immutable trail"
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <h2 className="mb-2.5 text-sm font-semibold text-slate-800">
            Recent Organization Activity Log
          </h2>
          <DataTable
            columns={auditColumns}
            rows={auditLogs}
            rowKey={(r) => r.id}
            loading={loading}
            emptyMessage="No audit events recorded yet or insufficient permissions."
          />
        </div>

        <div className="rounded-md border border-slate-200 bg-white p-4 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-800">Active Platform Modules</h2>
          <p className="mt-1 text-xs text-slate-500">
            Navigate via the left rail to manage core supply chain operations:
          </p>
          <ul className="mt-3 space-y-2 text-xs text-slate-700">
            <li className="flex items-center justify-between border-b border-slate-100 pb-1.5">
              <span>Multi-Tenant Auth & RBAC</span>
              <StatusBadge status="active" />
            </li>
            <li className="flex items-center justify-between border-b border-slate-100 pb-1.5">
              <span>Product Catalog & Categories</span>
              <StatusBadge status="active" />
            </li>
            <li className="flex items-center justify-between border-b border-slate-100 pb-1.5">
              <span>Supplier Management</span>
              <StatusBadge status="active" />
            </li>
            <li className="flex items-center justify-between border-b border-slate-100 pb-1.5">
              <span>Procurement & Purchase Orders</span>
              <StatusBadge status="active" />
            </li>
            <li className="flex items-center justify-between">
              <span>Warehouse & Inventory Control</span>
              <StatusBadge status="active" />
            </li>
          </ul>
        </div>
      </div>
    </div>
  );
};
