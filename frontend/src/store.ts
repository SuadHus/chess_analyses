import { create } from "zustand";
import type { GameRecord } from "./lib/api";

interface GameState {
  game: GameRecord | null;
  selectedPly: number;           // 0 = starting position; 1..n = after ply n
  setGame: (g: GameRecord | null) => void;
  setPly: (p: number) => void;
  nextPly: () => void;
  prevPly: () => void;
}

export const useGameStore = create<GameState>((set, get) => ({
  game: null,
  selectedPly: 0,
  setGame: (g) => set({ game: g, selectedPly: g ? g.analysis.moves.length : 0 }),
  setPly: (p) => {
    const g = get().game;
    if (!g) return;
    const max = g.analysis.moves.length;
    set({ selectedPly: Math.max(0, Math.min(max, p)) });
  },
  nextPly: () => get().setPly(get().selectedPly + 1),
  prevPly: () => get().setPly(get().selectedPly - 1),
}));
