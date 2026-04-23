import { Link } from "react-router-dom";
import { PropsWithChildren } from "react";

export default function App({ children }: PropsWithChildren) {
  return (
    <div className="min-h-screen flex flex-col">
      <header className="sticky top-0 z-20 backdrop-blur bg-ink-950/80 border-b border-ink-800">
        <div className="max-w-7xl mx-auto px-6 h-14 flex items-center gap-3">
          <Link to="/" className="flex items-center gap-2 group">
            <LogoIcon />
            <span className="font-semibold tracking-tight group-hover:text-white">
              Chess Analyses
            </span>
          </Link>
          <div className="ml-auto text-xs text-ink-400 hidden sm:block">
            local · self-hosted
          </div>
        </div>
      </header>
      <main className="flex-1">{children}</main>
      <footer className="border-t border-ink-800 text-xs text-ink-400 py-4 text-center">
        Stockfish-powered · python-chess · made for your games
      </footer>
    </div>
  );
}

function LogoIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 64 64" fill="none" className="shrink-0">
      <rect width="64" height="64" rx="12" fill="#11141a" />
      <g transform="translate(10 6)">
        <path
          d="M22 4c-4 0-7 3-7 7 0 2 1 4 3 5l-2 4h-6l2 6h4l-2 14h16l-2-14h4l2-6h-6l-2-4c2-1 3-3 3-5 0-4-3-7-7-7z"
          fill="#66d08f"
        />
      </g>
    </svg>
  );
}
