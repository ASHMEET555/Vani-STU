import type { MetricsBrief, Scenario } from '../lib/brief'
import { ms } from '../lib/format'

interface OutcomeCardProps {
  system: 'B0' | 'VaniSTU'
  scenario: Scenario
  metrics?: MetricsBrief
}

const CONFIG = {
  B0: {
    heading: 'B0 · baseline',
    subheading: '500 ms silence, no spectral filter',
    card: 'border-clay/60 bg-fail-surface text-fail-ink',
    badge: 'bg-clay text-white',
    rule: 'border-clay/40',
  },
  VaniSTU: {
    heading: 'VaniSTU',
    subheading: 'spectral filter + connective rules + 2.0 s merge window',
    card: 'border-sage/50 bg-pass-surface text-pass-ink',
    badge: 'bg-sage text-white',
    rule: 'border-sage/40',
  },
} as const

export default function OutcomeCard({ system, scenario, metrics }: OutcomeCardProps) {
  const config = CONFIG[system]
  const transitions = system === 'B0' ? scenario.event_timeline.b0_transitions : scenario.event_timeline.vanistu_transitions
  const expected = system === 'B0' ? scenario.expected_behaviour.b0 : scenario.expected_behaviour.vanistu
  const logged = system === 'B0' ? scenario.logged_outcomes.b0 : scenario.logged_outcomes.vanistu

  return (
    <article
      data-testid={`outcome-card-${system === 'B0' ? 'b0' : 'vanistu'}`}
      className={`flex h-full flex-col rounded-xl border p-5 ${config.card}`}
    >
      <header className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-sm font-medium">{config.heading}</p>
          <p className="font-mono text-[10px] uppercase tracking-[0.14em] opacity-80">{config.subheading}</p>
        </div>
        <span
          data-testid={`outcome-badge-${system === 'B0' ? 'b0' : 'vanistu'}`}
          className={`rounded-full px-2.5 py-1 font-mono text-[10px] uppercase tracking-[0.14em] ${config.badge}`}
        >
          Logged replay result
        </span>
      </header>

      <dl className="mt-4 space-y-3 text-sm">
        <div>
          <dt className="font-mono text-[10px] uppercase tracking-[0.14em] opacity-70">Expected behaviour</dt>
          <dd className="mt-1 leading-relaxed">{expected}</dd>
        </div>
        <div>
          <dt className="font-mono text-[10px] uppercase tracking-[0.14em] opacity-70">Logged outcome</dt>
          <dd className="mt-1 leading-relaxed">{logged}</dd>
        </div>
      </dl>

      <div className="mt-5">
        <p className="font-mono text-[10px] uppercase tracking-[0.14em] opacity-70">
          Event timeline ({transitions.length} transitions)
        </p>
        <ol className={`mt-2 flex-1 space-y-2 border-l pl-3 ${config.rule}`} data-testid={`outcome-timeline-${system === 'B0' ? 'b0' : 'vanistu'}`}>
          {transitions.map((transition) => (
            <li key={`${transition.time_ms}-${transition.action}-${transition.state}`} className="font-mono text-[11px] leading-relaxed">
              <span className="font-medium">{transition.time_sec.toFixed(2)} s</span> · {transition.state} ·{' '}
              {transition.action}
              {transition.tts_speed !== undefined && <> · tts {transition.tts_speed.toFixed(2)}×</>}
              {transition.transcript && <span className="block opacity-80">“{transition.transcript}”</span>}
            </li>
          ))}
        </ol>
      </div>

      {system === 'VaniSTU' && metrics && (
        <p className="mt-4 border-t border-sage/30 pt-3 font-mono text-[11px]">
          added latency on the test split: median {ms(metrics.phase5_system_comparison_v2_recommended.systems.VaniSTU.median_added_latency_ms)}
          {' · '}p90 {ms(metrics.phase5_system_comparison_v2_recommended.systems.VaniSTU.p90_added_latency_ms)}
          <span className="block mt-1 opacity-80">
            definition: latency beyond the labelled turn end · sample size {metrics.phase5_system_comparison_v2_recommended.systems.VaniSTU.total_turn_ends} turn ends · source {metrics.phase5_system_comparison_v2_recommended.source_file}
          </span>
        </p>
      )}
    </article>
  )
}
