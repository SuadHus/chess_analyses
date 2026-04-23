import { FormEvent, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import clsx from "clsx";

import { analyze, listGames } from "../lib/api";
import type { GameSummary } from "../lib/api";
import { pairLabel, relativeDate } from "../lib/format";
import { subscribeToJob } from "../lib/sse";

type Tab = "url" | "pgn";
type Depth = "fast" | "balanced" | "deep";

const depthDescriptions: Record<Depth, { label: string; blurb: string; approx: string }> = {
  fast: { label: "Fast", blurb: "Quick skim of the game.", approx: "~40 s" },
  balanced: { label: "Balanced", blurb: "Good depth, short wait.", approx: "~2 min" },
  deep: { label: "Deep", blurb: "Strong engine analysis.", approx: "~8 min" },
};

export default function Landing() {
  const nav = useNavigate();
  const [tab, setTab] = useState<Tab>("url");
  const [url, setUrl] = useState("");
  const [pgn, setPgn] = useState("");
  const [depth, setDepth] = useState<Depth>("balanced");
  const [error, setError] = useState<string | null>(null);

  const [games, setGames] = useState<GameSummary[]>([]);
  useEffect(() => {
    listGames()
      .then(setGames)
      .catch(() => void 0);
  }, []);

  const [progress, setProgress] = useState<{
    total: number;
    ply: number;
    active: boolean;
  } | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    const payload =
      tab === "url"
        ? { url: url.trim(), depth }
        : { pgn: pgn.trim(), depth };
    if (tab === "url" && !payload.url) {
      setError("Enter a chess.com game URL.");
      return;
    }
    if (tab === "pgn" && !payload.pgn) {
      setError("Paste a PGN.");
      return;
    }
    setSubmitting(true);
    try {
      const resp = await analyze(payload);
      if (resp.cached && resp.game_id) {
        nav(`/game/${resp.game_id}`);
        return;
      }
      if (!resp.job_id) {
        setError("No job started.");
        setSubmitting(false);
        return;
      }

      setProgress({ total: 0, ply: 0, active: true });
      setSubmitting(false);
      const unsub = subscribeToJob(resp.job_id, (name, data) => {
        if (name === "start") {
          setProgress({ total: data.total, ply: 0, active: true });
        } else if (name === "move_progress") {
          setProgress({ total: data.total, ply: data.ply, active: true });
        } else if (name === "complete") {
          unsub();
          setProgress(null);
          if (data?.game_id) nav(`/game/${data.game_id}`);
        } else if (name === "error") {
          unsub();
          setProgress(null);
          setError(data?.message ?? "analysis error");
        }
      });
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "failed";
      setError(msg);
      setSubmitting(false);
    }
  }

  const busy = submitting || !!progress;

  return (
    <div className="max-w-5xl mx-auto px-6 py-10 sm:py-16">
      <section className="text-center mb-10">
        <h1 className="text-4xl sm:text-5xl font-bold tracking-tight bg-gradient-to-br from-white via-ink-100 to-accent-500 bg-clip-text text-transparent">
          Understand every move of your game
        </h1>
        <p className="mt-4 text-ink-300 max-w-2xl mx-auto">
          Paste a chess.com game link and get a deep, move-by-move analysis — evals, best moves, key moments, and accuracy scores, powered by Stockfish.
        </p>
      </section>

      <form
        onSubmit={submit}
        className="rounded-2xl border border-ink-800 bg-ink-900/60 backdrop-blur p-5 sm:p-7 shadow-glow"
      >
        <div className="flex gap-2 mb-4">
          <TabButton active={tab === "url"} onClick={() => setTab("url")}>
            chess.com URL
          </TabButton>
          <TabButton active={tab === "pgn"} onClick={() => setTab("pgn")}>
            Paste PGN
          </TabButton>
        </div>

        {tab === "url" ? (
          <input
            type="text"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="https://www.chess.com/game/live/123456789"
            className="w-full bg-ink-950 border border-ink-700 focus:border-accent-500 focus:ring-0 rounded-lg px-4 py-3 outline-none placeholder:text-ink-500 font-mono text-sm"
            disabled={busy}
          />
        ) : (
          <textarea
            value={pgn}
            onChange={(e) => setPgn(e.target.value)}
            placeholder={`[Event "..."]\n[White "..."]\n[Black "..."]\n...\n\n1. e4 e5 2. Nf3 Nc6 ...`}
            rows={8}
            className="w-full bg-ink-950 border border-ink-700 focus:border-accent-500 rounded-lg px-4 py-3 outline-none placeholder:text-ink-500 font-mono text-xs"
            disabled={busy}
          />
        )}

        <div className="mt-5">
          <label className="block text-xs uppercase tracking-wide text-ink-400 mb-2">
            Depth
          </label>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
            {(Object.keys(depthDescriptions) as Depth[]).map((d) => (
              <button
                type="button"
                key={d}
                onClick={() => setDepth(d)}
                className={clsx(
                  "text-left p-3 rounded-lg border transition",
                  depth === d
                    ? "border-accent-500 bg-accent-500/10"
                    : "border-ink-700 hover:border-ink-500 bg-ink-900",
                )}
                disabled={busy}
              >
                <div className="flex items-baseline justify-between">
                  <span className="font-medium">{depthDescriptions[d].label}</span>
                  <span className="text-xs text-ink-400">{depthDescriptions[d].approx}</span>
                </div>
                <div className="text-xs text-ink-400 mt-1">{depthDescriptions[d].blurb}</div>
              </button>
            ))}
          </div>
        </div>

        <div className="mt-6 flex items-center gap-3">
          <button
            type="submit"
            disabled={busy}
            className="px-5 py-2.5 bg-accent-500 hover:bg-accent-600 disabled:opacity-50 disabled:cursor-not-allowed text-ink-950 font-medium rounded-lg transition inline-flex items-center gap-2"
          >
            {busy && <Spinner />}
            {submitting ? "Submitting…" : progress ? "Analyzing…" : "Analyze game"}
          </button>
        </div>

        {error && (
          <div className="mt-4 p-3 rounded-lg border border-red-500/40 bg-red-500/10 text-red-200 text-sm">
            <div className="font-medium text-red-300 mb-0.5">Analysis failed</div>
            <div className="text-red-200/90 break-words">{error}</div>
          </div>
        )}

        {progress && (
          <div className="mt-5">
            <div className="flex justify-between text-xs text-ink-300 mb-1">
              <span>Analyzing move {progress.ply}{progress.total ? ` / ${progress.total}` : ""}</span>
              <span>{progress.total ? `${Math.round((progress.ply / progress.total) * 100)}%` : "starting…"}</span>
            </div>
            <div className="h-2 bg-ink-800 rounded-full overflow-hidden">
              <div
                className="h-full bg-accent-500 transition-all"
                style={{
                  width: progress.total ? `${(progress.ply / progress.total) * 100}%` : "4%",
                }}
              />
            </div>
          </div>
        )}
      </form>

      <section className="mt-12">
        <h2 className="text-sm uppercase tracking-wider text-ink-400 mb-3">Recent analyses</h2>
        {games.length === 0 ? (
          <div className="text-ink-400 text-sm italic">No analyses yet. Your first one will show up here.</div>
        ) : (
          <ul className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {games.map((g) => (
              <li key={g.id}>
                <a
                  href={`/game/${g.id}`}
                  className="block p-4 rounded-xl border border-ink-800 bg-ink-900/60 hover:border-ink-600 hover:bg-ink-900 transition"
                >
                  <div className="flex items-center justify-between">
                    <div className="font-medium text-ink-100">
                      {pairLabel(g.white, g.black)}
                    </div>
                    <ResultBadge result={g.result} />
                  </div>
                  <div className="mt-1 text-xs text-ink-400 flex gap-3">
                    {g.opening_name && <span>{g.opening_name}</span>}
                    <span className="ml-auto">{relativeDate(g.created_at)}</span>
                  </div>
                  {(g.accuracy_white != null || g.accuracy_black != null) && (
                    <div className="mt-2 flex items-center gap-4 text-xs">
                      <AccuracyChip label="W" value={g.accuracy_white} />
                      <AccuracyChip label="B" value={g.accuracy_black} />
                    </div>
                  )}
                </a>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function Spinner() {
  return (
    <svg
      className="animate-spin h-4 w-4 text-ink-950"
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="10" stroke="currentColor" strokeOpacity="0.25" strokeWidth="4" />
      <path
        d="M4 12a8 8 0 018-8"
        stroke="currentColor"
        strokeWidth="4"
        strokeLinecap="round"
      />
    </svg>
  );
}

function TabButton({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={clsx(
        "px-3 py-1.5 rounded-md text-sm font-medium transition",
        active ? "bg-ink-700 text-white" : "text-ink-300 hover:text-white",
      )}
    >
      {children}
    </button>
  );
}

function ResultBadge({ result }: { result: string | null }) {
  if (!result || result === "*") return null;
  const label =
    result === "1-0" ? "White" : result === "0-1" ? "Black" : "Draw";
  const color =
    result === "1-0"
      ? "bg-ink-100 text-ink-950"
      : result === "0-1"
        ? "bg-ink-800 text-ink-100 border border-ink-600"
        : "bg-ink-700 text-ink-200";
  return (
    <span className={clsx("text-[10px] px-2 py-0.5 rounded-full font-semibold", color)}>
      {label}
    </span>
  );
}

function AccuracyChip({ label, value }: { label: string; value: number | null }) {
  if (value == null) return null;
  const color =
    value >= 90
      ? "text-emerald-300"
      : value >= 80
        ? "text-sky-300"
        : value >= 65
          ? "text-amber-300"
          : "text-red-300";
  return (
    <span className="text-ink-400">
      {label}{" "}
      <span className={clsx("font-mono", color)}>{value.toFixed(1)}%</span>
    </span>
  );
}
