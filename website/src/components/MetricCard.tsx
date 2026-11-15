interface MetricCardProps {
  id: string
  label: string
  value: string
  unit?: string
  definition: string
  sampleSize: string
  sourceFile: string
  rawValue?: string
  tone?: 'neutral' | 'pass' | 'fail'
}

const toneClasses: Record<NonNullable<MetricCardProps['tone']>, string> = {
  neutral: 'border-line bg-panel',
  pass: 'border-sage/50 bg-pass-surface',
  fail: 'border-clay/60 bg-fail-surface',
}

/**
 * Always shows value, unit, definition and sample size — the four things the brief
 * requires next to every number.
 */
export default function MetricCard({
  id,
  label,
  value,
  unit,
  definition,
  sampleSize,
  sourceFile,
  rawValue,
  tone = 'neutral',
}: MetricCardProps) {
  return (
    <article
      data-testid={`metric-card-${id}`}
      className={`rise flex h-full flex-col rounded-xl border p-5 ${toneClasses[tone]}`}
    >
      <p className="text-sm font-medium text-ink">{label}</p>
      <p className="mt-3 flex items-baseline gap-1.5">
        <span data-testid={`metric-val-${id}`} className="font-mono text-2xl font-medium tracking-tight text-ink">
          {value}
        </span>
        {unit && <span className="font-mono text-xs text-ink-muted">{unit}</span>}
      </p>
      {rawValue && (
        <p className="mt-1 font-mono text-[11px] text-ink-faint">
          in file: {rawValue}
        </p>
      )}
      <p className="mt-3 text-sm leading-relaxed text-ink-muted">{definition}</p>
      <dl className="mt-auto grid gap-1 pt-4 font-mono text-[11px] text-ink-faint">
        <div>
          <dt className="inline">sample size: </dt>
          <dd className="inline text-ink-muted">{sampleSize}</dd>
        </div>
        <div>
          <dt className="inline">source: </dt>
          <dd className="inline text-ink-muted">{sourceFile}</dd>
        </div>
      </dl>
    </article>
  )
}
