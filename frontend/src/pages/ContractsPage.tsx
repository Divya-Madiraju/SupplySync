import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, PaginationMeta, Supplier } from "../types/api";
import type { ContractExpiryAlert, SupplierContractItem } from "../types/enterprise";

const approvalTone = (s: string) => {
  if (s === "approved") return "success";
  if (s === "pending_approval") return "warning";
  if (s === "rejected") return "danger";
  return "neutral";
};

const riskTone = (r: string) => {
  if (r === "critical" || r === "high") return "danger";
  if (r === "medium") return "warning";
  return "success";
};

export const ContractsPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("contracts:write");

  const [contracts, setContracts] = useState<SupplierContractItem[]>([]);
  const [expiring, setExpiring] = useState<ContractExpiryAlert[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [meta, setMeta] = useState<PaginationMeta | undefined>();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState({
    supplier_id: "",
    contract_number: "",
    title: "",
    category: "master_supply",
    start_date: new Date().toISOString().slice(0, 10),
    end_date: new Date(Date.now() + 365 * 86400000).toISOString().slice(0, 10),
    contract_value: "150000",
    sla_on_time_target_pct: "95",
    auto_renew: false,
  });

  const loadContracts = async (targetPage = page, q = search, cat = categoryFilter) => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams({ page: String(targetPage), page_size: "15" });
      if (q.trim()) qs.set("search", q.trim());
      if (cat) qs.set("category", cat);
      const [cRes, expRes] = await Promise.all([
        apiRequest<PaginatedResponse<SupplierContractItem>>(`/contracts?${qs}`),
        apiRequest<ContractExpiryAlert[]>("/contracts/expiring?within_days=60"),
      ]);
      setContracts(cRes.items);
      setMeta(cRes.meta);
      setExpiring(expRes);
      if (hasPermission("suppliers:read")) {
        const supRes = await apiRequest<PaginatedResponse<Supplier>>("/suppliers?page=1&page_size=50");
        setSuppliers(supRes.items);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadContracts(page, search, categoryFilter);
  }, [page, categoryFilter]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.supplier_id) return;
    setError(null);
    try {
      await apiRequest("/contracts", {
        method: "POST",
        body: JSON.stringify({
          supplier_id: form.supplier_id,
          contract_number: form.contract_number.trim(),
          title: form.title.trim(),
          category: form.category,
          start_date: form.start_date,
          end_date: form.end_date,
          contract_value: form.contract_value,
          sla_on_time_target_pct: form.sla_on_time_target_pct,
          auto_renew: form.auto_renew,
        }),
      });
      setForm((p) => ({ ...p, contract_number: "", title: "" }));
      await loadContracts(1, search, categoryFilter);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const columns: ColumnDef<SupplierContractItem>[] = [
    {
      key: "number",
      header: "Contract",
      render: (c) => (
        <div>
          <Link to={`/contracts/${c.id}`} className="font-semibold text-brand-700 hover:underline">
            {c.contract_number} (v{c.version_number})
          </Link>
          <div className="text-xs text-slate-500">
            {c.title} · {c.category}
          </div>
        </div>
      ),
    },
    {
      key: "term",
      header: "Effective Term",
      render: (c) => (
        <span className="text-xs text-slate-600">
          {c.start_date} → {c.end_date}
        </span>
      ),
    },
    {
      key: "value",
      header: "Contract Value",
      align: "right",
      render: (c) => `${c.currency} ${Number(c.contract_value).toLocaleString()}`,
    },
    {
      key: "approval",
      header: "Approval",
      render: (c) => <StatusBadge status={c.approval_status} tone={approvalTone(c.approval_status)} />,
    },
    {
      key: "risk",
      header: "Risk",
      render: (c) => <StatusBadge status={c.risk_level} tone={riskTone(c.risk_level)} />,
    },
    {
      key: "status",
      header: "Lifecycle",
      render: (c) => <StatusBadge status={c.status} />,
    },
  ];

  return (
    <div>
      <PageHeader
        title="Contract Lifecycle Management"
        subtitle="Supplier agreements, versioned amendments, SLA monitoring, approvals, and renewal alerts"
      />

      {error && (
        <div className="mb-4 rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="mb-5 grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiCard label="Managed Contracts" value={meta?.total_items ?? contracts.length} />
        <KpiCard
          label="Pending Approval (Page)"
          value={contracts.filter((c) => c.approval_status === "pending_approval").length}
          accent="warning"
        />
        <KpiCard
          label="Expiring Within 60 Days"
          value={expiring.length}
          accent={expiring.length > 0 ? "danger" : "default"}
        />
      </div>

      <div className="mb-4 flex flex-wrap items-center gap-3 rounded-md border border-slate-200 bg-white p-3">
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search contract number or title..."
          className="w-64 rounded border border-slate-300 px-3 py-1.5 text-sm"
        />
        <select
          value={categoryFilter}
          onChange={(e) => {
            setPage(1);
            setCategoryFilter(e.target.value);
          }}
          className="rounded border border-slate-300 px-3 py-1.5 text-sm"
        >
          <option value="">All Categories</option>
          <option value="master_supply">Master Supply</option>
          <option value="sla_agreement">SLA Agreement</option>
          <option value="freight_rate">Freight Rate</option>
          <option value="nda">NDA</option>
          <option value="service">Service</option>
        </select>
        <button
          type="button"
          onClick={() => {
            setPage(1);
            void loadContracts(1, search, categoryFilter);
          }}
          className="rounded bg-slate-800 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-700"
        >
          Filter
        </button>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <DataTable
            columns={columns}
            rows={contracts}
            rowKey={(c) => c.id}
            loading={loading}
            emptyMessage="No contracts registered yet."
            meta={meta}
            onPageChange={setPage}
          />

          {expiring.length > 0 && (
            <div className="rounded-md border border-amber-200 bg-white p-4">
              <h3 className="mb-2 text-sm font-semibold text-slate-800">
                Upcoming Contract Expiry & Renewal Queue
              </h3>
              <ul className="divide-y divide-slate-100 text-xs">
                {expiring.map((al) => (
                  <li key={al.contract_id} className="flex items-center justify-between py-2">
                    <Link
                      to={`/contracts/${al.contract_id}`}
                      className="font-medium text-brand-700 hover:underline"
                    >
                      {al.contract_number} — {al.title}
                    </Link>
                    <span className="font-semibold text-amber-800">
                      Ends {al.end_date} ({al.days_remaining}d left)
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>

        <div className="h-fit rounded-md border border-slate-200 bg-white p-4">
          <h2 className="mb-3 text-sm font-semibold text-slate-800">Register Contract</h2>
          {canWrite ? (
            <form onSubmit={handleCreate} className="space-y-2.5 text-xs">
              <select
                required
                value={form.supplier_id}
                onChange={(e) => setForm((p) => ({ ...p, supplier_id: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              >
                <option value="">Select Supplier...</option>
                {suppliers.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} ({s.code})
                  </option>
                ))}
              </select>
              <input
                type="text"
                required
                placeholder="Contract Number (e.g. MSA-2026-10)"
                value={form.contract_number}
                onChange={(e) => setForm((p) => ({ ...p, contract_number: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              />
              <input
                type="text"
                required
                placeholder="Contract Title"
                value={form.title}
                onChange={(e) => setForm((p) => ({ ...p, title: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              />
              <select
                value={form.category}
                onChange={(e) => setForm((p) => ({ ...p, category: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              >
                <option value="master_supply">Master Supply</option>
                <option value="sla_agreement">SLA Agreement</option>
                <option value="freight_rate">Freight Rate</option>
                <option value="service">Service Agreement</option>
              </select>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="date"
                  required
                  value={form.start_date}
                  onChange={(e) => setForm((p) => ({ ...p, start_date: e.target.value }))}
                  className="rounded border border-slate-300 px-2 py-1.5 text-sm"
                />
                <input
                  type="date"
                  required
                  value={form.end_date}
                  onChange={(e) => setForm((p) => ({ ...p, end_date: e.target.value }))}
                  className="rounded border border-slate-300 px-2 py-1.5 text-sm"
                />
              </div>
              <input
                type="number"
                min={0}
                step="0.01"
                placeholder="Contract Value"
                value={form.contract_value}
                onChange={(e) => setForm((p) => ({ ...p, contract_value: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              />
              <label className="flex items-center gap-2 text-slate-700">
                <input
                  type="checkbox"
                  checked={form.auto_renew}
                  onChange={(e) => setForm((p) => ({ ...p, auto_renew: e.target.checked }))}
                />
                Auto-Renew Clause Enabled
              </label>
              <button
                type="submit"
                className="w-full rounded bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700"
              >
                Create Contract Draft
              </button>
            </form>
          ) : (
            <p className="text-xs text-slate-500">
              Requires <code>contracts:write</code> permission to register contracts.
            </p>
          )}
        </div>
      </div>
    </div>
  );
};
