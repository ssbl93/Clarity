"""
Neo4j Decision Context Graph.
Stores decisions, emotions, biases as a graph for pattern recognition.
Falls back to in-memory dict when Neo4j is not connected.
"""
import os
from datetime import datetime
from neo4j import AsyncGraphDatabase

NEO4J_URI = os.getenv("NEO4J_URI", "")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "")

_driver = None

# ---- In-memory fallback ----
_mem: dict = {"decisions": {}}


async def get_driver():
    global _driver
    if _driver is None and NEO4J_URI and "your" not in NEO4J_URI and "xxxxx" not in NEO4J_URI:
        try:
            _driver = AsyncGraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        except Exception as e:
            print(f"Neo4j connect error: {e}")
    return _driver


async def close():
    global _driver
    if _driver:
        await _driver.close()
        _driver = None


async def init_schema():
    d = await get_driver()
    if not d:
        return
    async with d.session() as s:
        await s.run("CREATE CONSTRAINT IF NOT EXISTS FOR (u:User) REQUIRE u.id IS UNIQUE")
        await s.run("CREATE CONSTRAINT IF NOT EXISTS FOR (d:Decision) REQUIRE d.id IS UNIQUE")


async def store_decision(user_id: str, decision_id: str, description: str, emotions: dict, biases: dict, status="pending"):
    d = await get_driver()
    if d:
        async with d.session() as s:
            bias_list = [{"type": k, "detected": v.get("detected", False), "severity": v.get("severity", 0), "details": v.get("explanation", "")} for k, v in (biases or {}).items()]
            await s.run("""
                MERGE (u:User {id: $uid})
                CREATE (d:Decision {id: $did, description: $desc, status: $status, created_at: datetime()})
                CREATE (u)-[:MADE]->(d)
                CREATE (e:Emotion {stress:$st, confidence:$co, uncertainty:$un, excitement:$ex, sadness:$sa, timestamp:datetime()})
                CREATE (d)-[:EMOTION_AT]->(e)
                WITH d UNWIND $bl AS bias
                CREATE (b:Bias {type:bias.type, detected:bias.detected, severity:bias.severity, details:bias.details})
                CREATE (d)-[:BIAS_DETECTED]->(b)
            """, uid=user_id, did=decision_id, desc=description, status=status,
                st=emotions.get("stress",0), co=emotions.get("confidence",0),
                un=emotions.get("uncertainty",0), ex=emotions.get("excitement",0),
                sa=emotions.get("sadness",0), bl=bias_list)
    # Always store in-memory too (for fast access)
    _mem["decisions"].setdefault(user_id, []).append({
        "id": decision_id, "description": description, "emotions": emotions,
        "biases": biases, "status": status, "created_at": datetime.utcnow().isoformat()
    })


async def store_counter_evidence(decision_id: str, sources: list, summary: str):
    d = await get_driver()
    if not d:
        return
    async with d.session() as s:
        await s.run("""
            MATCH (d:Decision {id: $did})
            CREATE (ce:CounterEvidence {summary: $sum, sources: $src, timestamp: datetime()})
            CREATE (d)-[:COUNTER_EVIDENCE]->(ce)
        """, did=decision_id, sum=summary, src=sources)


async def get_user_patterns(user_id: str) -> dict:
    d = await get_driver()
    decisions = []

    if d:
        async with d.session() as s:
            result = await s.run("""
                MATCH (u:User {id:$uid})-[:MADE]->(d:Decision)-[:EMOTION_AT]->(e:Emotion)
                OPTIONAL MATCH (d)-[:BIAS_DETECTED]->(b:Bias)
                WITH d, e, collect(DISTINCT {type:b.type, detected:b.detected, severity:b.severity}) AS biases
                RETURN d.description AS desc, d.status AS status,
                       e.stress AS stress, e.confidence AS confidence, e.uncertainty AS uncertainty,
                       biases
                ORDER BY d.created_at DESC LIMIT 10
            """, uid=user_id)
            async for r in result:
                decisions.append({"description": r["desc"], "status": r["status"],
                    "stress": r["stress"], "confidence": r["confidence"],
                    "uncertainty": r["uncertainty"], "biases": r["biases"]})

    if not decisions:
        for dd in _mem["decisions"].get(user_id, []):
            decisions.append({
                "description": dd["description"], "status": dd["status"],
                "stress": dd["emotions"].get("stress", 0), "confidence": dd["emotions"].get("confidence", 0),
                "uncertainty": dd["emotions"].get("uncertainty", 0),
                "biases": [{"type": k, "detected": v.get("detected", False), "severity": v.get("severity", 0)}
                           for k, v in (dd.get("biases") or {}).items()],
            })

    return _analyze(decisions)


async def get_history(user_id: str, limit=5) -> list:
    items = _mem["decisions"].get(user_id, [])[-limit:]
    return [{"id": d["id"], "description": d["description"], "status": d["status"],
             "stress": d["emotions"].get("stress",0), "confidence": d["emotions"].get("confidence",0)}
            for d in items]


def _analyze(decisions: list) -> dict:
    if not decisions:
        return {"total": 0, "patterns": [], "insights": "No past decisions. This is your first!"}
    n = len(decisions)
    high_stress = sum(1 for d in decisions if d.get("stress", 0) > 0.6)
    high_conf = sum(1 for d in decisions if d.get("confidence", 0) > 0.7)
    patterns = []
    if high_stress > n * 0.5:
        patterns.append(f"You tend to decide under high stress ({high_stress}/{n}). Check if stress is driving this one too.")
    if high_conf > n * 0.6:
        patterns.append(f"High confidence in {high_conf}/{n} past decisions. Were outcomes always as expected?")
    bias_ct = {}
    for d in decisions:
        for b in d.get("biases", []):
            if b.get("detected"): bias_ct[b.get("type","?")] = bias_ct.get(b.get("type","?"), 0) + 1
    for bt, c in bias_ct.items():
        if c > n * 0.3:
            patterns.append(f"'{bt}' bias in {c}/{n} past decisions — pay extra attention.")
    return {
        "total": n, "patterns": patterns,
        "avg_stress": round(sum(d.get("stress",0) for d in decisions) / n, 2),
        "avg_confidence": round(sum(d.get("confidence",0) for d in decisions) / n, 2),
        "insights": " | ".join(patterns) if patterns else "No strong patterns yet.",
    }


def seed_demo():
    """Pre-seed demo data for hackathon."""
    uid = "default_user"
    demos = [
        {"id":"demo_1","description":"Accepted startup offer over stable corporate job",
         "emotions":{"stress":0.72,"confidence":0.81,"uncertainty":0.45,"excitement":0.68,"sadness":0.1},
         "biases":{"framing":{"detected":True,"severity":0.6,"explanation":"Adventure vs security frame"},
                   "overconfidence":{"detected":True,"severity":0.7,"explanation":"Overestimated equity"}},
         "status":"made"},
        {"id":"demo_2","description":"Invested savings in crypto during bull market",
         "emotions":{"stress":0.35,"confidence":0.88,"uncertainty":0.15,"excitement":0.82,"sadness":0.0},
         "biases":{"confirmation":{"detected":True,"severity":0.8,"explanation":"Only bullish sources"},
                   "overconfidence":{"detected":True,"severity":0.9,"explanation":"Extreme confidence"},
                   "emotional_reactivity":{"detected":True,"severity":0.7,"explanation":"FOMO-driven"}},
         "status":"made"},
        {"id":"demo_3","description":"Ended relationship after major argument",
         "emotions":{"stress":0.9,"confidence":0.55,"uncertainty":0.7,"excitement":0.1,"sadness":0.75},
         "biases":{"emotional_reactivity":{"detected":True,"severity":0.95,"explanation":"Right after heated argument"},
                   "framing":{"detected":True,"severity":0.5,"explanation":"Binary stay/leave frame"}},
         "status":"revisited"},
    ]
    for d in demos:
        _mem["decisions"].setdefault(uid, []).append(d)
