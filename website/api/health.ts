export default function handler(req: any, res: any) {
  res.setHeader('Content-Type', 'application/json')
  res.setHeader('Access-Control-Allow-Origin', '*')
  if (req.method === 'OPTIONS') {
    res.status(200).end()
    return
  }

  const key = process.env.GEMINI_API_KEY || ''
  const model = process.env.GEMINI_MODEL || 'gemini-3.8-flash'

  res.status(200).json({
    ok: true,
    model,
    provider: 'google',
    key_present: Boolean(key),
    grounding_files: [
      '01_project_summary.md',
      '02_metrics.json',
      '03_scenarios.json',
      '06_figures/captions.md',
      '08_claims_and_honesty.md',
      '10_limitations_v2.md',
    ],
  })
}
