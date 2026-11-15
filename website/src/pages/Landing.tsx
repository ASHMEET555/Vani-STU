import { Link } from 'react-router-dom'
import PhoneDemo from '../components/PhoneDemo'
import { useBrief, type MetricsBrief, type ScenarioMap } from '../lib/brief'

export default function Landing() {
  const { data: scenarios } = useBrief<ScenarioMap>('03_scenarios.json')
  const { data: metrics } = useBrief<MetricsBrief>('02_metrics.json')

  return (
    <div className="mx-auto w-full max-w-6xl px-5 sm:px-8">
      {/* ---------------------------------------------------------------- hero */}
      <section className="grid gap-10 pb-10 pt-12 lg:grid-cols-[minmax(0,0.95fr)_minmax(0,1.05fr)] lg:items-start lg:gap-12 lg:pt-16">
        <div>
          <p className="font-mono text-xs uppercase tracking-widest text-[#4A4640]">
            Gnani Hackathon · Team VaniSTU
          </p>
          <h1 className="mt-4 text-4xl font-semibold leading-tight tracking-tight text-[#2B2A28] sm:text-5xl">
            Spectral Turn-Taking for Hinglish Phone Agents
          </h1>
          <p className="mt-4 text-[15px] leading-relaxed text-[#4A4640]" data-testid="hero-problem">
            Voice agents interrupt thinking pauses and cut off callers on telephony lines. VaniSTU uses spectral
            features and connective text rules to hold turns open without adding latency.
          </p>

          <p className="mt-3 font-mono text-xs text-[#635F58]" data-testid="hero-honest-line">
            Pause handling uses text rules. Real-speech results are limited.
          </p>

          <div className="mt-6 flex flex-wrap items-center gap-3">
            <Link
              to="/examples"
              data-testid="hero-examples-link"
              className="rounded-full bg-sage px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-sage-deep"
            >
              Numbers and scenarios
            </Link>
            <a
              href="#problem"
              data-testid="hero-problem-link"
              className="rounded-full border border-line-strong px-5 py-2.5 text-sm text-[#2B2A28] transition-colors hover:bg-hover"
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
      <section id="problem" className="scroll-mt-24 border-t border-line py-12">
        <div className="grid gap-8 md:grid-cols-2 md:gap-12">
          <div>
            <h2 className="text-2xl font-medium tracking-tight text-[#2B2A28]" data-testid="problem-heading">
              The problem
            </h2>
            <p className="mt-1 text-sm text-[#4A4640]">Two failure modes on 8 kHz telephony audio.</p>

            <article className="mt-5 rounded-xl border border-line bg-[#E4DFD6] p-4 text-[#2B2A28]" data-testid="failure-mode-pause">
              <h3 className="text-sm font-semibold">1. Thinking pauses</h3>
              <p className="mt-1 text-xs leading-relaxed text-[#4A4640]">
                Silence-based timers commit turns prematurely during natural mid-sentence hesitation.
              </p>
              <p className="mt-2 rounded-lg border border-[#CDC6BA] bg-[#FBFAF7] p-2.5 font-mono text-xs text-[#2B2A28]">
                Maine password reset request dali thi to...
              </p>
            </article>

            <article className="mt-4 rounded-xl border border-line bg-[#E4DFD6] p-4 text-[#2B2A28]" data-testid="failure-mode-bargein">
              <h3 className="text-sm font-semibold">2. False barge-in</h3>
              <p className="mt-1 text-xs leading-relaxed text-[#4A4640]">
                Acoustic background noise interrupts agent speech without caller utterance.
              </p>
              <p className="mt-2 rounded-lg border border-[#CDC6BA] bg-[#FBFAF7] p-2.5 font-mono text-xs text-[#2B2A28]">
                [Car horn transient overlaid during agent speech]
              </p>
            </article>
          </div>

          <div>
            <h2 className="text-2xl font-medium tracking-tight text-[#2B2A28]" data-testid="solution-heading">
              What we built
            </h2>
            <p className="mt-1 text-sm text-[#4A4640]">Three lightweight modules running beside the recogniser.</p>

            <ol className="mt-5 space-y-3">
              <li className="rounded-xl border border-line bg-[#E4DFD6] p-4 text-[#2B2A28]" data-testid="architecture-stu">
                <h3 className="text-sm font-semibold">1. Spectral filter (STU)</h3>
                <p className="mt-1 text-xs leading-relaxed text-[#4A4640]">
                  Classifies incoming audio frames into speech, pause, and noise categories.
                </p>
              </li>

              <li className="rounded-xl border border-line bg-[#E4DFD6] p-4 text-[#2B2A28]" data-testid="architecture-rules">
                <h3 className="text-sm font-semibold">2. Connective text rules</h3>
                <p className="mt-1 text-xs leading-relaxed text-[#4A4640]">
                  Detects Hindi discourse connectives to hold turns open across thinking pauses.
                </p>
              </li>

              <li className="rounded-xl border border-line bg-[#E4DFD6] p-4 text-[#2B2A28]" data-testid="architecture-gatekeeper">
                <h3 className="text-sm font-semibold">3. Duplex gatekeeper</h3>
                <p className="mt-1 text-xs leading-relaxed text-[#4A4640]">
                  Manages speaking state and blocks false barge-in interrupts from non-speech transients.
                </p>
              </li>
            </ol>
          </div>
        </div>
      </section>
    </div>
  )
}
