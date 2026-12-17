import { useState } from 'react';
import { Flower2, ShieldCheck, Loader2 } from 'lucide-react';

const LANGUAGE_OPTIONS = [
  {
    value: 'bilingual',
    label: 'English + Hindi Bridge',
    desc: 'Speak naturally in English or Hinglish with bilingual tips.',
  },
  {
    value: 'english',
    label: 'English Only',
    desc: 'All coaching notes and refinements in clear English.',
  },
];

const GOAL_OPTIONS = [
  { value: 'daily_conversation', label: 'Everyday Conversations' },
  { value: 'job_interviews', label: 'Career & Interviews' },
  { value: 'presentations', label: 'Presentations & Meetings' },
  { value: 'general_fluency', label: 'Overall Fluency' },
];

export default function OnboardingScreen({ onComplete, loading }) {
  const [name, setName] = useState('');
  const [profession, setProfession] = useState('');
  const [interestsRaw, setInterestsRaw] = useState('');
  const [preferredLanguage, setPreferredLanguage] = useState('bilingual');
  const [goal, setGoal] = useState('daily_conversation');
  const [error, setError] = useState('');

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!name.trim()) {
      setError('Please enter your name to begin.');
      return;
    }
    setError('');
    const interests = interestsRaw
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
    onComplete({
      name: name.trim(),
      comfort_level: 'auto',
      preferred_language: preferredLanguage,
      goal,
      profession: profession.trim(),
      interests,
      timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC',
    });
  };

  return (
    <div className="mx-auto max-w-xl px-4 py-12">
      <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-7 sm:p-9 shadow-2xl shadow-purple-950/50">
        <div className="flex items-center gap-3.5">
          <div className="rounded-xl bg-purple-600/20 p-3 text-purple-300">
            <Flower2 className="h-6 w-6" />
          </div>
          <div>
            <h2 className="text-2xl font-bold text-white">Welcome to SpeakBloom</h2>
            <p className="text-sm text-purple-100/65">
              Tell us your goal—our coach adapts to your voice as you speak.
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="mt-7 space-y-6">
          <div>
            <label className="block text-sm font-medium text-purple-100">Your Name</label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Enter your name"
              className="mt-2 w-full rounded-xl border border-purple-500/30 bg-black/70 px-4 py-3 text-white placeholder-purple-200/35 focus:border-purple-400 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-purple-100">
              Language Preference
            </label>
            <div className="mt-2 grid gap-3 sm:grid-cols-2">
              {LANGUAGE_OPTIONS.map((opt) => (
                <button
                  type="button"
                  key={opt.value}
                  onClick={() => setPreferredLanguage(opt.value)}
                  className={`rounded-xl border p-4 text-left transition cursor-pointer ${
                    preferredLanguage === opt.value
                      ? 'border-purple-400 bg-purple-600/20'
                      : 'border-purple-500/20 bg-black/50 hover:border-purple-500/40'
                  }`}
                >
                  <div className="font-semibold text-white text-sm">{opt.label}</div>
                  <div className="mt-1 text-xs text-purple-100/60">{opt.desc}</div>
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-purple-100">
              What are you practicing for?
            </label>
            <select
              value={goal}
              onChange={(e) => setGoal(e.target.value)}
              className="mt-2 w-full rounded-xl border border-purple-500/30 bg-black/70 px-4 py-3 text-white focus:border-purple-400 focus:outline-none"
            >
              {GOAL_OPTIONS.map((o) => (
                <option key={o.value} value={o.value} className="bg-[#110a1d]">
                  {o.label}
                </option>
              ))}
            </select>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-sm font-medium text-purple-100">
                Role / Profession <span className="text-xs text-purple-200/50">(optional)</span>
              </label>
              <input
                type="text"
                value={profession}
                onChange={(e) => setProfession(e.target.value)}
                placeholder="e.g. Software Engineer, Student"
                className="mt-2 w-full rounded-xl border border-purple-500/30 bg-black/70 px-4 py-3 text-sm text-white placeholder-purple-200/35 focus:border-purple-400 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-purple-100">
                Interests <span className="text-xs text-purple-200/50">(comma-separated)</span>
              </label>
              <input
                type="text"
                value={interestsRaw}
                onChange={(e) => setInterestsRaw(e.target.value)}
                placeholder="e.g. coding, cricket, music"
                className="mt-2 w-full rounded-xl border border-purple-500/30 bg-black/70 px-4 py-3 text-sm text-white placeholder-purple-200/35 focus:border-purple-400 focus:outline-none"
              />
            </div>
          </div>

          {error && (
            <div className="rounded-xl border border-rose-500/40 bg-rose-950/40 px-4 py-2.5 text-sm text-rose-200">
              {error}
            </div>
          )}

          <div className="flex items-center justify-between gap-4 pt-2">
            <span className="inline-flex items-center gap-1.5 text-xs text-purple-200/55">
              <ShieldCheck className="h-4 w-4 text-purple-400" />
              Private &amp; secure voice analysis
            </span>
            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center gap-2 rounded-xl bg-purple-600 px-6 py-3 font-semibold text-white shadow-lg shadow-purple-600/25 transition hover:bg-purple-500 disabled:opacity-50 cursor-pointer"
            >
              {loading && <Loader2 className="h-4 w-4 animate-spin" />}
              Enter Studio
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
