import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import Limitations from '../components/Limitations'
import MetricCard from '../components/MetricCard'
import OutcomeCard from '../components/OutcomeCard'
import ProbabilityChart from '../components/ProbabilityChart'
import ScenarioPicker from '../components/ScenarioPicker'
import { AgentReplyPanel, AskBriefPanel } from '../components/GeminiPanels'
import {
  useBrief,
  type MetricsBrief,
  type ProbabilityTimeline,
  type Scenario,
  type ScenarioMap,
} from '../lib/brief'
import { pct } from '../lib/format'

/** Native playback of recorded 8 kHz WAV. */
function ScenarioAudio({ scenario, currentTime, onTime }: { scenario: Scenario; currentTime: number; onTime: (value: number) => void }) {
  const audioRef = useRef<HTMLAudioElement | null>(null)
  const [playing, setPlaying] = useState(false)
  const [muted, setMuted] = useState(false)

  useEffect(() => {
    const audio = audioRef.current
    if (audio) audio.currentTime = 0
    setPlaying(false)
    onTime(0)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [scenario.scenario_id])

  const duration = scenario.duration_sec

  const toggle = () => {
    const audio = audioRef.current
    if (!audio) return
    if (playing) {
      audio.pause()
      setPlaying(false)
    } else {
      audio.playbackRate = 1
      void audio.play().catch(() => setPlaying(false))
      setPlaying(true)
    }
  }

  useEffect(() => {
    if (!playing) return
    let frame: number | null = null
    const tick = () => {
      const audio = audioRef.current
      if (audio) onTime(audio.currentTime)
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => {
      if (frame !== null) cancelAnimationFrame(frame)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [playing, scenario.scenario_id])

  return (
    <section aria-label="Recorded scenario audio player" data-testid="scenario-audio" className="rounded-xl border border-line bg-[#E4DFD6] p-4">
      <audio
        key={scenario.scenario_id}
        ref={audioRef}
        src={`/brief/audio/${scenario.scenario_id}.wav`}
        preload="auto"
        muted={muted}
        onEnded={() => setPlaying(false)}
        data-testid="scenario-audio-element"
      />

      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={toggle}
          data-testid="audio-play-btn"
          aria-label={playing ? 'Pause audio' : 'Play audio'}
          className="rounded-full bg-sage px-5 py-2 text-sm font-medium text-white transition-colors hover:bg-sage-deep"
        >
          {playing ? 'Pause' : 'Play'}
        </button>
        <button
          type="button"
          onClick={() => {
            const audio = audioRef.current
            if (audio) audio.currentTime = 0
            onTime(0)
          }}
          data-testid="audio-restart-btn"
          aria-label="Restart audio"
          className="rounded-full border border-line-strong px-4 py-2 text-sm text-[#2B2A28] transition-colors hover:bg-hover"
        >
          Restart
        </button>
        <button
          type="button"
          onClick={() => setMuted((current) => !current)}
          data-testid="audio-mute-btn"
          aria-pressed={muted}
          aria-label={muted ? 'Unmute' : 'Mute'}
          className="rounded-full border border-line-strong px-4 py-2 text-sm text-[#2B2A28] transition-colors hover:bg-hover"
        >
          {muted ? 'Unmute' : 'Mute'}
        </button>
        <span className="font-mono text-xs text-[#4A4640]" data-testid="audio-time">
          {currentTime.toFixed(2)} s / {duration.toFixed(2)} s
        </span>
      </div>

      <label className="mt-4 block" htmlFor="scrub">
        <span className="font-mono text-[10px] uppercase tracking-wider text-[#635F58]">
          Scrub · {duration.toFixed(2)} s
        </span>
        <input
          id="scrub"
          type="range"
          min={0}
          max={duration}
          step={0.01}
          value={Math.min(currentTime, duration)}
          data-testid="audio-scrub-slider"
          onChange={(event) => {
            const value = Number(event.target.value)
            const audio = audioRef.current
            if (audio) audio.currentTime = value
            onTime(value)
          }}
          className="mt-2 w-full accent-[#7F9183]"
        />
      </label>
    </section>
  )
}

export default function Examples() {
  const [selectedId, setSelectedId] = useState('')
  const [chartTime, setChartTime] = useState(0)

  const currentScenarioId = selectedId || 'pause_1p1s'
  const { data: timeline } = useBrief<ProbabilityTimeline>(`timelines/${currentScenarioId}.json`)
  const { data: fallbackTimeline } = useBrief<ProbabilityTimeline>('05_probability_timeline.json')
  const activeTimeline = timeline ?? (currentScenarioId === 'pause_1p1s' ? fallbackTimeline : undefined)
  const { data: scenarios } = useBrief<ScenarioMap>('03_scenarios.json')
  const { data: metrics } = useBrief<MetricsBrief>('02_metrics.json')

  const scenarioList = useMemo(() => Object.values(scenarios ?? {}), [scenarios])
  const selected = (selectedId ? scenarios?.[selectedId] : undefined) ?? scenarioList[0]

  const v2 = metrics?.phase5_system_comparison_v2_recommended
  const b0 = v2?.systems.B0
  const vanistu = v2?.systems.VaniSTU

  const transcriptSegments = useMemo(() => {
    if (!selected) return []
    const all = [...selected.event_timeline.b0_transitions, ...selected.event_timeline.vanistu_transitions]
    const earliest = new Map<string, number>()
    for (const transition of all) {
      if (!transition.transcript) continue
      const existing = earliest.get(transition.transcript)
      if (existing === undefined || transition.time_sec < existing) earliest.set(transition.transcript, transition.time_sec)
    }
    return [...earliest.entries()].sort((a, b) => a[1] - b[1]).map(([text, time]) => ({ text, time }))
  }, [selected])

  const timelineMatchesSelection = Boolean(activeTimeline && selected && activeTimeline.scenario_id === selected.scenario_id)

  return (
    <div className="mx-auto w-full max-w-6xl px-5 sm:px-8">
      {/* ----------------------------------------------------- header */}
      <header className="pb-6 pt-10">
        <h1 className="text-3xl font-semibold tracking-tight text-[#2B2A28]">
          Examples and Measured Results
        </h1>
      </header>

      {/* ----------------------------------------------------- 1. scenario picker */}
      <section aria-labelledby="picker-heading" className="border-t border-line py-8">
        <h2 id="picker-heading" className="text-xl font-medium tracking-tight text-[#2B2A28]">
          Scenarios
        </h2>
        <div className="mt-4">
          <ScenarioPicker
            scenarios={scenarios ?? {}}
            selectedId={selected?.scenario_id ?? ''}
            onSelect={(id) => {
              setSelectedId(id)
              setChartTime(0)
            }}
          />
        </div>
      </section>

      {/* ------------------------------------------------------ 2. detail panel */}
      {selected && (
        <section aria-labelledby="detail-heading" className="border-t border-line py-8" data-testid="scenario-detail">
          <h2 id="detail-heading" className="text-xl font-medium tracking-tight text-[#2B2A28]">
            {selected.title}
          </h2>

          <div className="mt-5 grid gap-5 lg:grid-cols-2">
            <div className="space-y-4">
              <ScenarioAudio scenario={selected} currentTime={chartTime} onTime={setChartTime} />

              <article className="rounded-xl border border-line bg-[#E4DFD6] p-4" data-testid="scenario-transcript">
                <h3 className="text-sm font-semibold text-[#2B2A28]">Transcript</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-[#4A4640]">{selected.transcript}</p>
                {transcriptSegments.length > 0 && (
                  <ol className="mt-3 space-y-1.5 border-t border-[#CDC6BA] pt-2">
                    {transcriptSegments.map((segment) => (
                      <li key={`${segment.time}-${segment.text}`} className="flex gap-2 text-xs">
                        <span className="font-mono text-[#635F58]">{segment.time.toFixed(2)} s</span>
                        <span className="text-[#4A4640]">{segment.text}</span>
                      </li>
                    ))}
                  </ol>
                )}
              </article>
            </div>

            <div>
              {timelineMatchesSelection && activeTimeline ? (
                <ProbabilityChart timeline={activeTimeline} currentTime={chartTime} onScrub={(value) => setChartTime(value)} />
              ) : (
                <div
                  className="rounded-xl border border-dashed border-line-strong bg-canvas p-5 text-sm text-[#4A4640]"
                  data-testid="probability-chart-unavailable"
                >
                  <p className="font-mono text-xs uppercase tracking-wider text-[#635F58]">
                    Per-frame probabilities
                  </p>
                  <p className="mt-2">
                    Loading timeline for <span className="font-mono">{selected.scenario_id}</span>…
                  </p>
                </div>
              )}
            </div>
          </div>

          <div className="mt-5 grid gap-4 md:grid-cols-2">
            <OutcomeCard system="B0" scenario={selected} metrics={metrics} />
            <OutcomeCard system="VaniSTU" scenario={selected} metrics={metrics} />
          </div>

          <div className="mt-6 space-y-4">
            <AgentReplyPanel scenario={selected} />
            <AskBriefPanel />
          </div>
        </section>
      )}

      {/* ----------------------------------------------------------- 3. metrics */}
      <section aria-labelledby="metrics-heading" className="border-t border-line py-8">
        <h2 id="metrics-heading" className="text-xl font-medium tracking-tight text-[#2B2A28]">
          Metrics
        </h2>

        {metrics && (
          <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            <MetricCard
              id="metric-b0-premature"
              label="Premature cut-off, B0"
              value={pct(b0?.premature_cutoff_rate ?? 0.963)}
              counts={`${b0?.premature_cutoffs ?? 26} of ${b0?.total_pause_segments ?? 27} pauses`}
              tone="fail"
            />
            <MetricCard
              id="metric-vanistu-premature"
              label="Premature cut-off, VaniSTU"
              value={pct(vanistu?.premature_cutoff_rate ?? 0.148)}
              counts={`${vanistu?.premature_cutoffs ?? 4} of ${vanistu?.total_pause_segments ?? 27} pauses`}
              tone="pass"
            />
            <MetricCard
              id="metric-b0-recall"
              label="Turn recall, B0"
              value={pct(b0?.turn_recall ?? 0.887)}
              counts={`${b0?.correct_turn_fires ?? 55} of ${b0?.total_turn_ends ?? 62} turn ends`}
            />
            <MetricCard
              id="metric-vanistu-recall"
              label="Turn recall, VaniSTU"
              value={pct(vanistu?.turn_recall ?? 0.855)}
              counts={`${vanistu?.correct_turn_fires ?? 53} of ${vanistu?.total_turn_ends ?? 62} turn ends`}
              tone="pass"
            />
            <MetricCard
              id="metric-vanistu-median-latency"
              label="Median added latency, VaniSTU"
              value={vanistu?.median_added_latency_ms !== null && vanistu?.median_added_latency_ms !== undefined ? `${vanistu.median_added_latency_ms.toFixed(1)} ms` : '0.0 ms'}
              counts="53 of 62 turn ends"
              tone="pass"
            />
            <MetricCard
              id="metric-mucs"
              label="Real-speech frame accuracy"
              value={pct(metrics.real_mucs_results.speech_frame_accuracy)}
              counts={`${metrics.sample_sizes.real_human_mucs_evaluation.total_clips} recordings`}
              tone="pass"
            />
          </div>
        )}

        <figure className="mt-8 rounded-xl border border-line bg-[#E4DFD6] p-4" data-testid="tradeoff-figure">
          <img
            src="/brief/figures/tradeoff.png"
            width={1120}
            height={700}
            loading="lazy"
            alt="Turn-taking tradeoff curve"
            className="w-full rounded-lg border border-[#CDC6BA] bg-[#FBFAF7]"
          />
          <figcaption className="mt-3 text-xs leading-relaxed text-[#4A4640]">
            Tradeoff curve across operating thresholds. B1 never fires on this test split.
          </figcaption>
        </figure>
      </section>

      {/* -------------------------------------------------------- 4. limitations */}
      <section id="limitations" aria-labelledby="limitations-heading" className="scroll-mt-24 border-t border-line py-8">
        <h2 id="limitations-heading" className="text-xl font-medium tracking-tight text-[#2B2A28]">
          Limitations
        </h2>
        <div className="mt-4">
          <Limitations />
        </div>
      </section>

      <div className="border-t border-line py-6">
        <Link
          to="/"
          data-testid="examples-home-link"
          className="text-sm font-medium text-sage-deep underline decoration-line-strong decoration-1 underline-offset-4 hover:decoration-sage"
        >
          ← Back to the landing page
        </Link>
      </div>
    </div>
  )
}
