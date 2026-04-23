import type { EvalScore } from "./api";

/** Format eval as "+1.32" / "-0.04" / "M4" / "-M2". */
export function formatEval(s: EvalScore | null | undefined): string {
  if (!s) return "—";
  if (s.mate != null) {
    return (s.mate > 0 ? "M" : "-M") + Math.abs(s.mate);
  }
  if (s.cp == null) return "—";
  const v = s.cp / 100;
  const sign = v > 0 ? "+" : v < 0 ? "" : "+";
  return sign + v.toFixed(2);
}

/** A number in [-1,1] describing how white-favorable the eval is (for bar rendering). */
export function evalToBarFraction(s: EvalScore | null | undefined): number {
  if (!s) return 0;
  if (s.mate != null) return s.mate > 0 ? 1 : -1;
  if (s.cp == null) return 0;
  // Smooth compression: tanh-ish
  const x = s.cp / 100;
  return Math.max(-1, Math.min(1, Math.tanh(x / 4)));
}

export function relativeDate(iso: string): string {
  const d = new Date(iso);
  const diff = (Date.now() - d.getTime()) / 1000;
  if (diff < 60) return `${Math.floor(diff)}s ago`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  if (diff < 86400 * 14) return `${Math.floor(diff / 86400)}d ago`;
  return d.toLocaleDateString();
}

export function pairLabel(white: string | null, black: string | null): string {
  return `${white ?? "?"} vs ${black ?? "?"}`;
}
