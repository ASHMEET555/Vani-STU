import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import Disclosure from '../components/Disclosure'
import Limitations from '../components/Limitations'
import MetricCard from '../components/MetricCard'
import OutcomeCard from '../components/OutcomeCard'
import ProbabilityChart from '../components/ProbabilityChart'
import ScenarioPicker from '../components/ScenarioPicker'
import { AgentReplyPanel, AskBriefPanel } from '../components/GeminiPanels'
import {
  copyText,
  useBrief,
  type CaptionsFile,
  type CopyFile,
  type LimitationsFile,
  type MetricsBrief,
  type ProbabilityTimeline,
  type Scenario,
  type ScenarioMap,
  type SourcesFile,
} from '../lib/brief'
import { count, decimal, ms, numeric, pct, raw, seconds } from '../lib/format'

/** Native playback of the recorded 8 kHz WAV: no decodeAudioData, so no resampling. */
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

  useEffect(() => {
    const audio = audioRef.current
    if (!audio) return
    if (playing) void audio.play().catch(() => setPlaying(false))
    else audio.pause()
  }, [playing, scenario.scenario_id])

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

  const duration = scenario.duration_sec

  return (
    <section aria-label="Recorded scenario audio player" data-testid="scenario-audio" className="rounded-xl border border-line bg-panel p-4">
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
          onClick={() => setPlaying((current) => !current)}
          data-testid="audio-play-btn"
          aria-label={playing ? 'Pause the recorded scenario audio' : 'Play the recorded scenario audio'}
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
          aria-label="Restart the recorded scenario audio"
          className="rounded-full border border-line-strong px-4 py-2 text-sm text-ink transition-colors hover:border-sage"
        >
          Restart
        </button>
        <button
          type="button"
          onClick={() => setMuted((current) => !current)}
          data-testid="audio-mute-btn"
          aria-pressed={muted}
          aria-label={muted ? 'Unmute the recorded scenario audio' : 'Mute the recorded scenario audio'}
          className="rounded-full border border-line-strong px-4 py-2 text-sm text-ink transition-colors hover:border-sage"
        >
          {muted ? 'Unmute' : 'Mute'}
        </button>
        <span className="font-mono text-[11px] text-ink-muted" data-testid="audio-time">
          {currentTime.toFixed(2)} s / {duration.toFixed(3)} s
        </span>
      </div>

      <label className="mt-4 block" htmlFor="scrub">
        <span className="font-mono text-[10px] uppercase tracking-[0.14em] text-ink-faint">
          Scrub · {duration.toFixed(3)} s total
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

      <p className="mt-3 font-mono text-[11px] leading-relaxed text-ink-faint">
        file {scenario.scenario_id}.wav · {scenario.sample_rate_hz} Hz native, played as-is at 1.00× · source{' '}
        {scenario.audio_source}
      </p>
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
  const { data: captions } = useBrief<CaptionsFile>('captions.json')
  const { data: limitations, isLoading: limitationsLoading } = useBrief<LimitationsFile>('limitations.json')
  const { data: sources } = useBrief<SourcesFile>('sources.json')
  const { data: copy } = useBrief<CopyFile>('copy.json')

  const scenarioList = useMemo(() => Object.values(scenarios ?? {}), [scenarios])
  const selected = (selectedId ? scenarios?.[selectedId] : undefined) ?? scenarioList[0]

  const v2 = metrics?.phase5_system_comparison_v2_recommended
  const original = metrics?.phase5_system_comparison_original
  const b0 = v2?.systems.B0
  const vanistu = v2?.systems.VaniSTU
  const gate = metrics?.phase3_preregistered_gate_outcome
  const tradeoffCaption = captions?.items.find((item) => item.id === 'tradeoff.png')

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
      <header className="pb-8 pt-12">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-ink-faint">Examples &amp; analysis</p>
        <h1 className="mt-3 text-3xl font-semibold tracking-tight text-ink sm:text-4xl">
          Every number, its definition, and the file it came from
        </h1>
        <p className="mt-4 max-w-3xl text-base leading-relaxed text-ink-muted">
          Five scenario cards were asked for; the brief on this branch contains three scenarios with recorded audio, so
          three are playable and two are shown as <em>not available</em>. Nothing on this page is generated: the
          scenarios, probabilities and metrics are read from the brief's JSON at load time.
        </p>
        <div className="mt-6">
          <Disclosure kind="replay" testId="disclosure-replay" />
        </div>
      </header>

      {/* ----------------------------------------------------- 1. scenario picker */}
      <section aria-labelledby="picker-heading" className="border-t border-line py-10">
        <h2 id="picker-heading" className="text-xl font-medium tracking-tight text-ink sm:text-2xl">
          Scenario picker
        </h2>
        <p className="mt-2 text-sm text-ink-muted">Select a card to load its detail panel below.</p>
        <div className="mt-5">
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
        <section aria-labelledby="detail-heading" className="border-t border-line py-10" data-testid="scenario-detail">
          <h2 id="detail-heading" className="text-xl font-medium tracking-tight text-ink sm:text-2xl">
            {selected.title}
          </h2>
          <p className="mt-2 max-w-3xl text-sm leading-relaxed text-ink-muted">{selected.description}</p>

          <div className="mt-6 grid gap-5 lg:grid-cols-2">
            <div className="space-y-5">
              <ScenarioAudio scenario={selected} currentTime={chartTime} onTime={setChartTime} />

              <article className="rounded-xl border border-line bg-panel p-5" data-testid="scenario-transcript">
                <h3 className="text-sm font-medium text-ink">Transcript</h3>
                <p className="mt-2 text-sm leading-relaxed text-ink-muted">{selected.transcript}</p>
                {transcriptSegments.length > 0 && (
                  <>
                    <p className="mt-4 font-mono text-[10px] uppercase tracking-[0.14em] text-ink-faint">
                      Segment timestamps from the event timelines
                    </p>
                    <ol className="mt-2 space-y-2">
                      {transcriptSegments.map((segment) => (
                        <li key={`${segment.time}-${segment.text}`} className="flex gap-3 text-sm">
                          <span className="font-mono text-[11px] text-ink-faint">{segment.time.toFixed(2)} s</span>
                          <span className="text-ink-muted">{segment.text}</span>
                        </li>
                      ))}
                    </ol>
                  </>
                )}
              </article>
            </div>

            <div className="space-y-5">
              {timelineMatchesSelection && activeTimeline ? (
                <ProbabilityChart timeline={activeTimeline} currentTime={chartTime} onScrub={(value) => setChartTime(value)} />
              ) : (
                <div
                  className="rounded-xl border border-dashed border-line-strong bg-canvas p-5 text-sm text-ink-muted"
                  data-testid="probability-chart-unavailable"
                >
                  <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-ink-faint">
                    Per-frame probabilities
                  </p>
                  <p className="mt-2">
                    not available for <span className="font-mono">{selected.scenario_id}</span>. The brief exports the
                    50 Hz probability timeline for{' '}
                    <span className="font-mono">{timeline?.scenario_id ?? 'one scenario'}</span> only
                    (05_probability_timeline.json), and no curve is drawn for the others rather than approximating one.
                  </p>
                </div>
              )}
            </div>
          </div>

          <div className="mt-6 grid gap-4 md:grid-cols-2">
            <OutcomeCard system="B0" scenario={selected} metrics={metrics} />
            <OutcomeCard system="VaniSTU" scenario={selected} metrics={metrics} />
          </div>

          <div className="mt-6 grid gap-5 lg:grid-cols-2">
            <AgentReplyPanel scenario={selected} />
            <AskBriefPanel sources={sources} />
          </div>
        </section>
      )}

      {/* ----------------------------------------------------------- 3. metrics */}
      <section aria-labelledby="metrics-heading" className="border-t border-line py-10">
        <h2 id="metrics-heading" className="text-xl font-medium tracking-tight text-ink sm:text-2xl">
          Metrics
        </h2>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-ink-muted">
          Read from website_brief/02_metrics.json and the result files it cites. Where the brief reports a value as null,
          the row says so instead of filling it in.
        </p>

        {metrics && (
          <div className="mt-6 space-y-8">
            <div>
              <h3 className="font-mono text-[11px] uppercase tracking-[0.16em] text-ink-faint">
                Premature cut-off rate · thinking pauses
              </h3>
              <div className="mt-3 grid gap-4 sm:grid-cols-2">
                {b0 && (
                  <MetricCard
                    id="metric-b0-premature"
                    label="B0 · 500 ms silence, no spectral filter"
                    value={pct(b0.premature_cutoff_rate)}
                    definition={selected?.expected_behaviour.b0 ?? 'not available'}
                    sampleSize={`${count(b0.premature_cutoffs, b0.total_pause_segments)} pause segments (${metrics.sample_sizes.synthetic_test_split.clips} held-out test clips)`}
                    sourceFile={v2?.source_file ?? 'not available'}
                    rawValue={raw(b0.premature_cutoff_rate)}
                    tone="fail"
                  />
                )}
                {vanistu && (
                  <MetricCard
                    id="metric-vanistu-premature"
                    label="VaniSTU · spectral filter + connective rules + 2.0 s merge window"
                    value={pct(vanistu.premature_cutoff_rate)}
                    definition={selected?.expected_behaviour.vanistu ?? 'not available'}
                    sampleSize={`${count(vanistu.premature_cutoffs, vanistu.total_pause_segments)} pause segments (${metrics.sample_sizes.synthetic_test_split.clips} held-out test clips)`}
                    sourceFile={v2?.source_file ?? 'not available'}
                    rawValue={raw(vanistu.premature_cutoff_rate)}
                    tone="pass"
                  />
                )}
              </div>
            </div>

            <div>
              <h3 className="font-mono text-[11px] uppercase tracking-[0.16em] text-ink-faint">Turn recall</h3>
              <div className="mt-3 grid gap-4 sm:grid-cols-2">
                {b0 && (
                  <MetricCard
                    id="metric-b0-recall"
                    label="B0 turn recall"
                    value={pct(b0.turn_recall)}
                    definition={b0.notes}
                    sampleSize={`${count(b0.correct_turn_fires, b0.total_turn_ends)} turn ends`}
                    sourceFile={v2?.source_file ?? 'not available'}
                    rawValue={raw(b0.turn_recall)}
                  />
                )}
                {vanistu && (
                  <MetricCard
                    id="metric-vanistu-recall"
                    label="VaniSTU turn recall"
                    value={pct(vanistu.turn_recall)}
                    definition={v2?.description ?? 'not available'}
                    sampleSize={`${count(vanistu.correct_turn_fires, vanistu.total_turn_ends)} turn ends`}
                    sourceFile={v2?.source_file ?? 'not available'}
                    rawValue={raw(vanistu.turn_recall)}
                    tone="pass"
                  />
                )}
              </div>
            </div>

            <div>
              <h3 className="font-mono text-[11px] uppercase tracking-[0.16em] text-ink-faint">
                Added latency · median is a ceiling effect
              </h3>
              <div className="mt-3 grid gap-4 sm:grid-cols-3">
                {vanistu && (
                  <MetricCard
                    id="metric-vanistu-median-latency"
                    label="VaniSTU median added latency"
                    value={vanistu.median_added_latency_ms === null ? 'not reported' : vanistu.median_added_latency_ms.toFixed(1)}
                    unit={vanistu.median_added_latency_ms === null ? '' : 'ms'}
                    definition="Latency beyond the labelled turn end. Median is a ceiling effect: 0.0 ms means the decision lands on the labelled turn end rather than before it."
                    sampleSize={`${vanistu.total_turn_ends} turn ends`}
                    sourceFile={v2?.source_file ?? 'not available'}
                    rawValue={raw(vanistu.median_added_latency_ms)}
                    tone="pass"
                  />
                )}
                {vanistu && (
                  <MetricCard
                    id="metric-vanistu-p90-latency"
                    label="VaniSTU p90 added latency"
                    value={vanistu.p90_added_latency_ms === null ? 'not reported' : vanistu.p90_added_latency_ms.toFixed(1)}
                    unit={vanistu.p90_added_latency_ms === null ? '' : 'ms'}
                    definition="90th percentile of the same latency series on the held-out test split."
                    sampleSize={`${vanistu.total_turn_ends} turn ends`}
                    sourceFile={v2?.source_file ?? 'not available'}
                    rawValue={raw(vanistu.p90_added_latency_ms)}
                  />
                )}
                {b0 && (
                  <MetricCard
                    id="metric-b0-latency"
                    label="B0 added latency"
                    value={b0.median_added_latency_ms === null ? 'not reported' : b0.median_added_latency_ms.toFixed(1)}
                    unit={b0.median_added_latency_ms === null ? '' : 'ms'}
                    definition="Fixed cost of the mandatory 500 ms silence wait on every turn."
                    sampleSize={`${count(b0.correct_turn_fires, b0.total_turn_ends)} turn ends`}
                    sourceFile={v2?.source_file ?? 'not available'}
                    rawValue={raw(b0.median_added_latency_ms)}
                    tone="fail"
                  />
                )}
              </div>
              <p className="mt-3 text-xs text-ink-faint">
                Trimmed row: <span className="font-mono">B1</span> (1500 ms silence, no STU) never fires on this test
                split — {count(original?.systems.B1.correct_turn_fires ?? 0, original?.systems.B1.total_turn_ends ?? 0)}{' '}
                turn ends — so its median latency is reported as{' '}
                <span className="font-mono">{raw(original?.systems.B1.median_added_latency_ms ?? null)}</span>.
              </p>
            </div>

            <div>
              <h3 className="font-mono text-[11px] uppercase tracking-[0.16em] text-ink-faint">Model size and speed</h3>
              <div className="mt-3 grid gap-4 sm:grid-cols-2">
                <MetricCard
                  id="metric-params"
                  label="STU parameter count"
                  value={numeric(metrics.model_architecture.total_parameters)}
                  unit="parameters"
                  definition={`Trainable parameters across ${metrics.model_architecture.layers.length} layers (${metrics.model_architecture.layers
                    .map((layer) => layer.name)
                    .join(', ')}), of which the spectral filters are fixed rather than learned.`}
                  sampleSize="the trained model file"
                  sourceFile={metrics.model_architecture.source_file}
                  rawValue={raw(metrics.model_architecture.total_parameters)}
                />
                <MetricCard
                  id="metric-window-latency"
                  label="Median window latency"
                  value={metrics.stu_inference_benchmark.median_ms === null ? 'not available' : String(metrics.stu_inference_benchmark.median_ms)}
                  unit={metrics.stu_inference_benchmark.median_ms === null ? '' : metrics.stu_inference_benchmark.unit}
                  definition={`The brief's benchmark block reports every timing field as null for the ${metrics.stu_inference_benchmark.window_size_frames}-frame window on ${metrics.stu_inference_benchmark.device}, so no latency figure is shown. The claims file cites a benchmark result file that is not part of website_brief/.`}
                  sampleSize={`batch size ${metrics.stu_inference_benchmark.batch_size} · ${metrics.stu_inference_benchmark.window_size_frames}-frame window`}
                  sourceFile={metrics.stu_inference_benchmark.source_file}
                  rawValue={`median_ms = ${raw(metrics.stu_inference_benchmark.median_ms)}`}
                  tone="fail"
                />
              </div>
            </div>

            <div>
              <h3 className="font-mono text-[11px] uppercase tracking-[0.16em] text-ink-faint">
                Phase 3 pre-registered gate · {gate?.overall_verdict ?? 'not available'}
              </h3>
              <div className="mt-3 grid gap-4 sm:grid-cols-2">
                {(gate?.gates ?? []).map((item, index) => (
                  <MetricCard
                    key={item.metric}
                    id={`metric-gate-${index + 1}`}
                    label={`${item.metric} (threshold ${item.threshold})`}
                    value={decimal(item.measured_value)}
                    definition={copyText(copy, 'honesty.gate')}
                    sampleSize={`${gate?.spec_reference ?? 'not available'} · phase 3 synthetic test split`}
                    sourceFile={gate?.source_file ?? 'not available'}
                    rawValue={raw(item.measured_value)}
                    tone={item.outcome === 'FAIL' ? 'fail' : 'pass'}
                  />
                ))}
              </div>
              <p className="mt-3 text-xs text-ink-faint">
                Overall verdict {gate?.overall_verdict} · fallback in force: {gate?.fallback_in_force ? 'yes' : 'no'} ·{' '}
                {gate?.fallback_description}
              </p>
            </div>

            <div className="grid gap-4 sm:grid-cols-3">
              <MetricCard
                id="metric-mucs"
                label="Real human speech frame accuracy"
                value={pct(metrics.real_mucs_results.speech_frame_accuracy)}
                definition={copyText(copy, 'honesty.real')}
                sampleSize={`${metrics.sample_sizes.real_human_mucs_evaluation.total_clips} clips · ${numeric(metrics.sample_sizes.real_human_mucs_evaluation.total_frames)} frames · ${metrics.sample_sizes.real_human_mucs_evaluation.dataset}`}
                sourceFile={metrics.real_mucs_results.source_file}
                rawValue={raw(metrics.real_mucs_results.speech_frame_accuracy)}
                tone="fail"
              />
              <MetricCard
                id="metric-pace"
                label="Pace controller reference"
                value={metrics.pace_controller.wps_ref.toFixed(4)}
                unit={metrics.pace_controller.unit}
                definition={`Reference words-per-second used to scale Timbre playback speed between ${metrics.pace_controller.speed_min.toFixed(2)}× and ${metrics.pace_controller.speed_max.toFixed(2)}×.`}
                sampleSize={`${metrics.pace_controller.sample_count} clips`}
                sourceFile={metrics.pace_controller.source_file}
                rawValue={raw(metrics.pace_controller.wps_ref)}
              />
              <MetricCard
                id="metric-corpus"
                label="Total corpus clips"
                value={numeric(metrics.audit_status.total_corpus_clips)}
                unit="clips"
                definition={`${metrics.audit_status.notes} Audit verdict: ${metrics.audit_status.audit_verdict}. Barge-in demo status: ${metrics.audit_status.barge_in_demo_scenario_status}.`}
                sampleSize={`test ${metrics.sample_sizes.synthetic_test_split.clips} clips · validation ${metrics.sample_sizes.synthetic_val_split.clips} clips · train ${metrics.sample_sizes.synthetic_train_split.clips} clips`}
                sourceFile={metrics.audit_status.source_document}
                rawValue={raw(metrics.audit_status.total_corpus_clips)}
                tone="fail"
              />
            </div>
          </div>
        )}

        <figure className="mt-10 rounded-xl border border-line bg-panel p-5" data-testid="tradeoff-figure">
          <img
            src="/brief/figures/tradeoff.png"
            width={1120}
            height={700}
            loading="lazy"
            alt={tradeoffCaption?.title ?? 'Turn-taking tradeoff figure'}
            className="w-full rounded-lg border border-line bg-canvas"
          />
          <figcaption className="mt-4 text-sm leading-relaxed text-ink-muted">
            <span className="font-medium text-ink">{tradeoffCaption?.title ?? 'Tradeoff figure'}</span>
            <span className="mt-1.5 block">{tradeoffCaption?.caption ?? 'not available'}</span>
            <span className="mt-2 block font-mono text-[11px] text-ink-faint">
              caption verbatim from 06_figures/captions.md · {tradeoffCaption?.source ?? 'source not available'} · figure
              file 06_figures/tradeoff.png
            </span>
          </figcaption>
        </figure>
      </section>

      {/* -------------------------------------------------------- 4. limitations */}
      <section id="limitations" aria-labelledby="limitations-heading" className="scroll-mt-24 border-t border-line py-10">
        <h2 id="limitations-heading" className="text-xl font-medium tracking-tight text-ink sm:text-2xl">
          Limitations
        </h2>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-ink-muted">
          Every item from the brief's limitations file, in full and never collapsed. These are the conditions under which
          the numbers above were — and were not — measured.
        </p>
        <div className="mt-5">
          <Limitations limitations={limitations} loading={limitationsLoading} />
        </div>
      </section>

      {/* --------------------------------------------------- 5. how it was tested */}
      <section aria-labelledby="testing-heading" className="border-t border-line py-10">
        <h2 id="testing-heading" className="text-xl font-medium tracking-tight text-ink sm:text-2xl">
          How it was tested
        </h2>
        {metrics && (
          <div className="mt-4 grid gap-6 md:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
            <div className="space-y-3 text-sm leading-relaxed text-ink-muted">
              <p data-testid="testing-paragraph">
                The comparative numbers come from a single held-out synthetic test split of{' '}
                <span className="font-mono text-ink">{metrics.sample_sizes.synthetic_test_split.clips}</span> clips (
                {metrics.sample_sizes.synthetic_test_split.sentence_count} sentences,{' '}
                {metrics.sample_sizes.synthetic_test_split.pause_segments} pause segments,{' '}
                {metrics.sample_sizes.synthetic_test_split.turn_end_segments} turn ends) synthesised with{' '}
                <span className="font-mono text-ink">{metrics.sample_sizes.synthetic_test_split.voices.join(', ')}</span>{' '}
                — one held-out voice. Calibration used a disjoint validation split of{' '}
                <span className="font-mono text-ink">{metrics.sample_sizes.synthetic_val_split.clips}</span> clips in{' '}
                <span className="font-mono text-ink">{metrics.sample_sizes.synthetic_val_split.voices.join(', ')}</span>.
                Human speech was evaluated separately on{' '}
                <span className="font-mono text-ink">{metrics.sample_sizes.real_human_mucs_evaluation.total_clips}</span>{' '}
                unscripted recordings ({numeric(metrics.sample_sizes.real_human_mucs_evaluation.total_frames)} frames)
                from <span className="font-mono text-ink">{metrics.sample_sizes.real_human_mucs_evaluation.dataset}</span>.
              </p>
              <p>
                Everything on this site is replay: the audio is recorded, the outcomes are logged, and the mode is
                deterministic. Live Gnani Prisma and Timbre endpoints were spot-checked in the repository{' '}
                <span className="font-mono">({copyText(copy, 'honesty.mode.framing')})</span> and are not validated here —
                no number on this page comes from a live call.
              </p>
              <p>
                Test integrity: the audit in {metrics.audit_status.source_document} reports{' '}
                {metrics.audit_status.audit_verdict}, with the barge-in demo scenario flagged —{' '}
                {metrics.audit_status.barge_in_demo_scenario_status}.
              </p>
            </div>

            <dl className="space-y-3 rounded-xl border border-line bg-panel p-5 font-mono text-[11px] text-ink-muted">
              <div>
                <dt className="text-ink-faint">train split</dt>
                <dd>
                  {metrics.sample_sizes.synthetic_train_split.clips} clips ·{' '}
                  {metrics.sample_sizes.synthetic_train_split.voice_count} voices
                </dd>
              </div>
              <div>
                <dt className="text-ink-faint">validation split</dt>
                <dd>
                  {metrics.sample_sizes.synthetic_val_split.clips} clips ·{' '}
                  {metrics.sample_sizes.synthetic_val_split.sentence_count} sentences
                </dd>
              </div>
              <div>
                <dt className="text-ink-faint">test split</dt>
                <dd>
                  {metrics.sample_sizes.synthetic_test_split.clips} clips ·{' '}
                  {metrics.sample_sizes.synthetic_test_split.pause_segments} pauses ·{' '}
                  {metrics.sample_sizes.synthetic_test_split.turn_end_segments} turn ends
                </dd>
              </div>
              <div>
                <dt className="text-ink-faint">real speech</dt>
                <dd>
                  {metrics.sample_sizes.real_human_mucs_evaluation.total_clips} clips ·{' '}
                  {numeric(metrics.sample_sizes.real_human_mucs_evaluation.total_frames)} frames
                </dd>
              </div>
              <div>
                <dt className="text-ink-faint">storyboard audio</dt>
                <dd>{seconds(scenarioList.reduce((total, scenario) => total + scenario.duration_sec, 0))} across {scenarioList.length} recorded scenarios</dd>
              </div>
            </dl>
          </div>
        )}
      </section>

      {/* ------------------------------------------------------ 6. provenance */}
      <section aria-labelledby="provenance-heading" className="border-t border-line py-10">
        <h2 id="provenance-heading" className="text-xl font-medium tracking-tight text-ink sm:text-2xl">
          Where this came from
        </h2>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-ink-muted">
          Files read from branch <span className="font-mono">{sources?.branch ?? 'freeze-for-website'}</span> when this
          site was built, files the brief referenced that are not on the branch, and the paths deliberately excluded.
        </p>

        <div className="mt-5 grid gap-4 md:grid-cols-3">
          <div className="rounded-xl border border-line bg-panel p-5" data-testid="provenance-read">
            <h3 className="font-mono text-[10px] uppercase tracking-[0.16em] text-ink-faint">Files read</h3>
            <ul className="mt-3 space-y-1.5 font-mono text-[11px] text-ink-muted">
              {(sources?.files_read ?? []).map((file) => (
                <li key={file}>{file}</li>
              ))}
            </ul>
            <p className="mt-3 font-mono text-[11px] text-ink-faint">
              {sources?.provenance_checks_passed ?? 0} quoted phrases verified as present in their source file
            </p>
          </div>

          <div className="rounded-xl border border-dashed border-line-strong bg-canvas p-5" data-testid="provenance-missing">
            <h3 className="font-mono text-[10px] uppercase tracking-[0.16em] text-ink-faint">Not available</h3>
            <ul className="mt-3 space-y-3 text-[11px] text-ink-muted">
              {(sources?.missing_files ?? []).map((entry) => (
                <li key={entry.path ?? 'unknown'} className="font-mono">
                  {entry.path}
                  <span className="mt-0.5 block font-sans text-ink-faint">{entry.note ?? entry.used_for ?? ''}</span>
                </li>
              ))}
              {(sources?.missing_scenarios ?? []).map((entry) => (
                <li key={entry.scenario_id} className="font-mono">
                  {entry.scenario_id} (scenario)
                  <span className="mt-0.5 block font-sans text-ink-faint">{entry.note}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-xl border border-line bg-panel p-5" data-testid="provenance-excluded">
            <h3 className="font-mono text-[10px] uppercase tracking-[0.16em] text-ink-faint">Excluded on purpose</h3>
            <ul className="mt-3 space-y-1.5 font-mono text-[11px] text-ink-muted">
              {(sources?.restricted_excluded ?? []).map((entry) => (
                <li key={entry}>{entry}</li>
              ))}
            </ul>
            <p className="mt-3 text-[11px] text-ink-faint">
              No API key, absolute path, cache dump or model weight file appears anywhere in the built site.
            </p>
          </div>
        </div>
      </section>

      <div className="border-t border-line py-8">
        <Link
          to="/"
          data-testid="examples-home-link"
          className="text-sm text-sage-deep underline decoration-line-strong decoration-1 underline-offset-4 hover:decoration-sage"
        >
          ← Back to the landing page
        </Link>
        <span className="ml-4 text-xs text-ink-faint">
          {ms(vanistu?.median_added_latency_ms ?? null)} median added latency at{' '}
          {pct(vanistu?.premature_cutoff_rate ?? 0)} premature cut-offs, replay only.
        </span>
      </div>
    </div>
  )
}
