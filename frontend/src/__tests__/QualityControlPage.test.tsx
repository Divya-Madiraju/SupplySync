import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { InspectionDetailsPage } from "../pages/InspectionDetailsPage";
import { QualityControlPage } from "../pages/QualityControlPage";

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
      if (path.startsWith("/quality/audit-report")) {
        return Promise.resolve({
          total_inspections: 4,
          accepted_inspections: 3,
          partially_accepted_inspections: 1,
          rejected_inspections: 0,
          overall_acceptance_rate_pct: "75.00",
          total_defects: 1,
          open_defects: 1,
          critical_defects: 0,
          defects_by_category: { functional: 1 },
        });
      }
      if (path.startsWith("/quality/capa")) {
        return Promise.resolve([
          {
            id: "capa-1",
            capa_number: "CAPA-2026-01",
            title: "Tighten torque calibration",
            priority: "high",
            action_plan: "Re-calibrate assembly line",
            status: "open",
          },
        ]);
      }
      if (path === "/quality/inspections/insp-1") {
        return Promise.resolve({
          id: "insp-1",
          inspection_number: "QC-2026-101",
          inspection_type: "incoming_goods",
          lot_number: "LOT-99",
          inspected_quantity: 50,
          accepted_quantity: 48,
          rejected_quantity: 2,
          quality_score: "96.00",
          disposition: "partially_accepted",
          inspected_at: "2026-12-17T00:00:00Z",
          checklist_items: [{ id: "chk-1", inspection_id: "insp-1", criterion_name: "Seal Check", passed: true }],
          defects: [],
        });
      }
      if (path.startsWith("/quality/inspections")) {
        return Promise.resolve({
          items: [
            {
              id: "insp-1",
              inspection_number: "QC-2026-101",
              inspection_type: "incoming_goods",
              lot_number: "LOT-99",
              inspected_quantity: 50,
              accepted_quantity: 48,
              rejected_quantity: 2,
              quality_score: "96.00",
              disposition: "partially_accepted",
              inspected_at: "2026-12-17T00:00:00Z",
              checklist_items: [],
              defects: [],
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

describe("Quality Control and Inspection Details Pages", () => {
  it("renders QualityControlPage with inspections and CAPA queue", async () => {
    render(
      <MemoryRouter>
        <QualityControlPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("QC-2026-101")).toBeInTheDocument();
      expect(screen.getByText("CAPA-2026-01")).toBeInTheDocument();
    });
  });

  it("renders InspectionDetailsPage with quality score and checklist", async () => {
    render(
      <MemoryRouter initialEntries={["/quality/insp-1"]}>
        <Routes>
          <Route path="/quality/:inspectionId" element={<InspectionDetailsPage />} />
        </Routes>
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("Inspection QC-2026-101")).toBeInTheDocument();
      expect(screen.getByText("Seal Check")).toBeInTheDocument();
    });
  });
});
