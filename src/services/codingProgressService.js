/**
 * codingProgressService.js
 *
 * Local Storage First service for tracking student practice progress,
 * with sync hooks to Firebase Firestore for cross-device persistence.
 *
 * Schema: codingProgress/{uid}
 * {
 *   completedQuestions: string[],    // Array of completed / solved question IDs
 *   attemptedQuestions: string[],    // Array of attempted question IDs
 *   solvedProblems: string[],        // Backward compatibility mirror of completedQuestions
 *   solvedCount: number,             // Total completed count
 *   attemptedCount: number,          // Total attempted count
 *   cacheId: number,                 // Monotonically incrementing cache sequence ID
 *   problemDetails: {
 *     [questionId]: {
 *       status: 'SOLVED' | 'ATTEMPTED' | 'IN_PROGRESS',
 *       language: string,
 *       attempts: number,
 *       bestScore: number,
 *       lastSolvedAt?: string,
 *       lastAttemptedAt?: string,
 *       totalTimeMs?: number
 *     }
 *   },
 *   activity: { [dateStr]: { hours: number, problemsSolved: number } },
 *   activityByDate: { [dateStr]: { questionsAttempted: number, timeSpentMs: number } },
 *   sheetSolvedDicts: { [sheetId]: { [problemId]: boolean } },
 *   updatedAt: string
 * }
 */

import { db } from '../lib/firebase-config';
import { doc, getDoc, setDoc, updateDoc, serverTimestamp, collection, getDocs, query, where } from 'firebase/firestore';
import desktopBridge from '../utils/desktopBridge';
import { getQuestionBankReward, awardUserXPAndCredits } from '../utils/gamificationService';

const COLLECTION = 'codingProgress';

/**
 * Strips undefined values recursively so Firestore setDoc never throws:
 * "Unsupported field value: undefined"
 */
const sanitizeForFirestore = (obj) => {
  if (!obj || typeof obj !== 'object') return obj;
  return JSON.parse(JSON.stringify(obj));
};

/**
 * Central Question Bank challenge count (9,000+ curriculum & algorithmic questions)
 */
export const TOTAL_QUESTION_BANK_COUNT = 9328;

/**
 * QuestionBank Identification Helper:
 * Validates whether a given question ID belongs to the QuestionBank (q{id}.json).
 * QuestionBank IDs follow patterns like 'Q0.1', 'Q1001', 'q4286', or purely numeric IDs.
 * Non-QuestionBank course items/articles (e.g. 'GSCP01', 'CDEV001', 'AJOOP1', '0-1-knapsack-dp-19', 'concept') return false.
 */
export const isQuestionBankProblem = (questionId) => {
  if (!questionId && questionId !== 0) return false;
  const clean = String(questionId).trim().replace(/\.json$/i, '');
  return /^q\d+(\.\d+)?$/i.test(clean) || /^\d+$/.test(clean);
};

/**
 * Dynamic Consecutive Active Day Streak Engine.
 * Evaluates activity history and problem details to calculate the active streak leading to today.
 * Preserves existing streak if today has not ended and yesterday was active.
 * STREAK RULE: Only QuestionBank problems (q{id}.json) count towards streaks.
 */
export const computeLiveStreak = (activityMap = {}, problemDetails = {}, previousStreak = 0, lastStreakDate = '') => {
  const activeDates = new Set();
  if (problemDetails && typeof problemDetails === 'object') {
    Object.entries(problemDetails).forEach(([qId, detail]) => {
      if (detail && (detail.status === 'SOLVED' || detail.bestScore > 0) && detail.lastSolvedAt) {
        if (!isQuestionBankProblem(detail.questionId || qId)) return;
        const dStr = String(detail.lastSolvedAt).split('T')[0];
        if (dStr) activeDates.add(dStr);
      }
    });
  }
  if (activeDates.size === 0 && activityMap && typeof activityMap === 'object') {
    Object.entries(activityMap).forEach(([dateStr, act]) => {
      const solved = typeof act === 'number' ? act : (act?.problemsSolved || 0);
      if (solved > 0) activeDates.add(dateStr);
    });
  }

  const today = new Date();
  const todayStr = today.toISOString().split('T')[0];
  const yesterday = new Date(today);
  yesterday.setDate(yesterday.getDate() - 1);
  const yesterdayStr = yesterday.toISOString().split('T')[0];
  const cleanLastStreakDate = typeof lastStreakDate === 'string' ? lastStreakDate.split('T')[0] : '';

  let checkDate = new Date(today);
  let streak = 0;

  if (activeDates.has(todayStr)) {
    streak = 1;
    checkDate.setDate(checkDate.getDate() - 1);
    while (true) {
      const dStr = checkDate.toISOString().split('T')[0];
      if (activeDates.has(dStr)) {
        streak++;
        checkDate.setDate(checkDate.getDate() - 1);
      } else {
        break;
      }
    }
    // STREAK RULE: Only increment once per calendar day.
    // If today is already credited (cleanLastStreakDate === todayStr), solving another question today never increments streak.
    if (cleanLastStreakDate === todayStr) {
      streak = Math.max(streak, previousStreak);
    } else if (cleanLastStreakDate === yesterdayStr && previousStreak > 0) {
      // First active problem solved today after an active yesterday: advance streak by 1
      streak = Math.max(streak, previousStreak + 1);
    } else {
      streak = Math.max(1, streak);
    }
  } else if (activeDates.has(yesterdayStr) || (previousStreak > 0 && (cleanLastStreakDate === yesterdayStr || cleanLastStreakDate === todayStr))) {
    streak = 1;
    checkDate = new Date(yesterday);
    checkDate.setDate(checkDate.getDate() - 1);
    while (true) {
      const dStr = checkDate.toISOString().split('T')[0];
      if (activeDates.has(dStr)) {
        streak++;
        checkDate.setDate(checkDate.getDate() - 1);
      } else {
        break;
      }
    }
    if (previousStreak > 0 && (cleanLastStreakDate === yesterdayStr || cleanLastStreakDate === todayStr)) {
      streak = Math.max(streak, previousStreak);
    }
  } else {
    streak = 0;
  }

  return streak;
};

// Helper: Resolve effective UID
const resolveEffectiveUid = (uid) => {
  if (uid && typeof uid === 'string' && uid.trim() !== '') return uid.trim();
  try {
    const authData = JSON.parse(localStorage.getItem('auth_data') ?? '{}');
    if (authData.uid) return authData.uid;
  } catch (_) {}
  return '';
};

// Helper: Standardize local progress structure
const normalizeProgressStructure = (rawObj) => {
  const parsed = rawObj && typeof rawObj === 'object' ? rawObj : {};
  
  // Normalize completed/solved list - ONLY QuestionBank problems
  const solved = Array.isArray(parsed.completedQuestions) 
    ? parsed.completedQuestions 
    : (Array.isArray(parsed.solvedProblems) ? parsed.solvedProblems : []);
  const allSolved = [...new Set(solved.map(String))].filter(Boolean);
  const qbSolved = allSolved.filter(isQuestionBankProblem);

  // Preserve non-QB completed items for course tracking
  const nonQbSolved = allSolved.filter(id => !isQuestionBankProblem(id));
  const rawCourseItems = Array.isArray(parsed.courseCompletedItems) ? parsed.courseCompletedItems.map(String) : [];
  const courseCompletedItems = [...new Set([...rawCourseItems, ...nonQbSolved])].filter(Boolean);

  // Normalize attempted list - ONLY QuestionBank problems
  const attempted = Array.isArray(parsed.attemptedQuestions) 
    ? parsed.attemptedQuestions 
    : [];
  // Exclude solved from attempted
  const qbAttempted = [...new Set(attempted.map(String))].filter(id => id && isQuestionBankProblem(id) && !qbSolved.includes(id));

  const rawDetails = parsed.problemDetails || {};
  const details = {};
  if (rawDetails && typeof rawDetails === 'object') {
    for (const [k, v] of Object.entries(rawDetails)) {
      if (v && typeof v === 'object') {
        const cleanV = { ...v };
        if (cleanV.lastSolvedAt === undefined || cleanV.lastSolvedAt === 'undefined' || cleanV.lastSolvedAt === null) {
          delete cleanV.lastSolvedAt;
        }
        details[k] = cleanV;
      }
    }
  }
  const cacheId = Number(parsed.cacheId) || 1;
  const streak = Number(parsed.streak) || 0;
  const lastStreakDate = parsed.lastStreakDate || '';

  return {
    completedQuestions: qbSolved,
    solvedProblems: qbSolved, // backward compatibility
    attemptedQuestions: qbAttempted,
    courseCompletedItems,
    solvedCount: qbSolved.length,
    attemptedCount: qbAttempted.length,
    cacheId,
    streak,
    lastStreakDate,
    problemDetails: details,
    activity: parsed.activity || {},
    activityByDate: parsed.activityByDate || {},
    sheetSolvedDicts: parsed.sheetSolvedDicts || {},
    updatedAt: parsed.updatedAt || new Date().toISOString()
  };
};

// Helper: Get local progress structure
const getLocalProgress = (uid) => {
  const effectiveUid = resolveEffectiveUid(uid);
  if (!effectiveUid) return normalizeProgressStructure({});
  try {
    let raw = localStorage.getItem(`practice_progress_${effectiveUid}`);
    if (!raw && uid && uid !== effectiveUid) {
      raw = localStorage.getItem(`practice_progress_${uid}`);
    }
    if (!raw) return normalizeProgressStructure({});
    const parsed = JSON.parse(raw);
    return normalizeProgressStructure(parsed);
  } catch (_) {
    return normalizeProgressStructure({});
  }
};

// Helper: Save local progress structure with incrementing cacheId
const saveLocalProgress = (uid, progress) => {
  const effectiveUid = resolveEffectiveUid(uid);
  if (!effectiveUid) return;

  // Bump cacheId and update summary counts - strictly QuestionBank
  const qbSolved = (progress.completedQuestions || []).filter(isQuestionBankProblem);
  const qbAttempted = (progress.attemptedQuestions || []).filter(id => isQuestionBankProblem(id) && !qbSolved.includes(id));

  progress.completedQuestions = qbSolved;
  progress.solvedProblems = qbSolved;
  progress.attemptedQuestions = qbAttempted;
  progress.cacheId = (Number(progress.cacheId) || 0) + 1;
  progress.solvedCount = qbSolved.length;
  progress.attemptedCount = qbAttempted.length;
  progress.updatedAt = new Date().toISOString();

  const serialized = JSON.stringify(progress);
  localStorage.setItem(`practice_progress_${effectiveUid}`, serialized);
  if (uid && uid !== effectiveUid) {
    localStorage.setItem(`practice_progress_${uid}`, serialized);
  }

  // Persist to local disk under user_profile/{uid}/daily_activity.json
  try {
    desktopBridge.saveUserProfileCache(effectiveUid, 'daily_activity', progress);
  } catch (_) {}

  // Broadcast change event to dashboard & other tabs in the window
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('coding_progress_updated', {
      detail: { uid: effectiveUid, progress }
    }));
  }
};


/**
 * Ensures that the local progress for uid is hydrated from Firestore/Disk if local cache is empty.
 * Guarantees that background writes (e.g. logPortalActivityTime) never overwrite non-empty Firestore data with empty defaults.
 */
export const ensureHydratedProgress = async (uid) => {
  const effectiveUid = resolveEffectiveUid(uid);
  if (!effectiveUid) return normalizeProgressStructure({});

  const raw = localStorage.getItem(`practice_progress_${effectiveUid}`);
  if (raw) {
    try {
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === 'object') {
        if ((parsed.completedQuestions && parsed.completedQuestions.length > 0) || (parsed.activity && Object.keys(parsed.activity).length > 0)) {
          return normalizeProgressStructure(parsed);
        }
      }
    } catch (_) {}
  }

  return await loadPersistedUserActivity(effectiveUid);
};

// ── Read Operations ────────────────────────────────────────────────────────────

/**
 * Get completed / solved question IDs from Local Storage & synced Cloud.
 */
export const getCompletedQuestionIds = async (uid) => {
  const prog = await loadPersistedUserActivity(uid);
  return prog.completedQuestions || prog.solvedProblems || [];
};

/**
 * Backward-compatible alias for getCompletedQuestionIds.
 */
export const getSolvedQuestionIds = async (uid) => {
  const prog = await loadPersistedUserActivity(uid);
  return prog.completedQuestions || prog.solvedProblems || [];
};

/**
 * Get attempted question IDs from Local Storage & synced Cloud.
 */
export const getAttemptedQuestionIds = async (uid) => {
  const prog = await loadPersistedUserActivity(uid);
  return prog.attemptedQuestions || [];
};

/**
 * Get full progress from Local Storage or disk user_profile cache.
 */
export const getFullProgress = async (uid) => {
  return await loadPersistedUserActivity(uid);
};

/**
 * Load persisted user daily activity & coding progress from:
 * 1. Local memory / localStorage
 * 2. Disk user_profile/{uid}/daily_activity.json
 * 3. Remote Firebase Firestore (if online and cache miss)
 */
export const loadPersistedUserActivity = async (uid) => {
  const effectiveUid = resolveEffectiveUid(uid);
  if (!effectiveUid) return normalizeProgressStructure({});

  // 1. Check in-memory / localStorage first
  const local = getLocalProgress(effectiveUid);
  const hasLocalData = (local.completedQuestions && local.completedQuestions.length > 0) || (local.activity && Object.keys(local.activity).length > 0);

  // 2. Session sync guard
  const sessionKey = `progress_synced_${effectiveUid}`;
  const alreadySyncedThisSession = typeof sessionStorage !== 'undefined' && sessionStorage.getItem(sessionKey) === 'true';

  // Always sync if online and either not synced this session OR local cache is currently empty
  if ((!alreadySyncedThisSession || !hasLocalData) && navigator.onLine) {
    try {
      const res = await syncProgressWithFirebase(effectiveUid);
      if (typeof sessionStorage !== 'undefined') sessionStorage.setItem(sessionKey, 'true');
      if (res?.success && res?.progress) {
        console.log('[CodingProgressService] Synced from Firestore. Solved:', res.progress.solvedCount);
        return res.progress;
      }
    } catch (syncErr) {
      console.warn('[CodingProgressService] Firestore sync error, checking disk/local:', syncErr.message);
    }
  }

  // 3. Return localStorage data if it has entries
  if (hasLocalData) {
    return local;
  }

  // 4. Check local disk cache in user_profile/{uid}/daily_activity.json (SEB desktop app)
  try {
    const diskCache = await desktopBridge.loadUserProfileCache(effectiveUid, 'daily_activity');
    if (diskCache && typeof diskCache === 'object') {
      const normalized = normalizeProgressStructure(diskCache);
      saveLocalProgress(effectiveUid, normalized);
      return normalized;
    }
  } catch (_) {}

  return local;
};

/**
 * Get quick summary stats (solvedCount, attemptedCount, cacheId).
 */
export const getProgressSummary = async (uid) => {
  const local = getLocalProgress(uid);
  return {
    solvedCount: local.solvedCount,
    totalQuestions: TOTAL_QUESTION_BANK_COUNT,
    attemptedCount: local.attemptedCount,
    completedQuestions: local.completedQuestions,
    attemptedQuestions: local.attemptedQuestions,
    streak: local.streak || 0,
    lastStreakDate: local.lastStreakDate || '',
    cacheId: local.cacheId,
    updatedAt: local.updatedAt
  };
};

/**
 * Get the current incrementing cacheId.
 */
export const getCacheId = (uid) => {
  const local = getLocalProgress(uid);
  return local.cacheId;
};

/**
 * Get question-specific progress from Local Storage.
 */
export const getQuestionProgress = async (uid, questionId) => {
  const prog = await loadPersistedUserActivity(uid);
  return prog.problemDetails?.[questionId] || null;
};

// ── Write Operations ───────────────────────────────────────────────────────────

/**
 * Mark a question as solved / completed.
 */
export const markQuestionSolved = async (uid, questionId, language, score, attempts = 1, metadata = {}) => {
  if (!uid || !questionId) return { success: false };
  
  const strQId = String(questionId).trim();
  const local = getLocalProgress(uid);
  const existing = local.problemDetails[strQId];
  const now = new Date().toISOString();
  const isQB = isQuestionBankProblem(strQId);

  const meta = (typeof attempts === 'object' && attempts !== null) ? attempts : (metadata || {});
  const numAttempts = typeof attempts === 'number' ? attempts : (typeof attempts === 'string' && !isNaN(attempts) ? Number(attempts) : 1);

  const wasAlreadySolved = existing && existing.status === 'SOLVED' && existing.xpAwarded;

  const resolvedLevel =
    meta.level !== undefined && meta.level !== null && meta.level !== ''
      ? meta.level
      : (existing?.level ?? (strQId.toLowerCase().startsWith('q0.') ? 1 : null));

  const detail = {
    status: 'SOLVED',
    language: language || existing?.language || 'cpp',
    difficulty: meta.difficulty || existing?.difficulty || (strQId.startsWith('Q0.') ? 'Beginner' : 'Easy'),
    category: meta.category || (existing?.category ?? ''),
    level: resolvedLevel,
    qbCategory: meta.qbCategory || existing?.qbCategory || '',
    title: meta.title || meta.name || existing?.title || strQId,
    attempts: (existing?.attempts || 0) + numAttempts,
    bestScore: Math.max(typeof score === 'number' ? score : 100, existing?.bestScore || 0),
    lastSolvedAt: now,
    lastAttemptedAt: now,
    isQuestionBank: isQB,
    xpAwarded: true
  };

  // Award Question Bank XP and SEED Credits if not already awarded
  if (isQB && !wasAlreadySolved) {
    const reward = getQuestionBankReward(detail.difficulty);
    detail.earnedXP = reward.xp;
    detail.earnedCredits = reward.credits;
    awardUserXPAndCredits(uid, reward.xp, reward.credits, 'QUESTION_BANK_SOLVED', {
      questionId: strQId,
      difficulty: detail.difficulty,
      title: detail.title
    }).catch(err => console.warn('[CodingProgressService] Gamification award error:', err));
  } else if (existing?.earnedXP) {
    detail.earnedXP = existing.earnedXP;
    detail.earnedCredits = existing.earnedCredits;
  }

  local.problemDetails[strQId] = detail;
  
  let calculatedStreak = local.streak || 0;
  const today = now.split('T')[0];

  if (isQB) {
    // Add to completedQuestions / solvedProblems (ONLY QuestionBank problems)
    if (!local.completedQuestions.includes(strQId)) {
      local.completedQuestions.push(strQId);
    }
    local.solvedProblems = local.completedQuestions;

    // Remove from attemptedQuestions since it's now completed
    local.attemptedQuestions = local.attemptedQuestions.filter(id => id !== strQId);
    
    // Track activity solved count
    if (!local.activity) local.activity = {};
    if (!local.activity[today]) {
      local.activity[today] = { hours: 0, problemsSolved: 0 };
    }
    local.activity[today].problemsSolved += 1;

    // Compute live consecutive day streak
    calculatedStreak = computeLiveStreak(
      local.activity,
      local.problemDetails,
      local.streak || 0,
      local.lastStreakDate || ''
    );
    local.streak = calculatedStreak;
    local.lastStreakDate = today;
  } else {
    // Non-QuestionBank problem (course concept, article, quiz)
    if (!local.courseCompletedItems) local.courseCompletedItems = [];
    if (!local.courseCompletedItems.includes(strQId)) {
      local.courseCompletedItems.push(strQId);
    }
    local.attemptedQuestions = local.attemptedQuestions.filter(id => id !== strQId);
    // Do NOT add to completedQuestions or solvedProblems
    // Do NOT increment activity problemsSolved
    // Do NOT update streak
  }

  saveLocalProgress(uid, local);
  console.log(`[CodingProgressService] ${strQId} marked as SOLVED (isQB: ${isQB}, cacheId: ${local.cacheId}, streak: ${calculatedStreak})`);

  if (isQB) {
    // Update auth_data in LocalStorage so user.streak and user.solvedCount are instantly fresh
    try {
      const authRaw = localStorage.getItem('auth_data');
      if (authRaw) {
        const authObj = JSON.parse(authRaw);
        authObj.streak = calculatedStreak;
        authObj.lastStreakDate = today;
        authObj.solvedCount = local.completedQuestions.length;
        authObj.problemsSolvedCount = local.completedQuestions.length;
        localStorage.setItem('auth_data', JSON.stringify(authObj));
      }
    } catch (_) {}

    // Log activity to userActivities/{uid}/
    import('./activityLoggerService').then(mod => {
      mod.logUserActivity(uid, 'QUESTION_SOLVED', { questionId: strQId, language, score, attempts: numAttempts, streak: calculatedStreak });
    }).catch(() => {});
  }

  // Background sync with Firestore if online
  if (navigator.onLine) {
    try {
      const docRef = doc(db, COLLECTION, uid);
      await setDoc(docRef, sanitizeForFirestore(local), { merge: true });

      // Calculate total hours
      let totalHours = 0;
      Object.values(local.activity || {}).forEach(a => { totalHours += (a?.hours || 0); });
      const roundedHours = Number(totalHours.toFixed(2));
      const totalSolved = local.completedQuestions.length;

      const userUpdatePayload = {
        hoursPresent: roundedHours,
        'stats.hoursPresent': roundedHours,
        'stats.activeDays': Object.keys(local.activity || {}).length,
        'stats.totalQuestions': TOTAL_QUESTION_BANK_COUNT,
        updatedAt: serverTimestamp()
      };

      if (isQB) {
        userUpdatePayload.streak = calculatedStreak;
        userUpdatePayload.lastStreakDate = today;
        userUpdatePayload.lastActiveDate = today;
        userUpdatePayload.problemsSolvedCount = totalSolved;
        userUpdatePayload.solvedCount = totalSolved;
        userUpdatePayload['stats.solvedCount'] = totalSolved;
        userUpdatePayload['stats.problemsSolvedCount'] = totalSolved;
      }

      // Synchronize streak, lastActiveDate, problemsSolvedCount, and stats to users/{uid}
      updateDoc(doc(db, 'users', uid), userUpdatePayload).catch(err => console.warn('[CodingProgressService] users update skipped:', err.message));

      if (isQB && !meta.skipSolutionStub) {
        // Also record to userSolutions/{uid}/allSubmissions for cross-app parity
        try {
          import('./userSolutionsService').then(({ saveSolution }) => {
            saveSolution(uid, {
              questionId: strQId,
              questionTitle: detail.title || strQId,
              language: detail.language || 'c',
              category: detail.category || '',
              difficulty: detail.difficulty || '',
              level: detail.level ?? null,
              qbCategory: detail.qbCategory || '',
              status: 'accepted',
              testsPassed: 1,
              testsTotal: 1,
              executionTimeMs: 0,
              isPractice: true
            }).catch(() => {});
          }).catch(() => {});
        } catch (_) {}
      }

      if (isQB) {

        // Synchronize public profile at publicProfiles/{username}
        try {
          const authObj = JSON.parse(localStorage.getItem('auth_data') || '{}');
          const username = authObj.username || authObj.studentUsername;
          if (username) {
            import('./publicProfileService').then(({ publishPublicProfile }) => {
              publishPublicProfile(uid, { ...authObj, streak: calculatedStreak }, local).catch(() => {});
            }).catch(() => {});
          }
        } catch (_) {}
      }

      // Synchronize with Placement Track progression
      try {
        import('./placementTrackService').then(({ recordQuestionSolved }) => {
          const resolvedLevel = detail?.level || (strQId.toLowerCase().startsWith('q0.') ? 1 : null);
          recordQuestionSolved(uid, strQId, resolvedLevel).catch(err => {
            console.warn('[CodingProgressService] placement track solve sync skipped:', err.message);
          });
        }).catch(() => {});
      } catch (_) {}
    } catch (e) {
      console.warn('[CodingProgressService] Background sync failed (will sync later):', e.message);
    }
  }

  // Broadcast change event
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('coding_progress_updated', {
      detail: { uid, progress: local, streak: calculatedStreak, isQuestionBank: isQB }
    }));
  }

  return { success: true, progress: local, streak: calculatedStreak, isQuestionBank: isQB };
};

/**
 * Mark a question as attempted / in-progress.
 */
export const markQuestionAttempted = async (uid, questionId, language, score, attempts = 1, metadata = {}) => {
  if (!uid || !questionId) return { success: false };
  
  const strQId = String(questionId).trim();
  const local = getLocalProgress(uid);
  const existing = local.problemDetails[strQId];
  const now = new Date().toISOString();
  const isQB = isQuestionBankProblem(strQId);

  const meta = (typeof attempts === 'object' && attempts !== null) ? attempts : (metadata || {});
  const numAttempts = typeof attempts === 'number' ? attempts : 1;

  const isAlreadySolved = local.completedQuestions.includes(strQId) || existing?.status === 'SOLVED';

  const detail = {
    status: isAlreadySolved ? 'SOLVED' : 'ATTEMPTED',
    language: language || existing?.language || 'cpp',
    difficulty: meta.difficulty || existing?.difficulty || (strQId.startsWith('Q0.') ? 'Easy' : 'Easy'),
    category: meta.category || (existing?.category  ?? ''),
    title: meta.title || meta.name || existing?.title || strQId,
    attempts: (existing?.attempts || 0) + numAttempts,
    bestScore: Math.max(typeof score === 'number' ? score : 0, existing?.bestScore || 0),
    lastAttemptedAt: now,
    isQuestionBank: isQB
  };

  const solvedAt = existing?.lastSolvedAt || (isAlreadySolved ? now : null);
  if (solvedAt) {
    detail.lastSolvedAt = solvedAt;
  }

  local.problemDetails[strQId] = detail;

  // If not already completed, add to attemptedQuestions ONLY for QuestionBank problems
  if (isQB && !isAlreadySolved && !local.attemptedQuestions.includes(strQId)) {
    local.attemptedQuestions.push(strQId);
  }

  saveLocalProgress(uid, local);

  if (isQB) {
    // Log activity to userActivities/{uid}/
    import('./activityLoggerService').then(mod => {
      mod.logUserActivity(uid, 'QUESTION_ATTEMPT', { questionId: strQId, language, score });
    }).catch(() => {});
  }

  // Background sync with Firestore if online
  if (navigator.onLine) {
    try {
      const docRef = doc(db, COLLECTION, uid);
      await setDoc(docRef, sanitizeForFirestore(local), { merge: true });
    } catch (e) {
      console.warn('[CodingProgressService] Background sync failed:', e.message);
    }
  }

  return { success: true, progress: local };
};

/**
 * Track time spent on a specific question (accumulated across sessions).
 */
export const trackQuestionTimeSpent = async (uid, questionId, timeSpentMs) => {
  if (!uid || !questionId || !timeSpentMs || timeSpentMs <= 0) return;
  const strQId = String(questionId).trim();
  const local = await ensureHydratedProgress(uid);
  const existing = local.problemDetails[strQId] || {};
  local.problemDetails[strQId] = {
    ...existing,
    totalTimeMs: (existing.totalTimeMs || 0) + timeSpentMs,
  };
  saveLocalProgress(uid, local);

  // Background sync
  if (navigator.onLine) {
    try {
      await setDoc(doc(db, COLLECTION, uid), sanitizeForFirestore(local), { merge: true });
    } catch (_) {}
  }
};

/**
 * Record daily practice activity — questions attempted and time spent today.
 */
export const trackDailyActivity = async (uid, delta = {}) => {
  if (!uid) return;
  const local = await ensureHydratedProgress(uid);
  if (!local.activityByDate) local.activityByDate = {};
  const today = new Date().toISOString().split('T')[0]; // 'YYYY-MM-DD'
  const existing = local.activityByDate[today] || { questionsAttempted: 0, timeSpentMs: 0 };
  local.activityByDate[today] = {
    questionsAttempted: (existing.questionsAttempted || 0) + (delta.questionsAttempted || 0),
    timeSpentMs:        (existing.timeSpentMs || 0)        + (delta.timeSpentMs || 0),
  };
  // Also update legacy activity map (hours) for backward compat with heatmap
  if (!local.activity) local.activity = {};
  if (!local.activity[today]) local.activity[today] = { hours: 0, problemsSolved: 0 };
  local.activity[today].hours = Math.min(
    24,
    (local.activity[today].hours || 0) + (delta.timeSpentMs || 0) / 3_600_000
  );
  saveLocalProgress(uid, local);
  if (navigator.onLine) {
    try {
      await setDoc(doc(db, COLLECTION, uid), sanitizeForFirestore(local), { merge: true });
    } catch (_) {}
  }
};

// ── Sync Operations ────────────────────────────────────────────────────────────

/**
 * Synchronize Local Storage progress with Firebase Firestore.
 * Merges both copies taking the union of completed and attempted questions.
 */
export const syncProgressWithFirebase = async (uid) => {
  if (!uid) return { success: false, error: 'No user ID' };
  if (!navigator.onLine) return { success: false, error: 'Device is offline' };

  try {
    const docRef = doc(db, COLLECTION, uid);
    const docSnap = await getDoc(docRef);

    const local = getLocalProgress(uid);

    // ── Legacy migration (idempotent) ───────────────────────────────────────
    let remote = docSnap.exists() ? docSnap.data() : { completedQuestions: [], solvedProblems: [], problemDetails: {} };
    if (!docSnap.exists() || !((remote.completedQuestions?.length > 0) || (remote.solvedProblems?.length > 0))) {
      try {
        const { auth } = await import('../lib/firebase-config');
        const email = auth.currentUser?.email;
        if (email) {
          const legacyKey = email.replace(/[@.]/g, '_');
          const legacyCandidates = [email, legacyKey];
          for (const candidate of legacyCandidates) {
            if (candidate === uid) continue;
            try {
              const legacySnap = await getDoc(doc(db, COLLECTION, candidate));
              if (legacySnap.exists()) {
                const legacyData = legacySnap.data();
                console.log('[CodingProgressService] Migrating legacy email-based progress:', candidate, '->', uid);
                remote = {
                  completedQuestions: [...new Set([
                    ...(legacyData.completedQuestions || legacyData.solvedProblems || []),
                    ...(remote.completedQuestions || remote.solvedProblems || []),
                  ])],
                  attemptedQuestions: [...new Set([
                    ...(legacyData.attemptedQuestions || []),
                    ...(remote.attemptedQuestions || []),
                  ])],
                  solvedProblems: [...new Set([
                    ...(legacyData.solvedProblems || legacyData.completedQuestions || []),
                    ...(remote.solvedProblems || remote.completedQuestions || []),
                  ])],
                  problemDetails: { ...(legacyData.problemDetails || {}), ...(remote.problemDetails || {}) },
                  activity: { ...(legacyData.activity || {}), ...(remote.activity || {}) },
                  sheetSolvedDicts: { ...(legacyData.sheetSolvedDicts || {}), ...(remote.sheetSolvedDicts || {}) },
                };
                break;
              }
            } catch (_) {}
          }
        }
      } catch (_) {}
    }

    // Only query userSolutions/{uid}/allSubmissions as a fallback if remote has no solved problems recorded
    let acceptedFromSubs = [];
    const hasRemoteSolved = (remote.completedQuestions && remote.completedQuestions.length > 0) ||
                            (remote.solvedProblems && remote.solvedProblems.length > 0);
    if (!hasRemoteSolved) {
      try {
        const subSnap = await getDocs(query(collection(db, 'userSolutions', uid, 'allSubmissions'), where('status', '==', 'accepted')));
        subSnap.forEach(d => {
          const qId = d.data()?.questionId;
          if (qId && isQuestionBankProblem(qId)) acceptedFromSubs.push(String(qId).trim());
        });
      } catch (_) {}
    }

    // Merge completedQuestions / solvedProblems (strictly QuestionBank problems)
    const remoteSolved = (remote.completedQuestions || remote.solvedProblems || []).filter(isQuestionBankProblem);
    const localSolved = (local.completedQuestions || []).filter(isQuestionBankProblem);
    const mergedSolved = [...new Set([...localSolved, ...remoteSolved, ...acceptedFromSubs])];

    // Merge attemptedQuestions (exclude completed, QB only)
    const remoteAttempted = (remote.attemptedQuestions || []).filter(isQuestionBankProblem);
    const localAttempted = (local.attemptedQuestions || []).filter(isQuestionBankProblem);
    const mergedAttempted = [...new Set([...localAttempted, ...remoteAttempted])]
      .filter(id => !mergedSolved.includes(id));

    // Merge problemDetails taking highest attempts and best score
    const mergedDetails = { ...(remote.problemDetails || {}), ...(local.problemDetails || {}) };
    const allKeys = new Set([...Object.keys(local.problemDetails || {}), ...Object.keys(remote.problemDetails || {})]);
    for (const qId of allKeys) {
      const lDet = local.problemDetails?.[qId];
      const rDet = remote.problemDetails?.[qId];

      const nowIso = new Date().toISOString();
      if (lDet && rDet) {
        const isSolved = lDet.status === 'SOLVED' || rDet.status === 'SOLVED' || mergedSolved.includes(qId);
        const detailObj = {
          status: isSolved ? 'SOLVED' : 'ATTEMPTED',
          language: (lDet.bestScore || 0) >= (rDet.bestScore || 0) ? lDet.language : (rDet.language || lDet.language),
          attempts: Math.max(lDet.attempts || 1, rDet.attempts || 1),
          bestScore: Math.max(lDet.bestScore || 0, rDet.bestScore || 0),
          lastAttemptedAt: lDet.lastAttemptedAt || rDet.lastAttemptedAt || nowIso
        };
        const solvedAt = lDet.lastSolvedAt || rDet.lastSolvedAt;
        if (solvedAt) {
          detailObj.lastSolvedAt = solvedAt;
        }
        mergedDetails[qId] = detailObj;
      } else if (lDet || rDet) {
        const det = lDet || rDet;
        if (mergedSolved.includes(qId)) det.status = 'SOLVED';
        mergedDetails[qId] = det;
      }
    }

    // Merge activity maps
    const localActivity = local.activity || {};
    const remoteActivity = remote.activity || {};
    const mergedActivity = { ...remoteActivity, ...localActivity };
    const activityDates = new Set([...Object.keys(localActivity), ...Object.keys(remoteActivity)]);
    for (const date of activityDates) {
      const lAct = localActivity[date] || { hours: 0, problemsSolved: 0 };
      const rAct = remoteActivity[date] || { hours: 0, problemsSolved: 0 };
      mergedActivity[date] = {
        hours: Math.max(lAct.hours || 0, rAct.hours || 0),
        problemsSolved: Math.max(lAct.problemsSolved || 0, rAct.problemsSolved || 0)
      };
    }

    // Merge sheetSolvedDicts
    const localSheets = local.sheetSolvedDicts || {};
    const remoteSheets = remote.sheetSolvedDicts || {};
    const mergedSheets = { ...remoteSheets, ...localSheets };
    const allSheetKeys = new Set([...Object.keys(localSheets), ...Object.keys(remoteSheets)]);
    for (const sheetId of allSheetKeys) {
      mergedSheets[sheetId] = { ...(remoteSheets[sheetId] || {}), ...(localSheets[sheetId] || {}) };
    }

    const nextCacheId = Math.max(Number(local.cacheId) || 0, Number(remote.cacheId) || 0) + 1;

    const mergedStreak = computeLiveStreak(
      mergedActivity,
      mergedDetails,
      Math.max(Number(local.streak) || 0, Number(remote.streak) || 0),
      local.lastStreakDate || remote.lastStreakDate || ''
    );

    const mergedProgress = {
      completedQuestions: mergedSolved,
      solvedProblems: mergedSolved,
      attemptedQuestions: mergedAttempted,
      solvedCount: mergedSolved.length,
      attemptedCount: mergedAttempted.length,
      cacheId: nextCacheId,
      streak: mergedStreak,
      lastStreakDate: local.lastStreakDate || remote.lastStreakDate || '',
      problemDetails: mergedDetails,
      activity: mergedActivity,
      sheetSolvedDicts: mergedSheets,
      updatedAt: new Date().toISOString()
    };

    // Save to LocalStorage and Firestore
    const effectiveUid = resolveEffectiveUid(uid);
    localStorage.setItem(`practice_progress_${effectiveUid}`, JSON.stringify(mergedProgress));
    await setDoc(docRef, sanitizeForFirestore(mergedProgress), { merge: true });

    // Calculate total hours
    let totalHours = 0;
    Object.values(mergedActivity || {}).forEach(a => { totalHours += (a?.hours || 0); });
    const roundedHours = Number(totalHours.toFixed(2));
    const todayStr = new Date().toISOString().split('T')[0];

    // Synchronize canonical fields & stats map to users/{uid}
    try {
      const userUpdatePayload = {
        streak: mergedStreak,
        lastStreakDate: (mergedDetails && Object.values(mergedDetails).some(d => d.lastSolvedAt?.startsWith(todayStr))) ? todayStr : (remote.lastStreakDate || ''),
        lastActiveDate: todayStr,
        solvedCount: mergedProgress.solvedCount,
        problemsSolvedCount: mergedProgress.solvedCount,
        hoursPresent: roundedHours,
        stats: {
          solvedCount: mergedProgress.solvedCount,
          problemsSolvedCount: mergedProgress.solvedCount,
          totalQuestions: TOTAL_QUESTION_BANK_COUNT,
          activeDays: Object.keys(mergedActivity || {}).length,
          hoursPresent: roundedHours
        },
        updatedAt: serverTimestamp()
      };
      await updateDoc(doc(db, 'users', uid), userUpdatePayload).catch(async () => {
        await setDoc(doc(db, 'users', uid), userUpdatePayload, { merge: true });
      });
    } catch (uErr) {
      console.warn('[CodingProgressService] users sync update error:', uErr.message);
    }

    // Update auth_data in LocalStorage
    try {
      const authRaw = localStorage.getItem('auth_data');
      if (authRaw) {
        const authObj = JSON.parse(authRaw);
        authObj.streak = mergedStreak;
        authObj.solvedCount = mergedProgress.solvedCount;
        authObj.problemsSolvedCount = mergedProgress.solvedCount;
        localStorage.setItem('auth_data', JSON.stringify(authObj));
      }
    } catch (_) {}

    console.log('[CodingProgressService] Sync completed. Solved:', mergedProgress.solvedCount, 'Attempted:', mergedProgress.attemptedCount, 'Streak:', mergedStreak, 'cacheId:', nextCacheId);
    return { success: true, progress: mergedProgress };
  } catch (error) {
    console.error('[CodingProgressService] Sync failed:', error);
    return { success: false, error: error.message };
  }
};

/**
 * Get question status for UI display.
 * Returns: 'SOLVED' | 'ATTEMPTED' | 'IN_PROGRESS' | 'UNSOLVED' | 'LOCKED'
 */
export const getQuestionDisplayStatus = (
  questionId, 
  solvedIds = [], 
  problemDetails = {}, 
  isPremium = false, 
  userIsPremium = false,
  attemptedIds = []
) => {
  if (!questionId) return 'UNSOLVED';
  const strId = String(questionId).trim();

  if (strId.startsWith('Q0.')) {
    isPremium = false;
  }
  if (isPremium && !userIsPremium) return 'LOCKED';

  const solvedSet = Array.isArray(solvedIds) ? new Set(solvedIds.map(String)) : (solvedIds instanceof Set ? solvedIds : new Set());
  const attemptedSet = Array.isArray(attemptedIds) ? new Set(attemptedIds.map(String)) : (attemptedIds instanceof Set ? attemptedIds : new Set());

  if (solvedSet.has(strId) || problemDetails[strId]?.status === 'SOLVED' || problemDetails[strId]?.lastSolvedAt) return 'SOLVED';
  if (attemptedSet.has(strId) || problemDetails[strId]?.status === 'ATTEMPTED') return 'ATTEMPTED';
  if (problemDetails[strId]?.status === 'IN_PROGRESS') return 'IN_PROGRESS';
  return 'UNSOLVED';
};

// Activity Time Batching: Accumulate minutes and sync to Firestore at most once every 5 minutes
const ACTIVITY_FLUSH_INTERVAL_MS = 5 * 60 * 1000;
let pendingActivityMinutes = 0;
let lastActivityFlushTime = Date.now();

/**
 * Flush any pending accumulated activity minutes immediately to Firestore.
 */
export const flushPendingActivityTime = async (uid) => {
  if (!uid || pendingActivityMinutes <= 0 || !navigator.onLine) return;
  try {
    const { auth } = await import('../lib/firebase-config');
    if (!auth.currentUser) return;

    const local = await ensureHydratedProgress(uid);
    const docRef = doc(db, COLLECTION, uid);
    await setDoc(docRef, sanitizeForFirestore(local), { merge: true });

    let totalHours = 0;
    Object.values(local.activity || {}).forEach(a => { totalHours += (a?.hours || 0); });
    const roundedHours = Number(totalHours.toFixed(2));
    const today = new Date().toISOString().split('T')[0];

    await updateDoc(doc(db, 'users', uid), {
      hoursPresent: roundedHours,
      'stats.hoursPresent': roundedHours,
      lastActiveDate: today,
      updatedAt: serverTimestamp()
    }).catch(() => {});

    pendingActivityMinutes = 0;
    lastActivityFlushTime = Date.now();
  } catch (e) {
    console.warn('[CodingProgressService] Pending activity flush failed:', e.message);
  }
};

/**
 * Log portal usage time (in minutes) for today.
 * Updates local cache instantly and batches Firestore writes in 5-minute windows.
 */
export const logPortalActivityTime = async (uid, minutes = 1) => {
  if (!uid) return { success: false };
  
  // Hydration Guard: ensure we modify hydrated progress, NOT a blank shell
  const local = await ensureHydratedProgress(uid);
  if (!local.activity) {
    local.activity = {};
  }
  
  const today = new Date().toISOString().split('T')[0]; // "YYYY-MM-DD"
  if (!local.activity[today]) {
    local.activity[today] = {
      hours: 0,
      problemsSolved: 0
    };
  }
  
  local.activity[today].hours = (local.activity[today].hours || 0) + (minutes / 60);
  
  saveLocalProgress(uid, local);

  // Log activity to local cache
  import('./activityLoggerService').then(mod => {
    mod.logUserActivity(uid, 'TIME_SPENT', { minutes, totalHoursToday: local.activity[today].hours });
  }).catch(() => {});
  
  pendingActivityMinutes += minutes;

  // Batch Firestore writes: only flush if 5 minutes have elapsed since last flush
  const now = Date.now();
  if (now - lastActivityFlushTime >= ACTIVITY_FLUSH_INTERVAL_MS) {
    flushPendingActivityTime(uid).catch(() => {});
  }

  return { success: true };
};

/**
 * Mark a sheet problem solved/unsolved and sync.
 */
export const saveSheetProgress = async (uid, sheetId, problemId, isSolved) => {
  if (!uid || !sheetId || !problemId) return { success: false };
  const local = getLocalProgress(uid);
  if (!local.sheetSolvedDicts) local.sheetSolvedDicts = {};
  if (!local.sheetSolvedDicts[sheetId]) local.sheetSolvedDicts[sheetId] = {};
  
  if (isSolved) {
    local.sheetSolvedDicts[sheetId][problemId] = true;
  } else {
    delete local.sheetSolvedDicts[sheetId][problemId];
  }

  saveLocalProgress(uid, local);

  // Fire-and-forget sync
  if (navigator.onLine) {
    try {
      const docRef = doc(db, COLLECTION, uid);
      await setDoc(docRef, sanitizeForFirestore(local), { merge: true });
    } catch (e) {
      console.warn('[CodingProgressService] Background sync failed:', e.message);
    }
  }
  return { success: true };
};

export default {
  ensureHydratedProgress,
  getCompletedQuestionIds,
  getSolvedQuestionIds,
  getAttemptedQuestionIds,
  getFullProgress,
  getProgressSummary,
  getCacheId,
  getQuestionProgress,
  markQuestionSolved,
  markQuestionAttempted,
  syncProgressWithFirebase,
  getQuestionDisplayStatus,
  logPortalActivityTime,
  flushPendingActivityTime,
  saveSheetProgress,
  isQuestionBankProblem,
};
