import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  FaClock,
  FaCheckCircle,
  FaTimesCircle,
  FaArrowLeft,
  FaArrowRight,
  FaRedo,
  FaAward
} from 'react-icons/fa';
import { renderMathAndCode } from '../../../utils/mathAndCodeRenderer';
import { ProblemImage } from '../../../components/common/ProblemMarkdownRenderer';
import {
  normalizeMcqOptions,
  resolveCorrectOptionIndex,
  isMcqAnswerCorrect,
  gradeMcqSubmission,
  getQuestionImages,
  formatCountdownSeconds
} from '../../utils/mcqGradingUtils';
import '../../styles/AptitudeCourseViews.css';

/**
 * Reusable timed MCQ exam & review runner used by Practice Assessment and Practice Papers.
 */
const McqTimedRunner = ({
  kicker = 'Timed Assessment',
  title,
  subtitle,
  questions = [],
  durationMinutes = 25,
  passingPercentage = 70,
  requirePassToComplete = true,
  previousBestScore = null,
  isPreviouslyPassed = false,
  onComplete,
  onContinue,
  continueLabel = 'Continue',
  onBack,
  backLabel = 'Back'
}) => {
  const [currentIdx, setCurrentIdx] = useState(0);
  const [selectedAnswers, setSelectedAnswers] = useState({});
  const [timeLeftSec, setTimeLeftSec] = useState(() => Math.max(1, durationMinutes) * 60);
  const [result, setResult] = useState(null);

  const answersRef = useRef(selectedAnswers);
  answersRef.current = selectedAnswers;

  const submitExam = useCallback((answerSnapshot) => {
    const graded = gradeMcqSubmission(questions, answerSnapshot, passingPercentage);
    setResult(graded);
    onComplete?.(graded);
  }, [questions, passingPercentage, onComplete]);

  useEffect(() => {
    setCurrentIdx(0);
    setSelectedAnswers({});
    setTimeLeftSec(Math.max(1, durationMinutes) * 60);
    setResult(null);
  }, [title, durationMinutes, questions]);

  useEffect(() => {
    if (result) return;
    const timer = setInterval(() => {
      setTimeLeftSec((prev) => {
        if (prev <= 1) {
          clearInterval(timer);
          submitExam(answersRef.current);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, [result, submitExam]);

  const handleRetry = () => {
    setCurrentIdx(0);
    setSelectedAnswers({});
    setTimeLeftSec(Math.max(1, durationMinutes) * 60);
    setResult(null);
  };

  if (result) {
    const bannerClass = result.passed || !requirePassToComplete ? 'passed' : 'failed';
    const canAdvance = result.passed || !requirePassToComplete || isPreviouslyPassed;

    return (
      <div className="apt-view-shell">
        <div className={`apt-summary-banner ${bannerClass}`}>
          <div>
            <div className="apt-kicker">{kicker} — Results</div>
            <h3 className="apt-title">
              Score: {result.scorePct}% ({result.correctCount}/{result.totalCount} Correct)
            </h3>
            <p className="apt-subtitle">
              {requirePassToComplete
                ? result.passed
                  ? `Passed! You met the ${passingPercentage}% qualifying cutoff.`
                  : `Minimum ${passingPercentage}% required to unlock the next stage. Review explanations below and retry.`
                : `Test paper recorded (${result.correctCount}/${result.totalCount} correct).`}
            </p>
          </div>
          <div style={{ display: 'flex', gap: '0.65rem', flexWrap: 'wrap' }}>
            {onBack && (
              <button type="button" className="apt-btn apt-btn-secondary" onClick={onBack}>
                <FaArrowLeft /> {backLabel}
              </button>
            )}
            <button type="button" className="apt-btn apt-btn-secondary" onClick={handleRetry}>
              <FaRedo /> Retake
            </button>
            {canAdvance && onContinue && (
              <button type="button" className="apt-btn apt-btn-success" onClick={onContinue}>
                <FaAward /> {continueLabel} <FaArrowRight />
              </button>
            )}
          </div>
        </div>

        <div className="apt-review-list">
          {questions.map((q, idx) => {
            const opts = normalizeMcqOptions(q.options);
            const chosenIdx = selectedAnswers[idx];
            const correctIdx = resolveCorrectOptionIndex(q);
            const isCorrect = isMcqAnswerCorrect(q, chosenIdx);
            const stem = q.question || q.questionText || q.prompt || '';

            return (
              <div key={q.id || idx} className={`apt-review-item ${isCorrect ? 'correct' : 'incorrect'}`}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.45rem', gap: '0.5rem' }}>
                  <strong>Question {idx + 1}</strong>
                  <span style={{ fontWeight: 700, color: isCorrect ? '#059669' : '#dc2626', display: 'inline-flex', alignItems: 'center', gap: '0.35rem' }}>
                    {isCorrect ? <><FaCheckCircle /> Correct</> : <><FaTimesCircle /> Incorrect</>}
                  </span>
                </div>
                <div style={{ marginBottom: '0.6rem', lineHeight: 1.55 }}>{renderMathAndCode(stem)}</div>
                <div style={{ fontSize: '0.88rem', color: 'var(--text-secondary, #475569)', display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                  <div>
                    <strong>Your Answer:</strong>{' '}
                    {chosenIdx !== undefined && opts[chosenIdx]
                      ? `${opts[chosenIdx].letter}. ${opts[chosenIdx].text}`
                      : 'Not answered'}
                  </div>
                  <div>
                    <strong>Correct Answer:</strong>{' '}
                    {correctIdx >= 0 && opts[correctIdx]
                      ? `${opts[correctIdx].letter}. ${opts[correctIdx].text}`
                      : String(q.correctAnswer || q.correctOption || '')}
                  </div>
                  {q.explanation && (
                    <div style={{ marginTop: '0.35rem' }}>
                      <strong>Explanation:</strong> {renderMathAndCode(q.explanation)}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    );
  }

  const currentQ = questions[currentIdx] || {};
  const opts = normalizeMcqOptions(currentQ.options);
  const images = getQuestionImages(currentQ);
  const stem = currentQ.question || currentQ.questionText || currentQ.prompt || '';
  const answeredCount = Object.keys(selectedAnswers).length;

  return (
    <div className="apt-view-shell">
      <div className="apt-header-card">
        <div className="apt-header-title-group">
          <span className="apt-kicker">{kicker}</span>
          <h3 className="apt-title">{title}</h3>
          {subtitle && <p className="apt-subtitle">{subtitle}</p>}
          {typeof previousBestScore === 'number' && (
            <p className="apt-subtitle">Previous best score: <strong>{previousBestScore}%</strong></p>
          )}
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', flexWrap: 'wrap' }}>
          <span className="apt-progress-pill">
            {answeredCount}/{questions.length} Answered
          </span>
          <span className="apt-progress-pill">
            <FaClock /> {formatCountdownSeconds(timeLeftSec)}
          </span>
          {onBack && (
            <button type="button" className="apt-btn apt-btn-secondary" onClick={onBack}>
              <FaArrowLeft /> {backLabel}
            </button>
          )}
        </div>
      </div>

      <div className="apt-palette-strip">
        {questions.map((_, idx) => {
          const isCurrent = idx === currentIdx;
          const isAnswered = selectedAnswers[idx] !== undefined;
          return (
            <button
              key={idx}
              type="button"
              className={`apt-q-pill ${isCurrent ? 'active' : ''} ${isAnswered ? 'solved' : ''}`}
              onClick={() => setCurrentIdx(idx)}
            >
              {idx + 1}
            </button>
          );
        })}
      </div>

      <div className="apt-question-card">
        <div className="apt-q-meta-row">
          <span className="apt-tag">Question {currentIdx + 1} of {questions.length}</span>
          <div className="apt-badges-group">
            {currentQ.difficulty && (
              <span className={`apt-tag ${String(currentQ.difficulty).toLowerCase()}`}>
                {currentQ.difficulty}
              </span>
            )}
            {currentQ.company && <span className="apt-tag">{currentQ.company}</span>}
          </div>
        </div>

        <div className="apt-q-stem">{renderMathAndCode(stem)}</div>

        {images.length > 0 && (
          <div className="apt-q-images">
            {images.map((src, i) => (
              <ProblemImage key={i} src={src} alt={`Question ${currentIdx + 1} Diagram ${i + 1}`} />
            ))}
          </div>
        )}

        <div className="apt-options-list">
          {opts.map((opt) => {
            const isSelected = selectedAnswers[currentIdx] === opt.idx;
            return (
              <button
                key={opt.idx}
                type="button"
                className={`apt-option-btn ${isSelected ? 'selected' : ''}`}
                onClick={() => setSelectedAnswers((prev) => ({ ...prev, [currentIdx]: opt.idx }))}
              >
                <span className="apt-option-letter">{opt.letter}</span>
                <span>{renderMathAndCode(opt.text, true)}</span>
              </button>
            );
          })}
        </div>

        <div className="apt-actions-footer">
          <button
            type="button"
            className="apt-btn apt-btn-secondary"
            onClick={() => setCurrentIdx((p) => Math.max(0, p - 1))}
            disabled={currentIdx === 0}
          >
            <FaArrowLeft /> Previous
          </button>

          <div style={{ display: 'flex', gap: '0.65rem', flexWrap: 'wrap' }}>
            {currentIdx < questions.length - 1 && (
              <button
                type="button"
                className="apt-btn apt-btn-primary"
                onClick={() => setCurrentIdx((p) => Math.min(questions.length - 1, p + 1))}
              >
                Next Question <FaArrowRight />
              </button>
            )}
            <button
              type="button"
              className="apt-btn apt-btn-success"
              onClick={() => submitExam(selectedAnswers)}
            >
              Submit ({answeredCount}/{questions.length})
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default McqTimedRunner;
