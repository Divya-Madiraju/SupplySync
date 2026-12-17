import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { ProductRecallPage } from "../pages/ProductRecallPage";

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
      if (path.startsWith("/traceability/recalls")) {
        return Promise.resolve([
          {
            id: "rcl-1",
            recall_number: "RCL-2026-09",
            title: "Seal Integrity Advisory",
            product_id: "prod-1",
            severity: "class_i",
            reason: "Cap torque deviation",
            status: "quarantine_active",
            initiated_at: "2026-12-01T10:00:00Z",
            affected_batches: [{ id: "imp-1", recall_id: "rcl-1", batch_id: "bat-1", affected_quantity: 250, quarantined: true, disposition_status: "quarantined" }],
            notifications: [{ id: "not-1", recall_id: "rcl-1", recipient_type: "warehouse", recipient_name: "West Coast Hub", channel: "in_app", acknowledged: false, sent_at: "2026-12-01T10:00:00Z" }],
          },
        ]);
      }
      if (path.startsWith("/traceability/batches")) {
        return Promise.resolve({ items: [], meta: { page: 1, page_size: 50, total_items: 0, total_pages: 1 } });
      }
      if (path.startsWith("/products")) {
        return Promise.resolve({ items: [], meta: { page: 1, page_size: 50, total_items: 0, total_pages: 1 } });
      }
      return Promise.resolve({});
    }),
  };
});

describe("Product Recall Page", () => {
  it("renders recalls list and resolve button", async () => {
    render(
      <MemoryRouter>
        <ProductRecallPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("RCL-2026-09")).toBeInTheDocument();
      expect(screen.getByText("Resolve Recall")).toBeInTheDocument();
    });
  });
});
