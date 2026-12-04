"""
Multi-site AI & Machine Learning scraper for all 8 courses under:
  unique/seed-seb/frontend/src/courses/data/catalog/07-ai-ml/
  (ai-fundamentals, ai-ml-mastery, computer-vision, deep-learning,
   generative-ai, llm-engineering, machine-learning, nlp)

Scrapes tutorials, neural/ML/CV/NLP architecture diagrams, Python code, and MCQs from:
  1) GeeksforGeeks AI, ML, DL, CV, NLP, GenAI/LLMs, NumPy, Pandas, Matplotlib Tutorials + Quiz API
  2) W3Schools Python ML, NumPy, Pandas, Matplotlib
  3) IncludeHelp AI, Data Science, Keras, Reinforcement Learning & Statistics MCQs
  4) TPointTech Artificial Intelligence & Python MCQs
  5) InterviewBix /cse/artificial-intelligence
  6) GitHub Skill Assessment Markdown Quizzes (Machine Learning, Python)

Outputs:
  - Downloaded diagram images -> unique/seed-seb/frontend/public/seed-contents/ai-images/
  - Structured JSON bundle    -> C:\\Users\\ashok\\Downloads\\Development Works\\PI Scrapper\\ai_scraped_data.json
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
PUBLIC_IMG_DIR = FRONTEND_DIR / "public" / "seed-contents" / "ai-images"
OUT_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\ai_scraped_data.json")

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


def fetch(url: str, ajax: bool = False, timeout: int = 15, retries: int = 2) -> str:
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


def download_ai_image(img_url: str, base_url: str, prefix: str = "ai") -> str:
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
    return f"/seed-contents/ai-images/{local_name}"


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
        local = download_ai_image(src, base_url, prefix=prefix)
        if local:
            im["src"] = local
            imgs.append(local)
        else:
            im.decompose()
    return imgs


# ---------------------------------------------------------------------------
# 1. GeeksforGeeks AI/ML/DL/CV/NLP/GenAI/NumPy/Pandas/Matplotlib
# ---------------------------------------------------------------------------
GFG_AI_HUBS = [
    ("machine-learning", "https://www.geeksforgeeks.org/machine-learning/machine-learning/", "/machine-learning/"),
    ("deep-learning", "https://www.geeksforgeeks.org/deep-learning/deep-learning-tutorial/", "/deep-learning/"),
    ("ai-fundamentals", "https://www.geeksforgeeks.org/artificial-intelligence/artificial-intelligence-an-introduction/", "/artificial-intelligence/"),
    ("computer-vision", "https://www.geeksforgeeks.org/computer-vision/computer-vision/", "/computer-vision/"),
    ("nlp", "https://www.geeksforgeeks.org/nlp/natural-language-processing-nlp-tutorial/", "/nlp/"),
    ("generative-ai", "https://www.geeksforgeeks.org/artificial-intelligence/generative-ai-tutorial/", "/artificial-intelligence/"),
    ("llm-engineering", "https://www.geeksforgeeks.org/artificial-intelligence/large-language-model-llm/", "/artificial-intelligence/"),
    ("machine-learning", "https://www.geeksforgeeks.org/numpy/python-numpy/", "/numpy/"),
    ("machine-learning", "https://www.geeksforgeeks.org/pandas/pandas-tutorial/", "/pandas/"),
    ("machine-learning", "https://www.geeksforgeeks.org/python/matplotlib-tutorial/", "/python/"),
]


def scrape_gfg_ai() -> tuple:
    url_to_course = {}
    quiz_slugs = {
        "nlp-quiz", "natural-language-processing-quiz", "python-numpy-quiz",
        "data-science-quiz", "neural-networks-quiz", "supervised-learning-quiz",
    }
    for course, hub_url, path_part in GFG_AI_HUBS:
        h = fetch(hub_url)
        if not h:
            continue
        url_to_course[hub_url] = course
        for m in re.findall(rf'https://www\.geeksforgeeks\.org{re.escape(path_part)}[a-z0-9-]+/?', h):
            if "quiz" in m or "-gq" in m:
                quiz_slugs.add(m.rstrip("/").split("/")[-1])
            elif "interview-questions" not in m:
                if path_part == "/python/" and "matplotlib" not in m and "plot" not in m:
                    continue
                url_to_course.setdefault(m, course)
        for sl in re.findall(r'geeksforgeeks\.org/quizzes/([a-z0-9-]+)/?', h):
            if sl != "quizzes":
                quiz_slugs.add(sl)

    # Cap per course to ~35 articles so total stays ~240 high-signal guides
    by_c = {}
    selected = []
    for u, c in sorted(url_to_course.items()):
        cnt = by_c.get(c, 0)
        limit = 55 if c == "machine-learning" else 32
        if cnt < limit:
            by_c[c] = cnt + 1
            selected.append((u, c))

    def parse_one(item):
        url, course = item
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
            imgs = clean_container_imgs(art_soup, url, prefix="gfg-ai")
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

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        arts = [r for r in pool.map(parse_one, selected) if r]

    mcqs = []
    for slug in sorted(quiz_slugs)[:16]:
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
            mcqs.append({
                "id": f"gfgq-ai-{r.get('id', len(mcqs))}",
                "topic": slug,
                "question": q_text,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": strip_html(r.get("explanation") or "") or f"Correct answer: {opts[corr_idx]}",
                "source": "gfg_quiz",
            })
    return arts, mcqs


# ---------------------------------------------------------------------------
# 2. W3Schools Python ML / NumPy / Pandas / Matplotlib
# ---------------------------------------------------------------------------
def scrape_w3s_ai() -> list:
    seeds = [
        ("machine-learning", "https://www.w3schools.com/python/numpy/default.asp", "/python/numpy/"),
        ("machine-learning", "https://www.w3schools.com/python/pandas/default.asp", "/python/pandas/"),
        ("machine-learning", "https://www.w3schools.com/python/python_ml_getting_started.asp", "python_ml_"),
        ("machine-learning", "https://www.w3schools.com/python/matplotlib_intro.asp", "matplotlib_"),
    ]
    urls, seen = [], set()
    for course, hub, filt in seeds:
        h = fetch(hub)
        if not h:
            continue
        s = BeautifulSoup(h, "html.parser")
        side = s.find(id="leftmenuinnerinner")
        if side:
            for a in side.find_all("a", href=True):
                href = a["href"].split("#")[0]
                if not href or "exercise" in href or "quiz" in href or "http" in href:
                    continue
                full = urllib.parse.urljoin(hub, href)
                if filt in full and full not in seen:
                    seen.add(full)
                    urls.append((course, full))

    def parse_one(item):
        course, url = item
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
            for rm_cls in ("nextprev", "w3-btn", "w3-right", "exercisewindow", "midcontentadcontainer"):
                for el in list(main.find_all(class_=re.compile(rm_cls))):
                    el.decompose()
            h1 = main.find("h1")
            title = clean_text(h1.get_text(" ", strip=True)) if h1 else url.split("/")[-1]
            if "code challenge" in title.lower():
                return None
            imgs = clean_container_imgs(main, url, prefix="w3-ai")
            codes = []
            for c_div in main.find_all(class_="w3-code"):
                c = c_div.get_text("\n", strip=False).strip()
                if len(c) >= 15:
                    codes.append(c)
                pre_tag = ps.new_tag("pre")
                pre_tag.string = c
                c_div.replace_with(pre_tag)
            if len(strip_html(str(main))) < 200:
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
        return [r for r in pool.map(parse_one, urls[:70]) if r]


# ---------------------------------------------------------------------------
# 3. Multi-Site AI/ML MCQs (IncludeHelp, TPointTech, InterviewBix, Ebazhanov)
# ---------------------------------------------------------------------------
def scrape_ai_mcqs() -> list:
    mcqs = []

    # A. GitHub Skill Assessment Markdown Quizzes (Machine Learning + Python)
    for tag, rel in (
        ("machine-learning", "machine-learning/machine-learning-quiz.md"),
        ("python-data", "python/python-quiz.md"),
    ):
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
            mcqs.append({
                "id": f"eb-ai-{len(mcqs) + 1}",
                "topic": tag,
                "question": q_stem,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": expl or f"Correct answer: {opts[corr_idx]}",
                "source": "skill_assessment",
            })

    # B. IncludeHelp AI / Data Science / Keras / RL / Statistics MCQs
    ih_urls = [
        ("ai-fundamentals", "https://www.includehelp.com/mcq/artificial-intelligence-mcqs.aspx"),
        ("machine-learning", "https://www.includehelp.com/mcq/data-science-mcqs.aspx"),
        ("deep-learning", "https://www.includehelp.com/mcq/keras-mcqs.aspx"),
        ("ai-ml-mastery", "https://www.includehelp.com/mcq/reinforcement-learning-mcqs.aspx"),
        ("machine-learning", "https://www.includehelp.com/mcq/statistics-in-data-science-multiple-choice-questions-mcqs.aspx"),
        ("deep-learning", "https://www.includehelp.com/mcq/pybrain-mcqs.aspx"),
        ("machine-learning", "https://www.includehelp.com/mcq/pyspark-mcqs.aspx"),
        ("ai-fundamentals", "https://www.includehelp.com/ml-ai/artificial-intelligence-aptitude-questions-and-answers-mcq-.aspx"),
    ]
    for topic_tag, url in ih_urls:
        h = fetch(url)
        if not h:
            continue
        s = BeautifulSoup(h, "html.parser")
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
            mcqs.append({
                "id": f"ih-ai-{len(mcqs) + 1}",
                "topic": topic_tag,
                "question": q_stem,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": expl or f"Correct answer: {opts[corr_idx]}",
                "source": "includehelp",
            })

    # C. TPointTech AI + Python MCQs
    for topic_tag, url in (
        ("ai-fundamentals", "https://www.tpointtech.com/artificial-intelligence-mcq"),
        ("machine-learning", "https://www.tpointtech.com/python-mcq"),
    ):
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
            mcqs.append({
                "id": f"tpt-ai-{len(mcqs) + 1}",
                "topic": topic_tag,
                "question": q_stem,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": m_expl.group(1).strip() if m_expl else f"Correct answer: {opts[corr_idx]}",
                "source": "tpointtech",
            })

    # D. InterviewBix Artificial Intelligence (/cse/artificial-intelligence)
    ib_root = fetch("https://interviewbix.com/cse")
    if ib_root:
        for a in BeautifulSoup(ib_root, "html.parser").find_all("a", href=True):
            if "/cse/artificial-intelligence/" in a["href"]:
                sec0 = a["href"].split("/")[-1]
                pg_h = fetch(f"https://interviewbix.com/cse/artificial-intelligence/{sec0}")
                sec_ids = [sec0] + [sid for sid in re.findall(r"section_change\(\s*'[^']+'\s*,\s*'[^']+'\s*,\s*'(\d+)'\s*\)", pg_h)]
                for sid in list(dict.fromkeys(sec_ids)):
                    pg, max_pg = 1, 1
                    while pg <= max_pg and pg <= 15:
                        raw = fetch(f"https://interviewbix.com/get/cse/artificial-intelligence/{sid}?page={pg}", ajax=True)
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
                            for el in BeautifulSoup(phtml, "html.parser").find_all(["a", "span"]):
                                if el.get_text(strip=True).isdigit():
                                    max_pg = max(max_pg, int(el.get_text(strip=True)))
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
                            mcqs.append({
                                "id": f"ib-ai-{sid}-{pg}-{q_idx}",
                                "topic": "ai-fundamentals",
                                "question": q_stem,
                                "options": opts,
                                "correctAnswer": corr_idx,
                                "explanation": f"Correct answer: {opts[corr_idx]}",
                                "source": "interviewbix",
                            })
                        pg += 1
                break
    return mcqs


def main():
    t0 = time.time()
    print("Scraping GFG AI/ML/DL/CV/NLP/GenAI/NumPy/Pandas tutorials & quizzes...")
    gfg_arts, gfg_mcqs = scrape_gfg_ai()
    print(f"  GFG articles={len(gfg_arts)}, GFG mcqs={len(gfg_mcqs)}")

    print("Scraping W3Schools NumPy/Pandas/ML/Matplotlib tutorials...")
    w3_arts = scrape_w3s_ai()
    print(f"  W3S articles={len(w3_arts)}")

    print("Scraping AI/ML MCQs (SkillAssess, IncludeHelp, TPointTech, InterviewBix)...")
    other_mcqs = scrape_ai_mcqs()
    print(f"  Other MCQs={len(other_mcqs)}")

    uniq, seen = [], set()
    for q in gfg_mcqs + other_mcqs:
        sig = hashlib.md5(q["question"].lower().encode("utf-8")).hexdigest()
        if sig not in seen:
            seen.add(sig)
            uniq.append(q)

    bundle = {"articles": gfg_arts + w3_arts, "mcqs": uniq}
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")

    img_cnt = len(list(PUBLIC_IMG_DIR.glob("*"))) if PUBLIC_IMG_DIR.exists() else 0
    print(f"Done in {time.time() - t0:.1f}s -> {OUT_JSON} (articles={len(bundle['articles'])}, mcqs={len(uniq)}, imgs={img_cnt})")


if __name__ == "__main__":
    main()
