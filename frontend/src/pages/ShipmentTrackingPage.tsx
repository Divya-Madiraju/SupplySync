import React, { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { apiRequest, ApiError } from "../api/client";
import { RouteCoordinateMap, type MapPoint } from "../components/logistics/RouteCoordinateMap";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse } from "../types/api";
import type { Shipment, ShipmentTrackingSummary } from "../types/logistics";

export const ShipmentTrackingPage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const { hasPermission } = useAuth();
  const [shipments, setShipments] = useState<Shipment[]>([]);
  const [selectedId, setSelectedId] = useState(searchParams.get("shipmentId") ?? "");
  const [tracking, setTracking] = useState<ShipmentTrackingSummary | null>(null);
  const [locationInput, setLocationInput] = useState("");
  const [eventType, setEventType] = useState("checkpoint");
  const [error, setError] = useState<string | null>(null);

  const loadList = useCallback(async () => {
    try {
      const res = await apiRequest<PaginatedResponse<Shipment>>("/shipments?page=1&page_size=50");
      setShipments(res.items);
      if (!selectedId && res.items.length > 0) {
        setSelectedId(res.items[0].id);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load shipments");
    }
  }, [selectedId]);

  const loadTracking = useCallback(async (id: string) => {
    if (!id) return;
    try {
      const summary = await apiRequest<ShipmentTrackingSummary>(`/shipments/${id}/tracking`);
      setTracking(summary);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load tracking timeline");
    }
  }, []);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  useEffect(() => {
    if (selectedId) {
      setSearchParams({ shipmentId: selectedId });
      void loadTracking(selectedId);
    }
  }, [selectedId, loadTracking, setSearchParams]);

  const handleManualEvent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedId) return;
    try {
      await apiRequest(`/shipments/${selectedId}/tracking-events`, {
        method: "POST",
        body: JSON.stringify({
          event_type: eventType,
          location_name: locationInput,
          source: "manual",
        }),
      });
      setLocationInput("");
      await loadTracking(selectedId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to record tracking event");
    }
  };

  const handleSimulateGps = async () => {
    if (!selectedId) return;
    try {
      await apiRequest(`/shipments/${selectedId}/simulate-gps`, {
        method: "POST",
        body: JSON.stringify({ progress_pct: 55, delay_minutes: 0 }),
      });
      await loadTracking(selectedId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Simulation failed");
    }
  };

  const mapPoints: MapPoint[] = [];
  if (tracking) {
    const s = tracking.shipment;
    mapPoints.push({
      label: s.origin_name,
      lat: s.origin_lat ?? 40.7128,
      lng: s.origin_lng ?? -74.006,
      kind: "origin",
    });
    tracking.events.forEach((ev) => {
      if (ev.latitude != null && ev.longitude != null) {
        mapPoints.push({
          label: ev.location_name,
          lat: ev.latitude,
          lng: ev.longitude,
          kind: ev.is_simulated ? "simulated_gps" : "waypoint",
        });
      }
    });
    mapPoints.push({
      label: s.destination_name,
      lat: s.destination_lat ?? 41.8781,
      lng: s.destination_lng ?? -87.6298,
      kind: "destination",
    });
  }

  return (
    <div>
      <PageHeader
        title="Shipment Tracking & Telemetry"
        subtitle="Chronological tracking milestones, delay alerts, and clearly labeled simulated GPS checkpoints"
      />

      {error && (
        <div className="mb-4 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </div>
      )}

      <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-md border border-slate-200 bg-white p-3">
        <select
          value={selectedId}
          onChange={(e) => setSelectedId(e.target.value)}
          className="w-80 rounded border border-slate-300 px-3 py-1.5 text-sm"
        >
          {shipments.map((s) => (
            <option key={s.id} value={s.id}>
              {s.shipment_number} — {s.origin_name} → {s.destination_name}
            </option>
          ))}
        </select>
        {hasPermission("shipments:write") && selectedId && (
          <button
            type="button"
            onClick={() => void handleSimulateGps()}
            className="rounded border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-800 hover:bg-amber-100"
          >
            Record Simulated GPS Checkpoint
          </button>
        )}
      </div>

      {tracking && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-4 rounded-md border border-slate-200 bg-white p-4 text-xs">
            <div>
              <div className="text-slate-500">Status</div>
              <div className="mt-1">
                <StatusBadge status={tracking.shipment.status} />
              </div>
            </div>
            <div>
              <div className="text-slate-500">Latest Location</div>
              <div className="mt-1 font-semibold text-slate-900">
                {tracking.latest_location ?? "Origin"}
              </div>
            </div>
            <div>
              <div className="text-slate-500">Delay Flag</div>
              <div className="mt-1">
                <StatusBadge
                  status={tracking.is_delayed ? `Delayed (${tracking.total_delay_minutes}m)` : "On Schedule"}
                  tone={tracking.is_delayed ? "danger" : "success"}
                />
              </div>
            </div>
            <div>
              <div className="text-slate-500">Telemetry Source</div>
              <div className="mt-1">
                <StatusBadge
                  status={tracking.contains_simulated_gps ? "Contains Simulated GPS" : "Manual Scans"}
                  tone={tracking.contains_simulated_gps ? "warning" : "info"}
                />
              </div>
            </div>
          </div>

          <RouteCoordinateMap
            points={mapPoints}
            caption={
              tracking.contains_simulated_gps
                ? "Includes simulated GPS telemetry (not live hardware feed)"
                : "Planned corridor endpoints"
            }
          />

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="rounded-md border border-slate-200 bg-white p-4 lg:col-span-2">
              <h2 className="mb-3 text-sm font-semibold text-slate-800">
                Event Timeline ({tracking.events.length})
              </h2>
              <ul className="space-y-2.5 text-xs">
                {tracking.events.map((ev) => (
                  <li key={ev.id} className="flex items-start justify-between border-b border-slate-100 pb-2">
                    <div>
                      <div className="font-semibold text-slate-900">
                        {ev.location_name} ({ev.event_type})
                      </div>
                      <div className="text-slate-500">
                        {new Date(ev.event_timestamp).toLocaleString()} · Source: {ev.source}
                      </div>
                    </div>
                    <StatusBadge
                      status={ev.is_simulated ? "Simulated GPS" : ev.status_snapshot}
                      tone={ev.is_simulated ? "warning" : "info"}
                    />
                  </li>
                ))}
              </ul>
            </div>

            {hasPermission("shipments:write") && (
              <div className="h-fit rounded-md border border-slate-200 bg-white p-4">
                <h2 className="mb-3 text-sm font-semibold text-slate-800">Log Manual Checkpoint</h2>
                <form onSubmit={handleManualEvent} className="space-y-2.5">
                  <select
                    value={eventType}
                    onChange={(e) => setEventType(e.target.value)}
                    className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  >
                    <option value="dispatched">Dispatched</option>
                    <option value="checkpoint">In-Transit Checkpoint</option>
                    <option value="hub_arrival">Hub Arrival</option>
                    <option value="out_for_delivery">Out for Delivery</option>
                    <option value="delivered">Delivered</option>
                    <option value="delay_reported">Delay Reported</option>
                  </select>
                  <input
                    type="text"
                    required
                    value={locationInput}
                    onChange={(e) => setLocationInput(e.target.value)}
                    placeholder="Checkpoint location..."
                    className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                  <button
                    type="submit"
                    className="w-full rounded bg-brand-600 px-3 py-2 text-sm font-medium text-white"
                  >
                    Record Event
                  </button>
                </form>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
