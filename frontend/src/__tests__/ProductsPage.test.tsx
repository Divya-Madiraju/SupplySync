import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ProductsPage } from "../pages/ProductsPage";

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
      if (path.startsWith("/products/categories")) {
        return Promise.resolve([
          {
            id: "cat-1",
            organization_id: "org-1",
            code: "MED",
            name: "Medical",
            is_active: true,
            created_at: "2026-12-17T00:00:00Z",
          },
        ]);
      }
      return Promise.resolve({
        items: [
          {
            id: "p-1",
            organization_id: "org-1",
            category_id: "cat-1",
            sku: "VAC-100",
            name: "Vaccine Vial Pack",
            unit_of_measure: "CASE",
            unit_cost: "142.5000",
            unit_price: "215.0000",
            lead_time_days: 14,
            reorder_point: 50,
            safety_stock: 25,
            is_cold_chain: true,
            is_hazardous: false,
            requires_batch_tracking: true,
            is_active: true,
            created_at: "2026-12-17T00:00:00Z",
            updated_at: "2026-12-17T00:00:00Z",
          },
        ],
        meta: { page: 1, page_size: 20, total_items: 1, total_pages: 1 },
      });
    }),
  };
});

describe("ProductsPage", () => {
  it("renders product SKUs and cold-chain badge from API", async () => {
    render(<ProductsPage />);
    await waitFor(() => {
      expect(screen.getByText("VAC-100")).toBeInTheDocument();
      expect(screen.getByText("Vaccine Vial Pack")).toBeInTheDocument();
      expect(screen.getByText("Cold Chain")).toBeInTheDocument();
    });
  });
});
