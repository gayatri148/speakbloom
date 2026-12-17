"""Pydantic request and response schemas for SpeakBloom."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field

ComfortLevel = Literal["auto", "nervous_beginner", "building_confidence", "confident"]
PreferredLanguage = Literal["english", "hindi_bridge", "bilingual"]
CoachingStrategy = Literal["gentle", "balanced", "direct"]
ExpressionLevel = Literal["simple", "conversational", "professional"]
DifficultyLevel = Literal["beginner", "intermediate", "advanced", "native"]
FeedbackStyle = Literal[
    "gentle_encouragement",
    "detailed_analysis",
    "immediate_corrections",
    "end_of_session_summary",
]
EnglishVariant = Literal["en-US", "en-GB", "en-AU", "en-CA"]
AIPersonality = Literal["warm_mentor", "crisp_coach", "friendly_peer", "interview_pro"]
CelebrationStyle = Literal["minimal", "moderate", "enthusiastic"]


class LearnerCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    comfort_level: ComfortLevel = "auto"
    preferred_language: PreferredLanguage = "bilingual"
    goal: str = Field(default="daily_conversation", max_length=100)
    difficulty_level: DifficultyLevel = "beginner"
    feedback_style: FeedbackStyle = "gentle_encouragement"
    english_variant: EnglishVariant = "en-US"
    ai_personality: AIPersonality = "warm_mentor"
    gemini_model: str = "gemini-3.5-flash-lite"
    interests: list[str] = Field(default_factory=list)
    profession: str = Field(default="", max_length=100)
    learning_context: str = Field(default="", max_length=150)
    timezone: str = Field(default="UTC", max_length=60)
    daily_goal_minutes: int = Field(default=10, ge=5, le=120)
    vocabulary_focus: list[str] = Field(default_factory=list)
    avoid_topics: list[str] = Field(default_factory=list)
    celebration_style: CelebrationStyle = "moderate"
    community_opt_in: bool = True


class LearnerSettingsUpdate(BaseModel):
    difficulty_level: DifficultyLevel | None = None
    feedback_style: FeedbackStyle | None = None
    english_variant: EnglishVariant | None = None
    ai_personality: AIPersonality | None = None
    preferred_language: PreferredLanguage | None = None
    gemini_model: str | None = None
    interests: list[str] | None = None
    profession: str | None = None
    learning_context: str | None = None
    timezone: str | None = None
    daily_goal_minutes: int | None = Field(default=None, ge=5, le=120)
    vocabulary_focus: list[str] | None = None
    avoid_topics: list[str] | None = None
    celebration_style: CelebrationStyle | None = None
    community_opt_in: bool | None = None


class LearnerOut(BaseModel):
    id: str
    name: str
    comfort_level: ComfortLevel
    preferred_language: PreferredLanguage
    goal: str
    difficulty_level: DifficultyLevel = "beginner"
    feedback_style: FeedbackStyle = "gentle_encouragement"
    english_variant: EnglishVariant = "en-US"
    ai_personality: AIPersonality = "warm_mentor"
    gemini_model: str = "gemini-3.5-flash-lite"
    interests: list[str] = Field(default_factory=list)
    profession: str = ""
    learning_context: str = ""
    timezone: str = "UTC"
    daily_goal_minutes: int = 10
    vocabulary_focus: list[str] = Field(default_factory=list)
    avoid_topics: list[str] = Field(default_factory=list)
    celebration_style: CelebrationStyle = "moderate"
    community_opt_in: bool = True
    access_token: str | None = None
    created_at: str


class CorrectionItem(BaseModel):
    original: str
    corrected: str
    explanation: str
    explanation_hi: str = ""
    category: str = "grammar"


class ExpressionAlternatives(BaseModel):
    simple: str
    conversational: str
    professional: str


class RepeatAfterMeItem(BaseModel):
    level: ExpressionLevel
    sentence: str
    tip: str


class TextSpeechRequest(BaseModel):
    learner_id: str
    prompt_topic: str = "Introduce yourself and talk about something you enjoy."
    transcript: str = Field(..., min_length=1, max_length=3000)
    duration_seconds: int = Field(default=0, ge=0, le=600)
    realtime_signals: dict[str, Any] = Field(default_factory=dict)


class PronunciationFocusItem(BaseModel):
    sound_or_pattern: str
    example_word: str
    tip: str


class SessionFeedbackOut(BaseModel):
    id: str
    learner_id: str
    prompt_topic: str
    transcript: str
    detected_languages: list[str]
    intended_meaning: str
    hesitation_markers: list[str]
    incomplete_sentences: list[str]
    learner_level: str
    coaching_strategy: CoachingStrategy
    vocabulary_level: ExpressionLevel
    corrections: list[CorrectionItem]
    alternatives: ExpressionAlternatives
    improved_response: str
    encouragement: str
    hindi_bridge_note: str
    practice_task: str
    repeat_after_me: list[RepeatAfterMeItem]
    fluency_score: int
    clarity_score: int
    confidence_signal: str
    detected_accent: str = ""
    suggested_variant: str = ""
    pronunciation_focus: list[PronunciationFocusItem] = Field(default_factory=list)
    difficulty_suggestion: str = "maintain"
    difficulty_message: str = ""
    used_gemini: bool
    created_at: str


class PracticeSubmitRequest(BaseModel):
    session_id: str
    learner_id: str
    target_sentence: str
    expression_level: ExpressionLevel = "conversational"
    second_transcript: str = Field(..., min_length=1, max_length=3000)


class PracticeComparisonOut(BaseModel):
    id: str
    session_id: str
    learner_id: str
    target_sentence: str
    expression_level: ExpressionLevel
    first_transcript: str
    second_transcript: str
    improvements: list[str]
    remaining_tips: list[str]
    next_challenge: str
    improvement_score: int
    used_gemini: bool
    created_at: str


class RecurringMistakeOut(BaseModel):
    category: str
    example_original: str
    example_corrected: str
    occurrence_count: int
    resolved_count: int
    last_seen_at: str


class UnlockedPhraseOut(BaseModel):
    session_id: str
    phrase: str
    topic: str
    created_at: str


class LearnerMemoryOut(BaseModel):
    id: str
    memory_type: str
    content: str
    source_topic: str
    importance: int
    recall_count: int
    updated_at: str


class PersonalVocabItemOut(BaseModel):
    id: str
    phrase: str
    category: str
    mastery_level: int
    last_practiced_at: str


class BloomProgressOut(BaseModel):
    learner: LearnerOut
    total_sessions: int
    total_practices: int
    bloom_stage: str
    bloom_percentage: int
    average_fluency: int
    average_clarity: int
    recent_improvement_delta: int
    weekly_minutes_spoken: float
    streak_days: int = 0
    streak_message: str = ""
    peer_benchmark_message: str = ""
    community_milestone: str = ""
    badges: list[str] = Field(default_factory=list)
    milestone_celebration: str = ""
    difficulty_suggestion: str = "maintain"
    difficulty_message: str = ""
    learning_signals: dict[str, Any] = Field(default_factory=dict)
    learning_style_nudge: str = ""
    personal_vocabulary: list[PersonalVocabItemOut] = Field(default_factory=list)
    unlocked_phrases: list[UnlockedPhraseOut]
    memories: list[LearnerMemoryOut] = []
    strengths: list[str]
    recurring_mistakes: list[RecurringMistakeOut]
    sessions: list[SessionFeedbackOut]
