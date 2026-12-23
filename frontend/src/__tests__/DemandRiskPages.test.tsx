import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeAll, describe, expect, it, vi } from "vitest";
import { DemandForecastingPage } from "../pages/DemandForecastingPage";
import { RiskIntelligencePage } from "../pages/RiskIntelligencePage";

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
    apiRequest: vi.fn((path: string) => {
      if (path.startsWith("/intelligence/demand-forecast")) {
        return Promise.resolve([
          {
            id: "fc-1",
            organization_id: "org-1",
            product_id: "p-1",
            warehouse_id: "w-1",
            region: null,
            granularity: "weekly",
            horizon_periods: 6,
            algorithm: "gradient_boosting_regressor",
            uses_synthetic_baseline: true,
            baseline_disclosure: "Augmented sparse history with deterministic synthetic seasonal baseline.",
            training_sample_count: 36,
            mae: 4.2,
            rmse: 5.5,
            mape_pct: 6.8,
            trend_direction: "increasing",
            seasonality_strength: 0.21,
            forecast_points: [
              {
                period_label: "2026-12-07",
                period_start: "2026-12-07",
                predicted_demand: 112.5,
                lower_bound: 103.4,
                upper_bound: 121.6,
                is_historical: false,
                actual_demand: null,
              },
            ],
            feature_importance: { lag_1: 0.45 },
            metadata: {},
            created_at: "2026-12-01T12:00:00Z",
          },
        ]);
      }
      if (path.startsWith("/intelligence/inventory-optimization")) {
        return Promise.resolve({
          service_level_target: 0.95,
          holding_cost_rate: 0.22,
          fixed_order_cost: 75,
          total_items_analyzed: 1,
          reorder_now_count: 1,
          overstock_items_count: 0,
          total_annual_carrying_cost: 440,
          estimated_holding_savings: 0,
          items: [
            {
              inventory_item_id: "inv-1",
              warehouse_id: "wh-1",
              warehouse_code: "WH-EAST",
              product_id: "p-1",
              sku: "SKU-MOT-9",
              product_name: "Servo Motor",
              current_on_hand: 10,
              current_reorder_point: 20,
              current_safety_stock: 5,
              unit_cost: 40,
              estimated_daily_demand: 3,
              demand_std_dev: 1,
              recommended_safety_stock: 5,
              recommended_reorder_point: 26,
              recommended_eoq: 64,
              annual_carrying_cost: 88,
              shortage_risk_score: 78,
              overstock_excess_units: 0,
              stock_status_action: "reorder_now",
              recommendation_note: "Place EOQ order.",
            },
          ],
          rebalance_suggestions: [],
        });
      }
      if (path.startsWith("/intelligence/procurement")) {
        return Promise.resolve({
          total_reorder_recommendations: 1,
          total_estimated_procurement_spend: 2560,
          projected_savings_amount: 120,
          purchase_recommendations: [],
          supplier_rankings: [],
          cost_anomalies: [],
        });
      }
      if (path.startsWith("/intelligence/supply-chain-risk")) {
        return Promise.resolve({
          overall_network_risk_score: 62.4,
          network_risk_tier: "high",
          high_risk_supplier_count: 1,
          single_source_dependency_alerts: ["Apex Metals holds 72% of spend"],
          warehouse_capacity_bottlenecks: [],
          inventory_shortage_risk_skus: 2,
          open_disruption_signals: 1,
          prioritized_mitigations: ["Qualify backup supplier"],
          supplier_assessments: [
            {
              id: "risk-1",
              organization_id: "org-1",
              scope: "supplier",
              supplier_id: "sup-1",
              supplier_name: "Apex Metals",
              overall_risk_score: 68.5,
              risk_tier: "high",
              dimensions: [],
              mitigations: ["Qualify backup lane"],
              vulnerability_summary: "Elevated port delay risk",
              created_at: "2026-12-01T12:00:00Z",
            },
          ],
        });
      }
      if (path.startsWith("/intelligence/delay-prediction")) {
        return Promise.resolve([
          {
            id: "del-1",
            organization_id: "org-1",
            shipment_id: "ship-1",
            carrier_name: "Pacific Freight",
            origin_name: "Shanghai",
            destination_name: "LA Hub",
            delay_probability: 0.76,
            predicted_delay_hours: 18.5,
            risk_tier: "high",
            confidence_score: 0.88,
            estimated_delivery_at: "2026-12-10T10:00:00Z",
            model_accuracy: 0.86,
            model_f1: 0.84,
            model_roc_auc: 0.91,
            uses_synthetic_training: true,
            contributing_factors: [
              { feature: "exception_count", impact_weight: 0.42, explanation: "2 active customs holds" },
            ],
            metadata: {},
            created_at: "2026-12-01T12:00:00Z",
          },
        ]);
      }
      return Promise.resolve({ items: [] });
    }),
  };
});

describe("AI Demand Forecasting and Risk Intelligence Pages", () => {
  it("renders DemandForecastingPage metrics and Inventory Optimization tab", async () => {
    render(
      <MemoryRouter>
        <DemandForecastingPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("AI Demand Forecasting & Optimization")).toBeInTheDocument();
      expect(screen.getAllByText("6.8%").length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText(/Synthetic Augmented/)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText("Inventory Optimization (EOQ/ROP)"));
    expect(screen.getByText(/SKU-MOT-9/)).toBeInTheDocument();
  });

  it("renders RiskIntelligencePage supplier risk and delay predictions", async () => {
    render(
      <MemoryRouter>
        <RiskIntelligencePage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Supply Chain Risk & Delay Intelligence")).toBeInTheDocument();
      expect(screen.getByText("Apex Metals")).toBeInTheDocument();
      expect(screen.getByText(/Pacific Freight/)).toBeInTheDocument();
      expect(screen.getByText(/2 active customs holds/)).toBeInTheDocument();
    });
  });
});
