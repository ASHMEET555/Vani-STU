import type { LimitationsFile } from '../lib/brief'

interface LimitationsProps {
  limitations?: LimitationsFile
  loading: boolean
}

/** Every item from 10_limitations_v2.md, always visible — never behind an accordion. */
export default function Limitations({ limitations, loading }: LimitationsProps) {
  return (
    <div data-testid="limitations-list">
      <p className="font-mono text-[11px] text-ink-faint">
        source: {limitations?.source ?? 'website_brief/10_limitations_v2.md'} · {limitations?.items.length ?? 0} items,
        all shown in full
      </p>

      {loading && !limitations && <p className="mt-4 text-sm text-ink-muted">reading the limitations file…</p>}

      <ol className="mt-5 space-y-5">
        {(limitations?.items ?? []).map((item, index) => (
          <li
            key={item.id}
            data-testid={`limitation-item-${index + 1}`}
            className="rise rounded-xl border border-line bg-panel p-5"
          >
            <h3 className="text-base font-medium text-ink">{item.title}</h3>
            <dl className="mt-3 space-y-2 text-sm leading-relaxed">
              {item.bullets.map((bullet) => (
                <div key={bullet.label}>
                  <dt className="font-mono text-[10px] uppercase tracking-[0.14em] text-ink-faint">{bullet.label}</dt>
                  <dd className="mt-0.5 text-ink-muted">{bullet.text}</dd>
                </div>
              ))}
            </dl>
          </li>
        ))}
      </ol>
    </div>
  )
}
