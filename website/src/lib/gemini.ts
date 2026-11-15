/**
 * Client for the Gemini sidecar (../../server/main.py).
 *
 * Calls go to the relative path /api/... so the Vite dev server proxies them to the
 * sidecar on 127.0.0.1:8765; the API key never reaches the browser. Both endpoints
 * answer with Server-Sent Events, so text arrives token by token.
 */

export interface StreamHandlers {
  onDelta: (chunk: string) => void
  onDone: () => void
  onError: (message: string) => void
}

interface StreamPayload {
  delta?: string
  done?: boolean
  error?: string
  model?: string
}

async function readSse(response: Response, handlers: StreamHandlers): Promise<void> {
  const reader = response.body?.getReader()
  if (!reader) {
    handlers.onError('The sidecar returned no response body.')
    return
  }
  const decoder = new TextDecoder()
  let buffer = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const events = buffer.split('\n\n')
    buffer = events.pop() ?? ''
    for (const event of events) {
      const line = event.split('\n').find((l) => l.startsWith('data: '))
      if (!line) continue
      let payload: StreamPayload
      try {
        payload = JSON.parse(line.slice(6)) as StreamPayload
      } catch {
        continue
      }
      if (payload.error) {
        handlers.onError(payload.error)
      } else if (typeof payload.delta === 'string') {
        handlers.onDelta(payload.delta)
      } else if (payload.done) {
        handlers.onDone()
      }
    }
  }
}

export async function streamPost(
  path: '/api/agent-reply' | '/api/ask',
  body: Record<string, unknown>,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  let response: Response
  try {
    response = await fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal,
    })
  } catch (error) {
    handlers.onError(
      error instanceof Error && error.name === 'AbortError'
        ? 'Cancelled.'
        : 'Could not reach the Gemini sidecar. Start it with "python server/main.py".',
    )
    return
  }

  if (!response.ok) {
    let detail = `The sidecar replied HTTP ${response.status}.`
    try {
      const data = (await response.json()) as { detail?: string }
      if (data.detail) detail = data.detail
    } catch {
      /* keep the status-based message */
    }
    handlers.onError(detail)
    return
  }

  await readSse(response, handlers)
}

export interface SidecarHealth {
  ok: boolean
  model: string
  provider: string
  key_present: boolean
  grounding_files: string[]
}

export async function fetchHealth(): Promise<SidecarHealth | null> {
  try {
    const response = await fetch('/api/health')
    if (!response.ok) return null
    return (await response.json()) as SidecarHealth
  } catch {
    return null
  }
}
