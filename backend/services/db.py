"""
PostgreSQL (Render) — sessions + conversation history.
In-memory fallback when DB not connected.
"""
import os, json, uuid
from datetime import datetime

DATABASE_URL = os.getenv("DATABASE_URL", "")
_sessions: dict = {}


async def init_db():
    if not DATABASE_URL or "user:pass" in DATABASE_URL:
        print("Using in-memory storage (no DATABASE_URL)")
        return
    try:
        import asyncpg
        conn = await asyncpg.connect(DATABASE_URL)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY, user_id TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT NOW(), metadata JSONB DEFAULT '{}'
            );
            CREATE TABLE IF NOT EXISTS conversations (
                id SERIAL PRIMARY KEY, session_id TEXT REFERENCES sessions(id),
                role TEXT NOT NULL, content TEXT NOT NULL, timestamp TIMESTAMP DEFAULT NOW()
            );
            CREATE TABLE IF NOT EXISTS decisions (
                id TEXT PRIMARY KEY, session_id TEXT, user_id TEXT NOT NULL,
                description TEXT, emotion_data JSONB, bias_report JSONB,
                status TEXT DEFAULT 'pending', created_at TIMESTAMP DEFAULT NOW()
            );
        """)
        await conn.close()
        print("DB initialized")
    except Exception as e:
        print(f"DB init error: {e}")


async def create_session(user_id: str) -> str:
    sid = str(uuid.uuid4())[:8]
    _sessions[sid] = {"user_id": user_id, "messages": []}
    if DATABASE_URL and "user:pass" not in DATABASE_URL:
        try:
            import asyncpg
            conn = await asyncpg.connect(DATABASE_URL)
            await conn.execute("INSERT INTO sessions (id, user_id) VALUES ($1, $2)", sid, user_id)
            await conn.close()
        except: pass
    return sid


async def add_message(session_id: str, role: str, content: str):
    _sessions.setdefault(session_id, {"messages": []})
    _sessions[session_id]["messages"].append({"role": role, "content": content, "ts": datetime.utcnow().isoformat()})
    if DATABASE_URL and "user:pass" not in DATABASE_URL:
        try:
            import asyncpg
            conn = await asyncpg.connect(DATABASE_URL)
            await conn.execute("INSERT INTO conversations (session_id, role, content) VALUES ($1,$2,$3)", session_id, role, content)
            await conn.close()
        except: pass


async def get_history(session_id: str) -> list:
    if session_id in _sessions:
        return _sessions[session_id].get("messages", [])
    return []
