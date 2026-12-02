/**
 * Shared MCQ normalization, answer verification, and timer formatting utilities
 * used across aptitude practice questions, practice assessments, and practice papers.
 */

const LETTERS = ['A', 'B', 'C', 'D', 'E', 'F'];

/**
 * Normalize question options into `{ idx, letter, text }` descriptors.
 */
export const normalizeMcqOptions = (options = []) =>
  options.map((opt, idx) => ({
    idx,
    letter: LETTERS[idx] || String(idx + 1),
    text: typeof opt === 'object' ? String(opt.text ?? opt.title ?? opt.label ?? '') : String(opt ?? '')
  }));

/**
 * Resolve the canonical 0-based correct option index for a question object.
 */
export const resolveCorrectOptionIndex = (question) => {
  if (!question) return -1;
  const opts = normalizeMcqOptions(question.options);
  const raw =
    question.correctIndex !== undefined
      ? question.correctIndex
      : question.correctOptionIndex !== undefined
        ? question.correctOptionIndex
        : question.correctAnswer !== undefined
          ? question.correctAnswer
          : question.correctOption;

  if (typeof raw === 'number' && Number.isFinite(raw)) {
    return raw >= 0 && raw < opts.length ? raw : -1;
  }

  if (typeof raw === 'string') {
    const trimmed = raw.trim();
    const upper = trimmed.toUpperCase();
    const letterIdx = LETTERS.indexOf(upper);
    if (letterIdx >= 0 && letterIdx < opts.length) return letterIdx;

    // Handle formats like "Option B" or "B)"
    const prefixMatch = upper.match(/^(?:OPTION\s*)?([A-F])[).:\s]*$/);
    if (prefixMatch) {
      const mIdx = LETTERS.indexOf(prefixMatch[1]);
      if (mIdx >= 0 && mIdx < opts.length) return mIdx;
    }

    const textLower = trimmed.toLowerCase();
    const textIdx = opts.findIndex((o) => o.text.trim().toLowerCase() === textLower);
    if (textIdx >= 0) return textIdx;
  }

  return -1;
};

/**
 * Determine whether the selected answer index matches the question's correct answer.
 */
export const isMcqAnswerCorrect = (question, chosenIdx) => {
  if (chosenIdx === undefined || chosenIdx === null) return false;
  const correctIdx = resolveCorrectOptionIndex(question);
  if (correctIdx >= 0) return Number(chosenIdx) === correctIdx;

  // Fallback text comparison when options or answer strings vary
  const opts = normalizeMcqOptions(question?.options);
  const chosenText = opts[Number(chosenIdx)]?.text?.trim().toLowerCase() || '';
  const rawCorrect = String(question?.correctAnswer ?? question?.correctOption ?? '').trim().toLowerCase();
  return Boolean(chosenText && rawCorrect && chosenText === rawCorrect);
};

/**
 * Compute score summary across a question array and a `{ [idx]: optionIndex }` selection map.
 */
export const gradeMcqSubmission = (questions = [], selectedAnswers = {}, passingPercentage = 70) => {
  let correctCount = 0;
  questions.forEach((q, idx) => {
    if (isMcqAnswerCorrect(q, selectedAnswers[idx])) {
      correctCount += 1;
    }
  });
  const totalCount = questions.length;
  const scorePct = totalCount > 0 ? Math.round((correctCount / totalCount) * 100) : 0;
  return {
    correctCount,
    totalCount,
    scorePct,
    passed: scorePct >= passingPercentage,
    passingPercentage
  };
};

/**
 * Resolve stable question identifier matching `learningEngineService` solvedProblems tracking.
 */
export const getStableQuestionId = (q, idx) =>
  typeof q === 'string' ? q : (q?.problemId || q?.questionId || q?.id || `P_${idx + 1}`);

/**
 * Extract display image paths from a question object (`imageUrl`, `image`, or `images[]`).
 */
export const getQuestionImages = (q) => {
  if (!q) return [];
  const imgs = [];
  const primary = q.imageUrl || q.image || q.figure || q.diagram;
  if (primary) imgs.push(primary);
  if (Array.isArray(q.images)) {
    q.images.forEach((src) => {
      if (src && !imgs.includes(src)) imgs.push(src);
    });
  }
  return imgs;
};

/**
 * Format seconds as MM:SS.
 */
export const formatCountdownSeconds = (secs) => {
  const safe = Math.max(0, Math.floor(secs || 0));
  const m = Math.floor(safe / 60);
  const s = safe % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
};
