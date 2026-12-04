"""
Multi-site Software Testing & Security scraper for all 6 courses under:
  unique/seed-seb/frontend/src/courses/data/catalog/10-software-testing/
  (api-testing, automation-testing, manual-testing, performance-testing,
   security-testing, test-automation-frameworks)

Scrapes tutorials, localized architecture/testing diagrams, test code snippets, and MCQs from:
  1) GeeksforGeeks Software Testing & Cyber Security hubs (+ JMeter, k6, Postman, Selenium, Cypress, Cucumber)
  2) GeeksforGeeks Quiz API (Software Testing 98 quizzes, Security, API/Postman)
  3) IncludeHelp (Software Testing MCQs & Cyber Security MCQs)
  4) TPointTech (Software Testing MCQs & Cyber Security MCQs)
  5) GitHub Skill Assessment Quizzes (Cybersecurity, REST API) + cached REST/API MCQs

Outputs:
  - Downloaded diagrams    -> unique/seed-seb/frontend/public/seed-contents/testing-images/
  - Structured JSON bundle -> C:\\Users\\ashok\\Downloads\\Development Works\\PI Scrapper\\testing_scraped_data.json
"""

import concurrent.futures
import hashlib
import json
import os
import re
import time
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path
from bs4 import BeautifulSoup

SCRIPT_PATH = Path(__file__).resolve()
FRONTEND_DIR = SCRIPT_PATH.parent.parent.parent.parent
PUBLIC_IMG_DIR = FRONTEND_DIR / "public" / "seed-contents" / "testing-images"
SCRAPPER_DIR = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper")
SD_SCRAPED_JSON = SCRAPPER_DIR / "sd_scraped_data.json"
OUT_JSON = SCRAPPER_DIR / "testing_scraped_data.json"

HEADERS_HTML = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

SKIP_IMG_TOKENS = (
    "logo", "favicon", "facebook", "twitter", "linkedin", "whatsapp", "instagram",
    "youtube", "avatar", "author", "banner", "promo", "badge", "btn", "icon",
    "spinner", "pixel", "share", "arrow", "appstore", "playstore", "/ads/", "_ads", "-ads", "advert",
    "subscribe", "telegram", "discord", "gfg_200",
)

COURSE_PRIORITY = {
    "api-testing": ("api", "postman", "rest", "restful", "http", "status code", "json", "graphql", "swagger", "openapi", "soap", "oauth", "endpoint", "header", "bearer"),
    "performance-testing": ("performance", "jmeter", "load testing", "stress testing", "spike", "soak", "volume", "k6", "latency", "throughput", "concurrency", "bottleneck", "endurance", "scalability testing"),
    "security-testing": ("security", "penetration", "pentest", "owasp", "sql injection", "sqli", "xss", "csrf", "burp", "nmap", "vulnerability", "exploit", "encryption", "firewall", "malware", "phishing", "authentication"),
    "test-automation-frameworks": ("selenium", "playwright", "cypress", "testng", "cucumber", "bdd", "page object", "pom", "webdriver", "locator", "xpath", "css selector", "headless", "hybrid framework", "data-driven"),
    "automation-testing": ("automation", "automated", "regression", "smoke", "sanity", "unit testing", "integration testing", "ci/cd", "test pyramid", "mocking", "stub", "assertion", "junit"),
    "manual-testing": ("manual", "stlc", "sdlc", "test case", "test plan", "bug", "defect", "black box", "white box", "equivalence", "boundary value", "uat", "exploratory", "severity", "priority"),
}

EXPLICIT_URLS = [
    ("api-testing", "https://www.geeksforgeeks.org/software-testing/api-testing-in-software-testing/"),
    ("api-testing", "https://www.geeksforgeeks.org/software-testing/automating-api-testing-with-postman/"),
    ("api-testing", "https://www.geeksforgeeks.org/web-tech/introduction-postman-api-development/"),
    ("api-testing", "https://www.geeksforgeeks.org/software-testing/best-practices-for-rest-api-testing/"),
    ("api-testing", "https://www.geeksforgeeks.org/ethical-hacking/what-is-api-authentication-definition-and-working/"),
    ("api-testing", "https://www.geeksforgeeks.org/software-testing/difference-between-rest-api-and-soap-api/"),
    ("performance-testing", "https://www.geeksforgeeks.org/java/apache-jmeter-an-introduction/"),
    ("performance-testing", "https://www.geeksforgeeks.org/software-testing/performance-testing-software-testing/"),
    ("performance-testing", "https://www.geeksforgeeks.org/software-testing/software-testing-load-testing/"),
    ("performance-testing", "https://www.geeksforgeeks.org/software-testing/stress-testing-software-testing/"),
    ("performance-testing", "https://www.geeksforgeeks.org/software-testing/performance-testing-with-k6/"),
    ("performance-testing", "https://www.geeksforgeeks.org/software-testing/spike-testing-software-testing/"),
    ("performance-testing", "https://www.geeksforgeeks.org/software-testing/volume-testing/"),
    ("performance-testing", "https://www.geeksforgeeks.org/software-testing/soak-testing-software-testing/"),
    ("test-automation-frameworks", "https://www.geeksforgeeks.org/software-testing/data-driven-framework-in-selenium/"),
    ("test-automation-frameworks", "https://www.geeksforgeeks.org/software-testing/headless-browser-testing-with-selenium-using-java/"),
    ("test-automation-frameworks", "https://www.geeksforgeeks.org/software-testing/hybrid-framework-in-selenium/"),
    ("test-automation-frameworks", "https://www.geeksforgeeks.org/software-testing/introduction-to-cypress-testing-framework/"),
    ("test-automation-frameworks", "https://www.geeksforgeeks.org/software-testing/testng-overview/"),
    ("test-automation-frameworks", "https://www.geeksforgeeks.org/software-testing/what-is-cucumber-framework/"),
    ("test-automation-frameworks", "https://www.geeksforgeeks.org/software-testing/creating-and-running-your-first-cucumber-test/"),
    ("test-automation-frameworks", "https://www.geeksforgeeks.org/software-testing/page-object-model-pom-in-selenium/"),
    ("automation-testing", "https://www.geeksforgeeks.org/software-testing/automation-testing-software-testing/"),
    ("automation-testing", "https://www.geeksforgeeks.org/software-testing/software-engineering-differences-between-manual-and-automation-testing/"),
    ("manual-testing", "https://www.geeksforgeeks.org/software-testing/software-testing-manual-testing/"),
    ("manual-testing", "https://www.geeksforgeeks.org/software-testing/software-testing-tutorial/"),
    ("security-testing", "https://www.geeksforgeeks.org/software-testing/penetration-testing-software-engineering/"),
    ("security-testing", "https://www.geeksforgeeks.org/ethical-hacking/what-is-burp-suite/"),
    ("security-testing", "https://www.geeksforgeeks.org/ethical-hacking/types-of-sql-injection-sqli/"),
    ("security-testing", "https://www.geeksforgeeks.org/ethical-hacking/nmap-scanning-results/"),
    ("security-testing", "https://www.geeksforgeeks.org/computer-networks/nmap-scans-for-cyber-security-and-penetration-testing/"),
    ("security-testing", "https://www.geeksforgeeks.org/ethical-hacking/cyber-security-tutorial/"),
]


def fetch(url: str, timeout: int = 12, retries: int = 2) -> str:
    req = urllib.request.Request(url, headers=HEADERS_HTML)
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception:
            if attempt == retries - 1:
                return ""
            time.sleep(0.35 * (attempt + 1))
    return ""


def clean_text(text: str) -> str:
    text = (text or "").replace("\xa0", " ").replace("\u200b", "").replace("¶", "")
    text = re.sub(r"[ \t\r]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def download_testing_image(img_url: str, base_url: str, prefix: str = "qa") -> str:
    if not img_url or img_url.startswith("data:"):
        return ""
    if img_url.startswith("//"):
        img_url = "https:" + img_url
    elif img_url.startswith("/") or not img_url.startswith("http"):
        img_url = urllib.parse.urljoin(base_url, img_url)
    if not img_url.startswith("http"):
        return ""

    low = img_url.lower()
    if any(tok in low for tok in SKIP_IMG_TOKENS):
        return ""
    ext = os.path.splitext(urllib.parse.urlparse(img_url).path)[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"):
        return ""

    PUBLIC_IMG_DIR.mkdir(parents=True, exist_ok=True)
    h = hashlib.md5(img_url.encode("utf-8")).hexdigest()[:12]
    local_name = f"{prefix}-{h}{ext}"
    local_path = PUBLIC_IMG_DIR / local_name
    if not local_path.exists():
        try:
            req = urllib.request.Request(img_url, headers=HEADERS_HTML)
            with urllib.request.urlopen(req, timeout=10) as r:
                data = r.read()
            if not data or len(data) < 2000 or len(data) > 2_500_000:
                return ""
            local_path.write_bytes(data)
        except Exception:
            return ""
    return f"/seed-contents/testing-images/{local_name}"


def clean_container_imgs(container, base_url: str, prefix: str) -> list:
    imgs = []
    for im in list(container.find_all("img")):
        if not getattr(im, "attrs", None):
            continue
        src = im.get("data-src") or im.get("src") or ""
        local = download_testing_image(src, base_url, prefix=prefix)
        if local:
            im["src"] = local
            imgs.append(local)
        else:
            im.decompose()
    return imgs


def infer_course(text: str, default_course: str = "manual-testing") -> str:
    low = text.lower()
    best_c, best_h = default_course, 0
    for c, kws in COURSE_PRIORITY.items():
        h = sum(1 for k in kws if re.search(rf"\b{re.escape(k)}\b", low))
        if h > best_h:
            best_h = h
            best_c = c
    return best_c


def scrape_gfg_testing() -> list:
    per_course = {c: [] for c in COURSE_PRIORITY}
    seen_url = set()

    for course, u in EXPLICIT_URLS:
        if u not in seen_url:
            seen_url.add(u)
            per_course[course].append((u, True))

    for default_c, hub in [
        ("manual-testing", "https://www.geeksforgeeks.org/software-testing/software-testing-tutorial/"),
        ("security-testing", "https://www.geeksforgeeks.org/ethical-hacking/cyber-security-tutorial/"),
    ]:
        h = fetch(hub)
        if not h:
            continue
        links = sorted(set(re.findall(r'https://www\.geeksforgeeks\.org/(?:software-testing|ethical-hacking|computer-networks|web-tech|java|python)/[a-z0-9-]+/?', h)))
        for ln in links:
            low = ln.lower()
            if any(b in low for b in ("quiz", "-gq", "interview-questions", "cheat-sheet", "projects")):
                continue
            if ln in seen_url:
                continue
            seen_url.add(ln)
            slug_txt = low.rstrip("/").split("/")[-1].replace("-", " ")
            tgt = infer_course(slug_txt, default_c)
            per_course[tgt].append((ln, False))

    items = []
    for c, entries in per_course.items():
        for u, pinned in entries[:26]:
            items.append((u, c, pinned))

    def parse_one(item):
        url, course, pinned = item
        try:
            p = fetch(url)
            if not p:
                return None
            ps = BeautifulSoup(p, "html.parser")
            nd = ps.find("script", id="__NEXT_DATA__")
            if not nd or not nd.string:
                return None
            pp = json.loads(nd.string).get("props", {}).get("pageProps", {})
            post = pp.get("postDataFromWriteApi") or pp.get("postData") or {}
            post_html = post.get("post_content") or ""
            title = clean_text(post.get("post_title") or url.rstrip("/").split("/")[-1])
            if len(post_html) < 400:
                return None
            art_soup = BeautifulSoup(post_html, "html.parser")
            imgs = clean_container_imgs(art_soup, url, prefix=f"gfg-{course[:4]}")
            codes = []
            for pre in art_soup.find_all("pre"):
                for br in pre.find_all("br"):
                    br.replace_with("\n")
                c = pre.get_text("", strip=False).strip("\n\r")
                if len(c) >= 18:
                    codes.append(c)
            return {
                "source": "geeksforgeeks",
                "course": course if pinned else infer_course(f"{title} {url.replace('-', ' ')}", course),
                "url": url,
                "slug": url.rstrip("/").split("/")[-1],
                "title": title,
                "html": str(art_soup),
                "codeBlocks": codes[:6],
                "images": imgs[:3],
            }
        except Exception:
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=14) as pool:
        return [r for r in pool.map(parse_one, items) if r]


def scrape_gfg_testing_quizzes() -> list:
    mcqs = []
    endpoints = [
        ("manual-testing", "https://apiwrite.geeksforgeeks.org/quiz/gfg/?search=software%20testing&page=1&page_size=100"),
        ("security-testing", "https://apiwrite.geeksforgeeks.org/quiz/gfg/?search=security&page=1&page_size=20"),
        ("security-testing", "https://apiwrite.geeksforgeeks.org/quiz/gfg/?search=cybersecurity&page=1&page_size=20"),
        ("api-testing", "https://apiwrite.geeksforgeeks.org/quiz/gfg/?search=api&page=1&page_size=20"),
    ]
    slug_items, seen = [], set()
    for default_tag, url in endpoints:
        raw = fetch(url)
        if not raw:
            continue
        for qz in json.loads(raw).get("results", []):
            slug = qz.get("slug")
            if slug and slug not in seen:
                seen.add(slug)
                slug_items.append((slug, qz.get("title") or slug, default_tag))

    def parse_qz(item):
        slug, qtitle, default_tag = item
        raw = fetch(f"https://apiwrite.geeksforgeeks.org/quiz/gfg/{slug}/")
        if not raw:
            return []
        try:
            data = json.loads(raw)
        except Exception:
            return []
        out = []
        for q in data.get("results", []):
            qt = clean_text(BeautifulSoup(q.get("question") or "", "html.parser").get_text(" ", strip=True))
            if len(qt) < 12:
                continue
            answers = sorted(q.get("answers") or [], key=lambda a: a.get("sort_order", 0))
            opts, corr = [], -1
            for a in answers[:4]:
                ot = clean_text(BeautifulSoup(a.get("answer") or "", "html.parser").get_text(" ", strip=True))
                if not ot:
                    continue
                if a.get("correct") and corr == -1:
                    corr = len(opts)
                opts.append(ot[:350])
            if len(opts) < 2 or corr == -1:
                continue
            while len(opts) < 4:
                opts.append("None of the above")
            expl = clean_text(BeautifulSoup(q.get("explanation") or "", "html.parser").get_text(" ", strip=True))
            out.append({
                "id": f"gfg-qa-{q.get('id', len(out))}",
                "topic": infer_course(f"{qtitle} {slug} {qt}", default_tag),
                "question": qt,
                "options": opts,
                "correctAnswer": corr,
                "explanation": expl or f"Correct answer: {opts[corr]}",
                "source": "geeksforgeeks_quiz",
            })
        return out

    with concurrent.futures.ThreadPoolExecutor(max_workers=14) as pool:
        for res in pool.map(parse_qz, slug_items[:120]):
            mcqs.extend(res)
    return mcqs


def scrape_includehelp_testing() -> list:
    mcqs = []
    urls = [
        ("manual-testing", "https://www.includehelp.com/mcq/software-testing-mcqs.aspx"),
        ("security-testing", "https://www.includehelp.com/mcq/cyber-security-mcqs.aspx"),
    ]
    for topic_tag, url in urls:
        h = fetch(url)
        if not h:
            continue
        s = BeautifulSoup(h, "html.parser")
        for ol in s.find_all("ol"):
            lis = [clean_text(li.get_text(" ", strip=True)) for li in ol.find_all("li", recursive=False)]
            if len(lis) < 2 or len(lis) > 5:
                continue
            q_parts, prev, steps = [], ol.find_previous_sibling(), 0
            while prev and steps < 5:
                if prev.name in ("p", "div", "h4", "h3"):
                    txt = clean_text(prev.get_text(" ", strip=True))
                    if txt and not txt.lower().startswith(("answer:", "explanation:", "discuss")):
                        q_parts.insert(0, txt)
                        if re.match(r"^\d+[\.)]\s+", txt) or "<b>" in str(prev) or "<strong>" in str(prev):
                            break
                    elif "answer:" in txt.lower():
                        break
                prev = prev.find_previous_sibling()
                steps += 1
            q_stem = re.sub(r"^\d+[\.)]\s*", "", "\n\n".join(q_parts)).strip()
            if not q_stem or len(q_stem) < 12:
                continue
            corr_idx, expl, nxt, fsteps = -1, "", ol.find_next_sibling(), 0
            while nxt and fsteps < 5:
                ntxt = clean_text(nxt.get_text(" ", strip=True))
                m_ans = re.search(r"Answer:\s*([A-Da-d])\b", ntxt, re.I)
                if m_ans:
                    corr_idx = "ABCD".index(m_ans.group(1).upper())
                elif "explanation:" in ntxt.lower():
                    after = re.sub(r"^Explanation:\s*", "", ntxt, flags=re.I).strip()
                    if after:
                        expl = after
                    else:
                        n2 = nxt.find_next_sibling()
                        if n2 and n2.name == "p":
                            expl = clean_text(n2.get_text(" ", strip=True))
                    break
                elif ntxt.lower().startswith("discuss"):
                    break
                nxt = nxt.find_next_sibling()
                fsteps += 1
            if corr_idx == -1 or corr_idx >= len(lis):
                continue
            opts = lis[:4]
            while len(opts) < 4:
                opts.append("None of the above")
            mcqs.append({
                "id": f"ih-qa-{len(mcqs) + 1}",
                "topic": infer_course(q_stem, topic_tag),
                "question": q_stem,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": expl or f"Correct answer: {opts[corr_idx]}",
                "source": "includehelp",
            })
    return mcqs


def scrape_tpt_testing() -> list:
    mcqs = []
    urls = [
        ("manual-testing", "https://www.tpointtech.com/software-testing-mcq"),
        ("security-testing", "https://www.tpointtech.com/cyber-security-mcq"),
    ]
    for topic_tag, url in urls:
        h = fetch(url)
        if not h:
            continue
        s = BeautifulSoup(h, "html.parser")
        for ol in s.find_all("ol"):
            lis = [clean_text(li.get_text(" ", strip=True)) for li in ol.find_all("li", recursive=False)]
            if len(lis) < 2 or len(lis) > 5:
                continue
            prev = ol.find_previous_sibling()
            if not prev:
                continue
            q_txt = re.sub(r"^\d+[\.)]\s*", "", clean_text(prev.get_text(" ", strip=True))).strip()
            if len(q_txt) < 10:
                continue
            ta = ol.find_next_sibling("div", class_="testanswer")
            if not ta:
                continue
            ta_txt = clean_text(ta.get_text(" ", strip=True))
            m_ans = re.search(r"Answer:\s*\(?([A-Da-d])\)?\b", ta_txt, re.I)
            if not m_ans:
                continue
            corr_idx = "ABCD".index(m_ans.group(1).upper())
            if corr_idx >= len(lis):
                continue
            opts = lis[:4]
            while len(opts) < 4:
                opts.append("None of the above")
            expl = re.sub(r"^.*?Explanation:\s*", "", ta_txt, flags=re.I).strip()
            mcqs.append({
                "id": f"tpt-qa-{len(mcqs) + 1}",
                "topic": infer_course(q_txt, topic_tag),
                "question": q_txt,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": expl if len(expl) > 10 and expl != ta_txt else f"Correct answer: {opts[corr_idx]}",
                "source": "tpointtech",
            })
    return mcqs


def scrape_ebazhanov_testing() -> list:
    mcqs = []
    sources = [
        ("security-testing", "cybersecurity/cybersecurity-quiz.md"),
        ("api-testing", "rest-api/rest-api-quiz.md"),
    ]
    for topic_tag, rel in sources:
        md = fetch(f"https://raw.githubusercontent.com/Ebazhanov/linkedin-skill-assessments-quizzes/main/{rel}")
        if not md:
            continue
        for blk in re.split(r"\n(?=####\s+Q\d+\.)", "\n" + md):
            m_hdr = re.match(r"####\s+Q\d+\.\s*(.+)", blk.strip())
            if not m_hdr:
                continue
            body = blk.strip()[m_hdr.end():]
            opt_split = re.split(r"\n(?=-\s+\[[xX ]\])", body, maxsplit=1)
            if len(opt_split) < 2:
                continue
            stem_extra = opt_split[0].strip()
            if "![" in stem_extra:
                continue
            q_stem = (m_hdr.group(1).strip() + ("\n\n" + stem_extra if stem_extra else "")).strip()
            raw_opts = re.split(r"(?:^|\n)(?=-\s+\[[xX ]\])", opt_split[1])
            opts, corr_idx, expl = [], -1, ""
            for o_raw in raw_opts:
                om = re.match(r"-\s+\[([xX ])\]\s*(.*)", o_raw, re.S)
                if not om:
                    continue
                is_corr = om.group(1).lower() == "x"
                o_body = om.group(2)
                exp_m = re.search(r"\n\*\*Explanation:\*\*\s*(.*)", o_body, re.S)
                if exp_m:
                    expl = clean_text(exp_m.group(1).split("\n[")[0])
                    o_body = o_body[:exp_m.start()]
                o_body = re.sub(r"\n\[[^\]]+\]\(https?://[^)]+\)\.?\s*$", "", o_body.strip(), flags=re.M)
                o_body = o_body.replace("&shy;", "").strip()
                o_body = re.sub(r"```[a-zA-Z0-9]*\n([\s\S]*?)```", lambda cm: re.sub(r"\s*\n\s*", " ", cm.group(1)).strip(), o_body)
                o_txt = clean_text(re.sub(r"\s+", " ", o_body))
                if not o_txt:
                    continue
                if is_corr and corr_idx == -1:
                    corr_idx = len(opts)
                opts.append(o_txt[:350])
            if len(opts) < 2 or corr_idx == -1 or corr_idx >= 4:
                continue
            opts = opts[:4]
            while len(opts) < 4:
                opts.append("None of the above")
            mcqs.append({
                "id": f"eb-qa-{len(mcqs) + 1}",
                "topic": topic_tag,
                "question": q_stem,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": expl or f"Correct answer: {opts[corr_idx]}",
                "source": "skill_assessment",
            })
    return mcqs


def load_cached_api_mcqs() -> list:
    if not SD_SCRAPED_JSON.exists():
        return []
    sd = json.loads(SD_SCRAPED_JSON.read_text(encoding="utf-8"))
    out = []
    for m in sd.get("mcqs", []):
        blob = f"{m.get('topic', '')} {m.get('question', '')}".lower()
        if any(k in blob for k in ("rest", "http", "status code", "api", "latency", "throughput", "load balanc", "rate limit", "oauth", "jwt")):
            q_copy = dict(m)
            q_copy["topic"] = infer_course(blob, "api-testing")
            out.append(q_copy)
    return out


def main():
    t0 = time.time()
    print("[1/3] Scraping GeeksforGeeks Software Testing & Cyber Security tutorials + diagrams...")
    gfg_arts = scrape_gfg_testing()
    all_arts, seen_art = [], set()
    for a in gfg_arts:
        sig = hashlib.md5(re.sub(r"[^a-z0-9]+", "", (a.get("title") or "").lower()).encode("utf-8")).hexdigest()
        if sig not in seen_art:
            seen_art.add(sig)
            all_arts.append(a)
    print(f"      -> {len(all_arts)} deduplicated articles")

    print("[2/3] Scraping Multi-Site MCQs (GFG Quizzes, IncludeHelp, TPointTech, Ebazhanov, Cached REST/API)...")
    raw_mcqs = []
    raw_mcqs.extend(scrape_gfg_testing_quizzes())
    print(f"      -> after GFG quizzes: {len(raw_mcqs)}")
    raw_mcqs.extend(scrape_includehelp_testing())
    print(f"      -> after IncludeHelp: {len(raw_mcqs)}")
    raw_mcqs.extend(scrape_tpt_testing())
    print(f"      -> after TPointTech:  {len(raw_mcqs)}")
    raw_mcqs.extend(scrape_ebazhanov_testing())
    raw_mcqs.extend(load_cached_api_mcqs())

    mcqs, seen_q = [], set()
    for q in raw_mcqs:
        sig = hashlib.md5(re.sub(r"\s+", " ", q["question"].lower()).strip().encode("utf-8")).hexdigest()
        if sig not in seen_q:
            seen_q.add(sig)
            mcqs.append(q)

    SCRAPPER_DIR.mkdir(parents=True, exist_ok=True)
    bundle = {
        "scrapedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
        "articles": all_arts,
        "mcqs": mcqs,
    }
    OUT_JSON.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")

    img_cnt = len(list(PUBLIC_IMG_DIR.glob("*"))) if PUBLIC_IMG_DIR.exists() else 0
    print(f"[3/3] Saved {len(all_arts)} articles, {len(mcqs)} unique MCQs, {img_cnt} local diagrams in {time.time() - t0:.1f}s")
    print("      Articles by course:", dict(Counter(a["course"] for a in all_arts)))
    print("      MCQs by topic:     ", dict(Counter(q["topic"] for q in mcqs)))


if __name__ == "__main__":
    main()
