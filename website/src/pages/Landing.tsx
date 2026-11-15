import { Link } from 'react-router-dom'
import PhoneDemo from '../components/PhoneDemo'
import Disclosure from '../components/Disclosure'
import MetricCard from '../components/MetricCard'
import { copyText, useBrief, type CopyFile, type MetricsBrief, type ScenarioMap } from '../lib/brief'
import { count, numeric, pct, raw, seconds } from '../lib/format'

export default function Landing() {
  const { data: copy } = useBrief<CopyFile>('copy.json')
  const { data: scenarios } = useBrief<ScenarioMap>('03_scenarios.json')
  const { data: metrics } = useBrief<MetricsBrief>('02_metrics.json')

  const v2 = metrics?.phase5_system_comparison_v2_recommended
  const b0 = v2?.systems.B0
  const vanistu = v2?.systems.VaniSTU
  const pauseScenario = scenarios?.pause_1p1s

  return (
    <div className="mx-auto w-full max-w-6xl px-5 sm:px-8">
      {/* ---------------------------------------------------------------- hero */}
      <section className="grid gap-10 pb-14 pt-12 lg:grid-cols-[minmax(0,0.95fr)_minmax(0,1.05fr)] lg:items-start lg:gap-12 lg:pt-16">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-ink-faint">
            {copyText(copy, 'credits.hackathon')} · {copyText(copy, 'credits.team')}
          </p>
          <h1 className="mt-4 text-4xl font-semibold leading-[1.08] tracking-tight text-ink sm:text-5xl">
            {copyText(copy, 'project.tagline')}
          </h1>
          <p className="mt-6 text-base leading-relaxed text-ink-muted" data-testid="hero-problem">
            {copyText(copy, 'hero.problem')}
          </p>
          <p className="mt-4 border-l-2 border-line-strong pl-4 text-sm leading-relaxed text-ink-muted">
            {copyText(copy, 'hero.dilemma')}
          </p>

          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Link
              to="/examples"
              data-testid="hero-examples-link"
              className="rounded-full bg-sage px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-sage-deep"
            >
              Numbers, scenarios and sources
            </Link>
            <a
              href="#problem"
              data-testid="hero-problem-link"
              className="rounded-full border border-line-strong px-5 py-2.5 text-sm text-ink transition-colors hover:border-sage"
            >
              Read the problem
            </a>
          </div>
        </div>

        <div className="lg:pt-2">
          {scenarios ? (
            <PhoneDemo scenarios={scenarios} metrics={metrics} />
          ) : (
            <div
              className="flex h-[420px] items-center justify-center rounded-2xl border border-line bg-panel text-sm text-ink-muted"
              data-testid="phone-demo-skeleton"
            >
              reading the scenario brief…
            </div>
          )}
        </div>
      </section>

      {/* ------------------------------------------------- problem / solution */}
      <section id="problem" className="scroll-mt-24 border-t border-line py-14">
        <div className="grid gap-10 md:grid-cols-2 md:gap-12">
          <div>
            <h2 className="text-2xl font-medium tracking-tight text-ink sm:text-3xl" data-testid="problem-heading">
              The problem
            </h2>
            <p className="mt-2 text-sm text-ink-muted">Two failure modes, both measured on 8 kHz telephony audio.</p>

            <article className="mt-6 rounded-xl border border-clay/40 bg-fail-surface p-5 text-fail-ink" data-testid="failure-mode-pause">
              <h3 className="text-base font-medium">1. {copyText(copy, 'failure.pause.title')}</h3>
              <p className="mt-2 text-sm leading-relaxed">{copyText(copy, 'failure.pause.mechanism')}</p>
              <p className="mt-3 rounded-lg border border-clay/30 bg-canvas/70 p-3 text-[13px] leading-snug text-ink">
                <span className="font-mono text-[10px] uppercase tracking-[0.14em] text-fail-ink/80">Example phrase</span>
                <span className="mt-1 block">{copyText(copy, 'failure.pause.phrase')}</span>
              </p>
              <p className="mt-3 text-sm leading-relaxed">{copyText(copy, 'failure.pause.b0')}</p>
            </article>

            <article className="mt-4 rounded-xl border border-clay/40 bg-fail-surface p-5 text-fail-ink" data-testid="failure-mode-bargein">
              <h3 className="text-base font-medium">2. {copyText(copy, 'failure.bargein.title')}</h3>
              <p className="mt-2 text-sm leading-relaxed">{copyText(copy, 'failure.bargein.phrase')}</p>
              <p className="mt-3 text-sm leading-relaxed">{copyText(copy, 'failure.bargein.b0')}</p>
            </article>
          </div>

          <div>
            <h2 className="text-2xl font-medium tracking-tight text-ink sm:text-3xl" data-testid="solution-heading">
              What we built
            </h2>
            <p className="mt-2 text-sm text-ink-muted">
              Three parts running beside the recogniser, on the raw audio, touching nothing upstream.
            </p>
            <p className="mt-4 text-sm leading-relaxed text-ink-muted" data-testid="solution-intro">
              {copyText(copy, 'hero.solution')}
            </p>

            <ol className="mt-6 space-y-4">
              <li className="rounded-xl border border-sage/40 bg-pass-surface p-5 text-pass-ink" data-testid="architecture-stu">
                <h3 className="text-base font-medium">1. Acoustic spectral filter (STU)</h3>
                <p className="mt-2 text-sm leading-relaxed">{copyText(copy, 'arch.stu')}</p>
                <p className="mt-3 font-mono text-[11px]">
                  {metrics ? numeric(metrics.model_architecture.total_parameters) : '…'} parameters ·{' '}
                  {metrics?.model_architecture.layers.length ?? '…'} layers · 24 fixed Hankel filters · window{' '}
                  {metrics?.model_architecture.layers[0]?.L ?? '…'} frames
                  <span className="mt-1 block opacity-80">
                    source {metrics?.model_architecture.source_file ?? 'not available'}
                  </span>
                </p>
              </li>

              <li className="rounded-xl border border-sage/40 bg-pass-surface p-5 text-pass-ink" data-testid="architecture-rules">
                <h3 className="text-base font-medium">2. Connective text rules and the 2.0 s merge window</h3>
                <p className="mt-2 text-sm leading-relaxed">{copyText(copy, 'arch.rules')}</p>
                <p className="mt-2 text-sm leading-relaxed">{copyText(copy, 'arch.merge')}</p>
              </li>

              <li className="rounded-xl border border-sage/40 bg-pass-surface p-5 text-pass-ink" data-testid="architecture-gatekeeper">
                <h3 className="text-base font-medium">3. Duplex gatekeeper</h3>
                <p className="mt-2 text-sm leading-relaxed">{copyText(copy, 'arch.gatekeeper')}</p>
              </li>
            </ol>

            {pauseScenario && (
              <p className="mt-5 text-sm leading-relaxed text-ink-muted" data-testid="pause-walkthrough">
                In plain terms, for the recorded 1.1 s thinking pause: the caller says “Maine password reset request dali
                thi <em>to</em>”, stops, and {copyText(copy, 'failure.pause.vanistu')} The clip is{' '}
                <span className="font-mono text-xs">{seconds(pauseScenario.duration_sec)}</span> long and the merged turn
                fires once the caller finishes.
              </p>
            )}
          </div>
        </div>
      </section>

      {/* ------------------------------------------------------ honest summary */}
      <section className="border-t border-line py-14" data-testid="honest-summary">
        <h2 className="text-2xl font-medium tracking-tight text-ink sm:text-3xl">Honest summary</h2>
        <p className="mt-2 max-w-3xl text-sm text-ink-muted">
          The parts of the brief that argue against us, stated in its own words. The full numbers, definitions and
          sample sizes are on the examples page.
        </p>

        <div className="mt-6 grid gap-4 md:grid-cols-3">
          <div className="space-y-4 md:col-span-2">
            <Disclosure kind="gate" testId="disclosure-gate" />
            <Disclosure kind="scope" testId="disclosure-scope" />
          </div>

          {metrics && (
            <MetricCard
              id="mucs-accuracy"
              label="Real human speech frame accuracy"
              value={pct(metrics.real_mucs_results.speech_frame_accuracy)}
              definition={copyText(copy, 'honesty.real')}
              sampleSize={`${metrics.sample_sizes.real_human_mucs_evaluation.total_clips} clips · ${numeric(
                metrics.sample_sizes.real_human_mucs_evaluation.total_frames,
              )} frames · ${metrics.sample_sizes.real_human_mucs_evaluation.dataset}`}
              sourceFile={metrics.real_mucs_results.source_file}
              rawValue={raw(metrics.real_mucs_results.speech_frame_accuracy)}
              tone="fail"
            />
          )}
        </div>

        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {b0 && (
            <MetricCard
              id="b0-premature"
              label="B0 premature cut-off rate (thinking pauses)"
              value={pct(b0.premature_cutoff_rate)}
              definition={pauseScenario?.expected_behaviour.b0 ?? 'not available'}
              sampleSize={`${count(b0.premature_cutoffs, b0.total_pause_segments)} pause segments`}
              sourceFile={v2?.source_file ?? 'not available'}
              rawValue={raw(b0.premature_cutoff_rate)}
              tone="fail"
            />
          )}
          {vanistu && (
            <MetricCard
              id="vanistu-premature"
              label="VaniSTU premature cut-off rate (thinking pauses)"
              value={pct(vanistu.premature_cutoff_rate)}
              definition={pauseScenario?.expected_behaviour.vanistu ?? 'not available'}
              sampleSize={`${count(vanistu.premature_cutoffs, vanistu.total_pause_segments)} pause segments`}
              sourceFile={v2?.source_file ?? 'not available'}
              rawValue={raw(vanistu.premature_cutoff_rate)}
              tone="pass"
            />
          )}
          {vanistu && (
            <MetricCard
              id="vanistu-latency"
              label="VaniSTU median added latency"
              value={vanistu.median_added_latency_ms === null ? 'not reported' : `${vanistu.median_added_latency_ms.toFixed(1)}`}
              unit={vanistu.median_added_latency_ms === null ? '' : 'ms'}
              definition="Latency beyond the labelled turn end. The median is a ceiling effect: 0.0 ms means the decision lands on the labelled turn end."
              sampleSize={`${vanistu.total_turn_ends} turn ends`}
              sourceFile={v2?.source_file ?? 'not available'}
              rawValue={raw(vanistu.median_added_latency_ms)}
              tone="pass"
            />
          )}
        </div>

        <Link
          to="/examples"
          data-testid="honest-summary-examples-link"
          className="mt-6 inline-block text-sm text-sage-deep underline decoration-line-strong decoration-1 underline-offset-4 hover:decoration-sage"
        >
          Full numbers on the examples page, each with its definition and sample size →
        </Link>
      </section>
    </div>
  )
}
