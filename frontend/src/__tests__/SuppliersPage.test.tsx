import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { SuppliersPage } from "../pages/SuppliersPage";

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
    apiRequest: vi.fn().mockResolvedValue({
      items: [
        {
          id: "sup-1",
          organization_id: "org-1",
          code: "SUP-001",
          name: "Apex Precision Components",
          category: "Electronics",
          tier: "strategic",
          country: "Germany",
          payment_terms: "NET_45",
          currency: "EUR",
          onboarding_status: "approved",
          verification_status: "verified",
          risk_level: "low",
          compliance_status: "compliant",
          overall_rating: "95.10",
          is_active: true,
          created_at: "2026-12-17T00:00:00Z",
        },
      ],
      meta: { page: 1, page_size: 15, total_items: 1, total_pages: 1 },
    }),
  };
});

describe("SuppliersPage", () => {
  it("renders registered suppliers and composite score", async () => {
    render(<SuppliersPage />);
    await waitFor(() => {
      expect(screen.getByText("SUP-001")).toBeInTheDocument();
      expect(screen.getByText("Apex Precision Components")).toBeInTheDocument();
      expect(screen.getByText("95.1")).toBeInTheDocument();
    });
  });
});
