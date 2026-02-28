"""
Bias Analyzer — uses Gemini to detect 4 cognitive biases:
1. Framing Bias     2. Confirmation Bias
3. Emotional Reactivity   4. Overconfidence
"""
import json
from backend.llm import complete
from backend.models.schemas import (
    EmotionProfile, FramingAnalysis, ConfirmationBiasAnalysis,
    EmotionalReactivityAnalysis, OverconfidenceAnalysis, FullBiasReport,
)
from backend.services.modulate import emotion_summary


async def _ask_llm(system: str, user: str) -> str:
    return await complete(system, user)


async def _research_counter_arguments_gemini(decision: str, leaning: str) -> dict:
    """Use Gemini for counter-arguments (avoids Yutori/Anthropic dependency)."""
    system = """You are a research analyst. Given a decision and the user's leaning, produce 3-5 strong counter-arguments with brief supporting points.
Return ONLY valid JSON: {"counter_arguments": ["arg1", "arg2", ...], "sources": ["brief source 1", "brief source 2", ...]}"""
    user_msg = f"Decision: {decision}\nUser leaning: {leaning}\n\nList counter-arguments and brief evidence."
    try:
        raw = await _ask_llm(system, user_msg)
        d = json.loads(raw.strip().removeprefix("```json").removesuffix("```").strip())
        return {"counter_arguments": d.get("counter_arguments", []), "sources": d.get("sources", [])}
    except Exception:
        return {
            "counter_arguments": ["Consider alternative perspectives.", "Historical data may differ from expectations.", "Experts often highlight overlooked risks."],
            "sources": ["[Gemini-generated counter-arguments]"],
        }


async def analyze_framing(decision: str) -> FramingAnalysis:
    system = """You are a cognitive bias expert specializing in framing effects.
Analyze how the user frames their decision and suggest 3 alternative frames.
Return ONLY valid JSON: {"original_frame":"...","alternative_frames":["...","...","..."],"recommended_frame":"...","explanation":"..."}"""
    raw = await _ask_llm(system, f"Decision: {decision}")
    try:
        d = json.loads(raw.strip().removeprefix("```json").removesuffix("```").strip())
        return FramingAnalysis(**d)
    except:
        return FramingAnalysis(
            original_frame="As stated by user",
            alternative_frames=["What if you reframe as a reversible experiment?",
                                "What would you advise your best friend?",
                                "Frame as: what's the cost of NOT doing this?"],
            recommended_frame="Consider the reversibility frame",
            explanation=raw[:300])


async def analyze_confirmation(decision: str, emotions: EmotionProfile) -> ConfirmationBiasAnalysis:
    # First: detect what user is leaning towards
    system_lean = """You are a bias analyst. In one sentence, state what position/option the user seems to be leaning towards. Return ONLY the leaning, no preamble."""
    leaning = await _ask_llm(system_lean, decision)

    # Use Gemini for counter-arguments (no Yutori/Anthropic)
    research = await _research_counter_arguments_gemini(decision, leaning)
    counter_args = research.get("counter_arguments", [])
    sources = research.get("sources", [])

    # Have LLM synthesize
    system = """You are a confirmation bias analyst. The user is leaning towards a position.
Counter-evidence has been gathered. Synthesize into a balanced perspective.
Return ONLY valid JSON: {"user_leaning":"...","counter_arguments":["..."],"counter_evidence_sources":["..."],"balanced_perspective":"..."}"""
    user_msg = f"Decision: {decision}\nLeaning: {leaning}\nCounter-evidence from research: {json.dumps(counter_args)}\nSources: {json.dumps(sources)}"
    raw = await _ask_llm(system, user_msg)
    try:
        d = json.loads(raw.strip().removeprefix("```json").removesuffix("```").strip())
        return ConfirmationBiasAnalysis(**d)
    except:
        return ConfirmationBiasAnalysis(
            user_leaning=leaning,
            counter_arguments=counter_args,
            counter_evidence_sources=sources,
            balanced_perspective=raw[:300])


async def analyze_emotional_reactivity(decision: str, emotions: EmotionProfile) -> EmotionalReactivityAnalysis:
    emo_str = emotion_summary(emotions)
    system = """You are an emotional intelligence analyst. Given the user's decision and their voice emotion profile,
determine if this is a reactive emotional decision or a considered one.
Return ONLY valid JSON: {"is_reactive":bool,"emotional_triggers":["..."],"emotion_summary":"...","recommendation":"...","cooling_period_suggested":bool}"""
    raw = await _ask_llm(system, f"Decision: {decision}\nVoice emotion analysis: {emo_str}\nRaw scores: stress={emotions.stress}, confidence={emotions.confidence}, uncertainty={emotions.uncertainty}, excitement={emotions.excitement}, sadness={emotions.sadness}")
    try:
        d = json.loads(raw.strip().removeprefix("```json").removesuffix("```").strip())
        return EmotionalReactivityAnalysis(**d)
    except:
        is_reactive = emotions.stress > 0.65 or emotions.sadness > 0.5
        return EmotionalReactivityAnalysis(
            is_reactive=is_reactive,
            emotional_triggers=["High stress detected" if emotions.stress > 0.6 else "Moderate emotional state"],
            emotion_summary=emo_str,
            recommendation="Consider waiting 48 hours before finalizing." if is_reactive else "Emotional state seems stable for decision-making.",
            cooling_period_suggested=is_reactive)


async def analyze_overconfidence(decision: str, emotions: EmotionProfile) -> OverconfidenceAnalysis:
    system = """You are a calibration expert who helps people assess overconfidence.
The user has a confidence level from their voice. Assume their perceived positive outcome probability
and cut it by 50% to show a calibrated scenario.
Return ONLY valid JSON: {"stated_confidence":float,"calibrated_confidence":float,"best_case_scenario":"...","worst_case_scenario":"...","adjusted_scenario":"...","recommendation":"..."}"""
    raw = await _ask_llm(system, f"Decision: {decision}\nVoice confidence level: {emotions.confidence:.0%}\nExcitement: {emotions.excitement:.0%}")
    try:
        d = json.loads(raw.strip().removeprefix("```json").removesuffix("```").strip())
        return OverconfidenceAnalysis(**d)
    except:
        cal = round(emotions.confidence * 0.5, 2)
        return OverconfidenceAnalysis(
            stated_confidence=emotions.confidence,
            calibrated_confidence=cal,
            best_case_scenario="Everything goes as planned.",
            worst_case_scenario="Key assumptions fail and you face the downside scenario.",
            adjusted_scenario=f"With calibrated {cal:.0%} confidence, prepare contingencies for the likely challenges.",
            recommendation="Pre-mortem: imagine this failed — what went wrong?")


async def full_analysis(decision: str, emotions: EmotionProfile, patterns: dict) -> FullBiasReport:
    """Run all 4 bias analyses + synthesize."""
    import asyncio
    framing, confirmation, emotional, overconfidence = await asyncio.gather(
        analyze_framing(decision),
        analyze_confirmation(decision, emotions),
        analyze_emotional_reactivity(decision, emotions),
        analyze_overconfidence(decision, emotions),
    )

    # Overall synthesis
    pattern_ctx = patterns.get("insights", "No historical patterns.")
    system = """Given the bias analysis results and historical patterns, provide:
1. A one-paragraph overall recommendation
2. A risk score 0-1 (higher = more cognitive bias risk)
Return ONLY valid JSON: {"overall_recommendation":"...","risk_score":float}"""
    user_msg = f"""Decision: {decision}
Framing: {framing.explanation}
Confirmation: {confirmation.balanced_perspective}
Emotional: reactive={emotional.is_reactive}, cooling_suggested={emotional.cooling_period_suggested}
Overconfidence: stated={overconfidence.stated_confidence}, calibrated={overconfidence.calibrated_confidence}
Historical patterns: {pattern_ctx}"""
    raw = await _ask_llm(system, user_msg)
    try:
        synth = json.loads(raw.strip().removeprefix("```json").removesuffix("```").strip())
    except:
        synth = {"overall_recommendation": raw[:400], "risk_score": 0.5}

    return FullBiasReport(
        decision_summary=decision[:200],
        framing=framing,
        confirmation=confirmation,
        emotional=emotional,
        overconfidence=overconfidence,
        overall_recommendation=synth.get("overall_recommendation", ""),
        risk_score=min(max(synth.get("risk_score", 0.5), 0), 1),
    )
