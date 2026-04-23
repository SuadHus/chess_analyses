import { useMemo } from "react";
import {
  Area,
  AreaChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  ReferenceLine,
} from "recharts";
import type { GameAnalysis } from "../lib/api";
import { formatEval } from "../lib/format";

interface Props {
  analysis: GameAnalysis;
  selectedPly: number;
  onSelectPly: (ply: number) => void;
}

export default function EvalGraph({ analysis, selectedPly, onSelectPly }: Props) {
  const data = useMemo(() => {
    const rows: Array<{ ply: number; eval: number; raw: any }> = [
      { ply: 0, eval: 0, raw: { cp: 0, mate: null } },
    ];
    for (const m of analysis.moves) {
      const s = m.eval_after;
      let v = 0;
      if (s.mate != null) v = s.mate > 0 ? 10 : -10;
      else v = (s.cp ?? 0) / 100;
      v = Math.max(-10, Math.min(10, v));
      rows.push({ ply: m.ply, eval: v, raw: s });
    }
    return rows;
  }, [analysis]);

  return (
    <div className="h-full">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart
          data={data}
          margin={{ top: 10, right: 10, left: 0, bottom: 0 }}
          onClick={(e: any) => {
            if (e && typeof e.activeLabel === "number") onSelectPly(e.activeLabel);
            else if (e && e.activePayload?.[0]?.payload?.ply != null)
              onSelectPly(e.activePayload[0].payload.ply);
          }}
        >
          <defs>
            <linearGradient id="evalPos" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#ffffff" stopOpacity={0.6} />
              <stop offset="100%" stopColor="#ffffff" stopOpacity={0.0} />
            </linearGradient>
            <linearGradient id="evalNeg" x1="0" y1="1" x2="0" y2="0">
              <stop offset="0%" stopColor="#0b0d10" stopOpacity={0.9} />
              <stop offset="100%" stopColor="#0b0d10" stopOpacity={0.0} />
            </linearGradient>
          </defs>
          <XAxis
            dataKey="ply"
            tick={{ fill: "#8a95a7", fontSize: 10 }}
            axisLine={{ stroke: "#2d3644" }}
            tickLine={false}
          />
          <YAxis
            domain={[-10, 10]}
            tick={{ fill: "#8a95a7", fontSize: 10 }}
            axisLine={{ stroke: "#2d3644" }}
            tickLine={false}
            width={28}
          />
          <ReferenceLine y={0} stroke="#3d4858" strokeDasharray="3 3" />
          {selectedPly > 0 && (
            <ReferenceLine x={selectedPly} stroke="#66d08f" strokeDasharray="2 2" />
          )}
          <Tooltip
            contentStyle={{
              background: "#11141a",
              border: "1px solid #2d3644",
              borderRadius: 8,
              fontSize: 12,
            }}
            labelFormatter={(ply: number) => `Ply ${ply}`}
            formatter={(_val: any, _k: any, p: any) => [
              formatEval(p.payload.raw),
              "eval",
            ]}
          />
          <Area
            type="monotone"
            dataKey="eval"
            stroke="#d9dee5"
            strokeWidth={1.5}
            fill="url(#evalPos)"
            isAnimationActive={false}
            dot={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
