import { copyText, useBrief, type CopyFile, type MetricsBrief } from '../lib/brief'
import { pct } from '../lib/format'

type Kind = 'replay' | 'scope' | 'gate'

interface DisclosureProps {
  kind: Kind
  testId?: string
}

/**
 * One reusable notice for both pages. Every sentence is a claim boundary the brief
 * itself publishes (08_claims_and_honesty.md / 10_limitations_v2.md); the numbers come
 * from 02_metrics.json.
 */
export default function Disclosure({ kind, testId }: DisclosureProps) {
  const { data: copy } = useBrief<CopyFile>('copy.json')
  const { data: metrics } = useBrief<MetricsBrief>('02_metrics.json')
  const mucs = metrics?.real_mucs_results.speech_frame_accuracy
  const vanistu = metrics?.phase5_system_comparison_v2_recommended.systems.VaniSTU
  const b0 = metrics?.phase5_system_comparison_v2_recommended.systems.B0

  const tone =
    kind === 'gate'
      ? 'border-clay/60 bg-fail-surface text-fail-ink'
      : 'border-line bg-panel text-ink'

  return (
    <aside
      data-testid={testId ?? `disclosure-${kind}`}
      className={`rise rounded-xl border px-5 py-4 text-sm ${tone}`}
      aria-label={kind === 'replay' ? 'Replay notice' : 'Limitations notice'}
    >
      {kind === 'replay' && (
        <>
          <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-ink-faint">Recorded audio. Replay mode.</p>
          <p className="mt-2 text-ink-muted">
            Replay of recorded scenario audio. Not live. Every scenario output below is a logged replay result, and the
            site uses the words <em>replay</em> and <em>recorded</em> for it throughout.
          </p>
          <p className="mt-2 text-ink-muted">{copyText(copy, 'honesty.mode.framing')}</p>
        </>
      )}

      {kind === 'scope' && (
        <>
          <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-ink-faint">What this demo does not show</p>
          <p className="mt-2 text-ink-muted">{copyText(copy, 'honesty.gate')}</p>
          <p className="mt-2 text-ink-muted">
            Real human speech: raw STU frame accuracy is{' '}
            <span className="font-mono text-ink">{mucs === undefined ? '…' : pct(mucs)}</span>{' '}
            across {metrics?.sample_sizes.real_human_mucs_evaluation.total_clips ?? '…'} unscripted Hinglish clips.
          </p>
        </>
      )}

      {kind === 'gate' && (
        <>
          <p className="font-mono text-[11px] uppercase tracking-[0.18em]">Pre-registered gate: FAIL</p>
          <p className="mt-2">
            {copyText(copy, 'honesty.gate.framing')} Premature cut-offs fell from{' '}
            <span className="font-mono">{b0 ? pct(b0.premature_cutoff_rate) : '…'}</span> to{' '}
            <span className="font-mono">{vanistu ? pct(vanistu.premature_cutoff_rate) : '…'}</span>, which is a large
            reduction and not an elimination. Barge-in: {copyText(copy, 'honesty.bargein.framing')}
          </p>
        </>
      )}
    </aside>
  )
}
