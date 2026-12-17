"""Modular Gemini integration via google-genai with structured JSON outputs
and deterministic offline fallback when no API key is configured.
"""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

from google import genai
from google.genai import types
from pydantic import BaseModel

from .coaching_engine import CoachingPlan
from .config import get_settings
from .security import clamp_score, filter_grounded_corrections, sanitize_transcript

logger = logging.getLogger("speakbloom.gemini")


# --- Structured output schemas for Gemini ---

class _PronunciationFocusSchema(BaseModel):
    sound_or_pattern: str
    example_word: str
    tip: str


class _AudioAnalysisSchema(BaseModel):
    transcript: str
    detected_languages: list[str]
    intended_meaning: str
    hesitation_markers: list[str]
    incomplete_sentences: list[str]
    detected_accent: str = ""
    suggested_variant: str = ""
    pronunciation_focus: list[_PronunciationFocusSchema] = []


class _PersonalizedPromptItem(BaseModel):
    id: str
    title: str
    prompt: str
    level: str


class _PersonalizedPromptsSchema(BaseModel):
    prompts: list[_PersonalizedPromptItem]


class _CorrectionSchema(BaseModel):
    original: str
    corrected: str
    explanation: str
    explanation_hi: str
    category: str


class _AlternativesSchema(BaseModel):
    simple: str
    conversational: str
    professional: str


class _GrammarAnalysisSchema(BaseModel):
    corrections: list[_CorrectionSchema]
    alternatives: _AlternativesSchema
    improved_response: str
    fluency_score: int
    clarity_score: int


class _RepeatAfterMeSchema(BaseModel):
    level: str
    sentence: str
    tip: str


class _CoachingOutputSchema(BaseModel):
    encouragement: str
    hindi_bridge_note: str
    practice_task: str
    repeat_after_me: list[_RepeatAfterMeSchema]


class _PracticeCompareSchema(BaseModel):
    improvements: list[str]
    remaining_tips: list[str]
    next_challenge: str
    improvement_score: int


def _get_client() -> genai.Client | None:
    settings = get_settings()
    if not settings.has_live_gemini_key:
        return None
    return genai.Client(api_key=settings.gemini_api_key)


def _resolve_model(model_name: str | None) -> str:
    settings = get_settings()
    if model_name and model_name in settings.allowed_models:
        return model_name
    return settings.gemini_model


def _call_with_backoff(fn, max_retries: int = 2, base_delay: float = 0.5):
    """Execute Gemini API call with exponential backoff on transient failures."""
    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            return fn()
        except Exception as exc:
            last_exc = exc
            if attempt == max_retries:
                break
            time.sleep(base_delay * (2**attempt))
    raise last_exc  # type: ignore[misc]


def verify_gemini_connection() -> dict[str, Any]:
    """Phase 1 helper: make a basic Gemini API call and verify the response."""
    settings = get_settings()
    client = _get_client()
    if client is None:
        return {
            "configured": False,
            "model": settings.gemini_model,
            "message": "GEMINI_API_KEY is not set in backend/.env yet. Running with local fallback.",
        }
    try:
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents="Reply with exactly: SpeakBloom Gemini connection verified.",
        )
        return {
            "configured": True,
            "model": settings.gemini_model,
            "message": (response.text or "").strip(),
        }
    except Exception as exc:
        return {
            "configured": True,
            "model": settings.gemini_model,
            "error": str(exc),
        }


# --- Task 1: Audio transcription & understanding ---

def analyze_audio_with_gemini(
    *,
    audio_bytes: bytes,
    mime_type: str,
    prompt_topic: str,
    english_variant: str = "en-US",
    model_name: str | None = None,
) -> tuple[dict[str, Any], bool]:
    """Send recorded audio to Gemini for transcription + code-switching preservation."""
    client = _get_client()
    if client is None:
        raise RuntimeError(
            "GEMINI_API_KEY is not configured in backend/.env. "
            "Add your Google AI Studio key to transcribe live audio, or use text/demo mode."
        )

    model = _resolve_model(model_name)
    prompt = (
        "You are transcribing an English learner's spoken audio for SpeakBloom.\n"
        f"Speaking prompt topic: {prompt_topic}\n"
        f"Expected English accent/variant: {english_variant}\n"
        "Guardrails: Transcribe ONLY what is actually spoken in the audio. Do not invent words.\n"
        "Instructions:\n"
        "1. Transcribe the exact spoken words. Preserve Hindi-English code-switching "
        "in Romanized Hindi or Devanagari as naturally spoken (do NOT translate Hindi words into English in the transcript).\n"
        "2. List detected_languages (e.g. ['English'] or ['Hindi', 'English']).\n"
        "3. State the learner's intended_meaning in warm second-person ('You...').\n"
        "4. List hesitation_markers (e.g. 'uh', 'um', 'like...', pauses, repeated words).\n"
        "5. List any incomplete_sentences.\n"
        "6. Identify detected_accent (e.g. 'Indian English', 'US English', 'UK English'), "
        "suggested_variant (one of 'en-US', 'en-GB', 'en-AU', 'en-CA' if different/helpful, else empty), "
        "and up to 2 gentle pronunciation_focus items (sound_or_pattern like '/v/ vs /w/' or '/t/ vs /th/', "
        "example_word from their speech, and a practical tip).\n"
    )
    response = _call_with_backoff(
        lambda: client.models.generate_content(
            model=model,
            contents=[
                types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
                prompt,
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=_AudioAnalysisSchema,
                temperature=0.1,
            ),
        )
    )
    data = json.loads(response.text)
    data["transcript"] = sanitize_transcript(data.get("transcript", ""))
    return data, True


def analyze_transcript_understanding(
    *,
    transcript: str,
    prompt_topic: str,
    english_variant: str = "en-US",
    model_name: str | None = None,
) -> tuple[dict[str, Any], bool]:
    """Extract languages, intended meaning, hesitations from a text transcript."""
    clean_transcript = sanitize_transcript(transcript)
    client = _get_client()
    if client is not None:
        try:
            model = _resolve_model(model_name)
            prompt = (
                "Analyze this English learner's spoken transcript.\n"
                f"Topic: {prompt_topic}\n"
                f"English variant: {english_variant}\n"
                f"Transcript: {clean_transcript}\n"
                "Guardrail: Stay strictly grounded in the transcript. Preserve the transcript exactly. "
                "Detect languages (Hindi, English), write intended_meaning in warm second-person "
                "(e.g. 'You introduced yourself as...'), list hesitation_markers (like 'uh', 'um', pauses), "
                "and list incomplete_sentences."
            )
            response = _call_with_backoff(
                lambda: client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=_AudioAnalysisSchema,
                        temperature=0.1,
                    ),
                )
            )
            data = json.loads(response.text)
            data["transcript"] = clean_transcript
            return data, True
        except Exception as exc:
            logger.warning("Gemini transcript understanding failed, using fallback: %s", exc, exc_info=True)

    return _fallback_understanding(clean_transcript), False


# --- Task 2: Grammar & language analysis ---

def analyze_grammar(
    *,
    transcript: str,
    intended_meaning: str,
    detected_languages: list[str],
    vocabulary_level: str,
    max_corrections: int,
    difficulty_level: str = "beginner",
    english_variant: str = "en-US",
    model_name: str | None = None,
) -> tuple[dict[str, Any], bool]:
    clean_transcript = sanitize_transcript(transcript)
    client = _get_client()
    if client is not None:
        try:
            model = _resolve_model(model_name)
            prompt = (
                "You are an English grammar & fluency analyzer for Indian learners.\n"
                f"Original transcript: {clean_transcript}\n"
                f"Intended meaning: {intended_meaning}\n"
                f"Detected languages: {detected_languages}\n"
                f"Learner difficulty level: {difficulty_level}\n"
                f"English variant: {english_variant}\n"
                f"Target vocabulary level: {vocabulary_level}\n"
                f"Return at most {max_corrections} most impactful corrections.\n"
                "ANTI-HALLUCINATION GUARDRAIL: Every correction's 'original' field MUST quote "
                "exact words from the Original transcript above. Never invent mistakes that were not spoken.\n"
                "CRITICAL REQUIREMENTS:\n"
                "1. Remove ALL filler words ('uh', 'um', 'er', 'ah') and fix capitalization/punctuation in improved_response and alternatives.\n"
                "2. Catch missing words (e.g., 'don't how to' -> 'don't know how to'), missing verbs, articles, prepositions, and awkward phrasing.\n"
                "3. NEVER copy the raw transcript unchanged into improved_response if it has fillers, missing words, or grammar issues.\n"
                "4. PURE ENGLISH OUTPUT: Even when the Original transcript mixes Hindi and English (Hinglish/Devanagari), improved_response, alternatives (simple, conversational, professional), and every correction's 'corrected' field MUST be 100% pure, natural English expressing the learner's Intended meaning. Only 'explanation_hi' should be in Hinglish/Hindi.\n"
                "For each correction provide: original, corrected, explanation (simple English), "
                "explanation_hi (simple Hinglish/Hindi), and category "
                "(one of: prepositions, articles, verb_form, word_usage, sentence_structure, code_switching, fluency).\n"
                "Also provide simple, conversational, and professional alternatives, "
                "an improved_response matching the target vocabulary level, and integer scores "
                "fluency_score (0-100) and clarity_score (0-100)."
            )
            response = _call_with_backoff(
                lambda: client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=_GrammarAnalysisSchema,
                        temperature=0.2,
                    ),
                )
            )
            data = json.loads(response.text)
            grounded = filter_grounded_corrections(
                data.get("corrections", []), clean_transcript
            )
            data["corrections"] = grounded[:max_corrections]

            # General consistency check: ensure improved_response applies all grounded
            # corrections and never retains vocal filler words for any sentence.
            improved = data.get("improved_response") or clean_transcript
            for corr in data["corrections"]:
                orig = corr.get("original", "").strip()
                repl = corr.get("corrected", "").strip()
                if orig and repl and orig.lower() in improved.lower():
                    improved = re.sub(
                        re.escape(orig), repl, improved, count=1, flags=re.IGNORECASE
                    )
            cleaned_improved = _polish_surface_fluency(improved)
            alts = data.get("alternatives") or {}
            for k in ("simple", "conversational", "professional"):
                if alts.get(k):
                    alts[k] = _polish_surface_fluency(alts[k])

            # Ensure 'Smoother way to say it' never leaks Hindi/Hinglish words
            if _contains_hindi(cleaned_improved):
                for candidate in (
                    alts.get("conversational", ""),
                    alts.get("simple", ""),
                    intended_meaning,
                ):
                    if candidate and not _contains_hindi(candidate):
                        cleaned_improved = _polish_surface_fluency(candidate)
                        break
            data["improved_response"] = cleaned_improved
            data["alternatives"] = alts
            raw_words = re.sub(r"[^\w\s]", "", clean_transcript.lower())
            improved_words = re.sub(r"[^\w\s]", "", cleaned_improved.lower())
            if not data["corrections"] and raw_words != improved_words:
                data["corrections"] = [
                    {
                        "original": clean_transcript,
                        "corrected": cleaned_improved,
                        "explanation": "Removed filler pauses and smoothed the phrasing so it sounds natural.",
                        "explanation_hi": "Filler words hata kar sentence ko zyada smooth aur clear banaya gaya hai.",
                        "category": "fluency",
                    }
                ]
            data["fluency_score"] = clamp_score(data.get("fluency_score"), 75)
            data["clarity_score"] = clamp_score(data.get("clarity_score"), 80)
            return data, True
        except Exception as exc:
            logger.warning("Gemini grammar analysis failed, using fallback: %s", exc, exc_info=True)

    return _fallback_grammar(
        transcript=clean_transcript,
        intended_meaning=intended_meaning,
        detected_languages=detected_languages,
        vocabulary_level=vocabulary_level,
        max_corrections=max_corrections,
    ), False


# --- Task 3: Adaptive coaching & personalized practice ---

_PERSONALITY_GUIDES = {
    "warm_mentor": "Warm, reassuring, and nurturing. Celebrate effort first and soften every suggestion.",
    "crisp_coach": "Direct, concise, and no-fluff. Skip soft praise; state what to fix and the exact next drill.",
    "friendly_peer": "Casual, upbeat, and relatable—like a supportive friend chatting over coffee.",
    "interview_pro": "Polished, executive, and results-focused. Emphasize clarity, precision, and professional impact.",
}

_STYLE_GUIDES = {
    "gentle_encouragement": "Keep feedback light, reassuring, and focused on 1 small win.",
    "detailed_analysis": "Give thorough, specific linguistic reasoning for every adjustment.",
    "immediate_corrections": "Be direct and pinpoint exact phrase replacements immediately.",
    "end_of_session_summary": "Summarize overall patterns and key takeaways concisely.",
}


def generate_coaching_feedback(
    *,
    transcript: str,
    intended_meaning: str,
    grammar_data: dict[str, Any],
    plan: CoachingPlan,
    dynamic_context: str = "",
) -> tuple[dict[str, Any], bool]:
    client = _get_client()
    if client is not None:
        try:
            model = _resolve_model(plan.gemini_model)
            personality_desc = _PERSONALITY_GUIDES.get(
                plan.ai_personality, _PERSONALITY_GUIDES["warm_mentor"]
            )
            style_desc = _STYLE_GUIDES.get(
                plan.feedback_style, _STYLE_GUIDES["gentle_encouragement"]
            )
            prompt = (
                "Generate adaptive speaking coaching feedback for SpeakBloom.\n"
                f"AI Personality ({plan.ai_personality}): {personality_desc}\n"
                f"Feedback Style ({plan.feedback_style}): {style_desc}\n"
                f"Coaching strategy: {plan.strategy}\n"
                f"Hindi Bridge Mode active: {plan.hindi_bridge_active}\n"
                f"Learner progress context: {plan.progress_summary}\n"
                f"Dynamic Personalization Context (Profile, Long-Term Memories & User RAG):\n"
                f"{dynamic_context or 'No prior context.'}\n"
                f"Intended meaning: {intended_meaning}\n"
                f"Corrections: {json.dumps(grammar_data['corrections'])}\n"
                f"Improved response: {grammar_data['improved_response']}\n"
                f"Alternatives: {json.dumps(grammar_data['alternatives'])}\n"
                "CRITICAL: Strictly adopt the AI Personality tone and Feedback Style above. "
                "Personalize your encouragement using the learner's name, goals, and relevant memories/past context when helpful. "
                "If Crisp Coach or Interview Pro, do NOT sound overly soft or sugary. "
                "Reference only facts from the transcript, memories, and progress context above.\n"
                "Provide:\n"
                "- encouragement (written strictly in the requested AI Personality voice)\n"
                "- hindi_bridge_note (helpful Hinglish bridge explanation if Hindi Bridge Mode is active, else empty string)\n"
                "- practice_task (one clear repeat-after-me or extension task)\n"
                "- repeat_after_me: 3 items with level 'simple', 'conversational', 'professional', each with sentence and tip."
            )
            response = _call_with_backoff(
                lambda: client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=_CoachingOutputSchema,
                        temperature=0.3,
                    ),
                )
            )
            return json.loads(response.text), True
        except Exception as exc:
            logger.warning("Gemini coaching feedback failed, using fallback: %s", exc, exc_info=True)

    return _fallback_coaching(
        transcript=transcript,
        grammar_data=grammar_data,
        plan=plan,
    ), False


# --- Task 4: Practice second-attempt comparison ---

def compare_practice_attempt(
    *,
    first_transcript: str,
    target_sentence: str,
    second_transcript: str,
    expression_level: str,
    plan: CoachingPlan,
) -> tuple[dict[str, Any], bool]:
    clean_second = sanitize_transcript(second_transcript)
    client = _get_client()
    if client is not None:
        try:
            model = _resolve_model(plan.gemini_model)
            prompt = (
                "Compare the learner's first and second speaking attempts.\n"
                f"First attempt: {first_transcript}\n"
                f"Target practice sentence ({expression_level}): {target_sentence}\n"
                f"Second attempt: {clean_second}\n"
                f"Coaching strategy: {plan.strategy}, AI Personality: {plan.ai_personality}\n"
                "Guardrail: Base improvements strictly on differences between the first and second attempt.\n"
                "Highlight what improved, give 1-2 gentle remaining_tips, "
                "suggest next_challenge, and provide improvement_score (0-100)."
            )
            response = _call_with_backoff(
                lambda: client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=_PracticeCompareSchema,
                        temperature=0.2,
                    ),
                )
            )
            data = json.loads(response.text)
            data["improvement_score"] = clamp_score(data.get("improvement_score"), 78)
            return data, True
        except Exception as exc:
            logger.warning("Gemini practice comparison failed, using fallback: %s", exc, exc_info=True)

    return _fallback_practice_compare(
        first_transcript=first_transcript,
        target_sentence=target_sentence,
        second_transcript=clean_second,
        expression_level=expression_level,
    ), False


def generate_personalized_prompts(
    *,
    learner: dict[str, Any],
    user_context: dict[str, Any],
    n: int = 5,
    exclude_prompts: list[str] | None = None,
) -> list[dict[str, str]]:
    """Use Gemini (with smart fallback) to create prompts tailored to interests, profession, and mistakes."""
    interests = learner.get("interests") or []
    profession = learner.get("profession") or ""
    avoid = learner.get("avoid_topics") or []
    exclude_list = exclude_prompts or []
    mistakes = user_context.get("mistake_profile", {})
    top_mistake = max(mistakes, key=mistakes.get) if mistakes else ""

    client = _get_client()
    if client is not None:
        try:
            model = _resolve_model(learner.get("gemini_model"))
            prompt = (
                f"Generate {n} fresh, varied English speaking prompts for {learner['name']}.\n"
                f"Goal: {learner.get('goal')}, Learning context: {learner.get('learning_context') or 'general'}\n"
                f"Profession: {profession or 'not specified'}\n"
                f"Interests: {interests}\n"
                f"Difficulty level: {learner.get('difficulty_level', 'beginner')}\n"
                f"Top recurring mistake areas: {mistakes}\n"
                f"Topics to AVOID completely: {avoid}\n"
                f"Recently shown prompts (DO NOT repeat these): {exclude_list}\n"
                "Rules:\n"
                "- Make each prompt a fresh, engaging real-life topic.\n"
                "- Reference their profession or interests naturally when available.\n"
                "- Match their difficulty level.\n"
                "- Include 1-2 prompts that subtly practice their top mistake area (e.g., past tense for verb_form).\n"
                "- Return short, inviting prompts with unique ids."
            )
            response = _call_with_backoff(
                lambda: client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=_PersonalizedPromptsSchema,
                        temperature=0.5,
                    ),
                )
            )
            data = json.loads(response.text)
            items = data.get("prompts", [])
            if items:
                return items[:n]
        except Exception as exc:
            logger.warning("Gemini personalized prompts failed, using fallback: %s", exc, exc_info=True)

    # Deterministic profile-aware fallback
    prompts: list[dict[str, str]] = []
    if profession and interests:
        prompts.append(
            {
                "id": "dyn-prof-interest",
                "title": f"{profession.title()} & {interests[0].title()}",
                "prompt": f"Introduce yourself as a {profession}, and share what you enjoy about {interests[0]}.",
                "level": "Tailored to You",
            }
        )
    elif profession:
        prompts.append(
            {
                "id": "dyn-prof",
                "title": f"Life as a {profession.title()}",
                "prompt": f"Explain something interesting you worked on recently as a {profession}.",
                "level": "Tailored to Your Work",
            }
        )
    elif interests:
        prompts.append(
            {
                "id": "dyn-interest",
                "title": f"Talking About {interests[0].title()}",
                "prompt": f"Share why you enjoy {interests[0]} and a memorable moment related to it.",
                "level": "Tailored to Your Interests",
            }
        )

    if top_mistake == "verb_form":
        prompts.append(
            {
                "id": "dyn-verb",
                "title": "Recent Win (Past Tense)",
                "prompt": (
                    f"Describe a challenge you solved recently in {profession or 'your week'} using past tense."
                ),
                "level": "Targets Verb Forms",
            }
        )
    elif top_mistake == "prepositions":
        prompts.append(
            {
                "id": "dyn-prep",
                "title": "Where & How You Work",
                "prompt": "Describe where you usually work or study and what tools you rely on.",
                "level": "Targets Prepositions",
            }
        )

    return prompts


# --- Deterministic Fallback Analyzers (used when GEMINI_API_KEY is unset) ---

HINDI_MARKERS = {
    "mujhe", "hai", "hain", "mein", "me", "bolne", "hota", "hoti", "kya", "aur",
    "lekin", "kyunki", "thoda", "bahut", "samajh", "nahi", "nhi", "karna", "acha",
    "accha", "toh", "bhi", "mera", "meri", "hum", "aap", "matlab", "yaar", "ek",
}

HESITATION_WORDS = ("uh", "um", "umm", "er", "ah", "like...", "you know")


def _contains_hindi(text: str) -> bool:
    if re.search(r"[\u0900-\u097F]", text):
        return True
    tokens = re.findall(r"[a-z']+", text.lower())
    return sum(1 for t in tokens if t in HINDI_MARKERS) >= 2


def _polish_surface_fluency(text: str) -> str:
    """Universal surface cleanup: strip vocal fillers (uh, um, er, ah) and fix casing/spacing."""
    cleaned = re.sub(r"\b(uh+|um+|umm+|er+|ah+)\b[,.!?\s]*", " ", text, flags=re.IGNORECASE)
    cleaned = re.sub(r",\s*,+", ",", cleaned)
    cleaned = re.sub(r"^[,.\s]+", "", cleaned)
    cleaned = re.sub(r"\bi\b", "I", cleaned)
    cleaned = re.sub(r"\s+([,.!?])", r"\1", cleaned)
    cleaned = re.sub(r",\s*([.!?])$", r"\1", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    if cleaned:
        cleaned = cleaned[0].upper() + cleaned[1:]
        if cleaned[-1] not in ".!?":
            cleaned += "."
    return cleaned


def _fallback_understanding(transcript: str) -> dict[str, Any]:
    tokens = re.findall(r"[A-Za-z']+", transcript.lower())
    has_hindi = any(t in HINDI_MARKERS for t in tokens)
    has_devanagari = bool(re.search(r"[\u0900-\u097F]", transcript))
    languages = ["English"]
    if has_hindi or has_devanagari:
        languages = ["Hindi", "English"]

    hesitations = [
        w for w in HESITATION_WORDS if re.search(rf"\b{re.escape(w.rstrip('.'))}\b", transcript.lower())
    ]
    if "..." in transcript:
        hesitations.append("mid-sentence pause (...)")

    incomplete = []
    for part in re.split(r"[.!?]+", transcript):
        cleaned = part.strip()
        if cleaned and len(cleaned.split()) <= 2 and cleaned.lower() not in ("yes", "no", "hello"):
            incomplete.append(cleaned)

    lower = transcript.lower()
    if "mujhe english bolne" in lower or "problem hota" in lower:
        intended = "I find it difficult to speak English."
    elif "having interest" in lower:
        intended = "I am interested in coding."
    elif has_hindi or has_devanagari:
        intended = "The speaker is expressing their thought using a mix of Hindi and English."
    else:
        intended = transcript.strip()

    return {
        "transcript": transcript,
        "detected_languages": languages,
        "intended_meaning": intended,
        "hesitation_markers": hesitations,
        "incomplete_sentences": incomplete,
    }


def _fallback_grammar(
    *,
    transcript: str,
    intended_meaning: str,
    detected_languages: list[str],
    vocabulary_level: str,
    max_corrections: int,
) -> dict[str, Any]:
    lower = transcript.lower()
    corrections: list[dict[str, str]] = []

    if "having interest in" in lower:
        corrections.append(
            {
                "original": "I am having interest in coding.",
                "corrected": "I am interested in coding.",
                "explanation": "Use 'interested in' instead of 'having interest in' for natural English.",
                "explanation_hi": "'Having interest in' ki jagah 'interested in' use karna zyada natural hota hai.",
                "category": "word_usage",
            }
        )
    if "mujhe english bolne" in lower or "problem hota" in lower:
        corrections.append(
            {
                "original": transcript.strip(),
                "corrected": "I find it difficult to speak English.",
                "explanation": "Express the thought directly in English using 'I find it difficult to...'.",
                "explanation_hi": "Is baat ko English mein aise bol sakte hain: 'I find it difficult to speak English.'",
                "category": "code_switching",
            }
        )
    if re.search(r"\bdiscuss about\b", lower):
        corrections.append(
            {
                "original": "discuss about",
                "corrected": "discuss",
                "explanation": "'Discuss' already means 'talk about', so drop 'about'.",
                "explanation_hi": "'Discuss' ke saath 'about' lagane ki zaroorat nahi hoti.",
                "category": "prepositions",
            }
        )
    if re.search(r"\bi am working here since\b", lower):
        corrections.append(
            {
                "original": "I am working here since",
                "corrected": "I have been working here since",
                "explanation": "Use present perfect continuous ('have been working') with 'since'.",
                "explanation_hi": "'Since' ke saath 'have been working' use karein.",
                "category": "verb_form",
            }
        )
    if re.search(r"\b(uh+|um+|umm+|er+|ah+)\b", lower) and not corrections:
        corrections.append(
            {
                "original": transcript.strip(),
                "corrected": _polish_surface_fluency(transcript),
                "explanation": "Removed filler pauses ('uh'/'um') so your sentence flows smoothly.",
                "explanation_hi": "Beech ke filler words ('uh'/'um') hata kar sentence zyada confident lagta hai.",
                "category": "fluency",
            }
        )
    if re.search(r"\bi like (coding|music|reading|cricket)\b", lower) and not corrections:
        # Clean sentence!
        pass

    if not corrections and len(transcript.split()) < 5:
        corrections.append(
            {
                "original": transcript.strip(),
                "corrected": f"{transcript.strip().rstrip('.')} because it helps me grow.",
                "explanation": "Adding a short reason makes your sentence sound more complete and confident.",
                "explanation_hi": "Apne sentence mein chhota sa reason jodne se baat zyada clear lagti hai.",
                "category": "sentence_structure",
            }
        )
    elif not corrections and "Hindi" in detected_languages:
        corrections.append(
            {
                "original": transcript.strip(),
                "corrected": intended_meaning,
                "explanation": "You expressed the idea clearly; now try saying the full sentence in English.",
                "explanation_hi": "Aapne apni baat achhe se samjhayi; ab ise poora English mein bolne ki koshish karein.",
                "category": "code_switching",
            }
        )

    corrections = corrections[:max_corrections]

    if "having interest in" in lower:
        alts = {
            "simple": "I like coding.",
            "conversational": "I am interested in coding.",
            "professional": "I have a strong interest in software development and coding.",
        }
    elif "mujhe english bolne" in lower or "problem hota" in lower:
        alts = {
            "simple": "Speaking English is hard for me.",
            "conversational": "I find it difficult to speak English.",
            "professional": "I am currently working on improving my spoken English fluency.",
        }
    else:
        if "Hindi" in detected_languages and intended_meaning and not _contains_hindi(intended_meaning):
            base = _polish_surface_fluency(intended_meaning)
        else:
            polished = _polish_surface_fluency(transcript)
            base = polished if polished.lower() != transcript.strip().lower() else (
                corrections[0]["corrected"] if corrections else polished
            )
        alts = {
            "simple": base,
            "conversational": base,
            "professional": f"In my experience, {base[0].lower() + base[1:] if len(base) > 1 else base}",
        }

    improved = alts.get(vocabulary_level, alts["conversational"])
    fluency = 82 if not corrections else (64 if "Hindi" in detected_languages else 72)
    clarity = 86 if len(transcript.split()) >= 5 else 70

    return {
        "corrections": corrections,
        "alternatives": alts,
        "improved_response": improved,
        "fluency_score": fluency,
        "clarity_score": clarity,
    }


def _fallback_coaching(
    *,
    transcript: str,
    grammar_data: dict[str, Any],
    plan: CoachingPlan,
) -> dict[str, Any]:
    improved = grammar_data["improved_response"]
    alts = grammar_data["alternatives"]

    if plan.ai_personality == "crisp_coach":
        encouragement = (
            "Clear point. Cut the filler pauses and tighten the verb phrasing below—then repeat it once cleanly."
        )
        practice_task = f"Deliver this cleanly in one breath: \"{improved}\""
    elif plan.ai_personality == "interview_pro":
        encouragement = (
            "Good substance. For an interview or professional setting, use the polished phrasing below for stronger executive presence."
        )
        practice_task = f"Deliver the professional version with steady pacing: \"{alts['professional']}\""
    elif plan.ai_personality == "friendly_peer":
        encouragement = (
            "Nice! Your point totally came through. Try saying it like this—it'll sound super natural!"
        )
        practice_task = f"Say this out loud once: \"{improved}\""
    elif plan.strategy == "gentle":
        encouragement = (
            "Your thought came across clearly—nothing was 'wrong' with your idea. "
            "Let's unlock one smoother way to say this so it feels effortless next time."
        )
        practice_task = f"Say this once at your own pace: \"{alts['simple']}\""
    elif plan.strategy == "direct":
        encouragement = (
            "Strong delivery and clear intent. Here are constructive refinements to make "
            "your phrasing sharper and more impactful."
        )
        practice_task = f"Deliver \"{improved}\" and add one supporting reason."
    else:
        encouragement = (
            "Your message is clear and easy to follow. "
            "Try the smoother phrasing below to level up your natural flow."
        )
        practice_task = f"Practice saying: \"{improved}\""

    hindi_bridge_note = ""
    if plan.hindi_bridge_active:
        hindi_bridge_note = (
            f"Hindi Bridge: Aapka idea bilkul sahi hai. English mein ise aise bolein: \"{improved}\""
        )

    repeat_after_me = [
        {
            "level": "simple",
            "sentence": alts["simple"],
            "tip": "Short, clear, and easy to say without pausing.",
        },
        {
            "level": "conversational",
            "sentence": alts["conversational"],
            "tip": "Natural everyday phrasing used in casual chats.",
        },
        {
            "level": "professional",
            "sentence": alts["professional"],
            "tip": "Polished wording great for interviews or meetings.",
        },
    ]

    return {
        "encouragement": encouragement,
        "hindi_bridge_note": hindi_bridge_note,
        "practice_task": practice_task,
        "repeat_after_me": repeat_after_me,
    }


def _fallback_practice_compare(
    *,
    first_transcript: str,
    target_sentence: str,
    second_transcript: str,
    expression_level: str,
) -> dict[str, Any]:
    target_words = set(re.findall(r"[a-z]+", target_sentence.lower()))
    second_words = set(re.findall(r"[a-z]+", second_transcript.lower()))
    overlap = len(target_words & second_words) / max(len(target_words), 1)
    score = min(98, max(62, int(60 + overlap * 38)))

    improvements = [
        "Your second attempt is clearer and closer to natural English phrasing.",
    ]
    if len(second_transcript.split()) >= len(target_sentence.split()):
        improvements.append("You completed the full sentence smoothly without cutting it short.")
    if not any(w in second_words for w in HINDI_MARKERS):
        improvements.append("You expressed the full thought in English without switching languages.")

    remaining_tips = []
    if overlap < 0.75:
        remaining_tips.append(f"Try matching the key phrase in: \"{target_sentence}\"")
    else:
        remaining_tips.append("Great accuracy! Focus on speaking at a steady, relaxed pace.")

    next_level = "professional" if expression_level != "professional" else "conversational"
    return {
        "improvements": improvements,
        "remaining_tips": remaining_tips,
        "next_challenge": f"Now try adding a follow-up detail at the {next_level} level.",
        "improvement_score": score,
    }
