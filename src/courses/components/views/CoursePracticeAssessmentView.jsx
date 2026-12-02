import React from 'react';
import McqTimedRunner from './McqTimedRunner';

/**
 * Step 3 Topic Practice Assessment view (70% qualifying cutoff to complete topic and unlock next step / MSA).
 */
const CoursePracticeAssessmentView = ({
  topic,
  topicProgress,
  onAssessmentComplete,
  onContinue,
  onBack
}) => {
  const assessment = topic?.practiceAssessment || {};
  const questions = assessment.questions || [];
  const passingPercentage = assessment.passingPercentage || 70;
  const durationMinutes = assessment.durationMinutes || Math.max(10, Math.ceil(questions.length * 1.2));
  const isPreviouslyPassed = Boolean(topicProgress?.checkpoints?.practiceAssessmentPassed);

  return (
    <McqTimedRunner
      kicker="Step 3 • Topic Practice Assessment"
      title={assessment.title || `${topic?.title || 'Topic'} — Practice Assessment`}
      subtitle={`Score at least ${passingPercentage}% (${questions.length} questions) to pass this topic and advance.`}
      questions={questions}
      durationMinutes={durationMinutes}
      passingPercentage={passingPercentage}
      requirePassToComplete={true}
      previousBestScore={topicProgress?.practiceAssessmentScore}
      isPreviouslyPassed={isPreviouslyPassed}
      onComplete={(res) => onAssessmentComplete?.(res)}
      onContinue={onContinue}
      continueLabel="Continue"
      onBack={onBack}
      backLabel="Back to Practice"
    />
  );
};

export default CoursePracticeAssessmentView;
