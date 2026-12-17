const QUEUE_KEY = 'speakbloom_offline_queue';

export function getOfflineQueue() {
  try {
    return JSON.parse(localStorage.getItem(QUEUE_KEY) || '[]');
  } catch {
    return [];
  }
}

export function enqueueOfflineItem(item) {
  const queue = getOfflineQueue();
  const clientId =
    (typeof crypto !== 'undefined' && crypto.randomUUID && crypto.randomUUID()) ||
    `q-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
  queue.push({ ...item, client_id: clientId, queued_at: new Date().toISOString() });
  localStorage.setItem(QUEUE_KEY, JSON.stringify(queue));
  return queue;
}

export function removeOfflineItems(syncedIds) {
  if (!Array.isArray(syncedIds) || syncedIds.length === 0) return getOfflineQueue();
  const syncedSet = new Set(syncedIds);
  const remaining = getOfflineQueue().filter((item) => !syncedSet.has(item.client_id));
  if (remaining.length === 0) {
    localStorage.removeItem(QUEUE_KEY);
  } else {
    localStorage.setItem(QUEUE_KEY, JSON.stringify(remaining));
  }
  return remaining;
}

export function clearOfflineQueue() {
  localStorage.removeItem(QUEUE_KEY);
}

export function buildLocalOfflineSession({ learnerId, promptTopic, transcript }) {
  const cleaned = transcript
    .replace(/\b(uh+|um+|umm+|er+|ah+)\b[,.!?\s]*/gi, ' ')
    .replace(/\s{2,}/g, ' ')
    .trim();
  const polished = cleaned ? cleaned[0].toUpperCase() + cleaned.slice(1) : transcript;
  return {
    id: `offline-${Date.now()}`,
    learner_id: learnerId,
    prompt_topic: promptTopic,
    transcript,
    detected_languages: ['English'],
    intended_meaning: polished,
    hesitation_markers: [],
    incomplete_sentences: [],
    learner_level: 'auto',
    coaching_strategy: 'gentle',
    vocabulary_level: 'simple',
    corrections: [],
    alternatives: {
      simple: polished,
      conversational: polished,
      professional: polished,
    },
    improved_response: polished,
    encouragement:
      'Saved offline! Keep practicing—your session will sync automatically when you are back online.',
    hindi_bridge_note: '',
    practice_task: `Say this out loud once: "${polished}"`,
    repeat_after_me: [
      { level: 'simple', sentence: polished, tip: 'Saved locally in Offline Mode.' },
    ],
    fluency_score: 75,
    clarity_score: 78,
    confidence_signal: 'offline_local',
    detected_accent: '',
    suggested_variant: '',
    pronunciation_focus: [],
    difficulty_suggestion: 'maintain',
    difficulty_message: '',
    used_gemini: false,
    created_at: new Date().toISOString(),
  };
}
