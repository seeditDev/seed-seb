"""
Multi-site scraper for Priority-1 Programming courses (C, C++, Java, Python):
  1) Programiz tutorials + code blocks + memory/architecture diagram images
  2) GeeksforGeeks tutorials & Quizzes (__NEXT_DATA__ post_content + quizData.results)
  3) W3Schools concise syntax tutorials + runnable code examples
  4) InterviewBix MCQ banks (C Programming, C++ Programming, OOP C++, Java Programming)

Outputs:
  - Downloaded diagram images -> unique/seed-seb/frontend/public/seed-contents/programming-images/
  - Structured JSON bundle    -> C:\\Users\\ashok\\Downloads\\Development Works\\PI Scrapper\\prog_scraped_data.json
"""

import argparse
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
PUBLIC_IMG_DIR = FRONTEND_DIR / "public" / "seed-contents" / "programming-images"
OUT_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\prog_scraped_data.json")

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
    "spinner", "pixel", "share", "arrow", "appstore", "playstore", "programiz-pro"
)


def fetch(url, ajax=False, retries=3):
    req = urllib.request.Request(url, headers=HEADERS_AJAX if ajax else HEADERS_HTML)
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=18) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception:
            if attempt == retries - 1:
                return ""
            time.sleep(0.5 * (attempt + 1))
    return ""


def download_prog_image(img_url: str, base_url: str, prefix: str = "prog") -> str:
    """Download conceptual programming diagrams locally; skip tiny icons/logos/social buttons."""
    if not img_url:
        return ""
    if img_url.startswith("data:"):
        return ""
    if img_url.startswith("//"):
        img_url = "https:" + img_url
    elif img_url.startswith("/"):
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
            with urllib.request.urlopen(req, timeout=15) as r:
                data = r.read()
            # Filter out tiny spacer/badge images < 2.5 KB or huge (> 2 MB)
            if not data or len(data) < 2500 or len(data) > 2_000_000:
                return ""
            local_path.write_bytes(data)
        except Exception:
            return ""
    return f"/seed-contents/programming-images/{local_name}"


def clean_text(text: str) -> str:
    text = text.replace("\xa0", " ").replace("\u200b", "")
    text = re.sub(r"[ \t\r]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def strip_html(raw: str) -> str:
    if not raw:
        return ""
    return clean_text(BeautifulSoup(raw, "html.parser").get_text(" ", strip=True))


# ---------------------------------------------------------------------------
# 1. Programiz Tutorials (C, C++, Java, Python)
# ---------------------------------------------------------------------------
PROGRAMIZ_HUBS = {
    "c": "https://www.programiz.com/c-programming",
    "cpp": "https://www.programiz.com/cpp-programming",
    "java": "https://www.programiz.com/java-programming",
    "python": "https://www.programiz.com/python-programming",
    "csharp": "https://www.programiz.com/csharp-programming",
    "javascript": "https://www.programiz.com/javascript",
    "go": "https://www.programiz.com/golang",
    "r": "https://www.programiz.com/r",
    "rust": "https://www.programiz.com/rust",
}


def scrape_programiz_lang(lang: str, hub_url: str):
    html_txt = fetch(hub_url)
    if not html_txt:
        return []
    soup = BeautifulSoup(html_txt, "html.parser")
    base_path = urllib.parse.urlparse(hub_url).path.rstrip("/")
    links = []
    seen = set()
    for a in soup.find_all("a", href=True):
        href = a["href"].split("#")[0].rstrip("/")
        if href.startswith(base_path + "/") and href not in seen and "online-compiler" not in href and "examples" not in href:
            seen.add(href)
            links.append("https://www.programiz.com" + href)

    articles = []

    def parse_one(url):
        h = fetch(url)
        if not h:
            return None
        s = BeautifulSoup(h, "html.parser")
        main = s.find("div", class_="content") or s.find("main")
        if not main:
            return None
        # Remove nav/sidebar/promo/comments noise
        for rm in main.find_all(["script", "style", "nav", "aside", "form", "button"]):
            rm.decompose()
        for rm_cls in ("toc-wrapper", "author-details", "share-links", "social-share", "right-bar", "card-alt"):
            for el in main.find_all(class_=re.compile(rm_cls)):
                el.decompose()

        h1 = s.find("h1")
        title = clean_text(h1.get_text(" ", strip=True)) if h1 else url.split("/")[-1].replace("-", " ").title()

        # Download useful images and rewrite src in HTML copy
        imgs = []
        for im in main.find_all("img"):
            src = im.get("src") or im.get("data-src") or ""
            local_img = download_prog_image(src, url, prefix=f"pz-{lang}")
            if local_img:
                im["src"] = local_img
                imgs.append(local_img)
            else:
                im.decompose()

        code_blocks = []
        for pre in main.find_all("pre"):
            for br in pre.find_all("br"):
                br.replace_with("\n")
            code = pre.get_text("", strip=False).strip()
            if code and len(code) >= 12 and any(tok in code for tok in (
                "print", "cout", "printf", "System.out", "Console.Write", "console.log",
                "def ", "fn ", "func ", "function ", "let ", "var ", "echo", "package ",
                "fmt.", "println!", "<-", "int ", "class ", "=", ";", "{"
            )):
                # Skip pure output preview blocks when short
                if not re.match(r"^(Output|Result)\b", code, re.I):
                    code_blocks.append(code)

        body_html = str(main)
        if len(strip_html(body_html)) < 250:
            return None

        return {
            "source": "programiz",
            "lang": lang,
            "url": url,
            "slug": url.split("/")[-1],
            "title": title,
            "html": body_html,
            "codeBlocks": code_blocks[:6],
            "images": imgs[:4],
        }

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for res in pool.map(parse_one, links[:95]):
            if res:
                articles.append(res)
    return articles


# ---------------------------------------------------------------------------
# 2. W3Schools Tutorials (C, C++, Java, Python)
# ---------------------------------------------------------------------------
W3S_HUBS = {
    "c": "https://www.w3schools.com/c/",
    "cpp": "https://www.w3schools.com/cpp/",
    "java": "https://www.w3schools.com/java/",
    "python": "https://www.w3schools.com/python/",
    "csharp": "https://www.w3schools.com/cs/",
    "javascript": "https://www.w3schools.com/js/",
    "go": "https://www.w3schools.com/go/",
    "php": "https://www.w3schools.com/php/",
    "r": "https://www.w3schools.com/r/",
    "rust": "https://www.w3schools.com/rust/",
}


def scrape_w3schools_lang(lang: str, hub_url: str):
    h = fetch(hub_url)
    if not h:
        return []
    soup = BeautifulSoup(h, "html.parser")
    side = soup.find(id="leftmenuinnerinner")
    links = []
    seen = set()
    if side:
        for a in side.find_all("a", href=True):
            href = a["href"].split("#")[0]
            if not href or "exercise" in href or "quiz" in href or "exam" in href or "http" in href:
                continue
            if any(skip in href for skip in ("scipy", "numpy", "pandas", "django", "matplotlib", "machine_learning", "mongodb", "mysql", "howto")):
                continue
            full = urllib.parse.urljoin(hub_url, href)
            if full not in seen:
                seen.add(full)
                links.append(full)

    articles = []

    def parse_one(url):
        p = fetch(url)
        if not p:
            return None
        ps = BeautifulSoup(p, "html.parser")
        main = ps.find(id="main")
        if not main:
            return None
        for rm in main.find_all(["script", "style", "form", "button"]):
            rm.decompose()
        for rm_cls in ("nextprev", "w3-btn", "w3-right", "exercisewindow", "user-profile-bottom-wrapper", "midcontentadcontainer"):
            for el in main.find_all(class_=re.compile(rm_cls)):
                el.decompose()
        for el in main.find_all(id=re.compile("midcontentadcontainer|mypagediv|exercisecontainer|w3-exerciseform")):
            el.decompose()

        h1 = main.find("h1")
        title = clean_text(h1.get_text(" ", strip=True)) if h1 else url.split("/")[-1]
        imgs = []
        for im in main.find_all("img"):
            src = im.get("src", "")
            local_img = download_prog_image(src, url, prefix=f"w3-{lang}")
            if local_img:
                im["src"] = local_img
                imgs.append(local_img)
            else:
                im.decompose()

        code_blocks = []
        for ex in main.find_all(class_=re.compile("w3-code|w3-example")):
            c_div = ex.find(class_="w3-code") if "w3-example" in (ex.get("class") or []) else ex
            if c_div:
                code = c_div.get_text("\n", strip=False).strip()
                if code and len(code) >= 12:
                    code_blocks.append(code)

        # Convert .w3-code divs to <pre> so HTML->Markdown converter preserves code cleanly
        for c_div in main.find_all(class_="w3-code"):
            pre_tag = ps.new_tag("pre")
            pre_tag.string = c_div.get_text("\n", strip=False).strip()
            c_div.replace_with(pre_tag)

        txt_len = len(strip_html(str(main)))
        if txt_len < 200:
            return None

        return {
            "source": "w3schools",
            "lang": lang,
            "url": url,
            "slug": url.split("/")[-1].replace(".php", "").replace(".asp", ""),
            "title": title,
            "html": str(main),
            "codeBlocks": list(dict.fromkeys(code_blocks))[:5],
            "images": imgs[:3],
        }

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for res in pool.map(parse_one, links[:85]):
            if res:
                articles.append(res)
    return articles


# ---------------------------------------------------------------------------
# 3. GeeksforGeeks Articles & Quizzes (via __NEXT_DATA__)
# ---------------------------------------------------------------------------
GFG_HUBS = {
    "c": ["https://www.geeksforgeeks.org/c-programming-language/", "https://www.geeksforgeeks.org/c/c-language-2-gq/"],
    "cpp": ["https://www.geeksforgeeks.org/c-plus-plus/", "https://www.geeksforgeeks.org/c/c-plus-plus-gq/"],
    "java": ["https://www.geeksforgeeks.org/java/"],
    "python": ["https://www.geeksforgeeks.org/python/python-programming-language-tutorial/", "https://www.geeksforgeeks.org/python/python-quizzes/"],
    "csharp": ["https://www.geeksforgeeks.org/c-sharp/csharp-programming-language/"],
    "javascript": ["https://www.geeksforgeeks.org/javascript/javascript-tutorial/"],
    "go": ["https://www.geeksforgeeks.org/go-language/golang-tutorial-learn-go-programming-language/"],
    "php": ["https://www.geeksforgeeks.org/php/php-tutorial/"],
    "r": ["https://www.geeksforgeeks.org/r-language/r-tutorial/"],
}

GFG_PATH_PREFIX = {
    "c": "https://www.geeksforgeeks.org/c/",
    "cpp": "https://www.geeksforgeeks.org/cpp/",
    "java": "https://www.geeksforgeeks.org/java/",
    "python": "https://www.geeksforgeeks.org/python/",
    "csharp": "https://www.geeksforgeeks.org/c-sharp/",
    "javascript": "https://www.geeksforgeeks.org/javascript/",
    "go": "https://www.geeksforgeeks.org/go-language/",
    "php": "https://www.geeksforgeeks.org/php/",
    "r": "https://www.geeksforgeeks.org/r-language/",
}

EXTRA_GFG_QUIZZES = {
    "c": [
        "https://www.geeksforgeeks.org/quizzes/c-language-2-gq/",
        "https://www.geeksforgeeks.org/quizzes/c-basics-quiz/",
        "https://www.geeksforgeeks.org/quizzes/c-pointers-gq/",
        "https://www.geeksforgeeks.org/quizzes/c-arrays-strings-gq/",
        "https://www.geeksforgeeks.org/quizzes/c-functions-gq/",
        "https://www.geeksforgeeks.org/quizzes/c-structures-and-unions-gq/",
        "https://www.geeksforgeeks.org/quizzes/c-storage-classes-and-type-qualifiers-gq/",
    ],
    "python": [
        "https://www.geeksforgeeks.org/quizzes/data-type-gq/",
        "https://www.geeksforgeeks.org/quizzes/operators-gq-2/",
        "https://www.geeksforgeeks.org/quizzes/functions-python-gq/",
        "https://www.geeksforgeeks.org/quizzes/python-control-flow-conditional-logic-quiz/",
        "https://www.geeksforgeeks.org/quizzes/python-classes-quiz/",
        "https://www.geeksforgeeks.org/quizzes/python-exception-handling-quiz/",
        "https://www.geeksforgeeks.org/quizzes/python-file-handling-quiz/",
        "https://www.geeksforgeeks.org/quizzes/python-dictionary-quiz/",
        "https://www.geeksforgeeks.org/quizzes/python-strings-quiz/",
        "https://www.geeksforgeeks.org/quizzes/python-lists-quiz/",
        "https://www.geeksforgeeks.org/quizzes/python-tuples-quiz/",
        "https://www.geeksforgeeks.org/quizzes/python-loops-quiz/",
        "https://www.geeksforgeeks.org/quizzes/python-regex-quiz/",
    ],
    "java": [
        "https://www.geeksforgeeks.org/quizzes/java-basics-quiz/",
        "https://www.geeksforgeeks.org/quizzes/java-arrays-quiz/",
        "https://www.geeksforgeeks.org/quizzes/java-strings-quiz/",
        "https://www.geeksforgeeks.org/quizzes/java-oops-quiz/",
        "https://www.geeksforgeeks.org/quizzes/java-inheritance-quiz/",
        "https://www.geeksforgeeks.org/quizzes/java-exception-handling-quiz/",
        "https://www.geeksforgeeks.org/quizzes/java-collections-quiz/",
        "https://www.geeksforgeeks.org/quizzes/java-multithreading-quiz/",
    ],
    "csharp": [
        "https://www.geeksforgeeks.org/quizzes/c-data-types-and-variables-quiz/",
        "https://www.geeksforgeeks.org/quizzes/c-classes-and-objects-quiz/",
        "https://www.geeksforgeeks.org/quizzes/c-methods-and-functions-quiz/",
        "https://www.geeksforgeeks.org/quizzes/generics-in-c-quiz/",
        "https://www.geeksforgeeks.org/quizzes/c-linq-basics-quiz/",
        "https://www.geeksforgeeks.org/quizzes/modern-c-features-quiz-records-patterns-and-expressions/",
    ],
    "php": [
        "https://www.geeksforgeeks.org/quizzes/php-quiz-set-1/",
        "https://www.geeksforgeeks.org/quizzes/php-quiz-set-2/",
        "https://www.geeksforgeeks.org/quizzes/php-quiz-set-3/",
        "https://www.geeksforgeeks.org/quizzes/php-basics-quiz/",
        "https://www.geeksforgeeks.org/quizzes/php-arrays-quiz/",
        "https://www.geeksforgeeks.org/quizzes/php-functions-quiz/",
        "https://www.geeksforgeeks.org/quizzes/php-object-oriented-quiz/",
        "https://www.geeksforgeeks.org/quizzes/php-operators-and-decision-making-quiz/",
        "https://www.geeksforgeeks.org/quizzes/php-superglobals-quiz/",
        "https://www.geeksforgeeks.org/quizzes/php-file-handling-quiz/",
        "https://www.geeksforgeeks.org/quizzes/php-forms-quiz/",
        "https://www.geeksforgeeks.org/quizzes/php-constant-magic-constant-quiz/",
        "https://www.geeksforgeeks.org/quizzes/variables-data-types-in-php/",
    ],
    "r": [
        "https://www.geeksforgeeks.org/quizzes/r-programming-quiz/",
    ],
}


def scrape_gfg_lang(lang: str, hub_urls: list):
    article_urls = set()
    quiz_urls = set(EXTRA_GFG_QUIZZES.get(lang, []))
    path_prefix = GFG_PATH_PREFIX.get(lang, f"https://www.geeksforgeeks.org/{lang}/")

    for hu in hub_urls:
        h = fetch(hu)
        if not h:
            continue
        for m in re.findall(r'https://www\.geeksforgeeks\.org/quizzes/[a-z0-9-]+/?', h):
            quiz_urls.add(m)
        for m in re.findall(rf'{re.escape(path_prefix)}[a-z0-9-]+/?', h):
            if "interview-questions" not in m and "-gq" not in m and "projects" not in m:
                article_urls.add(m)

    # Parse GFG tutorial articles from __NEXT_DATA__
    articles = []

    def parse_gfg_art(url):
        h = fetch(url)
        if not h:
            return None
        s = BeautifulSoup(h, "html.parser")
        nd = s.find("script", id="__NEXT_DATA__")
        if not nd or not nd.string:
            return None
        try:
            pp = json.loads(nd.string).get("props", {}).get("pageProps", {})
            post = pp.get("postDataFromWriteApi") or pp.get("postData") or {}
            post_html = post.get("post_content") or ""
            title = clean_text(post.get("post_title") or url.split("/")[-2])
        except Exception:
            return None
        if len(post_html) < 400:
            return None

        art_soup = BeautifulSoup(post_html, "html.parser")
        imgs = []
        for im in art_soup.find_all("img"):
            src = im.get("src") or im.get("data-src") or ""
            local_img = download_prog_image(src, url, prefix=f"gfg-{lang}")
            if local_img:
                im["src"] = local_img
                imgs.append(local_img)
            else:
                im.decompose()

        code_blocks = []
        for pre in art_soup.find_all("pre"):
            for br in pre.find_all("br"):
                br.replace_with("\n")
            txt = pre.get_text("", strip=False).strip()
            if len(txt) >= 12:
                code_blocks.append(txt)
        return {
            "source": "geeksforgeeks",
            "lang": lang,
            "url": url,
            "slug": url.rstrip("/").split("/")[-1],
            "title": title,
            "html": str(art_soup),
            "codeBlocks": code_blocks[:5],
            "images": imgs[:4],
        }

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for res in pool.map(parse_gfg_art, sorted(article_urls)[:90]):
            if res:
                articles.append(res)

    # Parse GFG quizzes from __NEXT_DATA__.props.pageProps.quizData.results
    mcqs = []
    seen_q = set()

    def parse_gfg_quiz(url):
        h = fetch(url)
        if not h:
            return []
        s = BeautifulSoup(h, "html.parser")
        nd = s.find("script", id="__NEXT_DATA__")
        if not nd or not nd.string:
            return []
        try:
            pp = json.loads(nd.string).get("props", {}).get("pageProps", {})
            qd = pp.get("quizData") or {}
            rows = qd.get("results") or []
        except Exception:
            return []
        out = []
        quiz_slug = url.rstrip("/").split("/")[-1]
        for r in rows:
            q_html = r.get("question") or ""
            # Preserve code inside question using clean text / code markers
            q_soup = BeautifulSoup(q_html, "html.parser")
            for pre in q_soup.find_all("pre"):
                pre.replace_with(f"\n```\n{pre.get_text()}\n```\n")
            q_text = clean_text(q_soup.get_text("\n", strip=False))
            answers = r.get("answers") or []
            opts = []
            corr_idx = -1
            for a_i, ans in enumerate(answers[:4]):
                opt_txt = strip_html(ans.get("answer") or "")
                opts.append(opt_txt)
                if ans.get("correct"):
                    corr_idx = a_i
            if len(opts) < 2 or corr_idx == -1 or not q_text:
                continue
            while len(opts) < 4:
                opts.append("None of the above")
            expl = strip_html(r.get("explanation") or "") or f"Correct answer: {opts[corr_idx]}"
            out.append({
                "id": f"gfgq-{lang}-{r.get('id', len(out))}",
                "lang": lang,
                "topic": quiz_slug,
                "question": q_text,
                "options": opts[:4],
                "correctAnswer": corr_idx,
                "explanation": expl,
                "source": "gfg_quiz",
            })
        return out

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for items in pool.map(parse_gfg_quiz, sorted(quiz_urls)):
            for item in items:
                k = hashlib.md5(item["question"].lower().encode("utf-8")).hexdigest()
                if k not in seen_q:
                    seen_q.add(k)
                    mcqs.append(item)

    return articles, mcqs


# ---------------------------------------------------------------------------
# 4. InterviewBix MCQs (C, C++, Java)
# ---------------------------------------------------------------------------
IB_CATS = [
    ("c", "c-programming", None),
    ("cpp", "c++-programming", None),
    ("cpp", "cse", "2287"),  # object-oriented-programming-using-c++
    ("java", "java-programming", None),
    ("csharp", "c-sharp-programming", None),
]


def scrape_interviewbix_prog(target_langs=None):
    chapters = []
    for lang, cat_slug, only_sec in IB_CATS:
        if target_langs and lang not in target_langs:
            continue
        html_txt = fetch(f"https://interviewbix.com/{cat_slug}")
        if not html_txt:
            continue
        soup = BeautifulSoup(html_txt, "html.parser")
        seen_chap = set()
        for a in soup.find_all("a", href=True):
            href = a["href"].split("#")[0]
            if href.startswith("https://interviewbix.com"):
                href = href[len("https://interviewbix.com"):]
            m = re.match(rf"^/{re.escape(cat_slug)}/([^/]+)/(\d+)$", href)
            if m:
                chap, sec_id = m.group(1), m.group(2)
                if only_sec and sec_id != only_sec:
                    continue
                if (lang, chap) not in seen_chap:
                    seen_chap.add((lang, chap))
                    chapters.append((lang, cat_slug, chap, sec_id, clean_text(a.get_text(" ", strip=True))))

    mcqs_by_lang = {l: [] for l in (target_langs or ["c", "cpp", "java", "csharp"])}
    seen_sigs = set()

    def scrape_chap(item):
        lang, cat_slug, chap, def_sec, title = item
        page_html = fetch(f"https://interviewbix.com/{cat_slug}/{chap}/{def_sec}")
        sec_ids = [def_sec]
        for sid in re.findall(r"section_change\(\s*'[^']+'\s*,\s*'[^']+'\s*,\s*'(\d+)'\s*\)", page_html):
            if sid not in sec_ids:
                sec_ids.append(sid)

        out = []
        for sid in sec_ids:
            pg = 1
            max_pg = 1
            while pg <= max_pg and pg <= 20:
                raw = fetch(f"https://interviewbix.com/get/{cat_slug}/{chap}/{sid}?page={pg}", ajax=True)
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
                    for pre in li.find_all("pre"):
                        pre.replace_with(f"\n```\n{pre.get_text()}\n```\n")
                    q_stem = clean_text(li.get_text("\n", strip=False))
                    opts = []
                    corr_idx = 0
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

                    ans_div = s.find(id=f"divAnswer_{q_idx}")
                    expl = ""
                    if ans_div:
                        ab = ans_div.find(id=f"s_q_ans_{q_idx}")
                        if ab:
                            val = ab.get_text(strip=True).upper()
                            if val in ("A", "B", "C", "D"):
                                corr_idx = "ABCD".index(val)
                        eparts = []
                        passed = False
                        for p in ans_div.find_all(["p", "div"]):
                            if "va_expla_txt" in (" ".join(p.get("class") or [])):
                                passed = True
                                continue
                            if passed:
                                tx = clean_text(p.get_text(" ", strip=True))
                                tx = re.sub(r"No answer description available for this question\.?", "", tx, flags=re.I)
                                tx = re.sub(r"Let us discuss\.?", "", tx, flags=re.I).strip()
                                if tx and tx not in eparts:
                                    eparts.append(tx)
                        expl = " ".join(eparts).strip()
                    if not expl:
                        expl = f"Correct answer: {opts[corr_idx]}"
                    out.append({
                        "id": f"ib-{lang}-{chap}-s{sid}-p{pg}-q{q_idx}",
                        "lang": lang,
                        "topic": chap,
                        "topicTitle": title,
                        "question": q_stem,
                        "options": opts[:4],
                        "correctAnswer": corr_idx,
                        "explanation": expl,
                        "source": "interviewbix",
                    })
                pg += 1
        return lang, out

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for lang, items in pool.map(scrape_chap, chapters):
            for it in items:
                sig = hashlib.md5((lang + "|" + it["question"].lower()).encode("utf-8")).hexdigest()
                if sig not in seen_sigs:
                    seen_sigs.add(sig)
                    mcqs_by_lang.setdefault(lang, []).append(it)
    return mcqs_by_lang


# ---------------------------------------------------------------------------
# 5. Official Rust Book + PHP/R extra tutorials
# ---------------------------------------------------------------------------
def scrape_rust_book():
    toc_html = fetch("https://doc.rust-lang.org/book/toc.html")
    if not toc_html:
        return []
    chapters = []
    seen = set()
    for ch in re.findall(r'ch\d{2}-\d{2}-[a-z0-9-]+\.html', toc_html):
        if ch not in seen and not ch.endswith("00-introduction.html"):
            seen.add(ch)
            chapters.append("https://doc.rust-lang.org/book/" + ch)

    def parse_ch(url):
        h = fetch(url)
        if not h:
            return None
        s = BeautifulSoup(h, "html.parser")
        main = s.find("main")
        if not main:
            return None
        for rm in main.find_all(["script", "style", "button"]):
            rm.decompose()
        h1 = main.find("h1")
        title = clean_text(h1.get_text(" ", strip=True)) if h1 else url.split("/")[-1].replace(".html", "")
        imgs = []
        for im in main.find_all("img"):
            src = im.get("src") or ""
            local_img = download_prog_image(src, url, prefix="rb-rust")
            if local_img:
                im["src"] = local_img
                imgs.append(local_img)
            else:
                im.decompose()
        code_blocks = []
        for pre in main.find_all("pre"):
            code = pre.get_text("\n", strip=False).strip()
            if len(code) >= 15 and ("fn " in code or "let " in code or "struct " in code or "enum " in code or "println!" in code or "match " in code):
                code_blocks.append(code)
        body_html = str(main)
        if len(strip_html(body_html)) < 300:
            return None
        return {
            "source": "rustbook",
            "lang": "rust",
            "url": url,
            "slug": url.split("/")[-1].replace(".html", ""),
            "title": title,
            "html": body_html,
            "codeBlocks": code_blocks[:6],
            "images": imgs[:4],
        }

    articles = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for res in pool.map(parse_ch, chapters[:60]):
            if res:
                articles.append(res)
    return articles


# ---------------------------------------------------------------------------
# 6. GitHub Skill Assessment Markdown Quizzes (C#, JS, Go, PHP, R, Rust)
# ---------------------------------------------------------------------------
EBAZHANOV_PATHS = {
    "csharp": "c-sharp/c-sharp-quiz.md",
    "javascript": "javascript/javascript-quiz.md",
    "go": "go/go-quiz.md",
    "php": "php/php-quiz.md",
    "r": "r/r-quiz.md",
    "rust": "rust/rust-quiz.md",
}


def scrape_ebazhanov_quizzes(target_langs):
    mcqs_by_lang = {l: [] for l in target_langs}
    for lang in target_langs:
        rel = EBAZHANOV_PATHS.get(lang)
        if not rel:
            continue
        md = fetch(f"https://raw.githubusercontent.com/Ebazhanov/linkedin-skill-assessments-quizzes/main/{rel}")
        if not md:
            continue
        blocks = re.split(r"\n(?=####\s+Q\d+\.)", "\n" + md)
        seen_q = set()
        for blk in blocks:
            m_hdr = re.match(r"####\s+Q\d+\.\s*(.+)", blk.strip())
            if not m_hdr:
                continue
            # Everything between header and first option `- [` is the question stem (may include code fence)
            body = blk.strip()[m_hdr.end():]
            opt_split = re.split(r"\n(?=-\s+\[[xX ]\])", body, maxsplit=1)
            stem_extra = opt_split[0].strip() if len(opt_split) > 1 else ""
            q_stem = (m_hdr.group(1).strip() + ("\n\n" + stem_extra if stem_extra else "")).strip()
            if len(opt_split) < 2:
                continue
            rest = opt_split[1]
            # Split individual options starting with `- [x]` or `- [ ]`
            raw_opts = re.split(r"(?:^|\n)(?=-\s+\[[xX ]\])", rest)
            opts = []
            corr_idx = -1
            expl = ""
            for o_raw in raw_opts:
                om = re.match(r"-\s+\[([xX ])\]\s*(.*)", o_raw, re.S)
                if not om:
                    continue
                is_corr = om.group(1).lower() == "x"
                o_body = om.group(2)
                # Explanation or reference URL may sit at bottom of last option
                exp_m = re.search(r"\n\*\*Explanation:\*\*\s*(.*)", o_body, re.S)
                if exp_m:
                    expl = clean_text(exp_m.group(1).split("\n[")[0])
                    o_body = o_body[:exp_m.start()]
                # Drop markdown reference links `[text](http...)` trailing option
                o_body = re.sub(r"\n\[[^\]]+\]\(https?://[^)]+\)\.?\s*$", "", o_body.strip(), flags=re.M)
                o_body = o_body.replace("&shy;", "").strip()
                # Collapse fenced code inside option into clean inline/readable text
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
            if sig in seen_q:
                continue
            seen_q.add(sig)
            mcqs_by_lang[lang].append({
                "id": f"eb-{lang}-{len(mcqs_by_lang[lang]) + 1}",
                "lang": lang,
                "topic": lang,
                "question": q_stem,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": expl or f"Correct answer: {opts[corr_idx]}",
                "source": "skill_assessment",
            })
    return mcqs_by_lang


# ---------------------------------------------------------------------------
# 7. IncludeHelp Structured MCQs & Aptitude Pages (C#, JS, Go, PHP)
# ---------------------------------------------------------------------------
IH_MCQ_PAGES = {
    "csharp": [
        "https://www.includehelp.com/mcq/csharp-multiple-choice-questions-mcqs.aspx",
        "https://www.includehelp.com/dot-net/c-sharp-aptitude-questions-and-answers.aspx",
    ],
    "javascript": [
        "https://www.includehelp.com/mcq/javascript-multiple-choice-questions-mcqs.aspx",
    ],
    "php": [
        "https://www.includehelp.com/mcq/php-multiple-choice-questions-mcqs.aspx",
        "https://www.includehelp.com/php/aptitude-questions-and-answers.aspx",
    ],
    "go": [
        "https://www.includehelp.com/golang/aptitude-questions-and-answers.aspx",
    ],
}


def scrape_includehelp_mcqs(target_langs):
    mcqs_by_lang = {l: [] for l in target_langs}
    seen_q = set()

    def parse_ih_page(url, lang):
        h = fetch(url)
        if not h:
            return []
        s = BeautifulSoup(h, "html.parser")
        out = []
        # Find <ol> option lists paired with Answer paragraphs or <div class="answer">
        for ol in s.find_all("ol"):
            raw_lis = ol.find_all("li", recursive=False)
            lis = [clean_text(li.get_text(" ", strip=True)) for li in raw_lis]
            if len(lis) < 2 or len(lis) > 5:
                continue
            # Walk backward to find question prompt (<p><b>..., <pre>, etc.)
            q_parts = []
            prev = ol.find_previous_sibling()
            steps = 0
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
            # Check <a class="cor"> inside <li> first (Aptitude pages)
            corr_idx = -1
            for idx_li, li in enumerate(raw_lis):
                a_cor = li.find("a", class_="cor")
                if a_cor:
                    corr_idx = idx_li
                    break
            # Walk forward for Answer: / Explanation: or <div class="answer">
            expl = ""
            nxt = ol.find_next_sibling()
            fsteps = 0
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
            out.append({
                "id": f"ih-{lang}-{len(out) + 1}",
                "lang": lang,
                "topic": url.split("/")[-1].replace(".aspx", ""),
                "question": q_stem,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": expl or f"Correct answer: {opts[corr_idx]}",
                "source": "includehelp",
            })
        return out

    for lang in target_langs:
        urls = list(IH_MCQ_PAGES.get(lang, []))
        expanded_urls = []
        for u in urls:
            expanded_urls.append(u)
            if "aptitude-questions-and-answers.aspx" in u:
                h = fetch(u)
                if h:
                    base_dir = u.rsplit("/", 1)[0] + "/"
                    for rel in re.findall(r'href="([a-z0-9-]+-(?:aptitude-questions-and-answers|mcq|questions)[a-z0-9-]*\.aspx)"', h, re.I):
                        full = urllib.parse.urljoin(base_dir, rel)
                        if full not in expanded_urls:
                            expanded_urls.append(full)
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            for items in pool.map(lambda u: parse_ih_page(u, lang), expanded_urls[:25]):
                for it in items:
                    sig = hashlib.md5((lang + "|" + it["question"].lower()).encode("utf-8")).hexdigest()
                    if sig not in seen_q:
                        seen_q.add(sig)
                        mcqs_by_lang[lang].append(it)
    return mcqs_by_lang


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--langs",
        default="csharp,javascript,go,php,r,rust",
        help="Comma-separated languages to scrape, or 'all'",
    )
    args = parser.parse_args()
    all_langs = ["c", "cpp", "java", "python", "csharp", "javascript", "go", "php", "r", "rust"]
    target_langs = all_langs if args.langs.strip().lower() == "all" else [
        l.strip().lower() for l in args.langs.split(",") if l.strip().lower() in all_langs
    ]

    t0 = time.time()
    if OUT_JSON.exists():
        bundle = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    else:
        bundle = {"articles": {}, "mcqs": {}}
    bundle.setdefault("articles", {})
    bundle.setdefault("mcqs", {})

    for lang in target_langs:
        print(f"Scraping tutorials for {lang.upper()}...")
        pz = scrape_programiz_lang(lang, PROGRAMIZ_HUBS[lang]) if lang in PROGRAMIZ_HUBS else []
        w3 = scrape_w3schools_lang(lang, W3S_HUBS[lang]) if lang in W3S_HUBS else []
        gfg_arts, gfg_mcqs = scrape_gfg_lang(lang, GFG_HUBS[lang]) if lang in GFG_HUBS else ([], [])
        extra_arts = scrape_rust_book() if lang == "rust" else []
        bundle["articles"][lang] = pz + extra_arts + gfg_arts + w3
        bundle["mcqs"][lang] = list(gfg_mcqs)
        print(f"  {lang.upper()}: Programiz={len(pz)}, GFG_arts={len(gfg_arts)}, W3S={len(w3)}, Extra={len(extra_arts)}, GFG_mcqs={len(gfg_mcqs)}")

    print("Scraping InterviewBix MCQs...")
    ib_mcqs = scrape_interviewbix_prog(target_langs)
    for lang, items in ib_mcqs.items():
        if items:
            bundle["mcqs"].setdefault(lang, []).extend(items)
            print(f"  IB {lang.upper()}: {len(items)} MCQs")

    print("Scraping Skill-Assessment Markdown MCQs...")
    eb_mcqs = scrape_ebazhanov_quizzes(target_langs)
    for lang, items in eb_mcqs.items():
        if items:
            bundle["mcqs"].setdefault(lang, []).extend(items)
            print(f"  SkillAssess {lang.upper()}: {len(items)} MCQs")

    print("Scraping IncludeHelp MCQs...")
    ih_mcqs = scrape_includehelp_mcqs(target_langs)
    for lang, items in ih_mcqs.items():
        if items:
            bundle["mcqs"].setdefault(lang, []).extend(items)
            print(f"  IncludeHelp {lang.upper()}: {len(items)} MCQs")

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")

    img_count = len(list(PUBLIC_IMG_DIR.glob("*"))) if PUBLIC_IMG_DIR.exists() else 0
    print(f"Done in {time.time() - t0:.1f}s -> {OUT_JSON} (images={img_count})")


if __name__ == "__main__":
    main()
