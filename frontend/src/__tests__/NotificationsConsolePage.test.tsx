import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { NotificationsConsolePage } from "../pages/NotificationsConsolePage";

vi.mock("../contexts/AuthContext", () => ({
  useAuth: () => ({
    organization: { id: "org-1", name: "Acme", slug: "acme", base_currency: "USD" },
    hasPermission: () => true,
  }),
}));

const mockApiRequest = vi.fn((path: string) => {
  if (path.startsWith("/notifications/unread-count")) {
    return Promise.resolve({ unread_count: 1 });
  }
  if (path.startsWith("/notifications/preferences")) {
    return Promise.resolve({
      id: "pref-1",
      organization_id: "org-1",
      user_id: "u-1",
      in_app_enabled: true,
      webhook_enabled: true,
      email_enabled: false,
      email_address: "ops@acme.test",
      min_severity: "warning",
      muted_domains: [],
      updated_at: "2026-12-23T00:00:00Z",
    });
  }
  if (path.startsWith("/notifications/webhooks")) {
    return Promise.resolve([
      {
        id: "wh-1",
        organization_id: "org-1",
        name: "Ops Webhook",
        url: "https://hooks.acme.test/events",
        secret_preview: "abcd****",
        subscribed_domains: ["*"],
        is_active: true,
        failure_count: 0,
        last_success_at: null,
        last_failure_at: null,
        created_at: "2026-12-23T00:00:00Z",
      },
    ]);
  }
  if (path.startsWith("/notifications/deliveries")) {
    return Promise.resolve([
      {
        id: "del-1",
        organization_id: "org-1",
        notification_id: "n-1",
        channel: "webhook",
        target: "https://hooks.acme.test/events",
        status: "failed",
        attempt_number: 1,
        http_status: 503,
        response_excerpt: "Service Unavailable",
        error_message: "HTTP 503",
        latency_ms: 42,
        correlation_id: "corr-1",
        created_at: "2026-12-23T00:00:00Z",
        completed_at: "2026-12-23T00:00:01Z",
      },
    ]);
  }
  if (path.startsWith("/notifications/email-config")) {
    return Promise.resolve({
      id: "em-1",
      organization_id: "org-1",
      smtp_host: null,
      smtp_port: 587,
      smtp_username: null,
      use_tls: true,
      from_address: "alerts@supplysync.local",
      is_enabled: false,
      updated_at: "2026-12-23T00:00:00Z",
    });
  }
  if (path.startsWith("/notifications")) {
    return Promise.resolve([
      {
        id: "n-1",
        organization_id: "org-1",
        recipient_user_id: null,
        alert_event_id: "ae-1",
        domain: "inventory",
        severity: "high",
        title: "Low Safety Stock: SKU-10",
        message: "Warehouse WH-1 below safety stock threshold.",
        metadata: {},
        is_read: false,
        read_at: null,
        correlation_id: "corr-1",
        created_at: "2026-12-23T00:00:00Z",
      },
    ]);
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

describe("NotificationsConsolePage", () => {
  it("renders inbox notifications, webhooks tab, and delivery retry action", async () => {
    render(
      <MemoryRouter>
        <NotificationsConsolePage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Low Safety Stock: SKU-10")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Webhooks & SMTP/i }));
    expect(screen.getByText("Ops Webhook")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Delivery History/i }));
    expect(screen.getByText("https://hooks.acme.test/events")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });
});
