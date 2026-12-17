import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { SupplyChainFinancePage } from "../pages/SupplyChainFinancePage";
import { VendorPaymentsPage } from "../pages/VendorPaymentsPage";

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
      if (path.startsWith("/finance/report")) {
        return Promise.resolve({
          total_budget_allocated: "250000.00",
          total_budget_committed: "50000.00",
          total_budget_spent: "25000.00",
          procurement_spend_total: "80000.00",
          transportation_expense_total: "12000.00",
          freight_billed_total: "9500.00",
          outstanding_payables_total: "14500.00",
          paid_vendor_total: "45000.00",
          net_invoice_variance: "200.00",
          budgets: [
            {
              id: "b-1",
              fiscal_year: 2026,
              department: "Global Logistics",
              currency: "USD",
              allocated_amount: "250000.00",
              committed_amount: "50000.00",
              spent_amount: "25000.00",
              remaining_amount: "175000.00",
              utilization_percent: "30.00",
            },
          ],
        });
      }
      if (path.startsWith("/finance/reconciliations")) {
        return Promise.resolve([
          {
            id: "rec-1",
            reconciliation_type: "purchase_3way",
            expected_amount: "800.00",
            invoiced_amount: "1000.00",
            variance_amount: "200.00",
            match_status: "variance_detected",
            reconciled_at: "2026-12-05T10:00:00Z",
          },
        ]);
      }
      if (path.startsWith("/finance/payables")) {
        return Promise.resolve({
          outstanding_purchase_invoices: 1,
          outstanding_purchase_amount: "12000.00",
          outstanding_freight_invoices: 1,
          outstanding_freight_amount: "2500.00",
          pending_payments_count: 1,
          pending_payments_amount: "5000.00",
          paid_payments_total: "45000.00",
          total_outstanding_payables: "14500.00",
        });
      }
      if (path.startsWith("/finance/payments")) {
        return Promise.resolve({
          items: [
            {
              id: "pay-1",
              payment_number: "PAY-77210",
              amount: "5000.00",
              currency: "USD",
              payment_method: "wire",
              scheduled_date: "2026-12-20",
              status: "approved",
            },
          ],
          meta: { page: 1, page_size: 15, total_items: 1, total_pages: 1 },
        });
      }
      if (path.startsWith("/finance/schedules")) {
        return Promise.resolve([
          {
            id: "sch-1",
            schedule_name: "Carrier Retainer",
            total_amount: "12000.00",
            installment_count: 4,
            frequency: "monthly",
            next_due_date: "2027-01-01",
            currency: "USD",
            status: "active",
          },
        ]);
      }
      return Promise.resolve({});
    }),
  };
});

describe("Supply Chain Finance Pages", () => {
  it("renders SupplyChainFinancePage with budgets and variance", async () => {
    render(
      <MemoryRouter>
        <SupplyChainFinancePage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("Global Logistics")).toBeInTheDocument();
      expect(screen.getByText("$250000.00")).toBeInTheDocument();
    });
  });

  it("renders VendorPaymentsPage with payment queue and execute action", async () => {
    render(
      <MemoryRouter>
        <VendorPaymentsPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("PAY-77210")).toBeInTheDocument();
      expect(screen.getByText("Execute Payment")).toBeInTheDocument();
      expect(screen.getByText("Carrier Retainer")).toBeInTheDocument();
    });
  });
});
