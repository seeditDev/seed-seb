"""
Multi-site Web Development scraper for all 13 courses under:
  unique/seed-seb/frontend/src/courses/data/catalog/03-web-development/

Scrapes tutorials, architecture/layout diagrams, code examples, and MCQs from:
  1) W3Schools (HTML, CSS, JS, TypeScript, React, Angular, Vue, Node.js, Django)
  2) GeeksforGeeks Tutorials + Quiz API (all 12 tech stacks + UI/UX)
  3) MDN Web Docs (Learn_web_development guides for HTML, CSS, JS, Accessibility, UX)
  4) IncludeHelp Web Tech MCQs (HTML, CSS, Advanced CSS, JS, React, Angular, Express, Flask, Spring)
  5) TPointTech MCQs (HTML, CSS, JS, React, Angular, Vue, Node.js, Express)
  6) GitHub Skill Assessment Markdown Quizzes (HTML, CSS, JS, TS, React, Angular, Node, Django, Spring, Frontend/UX)

Outputs:
  - Downloaded diagram images -> unique/seed-seb/frontend/public/seed-contents/web-images/
  - Structured JSON bundle    -> C:\\Users\\ashok\\Downloads\\Development Works\\PI Scrapper\\web_scraped_data.json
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
PUBLIC_IMG_DIR = FRONTEND_DIR / "public" / "seed-contents" / "web-images"
OUT_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\web_scraped_data.json")

HEADERS_HTML = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

SKIP_IMG_TOKENS = (
    "logo", "favicon", "facebook", "twitter", "linkedin", "whatsapp", "instagram",
    "youtube", "avatar", "author", "banner", "promo", "badge", "btn", "icon",
    "spinner", "pixel", "share", "arrow", "appstore", "playstore", "/ads/", "_ads", "-ads", "advert",
    "subscribe", "telegram", "discord", "w3schools_logo",
)

ALL_WEB_COURSES = [
    "html", "css", "javascript-web", "typescript", "react", "angular", "vue",
    "nodejs", "expressjs", "django", "flask", "springboot", "ux",
]


def fetch(url: str, timeout: int = 15, retries: int = 2) -> str:
    req = urllib.request.Request(url, headers=HEADERS_HTML)
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception:
            if attempt == retries - 1:
                return ""
            time.sleep(0.4 * (attempt + 1))
    return ""


def download_web_image(img_url: str, base_url: str, prefix: str = "web") -> str:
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
    return f"/seed-contents/web-images/{local_name}"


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
        local = download_web_image(src, base_url, prefix=prefix)
        if local:
            im["src"] = local
            imgs.append(local)
        else:
            im.decompose()
    return imgs


# ---------------------------------------------------------------------------
# 1. W3Schools Web Tutorials
# ---------------------------------------------------------------------------
W3S_WEB_HUBS = {
    "html": "https://www.w3schools.com/html/",
    "css": "https://www.w3schools.com/css/",
    "javascript-web": "https://www.w3schools.com/js/",
    "typescript": "https://www.w3schools.com/typescript/",
    "react": "https://www.w3schools.com/react/",
    "angular": "https://www.w3schools.com/angular/",
    "vue": "https://www.w3schools.com/vue/",
    "nodejs": "https://www.w3schools.com/nodejs/",
    "django": "https://www.w3schools.com/django/",
}


def scrape_w3s_web(course: str, hub_url: str) -> list:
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
                if len(c) >= 18:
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
# 2. GeeksforGeeks Web Dev Tutorials + Quizzes API
# ---------------------------------------------------------------------------
GFG_WEB_HUBS = {
    "html": ("https://www.geeksforgeeks.org/html/html-tutorial/", "/html/"),
    "css": ("https://www.geeksforgeeks.org/css/css-tutorial/", "/css/"),
    "javascript-web": ("https://www.geeksforgeeks.org/javascript/javascript-tutorial/", "/javascript/"),
    "typescript": ("https://www.geeksforgeeks.org/typescript/typescript-tutorial/", "/typescript/"),
    "react": ("https://www.geeksforgeeks.org/reactjs/react-tutorial/", "/reactjs/"),
    "angular": ("https://www.geeksforgeeks.org/angular-js/angular-tutorial/", "/angular-js/"),
    "vue": ("https://www.geeksforgeeks.org/vue-js/vue-js/", "/vue-js/"),
    "nodejs": ("https://www.geeksforgeeks.org/node-js/nodejs/", "/node-js/"),
    "expressjs": ("https://www.geeksforgeeks.org/node-js/express-js/", "/node-js/"),
    "django": ("https://www.geeksforgeeks.org/python/django-tutorial/", "/python/"),
    "flask": ("https://www.geeksforgeeks.org/python/flask-tutorial/", "/python/"),
    "springboot": ("https://www.geeksforgeeks.org/java/spring-boot/", "/java/"),
    "ux": ("https://www.geeksforgeeks.org/websites-apps/user-experience-or-ux-design/", "/websites-apps/"),
}


def scrape_gfg_web_course(course: str, hub_url: str, path_part: str) -> list:
    h = fetch(hub_url)
    if not h:
        return []
    art_urls = {hub_url}
    for m in re.findall(rf'https://www\.geeksforgeeks\.org{re.escape(path_part)}[a-z0-9-]+/?', h):
        if "quiz" not in m and "-gq" not in m and "interview-questions" not in m:
            if course == "flask" and "flask" not in m and "jinja" not in m:
                continue
            if course == "django" and "django" not in m:
                continue
            if course == "springboot" and "spring" not in m:
                continue
            if course == "expressjs" and "express" not in m:
                continue
            art_urls.add(m)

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

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        return [r for r in pool.map(parse_one, sorted(art_urls)[:55]) if r]


# ---------------------------------------------------------------------------
# 3. MDN Web Docs (Core HTML/CSS/JS/Accessibility/UX Guides)
# ---------------------------------------------------------------------------
MDN_SEEDS = [
    ("html", "https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Structuring_content"),
    ("css", "https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Styling_basics"),
    ("css", "https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/CSS_layout"),
    ("javascript-web", "https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Scripting"),
    ("ux", "https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Accessibility"),
    ("ux", "https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Design_for_developers"),
]


def scrape_mdn_guides() -> dict:
    out = {c: [] for c in ("html", "css", "javascript-web", "ux")}
    urls = []
    for course, hub in MDN_SEEDS:
        h = fetch(hub)
        if not h:
            continue
        urls.append((course, hub))
        s = BeautifulSoup(h, "html.parser")
        for a in s.find_all("a", href=True):
            href = a["href"].split("#")[0]
            if href.startswith("/en-US/docs/Learn_web_development/Core/"):
                full = "https://developer.mozilla.org" + href
                if (course, full) not in urls and len([u for c, u in urls if c == course]) < 12:
                    urls.append((course, full))

    def parse_one(item):
        course, url = item
        try:
            p = fetch(url)
            if not p:
                return course, None
            ps = BeautifulSoup(p, "html.parser")
            art = ps.find("article", class_="main-page-content") or ps.find("main")
            if not art:
                return course, None
            for rm in list(art.find_all(["script", "style", "button"])):
                rm.decompose()
            h1 = ps.find("h1")
            title = clean_text(h1.get_text(" ", strip=True)) if h1 else url.split("/")[-1].replace("_", " ")
            imgs = clean_container_imgs(art, url, prefix=f"mdn-{course}")
            codes = []
            for pre in art.find_all("pre"):
                c = pre.get_text("\n", strip=False).strip()
                if len(c) >= 18:
                    codes.append(c)
            if len(strip_html(str(art))) < 300:
                return course, None
            return course, {
                "source": "mdn",
                "course": course,
                "url": url,
                "slug": url.split("/")[-1],
                "title": title,
                "html": str(art),
                "codeBlocks": codes[:5],
                "images": imgs[:4],
            }
        except Exception:
            return course, None

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for course, res in pool.map(parse_one, urls):
            if res:
                out[course].append(res)
    return out


# ---------------------------------------------------------------------------
# 4. Web Dev MCQ Scrapers (Ebazhanov GitHub + IncludeHelp + TPointTech + GFG API)
# ---------------------------------------------------------------------------
EBAZHANOV_WEB = {
    "html": ["html/html-quiz.md"],
    "css": ["css/css-quiz.md"],
    "javascript-web": ["javascript/javascript-quiz.md"],
    "typescript": ["typescript/typescript-quiz.md"],
    "react": ["reactjs/reactjs-quiz.md"],
    "angular": ["angular/angular-quiz.md"],
    "nodejs": ["node.js/node.js-quiz.md"],
    "django": ["django/django-quiz.md"],
    "springboot": ["spring-framework/spring-framework-quiz.md"],
    "ux": ["front-end-development/front-end-development-quiz.md", "adobe-xd/adobe-xd-quiz.md"],
}

IH_WEB_MCQS = {
    "html": ["https://www.includehelp.com/mcq/html-multiple-choice-questions-mcqs.aspx"],
    "css": [
        "https://www.includehelp.com/mcq/css-multiple-choice-questions-mcqs.aspx",
        "https://www.includehelp.com/mcq/advanced-css-multiple-choice-questions-mcqs.aspx",
    ],
    "javascript-web": [
        "https://www.includehelp.com/mcq/javascript-multiple-choice-questions-mcqs.aspx",
        "https://www.includehelp.com/mcq/javascript-indexeddb-mcqs.aspx",
    ],
    "react": ["https://www.includehelp.com/mcq/reactjs-multiple-choice-questions-mcqs.aspx"],
    "angular": ["https://www.includehelp.com/mcq/angularjs-multiple-choice-questions-mcqs.aspx"],
    "expressjs": ["https://www.includehelp.com/mcq/expressjs-mcqs.aspx"],
    "flask": ["https://www.includehelp.com/mcq/flask-mcqs.aspx"],
    "springboot": ["https://www.includehelp.com/mcq/spring-mcqs.aspx"],
}

TPT_WEB_MCQS = {
    "html": ["https://www.tpointtech.com/html-mcq"],
    "css": ["https://www.tpointtech.com/css-mcq"],
    "javascript-web": ["https://www.tpointtech.com/javascript-mcq"],
    "react": ["https://www.tpointtech.com/reactjs-mcq"],
    "angular": ["https://www.tpointtech.com/angular-mcq"],
    "vue": ["https://www.tpointtech.com/vuejs-mcq"],
    "nodejs": ["https://www.tpointtech.com/nodejs-mcq"],
    "expressjs": ["https://www.tpointtech.com/expressjs-mcq"],
}

GFG_WEB_QUIZZES = {
    "typescript": ["typescript-quiz"],
    "django": ["django-quiz"],
}


def scrape_ebazhanov_web() -> dict:
    out = {c: [] for c in ALL_WEB_COURSES}
    for course, paths in EBAZHANOV_WEB.items():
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


def scrape_includehelp_web() -> dict:
    out = {c: [] for c in ALL_WEB_COURSES}
    for course, urls in IH_WEB_MCQS.items():
        seen = set()
        for url in urls:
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
                    if prev.name == "pre":
                        q_parts.insert(0, f"```\n{prev.get_text('', strip=False).strip()}\n```")
                    elif prev.name in ("p", "div", "h4", "h3"):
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
                sig = hashlib.md5(q_stem.lower().encode("utf-8")).hexdigest()
                if sig in seen:
                    continue
                seen.add(sig)
                out[course].append({
                    "id": f"ih-{course}-{len(out[course]) + 1}",
                    "topic": course,
                    "question": q_stem,
                    "options": opts,
                    "correctAnswer": corr_idx,
                    "explanation": expl or f"Correct answer: {opts[corr_idx]}",
                    "source": "includehelp",
                })
    return out


def scrape_tpointtech_web() -> dict:
    out = {c: [] for c in ALL_WEB_COURSES}
    for course, urls in TPT_WEB_MCQS.items():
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


def scrape_gfg_web_quizzes() -> dict:
    out = {c: [] for c in ALL_WEB_COURSES}
    for course, slugs in GFG_WEB_QUIZZES.items():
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


def main():
    t0 = time.time()
    articles_by_course = {c: [] for c in ALL_WEB_COURSES}
    mcqs_by_course = {c: [] for c in ALL_WEB_COURSES}

    for course in ALL_WEB_COURSES:
        print(f"Scraping tutorials for {course.upper()}...")
        w3 = scrape_w3s_web(course, W3S_WEB_HUBS[course]) if course in W3S_WEB_HUBS else []
        gfg = scrape_gfg_web_course(course, *GFG_WEB_HUBS[course]) if course in GFG_WEB_HUBS else []
        articles_by_course[course].extend(gfg + w3)
        print(f"  {course:15}: GFG={len(gfg)}, W3S={len(w3)}")

    print("Scraping MDN Web Docs guides...")
    mdn = scrape_mdn_guides()
    for c, arts in mdn.items():
        articles_by_course[c].extend(arts)
        print(f"  MDN {c:15}: {len(arts)}")

    print("Scraping Web Dev MCQs (SkillAssess, IncludeHelp, TPointTech, GFG)...")
    for src_name, fn in (
        ("SkillAssess", scrape_ebazhanov_web),
        ("IncludeHelp", scrape_includehelp_web),
        ("TPointTech", scrape_tpointtech_web),
        ("GFG_API", scrape_gfg_web_quizzes),
    ):
        res = fn()
        for c, items in res.items():
            if items:
                mcqs_by_course[c].extend(items)
                print(f"  {src_name:12} {c:15}: {len(items)}")

    # Deduplicate MCQs per course
    for c in ALL_WEB_COURSES:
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
