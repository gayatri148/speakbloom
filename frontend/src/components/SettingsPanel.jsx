import { useEffect, useState } from 'react';
import { Sliders, Cpu, ShieldCheck, Check, Loader2, User, Download, Trash2 } from 'lucide-react';

const DIFFICULTY_LABELS = {
  beginner: 'Beginner',
  intermediate: 'Intermediate',
  advanced: 'Advanced',
  native: 'Native Level',
};

const FEEDBACK_STYLE_LABELS = {
  gentle_encouragement: 'Gentle Encouragement',
  detailed_analysis: 'Detailed Analysis',
  immediate_corrections: 'Immediate Corrections',
  end_of_session_summary: 'End-of-Session Summary',
};

const VARIANT_LABELS = {
  'en-US': 'US English (en-US)',
  'en-GB': 'UK English (en-GB)',
  'en-AU': 'Australian English (en-AU)',
  'en-CA': 'Canadian English (en-CA)',
};

const PERSONALITY_LABELS = {
  warm_mentor: 'Warm Mentor',
  crisp_coach: 'Crisp Coach',
  friendly_peer: 'Friendly Peer',
  interview_pro: 'Interview Pro',
};

const LANGUAGE_LABELS = {
  bilingual: 'Hindi + English (Bilingual)',
  hindi_bridge: 'Hindi Bridge Focus',
  english: 'English Only',
};

const CELEBRATION_LABELS = {
  minimal: 'Minimal',
  moderate: 'Moderate',
  enthusiastic: 'Enthusiastic',
};

const toCsv = (arr) => (Array.isArray(arr) ? arr.join(', ') : '');
const fromCsv = (str) =>
  str
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean);

export default function SettingsPanel({
  learner,
  options,
  onSave,
  onExportData,
  onDeleteAllData,
  loading,
}) {
  const [form, setForm] = useState({
    difficulty_level: learner?.difficulty_level || 'beginner',
    feedback_style: learner?.feedback_style || 'gentle_encouragement',
    english_variant: learner?.english_variant || 'en-US',
    ai_personality: learner?.ai_personality || 'warm_mentor',
    preferred_language: learner?.preferred_language || 'bilingual',
    gemini_model: learner?.gemini_model || 'gemini-3.5-flash-lite',
    profession: learner?.profession || '',
    interestsText: toCsv(learner?.interests),
    learning_context: learner?.learning_context || '',
    daily_goal_minutes: learner?.daily_goal_minutes || 10,
    vocabularyFocusText: toCsv(learner?.vocabulary_focus),
    avoidTopicsText: toCsv(learner?.avoid_topics),
    celebration_style: learner?.celebration_style || 'moderate',
    community_opt_in: learner?.community_opt_in ?? true,
  });
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (!learner) return;
    setForm({
      difficulty_level: learner.difficulty_level || 'beginner',
      feedback_style: learner.feedback_style || 'gentle_encouragement',
      english_variant: learner.english_variant || 'en-US',
      ai_personality: learner.ai_personality || 'warm_mentor',
      preferred_language: learner.preferred_language || 'bilingual',
      gemini_model: learner.gemini_model || 'gemini-3.5-flash-lite',
      profession: learner.profession || '',
      interestsText: toCsv(learner.interests),
      learning_context: learner.learning_context || '',
      daily_goal_minutes: learner.daily_goal_minutes || 10,
      vocabularyFocusText: toCsv(learner.vocabulary_focus),
      avoidTopicsText: toCsv(learner.avoid_topics),
      celebration_style: learner.celebration_style || 'moderate',
      community_opt_in: learner.community_opt_in ?? true,
    });
  }, [learner?.id]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaved(false);
    await onSave({
      difficulty_level: form.difficulty_level,
      feedback_style: form.feedback_style,
      english_variant: form.english_variant,
      ai_personality: form.ai_personality,
      preferred_language: form.preferred_language,
      gemini_model: form.gemini_model,
      profession: form.profession.trim(),
      interests: fromCsv(form.interestsText),
      learning_context: form.learning_context.trim(),
      daily_goal_minutes: Number(form.daily_goal_minutes) || 10,
      vocabulary_focus: fromCsv(form.vocabularyFocusText),
      avoid_topics: fromCsv(form.avoidTopicsText),
      celebration_style: form.celebration_style,
      community_opt_in: Boolean(form.community_opt_in),
    });
    setSaved(true);
    setTimeout(() => setSaved(false), 2500);
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-6 space-y-5">
        <div className="flex items-center gap-2.5">
          <Sliders className="h-5 w-5 text-purple-400" />
          <div>
            <h3 className="text-lg font-semibold text-white">Learning Settings</h3>
            <p className="text-xs text-purple-200/60">
              Adjust proficiency difficulty, feedback style, and English accent recognition.
            </p>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-purple-300">
              Difficulty Level
            </label>
            <select
              value={form.difficulty_level}
              onChange={(e) => setForm({ ...form, difficulty_level: e.target.value })}
              className="mt-1.5 w-full rounded-xl border border-purple-500/30 bg-black/70 px-3 py-2.5 text-sm text-white focus:border-purple-400 focus:outline-none"
            >
              {(options?.difficulty_levels || Object.keys(DIFFICULTY_LABELS)).map((lvl) => (
                <option key={lvl} value={lvl} className="bg-[#110a1d]">
                  {DIFFICULTY_LABELS[lvl] || lvl}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-purple-300">
              Feedback Style
            </label>
            <select
              value={form.feedback_style}
              onChange={(e) => setForm({ ...form, feedback_style: e.target.value })}
              className="mt-1.5 w-full rounded-xl border border-purple-500/30 bg-black/70 px-3 py-2.5 text-sm text-white focus:border-purple-400 focus:outline-none"
            >
              {(options?.feedback_styles || Object.keys(FEEDBACK_STYLE_LABELS)).map((st) => (
                <option key={st} value={st} className="bg-[#110a1d]">
                  {FEEDBACK_STYLE_LABELS[st] || st}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-purple-300">
              Recognition Language
            </label>
            <select
              value={form.english_variant}
              onChange={(e) => setForm({ ...form, english_variant: e.target.value })}
              className="mt-1.5 w-full rounded-xl border border-purple-500/30 bg-black/70 px-3 py-2.5 text-sm text-white focus:border-purple-400 focus:outline-none"
            >
              {(options?.english_variants || Object.keys(VARIANT_LABELS)).map((v) => (
                <option key={v} value={v} className="bg-[#110a1d]">
                  {VARIANT_LABELS[v] || v}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-6 space-y-5">
        <div className="flex items-center gap-2.5">
          <User className="h-5 w-5 text-purple-400" />
          <div>
            <h3 className="text-lg font-semibold text-white">Personal Profile &amp; Context</h3>
            <p className="text-xs text-purple-200/60">
              Used to tailor speaking prompts, examples, and vocabulary to your life.
            </p>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-purple-300">
              Profession / Role
            </label>
            <input
              type="text"
              value={form.profession}
              onChange={(e) => setForm({ ...form, profession: e.target.value })}
              placeholder="e.g. Software Engineer, Student"
              className="mt-1.5 w-full rounded-xl border border-purple-500/30 bg-black/70 px-3 py-2.5 text-sm text-white focus:border-purple-400 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-purple-300">
              Interests (comma-separated)
            </label>
            <input
              type="text"
              value={form.interestsText}
              onChange={(e) => setForm({ ...form, interestsText: e.target.value })}
              placeholder="e.g. coding, cricket, music"
              className="mt-1.5 w-full rounded-xl border border-purple-500/30 bg-black/70 px-3 py-2.5 text-sm text-white focus:border-purple-400 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-purple-300">
              Vocabulary Focus
            </label>
            <input
              type="text"
              value={form.vocabularyFocusText}
              onChange={(e) => setForm({ ...form, vocabularyFocusText: e.target.value })}
              placeholder="e.g. phrasal_verbs, idioms, business_terms"
              className="mt-1.5 w-full rounded-xl border border-purple-500/30 bg-black/70 px-3 py-2.5 text-sm text-white focus:border-purple-400 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-purple-300">
              Topics to Avoid
            </label>
            <input
              type="text"
              value={form.avoidTopicsText}
              onChange={(e) => setForm({ ...form, avoidTopicsText: e.target.value })}
              placeholder="e.g. politics"
              className="mt-1.5 w-full rounded-xl border border-purple-500/30 bg-black/70 px-3 py-2.5 text-sm text-white focus:border-purple-400 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-purple-300">
              Daily Goal (Minutes)
            </label>
            <input
              type="number"
              min={5}
              max={120}
              value={form.daily_goal_minutes}
              onChange={(e) => setForm({ ...form, daily_goal_minutes: e.target.value })}
              className="mt-1.5 w-full rounded-xl border border-purple-500/30 bg-black/70 px-3 py-2.5 text-sm text-white focus:border-purple-400 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-purple-300">
              Celebration Style
            </label>
            <select
              value={form.celebration_style}
              onChange={(e) => setForm({ ...form, celebration_style: e.target.value })}
              className="mt-1.5 w-full rounded-xl border border-purple-500/30 bg-black/70 px-3 py-2.5 text-sm text-white focus:border-purple-400 focus:outline-none"
            >
              {Object.entries(CELEBRATION_LABELS).map(([k, label]) => (
                <option key={k} value={k} className="bg-[#110a1d]">
                  {label}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-6 space-y-5">
        <div className="flex items-center gap-2.5">
          <Cpu className="h-5 w-5 text-purple-400" />
          <div>
            <h3 className="text-lg font-semibold text-white">Advanced Settings</h3>
            <p className="text-xs text-purple-200/60">
              Customize AI personality, Hindi/English support, and model selection.
            </p>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-purple-300">
              AI Personality
            </label>
            <select
              value={form.ai_personality}
              onChange={(e) => setForm({ ...form, ai_personality: e.target.value })}
              className="mt-1.5 w-full rounded-xl border border-purple-500/30 bg-black/70 px-3 py-2.5 text-sm text-white focus:border-purple-400 focus:outline-none"
            >
              {(options?.ai_personalities || Object.keys(PERSONALITY_LABELS)).map((p) => (
                <option key={p} value={p} className="bg-[#110a1d]">
                  {PERSONALITY_LABELS[p] || p}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-purple-300">
              Multi-language Support
            </label>
            <select
              value={form.preferred_language}
              onChange={(e) => setForm({ ...form, preferred_language: e.target.value })}
              className="mt-1.5 w-full rounded-xl border border-purple-500/30 bg-black/70 px-3 py-2.5 text-sm text-white focus:border-purple-400 focus:outline-none"
            >
              {(options?.preferred_languages || Object.keys(LANGUAGE_LABELS)).map((l) => (
                <option key={l} value={l} className="bg-[#110a1d]">
                  {LANGUAGE_LABELS[l] || l}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-purple-300">
              Model Selection
            </label>
            <select
              value={form.gemini_model}
              onChange={(e) => setForm({ ...form, gemini_model: e.target.value })}
              className="mt-1.5 w-full rounded-xl border border-purple-500/30 bg-black/70 px-3 py-2.5 text-sm text-white focus:border-purple-400 focus:outline-none"
            >
              {(options?.models || ['gemini-3.5-flash-lite', 'gemini-3.5-flash', 'gemini-2.5-pro']).map(
                (m) => (
                  <option key={m} value={m} className="bg-[#110a1d]">
                    {m}
                  </option>
                )
              )}
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-purple-500/20">
          <span className="inline-flex items-center gap-1.5 text-xs text-purple-200/55">
            <ShieldCheck className="h-4 w-4 text-purple-400" />
            Protected by rate limiting, security headers, and grounded coaching guardrails
          </span>

          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-xl bg-purple-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-purple-500 disabled:opacity-50 cursor-pointer"
          >
            {loading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : saved ? (
              <Check className="h-4 w-4" />
            ) : null}
            {saved ? 'Settings Saved' : 'Save Settings'}
          </button>
        </div>
      </div>

      {/* Privacy & Data Controls */}
      <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-6 space-y-4">
        <div className="flex items-center justify-between gap-4">
          <div>
            <h4 className="text-sm font-semibold text-white">Community Benchmarks</h4>
            <p className="text-xs text-purple-200/60">
              Opt in to anonymized peer benchmarks and community milestones.
            </p>
          </div>
          <input
            type="checkbox"
            checked={Boolean(form.community_opt_in)}
            onChange={(e) => setForm({ ...form, community_opt_in: e.target.checked })}
            className="h-4 w-4 accent-purple-500 cursor-pointer"
          />
        </div>

        <div className="flex flex-wrap gap-3 pt-2 border-t border-purple-500/20">
          {onExportData && (
            <button
              type="button"
              onClick={onExportData}
              className="inline-flex items-center gap-1.5 rounded-xl border border-purple-500/30 bg-black/60 px-4 py-2 text-xs font-medium text-purple-200 hover:bg-purple-950/50 cursor-pointer"
            >
              <Download className="h-3.5 w-3.5" />
              Export My Data (JSON)
            </button>
          )}
          {onDeleteAllData && (
            <button
              type="button"
              onClick={onDeleteAllData}
              className="inline-flex items-center gap-1.5 rounded-xl border border-rose-500/40 bg-rose-950/30 px-4 py-2 text-xs font-medium text-rose-200 hover:bg-rose-950/60 cursor-pointer"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Delete All My Data
            </button>
          )}
        </div>
      </div>
    </form>
  );
}
