export async function streamGeminiToResponse(
  apiKey: string,
  model: string,
  systemPrompt: string,
  userPrompt: string,
  res: any,
) {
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
