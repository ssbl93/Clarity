"""
LLM — Gemini only. Reads GEMINI_API_KEY from .env directly.
"""
import os
import asyncio
from pathlib import Path
from typing import List, Dict, Any

GEMINI_MODEL = "gemini-1.5-flash"  # Stable, widely available


def _get_api_key() -> str:
    """Get GEMINI_API_KEY from env or by reading .env file directly."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        return key
    # Read .env directly (bypasses uvicorn worker env issues)
    root = Path(__file__).resolve().parent.parent
    for p in [root / ".env", Path.cwd() / ".env"]:
        if p.exists():
            for line in p.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    if k.strip() == "GEMINI_API_KEY":
                        v = v.strip().strip('"').strip("'")
                        if v:
                            return v
            break
    raise ValueError("GEMINI_API_KEY not found. Add it to .env in the project root.")


async def complete(system: str, user: str, model_override: str | None = None) -> str:
    """Single turn: system + user → Gemini → text."""
    import google.generativeai as genai
    api_key = _get_api_key()
    genai.configure(api_key=api_key)
    model_name = model_override or GEMINI_MODEL
    model = genai.GenerativeModel(model_name, system_instruction=system)
    response = await asyncio.to_thread(model.generate_content, user)
    if not response.text:
        raise ValueError(f"Gemini returned empty response. Check model '{model_name}' is valid.")
    return response.text


async def complete_messages(system: str, messages: List[Dict[str, Any]], model_override: str | None = None) -> str:
    """Multi-turn chat: system + messages → Gemini → text."""
    import google.generativeai as genai
    api_key = _get_api_key()
    genai.configure(api_key=api_key)
    model_name = model_override or GEMINI_MODEL
    model = genai.GenerativeModel(model_name, system_instruction=system)
    history = []
    for m in messages[:-1]:
        role = "user" if m["role"] == "user" else "model"
        content = m["content"] if isinstance(m["content"], str) else str(m["content"])
        history.append({"role": role, "parts": [content]})
    last = messages[-1]
    if last["role"] != "user":
        raise ValueError("Last message must be from user")
    user_content = last["content"] if isinstance(last["content"], str) else str(last["content"])
    if not history:
        response = await asyncio.to_thread(model.generate_content, user_content)
    else:
        chat = model.start_chat(history=history)
        response = await asyncio.to_thread(chat.send_message, user_content)
    return response.text or ""


__all__ = ["complete", "complete_messages"]

