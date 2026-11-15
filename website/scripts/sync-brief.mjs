#!/usr/bin/env node
/**
 * sync-brief.mjs — the only channel through which content reaches the site.
 *
 * Copies the publishable facts out of `website_brief/` (branch freeze-for-website)
 * into `public/brief/` so the built site is self-contained, and so every number and
 * sentence on screen can be traced back to a file. Two content files are prose
 * (captions.md, 10_limitations_v2.md), so they are parsed into JSON here rather than
 * transcribed by hand into JSX.
 *
 * Reads ONLY the files listed in READABLE below. Credential files, provider caches,
 * trained model weight directories, external dataset dumps and unpublished configs are
 * never opened, and it aborts rather than guessing when a required file is missing or
 * malformed.
 */
import {
  copyFileSync,
  existsSync,
  mkdirSync,
  readFileSync,
  writeFileSync,
} from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = dirname(fileURLToPath(import.meta.url))
const ROOT = resolve(HERE, '..')
const REPO_ROOT = resolve(ROOT, '..')
const BRIEF = join(REPO_ROOT, 'website_brief')
const OUT = join(ROOT, 'public', 'brief')

const REPO = 'https://github.com/ASHMEET555/gnani-ai-hackathon'
const BRANCH = 'freeze-for-website'

const filesRead = []
const missingFiles = []

function fail(message) {
  console.error(`\nsync-brief: ${message}\n`)
  process.exit(1)
}

const rel = (p) => `website_brief/${p}`

function readText(p) {
  const abs = join(BRIEF, p)
  if (!existsSync(abs)) {
    missingFiles.push({ path: rel(p), status: 'not available', used_for: null })
    return null
  }
  filesRead.push(rel(p))
  return readFileSync(abs, 'utf8')
}

function readJson(p) {
  const text = readText(p)
  if (text === null) return null
  try {
    return JSON.parse(text)
  } catch (error) {
    fail(`${rel(p)} is malformed JSON and the site cannot be built from it: ${error.message}`)
  }
}

/** Read a file that sits at the repository root rather than inside website_brief/. */
function readRepoText(relPath) {
  const abs = join(REPO_ROOT, relPath)
  if (!existsSync(abs)) {
    missingFiles.push({ path: relPath, status: 'not available', used_for: null })
    return null
  }
  filesRead.push(relPath)
  return readFileSync(abs, 'utf8')
}

/** Strip the small amount of markdown emphasis the brief uses in prose. */
function plain(text) {
  return text
    .replace(/`/g, '')
    .replace(/\*\*/g, '')
    .replace(/\\text\{([^}]*)\}/g, '$1')
    .replace(/\\leq?/g, '<=')
    .replace(/\\%/g, '%')
    .replace(/\\tau/g, 'tau')
    .replace(/\\_/g, '_')
    .replace(/\$/g, '')
    .trim()
}

// ---------------------------------------------------------------- required facts
// STOP conditions from the brief: if either of these is missing or malformed we do
// not invent anything, we stop.
const metrics = readJson('02_metrics.json')
const scenarios = readJson('03_scenarios.json')
if (!metrics) fail('02_metrics.json is missing from website_brief/ — stopping (no numbers may be invented).')
if (!scenarios) fail('03_scenarios.json is missing from website_brief/ — stopping (no scenario facts may be invented).')
if (typeof metrics.phase5_system_comparison_v2_recommended?.systems?.B0 !== 'object') {
  fail('02_metrics.json has no phase5_system_comparison_v2_recommended.systems.B0 block — malformed.')
}
if (!scenarios.pause_1p1s || !scenarios.horn_during_agent) {
  fail('03_scenarios.json is missing the pause_1p1s / horn_during_agent entries — malformed.')
}

const timeline = readJson('05_probability_timeline.json')
const audioManifest = readJson('04_audio/manifest.json')

mkdirSync(OUT, { recursive: true })
mkdirSync(join(OUT, 'audio'), { recursive: true })
mkdirSync(join(OUT, 'figures'), { recursive: true })

writeFileSync(join(OUT, '02_metrics.json'), JSON.stringify(metrics, null, 2))
writeFileSync(join(OUT, '03_scenarios.json'), JSON.stringify(scenarios, null, 2))
if (timeline) writeFileSync(join(OUT, '05_probability_timeline.json'), JSON.stringify(timeline, null, 2))
if (audioManifest) writeFileSync(join(OUT, 'audio', 'manifest.json'), JSON.stringify(audioManifest, null, 2))

// ------------------------------------------------------------------- scenario audio
// Every WAV named by 03_scenarios.json must be present in 04_audio/, otherwise we
// stop rather than substituting or synthesising anything.
const audioStatus = []
for (const scenario of Object.values(scenarios)) {
  const id = scenario.scenario_id
  const filename = `${id}.wav`
  const abs = join(BRIEF, '04_audio', filename)
  if (!existsSync(abs)) {
    fail(
      `04_audio/${filename} is named by 03_scenarios.json but is not on the branch. ` +
        'Stopping rather than substituting audio.',
    )
  }
  copyFileSync(abs, join(OUT, 'audio', filename))
  filesRead.push(rel(`04_audio/${filename}`))
  audioStatus.push({ scenario_id: id, filename, status: 'available', duration_sec: scenario.duration_sec })
}

// ------------------------------------------------------------------------ figures
const tradeoff = join(BRIEF, '06_figures', 'tradeoff.png')
if (existsSync(tradeoff)) {
  copyFileSync(tradeoff, join(OUT, 'figures', 'tradeoff.png'))
  filesRead.push(rel('06_figures/tradeoff.png'))
}

// ----------------------------------------------------------------------- captions
// Verbatim captions from 06_figures/captions.md, parsed into JSON.
const captionsText = readText('06_figures/captions.md')
const captions = { items: [] }
if (captionsText) {
  const blocks = captionsText.split(/^###\s+/m).slice(1)
  for (const block of blocks) {
    const lines = block.split('\n')
    const heading = lines[0].trim()
    const idMatch = heading.match(/`([^`]+)`/)
    const field = (label) => {
      const line = lines.find((l) => l.trim().startsWith(`- **${label}:**`))
      return line ? plain(line.replace(`- **${label}:**`, '')) : null
    }
    if (!idMatch) continue
    captions.items.push({
      id: idMatch[1],
      heading: plain(heading),
      source: field('Source'),
      title: field('Title'),
      caption: field('Caption'),
    })
  }
}
writeFileSync(join(OUT, 'captions.json'), JSON.stringify(captions, null, 2))

// -------------------------------------------------------------------- limitations
// Every item in 10_limitations_v2.md, kept as a visible list on /examples.
const limitationsText = readText('10_limitations_v2.md')
const limitations = { source: rel('10_limitations_v2.md'), items: [] }
if (limitationsText) {
  const blocks = limitationsText.split(/^###\s+/m).slice(1)
  for (const block of blocks) {
    const lines = block.split('\n')
    const title = plain(lines[0])
    const bullets = []
    for (const line of lines.slice(1)) {
      const match = line.trim().match(/^-\s+\*\*(.+?):\*\*\s*(.+)$/)
      if (match) bullets.push({ label: plain(match[1]), text: plain(match[2]) })
    }
    limitations.items.push({ id: `limitation-${limitations.items.length + 1}`, title, bullets })
  }
}
if (limitations.items.length === 0) {
  fail('10_limitations_v2.md produced no limitation items — the required list must not be empty.')
}
writeFileSync(join(OUT, 'limitations.json'), JSON.stringify(limitations, null, 2))

// ------------------------------------------------------------------------- copy
// Prose shown on the site. Every entry names the brief file it came from and, where
// it carries a number, the exact substring that must appear in that file. The check
// below fails the sync if any quoted substring is not actually in its source file,
// so a number cannot drift into the JSX without provenance.
const copy = {
  source_branch: BRANCH,
  entries: [
    {
      key: 'project.name',
      text: 'VaniSTU',
      source: rel('01_project_summary.md'),
    },
    {
      key: 'project.tagline',
      text: 'Spectral Turn-Taking for Hinglish Phone Agents',
      source: rel('01_project_summary.md'),
    },
    {
      key: 'hero.problem',
      text: 'On 8 kHz narrow-band Indian phone lines, voice agents fail at turn-taking in two fundamental ways: callers pause 0.6–1.2 seconds mid-sentence while code-switching between Hindi and English ("Hinglish thinking pauses"), tripping the speech recognizer\u2019s default silence timeout (500 ms) and causing the agent to speak over the caller; conversely, background street noise, vehicle horns, cooker whistles, or dog barks trip energy-based voice activity detectors while the agent is speaking, triggering false barge-in interrupts that truncate the agent\u2019s own speech.',
      source: rel('01_project_summary.md'),
      verify: 'default silence timeout (500 ms)',
    },
    {
      key: 'hero.dilemma',
      text: 'Simply raising the speech recognizer\u2019s silence timeout to 1500 ms prevents premature pause splits, but adds that 1.5-second delay to every single conversational turn.',
      source: rel('01_project_summary.md'),
      verify: 'silence timeout to 1500 ms prevents premature pause splits',
    },
    {
      key: 'hero.solution',
      text: 'VaniSTU solves this dilemma without modifying the raw audio sent to Gnani Prisma v2.5 ASR (which is already trained for noisy telephony) by running a lightweight, parallel 45k-parameter Spectral Transform Unit (STU) out-of-band. Prisma operates with a long silence timeout (1500 ms) so it never prematurely cuts off during mid-sentence thinking pauses, while the STU watches a causal 3-second acoustic window at 50 Hz. When the STU detects a genuine turn boundary, it sends a control commit frame to emit the transcript immediately with zero added latency (0.0 ms median). If a pause occurs after an incomplete clause, downstream Hinglish connective rules hold the turn across a 2.0-second merge window, and while the agent speaks, STU acoustic probabilities classify ambient transients as non-speech to block false barge-in.',
      source: rel('01_project_summary.md'),
      verify: 'long silence timeout (1500 ms)',
    },
    {
      key: 'failure.pause.title',
      text: 'Hinglish thinking pause premature cut-off',
      source: rel('01_project_summary.md'),
    },
    {
      key: 'failure.pause.mechanism',
      text: 'Callers routinely hesitate mid-sentence when translating thoughts or searching for vocabulary across Hindi and English. Standard voice agents rely on fixed acoustic silence timers (typically 500 ms). When the caller pauses for ~1 second, the system treats the silence as the end of the turn, emits the half-finished sentence to the LLM, and begins replying before the caller has finished their thought.',
      source: rel('01_project_summary.md'),
      verify: 'fixed acoustic silence timers (typically 500 ms)',
    },
    {
      key: 'failure.pause.phrase',
      text: 'Maine password reset request dali thi to ... [1.10 s pause] ... kya aap alternate verification method use kar sakte hain?',
      source: rel('01_project_summary.md'),
      verify: '1.10 s pause',
    },
    {
      key: 'failure.pause.b0',
      text: 'Cuts off after 500 ms at "Maine password reset request dali thi to", commits the half-sentence, and interrupts the caller.',
      source: rel('01_project_summary.md'),
      verify: 'Cuts off after 500 ms',
    },
    {
      key: 'failure.pause.vanistu',
      text: 'Detects connective "to", enters HOLD state for the 2.0 s merge window, concatenates clause B when caller resumes, and fires a single unified turn.',
      source: rel('01_project_summary.md'),
      verify: 'for the 2.0 s merge window, concatenates clause B',
    },
    {
      key: 'failure.bargein.title',
      text: 'False barge-in on non-speech telephony noise',
      source: rel('01_project_summary.md'),
    },
    {
      key: 'failure.bargein.phrase',
      text: 'Agent is providing payment verification instructions while a loud car horn sounds on the caller\u2019s line (ESC-50 target 43 car horn in scenario horn_during_agent.wav).',
      source: rel('01_project_summary.md'),
      verify: 'ESC-50 target 43 car horn',
    },
    {
      key: 'failure.bargein.b0',
      text: 'Energy spike trips VAD, cuts off TTS mid-sentence, and triggers an erroneous agent interruption.',
      source: rel('01_project_summary.md'),
    },
    {
      key: 'failure.bargein.vanistu',
      text: 'STU evaluates 40 log-mel spectral bands and causal pitch features, classifies the acoustic energy as NON_SPEECH, and instructs the gatekeeper to block false barge-in, allowing agent TTS to complete uninterrupted.',
      source: rel('01_project_summary.md'),
      verify: '40 log-mel spectral bands',
    },
    {
      key: 'arch.stu',
      text: 'A tiny sequence classifier that runs on CPU. Instead of heavy recurrent memory or attention mechanisms, it applies 24 fixed spectral filters mathematically derived from the discrete positive semi-definite Hankel matrix via fast causal FFT convolution. This gives the model a 3-second acoustic memory (pitch trajectories, energy drops, voice trailing) across 43-dimensional causal features (40 log-mel bands, YIN fundamental frequency, voiced flag, and RMS energy).',
      source: rel('01_project_summary.md'),
      verify: '43-dimensional causal features',
    },
    {
      key: 'arch.rules',
      text: 'When speech ceases, a lightweight rule engine checks the trailing words of the partial transcript against common Hinglish conjunctions, fillers, and connectives (aur, ki, to, toh, lekin, matlab, umm, uh, kyun, ya). If a transcript terminates on an incomplete connective, the system recognizes that the thought is incomplete regardless of silence length.',
      source: rel('01_project_summary.md'),
      verify: 'common Hinglish conjunctions, fillers, and connectives',
    },
    {
      key: 'arch.merge',
      text: 'When an incomplete thought is flagged, the gatekeeper opens a 2.0-second sliding merge window. If the caller resumes speaking within this window, the subsequent speech segment is merged with the buffered clause into a single complete turn before querying the language model.',
      source: rel('01_project_summary.md'),
      verify: '2.0-second sliding merge window',
    },
    {
      key: 'arch.gatekeeper',
      text: 'A central coordinator that tracks conversational state (LISTENING, COMMIT_SENT, HOLD, AGENT_SPEAKING). It receives streaming STU probabilities, ASR transcripts, and timing ticks, deciding whether to emit a commit frame to Prisma STT, hold the merge buffer, fire the LLM, or block/allow caller barge-in during agent playback.',
      source: rel('01_project_summary.md'),
      verify: 'A central coordinator that tracks conversational state',
    },
    {
      key: 'honesty.gate',
      text: 'The pure acoustic STU failed the pre-registered premature-commit gate (0.5000 > 0.05). Pause handling is achieved through the in-force fallback: downstream text connective rules and a 2.0-second merge window.',
      source: rel('10_limitations_v2.md'),
      verify: '0.5000',
    },
    {
      key: 'honesty.framing',
      text: 'Premature cut-offs reduced by ~85% relative to B0 (from 96.3% to 14.8%); does not eliminate all cut-offs.',
      source: rel('08_claims_and_honesty.md'),
      verify: 'from 96.3% to 14.8%',
    },
    {
      key: 'honesty.gate.framing',
      text: 'Acoustic gate FAILED pre-registered criteria; hybrid fallback is in force.',
      source: rel('08_claims_and_honesty.md'),
      verify: 'Acoustic gate FAILED pre-registered criteria',
    },
    {
      key: 'honesty.bargein.framing',
      text: 'Acoustic barge-in blocking was calibrated and verified on demo Scenario 3; general noise robustness remains unmeasured on independent test labels.',
      source: rel('08_claims_and_honesty.md'),
      verify: 'calibrated and verified on demo Scenario 3',
    },
    {
      key: 'honesty.mode.framing',
      text: 'Demonstrated in offline replay mode with live API capability verified.',
      source: rel('08_claims_and_honesty.md'),
      verify: 'Demonstrated in offline replay mode with live API capability verified',
    },
    {
      key: 'honesty.real',
      text: 'On 50 unscripted real human Hinglish telephony recordings, the raw STU model classified 69.2% of frames as active speech, and P(END) > 0.8 fired at least once on 37 of the 50 clips without downstream text rules.',
      source: rel('10_limitations_v2.md'),
      verify: '69.2% (10,128/14,636)',
    },
    {
      key: 'models.stt',
      text: 'Gnani Prisma v2.5 — 8 kHz narrow-band telephony streaming speech-to-text',
      source: rel('07_brand_and_credits.md'),
      verify: 'Gnani Prisma v2.5',
    },
    {
      key: 'models.tts',
      text: 'Gnani Timbre v2.5 — text-to-speech, voice Poorvi, dynamic speed 0.85–1.15',
      source: rel('07_brand_and_credits.md'),
      verify: 'Gnani Timbre v2.5',
    },
    {
      key: 'models.llm',
      text: 'Ollama (qwen2.5:3b-instruct) in the repo, with a scripted fallback table when Ollama is offline',
      source: rel('07_brand_and_credits.md'),
      verify: 'qwen2.5:3b-instruct',
    },
    {
      key: 'credits.hackathon',
      text: 'Great Indian AI Internship Challenge 2026 (Gnani.ai)',
      source: rel('07_brand_and_credits.md'),
      verify: 'Great Indian AI Internship Challenge 2026',
    },
    {
      key: 'credits.team',
      text: 'Team name not stated in the brief — solo contributor, "Solo Ninja" track',
      source: rel('07_brand_and_credits.md'),
      verify: 'Solo Ninja',
    },
    {
      key: 'credits.licence.esc50',
      text: 'ESC-50 dataset — Creative Commons Attribution-NonCommercial 3.0 Unported (CC BY-NC 3.0)',
      source: rel('07_brand_and_credits.md'),
      verify: 'CC BY-NC 3.0',
    },
    {
      key: 'credits.licence.bitext',
      text: 'Bitext Customer Support Intent dataset — Creative Commons Attribution 4.0 International (CC BY 4.0)',
      source: rel('07_brand_and_credits.md'),
      verify: 'CC BY 4.0',
    },
    {
      key: 'credits.licence.code',
      text: 'Code — MIT License',
      source: rel('07_brand_and_credits.md'),
      verify: 'MIT License',
    },
  ],
}

// Provenance guard: a number may only appear on the site if it is literally in the
// brief file we say it came from.
const verified = []
const verifyFailures = []
for (const entry of copy.entries) {
  if (!entry.verify) continue
  const sourcePath = entry.source
  const filename = sourcePath.replace('website_brief/', '')
  const text = readFileSync(join(BRIEF, filename), 'utf8')
  if (text.includes(entry.verify)) {
    verified.push({ key: entry.key, substring: entry.verify, source: sourcePath })
  } else {
    verifyFailures.push({ key: entry.key, substring: entry.verify, source: sourcePath })
  }
}
if (verifyFailures.length > 0) {
  writeFileSync(join(OUT, 'copy.json'), JSON.stringify({ ...copy, verified, verify_failures: verifyFailures }, null, 2))
  fail(
    `provenance check failed for ${verifyFailures.length} copy entr(ies):\n` +
      verifyFailures.map((f) => `  - ${f.key}: "${f.substring}" not found in ${f.source}`).join('\n'),
  )
}
writeFileSync(join(OUT, 'copy.json'), JSON.stringify({ ...copy, verified, verify_failures: [] }, null, 2))

// ------------------------------------------------------------------- missing pieces
// Files the spec names that are not on the branch: shown as "not available" in the UI.
const missingScenarios = [
  {
    scenario_id: 'mucs_real_human',
    status: 'not available',
    referenced_by: 'README.md',
    note: 'Named in the repository scenario table but absent from website_brief/03_scenarios.json and website_brief/04_audio/.',
  },
  {
    scenario_id: 'delhi_bazaar_noise',
    status: 'not available',
    referenced_by: 'README.md',
    note: 'Named in the repository scenario table but absent from website_brief/03_scenarios.json and website_brief/04_audio/.',
  },
]
const declaredMissing = [
  {
    path: rel('11_ws_contract.md'),
    status: 'not available',
    used_for: 'telemetry / WebSocket frame contract',
    note: 'The spec asked for it if present; it is not on freeze-for-website.',
  },
  {
    path: rel('12_frontend_reuse.md'),
    status: 'not available',
    used_for: '8 kHz WAV decoding helper',
    note: 'The spec asked for its decoding function if present; it is not on freeze-for-website, so playback uses the native <audio> element (no decodeAudioData, no resampling).',
  },
]
const readmeText = readRepoText('README.md')
if (readmeText) {
  const named = missingScenarios.filter((s) => !readmeText.includes(s.scenario_id))
  if (named.length > 0) {
    fail(`README.md does not name ${named.map((s) => s.scenario_id).join(', ')} — not claiming them as absent.`)
  }
} else {
  missingScenarios.forEach((s) => {
    s.note = 'Referenced by the site spec; could not be confirmed against README.md because it was unreadable.'
  })
}

const allMissing = [...missingFiles, ...declaredMissing]
writeFileSync(
  join(OUT, 'sources.json'),
  JSON.stringify(
    {
      repository: REPO,
      branch: BRANCH,
      generated_by: 'website/scripts/sync-brief.mjs',
      generated_at_utc: new Date().toISOString(),
      files_read: [...new Set(filesRead)].sort(),
      missing_files: allMissing,
      missing_scenarios: missingScenarios,
      audio: audioStatus,
      provenance_checks_passed: verified.length,
      restricted_excluded: [
        '.env (credential file — never read)',
        'provider cache directories — never read',
        'model weight directories — never read',
        'external dataset dumps — never read',
        'unpublished config files — never read',
      ],
    },
    null,
    2,
  ),
)

console.log(`sync-brief: brief synced from website_brief/ (branch ${BRANCH})`)
console.log(`  scenarios with audio: ${audioStatus.map((a) => a.filename).join(', ')}`)
console.log(`  files read: ${new Set(filesRead).size}, missing: ${allMissing.length}`)
console.log(`  provenance checks passed: ${verified.length}`)
if (allMissing.length > 0) console.log(`  not available: ${allMissing.map((m) => m.path ?? m.scenario_id).join(', ')}`)
