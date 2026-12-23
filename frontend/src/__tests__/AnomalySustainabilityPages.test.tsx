import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeAll, describe, expect, it, vi } from "vitest";
import { AnomalyDetectionPage } from "../pages/AnomalyDetectionPage";
import { SustainabilityPage } from "../pages/SustainabilityPage";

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
      if (path.startsWith("/intelligence/anomalies")) {
        return Promise.resolve([
          {
            id: "an-1",
            organization_id: "org-1",
            domain: "procurement",
            entity_type: "purchase_order",
            entity_id: "po-2",
            anomaly_type: "duplicate_po",
            severity: "high",
            anomaly_score: 0.92,
            detection_method: "rule_duplicate",
            explanation: "PO-DUP-2 matches PO-DUP-1 in supplier and total amount.",
            evidence: {},
            status: "open",
            investigation_notes: null,
            detected_at: "2026-12-01T12:00:00Z",
            resolved_at: null,
          },
        ]);
      }
      if (path.startsWith("/intelligence/sustainability")) {
        return Promise.resolve([
          {
            id: "sus-1",
            organization_id: "org-1",
            report_name: "Q4 Scope 1-3 Footprint",
            transport_co2e_kg: 1240.0,
            warehouse_co2e_kg: 965.0,
            total_co2e_kg: 2205.0,
            avg_fuel_efficiency_km_per_l: 3.6,
            emission_factors_used: { diesel_kg_co2e_per_liter: 2.68 },
            methodology_disclosure: "Estimated GHG emissions calculated per GHG Protocol & DEFRA/EPA factors.",
            route_comparisons: [
              {
                route_id: "rt-1",
                route_code: "RT-WEST",
                route_name: "West Corridor",
                distance_km: 400,
                estimated_co2e_kg: 328,
                is_optimized: false,
                potential_savings_kg: 39.4,
              },
            ],
            warehouse_emissions: [
              {
                warehouse_id: "wh-1",
                warehouse_code: "WH-1",
                warehouse_name: "Solar DC",
                energy_kwh: 2500,
                data_source: "imported_meter_kwh",
                estimated_co2e_kg: 965.0,
              },
            ],
            supplier_scores: [
              {
                supplier_id: "sup-1",
                supplier_name: "EcoPackaging Ltd",
                compliance_status: "verified",
                sustainability_score: 91.5,
                estimated_shipment_co2e_kg: 120.0,
                rating_tier: "A",
              },
            ],
            created_at: "2026-12-01T12:00:00Z",
          },
        ]);
      }
      return Promise.resolve({ items: [] });
    }),
  };
});

describe("Anomaly Detection and Sustainability Frontend Pages", () => {
  it("renders AnomalyDetectionPage alert queue and investigation actions", async () => {
    render(
      <MemoryRouter>
        <AnomalyDetectionPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Anomaly & Fraud Detection Center")).toBeInTheDocument();
      expect(screen.getByText(/PO-DUP-2 matches PO-DUP-1/)).toBeInTheDocument();
      expect(screen.getByText("Resolve")).toBeInTheDocument();
    });
  });

  it("renders SustainabilityPage GHG methodology disclosure and supplier scorecard", async () => {
    render(
      <MemoryRouter>
        <SustainabilityPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Carbon Footprint & Sustainability Intelligence")).toBeInTheDocument();
      expect(screen.getByText(/DEFRA\/EPA factors/)).toBeInTheDocument();
      expect(screen.getByText("EcoPackaging Ltd")).toBeInTheDocument();
      expect(screen.getByText("Tier A")).toBeInTheDocument();
    });
  });
});
