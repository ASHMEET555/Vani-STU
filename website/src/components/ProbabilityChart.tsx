import { useMemo } from 'react'
import type { ProbabilityTimeline, TimelineFrame } from '../lib/brief'
import { decimal, seconds } from '../lib/format'

interface ProbabilityChartProps {
  timeline: ProbabilityTimeline
  currentTime: number
  onScrub?: (seconds: number) => void
  testId?: string
}

const WIDTH = 1000
const HEIGHT = 280
const PAD = { left: 58, right: 18, top: 18, bottom: 36 }
const INNER_W = WIDTH - PAD.left - PAD.right
const INNER_H = HEIGHT - PAD.top - PAD.bottom

type SeriesKey = 'p_speech' | 'p_nonspeech' | 'p_pause' | 'p_end'

const SERIES: { key: SeriesKey; label: string; color: string }[] = [
  { key: 'p_speech', label: 'P(SPEECH)', color: 'var(--color-chart-speech)' },
  { key: 'p_nonspeech', label: 'P(NON_SPEECH)', color: 'var(--color-chart-nonspeech)' },
  { key: 'p_pause', label: 'P(THINKING_PAUSE)', color: 'var(--color-chart-pause)' },
  { key: 'p_end', label: 'P(END_OF_TURN)', color: 'var(--color-chart-end)' },
]

/**
 * Draws the four probability series straight from 05_probability_timeline.json — every
 * point is a frame in that file (50 Hz, 20 ms hop), not a generated curve. The playhead
 * follows the audio element's clock, and the text summary underneath is computed from
 * the same frames.
 */
export default function ProbabilityChart({ timeline, currentTime, onScrub, testId }: ProbabilityChartProps) {
  const frames = timeline.timeline
  const duration = timeline.duration_sec
  const x = (value: number) => PAD.left + (Math.max(0, Math.min(duration, value)) / duration) * INNER_W
  const y = (value: number) => PAD.top + (1 - Math.max(0, Math.min(1, value))) * INNER_H

  const paths = useMemo(
    () =>
      SERIES.map((series) => ({
        ...series,
        d: frames
          .map((frame, index) => `${index === 0 ? 'M' : 'L'}${x(frame.time_sec).toFixed(2)},${y(frame[series.key]).toFixed(2)}`)
          .join(' '),
      })),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [frames, duration],
  )

  const readout: TimelineFrame = useMemo(() => {
    let closest = frames[0]
    let best = Number.POSITIVE_INFINITY
    for (const frame of frames) {
      const distance = Math.abs(frame.time_sec - currentTime)
      if (distance < best) {
        best = distance
        closest = frame
      }
    }
    return closest
  }, [frames, currentTime])

  const summary = useMemo(() => {
    const meanOf = (key: SeriesKey) => frames.reduce((total, frame) => total + frame[key], 0) / frames.length
    const peakOf = (key: SeriesKey) =>
      frames.reduce((peak, frame) => (frame[key] > peak[key] ? frame : peak), frames[0])
    const stateCounts = new Map<string, number>()
    for (const frame of frames) stateCounts.set(frame.state, (stateCounts.get(frame.state) ?? 0) + 1)
    return {
      mean: SERIES.map((series) => ({ label: series.label, value: meanOf(series.key) })),
      peak: SERIES.map((series) => ({ label: series.label, frame: peakOf(series.key) })),
      states: [...stateCounts.entries()].sort((a, b) => b[1] - a[1]),
    }
  }, [frames])

  const secondStep = duration <= 6 ? 1 : duration <= 12 ? 2 : 5
  const ticks: number[] = []
  for (let tick = 0; tick <= duration; tick += secondStep) ticks.push(tick)

  return (
    <figure className="rounded-xl border border-line bg-canvas p-4" data-testid={testId ?? 'probability-chart'}>
      <figcaption className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <span className="text-sm font-medium text-ink">
          Four-class probabilities over time · {timeline.scenario_id}
        </span>
        <span className="font-mono text-[11px] text-ink-faint">
          {timeline.total_frames} frames · {timeline.sampling_rate_hz} Hz · {timeline.hop_length_ms} ms hop
        </span>
      </figcaption>

      <div className="overflow-x-auto">
        <svg
          viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
          role="img"
          aria-label={`Probability timeline for ${timeline.scenario_id}: ${SERIES.map((s) => s.label).join(', ')} drawn from ${timeline.total_frames} frames in 05_probability_timeline.json.`}
          className="h-auto w-full min-w-[560px] cursor-crosshair"
          onClick={(event) => {
            if (!onScrub) return
            const rect = event.currentTarget.getBoundingClientRect()
            const ratio = (event.clientX - rect.left) / rect.width
            const plotRatio = (ratio * WIDTH - PAD.left) / INNER_W
            onScrub(Math.max(0, Math.min(duration, plotRatio * duration)))
          }}
        >
          {[0, 0.25, 0.5, 0.75, 1].map((value) => (
            <g key={value}>
              <line
                x1={PAD.left}
                x2={WIDTH - PAD.right}
                y1={y(value)}
                y2={y(value)}
                stroke="var(--color-line)"
                strokeWidth={1}
              />
              <text x={PAD.left - 10} y={y(value) + 4} textAnchor="end" className="fill-ink-faint" fontSize={11}>
                {value.toFixed(2)}
              </text>
            </g>
          ))}

          {ticks.map((tick) => (
            <g key={tick}>
              <line
                x1={x(tick)}
                x2={x(tick)}
                y1={PAD.top}
                y2={HEIGHT - PAD.bottom}
                stroke="var(--color-line)"
                strokeWidth={0.6}
                strokeDasharray="3 5"
              />
              <text x={x(tick)} y={HEIGHT - PAD.bottom + 18} textAnchor="middle" className="fill-ink-faint" fontSize={11}>
                {tick.toFixed(0)}s
              </text>
            </g>
          ))}

          {paths.map((series) => (
            <path key={series.key} d={series.d} fill="none" stroke={series.color} strokeWidth={2} strokeLinejoin="round" />
          ))}

          <line
            x1={x(currentTime)}
            x2={x(currentTime)}
            y1={PAD.top}
            y2={HEIGHT - PAD.bottom}
            stroke="var(--color-ink)"
            strokeWidth={1.5}
            data-testid="probability-chart-playhead"
          />
          <circle cx={x(currentTime)} cy={PAD.top} r={4} fill="var(--color-ink)" />
        </svg>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2" aria-hidden="true">
        {SERIES.map((series) => (
          <span key={series.key} className="flex items-center gap-2 font-mono text-[11px] text-ink-muted">
            <span className="inline-block h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: series.color }} />
            {series.label}
          </span>
        ))}
      </div>

      <p className="mt-3 rounded-lg border border-line bg-panel p-3 font-mono text-[11px] leading-relaxed text-ink-muted" data-testid="probability-chart-readout">
        playhead {readout.time_sec.toFixed(2)} s · frame {readout.frame_index}/{timeline.total_frames - 1} ·{' '}
        {SERIES.map((series) => `${series.label} ${decimal(readout[series.key], 4)}`).join(' · ')} · state{' '}
        {readout.state} · action {readout.action}
      </p>

      <div className="mt-3 text-xs leading-relaxed text-ink-muted" data-testid="probability-chart-summary">
        <p>
          <strong className="font-medium text-ink">Text summary.</strong> {timeline.total_frames} frames sampled at{' '}
          {timeline.sampling_rate_hz} Hz ({timeline.hop_length_ms} ms hop) over {seconds(duration)} ={' '}
          {seconds(timeline.total_frames * (timeline.hop_length_ms / 1000))} of caller-channel audio. Mean probability
          per series: {summary.mean.map((m) => `${m.label} ${decimal(m.value)}`).join(', ')}. Strongest single{' '}
          {summary.peak.find((p) => p.label === 'P(END_OF_TURN)')?.label} frame:{' '}
          {summary.peak.find((p) => p.label === 'P(END_OF_TURN)')?.frame.time_sec.toFixed(2)} s at{' '}
          {decimal(summary.peak.find((p) => p.label === 'P(END_OF_TURN)')?.frame.p_end ?? 0)}. Gatekeeper states across
          the clip: {summary.states.map(([state, count]) => `${state} (${count} frames)`).join(', ')}.
        </p>
        <p className="mt-1.5 font-mono text-[11px] text-ink-faint">
          read from 05_probability_timeline.json · source log {timeline.source_log} · classes{' '}
          {Object.values(timeline.classes).join(', ')}
        </p>
      </div>
    </figure>
  )
}
