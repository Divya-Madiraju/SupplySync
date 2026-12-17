import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { DashboardPage } from "../pages/DashboardPage";
import { DeliveriesPage } from "../pages/DeliveriesPage";
import { FreightManagementPage } from "../pages/FreightManagementPage";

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
      if (path.startsWith("/ready")) {
        return Promise.resolve({
          status: "ready",
          environment: "test",
          checks: { database: "up", cache: "up" },
        });
      }
      if (path.startsWith("/logistics/dashboard")) {
        return Promise.resolve({
          analytics: {
            total_shipments: 12,
            in_transit_shipments: 5,
            delivered_shipments: 6,
            delayed_shipments: 1,
            on_time_delivery_pct: 85.7,
            total_routes: 4,
            optimized_routes: 3,
            fleet_utilization_pct: 75.0,
            total_freight_billed: "18400.00",
            total_transport_expenses: "2100.00",
          },
          active_deliveries: 4,
          pending_deliveries: 2,
          open_shipment_exceptions: 1,
          open_delivery_exceptions: 0,
          disputed_freight_invoices: 1,
          expiring_driver_credentials: 0,
          attention_alerts: [
            {
              category: "freight",
              severity: "medium",
              title: "Disputed freight invoice INV-FRT-99",
              reference_id: "inv-99",
            },
          ],
        });
      }
      if (path.startsWith("/organizations/audit-logs")) {
        return Promise.resolve({ items: [], meta: { page: 1, page_size: 8, total_items: 0, total_pages: 1 } });
      }
      if (path.startsWith("/deliveries/performance")) {
        return Promise.resolve({
          total_deliveries: 8,
          delivered_count: 6,
          partially_delivered_count: 1,
          failed_count: 0,
          rescheduled_count: 1,
          open_exceptions: 1,
          completion_rate_pct: 87.5,
        });
      }
      if (path.startsWith("/deliveries")) {
        return Promise.resolve({
          items: [
            {
              id: "del-1",
              delivery_number: "DEL-20261217-101",
              recipient_name: "Midwest Medical Depot",
              delivery_address: "400 W Monroe St",
              city: "Chicago",
              scheduled_date: "2026-12-18",
              status: "out_for_delivery",
              total_units: 24,
              delivered_units: 0,
            },
          ],
          meta: { page: 1, page_size: 15, total_items: 1, total_pages: 1 },
        });
      }
      if (path.startsWith("/fleet/drivers")) {
        return Promise.resolve({ items: [], meta: { page: 1, page_size: 50, total_items: 0, total_pages: 1 } });
      }
      if (path.startsWith("/freight/rates")) {
        return Promise.resolve({
          items: [
            {
              id: "rate-1",
              rate_name: "East-Midwest Corridor",
              origin_region: "US-East",
              destination_region: "US-Midwest",
              transport_mode: "road",
              base_fee: "150.00",
              rate_per_km: "1.90",
              fuel_surcharge_pct: "12.50",
              currency: "USD",
            },
          ],
          meta: { page: 1, page_size: 25, total_items: 1, total_pages: 1 },
        });
      }
      if (path.startsWith("/freight/invoices")) {
        return Promise.resolve({
          items: [
            {
              id: "inv-1",
              invoice_number: "FRT-INV-2026-01",
              invoice_date: "2026-12-15",
              due_date: "2027-01-14",
              estimated_amount: "1500.00",
              billed_amount: "1780.00",
              variance_amount: "280.00",
              currency: "USD",
              audit_status: "disputed",
            },
          ],
          meta: { page: 1, page_size: 15, total_items: 1, total_pages: 1 },
        });
      }
      if (path.startsWith("/freight/audit-report")) {
        return Promise.resolve({
          total_invoices: 1,
          approved_count: 0,
          disputed_count: 1,
          paid_count: 0,
          total_estimated_amount: "1500.00",
          total_billed_amount: "1780.00",
          total_variance_amount: "280.00",
          total_expenses_amount: "420.00",
        });
      }
      return Promise.resolve([]);
    }),
  };
});

describe("Deliveries, Freight, and Logistics Dashboard Pages", () => {
  it("renders DeliveriesPage with delivery list and KPI", async () => {
    render(
      <MemoryRouter>
        <DeliveriesPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("DEL-20261217-101")).toBeInTheDocument();
      expect(screen.getByText("Midwest Medical Depot")).toBeInTheDocument();
      expect(screen.getByText("87.5%")).toBeInTheDocument();
    });
  });

  it("renders FreightManagementPage with disputed invoice and tariff rate", async () => {
    render(
      <MemoryRouter>
        <FreightManagementPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("FRT-INV-2026-01")).toBeInTheDocument();
      expect(screen.getByText("East-Midwest Corridor")).toBeInTheDocument();
    });
  });

  it("renders DashboardPage with live logistics KPIs and attention queue", async () => {
    render(
      <MemoryRouter>
        <DashboardPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("In-Transit Shipments")).toBeInTheDocument();
      expect(screen.getByText("Disputed freight invoice INV-FRT-99")).toBeInTheDocument();
    });
  });
});
