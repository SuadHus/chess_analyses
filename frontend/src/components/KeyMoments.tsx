import clsx from "clsx";
import type { GameAnalysis, KeyMoment } from "../lib/api";

interface Props {
  analysis: GameAnalysis;
  onSelectPly: (ply: number) => void;
  selectedPly: number;
}

export default function KeyMoments({ analysis, onSelectPly, selectedPly }: Props) {
  const moments = analysis.key_moments;
  if (moments.length === 0) {
    return (
      <div className="text-ink-400 text-sm italic">
        No critical moments — a clean game.
      </div>
    );
  }
  return (
    <div className="flex gap-3 overflow-x-auto pb-2">
      {moments.map((m) => (
        <KeyMomentCard
          key={m.ply}
          moment={m}
          active={m.ply === selectedPly}
          onClick={() => onSelectPly(m.ply)}
        />
      ))}
    </div>
  );
}

function KeyMomentCard({
  moment,
  active,
  onClick,
}: {
  moment: KeyMoment;
  active: boolean;
  onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      className={clsx(
        "shrink-0 min-w-[180px] text-left p-3 rounded-lg border transition",
        active
          ? "border-accent-500 bg-accent-500/10"
          : "border-ink-700 hover:border-ink-500 bg-ink-900",
      )}
    >
      <div className="flex items-center justify-between">
        <span className="text-xs uppercase tracking-wider text-ink-400">
          Ply {moment.ply}
        </span>
        <span className={clsx("classification-pill", `cls-${moment.reason}`)}>
          {moment.reason}
        </span>
      </div>
      <div className="mt-1 font-mono text-sm">{moment.san}</div>
      <div className="text-xs text-red-300 mt-1">
        -{(moment.cp_swing / 100).toFixed(2)} cp
      </div>
    </button>
  );
}
