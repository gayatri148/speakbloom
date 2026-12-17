import { useEffect, useRef, useState } from 'react';
import { Volume2, Mic, Square, Send, Sparkles, CheckCircle2, Loader2 } from 'lucide-react';

export default function PracticeLab({
  session,
  englishVariant = 'en-US',
  firstAudioUrl = '',
  secondAudioUrl = '',
  onSubmitPracticeText,
  onSubmitPracticeAudio,
  practiceResult,
  loading,
}) {
  const [selectedLevel, setSelectedLevel] = useState(
    session?.vocabulary_level || 'conversational'
  );
  const [secondAttempt, setSecondAttempt] = useState('');
  const [recording, setRecording] = useState(false);
  const recorderRef = useRef(null);
  const chunksRef = useRef([]);

  useEffect(() => {
    setSelectedLevel(session?.vocabulary_level || 'conversational');
    setSecondAttempt('');
  }, [session?.id, session?.vocabulary_level]);

  if (!session) {
    return (
      <div className="rounded-2xl border border-purple-500/20 bg-[#110a1d] p-8 text-center text-purple-100/70">
        Record a response in Speak &amp; Feedback first to unlock personalized voice practice.
      </div>
    );
  }

  const items = session.repeat_after_me || [];
  const activeItem =
    items.find((i) => i.level === selectedLevel) ||
    items[0] || {
      level: selectedLevel,
      sentence: session.improved_response,
      tip: 'Speak clearly and steadily.',
    };

  const speakSentence = (text) => {
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = englishVariant;
      utter.rate = 0.92;
      window.speechSynthesis.speak(utter);
    }
  };

  const toggleRecord = async () => {
    if (recording) {
      recorderRef.current?.stop();
      setRecording(false);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      chunksRef.current = [];
      const recorder = new MediaRecorder(stream);
      recorderRef.current = recorder;
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      recorder.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || 'audio/webm' });
        const url = URL.createObjectURL(blob);
        stream.getTracks().forEach((t) => t.stop());
        onSubmitPracticeAudio({
          sessionId: session.id,
          targetSentence: activeItem.sentence,
          expressionLevel: activeItem.level,
          audioBlob: blob,
          audioUrl: url,
        });
      };
      recorder.start();
      setRecording(true);
    } catch {
      // Fallback: user can type below
    }
  };

  const handleTextSubmit = (e) => {
    e.preventDefault();
    if (!secondAttempt.trim()) return;
    onSubmitPracticeText({
      session_id: session.id,
      target_sentence: activeItem.sentence,
      expression_level: activeItem.level,
      second_transcript: secondAttempt.trim(),
    });
  };

  return (
    <div className="space-y-5">
      <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="text-xs font-semibold uppercase tracking-wider text-purple-400">
              Guided Voice Practice
            </span>
            <h3 className="mt-1 text-lg font-semibold text-white">
              Listen, then record your smoother version
            </h3>
          </div>
          <div className="flex gap-2">
            {['simple', 'conversational', 'professional'].map((lvl) => (
              <button
                key={lvl}
                type="button"
                onClick={() => setSelectedLevel(lvl)}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold capitalize transition cursor-pointer ${
                  selectedLevel === lvl
                    ? 'bg-purple-600 text-white'
                    : 'border border-purple-500/25 bg-black/60 text-purple-100/75 hover:bg-[#1a102b]'
                }`}
              >
                {lvl}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-5 rounded-xl border border-purple-400/30 bg-black/65 p-5">
          <div className="flex items-start justify-between gap-4">
            <div>
              <p className="text-lg font-medium text-white">&ldquo;{activeItem.sentence}&rdquo;</p>
              <p className="mt-1.5 text-xs text-purple-200/65">{activeItem.tip}</p>
            </div>
            <button
              type="button"
              onClick={() => speakSentence(activeItem.sentence)}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-purple-500/30 bg-[#140b24] px-3 py-2 text-xs font-medium text-purple-200 hover:bg-[#1f1238] cursor-pointer"
            >
              <Volume2 className="h-4 w-4" />
              Listen
            </button>
          </div>
        </div>

        <div className="mt-5 flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={toggleRecord}
            disabled={loading}
            className={`inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm font-semibold transition cursor-pointer ${
              recording
                ? 'bg-white text-black animate-pulse'
                : 'bg-purple-600 text-white hover:bg-purple-500'
            }`}
          >
            {recording ? <Square className="h-4 w-4 fill-current text-purple-700" /> : <Mic className="h-4 w-4" />}
            {recording ? 'Stop & Compare' : 'Record Practice'}
          </button>
          <span className="text-xs text-purple-200/50">or type your version below</span>
        </div>

        <form onSubmit={handleTextSubmit} className="mt-3 flex gap-2">
          <input
            type="text"
            value={secondAttempt}
            onChange={(e) => setSecondAttempt(e.target.value)}
            placeholder="Write your second attempt here..."
            className="flex-1 rounded-xl border border-purple-500/30 bg-black/70 px-4 py-2.5 text-sm text-white placeholder-purple-200/35 focus:border-purple-400 focus:outline-none"
          />
          <button
            type="submit"
            disabled={loading || !secondAttempt.trim()}
            className="inline-flex items-center gap-2 rounded-xl border border-purple-500/40 bg-[#1a102b] px-4 py-2.5 text-sm font-semibold text-white hover:bg-purple-600 disabled:opacity-50 cursor-pointer"
          >
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
            Compare
          </button>
        </form>
      </div>

      {practiceResult && (
        <div className="rounded-2xl border border-purple-400/35 bg-gradient-to-br from-[#190e2e] to-black p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h4 className="flex items-center gap-2 font-semibold text-purple-200">
              <Sparkles className="h-5 w-5 text-purple-400" />
              Progress Comparison
            </h4>
            <span className="rounded-full bg-purple-600/25 px-3 py-1 text-xs font-semibold text-purple-200">
              Match &amp; Flow: {practiceResult.improvement_score}/100
            </span>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl border border-purple-500/20 bg-black/60 p-3.5 space-y-2">
              <div className="text-xs text-purple-200/60">First Attempt (Before)</div>
              <p className="text-sm text-purple-100/80">{practiceResult.first_transcript}</p>
              {firstAudioUrl && (
                <audio controls src={firstAudioUrl} className="h-9 w-full" />
              )}
            </div>
            <div className="rounded-xl border border-purple-400/40 bg-purple-950/40 p-3.5 space-y-2">
              <div className="text-xs text-purple-300">Second Attempt (After)</div>
              <p className="text-sm text-white">{practiceResult.second_transcript}</p>
              {secondAudioUrl && (
                <audio controls src={secondAudioUrl} className="h-9 w-full" />
              )}
            </div>
          </div>

          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-purple-300">
              What Improved
            </div>
            <ul className="mt-2 space-y-1.5">
              {practiceResult.improvements.map((imp, i) => (
                <li key={i} className="flex items-start gap-2 text-sm text-purple-100">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-purple-400" />
                  <span>{imp}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-xl border border-purple-500/20 bg-black/60 p-3.5 text-sm text-purple-100">
            <strong className="text-purple-300">Next Step: </strong>
            {practiceResult.next_challenge}
          </div>
        </div>
      )}
    </div>
  );
}
