import { Link } from 'react-router-dom'
import { GITHUB_URL, SOURCE_BRANCH_URL, copyText, useBrief, type CopyFile } from '../lib/brief'

interface FooterProps {
  /** Landing sends readers onward to the analysis; the analysis links back home. */
  variant: 'landing' | 'examples'
}

export default function Footer({ variant }: FooterProps) {
  const { data: copy } = useBrief<CopyFile>('copy.json')

  const models = ['models.stt', 'models.tts', 'models.llm'].map((key) => ({
    key,
    text: copyText(copy, key),
    origin: (copy?.entries.find((entry) => entry.key === key) as any)?.source ?? 'not available',
  }))
  const licences = ['credits.licence.code', 'credits.licence.esc50', 'credits.licence.bitext'].map((key) => ({
    key,
    text: copyText(copy, key),
  }))

  return (
    <footer className="mt-20 border-t border-line bg-panel" data-testid="site-footer">
      <div className="mx-auto grid w-full max-w-6xl gap-10 px-5 py-14 sm:px-8 md:grid-cols-2 lg:grid-cols-4">
        <div>
          <p className="text-lg font-semibold tracking-tight text-ink">{copyText(copy, 'project.name')}</p>
          <p className="mt-1 text-sm text-ink-muted">{copyText(copy, 'project.tagline')}</p>
          <p className="mt-4 text-sm text-ink-muted">{copyText(copy, 'credits.team')}</p>
          <p className="mt-1 text-sm text-ink-muted">{copyText(copy, 'credits.hackathon')}</p>
        </div>

        <div>
          <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-ink-faint">Models used</p>
          <ul className="mt-3 space-y-2 text-sm text-ink-muted">
            {models.map((model) => (
              <li key={model.key}>
                {model.text}
                <span className="mt-0.5 block font-mono text-[10px] text-ink-faint">{model.origin}</span>
              </li>
            ))}
          </ul>
        </div>

        <div>
          <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-ink-faint">Licences</p>
          <ul className="mt-3 space-y-2 text-sm text-ink-muted">
            {licences.map((licence) => (
              <li key={licence.key}>{licence.text}</li>
            ))}
            <li>Gnani.ai APIs — subject to the Gnani.ai Terms of Service</li>
          </ul>
        </div>

        <div>
          <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-ink-faint">Sources</p>
          <ul className="mt-3 space-y-2 text-sm">
            <li>
              <a
                href={SOURCE_BRANCH_URL}
                target="_blank"
                rel="noreferrer noopener"
                data-testid="footer-brief-link"
                className="text-sage-deep underline decoration-line-strong decoration-1 underline-offset-4 hover:decoration-sage"
              >
                website_brief/ on freeze-for-website
              </a>
            </li>
            <li>
              <a
                href={GITHUB_URL}
                target="_blank"
                rel="noreferrer noopener"
                className="text-sage-deep underline decoration-line-strong decoration-1 underline-offset-4 hover:decoration-sage"
              >
                Project repository
              </a>
            </li>
            <li>
              {variant === 'landing' ? (
                <Link
                  to="/examples"
                  data-testid="footer-examples-link"
                  className="text-sage-deep underline decoration-line-strong decoration-1 underline-offset-4 hover:decoration-sage"
                >
                  Examples &amp; analysis, with every number and its source
                </Link>
              ) : (
                <Link
                  to="/"
                  data-testid="footer-home-link"
                  className="text-sage-deep underline decoration-line-strong decoration-1 underline-offset-4 hover:decoration-sage"
                >
                  Back to the landing page
                </Link>
              )}
            </li>
          </ul>
          <p className="mt-4 text-xs text-ink-faint">
            Replay results only. No live-call accuracy is claimed anywhere on this site.
          </p>
        </div>
      </div>
    </footer>
  )
}
