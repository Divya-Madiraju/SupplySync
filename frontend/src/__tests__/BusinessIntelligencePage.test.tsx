import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeAll, describe, expect, it, vi } from "vitest";
import { BusinessIntelligencePage } from "../pages/BusinessIntelligencePage";

beforeAll(() => {
  if (typeof globalThis.ResizeObserver === "undefined") {
    globalThis.ResizeObserver = class ResizeObserver {
      observe() {}
      unobserve() {}
      disconnect() {}
    };
  }
});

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
    apiRequest: vi.fn((path: string, init?: RequestInit) => {
      if (path.startsWith("/analytics/overview")) {
        return Promise.resolve({
          total_suppliers: 14,
          active_suppliers: 12,
          total_purchase_orders: 38,
          pending_purchase_orders: 5,
          total_shipments: 44,
          in_transit_shipments: 9,
          delayed_shipments: 4,
          on_time_delivery_pct: 90.91,
          avg_delivery_hours: 34.5,
          warehouse_utilization_pct: 64.2,
          inventory_turnover_ratio: 0.42,
          procurement_expenditure: "184250.00",
          logistics_expenditure: "19400.00",
          risk_indicators: {
            delayed_shipments: 4,
            open_capa_requests: 2,
            open_compliance_violations: 1,
            open_cold_chain_excursions: 0,
            active_product_recalls: 0,
            low_stock_skus: 3,
          },
          shipment_status_breakdown: { delivered: 31, in_transit: 9, delayed: 4 },
        });
      }
      if (path.startsWith("/analytics/suppliers")) {
        return Promise.resolve({
          total_suppliers: 1,
          avg_on_time_pct: 94.0,
          avg_defect_rate_pct: 1.5,
          top_performers: ["Apex Metals"],
          delay_risk_suppliers: [],
          suppliers: [
            {
              supplier_id: "sup-1",
              code: "SUP-APEX",
              name: "Apex Metals",
              category: "raw_materials",
              country: "US",
              risk_level: "low",
              compliance_status: "verified",
              total_orders: 12,
              total_spend: "82000.00",
              shipment_count: 10,
              delayed_shipments: 1,
              on_time_delivery_pct: 90.0,
              avg_delivery_delay_hours: 1.5,
              inspected_units: 200,
              rejected_units: 3,
              defect_rate_pct: 1.5,
              sla_observations: 10,
              sla_breaches: 0,
              sla_compliance_pct: 100.0,
              composite_reliability_score: 94.4,
            },
          ],
        });
      }
      if (path.startsWith("/analytics/procurement")) {
        return Promise.resolve({
          total_po_count: 38,
          total_spend: "184250.00",
          avg_po_value: "4848.68",
          po_approval_avg_hours: 6.4,
          hhi_concentration_index: 2150.0,
          invoice_variance_total: "450.00",
          cost_savings_opportunity: "5527.50",
          monthly_spend_trend: [{ month: "2026-11", po_count: 18, spend_amount: "92000.00" }],
          top_supplier_shares: [],
          budget_utilization: [],
        });
      }
      if (path.startsWith("/analytics/inventory")) {
        return Promise.resolve({
          total_inventory_valuation: "96400.00",
          total_units_on_hand: "4200",
          total_units_reserved: "300",
          total_sku_positions: 28,
          low_stock_count: 3,
          overstock_count: 2,
          expiring_within_30d_count: 1,
          overall_turnover_ratio: 0.42,
          avg_warehouse_utilization_pct: 64.2,
          stock_health_breakdown: { healthy: 23, low_stock: 3, overstock: 2, out_of_stock: 0 },
          warehouses: [
            {
              warehouse_id: "wh-1",
              warehouse_code: "WH-EAST",
              warehouse_name: "Newark Hub",
              region: "East",
              total_skus: 28,
              total_units_on_hand: "4200",
              total_units_reserved: "300",
              inventory_valuation: "96400.00",
              capacity_utilization_pct: 64.2,
              low_stock_skus: 3,
              overstock_skus: 2,
              turnover_ratio: 0.42,
            },
          ],
          expiring_lots: [],
        });
      }
      if (path.startsWith("/analytics/snapshots") && init?.method === "POST") {
        return Promise.resolve({
          id: "snap-1",
          organization_id: "org-1",
          snapshot_name: "Q4 Baseline",
          period_start: null,
          period_end: null,
          metrics: { on_time_delivery_pct: 90.91, procurement_expenditure: "184250.00" },
          captured_at: "2026-12-01T12:00:00Z",
        });
      }
      if (path.startsWith("/analytics/snapshots")) {
        return Promise.resolve([
          {
            id: "snap-1",
            organization_id: "org-1",
            snapshot_name: "Monthly Close",
            period_start: null,
            period_end: null,
            metrics: { on_time_delivery_pct: 90.91, procurement_expenditure: "184250.00" },
            captured_at: "2026-12-01T12:00:00Z",
          },
        ]);
      }
      if (path.startsWith("/analytics/dashboards")) {
        return Promise.resolve([]);
      }
      if (path.startsWith("/warehouses") || path.startsWith("/suppliers")) {
        return Promise.resolve({ items: [] });
      }
      return Promise.resolve({});
    }),
  };
});

describe("Business Intelligence Page", () => {
  it("renders executive KPIs, switches across BI tabs, and shows snapshots", async () => {
    render(
      <MemoryRouter>
        <BusinessIntelligencePage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Enterprise Business Intelligence")).toBeInTheDocument();
      expect(screen.getByText("90.91%")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText("Supplier Performance"));
    expect(screen.getByText("Apex Metals")).toBeInTheDocument();

    fireEvent.click(screen.getByText("Procurement & Spend"));
    expect(screen.getByText("2150")).toBeInTheDocument();

    fireEvent.click(screen.getByText("Inventory & Warehouses"));
    expect(screen.getByText(/Newark Hub/)).toBeInTheDocument();

    fireEvent.click(screen.getByText("Snapshots & Presets"));
    expect(screen.getByText("Monthly Close")).toBeInTheDocument();
  });
});
