# SpeakBloom — Adaptive English Speaking Coach

## Project Details

### What Was Built & Why These Features Were Chosen

Traditional grammar checkers show red strikethroughs, long lists of errors, and low scores—which immediately discourages a hesitant speaker and makes her want to quit. SpeakBloom was designed from the ground up to remove judgment while delivering real, lasting speaking improvement:

1. **Recording-Driven Adaptive Coaching (No Stigmatizing Labels)**
   - *What:* Instead of forcing users to label themselves as "nervous" or "confident," the backend (`coaching_engine.py` + `personalization_engine.py`) detects hesitation markers (`uh`, `um`, pauses), incomplete sentences, Hindi-English code-switching, and live Web Audio volume/pause signals directly from the recording.
   - *Why:* A nervous speaker doesn't have to admit she's nervous to receive supportive coaching, and as her recordings become smoother across sessions, the coach naturally steps up to more direct, constructive feedback.

2. **Zero-Judgment "Thought First → Smooth Upgrade → Micro-Win" Feedback**
   - *What:* When hesitation or code-switching is detected, the UI hides red error counts and strikethroughs. It leads with **"What Landed Well"** (validating her intended meaning), followed by **"One Smooth Upgrade"** (with soft purple word-level highlighting of only what changed and a **Hear it** audio button), and **"Your Next Micro-Win"**.
   - *Why:* Seeing that her idea succeeded *first* removes shame; seeing just one focused, pure-English upgrade makes improvement feel achievable in 5 seconds.

3. **Hindi-English Code-Switching Preservation + Hindi Bridge Mode**
   - *What:* Transcription preserves her exact Hinglish words (never erasing or shaming her Hindi), while **"Smoother way to say it"** always translates and polishes the full thought into **100% pure, natural English**, paired with an optional Hinglish explanation (`explanation_hi` / `hindi_bridge_note`).
   - *Why:* Learners in small towns often think in Hindi when stuck. Bridging from her own Hinglish thought to natural English helps her learn *how* to say her exact idea in English.

4. **How SpeakBloom Handles Both Learner Scenarios**
   - **Nervous Beginner (Hindi-English Mixing):** Selects `gentle` coaching, caps refinements to **1 focused tip**, activates **Hindi Bridge Mode**, removes filler pauses (`uh`/`um`), and shows a supportive 1-step rewrite with no intimidating error score.
   - **Confident Learner (Quick Improver):** Selects `direct` constructive coaching, provides up to **3 precision refinements** (word choice, prepositions, verb forms), offers **Simple / Conversational / Executive** alternatives, and automatically suggests stepping up difficulty (`auto_adjust_difficulty`) when scores stay consistently high.

5. **Personalized Practice Lab with "Before & After" Voice Playback**
   - *What:* Repeat-after-me exercises across Simple, Conversational, and Professional levels, plus side-by-side playback of her **1st Recording (Before)** and **2nd Recording (After)**.
   - *Why:* Hearing her own voice sound smoother on the second try builds real self-belief.

6. **Personalisation Engine (Long-Term Memory + User-Specific RAG + Dynamic Prompts)**
   - *What:* Stores per-user memories (`learner_memories`), vocabulary mastery (`personal_vocabulary`), and past sessions (`sessions`) to dynamically construct Gemini prompts and rotate fresh, interest-tailored speaking topics every time she clicks **Record Again** or **New Topic**.
   - *Why:* When the coach remembers her profession, interests, and past wins, it feels like a patient personal mentor rather than a generic tool.

7. **Offline-First, Real-Time Adaptation & Privacy-by-Design**
   - *What:* Offline session queue with selective delta-sync, real-time Web Audio pause/volume cues, signed bearer-token authentication, per-learner rate limiting, and full JSON data export / transactional account deletion.
   - *Why:* Learners in small towns may have patchy connectivity and deserve full privacy over their voice practice.

---

### Implementation Details

- **Modular Gemini Pipeline (`backend/app/gemini_service.py`):** Rather than one large prompt, responsibilities are split into 5 schema-constrained JSON tasks using `google-genai` (`gemini-3.5-flash-lite`):
  1. *Audio Analysis:* Transcribes spoken audio while preserving Hindi-English code-switching, detects languages, hesitation markers, incomplete clauses, accent, and phoneme focus.
  2. *Grammar & Fluency Analysis:* Identifies refinements, strips vocal fillers (`uh`, `um`, `er`, `ah`), enforces pure-English rewrites (`improved_response`, `alternatives`), and filters out ungrounded/hallucinated corrections (`filter_grounded_corrections`).
  3. *Adaptive Coaching:* Generates encouragement, Hindi Bridge notes, and 3-level repeat-after-me drills using the dynamic personalization context.
  4. *Personalized Prompts:* Generates non-repeating prompts tailored to `profession`, `interests`, `goal`, and `mistake_profile`, excluding `avoid_topics`.
  5. *Practice Comparison:* Compares first and second attempts to highlight concrete improvements and next challenges.
- **SQLite Persistence & Indexing (`backend/app/database.py`):** Stores `learners`, `sessions`, `recurring_mistakes`, `practice_attempts`, `learner_memories`, `personal_vocabulary`, `audit_logs`, and `api_usage` with composite indexes on `(learner_id, created_at)` and atomic `BEGIN IMMEDIATE` transactions for daily usage caps.
- **Real-Time Audio Signals (`frontend/src/components/SpeakingStudio.jsx`):** Uses Web Audio `AnalyserNode` during `MediaRecorder` capture to monitor RMS volume and pause frequency, surfacing live non-intrusive cues and sending `realtime_signals` to `adapt_to_signals()`.
- **Auth, Security & Privacy (`backend/app/security.py`, `backend/app/main.py`):** Issues HMAC-SHA256 signed bearer tokens (`Authorization: Bearer <token>`) bound to `learner_id`, enforces Helmet-style security headers, per-learner sliding-window rate limiting, input sanitization, and transactional data export/deletion.

### Design Decisions

- **Backend-Owned Coaching Strategy (`coaching_engine.py`):** Coaching strategy (`gentle` / `balanced` / `direct`) is computed deterministically in the backend from recorded hesitation signals, code-switching, session history, and explicit user settings—never blindly delegated to LLM sentiment.
- **Pure-English Rewrites with Hinglish Scaffolding:** Even when a learner mixes Hindi and English, **"Smoother way to say it"** always outputs 100% pure, natural English so she knows *how* to say her thought, while `explanation_hi` and `hindi_bridge_note` explain *why* in familiar Hinglish.
- **Lightweight Per-User RAG (`personalization_engine.py`):** Uses SQLite-backed keyword overlap, importance, and recency scoring strictly scoped to the authenticated `learner_id`, avoiding external vector-DB infrastructure while keeping each learner's data isolated.
- **Progressive Fallbacks:** Transient Gemini errors retry with exponential backoff (`_call_with_backoff`) and log structured warnings before falling back to deterministic local processing so the learner is never blocked by a blank error screen.

### Assumptions

- **Browser Capabilities:** Voice recording assumes a modern browser supporting `navigator.mediaDevices.getUserMedia`, `MediaRecorder` (`audio/webm`), and Web Audio `AudioContext`; speech playback uses `window.speechSynthesis`.
- **API & Connectivity:** Live audio transcription requires a valid `GEMINI_API_KEY` in `backend/.env` and internet access; without it, text-based analysis and offline queuing remain functional.
- **Language Scope:** Code-switching support targets Hindi-English (Romanized Hinglish and Devanagari) alongside US, UK, Australian, and Canadian English variants.
- **Prototype Deployment Scale:** Assumes single-node deployment with local SQLite storage and browser `localStorage` for learner session tokens and offline queue persistence.

### Current Limitations

- **Offline Audio Transcription:** Offline Mode queues and processes text responses locally with selective delta-sync (`POST /api/sync/{learner_id}`), but raw audio clips still require online Gemini connectivity to transcribe.
- **In-Memory Rate Limiter:** `SlidingWindowRateLimiter` stores request timestamps in process memory, so limits reset on server restart and are not shared across multiple worker processes.
- **Keyword-Based User RAG:** `retrieve_user_context` uses token overlap + importance + recency rather than dense vector embeddings, so semantically similar phrasings without shared keywords may not match.
- **Schema Migrations:** Schema evolution currently uses startup `ALTER TABLE` checks in `init_db()` rather than a dedicated migration tool like Alembic.
- **Pronunciation Playback:** The **Hear it** button relies on client-side `speechSynthesis` voices installed in the user's OS/browser rather than neural TTS audio.

---

## Tech Stack & Project Structure

- **Frontend (`frontend/`):** Vite + React + Tailwind CSS (Purple, Dark Purple, Black & White theme; voice recorder with live Web Audio signal detection, feedback dashboard, practice lab, Bloom progress garden, and settings).
- **Backend (`backend/`):** FastAPI + SQLite + Google Gen AI SDK (`google-genai` using `gemini-3.5-flash-lite` with structured JSON schemas, anti-hallucination grounding, and offline fallback).

## Setup & Running Locally

### 1. Backend (FastAPI)

```powershell
cd backend
pip install -r requirements.txt
```

Add your Google AI Studio Gemini API key to `backend/.env`:

```env
GEMINI_API_KEY=your_actual_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
```

> **Security:** Never put `GEMINI_API_KEY` in `frontend/` or React environment variables. All Gemini calls go through FastAPI.

Start the backend:

```powershell
uvicorn app.main:app --reload --port 8000
```

Verify Gemini connectivity: visit `http://127.0.0.1:8000/api/gemini/verify`.

### 2. Frontend (React + Tailwind)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.
