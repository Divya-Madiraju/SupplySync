import React, { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { apiRequest, ApiError } from "../api/client";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { Shipment, ShipmentException, ShipmentMilestone } from "../types/logistics";

export const ShipmentDetailsPage: React.FC = () => {
  const { shipmentId } = useParams<{ shipmentId: string }>();
  const { hasPermission } = useAuth();
  const [shipment, setShipment] = useState<Shipment | null>(null);
  const [milestones, setMilestones] = useState<ShipmentMilestone[]>([]);
  const [exceptions, setExceptions] = useState<ShipmentException[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [milestoneName, setMilestoneName] = useState("");
  const [excDesc, setExcDesc] = useState("");

  const loadDetail = useCallback(async () => {
    if (!shipmentId) return;
    setLoading(true);
    try {
      const [s, m, ex] = await Promise.all([
        apiRequest<Shipment>(`/shipments/${shipmentId}`),
        apiRequest<ShipmentMilestone[]>(`/shipments/${shipmentId}/milestones`),
        apiRequest<ShipmentException[]>(`/shipments/${shipmentId}/exceptions`),
      ]);
      setShipment(s);
      setMilestones(m);
      setExceptions(ex);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load shipment details");
    } finally {
      setLoading(false);
    }
  }, [shipmentId]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  const handleAddMilestone = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!shipmentId) return;
    try {
      await apiRequest<ShipmentMilestone>(`/shipments/${shipmentId}/milestones`, {
        method: "POST",
        body: JSON.stringify({
          sequence_order: milestones.length + 1,
          milestone_name: milestoneName,
          milestone_type: "checkpoint",
        }),
      });
      setMilestoneName("");
      await loadDetail();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to add milestone");
    }
  };

  const handleReportException = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!shipmentId) return;
    try {
      await apiRequest<ShipmentException>(`/shipments/${shipmentId}/exceptions`, {
        method: "POST",
        body: JSON.stringify({
          exception_type: "carrier_delay",
          severity: "high",
          description: excDesc,
        }),
      });
      setExcDesc("");
      await loadDetail();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to report exception");
    }
  };

  if (loading) {
    return <div className="text-sm text-slate-500">Loading shipment details...</div>;
  }

  if (!shipment) {
    return <div className="text-sm text-rose-600">{error ?? "Shipment not found."}</div>;
  }

  return (
    <div>
      <PageHeader
        title={`Shipment ${shipment.shipment_number}`}
        subtitle={`${shipment.origin_name} → ${shipment.destination_name}`}
        actions={
          <div className="flex items-center gap-2">
            <StatusBadge status={shipment.status} />
            <Link
              to={`/tracking?shipmentId=${shipment.id}`}
              className="rounded bg-brand-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-brand-700"
            >
              Open Live Tracking
            </Link>
          </div>
        }
      />

      {error && (
        <div className="mb-4 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-md border border-slate-200 bg-white p-4 shadow-sm">
          <h2 className="mb-3 text-sm font-semibold text-slate-800">
            Milestones ({milestones.length})
          </h2>
          <ul className="mb-4 space-y-2 text-xs">
            {milestones.map((m) => (
              <li key={m.id} className="flex items-center justify-between border-b border-slate-100 pb-1.5">
                <span>
                  #{m.sequence_order} {m.milestone_name}
                </span>
                <StatusBadge status={m.status} />
              </li>
            ))}
          </ul>
          {hasPermission("shipments:write") && (
            <form onSubmit={handleAddMilestone} className="flex gap-2">
              <input
                type="text"
                required
                value={milestoneName}
                onChange={(e) => setMilestoneName(e.target.value)}
                placeholder="Add milestone (e.g. Customs Cleared)"
                className="flex-1 rounded border border-slate-300 px-2.5 py-1.5 text-xs"
              />
              <button
                type="submit"
                className="rounded bg-slate-800 px-3 py-1.5 text-xs font-medium text-white"
              >
                Add
              </button>
            </form>
          )}
        </div>

        <div className="rounded-md border border-slate-200 bg-white p-4 shadow-sm">
          <h2 className="mb-3 text-sm font-semibold text-slate-800">
            Exceptions ({exceptions.length})
          </h2>
          <ul className="mb-4 space-y-2 text-xs">
            {exceptions.map((ex) => (
              <li key={ex.id} className="flex items-center justify-between border-b border-slate-100 pb-1.5">
                <span>
                  <strong>{ex.exception_type}:</strong> {ex.description}
                </span>
                <StatusBadge status={ex.status} />
              </li>
            ))}
          </ul>
          {hasPermission("shipments:write") && (
            <form onSubmit={handleReportException} className="flex gap-2">
              <input
                type="text"
                required
                value={excDesc}
                onChange={(e) => setExcDesc(e.target.value)}
                placeholder="Report delay or exception..."
                className="flex-1 rounded border border-slate-300 px-2.5 py-1.5 text-xs"
              />
              <button
                type="submit"
                className="rounded bg-rose-600 px-3 py-1.5 text-xs font-medium text-white"
              >
                Report
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
};
