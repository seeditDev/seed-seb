import React, { useState, useMemo, useEffect } from 'react';
import {
  FaCheckCircle,
  FaPlay,
  FaRedo,
  FaTrophy,
  FaLock,
  FaArrowRight
} from 'react-icons/fa';
import McqTimedRunner from './McqTimedRunner';
import '../../styles/AptitudeCourseViews.css';

const TIER_ORDER = [
  { key: 'Easy', label: 'Easy Level Papers', badgeClass: 'easy' },
  { key: 'Medium', label: 'Medium Level Papers', badgeClass: 'medium' },
  { key: 'Hard', label: 'Hard Level Papers', badgeClass: 'hard' },
  { key: 'Mixed', label: 'All-Level Mixed Papers', badgeClass: '' }
];

/**
 * Practice Papers module view: displays 20 tests (5 Easy, 5 Medium, 5 Hard, 5 Mixed) x 30 Qs each,
 * lazy-loads each test JSON when launched, and unlocks the Module MSA once all 20 tests are finished.
 */
const CoursePracticePapersView = ({
  topic,
  module,
  topicProgress,
  onTestCompleted,
  onLaunchMSA
}) => {
  const practiceTests = useMemo(() => topic?.practiceTests || [], [topic]);
  const [activeTest, setActiveTest] = useState(null);
  const [loadedQuestions, setLoadedQuestions] = useState([]);
  const [loadingTestId, setLoadingTestId] = useState(null);
  const [loadError, setLoadError] = useState('');

  useEffect(() => {
    setActiveTest(null);
    setLoadedQuestions([]);
    setLoadingTestId(null);
    setLoadError('');
  }, [topic?.topicId, module?.moduleId]);

  const completedSet = useMemo(
    () => new Set(topicProgress?.solvedProblems || []),
    [topicProgress?.solvedProblems]
  );
  const scoreMap = topicProgress?.practiceTestScores || {};
  const completedCount = useMemo(
    () => practiceTests.filter((t) => completedSet.has(t.testId)).length,
    [practiceTests, completedSet]
  );
  const allTestsCompleted = practiceTests.length > 0 && completedCount >= practiceTests.length;

  const groupedTests = useMemo(() => {
    return TIER_ORDER.map((tier) => ({
      ...tier,
      tests: practiceTests.filter(
        (t) => String(t.difficulty || '').toLowerCase() === tier.key.toLowerCase()
      )
    })).filter((g) => g.tests.length > 0);
  }, [practiceTests]);

  const handleOpenTest = async (test) => {
    setLoadError('');
    if (Array.isArray(test.questions) && test.questions.length > 0) {
      setLoadedQuestions(test.questions);
      setActiveTest(test);
      return;
    }

    if (!test.questionsFile) {
      setLoadError(`Test file path is missing for ${test.title || test.testId}.`);
      return;
    }

    setLoadingTestId(test.testId);
    try {
      const resp = await fetch(test.questionsFile);
      if (!resp.ok) {
        throw new Error(`HTTP ${resp.status} while loading ${test.questionsFile}`);
      }
      const payload = await resp.json();
      const qs = Array.isArray(payload) ? payload : (payload.questions || []);
      if (qs.length === 0) {
        throw new Error(`No questions found inside ${test.questionsFile}`);
      }
      setLoadedQuestions(qs);
      setActiveTest(test);
    } catch (err) {
      setLoadError(err?.message || 'Failed to load practice test paper.');
    } finally {
      setLoadingTestId(null);
    }
  };

  if (activeTest) {
    const prevScore = scoreMap[activeTest.testId]?.scorePct;
    return (
      <McqTimedRunner
        kicker={`${module?.title || topic?.title || 'Topic'} • ${activeTest.difficulty} Tier`}
        title={activeTest.title || activeTest.testId}
        subtitle={`30 Questions • Timed Aptitude Test Paper`}
        questions={loadedQuestions}
        durationMinutes={activeTest.durationMinutes || 30}
        passingPercentage={60}
        requirePassToComplete={false}
        previousBestScore={typeof prevScore === 'number' ? prevScore : null}
        isPreviouslyPassed={completedSet.has(activeTest.testId)}
        onComplete={(res) => onTestCompleted?.(activeTest.testId, res)}
        onContinue={() => setActiveTest(null)}
        continueLabel={`Back to All ${practiceTests.length} Tests`}
        onBack={() => setActiveTest(null)}
        backLabel="All Papers"
      />
    );
  }

  return (
    <div className="apt-view-shell">
      <div className="apt-header-card">
        <div className="apt-header-title-group">
          <span className="apt-kicker">Aptitude Practice Papers • Topic Arena</span>
          <h3 className="apt-title">{module?.title || topic?.title || 'Topic Practice Papers'}</h3>
          <p className="apt-subtitle">
            Complete all {practiceTests.length} practice papers (30 questions each across Easy, Medium, Hard, and Mixed tiers) to unlock the Module MSA (90% cutoff).
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
          <span className={`apt-progress-pill ${allTestsCompleted ? 'done' : ''}`}>
            <FaCheckCircle /> {completedCount} / {practiceTests.length} Tests Completed
          </span>
          {onLaunchMSA && (
            <button
              type="button"
              className={`apt-btn ${allTestsCompleted ? 'apt-btn-success' : 'apt-btn-secondary'}`}
              disabled={!allTestsCompleted}
              onClick={onLaunchMSA}
            >
              {allTestsCompleted ? <FaTrophy /> : <FaLock />}
              <span>Take Module MSA (90%)</span>
              {allTestsCompleted && <FaArrowRight />}
            </button>
          )}
        </div>
      </div>

      {loadError && (
        <div className="apt-feedback-box error" style={{ marginBottom: '1rem' }}>
          <strong>Unable to open test paper:</strong> {loadError}
        </div>
      )}

      <div className="apt-tiers-stack">
        {groupedTests.map((group) => {
          const groupDoneCount = group.tests.filter((t) => completedSet.has(t.testId)).length;
          return (
            <div key={group.key} className="apt-tier-section">
              <div className="apt-tier-header">
                <h4 className="apt-tier-title">{group.label}</h4>
                <span className={`apt-tag ${group.badgeClass}`}>
                  {groupDoneCount} / {group.tests.length} Completed
                </span>
              </div>

              <div className="apt-papers-grid">
                {group.tests.map((test) => {
                  const isDone = completedSet.has(test.testId);
                  const best = scoreMap[test.testId];
                  const isLoading = loadingTestId === test.testId;
                  return (
                    <div key={test.testId} className={`apt-paper-card ${isDone ? 'completed' : ''}`}>
                      <div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.4rem', marginBottom: '0.35rem' }}>
                          <span className="apt-paper-title">{test.title}</span>
                          {isDone && <FaCheckCircle color="#059669" />}
                        </div>
                        <div className="apt-paper-meta">
                          {test.questionCount || 30} Questions • {test.durationMinutes || 30} mins
                        </div>
                        {typeof best?.scorePct === 'number' && (
                          <div className="apt-paper-meta" style={{ marginTop: '0.25rem', color: '#047857', fontWeight: 600 }}>
                            Best: {best.scorePct}% ({best.correctCount}/{best.totalCount})
                          </div>
                        )}
                      </div>

                      <button
                        type="button"
                        className={`apt-btn ${isDone ? 'apt-btn-secondary' : 'apt-btn-primary'}`}
                        onClick={() => handleOpenTest(test)}
                        disabled={isLoading}
                        style={{ justifyContent: 'center', width: '100%' }}
                      >
                        {isLoading ? 'Loading...' : isDone ? <><FaRedo /> Retake Paper</> : <><FaPlay /> Start Test</>}
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default CoursePracticePapersView;
