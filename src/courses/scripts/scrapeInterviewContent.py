"""
Multi-site Interview & Placement scraper for the 8 technical & behavioral interview
courses under unique/seed-seb/frontend/src/courses/data/catalog/12-interview-placement/:
  (coding-assessment, core-cs, dsa, hr-interview, mock-interviews,
   programming, sql, technical-interview)

Note: analytical-reasoning, logical-reasoning, quantitative-aptitude, verbal-ability,
and aptitude-practice-papers are already complete with zero audit defects and are left intact.

Outputs:
  - Downloaded diagrams    -> unique/seed-seb/frontend/public/seed-contents/interview-images/
  - Structured JSON bundle -> C:\\Users\\ashok\\Downloads\\Development Works\\PI Scrapper\\interview_scraped_data.json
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
PUBLIC_IMG_DIR = FRONTEND_DIR / "public" / "seed-contents" / "interview-images"
SCRAPPER_DIR = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper")
OUT_JSON = SCRAPPER_DIR / "interview_scraped_data.json"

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

EXPLICIT_URLS = [
    # coding-assessment (OA & CP)
    ("coding-assessment", "https://www.geeksforgeeks.org/competitive-programming/competitive-programming-a-complete-guide/"),
    ("coding-assessment", "https://www.geeksforgeeks.org/dsa/two-pointers-technique/"),
    ("coding-assessment", "https://www.geeksforgeeks.org/dsa/window-sliding-technique/"),
    ("coding-assessment", "https://www.geeksforgeeks.org/dsa/binary-search/"),
    ("coding-assessment", "https://www.geeksforgeeks.org/dsa/prefix-sum-array-implementation-applications-competitive-programming/"),
    ("coding-assessment", "https://www.geeksforgeeks.org/dsa/greedy-algorithms/"),
    ("coding-assessment", "https://www.geeksforgeeks.org/dsa/dynamic-programming/"),
    ("coding-assessment", "https://www.geeksforgeeks.org/dsa/fast-io-for-competitive-programming/"),
    # core-cs
    ("core-cs", "https://www.geeksforgeeks.org/operating-systems/last-minute-notes-operating-systems/"),
    ("core-cs", "https://www.geeksforgeeks.org/dbms/last-minute-notes-dbms/"),
    ("core-cs", "https://www.geeksforgeeks.org/operating-systems/cpu-scheduling-in-operating-systems/"),
    ("core-cs", "https://www.geeksforgeeks.org/operating-systems/deadlock-in-os/"),
    ("core-cs", "https://www.geeksforgeeks.org/operating-systems/virtual-memory-in-operating-system/"),
    ("core-cs", "https://www.geeksforgeeks.org/computer-networks/tcp-ip-model/"),
    ("core-cs", "https://www.geeksforgeeks.org/computer-networks/computer-network-tutorials/"),
    ("core-cs", "https://www.geeksforgeeks.org/dbms/acid-properties-in-dbms/"),
    # dsa (Crash Course & Blind 75 patterns)
    ("dsa", "https://www.geeksforgeeks.org/dsa/must-do-coding-questions-for-companies-like-amazon-microsoft-adobe/"),
    ("dsa", "https://www.geeksforgeeks.org/dsa/top-100-data-structure-and-algorithms-dsa-interview-questions-topic-wise/"),
    ("dsa", "https://www.geeksforgeeks.org/dsa/linked-list-data-structure/"),
    ("dsa", "https://www.geeksforgeeks.org/dsa/binary-tree-data-structure/"),
    ("dsa", "https://www.geeksforgeeks.org/dsa/graph-data-structure-and-algorithms/"),
    ("dsa", "https://www.geeksforgeeks.org/dsa/heap-data-structure/"),
    ("dsa", "https://www.geeksforgeeks.org/dsa/trie-insert-and-search/"),
    ("dsa", "https://www.geeksforgeeks.org/dsa/topological-sorting/"),
    # programming
    ("programming", "https://www.geeksforgeeks.org/cpp/cpp-interview-questions/"),
    ("programming", "https://www.geeksforgeeks.org/java/java-interview-questions/"),
    ("programming", "https://www.geeksforgeeks.org/python/python-interview-questions/"),
    ("programming", "https://www.geeksforgeeks.org/javascript/javascript-interview-questions-and-answers/"),
    ("programming", "https://www.geeksforgeeks.org/cpp/object-oriented-programming-in-cpp/"),
    ("programming", "https://www.geeksforgeeks.org/java/object-oriented-programming-oops-concept-in-java/"),
    ("programming", "https://www.geeksforgeeks.org/python/python-oops-concepts/"),
    ("programming", "https://www.geeksforgeeks.org/cpp/the-c-standard-template-library-stl/"),
    # sql
    ("sql", "https://www.geeksforgeeks.org/sql/sql-interview-questions/"),
    ("sql", "https://www.geeksforgeeks.org/sql/sql-join-set-1-inner-left-right-and-full-joins/"),
    ("sql", "https://www.geeksforgeeks.org/sql/window-functions-in-sql/"),
    ("sql", "https://www.geeksforgeeks.org/dbms/indexing-in-databases-set-1/"),
    ("sql", "https://www.geeksforgeeks.org/sql/sql-tutorial/"),
    ("sql", "https://www.geeksforgeeks.org/dbms/normal-forms-in-dbms/"),
    ("sql", "https://www.geeksforgeeks.org/sql/sql-subquery/"),
    ("sql", "https://www.geeksforgeeks.org/sql/cte-in-sql/"),
    # hr-interview & mock-interviews & technical-interview
    ("hr-interview", "https://www.geeksforgeeks.org/software-engineering/top-hr-interview-questions-and-answers/"),
    ("hr-interview", "https://www.geeksforgeeks.org/software-engineering/software-engineering/"),
    ("hr-interview", "https://www.geeksforgeeks.org/software-engineering/software-development-life-cycle-sdlc/"),
    ("hr-interview", "https://www.geeksforgeeks.org/software-engineering/agile-software-development/"),
    ("mock-interviews", "https://www.geeksforgeeks.org/system-design/system-design-tutorial/"),
    ("mock-interviews", "https://www.geeksforgeeks.org/system-design/what-is-low-level-design-or-lld-learn-system-design/"),
    ("mock-interviews", "https://www.geeksforgeeks.org/software-engineering/code-review-best-practices/"),
    ("mock-interviews", "https://www.geeksforgeeks.org/software-engineering/software-testing-basics/"),
    ("technical-interview", "https://www.geeksforgeeks.org/dsa/complete-guide-to-time-complexity/"),
    ("technical-interview", "https://www.geeksforgeeks.org/dsa/recursion-algorithms/"),
    ("technical-interview", "https://www.geeksforgeeks.org/dsa/backtracking-algorithms/"),
    ("technical-interview", "https://www.geeksforgeeks.org/dsa/hashing-data-structure/"),
    ("technical-interview", "https://www.geeksforgeeks.org/system-design/microservices/"),
]

HR_BEHAVIORAL_MOCK_MCQS = [
    ("hr-interview", "What do the four letters in the STAR behavioral interview framework stand for?", ["Strategy, Tactics, Action, Review", "Situation, Task, Action, Result", "Scope, Timeline, Architecture, Release", "Summary, Testing, Analysis, Retrospective"], 1, "STAR stands for Situation, Task, Action, and Result to give concrete, evidence-backed behavioral answers."),
    ("hr-interview", "Which part of a STAR response should take the majority (~50–60%) of your speaking time?", ["Situation background details", "Personal Action steps you took and your technical reasoning", "Team organizational chart", "Unrelated future goals"], 1, "Interviewers evaluate your individual contribution and judgment most heavily during the Action portion."),
    ("hr-interview", "When an interviewer asks about your biggest weakness, which response strategy works best?", ["Claiming you have zero weaknesses or 'I work too hard'", "Naming a genuine, non-fatal skill gap along with concrete steps and measurable progress you've made to improve it", "Blaming former teammates for project failures", "Refusing to answer"], 1, "Self-awareness paired with actionable remediation signals maturity and coachability."),
    ("hr-interview", "How should you handle a question about a conflict with a teammate in a behavioral round?", ["Insist the teammate was completely incompetent", "Describe listening to their perspective, aligning around data/user goals, and reaching a constructive resolution", "Say you avoided all communication until deadlines passed", "Escalate immediately to upper management without discussion"], 1, "Strong conflict-resolution stories demonstrate empathy, objective data-driven tradeoffs, and team ownership."),
    ("hr-interview", "When discussing a project on your resume during an interview, what distinguishes strong candidates?", ["Listing buzzwords without knowing internals", "Explaining architecture choices, alternatives considered, bottlenecks faced, and concrete impact metrics", "Reading bullet points verbatim from PDF", "Claiming credit for every team member's work"], 1, "Ownership means articulating why decisions were made and what measurable outcomes resulted."),
    ("hr-interview", "What is the best time to ask thoughtful questions about engineering culture, roadmap, and onboarding?", ["Before greeting the interviewer", "During the closing Q&A segment after showing genuine preparation about the company", "Midway while writing a sorting algorithm", "Never ask any questions"], 1, "Prepared end-of-interview questions show genuine interest in role fit and engineering rigor."),
    ("hr-interview", "If asked about salary expectations early before scope is defined, what is a professional response?", ["Demanding an arbitrary number immediately", "Sharing you'd like to focus on role alignment first or providing a well-researched market range based on total compensation", "Saying any pay is fine including unpaid work", "Refusing politely to ever discuss compensation"], 1, "Researching market bands and deferring final figures until role scope is clear keeps negotiations collaborative."),
    ("hr-interview", "What does 'Ownership / Disagree and Commit' mean in engineering leadership rubrics?", ["Interrupting meetings until everyone agrees with you", "Voicing data-backed concerns respectfully during planning, then fully supporting the final team decision in execution", "Silently ignoring team architectural standards", "Rewriting teammate PRs secretly at night"], 1, "Healthy engineering teams debate openly before committing cleanly to shared execution."),
    ("hr-interview", "How do recruiters assess 'Why do you want to join our company?' answers?", ["Generic praise like 'You pay well and are famous'", "Specific alignment between the company's product/technical challenges and your engineering skills or growth goals", "Listing competitor weaknesses", "Unclear non-committal statements"], 1, "Tailored product awareness and technical alignment stand out immediately."),
    ("hr-interview", "When describing a production incident or mistake you caused, interviewers look for:", ["Covering up accountability", "Clear root-cause ownership, fast mitigation, blameless postmortem learnings, and preventive safeguards added afterward", "Proving you never make mistakes", "Delegating blame to QA"], 1, "Blameless postmortem mindset and systemic safeguards prove production maturity."),
    ("hr-interview", "Which resume metric format creates stronger signal in screening?", ["Worked on backend APIs", "Reduced p95 checkout API latency by 42% (from 380ms to 220ms) across 15k req/min by adding Redis caching", "Built various microservices using modern stack", "Helped team write tests"], 1, "Action verb + technical mechanism + quantified impact demonstrates clear engineering contribution."),
    ("hr-interview", "What should you do if an HR interviewer asks a question you genuinely don't recall specifics for?", ["Fabricate numbers confidently", "Be transparent, share what you remember accurately, and highlight how you would verify it", "Change the subject silently", "End the call"], 1, "Honesty preserves credibility far better than guesswork."),
    ("mock-interviews", "During a 45-minute live coding interview, what should you do in the FIRST 3–5 minutes?", ["Start typing code silently at top speed", "Clarify constraints, input types/bounds, null/empty edge cases, and confirm your plan + time/space complexity aloud", "Ask the interviewer to write the base function", "Optimize micro-constants before solving correctness"], 1, "Clarifying constraints and agreeing on the algorithm before coding prevents wasted implementation time."),
    ("mock-interviews", "What is the best step immediately after finishing writing your solution on a whiteboard or CoderPad?", ["Say 'I'm done' and wait in silence", "Walk line-by-line through a non-trivial trace AND edge-case inputs (empty, single element, duplicates, overflow) and state final complexity", "Delete half the code to try a trickier one-liner", "Immediately close the editor"], 1, "Proactive dry runs catch off-by-one bugs before the interviewer points them out."),
    ("mock-interviews", "When stuck mid-way in a technical mock interview, what communicates the strongest signal?", ["Going completely silent for 5 minutes", "Thinking aloud about brute-force bottlenecks, state invariants, and asking targeted clarifying thoughts while receptive to hints", "Repeating the prompt word for word", "Giving up immediately"], 1, "Verbalizing your reasoning lets the interviewer collaborate and nudge effectively."),
    ("mock-interviews", "How should a candidate structure a 45-minute System Design mock interview?", ["Jump straight into database table schemas in minute 1", "Clarify functional/non-functional requirements & scale estimates -> High-level API/architecture -> Deep-dive bottlenecks/data model -> Scaling/reliability", "Spend 35 minutes drawing frontend colors", "Use only one single machine with no caching"], 1, "Top-down structured design pacing covers breadth first and deep engineering tradeoffs second."),
    ("mock-interviews", "Which trade-off analysis most impresses mock coding interviewers?", ["Only knowing one brute-force loop", "Starting with a clear baseline O(N^2) intuition, identifying repeated work, and systematically optimizing to O(N log N) or O(N)", "Using obscure variable names `x1`, `q`, `zz`", "Skipping input validation"], 1, "Demonstrating iterative bottleneck elimination proves mastery over rote memorization."),
    ("mock-interviews", "Why should you test off-by-one boundaries explicitly during a dry run?", ["Arrays, binary search (`left <= right` vs `left < right`), and sliding windows fail most often at empty/1-element/boundary indices", "Because compilers don't check syntax", "Because complexity doubles otherwise", "Just to fill extra minutes"], 0, "Most live-coding bugs cluster around empty inputs, single-item arrays, and loop bounds."),
    ("mock-interviews", "In an architecture mock review, why calculate rough QPS and storage sizing upfront?", ["It has zero impact on design", "Order-of-magnitude traffic/storage estimates justify whether you need sharding, CDN, read replicas, or simple SQL", "To prove memorized textbook constants", "To avoid API contracts"], 1, "Back-of-the-envelope capacity estimates ground architecture decisions in realistic bottlenecks."),
    ("mock-interviews", "If the interviewer offers a subtle hint like 'Could you reduce extra space here?', how should you react?", ["Argue that space doesn't matter", "Pause, appreciate the hint, check if in-place pointers/bitmask/rolling variables apply, and evaluate the trade-off", "Ignore it and keep coding", "Restart from scratch silently"], 1, "Coachability and responsiveness to hints are explicitly scored in interview rubrics."),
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


def download_interview_image(img_url: str, base_url: str, prefix: str = "intv") -> str:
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
    return f"/seed-contents/interview-images/{local_name}"


def clean_container_imgs(container, base_url: str, prefix: str) -> list:
    imgs = []
    for im in list(container.find_all("img")):
        if not getattr(im, "attrs", None):
            continue
        src = im.get("data-src") or im.get("src") or ""
        local = download_interview_image(src, base_url, prefix=prefix)
        if local:
            im["src"] = local
            imgs.append(local)
        else:
            im.decompose()
    return imgs


def scrape_gfg_interview_articles() -> list:
    def parse_one(item):
        course, url = item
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
                "course": course,
                "url": url,
                "slug": url.rstrip("/").split("/")[-1],
                "title": title,
                "html": str(art_soup),
                "codeBlocks": codes[:6],
                "images": imgs[:4],
            }
        except Exception:
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=14) as pool:
        return [r for r in pool.map(parse_one, EXPLICIT_URLS) if r]


def scrape_gfg_extra_quizzes() -> list:
    mcqs = []
    endpoints = [
        ("hr-interview", "https://apiwrite.geeksforgeeks.org/quiz/gfg/?search=software%20engineering&page=1&page_size=25"),
        ("sql", "https://apiwrite.geeksforgeeks.org/quiz/gfg/?search=sql&page=1&page_size=25"),
        ("coding-assessment", "https://apiwrite.geeksforgeeks.org/quiz/gfg/?search=dsa&page=1&page_size=20"),
    ]
    slug_items, seen = [], set()
    for tag, url in endpoints:
        raw = fetch(url)
        if not raw:
            continue
        for qz in json.loads(raw).get("results", []):
            slug = qz.get("slug")
            if slug and slug not in seen:
                seen.add(slug)
                slug_items.append((tag, slug, qz.get("title") or slug))

    def parse_qz(item):
        tag, slug, qtitle = item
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
            eff_tag = "mock-interviews" if (tag == "hr-interview" and ("review" in qt.lower() or "design" in qt.lower() or "test" in qt.lower() or "agile" in qt.lower())) else tag
            out.append({
                "id": f"gfg-int-{q.get('id', len(out))}",
                "topic": eff_tag,
                "question": qt,
                "options": opts,
                "correctAnswer": corr,
                "explanation": expl or f"Correct answer: {opts[corr]}",
                "source": "geeksforgeeks_quiz",
            })
        return out

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        for res in pool.map(parse_qz, slug_items[:60]):
            mcqs.extend(res)
    return mcqs


def load_cached_interview_mcqs() -> list:
    mcqs = []
    # Curated HR + Mock Interview MCQ bank first
    for idx, (tag, q, opts, corr, expl) in enumerate(HR_BEHAVIORAL_MOCK_MCQS, 1):
        mcqs.append({
            "id": f"hr-mock-{idx}",
            "topic": tag,
            "question": q,
            "options": opts,
            "correctAnswer": corr,
            "explanation": expl,
            "source": "interview_rubric",
        })

    # Pull domain-authentic pools from cached bundles
    def add_from(fn: str, default_topic: str, topic_fn=None, cap: int = 350):
        p = SCRAPPER_DIR / fn
        if not p.exists():
            return
        data = json.loads(p.read_text(encoding="utf-8"))
        raw = data.get("mcqs", [])
        items = [q for v in raw.values() if isinstance(v, list) for q in v] if isinstance(raw, dict) else raw
        added = 0
        for q in items:
            if added >= cap:
                break
            if not isinstance(q, dict) or not q.get("question") or not q.get("options"):
                continue
            t = topic_fn(q) if topic_fn else default_topic
            if not t:
                continue
            qc = dict(q)
            qc["topic"] = t
            mcqs.append(qc)
            added += 1

    add_from("cs_scraped_data.json", "core-cs", cap=350)
    add_from("db_scraped_data.json", "sql", cap=350)
    add_from("dsa_scraped_data.json", "dsa", lambda q: "coding-assessment" if ("complexity" in q["question"].lower() or "search" in q["question"].lower() or "greedy" in q["question"].lower() or "dp" in q["question"].lower()) else "dsa", cap=450)
    add_from("prog_scraped_data.json", "programming", lambda q: "technical-interview" if str(q.get("topic") or "").lower() in ("java", "python") and len(q["question"]) > 50 else "programming", cap=450)
    add_from("sd_scraped_data.json", "technical-interview", lambda q: "mock-interviews" if any(k in q["question"].lower() for k in ("design", "scale", "cache", "shard", "latency")) else "technical-interview", cap=260)
    return mcqs


def main():
    t0 = time.time()
    print("[1/3] Scraping GeeksforGeeks Interview, DSA, Core CS, SQL & Behavioral guides + diagrams...")
    raw_arts = scrape_gfg_interview_articles()
    all_arts, seen_art = [], set()
    for a in raw_arts:
        sig = hashlib.md5(re.sub(r"[^a-z0-9]+", "", (a.get("title") or "").lower()).encode("utf-8")).hexdigest()
        if sig not in seen_art:
            seen_art.add(sig)
            all_arts.append(a)
    print(f"      -> {len(all_arts)} deduplicated interview articles")

    print("[2/3] Collecting Interview Prep MCQs (GFG SE/SQL/DSA + CoreCS/DB/DSA/Prog/SD + HR/Mock Rubrics)...")
    raw_mcqs = scrape_gfg_extra_quizzes() + load_cached_interview_mcqs()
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
