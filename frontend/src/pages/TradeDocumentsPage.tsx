import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse } from "../types/api";
import type { TradeDocument, TradeShipment } from "../types/enterprise";

export const TradeDocumentsPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("trade:write");

  const [docs, setDocs] = useState<TradeDocument[]>([]);
  const [shipments, setShipments] = useState<TradeShipment[]>([]);
  const [docTypeFilter, setDocTypeFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState({
    trade_shipment_id: "",
    document_type: "commercial_invoice",
    document_number: "",
    issuer_name: "",
    file_uri: "",
  });

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = docTypeFilter ? `?document_type=${docTypeFilter}` : "";
      const [dRes, sRes] = await Promise.all([
        apiRequest<TradeDocument[]>(`/trade/documents${qs}`),
        apiRequest<PaginatedResponse<TradeShipment>>("/trade/shipments?page=1&page_size=50"),
      ]);
      setDocs(dRes);
      setShipments(sRes.items);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, [docTypeFilter]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.trade_shipment_id) return;
    setError(null);
    try {
      await apiRequest(`/trade/shipments/${form.trade_shipment_id}/documents`, {
        method: "POST",
        body: JSON.stringify({
          document_type: form.document_type,
          document_number: form.document_number,
          issuer_name: form.issuer_name || null,
          file_uri: form.file_uri || null,
        }),
      });
      setForm((prev) => ({ ...prev, document_number: "", issuer_name: "", file_uri: "" }));
      await loadData();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleVerify = async (docId: string) => {
    setError(null);
    try {
      await apiRequest(`/trade/documents/${docId}/verify`, { method: "POST" });
      await loadData();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const cols: ColumnDef<TradeDocument>[] = [
    {
      key: "document_number",
      header: "Document #",
      render: (d) => <span className="font-mono text-xs font-semibold">{d.document_number}</span>,
    },
    { key: "document_type", header: "Type", render: (d) => <span className="text-xs">{d.document_type}</span> },
    { key: "issuer_name", header: "Issuer", render: (d) => <span className="text-xs">{d.issuer_name || "—"}</span> },
    {
      key: "verified",
      header: "Verification",
      render: (d) => <StatusBadge status={d.verified ? "verified" : "pending"} tone={d.verified ? "success" : "warning"} />,
    },
    {
      key: "actions",
      header: "Action",
      render: (d) =>
        canWrite && !d.verified ? (
          <button
            onClick={() => void handleVerify(d.id)}
            className="rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700"
          >
            Verify
          </button>
        ) : null,
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Trade & Customs Documentation"
        subtitle="Manage commercial invoices, packing lists, certificates of origin, and shipping bills."
        actions={
          <Link
            to="/import-export"
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Import / Export Dossiers
          </Link>
        }
      />

      {error && (
        <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-4">
          <div className="rounded-lg border border-slate-200 bg-white p-3">
            <select
              value={docTypeFilter}
              onChange={(e) => setDocTypeFilter(e.target.value)}
              className="rounded border border-slate-300 px-3 py-1.5 text-xs"
            >
              <option value="">All Document Types</option>
              <option value="commercial_invoice">Commercial Invoice</option>
              <option value="packing_list">Packing List</option>
              <option value="certificate_of_origin">Certificate of Origin</option>
              <option value="bill_of_lading">Bill of Lading</option>
            </select>
          </div>
          <DataTable
            columns={cols}
            rows={docs}
            rowKey={(d) => d.id}
            loading={loading}
            emptyMessage="No trade documents logged."
          />
        </div>

        {canWrite && (
          <form onSubmit={handleAdd} className="h-fit space-y-3 rounded-lg border border-slate-200 bg-white p-4">
            <h2 className="text-sm font-semibold text-slate-900">Attach Trade Document</h2>
            <select
              required
              value={form.trade_shipment_id}
              onChange={(e) => setForm({ ...form, trade_shipment_id: e.target.value })}
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            >
              <option value="">Select Trade Dossier...</option>
              {shipments.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.trade_number} ({s.origin_country} {"->"} {s.destination_country})
                </option>
              ))}
            </select>
            <select
              value={form.document_type}
              onChange={(e) => setForm({ ...form, document_type: e.target.value })}
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            >
              <option value="commercial_invoice">Commercial Invoice</option>
              <option value="packing_list">Packing List</option>
              <option value="certificate_of_origin">Certificate of Origin</option>
              <option value="bill_of_lading">Bill of Lading</option>
              <option value="export_license">Export License</option>
            </select>
            <input
              required
              value={form.document_number}
              onChange={(e) => setForm({ ...form, document_number: e.target.value })}
              placeholder="Document # (e.g. CI-2026-10)"
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <input
              value={form.issuer_name}
              onChange={(e) => setForm({ ...form, issuer_name: e.target.value })}
              placeholder="Issuer Name"
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <button type="submit" className="w-full rounded bg-brand-600 px-3 py-2 text-xs font-semibold text-white">
              Upload Reference
            </button>
          </form>
        )}
      </div>
    </div>
  );
};
