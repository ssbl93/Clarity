"""
Modulate Voice Intelligence Service — Velma API
Transcription + emotion detection from audio.
"""
import os, httpx, json
from backend.models.schemas import EmotionProfile

MODULATE_API_KEY = os.getenv("MODULATE_API_KEY", "")
MODULATE_BASE_URL = os.getenv("MODULATE_BASE_URL", "https://api.modulate.ai/v1")


async def analyze_voice(audio_bytes: bytes, filename: str = "audio.webm") -> dict:
    """Send audio to Modulate for transcription + emotion. Fallback if key missing."""
    if MODULATE_API_KEY and MODULATE_API_KEY != "your_key":
        return await _call_modulate_api(audio_bytes, filename)
    return _simulate(audio_bytes)


async def _call_modulate_api(audio_bytes: bytes, filename: str) -> dict:
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{MODULATE_BASE_URL}/analyze",
                headers={
                    "Authorization": f"Bearer {MODULATE_API_KEY}",
                    "Accept": "application/json",
                },
                files={"audio": (filename, audio_bytes, "audio/webm")},
                data={"features": json.dumps(["transcription", "emotion", "sentiment"])}
            )
            resp.raise_for_status()
            data = resp.json()
            emo = data.get("emotions", {})
            return {
                "transcription": data.get("transcription", {}).get("text", ""),
                "emotion_profile": EmotionProfile(
                    stress=emo.get("stress", 0.0),
                    confidence=emo.get("confidence", 0.0),
                    uncertainty=emo.get("uncertainty", 0.0),
                    excitement=emo.get("excitement", 0.0),
                    sadness=emo.get("sadness", 0.0),
                ),
            }
    except Exception as e:
        print(f"Modulate API error: {e}, falling back to sim")
        return _simulate(audio_bytes)


def _simulate(audio_bytes: bytes) -> dict:
    import random
    random.seed(len(audio_bytes) % 100)
    return {
        "transcription": "",
        "emotion_profile": EmotionProfile(
            stress=round(random.uniform(0.3, 0.8), 2),
            confidence=round(random.uniform(0.4, 0.9), 2),
            uncertainty=round(random.uniform(0.2, 0.7), 2),
            excitement=round(random.uniform(0.1, 0.6), 2),
            sadness=round(random.uniform(0.0, 0.4), 2),
        ),
    }


def emotion_summary(p: EmotionProfile) -> str:
    parts = []
    if p.stress > 0.6: parts.append(f"high stress ({p.stress:.0%})")
    elif p.stress > 0.3: parts.append(f"moderate stress ({p.stress:.0%})")
    if p.confidence > 0.7: parts.append(f"high confidence ({p.confidence:.0%})")
    elif p.confidence < 0.4: parts.append(f"low confidence ({p.confidence:.0%})")
    if p.uncertainty > 0.5: parts.append(f"uncertainty ({p.uncertainty:.0%})")
    if p.excitement > 0.5: parts.append(f"excitement ({p.excitement:.0%})")
    if p.sadness > 0.3: parts.append(f"sadness ({p.sadness:.0%})")
    return "Detected: " + ", ".join(parts) + "." if parts else "Relatively neutral emotional state."
