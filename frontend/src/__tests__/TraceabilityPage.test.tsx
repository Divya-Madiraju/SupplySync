import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { ProductTraceabilityPage } from "../pages/ProductTraceabilityPage";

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
      if (path.startsWith("/traceability/batches")) {
        return Promise.resolve({
          items: [
            {
              id: "bat-1",
              batch_number: "BAT-2026-CH01",
              lot_number: "LOT-CH-881",
              product_id: "prod-1",
              origin_country: "CH",
              origin_facility: "Basel Cleanroom 2",
              quantity_produced: 500,
              status: "active",
              events: [],
              created_at: "2026-12-01T10:00:00Z",
            },
          ],
          meta: { page: 1, page_size: 15, total_items: 1, total_pages: 1 },
        });
      }
      if (path.startsWith("/products")) {
        return Promise.resolve({ items: [], meta: { page: 1, page_size: 50, total_items: 0, total_pages: 1 } });
      }
      return Promise.resolve({});
    }),
  };
});

describe("Product Traceability Page", () => {
  it("renders batch origin records and trace action", async () => {
    render(
      <MemoryRouter>
        <ProductTraceabilityPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("BAT-2026-CH01")).toBeInTheDocument();
      expect(screen.getByText("Trace Lineage")).toBeInTheDocument();
    });
  });
});
