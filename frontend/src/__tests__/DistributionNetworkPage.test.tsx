import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { DistributionNetworkPage } from "../pages/DistributionNetworkPage";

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
      if (path.startsWith("/network/analytics")) {
        return Promise.resolve({
          total_zones: 1,
          total_centers: 2,
          active_centers: 2,
          avg_capacity_utilization_percent: "42.50",
          total_transfers: 1,
          dispatched_transfers: 0,
          total_estimated_transfer_cost: "300.00",
        });
      }
      if (path.startsWith("/network/zones")) {
        return Promise.resolve([
          { id: "zn-1", zone_code: "NA-EAST", name: "NA East", region: "North America", countries_csv: "US", target_sla_hours: 24, is_active: true },
        ]);
      }
      if (path.startsWith("/network/centers")) {
        return Promise.resolve([
          {
            id: "dc-1",
            warehouse_id: "wh-1",
            warehouse_code: "WH-NE1",
            warehouse_name: "Newark Primary Hub",
            region: "North America",
            dc_tier: "primary_hub",
            daily_throughput_capacity: 4000,
            operating_cost_per_unit: "1.50",
            total_capacity_units: 10000,
            occupied_units: 4250,
            utilization_percent: "42.50",
            status: "active",
          },
        ]);
      }
      if (path.startsWith("/network/transfers")) {
        return Promise.resolve([
          {
            id: "tr-1",
            plan_number: "NTR-44012",
            source_dc_id: "dc-1",
            destination_dc_id: "dc-2",
            quantity: 200,
            estimated_cost: "300.00",
            status: "planned",
            created_at: "2026-12-01T10:00:00Z",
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

describe("Distribution Network Page", () => {
  it("renders distribution centers, transfer plans, and dispatch action", async () => {
    render(
      <MemoryRouter>
        <DistributionNetworkPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("Newark Primary Hub")).toBeInTheDocument();
      expect(screen.getByText("NTR-44012")).toBeInTheDocument();
      expect(screen.getByText("Dispatch Transfer")).toBeInTheDocument();
    });
  });
});
