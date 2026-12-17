import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { apiRequest } from "../api/client";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { QualityInspection } from "../types/enterprise";

export const InspectionDetailsPage: React.FC = () => {
  const { inspectionId } = useParams<{ inspectionId: string }>();
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("quality:write");

  const [inspection, setInspection] = useState<QualityInspection | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [defectForm, setDefectForm] = useState({
    defect_code: "",
    category: "functional",
    severity: "major",
    affected_quantity: "1",
    description: "",
  });
  const [capaForm, setCapaForm] = useState({
    title: "",
    action_plan: "",
    priority: "high",
  });

  const loadInspection = async () => {
    if (!inspectionId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<QualityInspection>(`/quality/inspections/${inspectionId}`);
      setInspection(res);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadInspection();
  }, [inspectionId]);

  const handleRecordDefect = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest(`/quality/inspections/${inspectionId}/defects`, {
        method: "POST",
        body: JSON.stringify({
          defect_code: defectForm.defect_code.trim(),
          category: defectForm.category,
          severity: defectForm.severity,
          affected_quantity: Number(defectForm.affected_quantity) || 1,
          description: defectForm.description.trim(),
        }),
      });
      setDefectForm({
        defect_code: "",
        category: "functional",
        severity: "major",
        affected_quantity: "1",
        description: "",
      });
      await loadInspection();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleCreateCapa = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inspection) return;
    setError(null);
    try {
      await apiRequest("/quality/capa", {
        method: "POST",
        body: JSON.stringify({
          inspection_id: inspection.id,
          supplier_id: inspection.supplier_id,
          title: capaForm.title.trim(),
          priority: capaForm.priority,
          action_plan: capaForm.action_plan.trim(),
        }),
      });
      setCapaForm({ title: "", action_plan: "", priority: "high" });
    } catch (err) {
      setError((err as Error).message);
    }
  };

  if (loading) {
    return <div className="p-6 text-sm text-slate-500">Loading inspection record...</div>;
  }

  if (!inspection) {
    return (
      <div className="p-6 text-sm text-red-700">
        {error ?? "Inspection not found."} <Link to="/quality" className="underline">Back to Quality</Link>
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title={`Inspection ${inspection.inspection_number}`}
        subtitle={`Type: ${inspection.inspection_type} · Lot: ${inspection.lot_number ?? "N/A"}`}
      />

      {error && (
        <div className="mb-4 rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="mb-5 grid grid-cols-1 gap-4 sm:grid-cols-4">
        <KpiCard label="Inspected Units" value={inspection.inspected_quantity} />
        <KpiCard label="Accepted Units" value={inspection.accepted_quantity} accent="success" />
        <KpiCard
          label="Rejected Units"
          value={inspection.rejected_quantity}
          accent={inspection.rejected_quantity > 0 ? "danger" : "default"}
        />
        <KpiCard label="Quality Score" value={`${Number(inspection.quality_score).toFixed(1)}%`} />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-md border border-slate-200 bg-white p-4">
          <h3 className="mb-2 text-sm font-semibold text-slate-800">
            Defects & Non-Conformances ({inspection.defects.length})
          </h3>
          <ul className="mb-4 divide-y divide-slate-100 text-xs">
            {inspection.defects.map((d) => (
              <li key={d.id} className="flex items-center justify-between py-2">
                <div>
                  <span className="font-semibold text-slate-900">{d.defect_code}</span> ({d.category}) —{" "}
                  {d.description}
                </div>
                <StatusBadge
                  status={`${d.severity} · ${d.non_conformance_status}`}
                  tone={d.severity === "critical" ? "danger" : "warning"}
                />
              </li>
            ))}
          </ul>

          {canWrite && (
            <form onSubmit={handleRecordDefect} className="space-y-2 border-t border-slate-200 pt-3 text-xs">
              <div className="font-semibold text-slate-700">Log Defect</div>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="text"
                  required
                  placeholder="Defect Code"
                  value={defectForm.defect_code}
                  onChange={(e) => setDefectForm((p) => ({ ...p, defect_code: e.target.value }))}
                  className="rounded border border-slate-300 px-2 py-1"
                />
                <select
                  value={defectForm.severity}
                  onChange={(e) => setDefectForm((p) => ({ ...p, severity: e.target.value }))}
                  className="rounded border border-slate-300 px-2 py-1"
                >
                  <option value="minor">Minor</option>
                  <option value="major">Major</option>
                  <option value="critical">Critical</option>
                </select>
              </div>
              <input
                type="text"
                required
                placeholder="Defect description"
                value={defectForm.description}
                onChange={(e) => setDefectForm((p) => ({ ...p, description: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2 py-1"
              />
              <button type="submit" className="rounded bg-brand-600 px-3 py-1 font-medium text-white">
                Record Defect
              </button>
            </form>
          )}
        </div>

        <div className="rounded-md border border-slate-200 bg-white p-4">
          <h3 className="mb-2 text-sm font-semibold text-slate-800">
            Checklist Items ({inspection.checklist_items.length})
          </h3>
          <ul className="mb-4 divide-y divide-slate-100 text-xs">
            {inspection.checklist_items.map((c) => (
              <li key={c.id} className="flex items-center justify-between py-1.5">
                <span>{c.criterion_name}</span>
                <StatusBadge status={c.passed ? "PASS" : "FAIL"} tone={c.passed ? "success" : "danger"} />
              </li>
            ))}
          </ul>

          {canWrite && (
            <form onSubmit={handleCreateCapa} className="space-y-2 border-t border-slate-200 pt-3 text-xs">
              <div className="font-semibold text-slate-700">Issue Corrective Action (CAPA)</div>
              <input
                type="text"
                required
                placeholder="CAPA Title"
                value={capaForm.title}
                onChange={(e) => setCapaForm((p) => ({ ...p, title: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2 py-1"
              />
              <input
                type="text"
                required
                placeholder="Corrective action plan..."
                value={capaForm.action_plan}
                onChange={(e) => setCapaForm((p) => ({ ...p, action_plan: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2 py-1"
              />
              <button type="submit" className="rounded bg-slate-800 px-3 py-1 font-medium text-white">
                Issue CAPA
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
};
