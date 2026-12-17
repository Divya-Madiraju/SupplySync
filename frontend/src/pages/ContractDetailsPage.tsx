import React, { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { apiRequest } from "../api/client";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { ContractDetail, ContractPerformanceSummary } from "../types/enterprise";

export const ContractDetailsPage: React.FC = () => {
  const { contractId } = useParams<{ contractId: string }>();
  const navigate = useNavigate();
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("contracts:write");
  const canApprove = hasPermission("contracts:approve");

  const [detail, setDetail] = useState<ContractDetail | null>(null);
  const [performance, setPerformance] = useState<ContractPerformanceSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [versionSummary, setVersionSummary] = useState("");
  const [docForm, setDocForm] = useState({ title: "", file_name: "", document_type: "msa" });
  const [slaForm, setSlaForm] = useState({ metric_name: "", target_value: "95.00" });
  const [renewEndDate, setRenewEndDate] = useState("");

  const loadDetail = async () => {
    if (!contractId) return;
    setLoading(true);
    setError(null);
    try {
      const [dRes, pRes] = await Promise.all([
        apiRequest<ContractDetail>(`/contracts/${contractId}`),
        apiRequest<ContractPerformanceSummary>(`/contracts/${contractId}/performance`),
      ]);
      setDetail(dRes);
      setPerformance(pRes);
      if (!renewEndDate) {
        const nextYr = new Date(dRes.end_date);
        nextYr.setFullYear(nextYr.getFullYear() + 1);
        setRenewEndDate(nextYr.toISOString().slice(0, 10));
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadDetail();
  }, [contractId]);

  const handleAction = async (path: string, body?: object) => {
    setError(null);
    try {
      await apiRequest(`/contracts/${contractId}${path}`, {
        method: "POST",
        body: body ? JSON.stringify(body) : undefined,
      });
      await loadDetail();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleAddVersion = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!versionSummary.trim()) return;
    await handleAction("/versions", { change_summary: versionSummary.trim() });
    setVersionSummary("");
  };

  const handleAddDocument = async (e: React.FormEvent) => {
    e.preventDefault();
    await handleAction("/documents", docForm);
    setDocForm({ title: "", file_name: "", document_type: "msa" });
  };

  const handleAddSla = async (e: React.FormEvent) => {
    e.preventDefault();
    await handleAction("/slas", {
      metric_name: slaForm.metric_name.trim(),
      metric_type: "on_time_delivery",
      target_value: slaForm.target_value,
      comparator: "gte",
      unit: "pct",
    });
    setSlaForm({ metric_name: "", target_value: "95.00" });
  };

  const handleRenew = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const renewed = await apiRequest<ContractDetail>(`/contracts/${contractId}/renew`, {
        method: "POST",
        body: JSON.stringify({ new_end_date: renewEndDate }),
      });
      navigate(`/contracts/${renewed.id}`);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  if (loading) {
    return <div className="p-6 text-sm text-slate-500">Loading contract workspace...</div>;
  }

  if (!detail) {
    return (
      <div className="p-6 text-sm text-red-700">
        {error ?? "Contract not found."} <Link to="/contracts" className="underline">Back to Contracts</Link>
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title={`${detail.contract_number} — ${detail.title}`}
        subtitle={`Version v${detail.version_number} · Category: ${detail.category} · Term: ${detail.start_date} to ${detail.end_date}`}
        actions={
          <div className="flex flex-wrap gap-2">
            {canWrite && (detail.approval_status === "draft" || detail.approval_status === "rejected") && (
              <button
                type="button"
                onClick={() => void handleAction("/submit")}
                className="rounded bg-slate-800 px-3 py-1.5 text-xs font-medium text-white"
              >
                Submit for Approval
              </button>
            )}
            {canApprove && detail.approval_status === "pending_approval" && (
              <>
                <button
                  type="button"
                  onClick={() => void handleAction("/approve", { decision_notes: "Approved in workspace" })}
                  className="rounded bg-emerald-700 px-3 py-1.5 text-xs font-medium text-white"
                >
                  Approve & Activate
                </button>
                <button
                  type="button"
                  onClick={() => void handleAction("/reject", { reason: "Terms require revision" })}
                  className="rounded bg-red-700 px-3 py-1.5 text-xs font-medium text-white"
                >
                  Reject
                </button>
              </>
            )}
          </div>
        }
      />

      {error && (
        <div className="mb-4 rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="mb-5 grid grid-cols-1 gap-4 sm:grid-cols-4">
        <KpiCard label="Contract Value" value={`${detail.currency} ${Number(detail.contract_value).toLocaleString()}`} />
        <KpiCard label="Approval Status" value={detail.approval_status} />
        <KpiCard
          label="SLA Compliance"
          value={performance ? `${performance.compliance_rate_pct.toFixed(1)}%` : "—"}
          accent={performance && performance.breach_count > 0 ? "warning" : "success"}
        />
        <KpiCard
          label="Risk Classification"
          value={detail.risk_level.toUpperCase()}
          accent={detail.risk_level === "high" || detail.risk_level === "critical" ? "danger" : "default"}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="space-y-4">
          <div className="rounded-md border border-slate-200 bg-white p-4">
            <h3 className="mb-2 text-sm font-semibold text-slate-800">
              Versions ({detail.versions.length})
            </h3>
            <ul className="mb-3 divide-y divide-slate-100 text-xs">
              {detail.versions.map((v) => (
                <li key={v.id} className="py-1.5">
                  <span className="font-semibold text-slate-900">v{v.version_number}</span>: {v.change_summary}
                </li>
              ))}
            </ul>
            {canWrite && (
              <form onSubmit={handleAddVersion} className="flex gap-2">
                <input
                  type="text"
                  required
                  placeholder="Amendment summary..."
                  value={versionSummary}
                  onChange={(e) => setVersionSummary(e.target.value)}
                  className="flex-1 rounded border border-slate-300 px-2.5 py-1 text-xs"
                />
                <button type="submit" className="rounded bg-brand-600 px-3 py-1 text-xs font-medium text-white">
                  Add Version
                </button>
              </form>
            )}
          </div>

          <div className="rounded-md border border-slate-200 bg-white p-4">
            <h3 className="mb-2 text-sm font-semibold text-slate-800">
              Contract Documents ({detail.documents.length})
            </h3>
            <ul className="mb-3 divide-y divide-slate-100 text-xs">
              {detail.documents.map((d) => (
                <li key={d.id} className="flex justify-between py-1.5">
                  <span className="font-medium text-slate-800">{d.title}</span>
                  <span className="text-slate-500">{d.file_name}</span>
                </li>
              ))}
            </ul>
            {canWrite && (
              <form onSubmit={handleAddDocument} className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                <input
                  type="text"
                  required
                  placeholder="Document Title"
                  value={docForm.title}
                  onChange={(e) => setDocForm((p) => ({ ...p, title: e.target.value }))}
                  className="rounded border border-slate-300 px-2 py-1 text-xs"
                />
                <input
                  type="text"
                  required
                  placeholder="filename.pdf"
                  value={docForm.file_name}
                  onChange={(e) => setDocForm((p) => ({ ...p, file_name: e.target.value }))}
                  className="rounded border border-slate-300 px-2 py-1 text-xs"
                />
                <button type="submit" className="rounded bg-slate-800 px-3 py-1 text-xs font-medium text-white">
                  Attach Doc
                </button>
              </form>
            )}
          </div>
        </div>

        <div className="space-y-4">
          <div className="rounded-md border border-slate-200 bg-white p-4">
            <h3 className="mb-2 text-sm font-semibold text-slate-800">
              SLA Definitions ({detail.slas.length}) & Audit History ({detail.audit_events.length})
            </h3>
            <ul className="mb-3 divide-y divide-slate-100 text-xs">
              {detail.slas.map((s) => (
                <li key={s.id} className="flex justify-between py-1.5">
                  <span>{s.metric_name}</span>
                  <StatusBadge status={`${s.comparator} ${s.target_value} ${s.unit}`} tone="info" />
                </li>
              ))}
            </ul>
            {canWrite && (
              <form onSubmit={handleAddSla} className="mb-4 flex gap-2">
                <input
                  type="text"
                  required
                  placeholder="SLA Metric Name"
                  value={slaForm.metric_name}
                  onChange={(e) => setSlaForm((p) => ({ ...p, metric_name: e.target.value }))}
                  className="flex-1 rounded border border-slate-300 px-2 py-1 text-xs"
                />
                <input
                  type="number"
                  step="0.01"
                  required
                  value={slaForm.target_value}
                  onChange={(e) => setSlaForm((p) => ({ ...p, target_value: e.target.value }))}
                  className="w-24 rounded border border-slate-300 px-2 py-1 text-xs"
                />
                <button type="submit" className="rounded bg-brand-600 px-3 py-1 text-xs font-medium text-white">
                  Add SLA
                </button>
              </form>
            )}

            {canWrite && detail.status !== "renewed" && (
              <form onSubmit={handleRenew} className="border-t border-slate-200 pt-3">
                <div className="mb-1.5 text-xs font-semibold text-slate-700">Renew Contract Term</div>
                <div className="flex gap-2">
                  <input
                    type="date"
                    required
                    value={renewEndDate}
                    onChange={(e) => setRenewEndDate(e.target.value)}
                    className="rounded border border-slate-300 px-2 py-1 text-xs"
                  />
                  <button type="submit" className="rounded bg-emerald-700 px-3 py-1 text-xs font-medium text-white">
                    Create Renewal Contract
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
