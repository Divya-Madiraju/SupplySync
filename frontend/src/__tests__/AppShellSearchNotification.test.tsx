import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AppShell } from "../components/layout/AppShell";

vi.mock("../contexts/AuthContext", () => ({
  useAuth: () => ({
    user: { id: "u-1", full_name: "Ops Lead", email: "ops@acme.test" },
    organization: { id: "org-1", name: "Acme Corp", slug: "acme", base_currency: "USD" },
    logout: vi.fn(),
    hasPermission: () => true,
  }),
}));

const mockApiRequest = vi.fn((path: string) => {
  if (path.startsWith("/notifications/unread-count")) {
    return Promise.resolve({ unread_count: 5 });
  }
  if (path.startsWith("/search")) {
    return Promise.resolve({
      query: "SO-100",
      total_results: 2,
      category_counts: { customer_orders: 1, products: 1 },
      items: [
        {
          category: "customer_orders",
          entity_type: "customer_order",
          entity_id: "ord-1",
          title: "SO-1002 — Pacific Mfg",
          subtitle: "USD 600.00",
          status: "allocated",
          route: "/orders",
        },
        {
          category: "products",
          entity_type: "product",
          entity_id: "p-1",
          title: "SKU-100 — Valve",
          subtitle: "Unit cost 50.00",
          status: "active",
          route: "/products",
        },
      ],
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

describe("AppShell Global Search & Live Notification Bell", () => {
  it("displays live unread notification badge and supports grouped keyboard global search", async () => {
    render(
      <MemoryRouter initialEntries={["/"]}>
        <Routes>
          <Route element={<AppShell />}>
            <Route path="/" element={<div>Dashboard Home</div>} />
            <Route path="/orders" element={<div>Orders Destination</div>} />
            <Route path="/products" element={<div>Products Destination</div>} />
          </Route>
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByTestId("unread-notification-badge")).toHaveTextContent("5");
    });

    const input = screen.getByLabelText("Global search");
    fireEvent.change(input, { target: { value: "SO-100" } });

    await waitFor(() => {
      expect(screen.getByText("SO-1002 — Pacific Mfg")).toBeInTheDocument();
    });
    expect(screen.getByText("customer orders")).toBeInTheDocument();
    expect(screen.getByText("products")).toBeInTheDocument();

    fireEvent.keyDown(input, { key: "Enter" });
    await waitFor(() => {
      expect(screen.getByText("Orders Destination")).toBeInTheDocument();
    });
  });
});
