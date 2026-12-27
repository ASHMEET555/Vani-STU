# VaniSTU — Spectral Turn-Taking for Hinglish Voice Agents

**Voice AI that knows when to listen, when to wait, and when to respond.**

* App: [Explore the application](https://vanistu-beta.vercel.app/) 
* Blog: [Beyond Attention: A Guide to Spectral Transformers](https://medium.com/@sandhuashmeet40/beyond-attention-a-guide-to-spectral-transformers-b323be978ebe)

VaniSTU (Vāṇī Spectral Transform Unit) is a lightweight conversational control layer for Hindi and Hinglish voice agents operating on narrowband 8 kHz telephony audio. It combines causal spectral sequence modeling, streaming speech recognition, linguistic context and duplex conversation control to distinguish unfinished thoughts from completed conversational turns.

## The problem

A fixed silence timeout cannot reliably distinguish a thinking pause from the end of a sentence. Similarly, an energy-based voice activity detector can mistake a vehicle horn or other background sound for a caller interrupting the agent.

These problems are particularly relevant to Hinglish telephone conversations, where speakers naturally switch languages, hesitate and use connective words before completing a thought. Premature turn commits can produce incomplete prompts, unnecessary language-model requests and awkward interruptions.

VaniSTU addresses the decision of **when to respond**, rather than replacing speech recognition or the language model itself.

## System architecture

![VaniSTU architecture: parallel speech recognition and spectral acoustic processing converge at a duplex gatekeeper, followed by response generation and pace-adaptive synthesis](vanistu-architecture.webp)

*Figure 1. Logical architecture of the VaniSTU conversational pipeline. Probabilities and pace values in the illustration are example states, not aggregate evaluation results. The deployed demonstration uses replay adapters; the diagram represents the intended integrated speech-service flow.*

The system separates transcription from acoustic decision-making. Both branches consume the same incoming audio, but they serve different purposes: one determines **what was said**, while the other estimates **whether the caller has finished speaking**.

### 1. Audio ingress and duplex transport

The FastAPI WebSocket interface receives 8 kHz mono PCM audio and coordinates the bidirectional conversation. Incoming audio is split into two parallel paths without modifying the speech signal sent to recognition.

### 2. Branch A — Speech recognition and linguistic context

Prisma v2.5 is the speech-recognition integration target. Transcript fragments are passed to a Hinglish connective detector that identifies potentially unfinished clauses ending in words such as `to`, `aur`, `lekin` and `matlab`.

A connective is a contextual signal, not proof that a speaker will continue. The controller uses a bounded two-second merge window to allow a subsequent transcript fragment to complete the thought before dispatching the prompt.

### 3. Branch B — Causal acoustic feature extraction

The acoustic branch constructs a 43-dimensional feature vector at a 20 ms hop (50 frames per second):

| Feature | Dimensions | Purpose |
| --- | ---: | --- |
| Log-Mel spectrum | 40 | Captures speech-frequency structure |
| Log-F0 pitch | 1 | Tracks pitch contours |
| Voicing indicator | 1 | Provides evidence of voiced speech |
| Log-RMS energy | 1 | Captures signal intensity |
| **Total** | **43** | Acoustic representation per frame |

A rolling buffer of 150 frames supplies three seconds of causal context. This lets the model reason about recent pitch, cadence and energy evolution without depending on future audio.

### 4. Spectral Transform Unit

The acoustic classifier is a compact two-layer STU-style network with 52,204 parameters in the current checkpoint. It uses 24 fixed Hankel spectral filters and causal FFT-based convolution to extract temporal patterns over the rolling feature history.

For a feature sequence $X$, a causal filter response can be expressed as:

$$Z_{t,k}=\sum_{j=0}^{L-1}h_{k,j}X_{t-j},\qquad L=150,\ K=24.$$

The spectral filter bank provides multiple temporal views of the same signal. FFT-based convolution computes these responses efficiently while causal alignment prevents future frames from influencing the current decision.

The classifier estimates four acoustic states:

| State | Interpretation |
| --- | --- |
| `SPEECH` | Caller is actively speaking |
| `NON_SPEECH` | Background sound or silence |
| `THINKING_PAUSE` | Possible pause within an unfinished turn |
| `END_OF_TURN` | Acoustic evidence of turn completion |

The network is inspired by spectral sequence modeling; it is not a full attention-based transformer or a reproduction of Flash STU. Its outputs inform the controller rather than independently determining every conversational action.

### 5. Duplex Gatekeeper

The gatekeeper combines acoustic predictions, transcript context and conversation state. It separates speech-recognition commits from language-model dispatch, so a transcript fragment does not automatically trigger a response.

| Decision | Behavior |
| --- | --- |
| Listen | Continue receiving caller audio |
| Hold | Delay dispatch while a thought may be incomplete |
| Merge | Combine transcript fragments within the merge window |
| Complete turn | Dispatch the assembled prompt |
| Barge-in guard | Evaluate incoming acoustic activity during agent speech before interrupting playback |

The hybrid design is important: acoustic classification alone is not sufficiently reliable for all endpoint decisions. Linguistic context provides additional evidence for unfinished Hinglish clauses.

### 6. Response generation and pace-adaptive synthesis

Once a complete turn is accepted, the assembled transcript reaches the response-generation layer. The local language-model option uses Qwen2.5 3B Instruct through Ollama; deterministic replay is also supported.

A pace controller estimates speaking rate from transcript words and duration, selecting a synthesis speed between **0.85× and 1.15×**. Timbre v2.5 is the streaming speech-synthesis integration target. The acoustic monitoring path remains active during agent speech so the controller can evaluate potential interruptions.

## Example: an unfinished Hinglish question

> Maine password reset request dali thi to… [1.1-second thinking pause] …kya aap alternate verification method use kar sakte hain?

| Fixed-timeout baseline | VaniSTU |
| --- | --- |
| A 500 ms silence threshold initiates premature turn handling. | The trailing connective and conversational context trigger a hold. |
| An incomplete transcript can reach the response layer. | The subsequent clause is merged into the existing transcript. |
| The agent can interrupt the caller's unfinished thought. | The complete question is dispatched as one conversational turn in the demonstrated replay. |

The interactive application also demonstrates speaking-pace adaptation and a car-horn interruption scenario.

## Evaluation

The held-out synthetic telephony evaluation contains 65 clips, with 27 annotated thinking pauses and 62 annotated turn endings.

| Metric | Fixed-timeout baseline | VaniSTU hybrid |
| --- | ---: | ---: |
| Premature cut-offs | 26/27 (96.3%) | 4/27 (14.8%) |
| End-of-turn recall | 88.7% | 85.5% (53/62) |
| Median added turn-detection latency | 480 ms | 0 ms |

VaniSTU's P90 added turn-detection latency is 80 ms. The premature cut-off rate decreased by approximately 84.6% relative to the baseline.

These results describe the synthetic evaluation split, not a production call-center benchmark. Added turn-detection latency is not total speech-to-speech response latency. The car-horn replay illustrates noise-aware interruption control; it does not establish a held-out false-barge-in rate.

See [evaluation results](eval/results/phase5_v2.json) and [protocol audit](docs/PROTOCOL_AUDIT.md) for methodology and limitations.

## Technology stack

| Layer | Technology |
| --- | --- |
| Audio transport | FastAPI, WebSockets, 8 kHz PCM |
| Acoustic processing | Python, log-Mel, pitch and energy features |
| Sequence modeling | STU-style classifier, Hankel filters, causal FFT convolution |
| Speech recognition integration | Gnani Prisma v2.5 |
| Conversation control | Duplex gatekeeper, Hinglish connective rules, transcript merging |
| Response generation | Qwen2.5 3B Instruct / Ollama, deterministic replay |
| Speech synthesis integration | Gnani Timbre v2.5, pace controller |
| Public demonstration | Vercel-hosted interactive replay interface |

## Explore the implementation

- [System specification](SPEC.md)
- [Duplex gatekeeper](src/control/gatekeeper.py)
- [Evaluation results](eval/results/phase5_v2.json)
- [Scenario replay summary](logs/scenarios/summary.json)
- [Evaluation protocol audit](docs/PROTOCOL_AUDIT.md)

The public application is an interactive replay demonstration. The backend supports replay speech adapters and a configurable language-model path; the public demo should not be interpreted as a continuously running live Prisma/Timbre inference service.

## Further reading

For an introduction to spectral sequence modeling and architectures beyond conventional attention, read [Beyond Attention: A Guide to Spectral Transformers](https://medium.com/@sandhuashmeet40/beyond-attention-a-guide-to-spectral-transformers-b323be978ebe).

## Contributors

Built by Ashmeet Singh Sandhu and Juss Patel.

**VaniSTU — Let conversations finish.**
