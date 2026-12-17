# SpeakBloom — Adaptive English Speaking Coach

## Project Details

### Problem Statement
**Context:** A 22-year-old in a small town is learning spoken English on Seekho. She records a 30-second voice note answering *"Tell me about yourself"*. She mixes Hindi and English and makes a few grammar mistakes.

**Challenge:** Build an AI that helps her understand what went wrong in her answer and say it better, without making her feel judged or wanting to quit—and demonstrate how the AI handles both:
1. **A confident learner** who improves quickly, and
2. **A nervous beginner** who keeps switching to Hindi.

---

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
