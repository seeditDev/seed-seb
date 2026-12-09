/**
 * githubSyncHelpers.js — Pure helpers for SEED-IT GitHub Portfolio Sync
 *
 * Canonical metadata extraction, repo path sanitization, UTF-8 Base64 encoding,
 * solution headers, problem READMEs, and portfolio index generation.
 */

export const DEFAULT_REPO_NAME = 'seed-it-solutions';

const GENERIC_CATEGORIES = new Set([
  '',
  'general',
  'practice',
  'practice test',
  'practicetest',
  'custom',
  'course coding practice',
  'coding practice',
  'uncategorized',
  'coding',
]);

const DIFFICULTY_LABELS = {
  beginner: 'Beginner',
  easy: 'Easy',
  medium: 'Medium',
  hard: 'Hard',
};

const utf8Encoder = typeof TextEncoder !== 'undefined' ? new TextEncoder() : null;
const utf8Decoder = typeof TextDecoder !== 'undefined' ? new TextDecoder('utf-8', { fatal: false }) : null;

export function toBase64Utf8(str) {
  const input = str == null ? '' : String(str);
  if (utf8Encoder && typeof btoa === 'function') {
    const bytes = utf8Encoder.encode(input);
    const chunkSize = 0x8000;
    const chunks = [];
    for (let i = 0; i < bytes.length; i += chunkSize) {
      chunks.push(String.fromCharCode(...bytes.subarray(i, i + chunkSize)));
    }
    return btoa(chunks.join(''));
  }
  return '';
}

export function fromBase64Utf8(base64Str) {
  const clean = String(base64Str || '').replace(/\s+/g, '');
  if (!clean) return '';
  if (utf8Decoder && typeof atob === 'function') {
    const binary = atob(clean);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i++) {
      bytes[i] = binary.charCodeAt(i);
    }
    return utf8Decoder.decode(bytes);
  }
  return '';
}

export function slugify(str) {
  if (!str) return 'general';
  const slug = String(str)
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
  return slug || 'general';
}

/**
 * Sanitize a GitHub repository name while preserving valid repository characters:
 * letters (any case), digits, '.', '_', and '-'.
 */
export function sanitizeRepoName(repoName) {
  let clean = String(repoName || '').trim();
  if (!clean) return DEFAULT_REPO_NAME;
  // If user pasted a full github.com URL or owner/repo, extract trailing repo segment
  clean = clean
    .replace(/^https?:\/\/(?:www\.)?github\.com\/[^/]+\//i, '')
    .replace(/\.git$/i, '');
  if (clean.includes('/')) {
    const parts = clean.split('/').filter(Boolean);
    clean = parts[parts.length - 1] || '';
  }
  clean = clean
    .replace(/[^A-Za-z0-9._-]+/g, '-')
    .replace(/-{2,}/g, '-')
    .replace(/^[._-]+|[._-]+$/g, '');
  if (!clean || clean === '.' || clean === '..') {
    return DEFAULT_REPO_NAME;
  }
  return clean.slice(0, 100);
}

function stripControlChars(str) {
  let out = '';
  for (let i = 0; i < str.length; i++) {
    const code = str.charCodeAt(i);
    out += code < 32 || code === 127 ? '-' : str[i];
  }
  return out;
}

/**
 * Format a folder segment cleanly (e.g., "Dynamic Programming" -> "Dynamic-Programming").
 */
export function formatFolderSegment(str, fallback = 'General') {
  const clean = stripControlChars(String(str || '').trim())
    .replace(/[/\\:*?"<>|]+/g, '-')
    .replace(/\s+/g, '-')
    .replace(/-{2,}/g, '-')
    .replace(/^[.-]+|[.-]+$/g, '');
  return clean || fallback;
}

/**
 * Sanitize an ID segment while keeping readable case & dots (e.g., "Q0.143" -> "Q0.143").
 */
export function sanitizePathSegment(str, fallback = 'Q') {
  const clean = stripControlChars(String(str || '').trim())
    .replace(/[/\\:*?"<>|\s]+/g, '-')
    .replace(/-{2,}/g, '-')
    .replace(/^[.-]+|[.-]+$/g, '');
  return clean || fallback;
}

export function getLangExtension(lang) {
  const clean = String(lang || '').toLowerCase().trim();
  switch (clean) {
    case 'python':
    case 'python3':
    case 'py':
      return 'py';
    case 'cpp':
    case 'c++':
      return 'cpp';
    case 'c':
      return 'c';
    case 'java':
      return 'java';
    case 'javascript':
    case 'js':
      return 'js';
    case 'typescript':
    case 'ts':
      return 'ts';
    default:
      return 'txt';
  }
}

export function getSolutionFileName(lang) {
  const ext = getLangExtension(lang);
  if (ext === 'java') return 'Solution.java';
  return `solution.${ext}`;
}

export function normalizeDifficulty(diff, fallback = 'Medium') {
  const raw = String(diff || '').trim().toLowerCase();
  if (!raw) return fallback;
  return DIFFICULTY_LABELS[raw] || (String(diff).trim());
}

export function normalizeLevel(val, questionId = '') {
  if (val !== undefined && val !== null && val !== '') {
    const clean = String(val).trim();
    if (clean && clean.toLowerCase() !== 'pending' && clean.toLowerCase() !== 'null' && clean.toLowerCase() !== 'none') {
      const m = clean.match(/(\d+)/);
      if (m) return Number(m[1]);
    }
  }
  if (/^q0\.\d+/i.test(String(questionId || '').trim())) {
    return 1;
  }
  return null;
}

function pickNonEmpty(...candidates) {
  for (const c of candidates) {
    if (typeof c === 'string' && c.trim().length > 0) return c.trim();
  }
  return '';
}

function isGenericCategory(cat) {
  return GENERIC_CATEGORIES.has(String(cat || '').trim().toLowerCase());
}

function dedupeStrings(lists = []) {
  const seen = new Set();
  const out = [];
  for (const list of lists) {
    const arr = Array.isArray(list)
      ? list
      : typeof list === 'string' && list.trim()
        ? list.split(',').map((s) => s.trim())
        : [];
    for (const item of arr) {
      const val = String(item || '').trim();
      const lower = val.toLowerCase();
      if (!val || seen.has(lower)) continue;
      seen.add(lower);
      out.push(val);
    }
  }
  return out;
}

function normalizeTextList(val) {
  if (Array.isArray(val)) {
    return val.map((item) => String(item || '').trim()).filter(Boolean);
  }
  if (typeof val === 'string') {
    return val
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean);
  }
  return [];
}

function stripVideoTrailer(text) {
  if (!text) return '';
  return String(text)
    .split(/#+\s*(?:videoExplanations|Video\s+Explanation|Video\s+Tutorial|video-explanation)/i)[0]
    .trim();
}

/**
 * Extract canonical problem metadata across all SEED-IT question formats
 * (raw Question Bank JSON, normalizeQuestion() object, Course Coding Practice, Firestore docs).
 */
export function extractProblemMetadata(question = {}, fallback = {}) {
  const q = question && typeof question === 'object' ? question : {};
  const fb = fallback && typeof fallback === 'object' ? fallback : {};

  const questionId = pickNonEmpty(
    q.questionId,
    q.id,
    q.rawProblemId,
    q.problemId,
    fb.questionId,
    fb.id,
    'Q'
  );

  const title = pickNonEmpty(
    q.title,
    q.questionTitle,
    q.name,
    fb.title,
    fb.questionTitle,
    fb.name,
    questionId
  );

  const slug = pickNonEmpty(q.slug, fb.slug, '');

  const categoryCandidates = [
    q.metadata?.category,
    fb.metadata?.category,
    q.category,
    fb.category,
    q.trackCategory,
    q.topicName,
    fb.topicName,
  ];
  let category = '';
  for (const cand of categoryCandidates) {
    if (typeof cand === 'string' && cand.trim() && !isGenericCategory(cand)) {
      category = cand.trim();
      break;
    }
  }
  if (!category) {
    category = pickNonEmpty(q.metadata?.category, q.category, fb.metadata?.category, fb.category, 'General');
  }

  const rawDiff = pickNonEmpty(
    q.metadata?.difficulty,
    fb.metadata?.difficulty,
    q.difficulty,
    fb.difficulty
  );
  const difficulty = normalizeDifficulty(rawDiff, 'Medium');

  const level =
    normalizeLevel(q.level, questionId) ??
    normalizeLevel(q.metadata?.level, questionId) ??
    normalizeLevel(fb.level, questionId) ??
    normalizeLevel(fb.metadata?.level, questionId) ??
    normalizeLevel(null, questionId);

  const qbCategory = pickNonEmpty(
    q.metadata?.QBCategory,
    q.qbCategory,
    q.QBCategory,
    fb.metadata?.QBCategory,
    fb.qbCategory,
    fb.QBCategory,
    ''
  );

  const rawDesc = [
    q.content?.problemStatement,
    q.problemStatement,
    q.description,
    q.statement,
    fb.content?.problemStatement,
    fb.problemStatement,
    fb.description,
    fb.statement,
  ].find((d) => typeof d === 'string' && d.trim() && !d.trim().startsWith('Solution for '));

  const description = stripVideoTrailer(rawDesc) ||
    stripVideoTrailer(pickNonEmpty(q.description, fb.description)) ||
    'No problem statement provided.';

  const inputFormat = pickNonEmpty(q.content?.inputFormat, q.inputFormat, fb.content?.inputFormat, fb.inputFormat, '');
  const outputFormat = pickNonEmpty(q.content?.outputFormat, q.outputFormat, fb.content?.outputFormat, fb.outputFormat, '');
  const constraints = normalizeTextList(
    (Array.isArray(q.content?.constraints) && q.content.constraints.length > 0)
      ? q.content.constraints
      : (q.constraints ?? fb.content?.constraints ?? fb.constraints)
  );
  const notes = normalizeTextList(q.content?.notes ?? q.notes ?? fb.content?.notes ?? fb.notes);

  const rawSamples =
    (Array.isArray(q.content?.sampleTestCases) && q.content.sampleTestCases.length > 0 && q.content.sampleTestCases) ||
    (Array.isArray(q.sampleTestCases) && q.sampleTestCases.length > 0 && q.sampleTestCases) ||
    (Array.isArray(q.sampleTests) && q.sampleTests.length > 0 && q.sampleTests) ||
    (Array.isArray(q.testCases?.sample) && q.testCases.sample.length > 0 && q.testCases.sample) ||
    (Array.isArray(fb.sampleTestCases) && fb.sampleTestCases.length > 0 && fb.sampleTestCases) ||
    (Array.isArray(q.testCases) ? q.testCases.filter((tc) => !tc.hidden && !tc.isHidden) : []);

  const sampleTestCases = (Array.isArray(rawSamples) ? rawSamples : []).map((tc) => ({
    input: tc?.input ?? '',
    expected: tc?.output ?? tc?.expected ?? tc?.expectedOutput ?? tc?.expected_output ?? '',
    explanation: tc?.explanation || '',
  }));

  const topicTags = dedupeStrings([q.metadata?.topicTags, q.topicTags, fb.metadata?.topicTags, fb.topicTags]);
  const tags = dedupeStrings([
    q.metadata?.tags,
    q.tags,
    topicTags,
    fb.metadata?.tags,
    fb.tags,
  ]);
  if (tags.length === 0 && category) {
    tags.push(category);
  }
  const companyTags = dedupeStrings([
    q.metadata?.companyTags,
    q.companyTags,
    fb.metadata?.companyTags,
    fb.companyTags,
  ]);

  const isCourseProblem = Boolean(
    q.courseId || fb.courseId || q.track === 'course' || fb.track === 'course'
  );

  const timeLimitMs = q.judging?.timeLimitMs ?? q.timeLimitMs ?? fb.judging?.timeLimitMs ?? null;
  const memoryLimitMb = q.judging?.memoryLimitMb ?? q.memoryLimitMb ?? fb.judging?.memoryLimitMb ?? null;
  const timeComplexity = pickNonEmpty(q.complexityAnalysis?.time, q.solution?.timeComplexity, q.timeComplexity, '');
  const spaceComplexity = pickNonEmpty(q.complexityAnalysis?.space, q.solution?.spaceComplexity, q.spaceComplexity, '');

  return {
    questionId,
    title,
    slug,
    category,
    difficulty,
    level,
    qbCategory,
    description,
    inputFormat,
    outputFormat,
    constraints,
    notes,
    sampleTestCases,
    tags,
    topicTags,
    companyTags,
    isCourseProblem,
    timeLimitMs,
    memoryLimitMb,
    timeComplexity,
    spaceComplexity,
  };
}

/**
 * Compute canonical repository paths for a coding problem:
 *   Problems/Level-<N>/<Category>/<QId>-<title-slug>/README.md & solution.<ext>
 *   Problems/Topic-Practice/<Category>/<QId>-<title-slug>/... (when level is unassigned)
 *   Problems/Course-Practice/<Category>/<QId>-<title-slug>/... (for course-specific problems without level)
 */
export function buildProblemPaths(questionOrMeta, language = 'python3', fallback = {}) {
  const meta = extractProblemMetadata(questionOrMeta, fallback);
  const tierFolder = meta.level !== null && meta.level !== undefined
    ? `Level-${meta.level}`
    : (meta.isCourseProblem ? 'Course-Practice' : 'Topic-Practice');
  const categoryFolder = formatFolderSegment(meta.category, 'General');
  const idPart = sanitizePathSegment(meta.questionId, 'Q');
  const titleSlug = meta.title && meta.title.toLowerCase() !== meta.questionId.toLowerCase()
    ? slugify(meta.title)
    : '';
  const problemFolder = titleSlug && titleSlug !== slugify(idPart)
    ? `${idPart}-${titleSlug}`
    : idPart;
  const folderPath = `Problems/${tierFolder}/${categoryFolder}/${problemFolder}`;
  const fileName = getSolutionFileName(language);

  return {
    meta,
    tierFolder,
    categoryFolder,
    problemFolder,
    folderPath,
    fileName,
    solutionFilePath: `${folderPath}/${fileName}`,
    readmeFilePath: `${folderPath}/README.md`,
  };
}

export function formatSolutionCode(code, language, question, stats = {}) {
  const cleanCode = (code || '').trim();
  const meta = extractProblemMetadata(question);
  const dateStr = new Date().toISOString().split('T')[0];
  const langKey = String(language || 'python3').toLowerCase();
  const isPython = langKey.includes('py');

  const testsPassed = stats.testsPassed ?? stats.passedTests;
  const testsTotal = stats.totalTests ?? stats.testsTotal;
  const score = stats.score !== undefined ? `${stats.score}%` : '100%';
  const statsLine = testsPassed !== undefined && testsTotal !== undefined
    ? `Test Cases: ${testsPassed} / ${testsTotal} Passed (${score})`
    : `Score: ${score}`;

  const levelLine = meta.level !== null ? `Level: Level ${meta.level}` : 'Level: Topic Practice';
  const trackLine = meta.qbCategory ? `Track: ${meta.qbCategory}` : null;
  const tagsLine = meta.tags.length > 0 ? `Tags: ${meta.tags.join(', ')}` : null;

  const lines = [
    `Problem: ${meta.questionId} - ${meta.title}`,
    `Category: ${meta.category}`,
    `Difficulty: ${meta.difficulty}`,
    levelLine,
    ...(trackLine ? [trackLine] : []),
    ...(tagsLine ? [tagsLine] : []),
    `Platform: SEED-IT Platform (https://seed-it.com)`,
    `Date Solved: ${dateStr}`,
    `Language: ${language}`,
    statsLine,
  ];

  if (isPython) {
    return `"""\n${lines.join('\n')}\n"""\n\n${cleanCode}\n`;
  }

  return `/**\n${lines.map((l) => ` * ${l}`).join('\n')}\n */\n\n${cleanCode}\n`;
}

export function formatProblemReadme(question, fallback = {}) {
  const meta = extractProblemMetadata(question, fallback);

  let diffBadgeColor = 'orange';
  const diffLower = meta.difficulty.toLowerCase();
  if (diffLower === 'beginner') diffBadgeColor = 'brightgreen';
  else if (diffLower === 'easy') diffBadgeColor = 'green';
  else if (diffLower === 'hard') diffBadgeColor = 'red';

  const levelLabel = meta.level !== null ? `Level ${meta.level}` : 'Topic Practice';

  let md = `# [${meta.questionId}] ${meta.title}\n\n`;
  if (meta.level !== null) {
    md += `![Level](https://img.shields.io/badge/Level-${encodeURIComponent(String(meta.level))}-0f766e?style=flat-square) `;
  }
  md += `![Difficulty](https://img.shields.io/badge/Difficulty-${encodeURIComponent(meta.difficulty)}-${diffBadgeColor}?style=flat-square) `;
  md += `![Category](https://img.shields.io/badge/Category-${encodeURIComponent(meta.category)}-blue?style=flat-square) `;
  if (meta.qbCategory) {
    md += `![Track](https://img.shields.io/badge/Track-${encodeURIComponent(meta.qbCategory)}-6366f1?style=flat-square) `;
  }
  md += `![Platform](https://img.shields.io/badge/Platform-SEED--IT-4f46e5?style=flat-square)\n\n`;

  md += `| Field | Value |\n| :--- | :--- |\n`;
  md += `| **Question ID** | \`${meta.questionId}\` |\n`;
  md += `| **Level** | ${levelLabel} |\n`;
  md += `| **Category** | ${meta.category} |\n`;
  md += `| **Difficulty** | ${meta.difficulty} |\n`;
  if (meta.qbCategory) {
    md += `| **QB Track** | \`${meta.qbCategory}\` |\n`;
  }
  if (meta.timeLimitMs || meta.memoryLimitMb) {
    const limits = [
      meta.timeLimitMs ? `${meta.timeLimitMs} ms` : null,
      meta.memoryLimitMb ? `${meta.memoryLimitMb} MB` : null,
    ].filter(Boolean).join(' / ');
    md += `| **Limits** | ${limits} |\n`;
  }
  md += `\n`;

  md += `## Problem Statement\n\n${meta.description}\n\n`;

  if (meta.inputFormat) {
    md += `## Input Format\n\n${meta.inputFormat}\n\n`;
  }
  if (meta.outputFormat) {
    md += `## Output Format\n\n${meta.outputFormat}\n\n`;
  }

  if (meta.sampleTestCases.length > 0) {
    md += `## Examples\n\n`;
    meta.sampleTestCases.forEach((tc, idx) => {
      md += `### Example ${idx + 1}\n\n`;
      md += `**Input:**\n\`\`\`text\n${tc.input || '(None)'}\n\`\`\`\n\n`;
      md += `**Expected Output:**\n\`\`\`text\n${tc.expected || ''}\n\`\`\`\n\n`;
      if (tc.explanation) {
        md += `**Explanation:** ${tc.explanation}\n\n`;
      }
    });
  }

  if (meta.constraints.length > 0) {
    md += `## Constraints\n\n`;
    meta.constraints.forEach((c) => {
      md += `- \`${c}\`\n`;
    });
    md += `\n`;
  }

  if (meta.notes.length > 0) {
    md += `## Notes\n\n`;
    meta.notes.forEach((n) => {
      md += `- ${n}\n`;
    });
    md += `\n`;
  }

  if (meta.timeComplexity || meta.spaceComplexity) {
    md += `## Target Complexity\n\n`;
    if (meta.timeComplexity) md += `- **Time Complexity:** \`${meta.timeComplexity}\`\n`;
    if (meta.spaceComplexity) md += `- **Space Complexity:** \`${meta.spaceComplexity}\`\n`;
    md += `\n`;
  }

  if (meta.tags.length > 0) {
    md += `## Tags\n\n`;
    meta.tags.forEach((t) => {
      md += `\`${t}\` `;
    });
    md += `\n\n`;
  }

  if (meta.companyTags.length > 0) {
    const shownCompanies = meta.companyTags.slice(0, 15);
    const remaining = meta.companyTags.length - shownCompanies.length;
    md += `## Asked By Companies\n\n`;
    md += shownCompanies.map((c) => `\`${c}\``).join(' ');
    if (remaining > 0) {
      md += ` *+${remaining} more*`;
    }
    md += `\n\n`;
  }

  md += `---\n*Solved on [SEED-IT Platform](https://seed-it.com).*\n`;
  return md;
}

export function formatProjectReadme(project) {
  const pTitle = project.title || 'React Project';
  const pCat = project.category || 'React Development';
  const pDesc = project.description || 'Guided project completed in SEED Learning Lab.';
  const skills = project.skills || [];
  const files = project.files || [];

  let md = `# ${pTitle}\n\n`;
  md += `![Category](https://img.shields.io/badge/Track-${encodeURIComponent(pCat)}-blue?style=flat-square) `;
  md += `![Status](https://img.shields.io/badge/Milestones-Completed-brightgreen?style=flat-square) `;
  md += `![Verified](https://img.shields.io/badge/SEED--Learning--Lab-Verified-purple?style=flat-square)\n\n`;
  md += `## Project Overview\n\n${pDesc}\n\n`;

  if (skills.length > 0) {
    md += `## Key Technologies & Concepts\n\n`;
    skills.forEach((s) => {
      md += `- \`${s}\`\n`;
    });
    md += `\n`;
  }

  md += `## Project Structure\n\n\`\`\`text\n`;
  files.forEach((f) => {
    md += `${f.path}\n`;
  });
  md += `\`\`\`\n\n`;

  md += `## Running Locally\n\n`;
  md += `To run this project on your local workstation:\n\n`;
  md += `\`\`\`bash\n# 1. Install dependencies\nnpm install\n\n# 2. Start dev server\nnpm run dev\n\`\`\`\n\n`;
  md += `---\n*Crafted in the [SEED Learning Lab](https://seed-it.com).*\n`;

  return md;
}

function getLevelDisplay(p) {
  if (p?.level !== undefined && p?.level !== null && p?.level !== '') {
    return `Level ${p.level}`;
  }
  return p?.isCourseProblem ? 'Course Practice' : 'Topic Practice';
}

function getLevelSortKey(label) {
  const m = String(label || '').match(/^Level\s+(\d+)$/i);
  if (m) return Number(m[1]);
  if (label === 'Course Practice') return 98;
  return 99;
}

export function generateRootReadme(manifest) {
  const problems = Object.values(manifest.problems || {}).sort(
    (a, b) => new Date(b.lastSolvedAt || 0).getTime() - new Date(a.lastSolvedAt || 0).getTime()
  );
  const projects = Object.values(manifest.projects || {}).sort(
    (a, b) => new Date(b.completedAt || 0).getTime() - new Date(a.completedAt || 0).getTime()
  );

  const total = problems.length;
  let beginner = 0;
  let easy = 0;
  let medium = 0;
  let hard = 0;
  const langCounts = {};
  const levelCategoryMap = {};
  const levelCounts = {};

  problems.forEach((p) => {
    const diff = String(p.difficulty || 'Medium').trim().toLowerCase();
    if (diff === 'beginner') beginner++;
    else if (diff === 'easy') easy++;
    else if (diff === 'hard') hard++;
    else medium++;

    (p.languages || []).forEach((l) => {
      const normL = String(l).toLowerCase();
      langCounts[normL] = (langCounts[normL] || 0) + 1;
    });

    const lvlLabel = getLevelDisplay(p);
    levelCounts[lvlLabel] = (levelCounts[lvlLabel] || 0) + 1;
    if (!levelCategoryMap[lvlLabel]) levelCategoryMap[lvlLabel] = {};
    const cat = p.category || 'General';
    if (!levelCategoryMap[lvlLabel][cat]) levelCategoryMap[lvlLabel][cat] = [];
    levelCategoryMap[lvlLabel][cat].push(p);
  });

  let md = `# SEED-IT Problem Solving Portfolio\n\n`;
  md += `Automated problem solving portfolio & level-by-level algorithmic tracks synced from [SEED-IT Platform](https://seed-it.com).\n\n`;

  md += `## Progress & Statistics\n\n`;
  md += `![Total Solved](https://img.shields.io/badge/Solved-${total}%20Problems-blue?style=for-the-badge) `;
  if (projects.length > 0) {
    md += `![Projects Built](https://img.shields.io/badge/Projects-${projects.length}%20Built-purple?style=for-the-badge) `;
  }
  md += `![Beginner](https://img.shields.io/badge/Beginner-${beginner}-brightgreen?style=for-the-badge) `;
  md += `![Easy](https://img.shields.io/badge/Easy-${easy}-green?style=for-the-badge) `;
  md += `![Medium](https://img.shields.io/badge/Medium-${medium}-orange?style=for-the-badge) `;
  md += `![Hard](https://img.shields.io/badge/Hard-${hard}-red?style=for-the-badge)\n\n`;

  const sortedLevels = Object.keys(levelCounts).sort((a, b) => getLevelSortKey(a) - getLevelSortKey(b));
  if (sortedLevels.length > 0) {
    md += `## Progress by Level\n\n`;
    md += `| Level / Track | Solved Problems | Categories Covered |\n`;
    md += `| :--- | :---: | :--- |\n`;
    sortedLevels.forEach((lvl) => {
      const cats = Object.keys(levelCategoryMap[lvl] || {}).sort().join(', ');
      md += `| **${lvl}** | ${levelCounts[lvl]} | ${cats || 'General'} |\n`;
    });
    md += `\n`;
  }

  if (projects.length > 0) {
    md += `## Full-Stack & Frontend Capstone Projects\n\n`;
    md += `| Project | Track | Skills & Technologies | Status | Repository Folder |\n`;
    md += `| :--- | :--- | :--- | :---: | :---: |\n`;
    projects.forEach((proj) => {
      const skillsBadge = (proj.skills || []).map((s) => `\`${s}\``).join(' ');
      md += `| **${proj.title}** | ${proj.category || 'React'} | ${skillsBadge || 'Full-Stack'} | Completed | [Explore](./${proj.folderPath}) |\n`;
    });
    md += `\n`;
  }

  if (Object.keys(langCounts).length > 0) {
    md += `### Languages Breakdown\n\n`;
    Object.entries(langCounts)
      .sort((a, b) => b[1] - a[1])
      .forEach(([lang, cnt]) => {
        md += `- **${lang.toUpperCase()}**: ${cnt} solution${cnt > 1 ? 's' : ''}\n`;
      });
    md += `\n`;
  }

  md += `## Recent Activity\n\n`;
  md += `| Date | Problem | Level | Category | Difficulty | Languages | Solution |\n`;
  md += `| :--- | :--- | :---: | :--- | :---: | :---: | :---: |\n`;

  const recent = problems.slice(0, 25);
  if (recent.length === 0) {
    md += `| — | *No problems synced yet* | — | — | — | — | — |\n`;
  } else {
    recent.forEach((p) => {
      const dStr = p.lastSolvedAt ? String(p.lastSolvedAt).split('T')[0] : '—';
      const langs = (p.languages || []).join(', ');
      const lvl = getLevelDisplay(p);
      md += `| ${dStr} | [${p.questionId} - ${p.title}](./${p.folderPath}) | ${lvl} | ${p.category || 'General'} | \`${p.difficulty || 'Medium'}\` | ${langs} | [View](./${p.folderPath}) |\n`;
    });
  }
  md += `\n`;

  md += `## Problem Index by Level & Category\n\n`;
  sortedLevels.forEach((lvl) => {
    const catMap = levelCategoryMap[lvl] || {};
    const totalInLvl = levelCounts[lvl] || 0;
    md += `<details open>\n<summary><b>${lvl} (${totalInLvl} Problem${totalInLvl > 1 ? 's' : ''})</b></summary>\n\n`;
    Object.keys(catMap)
      .sort()
      .forEach((cat) => {
        const list = [...catMap[cat]].sort((a, b) =>
          String(a.questionId || '').localeCompare(String(b.questionId || ''), undefined, { numeric: true })
        );
        md += `#### ${cat} (${list.length})\n\n`;
        list.forEach((p) => {
          const langs = (p.languages || []).join(', ');
          md += `- [${p.questionId} - ${p.title}](./${p.folderPath}) — \`${p.difficulty || 'Medium'}\`${langs ? ` (${langs})` : ''}\n`;
        });
        md += `\n`;
      });
    md += `</details>\n\n`;
  });

  md += `---\n*Maintained automatically by SEED-IT GitHub Sync.*\n`;
  return md;
}
