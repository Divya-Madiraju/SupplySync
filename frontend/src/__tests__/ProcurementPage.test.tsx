import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ProcurementPage } from "../pages/ProcurementPage";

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
      if (path.startsWith("/procurement/summary")) {
        return Promise.resolve({
          total_purchase_orders: 1,
          pending_approval_orders: 1,
          open_orders: 0,
          received_orders: 0,
          total_committed_spend: "2520.00",
          total_invoiced_amount: "0.00",
          pending_requisitions: 1,
        });
      }
      if (path.startsWith("/procurement/purchase-orders")) {
        return Promise.resolve({
          items: [
            {
              id: "po-1",
              organization_id: "org-1",
              po_number: "PO-2026-001",
              supplier_id: "sup-1",
              order_date: "2026-12-17",
              currency: "USD",
              subtotal: "2400.00",
              tax_amount: "120.00",
              total_amount: "2520.00",
              status: "pending_approval",
              items: [
                {
                  id: "poi-1",
                  purchase_order_id: "po-1",
                  sku_snapshot: "STL-500",
                  description: "Stainless Coil",
                  quantity_ordered: 24,
                  quantity_received: 0,
                  unit_price: "100.00",
                  line_total: "2400.00",
                },
              ],
              created_at: "2026-12-17T00:00:00Z",
            },
          ],
          meta: { page: 1, page_size: 15, total_items: 1, total_pages: 1 },
        });
      }
      if (path.startsWith("/suppliers") || path.startsWith("/products")) {
        return Promise.resolve({ items: [], meta: { page: 1, page_size: 100, total_items: 0, total_pages: 1 } });
      }
      return Promise.resolve([]);
    }),
  };
});

describe("ProcurementPage", () => {
  it("renders purchase orders and approval action", async () => {
    render(<ProcurementPage />);
    await waitFor(() => {
      expect(screen.getByText("PO-2026-001")).toBeInTheDocument();
      expect(screen.getByText("USD 2520.00")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "Approve" })).toBeInTheDocument();
    });
  });
});
