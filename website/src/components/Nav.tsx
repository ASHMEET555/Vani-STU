import { Link } from 'react-router-dom'
import { GITHUB_URL } from '../lib/brief'

export default function Nav() {
  return (
    <header className="sticky top-0 z-50 w-full border-b border-line bg-canvas/90 backdrop-blur-md">
      <nav
        aria-label="Primary"
        className="mx-auto flex w-full max-w-6xl flex-wrap items-center gap-x-5 gap-y-2 px-5 py-3.5 sm:px-8"
      >
        <Link
          to="/"
          data-testid="nav-logo"
          className="mr-auto flex items-baseline gap-2 text-[17px] font-semibold tracking-tight text-ink transition-colors hover:text-sage-deep"
        >
          VaniSTU
          <span className="hidden font-mono text-[10px] uppercase tracking-[0.18em] text-ink-faint sm:inline">
            spectral turn-taking
          </span>
        </Link>

        <Link
          to="/#problem"
          data-testid="nav-problem"
          className="text-sm text-ink-muted transition-colors hover:text-sage-deep"
        >
          Problem
        </Link>
        <Link
          to="/examples"
          data-testid="nav-examples"
          className="text-sm text-ink-muted transition-colors hover:text-sage-deep"
        >
          Examples
        </Link>
        <Link
          to="/examples#limitations"
          data-testid="nav-limitations"
          className="hidden text-sm text-ink-muted transition-colors hover:text-sage-deep sm:inline"
        >
          Limitations
        </Link>
        <a
          href={GITHUB_URL}
          target="_blank"
          rel="noreferrer noopener"
          data-testid="nav-github"
          className="text-sm text-sage-deep underline decoration-line-strong decoration-1 underline-offset-4 transition-colors hover:decoration-sage"
        >
          GitHub
        </a>
        <span
          data-testid="nav-replay-badge"
          className="rounded-full border border-line-strong px-2.5 py-1 font-mono text-[10px] uppercase tracking-[0.16em] text-ink-muted"
        >
          Replay mode
        </span>
        <span className="hidden rounded-full bg-mist px-2.5 py-1 font-mono text-[10px] uppercase tracking-[0.16em] text-pass-ink md:inline">
          Gnani.ai Challenge 2026
        </span>
      </nav>
    </header>
  )
}
