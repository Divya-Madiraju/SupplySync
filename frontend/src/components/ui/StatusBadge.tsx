import React from "react";

type BadgeTone = "neutral" | "success" | "warning" | "danger" | "info";

const TONE_MAP: Record<string, BadgeTone> = {
  active: "success",
  approved: "success",
  verified: "success",
  completed: "success",
  received: "success",
  delivered: "success",
  ready: "success",
  up: "success",
  pending: "warning",
  pending_approval: "warning",
  draft: "neutral",
  submitted: "info",
  in_transit: "info",
  partially_received: "info",
  ordered: "info",
  delayed: "danger",
  rejected: "danger",
  cancelled: "danger",
  suspended: "danger",
  high: "danger",
  critical: "danger",
  medium: "warning",
  low: "success",
};

const STYLES: Record<BadgeTone, string> = {
  neutral: "bg-slate-100 text-slate-700 border-slate-200",
  success: "bg-emerald-50 text-emerald-700 border-emerald-200",
  warning: "bg-amber-50 text-amber-800 border-amber-200",
  danger: "bg-rose-50 text-rose-700 border-rose-200",
  info: "bg-blue-50 text-blue-700 border-blue-200",
};

interface StatusBadgeProps {
  status: string;
  tone?: BadgeTone;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status, tone }) => {
  const normalized = status.toLowerCase();
  const resolvedTone = tone ?? TONE_MAP[normalized] ?? "neutral";
  const label = status.replace(/_/g, " ").replace(/\b\w/g, (ch) => ch.toUpperCase());

  return (
    <span
      className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-medium ${STYLES[resolvedTone]}`}
    >
      {label}
    </span>
  );
};
