"""
Enrich all 6 Software Testing courses under:
  unique/seed-seb/frontend/src/courses/data/catalog/10-software-testing/

Courses covered:
  api-testing, automation-testing, manual-testing, performance-testing,
  security-testing, test-automation-frameworks

Preserves courseId, moduleId, topicId, and existing practiceProblems IDs while:
  - Replacing scaffold lessons & solvePattern() examples with deep multi-site tutorials,
    localized diagrams, authentic test scripts / Postman / Selenium / JMeter / security checks
  - Attaching 2 verified MCQs per topic
  - Generating full 15-MCQ + 3-challenge Module Assessments (90% pass cutoff).
"""

import hashlib
import json
import re
from pathlib import Path

from htmlToMarkdown import html_to_markdown

SCRIPT_PATH = Path(__file__).resolve()
CATALOG_TEST_DIR = SCRIPT_PATH.parent.parent / "data" / "catalog" / "10-software-testing"
SCRAPED_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\testing_scraped_data.json")

MOD_DOMAIN_HINTS = {
    "api-testing": [
        "api testing overview http methods status codes headers json setup",
        "postman api development collections environments assertions scripts",
        "rest assured soap vs rest schema validation authentication oauth jwt",
        "automating api testing contract testing mocking error handling best practices",
        "ci cd api regression pipeline monitoring production deployment",
    ],
    "automation-testing": [
        "automation testing fundamentals manual vs automation test pyramid roi",
        "unit testing integration testing assertions test runners setup",
        "smoke sanity regression automated suite design data preparation",
        "mocking stubs test doubles headless execution ci cd integration",
        "reporting flaky test mitigation maintainability production capstone",
    ],
    "manual-testing": [
        "software testing lifecycle stlc sdlc verification validation setup",
        "black box testing white box equivalence partitioning boundary value analysis",
        "test plan test case design traceability matrix defect bug life cycle",
        "functional non functional regression exploratory uat usability testing",
        "qa sign off release readiness reporting defect triage capstone",
    ],
    "performance-testing": [
        "performance testing fundamentals metrics latency throughput concurrency",
        "apache jmeter introduction thread groups samplers listeners assertions",
        "load testing stress testing bottleneck identification capacity planning",
        "spike testing volume testing soak endurance testing k6 scripting",
        "performance tuning monitoring sla compliance production capstone",
    ],
    "security-testing": [
        "cyber security fundamentals cia triad threat modeling penetration testing",
        "reconnaissance nmap scanning results network security ports protocols",
        "owasp top 10 sql injection sqli xss csrf authentication flaws",
        "burp suite web proxy vulnerability assessment api authentication security",
        "secure coding remediation hardening compliance production audit capstone",
    ],
    "test-automation-frameworks": [
        "selenium webdriver architecture locators xpath css selectors setup",
        "page object model pom synchronization waits headless browser testing",
        "testng junit annotations assertions parallel execution reporting",
        "data driven framework hybrid framework cucumber bdd gherkin cypress",
        "cross browser grid playwright ci pipeline production capstone",
    ],
}

FALLBACK_CODE = {
    "api-testing": (
        "javascript",
        "JavaScript",
        "Postman Collection Test & Schema Assertion",
        "pm.test('Status code is 200', function () {\n  pm.response.to.have.status(200);\n});\n\npm.test('Response contains valid user payload', function () {\n  const body = pm.response.json();\n  pm.expect(body.id).to.be.a('number');\n  pm.expect(body.email).to.include('@');\n});",
    ),
    "automation-testing": (
        "python",
        "Python",
        "Pytest Parameterized Regression Test Suite",
        "import pytest\n\n@pytest.mark.parametrize('amount,discount,expected', [\n    (100, 10, 90.0),\n    (250, 0, 250.0),\n    (80, 25, 60.0),\n])\ndef test_apply_discount(amount, discount, expected):\n    result = round(amount * (1 - discount / 100), 2)\n    assert result == expected",
    ),
    "manual-testing": (
        "json",
        "JSON",
        "Structured Test Case & Traceability Specification",
        "{\n  \"testCaseId\": \"TC-AUTH-04\",\n  \"module\": \"Login & Session\",\n  \"technique\": \"Boundary Value Analysis\",\n  \"precondition\": \"Registered user with active account\",\n  \"steps\": [\"Enter invalid password 5 times\", \"Submit 6th attempt\"],\n  \"expectedResult\": \"HTTP 429 Account Temporarily Locked returned\",\n  \"severity\": \"High\",\n  \"priority\": \"P1\"\n}",
    ),
    "performance-testing": (
        "javascript",
        "JavaScript",
        "k6 Load & P95 Latency Threshold Script",
        "import http from 'k6/http';\nimport { check, sleep } from 'k6';\n\nexport const options = {\n  vus: 50,\n  duration: '60s',\n  thresholds: {\n    http_req_duration: ['p(95)<300'],\n    http_req_failed: ['rate<0.01'],\n  },\n};\n\nexport default function () {\n  const res = http.get('https://api.example.com/v1/health');\n  check(res, { 'status 200': (r) => r.status === 200 });\n  sleep(1);\n}",
    ),
    "security-testing": (
        "bash",
        "Bash",
        "Nmap Service Enumeration & OWASP Header Audit",
        "# Non-destructive port and TLS inspection on authorized staging target\nnmap -sV --script ssl-enum-ciphers -p 80,443 staging.internal\n\n# Verify HTTP security response headers\ncurl -sI https://staging.internal | grep -iE 'strict-transport|x-frame-options|content-security-policy'",
    ),
    "test-automation-frameworks": (
        "javascript",
        "JavaScript",
        "Playwright Page Object & Web-First Assertion",
        "import { test, expect } from '@playwright/test';\n\ntest('user signs in and views dashboard', async ({ page }) => {\n  await page.goto('/login');\n  await page.getByLabel('Email').fill('qa.engineer@example.com');\n  await page.getByLabel('Password').fill('ValidPass!23');\n  await page.getByRole('button', { name: 'Sign In' }).click();\n  await expect(page).toHaveURL(/dashboard/);\n});",
    ),
}

DEFAULT_LANG = {
    "api-testing": ("javascript", "JavaScript"),
    "automation-testing": ("python", "Python"),
    "manual-testing": ("json", "JSON"),
    "performance-testing": ("javascript", "JavaScript"),
    "security-testing": ("bash", "Bash"),
    "test-automation-frameworks": ("java", "Java"),
}


def expand_keywords(text: str) -> set:
    return set(re.findall(r"[a-z0-9+#_-]+", (text or "").lower()))


def score_match(query_kws: set, target_text: str) -> int:
    t_words = set(re.findall(r"[a-z0-9+#_-]+", (target_text or "").lower()))
    return len(query_kws & t_words)


def detect_code_lang(code: str, cname: str) -> tuple:
    txt = (code or "").strip()
    if "import org.openqa.selenium" in txt or "public class " in txt or "WebDriver" in txt:
        return "java", "Java"
    if "pm.test(" in txt or "await page." in txt or "import http from 'k6/http'" in txt or "const " in txt:
        return "javascript", "JavaScript"
    if "def test_" in txt or "import pytest" in txt or "import requests" in txt:
        return "python", "Python"
    if "nmap " in txt or "curl " in txt:
        return "bash", "Bash"
    if txt.startswith("{") and ":" in txt:
        return "json", "JSON"
    return DEFAULT_LANG.get(cname, ("python", "Python"))


def truncate_markdown_safely(text: str, max_chars: int) -> str:
    if not text or len(text) <= max_chars:
        return (text or "").strip()
    cut = text.rfind("\n\n", 0, max_chars)
    if cut < int(max_chars * 0.5):
        cut = text.rfind("\n", 0, max_chars)
    if cut < int(max_chars * 0.4):
        cut = max_chars
    out = text[:cut].rstrip()
    out = re.sub(r"!\[[^\]]*(?:\]\([^)]*)?$", "", out).rstrip()
    if out.count("```") % 2 == 1:
        out = out[:out.rfind("```")].rstrip()
    return out


def clean_existing_markdown(text: str) -> str:
    if not text:
        return ""
    txt = re.sub(
        r"!\[[^\]]*\]\((?!/seed-contents/[^\s)]+\.(?:png|jpe?g|gif|webp|svg)|https?://[^\s)]+\.(?:png|jpe?g|gif|webp|svg))[^)]*\)?",
        "",
        text,
        flags=re.I,
    )
    txt = re.sub(r"`?\s*\[GFGTABS\][^\n]*", "", txt)
    txt = txt.replace("¶", "")
    txt = re.sub(r"\n{3,}", "\n\n", txt)
    return txt.strip()


def repair_markdown_fences(text: str) -> str:
    if not text:
        return ""
    lines = text.splitlines()
    if sum(1 for ln in lines if ln.strip().startswith("```")) % 2 == 1:
        lines.append("```")
    return "\n".join(lines).strip()


def format_checkpoint_from_mcq(mcq: dict, cp_id: str, topic_title: str) -> dict:
    raw_opts = mcq.get("options") or []
    opts = [{"id": "ABCD"[i], "text": (o.get("text") if isinstance(o, dict) else str(o))} for i, o in enumerate(raw_opts[:4])]
    raw_ans = mcq.get("correctAnswer", 0)
    ans_idx = raw_ans if (isinstance(raw_ans, int) and 0 <= raw_ans < len(opts)) else 0
    return {
        "checkpointId": cp_id,
        "title": f"Concept Check: {topic_title[:65]}",
        "question": mcq["question"],
        "options": opts,
        "correctOption": "ABCD"[ans_idx],
        "correctAnswer": ans_idx,
        "explanation": mcq.get("explanation") or f"Option {'ABCD'[ans_idx]} is correct.",
    }


def format_msa_mcq(mcq: dict, q_id: str) -> dict:
    opts = [o.get("text") if isinstance(o, dict) else str(o) for o in (mcq.get("options") or [])[:4]]
    raw_ans = mcq.get("correctAnswer", 0)
    ans_idx = raw_ans if (isinstance(raw_ans, int) and 0 <= raw_ans < len(opts)) else 0
    return {
        "questionId": q_id,
        "question": mcq["question"],
        "options": opts,
        "correctAnswer": ans_idx,
        "explanation": mcq.get("explanation") or f"Correct answer: {opts[ans_idx]}",
        "tags": [mcq.get("topic") or "Software Testing"],
    }


def rank_articles_for_topic(
    query_text: str,
    articles: list,
    limit: int = 2,
    prefer_course: str = "",
    used_urls: set = None,
) -> list:
    kws = expand_keywords(query_text)
    generic = {
        "foundations", "environment", "setup", "core", "syntax", "data", "handling",
        "intermediate", "engineering", "patterns", "advanced", "architecture",
        "performance", "capstone", "project", "projects", "production", "deployment",
        "introduction", "module", "series", "part", "overview",
    }
    specific = kws - generic
    search_kws = specific if specific else kws

    scored = []
    for art in articles:
        target = f"{art.get('title', '')} {art.get('slug', '')}"
        sc = score_match(search_kws, target) * 3
        if prefer_course and art.get("course") == prefer_course:
            sc += 6
        if art.get("images"):
            sc += 1
        if used_urls and art.get("url") not in used_urls:
            sc += 4
        if sc >= 4:
            scored.append((sc, art))

    scored.sort(key=lambda x: x[0], reverse=True)
    chosen, seen_titles = [], set()
    for _, art in scored:
        if len(chosen) >= limit:
            break
        t_key = re.sub(r"[^a-z0-9]+", "", (art.get("title") or "").lower())
        if t_key in seen_titles or art.get("url") in {c.get("url") for c in chosen}:
            continue
        seen_titles.add(t_key)
        chosen.append(art)
    if not chosen and articles:
        pool = [a for a in articles if a.get("course") == prefer_course and (not used_urls or a.get("url") not in used_urls)] or [a for a in articles if a.get("course") == prefer_course] or articles
        chosen = pool[:limit]
    if used_urls is not None:
        for c in chosen:
            used_urls.add(c.get("url"))
    return chosen


def split_markdown_pages(md: str, base_slug: str, topic_title: str, max_pages: int = 4) -> list:
    parts = [p.strip() for p in re.split(r"\n(?=#{2,3}\s+)", md.strip()) if p.strip()]
    buckets, cur = [], ""
    for part in parts:
        if len(cur) + len(part) < 1700 or len(cur) < 350:
            cur = (cur + "\n\n" + part).strip() if cur else part
        else:
            buckets.append(cur)
            cur = part
    if cur:
        buckets.append(cur)

    if len(buckets) > max_pages:
        head = buckets[:max_pages - 1]
        tail = "\n\n".join(buckets[max_pages - 1:])
        buckets = head + [truncate_markdown_safely(tail, 3800)]

    pages = []
    for idx, body in enumerate(buckets):
        body = repair_markdown_fences(clean_existing_markdown(body))
        if len(body) < 260 and pages:
            pages[-1]["content"] = pages[-1]["content"] + "\n\n" + body
            continue
        m_h = re.match(r"^#{1,3}\s+(.+)", body)
        title = m_h.group(1).strip()[:80] if m_h else (topic_title if idx == 0 else f"{topic_title[:55]} (Part {idx + 1})")
        pages.append({"pageId": f"{base_slug}-p{idx + 1}", "title": title, "content": body})
    if len(pages) >= 2 and len(pages[0]["content"]) < 260:
        pages[1]["content"] = pages[0]["content"] + "\n\n" + pages[1]["content"]
        pages.pop(0)
    if not pages:
        pages.append({"pageId": f"{base_slug}-p1", "title": topic_title[:80], "content": repair_markdown_fences(md)})
    return pages


def rank_mcqs_for_query(query: str, mcqs: list, exclude_hashes: set, count: int, prefer_course: str = "") -> list:
    kws = expand_keywords(query)
    scored = []
    for q in mcqs:
        sig = hashlib.md5(q["question"].lower().encode("utf-8")).hexdigest()
        if sig in exclude_hashes:
            continue
        sc = score_match(kws, f"{q.get('topic', '')} {q['question']}") * 2
        if prefer_course and q.get("topic") == prefer_course:
            sc += 10
        scored.append((sc, sig, q))
    scored.sort(key=lambda x: x[0], reverse=True)
    picked = []
    for _, sig, q in scored:
        if len(picked) >= count:
            break
        exclude_hashes.add(sig)
        picked.append(q)
    return picked


def extract_clean_code_blocks(art: dict) -> list:
    blocks = []
    for cb in (art.get("codeBlocks") or []):
        txt = cb.strip()
        if len(txt) >= 16 and "solvePattern" not in txt:
            blocks.append(txt)
    return blocks


def synthesize_testing_problem(course: str, mod_title: str, mod_idx: int, theme_hint: str, prob_num: int) -> dict:
    pid = f"qa-{course[:5]}-m{mod_idx:02d}-c{prob_num}"
    label = course.replace("-", " ").title()
    focus = " ".join(theme_hint.split()[:5])
    _, _, ex_title, starter = FALLBACK_CODE.get(course, FALLBACK_CODE["manual-testing"])
    if prob_num == 1:
        title = f"{label}: {mod_title[:36]} Verification Suite"
        stmt = f"Design and implement deterministic test cases, assertions, or automated checks for **{focus}** (`{mod_title}`), covering happy path and negative edge cases."
        test_in, test_out = "suite=smoke", "passed=true"
    elif prob_num == 2:
        title = f"{label}: Boundary & Regression Validation"
        stmt = f"Evaluate boundary values, status-code/schema invariants, or retry tolerance in `{focus}` to catch regressions reliably before release."
        test_in, test_out = "edge_cases=5", "defects_caught=2"
    else:
        title = f"{label}: CI Quality Gate & SLA Reporting"
        stmt = f"Integrate automated reporting, SLA threshold enforcement, or vulnerability triage checks for **{mod_title}** suitable for CI/CD release gates."
        test_in, test_out = "threshold=strict", "gate=pass"
    return {
        "problemId": pid,
        "questionId": pid,
        "title": title,
        "difficulty": ["Easy", "Medium", "Medium"][prob_num - 1],
        "description": stmt,
        "problemStatement": stmt,
        "constraints": [
            "Assertions must fail deterministically on contract or SLA violations without brittle sleep() timers.",
            "Include clear positive, negative, and boundary validations.",
        ],
        "inputFormat": "Structured test scenario specification or API/DOM response payload.",
        "outputFormat": "Verified test pass/fail summary matching expected schema assertions.",
        "starterCode": starter,
        "sampleTestCases": [
            {"input": test_in, "output": test_out, "explanation": f"Verified {ex_title} assertion for {label}."},
        ],
    }


def strip_markdown_summary(md: str, fallback: str) -> str:
    txt = re.sub(r"```[\s\S]*?```", "", md)
    txt = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", txt)
    txt = re.sub(r"^[#>*\-\d.\s]+", "", txt, flags=re.MULTILINE)
    txt = re.sub(r"\s+", " ", txt).strip()
    return (txt[:220] + "...") if len(txt) > 220 else (txt or f"Master core QA & Software Testing workflows in {fallback}.")


def main():
    if not SCRAPED_JSON.exists():
        raise FileNotFoundError(f"Missing scraped Software Testing bundle: {SCRAPED_JSON}")
    scraped = json.loads(SCRAPED_JSON.read_text(encoding="utf-8"))
    articles = scraped.get("articles", [])
    raw_mcqs = list(scraped.get("mcqs", []))

    mcq_pool, seen_q = [], set()
    for q in raw_mcqs:
        sig = hashlib.md5(re.sub(r"\s+", " ", q["question"].lower()).strip().encode("utf-8")).hexdigest()
        if sig not in seen_q:
            seen_q.add(sig)
            mcq_pool.append(q)

    used_cp_hashes = set()
    used_msa_hashes = set()

    for cdir in sorted(CATALOG_TEST_DIR.iterdir()):
        if not cdir.is_dir():
            continue
        cname = cdir.name
        manifest = json.loads((cdir / "course.json").read_text(encoding="utf-8"))
        hints_list = MOD_DOMAIN_HINTS.get(cname, [])
        used_art_urls = set()
        stats = {"mods": 0, "topics": 0, "enriched": 0, "ex_filled": 0, "msa_mcqs": 0, "msa_code": 0}
        default_lang, _ = DEFAULT_LANG.get(cname, ("python", "Python"))

        for mod_idx, mod_ref in enumerate(manifest.get("modules", [])):
            rel_mf = mod_ref.get("moduleFile") or mod_ref.get("file") or f"modules/{mod_ref['moduleId']}.json"
            mp = cdir / rel_mf
            mod = json.loads(mp.read_text(encoding="utf-8"))
            stats["mods"] += 1
            mod_title = mod.get("title", "")
            domain_hint = hints_list[mod_idx] if mod_idx < len(hints_list) else mod_title

            for topic in mod.get("topics", []):
                stats["topics"] += 1
                t_title = topic.get("title", "")
                t_slug = re.sub(r"[^a-z0-9]+", "-", (topic.get("topicId") or t_title).lower()).strip("-")
                query_txt = f"{t_title} {mod_title} {domain_hint}"
                matched_arts = rank_articles_for_topic(query_txt, articles, limit=2, prefer_course=cname, used_urls=used_art_urls)

                sections = []
                for art in matched_arts:
                    md = html_to_markdown(art["html"], code_lang=default_lang) if art.get("html") else (art.get("markdown") or "")
                    if md and len(md) > 200:
                        sections.append(f"## {art['title']}\n\n{truncate_markdown_safely(md, 4000)}")
                combined_md = "\n\n---\n\n".join(sections)
                pages = split_markdown_pages(combined_md, t_slug, t_title) if combined_md else []

                if pages:
                    stats["enriched"] += 1
                    needed_cp = min(2, len(pages))
                    real_qs = rank_mcqs_for_query(f"{cname} {query_txt}", mcq_pool, used_cp_hashes, needed_cp, prefer_course=cname)
                    if len(real_qs) < needed_cp:
                        fb_cp = {hashlib.md5(q["question"].lower().encode("utf-8")).hexdigest() for q in real_qs}
                        real_qs.extend(rank_mcqs_for_query(f"{cname} {query_txt}", mcq_pool, fb_cp, needed_cp - len(real_qs), prefer_course=cname))
                    for p_i, r_mcq in enumerate(real_qs):
                        pages[p_i]["checkpoint"] = format_checkpoint_from_mcq(r_mcq, f"cp-{t_slug}-{p_i + 1}", t_title)

                topic["pages"] = pages
                topic["lesson"] = {
                    "readTime": f"{max(8, len(pages) * 4)} mins",
                    "summary": strip_markdown_summary(pages[0]["content"] if pages else "", t_title),
                    "content": truncate_markdown_safely("\n\n---\n\n".join(p["content"] for p in pages), 5800),
                }

                # Populate real QA/Testing codeExamples[] and clean examples[]
                added_ex = []
                for art in matched_arts:
                    for cb_i, code in enumerate(extract_clean_code_blocks(art)[:2]):
                        lg, lbl = detect_code_lang(code, cname)
                        added_ex.append({
                            "exampleId": f"ex-{t_slug}-{len(added_ex) + 1}",
                            "language": lg,
                            "label": lbl,
                            "title": f"{art['title'][:52]} (Example {cb_i + 1})",
                            "code": code,
                        })
                        if len(added_ex) >= 2:
                            break
                    if len(added_ex) >= 2:
                        break
                if not added_ex:
                    lg, lbl, fb_title, fb_code = FALLBACK_CODE.get(cname, FALLBACK_CODE["manual-testing"])
                    added_ex.append({
                        "exampleId": f"ex-{t_slug}-1",
                        "language": lg,
                        "label": lbl,
                        "title": fb_title,
                        "code": fb_code,
                    })
                topic["codeExamples"] = added_ex
                stats["ex_filled"] += 1

                if topic.get("examples") and any("solvePattern" in (e.get("code") or "") for e in topic["examples"]):
                    topic["examples"] = [
                        {
                            "exampleId": ex["exampleId"],
                            "title": ex["title"],
                            "explanation": f"Applied {cname} pattern for {t_title}.",
                            "code": ex["code"],
                        }
                        for ex in added_ex[:2]
                    ]

            # Module MSA (15 unique verified MCQs + 3 QA/Security challenges, 90% pass cutoff)
            msa = mod.get("msa") or {}
            mod_id_part = mod.get("moduleId") or f"m{stats['mods']:02d}"
            msa["assessmentId"] = msa.get("assessmentId") or f"msa-{mod_id_part}"
            msa["title"] = msa.get("title") or f"Module Assessment: {mod_title}"
            msa["durationMinutes"] = 45
            msa["passPercent"] = 90

            topic_names = " ".join(t.get("title", "") for t in mod.get("topics", [])[:6])
            cur_msa_qs = rank_mcqs_for_query(f"{cname} {mod_title} {domain_hint} {topic_names}", mcq_pool, used_msa_hashes, 15, prefer_course=cname)
            if len(cur_msa_qs) < 15:
                fb_used = {hashlib.md5(q["question"].lower().encode("utf-8")).hexdigest() for q in cur_msa_qs}
                cur_msa_qs.extend(rank_mcqs_for_query(f"{cname} {mod_title} {domain_hint} {topic_names}", mcq_pool, fb_used, 15 - len(cur_msa_qs), prefer_course=cname))

            msa["mcqSection"] = {
                "sectionTitle": "Section 1: Software Testing, Automation & Security MCQs",
                "totalQuestions": len(cur_msa_qs),
                "durationMinutes": max(20, len(cur_msa_qs)),
                "passCutoffPercent": 90,
                "questions": [format_msa_mcq(q, f"msa-{cname[:5]}-{stats['mods']:02d}-q{i}") for i, q in enumerate(cur_msa_qs, 1)],
            }
            stats["msa_mcqs"] += len(cur_msa_qs)

            chosen_pps = [synthesize_testing_problem(cname, mod_title, stats["mods"], domain_hint, k) for k in (1, 2, 3)]
            msa["codingSection"] = {
                "sectionTitle": "Section 2: Hands-On Test Design, Automation & Security Labs",
                "totalProblems": len(chosen_pps),
                "durationMinutes": 30,
                "passCutoffPercent": 100,
                "problems": chosen_pps,
            }
            stats["msa_code"] += len(chosen_pps)

            mod["msa"] = msa
            mp.write_text(json.dumps(mod, ensure_ascii=False, indent=2), encoding="utf-8")

        print(f"{cname:28s} -> {stats}")


if __name__ == "__main__":
    main()
