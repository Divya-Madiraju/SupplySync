import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { ImportExportPage } from "../pages/ImportExportPage";
import { TradeDocumentsPage } from "../pages/TradeDocumentsPage";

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
      if (path.startsWith("/trade/analytics")) {
        return Promise.resolve({
          total_shipments: 2,
          import_count: 1,
          export_count: 1,
          cleared_count: 1,
          inspection_hold_count: 0,
          pending_count: 1,
          total_declared_value: "75000.00",
          total_estimated_duty: "3750.00",
          total_other_charges: "500.00",
          total_landed_charges: "4250.00",
          clearance_source_note: "Internal customs tracking records (no direct government customs authority API connection)",
          corridors: { "CN->US": 1 },
        });
      }
      if (path.startsWith("/trade/shipments")) {
        return Promise.resolve({
          items: [
            {
              id: "tr-1",
              organization_id: "org-1",
              trade_number: "IMP-2026-881",
              direction: "import",
              origin_country: "CN",
              destination_country: "US",
              incoterm: "CIF",
              hs_code: "8542.31.00",
              declared_value: "50000.00",
              duty_rate_percent: "7.50",
              estimated_duty_amount: "3750.00",
              other_charges_amount: "500.00",
              currency: "USD",
              customs_status: "pending",
              milestones: [],
              created_at: "2026-12-01T10:00:00Z",
            },
          ],
          meta: { page: 1, page_size: 15, total_items: 1, total_pages: 1 },
        });
      }
      if (path.startsWith("/trade/documents")) {
        return Promise.resolve([
          {
            id: "doc-1",
            trade_shipment_id: "tr-1",
            document_type: "commercial_invoice",
            document_number: "CI-2026-991",
            issuer_name: "Shenzhen Electronics",
            verified: true,
            created_at: "2026-12-02T10:00:00Z",
          },
        ]);
      }
      return Promise.resolve({});
    }),
  };
});

describe("Import/Export and Trade Documents Pages", () => {
  it("renders ImportExportPage with trade dossiers and duty metrics", async () => {
    render(
      <MemoryRouter>
        <ImportExportPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("IMP-2026-881")).toBeInTheDocument();
      expect(screen.getByText("$4250.00")).toBeInTheDocument();
    });
  });

  it("renders TradeDocumentsPage with commercial invoice record", async () => {
    render(
      <MemoryRouter>
        <TradeDocumentsPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("CI-2026-991")).toBeInTheDocument();
      expect(screen.getByText("Verified")).toBeInTheDocument();
    });
  });
});
