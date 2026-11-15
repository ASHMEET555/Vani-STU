import { GROUNDING_CONTEXT } from './_context'
import { streamGeminiToResponse } from './_gemini'

export default async function handler(req: any, res: any) {
  res.setHeader('Access-Control-Allow-Origin', '*')
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type')
  if (req.method === 'OPTIONS') {
    res.status(200).end()
    return
  }

  if (req.method !== 'POST') {
    res.status(405).json({ detail: 'Method not allowed' })
    return
  }

  const key = process.env.GEMINI_API_KEY
  if (!key) {
    res.status(503).json({
      detail: 'Gemini not configured',
      hint: 'Add GEMINI_API_KEY under Vercel Project Settings > Environment Variables.',
    })
    return
  }

  const body = typeof req.body === 'string' ? JSON.parse(req.body || '{}') : req.body || {}
  const { question } = body

  res.setHeader('Content-Type', 'text/event-stream')
  res.setHeader('Cache-Control', 'no-cache')
  res.setHeader('Connection', 'keep-alive')
  res.setHeader('X-Accel-Buffering', 'no')

  const model = process.env.GEMINI_MODEL || 'gemini-3.8-flash'
  const systemPrompt =
    'You answer questions about the VaniSTU turn-taking project using ONLY the brief excerpts provided in the user message. Rules: quote numbers exactly as they appear in the excerpts, never round, never estimate, never add outside knowledge, and name the source file you took a number from. Reject any reply containing digits not in provided brief facts. If the excerpts do not contain the answer, reply with exactly: \'That is not in the brief.\' Never claim the system works on live calls or is production ready. Keep answers under 120 words, in plain English. Start your response with: "[Gemini-generated, not recorded] ".'
  const userPrompt = `=== BRIEF EXCERPTS ===\n${GROUNDING_CONTEXT}\n=== END OF EXCERPTS ===\n\nQuestion: ${question}`

  await streamGeminiToResponse(key, model, systemPrompt, userPrompt, res)
}
