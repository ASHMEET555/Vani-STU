"""
Gemini sidecar for the VaniSTU site.

Why this exists: `website_brief/09_do_not_share.md` forbids keys in client-side code,
so the two Gemini features (agent reply in the two-phone demo, and the
"ask about this scenario" assistant) are proxied through this small FastAPI service.
The browser calls the relative path /api/... on the Vite dev server, which proxies to
this process; the key stays here, in the environment.

Uses official google-genai SDK. Streaming is the default, returning Server-Sent Events.
"""
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

HERE = Path(__file__).resolve().parent
SITE_ROOT = HERE.parent
REPO_ROOT = SITE_ROOT.parent
BRIEF_DIR = REPO_ROOT / "website_brief"

# Load environment candidates safely
for candidate in (HERE / ".env", SITE_ROOT / ".env", REPO_ROOT / "backend" / ".env", REPO_ROOT / ".env"):
    if candidate.exists():
        load_dotenv(candidate, override=False)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
PORT = int(os.environ.get("SIDECAR_PORT", "8001"))

GROUNDING_FILES = [
    "01_project_summary.md",
    "02_metrics.json",
    "03_scenarios.json",
    "06_figures/captions.md",
    "08_claims_and_honesty.md",
    "10_limitations_v2.md",
]

ASSISTANT_SYSTEM = (
    "You answer questions about the VaniSTU turn-taking project using ONLY the brief "
    "excerpts provided in the user message. Rules: quote numbers exactly as they appear "
    "in the excerpts, never round, never estimate, never add outside knowledge, and name "
    "the source file you took a number from. Reject any reply containing digits not in "
    "provided brief facts. If the excerpts do not contain the answer, "
    "reply with exactly: 'That is not in the brief.' Never claim the system works on live "
    "calls or is production ready. Keep answers under 120 words, in plain English. "
    "Prefix your response with: [Gemini-generated, not recorded]\n\n"
    "=== BRIEF EXCERPTS ===\n{context}\n=== END OF EXCERPTS ==="
)

AGENT_SYSTEM = (
    "You are the voice agent on an Indian customer-support phone line, speaking Hinglish "
    "(Hindi written in Latin script, mixed with English technical words) the way TTS would "
    "say it. The caller has just finished a turn; reply with the agent's next utterance as "
    "one to two short spoken sentences. No stage directions, no markdown, no emoji, no "
    "preamble, no mention of being a language model. If the caller asked a question, answer "
    "it directly. If the caller's turn is incomplete, ask one brief clarifying question. "
    "Prefix your response with: [Gemini-generated, not recorded] "
)


def build_context() -> str:
    chunks: list[str] = []
    for name in GROUNDING_FILES:
        path = BRIEF_DIR / name
        if not path.exists():
            chunks.append(f"[{name}: not available]")
            continue
        text = path.read_text(encoding="utf-8")
        chunks.append(f"[{name}]\n{text[:18000]}")
    return "\n\n".join(chunks)[:60000]


CONTEXT = build_context()


class AgentReplyRequest(BaseModel):
    caller_transcript: str = Field(..., min_length=1, max_length=2000)
    scenario_id: str | None = None


class AskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=500)


def sse(events) -> StreamingResponse:
    """Server-Sent Events. X-Accel-Buffering: no stops nginx buffering the tokens."""
    return StreamingResponse(
        events,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def missing_key_response() -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={
            "detail": "No Gemini API key is configured for this site yet.",
            "hint": "Add GEMINI_API_KEY through the secure card; the key is read server-side only.",
        },
    )


router = APIRouter(prefix="/api")


@router.get("/health")
async def health() -> dict:
    return {
        "ok": True,
        "model": GEMINI_MODEL,
        "provider": "gemini",
        "key_present": bool(GEMINI_API_KEY),
        "grounding_files": [n for n in GROUNDING_FILES if (BRIEF_DIR / n).exists()],
    }


@router.post("/agent-reply")
async def agent_reply(payload: AgentReplyRequest):
    if not GEMINI_API_KEY:
        return missing_key_response()

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = (
        f"Scenario under discussion: {payload.scenario_id or 'demo storyboard'}.\n"
        f"The caller's finished turn: {payload.caller_transcript}"
    )

    def events():
        candidates = [GEMINI_MODEL, "gemini-3.5-flash-lite"]
        last_exc = None
        for model_name in dict.fromkeys(candidates):
            try:
                response = client.models.generate_content_stream(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=AGENT_SYSTEM,
                        temperature=0.2,
                    ),
                )
                for chunk in response:
                    if chunk.text:
                        yield f"data: {json.dumps({'delta': chunk.text})}\n\n"
                yield f"data: {json.dumps({'done': True, 'model': model_name})}\n\n"
                return
            except Exception as exc:
                last_exc = exc
                continue
        yield f"data: {json.dumps({'error': str(last_exc)[:400]})}\n\n"

    return sse(events())


@router.post("/ask")
async def ask(payload: AskRequest):
    if not GEMINI_API_KEY:
        return missing_key_response()

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=GEMINI_API_KEY)

    def events():
        candidates = [GEMINI_MODEL, "gemini-3.5-flash-lite"]
        last_exc = None
        for model_name in dict.fromkeys(candidates):
            try:
                response = client.models.generate_content_stream(
                    model=model_name,
                    contents=payload.question,
                    config=types.GenerateContentConfig(
                        system_instruction=ASSISTANT_SYSTEM.format(context=CONTEXT),
                        temperature=0.2,
                    ),
                )
                for chunk in response:
                    if chunk.text:
                        yield f"data: {json.dumps({'delta': chunk.text})}\n\n"
                yield f"data: {json.dumps({'done': True, 'model': model_name})}\n\n"
                return
            except Exception as exc:
                last_exc = exc
                continue
        yield f"data: {json.dumps({'error': str(last_exc)[:400]})}\n\n"

    return sse(events())


app = FastAPI(title="VaniSTU Gemini sidecar", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)
app.include_router(router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="info")
