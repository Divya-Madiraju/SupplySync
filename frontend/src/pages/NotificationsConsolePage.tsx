import React, { useCallback, useEffect, useState } from "react";
import { Bell, CheckCheck, Mail, RefreshCw, Send, Trash2, Webhook } from "lucide-react";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type {
  EmailDeliveryConfig,
  NotificationDeliveryAttempt,
  NotificationMessage,
  NotificationPreference,
  WebhookEndpoint,
} from "../types/automation";

type TabKey = "inbox" | "preferences" | "channels" | "deliveries";

export const NotificationsConsolePage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("notifications:write");

  const [tab, setTab] = useState<TabKey>("inbox");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const [inbox, setInbox] = useState<NotificationMessage[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [unreadOnly, setUnreadOnly] = useState(false);

  const [pref, setPref] = useState<NotificationPreference | null>(null);
  const [webhooks, setWebhooks] = useState<WebhookEndpoint[]>([]);
  const [deliveries, setDeliveries] = useState<NotificationDeliveryAttempt[]>([]);
  const [emailConfig, setEmailConfig] = useState<EmailDeliveryConfig | null>(null);

  const [whName, setWhName] = useState("");
  const [whUrl, setWhUrl] = useState("");
  const [whSecret, setWhSecret] = useState("");
  const [deliveryStatusFilter, setDeliveryStatusFilter] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [inboxData, unreadData, prefData, whData, delivData, emailData] = await Promise.all([
        apiRequest<NotificationMessage[]>(
          `/notifications${unreadOnly ? "?unread_only=true" : ""}`
        ),
        apiRequest<{ unread_count: number }>("/notifications/unread-count"),
        apiRequest<NotificationPreference>("/notifications/preferences"),
        apiRequest<WebhookEndpoint[]>("/notifications/webhooks"),
        apiRequest<NotificationDeliveryAttempt[]>(
          `/notifications/deliveries${deliveryStatusFilter ? `?status=${deliveryStatusFilter}` : ""}`
        ),
        apiRequest<EmailDeliveryConfig>("/notifications/email-config"),
      ]);
      setInbox(inboxData);
      setUnreadCount(unreadData.unread_count);
      setPref(prefData);
      setWebhooks(whData);
      setDeliveries(delivData);
      setEmailConfig(emailData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load notification console.");
    } finally {
      setLoading(false);
    }
  }, [unreadOnly, deliveryStatusFilter]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleMarkRead = async (id: string) => {
    try {
      await apiRequest(`/notifications/${id}/read`, { method: "POST" });
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to mark notification read.");
    }
  };

  const handleMarkAllRead = async () => {
    try {
      const res = await apiRequest<{ marked_read: number }>("/notifications/read-all", {
        method: "POST",
      });
      setStatusMessage(`Marked ${res.marked_read} notifications as read.`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to mark notifications read.");
    }
  };

  const handleSavePrefs = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pref) return;
    try {
      const updated = await apiRequest<NotificationPreference>("/notifications/preferences", {
        method: "PUT",
        body: JSON.stringify({
          in_app_enabled: pref.in_app_enabled,
          webhook_enabled: pref.webhook_enabled,
          email_enabled: pref.email_enabled,
          email_address: pref.email_address,
          min_severity: pref.min_severity,
        }),
      });
      setPref(updated);
      setStatusMessage("Notification channel preferences saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save preferences.");
    }
  };

  const handleCreateWebhook = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest<WebhookEndpoint>("/notifications/webhooks", {
        method: "POST",
        body: JSON.stringify({
          name: whName,
          url: whUrl,
          secret_hmac: whSecret || undefined,
          subscribed_domains: ["*"],
        }),
      });
      setWhName("");
      setWhUrl("");
      setWhSecret("");
      setStatusMessage("Webhook endpoint registered.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to register webhook.");
    }
  };

  const handleTestWebhook = async (id: string) => {
    try {
      const res = await apiRequest<NotificationDeliveryAttempt>(`/notifications/webhooks/${id}/test`, {
        method: "POST",
      });
      setStatusMessage(`Webhook test outcome: ${res.status}${res.http_status ? ` (HTTP ${res.http_status})` : ""}`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Webhook test ping failed.");
    }
  };

  const handleDeleteWebhook = async (id: string) => {
    try {
      await apiRequest(`/notifications/webhooks/${id}`, { method: "DELETE" });
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete webhook.");
    }
  };

  const handleSaveEmailConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!emailConfig) return;
    try {
      const saved = await apiRequest<EmailDeliveryConfig>("/notifications/email-config", {
        method: "PUT",
        body: JSON.stringify({
          smtp_host: emailConfig.smtp_host,
          smtp_port: emailConfig.smtp_port,
          smtp_username: emailConfig.smtp_username,
          use_tls: emailConfig.use_tls,
          from_address: emailConfig.from_address,
          is_enabled: emailConfig.is_enabled,
        }),
      });
      setEmailConfig(saved);
      setStatusMessage("SMTP email configuration updated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save email settings.");
    }
  };

  const handleRetryDelivery = async (id: string) => {
    try {
      await apiRequest(`/notifications/deliveries/${id}/retry`, { method: "POST" });
      setStatusMessage("Delivery attempt re-queued for dispatch.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Retry failed.");
    }
  };

  const inboxColumns: ColumnDef<NotificationMessage>[] = [
    {
      key: "severity",
      header: "Severity",
      render: (r) => <StatusBadge status={r.severity} />,
    },
    {
      key: "domain",
      header: "Domain",
      render: (r) => <span className="font-medium capitalize text-slate-700">{r.domain}</span>,
    },
    {
      key: "title",
      header: "Notification",
      render: (r) => (
        <div>
          <p className={`text-sm ${r.is_read ? "font-normal text-slate-700" : "font-semibold text-slate-900"}`}>
            {r.title}
          </p>
          <p className="text-xs text-slate-500">{r.message}</p>
        </div>
      ),
    },
    {
      key: "status",
      header: "State",
      render: (r) => <StatusBadge status={r.is_read ? "completed" : "pending"} />,
    },
    {
      key: "actions",
      header: "Action",
      align: "right",
      render: (r) =>
        !r.is_read ? (
          <button
            type="button"
            onClick={() => void handleMarkRead(r.id)}
            className="rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Mark Read
          </button>
        ) : (
          <span className="text-xs text-slate-400">Read</span>
        ),
    },
  ];

  const deliveryColumns: ColumnDef<NotificationDeliveryAttempt>[] = [
    { key: "channel", header: "Channel", render: (r) => <span className="uppercase text-xs font-semibold text-slate-700">{r.channel}</span> },
    { key: "target", header: "Target", render: (r) => <span className="font-mono text-xs text-slate-700">{r.target}</span> },
    { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
    { key: "attempt", header: "Attempt", render: (r) => <span>#{r.attempt_number}</span> },
    { key: "latency", header: "Latency", render: (r) => <span>{r.latency_ms != null ? `${r.latency_ms} ms` : "—"}</span> },
    { key: "error", header: "Outcome / Error", render: (r) => <span className="text-xs text-slate-600">{r.error_message || r.response_excerpt || "—"}</span> },
    {
      key: "retry",
      header: "Retry",
      align: "right",
      render: (r) =>
        canWrite && (r.status === "failed" || r.status === "dead_letter") ? (
          <button
            type="button"
            onClick={() => void handleRetryDelivery(r.id)}
            className="rounded border border-indigo-300 bg-indigo-50 px-2 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
          >
            Retry
          </button>
        ) : (
          <span className="text-xs text-slate-400">—</span>
        ),
    },
  ];

  const failedCount = deliveries.filter((d) => d.status === "failed" || d.status === "dead_letter").length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Notification Console</h1>
          <p className="text-sm text-slate-500">
            In-app operational inbox, channel preferences, signed webhooks, SMTP relay, and delivery history.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void handleMarkAllRead()}
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            <CheckCheck className="h-4 w-4" />
            Mark All Read
          </button>
          <button
            type="button"
            onClick={() => void loadData()}
            className="inline-flex items-center gap-1.5 rounded-md bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-800"
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Unread Notifications" value={unreadCount} sublabel="Actionable inbox items" />
        <KpiCard label="Total Inbox Items" value={inbox.length} sublabel="Recent tenant events" />
        <KpiCard label="Active Webhooks" value={webhooks.filter((w) => w.is_active).length} sublabel={`${webhooks.length} registered endpoints`} />
        <KpiCard label="Failed / DLQ Deliveries" value={failedCount} sublabel={`${deliveries.length} tracked attempts`} />
      </div>

      {error && (
        <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}
      {statusMessage && (
        <div className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
          {statusMessage}
        </div>
      )}

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
        {[
          { key: "inbox" as TabKey, label: "Inbox", icon: Bell },
          { key: "preferences" as TabKey, label: "Channel Preferences", icon: CheckCheck },
          { key: "channels" as TabKey, label: "Webhooks & SMTP", icon: Webhook },
          { key: "deliveries" as TabKey, label: "Delivery History", icon: Send },
        ].map((item) => {
          const Icon = item.icon;
          const active = tab === item.key;
          return (
            <button
              key={item.key}
              type="button"
              onClick={() => setTab(item.key)}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium ${
                active
                  ? "bg-slate-900 text-white"
                  : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
              }`}
            >
              <Icon className="h-4 w-4" />
              {item.label}
            </button>
          );
        })}
      </div>

      {tab === "inbox" && (
        <div className="space-y-3">
          <label className="inline-flex items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={unreadOnly}
              onChange={(e) => setUnreadOnly(e.target.checked)}
              className="rounded border-slate-300"
            />
            Show unread only
          </label>
          <DataTable
            columns={inboxColumns}
            rows={inbox}
            rowKey={(r) => r.id}
            loading={loading}
            emptyMessage="No notifications in inbox."
          />
        </div>
      )}

      {tab === "preferences" && pref && (
        <form onSubmit={(e) => void handleSavePrefs(e)} className="max-w-xl space-y-4 rounded-md border border-slate-200 bg-white p-5">
          <h2 className="text-base font-semibold text-slate-900">Delivery Preferences</h2>
          <div className="space-y-2 text-sm text-slate-700">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={pref.in_app_enabled}
                onChange={(e) => setPref({ ...pref, in_app_enabled: e.target.checked })}
              />
              In-App Notifications Enabled
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={pref.webhook_enabled}
                onChange={(e) => setPref({ ...pref, webhook_enabled: e.target.checked })}
              />
              Webhook Routing Enabled
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={pref.email_enabled}
                onChange={(e) => setPref({ ...pref, email_enabled: e.target.checked })}
              />
              Email Alerts Enabled
            </label>
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-600">Minimum Severity</label>
              <select
                value={pref.min_severity}
                onChange={(e) => setPref({ ...pref, min_severity: e.target.value })}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              >
                <option value="info">Info</option>
                <option value="warning">Warning</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600">Recipient Email Address</label>
              <input
                type="email"
                value={pref.email_address || ""}
                onChange={(e) => setPref({ ...pref, email_address: e.target.value })}
                placeholder="ops@company.com"
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
          </div>
          {canWrite && (
            <button
              type="submit"
              className="rounded-md bg-slate-900 px-4 py-1.5 text-sm font-medium text-white hover:bg-slate-800"
            >
              Save Preferences
            </button>
          )}
        </form>
      )}

      {tab === "channels" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="space-y-4 rounded-md border border-slate-200 bg-white p-5">
            <h2 className="text-base font-semibold text-slate-900">Webhook Endpoints (HMAC-SHA256)</h2>
            {canWrite && (
              <form onSubmit={(e) => void handleCreateWebhook(e)} className="space-y-3">
                <input
                  type="text"
                  required
                  value={whName}
                  onChange={(e) => setWhName(e.target.value)}
                  placeholder="Endpoint Name (e.g. Ops SIEM)"
                  className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                />
                <input
                  type="url"
                  required
                  value={whUrl}
                  onChange={(e) => setWhUrl(e.target.value)}
                  placeholder="https://hooks.example.com/supplysync"
                  className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                />
                <input
                  type="text"
                  value={whSecret}
                  onChange={(e) => setWhSecret(e.target.value)}
                  placeholder="Optional HMAC secret (min 8 chars)"
                  className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                />
                <button
                  type="submit"
                  className="rounded-md bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-800"
                >
                  Add Webhook Endpoint
                </button>
              </form>
            )}
            <div className="divide-y divide-slate-200">
              {webhooks.map((w) => (
                <div key={w.id} className="flex items-center justify-between py-2.5 text-sm">
                  <div>
                    <p className="font-medium text-slate-900">{w.name}</p>
                    <p className="font-mono text-xs text-slate-500">{w.url}</p>
                  </div>
                  {canWrite && (
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => void handleTestWebhook(w.id)}
                        className="rounded border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        Test Ping
                      </button>
                      <button
                        type="button"
                        aria-label={`Delete ${w.name}`}
                        onClick={() => void handleDeleteWebhook(w.id)}
                        className="rounded p-1 text-slate-400 hover:text-rose-600"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  )}
                </div>
              ))}
              {webhooks.length === 0 && (
                <p className="py-3 text-xs text-slate-500">No webhooks configured yet.</p>
              )}
            </div>
          </div>

          {emailConfig && (
            <form onSubmit={(e) => void handleSaveEmailConfig(e)} className="space-y-3 rounded-md border border-slate-200 bg-white p-5">
              <div className="flex items-center gap-2">
                <Mail className="h-4 w-4 text-slate-700" />
                <h2 className="text-base font-semibold text-slate-900">SMTP Relay Settings</h2>
              </div>
              <p className="text-xs text-slate-500">
                Leave disabled unless an actual SMTP relay is connected; unconfigured dispatches record skipped_unconfigured honestly.
              </p>
              <label className="flex items-center gap-2 text-sm text-slate-700">
                <input
                  type="checkbox"
                  checked={emailConfig.is_enabled}
                  onChange={(e) => setEmailConfig({ ...emailConfig, is_enabled: e.target.checked })}
                />
                Enable Outbound SMTP Delivery
              </label>
              <input
                type="text"
                value={emailConfig.smtp_host || ""}
                onChange={(e) => setEmailConfig({ ...emailConfig, smtp_host: e.target.value })}
                placeholder="smtp.example.com"
                className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              />
              <div className="grid grid-cols-2 gap-3">
                <input
                  type="number"
                  value={emailConfig.smtp_port}
                  onChange={(e) => setEmailConfig({ ...emailConfig, smtp_port: Number(e.target.value) })}
                  className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                />
                <input
                  type="email"
                  value={emailConfig.from_address}
                  onChange={(e) => setEmailConfig({ ...emailConfig, from_address: e.target.value })}
                  className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
              {canWrite && (
                <button
                  type="submit"
                  className="rounded-md bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-800"
                >
                  Save SMTP Config
                </button>
              )}
            </form>
          )}
        </div>
      )}

      {tab === "deliveries" && (
        <div className="space-y-3">
          <div className="flex items-center gap-3">
            <select
              value={deliveryStatusFilter}
              onChange={(e) => setDeliveryStatusFilter(e.target.value)}
              className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm"
            >
              <option value="">All Statuses</option>
              <option value="delivered">Delivered</option>
              <option value="queued">Queued</option>
              <option value="failed">Failed</option>
              <option value="dead_letter">Dead Letter</option>
              <option value="skipped_unconfigured">Skipped Unconfigured</option>
            </select>
          </div>
          <DataTable
            columns={deliveryColumns}
            rows={deliveries}
            rowKey={(r) => r.id}
            loading={loading}
            emptyMessage="No external delivery attempts recorded."
          />
        </div>
      )}
    </div>
  );
};
