import React, { useState, useMemo, useEffect } from 'react';
import {
  FaCheckCircle,
  FaTimesCircle,
  FaArrowLeft,
  FaArrowRight,
  FaLightbulb,
  FaCheck
} from 'react-icons/fa';
import { renderMathAndCode } from '../../../utils/mathAndCodeRenderer';
import { ProblemImage } from '../../../components/common/ProblemMarkdownRenderer';
import {
  normalizeMcqOptions,
  resolveCorrectOptionIndex,
  isMcqAnswerCorrect,
  getStableQuestionId,
  getQuestionImages
} from '../../utils/mcqGradingUtils';
import '../../styles/AptitudeCourseViews.css';

/**
 * Interactive Practice Questions stage for Aptitude, Logical Reasoning, Verbal, and Analytical modules.
 * Supports 4-option MCQs with instant verification as well as worked practice problems.
 */
const CourseAptitudePracticeView = ({
  topic,
  topicProgress,
  onBack,
  onContinue,
  onProblemSolved
}) => {
  const questions = useMemo(
    () => topic?.practiceProblems || topic?.practiceQuestions || topic?.codingQuestions || [],
    [topic]
  );

  const [currentIdx, setCurrentIdx] = useState(0);
  const [selectedByIdx, setSelectedByIdx] = useState({});
  const [checkedByIdx, setCheckedByIdx] = useState({});

  useEffect(() => {
    setCurrentIdx(0);
    setSelectedByIdx({});
    setCheckedByIdx({});
  }, [topic?.topicId]);

  const solvedSet = useMemo(
    () => new Set(topicProgress?.solvedProblems || []),
    [topicProgress?.solvedProblems]
  );

  const solvedCount = useMemo(
    () => questions.filter((q, idx) => solvedSet.has(getStableQuestionId(q, idx))).length,
    [questions, solvedSet]
  );

  const allSolved = questions.length > 0 && solvedCount >= questions.length;

  if (questions.length === 0) {
    return (
      <div className="apt-view-shell">
        <div className="apt-question-card">
          <p>No practice questions configured for this topic yet.</p>
          {onContinue && (
            <button type="button" className="apt-btn apt-btn-primary" onClick={onContinue}>
              Continue <FaArrowRight />
            </button>
          )}
        </div>
      </div>
    );
  }

  const currentQ = questions[currentIdx] || {};
  const qId = getStableQuestionId(currentQ, currentIdx);
  const opts = normalizeMcqOptions(currentQ.options || []);
  const hasMcqOptions = opts.length > 0;
  const images = getQuestionImages(currentQ);
  const stem = currentQ.question || currentQ.questionText || currentQ.problemStatement || currentQ.description || '';
  const solutionText = currentQ.explanation || currentQ.solution || currentQ.answerText || '';

  const chosenIdx = selectedByIdx[currentIdx];
  const checkState = checkedByIdx[currentIdx];
  const alreadySolved = solvedSet.has(qId);

  const handleCheckMcq = () => {
    if (chosenIdx === undefined) return;
    const correct = isMcqAnswerCorrect(currentQ, chosenIdx);
    setCheckedByIdx((prev) => ({
      ...prev,
      [currentIdx]: { checked: true, correct }
    }));
    if (correct && onProblemSolved) {
      onProblemSolved(qId);
    }
  };

  const handleRevealWorkedSolution = () => {
    setCheckedByIdx((prev) => ({
      ...prev,
      [currentIdx]: { checked: true, correct: true }
    }));
    if (onProblemSolved) {
      onProblemSolved(qId);
    }
  };

  const correctIdx = resolveCorrectOptionIndex(currentQ);

  return (
    <div className="apt-view-shell">
      <div className="apt-header-card">
        <div className="apt-header-title-group">
          <span className="apt-kicker">Step 2 • Guided Practice Questions</span>
          <h3 className="apt-title">{topic?.title || 'Topic Practice'}</h3>
          <p className="apt-subtitle">
            Solve each practice question to unlock the Practice Assessment for this topic.
          </p>
        </div>
        <span className={`apt-progress-pill ${allSolved ? 'done' : ''}`}>
          <FaCheckCircle /> {solvedCount} / {questions.length} Solved
        </span>
      </div>

      <div className="apt-palette-strip">
        {questions.map((q, idx) => {
          const itemSolved = solvedSet.has(getStableQuestionId(q, idx));
          const itemWrong = checkedByIdx[idx]?.checked && !checkedByIdx[idx]?.correct;
          return (
            <button
              key={idx}
              type="button"
              className={`apt-q-pill ${idx === currentIdx ? 'active' : ''} ${itemSolved ? 'solved' : itemWrong ? 'wrong' : ''}`}
              onClick={() => setCurrentIdx(idx)}
            >
              {idx + 1}
            </button>
          );
        })}
      </div>

      <div className="apt-question-card">
        <div className="apt-q-meta-row">
          <div className="apt-badges-group">
            <span className="apt-tag">Practice {currentIdx + 1} of {questions.length}</span>
            {currentQ.difficulty && (
              <span className={`apt-tag ${String(currentQ.difficulty).toLowerCase()}`}>
                {currentQ.difficulty}
              </span>
            )}
            {currentQ.company && <span className="apt-tag">{currentQ.company}</span>}
          </div>
          {alreadySolved && (
            <span className="apt-progress-pill done">
              <FaCheck /> Practiced
            </span>
          )}
        </div>

        {currentQ.title && currentQ.title !== `Practice ${currentIdx + 1}` && (
          <h4 style={{ marginTop: 0, marginBottom: '0.65rem' }}>{currentQ.title}</h4>
        )}

        <div className="apt-q-stem">{renderMathAndCode(stem)}</div>

        {images.length > 0 && (
          <div className="apt-q-images">
            {images.map((src, i) => (
              <ProblemImage key={i} src={src} alt={`Practice Figure ${i + 1}`} />
            ))}
          </div>
        )}

        {hasMcqOptions ? (
          <>
            <div className="apt-options-list">
              {opts.map((opt) => {
                const isSelected = chosenIdx === opt.idx;
                let cls = isSelected ? 'selected' : '';
                if (checkState?.checked) {
                  if (opt.idx === correctIdx) cls = 'correct';
                  else if (isSelected && !checkState.correct) cls = 'incorrect';
                }
                return (
                  <button
                    key={opt.idx}
                    type="button"
                    className={`apt-option-btn ${cls}`}
                    onClick={() => {
                      setSelectedByIdx((prev) => ({ ...prev, [currentIdx]: opt.idx }));
                      if (checkState?.checked) {
                        setCheckedByIdx((prev) => {
                          const next = { ...prev };
                          delete next[currentIdx];
                          return next;
                        });
                      }
                    }}
                  >
                    <span className="apt-option-letter">{opt.letter}</span>
                    <span>{renderMathAndCode(opt.text, true)}</span>
                  </button>
                );
              })}
            </div>

            {checkState?.checked && (
              <div className={`apt-feedback-box ${checkState.correct ? 'success' : 'error'}`}>
                <div className="apt-feedback-title" style={{ color: checkState.correct ? '#047857' : '#b91c1c' }}>
                  {checkState.correct ? <><FaCheckCircle /> Correct Answer!</> : <><FaTimesCircle /> Not quite — try again or review the explanation.</>}
                </div>
                {solutionText && (
                  <div style={{ lineHeight: 1.55 }}>{renderMathAndCode(solutionText)}</div>
                )}
              </div>
            )}
          </>
        ) : (
          (checkState?.checked || alreadySolved) && solutionText && (
            <div className="apt-feedback-box success">
              <div className="apt-feedback-title" style={{ color: '#047857' }}>
                <FaLightbulb /> Step-by-Step Solution
              </div>
              <div style={{ lineHeight: 1.6 }}>{renderMathAndCode(solutionText)}</div>
            </div>
          )
        )}

        <div className="apt-actions-footer">
          <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap' }}>
            {onBack && (
              <button type="button" className="apt-btn apt-btn-secondary" onClick={onBack}>
                <FaArrowLeft /> Lesson
              </button>
            )}
            <button
              type="button"
              className="apt-btn apt-btn-secondary"
              onClick={() => setCurrentIdx((p) => Math.max(0, p - 1))}
              disabled={currentIdx === 0}
            >
              Prev Question
            </button>
          </div>

          <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap' }}>
            {hasMcqOptions ? (
              <button
                type="button"
                className="apt-btn apt-btn-primary"
                onClick={handleCheckMcq}
                disabled={chosenIdx === undefined}
              >
                <FaCheckCircle /> Check Answer
              </button>
            ) : (
              <button
                type="button"
                className="apt-btn apt-btn-primary"
                onClick={handleRevealWorkedSolution}
              >
                <FaLightbulb /> {alreadySolved ? 'Marked Solved' : 'Reveal Solution & Mark Solved'}
              </button>
            )}

            {currentIdx < questions.length - 1 ? (
              <button
                type="button"
                className="apt-btn apt-btn-secondary"
                onClick={() => setCurrentIdx((p) => Math.min(questions.length - 1, p + 1))}
              >
                Next Question <FaArrowRight />
              </button>
            ) : onContinue && (
              <button
                type="button"
                className="apt-btn apt-btn-success"
                onClick={onContinue}
                disabled={!allSolved}
                title={allSolved ? 'Proceed to Practice Assessment' : 'Solve all practice questions first'}
              >
                Proceed to Practice Assessment <FaArrowRight />
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default CourseAptitudePracticeView;
