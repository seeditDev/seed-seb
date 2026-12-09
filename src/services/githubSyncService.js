/**
 * githubSyncService.js — SEED-IT GitHub Sync Engine
 *
 * One-way synchronization of solved coding problems and capstone projects to
 * the student's GitHub repository with canonical problem metadata, level/category
 * hierarchy, and atomic multi-file commits.
 *
 * Hierarchy:
 *   <repo-name>/
 *   ├── README.md                                  # Portfolio summary, stats, level progress, index
 *   ├── .seed-tracker.json                         # v2.0.0 sync manifest
 *   └── Problems/
 *       ├── Level-1/ ... Level-7/
 *       │   └── <Category>/
 *       │       └── <QId>-<title-slug>/
 *       │           ├── README.md                  # Problem statement, I/O, examples, constraints, tags
 *       │           └── solution.<ext>             # Solution source code with metadata header
 *       └── Topic-Practice/ (or Course-Practice/)
 *           └── <Category>/
 *               └── <QId>-<title-slug>/...
 */

import { db, auth } from '../lib/firebase-config.js';
import { collection, getDocs, doc, getDoc, setDoc, serverTimestamp } from 'firebase/firestore';
import { GithubAuthProvider, linkWithPopup, signInWithPopup, reauthenticateWithPopup } from 'firebase/auth';
import {
  DEFAULT_REPO_NAME,
  toBase64Utf8,
  fromBase64Utf8,
  slugify,
  sanitizeRepoName,
  getLangExtension,
  getSolutionFileName,
  extractProblemMetadata,
  buildProblemPaths,
  formatSolutionCode,
  formatProblemReadme,
  formatProjectReadme,
  generateRootReadme,
} from '../utils/githubSyncHelpers.js';

export {
  DEFAULT_REPO_NAME,
  slugify,
  sanitizeRepoName,
  getLangExtension,
  getSolutionFileName,
  extractProblemMetadata,
  buildProblemPaths,
  formatSolutionCode,
  formatProblemReadme,
  formatProjectReadme,
  generateRootReadme,
};

// ─────────────────────────────────────────────────────────────────────────────
// Configuration Keys & Storage Helpers
// ─────────────────────────────────────────────────────────────────────────────

const STORAGE_KEYS = {
  PAT: 'seed_github_pat',
  USERNAME: 'seed_github_username',
  NAME: 'seed_github_name',
  EMAIL: 'seed_github_email',
  AVATAR: 'seed_github_avatar',
  REPO: 'seed_github_repo',
  IS_PRIVATE: 'seed_github_is_private',
  AUTO_SYNC: 'seed_github_auto_sync',
  LAST_SYNC: 'seed_github_last_sync',
  LAST_SYNC_REPO: 'seed_github_last_sync_repo',
  AUTH_METHOD: 'seed_github_auth_method',
};

export function getGitHubConfig() {
  const token = localStorage.getItem(STORAGE_KEYS.PAT) || '';
  const username = localStorage.getItem(STORAGE_KEYS.USERNAME) || '';
  const rawRepo = localStorage.getItem(STORAGE_KEYS.REPO) || DEFAULT_REPO_NAME;
  const repo = sanitizeRepoName(rawRepo);
  const autoSync = localStorage.getItem(STORAGE_KEYS.AUTO_SYNC) !== 'false';
  const name = localStorage.getItem(STORAGE_KEYS.NAME) || username;
  const email = localStorage.getItem(STORAGE_KEYS.EMAIL) || '';
  const avatar = localStorage.getItem(STORAGE_KEYS.AVATAR) || '';
  const isPrivate = localStorage.getItem(STORAGE_KEYS.IS_PRIVATE) === 'true';
  const authMethod = localStorage.getItem(STORAGE_KEYS.AUTH_METHOD) || 'pat';
  const lastSyncedAt = localStorage.getItem(STORAGE_KEYS.LAST_SYNC) || '';
  const lastSyncedRepo = localStorage.getItem(STORAGE_KEYS.LAST_SYNC_REPO) || '';

  return {
    token,
    username,
    name,
    email,
    avatar,
    repo,
    autoSync,
    isPrivate,
    authMethod,
    lastSyncedAt,
    lastSyncedRepo,
    isConnected: Boolean(token && username),
  };
}

export function saveGitHubConfig(config) {
  if (config.token !== undefined) localStorage.setItem(STORAGE_KEYS.PAT, String(config.token).trim());
  if (config.username !== undefined) localStorage.setItem(STORAGE_KEYS.USERNAME, String(config.username).trim());
  if (config.name !== undefined) localStorage.setItem(STORAGE_KEYS.NAME, String(config.name).trim());
  if (config.email !== undefined) localStorage.setItem(STORAGE_KEYS.EMAIL, String(config.email).trim());
  if (config.avatar !== undefined) localStorage.setItem(STORAGE_KEYS.AVATAR, String(config.avatar).trim());
  if (config.repo !== undefined) localStorage.setItem(STORAGE_KEYS.REPO, sanitizeRepoName(config.repo));
  if (config.autoSync !== undefined) localStorage.setItem(STORAGE_KEYS.AUTO_SYNC, String(config.autoSync));
  if (config.isPrivate !== undefined) localStorage.setItem(STORAGE_KEYS.IS_PRIVATE, String(Boolean(config.isPrivate)));
  if (config.authMethod !== undefined) localStorage.setItem(STORAGE_KEYS.AUTH_METHOD, String(config.authMethod));
  if (config.lastSyncedAt !== undefined) {
    if (config.lastSyncedAt) localStorage.setItem(STORAGE_KEYS.LAST_SYNC, String(config.lastSyncedAt));
    else localStorage.removeItem(STORAGE_KEYS.LAST_SYNC);
  }
  if (config.lastSyncedRepo !== undefined) {
    if (config.lastSyncedRepo) localStorage.setItem(STORAGE_KEYS.LAST_SYNC_REPO, String(config.lastSyncedRepo));
    else localStorage.removeItem(STORAGE_KEYS.LAST_SYNC_REPO);
  }
}

export function clearGitHubConfig() {
  Object.values(STORAGE_KEYS).forEach((key) => localStorage.removeItem(key));
}

async function recordSyncSuccess(uid, repoName, extra = {}) {
  const nowIso = new Date().toISOString();
  const cleanRepo = sanitizeRepoName(repoName);
  saveGitHubConfig({ lastSyncedAt: nowIso, lastSyncedRepo: cleanRepo });
  const targetUid = uid || auth?.currentUser?.uid;
  if (!targetUid) return;
  try {
    await setDoc(
      doc(db, 'users', targetUid, 'settings', 'githubSync'),
      {
        lastSyncedAt: nowIso,
        lastSyncedRepo: cleanRepo,
        ...extra,
        updatedAt: serverTimestamp(),
      },
      { merge: true }
    );
  } catch (err) {
    console.warn('[githubSyncService] Could not record lastSyncedAt:', err);
  }
}

/**
 * Loads the user's private GitHub Sync settings from Firestore (users/{uid}/settings/githubSync).
 */
export async function fetchGitHubConfigFromFirestore(uid) {
  if (!uid) return getGitHubConfig();
  try {
    const snap = await getDoc(doc(db, 'users', uid, 'settings', 'githubSync'));
    if (snap.exists()) {
      const d = snap.data() || {};
      const config = {
        token: (d.token || '').trim(),
        username: (d.username || '').trim(),
        name: (d.name || '').trim(),
        email: (d.email || '').trim(),
        avatar: d.avatarUrl || d.avatar || '',
        repo: sanitizeRepoName(d.repo || DEFAULT_REPO_NAME),
        autoSync: d.autoSync !== false,
        isPrivate: Boolean(d.isPrivate),
        authMethod: d.authMethod || 'pat',
        lastSyncedAt: typeof d.lastSyncedAt === 'string' ? d.lastSyncedAt : (localStorage.getItem(STORAGE_KEYS.LAST_SYNC) || ''),
        lastSyncedRepo: d.lastSyncedRepo || (localStorage.getItem(STORAGE_KEYS.LAST_SYNC_REPO) || ''),
        isConnected: Boolean(d.token && d.username),
      };
      saveGitHubConfig(config);
      return config;
    }
  } catch (err) {
    console.warn('[githubSyncService] Could not read githubSync from Firestore:', err);
  }
  return getGitHubConfig();
}

/**
 * Persists the user's GitHub Sync settings to their private Firestore document (users/{uid}/settings/githubSync).
 */
export async function saveGitHubConfigToFirestore(uid, config) {
  const normalized = {
    ...config,
    repo: sanitizeRepoName(config.repo || DEFAULT_REPO_NAME),
  };
  saveGitHubConfig(normalized);
  if (!uid) return;
  try {
    await setDoc(
      doc(db, 'users', uid, 'settings', 'githubSync'),
      {
        token: normalized.token || '',
        username: normalized.username || '',
        name: normalized.name || '',
        email: normalized.email || '',
        avatarUrl: normalized.avatar || '',
        repo: normalized.repo,
        autoSync: normalized.autoSync !== false,
        isPrivate: Boolean(normalized.isPrivate),
        authMethod: normalized.authMethod || 'pat',
        isConnected: Boolean(normalized.token && normalized.username),
        updatedAt: serverTimestamp(),
      },
      { merge: true }
    );
  } catch (err) {
    console.warn('[githubSyncService] Could not persist githubSync to Firestore:', err);
  }
}

/**
 * Clears the user's private GitHub credentials from Firestore and localStorage.
 */
export async function clearGitHubConfigFromFirestore(uid) {
  clearGitHubConfig();
  if (!uid) return;
  try {
    await setDoc(
      doc(db, 'users', uid, 'settings', 'githubSync'),
      {
        token: '',
        username: '',
        name: '',
        email: '',
        avatarUrl: '',
        lastSyncedAt: '',
        lastSyncedRepo: '',
        isConnected: false,
        updatedAt: serverTimestamp(),
      },
      { merge: true }
    );
  } catch (err) {
    console.warn('[githubSyncService] Could not clear githubSync in Firestore:', err);
  }
}

/**
 * Connect with GitHub via Firebase OAuth Popup (NO PAT REQUIRED).
 */
export async function connectWithGitHubOAuth(uid, repoName = DEFAULT_REPO_NAME, isPrivate = false) {
  const provider = new GithubAuthProvider();
  provider.addScope('repo');

  let token = null;
  let credential = null;

  try {
    const isAlreadyLinked = auth.currentUser?.providerData?.some((p) => p.providerId === 'github.com');
    if (isAlreadyLinked && auth.currentUser) {
      try {
        const result = await reauthenticateWithPopup(auth.currentUser, provider);
        credential = GithubAuthProvider.credentialFromResult(result);
        token = credential?.accessToken;
      } catch (reauthErr) {
        if (reauthErr.code === 'auth/popup-blocked') {
          throw new Error('Browser popup blocked. In desktop lockdown or popup-blocked browsers, connect via Website Profile or enter a PAT.');
        }
        const result = await linkWithPopup(auth.currentUser, provider);
        credential = GithubAuthProvider.credentialFromResult(result);
        token = credential?.accessToken;
      }
    } else if (auth.currentUser && !auth.currentUser.isAnonymous) {
      const result = await linkWithPopup(auth.currentUser, provider);
      credential = GithubAuthProvider.credentialFromResult(result);
      token = credential?.accessToken;
    } else {
      const result = await signInWithPopup(auth, provider);
      credential = GithubAuthProvider.credentialFromResult(result);
      token = credential?.accessToken;
    }
  } catch (authErr) {
    if (authErr.code === 'auth/popup-blocked') {
      throw new Error('Browser popup blocked. Please connect your GitHub account on the SEED-IT website or enter a Personal Access Token.');
    }
    if (
      authErr.code === 'auth/credential-already-in-use' ||
      authErr.code === 'auth/provider-already-linked' ||
      authErr.code === 'auth/account-exists-with-different-credential'
    ) {
      if (auth.currentUser) {
        try {
          const result = await reauthenticateWithPopup(auth.currentUser, provider);
          credential = GithubAuthProvider.credentialFromResult(result);
          token = credential?.accessToken;
        } catch (reauthErr) {
          if (reauthErr.code === 'auth/popup-blocked') {
            throw new Error('Browser popup blocked. Please allow popups or enter a Personal Access Token.');
          }
          throw reauthErr;
        }
      } else {
        const result = await signInWithPopup(auth, provider);
        credential = GithubAuthProvider.credentialFromResult(result);
        token = credential?.accessToken;
      }
    } else {
      throw authErr;
    }
  }

  if (!token) {
    throw new Error('Failed to obtain GitHub OAuth token. Please verify permissions or enter a PAT.');
  }

  const profile = await verifyGitHubToken(token);
  const cleanRepo = sanitizeRepoName(repoName);
  await getOrCreateRepo(token, profile.username, cleanRepo, isPrivate);

  const config = {
    token,
    username: profile.username,
    name: profile.name,
    email: profile.email,
    avatar: profile.avatarUrl,
    repo: cleanRepo,
    isPrivate,
    autoSync: true,
    authMethod: 'oauth',
  };

  if (uid) {
    await saveGitHubConfigToFirestore(uid, config);
  }
  return config;
}

// ─────────────────────────────────────────────────────────────────────────────
// GitHub REST API Helpers
// ─────────────────────────────────────────────────────────────────────────────

const GITHUB_API_BASE = 'https://api.github.com';

function getHeaders(token) {
  return {
    Authorization: `Bearer ${(token || '').trim()}`,
    Accept: 'application/vnd.github+json',
    'X-GitHub-Api-Version': '2022-11-28',
    'Content-Type': 'application/json',
  };
}

function encodeRepoPath(path) {
  return String(path || '')
    .split('/')
    .filter(Boolean)
    .map(encodeURIComponent)
    .join('/');
}

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function githubFetch(url, options = {}, attempt = 0) {
  const res = await fetch(url, {
    ...options,
    cache: 'no-store',
  });

  // Handle secondary/primary rate limits or transient 502/503 with short backoff
  if ((res.status === 429 || res.status === 502 || res.status === 503) && attempt < 2) {
    const retryAfterSec = Number(res.headers.get('retry-after') || 0);
    const delayMs = retryAfterSec > 0 ? Math.min(retryAfterSec * 1000, 4000) : 750 * (attempt + 1);
    await wait(delayMs);
    return githubFetch(url, options, attempt + 1);
  }

  return res;
}

/**
 * Verify GitHub Personal Access Token (or OAuth token), scopes, and fetch profile details.
 */
export async function verifyGitHubToken(token) {
  const cleanToken = (token || '').trim();
  if (!cleanToken) {
    throw new Error('Please enter a valid GitHub Personal Access Token.');
  }

  const res = await githubFetch(`${GITHUB_API_BASE}/user`, {
    headers: getHeaders(cleanToken),
  });

  if (!res.ok) {
    if (res.status === 401) {
      throw new Error('GitHub token is invalid or expired. Please generate a new PAT with "repo" scope.');
    }
    if (res.status === 403) {
      throw new Error('GitHub API rate limit exceeded or token lacks permissions.');
    }
    const errData = await res.json().catch(() => ({}));
    throw new Error(errData.message || `GitHub error (${res.status}): ${res.statusText}`);
  }

  // Validate classic token OAuth scopes if header is exposed
  const scopesHeader = res.headers.get('x-oauth-scopes');
  let scopes = null;
  if (scopesHeader !== null) {
    scopes = scopesHeader
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
    const hasRepoWriteScope = scopes.includes('repo') || scopes.includes('public_repo');
    if (!hasRepoWriteScope) {
      throw new Error(
        `Your GitHub token is missing the required "repo" write permission (found scopes: ${scopes.join(', ') || 'none'}). Please update your PAT with "repo" checked.`
      );
    }
  }

  const data = await res.json();
  let email = data.email || '';

  if (!email) {
    try {
      const emailRes = await githubFetch(`${GITHUB_API_BASE}/user/emails`, {
        headers: getHeaders(cleanToken),
      });
      if (emailRes.ok) {
        const emails = await emailRes.json();
        const primary = emails.find((e) => e.primary && e.verified) || emails[0];
        if (primary) email = primary.email;
      }
    } catch {
      // Non-fatal: fallback to noreply
    }
  }

  if (!email) {
    email = `${data.id}+${data.login}@users.noreply.github.com`;
  }

  return {
    username: data.login,
    login: data.login,
    name: data.name || data.login,
    email,
    avatarUrl: data.avatar_url,
    avatar_url: data.avatar_url,
    publicRepos: data.public_repos,
    totalPrivateRepos: data.total_private_repos || 0,
    scopes,
  };
}

/**
 * Ensures the target repository exists and the token can write to it.
 */
export async function getOrCreateRepo(token, owner, repoName, isPrivate = false) {
  const cleanRepo = sanitizeRepoName(repoName);

  const checkRes = await githubFetch(
    `${GITHUB_API_BASE}/repos/${encodeURIComponent(owner)}/${encodeURIComponent(cleanRepo)}`,
    { headers: getHeaders(token) }
  );

  if (checkRes.ok) {
    const repoData = await checkRes.json();
    if (repoData.permissions && repoData.permissions.push === false) {
      throw new Error(
        `Token has read-only access to ${owner}/${cleanRepo}. Enable "Contents: Read & write" (fine-grained PAT) or "repo" scope (classic PAT).`
      );
    }
    return {
      repoName: repoData.name || cleanRepo,
      htmlUrl: repoData.html_url,
      defaultBranch: repoData.default_branch || 'main',
      isNew: false,
      isEmpty: repoData.size === 0,
    };
  }

  if (checkRes.status === 404) {
    const createRes = await githubFetch(`${GITHUB_API_BASE}/user/repos`, {
      method: 'POST',
      headers: getHeaders(token),
      body: JSON.stringify({
        name: cleanRepo,
        description: 'Problem solving solutions & level-by-level algorithmic tracks — Synced from SEED-IT Platform',
        private: Boolean(isPrivate),
        auto_init: true,
      }),
    });

    if (!createRes.ok) {
      const err = await createRes.json().catch(() => ({}));
      const hint = createRes.status === 403 || createRes.status === 401
        ? ' Verify your token has "repo" scope (classic PAT) or "Administration + Contents: Read & write" (fine-grained PAT).'
        : '';
      throw new Error(`Failed to create repository "${cleanRepo}": ${err.message || createRes.statusText}.${hint}`);
    }

    const created = await createRes.json();
    const branch = created.default_branch || 'main';
    const finalName = created.name || cleanRepo;

    // Wait briefly for GitHub's initial commit ref from auto_init:true to become readable
    for (let i = 0; i < 4; i++) {
      const refCheck = await githubFetch(
        `${GITHUB_API_BASE}/repos/${encodeURIComponent(owner)}/${encodeURIComponent(finalName)}/git/ref/heads/${encodeURIComponent(branch)}`,
        { headers: getHeaders(token) }
      );
      if (refCheck.ok) break;
      await wait(450);
    }

    return {
      repoName: finalName,
      htmlUrl: created.html_url,
      defaultBranch: branch,
      isNew: true,
      isEmpty: false,
    };
  }

  const err = await checkRes.json().catch(() => ({}));
  throw new Error(`Error accessing repository "${cleanRepo}": ${err.message || checkRes.statusText}`);
}

export const createRepository = getOrCreateRepo;
export const saveGitHubPat = (token) => saveGitHubConfig({ token, authMethod: 'pat' });
export const disconnectGitHub = clearGitHubConfig;
export const testGitHubConnection = verifyGitHubToken;

export async function fetchUserRepositories(token) {
  if (!token) return [];
  try {
    const res = await githubFetch(`${GITHUB_API_BASE}/user/repos?sort=updated&per_page=100`, {
      headers: getHeaders(token),
    });
    if (!res.ok) return [];
    return await res.json();
  } catch (err) {
    console.warn('[githubSyncService] fetchUserRepositories error:', err);
    return [];
  }
}

export async function getRepoFile(token, owner, repo, path, branch = null) {
  const cleanRepo = sanitizeRepoName(repo);
  const encodedPath = encodeRepoPath(path);
  const refParam = branch ? `ref=${encodeURIComponent(branch)}&` : '';
  const url = `${GITHUB_API_BASE}/repos/${encodeURIComponent(owner)}/${encodeURIComponent(cleanRepo)}/contents/${encodedPath}?${refParam}_t=${Date.now()}`;
  const res = await githubFetch(url, {
    headers: getHeaders(token),
  });

  if (res.status === 404) {
    return { exists: false, sha: null, content: null };
  }

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(`Failed reading ${path}: ${err.message || res.statusText}`);
  }

  const data = await res.json();
  return {
    exists: true,
    sha: data.sha,
    content: data.content ? fromBase64Utf8(data.content) : '',
  };
}

/**
 * Create or update a single file via GitHub Contents API.
 * Retries HTTP 409 SHA mismatches and HTTP 422 missing-SHA responses cleanly.
 */
export async function putRepoFile(
  token,
  owner,
  repo,
  path,
  contentStr,
  commitMessage,
  sha = null,
  author = null,
  retryCount = 0,
  branch = null
) {
  const cleanRepo = sanitizeRepoName(repo);
  const encodedPath = encodeRepoPath(path);
  const bodyPayload = {
    message: commitMessage,
    content: toBase64Utf8(contentStr),
  };

  if (sha) bodyPayload.sha = sha;
  if (branch) bodyPayload.branch = branch;

  if (author && author.name && author.email) {
    bodyPayload.committer = { name: author.name, email: author.email };
    bodyPayload.author = { name: author.name, email: author.email };
  }

  const res = await githubFetch(
    `${GITHUB_API_BASE}/repos/${encodeURIComponent(owner)}/${encodeURIComponent(cleanRepo)}/contents/${encodedPath}`,
    {
      method: 'PUT',
      headers: getHeaders(token),
      body: JSON.stringify(bodyPayload),
    }
  );

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    const rawMsg = err.message || res.statusText || '';

    const shaMatch = rawMsg.match(/is at ([0-9a-f]{40})/i);
    const isMissingSha422 = res.status === 422 && /sha/i.test(rawMsg);
    if ((res.status === 409 || isMissingSha422 || shaMatch) && retryCount < 2) {
      let latestSha = shaMatch ? shaMatch[1] : null;
      if (!latestSha) {
        const fresh = await getRepoFile(token, owner, cleanRepo, path, branch);
        latestSha = fresh.sha;
      }
      if (latestSha && latestSha !== sha) {
        return await putRepoFile(token, owner, cleanRepo, path, contentStr, commitMessage, latestSha, author, retryCount + 1, branch);
      }
    }

    throw new Error(`Failed committing ${path} (${res.status}): ${rawMsg}`);
  }

  const data = await res.json();
  return {
    commitSha: data.commit?.sha,
    commitUrl: data.commit?.html_url,
    contentUrl: data.content?.html_url,
  };
}

/**
 * Commit multiple files in a SINGLE atomic commit using the GitHub Git Data API.
 * Falls back cleanly to sequential Contents API PUTs if the repo is completely empty
 * (no commits/refs exist yet).
 */
async function commitFilesToRepo(token, owner, repo, branch, files, commitMessage, author, retryCount = 0) {
  const cleanRepo = sanitizeRepoName(repo);
  const targetBranch = branch || 'main';
  const baseRepoUrl = `${GITHUB_API_BASE}/repos/${encodeURIComponent(owner)}/${encodeURIComponent(cleanRepo)}`;
  const repoHtmlBase = `https://github.com/${encodeURIComponent(owner)}/${encodeURIComponent(cleanRepo)}`;

  if (!files || files.length === 0) {
    return { commitSha: null, commitUrl: repoHtmlBase, fileUrls: {} };
  }

  // 1. Read current branch HEAD ref
  const refRes = await githubFetch(`${baseRepoUrl}/git/ref/heads/${encodeURIComponent(targetBranch)}`, {
    headers: getHeaders(token),
  });

  // Empty/uninitialized repo fallback: commit first file via Contents API to initialize branch, then commit remaining atomically
  if (refRes.status === 404 || refRes.status === 409) {
    const [firstFile, ...restFiles] = files;
    const existingFirst = await getRepoFile(token, owner, cleanRepo, firstFile.path, targetBranch);
    const firstCommit = await putRepoFile(
      token,
      owner,
      cleanRepo,
      firstFile.path,
      firstFile.content,
      commitMessage,
      existingFirst.sha,
      author,
      0,
      targetBranch
    );

    if (restFiles.length === 0) {
      return {
        commitSha: firstCommit.commitSha,
        commitUrl: firstCommit.commitUrl,
        fileUrls: { [firstFile.path]: firstCommit.contentUrl },
      };
    }

    await wait(350);
    return await commitFilesToRepo(token, owner, cleanRepo, targetBranch, restFiles, commitMessage, author, 0);
  }

  if (!refRes.ok) {
    const err = await refRes.json().catch(() => ({}));
    throw new Error(`Failed reading branch ${targetBranch} (${refRes.status}): ${err.message || refRes.statusText}`);
  }

  const refData = await refRes.json();
  const parentCommitSha = refData?.object?.sha;
  if (!parentCommitSha) {
    throw new Error(`Could not resolve HEAD commit SHA for branch ${targetBranch}.`);
  }

  // 2. Get base tree SHA from parent commit
  const commitObjRes = await githubFetch(`${baseRepoUrl}/git/commits/${parentCommitSha}`, {
    headers: getHeaders(token),
  });
  if (!commitObjRes.ok) {
    const err = await commitObjRes.json().catch(() => ({}));
    throw new Error(`Failed reading parent commit (${commitObjRes.status}): ${err.message || commitObjRes.statusText}`);
  }
  const commitObj = await commitObjRes.json();
  const baseTreeSha = commitObj?.tree?.sha;

  // 3. Create blobs via base64 encoding for full UTF-8 fidelity across large/unicode files
  const treeEntries = await Promise.all(
    files.map(async (f) => {
      const cleanPath = String(f.path || '').replace(/^\/+/, '');
      const blobRes = await githubFetch(`${baseRepoUrl}/git/blobs`, {
        method: 'POST',
        headers: getHeaders(token),
        body: JSON.stringify({
          content: toBase64Utf8(f.content),
          encoding: 'base64',
        }),
      });
      if (!blobRes.ok) {
        const err = await blobRes.json().catch(() => ({}));
        throw new Error(`Failed creating blob for ${cleanPath}: ${err.message || blobRes.statusText}`);
      }
      const blob = await blobRes.json();
      return {
        path: cleanPath,
        mode: '100644',
        type: 'blob',
        sha: blob.sha,
      };
    })
  );

  // 4. Create new tree rooted at baseTreeSha
  const treeRes = await githubFetch(`${baseRepoUrl}/git/trees`, {
    method: 'POST',
    headers: getHeaders(token),
    body: JSON.stringify({
      base_tree: baseTreeSha,
      tree: treeEntries,
    }),
  });
  if (!treeRes.ok) {
    const err = await treeRes.json().catch(() => ({}));
    throw new Error(`Failed creating git tree: ${err.message || treeRes.statusText}`);
  }
  const treeData = await treeRes.json();

  // 5. Create commit
  const commitPayload = {
    message: commitMessage,
    tree: treeData.sha,
    parents: [parentCommitSha],
  };
  if (author && author.name && author.email) {
    const nowIso = new Date().toISOString();
    commitPayload.author = { name: author.name, email: author.email, date: nowIso };
    commitPayload.committer = { name: author.name, email: author.email, date: nowIso };
  }

  const newCommitRes = await githubFetch(`${baseRepoUrl}/git/commits`, {
    method: 'POST',
    headers: getHeaders(token),
    body: JSON.stringify(commitPayload),
  });
  if (!newCommitRes.ok) {
    const err = await newCommitRes.json().catch(() => ({}));
    throw new Error(`Failed creating git commit: ${err.message || newCommitRes.statusText}`);
  }
  const newCommitData = await newCommitRes.json();

  // 6. Fast-forward branch ref
  const updateRefRes = await githubFetch(`${baseRepoUrl}/git/refs/heads/${encodeURIComponent(targetBranch)}`, {
    method: 'PATCH',
    headers: getHeaders(token),
    body: JSON.stringify({
      sha: newCommitData.sha,
      force: false,
    }),
  });

  if (!updateRefRes.ok) {
    const err = await updateRefRes.json().catch(() => ({}));
    if ((updateRefRes.status === 409 || updateRefRes.status === 422) && retryCount < 2) {
      await wait(300 * (retryCount + 1));
      return await commitFilesToRepo(token, owner, cleanRepo, targetBranch, files, commitMessage, author, retryCount + 1);
    }
    throw new Error(`Failed updating branch ${targetBranch} (${updateRefRes.status}): ${err.message || updateRefRes.statusText}`);
  }

  const fileUrls = {};
  files.forEach((f) => {
    const cleanPath = String(f.path || '').replace(/^\/+/, '');
    fileUrls[cleanPath] = `${repoHtmlBase}/blob/${encodeURIComponent(targetBranch)}/${encodeRepoPath(cleanPath)}`;
  });

  return {
    commitSha: newCommitData.sha,
    commitUrl: newCommitData.html_url || `${repoHtmlBase}/commit/${newCommitData.sha}`,
    fileUrls,
  };
}

// ─────────────────────────────────────────────────────────────────────────────
// Canonical Question Bank Enrichment
// ─────────────────────────────────────────────────────────────────────────────

let cachedIndexPromise = null;

async function getCachedQuestionsIndex() {
  if (!cachedIndexPromise) {
    cachedIndexPromise = import('./codingQuestionBankService.js')
      .then((mod) => (typeof mod.fetchQuestionsIndex === 'function' ? mod.fetchQuestionsIndex() : []))
      .catch(() => []);
  }
  const list = await cachedIndexPromise;
  return Array.isArray(list) ? list : [];
}

/**
 * Enrich any question object (even a minimal `{ questionId, title }` record) with
 * canonical Question Bank JSON & `questions_index.json` metadata (`category`, `difficulty`,
 * `level`, `QBCategory`, `tags`, `content.*`).
 */
export async function hydrateQuestionForGitHub(question, fallback = {}) {
  const initialMeta = extractProblemMetadata(question, fallback);
  const qId = initialMeta.questionId;

  const hasRichContent = Boolean(
    question?.content?.problemStatement ||
    (question?.metadata?.category && question?.metadata?.difficulty && question?.level !== undefined)
  );
  if (hasRichContent || !qId || qId === 'Q') {
    return question && typeof question === 'object' ? question : { ...fallback, questionId: qId };
  }

  let canonical = null;
  let indexEntry = null;

  try {
    const bankMod = await import('./codingQuestionBankService.js');
    if (typeof bankMod.fetchQuestion === 'function') {
      canonical = await bankMod.fetchQuestion(qId).catch(() => null);
    }
  } catch {}

  try {
    const idx = await getCachedQuestionsIndex();
    const normQId = qId.toLowerCase();
    indexEntry = idx.find(
      (item) =>
        String(item.questionId || '').toLowerCase() === normQId ||
        (initialMeta.slug && String(item.slug || '').toLowerCase() === initialMeta.slug.toLowerCase())
    ) || null;
  } catch {}

  if (!canonical && !indexEntry) {
    return question && typeof question === 'object' ? question : { ...fallback, questionId: qId };
  }

  const mergedMeta = {
    ...(indexEntry ? {
      category: indexEntry.category,
      difficulty: indexEntry.difficulty,
      QBCategory: indexEntry.QBCategory,
      companyTags: indexEntry.companyTags,
      level: indexEntry.level,
    } : {}),
    ...(question?.metadata || {}),
    ...(canonical?.metadata || {}),
  };

  return {
    ...fallback,
    ...(indexEntry || {}),
    ...(question || {}),
    ...(canonical || {}),
    questionId: canonical?.questionId || indexEntry?.questionId || qId,
    id: canonical?.questionId || indexEntry?.questionId || qId,
    title: canonical?.title || indexEntry?.title || question?.title || fallback?.title || qId,
    slug: canonical?.slug || indexEntry?.slug || question?.slug || fallback?.slug || '',
    level: canonical?.level ?? indexEntry?.level ?? question?.level ?? fallback?.level,
    metadata: mergedMeta,
    content: canonical?.content || question?.content || fallback?.content,
  };
}

function buildManifestEntry(meta, folderPath, language, existingEntry = {}) {
  const existingLangs = new Set(existingEntry.languages || []);
  if (language) existingLangs.add(language);
  return {
    questionId: meta.questionId,
    title: meta.title,
    slug: meta.slug || existingEntry.slug || '',
    category: meta.category,
    difficulty: meta.difficulty,
    level: meta.level,
    qbCategory: meta.qbCategory || existingEntry.qbCategory || '',
    tags: meta.tags,
    isCourseProblem: meta.isCourseProblem,
    folderPath,
    languages: Array.from(existingLangs),
    lastSolvedAt: new Date().toISOString(),
  };
}

function readManifestFromContent(manifestFile) {
  let manifest = { version: '2.0.0', lastSynced: new Date().toISOString(), problems: {}, projects: {} };
  if (manifestFile?.exists && manifestFile.content) {
    try {
      const parsed = JSON.parse(manifestFile.content);
      manifest = {
        ...manifest,
        ...parsed,
        version: '2.0.0',
        problems: parsed?.problems && typeof parsed.problems === 'object' ? parsed.problems : {},
        projects: parsed?.projects && typeof parsed.projects === 'object' ? parsed.projects : {},
      };
    } catch {}
  }
  return manifest;
}

// ─────────────────────────────────────────────────────────────────────────────
// Main Push Orchestrator
// ─────────────────────────────────────────────────────────────────────────────

const inFlightProblemSyncs = new Map();

/**
 * Pushes a single solved problem solution and updates repository documentation atomically.
 *
 * @param {object} question       - Problem definition object
 * @param {string} code           - Code submitted by the student
 * @param {string} language       - Programming language string (e.g. 'python3', 'cpp', 'java')
 * @param {object} [stats]        - { testsPassed, totalTests, score, uid }
 * @param {object} [customConfig] - Optional override of stored GitHub config
 */
export async function pushProblemSolution(question, code, language, stats = {}, customConfig = null) {
  const uid = stats?.uid || auth?.currentUser?.uid || null;
  let config = customConfig || getGitHubConfig();
  if (!config.isConnected && uid) {
    config = await fetchGitHubConfigFromFirestore(uid);
  }
  if (!config.isConnected) {
    throw new Error('GitHub is not connected. Please connect your GitHub account first.');
  }

  const { token, username, name, email, isPrivate } = config;
  const repo = sanitizeRepoName(config.repo);
  const authorInfo = { name: name || username, email: email || `${username}@users.noreply.github.com` };

  const enrichedQuestion = await hydrateQuestionForGitHub(question);
  const paths = buildProblemPaths(enrichedQuestion, language);
  const { meta, folderPath, solutionFilePath, readmeFilePath } = paths;

  const syncKey = `${username}/${repo}/${solutionFilePath}`;
  if (inFlightProblemSyncs.has(syncKey)) {
    return await inFlightProblemSyncs.get(syncKey);
  }

  const syncPromise = (async () => {
    const repoInfo = await getOrCreateRepo(token, username, repo, isPrivate);
    const activeRepo = repoInfo.repoName || repo;
    const branch = repoInfo.defaultBranch || 'main';

    const formattedCode = formatSolutionCode(code, language, enrichedQuestion, stats);
    const problemReadmeContent = formatProblemReadme(enrichedQuestion);

    const manifestFile = await getRepoFile(token, username, activeRepo, '.seed-tracker.json', branch);
    const manifest = readManifestFromContent(manifestFile);

    const cleanQKey = String(meta.questionId).trim();
    manifest.problems[cleanQKey] = buildManifestEntry(
      meta,
      folderPath,
      language,
      manifest.problems[cleanQKey] || {}
    );
    manifest.lastSynced = new Date().toISOString();

    const newRootReadme = generateRootReadme(manifest);
    const levelTag = meta.level !== null ? `Level ${meta.level}` : meta.category;
    const commitMsg = `Solve: [${cleanQKey}] ${meta.title} (${levelTag} · ${meta.difficulty}) - ${String(language || 'code').toUpperCase()} | SEED-IT`;

    const commitRes = await commitFilesToRepo(
      token,
      username,
      activeRepo,
      branch,
      [
        { path: solutionFilePath, content: formattedCode },
        { path: readmeFilePath, content: problemReadmeContent },
        { path: '.seed-tracker.json', content: JSON.stringify(manifest, null, 2) },
        { path: 'README.md', content: newRootReadme },
      ],
      commitMsg,
      authorInfo
    );

    await recordSyncSuccess(uid, activeRepo);

    return {
      success: true,
      commitSha: commitRes.commitSha,
      commitUrl: commitRes.commitUrl,
      fileUrl: commitRes.fileUrls?.[solutionFilePath] || commitRes.commitUrl,
      repoUrl: repoInfo.htmlUrl,
      problemPath: folderPath,
      metadata: meta,
    };
  })();

  inFlightProblemSyncs.set(syncKey, syncPromise);
  try {
    return await syncPromise;
  } finally {
    inFlightProblemSyncs.delete(syncKey);
  }
}

/**
 * Convenience wrapper to sync a single solved problem to GitHub.
 */
export async function syncSolvedProblemToGitHub(uid, problemData) {
  try {
    const config = uid ? await fetchGitHubConfigFromFirestore(uid) : getGitHubConfig();
    if (!config || !config.isConnected) {
      return { success: false, error: 'GitHub not connected', message: 'GitHub not connected' };
    }

    const res = await pushProblemSolution(
      problemData,
      problemData.code,
      problemData.language || 'python3',
      {
        score: problemData.score ?? 100,
        testsPassed: problemData.testsPassed,
        totalTests: problemData.totalTests,
        uid,
      },
      config
    );
    return res;
  } catch (err) {
    console.warn('[githubSyncService] syncSolvedProblemToGitHub error:', err);
    return { success: false, error: err.message, message: err.message };
  }
}

/**
 * Collect all accepted solutions with non-empty source code from:
 *  1) userSolutions/{uid}/solutions
 *  2) userSolutions/{uid}/allSubmissions (recovers accepted code if solutions/{qId} lost code)
 *  3) codingProgress/{uid}.problemDetails (submittedCode fallback)
 */
async function collectAcceptedSolutionsForSync(uid) {
  const byQid = new Map();

  // 1. Primary accepted solutions
  try {
    const solutionsSnap = await getDocs(collection(db, `userSolutions/${uid}/solutions`));
    solutionsSnap.forEach((docSnap) => {
      const d = docSnap.data() || {};
      const qid = String(d.questionId || docSnap.id || '').trim();
      if (!qid) return;
      byQid.set(qid, { ...d, questionId: qid });
    });
  } catch (err) {
    console.warn('[githubSyncService] Could not read userSolutions/solutions:', err);
  }

  // 2. Fallback from allSubmissions if any solved question lacks code or is missing
  try {
    const allSubsSnap = await getDocs(collection(db, `userSolutions/${uid}/allSubmissions`));
    allSubsSnap.forEach((docSnap) => {
      const d = docSnap.data() || {};
      const qid = String(d.questionId || '').trim();
      if (!qid || d.status !== 'accepted' || !d.code || !String(d.code).trim()) return;
      const existing = byQid.get(qid);
      if (!existing || !existing.code || !String(existing.code).trim()) {
        byQid.set(qid, { ...(existing || {}), ...d, questionId: qid });
      }
    });
  } catch (err) {
    console.warn('[githubSyncService] Could not scan allSubmissions fallback:', err);
  }

  // 3. Fallback from codingProgress/{uid}.problemDetails
  try {
    const progSnap = await getDoc(doc(db, 'codingProgress', uid));
    if (progSnap.exists()) {
      const details = progSnap.data()?.problemDetails || {};
      Object.entries(details).forEach(([qId, det]) => {
        if (!det || det.status !== 'SOLVED') return;
        const codeStr = det.submittedCode || det.code;
        if (!codeStr || !String(codeStr).trim()) return;
        const existing = byQid.get(qId);
        if (!existing || !existing.code || !String(existing.code).trim()) {
          byQid.set(qId, {
            ...(existing || {}),
            questionId: qId,
            questionTitle: det.title || qId,
            category: det.category,
            difficulty: det.difficulty,
            level: det.level,
            qbCategory: det.qbCategory,
            language: det.language || 'cpp',
            code: codeStr,
            testsPassed: existing?.testsPassed ?? 1,
            testsTotal: existing?.testsTotal ?? 1,
          });
        }
      });
    }
  } catch (err) {
    console.warn('[githubSyncService] Could not check codingProgress fallback:', err);
  }

  return Array.from(byQid.values()).filter((d) => d.code && String(d.code).trim() && d.questionId);
}

/**
 * Batch-syncs all accepted solutions recorded in Firestore for this student.
 * Updates each solved problem cleanly with canonical metadata + commits updated
 * manifest and root README once at completion.
 */
export async function batchSyncAllSolved(uid, onProgress = null) {
  if (!uid) {
    throw new Error('User identity is required to batch sync solved problems.');
  }

  let config = await fetchGitHubConfigFromFirestore(uid);
  if (!config?.isConnected) {
    config = getGitHubConfig();
  }
  if (!config?.isConnected) {
    throw new Error('GitHub is not connected. Connect your GitHub account first.');
  }

  const { token, username, name, email, isPrivate } = config;
  const requestedRepo = sanitizeRepoName(config.repo);

  // Verify token & write permissions BEFORE looping through solutions
  await verifyGitHubToken(token);
  const repoInfo = await getOrCreateRepo(token, username, requestedRepo, isPrivate);
  const activeRepo = repoInfo.repoName || requestedRepo;
  const branch = repoInfo.defaultBranch || 'main';
  const authorInfo = { name: name || username, email: email || `${username}@users.noreply.github.com` };

  const docs = await collectAcceptedSolutionsForSync(uid);
  if (docs.length === 0) {
    return {
      success: true,
      synced: 0,
      errors: 0,
      failedItems: [],
      total: 0,
      repoUrl: repoInfo.htmlUrl,
      message: 'No accepted solutions with saved code found to sync yet.',
    };
  }

  const manifestFile = await getRepoFile(token, username, activeRepo, '.seed-tracker.json', branch);
  const manifest = readManifestFromContent(manifestFile);

  const total = docs.length;
  let synced = 0;
  const failedItems = [];

  for (let i = 0; i < total; i++) {
    const s = docs[i];
    if (onProgress) {
      onProgress({
        current: i + 1,
        total,
        currentQuestion: s.questionTitle || s.questionId,
        questionTitle: s.questionTitle || s.questionId,
      });
    }

    try {
      const enrichedQuestion = await hydrateQuestionForGitHub(
        {
          questionId: s.questionId,
          id: s.questionId,
          title: s.questionTitle || s.title || s.questionId,
          category: s.category,
          difficulty: s.difficulty,
          level: s.level,
          qbCategory: s.qbCategory,
          slug: s.slug,
          description: s.description,
        },
        s
      );

      const language = s.language || 'python3';
      const paths = buildProblemPaths(enrichedQuestion, language);
      const { meta, folderPath, solutionFilePath, readmeFilePath } = paths;

      const formattedCode = formatSolutionCode(s.code, language, enrichedQuestion, {
        score: 100,
        testsPassed: s.testsPassed,
        totalTests: s.testsTotal,
      });
      const problemReadmeContent = formatProblemReadme(enrichedQuestion);

      const levelTag = meta.level !== null ? `Level ${meta.level}` : meta.category;
      const commitMsg = `Solve: [${meta.questionId}] ${meta.title} (${levelTag} · ${meta.difficulty}) - ${String(language).toUpperCase()} | SEED-IT`;

      await commitFilesToRepo(
        token,
        username,
        activeRepo,
        branch,
        [
          { path: solutionFilePath, content: formattedCode },
          { path: readmeFilePath, content: problemReadmeContent },
        ],
        commitMsg,
        authorInfo
      );

      const cleanQKey = String(meta.questionId).trim();
      manifest.problems[cleanQKey] = buildManifestEntry(
        meta,
        folderPath,
        language,
        manifest.problems[cleanQKey] || {}
      );
      synced++;

      await wait(250);
    } catch (e) {
      console.warn(`[githubSyncService] Failed syncing ${s.questionId}:`, e);
      failedItems.push({ questionId: s.questionId, error: e?.message || 'Commit failed' });
    }
  }

  if (synced > 0) {
    manifest.lastSynced = new Date().toISOString();
    const newRootReadme = generateRootReadme(manifest);
    await commitFilesToRepo(
      token,
      username,
      activeRepo,
      branch,
      [
        { path: '.seed-tracker.json', content: JSON.stringify(manifest, null, 2) },
        { path: 'README.md', content: newRootReadme },
      ],
      `Update SEED-IT portfolio index (${synced} problem${synced !== 1 ? 's' : ''}) | SEED-IT`,
      authorInfo
    );
    await recordSyncSuccess(uid, activeRepo, { lastSyncedCount: Object.keys(manifest.problems).length });
  }

  const errors = failedItems.length;
  return {
    success: errors === 0 && synced > 0,
    synced,
    errors,
    failedItems,
    total,
    repoUrl: repoInfo.htmlUrl,
    message:
      errors > 0
        ? `Synced ${synced}/${total} solutions (${errors} failed: ${failedItems[0]?.error || 'API error'}).`
        : `Successfully synced ${synced} problem${synced !== 1 ? 's' : ''} to GitHub!`,
  };
}

/**
 * Pushes a complete guided capstone project directory and documentation to the student's GitHub portfolio repo.
 */
export async function syncProjectToGitHub(uid, projectData) {
  try {
    let config = uid ? await fetchGitHubConfigFromFirestore(uid) : getGitHubConfig();
    if (!config || !config.isConnected) {
      return { success: false, message: 'GitHub not connected. Please connect your GitHub account in Settings.' };
    }

    const { token, username, name, email, isPrivate } = config;
    const repo = sanitizeRepoName(config.repo);
    const authorInfo = { name: name || username, email: email || `${username}@users.noreply.github.com` };

    const repoInfo = await getOrCreateRepo(token, username, repo, isPrivate);
    const activeRepo = repoInfo.repoName || repo;
    const branch = repoInfo.defaultBranch || 'main';

    const projId = projectData.projectId || projectData.id || 'react-project';
    const projTitle = projectData.title || 'React Project';
    const projCat = projectData.category || 'React Development';
    const catSlug = slugify(projCat);
    const projSlug = slugify(projTitle || projId);
    const folderPath = `Projects/${catSlug}/${projSlug}`;

    const files = (projectData.files || []).map((f) => ({
      path: `${folderPath}/${f.path}`,
      content: f.content,
    }));

    const projectReadmeContent = formatProjectReadme({
      ...projectData,
      title: projTitle,
      category: projCat,
      folderPath,
      files: projectData.files || [],
    });
    files.push({ path: `${folderPath}/README.md`, content: projectReadmeContent });

    const manifestFile = await getRepoFile(token, username, activeRepo, '.seed-tracker.json', branch);
    const manifest = readManifestFromContent(manifestFile);
    manifest.projects[projSlug] = {
      id: projId,
      title: projTitle,
      category: projCat,
      folderPath,
      skills: projectData.skills || [],
      completedAt: new Date().toISOString(),
    };
    manifest.lastSynced = new Date().toISOString();

    files.push(
      { path: '.seed-tracker.json', content: JSON.stringify(manifest, null, 2) },
      { path: 'README.md', content: generateRootReadme(manifest) }
    );

    await commitFilesToRepo(
      token,
      username,
      activeRepo,
      branch,
      files,
      `Feat(${projSlug}): Sync ${projTitle} capstone project | SEED Learning Lab`,
      authorInfo
    );

    await recordSyncSuccess(uid, activeRepo);

    return {
      success: true,
      repoUrl: repoInfo.htmlUrl,
      projectUrl: `${repoInfo.htmlUrl}/tree/${branch}/${folderPath}`,
      folderPath,
      filesCount: (projectData.files || []).length,
    };
  } catch (err) {
    console.error('[githubSyncService] syncProjectToGitHub error:', err);
    return { success: false, error: err.message, message: err.message };
  }
}
