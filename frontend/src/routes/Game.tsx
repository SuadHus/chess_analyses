import { useEffect, useMemo } from "react";
import { useParams, Link } from "react-router-dom";
import { Chessboard } from "react-chessboard";

import { getGame, GameRecord } from "../lib/api";
import { useGameStore } from "../store";
import EvalBar from "../components/EvalBar";
import MoveList from "../components/MoveList";
import EvalGraph from "../components/EvalGraph";
import MoveDetails from "../components/MoveDetails";
import KeyMoments from "../components/KeyMoments";
import { formatEval, pairLabel } from "../lib/format";
import clsx from "clsx";

const START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

export default function Game() {
  const { id } = useParams<{ id: string }>();
  const { game, selectedPly, setGame, setPly, nextPly, prevPly } = useGameStore();

  useEffect(() => {
    if (!id) return;
    getGame(id).then(setGame).catch(() => setGame(null));
  }, [id, setGame]);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (!game) return;
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.key === "ArrowRight") { e.preventDefault(); nextPly(); }
      else if (e.key === "ArrowLeft") { e.preventDefault(); prevPly(); }
      else if (e.key === "Home") { e.preventDefault(); setPly(0); }
      else if (e.key === "End") { e.preventDefault(); setPly(game.analysis.moves.length); }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [game, nextPly, prevPly, setPly]);

  const currentMove = useMemo(() => {
    if (!game || selectedPly === 0) return null;
    return game.analysis.moves[selectedPly - 1] ?? null;
  }, [game, selectedPly]);

  const fen = useMemo(() => {
    if (!game) return START_FEN;
    if (selectedPly === 0) return game.analysis.moves[0]?.fen_before ?? START_FEN;
    const m = game.analysis.moves[selectedPly - 1];
    return m?.fen_after ?? START_FEN;
  }, [game, selectedPly]);

  const evalScore = currentMove?.eval_after ?? { cp: 0, mate: null };

  if (!game) {
    return (
      <div className="max-w-7xl mx-auto px-6 py-10 text-ink-300">
        Loading game…
      </div>
    );
  }

  const bestMoveUci = currentMove?.best_move_uci;
  const customArrows: Array<[string, string, string?]> = bestMoveUci
    ? [[bestMoveUci.slice(0, 2), bestMoveUci.slice(2, 4), "#66d08f"]]
    : [];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6">
      <GameHeader game={game} />

      <div className="grid grid-cols-1 lg:grid-cols-[auto_1fr_22rem] gap-4 mt-4">
        {/* Left column: eval bar */}
        <div className="hidden lg:flex">
          <EvalBar score={evalScore} />
        </div>

        {/* Center: board + graph + key moments */}
        <div className="space-y-4">
          <div className="rounded-xl border border-ink-800 bg-ink-900/60 p-3 shadow-glow">
            <div className="aspect-square max-w-[640px] mx-auto">
              <Chessboard
                position={fen}
                boardOrientation="white"
                arePiecesDraggable={false}
                customBoardStyle={{ borderRadius: 8, boxShadow: "none" }}
                customDarkSquareStyle={{ backgroundColor: "#4b5563" }}
                customLightSquareStyle={{ backgroundColor: "#e5e7eb" }}
                customArrows={customArrows as any}
              />
            </div>
            <div className="mt-3 flex items-center gap-2 text-xs text-ink-400">
              <NavButton onClick={() => setPly(0)} title="Home">⏮</NavButton>
              <NavButton onClick={prevPly} title="Prev">◀</NavButton>
              <NavButton onClick={nextPly} title="Next">▶</NavButton>
              <NavButton onClick={() => setPly(game.analysis.moves.length)} title="End">⏭</NavButton>
              <span className="ml-3 font-mono">
                Ply {selectedPly}/{game.analysis.moves.length}
              </span>
              <span className="ml-auto font-mono">
                Eval {formatEval(evalScore)}
              </span>
            </div>
          </div>

          <div className="rounded-xl border border-ink-800 bg-ink-900/60 p-3 h-56">
            <div className="text-xs uppercase tracking-wider text-ink-400 mb-2 px-1">
              Evaluation over time
            </div>
            <div className="h-[calc(100%-1.5rem)]">
              <EvalGraph
                analysis={game.analysis}
                selectedPly={selectedPly}
                onSelectPly={setPly}
              />
            </div>
          </div>

          <div className="rounded-xl border border-ink-800 bg-ink-900/60 p-3">
            <div className="text-xs uppercase tracking-wider text-ink-400 mb-2 px-1">
              Key moments
            </div>
            <KeyMoments
              analysis={game.analysis}
              selectedPly={selectedPly}
              onSelectPly={setPly}
            />
          </div>
        </div>

        {/* Right column: move list + details */}
        <div className="space-y-4">
          <div className="rounded-xl border border-ink-800 bg-ink-900/60 p-3 h-[380px]">
            <div className="text-xs uppercase tracking-wider text-ink-400 mb-2 px-1">
              Moves
            </div>
            <MoveList
              analysis={game.analysis}
              selectedPly={selectedPly}
              onSelect={setPly}
            />
          </div>
          <div className="rounded-xl border border-ink-800 bg-ink-900/60 p-4">
            <MoveDetails move={currentMove} />
          </div>
        </div>
      </div>
    </div>
  );
}

function GameHeader({ game }: { game: GameRecord }) {
  const a = game.analysis;
  const result =
    game.result === "1-0"
      ? "White wins"
      : game.result === "0-1"
        ? "Black wins"
        : game.result === "1/2-1/2"
          ? "Draw"
          : "In progress";
  return (
    <div className="rounded-xl border border-ink-800 bg-ink-900/60 p-4 flex flex-wrap items-center gap-4">
      <Link to="/" className="text-ink-400 hover:text-white text-sm">← back</Link>
      <div>
        <div className="font-semibold text-lg">
          {pairLabel(game.white, game.black)}
        </div>
        <div className="text-xs text-ink-400 mt-0.5">
          {result}
          {a.opening && <> · {a.opening.eco} {a.opening.name}</>}
          {game.time_control && <> · {game.time_control}</>}
          {" · depth " + game.depth}
        </div>
      </div>
      <div className="ml-auto flex gap-4 text-right">
        <AccuracyStat label="White" value={a.accuracy.white} />
        <AccuracyStat label="Black" value={a.accuracy.black} />
      </div>
    </div>
  );
}

function AccuracyStat({ label, value }: { label: string; value: number }) {
  const color =
    value >= 90
      ? "text-emerald-400"
      : value >= 80
        ? "text-sky-400"
        : value >= 65
          ? "text-amber-400"
          : "text-red-400";
  return (
    <div>
      <div className="text-xs uppercase tracking-wider text-ink-400">
        {label} accuracy
      </div>
      <div className={clsx("font-mono text-xl font-semibold", color)}>
        {value.toFixed(1)}%
      </div>
    </div>
  );
}

function NavButton({
  onClick,
  children,
  title,
}: {
  onClick: () => void;
  children: React.ReactNode;
  title: string;
}) {
  return (
    <button
      onClick={onClick}
      title={title}
      className="w-8 h-8 flex items-center justify-center rounded-md bg-ink-800 hover:bg-ink-700 text-ink-200"
    >
      {children}
    </button>
  );
}
