import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { ReturnsPage } from "../pages/ReturnsPage";
import { ReverseLogisticsPage } from "../pages/ReverseLogisticsPage";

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
      if (path.startsWith("/returns/analytics")) {
        return Promise.resolve({
          total_rmas: 3,
          open_rmas: 2,
          completed_rmas: 1,
          rejected_rmas: 0,
          total_estimated_cost: "450.00",
          total_actual_cost: "320.00",
          total_repair_cost: "85.00",
          total_disposal_cost: "60.00",
          total_salvage_value: "15.00",
          net_reverse_cost: "450.00",
          return_rate_by_reason: { defective: 2, damaged_in_transit: 1 },
          dispositions: { refurbish: 2, dispose: 1 },
        });
      }
      if (path.startsWith("/returns/rmas")) {
        return Promise.resolve({
          items: [
            {
              id: "rma-1",
              organization_id: "org-1",
              rma_number: "RMA-2026-001",
              return_type: "customer_return",
              reason_code: "defective",
              status: "received",
              estimated_cost: "150.00",
              actual_cost: "0.00",
              currency: "USD",
              requested_at: "2026-12-01T10:00:00Z",
              items: [
                {
                  id: "ri-1",
                  rma_id: "rma-1",
                  sku_snapshot: "SKU-100",
                  quantity_returned: 2,
                  condition_reported: "defective",
                  disposition: "pending",
                },
              ],
            },
          ],
          meta: { page: 1, page_size: 15, total_items: 1, total_pages: 1 },
        });
      }
      if (path.startsWith("/returns/repairs")) {
        return Promise.resolve([
          {
            id: "rep-1",
            rma_id: "rma-1",
            order_number: "RPR-88101",
            work_type: "refurbish",
            status: "queued",
            quantity: 2,
            repair_cost: "85.00",
            restock_on_complete: true,
            created_at: "2026-12-02T10:00:00Z",
          },
        ]);
      }
      if (path.startsWith("/returns/disposals")) {
        return Promise.resolve([
          {
            id: "disp-1",
            rma_id: "rma-1",
            disposal_number: "DSP-44120",
            disposal_method: "recycle",
            quantity: 1,
            disposal_cost: "60.00",
            salvage_value: "15.00",
            status: "completed",
            created_at: "2026-12-03T10:00:00Z",
          },
        ]);
      }
      if (path.startsWith("/warehouses")) {
        return Promise.resolve({ items: [], meta: { page: 1, page_size: 50, total_items: 0, total_pages: 1 } });
      }
      return Promise.resolve({});
    }),
  };
});

describe("Returns & Reverse Logistics Pages", () => {
  it("renders ReturnsPage with RMA records", async () => {
    render(
      <MemoryRouter>
        <ReturnsPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("RMA-2026-001")).toBeInTheDocument();
      expect(screen.getByText("Inspect & Restock")).toBeInTheDocument();
    });
  });

  it("renders ReverseLogisticsPage with repair and disposal orders", async () => {
    render(
      <MemoryRouter>
        <ReverseLogisticsPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("RPR-88101")).toBeInTheDocument();
      expect(screen.getByText("DSP-44120")).toBeInTheDocument();
      expect(screen.getByText("$450.00")).toBeInTheDocument();
    });
  });
});
