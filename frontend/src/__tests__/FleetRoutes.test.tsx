import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { DriversPage } from "../pages/DriversPage";
import { FleetPage } from "../pages/FleetPage";
import { RoutePlanningPage } from "../pages/RoutePlanningPage";
import { TransportationPage } from "../pages/TransportationPage";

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
      if (path.startsWith("/transportation/transporters")) {
        return Promise.resolve({
          items: [
            {
              id: "trn-1",
              code: "TRN-ATLAS",
              name: "Atlas Freight Lines",
              service_modes: "road,ltl",
              country: "United States",
              city: "Newark",
              base_rate_per_km: "1.85",
              currency: "USD",
              on_time_pct: "96.5",
              rating: "4.8",
              status: "active",
            },
          ],
          meta: { page: 1, page_size: 15, total_items: 1, total_pages: 1 },
        });
      }
      if (path.startsWith("/fleet/vehicles")) {
        return Promise.resolve({
          items: [
            {
              id: "veh-1",
              registration_number: "NJ-99401",
              make: "Freightliner",
              model: "Cascadia",
              year: 2025,
              capacity_weight_kg: "20000",
              capacity_volume_cbm: "70",
              odometer_km: 15200,
              status: "available",
            },
          ],
          meta: { page: 1, page_size: 15, total_items: 1, total_pages: 1 },
        });
      }
      if (path.startsWith("/fleet/utilization")) {
        return Promise.resolve({
          total_vehicles: 4,
          available_vehicles: 3,
          assigned_vehicles: 1,
          maintenance_vehicles: 0,
          utilization_pct: 25.0,
          total_drivers: 5,
          available_drivers: 4,
          on_duty_drivers: 1,
          active_assignments: 1,
        });
      }
      if (path.startsWith("/fleet/assignments")) {
        return Promise.resolve([]);
      }
      if (path.startsWith("/fleet/drivers/compliance-alerts")) {
        return Promise.resolve([]);
      }
      if (path.startsWith("/fleet/drivers")) {
        return Promise.resolve({
          items: [
            {
              id: "drv-1",
              employee_code: "DRV-01",
              full_name: "Elena Rostova",
              phone: "***-***-0192",
              email: "e***@carrier.example",
              license_number: "REDACTED",
              license_class: "CDL-A",
              license_expiry_date: "2027-06-01",
              availability_status: "available",
              safety_score: "98.0",
              on_time_rate: "97.2",
              pii_redacted: true,
            },
          ],
          meta: { page: 1, page_size: 15, total_items: 1, total_pages: 1 },
        });
      }
      if (path.startsWith("/routes")) {
        return Promise.resolve({
          items: [
            {
              id: "rt-1",
              route_code: "RT-EAST-1",
              name: "Newark to Chicago Corridor",
              origin_name: "Newark Hub",
              origin_lat: 40.7357,
              origin_lng: -74.1724,
              destination_name: "Chicago Center",
              destination_lat: 41.8781,
              destination_lng: -87.6298,
              total_distance_km: "1265.40",
              estimated_duration_minutes: 1080,
              estimated_cost: "2341.00",
              currency: "USD",
              is_optimized: true,
              is_estimated_only: true,
              status: "active",
              stops: [],
            },
          ],
          meta: { page: 1, page_size: 15, total_items: 1, total_pages: 1 },
        });
      }
      return Promise.resolve([]);
    }),
  };
});

describe("Transportation, Fleet, Drivers, and Route Planning Pages", () => {
  it("renders TransportationPage with carrier list", async () => {
    render(
      <MemoryRouter>
        <TransportationPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("Atlas Freight Lines")).toBeInTheDocument();
    });
  });

  it("renders FleetPage with utilization KPI and vehicle row", async () => {
    render(
      <MemoryRouter>
        <FleetPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("NJ-99401")).toBeInTheDocument();
      expect(screen.getByText("25.0%")).toBeInTheDocument();
    });
  });

  it("renders DriversPage with RBAC PII redaction badge", async () => {
    render(
      <MemoryRouter>
        <DriversPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("Elena Rostova")).toBeInTheDocument();
      expect(screen.getByText(/PII Redacted/)).toBeInTheDocument();
    });
  });

  it("renders RoutePlanningPage with non-live traffic disclosure", async () => {
    render(
      <MemoryRouter>
        <RoutePlanningPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("RT-EAST-1")).toBeInTheDocument();
      expect(screen.getByText(/Offline Estimate \(Non-Live Traffic\)/)).toBeInTheDocument();
    });
  });
});
