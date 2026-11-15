interface MetricCardProps {
  id: string
  label: string
  value: string
  unit?: string
  counts?: string
  definition?: string
  sampleSize?: string
  rawValue?: string
  tone?: 'neutral' | 'pass' | 'fail'
}

export default function MetricCard({
  id,
  label,
  value,
  unit,
  counts,
}: MetricCardProps) {
  return (
    <article
      data-testid={`metric-card-${id}`}
      className="flex h-full flex-col justify-between rounded-xl border border-line bg-[#E4DFD6] p-4 transition-colors hover:bg-[#D8D1C5]"
    >
      <p className="text-xs font-medium text-[#4A4640]">{label}</p>
      <div className="my-2 flex items-baseline gap-1">
        <span data-testid={`metric-val-${id}`} className="font-mono text-2xl font-semibold tracking-tight text-[#2B2A28]">
          {value}
        </span>
        {unit && <span className="font-mono text-xs text-[#4A4640]">{unit}</span>}
      </div>
      {counts && <p className="font-mono text-[11px] text-[#4A4640]">{counts}</p>}
    </article>
  )
}
