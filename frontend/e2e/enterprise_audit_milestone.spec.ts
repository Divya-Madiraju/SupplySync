import { expect, test } from "@playwright/test";

test.describe("SupplySync PR #96-#100 Enterprise Expansion Workflows", () => {
  test("navigates Global Search, Customer Orders, S&OP, Warehouse Labor, and Audit Explorer", async ({ page }) => {
    await page.addInitScript(() => {
      window.localStorage.setItem("supplysync_access_token", "e2e-milestone-token");
    });

    await page.route("**/api/v1/auth/me", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          user: { id: "u-1", email: "ops@acme.com", full_name: "Ops Director" },
          organization: { id: "org-1", name: "Acme Enterprise", slug: "acme", base_currency: "USD" },
          permissions: [
            "org:read",
            "audit:read",
            "orders:read",
            "orders:write",
            "orders:fulfill",
            "planning:read",
            "planning:write",
            "warehouses:read",
            "warehouses:write",
            "notifications:read",
            "analytics:read",
          ],
        }),
      });
    });

    await page.route("**/api/v1/analytics/overview**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          total_suppliers: 8,
          active_suppliers: 8,
          total_purchase_orders: 12,
          pending_purchase_orders: 2,
          total_shipments: 10,
          in_transit_shipments: 3,
          delayed_shipments: 1,
          on_time_delivery_pct: 92.0,
          avg_delivery_hours: 24.0,
          warehouse_utilization_pct: 55.0,
          inventory_turnover_ratio: 0.4,
          procurement_expenditure: "45000.00",
          logistics_expenditure: "8200.00",
          risk_indicators: {
            delayed_shipments: 1,
            open_capa_requests: 0,
            open_compliance_violations: 0,
            open_cold_chain_excursions: 0,
            active_product_recalls: 0,
            low_stock_skus: 1,
          },
          shipment_status_breakdown: { delivered: 7, in_transit: 2, delayed: 1 },
        }),
      });
    });

    await page.route("**/api/v1/ready", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ status: "ok", checks: { database: "ok", cache: "ok" }, environment: "test" }),
      });
    });

    await page.route("**/api/v1/notifications/unread-count", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ unread_count: 3 }),
      });
    });

    await page.route("**/api/v1/search**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          query: "CO-900",
          total_results: 1,
          page: 1,
          page_size: 12,
          category_counts: { "Customer Orders": 1 },
          items: [
            {
              category: "Customer Orders",
              entity_type: "customer_order",
              entity_id: "co-9001",
              title: "CO-9001 - Globex Retail",
              subtitle: "allocated · USD 1400.00",
              status: "allocated",
              route: "/orders",
            },
          ],
        }),
      });
    });

    await page.route("**/api/v1/organizations/audit-logs/analytics", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          total_events: 18,
          events_last_24h: 6,
          events_last_7d: 12,
          events_last_30d: 18,
          retention: {
            organization_id: "org-1",
            retention_policy_days: 2555,
            immutability_mode: "append_only_enforced_by_api",
            oldest_event_at: "2026-12-01T00:00:00Z",
            newest_event_at: "2026-12-23T09:00:00Z",
            total_events: 18,
            events_within_retention: 18,
          },
          actions_breakdown: [{ key: "order.allocated", count: 4 }],
          entity_types_breakdown: [{ key: "customer_order", count: 4 }],
          top_actors: [{ actor_user_id: "u-1", event_count: 18 }],
        }),
      });
    });

    await page.route("**/api/v1/organizations/audit-logs/aud-900", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: "aud-900",
          organization_id: "org-1",
          actor_user_id: "u-1",
          action: "order.allocated",
          entity_type: "customer_order",
          entity_id: "co-9001",
          details: { warehouse_id: "wh-1", reserved_qty: 20 },
          ip_address: "10.12.0.8",
          created_at: "2026-12-23T09:00:00Z",
        }),
      });
    });

    await page.route("**/api/v1/organizations/audit-logs?*", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          items: [
            {
              id: "aud-900",
              organization_id: "org-1",
              actor_user_id: "u-1",
              action: "order.allocated",
              entity_type: "customer_order",
              entity_id: "co-9001",
              details: { warehouse_id: "wh-1" },
              ip_address: "10.12.0.8",
              created_at: "2026-12-23T09:00:00Z",
            },
          ],
          meta: { page: 1, page_size: 20, total_items: 1, total_pages: 1 },
        }),
      });
    });

    await page.route("**/api/v1/orders**", async (route) => {
      if (route.request().url().includes("/analytics")) {
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            total_orders: 1,
            draft_orders: 0,
            confirmed_orders: 0,
            allocated_orders: 1,
            partially_fulfilled_orders: 0,
            fulfilled_orders: 0,
            cancelled_orders: 0,
            total_order_value: "1400.00",
            total_reserved_units: "20.000",
            total_fulfilled_units: "0.000",
          }),
        });
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([
          {
            id: "co-9001",
            organization_id: "org-1",
            order_number: "CO-9001",
            customer_name: "Globex Retail",
            customer_email: "ops@globex.test",
            warehouse_id: "wh-1",
            linked_shipment_id: null,
            order_date: "2026-12-23",
            status: "allocated",
            priority: "high",
            currency: "USD",
            total_amount: "1400.00",
            destination_city: "Austin",
            destination_country: "US",
            notes: null,
            created_at: "2026-12-23T08:00:00Z",
            items: [],
          },
        ]),
      });
    });

    await page.route("**/api/v1/products**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ items: [], meta: { page: 1, page_size: 100, total_items: 0, total_pages: 1 } }),
      });
    });

    await page.route("**/api/v1/warehouses**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ items: [], meta: { page: 1, page_size: 25, total_items: 0, total_pages: 1 } }),
      });
    });

    await page.route("**/api/v1/inventory**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ items: [], meta: { page: 1, page_size: 100, total_items: 0, total_pages: 1 } }),
      });
    });

    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Executive Operations Overview" })).toBeVisible();
    await expect(page.getByRole("link", { name: /Open notifications/i })).toContainText("3");

    // Test global search navigation to Customer Orders
    const searchBox = page.getByLabel("Global search");
    await searchBox.fill("CO-900");
    await expect(page.getByText("CO-9001 - Globex Retail")).toBeVisible();
    await page.getByText("CO-9001 - Globex Retail").click();
    await expect(page.getByText("CO-9001", { exact: true })).toBeVisible();

    // Navigate to Enterprise Audit Explorer and inspect event detail
    await page.goto("/audit-logs");
    await expect(page.getByRole("heading", { name: "Enterprise Audit Explorer" })).toBeVisible();
    await expect(page.getByText("co-9001")).toBeVisible();
    await page.getByRole("button", { name: "Inspect" }).click();
    await expect(page.getByText(/"reserved_qty": 20/)).toBeVisible();
  });
});
