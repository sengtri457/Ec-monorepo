"use client";

import React, { useState, useMemo } from "react";
import { SalesSeriesPoint } from "@ec/types";

export type TimeRange = "7d" | "30d" | "90d";

interface SalesTrajectoryChartProps {
  salesSeries?: Partial<Record<TimeRange, SalesSeriesPoint[]>>;
  loading?: boolean;
}

function generateSmoothPath(pts: { x: number; y: number }[]) {
  if (pts.length === 0) return "";
  if (pts.length === 1) {
    return `M 55 ${pts[0].y.toFixed(1)} L 780 ${pts[0].y.toFixed(1)}`;
  }
  let path = `M ${pts[0].x.toFixed(1)} ${pts[0].y.toFixed(1)}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const curr = pts[i];
    const next = pts[i + 1];
    const controlX1 = curr.x + (next.x - curr.x) / 2;
    const controlY1 = curr.y;
    const controlX2 = curr.x + (next.x - curr.x) / 2;
    const controlY2 = next.y;
    path += ` C ${controlX1.toFixed(1)} ${controlY1.toFixed(1)}, ${controlX2.toFixed(1)} ${controlY2.toFixed(1)}, ${next.x.toFixed(1)} ${next.y.toFixed(1)}`;
  }
  return path;
}

export function SalesTrajectoryChart({ salesSeries, loading = false }: SalesTrajectoryChartProps) {
  const [range, setRange] = useState<TimeRange>("7d");
  const [hoverIndex, setHoverIndex] = useState<number | null>(null);

  const data = useMemo(() => {
    const raw = salesSeries?.[range];
    return Array.isArray(raw) ? raw : [];
  }, [salesSeries, range]);

  const totalPeriodRevenue = useMemo(
    () => data.reduce((sum, pt) => sum + Number(pt.revenue || 0), 0),
    [data]
  );

  const totalPeriodOrders = useMemo(
    () => data.reduce((sum, pt) => sum + Number(pt.orders || 0), 0),
    [data]
  );

  const avgOrderValue = useMemo(() => {
    if (totalPeriodOrders === 0) return 0;
    return totalPeriodRevenue / totalPeriodOrders;
  }, [totalPeriodRevenue, totalPeriodOrders]);

  const hasSalesData = totalPeriodRevenue > 0 || totalPeriodOrders > 0;

  // SVG Geometry Calculation
  const svgWidth = 800;
  const svgHeight = 280;
  const paddingLeft = 55;
  const paddingRight = 20;
  const paddingTop = 25;
  const paddingBottom = 35;

  const chartW = svgWidth - paddingLeft - paddingRight;
  const chartH = svgHeight - paddingTop - paddingBottom;

  const maxVal = useMemo(() => {
    const highest = Math.max(0, ...data.map((d) => Number(d.revenue || 0)));
    if (highest <= 0) return 100;
    return Math.ceil((highest * 1.15) / 10) * 10;
  }, [data]);

  const pointsRevenue = useMemo(() => {
    if (data.length === 0) return [];
    return data.map((d, i) => {
      const ratio = data.length === 1 ? 0.5 : i / (data.length - 1);
      const x = paddingLeft + ratio * chartW;
      const y = paddingTop + chartH - (Number(d.revenue || 0) / maxVal) * chartH;
      return { x, y, data: d };
    });
  }, [data, chartW, chartH, maxVal]);

  const revenuePath = useMemo(() => generateSmoothPath(pointsRevenue), [pointsRevenue]);

  const revenueAreaPath = useMemo(() => {
    if (pointsRevenue.length === 0) return "";
    const bottomY = paddingTop + chartH;
    const startX = pointsRevenue.length === 1 ? paddingLeft : pointsRevenue[0].x;
    const endX = pointsRevenue.length === 1 ? paddingLeft + chartW : pointsRevenue[pointsRevenue.length - 1].x;
    return `${revenuePath} L ${endX} ${bottomY} L ${startX} ${bottomY} Z`;
  }, [revenuePath, pointsRevenue, chartH, chartW]);

  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((pct) => ({
    val: Math.round(maxVal * pct),
    y: paddingTop + chartH - pct * chartH,
  }));

  const activeHover =
    hoverIndex !== null && pointsRevenue[hoverIndex] ? pointsRevenue[hoverIndex] : null;

  const xLabelStep = data.length > 10 ? Math.ceil(data.length / 8) : 1;

  return (
    <div className="p-6 bg-white border border-neutral-200/80 rounded-2xl shadow-xs space-y-6">
      {/* Top Header & Range Switcher */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-base font-bold text-neutral-900 tracking-tight">
              Sales &amp; Demand Trajectory
            </h2>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-neutral-100 text-neutral-600 border border-neutral-200">
              Order Ledger
            </span>
          </div>
          <p className="text-xs text-neutral-500 mt-0.5">
            Paid revenue and order volume over time
          </p>
        </div>

        {/* Range Switcher */}
        <div className="flex items-center gap-1 bg-neutral-100 p-1 rounded-xl border border-neutral-200/60 self-start sm:self-auto">
          {(
            [
              { id: "7d", label: "7 Days" },
              { id: "30d", label: "30 Days" },
              { id: "90d", label: "90 Days" },
            ] as const
          ).map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => {
                setRange(t.id);
                setHoverIndex(null);
              }}
              className={`px-3 py-1.5 text-xs font-semibold rounded-lg transition-all cursor-pointer ${
                range === t.id
                  ? "bg-[#0E0E12] text-white shadow-xs"
                  : "text-neutral-600 hover:text-neutral-900"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {/* Quick Metrics Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 p-3.5 bg-neutral-50/80 rounded-xl border border-neutral-100">
        <div>
          <p className="text-[10px] font-bold text-neutral-400 uppercase tracking-wider">
            Period Revenue
          </p>
          <p className="text-lg font-bold text-neutral-900 mt-0.5 font-mono">
            ${totalPeriodRevenue.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </p>
        </div>
        <div>
          <p className="text-[10px] font-bold text-neutral-400 uppercase tracking-wider">
            Paid Orders
          </p>
          <p className="text-lg font-bold text-neutral-900 mt-0.5 font-mono">
            {totalPeriodOrders.toLocaleString()}
          </p>
        </div>
        <div className="col-span-2 sm:col-span-1">
          <p className="text-[10px] font-bold text-neutral-400 uppercase tracking-wider">
            Avg. Order Value
          </p>
          <p className="text-lg font-bold text-neutral-900 mt-0.5 font-mono">
            ${avgOrderValue.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </p>
        </div>
      </div>

      {/* Interactive SVG Chart Container or Empty State */}
      {loading ? (
        <div className="w-full h-72 flex items-center justify-center rounded-xl border border-dashed border-neutral-200 bg-neutral-50/40 text-xs text-neutral-500">
          Loading revenue telemetry...
        </div>
      ) : !hasSalesData ? (
        <div className="w-full h-72 flex flex-col items-center justify-center rounded-xl border border-dashed border-neutral-200 bg-neutral-50/40 px-4 text-center">
          <p className="text-sm font-semibold text-neutral-700">
            No paid sales recorded in this period.
          </p>
          <p className="text-xs text-neutral-500 mt-1">
            Paid KHQR and settled COD orders will plot here automatically.
          </p>
        </div>
      ) : (
        <div
          className="relative w-full h-72 select-none"
          onMouseLeave={() => setHoverIndex(null)}
        >
          <svg
            viewBox={`0 0 ${svgWidth} ${svgHeight}`}
            className="w-full h-full overflow-visible"
            preserveAspectRatio="none"
          >
            <defs>
              <linearGradient id="terracottaGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#944434" stopOpacity="0.18" />
                <stop offset="100%" stopColor="#944434" stopOpacity="0.0" />
              </linearGradient>
            </defs>

            {yTicks.map((tick, idx) => (
              <g key={idx}>
                <line
                  x1={paddingLeft}
                  y1={tick.y}
                  x2={svgWidth - paddingRight}
                  y2={tick.y}
                  stroke="#F1F1F4"
                  strokeWidth="1"
                  strokeDasharray="4 4"
                />
                <text
                  x={paddingLeft - 10}
                  y={tick.y + 4}
                  textAnchor="end"
                  className="text-[10px] fill-neutral-400 font-mono"
                >
                  ${tick.val >= 1000 ? `${(tick.val / 1000).toFixed(1)}k` : tick.val}
                </text>
              </g>
            ))}

            <path d={revenueAreaPath} fill="url(#terracottaGradient)" />

            <path
              d={revenuePath}
              fill="none"
              stroke="#944434"
              strokeWidth="2.5"
              strokeLinecap="round"
            />

            {pointsRevenue.map((pt, idx) =>
              idx % xLabelStep === 0 || idx === pointsRevenue.length - 1 ? (
                <text
                  key={idx}
                  x={pt.x}
                  y={svgHeight - 8}
                  textAnchor="middle"
                  className="text-[10px] fill-neutral-500 font-mono"
                >
                  {pt.data.date}
                </text>
              ) : null
            )}

            {hoverIndex !== null && pointsRevenue[hoverIndex] && (
              <g>
                <line
                  x1={pointsRevenue[hoverIndex].x}
                  y1={paddingTop}
                  x2={pointsRevenue[hoverIndex].x}
                  y2={paddingTop + chartH}
                  stroke="#A1A1AA"
                  strokeWidth="1"
                  strokeDasharray="3 3"
                />
                <circle
                  cx={pointsRevenue[hoverIndex].x}
                  cy={pointsRevenue[hoverIndex].y}
                  r="5"
                  fill="#944434"
                  stroke="#FFFFFF"
                  strokeWidth="2"
                  className="drop-shadow-sm"
                />
              </g>
            )}

            {pointsRevenue.map((_, idx) => {
              const stepW = pointsRevenue.length <= 1 ? chartW : chartW / (pointsRevenue.length - 1);
              const colX = pointsRevenue[idx].x - stepW / 2;
              return (
                <rect
                  key={idx}
                  x={Math.max(0, colX)}
                  y={paddingTop}
                  width={stepW}
                  height={chartH}
                  fill="transparent"
                  className="cursor-pointer"
                  onMouseEnter={() => setHoverIndex(idx)}
                />
              );
            })}
          </svg>

          {activeHover && (
            <div
              className="absolute z-20 pointer-events-none transform -translate-x-1/2 -translate-y-full mb-3 px-3 py-2.5 bg-[#0E0E12] border border-neutral-700/80 rounded-xl shadow-2xl text-white text-xs min-w-44 transition-all duration-150"
              style={{
                left: `${(activeHover.x / svgWidth) * 100}%`,
                top: `${(activeHover.y / svgHeight) * 100}%`,
              }}
            >
              <div className="font-semibold text-neutral-400 text-[10px] mb-1.5 border-b border-neutral-800 pb-1">
                Date: {activeHover.data.date}
              </div>
              <div className="flex items-center justify-between gap-3 text-[11px]">
                <span className="flex items-center gap-1.5 text-neutral-300">
                  <span className="w-2 h-2 rounded-full bg-[#944434]" />
                  Revenue:
                </span>
                <span className="font-mono font-bold text-[#E07A5F]">
                  ${Number(activeHover.data.revenue || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </span>
              </div>
              <div className="flex items-center justify-between gap-3 text-[10px] mt-1 pt-1 border-t border-neutral-800/60 text-neutral-400">
                <span>Orders:</span>
                <span className="font-mono text-white font-semibold">
                  {activeHover.data.orders}
                </span>
              </div>
            </div>
          )}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-center gap-6 pt-3 border-t border-neutral-100 text-xs text-neutral-600">
        <div className="flex items-center gap-2">
          <span className="w-2.5 h-2.5 rounded-full bg-[#944434]" />
          <span className="font-medium text-neutral-800">
            Paid Revenue Trajectory (USD)
          </span>
        </div>
      </div>
    </div>
  );
}
