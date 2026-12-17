import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import App from "../App";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { StatusBadge } from "../components/ui/StatusBadge";

interface RowItem {
  id: string;
  sku: string;
  status: string;
}

describe("SupplySync Frontend Shell", () => {
  it("renders the enterprise sign-in screen when unauthenticated", () => {
    render(<App />);
    expect(screen.getByText("SupplySync Enterprise")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Sign In" })).toHaveLength(2);
    expect(screen.getByRole("button", { name: "Register Organization" })).toBeInTheDocument();
  });

  it("renders StatusBadge labels cleanly", () => {
    render(<StatusBadge status="partially_received" />);
    expect(screen.getByText("Partially Received")).toBeInTheDocument();
  });

  it("renders KpiCard with tabular numeric value", () => {
    render(<KpiCard label="Active Suppliers" value={42} sublabel="Verified tier 1" />);
    expect(screen.getByText("Active Suppliers")).toBeInTheDocument();
    expect(screen.getByText("42")).toBeInTheDocument();
  });

  it("renders DataTable rows and empty state", () => {
    const columns: ColumnDef<RowItem>[] = [
      { key: "sku", header: "SKU", render: (r) => r.sku },
      { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
    ];
    const { rerender } = render(
      <DataTable
        columns={columns}
        rows={[{ id: "1", sku: "SKU-100", status: "active" }]}
        rowKey={(r) => r.id}
      />
    );
    expect(screen.getByText("SKU-100")).toBeInTheDocument();

    rerender(
      <DataTable
        columns={columns}
        rows={[]}
        rowKey={(r) => r.id}
        emptyMessage="No SKUs available."
      />
    );
    expect(screen.getByText("No SKUs available.")).toBeInTheDocument();
  });
});
