import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeAll, describe, expect, it, vi } from "vitest";
import { SopScenariosPage } from "../pages/SopScenariosPage";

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

const mockApiRequest = vi.fn((path: string) => {
  if (path.startsWith("/sop/scenarios/compare")) {
    return Promise.resolve({
      scenarios: [
        {
          scenario_id: "sc-1",
          name: "Port Strike Stress",
          scenario_type: "supplier_lead_time_disruption",
          projected_total_demand: 450,
          projected_inventory_runway_days: 14.2,
          stockout_risk_tier: "high",
          recommended_procurement_units: 180,
          estimated_mitigation_cost: "18500.00",
          projected_warehouse_utilization_pct: 64.0,
        },
      ],
    });
  }
  if (path.startsWith("/sop/scenarios")) {
    return Promise.resolve([
      {
        id: "sc-1",
        organization_id: "org-1",
        name: "Port Strike Stress",
        scenario_type: "supplier_lead_time_disruption",
        horizon_days: 30,
        demand_delta_pct: 20,
        lead_time_delta_days: 10,
        supplier_capacity_pct: 65,
        warehouse_capacity_pct: 100,
        inventory_shock_pct: -10,
        safety_stock_multiplier: 1.5,
        procurement_cost_delta_pct: 5,
        status: "executed",
        notes: null,
        created_at: "2026-12-23T00:00:00Z",
        updated_at: "2026-12-23T00:00:00Z",
        latest_result: {
          id: "res-1",
          scenario_id: "sc-1",
          executed_at: "2026-12-23T00:00:00Z",
          baseline_daily_demand: 12.5,
          projected_daily_demand: 15,
          projected_total_demand: 450,
          available_inventory_units: 213,
          effective_safety_stock_units: 90,
          projected_inventory_runway_days: 14.2,
          stockout_risk_score: 68.5,
          stockout_risk_tier: "high",
          recommended_procurement_units: 180,
          supplier_disruption_impact_score: 52.0,
          projected_warehouse_utilization_pct: 64.0,
          estimated_mitigation_cost: "18500.00",
          methodology_note: "Scenario planning estimates, not guaranteed forecasts.",
          sku_impacts: [
            {
              product_id: "p-1",
              sku: "SOP-SKU-1",
              available_units: 213,
              safety_stock_target: 90,
              projected_demand_units: 450,
              runway_days: 14.2,
              shortfall_units: 180,
            },
          ],
          recommendations: ["Schedule replenishment purchase orders for 180 projected shortfall units."],
        },
      },
    ]);
  }
  return Promise.resolve({});
});

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return {
    ...actual,
    apiRequest: (...args: unknown[]) => mockApiRequest(args[0] as string),
  };
});

describe("SopScenariosPage", () => {
  it("renders S&OP scenario KPIs, comparison chart, methodology note, and SKU impacts", async () => {
    render(
      <MemoryRouter>
        <SopScenariosPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Port Strike Stress")).toBeInTheDocument();
    });
    expect(screen.getByText("14.2 days")).toBeInTheDocument();
    expect(screen.getByText("SOP-SKU-1")).toBeInTheDocument();
    expect(screen.getByText(/Scenario planning estimates, not guaranteed forecasts/i)).toBeInTheDocument();
  });
});
