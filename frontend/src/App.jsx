import { useEffect, useState } from 'react';
import { Flower2, Mic, Sparkles, TrendingUp, UserCheck, Sliders, WifiOff, RefreshCw } from 'lucide-react';
import { api, setAuthToken } from './api';
import {
  buildLocalOfflineSession,
  enqueueOfflineItem,
  getOfflineQueue,
  removeOfflineItems,
} from './offlineQueue';
import LandingPage from './components/LandingPage';
import OnboardingScreen from './components/OnboardingScreen';
import SpeakingStudio from './components/SpeakingStudio';
import FeedbackDashboard from './components/FeedbackDashboard';
import PracticeLab from './components/PracticeLab';
import BloomProgress from './components/BloomProgress';
import SettingsPanel from './components/SettingsPanel';

const LEARNER_STORAGE_KEY = 'speakbloom_learner_id';

export default function App() {
  const [view, setView] = useState('landing'); // landing | onboarding | studio
  const [tab, setTab] = useState('speak'); // speak | practice | progress | settings
  const [prompts, setPrompts] = useState([]);
  const [settingsOptions, setSettingsOptions] = useState(null);
  const [selectedPrompt, setSelectedPrompt] = useState(null);
  const [learner, setLearner] = useState(null);
  const [currentSession, setCurrentSession] = useState(null);
  const [firstAudioUrl, setFirstAudioUrl] = useState('');
  const [secondAudioUrl, setSecondAudioUrl] = useState('');
  const [practiceResult, setPracticeResult] = useState(null);
  const [progress, setProgress] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [isOnline, setIsOnline] = useState(typeof navigator !== 'undefined' ? navigator.onLine : true);
  const [queuedCount, setQueuedCount] = useState(() => getOfflineQueue().length);

  const refreshPrompts = async (learnerId, excludePrompts = []) => {
    try {
      const list = await api.prompts(learnerId, excludePrompts);
      setPrompts(list);
      if (list.length > 0) {
        setSelectedPrompt((prev) => {
          const next = list.find((p) => p.id !== prev?.id) || list[0];
          return excludePrompts.length > 0 ? next : (list.find((p) => p.id === prev?.id) || list[0]);
        });
      }
    } catch {
      // Non-blocking
    }
  };

  const handleNextPrompt = async () => {
    if (prompts.length <= 1) {
      await refreshPrompts(learner?.id, selectedPrompt ? [selectedPrompt.prompt] : []);
      return;
    }
    const idx = prompts.findIndex((p) => p.id === selectedPrompt?.id);
    const nextIdx = idx >= 0 ? (idx + 1) % prompts.length : 0;
    if (nextIdx === 0 && learner?.id) {
      // Wrapped around: fetch fresh dynamic prompts excluding recent ones
      await refreshPrompts(
        learner.id,
        prompts.slice(0, 4).map((p) => p.prompt)
      );
    } else {
      setSelectedPrompt(prompts[nextIdx]);
    }
  };

  const refreshProgress = async (learnerId) => {
    try {
      const data = await api.getProgress(learnerId);
      setProgress(data);
    } catch {
      // Non-blocking
    }
  };

  const handleSyncOffline = async (learnerIdOverride) => {
    const lid = learnerIdOverride || learner?.id;
    const queue = getOfflineQueue();
    if (!lid || queue.length === 0) return;
    try {
      const res = await api.syncOffline(lid, queue);
      const remaining = removeOfflineItems(res?.synced_ids || []);
      setQueuedCount(remaining.length);
      await Promise.all([refreshProgress(lid), refreshPrompts(lid)]);
    } catch {
      // Keep queued for next retry
    }
  };

  useEffect(() => {
    const onOnline = () => {
      setIsOnline(true);
      handleSyncOffline();
    };
    const onOffline = () => setIsOnline(false);
    window.addEventListener('online', onOnline);
    window.addEventListener('offline', onOffline);
    return () => {
      window.removeEventListener('online', onOnline);
      window.removeEventListener('offline', onOffline);
    };
  }, [learner?.id]);

  useEffect(() => {
    api.settingsOptions().then(setSettingsOptions).catch(() => {});
    const savedId = localStorage.getItem(LEARNER_STORAGE_KEY);
    if (savedId) {
      api
        .getLearner(savedId)
        .then(async (existing) => {
          setLearner(existing);
          setView('studio');
          await Promise.all([refreshProgress(existing.id), refreshPrompts(existing.id)]);
        })
        .catch(() => {
          localStorage.removeItem(LEARNER_STORAGE_KEY);
          setAuthToken(null);
          refreshPrompts();
        });
    } else {
      refreshPrompts();
    }
  }, []);

  const handleOnboarding = async (payload) => {
    setLoading(true);
    setError('');
    try {
      const created = await api.createLearner(payload);
      localStorage.setItem(LEARNER_STORAGE_KEY, created.id);
      if (created.access_token) {
        setAuthToken(created.access_token);
      }
      setLearner(created);
      setCurrentSession(null);
      setPracticeResult(null);
      setFirstAudioUrl('');
      setSecondAudioUrl('');
      setView('studio');
      setTab('speak');
      await Promise.all([refreshProgress(created.id), refreshPrompts(created.id)]);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleAudioSubmit = async (
    audioBlob,
    recordedUrl = '',
    durationSeconds = 0,
    realtimeSignals = {}
  ) => {
    if (!learner) return;
    setLoading(true);
    setError('');
    try {
      const session = await api.analyzeAudio({
        learnerId: learner.id,
        promptTopic: selectedPrompt?.prompt || 'General speaking practice',
        audioBlob,
        durationSeconds,
        realtimeSignals,
      });
      setCurrentSession(session);
      setFirstAudioUrl(recordedUrl);
      setSecondAudioUrl('');
      setPracticeResult(null);
      await Promise.all([refreshProgress(learner.id), refreshPrompts(learner.id)]);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleTextSubmit = async (transcript) => {
    if (!learner) return;
    const topic = selectedPrompt?.prompt || 'General speaking practice';
    if (!isOnline) {
      const q = enqueueOfflineItem({
        type: 'analyze_text',
        prompt_topic: topic,
        transcript,
      });
      setQueuedCount(q.length);
      setCurrentSession(
        buildLocalOfflineSession({
          learnerId: learner.id,
          promptTopic: topic,
          transcript,
        })
      );
      return;
    }
    setLoading(true);
    setError('');
    try {
      const session = await api.analyzeText({
        learner_id: learner.id,
        prompt_topic: topic,
        transcript,
      });
      setCurrentSession(session);
      setFirstAudioUrl('');
      setSecondAudioUrl('');
      setPracticeResult(null);
      await Promise.all([refreshProgress(learner.id), refreshPrompts(learner.id)]);
    } catch (err) {
      if (!err.status) {
        const q = enqueueOfflineItem({
          type: 'analyze_text',
          prompt_topic: topic,
          transcript,
        });
        setQueuedCount(q.length);
        setCurrentSession(
          buildLocalOfflineSession({
            learnerId: learner.id,
            promptTopic: topic,
            transcript,
          })
        );
      } else {
        setError(err.message);
      }
    } finally {
      setLoading(false);
    }
  };

  const handlePracticeText = async (payload) => {
    if (!learner) return;
    setLoading(true);
    setError('');
    try {
      const res = await api.submitPracticeText({
        ...payload,
        learner_id: learner.id,
      });
      setSecondAudioUrl('');
      setPracticeResult(res);
      await refreshProgress(learner.id);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handlePracticeAudio = async (payload) => {
    if (!learner) return;
    setLoading(true);
    setError('');
    try {
      const res = await api.submitPracticeAudio({
        ...payload,
        learnerId: learner.id,
      });
      setSecondAudioUrl(payload.audioUrl || '');
      setPracticeResult(res);
      await refreshProgress(learner.id);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleSaveSettings = async (updates) => {
    if (!learner) return;
    setLoading(true);
    setError('');
    try {
      const updated = await api.updateLearnerSettings(learner.id, updates);
      setLearner(updated);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#06040a] text-white">
      <header className="border-b border-purple-500/20 bg-black/80 backdrop-blur">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3.5">
          <button
            type="button"
            onClick={() => setView('landing')}
            className="flex items-center gap-2.5 text-lg font-bold text-white cursor-pointer"
          >
            <Flower2 className="h-6 w-6 text-purple-400" />
            <span>SpeakBloom</span>
          </button>

          <div className="flex items-center gap-3 text-xs">
            {learner && (
              <button
                type="button"
                onClick={() => {
                  setView('studio');
                  setTab('settings');
                }}
                title="Edit your profile & settings"
                className="inline-flex items-center gap-1.5 rounded-lg border border-purple-500/30 bg-[#140b24] px-3 py-1.5 text-purple-100 hover:border-purple-400/60 cursor-pointer"
              >
                <UserCheck className="h-3.5 w-3.5 text-purple-400" />
                {learner.name}
              </button>
            )}
          </div>
        </div>
      </header>

      {view === 'landing' && (
        <LandingPage onGetStarted={() => setView('onboarding')} />
      )}

      {view === 'onboarding' && (
        <OnboardingScreen onComplete={handleOnboarding} loading={loading} />
      )}

      {view === 'studio' && (
        <main className="mx-auto max-w-5xl px-4 py-8 space-y-6">
          {(!isOnline || queuedCount > 0) && (
            <div className="rounded-xl border border-purple-500/35 bg-purple-950/50 px-4 py-3 flex flex-wrap items-center justify-between gap-3 text-xs text-purple-100">
              <div className="flex items-center gap-2">
                <WifiOff className="h-4 w-4 text-purple-300" />
                <span>
                  {!isOnline
                    ? 'Offline Mode — responses are saved locally and will sync automatically when online.'
                    : `${queuedCount} offline session(s) ready to sync.`}
                </span>
              </div>
              {isOnline && queuedCount > 0 && (
                <button
                  type="button"
                  onClick={() => handleSyncOffline()}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-purple-600 px-3 py-1.5 font-semibold text-white hover:bg-purple-500 cursor-pointer"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  Sync Now
                </button>
              )}
            </div>
          )}
          <div className="flex flex-wrap gap-2 border-b border-purple-500/20 pb-3">
            {[
              { id: 'speak', label: 'Speak & Feedback', icon: Mic },
              { id: 'practice', label: 'Practice Lab', icon: Sparkles },
              { id: 'progress', label: 'My Bloom', icon: TrendingUp },
              { id: 'settings', label: 'Settings', icon: Sliders },
            ].map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-medium transition cursor-pointer ${
                  tab === t.id
                    ? 'bg-purple-600 text-white shadow-md shadow-purple-600/30'
                    : 'bg-[#110a1d] text-purple-100/75 hover:bg-[#1a102b] hover:text-white'
                }`}
              >
                <t.icon className="h-4 w-4" />
                {t.label}
              </button>
            ))}
          </div>

          {tab === 'speak' && (
            <div className="space-y-6">
              <SpeakingStudio
                prompts={prompts}
                selectedPrompt={selectedPrompt}
                onSelectPrompt={setSelectedPrompt}
                onNextPrompt={handleNextPrompt}
                onSubmitAudio={handleAudioSubmit}
                onSubmitText={handleTextSubmit}
                loading={loading}
                error={error}
              />
              <FeedbackDashboard
                session={currentSession}
                englishVariant={learner?.english_variant || 'en-US'}
                preferredLanguage={learner?.preferred_language || 'bilingual'}
                feedbackStyle={learner?.feedback_style || 'gentle_encouragement'}
                difficultyLevel={learner?.difficulty_level || 'beginner'}
                onApplyDifficulty={async (nextLevel) => {
                  await handleSaveSettings({ difficulty_level: nextLevel });
                }}
              />
            </div>
          )}

          {tab === 'practice' && (
            <PracticeLab
              session={currentSession}
              englishVariant={learner?.english_variant || 'en-US'}
              firstAudioUrl={firstAudioUrl}
              secondAudioUrl={secondAudioUrl}
              onSubmitPracticeText={handlePracticeText}
              onSubmitPracticeAudio={handlePracticeAudio}
              practiceResult={practiceResult}
              loading={loading}
            />
          )}

          {tab === 'progress' && (
            <BloomProgress
              progress={progress}
              englishVariant={learner?.english_variant || 'en-US'}
              onDeleteMemory={async (memoryId) => {
                if (!learner) return;
                await api.deleteMemory(learner.id, memoryId);
                await refreshProgress(learner.id);
              }}
            />
          )}

          {tab === 'settings' && (
            <SettingsPanel
              learner={learner}
              options={settingsOptions}
              onSave={handleSaveSettings}
              onExportData={async () => {
                if (!learner) return;
                try {
                  const data = await api.exportData(learner.id);
                  const blob = new Blob([JSON.stringify(data, null, 2)], {
                    type: 'application/json',
                  });
                  const url = URL.createObjectURL(blob);
                  const a = document.createElement('a');
                  a.href = url;
                  a.download = `speakbloom-${learner.name.toLowerCase()}.json`;
                  a.click();
                  URL.revokeObjectURL(url);
                } catch (err) {
                  setError(err.message);
                }
              }}
              onDeleteAllData={async () => {
                if (!learner) return;
                try {
                  await api.deleteAllData(learner.id);
                  localStorage.removeItem(LEARNER_STORAGE_KEY);
                  setAuthToken(null);
                  setLearner(null);
                  setCurrentSession(null);
                  setProgress(null);
                  setView('landing');
                } catch (err) {
                  setError(err.message);
                }
              }}
              loading={loading}
            />
          )}
        </main>
      )}
    </div>
  );
}
