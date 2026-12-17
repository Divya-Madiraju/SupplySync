import React, { useCallback, useEffect, useState } from "react";
import { apiRequest, ApiError } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type {
  InventoryItem,
  InventoryValuationSummary,
  PaginatedResponse,
  PaginationMeta,
  Product,
  Warehouse,
} from "../types/api";

export const InventoryPage: React.FC = () => {
  const { organization, hasPermission } = useAuth();
  const [valuation, setValuation] = useState<InventoryValuationSummary | null>(null);
  const [items, setItems] = useState<InventoryItem[]>([]);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [meta, setMeta] = useState<PaginationMeta | undefined>();
  const [page, setPage] = useState(1);
  const [lowStockOnly, setLowStockOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [warehouseId, setWarehouseId] = useState("");
  const [productId, setProductId] = useState("");
  const [qtyDelta, setQtyDelta] = useState(50);
  const [movementType, setMovementType] = useState("receipt");

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: String(page), page_size: "20" });
      if (lowStockOnly) params.set("low_stock_only", "true");

      const [valRes, invRes, whRes, prodRes] = await Promise.all([
        apiRequest<InventoryValuationSummary>("/inventory/valuation"),
        apiRequest<PaginatedResponse<InventoryItem>>(`/inventory?${params.toString()}`),
        apiRequest<Warehouse[]>("/warehouses"),
        apiRequest<PaginatedResponse<Product>>("/products?page=1&page_size=100"),
      ]);
      setValuation(valRes);
      setItems(invRes.items);
      setMeta(invRes.meta);
      setWarehouses(whRes);
      setProducts(prodRes.items);
      if (whRes.length > 0 && !warehouseId) setWarehouseId(whRes[0].id);
      if (prodRes.items.length > 0 && !productId) setProductId(prodRes.items[0].id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load inventory data");
    } finally {
      setLoading(false);
    }
  }, [page, lowStockOnly, warehouseId, productId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleAdjust = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest<InventoryItem>("/inventory/adjustments", {
        method: "POST",
        body: JSON.stringify({
          warehouse_id: warehouseId,
          product_id: productId,
          quantity_delta: Number(qtyDelta),
          movement_type: movementType,
        }),
      });
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Inventory adjustment failed");
    }
  };

  const whLookup = new Map(warehouses.map((w) => [w.id, `${w.code} — ${w.name}`]));
  const prodLookup = new Map(products.map((p) => [p.id, `${p.sku} — ${p.name}`]));

  const columns: ColumnDef<InventoryItem>[] = [
    {
      key: "product",
      header: "SKU / Product",
      render: (i) => (
        <div>
          <div className="font-medium text-slate-900">{prodLookup.get(i.product_id) ?? i.product_id}</div>
          {i.lot_number && <div className="text-xs text-slate-500">Lot: {i.lot_number}</div>}
        </div>
      ),
    },
    {
      key: "warehouse",
      header: "Warehouse",
      render: (i) => <span className="text-xs">{whLookup.get(i.warehouse_id) ?? i.warehouse_id}</span>,
    },
    {
      key: "on_hand",
      header: "On Hand / Avail",
      align: "right",
      render: (i) => (
        <span className="font-medium">
          {i.quantity_on_hand} / {i.quantity_available}
        </span>
      ),
    },
    {
      key: "rop",
      header: "ROP / Safety",
      align: "right",
      render: (i) => (
        <span className="text-xs text-slate-600">
          {i.reorder_point} / {i.safety_stock}
        </span>
      ),
    },
    {
      key: "status",
      header: "Stock Status",
      render: (i) => {
        const tone =
          i.stock_status === "healthy"
            ? "success"
            : i.stock_status === "low_stock"
            ? "warning"
            : i.stock_status === "out_of_stock"
            ? "danger"
            : "info";
        return <StatusBadge status={i.stock_status} tone={tone} />;
      },
    },
  ];

  return (
    <div>
      <PageHeader
        title="Inventory & Stock Control"
        subtitle="Real-time multi-warehouse balances, low-stock alerts, lot tracking, and stock movements"
      />

      {error && (
        <div className="mb-4 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </div>
      )}

      <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          label="Total Units On Hand"
          value={valuation?.total_units_on_hand ?? 0}
          sublabel={`${valuation?.total_skus_stocked ?? 0} stocked records`}
        />
        <KpiCard
          label="Inventory Valuation"
          value={`${organization?.base_currency ?? "USD"} ${Number(
            valuation?.total_inventory_value ?? 0
          ).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
          accent="success"
        />
        <KpiCard
          label="Low Stock Alerts"
          value={valuation?.low_stock_count ?? 0}
          sublabel="At or below reorder point"
          accent="warning"
        />
        <KpiCard
          label="Out of Stock"
          value={valuation?.out_of_stock_count ?? 0}
          sublabel={`${valuation?.overstock_count ?? 0} overstocked`}
          accent="danger"
        />
      </div>

      <div className="mb-4 flex items-center gap-3 rounded-md border border-slate-200 bg-white p-3">
        <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
          <input
            type="checkbox"
            checked={lowStockOnly}
            onChange={(e) => {
              setPage(1);
              setLowStockOnly(e.target.checked);
            }}
          />
          Show low-stock / out-of-stock alerts only
        </label>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <DataTable
            columns={columns}
            rows={items}
            rowKey={(i) => i.id}
            loading={loading}
            meta={meta}
            onPageChange={setPage}
            emptyMessage="No inventory records yet."
          />
        </div>

        {hasPermission("inventory:write") && (
          <div className="h-fit rounded-md border border-slate-200 bg-white p-4 shadow-sm">
            <h2 className="mb-3 text-sm font-semibold text-slate-800">Record Stock Movement</h2>
            <form onSubmit={handleAdjust} className="space-y-2.5">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Warehouse</label>
                <select
                  required
                  value={warehouseId}
                  onChange={(e) => setWarehouseId(e.target.value)}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                >
                  {warehouses.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.code} — {w.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Product SKU</label>
                <select
                  required
                  value={productId}
                  onChange={(e) => setProductId(e.target.value)}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                >
                  {products.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.sku} — {p.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Type</label>
                  <select
                    value={movementType}
                    onChange={(e) => setMovementType(e.target.value)}
                    className="w-full rounded border border-slate-300 px-2 py-1.5 text-sm"
                  >
                    <option value="receipt">Receipt</option>
                    <option value="adjustment">Adjustment</option>
                    <option value="pick">Pick</option>
                    <option value="dispatch">Dispatch</option>
                    <option value="reconciliation">Reconciliation</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Qty Delta</label>
                  <input
                    type="number"
                    required
                    value={qtyDelta}
                    onChange={(e) => setQtyDelta(Number(e.target.value))}
                    className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
              </div>
              <button
                type="submit"
                disabled={!warehouseId || !productId}
                className="w-full rounded bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-50"
              >
                Post Stock Movement
              </button>
            </form>
          </div>
        )}
      </div>
    </div>
  );
};
