import { useState } from 'react';
import { Sparkles, Languages, CheckCircle2, HeartHandshake, Volume2, ArrowRight, ChevronDown, ChevronUp } from 'lucide-react';

export default function FeedbackDashboard({
  session,
  englishVariant = 'en-US',
  preferredLanguage = 'bilingual',
  feedbackStyle = 'gentle_encouragement',
  difficultyLevel = 'beginner',
  onApplyDifficulty,
}) {
  const [showSummaryDetails, setShowSummaryDetails] = useState(false);

  if (!session) return null;

  const isGentle = session.coaching_strategy === 'gentle';
  const showHindi = preferredLanguage !== 'english';
  const isSummaryMode = feedbackStyle === 'end_of_session_summary';

  const speakPhrase = (text) => {
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = englishVariant;
      utter.rate = 0.9;
      window.speechSynthesis.speak(utter);
    }
  };

  const renderHighlightedUpgrade = (rawText, upgradedText) => {
    const rawTokens = new Set(
      (rawText || '')
        .toLowerCase()
        .replace(/[^\w\s']/g, '')
        .split(/\s+/)
        .filter(Boolean)
    );
    return upgradedText.split(/(\s+)/).map((part, idx) => {
      if (!part.trim()) return part;
      const clean = part.toLowerCase().replace(/[^\w']/g, '');
      const isNew = clean && !rawTokens.has(clean);
      return isNew ? (
        <span
          key={idx}
          className="rounded bg-purple-500/35 px-1 py-0.5 text-white border border-purple-400/40"
        >
          {part}
        </span>
      ) : (
        <span key={idx}>{part}</span>
      );
    });
  };

  const nextDifficulty = (() => {
    const order = ['beginner', 'intermediate', 'advanced', 'native'];
    const idx = order.indexOf(difficultyLevel);
    if (session.difficulty_suggestion === 'level_up' && idx < order.length - 1) return order[idx + 1];
    if (session.difficulty_suggestion === 'level_down' && idx > 0) return order[idx - 1];
    return null;
  })();

  if (isGentle) {
    const primaryUpgrade = session.corrections[0];
    const normalize = (s) => (s || '').toLowerCase().replace(/[^\w\s]/g, '').trim();
    const isAlreadyClean =
      normalize(session.transcript) === normalize(session.improved_response);
    const displayUpgrade = isAlreadyClean
      ? session.alternatives?.conversational || session.improved_response
      : session.improved_response;

    return (
      <div className="space-y-5">
        {/* 1. Thought Landed First — Zero Judgment */}
        <div className="rounded-2xl border border-purple-500/30 bg-gradient-to-br from-[#190e2e] to-black p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="inline-flex items-center gap-2 rounded-full border border-purple-400/30 bg-purple-600/20 px-3.5 py-1 text-xs font-semibold text-purple-200">
              <HeartHandshake className="h-3.5 w-3.5 text-purple-300" />
              Supportive Coaching
            </span>
            <span className="text-xs text-purple-200/60">
              {session.detected_languages.join(' + ')}
            </span>
          </div>

          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-purple-300">
              What Landed Well
            </div>
            <p className="mt-1.5 text-lg font-medium text-white">
              &ldquo;{session.intended_meaning}&rdquo;
            </p>
            <p className="mt-2 text-sm leading-relaxed text-purple-100/80">
              {session.encouragement}
            </p>
          </div>

          {showHindi && session.hindi_bridge_note && (
            <div className="flex items-start gap-3 rounded-xl border border-purple-500/25 bg-purple-950/50 p-4">
              <Languages className="mt-0.5 h-5 w-5 shrink-0 text-purple-300" />
              <p className="text-sm text-purple-100">{session.hindi_bridge_note}</p>
            </div>
          )}
        </div>

        {/* 2. The Bridge: Your Words -> Smooth Upgrade (No red X or strikethrough) */}
        <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-6 space-y-4">
          <div className="text-xs font-semibold uppercase tracking-wider text-purple-300">
            One Smooth Upgrade
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl border border-purple-500/20 bg-black/60 p-4">
              <div className="text-xs text-purple-200/60">What you said</div>
              <p className="mt-1.5 text-sm text-purple-100">&ldquo;{session.transcript}&rdquo;</p>
            </div>

            <div className="rounded-xl border border-purple-400/40 bg-purple-950/40 p-4">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-purple-300">
                  {isAlreadyClean ? 'Already natural — another way to say it' : 'Smoother way to say it'}
                </span>
                <button
                  type="button"
                  onClick={() => speakPhrase(displayUpgrade)}
                  className="inline-flex items-center gap-1 rounded-lg bg-purple-600/30 px-2.5 py-1 text-xs text-white hover:bg-purple-600/50 cursor-pointer"
                >
                  <Volume2 className="h-3.5 w-3.5" />
                  Hear it
                </button>
              </div>
              <p className="mt-1.5 text-base font-semibold leading-relaxed text-white">
                &ldquo;{renderHighlightedUpgrade(session.transcript, displayUpgrade)}&rdquo;
              </p>
            </div>
          </div>

          {primaryUpgrade && (
            <div className="rounded-xl bg-black/50 p-4 space-y-1">
              <p className="text-sm text-purple-100/90">{primaryUpgrade.explanation}</p>
              {showHindi && primaryUpgrade.explanation_hi && (
                <p className="text-xs text-purple-300/80">{primaryUpgrade.explanation_hi}</p>
              )}
            </div>
          )}
        </div>

        {/* 3. Micro-Win Next Step */}
        <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-purple-300">
              Your Next Micro-Win
            </div>
            <p className="mt-1 text-sm text-white">{session.practice_task}</p>
          </div>
          <span className="inline-flex items-center gap-1 text-xs font-medium text-purple-300">
            Open Practice Lab <ArrowRight className="h-3.5 w-3.5" />
          </span>
        </div>

        {session.pronunciation_focus && session.pronunciation_focus.length > 0 && (
          <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-5 space-y-2.5">
            <div className="text-xs font-semibold uppercase tracking-wider text-purple-300">
              Pronunciation &amp; Accent Focus {session.detected_accent ? `(${session.detected_accent})` : ''}
            </div>
            <div className="grid gap-2.5 sm:grid-cols-2">
              {session.pronunciation_focus.map((pf, idx) => (
                <div key={idx} className="rounded-xl border border-purple-500/20 bg-black/60 p-3.5">
                  <div className="text-xs font-semibold text-purple-200">
                    {pf.sound_or_pattern} · <span className="text-white">{pf.example_word}</span>
                  </div>
                  <p className="mt-1 text-xs text-purple-100/75">{pf.tip}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {nextDifficulty && session.difficulty_message && (
          <div className="rounded-2xl border border-purple-400/35 bg-purple-950/40 p-4 flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-purple-100">{session.difficulty_message}</p>
            {onApplyDifficulty && (
              <button
                type="button"
                onClick={() => onApplyDifficulty(nextDifficulty)}
                className="rounded-lg bg-purple-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-purple-500 cursor-pointer"
              >
                Switch to {nextDifficulty}
              </button>
            )}
          </div>
        )}
      </div>
    );
  }

  // Constructive Mode for Confident / Fluent Speakers
  return (
    <div className="space-y-5">
      <div className="rounded-2xl border border-purple-500/30 bg-gradient-to-br from-[#190e2e] to-black p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <span className="rounded-full border border-purple-400/40 bg-purple-600/25 px-3.5 py-1 text-xs font-semibold text-purple-200">
              {session.coaching_strategy === 'direct'
                ? 'Constructive Polish'
                : 'Balanced Growth'}
            </span>
            <span className="rounded-full border border-purple-500/25 bg-black/60 px-3 py-1 text-xs text-purple-200/80">
              {session.detected_languages.join(' + ')}
            </span>
          </div>
          <div className="flex gap-4 text-sm">
            <span className="text-purple-100/75">
              Flow <strong className="text-white">{session.fluency_score}</strong>/100
            </span>
            <span className="text-purple-100/75">
              Clarity <strong className="text-purple-300">{session.clarity_score}</strong>/100
            </span>
          </div>
        </div>

        <p className="mt-4 text-sm leading-relaxed text-purple-100/90">
          {session.encouragement}
        </p>

        {showHindi && session.hindi_bridge_note && (
          <div className="mt-3 flex items-start gap-3 rounded-xl border border-purple-500/25 bg-purple-950/50 p-4">
            <Languages className="mt-0.5 h-5 w-5 shrink-0 text-purple-300" />
            <p className="text-sm text-purple-100">{session.hindi_bridge_note}</p>
          </div>
        )}
      </div>

      {isSummaryMode && (
        <div className="flex justify-end">
          <button
            type="button"
            onClick={() => setShowSummaryDetails((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-purple-500/30 bg-[#140b24] px-4 py-2 text-xs font-medium text-purple-200 hover:bg-[#1e1136] cursor-pointer"
          >
            {showSummaryDetails ? (
              <>
                <ChevronUp className="h-3.5 w-3.5" /> Hide Line-by-Line Breakdown
              </>
            ) : (
              <>
                <ChevronDown className="h-3.5 w-3.5" /> View Line-by-Line Breakdown
              </>
            )}
          </button>
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded-2xl border border-purple-500/20 bg-[#110a1d] p-5">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-purple-300">
            Your Recording
          </h4>
          <p className="mt-2 text-base text-white">&ldquo;{session.transcript}&rdquo;</p>
        </div>

        <div className="rounded-2xl border border-purple-500/20 bg-[#110a1d] p-5">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-purple-300">
            Core Message
          </h4>
          <p className="mt-2 text-base text-purple-100">{session.intended_meaning}</p>
        </div>
      </div>

      {(!isSummaryMode || showSummaryDetails) && session.corrections.length > 0 && (
        <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-6">
          <h4 className="flex items-center gap-2 text-sm font-semibold uppercase tracking-wider text-purple-200">
            <Sparkles className="h-4 w-4 text-purple-400" />
            Constructive Refinements ({session.corrections.length})
          </h4>
          <div className="mt-4 space-y-3">
            {session.corrections.map((c, idx) => (
              <div
                key={idx}
                className="rounded-xl border border-purple-500/20 bg-black/60 p-4 space-y-1.5"
              >
                <div className="flex flex-wrap items-center gap-2 text-sm">
                  <span className="text-purple-200/70">{c.original}</span>
                  <span className="text-purple-400">→</span>
                  <span className="font-semibold text-white">{c.corrected}</span>
                  <span className="ml-auto rounded bg-purple-950 px-2 py-0.5 text-xs text-purple-300">
                    {c.category}
                  </span>
                </div>
                <p className="text-sm text-purple-100/80">{c.explanation}</p>
                {showHindi && c.explanation_hi && (
                  <p className="text-xs text-purple-300/75">{c.explanation_hi}</p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-6">
        <h4 className="flex items-center gap-2 text-sm font-semibold uppercase tracking-wider text-purple-200">
          <CheckCircle2 className="h-4 w-4 text-purple-400" />
          Elevated Phrasing Options
        </h4>
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          {[
            { key: 'simple', label: 'Simple' },
            { key: 'conversational', label: 'Conversational' },
            { key: 'professional', label: 'Executive / Pro' },
          ].map((lvl) => (
            <div
              key={lvl.key}
              className="rounded-xl border border-purple-500/20 bg-black/60 p-4"
            >
              <span className="text-xs font-semibold uppercase text-purple-400">
                {lvl.label}
              </span>
              <p className="mt-1.5 text-sm text-white">
                {session.alternatives[lvl.key]}
              </p>
            </div>
          ))}
        </div>
      </div>

      {session.pronunciation_focus && session.pronunciation_focus.length > 0 && (
        <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-5 space-y-2.5">
          <div className="text-xs font-semibold uppercase tracking-wider text-purple-300">
            Pronunciation &amp; Accent Focus {session.detected_accent ? `(${session.detected_accent})` : ''}
          </div>
          <div className="grid gap-2.5 sm:grid-cols-2">
            {session.pronunciation_focus.map((pf, idx) => (
              <div key={idx} className="rounded-xl border border-purple-500/20 bg-black/60 p-3.5">
                <div className="text-xs font-semibold text-purple-200">
                  {pf.sound_or_pattern} · <span className="text-white">{pf.example_word}</span>
                </div>
                <p className="mt-1 text-xs text-purple-100/75">{pf.tip}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {nextDifficulty && session.difficulty_message && (
        <div className="rounded-2xl border border-purple-400/35 bg-purple-950/40 p-4 flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-purple-100">{session.difficulty_message}</p>
          {onApplyDifficulty && (
            <button
              type="button"
              onClick={() => onApplyDifficulty(nextDifficulty)}
              className="rounded-lg bg-purple-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-purple-500 cursor-pointer"
            >
              Switch to {nextDifficulty}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
