import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { InventoryPage } from "../pages/InventoryPage";
import { WarehousesPage } from "../pages/WarehousesPage";

vi.mock("../contexts/AuthContext", () => ({
  useAuth: () => ({
    organization: { id: "org-1", name: "Acme", slug: "acme", base_currency: "USD" },
    hasPermission: () => true,
  }),
}));

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return {
    ...actual,
    apiRequest: vi.fn((path: string) => {
      if (path.startsWith("/warehouses")) {
        return Promise.resolve([
          {
            id: "wh-1",
            organization_id: "org-1",
            code: "WH-EAST",
            name: "East Coast Hub",
            region: "North America",
            country: "United States",
            total_capacity_units: 1000,
            occupied_units: 250,
            supports_cold_chain: true,
            is_active: true,
            utilization_pct: 25.0,
            created_at: "2026-12-17T00:00:00Z",
          },
        ]);
      }
      if (path.startsWith("/inventory/valuation")) {
        return Promise.resolve({
          total_skus_stocked: 1,
          total_units_on_hand: 20,
          total_inventory_value: "1000.00",
          low_stock_count: 1,
          out_of_stock_count: 0,
          overstock_count: 0,
        });
      }
      if (path.startsWith("/inventory")) {
        return Promise.resolve({
          items: [
            {
              id: "inv-1",
              warehouse_id: "wh-1",
              product_id: "prod-1",
              lot_number: "LOT-2026-A",
              quantity_on_hand: 20,
              quantity_reserved: 0,
              quantity_available: 20,
              reorder_point: 30,
              safety_stock: 15,
              unit_cost: "50.00",
              stock_status: "low_stock",
              updated_at: "2026-12-17T00:00:00Z",
            },
          ],
          meta: { page: 1, page_size: 20, total_items: 1, total_pages: 1 },
        });
      }
      return Promise.resolve({ items: [], meta: { page: 1, page_size: 100, total_items: 0, total_pages: 1 } });
    }),
  };
});

describe("Warehouse and Inventory Pages", () => {
  it("renders WarehousesPage with utilization percentage", async () => {
    render(<WarehousesPage />);
    await waitFor(() => {
      expect(screen.getByText("WH-EAST")).toBeInTheDocument();
      expect(screen.getByText("25.0%")).toBeInTheDocument();
    });
  });

  it("renders InventoryPage with low-stock alert badge", async () => {
    render(<InventoryPage />);
    await waitFor(() => {
      expect(screen.getByText("USD 1,000.00")).toBeInTheDocument();
      expect(screen.getByText("Low Stock")).toBeInTheDocument();
    });
  });
});
