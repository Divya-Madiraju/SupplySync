import React, { useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, PaginationMeta } from "../types/api";
import type { Driver, FleetAssignment, Vehicle } from "../types/logistics";

interface FleetUtilization {
  total_vehicles: number;
  available_vehicles: number;
  assigned_vehicles: number;
  maintenance_vehicles: number;
  utilization_pct: number;
  total_drivers: number;
  available_drivers: number;
  on_duty_drivers: number;
  active_assignments: number;
}

interface VehicleCosts {
  vehicle_id: string;
  registration_number: string;
  total_maintenance_cost: string;
  total_fuel_cost: string;
  total_operating_cost: string;
  total_fuel_liters: string;
  maintenance_count: number;
  fuel_fill_count: number;
}

const vehicleTone = (s: string) => {
  if (s === "available") return "success";
  if (s === "assigned") return "info";
  if (s === "maintenance") return "warning";
  return "danger";
};

export const FleetPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("fleet:write");

  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [assignments, setAssignments] = useState<FleetAssignment[]>([]);
  const [utilization, setUtilization] = useState<FleetUtilization | null>(null);
  const [meta, setMeta] = useState<PaginationMeta | undefined>();
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedCost, setSelectedCost] = useState<VehicleCosts | null>(null);
  const [vehicleForm, setVehicleForm] = useState({
    registration_number: "",
    make: "",
    model: "",
    year: "2025",
    capacity_weight_kg: "18000",
    capacity_volume_cbm: "65",
    odometer_km: "12000",
  });
  const [assignForm, setAssignForm] = useState({
    vehicle_id: "",
    driver_id: "",
    notes: "",
  });

  const loadData = async (targetPage = page, st = statusFilter) => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams({ page: String(targetPage), page_size: "15" });
      if (st) qs.set("status", st);
      const [vehRes, utilRes, drvRes, asnRes] = await Promise.all([
        apiRequest<PaginatedResponse<Vehicle>>(`/fleet/vehicles?${qs}`),
        apiRequest<FleetUtilization>("/fleet/utilization"),
        apiRequest<PaginatedResponse<Driver>>("/fleet/drivers?page=1&page_size=50"),
        apiRequest<FleetAssignment[]>("/fleet/assignments?status=active"),
      ]);
      setVehicles(vehRes.items);
      setMeta(vehRes.meta);
      setUtilization(utilRes);
      setDrivers(drvRes.items);
      setAssignments(asnRes);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData(page, statusFilter);
  }, [page, statusFilter]);

  const handleRegisterVehicle = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest<Vehicle>("/fleet/vehicles", {
        method: "POST",
        body: JSON.stringify({
          registration_number: vehicleForm.registration_number.trim(),
          make: vehicleForm.make.trim(),
          model: vehicleForm.model.trim(),
          year: Number(vehicleForm.year) || 2025,
          capacity_weight_kg: vehicleForm.capacity_weight_kg,
          capacity_volume_cbm: vehicleForm.capacity_volume_cbm,
          odometer_km: Number(vehicleForm.odometer_km) || 0,
        }),
      });
      setVehicleForm({
        registration_number: "",
        make: "",
        model: "",
        year: "2025",
        capacity_weight_kg: "18000",
        capacity_volume_cbm: "65",
        odometer_km: "12000",
      });
      await loadData(1, statusFilter);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleAssign = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignForm.vehicle_id || !assignForm.driver_id) return;
    setError(null);
    try {
      await apiRequest<FleetAssignment>("/fleet/assignments", {
        method: "POST",
        body: JSON.stringify({
          vehicle_id: assignForm.vehicle_id,
          driver_id: assignForm.driver_id,
          notes: assignForm.notes.trim() || null,
        }),
      });
      setAssignForm({ vehicle_id: "", driver_id: "", notes: "" });
      await loadData(page, statusFilter);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleRelease = async (assignmentId: string) => {
    setError(null);
    try {
      await apiRequest(`/fleet/assignments/${assignmentId}/complete`, { method: "POST" });
      await loadData(page, statusFilter);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const inspectCosts = async (vehicleId: string) => {
    setError(null);
    try {
      const res = await apiRequest<VehicleCosts>(`/fleet/vehicles/${vehicleId}/costs`);
      setSelectedCost(res);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const columns: ColumnDef<Vehicle>[] = [
    {
      key: "reg",
      header: "Registration",
      render: (v) => (
        <div>
          <div className="font-semibold text-slate-900">{v.registration_number}</div>
          <div className="text-xs text-slate-500">
            {v.year} {v.make} {v.model}
          </div>
        </div>
      ),
    },
    {
      key: "capacity",
      header: "Capacity",
      render: (v) => `${Number(v.capacity_weight_kg).toLocaleString()} kg · ${v.capacity_volume_cbm} cbm`,
    },
    {
      key: "odometer",
      header: "Odometer",
      align: "right",
      render: (v) => `${v.odometer_km.toLocaleString()} km`,
    },
    {
      key: "status",
      header: "Status",
      render: (v) => <StatusBadge status={v.status} tone={vehicleTone(v.status)} />,
    },
    {
      key: "costs",
      header: "Operating Cost",
      align: "right",
      render: (v) => (
        <button
          type="button"
          onClick={() => void inspectCosts(v.id)}
          className="rounded border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          Cost Ledger
        </button>
      ),
    },
  ];

  const availableVehicles = vehicles.filter((v) => v.status === "available");
  const availableDrivers = drivers.filter((d) => d.availability_status === "available");

  return (
    <div>
      <PageHeader
        title="Fleet & Dispatch Operations"
        subtitle="Vehicle registry, capacity allocation, driver pairing, and maintenance/fuel cost ledger"
      />

      {error && (
        <div className="mb-4 rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="mb-5 grid grid-cols-1 gap-4 sm:grid-cols-4">
        <KpiCard label="Total Fleet Vehicles" value={utilization?.total_vehicles ?? vehicles.length} />
        <KpiCard
          label="Fleet Utilization"
          value={utilization ? `${utilization.utilization_pct.toFixed(1)}%` : "—"}
        />
        <KpiCard
          label="Available Vehicles"
          value={utilization?.available_vehicles ?? availableVehicles.length}
          accent="success"
        />
        <KpiCard
          label="Active Assignments"
          value={utilization?.active_assignments ?? assignments.length}
        />
      </div>

      <div className="mb-4 flex items-center gap-3 rounded-md border border-slate-200 bg-white p-3">
        <label className="text-xs font-medium uppercase tracking-wide text-slate-500">
          Vehicle Status:
        </label>
        <select
          value={statusFilter}
          onChange={(e) => {
            setPage(1);
            setStatusFilter(e.target.value);
          }}
          className="rounded border border-slate-300 px-3 py-1.5 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="available">Available</option>
          <option value="assigned">Assigned</option>
          <option value="maintenance">Maintenance</option>
          <option value="out_of_service">Out of Service</option>
        </select>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <DataTable
            columns={columns}
            rows={vehicles}
            rowKey={(v) => v.id}
            loading={loading}
            emptyMessage="No fleet vehicles registered."
            meta={meta}
            onPageChange={setPage}
          />

          {selectedCost && (
            <div className="rounded-md border border-slate-200 bg-white p-4">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900">
                  Operating Costs: {selectedCost.registration_number}
                </h3>
                <button
                  type="button"
                  onClick={() => setSelectedCost(null)}
                  className="text-xs text-slate-500 hover:text-slate-700"
                >
                  Close
                </button>
              </div>
              <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
                <div>
                  <div className="text-slate-500">Maintenance ({selectedCost.maintenance_count})</div>
                  <div className="font-semibold text-slate-900">${selectedCost.total_maintenance_cost}</div>
                </div>
                <div>
                  <div className="text-slate-500">Fuel ({selectedCost.fuel_fill_count} fills)</div>
                  <div className="font-semibold text-slate-900">${selectedCost.total_fuel_cost}</div>
                </div>
                <div>
                  <div className="text-slate-500">Total Fuel Liters</div>
                  <div className="font-semibold text-slate-900">{selectedCost.total_fuel_liters} L</div>
                </div>
                <div>
                  <div className="text-slate-500">Total Operating Cost</div>
                  <div className="font-semibold text-brand-700">${selectedCost.total_operating_cost}</div>
                </div>
              </div>
            </div>
          )}

          <div className="rounded-md border border-slate-200 bg-white p-4">
            <h3 className="mb-3 text-sm font-semibold text-slate-800">
              Active Fleet Assignments ({assignments.length})
            </h3>
            {assignments.length === 0 ? (
              <p className="text-xs text-slate-500">No active vehicle-driver assignments.</p>
            ) : (
              <ul className="divide-y divide-slate-100 text-xs">
                {assignments.map((a) => (
                  <li key={a.id} className="flex items-center justify-between py-2">
                    <div>
                      <span className="font-medium text-slate-800">Vehicle: {a.vehicle_id}</span>
                      <span className="mx-2 text-slate-400">·</span>
                      <span className="text-slate-600">Driver: {a.driver_id}</span>
                    </div>
                    {canWrite && (
                      <button
                        type="button"
                        onClick={() => void handleRelease(a.id)}
                        className="rounded border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        Release Assignment
                      </button>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        <div className="space-y-5">
          {canWrite && (
            <div className="rounded-md border border-slate-200 bg-white p-4">
              <h2 className="mb-3 text-sm font-semibold text-slate-800">Assign Vehicle & Driver</h2>
              <form onSubmit={handleAssign} className="space-y-2.5">
                <select
                  required
                  value={assignForm.vehicle_id}
                  onChange={(e) =>
                    setAssignForm((prev) => ({ ...prev, vehicle_id: e.target.value }))
                  }
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                >
                  <option value="">Select Available Vehicle...</option>
                  {availableVehicles.map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.registration_number} ({v.make} {v.model})
                    </option>
                  ))}
                </select>
                <select
                  required
                  value={assignForm.driver_id}
                  onChange={(e) =>
                    setAssignForm((prev) => ({ ...prev, driver_id: e.target.value }))
                  }
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                >
                  <option value="">Select Available Driver...</option>
                  {availableDrivers.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.full_name} ({d.employee_code})
                    </option>
                  ))}
                </select>
                <input
                  type="text"
                  placeholder="Dispatch notes (optional)"
                  value={assignForm.notes}
                  onChange={(e) => setAssignForm((prev) => ({ ...prev, notes: e.target.value }))}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
                <button
                  type="submit"
                  className="w-full rounded bg-slate-800 px-3 py-2 text-sm font-medium text-white hover:bg-slate-700"
                >
                  Dispatch Fleet Unit
                </button>
              </form>
            </div>
          )}

          <div className="rounded-md border border-slate-200 bg-white p-4">
            <h2 className="mb-3 text-sm font-semibold text-slate-800">Register Vehicle</h2>
            {canWrite ? (
              <form onSubmit={handleRegisterVehicle} className="space-y-2.5">
                <input
                  type="text"
                  required
                  placeholder="Registration Plate (e.g. TX-88412)"
                  value={vehicleForm.registration_number}
                  onChange={(e) =>
                    setVehicleForm((prev) => ({ ...prev, registration_number: e.target.value }))
                  }
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="text"
                    required
                    placeholder="Make"
                    value={vehicleForm.make}
                    onChange={(e) =>
                      setVehicleForm((prev) => ({ ...prev, make: e.target.value }))
                    }
                    className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                  <input
                    type="text"
                    required
                    placeholder="Model"
                    value={vehicleForm.model}
                    onChange={(e) =>
                      setVehicleForm((prev) => ({ ...prev, model: e.target.value }))
                    }
                    className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="number"
                    min={1}
                    required
                    placeholder="Max Weight (kg)"
                    value={vehicleForm.capacity_weight_kg}
                    onChange={(e) =>
                      setVehicleForm((prev) => ({ ...prev, capacity_weight_kg: e.target.value }))
                    }
                    className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                  <input
                    type="number"
                    min={1}
                    required
                    placeholder="Volume (cbm)"
                    value={vehicleForm.capacity_volume_cbm}
                    onChange={(e) =>
                      setVehicleForm((prev) => ({ ...prev, capacity_volume_cbm: e.target.value }))
                    }
                    className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
                <button
                  type="submit"
                  className="w-full rounded bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700"
                >
                  Register Vehicle
                </button>
              </form>
            ) : (
              <p className="text-xs text-slate-500">
                Requires <code>fleet:write</code> permission to register fleet units.
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
