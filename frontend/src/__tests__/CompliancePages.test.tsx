import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { CompliancePage } from "../pages/CompliancePage";
import { SupplierAuditPage } from "../pages/SupplierAuditPage";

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
      if (path.startsWith("/compliance/dashboard")) {
        return Promise.resolve({
          total_profiles: 2,
          compliant_profiles: 1,
          non_compliant_profiles: 1,
          pending_profiles: 0,
          active_rules: 1,
          expiring_certifications_60d: 1,
          total_audits: 1,
          open_violations: 1,
          critical_violations: 1,
        });
      }
      if (path.startsWith("/compliance/profiles")) {
        return Promise.resolve({
          items: [
            {
              id: "prof-1",
              supplier_id: "sup-1",
              compliance_status: "compliant",
              risk_classification: "low",
              approval_status: "approved",
              checklist_score: "100.00",
            },
          ],
          meta: { page: 1, page_size: 15, total_items: 1, total_pages: 1 },
        });
      }
      if (path.startsWith("/compliance/rules")) {
        return Promise.resolve([
          {
            id: "r-1",
            rule_code: "EU-REACH-01",
            title: "REACH Hazardous Substance Declaration",
            jurisdiction: "EU-REACH",
            category: "environmental",
            severity: "high",
            is_active: true,
          },
        ]);
      }
      if (path.startsWith("/compliance/certifications/expiring")) {
        return Promise.resolve([]);
      }
      if (path.startsWith("/compliance/audits")) {
        return Promise.resolve([
          {
            id: "aud-1",
            audit_number: "AUD-2026-88",
            supplier_id: "sup-1",
            audit_type: "on_site",
            scheduled_date: "2026-12-20",
            lead_auditor: "E. Vance",
            status: "scheduled",
          },
        ]);
      }
      if (path.startsWith("/compliance/violations")) {
        return Promise.resolve([
          {
            id: "v-1",
            supplier_id: "sup-1",
            severity: "critical",
            description: "Expired hazmat storage permit",
            status: "open",
          },
        ]);
      }
      if (path.startsWith("/suppliers")) {
        return Promise.resolve({ items: [], meta: { page: 1, page_size: 50, total_items: 0, total_pages: 1 } });
      }
      return Promise.resolve([]);
    }),
  };
});

describe("Compliance and Supplier Audit Pages", () => {
  it("renders CompliancePage with configurable rules and profiles", async () => {
    render(
      <MemoryRouter>
        <CompliancePage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("EU-REACH-01")).toBeInTheDocument();
      expect(screen.getByText(/REACH Hazardous Substance Declaration/)).toBeInTheDocument();
    });
  });

  it("renders SupplierAuditPage with audit schedule and violations", async () => {
    render(
      <MemoryRouter>
        <SupplierAuditPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("AUD-2026-88")).toBeInTheDocument();
      expect(screen.getByText(/Expired hazmat storage permit/)).toBeInTheDocument();
    });
  });
});
