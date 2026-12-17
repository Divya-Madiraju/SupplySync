import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { ContractDetailsPage } from "../pages/ContractDetailsPage";
import { ContractsPage } from "../pages/ContractsPage";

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
      if (path.startsWith("/contracts/expiring")) {
        return Promise.resolve([
          {
            contract_id: "con-1",
            contract_number: "MSA-2026-01",
            title: "Precision Supply MSA",
            supplier_id: "sup-1",
            end_date: "2026-12-30",
            days_remaining: 13,
            auto_renew: true,
            status: "active",
          },
        ]);
      }
      if (path === "/contracts/con-1/performance") {
        return Promise.resolve({
          contract_id: "con-1",
          contract_number: "MSA-2026-01",
          total_slas: 1,
          total_measurements: 2,
          breach_count: 0,
          compliance_rate_pct: 100,
          risk_level: "low",
        });
      }
      if (path === "/contracts/con-1") {
        return Promise.resolve({
          id: "con-1",
          organization_id: "org-1",
          supplier_id: "sup-1",
          contract_number: "MSA-2026-01",
          title: "Precision Supply MSA",
          category: "master_supply",
          version_number: 2,
          start_date: "2026-01-01",
          end_date: "2026-12-30",
          contract_value: "250000.00",
          currency: "USD",
          sla_on_time_target_pct: "96.00",
          status: "active",
          approval_status: "approved",
          renewal_notice_days: 30,
          auto_renew: true,
          risk_level: "low",
          created_at: "2026-01-01T00:00:00Z",
          versions: [{ id: "v1", contract_id: "con-1", version_number: 1, change_summary: "Initial", created_at: "2026-01-01T00:00:00Z" }],
          documents: [],
          audit_events: [],
          slas: [{ id: "s1", contract_id: "con-1", metric_name: "OTD", metric_type: "on_time_delivery", target_value: "96.00", comparator: "gte", unit: "pct" }],
          sla_metrics: [],
        });
      }
      if (path.startsWith("/contracts")) {
        return Promise.resolve({
          items: [
            {
              id: "con-1",
              organization_id: "org-1",
              supplier_id: "sup-1",
              contract_number: "MSA-2026-01",
              title: "Precision Supply MSA",
              category: "master_supply",
              version_number: 2,
              start_date: "2026-01-01",
              end_date: "2026-12-30",
              contract_value: "250000.00",
              currency: "USD",
              sla_on_time_target_pct: "96.00",
              status: "active",
              approval_status: "approved",
              renewal_notice_days: 30,
              auto_renew: true,
              risk_level: "low",
              created_at: "2026-01-01T00:00:00Z",
            },
          ],
          meta: { page: 1, page_size: 15, total_items: 1, total_pages: 1 },
        });
      }
      if (path.startsWith("/suppliers")) {
        return Promise.resolve({ items: [], meta: { page: 1, page_size: 50, total_items: 0, total_pages: 1 } });
      }
      return Promise.resolve([]);
    }),
  };
});

describe("Contracts Lifecycle Pages", () => {
  it("renders ContractsPage with contracts list and expiring queue", async () => {
    render(
      <MemoryRouter>
        <ContractsPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText(/MSA-2026-01 \(v2\)/)).toBeInTheDocument();
      expect(screen.getByText(/Upcoming Contract Expiry/)).toBeInTheDocument();
    });
  });

  it("renders ContractDetailsPage with SLA compliance KPI and version history", async () => {
    render(
      <MemoryRouter initialEntries={["/contracts/con-1"]}>
        <Routes>
          <Route path="/contracts/:contractId" element={<ContractDetailsPage />} />
        </Routes>
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText(/100\.0%/)).toBeInTheDocument();
      expect(screen.getByText("OTD")).toBeInTheDocument();
    });
  });
});
