import React, { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { DataTable } from "../components/ui/DataTable";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type {
  DelayPredictionRecord,
  SupplyChainRiskSummary,
  SupplierRiskAssessmentRecord,
} from "../types/enterprise";

interface ShipmentOption {
  id: string;
  shipment_number: string;
  origin_name: string;
  destination_name: string;
  carrier_name?: string;
}

export const RiskIntelligencePage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("analytics:write");

  const [riskSummary, setRiskSummary] = useState<SupplyChainRiskSummary | null>(null);
  const [delayPredictions, setDelayPredictions] = useState<DelayPredictionRecord[]>([]);
  const [shipments, setShipments] = useState<ShipmentOption[]>([]);

  const [selectedShipmentId, setSelectedShipmentId] = useState("");
  const [carrierName, setCarrierName] = useState("OceanLine Logistics");
  const [distanceKm, setDistanceKm] = useState(1450);
  const [priority, setPriority] = useState("high");
  const [exceptionCount, setExceptionCount] = useState(0);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadRiskWorkspace = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [riskRes, delayRes, shipRes] = await Promise.all([
        apiRequest<SupplyChainRiskSummary>("/intelligence/supply-chain-risk"),
        apiRequest<DelayPredictionRecord[]>("/intelligence/delay-prediction"),
        apiRequest<{ items: ShipmentOption[] }>("/shipments?page_size=50").catch(() => ({ items: [] })),
      ]);
      setRiskSummary(riskRes);
      setDelayPredictions(Array.isArray(delayRes) ? delayRes : []);
      setShipments(shipRes.items || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load risk intelligence data");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadRiskWorkspace();
  }, [loadRiskWorkspace]);

  const handleEvaluateSuppliers = async () => {
    setBusy(true);
    setError(null);
    try {
      await apiRequest<SupplierRiskAssessmentRecord[]>("/intelligence/supplier-risk", {
        method: "POST",
        body: JSON.stringify({}),
      });
      await loadRiskWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run supplier risk evaluation");
    } finally {
      setBusy(false);
    }
  };

  const handlePredictDelay = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (selectedShipmentId) {
        await apiRequest<DelayPredictionRecord>(
          `/intelligence/delay-prediction/shipment/${selectedShipmentId}`,
          { method: "POST" }
        );
      } else {
        await apiRequest<DelayPredictionRecord>("/intelligence/delay-prediction", {
          method: "POST",
          body: JSON.stringify({
            carrier_name: carrierName,
            distance_km: Number(distanceKm),
            priority,
            exception_count: Number(exceptionCount),
          }),
        });
      }
      await loadRiskWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run delay prediction");
    } finally {
      setBusy(false);
    }
  };

  const tierTone = (tier: string) =>
    tier === "critical" || tier === "high" ? "danger" : tier === "medium" ? "warning" : "success";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">
            Supply Chain Risk & Delay Intelligence
          </h1>
          <p className="text-sm text-slate-500">
            Multi-factor supplier vulnerability scoring, concentration alerts, and ML shipment delay classification.
          </p>
        </div>
        {canWrite && (
          <button
            type="button"
            disabled={busy}
            onClick={() => void handleEvaluateSuppliers()}
            className="rounded-md bg-slate-900 px-3.5 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60"
          >
            {busy ? "Evaluating..." : "Persist Risk Snapshot"}
          </button>
        )}
      </div>

      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {loading && !riskSummary ? (
        <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          Computing supply chain vulnerability signals...
        </div>
      ) : (
        riskSummary && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
              <div className="rounded-lg border border-slate-200 bg-white p-4">
                <p className="text-xs uppercase text-slate-500">Network Risk Index</p>
                <div className="mt-1 flex items-center gap-2">
                  <span className="text-2xl font-semibold text-slate-900">
                    {riskSummary.overall_network_risk_score}
                  </span>
                  <StatusBadge
                    status={riskSummary.network_risk_tier}
                    tone={tierTone(riskSummary.network_risk_tier)}
                  />
                </div>
              </div>
              <div className="rounded-lg border border-slate-200 bg-white p-4">
                <p className="text-xs uppercase text-slate-500">High-Risk Suppliers</p>
                <p className="mt-1 text-2xl font-semibold text-red-700">
                  {riskSummary.high_risk_supplier_count}
                </p>
              </div>
              <div className="rounded-lg border border-slate-200 bg-white p-4">
                <p className="text-xs uppercase text-slate-500">Shortage Risk SKUs</p>
                <p className="mt-1 text-2xl font-semibold text-amber-700">
                  {riskSummary.inventory_shortage_risk_skus}
                </p>
              </div>
              <div className="rounded-lg border border-slate-200 bg-white p-4">
                <p className="text-xs uppercase text-slate-500">Open Disruption Signals</p>
                <p className="mt-1 text-2xl font-semibold text-slate-900">
                  {riskSummary.open_disruption_signals}
                </p>
              </div>
            </div>

            {(riskSummary.single_source_dependency_alerts.length > 0 ||
              riskSummary.warehouse_capacity_bottlenecks.length > 0) && (
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
                <p className="font-semibold">Structural Vulnerability Alerts</p>
                <ul className="mt-1 list-disc space-y-1 pl-5 text-xs">
                  {riskSummary.single_source_dependency_alerts.map((msg) => (
                    <li key={msg}>{msg}</li>
                  ))}
                  {riskSummary.warehouse_capacity_bottlenecks.map((msg) => (
                    <li key={msg}>{msg}</li>
                  ))}
                </ul>
              </div>
            )}

            <div className="space-y-2">
              <h2 className="text-sm font-semibold text-slate-900">
                Explainable Supplier Risk Scores
              </h2>
              <DataTable<SupplierRiskAssessmentRecord>
                rows={riskSummary.supplier_assessments}
                rowKey={(r) => r.id}
                emptyMessage="No suppliers registered to score."
                columns={[
                  {
                    key: "sup",
                    header: "Supplier",
                    render: (r) => <span className="font-medium">{r.supplier_name || r.supplier_id}</span>,
                  },
                  {
                    key: "score",
                    header: "Score (/100)",
                    render: (r) => r.overall_risk_score.toFixed(1),
                  },
                  {
                    key: "tier",
                    header: "Tier",
                    render: (r) => <StatusBadge status={r.risk_tier} tone={tierTone(r.risk_tier)} />,
                  },
                  { key: "summary", header: "Factor Breakdown", render: (r) => r.vulnerability_summary },
                  {
                    key: "mit",
                    header: "Top Mitigation",
                    render: (r) => r.mitigations[0] || "Standard monitoring",
                  },
                ]}
              />
            </div>

            {canWrite && (
              <form
                onSubmit={(e) => void handlePredictDelay(e)}
                className="grid grid-cols-1 gap-3 rounded-lg border border-slate-200 bg-white p-4 sm:grid-cols-2 lg:grid-cols-5"
              >
                <div>
                  <label className="block text-xs font-medium text-slate-500">
                    Existing Shipment (Optional)
                  </label>
                  <select
                    aria-label="Shipment"
                    value={selectedShipmentId}
                    onChange={(e) => setSelectedShipmentId(e.target.value)}
                    className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  >
                    <option value="">Custom Lane Parameters</option>
                    {shipments.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.shipment_number} ({s.origin_name} -&gt; {s.destination_name})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-500">Carrier</label>
                  <input
                    type="text"
                    value={carrierName}
                    onChange={(e) => setCarrierName(e.target.value)}
                    className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                    disabled={Boolean(selectedShipmentId)}
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-500">Distance (km)</label>
                  <input
                    type="number"
                    value={distanceKm}
                    onChange={(e) => setDistanceKm(Number(e.target.value))}
                    className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                    disabled={Boolean(selectedShipmentId)}
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-500">Exceptions / Priority</label>
                  <div className="mt-1 flex gap-2">
                    <input
                      type="number"
                      min={0}
                      value={exceptionCount}
                      onChange={(e) => setExceptionCount(Number(e.target.value))}
                      className="w-20 rounded border border-slate-300 px-2 py-1.5 text-sm"
                      disabled={Boolean(selectedShipmentId)}
                    />
                    <select
                      value={priority}
                      onChange={(e) => setPriority(e.target.value)}
                      className="flex-1 rounded border border-slate-300 px-2 py-1.5 text-sm"
                      disabled={Boolean(selectedShipmentId)}
                    >
                      <option value="low">Low</option>
                      <option value="normal">Normal</option>
                      <option value="high">High</option>
                      <option value="urgent">Urgent</option>
                    </select>
                  </div>
                </div>
                <div className="flex items-end">
                  <button
                    type="submit"
                    disabled={busy}
                    className="w-full rounded-md bg-blue-700 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-800 disabled:opacity-60"
                  >
                    Predict Delay Risk
                  </button>
                </div>
              </form>
            )}

            <div className="space-y-2">
              <h2 className="text-sm font-semibold text-slate-900">
                ML Shipment Delay Predictions
              </h2>
              <DataTable<DelayPredictionRecord>
                rows={delayPredictions}
                rowKey={(r) => r.id}
                emptyMessage="No shipment delay predictions executed yet."
                columns={[
                  {
                    key: "lane",
                    header: "Route / Carrier",
                    render: (r) => `${r.origin_name} -> ${r.destination_name} (${r.carrier_name})`,
                  },
                  {
                    key: "prob",
                    header: "Delay Prob.",
                    render: (r) => `${(r.delay_probability * 100).toFixed(1)}% (+${r.predicted_delay_hours}h)`,
                  },
                  {
                    key: "tier",
                    header: "Risk Tier",
                    render: (r) => <StatusBadge status={r.risk_tier} tone={tierTone(r.risk_tier)} />,
                  },
                  {
                    key: "eval",
                    header: "Model AUC / Acc",
                    render: (r) => `${r.model_roc_auc.toFixed(2)} / ${r.model_accuracy.toFixed(2)}`,
                  },
                  {
                    key: "driver",
                    header: "Top Driver",
                    render: (r) => r.contributing_factors[0]?.explanation || "-",
                  },
                ]}
              />
            </div>
          </div>
        )
      )}
    </div>
  );
};
