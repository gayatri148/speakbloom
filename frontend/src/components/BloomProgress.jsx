import { useState } from 'react';
import { Sparkles, CheckCircle2, Sprout, Volume2, BookMarked, Clock, Brain, Trash2, Flame, Award, Share2 } from 'lucide-react';

function BloomFlower({ percentage }) {
  const petalCount = Math.max(3, Math.min(8, Math.round((percentage / 100) * 8)));
  const petals = Array.from({ length: petalCount }, (_, i) => i * (360 / petalCount));

  return (
    <svg viewBox="0 0 120 120" className="h-28 w-28 shrink-0">
      <line x1="60" y1="62" x2="60" y2="112" stroke="#9333ea" strokeWidth="4" strokeLinecap="round" />
      <path d="M60 94 Q42 84 44 74 Q56 76 60 88" fill="#6b21a8" />
      <path d="M60 86 Q78 76 76 66 Q64 68 60 80" fill="#7e22ce" />
      {petals.map((angle) => (
        <ellipse
          key={angle}
          cx="60"
          cy="38"
          rx="10"
          ry="18"
          fill="#c084fc"
          fillOpacity="0.85"
          transform={`rotate(${angle} 60 56)`}
        />
      ))}
      <circle cx="60" cy="56" r="11" fill="#ffffff" />
    </svg>
  );
}

export default function BloomProgress({ progress, englishVariant = 'en-US', onDeleteMemory }) {
  const [copiedShare, setCopiedShare] = useState(false);

  if (!progress) {
    return (
      <div className="rounded-2xl border border-purple-500/20 bg-[#110a1d] p-8 text-center text-purple-100/70">
        Complete your first speaking session to watch your Bloom grow.
      </div>
    );
  }

  const handleShareProgress = async () => {
    const summary = `SpeakBloom Progress: ${progress.bloom_stage} (${progress.bloom_percentage}%) · ${progress.total_sessions} sessions · ${progress.streak_days || 0}-day streak`;
    try {
      await navigator.clipboard.writeText(summary);
      setCopiedShare(true);
      setTimeout(() => setCopiedShare(false), 2500);
    } catch {
      // Clipboard unavailable
    }
  };

  const speakPhrase = (text) => {
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = englishVariant;
      utter.rate = 0.9;
      window.speechSynthesis.speak(utter);
    }
  };

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-purple-500/30 bg-gradient-to-br from-[#190e2e] to-black p-6">
        <div className="flex flex-col items-center gap-6 sm:flex-row">
          <BloomFlower percentage={progress.bloom_percentage} />
          <div className="flex-1 text-center sm:text-left">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-purple-600/25 px-3 py-1 text-xs font-semibold text-purple-200">
              <Sprout className="h-3.5 w-3.5 text-purple-300" />
              Stage: {progress.bloom_stage} ({progress.bloom_percentage}%)
            </span>
            <h3 className="mt-2 text-2xl font-bold text-white">
              {progress.learner.name}&rsquo;s Speaking Garden
            </h3>
            <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-xl border border-purple-500/20 bg-black/60 p-3">
                <div className="text-xs text-purple-200/60">Sessions</div>
                <div className="text-lg font-bold text-white">{progress.total_sessions}</div>
              </div>
              <div className="rounded-xl border border-purple-500/20 bg-black/60 p-3">
                <div className="text-xs text-purple-200/60">Practices</div>
                <div className="text-lg font-bold text-white">{progress.total_practices}</div>
              </div>
              <div className="rounded-xl border border-purple-500/20 bg-black/60 p-3">
                <div className="flex items-center gap-1 text-xs text-purple-200/60">
                  <Clock className="h-3 w-3 text-purple-400" />
                  This Week
                </div>
                <div className="text-lg font-bold text-purple-300">
                  {progress.weekly_minutes_spoken ?? 0} min
                </div>
              </div>
              <div className="rounded-xl border border-purple-500/20 bg-black/60 p-3">
                <div className="text-xs text-purple-200/60">Avg Flow</div>
                <div className="text-lg font-bold text-white">{progress.average_fluency}</div>
              </div>
            </div>
          </div>
        </div>

        <div className="mt-5 border-t border-purple-500/20 pt-4">
          <div className="text-xs font-semibold uppercase tracking-wider text-purple-300">
            Your Wins &amp; Momentum
          </div>
          <div className="mt-2 flex flex-wrap gap-2">
            {progress.strengths.map((s, idx) => (
              <span
                key={idx}
                className="inline-flex items-center gap-1.5 rounded-lg border border-purple-500/30 bg-purple-950/50 px-3 py-1.5 text-xs text-purple-100"
              >
                <CheckCircle2 className="h-3.5 w-3.5 text-purple-400" />
                {s}
              </span>
            ))}
          </div>
        </div>
      </div>

      {(progress.streak_message || progress.peer_benchmark_message || progress.learning_style_nudge || (progress.badges && progress.badges.length > 0)) && (
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-4 space-y-2">
            {progress.streak_message && (
              <div className="flex items-start gap-2.5">
                <Flame className="mt-0.5 h-5 w-5 shrink-0 text-purple-400" />
                <div>
                  <div className="text-sm font-medium text-white">{progress.streak_message}</div>
                  {progress.milestone_celebration && (
                    <p className="mt-1 text-xs text-purple-300">{progress.milestone_celebration}</p>
                  )}
                </div>
              </div>
            )}
            {progress.badges && progress.badges.length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {progress.badges.map((b) => (
                  <span
                    key={b}
                    className="inline-flex items-center gap-1 rounded-full border border-purple-400/35 bg-purple-600/20 px-2.5 py-0.5 text-[11px] font-semibold text-purple-200"
                  >
                    <Award className="h-3 w-3 text-purple-300" />
                    {b}
                  </span>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-4 space-y-1.5 flex flex-col justify-between">
            <div className="space-y-1">
              {progress.peer_benchmark_message && (
                <p className="text-sm text-purple-100">{progress.peer_benchmark_message}</p>
              )}
              {progress.community_milestone && (
                <p className="text-xs text-purple-200/70">{progress.community_milestone}</p>
              )}
              {progress.learning_style_nudge && (
                <p className="text-xs text-purple-300/80">{progress.learning_style_nudge}</p>
              )}
            </div>
            <div className="pt-1">
              <button
                type="button"
                onClick={handleShareProgress}
                className="inline-flex items-center gap-1.5 rounded-lg border border-purple-500/30 bg-black/50 px-3 py-1.5 text-xs text-purple-200 hover:bg-purple-950/50 cursor-pointer"
              >
                <Share2 className="h-3.5 w-3.5" />
                {copiedShare ? 'Summary Copied (No Transcripts Shared)' : 'Share Milestone'}
              </button>
            </div>
          </div>
        </div>
      )}

      {progress.personal_vocabulary && progress.personal_vocabulary.length > 0 && (
        <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-6">
          <h4 className="flex items-center gap-2 text-sm font-semibold uppercase tracking-wider text-purple-200">
            <Sparkles className="h-4 w-4 text-purple-400" />
            Personal Vocabulary Mastery
          </h4>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            {progress.personal_vocabulary.map((v) => (
              <div
                key={v.id}
                className="rounded-xl border border-purple-500/20 bg-black/60 p-3.5 flex items-center justify-between gap-3"
              >
                <div>
                  <p className="text-sm font-medium text-white">&ldquo;{v.phrase}&rdquo;</p>
                  <span className="text-[11px] uppercase text-purple-300/70">
                    {v.category.replace('_', ' ')} · Mastery {v.mastery_level}/3
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => speakPhrase(v.phrase)}
                  className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-purple-500/30 bg-[#140b24] px-2.5 py-1.5 text-xs text-purple-200 hover:bg-[#1f1238] cursor-pointer"
                >
                  <Volume2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {progress.unlocked_phrases && progress.unlocked_phrases.length > 0 && (
        <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-6">
          <h4 className="flex items-center gap-2 text-sm font-semibold uppercase tracking-wider text-purple-200">
            <BookMarked className="h-4 w-4 text-purple-400" />
            Phrases Unlocked ({progress.unlocked_phrases.length})
          </h4>
          <p className="mt-1 text-xs text-purple-200/60">
            Your personal phrasebook of smoother expressions from your sessions.
          </p>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            {progress.unlocked_phrases.map((item) => (
              <div
                key={item.session_id}
                className="rounded-xl border border-purple-500/20 bg-black/60 p-4 flex items-start justify-between gap-3"
              >
                <div>
                  <p className="text-sm font-medium text-white">&ldquo;{item.phrase}&rdquo;</p>
                  <p className="mt-1 text-xs text-purple-200/50 line-clamp-1">{item.topic}</p>
                </div>
                <button
                  type="button"
                  onClick={() => speakPhrase(item.phrase)}
                  className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-purple-500/30 bg-[#140b24] px-2.5 py-1.5 text-xs text-purple-200 hover:bg-[#1f1238] cursor-pointer"
                >
                  <Volume2 className="h-3.5 w-3.5" />
                  Hear
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {progress.memories && progress.memories.length > 0 && (
        <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-6">
          <h4 className="flex items-center gap-2 text-sm font-semibold uppercase tracking-wider text-purple-200">
            <Brain className="h-4 w-4 text-purple-400" />
            What SpeakBloom Remembers About You
          </h4>
          <p className="mt-1 text-xs text-purple-200/60">
            Long-term context used to personalize your prompts and coaching.
          </p>
          <div className="mt-4 space-y-2.5">
            {progress.memories.map((mem) => (
              <div
                key={mem.id}
                className="rounded-xl border border-purple-500/20 bg-black/60 px-4 py-3 flex items-center justify-between gap-3"
              >
                <div>
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-purple-300">
                    {mem.memory_type.replace('_', ' ')}
                  </span>
                  <p className="mt-0.5 text-sm text-purple-100">{mem.content}</p>
                </div>
                {onDeleteMemory && (
                  <button
                    type="button"
                    onClick={() => onDeleteMemory(mem.id)}
                    title="Forget this memory"
                    className="rounded-lg p-1.5 text-purple-200/45 hover:bg-purple-950/60 hover:text-purple-200 cursor-pointer"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {progress.recurring_mistakes.length > 0 && (
        <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-6">
          <h4 className="flex items-center gap-2 text-sm font-semibold uppercase tracking-wider text-purple-200">
            <Sparkles className="h-4 w-4 text-purple-400" />
            Patterns We&rsquo;re Strengthening Together
          </h4>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            {progress.recurring_mistakes.map((m) => (
              <div
                key={m.category}
                className="rounded-xl border border-purple-500/20 bg-black/60 p-4 space-y-1"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase text-purple-300">
                    {m.category.replace('_', ' ')}
                  </span>
                  <span className="text-xs text-purple-200/60">
                    Practiced {m.resolved_count}/{m.occurrence_count}
                  </span>
                </div>
                <p className="text-xs text-purple-200/55">{m.example_original}</p>
                <p className="text-sm text-white">{m.example_corrected}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {progress.sessions.length > 0 && (
        <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-6">
          <h4 className="text-sm font-semibold uppercase tracking-wider text-purple-200">
            Recent Sessions
          </h4>
          <div className="mt-3 space-y-3">
            {progress.sessions.map((s) => (
              <div
                key={s.id}
                className="rounded-xl border border-purple-500/20 bg-black/60 p-4 flex flex-wrap items-center justify-between gap-3"
              >
                <div className="max-w-xl">
                  <div className="text-xs text-purple-200/55">{s.prompt_topic}</div>
                  <p className="mt-1 text-sm text-white">&ldquo;{s.transcript}&rdquo;</p>
                </div>
                <div className="flex items-center gap-3 text-xs">
                  <span className="font-semibold text-purple-300">
                    Flow {s.fluency_score}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
