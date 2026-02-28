"""
Orchestrator — coordinates voice → bias analysis → conversation → graph storage.
"""
import json, uuid
from backend.llm import complete_messages
from backend.models.schemas import EmotionProfile, FullBiasReport, ConversationResponse
from backend.agents.bias_analyzer import full_analysis
from backend.services import neo4j_client as neo4j, db
from backend.services.modulate import emotion_summary


async def handle_decision(transcription: str, emotions: EmotionProfile, user_id: str, session_id: str) -> dict:
    """Main flow: transcription + emotions → bias analysis → store → respond."""

    # 1. Get user patterns from Neo4j
    patterns = await neo4j.get_user_patterns(user_id)

    # 2. Run full bias analysis (parallel: framing + confirmation + emotional + overconfidence)
    report = await full_analysis(transcription, emotions, patterns)

    # 3. Store decision in Neo4j graph
    decision_id = f"dec_{uuid.uuid4().hex[:8]}"
    biases_dict = {
        "framing": {"detected": True, "severity": 0.5, "explanation": report.framing.explanation},
        "confirmation": {"detected": len(report.confirmation.counter_arguments) > 0, "severity": 0.5, "explanation": report.confirmation.balanced_perspective},
        "emotional_reactivity": {"detected": report.emotional.is_reactive, "severity": 0.8 if report.emotional.is_reactive else 0.2, "explanation": report.emotional.recommendation},
        "overconfidence": {"detected": report.overconfidence.stated_confidence > 0.7, "severity": report.overconfidence.stated_confidence, "explanation": report.overconfidence.recommendation},
    }
    await neo4j.store_decision(user_id, decision_id, transcription[:500], emotions.model_dump(), biases_dict)

    # 4. Store counter-evidence
    if report.confirmation.counter_evidence_sources:
        await neo4j.store_counter_evidence(
            decision_id,
            report.confirmation.counter_evidence_sources,
            report.confirmation.balanced_perspective[:500]
        )

    # 5. Store in DB
    await db.add_message(session_id, "user", transcription)
    reply = _format_report(report, emotions, patterns)
    await db.add_message(session_id, "assistant", reply)

    return {
        "reply": reply,
        "bias_report": report.model_dump(),
        "decision_id": decision_id,
        "patterns": patterns,
    }


async def handle_conversation(message: str, session_id: str, user_id: str) -> ConversationResponse:
    """Handle follow-up conversation about a decision."""
    history = await db.get_history(session_id)
    patterns = await neo4j.get_user_patterns(user_id)
    dec_history = await neo4j.get_history(user_id)

    messages = []
    for m in history[-10:]:
        messages.append({"role": m["role"], "content": m["content"]})
    messages.append({"role": "user", "content": message})

    system = f"""You are Clarity, a decision-making coach that helps users think through decisions by identifying cognitive biases.

You have access to this user's decision history:
{json.dumps(dec_history[:3], default=str)}

Pattern analysis: {patterns.get('insights', 'No patterns yet.')}

Your role:
- Help the user think clearly about their decision
- Point out potential biases gently but firmly
- Ask probing questions to uncover hidden assumptions
- Reference their past decision patterns when relevant
- Be warm but honest — you're their trusted advisor, not a yes-man
- Keep responses concise (2-3 paragraphs max)

If the user shares a NEW decision, tell them to use the voice input for full bias analysis, or analyze inline if they insist."""

    reply = await complete_messages(system, messages)
    await db.add_message(session_id, "user", message)
    await db.add_message(session_id, "assistant", reply)

    return ConversationResponse(reply=reply, session_id=session_id, follow_up_questions=[])


def _format_report(report: FullBiasReport, emotions: EmotionProfile, patterns: dict) -> str:
    emo = emotion_summary(emotions)
    lines = [
        f"## 🧠 Clarity Analysis\n",
        f"**Voice Emotion:** {emo}\n",
        f"**Risk Score:** {report.risk_score:.0%}\n",
        f"\n### 1. Framing Bias",
        f"You're framing this as: *{report.framing.original_frame}*\n",
        f"**Try these alternative frames:**",
    ]
    for i, f in enumerate(report.framing.alternative_frames, 1):
        lines.append(f"  {i}. {f}")
    lines.append(f"\n💡 *{report.framing.recommended_frame}*\n")

    lines.append(f"\n### 2. Confirmation Bias")
    lines.append(f"You seem to be leaning towards: *{report.confirmation.user_leaning}*\n")
    lines.append(f"**Counter-arguments found (via Yutori Research):**")
    for ca in report.confirmation.counter_arguments[:3]:
        lines.append(f"  • {ca}")

    lines.append(f"\n### 3. Emotional Reactivity")
    lines.append(f"{'⚠️ This appears to be an emotionally reactive decision.' if report.emotional.is_reactive else '✅ Your emotional state seems stable for decision-making.'}")
    lines.append(f"{report.emotional.recommendation}")
    if report.emotional.cooling_period_suggested:
        lines.append(f"🕐 **Suggested: Wait 48 hours before committing.**")

    lines.append(f"\n### 4. Overconfidence Check")
    lines.append(f"Your confidence: **{report.overconfidence.stated_confidence:.0%}** → Calibrated: **{report.overconfidence.calibrated_confidence:.0%}**")
    lines.append(f"**If confidence drops 50%:** {report.overconfidence.adjusted_scenario}")

    if patterns.get("patterns"):
        lines.append(f"\n### 📊 Your Historical Patterns")
        for p in patterns["patterns"]:
            lines.append(f"  • {p}")

    lines.append(f"\n### Overall Recommendation")
    lines.append(report.overall_recommendation)

    return "\n".join(lines)
