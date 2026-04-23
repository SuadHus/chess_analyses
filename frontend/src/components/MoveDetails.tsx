import clsx from "clsx";
import type { MoveAnalysis } from "../lib/api";
import { formatEval } from "../lib/format";

export default function MoveDetails({ move }: { move: MoveAnalysis | null }) {
  if (!move) {
    return (
      <div className="text-ink-400 text-sm">
        Select a move to see analysis details.
      </div>
    );
  }
  const header = `${Math.ceil(move.ply / 2)}${move.white_moved ? "." : "..."} ${move.san}`;
  return (
    <div className="space-y-3 text-sm">
      <div className="flex items-center gap-2">
        <span className="font-mono text-base">{header}</span>
        <span className={clsx("classification-pill", `cls-${move.classification}`)}>
          {move.classification}
        </span>
        {move.cp_loss > 0 && (
          <span className="text-xs text-ink-400 ml-auto">
            -{(move.cp_loss / 100).toFixed(2)} cp
          </span>
        )}
      </div>

      <div className="flex gap-3 text-xs text-ink-400">
        <div>
          before <span className="font-mono text-ink-200">{formatEval(move.eval_before)}</span>
        </div>
        <div>
          after <span className="font-mono text-ink-200">{formatEval(move.eval_after)}</span>
        </div>
        {move.best_move_san && (
          <div>
            engine best <span className="font-mono text-ink-100">{move.best_move_san}</span>
          </div>
        )}
      </div>

      {move.pv.length > 0 && (
        <div className="pt-2 border-t border-ink-800">
          <div className="text-xs uppercase tracking-wider text-ink-400 mb-2">
            Top engine lines
          </div>
          <ol className="space-y-1.5">
            {move.pv.map((line, i) => (
              <li
                key={i}
                className="flex gap-3 items-start text-xs"
              >
                <span className="text-ink-500 font-mono shrink-0 w-6">
                  {i + 1}.
                </span>
                <span className="font-mono text-ink-200 shrink-0 w-14">
                  {formatEval(line.eval)}
                </span>
                <span className="font-mono text-ink-300 leading-relaxed truncate">
                  {formatPVLine(line.line_san, move.white_moved)}
                </span>
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}

function formatPVLine(san: string[], whiteMovedFirst: boolean): string {
  // Render SAN list with move numbers starting appropriately.
  // `whiteMovedFirst` here refers to whose turn it WAS when the PV started.
  const out: string[] = [];
  let turnWhite = whiteMovedFirst;
  let moveNo = 1;
  for (let i = 0; i < san.length; i++) {
    if (turnWhite) {
      out.push(`${moveNo}.${san[i]}`);
    } else {
      out.push(san[i]);
      moveNo++;
    }
    turnWhite = !turnWhite;
  }
  return out.join(" ");
}
