"""
Multi-site Databases scraper for all 6 courses under:
  unique/seed-seb/frontend/src/courses/data/catalog/04-databases/
  (database-design, mongodb, mysql, postgresql, redis, sql)

Scrapes tutorials, ER/architecture/indexing diagrams, queries/code, and MCQs from:
  1) W3Schools (SQL, MySQL, PostgreSQL, MongoDB)
  2) GeeksforGeeks Tutorials + Quiz API (SQL, MySQL, PostgreSQL, MongoDB, Redis, DBMS/DB-Design)
  3) TutorialsPoint Redis Tutorials (fallback + deep command coverage)
  4) IncludeHelp Database MCQs + DBMS Aptitude (DBMS, MySQL, MongoDB, Redis, T-SQL)
  5) TPointTech MCQs (DBMS, SQL)
  6) InterviewBix DBMS MCQs (/cse/database-systems)
  7) GitHub Skill Assessment Markdown Quizzes (MySQL, MongoDB, T-SQL, NoSQL)

Outputs:
  - Downloaded diagrams    -> unique/seed-seb/frontend/public/seed-contents/db-images/
  - Structured JSON bundle -> C:\\Users\\ashok\\Downloads\\Development Works\\PI Scrapper\\db_scraped_data.json
"""

import concurrent.futures
import hashlib
import json
import os
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path
from bs4 import BeautifulSoup

SCRIPT_PATH = Path(__file__).resolve()
FRONTEND_DIR = SCRIPT_PATH.parent.parent.parent.parent
PUBLIC_IMG_DIR = FRONTEND_DIR / "public" / "seed-contents" / "db-images"
OUT_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\db_scraped_data.json")

HEADERS_HTML = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}
HEADERS_AJAX = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "X-Requested-With": "XMLHttpRequest",
    "Accept": "application/json, text/javascript, */*; q=0.01",
}

SKIP_IMG_TOKENS = (
    "logo", "favicon", "facebook", "twitter", "linkedin", "whatsapp", "instagram",
    "youtube", "avatar", "author", "banner", "promo", "badge", "btn", "icon",
    "spinner", "pixel", "share", "arrow", "appstore", "playstore", "/ads/", "_ads", "-ads", "advert",
    "subscribe", "telegram", "discord",
)

ALL_DB_COURSES = ["database-design", "mongodb", "mysql", "postgresql", "redis", "sql"]


def fetch(url: str, ajax: bool = False, timeout: int = 14, retries: int = 2) -> str:
    req = urllib.request.Request(url, headers=HEADERS_AJAX if ajax else HEADERS_HTML)
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception:
            if attempt == retries - 1:
                return ""
            time.sleep(0.4 * (attempt + 1))
    return ""


def download_db_image(img_url: str, base_url: str, prefix: str = "db") -> str:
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
            with urllib.request.urlopen(req, timeout=12) as r:
                data = r.read()
            if not data or len(data) < 2000 or len(data) > 2_500_000:
                return ""
            local_path.write_bytes(data)
        except Exception:
            return ""
    return f"/seed-contents/db-images/{local_name}"


def clean_text(text: str) -> str:
    text = text.replace("\xa0", " ").replace("\u200b", "").replace("¶", "")
    text = re.sub(r"[ \t\r]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def strip_html(raw: str) -> str:
    if not raw:
        return ""
    return clean_text(BeautifulSoup(raw, "html.parser").get_text(" ", strip=True))


def clean_container_imgs(container, base_url: str, prefix: str) -> list:
    imgs = []
    for im in list(container.find_all("img")):
        if not getattr(im, "attrs", None):
            continue
        src = im.get("src") or im.get("data-src") or ""
        local = download_db_image(src, base_url, prefix=prefix)
        if local:
            im["src"] = local
            imgs.append(local)
        else:
            im.decompose()
    return imgs


# ---------------------------------------------------------------------------
# 1. W3Schools DB Tutorials (SQL, MySQL, PostgreSQL, MongoDB)
# ---------------------------------------------------------------------------
W3S_DB_HUBS = {
    "sql": "https://www.w3schools.com/sql/",
    "mysql": "https://www.w3schools.com/mysql/",
    "postgresql": "https://www.w3schools.com/postgresql/",
    "mongodb": "https://www.w3schools.com/mongodb/",
}


def scrape_w3s_db(course: str, hub_url: str) -> list:
    h = fetch(hub_url)
    if not h:
        return []
    s = BeautifulSoup(h, "html.parser")
    side = s.find(id="leftmenuinnerinner")
    links, seen = [], set()
    if side:
        for a in side.find_all("a", href=True):
            href = a["href"].split("#")[0]
            if not href or any(x in href for x in ("exercise", "quiz", "exam", "http", "ref_")):
                continue
            full = urllib.parse.urljoin(hub_url, href)
            if full not in seen:
                seen.add(full)
                links.append(full)

    def parse_one(url):
        try:
            p = fetch(url)
            if not p:
                return None
            ps = BeautifulSoup(p, "html.parser")
            main = ps.find(id="main")
            if not main:
                return None
            for rm in list(main.find_all(["script", "style", "form", "button"])):
                rm.decompose()
            for rm_cls in ("nextprev", "w3-btn", "w3-right", "exercisewindow", "user-profile-bottom-wrapper", "midcontentadcontainer"):
                for el in list(main.find_all(class_=re.compile(rm_cls))):
                    el.decompose()
            for el in list(main.find_all(id=re.compile("midcontentadcontainer|mypagediv|exercisecontainer|w3-exerciseform"))):
                el.decompose()
            h1 = main.find("h1")
            title = clean_text(h1.get_text(" ", strip=True)) if h1 else url.split("/")[-1]
            if "code challenge" in title.lower():
                return None
            imgs = clean_container_imgs(main, url, prefix=f"w3-{course}")
            codes = []
            for c_div in main.find_all(class_="w3-code"):
                c = c_div.get_text("\n", strip=False).strip()
                if len(c) >= 15:
                    codes.append(c)
                pre_tag = ps.new_tag("pre")
                pre_tag.string = c
                c_div.replace_with(pre_tag)
            if len(strip_html(str(main))) < 220:
                return None
            return {
                "source": "w3schools",
                "course": course,
                "url": url,
                "slug": url.split("/")[-1].replace(".asp", ""),
                "title": title,
                "html": str(main),
                "codeBlocks": list(dict.fromkeys(codes))[:5],
                "images": imgs[:4],
            }
        except Exception:
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        return [r for r in pool.map(parse_one, links[:65]) if r]


# ---------------------------------------------------------------------------
# 2. GeeksforGeeks DB Tutorials (all 6 tracks)
# ---------------------------------------------------------------------------
GFG_DB_HUBS = {
    "sql": ("https://www.geeksforgeeks.org/sql/sql-tutorial/", "/sql/"),
    "mysql": ("https://www.geeksforgeeks.org/mysql/mysql-tutorial/", "/mysql/"),
    "postgresql": ("https://www.geeksforgeeks.org/postgresql/postgresql-tutorial/", "/postgresql/"),
    "mongodb": ("https://www.geeksforgeeks.org/mongodb/mongodb-tutorial/", "/mongodb/"),
    "database-design": ("https://www.geeksforgeeks.org/dbms/dbms/", "/dbms/"),
    "redis": ("https://www.geeksforgeeks.org/dbms/redis-cache/", "/dbms/"),
}


def scrape_gfg_db(course: str, hub_url: str, path_part: str) -> list:
    h = fetch(hub_url)
    if not h:
        return []
    art_urls = {hub_url}
    for m in re.findall(rf'https://www\.geeksforgeeks\.org{re.escape(path_part)}[a-z0-9-]+/?', h):
        if "quiz" not in m and "-gq" not in m and "interview-questions" not in m:
            if course == "redis" and "redis" not in m:
                continue
            art_urls.add(m)
    if course == "redis":
        art_urls.update({
            "https://www.geeksforgeeks.org/dbms/redis-cache/",
            "https://www.geeksforgeeks.org/dbms/redis-data-structures/",
            "https://www.geeksforgeeks.org/system-design/what-is-redis/",
            "https://www.geeksforgeeks.org/system-design/redis-architecture/",
            "https://www.geeksforgeeks.org/devops/redis-persistence-rdb-vs-aof/",
        })

    def parse_one(url):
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
            imgs = clean_container_imgs(art_soup, url, prefix=f"gfg-{course}")
            codes = []
            for pre in art_soup.find_all("pre"):
                for br in pre.find_all("br"):
                    br.replace_with("\n")
                c = pre.get_text("", strip=False).strip("\n\r")
                if len(c) >= 15:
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

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        return [r for r in pool.map(parse_one, sorted(art_urls)[:75]) if r]


# ---------------------------------------------------------------------------
# 3. TutorialsPoint Redis Tutorials (strings, hashes, lists, sets, pub/sub, etc.)
# ---------------------------------------------------------------------------
def scrape_tp_redis() -> list:
    hub = "https://www.tutorialspoint.com/redis/index.htm"
    h = fetch(hub, timeout=12)
    if not h:
        return []
    links = [hub]
    for rel in re.findall(r'href="(/redis/[a-z0-9_]+\.htm)"', h):
        full = "https://www.tutorialspoint.com" + rel
        if full not in links and "quick_guide" not in full and "useful_resources" not in full:
            links.append(full)

    def parse_one(url):
        try:
            p = fetch(url, timeout=10)
            if not p:
                return None
            ps = BeautifulSoup(p, "html.parser")
            main = ps.find("div", class_="tutorial-content") or ps.find("div", id="mainContent")
            if not main:
                return None
            for rm in list(main.find_all(["script", "style", "button"])):
                rm.decompose()
            h1 = main.find("h1")
            title = clean_text(h1.get_text(" ", strip=True)) if h1 else url.split("/")[-1].replace(".htm", "").replace("_", " ").title()
            imgs = clean_container_imgs(main, url, prefix="tp-redis")
            codes = []
            for pre in main.find_all("pre"):
                c = pre.get_text("\n", strip=False).strip()
                if len(c) >= 15:
                    codes.append(c)
            if len(strip_html(str(main))) < 220:
                return None
            return {
                "source": "tutorialspoint",
                "course": "redis",
                "url": url,
                "slug": url.split("/")[-1].replace(".htm", ""),
                "title": title,
                "html": str(main),
                "codeBlocks": codes[:5],
                "images": imgs[:3],
            }
        except Exception:
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        return [r for r in pool.map(parse_one, links[:22]) if r]


# ---------------------------------------------------------------------------
# 4. DB MCQ Scrapers (GFG API, IncludeHelp, TPointTech, InterviewBix, Ebazhanov)
# ---------------------------------------------------------------------------
EBAZHANOV_DB = {
    "mysql": ["mysql/mysql-quiz.md"],
    "mongodb": ["mongodb/mongodb-quiz.md", "nosql/nosql-quiz.md"],
    "sql": ["t-sql/t-sql-quiz.md"],
}

IH_DB_MCQS = {
    "database-design": [
        "https://www.includehelp.com/mcq/dbms-multiple-choice-questions-mcqs-and-answers.aspx",
        "https://www.includehelp.com/dbms/aptitude-questions-and-answers.aspx",
    ],
    "mysql": ["https://www.includehelp.com/mcq/mysql-mcqs.aspx"],
    "mongodb": ["https://www.includehelp.com/mcq/mongodb-multiple-choice-questions-mcqs.aspx"],
    "redis": ["https://www.includehelp.com/mcq/redis-mcqs.aspx"],
    "sql": [
        "https://www.includehelp.com/mcq/transact-sql-t-sql-mcqs.aspx",
        "https://www.includehelp.com/mcq/sqlite-mcqs.aspx",
        "https://www.includehelp.com/mcq/mariadb-mcqs.aspx",
    ],
}

TPT_DB_MCQS = {
    "database-design": ["https://www.tpointtech.com/dbms-mcq"],
    "sql": ["https://www.tpointtech.com/sql-mcq"],
}

GFG_DB_QUIZZES = {
    "sql": [
        "sql-gq",
        "sql-aggregation-functions-constraints-quiz",
        "sql-basics-quiz-questions",
        "sql-crud-operations-quiz",
        "sql-indexes-transactions-quiz",
        "sql-joins-functions-quiz",
        "sql-operators-quiz",
        "sql-query-based-questions-quiz",
    ],
    "mysql": ["mysql-quiz"],
}


def scrape_ebazhanov_db() -> dict:
    out = {c: [] for c in ALL_DB_COURSES}
    for course, paths in EBAZHANOV_DB.items():
        seen = set()
        for rel in paths:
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
                sig = hashlib.md5(q_stem.lower().encode("utf-8")).hexdigest()
                if sig in seen:
                    continue
                seen.add(sig)
                out[course].append({
                    "id": f"eb-{course}-{len(out[course]) + 1}",
                    "topic": course,
                    "question": q_stem,
                    "options": opts,
                    "correctAnswer": corr_idx,
                    "explanation": expl or f"Correct answer: {opts[corr_idx]}",
                    "source": "skill_assessment",
                })
    return out


def scrape_includehelp_db() -> dict:
    out = {c: [] for c in ALL_DB_COURSES}
    seen_q = set()

    def parse_ih_page(url, course):
        h = fetch(url)
        if not h:
            return []
        s = BeautifulSoup(h, "html.parser")
        res = []
        for ol in s.find_all("ol"):
            raw_lis = ol.find_all("li", recursive=False)
            lis = [clean_text(li.get_text(" ", strip=True)) for li in raw_lis]
            if len(lis) < 2 or len(lis) > 5:
                continue
            q_parts, prev, steps = [], ol.find_previous_sibling(), 0
            while prev and steps < 5:
                if prev.name == "pre":
                    q_parts.insert(0, f"```\n{prev.get_text('', strip=False).strip()}\n```")
                elif prev.name in ("p", "div", "h4", "h3"):
                    txt = clean_text(prev.get_text(" ", strip=True))
                    if txt and not txt.lower().startswith(("answer:", "answer & explanation", "explanation:", "discuss", "correct answer")):
                        q_parts.insert(0, txt)
                        if re.match(r"^\d+[\.)]\s+", txt) or "<b>" in str(prev) or "<strong>" in str(prev):
                            break
                    elif "answer:" in txt.lower() or "correct answer" in txt.lower():
                        break
                prev = prev.find_previous_sibling()
                steps += 1
            q_stem = re.sub(r"^\d+[\.)]\s*", "", "\n\n".join(q_parts)).strip()
            if not q_stem or len(q_stem) < 12:
                continue
            corr_idx = -1
            for idx_li, li in enumerate(raw_lis):
                if li.find("a", class_="cor"):
                    corr_idx = idx_li
                    break
            expl, nxt, fsteps = "", ol.find_next_sibling(), 0
            while nxt and fsteps < 6:
                classes = nxt.get("class") or []
                ntxt = clean_text(nxt.get_text(" ", strip=True))
                if "answer" in classes and nxt.name == "div":
                    m_num = re.search(r"Correct answer:\s*(\d+)", ntxt, re.I)
                    if m_num and corr_idx == -1:
                        corr_idx = int(m_num.group(1)) - 1
                    ps = [clean_text(p.get_text(" ", strip=True)) for p in nxt.find_all("p")]
                    ps = [p for p in ps if p and not p.lower().startswith("correct answer:")]
                    if ps:
                        expl = " ".join(ps)
                    break
                m_ans = re.search(r"Answer:\s*([A-Da-d])\b", ntxt, re.I)
                if m_ans and corr_idx == -1:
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
            res.append({
                "id": f"ih-{course}-{len(res) + 1}",
                "topic": url.split("/")[-1].replace(".aspx", ""),
                "question": q_stem,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": expl or f"Correct answer: {opts[corr_idx]}",
                "source": "includehelp",
            })
        return res

    for course, urls in IH_DB_MCQS.items():
        expanded = []
        for u in urls:
            expanded.append(u)
            if "aptitude-questions-and-answers.aspx" in u:
                h = fetch(u)
                if h:
                    base_dir = u.rsplit("/", 1)[0] + "/"
                    for rel in re.findall(r'href="([a-z0-9-]+-(?:aptitude-questions-and-answers|mcq|questions)[a-z0-9-]*\.aspx)"', h, re.I):
                        full = urllib.parse.urljoin(base_dir, rel)
                        if full not in expanded:
                            expanded.append(full)
        for u in expanded[:20]:
            for it in parse_ih_page(u, course):
                sig = hashlib.md5(it["question"].lower().encode("utf-8")).hexdigest()
                if sig not in seen_q:
                    seen_q.add(sig)
                    out[course].append(it)
    return out


def scrape_tpointtech_db() -> dict:
    out = {c: [] for c in ALL_DB_COURSES}
    for course, urls in TPT_DB_MCQS.items():
        seen = set()
        for url in urls:
            h = fetch(url)
            if not h:
                continue
            s = BeautifulSoup(h, "html.parser")
            for pq in s.find_all("p", class_="pq"):
                q_stem = re.sub(r"^\d+\)\s*", "", clean_text(pq.get_text(" ", strip=True))).strip()
                ol = pq.find_next_sibling("ol")
                if not ol or not q_stem:
                    continue
                opts = [clean_text(li.get_text(" ", strip=True)) for li in ol.find_all("li", recursive=False)]
                if len(opts) < 2:
                    continue
                ans_div = ol.find_next_sibling("div", class_="testanswer")
                if not ans_div:
                    nxt, steps = ol.find_next_sibling(), 0
                    while nxt and steps < 5:
                        if nxt.name == "div" and "testanswer" in (nxt.get("class") or []):
                            ans_div = nxt
                            break
                        nxt = nxt.find_next_sibling()
                        steps += 1
                if not ans_div:
                    continue
                atxt = clean_text(ans_div.get_text(" ", strip=True))
                m_ans = re.search(r"Answer:\s*([a-dA-D])\b", atxt)
                if not m_ans:
                    continue
                corr_idx = "abcd".index(m_ans.group(1).lower())
                if corr_idx >= len(opts):
                    continue
                opts = opts[:4]
                while len(opts) < 4:
                    opts.append("None of the above")
                m_expl = re.search(r"Explanation:\s*(.+)$", atxt, re.I)
                expl = m_expl.group(1).strip() if m_expl else f"Correct answer: {opts[corr_idx]}"
                sig = hashlib.md5(q_stem.lower().encode("utf-8")).hexdigest()
                if sig in seen:
                    continue
                seen.add(sig)
                out[course].append({
                    "id": f"tpt-{course}-{len(out[course]) + 1}",
                    "topic": course,
                    "question": q_stem,
                    "options": opts,
                    "correctAnswer": corr_idx,
                    "explanation": expl,
                    "source": "tpointtech",
                })
    return out


def scrape_gfg_db_quizzes() -> dict:
    out = {c: [] for c in ALL_DB_COURSES}
    for course, slugs in GFG_DB_QUIZZES.items():
        for slug in slugs:
            raw = fetch(f"https://apiwrite.geeksforgeeks.org/quiz/gfg/{slug}/?page=1&page_size=60", timeout=12)
            if not raw:
                continue
            try:
                rows = json.loads(raw).get("results") or []
            except Exception:
                continue
            for r in rows:
                q_soup = BeautifulSoup(r.get("question") or "", "html.parser")
                for pre in q_soup.find_all("pre"):
                    pre.replace_with(f"\n```\n{pre.get_text()}\n```\n")
                q_text = clean_text(q_soup.get_text("\n", strip=False))
                answers = r.get("answers") or []
                opts, corr_idx = [], -1
                for a_i, ans in enumerate(answers[:4]):
                    opts.append(strip_html(ans.get("answer") or ""))
                    if ans.get("correct"):
                        corr_idx = a_i
                if len(opts) < 2 or corr_idx == -1 or not q_text:
                    continue
                while len(opts) < 4:
                    opts.append("None of the above")
                expl = strip_html(r.get("explanation") or "") or f"Correct answer: {opts[corr_idx]}"
                out[course].append({
                    "id": f"gfgq-{course}-{r.get('id', len(out[course]))}",
                    "topic": slug,
                    "question": q_text,
                    "options": opts,
                    "correctAnswer": corr_idx,
                    "explanation": expl,
                    "source": "gfg_quiz",
                })
    return out


def scrape_interviewbix_dbms() -> list:
    html_txt = fetch("https://interviewbix.com/cse")
    if not html_txt:
        return []
    soup = BeautifulSoup(html_txt, "html.parser")
    # Find database-systems link
    db_sec = None
    for a in soup.find_all("a", href=True):
        if "/cse/database-systems/" in a["href"]:
            db_sec = a["href"].split("/")[-1]
            break
    if not db_sec:
        return []
    page_html = fetch(f"https://interviewbix.com/cse/database-systems/{db_sec}")
    sec_ids = [db_sec]
    for sid in re.findall(r"section_change\(\s*'[^']+'\s*,\s*'[^']+'\s*,\s*'(\d+)'\s*\)", page_html):
        if sid not in sec_ids:
            sec_ids.append(sid)
    out, seen = [], set()
    for sid in sec_ids:
        pg, max_pg = 1, 1
        while pg <= max_pg and pg <= 15:
            raw = fetch(f"https://interviewbix.com/get/cse/database-systems/{sid}?page={pg}", ajax=True)
            if not raw:
                break
            try:
                data = json.loads(raw).get("data") or {}
                hdata = data.get("htmldata") or ""
                phtml = data.get("pagination") or ""
            except Exception:
                break
            if not hdata:
                break
            s = BeautifulSoup(hdata, "html.parser")
            if phtml:
                ps = BeautifulSoup(phtml, "html.parser")
                for el in ps.find_all(["a", "span"]):
                    t = el.get_text(strip=True)
                    if t.isdigit():
                        max_pg = max(max_pg, int(t))
            for og in s.find_all(id=re.compile(r"^s_q_oc_(\d+)$")):
                q_idx = og["id"].split("_")[-1]
                card = og.parent
                li = card.find("li") if card else None
                if not li:
                    continue
                q_stem = clean_text(li.get_text("\n", strip=False))
                opts, corr_idx = [], 0
                for o_num, letter in enumerate(("A", "B", "C", "D"), 1):
                    oc = card.find(id=f"tdOptionNo_{letter}_{q_idx}")
                    if oc and "answer" in (oc.get("class") or []) and "not-answer" not in (oc.get("class") or []):
                        corr_idx = o_num - 1
                    ob = card.find(id=f"s_qo_{o_num}_{q_idx}")
                    if ob:
                        opts.append(clean_text(ob.get_text(" ", strip=True)))
                if len(opts) < 2 or not q_stem:
                    continue
                while len(opts) < 4:
                    opts.append("None of the above")
                sig = hashlib.md5(q_stem.lower().encode("utf-8")).hexdigest()
                if sig in seen:
                    continue
                seen.add(sig)
                out.append({
                    "id": f"ib-dbms-{sid}-{pg}-{q_idx}",
                    "topic": "database-design",
                    "question": q_stem,
                    "options": opts,
                    "correctAnswer": corr_idx,
                    "explanation": f"Correct answer: {opts[corr_idx]}",
                    "source": "interviewbix",
                })
            pg += 1
    return out


def main():
    t0 = time.time()
    articles_by_course = {c: [] for c in ALL_DB_COURSES}
    mcqs_by_course = {c: [] for c in ALL_DB_COURSES}

    for course in ALL_DB_COURSES:
        print(f"Scraping tutorials for {course.upper()}...")
        w3 = scrape_w3s_db(course, W3S_DB_HUBS[course]) if course in W3S_DB_HUBS else []
        gfg = scrape_gfg_db(course, *GFG_DB_HUBS[course]) if course in GFG_DB_HUBS else []
        tp = scrape_tp_redis() if course == "redis" else []
        articles_by_course[course].extend(gfg + w3 + tp)
        print(f"  {course:16}: GFG={len(gfg)}, W3S={len(w3)}, TP={len(tp)}")

    print("Scraping DB MCQs (SkillAssess, IncludeHelp, TPointTech, GFG, InterviewBix)...")
    for src_name, fn in (
        ("SkillAssess", scrape_ebazhanov_db),
        ("IncludeHelp", scrape_includehelp_db),
        ("TPointTech", scrape_tpointtech_db),
        ("GFG_API", scrape_gfg_db_quizzes),
    ):
        res = fn()
        for c, items in res.items():
            if items:
                mcqs_by_course[c].extend(items)
                print(f"  {src_name:12} {c:16}: {len(items)}")

    ib_dbms = scrape_interviewbix_dbms()
    if ib_dbms:
        mcqs_by_course["database-design"].extend(ib_dbms)
        print(f"  InterviewBix database-design : {len(ib_dbms)}")

    for c in ALL_DB_COURSES:
        uniq, seen = [], set()
        for q in mcqs_by_course[c]:
            sig = hashlib.md5(q["question"].lower().encode("utf-8")).hexdigest()
            if sig not in seen:
                seen.add(sig)
                uniq.append(q)
        mcqs_by_course[c] = uniq

    bundle = {"articles": articles_by_course, "mcqs": mcqs_by_course}
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")

    img_cnt = len(list(PUBLIC_IMG_DIR.glob("*"))) if PUBLIC_IMG_DIR.exists() else 0
    tot_a = sum(len(v) for v in articles_by_course.values())
    tot_q = sum(len(v) for v in mcqs_by_course.values())
    print(f"Done in {time.time() - t0:.1f}s -> {OUT_JSON} (articles={tot_a}, mcqs={tot_q}, imgs={img_cnt})")


if __name__ == "__main__":
    main()
