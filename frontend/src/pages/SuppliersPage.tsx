import React, { useCallback, useEffect, useState } from "react";
import { apiRequest, ApiError } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, PaginationMeta, Supplier, SupplierDetail } from "../types/api";

export const SuppliersPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [meta, setMeta] = useState<PaginationMeta | undefined>();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [riskFilter, setRiskFilter] = useState("");
  const [selected, setSelected] = useState<SupplierDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Create Supplier form
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [category, setCategory] = useState("Raw Materials");
  const [tier, setTier] = useState("tier_1");
  const [country, setCountry] = useState("United States");
  const [paymentTerms, setPaymentTerms] = useState("NET_30");
  const [riskLevel, setRiskLevel] = useState("low");

  const loadSuppliers = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: String(page), page_size: "15" });
      if (search.trim()) params.set("search", search.trim());
      if (riskFilter) params.set("risk_level", riskFilter);
      const res = await apiRequest<PaginatedResponse<Supplier>>(`/suppliers?${params.toString()}`);
      setSuppliers(res.items);
      setMeta(res.meta);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load suppliers");
    } finally {
      setLoading(false);
    }
  }, [page, search, riskFilter]);

  useEffect(() => {
    void loadSuppliers();
  }, [loadSuppliers]);

  const loadDetail = async (supplierId: string) => {
    try {
      const detail = await apiRequest<SupplierDetail>(`/suppliers/${supplierId}`);
      setSelected(detail);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load supplier profile");
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const created = await apiRequest<Supplier>("/suppliers", {
        method: "POST",
        body: JSON.stringify({
          code,
          name,
          category,
          tier,
          country,
          payment_terms: paymentTerms,
          risk_level: riskLevel,
        }),
      });
      setCode("");
      setName("");
      await loadSuppliers();
      await loadDetail(created.id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to register supplier");
    }
  };

  const handleVerify = async (supplierId: string) => {
    try {
      await apiRequest<Supplier>(`/suppliers/${supplierId}/verify`, { method: "POST" });
      await loadSuppliers();
      await loadDetail(supplierId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Verification failed");
    }
  };

  const columns: ColumnDef<Supplier>[] = [
    {
      key: "code",
      header: "Code",
      render: (s) => (
        <button
          type="button"
          onClick={() => void loadDetail(s.id)}
          className="font-mono text-xs font-semibold text-brand-700 hover:underline"
        >
          {s.code}
        </button>
      ),
    },
    {
      key: "name",
      header: "Supplier",
      render: (s) => (
        <div>
          <div className="font-medium text-slate-900">{s.name}</div>
          <div className="text-xs text-slate-500">
            {s.category} · {s.country} · {s.payment_terms}
          </div>
        </div>
      ),
    },
    {
      key: "onboarding",
      header: "Onboarding",
      render: (s) => <StatusBadge status={s.onboarding_status} />,
    },
    {
      key: "risk",
      header: "Risk",
      render: (s) => <StatusBadge status={s.risk_level} />,
    },
    {
      key: "rating",
      header: "Score",
      align: "right",
      render: (s) => <span className="font-semibold">{Number(s.overall_rating).toFixed(1)}</span>,
    },
  ];

  return (
    <div>
      <PageHeader
        title="Supplier Management"
        subtitle="Onboarding verification, risk profiling, commercial contracts, and performance scorecards"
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
          placeholder="Search supplier code or name..."
          className="w-64 rounded border border-slate-300 px-3 py-1.5 text-sm"
        />
        <select
          value={riskFilter}
          onChange={(e) => {
            setPage(1);
            setRiskFilter(e.target.value);
          }}
          className="rounded border border-slate-300 px-3 py-1.5 text-sm"
        >
          <option value="">All Risk Levels</option>
          <option value="low">Low Risk</option>
          <option value="medium">Medium Risk</option>
          <option value="high">High Risk</option>
          <option value="critical">Critical Risk</option>
        </select>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <DataTable
            columns={columns}
            rows={suppliers}
            rowKey={(s) => s.id}
            loading={loading}
            meta={meta}
            onPageChange={setPage}
            emptyMessage="No suppliers registered yet."
          />

          {selected && (
            <div className="rounded-md border border-slate-200 bg-white p-4 shadow-sm">
              <div className="mb-3 flex items-center justify-between border-b border-slate-200 pb-3">
                <div>
                  <h3 className="text-base font-semibold text-slate-900">
                    {selected.name} ({selected.code})
                  </h3>
                  <p className="text-xs text-slate-500">
                    Tier: {selected.tier.toUpperCase()} · Compliance: {selected.compliance_status}
                  </p>
                </div>
                {hasPermission("suppliers:write") && selected.verification_status !== "verified" && (
                  <button
                    type="button"
                    onClick={() => void handleVerify(selected.id)}
                    className="rounded bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
                  >
                    Approve & Verify Supplier
                  </button>
                )}
              </div>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3 text-xs">
                <div>
                  <div className="font-semibold text-slate-700">
                    Contacts ({selected.contacts.length})
                  </div>
                  <ul className="mt-1.5 space-y-1 text-slate-600">
                    {selected.contacts.map((c) => (
                      <li key={c.id}>
                        {c.full_name} — {c.email}
                      </li>
                    ))}
                  </ul>
                </div>
                <div>
                  <div className="font-semibold text-slate-700">
                    Contracts ({selected.contracts.length})
                  </div>
                  <ul className="mt-1.5 space-y-1 text-slate-600">
                    {selected.contracts.map((ct) => (
                      <li key={ct.id}>
                        {ct.contract_number}: {ct.title}
                      </li>
                    ))}
                  </ul>
                </div>
                <div>
                  <div className="font-semibold text-slate-700">
                    Evaluations ({selected.performance_records.length})
                  </div>
                  <ul className="mt-1.5 space-y-1 text-slate-600">
                    {selected.performance_records.map((pr) => (
                      <li key={pr.id}>
                        {pr.evaluation_period}: Score {pr.composite_score} (OTD{" "}
                        {pr.on_time_delivery_pct}%)
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}
        </div>

        {hasPermission("suppliers:write") && (
          <div className="rounded-md border border-slate-200 bg-white p-4 shadow-sm h-fit">
            <h2 className="mb-3 text-sm font-semibold text-slate-800">Register Supplier</h2>
            <form onSubmit={handleCreate} className="space-y-2.5">
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Code</label>
                  <input
                    type="text"
                    required
                    value={code}
                    onChange={(e) => setCode(e.target.value.toUpperCase())}
                    placeholder="SUP-101"
                    className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Tier</label>
                  <select
                    value={tier}
                    onChange={(e) => setTier(e.target.value)}
                    className="w-full rounded border border-slate-300 px-2 py-1.5 text-sm"
                  >
                    <option value="strategic">Strategic</option>
                    <option value="tier_1">Tier 1</option>
                    <option value="tier_2">Tier 2</option>
                    <option value="tier_3">Tier 3</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Supplier Name</label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Category</label>
                <input
                  type="text"
                  required
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Country</label>
                  <input
                    type="text"
                    required
                    value={country}
                    onChange={(e) => setCountry(e.target.value)}
                    className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Terms</label>
                  <input
                    type="text"
                    required
                    value={paymentTerms}
                    onChange={(e) => setPaymentTerms(e.target.value)}
                    className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Initial Risk</label>
                <select
                  value={riskLevel}
                  onChange={(e) => setRiskLevel(e.target.value)}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                >
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                  <option value="critical">Critical</option>
                </select>
              </div>
              <button
                type="submit"
                className="w-full rounded bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700"
              >
                Register Supplier
              </button>
            </form>
          </div>
        )}
      </div>
    </div>
  );
};
