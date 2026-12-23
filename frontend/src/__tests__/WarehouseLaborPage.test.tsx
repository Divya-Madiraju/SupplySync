import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { WarehouseLaborPage } from "../pages/WarehouseLaborPage";

vi.mock("../contexts/AuthContext", () => ({
  useAuth: () => ({
    organization: { id: "org-1", name: "Acme", slug: "acme", base_currency: "USD" },
    hasPermission: () => true,
  }),
}));

const mockApiRequest = vi.fn((path: string) => {
  if (path.startsWith("/warehouses")) {
    return Promise.resolve({
      items: [{ id: "wh-1", organization_id: "org-1", code: "WH-1", name: "North FC", region: "NA", country: "US", total_capacity_units: 1000, occupied_units: 400, supports_cold_chain: false, is_active: true, utilization_pct: 40, created_at: "2026-12-23T00:00:00Z" }],
      meta: { page: 1, page_size: 25, total_items: 1, total_pages: 1 },
    });
  }
  if (path.startsWith("/warehouse-labor/workers")) {
    return Promise.resolve([{ id: "w-1", organization_id: "org-1", warehouse_id: "wh-1", user_id: null, worker_code: "W-101", full_name: "Jordan Patel", role_specialty: "picker", hourly_capacity_units: 60, is_active: true, created_at: "2026-12-23T00:00:00Z" }]);
  }
  if (path.startsWith("/warehouse-labor/shifts")) {
    return Promise.resolve([{ id: "s-1", organization_id: "org-1", warehouse_id: "wh-1", shift_name: "Morning Wave", shift_date: "2026-12-23", start_hour: 6, end_hour: 14, planned_headcount: 4, sla_target_minutes: 40, status: "active", created_at: "2026-12-23T00:00:00Z" }]);
  }
  if (path.startsWith("/warehouse-labor/assignments")) {
    return Promise.resolve([{ id: "a-1", organization_id: "org-1", warehouse_id: "wh-1", shift_id: "s-1", worker_id: "w-1", warehouse_task_id: null, task_type: "picking", status: "assigned", started_at: null, completed_at: null, notes: null, created_at: "2026-12-23T00:00:00Z" }]);
  }
  if (path.startsWith("/warehouse-labor/analytics")) {
    return Promise.resolve({
      total_active_workers: 1,
      total_shifts: 1,
      tasks_completed: 2,
      avg_completion_minutes: 28,
      pick_accuracy_pct: 99.0,
      pack_accuracy_pct: 100.0,
      shift_utilization_pct: 25.0,
      sla_compliance_pct: 100.0,
      methodology_note: "Staffing capacity planning indicators only.",
      workers: [{ worker_id: "w-1", worker_code: "W-101", full_name: "Jordan Patel", role_specialty: "picker", tasks_completed: 2, total_units_processed: 120, avg_completion_minutes: 28, accuracy_pct: 99.0, sla_compliance_pct: 100.0, units_per_hour_indicator: 128.5 }],
    });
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

describe("WarehouseLaborPage", () => {
  it("renders shift calendar, worker throughput, and complete task action", async () => {
    render(
      <MemoryRouter>
        <WarehouseLaborPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Morning Wave")).toBeInTheDocument();
    });
    expect(screen.getAllByText(/Jordan Patel \(W-101\)/).length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: /Complete Task/i })).toBeInTheDocument();
  });
});
