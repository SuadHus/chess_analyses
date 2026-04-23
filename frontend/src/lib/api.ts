export type Classification =
  | "book"
  | "best"
  | "excellent"
  | "good"
  | "inaccuracy"
  | "mistake"
  | "blunder";

export interface EvalScore {
  cp: number | null;
  mate: number | null;
}

export interface PVLine {
  line_san: string[];
  line_uci: string[];
  eval: EvalScore;
}

export interface MoveAnalysis {
  ply: number;
  san: string;
  uci: string;
  fen_before: string;
  fen_after: string;
  white_moved: boolean;
  eval_before: EvalScore;
  eval_after: EvalScore;
  best_move_san: string | null;
  best_move_uci: string | null;
  cp_loss: number;
  classification: Classification;
  pv: PVLine[];
}

export interface KeyMoment {
  ply: number;
  reason: string;
  cp_swing: number;
  san: string;
}

export interface GameAnalysis {
  headers: Record<string, string>;
  result: string;
  opening: { eco: string; name: string; book_ply: number } | null;
  accuracy: { white: number; black: number };
  moves: MoveAnalysis[];
  key_moments: KeyMoment[];
  depth: number;
  preset: string;
}

export interface GameRecord {
  id: string;
  source_url: string | null;
  pgn: string;
  white: string | null;
  black: string | null;
  white_rating: number | null;
  black_rating: number | null;
  result: string | null;
  time_control: string | null;
  eco: string | null;
  opening_name: string | null;
  depth: number;
  accuracy_white: number | null;
  accuracy_black: number | null;
  created_at: string;
  analysis: GameAnalysis;
}

export interface GameSummary {
  id: string;
  white: string | null;
  black: string | null;
  white_rating: number | null;
  black_rating: number | null;
  result: string | null;
  opening_name: string | null;
  eco: string | null;
  accuracy_white: number | null;
  accuracy_black: number | null;
  depth: number;
  created_at: string;
}

export interface AnalyzeResponse {
  job_id: string | null;
  cached: boolean;
  game_id: string | null;
}

export async function analyze(body: {
  url?: string;
  pgn?: string;
  depth: "fast" | "balanced" | "deep";
}): Promise<AnalyzeResponse> {
  const r = await fetch("/api/analyze", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) {
    const text = await r.text();
    throw new Error(parseError(text, r.status));
  }
  return r.json();
}

export async function listGames(): Promise<GameSummary[]> {
  const r = await fetch("/api/games");
  if (!r.ok) throw new Error("failed to list games");
  return r.json();
}

export async function getGame(id: string): Promise<GameRecord> {
  const r = await fetch(`/api/games/${id}`);
  if (!r.ok) throw new Error("game not found");
  return r.json();
}

function parseError(text: string, status: number): string {
  try {
    const j = JSON.parse(text);
    return j.detail ?? `request failed (${status})`;
  } catch {
    return `request failed (${status})`;
  }
}
