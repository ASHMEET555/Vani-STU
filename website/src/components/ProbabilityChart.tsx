import { useMemo, useRef } from 'react'
import type { ProbabilityTimeline, TimelineFrame } from '../lib/brief'

interface ProbabilityChartProps {
  timeline: ProbabilityTimeline
  currentTime: number
  onScrub: (value: number) => void
}

const COLORS = {
  speech: '#7F9183',    // sage
  nonspeech: '#B88775', // clay
  pause: '#C9A227',     // ochre
  end: '#6B7A8A',       // slate
}

export default function ProbabilityChart({ timeline, currentTime, onScrub }: ProbabilityChartProps) {
  const svgRef = useRef<SVGSVGElement | null>(null)

  const frames = timeline.timeline
  const duration = timeline.duration_sec || (frames.length > 0 ? frames[frames.length - 1].time_sec : 1)

  // Find active frame corresponding to currentTime
  const currentFrameIndex = useMemo(() => {
    if (!frames.length) return 0
    let closestIdx = 0
    let minDiff = Infinity
    for (let i = 0; i < frames.length; i++) {
      const diff = Math.abs(frames[i].time_sec - currentTime)
      if (diff < minDiff) {
        minDiff = diff
        closestIdx = i
      }
    }
    return closestIdx
  }, [frames, currentTime])

  const activeFrame: TimelineFrame | undefined = frames[currentFrameIndex]

  // SVG dimensions
  const width = 800
  const height = 240
  const padding = { top: 20, right: 20, bottom: 30, left: 40 }
  const plotWidth = width - padding.left - padding.right
  const plotHeight = height - padding.top - padding.bottom

  // Generate SVG path strings for each probability class
  const paths = useMemo(() => {
    if (!frames.length) return { speech: '', nonspeech: '', pause: '', end: '' }

    const getX = (t: number) => padding.left + (t / duration) * plotWidth
    const getY = (p: number) => padding.top + (1 - Math.max(0, Math.min(1, p))) * plotHeight

    const makePath = (key: 'p_speech' | 'p_nonspeech' | 'p_pause' | 'p_end') => {
      return frames.reduce((acc, f, i) => {
        const x = getX(f.time_sec).toFixed(1)
        const y = getY(f[key]).toFixed(1)
        return i === 0 ? `M ${x} ${y}` : `${acc} L ${x} ${y}`
      }, '')
    }

    return {
      speech: makePath('p_speech'),
      nonspeech: makePath('p_nonspeech'),
      pause: makePath('p_pause'),
      end: makePath('p_end'),
    }
  }, [frames, duration, padding.left, padding.top, plotWidth, plotHeight])

  const playheadX = padding.left + (Math.min(currentTime, duration) / duration) * plotWidth

  // Click & drag scrubbing handler
  const handlePointer = (event: React.PointerEvent<SVGSVGElement>) => {
    if (!svgRef.current) return
    const rect = svgRef.current.getBoundingClientRect()
    const relX = event.clientX - rect.left
    const scale = width / rect.width
    const svgX = relX * scale
    const clampedX = Math.max(padding.left, Math.min(width - padding.right, svgX))
    const scrubTime = ((clampedX - padding.left) / plotWidth) * duration
    onScrub(Math.max(0, Math.min(duration, scrubTime)))
  }

  // Summary statistics for text summary
  const summaryStats = useMemo(() => {
    if (!frames.length) return null
    let sumSpeech = 0
    let sumNonspeech = 0
    let sumPause = 0
    let sumEnd = 0
    let maxEndP = -1
    let maxEndTime = 0
    const stateCounts: Record<string, number> = {}

    for (const f of frames) {
      sumSpeech += f.p_speech
      sumNonspeech += f.p_nonspeech
      sumPause += f.p_pause
      sumEnd += f.p_end
      if (f.p_end > maxEndP) {
        maxEndP = f.p_end
        maxEndTime = f.time_sec
      }
      const st = f.state || 'LISTENING'
      stateCounts[st] = (stateCounts[st] || 0) + 1
    }

    const N = frames.length
    return {
      meanSpeech: (sumSpeech / N).toFixed(4),
      meanNonspeech: (sumNonspeech / N).toFixed(4),
      meanPause: (sumPause / N).toFixed(4),
      meanEnd: (sumEnd / N).toFixed(4),
      maxEndP: maxEndP.toFixed(4),
      maxEndTime: maxEndTime.toFixed(2),
      stateCounts,
    }
  }, [frames])

  return (
    <div
      className="rounded-2xl border border-line bg-[#E4DFD6] p-5 sm:p-6"
      data-testid="probability-chart"
    >
      <div className="mb-4">
        <h3 className="text-base font-semibold text-[#2B2A28]">
          Four-class probabilities over time · {timeline.scenario_id}
        </h3>
        <p className="mt-1 font-mono text-xs text-[#4A4640]">
          {timeline.total_frames} frames · {timeline.sampling_rate_hz} Hz · {timeline.hop_length_ms} ms hop
        </p>
      </div>

      {/* SVG Timeline Chart */}
      <div className="relative overflow-hidden rounded-xl border border-[#CDC6BA] bg-[#FBFAF7] p-2">
        <svg
          ref={svgRef}
          viewBox={`0 0 ${width} ${height}`}
          className="w-full cursor-crosshair select-none touch-none"
          onPointerDown={(e) => {
            e.currentTarget.setPointerCapture(e.pointerId)
            handlePointer(e)
          }}
          onPointerMove={(e) => {
            if (e.buttons > 0) handlePointer(e)
          }}
          data-testid="probability-chart-svg"
        >
          {/* Grid lines (Y: 0.0, 0.25, 0.50, 0.75, 1.0) */}
          {[0, 0.25, 0.5, 0.75, 1.0].map((val) => {
            const y = padding.top + (1 - val) * plotHeight
            return (
              <g key={val}>
                <line
                  x1={padding.left}
                  y1={y}
                  x2={width - padding.right}
                  y2={y}
                  stroke="#CDC6BA"
                  strokeWidth="1"
                  strokeDasharray={val === 0 || val === 1 ? undefined : '3 3'}
                />
                <text
                  x={padding.left - 6}
                  y={y + 3}
                  textAnchor="end"
                  className="fill-[#4A4640] font-mono text-[9px]"
                >
                  {val.toFixed(2)}
                </text>
              </g>
            )
          })}

          {/* Time markers on X-axis (every 2 seconds) */}
          {Array.from({ length: Math.floor(duration / 2) + 1 }).map((_, i) => {
            const t = i * 2
            if (t > duration) return null
            const x = padding.left + (t / duration) * plotWidth
            return (
              <g key={t}>
                <line
                  x1={x}
                  y1={height - padding.bottom}
                  x2={x}
                  y2={height - padding.bottom + 4}
                  stroke="#9CA3AF"
                  strokeWidth="1"
                />
                <text
                  x={x}
                  y={height - padding.bottom + 15}
                  textAnchor="middle"
                  className="fill-[#4A4640] font-mono text-[9px]"
                >
                  {t}s
                </text>
              </g>
            )
          })}

          {/* 4 Probability Curves */}
          <path d={paths.speech} fill="none" stroke={COLORS.speech} strokeWidth="1.8" />
          <path d={paths.nonspeech} fill="none" stroke={COLORS.nonspeech} strokeWidth="1.8" />
          <path d={paths.pause} fill="none" stroke={COLORS.pause} strokeWidth="1.8" />
          <path d={paths.end} fill="none" stroke={COLORS.end} strokeWidth="2.2" />

          {/* Playhead vertical line and dot */}
          <line
            x1={playheadX}
            y1={padding.top}
            x2={playheadX}
            y2={height - padding.bottom}
            stroke="#2B2A28"
            strokeWidth="1.5"
          />
          <circle cx={playheadX} cy={padding.top} r="3.5" fill="#2B2A28" />
        </svg>
      </div>

      {/* Legend */}
      <div className="mt-4 flex flex-wrap items-center gap-4 text-xs font-mono">
        <div className="flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ backgroundColor: COLORS.speech }} />
          <span className="text-[#2B2A28]">P(SPEECH)</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ backgroundColor: COLORS.nonspeech }} />
          <span className="text-[#2B2A28]">P(NON_SPEECH)</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ backgroundColor: COLORS.pause }} />
          <span className="text-[#2B2A28]">P(THINKING_PAUSE)</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ backgroundColor: COLORS.end }} />
          <span className="text-[#2B2A28]">P(END_OF_TURN)</span>
        </div>
      </div>

      {/* Realtime Playhead Metrics Box */}
      {activeFrame && (
        <div
          className="mt-4 rounded-xl border border-line bg-[#FBFAF7] p-3 font-mono text-[11px] leading-relaxed text-[#4A4640]"
          data-testid="probability-playhead-stats"
        >
          <span className="text-[#2B2A28]">playhead {currentTime.toFixed(2)} s</span> · frame{' '}
          {activeFrame.frame_index}/{frames.length - 1} ·{' '}
          <span className="text-[#7F9183] font-medium">P(SPEECH) {activeFrame.p_speech.toFixed(4)}</span> ·{' '}
          <span className="text-[#B88775] font-medium">P(NON_SPEECH) {activeFrame.p_nonspeech.toFixed(4)}</span> ·{' '}
          <span className="text-[#C9A227] font-medium">P(THINKING_PAUSE) {activeFrame.p_pause.toFixed(4)}</span> ·{' '}
          <span className="text-[#6B7A8A] font-semibold">P(END_OF_TURN) {activeFrame.p_end.toFixed(4)}</span> · state{' '}
          <span className="text-[#2B2A28] font-semibold">{activeFrame.state || 'LISTENING'}</span> · action{' '}
          <span className="text-[#2B2A28] font-semibold">{activeFrame.action || 'none'}</span>
        </div>
      )}

      {/* Descriptive Text Summary */}
      {summaryStats && (
        <p className="mt-4 text-xs leading-relaxed text-[#4A4640]">
          <strong className="text-[#2B2A28]">Text summary.</strong> {frames.length} frames sampled at{' '}
          {timeline.sampling_rate_hz} Hz ({timeline.hop_length_ms} ms hop) over {duration.toFixed(2)} s of
          caller-channel audio. Mean probability per series: P(SPEECH) {summaryStats.meanSpeech}, P(NON_SPEECH){' '}
          {summaryStats.meanNonspeech}, P(THINKING_PAUSE) {summaryStats.meanPause}, P(END_OF_TURN){' '}
          {summaryStats.meanEnd}. Strongest single P(END_OF_TURN) frame: {summaryStats.maxEndTime} s at{' '}
          {summaryStats.maxEndP}. Gatekeeper states across the clip:{' '}
          {Object.entries(summaryStats.stateCounts)
            .map(([st, c]) => `${st} (${c} frames)`)
            .join(', ')}
          .
        </p>
      )}
    </div>
  )
}
