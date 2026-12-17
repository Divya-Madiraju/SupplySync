import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { ShipmentsPage } from "../pages/ShipmentsPage";
import { ShipmentTrackingPage } from "../pages/ShipmentTrackingPage";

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
      if (path.includes("/tracking")) {
        return Promise.resolve({
          shipment: {
            id: "shp-1",
            shipment_number: "SHP-20261217-AA11BB",
            origin_name: "Newark Port",
            destination_name: "Chicago Hub",
            status: "in_transit",
            priority: "high",
            items: [],
            documents: [],
          },
          is_delayed: false,
          total_delay_minutes: 0,
          latest_location: "Cleveland Checkpoint",
          contains_simulated_gps: true,
          events: [
            {
              id: "ev-1",
              shipment_id: "shp-1",
              event_type: "checkpoint",
              status_snapshot: "in_transit",
              location_name: "Cleveland Checkpoint",
              latitude: 41.499,
              longitude: -81.694,
              event_timestamp: "2026-12-17T10:00:00Z",
              source: "simulated_gps",
              is_simulated: true,
              delay_minutes: 0,
            },
          ],
        });
      }
      return Promise.resolve({
        items: [
          {
            id: "shp-1",
            organization_id: "org-1",
            shipment_number: "SHP-20261217-AA11BB",
            origin_name: "Newark Port",
            origin_country: "United States",
            destination_name: "Chicago Hub",
            destination_country: "United States",
            carrier_name: "Atlas Freight",
            priority: "high",
            status: "in_transit",
            total_weight_kg: "500.000",
            total_volume_cbm: "4.0000",
            items: [],
            documents: [],
            created_at: "2026-12-17T00:00:00Z",
          },
        ],
        meta: { page: 1, page_size: 15, total_items: 1, total_pages: 1 },
      });
    }),
  };
});

describe("Shipments and Tracking Pages", () => {
  it("renders ShipmentsPage rows", async () => {
    render(
      <MemoryRouter>
        <ShipmentsPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("SHP-20261217-AA11BB")).toBeInTheDocument();
      expect(screen.getAllByText("In Transit").length).toBeGreaterThanOrEqual(2);
    });
  });

  it("renders ShipmentTrackingPage with Simulated GPS badge", async () => {
    render(
      <MemoryRouter>
        <ShipmentTrackingPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getAllByText(/Cleveland Checkpoint/).length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText("Contains Simulated GPS")).toBeInTheDocument();
    });
  });
});
