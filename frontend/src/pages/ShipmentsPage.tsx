import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest, ApiError } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, PaginationMeta } from "../types/api";
import type { Shipment } from "../types/logistics";

export const ShipmentsPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const [shipments, setShipments] = useState<Shipment[]>([]);
  const [meta, setMeta] = useState<PaginationMeta | undefined>();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [originName, setOriginName] = useState("");
  const [destinationName, setDestinationName] = useState("");
  const [carrierName, setCarrierName] = useState("");
  const [priority, setPriority] = useState("normal");

  const loadShipments = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: String(page), page_size: "15" });
      if (search.trim()) params.set("search", search.trim());
      if (statusFilter) params.set("status", statusFilter);
      const res = await apiRequest<PaginatedResponse<Shipment>>(`/shipments?${params.toString()}`);
      setShipments(res.items);
      setMeta(res.meta);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load shipments");
    } finally {
      setLoading(false);
    }
  }, [page, search, statusFilter]);

  useEffect(() => {
    void loadShipments();
  }, [loadShipments]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest<Shipment>("/shipments", {
        method: "POST",
        body: JSON.stringify({
          origin_name: originName,
          destination_name: destinationName,
          carrier_name: carrierName || null,
          priority,
        }),
      });
      setOriginName("");
      setDestinationName("");
      setCarrierName("");
      await loadShipments();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create shipment");
    }
  };

  const columns: ColumnDef<Shipment>[] = [
    {
      key: "shipment_number",
      header: "Shipment ID",
      render: (s) => (
        <Link
          to={`/shipments/${s.id}`}
          className="font-mono text-xs font-semibold text-brand-700 hover:underline"
        >
          {s.shipment_number}
        </Link>
      ),
    },
    {
      key: "corridor",
      header: "Origin -> Destination",
      render: (s) => (
        <div>
          <div className="font-medium text-slate-900">
            {s.origin_name} → {s.destination_name}
          </div>
          <div className="text-xs text-slate-500">
            Carrier: {s.carrier_name ?? "Unassigned"} · {s.items.length} line(s)
          </div>
        </div>
      ),
    },
    {
      key: "priority",
      header: "Priority",
      render: (s) => <StatusBadge status={s.priority} />,
    },
    {
      key: "status",
      header: "Status",
      render: (s) => <StatusBadge status={s.status} />,
    },
    {
      key: "actions",
      header: "Tracking",
      render: (s) => (
        <Link
          to={`/tracking?shipmentId=${s.id}`}
          className="text-xs font-medium text-brand-700 hover:underline"
        >
          Track Timeline
        </Link>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Shipment Management"
        subtitle="End-to-end freight shipments, documents, milestones, and exception monitoring"
      />

      {error && (
        <div className="mb-4 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </div>
      )}

      <div className="mb-4 flex flex-wrap items-center gap-3 rounded-md border border-slate-200 bg-white p-3">
        <input
          type="text"
          value={search}
          onChange={(e) => {
            setPage(1);
            setSearch(e.target.value);
          }}
          placeholder="Search shipment ID, origin, destination..."
          className="w-64 rounded border border-slate-300 px-3 py-1.5 text-sm"
        />
        <select
          value={statusFilter}
          onChange={(e) => {
            setPage(1);
            setStatusFilter(e.target.value);
          }}
          className="rounded border border-slate-300 px-3 py-1.5 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="draft">Draft</option>
          <option value="allocated">Allocated</option>
          <option value="dispatched">Dispatched</option>
          <option value="in_transit">In Transit</option>
          <option value="delayed">Delayed</option>
          <option value="delivered">Delivered</option>
        </select>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <DataTable
            columns={columns}
            rows={shipments}
            rowKey={(s) => s.id}
            loading={loading}
            meta={meta}
            onPageChange={setPage}
            emptyMessage="No shipments registered yet."
          />
        </div>

        {hasPermission("shipments:write") && (
          <div className="h-fit rounded-md border border-slate-200 bg-white p-4 shadow-sm">
            <h2 className="mb-3 text-sm font-semibold text-slate-800">Register Shipment</h2>
            <form onSubmit={handleCreate} className="space-y-2.5">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Origin</label>
                <input
                  type="text"
                  required
                  value={originName}
                  onChange={(e) => setOriginName(e.target.value)}
                  placeholder="Port of Newark"
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Destination</label>
                <input
                  type="text"
                  required
                  value={destinationName}
                  onChange={(e) => setDestinationName(e.target.value)}
                  placeholder="Chicago Distribution Center"
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Carrier Name</label>
                <input
                  type="text"
                  value={carrierName}
                  onChange={(e) => setCarrierName(e.target.value)}
                  placeholder="Atlas Freight"
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Priority</label>
                <select
                  value={priority}
                  onChange={(e) => setPriority(e.target.value)}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                >
                  <option value="low">Low</option>
                  <option value="normal">Normal</option>
                  <option value="high">High</option>
                  <option value="urgent">Urgent</option>
                </select>
              </div>
              <button
                type="submit"
                className="w-full rounded bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700"
              >
                Create Shipment
              </button>
            </form>
          </div>
        )}
      </div>
    </div>
  );
};
