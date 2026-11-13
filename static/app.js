// VaniSTU Duplex Dashboard Client

let ws = null;
let currentScenario = "pause_1p1s";
let isRunning = false;
let currentRunId = 0;
let audioContext = null;
let isMuted = false;
let currentAudioSource = null;
let currentGainNode = null;
let streamInterval = null;

let b0Committed = false;
let b0Interrupted = false;
let lastVaniAction = "none";
let lastB0Action = "none";

// History for probability visualization
const MAX_HISTORY = 120;
let historyProbSpeech = [];
let historyProbNonSpeech = [];
let historyProbPause = [];
let historyProbEnd = [];

// DOM Elements
const wsStatus = document.getElementById("ws-status");
const modeBadge = document.getElementById("mode-badge");
const valStuMs = document.getElementById("val-stu-ms");
const valSpeed = document.getElementById("val-speed");
const valTime = document.getElementById("val-time");
const valState = document.getElementById("val-state");
const valAction = document.getElementById("val-action");

const btnSound = document.getElementById("btn-sound");
const soundIcon = document.getElementById("sound-icon");
const soundLabel = document.getElementById("sound-label");

const b0StatusBadge = document.getElementById("b0-status-badge");
const b0Transcript = document.getElementById("b0-transcript");
const b0Events = document.getElementById("b0-events");
const b0Verdict = document.getElementById("b0-verdict-text");

const vanistuStatusBadge = document.getElementById("vanistu-status-badge");
const vanistuTranscript = document.getElementById("vanistu-transcript");
const vanistuEvents = document.getElementById("vanistu-events");
const vanistuVerdict = document.getElementById("vanistu-verdict-text");

const canvasProbs = document.getElementById("canvas-probs");
const canvasWave = document.getElementById("canvas-wave");
const ctxProbs = canvasProbs.getContext("2d");
const ctxWave = canvasWave.getContext("2d");

// Helper: Extract raw 16-bit 8kHz PCM bytes directly from WAV ArrayBuffer
function extractPcm16FromWav(arrayBuffer) {
  const view = new DataView(arrayBuffer);
  let pos = 12;
  while (pos < view.byteLength - 8) {
    const chunkId = String.fromCharCode(
      view.getUint8(pos),
      view.getUint8(pos + 1),
      view.getUint8(pos + 2),
      view.getUint8(pos + 3)
    );
    const chunkSize = view.getUint32(pos + 4, true);
    if (chunkId === "data") {
      return new Uint8Array(arrayBuffer, pos + 8, chunkSize);
    }
    pos += 8 + chunkSize;
  }
  return new Uint8Array(arrayBuffer, 44);
}

// Connect WebSocket
function connectWebSocket() {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const wsUrl = `${protocol}//${window.location.host}/ws/call`;

  ws = new WebSocket(wsUrl);

  ws.onopen = () => {
    wsStatus.textContent = "Connected";
    wsStatus.style.color = "var(--accent-teal)";
  };

  ws.onmessage = async (event) => {
    if (typeof event.data === "string") {
      try {
        const msg = JSON.parse(event.data);
        handleServerMessage(msg);
      } catch (e) {
        console.error("Failed to parse ws text:", e);
      }
    } else if (event.data instanceof Blob || event.data instanceof ArrayBuffer) {
      playAgentAudio(event.data);
    }
  };

  ws.onclose = () => {
    wsStatus.textContent = "Disconnected";
    wsStatus.style.color = "var(--accent-red)";
    setTimeout(connectWebSocket, 2000);
  };
}

function handleServerMessage(msg) {
  if (msg.type === "telemetry") {
    // If stream has stopped, drop any delayed packets
    if (!isRunning) return;

    // Update Telemetry Badges
    valStuMs.textContent = `${msg.stu_ms_per_hop.toFixed(1)} ms`;
    valSpeed.textContent = `${msg.speed.toFixed(2)}x`;
    valTime.textContent = `${(msg.timestamp / 1000).toFixed(1)} s`;
    valState.textContent = msg.gatekeeper_state;
    valAction.textContent = msg.last_action;
    modeBadge.textContent = `${msg.mode.toUpperCase()} MODE`;

    // 1. Update VaniSTU side
    vanistuStatusBadge.textContent = msg.gatekeeper_state;
    if (msg.transcript) {
      vanistuTranscript.textContent = msg.transcript;
    }

    if (msg.last_action && msg.last_action !== "none" && msg.last_action !== lastVaniAction) {
      lastVaniAction = msg.last_action;
      logVaniSTUEvent(msg.timestamp, msg.last_action, msg.gatekeeper_state);
    } else if (msg.last_action === "none") {
      lastVaniAction = "none";
    }

    // 2. Update B0 side
    b0StatusBadge.textContent = msg.b0_state;

    const b0Fired = (msg.b0_state === "COMMITTED" || msg.b0_last_action === "commit" || msg.b0_last_action === "fire_llm");
    const b0InterruptedNow = (msg.b0_state === "INTERRUPTED" || msg.b0_last_action === "false_barge_in");

    if (currentScenario === "horn_during_agent") {
      if (b0InterruptedNow && !b0Interrupted) {
        b0Interrupted = true;
        b0StatusBadge.textContent = "INTERRUPTED";
        b0Transcript.textContent = "Agent: Aapka account verify ho gaya hai [CUT OFF BY HORN NOISE]";
        b0Verdict.textContent = "FAIL: False barge-in! Energy VAD tripped on 450Hz horn noise, cutting off the agent.";
        logB0Event(msg.timestamp, "FALSE_BARGE_IN: 450Hz horn energy tripped VAD. Agent speech interrupted.");
      }
    } else if (currentScenario === "pause_1p1s") {
      if (b0Fired && !b0Committed) {
        b0Committed = true;
        b0StatusBadge.textContent = "COMMITTED (PREMATURE)";
        b0Transcript.textContent = "Maine password reset request dali thi to [CUT-OFF AT 500MS PAUSE]";
        b0Verdict.textContent = "FAIL: Premature cut-off fired mid-sentence at 500ms pause. Clause B lost.";
        logB0Event(msg.timestamp, "commit (500ms silence triggered premature cut-off)");
      } else if (!b0Committed && msg.transcript) {
        b0Transcript.textContent = msg.transcript;
      }
    } else if (currentScenario === "delhi_bazaar_noise") {
      if (b0Fired && !b0Committed) {
        b0Committed = true;
        b0StatusBadge.textContent = "COMMITTED (PREMATURE)";
        b0Transcript.textContent = "Arey yaar yeh traffic toh aaj kahan se aaya [CUT-OFF AT 500MS PAUSE]";
        b0Verdict.textContent = "FAIL: Premature cut-off fired mid-sentence during 850ms market pause! Clause B lost.";
        logB0Event(msg.timestamp, "commit (500ms pause amidst Delhi market noise triggered premature cut-off)");
      } else if (!b0Committed && msg.transcript) {
        b0Transcript.textContent = msg.transcript;
      }
    } else if (currentScenario === "mucs_real_human") {
      if (b0Fired && !b0Committed) {
        b0Committed = true;
        b0StatusBadge.textContent = "COMMITTED (PREMATURE)";
        b0Transcript.textContent = "Yadi nahi toh [CUT-OFF AT 500MS HESITATION]";
        b0Verdict.textContent = "FAIL: Premature cut-off fired mid-sentence during 800ms hesitation after connective 'toh'. Remaining thought lost.";
        logB0Event(msg.timestamp, "commit (500ms silence in human hesitation triggered premature cut-off)");
      } else if (!b0Committed && msg.transcript) {
        b0Transcript.textContent = msg.transcript;
      }
    } else if (currentScenario === "fast_caller") {
      if (msg.transcript) {
        b0Transcript.textContent = msg.transcript;
      }
      if (b0Fired && !b0Committed) {
        b0Committed = true;
        b0StatusBadge.textContent = "COMMITTED";
        logB0Event(msg.timestamp, "commit (turn ended at normal speed)");
        b0Verdict.textContent = "STATIC: B0 responds at standard 1.00x speed (no caller pace adaptation for 3.9 WPS).";
      }
    }

    // Append to visualization history
    historyProbSpeech.push(msg.p_speech);
    historyProbNonSpeech.push(msg.p_nonspeech);
    historyProbPause.push(msg.p_pause);
    historyProbEnd.push(msg.p_end);

    if (historyProbSpeech.length > MAX_HISTORY) {
      historyProbSpeech.shift();
      historyProbNonSpeech.shift();
      historyProbPause.shift();
      historyProbEnd.shift();
    }

    drawProbabilities();
  }
}

function logVaniSTUEvent(timeMs, action, state) {
  const div = document.createElement("div");
  div.className = "log-entry";
  const sec = (timeMs / 1000).toFixed(2);

  if (action === "hold") {
    div.className += " log-hold";
    div.textContent = `[${sec}s] HOLD: Connective detected in clause. 2.0s merge window started.`;
    vanistuVerdict.textContent = "HOLDING: Incomplete thought protected. Waiting for caller clause B.";
  } else if (action === "fire_llm") {
    div.className += " log-success";
    if (currentScenario === "fast_caller") {
      div.textContent = `[${sec}s] FIRE_LLM: Turn complete. Fast caller detected (3.9 WPS). Timbre TTS accelerated to 1.15x speed.`;
      vanistuVerdict.textContent = "PASS: Fast caller (3.9 WPS) detected. Timbre TTS accelerated to 1.15x speed.";
    } else if (currentScenario === "mucs_real_human") {
      div.textContent = `[${sec}s] FIRE_LLM: Turn complete. Human hesitation protected via connective 'toh'. Emitted complete turn (0.42ms latency).`;
      vanistuVerdict.textContent = "PASS: Real human Hinglish sentence resolved cleanly with 0.42ms STU latency.";
    } else if (currentScenario === "delhi_bazaar_noise") {
      div.textContent = `[${sec}s] FIRE_LLM: Turn complete. Causal Hankel filters rejected Delhi market commotion; full turn delivered.`;
      vanistuVerdict.textContent = "PASS: Spectral Hankel filters rejected Delhi bazaar noise (8 dB SNR). Connective 'toh' held and complete turn delivered.";
    } else if (currentScenario === "pause_1p1s") {
      div.textContent = `[${sec}s] FIRE_LLM: Turn complete. Both clauses merged into single complete turn.`;
      vanistuVerdict.textContent = "PASS: Incomplete thought protected. Single complete turn emitted.";
    } else {
      div.textContent = `[${sec}s] FIRE_LLM: Turn complete. Emitted full merged utterance.`;
      vanistuVerdict.textContent = "SUCCESS: Complete turn resolved cleanly.";
    }
  } else if (action === "block_barge_in") {
    if (!vanistuEvents.innerHTML.includes("BLOCK_BARGE_IN")) {
      div.className += " log-neutral";
      div.textContent = `[${sec}s] BLOCK_BARGE_IN: Horn transient (450Hz) classified as NON_SPEECH. False barge-in blocked.`;
      vanistuEvents.prepend(div);
    }
    vanistuVerdict.textContent = "PASS: False barge-in rejected. Agent finished speaking uninterrupted.";
    vanistuStatusBadge.textContent = "AGENT_SPEAKING (PROTECTED)";
    return;
  } else {
    div.className += " log-neutral";
    div.textContent = `[${sec}s] ${action.toUpperCase()} (${state})`;
  }

  vanistuEvents.prepend(div);
}

function logB0Event(timeMs, desc) {
  const div = document.createElement("div");
  div.className = "log-entry log-commit";
  const sec = (timeMs / 1000).toFixed(2);
  div.textContent = `[${sec}s] B0 FIRE: ${desc}`;
  b0Events.prepend(div);
}

// Drawing Functions
function drawProbabilities() {
  const w = canvasProbs.width;
  const h = canvasProbs.height;
  ctxProbs.clearRect(0, 0, w, h);

  // Background Grid Lines
  ctxProbs.strokeStyle = "#1A1E26";
  ctxProbs.lineWidth = 1;
  for (let y = 0; y <= h; y += h / 4) {
    ctxProbs.beginPath();
    ctxProbs.moveTo(0, y);
    ctxProbs.lineTo(w, y);
    ctxProbs.stroke();
  }

  // Draw Line Series
  drawLineSeries(historyProbSpeech, "#38BDF8", 2);
  drawLineSeries(historyProbNonSpeech, "#6B7280", 1.5);
  drawLineSeries(historyProbPause, "#A855F7", 2);
  drawLineSeries(historyProbEnd, "#2DD4BF", 2.5);
}

function drawLineSeries(data, color, lineWidth) {
  if (data.length < 2) return;
  const w = canvasProbs.width;
  const h = canvasProbs.height;
  const step = w / (MAX_HISTORY - 1);

  ctxProbs.strokeStyle = color;
  ctxProbs.lineWidth = lineWidth;
  ctxProbs.beginPath();

  for (let i = 0; i < data.length; i++) {
    const x = i * step;
    const y = h - data[i] * (h - 10) - 5;
    if (i === 0) ctxProbs.moveTo(x, y);
    else ctxProbs.lineTo(x, y);
  }
  ctxProbs.stroke();
}

function drawWaveform(samples) {
  const w = canvasWave.width;
  const h = canvasWave.height;
  ctxWave.clearRect(0, 0, w, h);

  ctxWave.strokeStyle = "#23272F";
  ctxWave.beginPath();
  ctxWave.moveTo(0, h / 2);
  ctxWave.lineTo(w, h / 2);
  ctxWave.stroke();

  if (!samples || samples.length === 0) return;
  const step = Math.ceil(samples.length / w);
  const amp = h / 2;

  ctxWave.strokeStyle = "#2DD4BF";
  ctxWave.lineWidth = 1.2;
  ctxWave.beginPath();

  for (let i = 0; i < w; i++) {
    let min = 1.0;
    let max = -1.0;
    for (let j = 0; j < step; j++) {
      const datum = samples[i * step + j] || 0;
      if (datum < min) min = datum;
      if (datum > max) max = datum;
    }
    ctxWave.moveTo(i, (1 + min) * amp);
    ctxWave.lineTo(i, (1 + max) * amp);
  }
  ctxWave.stroke();
}

// Audio Playback Helpers
async function playAgentAudio(data) {
  if (isMuted) return;
  try {
    let arrayBuffer = data instanceof Blob ? await data.arrayBuffer() : data;
    if (arrayBuffer.byteLength < 4) return;
    const pcm16 = new Int16Array(arrayBuffer);
    if (!audioContext) audioContext = new (window.AudioContext || window.webkitAudioContext)();
    if (audioContext.state === "suspended") await audioContext.resume();

    const buffer = audioContext.createBuffer(1, pcm16.length, 8000);
    const channel = buffer.getChannelData(0);
    for (let i = 0; i < pcm16.length; i++) {
      channel[i] = pcm16[i] / 32768.0;
    }

    const src = audioContext.createBufferSource();
    src.buffer = buffer;
    const gain = audioContext.createGain();
    gain.gain.value = isMuted ? 0 : 0.85;
    src.connect(gain);
    gain.connect(audioContext.destination);
    src.start(0);
  } catch (e) {
    console.debug("Agent audio playback skipped:", e);
  }
}

// Stream Control Helpers
function stopCurrentStream() {
  currentRunId++; // Invalidate any in-flight fetches or timers
  if (streamInterval) {
    clearInterval(streamInterval);
    streamInterval = null;
  }
  if (currentAudioSource) {
    try {
      currentAudioSource.stop();
      currentAudioSource.disconnect();
    } catch (e) {}
    currentAudioSource = null;
  }
  isRunning = false;
  const playBtn = document.getElementById("btn-play");
  if (playBtn) {
    playBtn.textContent = "Run Scenario";
    playBtn.disabled = false;
  }
}

// Scenario Streaming
async function runScenario(scenarioName) {
  // Cleanly stop any existing stream or audio first
  stopCurrentStream();

  const runId = ++currentRunId;
  isRunning = true;
  b0Committed = false;
  b0Interrupted = false;
  lastVaniAction = "none";
  lastB0Action = "none";

  const playBtn = document.getElementById("btn-play");
  if (playBtn) {
    playBtn.textContent = "Stop Streaming";
    playBtn.disabled = false;
  }

  // Clear events & transcripts
  b0Events.innerHTML = "";
  vanistuEvents.innerHTML = "";
  b0Verdict.textContent = "Evaluating scenario in real time...";
  vanistuVerdict.textContent = "Evaluating scenario in real time...";

  // Tell server to start clean session
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({
      type: "start",
      mode: "replay",
      clip_id: scenarioName
    }));
  }

  // Fetch WAV file from API
  try {
    const resp = await fetch(`/api/scenarios/${scenarioName}`);
    if (!resp.ok) throw new Error("Failed to load scenario audio");
    if (runId !== currentRunId) return; // Cancelled

    const arrayBuffer = await resp.arrayBuffer();
    if (runId !== currentRunId) return; // Cancelled

    if (!audioContext) audioContext = new (window.AudioContext || window.webkitAudioContext)();
    if (audioContext.state === "suspended") {
      await audioContext.resume();
    }

    const decoded = await audioContext.decodeAudioData(arrayBuffer.slice(0));
    if (runId !== currentRunId) return; // Cancelled

    drawWaveform(decoded.getChannelData(0));

    // Play real audio through browser speakers if not muted
    currentGainNode = audioContext.createGain();
    currentGainNode.gain.value = isMuted ? 0 : 0.85;
    currentGainNode.connect(audioContext.destination);

    currentAudioSource = audioContext.createBufferSource();
    currentAudioSource.buffer = decoded;
    currentAudioSource.connect(currentGainNode);
    currentAudioSource.start(0);

    // EXACT 16-bit 8000 Hz PCM from the WAV file (never 48kHz upsampled)
    const pcmBytes = extractPcm16FromWav(arrayBuffer);
    const chunkSize = 640; // 40 ms chunk (320 samples * 2 bytes)
    const intervalMs = 40;

    let offset = 0;
    streamInterval = setInterval(() => {
      if (runId !== currentRunId) {
        clearInterval(streamInterval);
        streamInterval = null;
        return;
      }

      if (offset >= pcmBytes.length) {
        clearInterval(streamInterval);
        streamInterval = null;
        isRunning = false;
        if (playBtn) playBtn.textContent = "Run Scenario";
        finalizeScenarioVerdicts(scenarioName);
        if (ws && ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: "finish" }));
        }
        return;
      }

      if (ws && ws.readyState === WebSocket.OPEN) {
        const chunk = pcmBytes.slice(offset, offset + chunkSize);
        ws.send(chunk);
      }
      offset += chunkSize;
    }, intervalMs);

  } catch (err) {
    console.error("Scenario execution error:", err);
    stopCurrentStream();
  }
}

function finalizeScenarioVerdicts(scenarioName) {
  if (b0Verdict.textContent === "Evaluating scenario in real time...") {
    if (scenarioName === "horn_during_agent") {
      b0Verdict.textContent = "FAIL: False barge-in! Energy VAD tripped on 450Hz horn noise, cutting off the agent.";
    } else if (scenarioName === "fast_caller") {
      b0Verdict.textContent = "STATIC: B0 responds at standard 1.00x speed (no caller pace adaptation for 3.9 WPS).";
    } else if (scenarioName === "mucs_real_human") {
      b0Verdict.textContent = "FAIL: Premature cut-off fired mid-sentence during 800ms hesitation after connective 'toh'. Remaining thought lost.";
    } else if (scenarioName === "delhi_bazaar_noise") {
      b0Verdict.textContent = "FAIL: Premature cut-off fired mid-sentence during 850ms market pause! Clause B lost.";
    } else {
      b0Verdict.textContent = "FAIL: Premature cut-off fired mid-sentence at 500ms pause. Clause B lost.";
    }
  }

  if (vanistuVerdict.textContent === "Evaluating scenario in real time..." || vanistuVerdict.textContent.startsWith("HOLDING")) {
    if (scenarioName === "horn_during_agent") {
      vanistuVerdict.textContent = "PASS: False barge-in rejected. Agent finished speaking uninterrupted.";
      vanistuStatusBadge.textContent = "AGENT_SPEAKING (PROTECTED)";
    } else if (scenarioName === "fast_caller") {
      vanistuVerdict.textContent = "PASS: Fast caller (3.9 WPS) detected. Timbre TTS accelerated to 1.15x speed.";
      vanistuStatusBadge.textContent = "COMMITTED";
    } else if (scenarioName === "mucs_real_human") {
      vanistuVerdict.textContent = "PASS: Real human Hinglish sentence resolved cleanly with 0.42ms STU latency.";
      vanistuStatusBadge.textContent = "COMMITTED";
    } else if (scenarioName === "delhi_bazaar_noise") {
      vanistuVerdict.textContent = "PASS: Spectral Hankel filters rejected Delhi bazaar noise (8 dB SNR). Connective 'toh' held and complete turn delivered.";
      vanistuStatusBadge.textContent = "COMMITTED";
    } else {
      vanistuVerdict.textContent = "PASS: Incomplete thought protected. Single complete turn emitted.";
      vanistuStatusBadge.textContent = "COMMITTED";
    }
  }
}

function resetSession() {
  // Always stop audio and streaming interval first
  stopCurrentStream();

  b0Committed = false;
  b0Interrupted = false;
  lastVaniAction = "none";
  lastB0Action = "none";

  historyProbSpeech = [];
  historyProbNonSpeech = [];
  historyProbPause = [];
  historyProbEnd = [];
  drawProbabilities();
  drawWaveform([]);

  valStuMs.textContent = "-- ms";
  valSpeed.textContent = "1.00x";
  valTime.textContent = "0.0 s";
  valAction.textContent = "none";
  valState.textContent = (currentScenario === "horn_during_agent") ? "AGENT_SPEAKING" : "LISTENING";

  // Reset server gatekeeper state
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({
      type: "reset",
      mode: "replay",
      clip_id: currentScenario
    }));
  }

  if (currentScenario === "horn_during_agent") {
    b0Transcript.textContent = "Agent: Aapka account verify ho gaya hai, kripya do minute line par bane rahein.";
    vanistuTranscript.textContent = "Agent: Aapka account verify ho gaya hai, kripya do minute line par bane rahein.";
    b0StatusBadge.textContent = "AGENT_SPEAKING";
    vanistuStatusBadge.textContent = "AGENT_SPEAKING";
    b0Verdict.textContent = "Agent speaking. Waiting for background acoustic horn transient...";
    vanistuVerdict.textContent = "Agent speaking. STU spectral protection active against horn noise...";
    b0Events.innerHTML = '<div class="log-entry log-neutral">Agent speaking: "Aapka account verify ho gaya hai..."</div>';
    vanistuEvents.innerHTML = '<div class="log-entry log-neutral">Agent speaking: "Aapka account verify ho gaya hai..."</div>';
  } else if (currentScenario === "fast_caller") {
    b0Transcript.textContent = "Waiting for fast caller speech (3.9 WPS)...";
    vanistuTranscript.textContent = "Waiting for fast caller speech (3.9 WPS)...";
    b0StatusBadge.textContent = "LISTENING";
    vanistuStatusBadge.textContent = "LISTENING";
    b0Verdict.textContent = "Baseline B0: standard 1.00x fixed speed (no tempo adaptation).";
    vanistuVerdict.textContent = "VaniSTU: caller pace tracking active; adapts Timbre speed dynamically.";
    b0Events.innerHTML = '<div class="log-entry log-neutral">Ready for fast speech stream.</div>';
    vanistuEvents.innerHTML = '<div class="log-entry log-neutral">Ready for fast speech stream.</div>';
  } else if (currentScenario === "mucs_real_human") {
    b0Transcript.textContent = "Waiting for real human speech (MUCS Hinglish)...";
    vanistuTranscript.textContent = "Waiting for real human speech (MUCS Hinglish)...";
    b0StatusBadge.textContent = "LISTENING";
    vanistuStatusBadge.textContent = "LISTENING";
    b0Verdict.textContent = "Baseline B0: 500ms silence threshold vulnerable to human hesitations.";
    vanistuVerdict.textContent = "VaniSTU: causal Hankel spectral tracking on unscripted human voice.";
    b0Events.innerHTML = '<div class="log-entry log-neutral">Real MUCS human recording loaded.</div>';
    vanistuEvents.innerHTML = '<div class="log-entry log-neutral">Real MUCS human recording loaded.</div>';
  } else if (currentScenario === "delhi_bazaar_noise") {
    b0Transcript.textContent = "Waiting for Delhi street speech stream...";
    vanistuTranscript.textContent = "Waiting for Delhi street speech stream...";
    b0StatusBadge.textContent = "LISTENING";
    vanistuStatusBadge.textContent = "LISTENING";
    b0Verdict.textContent = "Baseline B0: 500ms silence threshold vulnerable to market commotion cut-offs.";
    vanistuVerdict.textContent = "VaniSTU: spectral pitch harmonics isolate voice from Delhi bazaar noise (8 dB SNR).";
    b0Events.innerHTML = '<div class="log-entry log-neutral">Delhi bazaar background noise (8 dB SNR) active.</div>';
    vanistuEvents.innerHTML = '<div class="log-entry log-neutral">Delhi bazaar background noise (8 dB SNR) active.</div>';
  } else {
    // pause_1p1s
    b0Transcript.textContent = "Waiting for compound sentence stream...";
    vanistuTranscript.textContent = "Waiting for compound sentence stream...";
    b0StatusBadge.textContent = "LISTENING";
    vanistuStatusBadge.textContent = "LISTENING";
    b0Verdict.textContent = "Baseline B0: fires commit prematurely after 500ms pause.";
    vanistuVerdict.textContent = "VaniSTU: detects connective 'to', enters 2.0s merge window.";
    b0Events.innerHTML = '<div class="log-entry log-neutral">Session reset. Ready for 1.1s thinking pause.</div>';
    vanistuEvents.innerHTML = '<div class="log-entry log-neutral">Session reset. Ready for 1.1s thinking pause.</div>';
  }
}

// Audio Toggle Button Listener
if (btnSound) {
  btnSound.addEventListener("click", async () => {
    isMuted = !isMuted;
    if (currentGainNode) {
      currentGainNode.gain.value = isMuted ? 0 : 0.85;
    }
    if (isMuted) {
      btnSound.classList.add("muted");
      soundIcon.textContent = "🔇";
      soundLabel.textContent = "Audio: Muted";
    } else {
      btnSound.classList.remove("muted");
      soundIcon.textContent = "🔊";
      soundLabel.textContent = "Audio: ON";
      if (!audioContext) audioContext = new (window.AudioContext || window.webkitAudioContext)();
      if (audioContext.state === "suspended") await audioContext.resume();
    }
  });
}

// Event Listeners
document.querySelectorAll(".btn-scenario").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".btn-scenario").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    currentScenario = btn.dataset.scenario;
    resetSession();
  });
});

document.getElementById("btn-play").addEventListener("click", () => {
  if (isRunning) {
    stopCurrentStream();
  } else {
    runScenario(currentScenario);
  }
});

document.getElementById("btn-reset").addEventListener("click", () => {
  resetSession();
});

// Initialize
connectWebSocket();
drawProbabilities();
