import { useEffect, useRef, useState } from 'react';
import { Mic, Square, RotateCcw, Send, Volume2, Keyboard, Loader2, AlertCircle, RefreshCw } from 'lucide-react';

export default function SpeakingStudio({
  prompts,
  selectedPrompt,
  onSelectPrompt,
  onNextPrompt,
  onSubmitAudio,
  onSubmitText,
  loading,
  error,
}) {
  const [micState, setMicState] = useState('idle'); // idle | recording | recorded | denied
  const [seconds, setSeconds] = useState(0);
  const [audioBlob, setAudioBlob] = useState(null);
  const [audioUrl, setAudioUrl] = useState('');
  const [showTextFallback, setShowTextFallback] = useState(false);
  const [textInput, setTextInput] = useState('');
  const [liveCue, setLiveCue] = useState('');

  const recorderRef = useRef(null);
  const chunksRef = useRef([]);
  const timerRef = useRef(null);
  const streamRef = useRef(null);
  const audioCtxRef = useRef(null);
  const meterIntervalRef = useRef(null);
  const signalsRef = useRef({ pause_count: 0, avg_volume: 0.4, emotional_cue: 'steady' });

  useEffect(() => {
    return () => {
      clearInterval(timerRef.current);
      clearInterval(meterIntervalRef.current);
      audioCtxRef.current?.close().catch(() => {});
      streamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  const formatTime = (sec) => {
    const m = String(Math.floor(sec / 60)).padStart(2, '0');
    const s = String(sec % 60).padStart(2, '0');
    return `${m}:${s}`;
  };

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      chunksRef.current = [];
      const recorder = new MediaRecorder(stream);
      recorderRef.current = recorder;

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };

      recorder.onstop = () => {
        clearInterval(meterIntervalRef.current);
        audioCtxRef.current?.close().catch(() => {});
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || 'audio/webm' });
        const url = URL.createObjectURL(blob);
        setAudioBlob(blob);
        setAudioUrl(url);
        setMicState('recorded');
        setLiveCue('');
        stream.getTracks().forEach((t) => t.stop());
      };

      // Real-time Web Audio signal detection (volume + pauses)
      signalsRef.current = { pause_count: 0, avg_volume: 0.4, emotional_cue: 'steady' };
      try {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (AudioCtx) {
          const ctx = new AudioCtx();
          audioCtxRef.current = ctx;
          const src = ctx.createMediaStreamSource(stream);
          const analyser = ctx.createAnalyser();
          analyser.fftSize = 256;
          src.connect(analyser);
          const buf = new Uint8Array(analyser.frequencyBinCount);
          let silentTicks = 0;
          let samples = 0;
          let volSum = 0;
          meterIntervalRef.current = setInterval(() => {
            analyser.getByteTimeDomainData(buf);
            let sum = 0;
            for (let i = 0; i < buf.length; i += 1) {
              const v = (buf[i] - 128) / 128;
              sum += v * v;
            }
            const rms = Math.sqrt(sum / buf.length);
            samples += 1;
            volSum += rms;
            const avg = volSum / samples;
            signalsRef.current.avg_volume = Number(avg.toFixed(3));
            if (rms < 0.015) {
              silentTicks += 1;
              if (silentTicks === 6) {
                signalsRef.current.pause_count += 1;
                signalsRef.current.emotional_cue =
                  signalsRef.current.pause_count >= 3 ? 'nervous' : 'steady';
                setLiveCue('Take your time—pauses are natural while thinking.');
              }
            } else {
              silentTicks = 0;
              if (rms < 0.03) {
                setLiveCue('Speak a little closer to your mic if you can.');
              } else {
                setLiveCue('Steady pacing—keep going!');
              }
            }
          }, 400);
        }
      } catch {
        // Optional Web Audio telemetry
      }

      recorder.start();
      setSeconds(0);
      setMicState('recording');
      timerRef.current = setInterval(() => setSeconds((s) => s + 1), 1000);
    } catch {
      setMicState('denied');
      setShowTextFallback(true);
    }
  };

  const stopRecording = () => {
    clearInterval(timerRef.current);
    if (recorderRef.current && recorderRef.current.state !== 'inactive') {
      recorderRef.current.stop();
    }
  };

  const resetRecording = () => {
    clearInterval(timerRef.current);
    clearInterval(meterIntervalRef.current);
    if (audioUrl) URL.revokeObjectURL(audioUrl);
    setAudioBlob(null);
    setAudioUrl('');
    setSeconds(0);
    setLiveCue('');
    setMicState('idle');
    if (onNextPrompt) onNextPrompt();
  };

  const handleAudioSubmit = () => {
    if (!audioBlob) return;
    onSubmitAudio(audioBlob, audioUrl, seconds, signalsRef.current);
  };

  const handleTextSubmit = (e) => {
    e.preventDefault();
    if (!textInput.trim()) return;
    onSubmitText(textInput.trim());
  };

  return (
    <div className="space-y-6">
      {/* Topic Card */}
      <div className="rounded-2xl border border-purple-500/25 bg-[#110a1d] p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="text-xs font-semibold uppercase tracking-wider text-purple-400">
              Today&rsquo;s Prompt
            </span>
            <h3 className="mt-1.5 text-xl font-semibold text-white">
              {selectedPrompt?.prompt}
            </h3>
          </div>
          <div className="flex items-center gap-2">
            <select
              value={selectedPrompt?.id || ''}
              onChange={(e) => {
                const found = prompts.find((p) => p.id === e.target.value);
                if (found) onSelectPrompt(found);
              }}
              className="rounded-xl border border-purple-500/30 bg-black/70 px-3.5 py-2 text-sm text-purple-100 focus:border-purple-400 focus:outline-none"
            >
              {prompts.map((p) => (
                <option key={p.id} value={p.id} className="bg-[#110a1d]">
                  {p.title}
                </option>
              ))}
            </select>
            {onNextPrompt && (
              <button
                type="button"
                onClick={onNextPrompt}
                title="Get a new topic"
                className="inline-flex items-center gap-1.5 rounded-xl border border-purple-500/30 bg-[#180d2b] px-3 py-2 text-xs font-medium text-purple-200 hover:bg-purple-600/30 cursor-pointer"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                New Topic
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Voice Recorder */}
      <div className="rounded-2xl border border-purple-500/25 bg-gradient-to-b from-[#160d26] to-black p-8 text-center shadow-xl shadow-purple-950/30">
        {micState === 'denied' && (
          <div className="mb-5 flex items-center justify-center gap-2 rounded-xl border border-purple-400/30 bg-purple-950/60 px-4 py-3 text-sm text-purple-100">
            <AlertCircle className="h-4 w-4 shrink-0 text-purple-300" />
            Microphone access was blocked. Allow microphone permission in your browser or type your
            response below.
          </div>
        )}

        <div className="text-4xl font-mono font-bold tracking-wider text-white">
          {formatTime(seconds)}
        </div>
        <p className="mt-2 text-sm text-purple-100/65">
          {micState === 'recording'
            ? liveCue || 'Listening... speak naturally in English or mix in Hindi whenever you need.'
            : micState === 'recorded'
            ? 'Recording captured. Listen back, re-record, or get your personalized feedback.'
            : 'Take a breath and speak for a few seconds—there is no rush.'}
        </p>

        <div className="mt-7 flex flex-wrap items-center justify-center gap-3">
          {micState !== 'recording' && micState !== 'recorded' && (
            <button
              type="button"
              onClick={startRecording}
              disabled={loading}
              className="inline-flex items-center gap-2.5 rounded-full bg-purple-600 px-7 py-3.5 font-semibold text-white shadow-lg shadow-purple-600/30 transition hover:bg-purple-500 cursor-pointer"
            >
              <Mic className="h-5 w-5" />
              Start Speaking
            </button>
          )}

          {micState === 'recording' && (
            <button
              type="button"
              onClick={stopRecording}
              className="inline-flex items-center gap-2.5 rounded-full bg-white px-7 py-3.5 font-semibold text-black shadow-lg shadow-purple-500/30 animate-pulse cursor-pointer"
            >
              <Square className="h-4 w-4 fill-current text-purple-700" />
              Finish Recording
            </button>
          )}

          {micState === 'recorded' && (
            <>
              <button
                type="button"
                onClick={resetRecording}
                disabled={loading}
                className="inline-flex items-center gap-2 rounded-xl border border-purple-500/30 bg-[#140b24] px-4 py-2.5 text-sm font-medium text-purple-100 hover:bg-[#1e1136] cursor-pointer"
              >
                <RotateCcw className="h-4 w-4" />
                Record Again
              </button>
              <button
                type="button"
                onClick={handleAudioSubmit}
                disabled={loading}
                className="inline-flex items-center gap-2 rounded-xl bg-purple-600 px-6 py-2.5 text-sm font-semibold text-white shadow-lg shadow-purple-600/25 hover:bg-purple-500 disabled:opacity-50 cursor-pointer"
              >
                {loading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Send className="h-4 w-4" />
                )}
                Get Feedback
              </button>
            </>
          )}
        </div>

        {audioUrl && (
          <div className="mt-6 flex items-center justify-center gap-3">
            <Volume2 className="h-4 w-4 text-purple-300" />
            <audio controls src={audioUrl} className="h-10 max-w-sm" />
          </div>
        )}

        <div className="mt-6 border-t border-purple-500/15 pt-4">
          <button
            type="button"
            onClick={() => setShowTextFallback((v) => !v)}
            className="inline-flex items-center gap-1.5 text-xs text-purple-200/60 hover:text-purple-200 cursor-pointer"
          >
            <Keyboard className="h-3.5 w-3.5" />
            {showTextFallback ? 'Hide text input' : 'Cannot use a microphone right now? Type instead'}
          </button>

          {showTextFallback && (
            <form onSubmit={handleTextSubmit} className="mt-4 space-y-3 text-left">
              <textarea
                rows={3}
                value={textInput}
                onChange={(e) => setTextInput(e.target.value)}
                placeholder="Write your spoken response in your own words..."
                className="w-full rounded-xl border border-purple-500/30 bg-black/70 p-3.5 text-sm text-white placeholder-purple-200/35 focus:border-purple-400 focus:outline-none"
              />
              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={loading || !textInput.trim()}
                  className="inline-flex items-center gap-2 rounded-xl bg-purple-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-purple-500 disabled:opacity-50 cursor-pointer"
                >
                  {loading ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Send className="h-4 w-4" />
                  )}
                  Get Feedback
                </button>
              </div>
            </form>
          )}
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded-xl border border-rose-500/40 bg-rose-950/40 p-4 text-sm text-rose-200">
          <AlertCircle className="h-5 w-5 shrink-0 text-rose-300" />
          <div>{error}</div>
        </div>
      )}
    </div>
  );
}
