import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AuditExplorerPage } from "../pages/AuditExplorerPage";

vi.mock("../contexts/AuthContext", () => ({
  useAuth: () => ({
    organization: { id: "org-1", name: "Acme", slug: "acme", base_currency: "USD" },
    hasPermission: () => true,
  }),
}));

const mockApiRequest = vi.fn((path: string) => {
  if (path.startsWith("/organizations/audit-logs/analytics")) {
    return Promise.resolve({
      total_events: 14,
      events_last_24h: 4,
      events_last_7d: 10,
      events_last_30d: 14,
      retention: {
        organization_id: "org-1",
        retention_policy_days: 2555,
        immutability_mode: "append_only_enforced_by_api",
        oldest_event_at: "2026-12-01T00:00:00Z",
        newest_event_at: "2026-12-23T00:00:00Z",
        total_events: 14,
        events_within_retention: 14,
      },
      actions_breakdown: [{ key: "supplier.created", count: 5 }],
      entity_types_breakdown: [{ key: "supplier", count: 5 }],
      top_actors: [{ actor_user_id: "user-1", event_count: 14 }],
    });
  }
  if (path === "/organizations/audit-logs/aud-1") {
    return Promise.resolve({
      id: "aud-1",
      organization_id: "org-1",
      actor_user_id: "user-1",
      action: "supplier.created",
      entity_type: "supplier",
      entity_id: "sup-1",
      details: { code: "SUP-99", name: "Apex Logistics" },
      ip_address: "10.0.0.5",
      created_at: "2026-12-23T08:00:00Z",
    });
  }
  if (path.startsWith("/organizations/audit-logs")) {
    return Promise.resolve({
      items: [
        {
          id: "aud-1",
          organization_id: "org-1",
          actor_user_id: "user-1",
          action: "supplier.created",
          entity_type: "supplier",
          entity_id: "sup-1",
          details: { code: "SUP-99" },
          ip_address: "10.0.0.5",
          created_at: "2026-12-23T08:00:00Z",
        },
      ],
      meta: { page: 1, page_size: 20, total_items: 1, total_pages: 1 },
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

describe("AuditExplorerPage", () => {
  it("renders retention KPIs, filtered audit rows, and event detail inspector", async () => {
    render(
      <MemoryRouter>
        <AuditExplorerPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Enterprise Audit Explorer")).toBeInTheDocument();
      expect(screen.getByText("sup-1")).toBeInTheDocument();
    });

    expect(screen.getByText(/2555 days/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Export CSV/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Inspect/i }));
    await waitFor(() => {
      expect(screen.getByText(/Apex Logistics/)).toBeInTheDocument();
    });
  });
});
