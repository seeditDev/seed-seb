// desktopBridge.js - Communication layer between React and PyQt
import { executeJavaScript } from './jsCompiler';
import { auth } from '../lib/firebase-config';

let bridgeInstance = null;
let initPromise = null;
const pendingSandboxJobs = new Map();
const connectedSandboxBackends = new WeakSet();

const isCodeBlankOrWhitespaceOnly = (code) => {
    const trimmedCode = String(code ?? "").trim();
    if (!trimmedCode) return true;
    const noComments = trimmedCode
        .replace(/\/\*[\s\S]*?\*\/|\/\/.*/g, '')
        .replace(/#.*/g, '')
        .trim();
    return noComments === "";
};

const ensureSandboxSignalListeners = (backend) => {
    if (!backend || connectedSandboxBackends.has(backend)) return false;
    const hasProgress = backend.sandboxProgress && typeof backend.sandboxProgress.connect === 'function';
    const hasCompleted = backend.sandboxCompleted && typeof backend.sandboxCompleted.connect === 'function';
    if (!hasCompleted) return false;

    connectedSandboxBackends.add(backend);
    if (hasProgress) {
        backend.sandboxProgress.connect((rawJson) => {
            const payload = safeJsonParse(rawJson, null);
            if (!payload || !payload.jobId) return;
            const job = pendingSandboxJobs.get(payload.jobId);
            if (job && typeof job.onProgress === 'function') {
                try {
                    job.onProgress(payload);
                } catch (err) {
                    console.warn('[DesktopBridge] onProgress handler error:', err);
                }
            }
        });
    }

    backend.sandboxCompleted.connect((rawJson) => {
        const payload = safeJsonParse(rawJson, null);
        if (!payload || !payload.jobId) return;
        const job = pendingSandboxJobs.get(payload.jobId);
        if (!job) return;
        pendingSandboxJobs.delete(payload.jobId);
        if (job.timer) clearTimeout(job.timer);
        if (job.cleanupAbort) job.cleanupAbort();
        job.resolve(payload);
    });
    return true;
};

export const isDesktopEnvironment = () => {
    return typeof window !== 'undefined' && !!window.qt;
};

export const initBridge = () => {
    if (initPromise) return initPromise;

    initPromise = new Promise((resolve) => {
        let checkCount = 0;
        const maxChecks = 50; // Check for up to 2.5 seconds (50 * 50ms)
        
        const checkBridge = () => {
            if (typeof window !== 'undefined' && (window.desktopBackend || window.qt)) {
                if (window.desktopBackend) {
                    bridgeInstance = window.desktopBackend;
                    console.log("[DesktopBridge] Connected directly to window.desktopBackend");
                    resolve(bridgeInstance);
                    return;
                }
                const connectChannel = () => {

                    try {
                        new window.QWebChannel(window.qt.webChannelTransport, (channel) => {
                            bridgeInstance = channel.objects.desktopBackend;
                            console.log("[DesktopBridge] Connected to PyQt Backend successfully.");
                            if (bridgeInstance) {
                                console.log("[DesktopBridge] Registered backend methods:", Object.keys(bridgeInstance));
                            }
                            resolve(bridgeInstance);
                        });
                    } catch (err) {
                        console.error("[DesktopBridge] Connection error:", err);
                        initPromise = null;
                        resolve(null);
                    }
                };

                // Check if QWebChannel script is loaded, otherwise wait for it
                if (window.QWebChannel) {
                    connectChannel();
                } else {
                    let qwcCheckCount = 0;
                    const qwcInterval = setInterval(() => {
                        qwcCheckCount++;
                        if (window.QWebChannel) {
                            clearInterval(qwcInterval);
                            connectChannel();
                        } else if (qwcCheckCount > 100) { // Timeout after 5 seconds
                            clearInterval(qwcInterval);
                            console.error("[DesktopBridge] Timeout waiting for QWebChannel library.");
                            initPromise = null;
                            resolve(null);
                        }
                    }, 50);
                }
            } else {
                checkCount++;
                if (checkCount < maxChecks) {
                    setTimeout(checkBridge, 50);
                } else {
                    console.log("[DesktopBridge] Evaluation backend not connected.");
                    initPromise = null;
                    resolve(null);
                }
            }
        };

        checkBridge();
    });

    return initPromise;
};

// Auto-trigger initialization
if (typeof window !== 'undefined') {
    window.addEventListener('load', () => {
        initBridge();
    });
}

export const isEngineDisconnected = (res) => {
    if (!res) return false;
    if (res.engineDisconnected === true) return true;
    if (res.error === "ENGINE_NOT_CONNECTED" || res.error === "SERVICE_UNAVAILABLE") return true;
    if (typeof res.stderr === 'string' && res.stderr.includes("Evaluation engine not connected")) return true;
    if (typeof res.error === 'string' && res.error.includes("Evaluation engine not connected")) return true;
    return false;
};

export const notifyEngineDisconnected = () => {
    if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('seed:engine_disconnected'));
    }
};

const safeJsonParse = (str, fallbackValue) => {
    if (str === undefined || str === null || str === "") {
        console.warn("[DesktopBridge] Received empty or falsy result from backend.");
        return fallbackValue;
    }
    try {
        return JSON.parse(str);
    } catch (e) {
        console.error("[DesktopBridge] Failed to parse JSON response from backend. Raw string:", str, "Error:", e);
        return fallbackValue;
    }
};

const desktopBridge = {
    setStudentSession: async (authData) => {
        const backend = await initBridge();
        if (backend) {
            // [P2] SECURITY: Verify that the uid in authData matches the currently
            // authenticated Firebase user before forwarding to the native bridge.
            // Firestore rules enforce server-side access control, but the bridge
            // uses uid for local file-path scoping.  A mismatch here would cause
            // student A's local data to be written under student B's uid.
            const currentUser = auth?.currentUser;
            if (!currentUser) {
                console.error('[DesktopBridge] SECURITY: setStudentSession refused — no authenticated Firebase user. ' +
                    'Sign in before calling setStudentSession.');
                return;
            }
            if (currentUser.uid !== authData?.uid) {
                console.error(
                    '[DesktopBridge] SECURITY: setStudentSession refused — uid mismatch. ' +
                    `authData.uid=${authData?.uid} does not match auth.currentUser.uid=${currentUser.uid}. ` +
                    'This indicates a bug in the caller. Session NOT forwarded to native bridge.'
                );
                return;
            }
            backend.setStudentSession(JSON.stringify(authData));
        } else {
            console.log("[DesktopBridge] Session registered", authData);
        }
    },

    setContestContext: async (contestId, keyHex = "") => {
        const backend = await initBridge();
        if (backend && typeof backend.setContestContext === 'function') {
            return await backend.setContestContext(String(contestId ?? ""), String(keyHex ?? ""));
        }
        return false;
    },

    setContestContextWithQuestions: async (contestId, keyHex = "", questionIds = []) => {
        const backend = await initBridge();
        if (backend && typeof backend.setContestContextWithQuestions === 'function') {
            const questionIdsJson = JSON.stringify(Array.isArray(questionIds) ? questionIds : []);
            return await backend.setContestContextWithQuestions(String(contestId ?? ""), String(keyHex ?? ""), questionIdsJson);
        }
        return false;
    },

    markAssessmentSubmitted: async () => {
        const backend = await initBridge();
        if (backend && typeof backend.markAssessmentSubmitted === 'function') {
            return await backend.markAssessmentSubmitted();
        }
        return false;
    },

    endAssessment: async () => {
        const backend = await initBridge();
        if (backend && typeof backend.endAssessment === 'function') {
            return await backend.endAssessment();
        }
        return false;
    },

    forceEndAssessment: async () => {
        const backend = await initBridge();
        if (backend && typeof backend.forceEndAssessment === 'function') {
            return await backend.forceEndAssessment();
        }
        return false;
    },

    getLifecycleState: async () => {
        const backend = await initBridge();
        if (backend && typeof backend.getLifecycleState === 'function') {
            try {
                const raw = await backend.getLifecycleState();
                return safeJsonParse(raw, { mode: "unknown", locked: false, contest: null });
            } catch (err) {
                console.warn('[DesktopBridge] getLifecycleState error:', err);
            }
        }
        return { mode: "unknown", locked: false, contest: null };
    },

    checkEngineHealth: async () => {
        const startTime = Date.now();
        const backend = await initBridge();
        if (!backend) {
            return { connected: false, latencyMs: -1, error: "BACKEND_NOT_FOUND" };
        }
        if (typeof backend.getLifecycleState === 'function') {
            try {
                const raw = await backend.getLifecycleState();
                const latencyMs = Date.now() - startTime;
                const state = safeJsonParse(raw, null);
                return {
                    connected: true,
                    latencyMs,
                    lifecycle: state
                };
            } catch (err) {
                return { connected: false, latencyMs: Date.now() - startTime, error: err?.message };
            }
        }
        return { connected: true, latencyMs: Date.now() - startTime, legacy: true };
    },

    setContestKey: async (contestId, keyHex) => {
        const backend = await initBridge();
        if (backend && typeof backend.setContestKey === 'function') {
            return await backend.setContestKey(String(contestId ?? ""), String(keyHex ?? ""));
        }
        return false;
    },

    /**
     * fetchContestKey — Explicit credentialed key pull.
     *
     * Asks the Python engine to attempt a Firebase-authenticated Firestore
     * pull of assessment_keys/{contestId} using the ID token stored in the
     * current student session.
     *
     * Intended for admin/staff launch flows where the caller's Firebase
     * session has permission to read assessment_keys/.  Student sessions will
     * receive a 403 (admin-only rules) — that is expected and logged; in that
     * case the key must have been delivered earlier via setContestKey().
     *
     * @param {string} contestId
     * @returns {Promise<{ok: boolean, reason?: string}|null>}
     */
    fetchContestKey: async (contestId) => {
        const backend = await initBridge();
        if (backend && typeof backend.fetchContestKey === 'function') {
            const raw = await backend.fetchContestKey(String(contestId ?? ""));
            try { return JSON.parse(raw); } catch { return null; }
        }
        return null;
    },


    runCode: async (language, code, stdin = "") => {
        const cleanLang = String(language ?? "").toLowerCase().trim();
        const isJs = cleanLang === 'javascript' || cleanLang === 'js' || cleanLang === 'node' || cleanLang === 'nodejs';

        const backend = await initBridge();
        if (backend) {
            try {
                const rawResult = await backend.runCode(String(language ?? ""), String(code ?? ""), String(stdin ?? ""));
                const res = safeJsonParse(rawResult, null);
                if (res) return res;
            } catch (err) {
                console.error("[DesktopBridge] Error executing runCode via backend:", err);
            }
        }

        if (isJs) {
            return await executeJavaScript(code, stdin);
        }

        // ── Piston remote execution gate ─────────────────────────────────────
        // In desktop/SEB mode (window.qt present) we must NEVER fall back to a
        // remote execution service. Student code must stay on the local machine.
        // Reaching this point means the local engine failed; return the same
        // ENGINE_NOT_CONNECTED signal as runDirectSandbox() so the UI can inform
        // the student to restart the application.
        if (isDesktopEnvironment()) {
            console.error("[DesktopBridge] runCode: desktop engine unavailable. Remote execution blocked in SEB mode.");
            notifyEngineDisconnected();
            return {
                stdout: "",
                stderr: "Evaluation engine not connected. Please restart SEED SEB to reconnect the coding engine.",
                output: "",
                exit_code: -1,
                error: "ENGINE_NOT_CONNECTED",
                engineDisconnected: true
            };
        }

        // Practice mode / Web environment — remote execution via Piston API is acceptable
        try {
            const res = await fetch("https://emkc.org/api/v2/piston/execute", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    language: cleanLang === "python" ? "python3" : (cleanLang === "c" ? "c" : (cleanLang === "cpp" || cleanLang === "c++" ? "cpp" : cleanLang)),
                    version: "*",
                    files: [{ content: code }],
                    stdin: stdin
                })
            });
            if (res.ok) {
                const data = await res.json();
                const run = data.run || {};
                return {
                    stdout: run.stdout ?? "",
                    stderr: run.stderr ?? "",
                    output: run.output ?? "",
                    exit_code: run.code || 0,
                    error: run.stderr ? run.stderr : null,
                    cases: [{
                        caseNumber: 1,
                        input: stdin,
                        expected: "",
                        actual: run.stdout ?? "",
                        stderr: run.stderr ?? "",
                        passed: run.code === 0 && !run.stderr,
                        executionTime: 0.1
                    }]
                };
            }
        } catch (pistonErr) {
            console.warn("[DesktopBridge] Compiler server error:", pistonErr);
        }

        console.warn("[DesktopBridge] Evaluation engine not connected.");
        notifyEngineDisconnected();
        return { 
            stdout: "", 
            stderr: "Evaluation engine not connected. Please restart the application or rerun the code.", 
            output: "",
            exit_code: -1, 
            error: "ENGINE_NOT_CONNECTED",
            engineDisconnected: true
        };
    },

    submitCode: async (language, code, questionId) => {
        const backend = await initBridge();
        if (backend) {
            const rawResult = await backend.submitCode(String(language ?? ""), String(code ?? ""), String(questionId ?? ""));
            return safeJsonParse(rawResult, {
                error: "Invalid submission response from backend",
                score: 0,
                passed: 0,
                total: 0,
                testCases: []
            });
        } else {
            console.error("[DesktopBridge] submitCode: Evaluation server not connected.");
            notifyEngineDisconnected();
            return {
                error:               "ENGINE_NOT_CONNECTED",
                engineDisconnected:  true,
                score:               0,
                passed:              0,
                total:               0,
                testCases:           [],
                message:             "Evaluation engine not connected. Please restart the application or rerun the code.",
            };
        }
    },

    getQuestion: async (questionId) => {
        const backend = await initBridge();
        if (backend) {
            const rawQuestion = await backend.getQuestion(String(questionId ?? ""));
            return safeJsonParse(rawQuestion, {
                error: "Failed to retrieve question data."
            });
        } else {
            console.log("[DesktopBridge] Mock: getQuestion", questionId);
            // Dynamic mock question bank search
            return {
                id: question_id_mock_map(questionId),
                title: questionId === "hello_world" ? "1. Hello, World!" : "Assessment Question",
                statement: "Write a program that outputs exactly Hello, World!",
                sampleTests: [{ input: "", expected: "Hello, World!\n" }],
                boilerPlates: {
                    c: "#include <stdio.h>\n\nint main() {\n    printf(\"Hello, World!\\n\");\n    return 0;\n}",
                    cpp: "#include <iostream>\nusing namespace std;\n\nint main() {\n    cout << \"Hello, World!\" << endl;\n    return 0;\n}",
                    python: "print(\"Hello, World!\")",
                    java: "public class Main {\n    public static void main(String[] args) {\n        System.out.println(\"Hello, World!\");\n    }\n}"
                }
            };
        }
    },

    saveAnswer: async (questionId, answer) => {
        const backend = await initBridge();
        if (backend) {
            return await backend.saveAnswer(String(questionId ?? ""), String(answer ?? ""));
        } else {
            localStorage.setItem(`mock_ans_${questionId}`, answer);
            return true;
        }
    },

    loadAnswer: async (questionId) => {
        const backend = await initBridge();
        if (backend) {
            return await backend.loadAnswer(String(questionId ?? ""));
        } else {
            return localStorage.getItem(`mock_ans_${questionId}`) || "";
        }
    },

    getAssessmentState: async () => {
        const backend = await initBridge();
        if (backend) {
            const rawState = await backend.getAssessmentState();
            return safeJsonParse(rawState, {
                completedQuestions: {},
                totalScore: 0
            });
        } else {
            // Mock empty local state
            return {
                completedQuestions: {},
                totalScore: 0
            };
        }
    },
    
    runBatchSandbox: async (language, code, testCases = [], options = {}) => {
        const cases = Array.isArray(testCases) ? testCases : [];
        const {
            optimize = '-O2',
            timeLimit = 2.0,
            onProgress = null,
            signal = null,
        } = options || {};

        if (isCodeBlankOrWhitespaceOnly(code)) {
            const blankResults = cases.map((tc, idx) => ({
                id: tc?.id || `tc_${idx + 1}`,
                index: idx + 1,
                stdout: "",
                stderr: "No code submitted in editor. Blank submissions cannot be executed or evaluated.",
                output: "",
                exit_code: 1,
                execution_time: 0.0,
                error: "Blank Code Submitted"
            }));
            return {
                compileError: null,
                compileTime: 0.0,
                results: blankResults,
                cancelled: false,
            };
        }

        const cleanLang = String(language ?? "").toLowerCase().trim();
        const isJs = cleanLang === 'javascript' || cleanLang === 'js' || cleanLang === 'node' || cleanLang === 'nodejs';

        const backend = await initBridge();
        if (backend) {
            const canStreamAsync =
                typeof backend.startBatchSandbox === 'function' &&
                ensureSandboxSignalListeners(backend);

            if (canStreamAsync) {
                const jobId = `job_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
                const normalizedCases = cases.map((tc, idx) => ({
                    id: tc?.id || `tc_${idx + 1}`,
                    input: String(tc?.input ?? ""),
                }));

                return await new Promise((resolve) => {
                    if (signal?.aborted) {
                        resolve({ compileError: null, compileTime: 0.0, results: [], cancelled: true });
                        return;
                    }

                    const watchdogMs = Math.max(90000, normalizedCases.length * 4000 + 35000);
                    const timer = setTimeout(() => {
                        if (pendingSandboxJobs.has(jobId)) {
                            pendingSandboxJobs.delete(jobId);
                            if (typeof backend.cancelSandboxJob === 'function') {
                                try { backend.cancelSandboxJob(jobId); } catch (_) {}
                            }
                            resolve({
                                compileError: 'Evaluation engine timed out while executing batch.',
                                compileTime: 0.0,
                                results: [],
                                cancelled: false,
                                error: 'Batch Evaluation Timeout',
                            });
                        }
                    }, watchdogMs);

                    const onAbort = () => {
                        if (pendingSandboxJobs.has(jobId)) {
                            pendingSandboxJobs.delete(jobId);
                        }
                        clearTimeout(timer);
                        if (typeof backend.cancelSandboxJob === 'function') {
                            try { backend.cancelSandboxJob(jobId); } catch (_) {}
                        }
                        resolve({ compileError: null, compileTime: 0.0, results: [], cancelled: true });
                    };

                    if (signal && typeof signal.addEventListener === 'function') {
                        signal.addEventListener('abort', onAbort, { once: true });
                    }

                    pendingSandboxJobs.set(jobId, {
                        onProgress,
                        timer,
                        cleanupAbort: () => {
                            if (signal && typeof signal.removeEventListener === 'function') {
                                signal.removeEventListener('abort', onAbort);
                            }
                        },
                        resolve,
                    });

                    Promise.resolve(
                        backend.startBatchSandbox(
                            jobId,
                            String(language ?? ""),
                            String(code ?? ""),
                            JSON.stringify(normalizedCases),
                            JSON.stringify({ timeLimit, optimize })
                        )
                    ).then((rawStart) => {
                        const startRes = safeJsonParse(rawStart, null);
                        if (!startRes || startRes.started !== true) {
                            const entry = pendingSandboxJobs.get(jobId);
                            if (entry) {
                                pendingSandboxJobs.delete(jobId);
                                clearTimeout(timer);
                                entry.cleanupAbort();
                                resolve({
                                    compileError: startRes?.error || 'Failed to start execution job.',
                                    compileTime: 0.0,
                                    results: [],
                                    cancelled: false,
                                });
                            }
                        }
                    }).catch((err) => {
                        const entry = pendingSandboxJobs.get(jobId);
                        if (entry) {
                            pendingSandboxJobs.delete(jobId);
                            clearTimeout(timer);
                            entry.cleanupAbort();
                            resolve({
                                compileError: err?.message || 'Failed to invoke evaluation engine.',
                                compileTime: 0.0,
                                results: [],
                                cancelled: false,
                            });
                        }
                    });
                });
            }

            // Legacy desktop binary fallback (older desktop EXE without startBatchSandbox)
            const fallbackResults = [];
            for (let i = 0; i < cases.length; i++) {
                if (signal?.aborted) {
                    return { compileError: null, compileTime: 0.0, results: fallbackResults, cancelled: true };
                }
                const tc = cases[i];
                let res = null;
                try {
                    const raw = await backend.runDirectSandbox(String(language ?? ""), String(code ?? ""), String(tc?.input ?? ""));
                    res = safeJsonParse(raw, null);
                } catch (_) {}
                if (!res) {
                    res = {
                        stdout: "",
                        stderr: "Evaluation engine not connected. Please restart the application or rerun the code.",
                        output: "",
                        exit_code: -1,
                        error: "ENGINE_NOT_CONNECTED",
                        engineDisconnected: true
                    };
                }
                const item = { id: tc?.id || `tc_${i + 1}`, index: i + 1, ...res };
                fallbackResults.push(item);
                if (typeof onProgress === 'function') {
                    try { onProgress({ index: i, total: cases.length, result: item, compileError: null }); } catch (_) {}
                }
                if (isEngineDisconnected(item)) break;
            }
            return { compileError: null, compileTime: 0.0, results: fallbackResults, cancelled: false };
        }

        if (isJs) {
            const jsResults = [];
            for (let i = 0; i < cases.length; i++) {
                if (signal?.aborted) {
                    return { compileError: null, compileTime: 0.0, results: jsResults, cancelled: true };
                }
                const tc = cases[i];
                const res = await executeJavaScript(code, String(tc?.input ?? ""));
                const item = { id: tc?.id || `tc_${i + 1}`, index: i + 1, ...res };
                jsResults.push(item);
                if (typeof onProgress === 'function') {
                    try { onProgress({ index: i, total: cases.length, result: item, compileError: null }); } catch (_) {}
                }
            }
            return { compileError: null, compileTime: 0.0, results: jsResults, cancelled: false };
        }

        console.warn("[DesktopBridge] Evaluation engine not connected.");
        notifyEngineDisconnected();
        const discResults = cases.map((tc, idx) => ({
            id: tc?.id || `tc_${idx + 1}`,
            index: idx + 1,
            stdout: "",
            stderr: "Evaluation engine not connected. Please restart the application or rerun the code.",
            output: "",
            exit_code: -1,
            error: "ENGINE_NOT_CONNECTED",
            engineDisconnected: true
        }));
        return { compileError: null, compileTime: 0.0, results: discResults, cancelled: false };
    },

    runDirectSandbox: async (language, code, stdin = "", options = {}) => {
        if (isCodeBlankOrWhitespaceOnly(code)) {
            return {
                stdout: "",
                stderr: "No code submitted in editor. Blank submissions cannot be executed or evaluated.",
                output: "",
                exit_code: 1,
                error: "Blank Code Submitted"
            };
        }

        const cleanLang = String(language ?? "").toLowerCase().trim();
        const isJs = cleanLang === 'javascript' || cleanLang === 'js' || cleanLang === 'node' || cleanLang === 'nodejs';

        const backend = await initBridge();
        if (backend) {
            if (typeof backend.startDirectSandbox === 'function' && ensureSandboxSignalListeners(backend)) {
                const batchRes = await desktopBridge.runBatchSandbox(
                    language,
                    code,
                    [{ id: 'custom', input: stdin }],
                    {
                        optimize: options?.optimize || '-O0',
                        timeLimit: options?.timeLimit || 2.0,
                        signal: options?.signal || null,
                    }
                );
                if (batchRes.results && batchRes.results.length > 0) {
                    return batchRes.results[0];
                }
                return {
                    stdout: "",
                    stderr: batchRes.compileError || (batchRes.cancelled ? "Execution cancelled." : "Execution failed."),
                    output: "",
                    exit_code: -1,
                    error: batchRes.compileError || (batchRes.cancelled ? "CANCELLED" : "Execution failed"),
                    cancelled: batchRes.cancelled,
                };
            }
            try {
                const rawResult = await backend.runDirectSandbox(String(language ?? ""), String(code ?? ""), String(stdin ?? ""));
                const res = safeJsonParse(rawResult, null);
                if (res) return res;
            } catch (_) {}
        }

        if (isJs) {
            return await executeJavaScript(code, stdin);
        }

        console.warn("[DesktopBridge] Evaluation engine not connected.");
        notifyEngineDisconnected();
        return {
            stdout: "",
            stderr: "Evaluation engine not connected. Please restart the application or rerun the code.",
            output: "",
            exit_code: -1,
            error: "ENGINE_NOT_CONNECTED",
            engineDisconnected: true
        };
    },

    getContests: async () => {
        const backend = await initBridge();
        if (backend) {
            const rawResult = await backend.getContests();
            return safeJsonParse(rawResult, []);
        } else {
            return [
                {
                    id: "practice_contest",
                    title: "SEED-IT Practice Contest (Mock)",
                    description: "General practice for C, C++, Java, and Python.",
                    startTime: "2026-01-01T00:00:00Z",
                    endTime: "2026-12-31T23:59:59Z",
                    questions: ["hello_world", "add_numbers", "even_odd", "factorial", "binary_search"]
                }
            ];
        }
    },

    getChallenges: async () => {
        const backend = await initBridge();
        if (backend) {
            const rawResult = await backend.getChallenges();
            return safeJsonParse(rawResult, []);
        } else {
            return [
                {
                    id: "hello_world",
                    title: "1. Hello, World!",
                    difficulty: "Easy",
                    description: "Write a program that outputs exactly \"Hello, World!\"",
                    category: "Fundamentals"
                },
                {
                    id: "add_numbers",
                    title: "2. Sum of Two Integers",
                    difficulty: "Easy",
                    description: "Write a program that reads two integers and prints their sum.",
                    category: "Fundamentals"
                },
                {
                    id: "even_odd",
                    title: "3. Even or Odd",
                    difficulty: "Easy",
                    description: "Determine if N is even or odd.",
                    category: "Fundamentals"
                },
                {
                    id: "factorial",
                    title: "4. Factorial of N",
                    difficulty: "Medium",
                    description: "Calculate the factorial of a given integer N.",
                    category: "Mathematics"
                },
                {
                    id: "binary_search",
                    title: "5. Binary Search",
                    difficulty: "Medium",
                    description: "Locate an element in a sorted list.",
                    category: "Algorithms"
                }
            ];
        }
    },

    saveUserProfileCache: async (uid, dataType, data) => {
        if (!uid) return false;
        const serialized = typeof data === 'string' ? data : JSON.stringify(data);
        const backend = await initBridge();
        if (backend && typeof backend.saveUserProfileCache === 'function') {
            try {
                return await backend.saveUserProfileCache(String(uid), String(dataType || 'daily_activity'), serialized);
            } catch (err) {
                console.warn('[DesktopBridge] saveUserProfileCache backend error:', err);
            }
        }
        // LocalStorage fallback
        try {
            localStorage.setItem(`user_profile_${uid}_${dataType}`, serialized);
            return true;
        } catch (_) {
            return false;
        }
    },

    loadUserProfileCache: async (uid, dataType) => {
        if (!uid) return null;
        const backend = await initBridge();
        if (backend && typeof backend.loadUserProfileCache === 'function') {
            try {
                const raw = await backend.loadUserProfileCache(String(uid), String(dataType || 'daily_activity'));
                if (raw) return safeJsonParse(raw, null);
            } catch (err) {
                console.warn('[DesktopBridge] loadUserProfileCache backend error:', err);
            }
        }
        // LocalStorage fallback
        try {
            const raw = localStorage.getItem(`user_profile_${uid}_${dataType}`);
            return safeJsonParse(raw, null);
        } catch (_) {
            return null;
        }
    }
};

function question_id_mock_map(id) {
    return id || "hello_world";
}

export default desktopBridge;
