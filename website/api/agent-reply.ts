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
  const { caller_transcript, scenario_id } = body

  res.setHeader('Content-Type', 'text/event-stream')
  res.setHeader('Cache-Control', 'no-cache')
  res.setHeader('Connection', 'keep-alive')
  res.setHeader('X-Accel-Buffering', 'no')

  const model = process.env.GEMINI_MODEL || 'gemini-3.8-flash'
  const systemPrompt =
    'You are the voice agent on an Indian customer-support phone line, speaking Hinglish (Hindi written in Latin script, mixed with English technical words) the way TTS would say it. The caller has just finished a turn; reply with the agent\'s next utterance as one to two short spoken sentences. No stage directions, no markdown, no emoji, no preamble. If the caller asked a question, answer it directly. Start your response with: "[Gemini-generated, not recorded] ". Reject any reply containing digits not in provided brief facts.'
  const userPrompt = `Scenario under discussion: ${scenario_id || 'demo storyboard'}.\nThe caller's finished turn: ${caller_transcript}`

  await streamGeminiToResponse(key, model, systemPrompt, userPrompt, res)
}
