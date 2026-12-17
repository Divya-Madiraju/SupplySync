import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { ColdChainPage } from "../pages/ColdChainPage";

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
      if (path.startsWith("/coldchain/compliance-report")) {
        return Promise.resolve({
          total_profiles: 1,
          total_readings: 2,
          simulated_readings_count: 2,
          excursion_count: 1,
          open_alerts_count: 1,
          compliance_rate_percent: "50.00",
          telemetry_disclosure: "Simulated IoT sensor readings are flagged (is_simulated=true) where physical telemetry hardware is absent.",
        });
      }
      if (path.startsWith("/coldchain/profiles")) {
        return Promise.resolve([
          { id: "cp-1", product_id: "p-1", min_temp_c: "2.00", max_temp_c: "8.00", monitoring_interval_minutes: 15, is_active: true },
        ]);
      }
      if (path.startsWith("/coldchain/readings")) {
        return Promise.resolve([
          { id: "rd-1", sensor_id: "SIM-SENS-101", temperature_c: "12.50", is_simulated: true, is_excursion: true, recorded_at: "2026-12-01T10:00:00Z" },
        ]);
      }
      if (path.startsWith("/coldchain/alerts")) {
        return Promise.resolve([
          { id: "al-1", reading_id: "rd-1", severity: "critical", deviation_c: "4.50", status: "open", notes: "Temperature 12.50C outside [2.00C, 8.00C]", created_at: "2026-12-01T10:00:00Z" },
        ]);
      }
      if (path.startsWith("/products")) {
        return Promise.resolve({ items: [], meta: { page: 1, page_size: 50, total_items: 0, total_pages: 1 } });
      }
      return Promise.resolve({});
    }),
  };
});

describe("Cold Chain Page", () => {
  it("renders simulated telemetry disclosure and excursion alerts", async () => {
    render(
      <MemoryRouter>
        <ColdChainPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("SIM-SENS-101")).toBeInTheDocument();
      expect(screen.getByText("Acknowledge")).toBeInTheDocument();
      expect(screen.getByText("50.00%")).toBeInTheDocument();
    });
  });
});
