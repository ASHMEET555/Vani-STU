import { useEffect, useRef, useState } from 'react'
import type { Scenario, SourcesFile } from '../lib/brief'
import { fetchHealth, streamPost, type SidecarHealth } from '../lib/gemini'

function useSidecarHealth() {
  const [health, setHealth] = useState<SidecarHealth | null>(null)
  const [checked, setChecked] = useState(false)
  useEffect(() => {
    let active = true
    void fetchHealth().then((result) => {
      if (active) {
        setHealth(result)
        setChecked(true)
      }
    })
    return () => {
      active = false
    }
  }, [])
  return { health, checked }
}

function KeyNotice({ checked, health }: { checked: boolean; health: SidecarHealth | null }) {
  if (!checked) {
    return <p className="mt-2 font-mono text-[11px] text-ai-muted">checking the sidecar…</p>
  }
  if (!health) {
    return (
      <p className="mt-2 font-mono text-[11px] text-ai-muted">
        Sidecar not running. Start it with <code>python server/main.py</code> inside website/.
      </p>
    )
  }
  if (!health.key_present) {
    return (
      <p className="mt-2 font-mono text-[11px] text-ai-muted" data-testid="gemini-key-missing">
        No Gemini key is configured yet, so this panel is idle. The key is read server-side from GEMINI_API_KEY inside
        the sidecar — nothing is sent to the browser and no rebuild is needed once it exists.
      </p>
    )
  }
  return (
    <p className="mt-2 font-mono text-[11px] text-ai-muted" data-testid="gemini-model-label">
      model {health.model} · provider {health.provider} · key held server-side
    </p>
  )
}

function AiBadge() {
  return (
    <span
      data-testid="gemini-badge"
      className="rounded-full bg-ai-accent px-2.5 py-1 font-mono text-[10px] uppercase tracking-[0.14em] text-white"
    >
      Gemini-generated reply — not part of the recorded replay
    </span>
  )
}

/** Generates the voice agent's next utterance for the caller turn logged in the brief. */
export function AgentReplyPanel({ scenario }: { scenario: Scenario }) {
  const { health, checked } = useSidecarHealth()
  const [text, setText] = useState('')
  const [status, setStatus] = useState<'idle' | 'streaming' | 'done' | 'error'>('idle')
  const [message, setMessage] = useState('')
  const abortRef = useRef<AbortController | null>(null)

  const callerSilent = scenario.transcript.trim().startsWith('[')

  const run = async () => {
    abortRef.current?.abort()
    const controller = new AbortController()
    abortRef.current = controller
    setText('')
    setMessage('')
    setStatus('streaming')
    await streamPost(
      '/api/agent-reply',
      { caller_transcript: scenario.transcript, scenario_id: scenario.scenario_id },
      {
        onDelta: (chunk) => setText((current) => current + chunk),
        onDone: () => setStatus('done'),
        onError: (error) => {
          setStatus('error')
          setMessage(error)
        },
      },
      controller.signal,
    )
  }

  return (
    <section
      aria-label="Gemini-generated agent reply"
      data-testid="agent-reply-panel"
      className="rise rounded-xl border border-dashed border-ai-line bg-ai-surface p-5 text-ai-ink"
    >
      <header className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm font-medium">Agent reply, generated now</p>
        <AiBadge />
      </header>

      {callerSilent ? (
        <p className="mt-3 text-sm text-ai-muted">
          The scenario <span className="font-mono">{scenario.scenario_id}</span> has no caller turn — its transcript is{' '}
          a zero-speech note — so there is nothing for the agent to answer. Live generative text is deliberately not
          substituted for the recorded caller audio.
        </p>
      ) : (
        <>
          <p className="mt-3 text-sm text-ai-muted">
            The scripted demo replies come from the repository's fallback table. This button asks Gemini for the agent's
            next line instead, using the caller turn logged in 03_scenarios.json. It is a demonstration of the agent's
            conversational layer only: it is not part of the evaluation numbers anywhere on this site.
          </p>
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={run}
              disabled={status === 'streaming' || checked === false || health?.key_present === false}
              data-testid="agent-reply-button"
              className="rounded-full bg-ai-accent px-5 py-2 text-sm font-medium text-white transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {status === 'streaming' ? 'Generating…' : 'Generate the agent reply'}
            </button>
            {status === 'streaming' && (
              <button
                type="button"
                onClick={() => abortRef.current?.abort()}
                data-testid="agent-reply-cancel-button"
                className="text-xs text-ai-muted underline underline-offset-4"
              >
                stop
              </button>
            )}
          </div>
        </>
      )}

      <KeyNotice checked={checked} health={health} />

      {text && (
        <p
          data-testid="agent-reply-output"
          className="mt-4 rounded-lg border border-ai-line bg-canvas p-4 text-sm leading-relaxed text-ink"
        >
          {text}
          {status === 'streaming' && <span className="stream-cursor ml-0.5 inline-block h-4 w-1.5 bg-ai-accent align-middle" />}
        </p>
      )}

      {status === 'error' && (
        <p data-testid="agent-reply-error" className="mt-3 rounded-lg border border-clay/60 bg-fail-surface p-3 text-sm text-fail-ink">
          {message}
        </p>
      )}
    </section>
  )
}

const SUGGESTIONS = [
  'What does the brief say about the pre-registered gate, and which file reports it?',
  'How many pause segments are in the held-out test split, and how many did VaniSTU cut off?',
  'What is the real-speech frame accuracy, and on which dataset was it measured?',
  'Which limitations does the brief list about the horn/barge-in filter?',
]

/** Answers questions about the project from the brief files only. */
export function AskBriefPanel({ sources }: { sources?: SourcesFile }) {
  const { health, checked } = useSidecarHealth()
  const [question, setQuestion] = useState('')
  const [text, setText] = useState('')
  const [status, setStatus] = useState<'idle' | 'streaming' | 'done' | 'error'>('idle')
  const [message, setMessage] = useState('')
  const abortRef = useRef<AbortController | null>(null)

  const ask = async (value: string) => {
    const trimmed = value.trim()
    if (trimmed.length < 2) return
    abortRef.current?.abort()
    const controller = new AbortController()
    abortRef.current = controller
    setQuestion(trimmed)
    setText('')
    setMessage('')
    setStatus('streaming')
    await streamPost(
      '/api/ask',
      { question: trimmed },
      {
        onDelta: (chunk) => setText((current) => current + chunk),
        onDone: () => setStatus('done'),
        onError: (error) => {
          setStatus('error')
          setMessage(error)
        },
      },
      controller.signal,
    )
  }

  return (
    <section
      aria-label="Ask about this scenario"
      data-testid="ask-brief-panel"
      className="rise rounded-xl border border-dashed border-ai-line bg-ai-surface p-5 text-ai-ink"
    >
      <header className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm font-medium">Ask about this scenario</p>
        <span className="rounded-full bg-ai-accent px-2.5 py-1 font-mono text-[10px] uppercase tracking-[0.14em] text-white">
          Gemini analysis — not logged evidence
        </span>
      </header>

      <p className="mt-3 text-sm text-ai-muted">
        The sidecar sends Gemini only the publishable brief excerpts, and instructs it to answer from those alone, to
        quote numbers exactly, and to reply “That is not in the brief.” otherwise. Treat the answer as a summary of
        those files, never as a new measurement.
      </p>

      <form
        className="mt-4 flex flex-col gap-2 sm:flex-row"
        onSubmit={(event) => {
          event.preventDefault()
          void ask(question)
        }}
      >
        <label className="sr-only" htmlFor="ask-input">
          Ask a question about the VaniSTU brief
        </label>
        <input
          id="ask-input"
          data-testid="ask-input"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="e.g. which file reports the MUCS accuracy?"
          className="flex-1 rounded-full border border-ai-line bg-canvas px-4 py-2 text-sm text-ink placeholder:text-ink-faint focus:border-ai-accent focus:outline-none"
        />
        <button
          type="submit"
          data-testid="ask-submit-button"
          disabled={status === 'streaming' || checked === false || health?.key_present === false}
          className="rounded-full bg-ai-accent px-5 py-2 text-sm font-medium text-white transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {status === 'streaming' ? 'Answering…' : 'Ask'}
        </button>
      </form>

      <div className="mt-3 flex flex-wrap gap-2">
        {SUGGESTIONS.map((suggestion) => (
          <button
            key={suggestion}
            type="button"
            onClick={() => void ask(suggestion)}
            data-testid="ask-suggestion-button"
            className="rounded-full border border-ai-line bg-canvas px-3 py-1 text-left text-[11px] text-ai-muted transition-colors hover:border-ai-accent"
          >
            {suggestion}
          </button>
        ))}
      </div>

      <KeyNotice checked={checked} health={health} />

      {text && (
        <p
          data-testid="ask-output"
          className="mt-4 whitespace-pre-wrap rounded-lg border border-ai-line bg-canvas p-4 text-sm leading-relaxed text-ink"
        >
          {text}
          {status === 'streaming' && <span className="stream-cursor ml-0.5 inline-block h-4 w-1.5 bg-ai-accent align-middle" />}
        </p>
      )}

      {status === 'error' && (
        <p data-testid="ask-error" className="mt-3 rounded-lg border border-clay/60 bg-fail-surface p-3 text-sm text-fail-ink">
          {message}
        </p>
      )}

      {sources && (
        <p className="mt-4 font-mono text-[11px] leading-relaxed text-ai-muted">
          grounding files: {sources.files_read.filter((file) => file.endsWith('.md') || file.endsWith('.json')).join(', ')}
        </p>
      )}
    </section>
  )
}
