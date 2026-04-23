import clsx from "clsx";
import { useEffect, useRef } from "react";
import type { GameAnalysis } from "../lib/api";

interface Props {
  analysis: GameAnalysis;
  selectedPly: number;
  onSelect: (ply: number) => void;
}

export default function MoveList({ analysis, selectedPly, onSelect }: Props) {
  const rows: { moveNo: number; white?: typeof analysis.moves[number]; black?: typeof analysis.moves[number] }[] = [];
  for (const mv of analysis.moves) {
    const moveNo = Math.ceil(mv.ply / 2);
    if (mv.white_moved) rows.push({ moveNo, white: mv });
    else {
      const last = rows[rows.length - 1];
      if (last && last.moveNo === moveNo && !last.black) last.black = mv;
      else rows.push({ moveNo, black: mv });
    }
  }

  const containerRef = useRef<HTMLDivElement | null>(null);
  const activeRef = useRef<HTMLButtonElement | null>(null);
  useEffect(() => {
    activeRef.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [selectedPly]);

  return (
    <div ref={containerRef} className="move-list overflow-y-auto h-full pr-1">
      <table className="w-full text-sm">
        <tbody>
          {rows.map((r) => (
            <tr key={r.moveNo} className="align-top">
              <td className="text-ink-500 font-mono text-xs w-8 py-1 pr-2 text-right">
                {r.moveNo}.
              </td>
              <td className="py-0.5 pr-1 w-1/2">
                {r.white && (
                  <MoveCell
                    label={r.white.san}
                    classification={r.white.classification}
                    active={selectedPly === r.white.ply}
                    onClick={() => onSelect(r.white!.ply)}
                    cpLoss={r.white.cp_loss}
                    refCallback={(el) => {
                      if (selectedPly === r.white!.ply) activeRef.current = el;
                    }}
                  />
                )}
              </td>
              <td className="py-0.5 pl-1 w-1/2">
                {r.black && (
                  <MoveCell
                    label={r.black.san}
                    classification={r.black.classification}
                    active={selectedPly === r.black.ply}
                    onClick={() => onSelect(r.black!.ply)}
                    cpLoss={r.black.cp_loss}
                    refCallback={(el) => {
                      if (selectedPly === r.black!.ply) activeRef.current = el;
                    }}
                  />
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function MoveCell({
  label,
  classification,
  active,
  onClick,
  cpLoss,
  refCallback,
}: {
  label: string;
  classification: string;
  active: boolean;
  onClick: () => void;
  cpLoss: number;
  refCallback: (el: HTMLButtonElement | null) => void;
}) {
  return (
    <button
      ref={refCallback}
      onClick={onClick}
      className={clsx(
        "w-full flex items-center gap-2 px-2 py-1 rounded text-left transition",
        active ? "bg-ink-700 text-white" : "hover:bg-ink-800 text-ink-200",
      )}
    >
      <span className="font-mono font-medium">{label}</span>
      <span
        className={clsx(
          "classification-pill ml-auto text-[10px]",
          `cls-${classification}`,
        )}
        title={classification}
      >
        {shortClass(classification)}
      </span>
    </button>
  );
}

function shortClass(c: string): string {
  switch (c) {
    case "book":
      return "book";
    case "best":
      return "best";
    case "excellent":
      return "exc";
    case "good":
      return "good";
    case "inaccuracy":
      return "?!";
    case "mistake":
      return "?";
    case "blunder":
      return "??";
    default:
      return c;
  }
}
