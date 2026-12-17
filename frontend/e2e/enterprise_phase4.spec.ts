import { expect, test } from "@playwright/test";

test.describe("SupplySync Phase 4 Enterprise Modules UI Workflows", () => {
  test("navigates across Contracts, Finance, Cold Chain, Traceability, and Distribution Network", async ({ page }) => {
    await page.addInitScript(() => {
      window.localStorage.setItem("supplysync_access_token", "e2e-p4-token");
    });

    await page.route("**/api/v1/auth/me", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          user: { id: "u-1", email: "vp@acme.com", full_name: "VP Supply Chain" },
          organization: { id: "org-1", name: "Acme Enterprise", slug: "acme", base_currency: "USD" },
          permissions: [
            "contracts:read",
            "quality:read",
            "compliance:read",
            "returns:read",
            "trade:read",
            "finance:read",
            "traceability:read",
            "coldchain:read",
            "network:read",
          ],
        }),
      });
    });

    await page.route("**/api/v1/contracts**", async (route) => {
      const url = route.request().url();
      const body = url.includes("/expiring")
        ? []
        : {
            items: [
              {
                id: "c-1",
                organization_id: "org-1",
                contract_number: "CTR-E2E-01",
                supplier_id: "s-1",
                title: "Global MSA",
                category: "master_supply",
                version_number: 1,
                start_date: "2026-01-01",
                end_date: "2027-01-01",
                contract_value: "250000.00",
                currency: "USD",
                sla_on_time_target_pct: "96.00",
                status: "active",
                auto_renew: true,
                renewal_notice_days: 30,
                approval_status: "approved",
                risk_level: "low",
              },
            ],
            meta: { page: 1, page_size: 15, total_items: 1, total_pages: 1 },
          };
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) });
    });

    await page.route("**/api/v1/finance/**", async (route) => {
      const url = route.request().url();
      const body = url.includes("/report")
        ? { total_budget_allocated: "500000.00", total_budget_committed: "100000.00", total_budget_spent: "50000.00", procurement_spend_total: "200000.00", transportation_expense_total: "15000.00", freight_billed_total: "12000.00", outstanding_payables_total: "8500.00", paid_vendor_total: "90000.00", net_invoice_variance: "0.00", budgets: [] }
        : [];
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) });
    });

    await page.route("**/api/v1/coldchain/**", async (route) => {
      const url = route.request().url();
      const body = url.includes("/compliance-report")
        ? { total_profiles: 1, total_readings: 5, simulated_readings_count: 5, excursion_count: 0, open_alerts_count: 0, compliance_rate_percent: "100.00", telemetry_disclosure: "Simulated IoT sensor readings are flagged (is_simulated=true) where physical telemetry hardware is absent." }
        : [];
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) });
    });

    await page.route("**/api/v1/network/**", async (route) => {
      const url = route.request().url();
      const body = url.includes("/analytics")
        ? { total_zones: 2, total_centers: 3, active_centers: 3, avg_capacity_utilization_percent: "62.50", total_transfers: 1, dispatched_transfers: 1, total_estimated_transfer_cost: "450.00" }
        : [];
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) });
    });

    await page.goto("/contracts");
    await expect(page.getByText(/CTR-E2E-01/)).toBeVisible();

    await page.goto("/finance");
    await expect(page.getByText("$500000.00")).toBeVisible();

    await page.goto("/cold-chain");
    await expect(page.getByText("100.00%")).toBeVisible();

    await page.goto("/network");
    await expect(page.getByText("62.50%")).toBeVisible();
  });
});
