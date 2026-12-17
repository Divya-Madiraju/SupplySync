import React, { useCallback, useEffect, useState } from "react";
import { apiRequest, ApiError } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type {
  PaginatedResponse,
  PaginationMeta,
  ProcurementSummary,
  Product,
  PurchaseOrder,
  PurchaseRequisition,
  Supplier,
} from "../types/api";

export const ProcurementPage: React.FC = () => {
  const { organization, hasPermission } = useAuth();
  const [summary, setSummary] = useState<ProcurementSummary | null>(null);
  const [orders, setOrders] = useState<PurchaseOrder[]>([]);
  const [requisitions, setRequisitions] = useState<PurchaseRequisition[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [meta, setMeta] = useState<PaginationMeta | undefined>();
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // PO Creation Form
  const [poNumber, setPoNumber] = useState("");
  const [supplierId, setSupplierId] = useState("");
  const [productId, setProductId] = useState("");
  const [qtyOrdered, setQtyOrdered] = useState(10);
  const [unitPrice, setUnitPrice] = useState("100.00");
  const [expectedDate, setExpectedDate] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: String(page), page_size: "15" });
      if (statusFilter) params.set("status", statusFilter);

      const [sumRes, poRes, reqRes, supRes, prodRes] = await Promise.all([
        apiRequest<ProcurementSummary>("/procurement/summary"),
        apiRequest<PaginatedResponse<PurchaseOrder>>(`/procurement/purchase-orders?${params.toString()}`),
        apiRequest<PurchaseRequisition[]>("/procurement/requisitions"),
        apiRequest<PaginatedResponse<Supplier>>("/suppliers?page=1&page_size=100"),
        apiRequest<PaginatedResponse<Product>>("/products?page=1&page_size=100"),
      ]);
      setSummary(sumRes);
      setOrders(poRes.items);
      setMeta(poRes.meta);
      setRequisitions(reqRes);
      setSuppliers(supRes.items);
      setProducts(prodRes.items);
      if (supRes.items.length > 0 && !supplierId) setSupplierId(supRes.items[0].id);
      if (prodRes.items.length > 0 && !productId) {
        setProductId(prodRes.items[0].id);
        setUnitPrice(prodRes.items[0].unit_cost);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load procurement workspace");
    } finally {
      setLoading(false);
    }
  }, [page, statusFilter, supplierId, productId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleCreatePo = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const selectedProduct = products.find((p) => p.id === productId);
    try {
      await apiRequest<PurchaseOrder>("/procurement/purchase-orders", {
        method: "POST",
        body: JSON.stringify({
          po_number: poNumber,
          supplier_id: supplierId,
          order_date: new Date().toISOString().slice(0, 10),
          expected_delivery_date: expectedDate || null,
          currency: organization?.base_currency ?? "USD",
          items: [
            {
              product_id: selectedProduct?.id ?? null,
              sku_snapshot: selectedProduct?.sku ?? "CUSTOM-ITEM",
              description: selectedProduct?.name ?? "Standard Procurement Item",
              quantity_ordered: Number(qtyOrdered),
              unit_price: unitPrice,
            },
          ],
        }),
      });
      setPoNumber("");
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create purchase order");
    }
  };

  const handleApprovePo = async (poId: string) => {
    try {
      await apiRequest<PurchaseOrder>(`/procurement/purchase-orders/${poId}/approve`, {
        method: "POST",
      });
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Approval failed");
    }
  };

  const supplierLookup = new Map(suppliers.map((s) => [s.id, s.name]));

  const columns: ColumnDef<PurchaseOrder>[] = [
    {
      key: "po_number",
      header: "PO Number",
      render: (po) => <span className="font-mono text-xs font-semibold text-slate-900">{po.po_number}</span>,
    },
    {
      key: "supplier",
      header: "Supplier",
      render: (po) => <span>{supplierLookup.get(po.supplier_id) ?? po.supplier_id}</span>,
    },
    {
      key: "order_date",
      header: "Order Date",
      render: (po) => <span className="text-xs tabular-nums">{po.order_date}</span>,
    },
    {
      key: "total_amount",
      header: "Total",
      align: "right",
      render: (po) => (
        <span className="font-medium">
          {po.currency} {Number(po.total_amount).toFixed(2)}
        </span>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (po) => <StatusBadge status={po.status} />,
    },
    {
      key: "actions",
      header: "Workflow",
      render: (po) =>
        po.status === "pending_approval" && hasPermission("procurement:approve") ? (
          <button
            type="button"
            onClick={() => void handleApprovePo(po.id)}
            className="rounded bg-emerald-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-700"
          >
            Approve
          </button>
        ) : (
          <span className="text-xs text-slate-400">{po.items.length} line(s)</span>
        ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Procurement Management"
        subtitle="Requisitions, supplier purchase orders, approvals, goods receiving, and invoice matching"
      />

      {error && (
        <div className="mb-4 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </div>
      )}

      <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          label="Total Purchase Orders"
          value={summary?.total_purchase_orders ?? 0}
          sublabel={`${summary?.pending_approval_orders ?? 0} awaiting approval`}
          accent="warning"
        />
        <KpiCard
          label="Open / In-Flight POs"
          value={summary?.open_orders ?? 0}
          sublabel={`${summary?.received_orders ?? 0} fully received`}
        />
        <KpiCard
          label="Committed Spend"
          value={`${organization?.base_currency ?? "USD"} ${Number(
            summary?.total_committed_spend ?? 0
          ).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
          accent="success"
        />
        <KpiCard
          label="Pending Requisitions"
          value={summary?.pending_requisitions ?? 0}
          sublabel={`${requisitions.length} total requisitions`}
        />
      </div>

      <div className="mb-4 flex items-center gap-3 rounded-md border border-slate-200 bg-white p-3">
        <select
          value={statusFilter}
          onChange={(e) => {
            setPage(1);
            setStatusFilter(e.target.value);
          }}
          className="rounded border border-slate-300 px-3 py-1.5 text-sm"
        >
          <option value="">All PO Statuses</option>
          <option value="pending_approval">Pending Approval</option>
          <option value="approved">Approved</option>
          <option value="partially_received">Partially Received</option>
          <option value="received">Received</option>
        </select>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <DataTable
            columns={columns}
            rows={orders}
            rowKey={(po) => po.id}
            loading={loading}
            meta={meta}
            onPageChange={setPage}
            emptyMessage="No purchase orders issued yet."
          />
        </div>

        {hasPermission("procurement:write") && (
          <div className="h-fit rounded-md border border-slate-200 bg-white p-4 shadow-sm">
            <h2 className="mb-3 text-sm font-semibold text-slate-800">Issue Purchase Order</h2>
            <form onSubmit={handleCreatePo} className="space-y-2.5">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">PO Number</label>
                <input
                  type="text"
                  required
                  value={poNumber}
                  onChange={(e) => setPoNumber(e.target.value.toUpperCase())}
                  placeholder="PO-2026-1001"
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Supplier</label>
                <select
                  required
                  value={supplierId}
                  onChange={(e) => setSupplierId(e.target.value)}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                >
                  {suppliers.length === 0 && <option value="">Register a supplier first</option>}
                  {suppliers.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name} ({s.code})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Product SKU</label>
                <select
                  value={productId}
                  onChange={(e) => {
                    setProductId(e.target.value);
                    const p = products.find((item) => item.id === e.target.value);
                    if (p) setUnitPrice(p.unit_cost);
                  }}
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
                  <label className="mb-1 block text-xs font-medium text-slate-700">Quantity</label>
                  <input
                    type="number"
                    min="1"
                    required
                    value={qtyOrdered}
                    onChange={(e) => setQtyOrdered(Number(e.target.value))}
                    className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Unit Price</label>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    required
                    value={unitPrice}
                    onChange={(e) => setUnitPrice(e.target.value)}
                    className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Expected Delivery Date
                </label>
                <input
                  type="date"
                  value={expectedDate}
                  onChange={(e) => setExpectedDate(e.target.value)}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={!supplierId}
                className="w-full rounded bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-50"
              >
                Submit Purchase Order
              </button>
            </form>
          </div>
        )}
      </div>
    </div>
  );
};
