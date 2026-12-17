import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, PaginationMeta, Supplier } from "../types/api";
import type {
  ComplianceDashboardSummary,
  ComplianceRule,
  ExpiringCertificationAlert,
  SupplierComplianceProfile,
} from "../types/enterprise";

const compTone = (s: string) => {
  if (s === "compliant") return "success";
  if (s === "pending_review") return "warning";
  return "danger";
};

export const CompliancePage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("compliance:write");

  const [dash, setDash] = useState<ComplianceDashboardSummary | null>(null);
  const [profiles, setProfiles] = useState<SupplierComplianceProfile[]>([]);
  const [rules, setRules] = useState<ComplianceRule[]>([]);
  const [expiringCerts, setExpiringCerts] = useState<ExpiringCertificationAlert[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [meta, setMeta] = useState<PaginationMeta | undefined>();
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [ruleForm, setRuleForm] = useState({
    rule_code: "",
    title: "",
    jurisdiction: "GLOBAL",
    category: "quality_system",
    severity: "medium",
  });
  const [profileSupplierId, setProfileSupplierId] = useState("");

  const loadData = async (targetPage = page) => {
    setLoading(true);
    setError(null);
    try {
      const [dRes, pRes, rRes, cRes] = await Promise.all([
        apiRequest<ComplianceDashboardSummary>("/compliance/dashboard"),
        apiRequest<PaginatedResponse<SupplierComplianceProfile>>(
          `/compliance/profiles?page=${targetPage}&page_size=15`
        ),
        apiRequest<ComplianceRule[]>("/compliance/rules"),
        apiRequest<ExpiringCertificationAlert[]>("/compliance/certifications/expiring?within_days=60"),
      ]);
      setDash(dRes);
      setProfiles(pRes.items);
      setMeta(pRes.meta);
      setRules(rRes);
      setExpiringCerts(cRes);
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
    void loadData(page);
  }, [page]);

  const handleAddRule = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/compliance/rules", {
        method: "POST",
        body: JSON.stringify(ruleForm),
      });
      setRuleForm({
        rule_code: "",
        title: "",
        jurisdiction: "GLOBAL",
        category: "quality_system",
        severity: "medium",
      });
      await loadData(page);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleCreateProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!profileSupplierId) return;
    setError(null);
    try {
      await apiRequest("/compliance/profiles", {
        method: "POST",
        body: JSON.stringify({ supplier_id: profileSupplierId }),
      });
      setProfileSupplierId("");
      await loadData(1);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleApproveProfile = async (profileId: string) => {
    setError(null);
    try {
      await apiRequest(`/compliance/profiles/${profileId}/approve?approved=true`, {
        method: "POST",
      });
      await loadData(page);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const columns: ColumnDef<SupplierComplianceProfile>[] = [
    {
      key: "supplier",
      header: "Supplier ID",
      render: (p) => <span className="font-mono text-xs text-slate-800">{p.supplier_id}</span>,
    },
    {
      key: "score",
      header: "Checklist Score",
      align: "right",
      render: (p) => `${Number(p.checklist_score).toFixed(1)}%`,
    },
    {
      key: "risk",
      header: "Risk Tier",
      render: (p) => (
        <StatusBadge
          status={p.risk_classification}
          tone={p.risk_classification === "critical" || p.risk_classification === "high" ? "danger" : "neutral"}
        />
      ),
    },
    {
      key: "status",
      header: "Compliance",
      render: (p) => <StatusBadge status={p.compliance_status} tone={compTone(p.compliance_status)} />,
    },
    {
      key: "action",
      header: "Review",
      align: "right",
      render: (p) =>
        canWrite && p.approval_status !== "approved" ? (
          <button
            type="button"
            onClick={() => void handleApproveProfile(p.id)}
            className="rounded border border-emerald-200 bg-emerald-50 px-2 py-1 text-xs font-medium text-emerald-700"
          >
            Approve
          </button>
        ) : (
          <span className="text-xs text-slate-500">{p.approval_status}</span>
        ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Supply Chain Compliance"
        subtitle="Configurable multi-jurisdiction rules, supplier compliance posture, certification expiry tracking, and audit readiness"
        actions={
          <Link
            to="/compliance/audits"
            className="rounded bg-slate-800 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-700"
          >
            Supplier Audits & Violations →
          </Link>
        }
      />

      {error && (
        <div className="mb-4 rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="mb-5 grid grid-cols-1 gap-4 sm:grid-cols-4">
        <KpiCard label="Compliant Suppliers" value={dash?.compliant_profiles ?? 0} accent="success" />
        <KpiCard label="Configurable Rules" value={dash?.active_rules ?? rules.length} />
        <KpiCard
          label="Expiring Certs (60d)"
          value={dash?.expiring_certifications_60d ?? expiringCerts.length}
          accent={expiringCerts.length > 0 ? "warning" : "default"}
        />
        <KpiCard
          label="Open Violations"
          value={dash?.open_violations ?? 0}
          accent={dash && dash.open_violations > 0 ? "danger" : "default"}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <DataTable
            columns={columns}
            rows={profiles}
            rowKey={(p) => p.id}
            loading={loading}
            emptyMessage="No supplier compliance profiles registered yet."
            meta={meta}
            onPageChange={setPage}
          />

          <div className="rounded-md border border-slate-200 bg-white p-4">
            <h3 className="mb-2 text-sm font-semibold text-slate-800">
              Configured Compliance Rules ({rules.length})
            </h3>
            {rules.length === 0 ? (
              <p className="text-xs text-slate-500">No configurable rules defined yet.</p>
            ) : (
              <ul className="divide-y divide-slate-100 text-xs">
                {rules.map((r) => (
                  <li key={r.id} className="flex items-center justify-between py-1.5">
                    <span>
                      <strong>{r.rule_code}</strong> ({r.jurisdiction}) — {r.title}
                    </span>
                    <StatusBadge status={`${r.category} · ${r.severity}`} />
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        <div className="space-y-4">
          {canWrite && (
            <div className="rounded-md border border-slate-200 bg-white p-4">
              <h2 className="mb-3 text-sm font-semibold text-slate-800">Add Compliance Rule</h2>
              <form onSubmit={handleAddRule} className="space-y-2 text-xs">
                <input
                  type="text"
                  required
                  placeholder="Rule Code (e.g. EU-REACH-02)"
                  value={ruleForm.rule_code}
                  onChange={(e) => setRuleForm((p) => ({ ...p, rule_code: e.target.value }))}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
                <input
                  type="text"
                  required
                  placeholder="Rule Title"
                  value={ruleForm.title}
                  onChange={(e) => setRuleForm((p) => ({ ...p, title: e.target.value }))}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
                <input
                  type="text"
                  required
                  placeholder="Jurisdiction (GLOBAL, US, EU...)"
                  value={ruleForm.jurisdiction}
                  onChange={(e) => setRuleForm((p) => ({ ...p, jurisdiction: e.target.value }))}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
                <button
                  type="submit"
                  className="w-full rounded bg-brand-600 px-3 py-2 text-sm font-medium text-white"
                >
                  Save Rule
                </button>
              </form>
            </div>
          )}

          {canWrite && (
            <div className="rounded-md border border-slate-200 bg-white p-4">
              <h2 className="mb-2 text-sm font-semibold text-slate-800">Enroll Supplier Profile</h2>
              <form onSubmit={handleCreateProfile} className="space-y-2 text-xs">
                <select
                  required
                  value={profileSupplierId}
                  onChange={(e) => setProfileSupplierId(e.target.value)}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                >
                  <option value="">Select Supplier...</option>
                  {suppliers.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name} ({s.code})
                    </option>
                  ))}
                </select>
                <button
                  type="submit"
                  className="w-full rounded bg-slate-800 px-3 py-2 text-sm font-medium text-white"
                >
                  Create Compliance Profile
                </button>
              </form>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
