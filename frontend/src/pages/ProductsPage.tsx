import React, { useCallback, useEffect, useState } from "react";
import { apiRequest, ApiError } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, PaginationMeta, Product, ProductCategory } from "../types/api";

export const ProductsPage: React.FC = () => {
  const { organization, hasPermission } = useAuth();
  const [products, setProducts] = useState<Product[]>([]);
  const [categories, setCategories] = useState<ProductCategory[]>([]);
  const [meta, setMeta] = useState<PaginationMeta | undefined>();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [coldChainOnly, setColdChainOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Create Product state
  const [sku, setSku] = useState("");
  const [name, setName] = useState("");
  const [uom, setUom] = useState("EA");
  const [unitCost, setUnitCost] = useState("25.00");
  const [unitPrice, setUnitPrice] = useState("45.00");
  const [leadTimeDays, setLeadTimeDays] = useState(7);
  const [reorderPoint, setReorderPoint] = useState(25);
  const [safetyStock, setSafetyStock] = useState(10);
  const [categoryId, setCategoryId] = useState("");
  const [isColdChain, setIsColdChain] = useState(false);
  const [requiresBatch, setRequiresBatch] = useState(false);

  // Create Category quick form
  const [catCode, setCatCode] = useState("");
  const [catName, setCatName] = useState("");

  const loadCatalog = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({
        page: String(page),
        page_size: "20",
      });
      if (search.trim()) params.set("search", search.trim());
      if (categoryFilter) params.set("category_id", categoryFilter);
      if (coldChainOnly) params.set("cold_chain_only", "true");

      const [prodRes, catRes] = await Promise.all([
        apiRequest<PaginatedResponse<Product>>(`/products?${params.toString()}`),
        apiRequest<ProductCategory[]>("/products/categories"),
      ]);
      setProducts(prodRes.items);
      setMeta(prodRes.meta);
      setCategories(catRes);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load product catalog");
    } finally {
      setLoading(false);
    }
  }, [page, search, categoryFilter, coldChainOnly]);

  useEffect(() => {
    void loadCatalog();
  }, [loadCatalog]);

  const handleCreateProduct = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest<Product>("/products", {
        method: "POST",
        body: JSON.stringify({
          sku,
          name,
          category_id: categoryId || null,
          unit_of_measure: uom,
          unit_cost: unitCost,
          unit_price: unitPrice,
          lead_time_days: Number(leadTimeDays),
          reorder_point: Number(reorderPoint),
          safety_stock: Number(safetyStock),
          is_cold_chain: isColdChain,
          requires_batch_tracking: requiresBatch,
        }),
      });
      setSku("");
      setName("");
      await loadCatalog();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create product");
    }
  };

  const handleCreateCategory = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest<ProductCategory>("/products/categories", {
        method: "POST",
        body: JSON.stringify({ code: catCode, name: catName }),
      });
      setCatCode("");
      setCatName("");
      await loadCatalog();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create category");
    }
  };

  const catLookup = new Map(categories.map((c) => [c.id, c.name]));

  const columns: ColumnDef<Product>[] = [
    {
      key: "sku",
      header: "SKU",
      render: (p) => <span className="font-mono text-xs font-semibold text-slate-900">{p.sku}</span>,
    },
    {
      key: "name",
      header: "Product Name",
      render: (p) => (
        <div>
          <div className="font-medium text-slate-900">{p.name}</div>
          <div className="text-xs text-slate-500">
            {p.category_id ? catLookup.get(p.category_id) ?? "Uncategorized" : "Uncategorized"} ·{" "}
            {p.unit_of_measure}
          </div>
        </div>
      ),
    },
    {
      key: "unit_cost",
      header: `Unit Cost (${organization?.base_currency ?? "USD"})`,
      align: "right",
      render: (p) => <span>{Number(p.unit_cost).toFixed(2)}</span>,
    },
    {
      key: "lead_time",
      header: "Lead Time",
      align: "right",
      render: (p) => <span>{p.lead_time_days} d</span>,
    },
    {
      key: "safety_stock",
      header: "ROP / Safety",
      align: "right",
      render: (p) => (
        <span>
          {p.reorder_point} / {p.safety_stock}
        </span>
      ),
    },
    {
      key: "flags",
      header: "Handling",
      render: (p) => (
        <div className="flex flex-wrap gap-1">
          {p.is_cold_chain && <StatusBadge status="Cold Chain" tone="info" />}
          {p.requires_batch_tracking && <StatusBadge status="Lot Tracked" tone="warning" />}
          {!p.is_cold_chain && !p.requires_batch_tracking && (
            <StatusBadge status="Standard" tone="neutral" />
          )}
        </div>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Product Master Catalog"
        subtitle="SKUs, categories, procurement lead times, and safety stock thresholds"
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
          placeholder="Search SKU or product name..."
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
          {categories.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name} ({c.code})
            </option>
          ))}
        </select>
        <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
          <input
            type="checkbox"
            checked={coldChainOnly}
            onChange={(e) => {
              setPage(1);
              setColdChainOnly(e.target.checked);
            }}
          />
          Cold-chain SKUs only
        </label>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <DataTable
            columns={columns}
            rows={products}
            rowKey={(p) => p.id}
            loading={loading}
            meta={meta}
            onPageChange={setPage}
            emptyMessage="No SKUs match the current filters."
          />
        </div>

        {hasPermission("products:write") && (
          <div className="space-y-4">
            <div className="rounded-md border border-slate-200 bg-white p-4 shadow-sm">
              <h2 className="mb-3 text-sm font-semibold text-slate-800">Register New SKU</h2>
              <form onSubmit={handleCreateProduct} className="space-y-2.5">
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">SKU</label>
                    <input
                      type="text"
                      required
                      value={sku}
                      onChange={(e) => setSku(e.target.value.toUpperCase())}
                      placeholder="SKU-1001"
                      className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">UoM</label>
                    <input
                      type="text"
                      required
                      value={uom}
                      onChange={(e) => setUom(e.target.value.toUpperCase())}
                      className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                    />
                  </div>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Product Name</label>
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
                  <select
                    value={categoryId}
                    onChange={(e) => setCategoryId(e.target.value)}
                    className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  >
                    <option value="">Uncategorized</option>
                    {categories.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">Unit Cost</label>
                    <input
                      type="number"
                      step="0.01"
                      min="0"
                      value={unitCost}
                      onChange={(e) => setUnitCost(e.target.value)}
                      className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">Unit Price</label>
                    <input
                      type="number"
                      step="0.01"
                      min="0"
                      value={unitPrice}
                      onChange={(e) => setUnitPrice(e.target.value)}
                      className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                    />
                  </div>
                </div>
                <div className="grid grid-cols-3 gap-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">Lead (d)</label>
                    <input
                      type="number"
                      min="0"
                      value={leadTimeDays}
                      onChange={(e) => setLeadTimeDays(Number(e.target.value))}
                      className="w-full rounded border border-slate-300 px-2 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">ROP</label>
                    <input
                      type="number"
                      min="0"
                      value={reorderPoint}
                      onChange={(e) => setReorderPoint(Number(e.target.value))}
                      className="w-full rounded border border-slate-300 px-2 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">Safety</label>
                    <input
                      type="number"
                      min="0"
                      value={safetyStock}
                      onChange={(e) => setSafetyStock(Number(e.target.value))}
                      className="w-full rounded border border-slate-300 px-2 py-1.5 text-sm"
                    />
                  </div>
                </div>
                <div className="flex flex-col gap-1.5 pt-1 text-xs text-slate-700">
                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={isColdChain}
                      onChange={(e) => setIsColdChain(e.target.checked)}
                    />
                    Cold-chain controlled
                  </label>
                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={requiresBatch}
                      onChange={(e) => setRequiresBatch(e.target.checked)}
                    />
                    Requires batch/lot traceability
                  </label>
                </div>
                <button
                  type="submit"
                  className="w-full rounded bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700"
                >
                  Save SKU
                </button>
              </form>
            </div>

            <div className="rounded-md border border-slate-200 bg-white p-4 shadow-sm">
              <h2 className="mb-2.5 text-sm font-semibold text-slate-800">Add Category</h2>
              <form onSubmit={handleCreateCategory} className="space-y-2">
                <input
                  type="text"
                  required
                  value={catCode}
                  onChange={(e) => setCatCode(e.target.value.toUpperCase())}
                  placeholder="Code (e.g. ELEC)"
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
                <input
                  type="text"
                  required
                  value={catName}
                  onChange={(e) => setCatName(e.target.value)}
                  placeholder="Category Name"
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
                <button
                  type="submit"
                  className="w-full rounded border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                >
                  Create Category
                </button>
              </form>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
