import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import fs from 'node:fs'
import path from 'node:path'

// Candidate locations for GEMINI_API_KEY without ever exposing to browser
function getGeminiApiKey(): string {
  if (process.env.GEMINI_API_KEY) return process.env.GEMINI_API_KEY
  const candidates = [
    path.resolve(import.meta.dirname, 'server', '.env'),
    path.resolve(import.meta.dirname, '.env'),
    path.resolve(import.meta.dirname, '..', '.env'),
    path.resolve(import.meta.dirname, '..', 'backend', '.env'),
    path.resolve(process.cwd(), '.env'),
    path.resolve(process.cwd(), '..', '.env'),
  ]
  for (const file of candidates) {
    if (fs.existsSync(file)) {
      try {
        const lines = fs.readFileSync(file, 'utf8').split(/\r?\n/)
        for (const line of lines) {
          const match = line.match(/^\s*GEMINI_API_KEY\s*=\s*(.*)$/)
          if (match) {
            const raw = match[1].trim().replace(/^['"]|['"]$/g, '')
            if (raw) return raw
          }
        }
      } catch {}
    }
  }
  return ''
}

const GROUNDING_FILES = [
  '01_project_summary.md',
  '02_metrics.json',
  '03_scenarios.json',
  '06_figures/captions.md',
  '08_claims_and_honesty.md',
  '10_limitations_v2.md',
]

function buildContext(): string {
  const briefDir = path.resolve(import.meta.dirname, '..', 'website_brief')
  const chunks: string[] = []
  for (const name of GROUNDING_FILES) {
    const p = path.join(briefDir, name)
    if (!fs.existsSync(p)) {
      chunks.push(`[${name}: not available]`)
      continue
    }
    const text = fs.readFileSync(p, 'utf8')
    chunks.push(`[${name}]\n${text.slice(0, 18000)}`)
  }
  return chunks.join('\n\n').slice(0, 60000)
}

function geminiDevMiddleware() {
  return {
    name: 'gemini-dev-api',
    configureServer(server: any) {
      server.middlewares.use(async (req: any, res: any, next: any) => {
        const url = req.url?.split('?')[0]

        if (url === '/api/health' && req.method === 'GET') {
          const key = getGeminiApiKey()
          const model = process.env.GEMINI_MODEL || 'gemini-3.8-flash'
          const briefDir = path.resolve(import.meta.dirname, '..', 'website_brief')
          const groundingFiles = GROUNDING_FILES.filter((f) => fs.existsSync(path.join(briefDir, f)))
          res.setHeader('Content-Type', 'application/json')
          res.end(
            JSON.stringify({
              ok: true,
              model,
              provider: 'google',
              key_present: Boolean(key),
              grounding_files: groundingFiles,
            }),
          )
          return
        }

        if (url === '/api/agent-reply' && req.method === 'POST') {
          const key = getGeminiApiKey()
          if (!key) {
            res.statusCode = 503
            res.setHeader('Content-Type', 'application/json')
            res.end(
              JSON.stringify({
                detail: 'Gemini not configured',
                hint: 'Add GEMINI_API_KEY server-side; the key is never sent to the client.',
              }),
            )
            return
          }

          let body = ''
          req.on('data', (chunk: Buffer) => {
            body += chunk.toString()
          })
          req.on('end', async () => {
            try {
              const { caller_transcript, scenario_id } = JSON.parse(body || '{}')
              res.setHeader('Content-Type', 'text/event-stream')
              res.setHeader('Cache-Control', 'no-cache')
              res.setHeader('Connection', 'keep-alive')
              res.setHeader('X-Accel-Buffering', 'no')

              const model = process.env.GEMINI_MODEL || 'gemini-3.8-flash'
              const systemPrompt =
                'You are the voice agent on an Indian customer-support phone line, speaking Hinglish (Hindi written in Latin script, mixed with English technical words) the way TTS would say it. The caller has just finished a turn; reply with the agent\'s next utterance as one to two short spoken sentences. No stage directions, no markdown, no emoji, no preamble. If the caller asked a question, answer it directly. Start your response with: "[Gemini-generated, not recorded] ". Reject any reply containing digits not in provided brief facts.'
              const userPrompt = `Scenario under discussion: ${scenario_id || 'demo storyboard'}.\nThe caller's finished turn: ${caller_transcript}`

              await streamGeminiRest(key, model, systemPrompt, userPrompt, res)
            } catch (err: any) {
              res.write(`data: ${JSON.stringify({ error: err.message })}\n\n`)
              res.end()
            }
          })
          return
        }

        if (url === '/api/ask' && req.method === 'POST') {
          const key = getGeminiApiKey()
          if (!key) {
            res.statusCode = 503
            res.setHeader('Content-Type', 'application/json')
            res.end(
              JSON.stringify({
                detail: 'Gemini not configured',
                hint: 'Add GEMINI_API_KEY server-side; the key is never sent to the client.',
              }),
            )
            return
          }

          let body = ''
          req.on('data', (chunk: Buffer) => {
            body += chunk.toString()
          })
          req.on('end', async () => {
            try {
              const { question } = JSON.parse(body || '{}')
              res.setHeader('Content-Type', 'text/event-stream')
              res.setHeader('Cache-Control', 'no-cache')
              res.setHeader('Connection', 'keep-alive')
              res.setHeader('X-Accel-Buffering', 'no')

              const model = process.env.GEMINI_MODEL || 'gemini-3.8-flash'
              const context = buildContext()
              const systemPrompt =
                'You answer questions about the VaniSTU turn-taking project using ONLY the brief excerpts provided in the user message. Rules: quote numbers exactly as they appear in the excerpts, never round, never estimate, never add outside knowledge, and name the source file you took a number from. Reject any reply containing digits not in provided brief facts. If the excerpts do not contain the answer, reply with exactly: \'That is not in the brief.\' Never claim the system works on live calls or is production ready. Keep answers under 120 words, in plain English. Start your response with: "[Gemini-generated, not recorded] ".'
              const userPrompt = `=== BRIEF EXCERPTS ===\n${context}\n=== END OF EXCERPTS ===\n\nQuestion: ${question}`

              await streamGeminiRest(key, model, systemPrompt, userPrompt, res)
            } catch (err: any) {
              res.write(`data: ${JSON.stringify({ error: err.message })}\n\n`)
              res.end()
            }
          })
          return
        }

        next()
      })
    },
  }
}

async function streamGeminiRest(apiKey: string, model: string, systemPrompt: string, userPrompt: string, res: any) {
  const modelCandidates = [model, 'gemini-3.5-flash-lite'].filter((m, i, arr) => arr.indexOf(m) === i)
  let lastError = ''

  for (const activeModel of modelCandidates) {
    const apiUrl = `https://generativelanguage.googleapis.com/v1beta/models/${activeModel}:streamGenerateContent?alt=sse&key=${apiKey}`
    let response: Response
    try {
      response = await fetch(apiUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          systemInstruction: {
            parts: [{ text: systemPrompt }],
          },
          contents: [
            {
              role: 'user',
              parts: [{ text: userPrompt }],
            },
          ],
          generationConfig: {
            temperature: 0.2,
          },
        }),
      })
    } catch (e: any) {
      lastError = e.message
      continue
    }

    if (response.status === 429 || response.status === 503 || response.status === 404) {
      const errText = await response.text()
      lastError = `Gemini API HTTP ${response.status}: ${errText.slice(0, 300)}`
      continue
    }

    if (!response.ok) {
      const errorText = await response.text()
      res.write(`data: ${JSON.stringify({ error: `Gemini API HTTP ${response.status}: ${errorText.slice(0, 300)}` })}\n\n`)
      res.end()
      return
    }

    const reader = response.body?.getReader()
    if (!reader) {
      res.write(`data: ${JSON.stringify({ error: 'No response body from Gemini' })}\n\n`)
      res.end()
      return
    }

    const decoder = new TextDecoder()
    let buffer = ''
    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() ?? ''
      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            const geminiData = JSON.parse(line.slice(6))
            const parts = geminiData?.candidates?.[0]?.content?.parts || []
            for (const part of parts) {
              if (part?.text) {
                res.write(`data: ${JSON.stringify({ delta: part.text })}\n\n`)
              }
            }
          } catch {}
        }
      }
    }

    res.write(`data: ${JSON.stringify({ done: true, model: activeModel })}\n\n`)
    res.end()
    return
  }

  res.write(`data: ${JSON.stringify({ error: lastError || 'All Gemini model candidates failed' })}\n\n`)
  res.end()
}

export default defineConfig({
  plugins: [react(), tailwindcss(), geminiDevMiddleware()],
  server: {
    host: '0.0.0.0',
    port: 3000,
    strictPort: true,
    allowedHosts: true,
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
  },
})
