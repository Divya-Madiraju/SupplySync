import { expect, test } from "@playwright/test";

test.describe("SupplySync Logistics UI Workflows", () => {
  test("login screen and authenticated navigation through logistics modules", async ({ page }) => {
    await page.route("**/api/v1/auth/me", async (route) => {
      await route.fulfill({ status: 401, contentType: "application/json", body: JSON.stringify({ detail: "Not authenticated" }) });
    });

    await page.goto("/");
    await expect(page.getByRole("heading", { name: "SupplySync Enterprise" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Sign In" }).first()).toBeVisible();
  });

  test("renders Shipments and Freight pages with mocked backend responses", async ({ page }) => {
    await page.addInitScript(() => {
      window.localStorage.setItem("supplysync_access_token", "e2e-token");
    });

    await page.route("**/api/v1/auth/me", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          user: { id: "u-1", email: "ops@acme.com", full_name: "Ops Lead" },
          organization: { id: "org-1", name: "Acme Supply", slug: "acme", base_currency: "USD" },
          permissions: ["shipments:read", "shipments:write", "fleet:read", "deliveries:read", "freight:read"],
        }),
      });
    });

    await page.route("**/api/v1/shipments**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          items: [
            {
              id: "shp-e2e-1",
              organization_id: "org-1",
              shipment_number: "SHP-E2E-8801",
              origin_name: "Newark Port",
              origin_country: "United States",
              destination_name: "Chicago Hub",
              destination_country: "United States",
              carrier_name: "Atlas Freight",
              priority: "high",
              status: "in_transit",
              total_weight_kg: "650.000",
              total_volume_cbm: "5.2000",
              items: [],
              documents: [],
              created_at: "2026-12-17T00:00:00Z",
            },
          ],
          meta: { page: 1, page_size: 15, total_items: 1, total_pages: 1 },
        }),
      });
    });

    await page.route("**/api/v1/freight/rates**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ items: [], meta: { page: 1, page_size: 25, total_items: 0, total_pages: 1 } }),
      });
    });
    await page.route("**/api/v1/freight/invoices**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          items: [
            {
              id: "inv-e2e-1",
              invoice_number: "FRT-E2E-900",
              invoice_date: "2026-12-17",
              due_date: "2027-01-16",
              estimated_amount: "1200.00",
              billed_amount: "1200.00",
              variance_amount: "0.00",
              currency: "USD",
              audit_status: "approved",
            },
          ],
          meta: { page: 1, page_size: 15, total_items: 1, total_pages: 1 },
        }),
      });
    });
    await page.route("**/api/v1/freight/audit-report**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          total_invoices: 1,
          approved_count: 1,
          disputed_count: 0,
          paid_count: 0,
          total_estimated_amount: "1200.00",
          total_billed_amount: "1200.00",
          total_variance_amount: "0.00",
          total_expenses_amount: "0.00",
        }),
      });
    });

    await page.goto("/shipments");
    await expect(page.getByText("SHP-E2E-8801")).toBeVisible();

    await page.getByRole("link", { name: "Freight & Audit" }).click();
    await expect(page.getByText("FRT-E2E-900")).toBeVisible();
  });
});
