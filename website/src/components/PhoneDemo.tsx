import { useEffect, useMemo, useRef, useState } from 'react'
import type { MetricsBrief, Scenario, ScenarioMap, ScenarioTransition } from '../lib/brief'
import { clockFromSeconds, seconds } from '../lib/format'

/**
 * The two-phone storyboard.
 *
 * Beat order, durations, transition times, annotations and transcripts all come from
 * 03_scenarios.json — nothing here is a hardcoded duration. Audio playback uses the
 * <audio> element directly (native 8 kHz, playback rate 1) rather than
 * decodeAudioData, which would resample and break the timing. The brief asked for the
 * decoding helper from website_brief/12_frontend_reuse.md; that file is not on the
 * branch, which is why native playback is used and reported as "not available".
 */

const BEAT_ORDER = ['pause_1p1s', 'fast_caller', 'horn_during_agent'] as const

interface PhoneDemoProps {
  scenarios: ScenarioMap
  metrics?: MetricsBrief
}

function findTime(transitions: ScenarioTransition[] | undefined, action: string): number | undefined {
  return transitions?.find((transition) => transition.action === action)?.time_sec
}

function latestTransition(
  transitions: ScenarioTransition[] | undefined,
  time: number,
): ScenarioTransition | undefined {
  if (!transitions) return undefined
  let latest: ScenarioTransition | undefined
  for (const transition of transitions) {
    if (transition.time_sec <= time) latest = transition
  }
  return latest ?? transitions[0]
}

function SignalBars({ active, tone }: { active: boolean; tone: 'caller' | 'agent' }) {
  const heights = [38, 64, 46, 72, 52]
  const colour = tone === 'caller' ? 'bg-sage-dark' : 'bg-sage-deep'
  return (
    <div className="flex h-16 items-end gap-1.5" aria-hidden="true">
      {heights.map((height, index) => (
        <span
          key={height}
          className={`w-2 rounded-full ${active ? `${colour} bar` : 'bg-line-strong'}`}
          style={{
            height: `${height}%`,
            animationDelay: `${index * 90}ms`,
            transform: active ? undefined : 'scaleY(0.28)',
          }}
        />
      ))}
    </div>
  )
}

export default function PhoneDemo({ scenarios, metrics }: PhoneDemoProps) {
  const beats = useMemo(
    () =>
      BEAT_ORDER.map((id) => scenarios[id])
        .filter((scenario): scenario is Scenario => Boolean(scenario))
        .map((scenario, index) => ({ scenario, ordinal: index + 1 })),
    [scenarios],
  )

  const cumulative = useMemo(() => {
    const offsets: number[] = []
    let running = 0
    for (const beat of beats) {
      offsets.push(running)
      running += beat.scenario.duration_sec
    }
    return { offsets, total: running }
  }, [beats])

  const [playing, setPlaying] = useState(false)
  const [beatIndex, setBeatIndex] = useState(0)
  const [clock, setClock] = useState(0) // seconds elapsed across the whole storyboard
  const audioRef = useRef<HTMLAudioElement | null>(null)
  const frameRef = useRef<number | null>(null)

  const reducedMotion = useMemo(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return false
    return window.matchMedia('(prefers-reduced-motion: reduce)').matches
  }, [])

  const activeBeat = beats[beatIndex]
  const beatStart = cumulative.offsets[beatIndex] ?? 0

  // Still frame for reduced motion: the instant the baseline commits early in beat 1.
  const stillTime = useMemo(() => {
    const first = beats[0]?.scenario
    const cut = findTime(first?.event_timeline.b0_transitions, 'fire_llm')
    return (cumulative.offsets[0] ?? 0) + (cut ?? 0)
  }, [beats, cumulative.offsets])

  useEffect(() => {
    if (!reducedMotion || playing) return
    setClock(stillTime)
  }, [reducedMotion, playing, stillTime])

  // Silent looping storyboard: a requestAnimationFrame clock over the JSON durations.
  useEffect(() => {
    if (playing || reducedMotion || beats.length === 0) return
    let previous = performance.now()
    const tick = (now: number) => {
      const delta = (now - previous) / 1000
      previous = now
      setClock((current) => {
        const next = current + delta
        const wrapped = next >= cumulative.total ? next - cumulative.total : next
        for (let i = cumulative.offsets.length - 1; i >= 0; i--) {
          if (wrapped >= (cumulative.offsets[i] ?? 0)) {
            setBeatIndex(i)
            break
          }
        }
        return wrapped
      })
      frameRef.current = requestAnimationFrame(tick)
    }
    frameRef.current = requestAnimationFrame(tick)
    return () => {
      if (frameRef.current !== null) cancelAnimationFrame(frameRef.current)
    }
  }, [playing, reducedMotion, beats.length, cumulative.total, cumulative.offsets])

  // While the storyboard plays with sound, the clock follows the audio element.
  useEffect(() => {
    if (!playing) return
    let frame: number | null = null
    const tick = () => {
      const audio = audioRef.current
      if (audio) setClock(beatStart + audio.currentTime)
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => {
      if (frame !== null) cancelAnimationFrame(frame)
    }
  }, [playing, beatStart])

  // Play audio when advancing beats while playing
  useEffect(() => {
    const audio = audioRef.current
    if (!audio || !activeBeat) return
    if (playing) {
      audio.currentTime = 0
      audio.playbackRate = 1
      void audio.play().catch(() => setPlaying(false))
    }
  }, [beatIndex])

  const handleEnded = () => {
    if (beatIndex + 1 < beats.length) {
      const next = beatIndex + 1
      setBeatIndex(next)
      setClock(cumulative.offsets[next] ?? 0)
    } else {
      setPlaying(false)
      setBeatIndex(0)
      setClock(0)
    }
  }

  const toggle = () => {
    const audio = audioRef.current
    if (!audio) return

    if (playing) {
      audio.pause()
      setPlaying(false)
    } else {
      audio.playbackRate = 1
      if (audio.currentTime >= scenario.duration_sec - 0.5 || audio.ended) {
        audio.currentTime = 0
        setClock(beatStart)
      }
      void audio.play().catch((err) => {
        console.error('Audio play failed:', err)
        setPlaying(false)
      })
      setPlaying(true)
    }
  }

  // Space toggles playback, as the brief requires. Ignored while typing.
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.code !== 'Space') return
      const target = event.target as HTMLElement | null
      const tag = target?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'BUTTON' || tag === 'SELECT') return
      event.preventDefault()
      toggle()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reducedMotion])

  const selectBeat = (index: number) => {
    setBeatIndex(index)
    setClock(cumulative.offsets[index] ?? 0)
    const audio = audioRef.current
    if (audio) audio.currentTime = 0
  }

  if (beats.length === 0 || !activeBeat) {
    return (
      <div className="rounded-2xl border border-line bg-panel p-6 text-sm text-ink-muted" data-testid="phone-demo-unavailable">
        Scenario data is not available in website_brief/03_scenarios.json, so the storyboard cannot be shown.
      </div>
    )
  }

  const scenario = activeBeat.scenario
  const timeInBeat = Math.max(0, Math.min(scenario.duration_sec, clock - beatStart))
  const b0Transitions = scenario.event_timeline.b0_transitions
  const vanistuTransitions = scenario.event_timeline.vanistu_transitions
  const isPauseScenario = Boolean(findTime(vanistuTransitions, 'hold'))
  const holdAt = findTime(vanistuTransitions, 'hold')
  const resumeAt = findTime(vanistuTransitions, 'fire_llm')
  const commitAt = findTime(vanistuTransitions, 'commit') ?? scenario.duration_sec
  const b0CutAt = findTime(b0Transitions, 'fire_llm')
  const isNoiseScenario = Boolean(findTime(b0Transitions, 'false_barge_in'))
  const noiseAt = findTime(b0Transitions, 'false_barge_in')

  const callerSpeaking = isPauseScenario
    ? timeInBeat < (holdAt ?? 0) || (resumeAt !== undefined && timeInBeat >= resumeAt && timeInBeat < commitAt)
    : false
  const agentSpeaking = isPauseScenario ? timeInBeat >= commitAt : isNoiseScenario ? true : timeInBeat >= (b0CutAt ?? 0)
  const noiseActive = isNoiseScenario && noiseAt !== undefined && timeInBeat >= noiseAt && timeInBeat < commitAt
  const b0AnnotationActive = b0CutAt !== undefined && timeInBeat >= b0CutAt

  const b0State = latestTransition(b0Transitions, timeInBeat)
  const vanistuState = latestTransition(vanistuTransitions, timeInBeat)

  const vanistuLatency = metrics?.phase5_system_comparison_v2_recommended.systems.VaniSTU

  return (
    <section
      aria-label="Two-phone storyboard of a replay scenario"
      data-testid="phone-demo"
      className={`rounded-2xl border border-line bg-panel p-4 sm:p-6 ${reducedMotion ? 'still' : ''}`}
    >
      <audio
        ref={audioRef}
        src={`/brief/audio/${scenario.scenario_id}.wav`}
        preload="auto"
        onEnded={handleEnded}
        data-testid="phone-demo-audio"
      />

      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-ink-faint">
          Beat {activeBeat.ordinal} of {beats.length} · {scenario.title}
        </p>
        <p className="font-mono text-[11px] text-ink-muted" data-testid="phone-demo-clock">
          {clockFromSeconds(timeInBeat)} / {clockFromSeconds(scenario.duration_sec)}
        </p>
      </div>

      <div className="flex flex-col items-center justify-center gap-4 md:flex-row md:items-stretch">
        {/* Caller */}
        <article
          data-testid="phone-caller"
          className="phone-frame flex h-[352px] w-full max-w-[280px] flex-col justify-between overflow-hidden rounded-3xl border border-line-strong bg-elevated p-4 shadow-sm"
        >
          <header>
            <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-ink-faint">Caller</p>
            <p className="text-sm font-medium text-ink">Hinglish caller line</p>
          </header>
          <SignalBars active={callerSpeaking && !reducedMotion} tone="caller" />
          <div className="space-y-2">
            {noiseActive && (
              <span
                data-testid="phone-noise-marker"
                className="noise-burst inline-block rounded-full bg-clay px-2.5 py-1 font-mono text-[10px] uppercase tracking-[0.14em] text-white"
              >
                non-speech transient
              </span>
            )}
            <p
              data-testid="phone-caller-transcript"
              className="rounded-xl border border-line bg-canvas p-3 text-[13px] leading-snug text-ink"
            >
              {isPauseScenario && timeInBeat >= (holdAt ?? 0) && timeInBeat < commitAt
                ? 'mid-thought pause — the connective holds the turn open'
                : scenario.transcript}
            </p>
          </div>
        </article>

        {/* Agent */}
        <article
          data-testid="phone-agent"
          className="phone-frame flex h-[352px] w-full max-w-[280px] flex-col justify-between overflow-hidden rounded-3xl border border-line bg-agent p-4 shadow-sm"
        >
          <header>
            <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-pass-ink/70">Voice agent</p>
            <p className="text-sm font-medium text-pass-ink">Prisma STT · Timbre TTS</p>
          </header>
          <SignalBars active={agentSpeaking && !reducedMotion} tone="agent" />
          <p
            data-testid="phone-agent-transcript"
            className="rounded-xl border border-sage/40 bg-canvas p-3 text-[13px] leading-snug text-ink"
          >
            {isNoiseScenario
              ? (vanistuState?.transcript ?? 'Agent line: not logged in the brief.')
              : agentSpeaking
                ? 'Agent reply: not logged in the brief — generate one with Gemini below.'
                : 'listening…'}
          </p>
        </article>
      </div>

      {/* Controls */}
      <div className="mt-5 flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={toggle}
          data-testid="phone-demo-play-button"
          aria-label={playing ? 'Pause recorded replay audio' : 'Play recorded replay audio'}
          className="rounded-full bg-sage px-6 py-2.5 text-sm font-medium text-white transition-colors hover:bg-sage-deep"
        >
          {playing ? 'Pause replay' : 'Play replay'}
        </button>
        <span className="font-mono text-[11px] text-ink-muted" data-testid="phone-demo-mode-label">
          Replay of recorded scenario audio. Not live.
        </span>
        {playing && (
          <span className="font-mono text-[11px] text-sage-deep" data-testid="phone-demo-caption">
            Recorded audio. Replay mode.
          </span>
        )}
      </div>

      {reducedMotion && !playing && (
        <p className="mt-2 text-xs text-ink-muted" data-testid="phone-demo-reduced-motion">
          Reduced-motion is on: storyboard looping is paused. Press Play to listen to recorded audio.
        </p>
      )}

      <div className="mt-4 flex flex-wrap gap-2">
        {beats.map((beat, index) => (
          <button
            key={`${beat.scenario.scenario_id}-${index}`}
            type="button"
            onClick={() => selectBeat(index)}
            data-testid={`phone-beat-chip-${index + 1}`}
            aria-pressed={index === beatIndex}
            className={`rounded-full border px-3 py-1 font-mono text-[10px] uppercase tracking-[0.14em] transition-colors ${
              index === beatIndex
                ? 'border-sage bg-mist text-pass-ink'
                : 'border-line-strong text-ink-muted hover:border-sage'
            }`}
          >
            {index + 1}. {beat.scenario.title}
          </button>
        ))}
      </div>

      {/* Annotations: the two systems, side by side, straight from 03_scenarios.json */}
      <div className="mt-5 grid gap-3 md:grid-cols-2">
        <div
          data-testid="beat-annotation-b0"
          className={`rounded-xl border px-4 py-3 text-sm transition-colors ${
            b0AnnotationActive ? 'border-clay bg-fail-surface text-fail-ink' : 'border-line bg-canvas text-ink-muted'
          }`}
        >
          <p className="font-mono text-[10px] uppercase tracking-[0.16em]">B0 · 500 ms silence, no spectral filter</p>
          <p className="mt-1.5">{scenario.expected_behaviour.b0}</p>
          <p className="mt-1.5 font-mono text-[11px]">logged: {scenario.logged_outcomes.b0}</p>
          {b0State && (
            <p className="mt-1 font-mono text-[11px]">
              state {b0State.state} @ {b0State.time_sec.toFixed(2)} s · {b0State.action}
            </p>
          )}
        </div>
        <div
          data-testid="beat-annotation-vanistu"
          className="rounded-xl border border-sage/50 bg-pass-surface px-4 py-3 text-sm text-pass-ink"
        >
          <p className="font-mono text-[10px] uppercase tracking-[0.16em]">VaniSTU</p>
          <p className="mt-1.5">{scenario.expected_behaviour.vanistu}</p>
          <p className="mt-1.5 font-mono text-[11px]">logged: {scenario.logged_outcomes.vanistu}</p>
          {vanistuState && (
            <p className="mt-1 font-mono text-[11px]">
              state {vanistuState.state} @ {vanistuState.time_sec.toFixed(2)} s · {vanistuState.action}
            </p>
          )}
          {vanistuLatency && (
            <p className="mt-1 font-mono text-[11px]">
              test-split median added latency {vanistuLatency.median_added_latency_ms} ms
            </p>
          )}
        </div>
      </div>

      <p className="mt-4 text-sm text-ink-muted">
        The baseline bot cuts in the moment the caller says the word <em>“to”</em>. One of the two systems in this
        panel is politely asked to wait. The other one interrupts mid-<em>“to”</em>.
      </p>
      <p className="mt-1 text-xs text-ink-faint">
        Timing comes from 03_scenarios.json (event timelines) and the scenario durations; audio is the recorded 8 kHz
        WAV file, played at 1.00× with no resampling. Beat{' '}
        {beats.map((beat) => beat.scenario.scenario_id).join(' → ')} · {seconds(cumulative.total)} of storyboard.
      </p>
    </section>
  )
}

