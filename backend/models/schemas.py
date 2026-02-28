"""Pydantic models for Clarity API."""
from pydantic import BaseModel
from typing import List, Optional


class EmotionProfile(BaseModel):
    stress: float = 0.0
    confidence: float = 0.0
    uncertainty: float = 0.0
    excitement: float = 0.0
    sadness: float = 0.0


class FramingAnalysis(BaseModel):
    original_frame: str = ""
    alternative_frames: List[str] = []
    recommended_frame: str = ""
    explanation: str = ""


class ConfirmationBiasAnalysis(BaseModel):
    user_leaning: str = ""
    counter_arguments: List[str] = []
    counter_evidence_sources: List[str] = []
    balanced_perspective: str = ""


class EmotionalReactivityAnalysis(BaseModel):
    is_reactive: bool = False
    emotional_triggers: List[str] = []
    emotion_summary: str = ""
    recommendation: str = ""
    cooling_period_suggested: bool = False


class OverconfidenceAnalysis(BaseModel):
    stated_confidence: float = 0.0
    calibrated_confidence: float = 0.0
    best_case_scenario: str = ""
    worst_case_scenario: str = ""
    adjusted_scenario: str = ""
    recommendation: str = ""


class FullBiasReport(BaseModel):
    decision_summary: str = ""
    framing: FramingAnalysis
    confirmation: ConfirmationBiasAnalysis
    emotional: EmotionalReactivityAnalysis
    overconfidence: OverconfidenceAnalysis
    overall_recommendation: str = ""
    risk_score: float = 0.5


class DecisionRequest(BaseModel):
    transcription: str
    emotion_profile: EmotionProfile
    user_id: str = "default_user"
    session_id: Optional[str] = None


class ConversationRequest(BaseModel):
    message: str
    session_id: str
    user_id: str = "default_user"


class ConversationResponse(BaseModel):
    reply: str
    session_id: str
    follow_up_questions: List[str] = []


class VoiceUploadResponse(BaseModel):
    transcription: str
    emotion_profile: EmotionProfile
    session_id: str
