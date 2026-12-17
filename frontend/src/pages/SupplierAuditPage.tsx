import React, { useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, Supplier } from "../types/api";
import type { ComplianceViolation, SupplierAudit } from "../types/enterprise";

export const SupplierAuditPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("compliance:write");

  const [audits, setAudits] = useState<SupplierAudit[]>([]);
  const [violations, setViolations] = useState<ComplianceViolation[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [auditForm, setAuditForm] = useState({
    supplier_id: "",
    audit_type: "on_site",
    scheduled_date: new Date().toISOString().slice(0, 10),
    lead_auditor: "",
  });

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [aRes, vRes] = await Promise.all([
        apiRequest<SupplierAudit[]>("/compliance/audits"),
        apiRequest<ComplianceViolation[]>("/compliance/violations"),
      ]);
      setAudits(aRes);
      setViolations(vRes);
      if (hasPermission("suppliers:read")) {
        const sRes = await apiRequest<PaginatedResponse<Supplier>>("/suppliers?page=1&page_size=50");
        setSuppliers(sRes.items);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  const handleScheduleAudit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!auditForm.supplier_id) return;
    setError(null);
    try {
      await apiRequest("/compliance/audits", {
        method: "POST",
        body: JSON.stringify(auditForm),
      });
      setAuditForm((p) => ({ ...p, lead_auditor: "" }));
      await loadData();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleVerifyViolation = async (violationId: string) => {
    setError(null);
    try {
      await apiRequest(`/compliance/violations/${violationId}`, {
        method: "PATCH",
        body: JSON.stringify({ status: "verified_closed" }),
      });
      await loadData();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const auditColumns: ColumnDef<SupplierAudit>[] = [
    {
      key: "num",
      header: "Audit #",
      render: (a) => (
        <div>
          <div className="font-semibold text-slate-900">{a.audit_number}</div>
          <div className="text-xs text-slate-500">
            {a.audit_type} · Auditor: {a.lead_auditor}
          </div>
        </div>
      ),
    },
    { key: "date", header: "Scheduled Date", render: (a) => a.scheduled_date },
    {
      key: "score",
      header: "Score",
      align: "right",
      render: (a) => (a.score ? `${Number(a.score).toFixed(1)}%` : "Pending"),
    },
    {
      key: "status",
      header: "Status",
      render: (a) => (
        <StatusBadge status={a.status} tone={a.status === "completed" ? "success" : "info"} />
      ),
    },
  ];

  const openViolations = violations.filter((v) => v.status !== "verified_closed");

  return (
    <div>
      <PageHeader
        title="Supplier Audits & Violations"
        subtitle="On-site/virtual audit scheduling, audit scoring, and compliance violation remediation"
      />

      {error && (
        <div className="mb-4 rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="mb-5 grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiCard label="Scheduled & Completed Audits" value={audits.length} />
        <KpiCard
          label="Open Violations"
          value={openViolations.length}
          accent={openViolations.length > 0 ? "danger" : "default"}
        />
        <KpiCard
          label="Verified Closed"
          value={violations.length - openViolations.length}
          accent="success"
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <DataTable
            columns={auditColumns}
            rows={audits}
            rowKey={(a) => a.id}
            loading={loading}
            emptyMessage="No supplier audits scheduled yet."
          />

          <div className="rounded-md border border-slate-200 bg-white p-4">
            <h3 className="mb-2 text-sm font-semibold text-slate-800">
              Compliance Violations ({violations.length})
            </h3>
            {violations.length === 0 ? (
              <p className="text-xs text-slate-500">No compliance violations recorded.</p>
            ) : (
              <ul className="divide-y divide-slate-100 text-xs">
                {violations.map((v) => (
                  <li key={v.id} className="flex items-center justify-between py-2">
                    <div>
                      <span className="font-semibold text-slate-900">{v.severity.toUpperCase()}</span>:{" "}
                      {v.description}
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge
                        status={v.status}
                        tone={v.status === "verified_closed" ? "success" : "danger"}
                      />
                      {canWrite && v.status !== "verified_closed" && (
                        <button
                          type="button"
                          onClick={() => void handleVerifyViolation(v.id)}
                          className="rounded border border-slate-300 px-2 py-0.5 text-xs"
                        >
                          Close
                        </button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        <div className="h-fit rounded-md border border-slate-200 bg-white p-4">
          <h2 className="mb-3 text-sm font-semibold text-slate-800">Schedule Supplier Audit</h2>
          {canWrite ? (
            <form onSubmit={handleScheduleAudit} className="space-y-2.5 text-xs">
              <select
                required
                value={auditForm.supplier_id}
                onChange={(e) => setAuditForm((p) => ({ ...p, supplier_id: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              >
                <option value="">Select Supplier...</option>
                {suppliers.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} ({s.code})
                  </option>
                ))}
              </select>
              <select
                value={auditForm.audit_type}
                onChange={(e) => setAuditForm((p) => ({ ...p, audit_type: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              >
                <option value="on_site">On-Site Audit</option>
                <option value="virtual">Virtual Audit</option>
                <option value="desk_review">Desk Review</option>
              </select>
              <input
                type="date"
                required
                value={auditForm.scheduled_date}
                onChange={(e) => setAuditForm((p) => ({ ...p, scheduled_date: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              />
              <input
                type="text"
                required
                placeholder="Lead Auditor Name"
                value={auditForm.lead_auditor}
                onChange={(e) => setAuditForm((p) => ({ ...p, lead_auditor: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              />
              <button
                type="submit"
                className="w-full rounded bg-brand-600 px-3 py-2 text-sm font-medium text-white"
              >
                Schedule Audit
              </button>
            </form>
          ) : (
            <p className="text-xs text-slate-500">
              Requires <code>compliance:write</code> permission.
            </p>
          )}
        </div>
      </div>
    </div>
  );
};
