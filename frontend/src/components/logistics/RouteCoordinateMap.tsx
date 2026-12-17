import React from "react";

export interface MapPoint {
  label: string;
  lat: number;
  lng: number;
  kind: "origin" | "waypoint" | "destination" | "simulated_gps";
}

interface RouteCoordinateMapProps {
  points: MapPoint[];
  caption?: string;
}

export const RouteCoordinateMap: React.FC<RouteCoordinateMapProps> = ({ points, caption }) => {
  if (points.length === 0) {
    return (
      <div className="flex h-56 items-center justify-center rounded-md border border-slate-200 bg-slate-50 text-xs text-slate-500">
        No coordinate waypoints available for map visualization.
      </div>
    );
  }

  const lats = points.map((p) => p.lat);
  const lngs = points.map((p) => p.lng);
  const minLat = Math.min(...lats);
  const maxLat = Math.max(...lats);
  const minLng = Math.min(...lngs);
  const maxLng = Math.max(...lngs);
  const spanLat = Math.max(0.5, maxLat - minLat);
  const spanLng = Math.max(0.5, maxLng - minLng);

  const project = (lat: number, lng: number) => {
    const x = 40 + ((lng - minLng) / spanLng) * 520;
    const y = 180 - ((lat - minLat) / spanLat) * 140;
    return { x, y };
  };

  const projected = points.map((p) => ({ ...p, ...project(p.lat, p.lng) }));
  const pathPoints = projected.map((p) => `${p.x},${p.y}`).join(" ");

  return (
    <div className="rounded-md border border-slate-200 bg-white p-3">
      <div className="mb-2 flex items-center justify-between text-xs">
        <span className="font-semibold text-slate-700">Coordinate Corridor Visualization</span>
        <span className="text-slate-500">
          {caption ?? "Estimated corridor (not live traffic telemetry)"}
        </span>
      </div>
      <svg
        viewBox="0 0 600 210"
        className="h-52 w-full rounded border border-slate-100 bg-slate-50"
        role="img"
        aria-label="Route coordinate map"
      >
        <polyline
          fill="none"
          stroke="#1d4ed8"
          strokeWidth="2.5"
          strokeDasharray="6 4"
          points={pathPoints}
        />
        {projected.map((pt, idx) => {
          const fill =
            pt.kind === "origin"
              ? "#059669"
              : pt.kind === "destination"
              ? "#0f172a"
              : pt.kind === "simulated_gps"
              ? "#d97706"
              : "#1d4ed8";
          return (
            <g key={`${pt.label}-${idx}`}>
              <circle cx={pt.x} cy={pt.y} r={6} fill={fill} stroke="#ffffff" strokeWidth="2" />
              <text
                x={pt.x}
                y={pt.y - 10}
                textAnchor="middle"
                fontSize="10"
                fill="#334155"
                fontWeight="600"
              >
                {pt.label.slice(0, 22)}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
};
