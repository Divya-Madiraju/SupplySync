import React from "react";

interface KpiCardProps {
  label: string;
  value: string | number;
  sublabel?: string;
  accent?: "default" | "success" | "warning" | "danger";
}

const ACCENT_BORDER: Record<NonNullable<KpiCardProps["accent"]>, string> = {
  default: "border-l-slate-400",
  success: "border-l-emerald-600",
  warning: "border-l-amber-500",
  danger: "border-l-rose-600",
};

export const KpiCard: React.FC<KpiCardProps> = ({
  label,
  value,
  sublabel,
  accent = "default",
}) => {
  return (
    <div
      className={`rounded-md border border-slate-200 border-l-4 ${ACCENT_BORDER[accent]} bg-white p-4 shadow-sm`}
    >
      <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
      <div className="mt-1.5 text-2xl font-semibold text-slate-900 tabular-nums">{value}</div>
      {sublabel && <div className="mt-1 text-xs text-slate-500">{sublabel}</div>}
    </div>
  );
};
