import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type {
  FinancialOverviewReport,
  InvoiceReconciliation,
  ProcurementBudget,
} from "../types/enterprise";

export const SupplyChainFinancePage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("finance:write");

  const [report, setReport] = useState<FinancialOverviewReport | null>(null);
  const [reconciliations, setReconciliations] = useState<InvoiceReconciliation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [budgetForm, setBudgetForm] = useState({
    fiscal_year: "2026",
    department: "Global Logistics",
    allocated_amount: "250000.00",
    committed_amount: "50000.00",
    spent_amount: "25000.00",
  });

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [repRes, recRes] = await Promise.all([
        apiRequest<FinancialOverviewReport>("/finance/report"),
        apiRequest<InvoiceReconciliation[]>("/finance/reconciliations"),
      ]);
      setReport(repRes);
      setReconciliations(recRes);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  const handleSaveBudget = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/finance/budgets", {
        method: "POST",
        body: JSON.stringify({
          fiscal_year: Number(budgetForm.fiscal_year),
          department: budgetForm.department,
          allocated_amount: budgetForm.allocated_amount,
          committed_amount: budgetForm.committed_amount,
          spent_amount: budgetForm.spent_amount,
        }),
      });
      await loadData();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const budgetCols: ColumnDef<ProcurementBudget>[] = [
    { key: "fiscal_year", header: "FY", render: (b) => <span className="font-mono text-xs">{b.fiscal_year}</span> },
    { key: "department", header: "Department", render: (b) => <span className="text-xs font-medium">{b.department}</span> },
    {
      key: "allocated",
      header: "Allocated / Remaining",
      render: (b) => (
        <span className="font-mono text-xs">
          ${b.allocated_amount} / ${b.remaining_amount}
        </span>
      ),
    },
    { key: "util", header: "Utilization", render: (b) => <span className="font-mono text-xs">{b.utilization_percent}%</span> },
  ];

  const reconCols: ColumnDef<InvoiceReconciliation>[] = [
    { key: "type", header: "Type", render: (r) => <span className="text-xs">{r.reconciliation_type}</span> },
    {
      key: "amounts",
      header: "Expected / Billed",
      render: (r) => (
        <span className="font-mono text-xs">
          ${r.expected_amount} / ${r.invoiced_amount}
        </span>
      ),
    },
    { key: "variance", header: "Variance", render: (r) => <span className="font-mono text-xs">${r.variance_amount}</span> },
    {
      key: "match_status",
      header: "Status",
      render: (r) => (
        <StatusBadge
          status={r.match_status}
          tone={r.match_status === "matched" ? "success" : "danger"}
        />
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Supply Chain Financial Management"
        subtitle="Procurement budget utilization, payables exposure, 3-way invoice matching, and cost variance analytics."
        actions={
          <Link
            to="/vendor-payments"
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Vendor Payments & Schedules
          </Link>
        }
      />

      {error && (
        <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
          {error}
        </div>
      )}

      {report && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard label="Total Budget Allocated" value={`$${report.total_budget_allocated}`} />
          <KpiCard label="Outstanding Payables" value={`$${report.outstanding_payables_total}`} />
          <KpiCard label="Procurement Spend" value={`$${report.procurement_spend_total}`} />
          <KpiCard label="Net Invoice Variance" value={`$${report.net_invoice_variance}`} />
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-6">
          <div className="space-y-3">
            <h2 className="text-sm font-semibold text-slate-900">Departmental Budgets</h2>
            <DataTable
              columns={budgetCols}
              rows={report?.budgets ?? []}
              rowKey={(b) => b.id}
              loading={loading}
              emptyMessage="No budgets configured."
            />
          </div>
          <div className="space-y-3">
            <h2 className="text-sm font-semibold text-slate-900">3-Way PO/GRN & Freight Reconciliations</h2>
            <DataTable
              columns={reconCols}
              rows={reconciliations}
              rowKey={(r) => r.id}
              loading={loading}
              emptyMessage="No invoice reconciliations recorded."
            />
          </div>
        </div>

        {canWrite && (
          <form onSubmit={handleSaveBudget} className="h-fit space-y-3 rounded-lg border border-slate-200 bg-white p-4">
            <h2 className="text-sm font-semibold text-slate-900">Allocate Department Budget</h2>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="number"
                required
                value={budgetForm.fiscal_year}
                onChange={(e) => setBudgetForm({ ...budgetForm, fiscal_year: e.target.value })}
                placeholder="Fiscal Year"
                className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
              />
              <input
                required
                value={budgetForm.department}
                onChange={(e) => setBudgetForm({ ...budgetForm, department: e.target.value })}
                placeholder="Department"
                className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
              />
            </div>
            <input
              required
              value={budgetForm.allocated_amount}
              onChange={(e) => setBudgetForm({ ...budgetForm, allocated_amount: e.target.value })}
              placeholder="Allocated Amount"
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                value={budgetForm.committed_amount}
                onChange={(e) => setBudgetForm({ ...budgetForm, committed_amount: e.target.value })}
                placeholder="Committed"
                className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
              />
              <input
                value={budgetForm.spent_amount}
                onChange={(e) => setBudgetForm({ ...budgetForm, spent_amount: e.target.value })}
                placeholder="Spent"
                className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
              />
            </div>
            <button type="submit" className="w-full rounded bg-brand-600 px-3 py-2 text-xs font-semibold text-white">
              Save Budget
            </button>
          </form>
        )}
      </div>
    </div>
  );
};
