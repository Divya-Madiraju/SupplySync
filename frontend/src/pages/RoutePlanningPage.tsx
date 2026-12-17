import React, { useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { RouteCoordinateMap } from "../components/logistics/RouteCoordinateMap";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, PaginationMeta } from "../types/api";
import type { RoutePlan } from "../types/logistics";

interface OptimizationResult {
  route: RoutePlan;
  previous_distance_km: string;
  optimized_distance_km: string;
  distance_saved_km: string;
  previous_cost: string;
  optimized_cost: string;
  cost_saved: string;
  improvement_pct: number;
  algorithm_used: string;
  is_estimated_only: boolean;
}

export const RoutePlanningPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("fleet:write");

  const [routes, setRoutes] = useState<RoutePlan[]>([]);
  const [meta, setMeta] = useState<PaginationMeta | undefined>();
  const [page, setPage] = useState(1);
  const [selectedRoute, setSelectedRoute] = useState<RoutePlan | null>(null);
  const [lastOpt, setLastOpt] = useState<OptimizationResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState({
    route_code: "",
    name: "",
    origin_name: "Newark Distribution Hub",
    origin_lat: "40.7357",
    origin_lng: "-74.1724",
    destination_name: "Chicago Consolidation Center",
    destination_lat: "41.8781",
    destination_lng: "-87.6298",
    stop1_name: "Pittsburgh Cross-Dock",
    stop1_lat: "40.4406",
    stop1_lng: "-79.9959",
    stop2_name: "Columbus Hub",
    stop2_lat: "39.9612",
    stop2_lng: "-82.9988",
  });

  const loadRoutes = async (targetPage = page) => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<PaginatedResponse<RoutePlan>>(
        `/routes?page=${targetPage}&page_size=15`
      );
      setRoutes(res.items);
      setMeta(res.meta);
      if (res.items.length > 0 && !selectedRoute) {
        setSelectedRoute(res.items[0]);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadRoutes(page);
  }, [page]);

  const handleCreateRoute = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const stops = [];
      if (form.stop1_name.trim()) {
        stops.push({
          location_name: form.stop1_name.trim(),
          latitude: Number(form.stop1_lat),
          longitude: Number(form.stop1_lng),
          stop_type: "hub",
          demand_weight_kg: "1200",
        });
      }
      if (form.stop2_name.trim()) {
        stops.push({
          location_name: form.stop2_name.trim(),
          latitude: Number(form.stop2_lat),
          longitude: Number(form.stop2_lng),
          stop_type: "delivery",
          demand_weight_kg: "1500",
        });
      }
      const created = await apiRequest<RoutePlan>("/routes", {
        method: "POST",
        body: JSON.stringify({
          route_code: form.route_code.trim(),
          name: form.name.trim(),
          origin_name: form.origin_name.trim(),
          origin_lat: Number(form.origin_lat),
          origin_lng: Number(form.origin_lng),
          destination_name: form.destination_name.trim(),
          destination_lat: Number(form.destination_lat),
          destination_lng: Number(form.destination_lng),
          stops,
        }),
      });
      setSelectedRoute(created);
      setLastOpt(null);
      setForm((prev) => ({ ...prev, route_code: "", name: "" }));
      await loadRoutes(1);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleOptimize = async (routeId: string) => {
    setError(null);
    try {
      const res = await apiRequest<OptimizationResult>(`/routes/${routeId}/optimize`, {
        method: "POST",
      });
      setLastOpt(res);
      setSelectedRoute(res.route);
      await loadRoutes(page);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const columns: ColumnDef<RoutePlan>[] = [
    {
      key: "route",
      header: "Route",
      render: (r) => (
        <button
          type="button"
          onClick={() => {
            setSelectedRoute(r);
            setLastOpt(null);
          }}
          className="text-left"
        >
          <div className="font-semibold text-brand-700 hover:underline">{r.route_code}</div>
          <div className="text-xs text-slate-500">{r.name}</div>
        </button>
      ),
    },
    {
      key: "corridor",
      header: "Corridor & Stops",
      render: (r) => (
        <div className="text-xs">
          <div>
            {r.origin_name} → {r.destination_name}
          </div>
          <div className="text-slate-500">{r.stops.length} intermediate stops</div>
        </div>
      ),
    },
    {
      key: "distance",
      header: "Est. Distance",
      align: "right",
      render: (r) => `${Number(r.total_distance_km).toFixed(1)} km`,
    },
    {
      key: "cost",
      header: "Est. Cost",
      align: "right",
      render: (r) => `${r.currency} ${Number(r.estimated_cost).toFixed(2)}`,
    },
    {
      key: "opt",
      header: "Optimization",
      render: (r) => (
        <StatusBadge
          status={r.is_optimized ? "Optimized" : "Baseline"}
          tone={r.is_optimized ? "success" : "neutral"}
        />
      ),
    },
    {
      key: "action",
      header: "Action",
      align: "right",
      render: (r) =>
        canWrite ? (
          <button
            type="button"
            onClick={() => void handleOptimize(r.id)}
            className="rounded border border-brand-200 bg-brand-50 px-2 py-1 text-xs font-medium text-brand-700 hover:bg-brand-100"
          >
            Optimize Sequence
          </button>
        ) : null,
    },
  ];

  return (
    <div>
      <PageHeader
        title="Route Planning & Optimization"
        subtitle="Multi-stop route corridors, Haversine distance estimation, and offline TSP 2-opt sequencing (non-live traffic estimates)"
      />

      {error && (
        <div className="mb-4 rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <DataTable
            columns={columns}
            rows={routes}
            rowKey={(r) => r.id}
            loading={loading}
            emptyMessage="No route plans created yet."
            meta={meta}
            onPageChange={setPage}
          />

          {selectedRoute && (
            <div className="space-y-4">
              <div className="rounded-md border border-slate-200 bg-white p-4">
                <div className="mb-2 flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-slate-900">
                    Corridor Preview: {selectedRoute.route_code} — {selectedRoute.name}
                  </h3>
                  <StatusBadge status="Offline Estimate (Non-Live Traffic)" tone="info" />
                </div>
                <RouteCoordinateMap
                  points={[
                    {
                      label: `Origin: ${selectedRoute.origin_name}`,
                      lat: selectedRoute.origin_lat,
                      lng: selectedRoute.origin_lng,
                      kind: "origin",
                    },
                    ...selectedRoute.stops.map((st, idx) => ({
                      label: `#${idx + 1} ${st.location_name}`,
                      lat: st.latitude,
                      lng: st.longitude,
                      kind: "waypoint" as const,
                    })),
                    {
                      label: `Dest: ${selectedRoute.destination_name}`,
                      lat: selectedRoute.destination_lat,
                      lng: selectedRoute.destination_lng,
                      kind: "destination",
                    },
                  ]}
                />
              </div>

              {lastOpt && (
                <div className="rounded-md border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-900">
                  <div className="font-semibold">
                    Optimization Applied ({lastOpt.algorithm_used})
                  </div>
                  <div className="mt-1">
                    Distance reduced from {lastOpt.previous_distance_km} km to{" "}
                    {lastOpt.optimized_distance_km} km (saved {lastOpt.distance_saved_km} km /{" "}
                    {lastOpt.improvement_pct.toFixed(1)}%), estimated cost savings: $
                    {lastOpt.cost_saved}.
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        <div className="h-fit rounded-md border border-slate-200 bg-white p-4">
          <h2 className="mb-3 text-sm font-semibold text-slate-800">Create Multi-Stop Route</h2>
          {canWrite ? (
            <form onSubmit={handleCreateRoute} className="space-y-2.5 text-xs">
              <input
                type="text"
                required
                placeholder="Route Code (e.g. RT-MW-01)"
                value={form.route_code}
                onChange={(e) => setForm((p) => ({ ...p, route_code: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              />
              <input
                type="text"
                required
                placeholder="Corridor Name"
                value={form.name}
                onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              />
              <div className="pt-1 font-semibold text-slate-700">Origin</div>
              <input
                type="text"
                required
                value={form.origin_name}
                onChange={(e) => setForm((p) => ({ ...p, origin_name: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2 py-1 text-xs"
              />
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="number"
                  step="0.0001"
                  required
                  value={form.origin_lat}
                  onChange={(e) => setForm((p) => ({ ...p, origin_lat: e.target.value }))}
                  className="rounded border border-slate-300 px-2 py-1 text-xs"
                />
                <input
                  type="number"
                  step="0.0001"
                  required
                  value={form.origin_lng}
                  onChange={(e) => setForm((p) => ({ ...p, origin_lng: e.target.value }))}
                  className="rounded border border-slate-300 px-2 py-1 text-xs"
                />
              </div>

              <div className="pt-1 font-semibold text-slate-700">Stop #1</div>
              <input
                type="text"
                value={form.stop1_name}
                onChange={(e) => setForm((p) => ({ ...p, stop1_name: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2 py-1 text-xs"
              />
              <div className="pt-1 font-semibold text-slate-700">Stop #2</div>
              <input
                type="text"
                value={form.stop2_name}
                onChange={(e) => setForm((p) => ({ ...p, stop2_name: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2 py-1 text-xs"
              />

              <div className="pt-1 font-semibold text-slate-700">Destination</div>
              <input
                type="text"
                required
                value={form.destination_name}
                onChange={(e) => setForm((p) => ({ ...p, destination_name: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2 py-1 text-xs"
              />
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="number"
                  step="0.0001"
                  required
                  value={form.destination_lat}
                  onChange={(e) => setForm((p) => ({ ...p, destination_lat: e.target.value }))}
                  className="rounded border border-slate-300 px-2 py-1 text-xs"
                />
                <input
                  type="number"
                  step="0.0001"
                  required
                  value={form.destination_lng}
                  onChange={(e) => setForm((p) => ({ ...p, destination_lng: e.target.value }))}
                  className="rounded border border-slate-300 px-2 py-1 text-xs"
                />
              </div>

              <button
                type="submit"
                className="mt-2 w-full rounded bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700"
              >
                Plan Route
              </button>
            </form>
          ) : (
            <p className="text-xs text-slate-500">
              Requires <code>fleet:write</code> permission to create or optimize routes.
            </p>
          )}
        </div>
      </div>
    </div>
  );
};
