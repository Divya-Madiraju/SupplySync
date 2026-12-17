import React, { useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, PaginationMeta } from "../types/api";
import type { Driver } from "../types/logistics";

interface ComplianceAlert {
  driver_id: string;
  employee_code: string;
  full_name: string;
  alert_type: string;
  expiry_date: string;
  days_remaining: number;
}

const availabilityTone = (s: string) => {
  if (s === "available") return "success";
  if (s === "on_duty") return "info";
  if (s === "on_leave") return "warning";
  return "neutral";
};

export const DriversPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("fleet:write");

  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [alerts, setAlerts] = useState<ComplianceAlert[]>([]);
  const [meta, setMeta] = useState<PaginationMeta | undefined>();
  const [page, setPage] = useState(1);
  const [availabilityFilter, setAvailabilityFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState({
    employee_code: "",
    full_name: "",
    phone: "",
    email: "",
    license_number: "",
    license_class: "CDL-A",
    license_expiry_date: new Date(Date.now() + 365 * 86400000).toISOString().slice(0, 10),
  });

  const loadDrivers = async (targetPage = page, avail = availabilityFilter) => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams({ page: String(targetPage), page_size: "15" });
      if (avail) qs.set("availability", avail);
      const [drvRes, alertRes] = await Promise.all([
        apiRequest<PaginatedResponse<Driver>>(`/fleet/drivers?${qs}`),
        apiRequest<ComplianceAlert[]>("/fleet/drivers/compliance-alerts?within_days=60"),
      ]);
      setDrivers(drvRes.items);
      setMeta(drvRes.meta);
      setAlerts(alertRes);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadDrivers(page, availabilityFilter);
  }, [page, availabilityFilter]);

  const handleRegisterDriver = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest<Driver>("/fleet/drivers", {
        method: "POST",
        body: JSON.stringify({
          employee_code: form.employee_code.trim(),
          full_name: form.full_name.trim(),
          phone: form.phone.trim() || null,
          email: form.email.trim() || null,
          license_number: form.license_number.trim(),
          license_class: form.license_class.trim() || "CDL-A",
          license_expiry_date: form.license_expiry_date,
        }),
      });
      setForm({
        employee_code: "",
        full_name: "",
        phone: "",
        email: "",
        license_number: "",
        license_class: "CDL-A",
        license_expiry_date: new Date(Date.now() + 365 * 86400000).toISOString().slice(0, 10),
      });
      await loadDrivers(1, availabilityFilter);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const columns: ColumnDef<Driver>[] = [
    {
      key: "driver",
      header: "Driver",
      render: (d) => (
        <div>
          <div className="font-semibold text-slate-900">{d.full_name}</div>
          <div className="text-xs text-slate-500">
            {d.employee_code} · {d.license_class}
          </div>
        </div>
      ),
    },
    {
      key: "pii",
      header: "Contact & License (RBAC Protected)",
      render: (d) => (
        <div className="text-xs">
          <div>License: {d.license_number}</div>
          <div className="text-slate-500">
            {d.phone || "No phone"} · {d.email || "No email"}
          </div>
          {d.pii_redacted && (
            <span className="mt-0.5 inline-block rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
              PII Redacted (requires drivers:pii_read)
            </span>
          )}
        </div>
      ),
    },
    {
      key: "safety",
      header: "Safety / On-Time",
      render: (d) => `${Number(d.safety_score).toFixed(1)} / ${Number(d.on_time_rate).toFixed(1)}%`,
    },
    {
      key: "expiry",
      header: "License Expiry",
      render: (d) => d.license_expiry_date,
    },
    {
      key: "availability",
      header: "Availability",
      render: (d) => (
        <StatusBadge
          status={d.availability_status}
          tone={availabilityTone(d.availability_status)}
        />
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Driver Management"
        subtitle="Driver roster, RBAC-protected personal information, compliance alerts, and safety performance"
      />

      {error && (
        <div className="mb-4 rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="mb-5 grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiCard label="Registered Drivers" value={meta?.total_items ?? drivers.length} />
        <KpiCard
          label="Available for Dispatch"
          value={drivers.filter((d) => d.availability_status === "available").length}
          accent="success"
        />
        <KpiCard
          label="Credential Alerts (60d)"
          value={alerts.length}
          accent={alerts.length > 0 ? "warning" : "default"}
        />
      </div>

      <div className="mb-4 flex items-center gap-3 rounded-md border border-slate-200 bg-white p-3">
        <label className="text-xs font-medium uppercase tracking-wide text-slate-500">
          Availability:
        </label>
        <select
          value={availabilityFilter}
          onChange={(e) => {
            setPage(1);
            setAvailabilityFilter(e.target.value);
          }}
          className="rounded border border-slate-300 px-3 py-1.5 text-sm"
        >
          <option value="">All Drivers</option>
          <option value="available">Available</option>
          <option value="on_duty">On Duty</option>
          <option value="off_duty">Off Duty</option>
          <option value="on_leave">On Leave</option>
        </select>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <DataTable
            columns={columns}
            rows={drivers}
            rowKey={(d) => d.id}
            loading={loading}
            emptyMessage="No drivers registered."
            meta={meta}
            onPageChange={setPage}
          />

          <div className="rounded-md border border-slate-200 bg-white p-4">
            <h3 className="mb-2 text-sm font-semibold text-slate-800">
              Upcoming License & Credential Compliance Alerts
            </h3>
            {alerts.length === 0 ? (
              <p className="text-xs text-slate-500">No licenses or documents expiring within 60 days.</p>
            ) : (
              <ul className="divide-y divide-slate-100 text-xs">
                {alerts.map((al) => (
                  <li key={`${al.driver_id}-${al.alert_type}`} className="flex justify-between py-2">
                    <span>
                      <strong>{al.full_name}</strong> ({al.employee_code}) · {al.alert_type}
                    </span>
                    <span className={al.days_remaining <= 14 ? "font-semibold text-red-700" : "text-amber-700"}>
                      Expires {al.expiry_date} ({al.days_remaining}d left)
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        <div className="h-fit rounded-md border border-slate-200 bg-white p-4">
          <h2 className="mb-3 text-sm font-semibold text-slate-800">Register Driver</h2>
          {canWrite ? (
            <form onSubmit={handleRegisterDriver} className="space-y-2.5">
              <input
                type="text"
                required
                placeholder="Employee Code (e.g. DRV-104)"
                value={form.employee_code}
                onChange={(e) =>
                  setForm((prev) => ({ ...prev, employee_code: e.target.value }))
                }
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              />
              <input
                type="text"
                required
                placeholder="Full Legal Name"
                value={form.full_name}
                onChange={(e) => setForm((prev) => ({ ...prev, full_name: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              />
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="text"
                  required
                  placeholder="License Number"
                  value={form.license_number}
                  onChange={(e) =>
                    setForm((prev) => ({ ...prev, license_number: e.target.value }))
                  }
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
                <input
                  type="text"
                  required
                  placeholder="Class (CDL-A)"
                  value={form.license_class}
                  onChange={(e) =>
                    setForm((prev) => ({ ...prev, license_class: e.target.value }))
                  }
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <input
                type="date"
                required
                value={form.license_expiry_date}
                onChange={(e) =>
                  setForm((prev) => ({ ...prev, license_expiry_date: e.target.value }))
                }
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              />
              <input
                type="text"
                placeholder="Phone (PII-protected)"
                value={form.phone}
                onChange={(e) => setForm((prev) => ({ ...prev, phone: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              />
              <input
                type="email"
                placeholder="Email (PII-protected)"
                value={form.email}
                onChange={(e) => setForm((prev) => ({ ...prev, email: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              />
              <button
                type="submit"
                className="w-full rounded bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700"
              >
                Register Driver
              </button>
            </form>
          ) : (
            <p className="text-xs text-slate-500">
              Requires <code>fleet:write</code> permission to onboard drivers.
            </p>
          )}
        </div>
      </div>
    </div>
  );
};
