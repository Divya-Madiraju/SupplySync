import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { OrdersPage } from "../pages/OrdersPage";

vi.mock("../contexts/AuthContext", () => ({
  useAuth: () => ({
    organization: { id: "org-1", name: "Acme", slug: "acme", base_currency: "USD" },
    hasPermission: () => true,
  }),
}));

const mockApiRequest = vi.fn((path: string) => {
  if (path.startsWith("/orders/analytics")) {
    return Promise.resolve({
      total_orders: 1,
      draft_orders: 0,
      confirmed_orders: 0,
      allocated_orders: 1,
      partially_fulfilled_orders: 0,
      fulfilled_orders: 0,
      cancelled_orders: 0,
      total_order_value: "1200.00",
      fulfilled_order_value: "0.00",
      avg_order_value: "1200.00",
      allocation_rate_pct: 100.0,
      fulfillment_rate_pct: 0.0,
    });
  }
  if (path.startsWith("/orders")) {
    return Promise.resolve([
      {
        id: "ord-1",
        organization_id: "org-1",
        order_number: "SO-9001",
        customer_name: "Pacific Motors",
        customer_email: null,
        destination_city: "Portland",
        destination_country: "United States",
        warehouse_id: "wh-1",
        linked_shipment_id: null,
        priority: "high",
        status: "allocated",
        order_date: "2026-12-23",
        requested_delivery_date: null,
        currency: "USD",
        total_amount: "1200.00",
        notes: null,
        created_at: "2026-12-23T00:00:00Z",
        updated_at: "2026-12-23T00:00:00Z",
        items: [
          {
            id: "oi-1",
            customer_order_id: "ord-1",
            product_id: "p-1",
            inventory_item_id: "inv-1",
            sku_snapshot: "VALVE-01",
            description: "Control Valve",
            quantity_ordered: 12,
            quantity_allocated: 12,
            quantity_fulfilled: 0,
            unit_price: "100.00",
            line_total: "1200.00",
          },
        ],
      },
    ]);
  }
  return Promise.resolve({ items: [], meta: { page: 1, page_size: 25, total: 0 } });
});

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return {
    ...actual,
    apiRequest: (...args: unknown[]) => mockApiRequest(args[0] as string),
  };
});

describe("OrdersPage", () => {
  it("renders customer orders, allocation breakdown, and fulfill/shipment actions", async () => {
    render(
      <MemoryRouter>
        <OrdersPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("SO-9001")).toBeInTheDocument();
    });
    expect(screen.getByText("Pacific Motors")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Fulfill/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Dispatch Shipment/i })).toBeInTheDocument();
  });
});
