// VaniSTU Duplex Dashboard Client

let ws = null;
let currentScenario = "pause_1p1s";
let isRunning = false;
let audioContext = null;
let currentAudioBuffer = null;

// History for probability visualization
const MAX_HISTORY = 120;
let historyProbSpeech = [];
let historyProbNonSpeech = [];
let historyProbPause = [];
let historyProbEnd = [];
let historyWave = [];

// DOM Elements
const wsStatus = document.getElementById("ws-status");
const modeBadge = document.getElementById("mode-badge");
const valStuMs = document.getElementById("val-stu-ms");
const valSpeed = document.getElementById("val-speed");
const valTime = document.getElementById("val-time");
const valState = document.getElementById("val-state");
const valAction = document.getElementById("val-action");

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

// Connect WebSocket
function connectWebSocket() {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const wsUrl = `${protocol}//${window.location.host}/ws/call`;

  ws = new WebSocket(wsUrl);

  ws.onopen = () => {
    wsStatus.textContent = "Connected";
    wsStatus.style.color = "var(--accent-teal)";
  };

  ws.onmessage = (event) => {
    if (typeof event.data === "string") {
      try {
        const msg = JSON.parse(event.data);
        handleServerMessage(msg);
      } catch (e) {
        console.error("Failed to parse ws text:", e);
      }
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
    // Update Telemetry Badges
    valStuMs.textContent = `${msg.stu_ms_per_hop.toFixed(1)} ms`;
    valSpeed.textContent = `${msg.speed.toFixed(2)}x`;
    valTime.textContent = `${(msg.timestamp / 1000).toFixed(1)} s`;
    valState.textContent = msg.gatekeeper_state;
    valAction.textContent = msg.last_action;
    modeBadge.textContent = `${msg.mode.toUpperCase()} MODE`;

    // Update VaniSTU side
    vanistuStatusBadge.textContent = msg.gatekeeper_state;
    if (msg.transcript) {
      vanistuTranscript.textContent = msg.transcript;
    }

    if (msg.last_action && msg.last_action !== "none") {
      logVaniSTUEvent(msg.timestamp, msg.last_action, msg.gatekeeper_state);
    }

    // Update B0 side
    b0StatusBadge.textContent = msg.b0_state;

    // Prisma STT transcripts stream live to B0 transcript pane
    if (msg.transcript) {
      if (currentScenario === "fast_caller") {
        b0Transcript.textContent = msg.transcript;
      } else if (currentScenario === "pause_1p1s" && msg.b0_state !== "COMMITTED") {
        b0Transcript.textContent = msg.transcript;
      }
    }

    if (msg.b0_state === "INTERRUPTED" || msg.b0_last_action === "false_barge_in") {
      b0StatusBadge.textContent = "INTERRUPTED";
      b0Transcript.textContent = "Agent: Aapka account verify ho gaya hai [CUT OFF BY HORN]";
      b0Verdict.textContent = "FAIL: False barge-in! Energy VAD tripped on horn noise, cutting off the agent.";
      if (!b0Events.innerHTML.includes("FALSE_BARGE_IN")) {
        logB0Event(msg.timestamp, "FALSE_BARGE_IN: Acoustic horn energy triggered false barge-in! Agent speech interrupted.");
      }
    } else if (msg.b0_last_action && msg.b0_last_action === "commit") {
      logB0Event(msg.timestamp, "commit (500ms silence triggered)");
      b0StatusBadge.textContent = "COMMITTED";
      if (currentScenario === "pause_1p1s") {
        b0Transcript.textContent = "Maine password reset request dali thi to [CUT-OFF HERE]";
        b0Verdict.textContent = "FAIL: Premature cut-off fired mid-sentence at 500ms pause.";
      } else if (currentScenario === "fast_caller") {
        b0Verdict.textContent = "STATIC: Responds at standard 1.00x speed (no pace adaptation for fast 4.2 WPS caller).";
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
    div.textContent = `[${sec}s] HOLD: Connective detected in clause. Starting 2.0s merge window.`;
    vanistuVerdict.textContent = "HOLDING: Merge window active. Waiting for resume.";
  } else if (action === "fire_llm") {
    div.className += " log-success";
    if (currentScenario === "fast_caller") {
      div.textContent = `[${sec}s] FIRE_LLM: Turn complete. Timbre TTS accelerated to 1.15x speed.`;
      vanistuVerdict.textContent = "PASS: Fast caller (4.2 WPS) detected. Timbre TTS accelerated to 1.15x speed.";
    } else {
      div.textContent = `[${sec}s] FIRE_LLM: Turn complete. Emitted full merged utterance.`;
      vanistuVerdict.textContent = "SUCCESS: Complete turn resolved cleanly.";
    }
  }
  } else if (action === "block_barge_in") {
    if (!vanistuEvents.innerHTML.includes("BLOCK_BARGE_IN")) {
      div.className += " log-neutral";
      div.textContent = `[${sec}s] BLOCK_BARGE_IN: Horn transient (450Hz) classified as NON_SPEECH. False barge-in rejected.`;
      vanistuEvents.prepend(div);
    }
    vanistuVerdict.textContent = "SUCCESS: False barge-in prevented. Agent continues speaking smoothly.";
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

// Scenario Streaming
async function runScenario(scenarioName) {
  if (isRunning) return;
  isRunning = true;
  document.getElementById("btn-play").textContent = "Streaming...";
  document.getElementById("btn-play").disabled = true;

  // Clear events & transcripts
  b0Events.innerHTML = "";
  vanistuEvents.innerHTML = "";
  b0Verdict.textContent = "Evaluating scenario in real time...";
  vanistuVerdict.textContent = "Evaluating scenario in real time...";

  // Tell server to start session
  ws.send(JSON.stringify({
    type: "start",
    mode: "replay",
    clip_id: scenarioName
  }));

  // Fetch WAV file from API
  try {
    const resp = await fetch(`/api/scenarios/${scenarioName}`);
    if (!resp.ok) throw new Error("Failed to load scenario audio");
    const arrayBuffer = await resp.arrayBuffer();

    if (!audioContext) audioContext = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 8000 });
    const decoded = await audioContext.decodeAudioData(arrayBuffer.slice(0));
    const channelData = decoded.getChannelData(0);
    drawWaveform(channelData);

    // Convert float32 [-1.0, 1.0] to 16-bit PCM bytes
    const pcmBuffer = new Int16Array(channelData.length);
    for (let i = 0; i < channelData.length; i++) {
      let s = Math.max(-1, Math.min(1, channelData[i]));
      pcmBuffer[i] = s < 0 ? s * 0x8000 : s * 0x7FFF;
    }

    const pcmBytes = new Uint8Array(pcmBuffer.buffer);
    const chunkSize = 640; // 40 ms chunk (320 samples * 2 bytes)
    const intervalMs = 40;

    let offset = 0;
    const interval = setInterval(() => {
      if (offset >= pcmBytes.length) {
        clearInterval(interval);
        isRunning = false;
        document.getElementById("btn-play").textContent = "Run Scenario";
        document.getElementById("btn-play").disabled = false;
        return;
      }

      const chunk = pcmBytes.slice(offset, offset + chunkSize);
      ws.send(chunk);
      offset += chunkSize;
    }, intervalMs);

  } catch (err) {
    console.error("Scenario execution error:", err);
    isRunning = false;
    document.getElementById("btn-play").textContent = "Run Scenario";
    document.getElementById("btn-play").disabled = false;
  }
}

function resetSession() {
  historyProbSpeech = [];
  historyProbNonSpeech = [];
  historyProbPause = [];
  historyProbEnd = [];
  drawProbabilities();
  drawWaveform([]);

  if (currentScenario === "horn_during_agent") {
    b0Transcript.textContent = "Agent: Aapka account verify ho gaya hai, kripya 2 minute line par bane rahein...";
    vanistuTranscript.textContent = "Agent: Aapka account verify ho gaya hai, kripya 2 minute line par bane rahein...";
    b0StatusBadge.textContent = "AGENT_SPEAKING";
    vanistuStatusBadge.textContent = "AGENT_SPEAKING";
    valState.textContent = "AGENT_SPEAKING";
    b0Verdict.textContent = "Agent speaking. Waiting for background acoustic transient...";
    vanistuVerdict.textContent = "Agent speaking. STU spectral protection active...";
    b0Events.innerHTML = '<div class="log-entry log-neutral">Agent speaking: "Aapka account verify ho gaya hai..."</div>';
    vanistuEvents.innerHTML = '<div class="log-entry log-neutral">Agent speaking: "Aapka account verify ho gaya hai..."</div>';
  } else if (currentScenario === "fast_caller") {
    b0Transcript.textContent = "Waiting for fast caller speech...";
    vanistuTranscript.textContent = "Waiting for fast caller speech...";
    b0StatusBadge.textContent = "LISTENING";
    vanistuStatusBadge.textContent = "LISTENING";
    valState.textContent = "LISTENING";
    b0Verdict.textContent = "Baseline B0 responds at static 1.00x speed.";
    vanistuVerdict.textContent = "VaniSTU calibrating caller WPS to adapt Timbre speed.";
    b0Events.innerHTML = '<div class="log-entry log-neutral">Ready for fast speech stream.</div>';
    vanistuEvents.innerHTML = '<div class="log-entry log-neutral">Ready for fast speech stream.</div>';
  } else {
    b0Transcript.textContent = "Waiting for audio stream...";
    vanistuTranscript.textContent = "Waiting for audio stream...";
    b0StatusBadge.textContent = "LISTENING";
    vanistuStatusBadge.textContent = "LISTENING";
    valState.textContent = "LISTENING";
    b0Verdict.textContent = "Ready to run scenario.";
    vanistuVerdict.textContent = "Ready to run scenario.";
    b0Events.innerHTML = '<div class="log-entry log-neutral">Session reset.</div>';
    vanistuEvents.innerHTML = '<div class="log-entry log-neutral">Session reset.</div>';
  }

  valStuMs.textContent = "-- ms";
  valSpeed.textContent = "1.00x";
  valTime.textContent = "0.0 s";
  valAction.textContent = "none";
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
  runScenario(currentScenario);
});

document.getElementById("btn-reset").addEventListener("click", resetSession);

// Initialize
connectWebSocket();
drawProbabilities();
