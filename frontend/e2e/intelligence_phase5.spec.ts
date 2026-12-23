import { expect, test } from "@playwright/test";

test.describe("SupplySync Phase 5 BI & AI/ML Intelligence UI Workflows", () => {
  test("navigates across Business Intelligence, Demand Forecasting, Risk Intelligence, Anomaly Detection, and Sustainability", async ({
    page,
  }) => {
    await page.addInitScript(() => {
      window.localStorage.setItem("supplysync_access_token", "e2e-p5-token");
    });

    await page.route("**/api/v1/auth/me", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          user: { id: "u-1", email: "cdo@acme.com", full_name: "Chief Data Officer" },
          organization: { id: "org-1", name: "Acme Enterprise", slug: "acme", base_currency: "USD" },
          permissions: ["analytics:read", "analytics:write"],
        }),
      });
    });

    await page.route("**/api/v1/analytics/overview**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          total_suppliers: 10,
          active_suppliers: 9,
          total_purchase_orders: 25,
          pending_purchase_orders: 4,
          total_shipments: 30,
          in_transit_shipments: 6,
          delayed_shipments: 2,
          on_time_delivery_pct: 93.33,
          avg_delivery_hours: 29.4,
          warehouse_utilization_pct: 58.0,
          inventory_turnover_ratio: 0.45,
          procurement_expenditure: "125000.00",
          logistics_expenditure: "14500.00",
          risk_indicators: {
            delayed_shipments: 2,
            open_capa_requests: 1,
            open_compliance_violations: 0,
            open_cold_chain_excursions: 0,
            active_product_recalls: 0,
            low_stock_skus: 2,
          },
          shipment_status_breakdown: { delivered: 24, in_transit: 4, delayed: 2 },
        }),
      });
    });

    await page.route("**/api/v1/analytics/suppliers**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          total_suppliers: 1,
          avg_on_time_pct: 93.3,
          avg_defect_rate_pct: 1.2,
          top_performers: ["Nordic Metals"],
          delay_risk_suppliers: [],
          suppliers: [],
        }),
      });
    });

    await page.route("**/api/v1/analytics/procurement**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          total_po_count: 25,
          total_spend: "125000.00",
          avg_po_value: "5000.00",
          po_approval_avg_hours: 4.5,
          hhi_concentration_index: 1850.0,
          invoice_variance_total: "200.00",
          cost_savings_opportunity: "3750.00",
          monthly_spend_trend: [],
          top_supplier_shares: [],
          budget_utilization: [],
        }),
      });
    });

    await page.route("**/api/v1/analytics/inventory**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          total_inventory_valuation: "84000.00",
          total_units_on_hand: "2200",
          total_units_reserved: "150",
          total_sku_positions: 18,
          low_stock_count: 2,
          overstock_count: 1,
          expiring_within_30d_count: 0,
          overall_turnover_ratio: 0.45,
          avg_warehouse_utilization_pct: 58.0,
          stock_health_breakdown: { healthy: 15, low_stock: 2, overstock: 1, out_of_stock: 0 },
          warehouses: [],
          expiring_lots: [],
        }),
      });
    });

    await page.route("**/api/v1/analytics/snapshots**", async (route) => {
      await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
    });

    await page.route("**/api/v1/analytics/dashboards**", async (route) => {
      await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
    });

    await page.route("**/api/v1/intelligence/demand-forecast**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([
          {
            id: "fc-e2e-1",
            organization_id: "org-1",
            product_id: null,
            warehouse_id: null,
            region: null,
            granularity: "weekly",
            horizon_periods: 6,
            algorithm: "gradient_boosting_regressor",
            uses_synthetic_baseline: true,
            baseline_disclosure: "Synthetic seasonal augmentation applied.",
            training_sample_count: 36,
            mae: 3.1,
            rmse: 4.4,
            mape_pct: 5.2,
            trend_direction: "increasing",
            seasonality_strength: 0.24,
            forecast_points: [],
            feature_importance: {},
            metadata: {},
            created_at: "2026-12-01T12:00:00Z",
          },
        ]),
      });
    });

    await page.route("**/api/v1/intelligence/inventory-optimization**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          service_level_target: 0.95,
          holding_cost_rate: 0.22,
          fixed_order_cost: 75,
          total_items_analyzed: 0,
          reorder_now_count: 0,
          overstock_items_count: 0,
          total_annual_carrying_cost: 0,
          estimated_holding_savings: 0,
          items: [],
          rebalance_suggestions: [],
        }),
      });
    });

    await page.route("**/api/v1/intelligence/procurement**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          total_reorder_recommendations: 0,
          total_estimated_procurement_spend: 0,
          projected_savings_amount: 0,
          purchase_recommendations: [],
          supplier_rankings: [],
          cost_anomalies: [],
        }),
      });
    });

    await page.route("**/api/v1/intelligence/supply-chain-risk**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          overall_network_risk_score: 41.2,
          network_risk_tier: "medium",
          high_risk_supplier_count: 0,
          single_source_dependency_alerts: [],
          warehouse_capacity_bottlenecks: [],
          inventory_shortage_risk_skus: 1,
          open_disruption_signals: 0,
          prioritized_mitigations: [],
          supplier_assessments: [],
        }),
      });
    });

    await page.route("**/api/v1/intelligence/delay-prediction**", async (route) => {
      await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
    });

    await page.route("**/api/v1/intelligence/anomalies**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([
          {
            id: "an-e2e-1",
            organization_id: "org-1",
            domain: "invoice",
            entity_type: "purchase_invoice",
            entity_id: "inv-1",
            anomaly_type: "invoice_variance",
            severity: "critical",
            anomaly_score: 0.94,
            detection_method: "z_score",
            explanation: "Invoice INV-909 exceeds PO total by 42.0%.",
            evidence: {},
            status: "open",
            investigation_notes: null,
            detected_at: "2026-12-01T12:00:00Z",
            resolved_at: null,
          },
        ]),
      });
    });

    await page.route("**/api/v1/intelligence/sustainability**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([
          {
            id: "sus-e2e-1",
            organization_id: "org-1",
            report_name: "Annual ESG Footprint",
            transport_co2e_kg: 1850.0,
            warehouse_co2e_kg: 620.0,
            total_co2e_kg: 2470.0,
            avg_fuel_efficiency_km_per_l: 3.5,
            emission_factors_used: {},
            methodology_disclosure: "Calculated using DEFRA/EPA conversion factors.",
            route_comparisons: [],
            warehouse_emissions: [],
            supplier_scores: [],
            created_at: "2026-12-01T12:00:00Z",
          },
        ]),
      });
    });

    await page.route("**/api/v1/warehouses**", async (route) => {
      await route.fulfill({ status: 200, contentType: "application/json", body: '{"items":[]}' });
    });
    await page.route("**/api/v1/suppliers**", async (route) => {
      await route.fulfill({ status: 200, contentType: "application/json", body: '{"items":[]}' });
    });
    await page.route("**/api/v1/products**", async (route) => {
      await route.fulfill({ status: 200, contentType: "application/json", body: '{"items":[]}' });
    });
    await page.route("**/api/v1/shipments**", async (route) => {
      await route.fulfill({ status: 200, contentType: "application/json", body: '{"items":[]}' });
    });

    await page.goto("/bi");
    await expect(page.getByText("Enterprise Business Intelligence")).toBeVisible();
    await expect(page.getByText("93.33%")).toBeVisible();

    await page.goto("/ai-forecasting");
    await expect(page.getByText("AI Demand Forecasting & Optimization")).toBeVisible();
    await expect(page.getByText("5.2%").first()).toBeVisible();

    await page.goto("/risk-intelligence");
    await expect(page.getByText("Supply Chain Risk & Delay Intelligence")).toBeVisible();
    await expect(page.getByText("41.2")).toBeVisible();

    await page.goto("/anomaly-detection");
    await expect(page.getByText("Anomaly & Fraud Detection Center")).toBeVisible();
    await expect(page.getByText(/INV-909 exceeds PO total/)).toBeVisible();

    await page.goto("/sustainability");
    await expect(page.getByText("Carbon Footprint & Sustainability Intelligence")).toBeVisible();
    await expect(page.getByText(/DEFRA\/EPA conversion factors/)).toBeVisible();
  });
});
