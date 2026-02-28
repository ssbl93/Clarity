"""
Yutori Research API — deep web research for counter-arguments.
Uses Research API (one-time deep search, not Scouting).
"""
import os, httpx, asyncio

YUTORI_API_KEY = os.getenv("YUTORI_API_KEY", "")
YUTORI_BASE = "https://api.yutori.com/v1"


async def research_counter_arguments(decision: str, leaning: str) -> dict:
    query = (
        f"Find strong counter-arguments and opposing evidence against: '{leaning}'. "
        f"Context: {decision}. Include data, statistics, expert opinions, failure cases, "
        f"and alternative perspectives that challenge this position."
    )
    if YUTORI_API_KEY and YUTORI_API_KEY != "your_key":
        return await _call_yutori(query)
    return _simulate(decision, leaning)


async def _call_yutori(query: str) -> dict:
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            # Create research task
            r = await client.post(
                f"{YUTORI_BASE}/research",
                headers={"Authorization": f"Bearer {YUTORI_API_KEY}", "Content-Type": "application/json"},
                json={"query": query},
            )
            r.raise_for_status()
            task_id = r.json().get("id")
            if not task_id:
                return _simulate(query, "")

            # Poll for completion
            for _ in range(30):
                await asyncio.sleep(4)
                sr = await client.get(
                    f"{YUTORI_BASE}/research/{task_id}",
                    headers={"Authorization": f"Bearer {YUTORI_API_KEY}"},
                )
                sr.raise_for_status()
                result = sr.json()
                if result.get("status") == "completed":
                    output = result.get("output", "")
                    sources = [s.get("url", "") for s in result.get("sources", [])[:5]]
                    return {"counter_arguments": [output], "sources": sources, "raw": output, "status": "completed"}
                if result.get("status") == "failed":
                    break
            return _simulate(query, "")
    except Exception as e:
        print(f"Yutori error: {e}")
        return _simulate(query, "")


async def create_scout(decision: str) -> dict:
    """Create a Yutori Scout to monitor for decision-relevant updates."""
    if not YUTORI_API_KEY or YUTORI_API_KEY == "your_key":
        return {"status": "simulated"}
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(
                f"{YUTORI_BASE}/scouts",
                headers={"Authorization": f"Bearer {YUTORI_API_KEY}", "Content-Type": "application/json"},
                json={"query": f"Monitor for new info related to: {decision}", "schedule": "daily"},
            )
            r.raise_for_status()
            return r.json()
    except Exception as e:
        return {"status": "error", "msg": str(e)}


def _simulate(decision: str, leaning: str) -> dict:
    return {
        "counter_arguments": [
            "Research shows decisions made under similar circumstances have 40-60% different outcomes than expected.",
            "Industry experts note significant risks often underestimated in this type of decision.",
            "Historical data suggests perceived benefits are overstated by 30-50%.",
        ],
        "sources": ["[Yutori Research API would provide real sources with valid API key]"],
        "raw": "Simulated output — connect Yutori API key for real deep web research.",
        "status": "simulated",
    }
