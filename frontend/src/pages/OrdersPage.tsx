import React, { useCallback, useEffect, useState } from "react";
import { Boxes, CheckCircle2, Plus, RefreshCw, ShoppingCart, Truck, XCircle } from "lucide-react";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { InventoryItem, PaginatedResponse, Product, Warehouse } from "../types/api";
import type { CustomerOrder, OrderAnalytics } from "../types/order";

export const OrdersPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("orders:write");
  const canFulfill = hasPermission("orders:fulfill");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const [orders, setOrders] = useState<CustomerOrder[]>([]);
  const [analytics, setAnalytics] = useState<OrderAnalytics | null>(null);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [inventory, setInventory] = useState<InventoryItem[]>([]);

  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [showForm, setShowForm] = useState(false);

  const [orderNumber, setOrderNumber] = useState("");
  const [customerName, setCustomerName] = useState("");
  const [destinationCity, setDestinationCity] = useState("");
  const [warehouseId, setWarehouseId] = useState("");
  const [productId, setProductId] = useState("");
  const [qtyOrdered, setQtyOrdered] = useState("5");
  const [unitPrice, setUnitPrice] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams();
      if (statusFilter) qs.set("status", statusFilter);
      if (search.trim()) qs.set("search", search.trim());

      const [ordersData, analyticsData, whRes, prodRes, invRes] = await Promise.all([
        apiRequest<CustomerOrder[]>(`/orders${qs.toString() ? `?${qs.toString()}` : ""}`),
        apiRequest<OrderAnalytics>("/orders/analytics"),
        apiRequest<PaginatedResponse<Warehouse>>("/warehouses"),
        apiRequest<PaginatedResponse<Product>>("/products"),
        apiRequest<PaginatedResponse<InventoryItem>>("/inventory"),
      ]);
      setOrders(ordersData);
      setAnalytics(analyticsData);
      setWarehouses(whRes.items);
      setProducts(prodRes.items);
      setInventory(invRes.items);
      if (!warehouseId && whRes.items.length > 0) setWarehouseId(whRes.items[0].id);
      if (!productId && prodRes.items.length > 0) setProductId(prodRes.items[0].id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load customer orders.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, search, warehouseId, productId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const availableForSelection = inventory
    .filter((item) => item.warehouse_id === warehouseId && item.product_id === productId)
    .reduce((acc, row) => acc + Math.max(0, row.quantity_on_hand - row.quantity_reserved), 0);

  const handleCreateOrder = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest<CustomerOrder>("/orders", {
        method: "POST",
        body: JSON.stringify({
          order_number: orderNumber,
          customer_name: customerName,
          destination_city: destinationCity || undefined,
          warehouse_id: warehouseId,
          order_date: new Date().toISOString().slice(0, 10),
          auto_confirm: true,
          items: [
            {
              product_id: productId,
              quantity_ordered: Number(qtyOrdered),
              unit_price: unitPrice ? Number(unitPrice) : undefined,
            },
          ],
        }),
      });
      setOrderNumber("");
      setCustomerName("");
      setShowForm(false);
      setStatusMessage("Customer order created and confirmed.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create customer order.");
    }
  };

  const runAction = async (path: string, successText: string) => {
    try {
      await apiRequest(path, { method: "POST", body: JSON.stringify({}) });
      setStatusMessage(successText);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Order action failed.");
    }
  };

  const columns: ColumnDef<CustomerOrder>[] = [
    {
      key: "order_number",
      header: "Order #",
      render: (r) => (
        <div>
          <p className="font-semibold text-slate-900">{r.order_number}</p>
          <p className="text-xs text-slate-500">{r.order_date}</p>
        </div>
      ),
    },
    {
      key: "customer",
      header: "Customer",
      render: (r) => (
        <div>
          <p className="font-medium text-slate-800">{r.customer_name}</p>
          <p className="text-xs text-slate-500">
            {[r.destination_city, r.destination_country].filter(Boolean).join(", ")}
          </p>
        </div>
      ),
    },
    {
      key: "lines",
      header: "Allocation / Fulfillment",
      render: (r) => {
        const ordered = r.items.reduce((s, i) => s + i.quantity_ordered, 0);
        const alloc = r.items.reduce((s, i) => s + i.quantity_allocated, 0);
        const fulfilled = r.items.reduce((s, i) => s + i.quantity_fulfilled, 0);
        return (
          <span className="font-mono text-xs text-slate-700">
            {fulfilled} fulfilled / {alloc} allocated / {ordered} ordered
          </span>
        );
      },
    },
    {
      key: "total",
      header: "Value",
      align: "right",
      render: (r) => (
        <span className="font-mono font-medium text-slate-800">
          {r.currency} {r.total_amount}
        </span>
      ),
    },
    { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
    {
      key: "actions",
      header: "Operations",
      align: "right",
      render: (r) => (
        <div className="flex flex-wrap justify-end gap-1.5">
          {canWrite && (r.status === "draft" || r.status === "confirmed") && (
            <button
              type="button"
              onClick={() => void runAction(`/orders/${r.id}/allocate`, `Allocated stock for ${r.order_number}.`)}
              className="inline-flex items-center gap-1 rounded border border-indigo-300 bg-indigo-50 px-2 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
            >
              <Boxes className="h-3 w-3" />
              Allocate
            </button>
          )}
          {canFulfill && (r.status === "allocated" || r.status === "partially_fulfilled") && (
            <button
              type="button"
              onClick={() => void runAction(`/orders/${r.id}/fulfill`, `Fulfilled order ${r.order_number}.`)}
              className="inline-flex items-center gap-1 rounded border border-emerald-300 bg-emerald-50 px-2 py-1 text-xs font-medium text-emerald-700 hover:bg-emerald-100"
            >
              <CheckCircle2 className="h-3 w-3" />
              Fulfill
            </button>
          )}
          {canFulfill &&
            (r.status === "allocated" || r.status === "partially_fulfilled" || r.status === "fulfilled") &&
            !r.linked_shipment_id && (
              <button
                type="button"
                onClick={() =>
                  void runAction(
                    `/orders/${r.id}/create-shipment`,
                    `Created outbound shipment for ${r.order_number}.`
                  )
                }
                className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Truck className="h-3 w-3" />
                Dispatch Shipment
              </button>
            )}
          {canWrite && r.status !== "fulfilled" && r.status !== "cancelled" && (
            <button
              type="button"
              onClick={() => void runAction(`/orders/${r.id}/cancel`, `Cancelled ${r.order_number} and released reservations.`)}
              className="inline-flex items-center gap-1 rounded border border-rose-300 bg-rose-50 px-2 py-1 text-xs font-medium text-rose-700 hover:bg-rose-100"
            >
              <XCircle className="h-3 w-3" />
              Cancel
            </button>
          )}
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Customer Orders & Allocation</h1>
          <p className="text-sm text-slate-500">
            Outbound sales order intake, transactional inventory reservation, partial fulfillment, and shipment handoff.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {canWrite && (
            <button
              type="button"
              onClick={() => setShowForm(!showForm)}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              <Plus className="h-4 w-4" />
              New Customer Order
            </button>
          )}
          <button
            type="button"
            onClick={() => void loadData()}
            className="inline-flex items-center gap-1.5 rounded-md bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-800"
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          label="Total Orders"
          value={analytics?.total_orders ?? orders.length}
          sublabel={`${analytics?.fulfilled_orders ?? 0} fulfilled · ${analytics?.cancelled_orders ?? 0} cancelled`}
        />
        <KpiCard
          label="Active Order Value"
          value={`$${analytics?.total_order_value ?? "0.00"}`}
          sublabel={`Avg order: $${analytics?.avg_order_value ?? "0.00"}`}
        />
        <KpiCard
          label="Allocation Coverage"
          value={`${analytics?.allocation_rate_pct ?? 0}%`}
          sublabel={`${analytics?.allocated_orders ?? 0} allocated ready`}
        />
        <KpiCard
          label="Fulfillment Rate"
          value={`${analytics?.fulfillment_rate_pct ?? 0}%`}
          sublabel={`$${analytics?.fulfilled_order_value ?? "0.00"} delivered value`}
        />
      </div>

      {error && (
        <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}
      {statusMessage && (
        <div className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
          {statusMessage}
        </div>
      )}

      {showForm && canWrite && (
        <form onSubmit={(e) => void handleCreateOrder(e)} className="grid grid-cols-1 gap-3 rounded-md border border-slate-200 bg-white p-4 sm:grid-cols-3">
          <input
            type="text"
            required
            value={orderNumber}
            onChange={(e) => setOrderNumber(e.target.value)}
            placeholder="Order # (e.g. SO-2026-10)"
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          />
          <input
            type="text"
            required
            value={customerName}
            onChange={(e) => setCustomerName(e.target.value)}
            placeholder="Customer Name"
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          />
          <input
            type="text"
            value={destinationCity}
            onChange={(e) => setDestinationCity(e.target.value)}
            placeholder="Destination City"
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          />
          <select
            value={warehouseId}
            onChange={(e) => setWarehouseId(e.target.value)}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          >
            {warehouses.map((w) => (
              <option key={w.id} value={w.id}>{w.code} — {w.name}</option>
            ))}
          </select>
          <select
            value={productId}
            onChange={(e) => setProductId(e.target.value)}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          >
            {products.map((p) => (
              <option key={p.id} value={p.id}>{p.sku} — {p.name}</option>
            ))}
          </select>
          <div className="flex items-center gap-2">
            <input
              type="number"
              min={1}
              required
              value={qtyOrdered}
              onChange={(e) => setQtyOrdered(e.target.value)}
              className="w-24 rounded-md border border-slate-300 px-2 py-1.5 text-sm"
            />
            <input
              type="number"
              step="0.01"
              value={unitPrice}
              onChange={(e) => setUnitPrice(e.target.value)}
              placeholder="Unit $"
              className="w-24 rounded-md border border-slate-300 px-2 py-1.5 text-sm"
            />
            <button
              type="submit"
              className="inline-flex items-center gap-1 rounded-md bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-800"
            >
              <ShoppingCart className="h-4 w-4" />
              Create
            </button>
          </div>
          <p className="text-xs text-slate-500 sm:col-span-3">
            Available stock at selected warehouse for chosen SKU: <strong>{availableForSelection}</strong> units
          </p>
        </form>
      )}

      <div className="flex flex-wrap items-center gap-3">
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search order # or customer..."
          className="w-64 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm"
        />
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="draft">Draft</option>
          <option value="confirmed">Confirmed</option>
          <option value="allocated">Allocated</option>
          <option value="partially_fulfilled">Partially Fulfilled</option>
          <option value="fulfilled">Fulfilled</option>
          <option value="cancelled">Cancelled</option>
        </select>
      </div>

      <DataTable
        columns={columns}
        rows={orders}
        rowKey={(r) => r.id}
        loading={loading}
        emptyMessage="No customer orders registered yet."
      />
    </div>
  );
};
