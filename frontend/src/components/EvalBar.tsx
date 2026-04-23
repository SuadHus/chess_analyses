import { EvalScore } from "../lib/api";
import { evalToBarFraction, formatEval } from "../lib/format";

export default function EvalBar({ score }: { score: EvalScore | null | undefined }) {
  const frac = evalToBarFraction(score);
  // Map [-1,1] to [0,100] where 100 = all white, 0 = all black.
  const whitePct = Math.round(((frac + 1) / 2) * 100);
  return (
    <div className="flex flex-col items-center w-8 shrink-0">
      <div className="relative w-full flex-1 min-h-[280px] rounded-md overflow-hidden border border-ink-700 bg-black">
        <div
          className="absolute inset-x-0 bottom-0 bg-white transition-all"
          style={{ height: `${whitePct}%` }}
        />
        <div className="absolute inset-0 flex items-center justify-center text-[11px] font-mono tracking-tight">
          <span className="px-1 rounded bg-black/40 text-white mix-blend-difference">
            {formatEval(score)}
          </span>
        </div>
      </div>
    </div>
  );
}
