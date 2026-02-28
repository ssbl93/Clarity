"""
Clarity — AI Decision Coach
FastAPI backend serving voice analysis, bias detection, and conversation.
Deploy on Render Web Service.
"""
import os, uuid
from pathlib import Path
from contextlib import asynccontextmanager

# Load .env from project root (before any backend imports)
for _env_path in [Path(__file__).resolve().parent / ".env", Path.cwd() / ".env"]:
    if _env_path.exists():
        for line in _env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                v = v.strip().strip('"').strip("'")
                if v:  # skip empty values
                    os.environ[k.strip()] = v
        break

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from backend.models.schemas import (
    EmotionProfile, DecisionRequest, ConversationRequest,
    ConversationResponse, VoiceUploadResponse,
)
from backend.services import modulate, neo4j_client as neo4j, db
from backend.agents.orchestrator import handle_decision, handle_conversation


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await db.init_db()
    await neo4j.init_schema()
    neo4j.seed_demo()
    print("✨ Clarity is ready")
    yield
    # Shutdown
    await neo4j.close()


app = FastAPI(title="Clarity — AI Decision Coach", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)

# Serve frontend
FRONTEND_DIR = Path(__file__).parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
async def root():
    index = FRONTEND_DIR / "index.html"
    if index.exists():
        return FileResponse(str(index))
    return {"status": "Clarity API running", "docs": "/docs"}


# ---------- Voice Analysis ----------

@app.post("/api/voice/analyze", response_model=VoiceUploadResponse)
async def analyze_voice_endpoint(
    audio: UploadFile = File(...),
    transcription: str = Form(""),
    user_id: str = Form("default_user"),
):
    """Upload voice audio → Modulate (emotion) + transcription."""
    audio_bytes = await audio.read()
    result = await modulate.analyze_voice(audio_bytes, audio.filename or "audio.webm")

    # Use browser transcription if Modulate didn't return one
    final_transcription = result["transcription"] or transcription
    if not final_transcription:
        raise HTTPException(400, "No transcription available. Speak clearly or type your decision.")

    session_id = await db.create_session(user_id)
    return VoiceUploadResponse(
        transcription=final_transcription,
        emotion_profile=result["emotion_profile"],
        session_id=session_id,
    )


# ---------- Decision Analysis ----------

@app.post("/api/decision/analyze")
async def analyze_decision(req: DecisionRequest):
    """Run full 4-bias analysis on a decision."""
    try:
        session_id = req.session_id or await db.create_session(req.user_id)
        result = await handle_decision(req.transcription, req.emotion_profile, req.user_id, session_id)
        return {
            "session_id": session_id,
            "reply": result["reply"],
            "bias_report": result["bias_report"],
            "decision_id": result["decision_id"],
            "patterns": result["patterns"],
        }
    except Exception as e:
        raise HTTPException(500, f"Analysis failed: {str(e)}")


# ---------- Conversation ----------

@app.post("/api/conversation", response_model=ConversationResponse)
async def conversation_endpoint(req: ConversationRequest):
    """Follow-up conversation about a decision."""
    try:
        return await handle_conversation(req.message, req.session_id, req.user_id)
    except Exception as e:
        raise HTTPException(500, f"Chat failed: {str(e)}")


# ---------- History & Patterns ----------

@app.get("/api/history/{user_id}")
async def get_history(user_id: str):
    decisions = await neo4j.get_history(user_id)
    patterns = await neo4j.get_user_patterns(user_id)
    return {"decisions": decisions, "patterns": patterns}


# ---------- Health ----------

@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "services": {
            "modulate": bool(os.getenv("MODULATE_API_KEY", "")),
            "yutori": bool(os.getenv("YUTORI_API_KEY", "")),
            "neo4j": bool(os.getenv("NEO4J_URI", "")),
            "postgres": bool(os.getenv("DATABASE_URL", "")),
            "gemini": bool(os.getenv("GEMINI_API_KEY", "")),
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")), reload=True)
