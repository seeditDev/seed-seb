/**
 * githubSync.test.mjs
 * Automated unit & Question Bank schema verification tests for SEED-IT GitHub Sync.
 */

import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import assert from 'assert';
import {
  DEFAULT_REPO_NAME,
  toBase64Utf8,
  fromBase64Utf8,
  sanitizeRepoName,
  extractProblemMetadata,
  buildProblemPaths,
  formatSolutionCode,
  formatProblemReadme,
  generateRootReadme,
} from '../utils/githubSyncHelpers.js';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const questionsDir = path.resolve(__dirname, '../../public/seed-contents/coding/questions');

const loadQuestionJson = (id) => {
  const filePath = path.join(questionsDir, `${id}.json`);
  return JSON.parse(fs.readFileSync(filePath, 'utf8'));
};

// 1. Canonical Q0.143 metadata + Level 1 + Arrays + Beginner extraction
{
  const q0143 = loadQuestionJson('Q0.143');
  const meta = extractProblemMetadata(q0143);
  assert.strictEqual(meta.questionId, 'Q0.143');
  assert.strictEqual(meta.title, 'Read and Print Array Elements');
  assert.strictEqual(meta.category, 'Arrays');
  assert.strictEqual(meta.difficulty, 'Beginner');
  assert.strictEqual(meta.level, 1);
  assert.strictEqual(meta.qbCategory, 'CCD');
  assert.deepStrictEqual(meta.tags, ['.c', 'programming']);
  assert.strictEqual(meta.inputFormat, 'Number of elements followed by array as input elements');
  assert.strictEqual(meta.outputFormat, 'Print the array elements');
  assert.strictEqual(meta.constraints.length, 2);
  assert.strictEqual(meta.sampleTestCases.length, 2);
  assert.strictEqual(meta.sampleTestCases[0].expected, '1 2 3 4 5 6 7 8 9 10');

  const paths = buildProblemPaths(q0143, 'c');
  assert.strictEqual(
    paths.folderPath,
    'Problems/Level-1/Arrays/Q0.143-read-and-print-array-elements'
  );
  assert.strictEqual(
    paths.solutionFilePath,
    'Problems/Level-1/Arrays/Q0.143-read-and-print-array-elements/solution.c'
  );
  assert.strictEqual(
    paths.readmeFilePath,
    'Problems/Level-1/Arrays/Q0.143-read-and-print-array-elements/README.md'
  );
}

// 2. Canonical Q1 (Level 2, LCD, companyTags + topicTags) + Java filename
{
  const q1 = loadQuestionJson('Q1');
  const paths = buildProblemPaths(q1, 'java');
  assert.strictEqual(paths.meta.level, 2);
  assert.strictEqual(paths.meta.category, 'Arrays');
  assert.strictEqual(paths.meta.difficulty, 'Easy');
  assert.strictEqual(paths.meta.qbCategory, 'LCD');
  assert(paths.folderPath.startsWith('Problems/Level-2/Arrays/Q1-'));
  assert(paths.solutionFilePath.endsWith('/Solution.java'));
}

// 3. Canonical Q1001 (level: null -> Topic-Practice, Hard)
{
  const q1001 = loadQuestionJson('Q1001');
  const paths = buildProblemPaths(q1001, 'cpp');
  assert.strictEqual(paths.meta.level, null);
  assert.strictEqual(paths.meta.category, 'Arrays');
  assert.strictEqual(paths.meta.difficulty, 'Hard');
  assert.strictEqual(paths.tierFolder, 'Topic-Practice');
  assert(paths.folderPath.startsWith('Problems/Topic-Practice/Arrays/Q1001-'));
  assert(paths.solutionFilePath.endsWith('/solution.cpp'));
}

// 4. Generic fallback placeholders must NEVER overwrite real nested metadata
{
  const q0143 = loadQuestionJson('Q0.143');
  const meta = extractProblemMetadata(
    {
      ...q0143,
      category: 'Practice',
      difficulty: 'Medium',
    },
    {
      category: 'General',
      difficulty: 'Easy',
      description: 'Solution for Q0.143.',
    }
  );
  assert.strictEqual(meta.category, 'Arrays');
  assert.strictEqual(meta.difficulty, 'Beginner');
  assert.strictEqual(meta.level, 1);
  assert(meta.description.includes('accept the array'));
}

// 5. Course-specific question fallback routes cleanly under Course-Practice/<Category>
{
  const paths = buildProblemPaths(
    {
      id: 'C_PTR_01',
      title: 'Swap Using Pointers',
      category: 'Pointers',
      difficulty: 'Easy',
      track: 'course',
      description: 'Swap two numbers using pointer dereferencing.',
    },
    'c'
  );
  assert.strictEqual(
    paths.folderPath,
    'Problems/Course-Practice/Pointers/C_PTR_01-swap-using-pointers'
  );
}

// 6. sanitizeRepoName preserves valid GitHub characters and cleans URLs/spaces
{
  assert.strictEqual(sanitizeRepoName(''), DEFAULT_REPO_NAME);
  assert.strictEqual(sanitizeRepoName('SEED_Solutions'), 'SEED_Solutions');
  assert.strictEqual(sanitizeRepoName('my.dsa-repo'), 'my.dsa-repo');
  assert.strictEqual(sanitizeRepoName('my dsa solutions'), 'my-dsa-solutions');
  assert.strictEqual(
    sanitizeRepoName('https://github.com/alice/My_Repo.git'),
    'My_Repo'
  );
}

// 7. UTF-8 Base64 roundtrip handles emojis, unicode, and large buffers cleanly
{
  const largeUnicode = '⚡ SEED-IT Portfolio — arrays αβγ\n'.repeat(2500);
  const encoded = toBase64Utf8(largeUnicode);
  const decoded = fromBase64Utf8(encoded);
  assert.strictEqual(decoded, largeUnicode);
}

// 8. Formatters include accurate Level, Category, Difficulty, I/O format, and Stats
{
  const q0143 = loadQuestionJson('Q0.143');
  const headerPy = formatSolutionCode('print("ok")', 'python3', q0143, {
    testsPassed: 30,
    totalTests: 30,
    score: 100,
  });
  assert(headerPy.includes('Category: Arrays'));
  assert(headerPy.includes('Difficulty: Beginner'));
  assert(headerPy.includes('Level: Level 1'));
  assert(headerPy.includes('Track: CCD'));
  assert(headerPy.includes('Test Cases: 30 / 30 Passed (100%)'));

  const probReadme = formatProblemReadme(q0143);
  assert(probReadme.includes('# [Q0.143] Read and Print Array Elements'));
  assert(probReadme.includes('| **Level** | Level 1 |'));
  assert(probReadme.includes('| **Category** | Arrays |'));
  assert(probReadme.includes('| **Difficulty** | Beginner |'));
  assert(probReadme.includes('## Input Format'));
  assert(probReadme.includes('## Output Format'));
  assert(probReadme.includes('1 2 3 4 5 6 7 8 9 10'));

  const rootReadme = generateRootReadme({
    version: '2.0.0',
    problems: {
      'Q0.143': {
        questionId: 'Q0.143',
        title: 'Read and Print Array Elements',
        category: 'Arrays',
        difficulty: 'Beginner',
        level: 1,
        folderPath: 'Problems/Level-1/Arrays/Q0.143-read-and-print-array-elements',
        languages: ['c'],
        lastSolvedAt: '2026-12-09T10:00:00.000Z',
      },
      'Q1001': {
        questionId: 'Q1001',
        title: 'Grid Illumination',
        category: 'Arrays',
        difficulty: 'Hard',
        level: null,
        folderPath: 'Problems/Topic-Practice/Arrays/Q1001-grid-illumination',
        languages: ['cpp'],
        lastSolvedAt: '2026-12-09T11:00:00.000Z',
      },
    },
    projects: {},
  });
  assert(rootReadme.includes('Beginner-1'));
  assert(rootReadme.includes('Hard-1'));
  assert(rootReadme.includes('| **Level 1** | 1 | Arrays |'));
  assert(rootReadme.includes('| **Topic Practice** | 1 | Arrays |'));
  assert(rootReadme.includes('| 2026-12-09 | [Q0.143 - Read and Print Array Elements](./Problems/Level-1/Arrays/Q0.143-read-and-print-array-elements) | Level 1 | Arrays | `Beginner` |'));
}

console.log('[GitHubSyncTest] ALL 8 TEST BLOCKS PASSED');
