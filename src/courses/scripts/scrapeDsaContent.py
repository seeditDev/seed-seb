"""
Multi-site DSA scraper for all 7 courses under:
  unique/seed-seb/frontend/src/courses/data/catalog/02-dsa/

Scrapes authoritative DSA tutorials, diagrams, code implementations, and MCQs from:
  1) Programiz DSA (https://www.programiz.com/dsa)
  2) W3Schools DSA (https://www.w3schools.com/dsa/)
  3) CP-Algorithms (https://cp-algorithms.com/)
  4) GeeksforGeeks DSA Tutorials (__NEXT_DATA__)
  5) GeeksforGeeks DSA Quizzes (apiwrite.geeksforgeeks.org JSON API, all 50+ quiz topics)
  6) IncludeHelp DSA & Algorithms MCQs
  7) TPointTech DSA & DAA MCQs + Tutorials
  8) PrepInsta DSA Tutorials & Interview Bit/Testbank DSA questions
  9) Localizes existing external DSA images (wikimedia, ibb.co, codechef learning diagrams)

Outputs:
  - Downloaded diagram images -> unique/seed-seb/frontend/public/seed-contents/dsa-images/
  - Structured JSON bundle    -> C:\\Users\\ashok\\Downloads\\Development Works\\PI Scrapper\\dsa_scraped_data.json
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
PUBLIC_IMG_DIR = FRONTEND_DIR / "public" / "seed-contents" / "dsa-images"
DSA_CATALOG_DIR = FRONTEND_DIR / "src" / "courses" / "data" / "catalog" / "02-dsa"
OUT_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\dsa_scraped_data.json")
LOCAL_TESTBANK_DIR = Path(r"C:\Users\ashok\Downloads\SEED works\GitHub\seed-contents\mcqs\testBank")

HEADERS_HTML = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

SKIP_IMG_TOKENS = (
    "logo", "favicon", "facebook", "twitter", "linkedin", "whatsapp", "instagram",
    "youtube", "avatar", "author", "banner", "promo", "badge", "btn", "icon",
    "spinner", "pixel", "share", "arrow", "appstore", "playstore", "programiz-pro",
    "/ads/", "_ads", "-ads", "advert", "subscribe", "telegram", "discord",
)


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


def download_dsa_image(img_url: str, base_url: str, prefix: str = "dsa") -> str:
    if not img_url or img_url.startswith("data:"):
        return ""
    if img_url.startswith("//"):
        img_url = "https:" + img_url
    elif img_url.startswith("/"):
        img_url = urllib.parse.urljoin(base_url, img_url)
    elif not img_url.startswith("http"):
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
    return f"/seed-contents/dsa-images/{local_name}"


def clean_text(text: str) -> str:
    text = text.replace("\xa0", " ").replace("\u200b", "").replace("¶", "")
    text = re.sub(r"[ \t\r]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def strip_html(raw: str) -> str:
    if not raw:
        return ""
    return clean_text(BeautifulSoup(raw, "html.parser").get_text(" ", strip=True))


def extract_clean_code(pre_tag) -> str:
    for br in pre_tag.find_all("br"):
        br.replace_with("\n")
    return pre_tag.get_text("", strip=False).strip("\n\r")


def clean_container_imgs(container, base_url: str, prefix: str) -> list:
    imgs = []
    for im in list(container.find_all("img")):
        if not getattr(im, "attrs", None):
            continue
        src = im.get("src") or im.get("data-src") or ""
        local = download_dsa_image(src, base_url, prefix=prefix)
        if local:
            im["src"] = local
            imgs.append(local)
        else:
            im.decompose()
    return imgs


# ---------------------------------------------------------------------------
# 1. Programiz DSA
# ---------------------------------------------------------------------------
def scrape_programiz_dsa() -> list:
    hub = "https://www.programiz.com/dsa"
    h = fetch(hub)
    if not h:
        return []
    s = BeautifulSoup(h, "html.parser")
    links, seen = [], set()
    for a in s.find_all("a", href=True):
        href = a["href"].split("#")[0].rstrip("/")
        if href.startswith("/dsa/") and href not in seen and "online-compiler" not in href:
            seen.add(href)
            links.append("https://www.programiz.com" + href)

    def parse_one(url):
        p = fetch(url)
        if not p:
            return None
        ps = BeautifulSoup(p, "html.parser")
        main = ps.find("div", class_="content") or ps.find("main")
        if not main:
            return None
        for rm in main.find_all(["script", "style", "nav", "aside", "form", "button"]):
            rm.decompose()
        for rm_cls in ("toc-wrapper", "author-details", "share-links", "social-share", "right-bar", "card-alt"):
            for el in main.find_all(class_=re.compile(rm_cls)):
                el.decompose()
        h1 = ps.find("h1")
        title = clean_text(h1.get_text(" ", strip=True)) if h1 else url.split("/")[-1].replace("-", " ").title()
        imgs = clean_container_imgs(main, url, prefix="pz-dsa")
        codes = []
        for pre in main.find_all("pre"):
            c = extract_clean_code(pre)
            if len(c) >= 18 and not re.match(r"^(Output|Result)\b", c.strip(), re.I):
                codes.append(c)
        if len(strip_html(str(main))) < 250:
            return None
        return {
            "source": "programiz",
            "url": url,
            "slug": url.split("/")[-1],
            "title": title,
            "html": str(main),
            "codeBlocks": codes[:6],
            "images": imgs[:4],
        }

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        return [r for r in pool.map(parse_one, links[:90]) if r]


# ---------------------------------------------------------------------------
# 2. W3Schools DSA
# ---------------------------------------------------------------------------
def scrape_w3schools_dsa() -> list:
    hub = "https://www.w3schools.com/dsa/"
    h = fetch(hub)
    if not h:
        return []
    s = BeautifulSoup(h, "html.parser")
    side = s.find(id="leftmenuinnerinner")
    links, seen = [], set()
    if side:
        for a in side.find_all("a", href=True):
            href = a["href"].split("#")[0]
            if not href or "exercise" in href or "quiz" in href or "http" in href:
                continue
            full = urllib.parse.urljoin(hub, href)
            if full not in seen:
                seen.add(full)
                links.append(full)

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
        imgs = clean_container_imgs(main, url, prefix="w3-dsa")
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
            "url": url,
            "slug": url.split("/")[-1].replace(".php", ""),
            "title": title,
            "html": str(main),
            "codeBlocks": list(dict.fromkeys(codes))[:5],
            "images": imgs[:4],
        }

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        return [r for r in pool.map(parse_one, links[:90]) if r]


# ---------------------------------------------------------------------------
# 3. CP-Algorithms (e-maxx-eng)
# ---------------------------------------------------------------------------
def scrape_cp_algorithms() -> list:
    hub = "https://cp-algorithms.com/"
    h = fetch(hub)
    if not h:
        return []
    links, seen = [], set()
    for rel in re.findall(r'href="([^"]+\.html)"', h):
        if rel.startswith("http") or "index.html" in rel or "contrib" in rel or "tags.html" in rel:
            continue
        full = urllib.parse.urljoin(hub, rel)
        if full not in seen:
            seen.add(full)
            links.append(full)

    def parse_one(url):
        p = fetch(url)
        if not p:
            return None
        ps = BeautifulSoup(p, "html.parser")
        art = ps.find("article")
        if not art:
            return None
        for rm in art.find_all(["script", "style", "button"]):
            rm.decompose()
        h1 = art.find("h1")
        title = clean_text(h1.get_text(" ", strip=True)) if h1 else url.split("/")[-1].replace(".html", "").replace("-", " ").title()
        imgs = clean_container_imgs(art, url, prefix="cpa-dsa")
        codes = []
        for pre in art.find_all("pre"):
            c = extract_clean_code(pre)
            if len(c) >= 18 and not re.match(r"^(Output|Result)\b", c.strip(), re.I):
                codes.append(c)
        if len(strip_html(str(art))) < 300:
            return None
        return {
            "source": "cp-algorithms",
            "url": url,
            "slug": url.split("/")[-1].replace(".html", ""),
            "title": title,
            "html": str(art),
            "codeBlocks": codes[:6],
            "images": imgs[:4],
        }

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        return [r for r in pool.map(parse_one, links[:150]) if r]


# ---------------------------------------------------------------------------
# 4. GeeksforGeeks DSA Tutorials & Curated Hub Topics
# ---------------------------------------------------------------------------
GFG_DSA_HUBS = [
    "https://www.geeksforgeeks.org/dsa/dsa-tutorial-learn-data-structures-and-algorithms/",
    "https://www.geeksforgeeks.org/dsa/binary-search/",
    "https://www.geeksforgeeks.org/dsa/two-pointers-technique/",
    "https://www.geeksforgeeks.org/dsa/window-sliding-technique/",
    "https://www.geeksforgeeks.org/dsa/disjoint-set-data-structures/",
    "https://www.geeksforgeeks.org/dsa/topological-sorting/",
    "https://www.geeksforgeeks.org/dsa/sieve-of-eratosthenes/",
    "https://www.geeksforgeeks.org/dsa/dynamic-programming/",
    "https://www.geeksforgeeks.org/dsa/graph-data-structure-and-algorithms/",
    "https://www.geeksforgeeks.org/dsa/bitwise-algorithms/",
    "https://www.geeksforgeeks.org/dsa/greedy-algorithms/",
    "https://www.geeksforgeeks.org/dsa/backtracking-algorithms/",
]


def scrape_gfg_dsa_articles() -> list:
    art_urls = set()
    for hu in GFG_DSA_HUBS:
        h = fetch(hu)
        if not h:
            continue
        art_urls.add(hu)
        for m in re.findall(r'https://www\.geeksforgeeks\.org/dsa/[a-z0-9-]+/?', h):
            if "quiz" not in m and "-gq" not in m and "interview-questions" not in m:
                art_urls.add(m)

    def parse_one(url):
        p = fetch(url)
        if not p:
            return None
        ps = BeautifulSoup(p, "html.parser")
        nd = ps.find("script", id="__NEXT_DATA__")
        if not nd or not nd.string:
            return None
        try:
            pp = json.loads(nd.string).get("props", {}).get("pageProps", {})
            post = pp.get("postDataFromWriteApi") or pp.get("postData") or {}
            post_html = post.get("post_content") or ""
            title = clean_text(post.get("post_title") or url.rstrip("/").split("/")[-1])
        except Exception:
            return None
        if len(post_html) < 400:
            return None
        art_soup = BeautifulSoup(post_html, "html.parser")
        imgs = clean_container_imgs(art_soup, url, prefix="gfg-dsa")
        codes = []
        for pre in art_soup.find_all("pre"):
            c = extract_clean_code(pre)
            if len(c) >= 18:
                codes.append(c)
        return {
            "source": "geeksforgeeks",
            "url": url,
            "slug": url.rstrip("/").split("/")[-1],
            "title": title,
            "html": str(art_soup),
            "codeBlocks": codes[:6],
            "images": imgs[:4],
        }

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        return [r for r in pool.map(parse_one, sorted(art_urls)[:190]) if r]


# ---------------------------------------------------------------------------
# 5. PrepInsta DSA Tutorials + Top-100 Codes
# ---------------------------------------------------------------------------
def scrape_prepinsta_dsa() -> list:
    hubs = [
        "https://prepinsta.com/data-structures/",
        "https://prepinsta.com/data-structures-and-algorithms-in-python/",
        "https://prepinsta.com/top-100-codes/",
    ]
    urls = set()
    for hu in hubs:
        h = fetch(hu)
        if not h:
            continue
        for m in re.findall(r'https://prepinsta\.com/(?:data-structures[^"\'\s<>]*|algorithms[^"\'\s<>]*)', h):
            if "#" not in m and "?" not in m and len(m) < 95:
                urls.add(m.rstrip("/") + "/")

    def parse_one(url):
        try:
            p = fetch(url)
            if not p:
                return None
            ps = BeautifulSoup(p, "html.parser")
            main = ps.find("div", class_=re.compile("entry-content|elementor-widget-theme-post-content")) or ps.find("article")
            if not main:
                return None
            for rm in list(main.find_all(["script", "style", "form", "button", "aside", "nav"])):
                rm.decompose()
            h1 = ps.find("h1")
            title = clean_text(h1.get_text(" ", strip=True)) if h1 else url.rstrip("/").split("/")[-1].replace("-", " ").title()
            imgs = clean_container_imgs(main, url, prefix="pi-dsa")
            codes = []
            for pre in main.find_all("pre"):
                c = extract_clean_code(pre)
                if len(c) >= 18:
                    codes.append(c)
            if len(strip_html(str(main))) < 280:
                return None
            return {
                "source": "prepinsta",
                "url": url,
                "slug": url.rstrip("/").split("/")[-1],
                "title": title,
                "html": str(main),
                "codeBlocks": codes[:5],
                "images": imgs[:4],
            }
        except Exception:
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        return [r for r in pool.map(parse_one, sorted(urls)[:70]) if r]


# ---------------------------------------------------------------------------
# 6. GeeksforGeeks DSA Quizzes via apiwrite.geeksforgeeks.org
# ---------------------------------------------------------------------------
def scrape_gfg_dsa_mcqs() -> list:
    quiz_slugs = set()
    for hub in (
        "https://www.geeksforgeeks.org/dsa/data-structure-quiz/",
        "https://www.geeksforgeeks.org/dsa/algorithms-quiz/",
        "https://www.geeksforgeeks.org/algorithms-gq/",
        "https://www.geeksforgeeks.org/dsa/data-structures-and-algorithms-online-quiz/",
    ):
        h = fetch(hub)
        if not h:
            continue
        for sl in re.findall(r'geeksforgeeks\.org/(?:quizzes/)?([a-z0-9-]+(?:quiz|mcqs?|gq)[a-z0-9-]*)/?', h):
            if sl not in ("quizzes", "articles-on-computer-science-subjects-gq"):
                quiz_slugs.add(sl)

    extra_slugs = [
        "top-50-data-structures-mcqs-with-answers",
        "top-50-algorithms-mcqs-with-answers",
        "top-mcqs-on-array-data-structure-with-answers",
        "top-mcqs-on-binary-search-algorithm-with-answers",
        "top-mcqs-on-dynamic-programming-with-answers",
        "top-mcqs-on-backtracking-algorithm-with-answers",
        "top-mcqs-on-bitwise-algorithms-and-bit-manipulations-with-answers",
        "top-mcqs-on-complexity-analysis-of-algorithms-with-answers",
        "top-mcqs-on-complexity-analysis-using-recurrence-relations-with-answers",
        "top-mcqs-on-divide-and-conquer-algrithm-with-answers",
        "top-mcqs-on-greedy-algorithms-with-answers",
        "top-mcqs-on-graph-data-structure-with-answers",
        "top-mcqs-on-heap-data-structure-with-answers",
        "top-mcqs-on-hashing-data-structure-with-answers",
        "top-mcqs-on-linked-list-data-structure-with-answers",
        "top-mcqs-on-stack-data-structure-with-answers",
        "top-mcqs-on-queue-data-structure-with-answers",
        "top-mcqs-on-binary-trees-data-structure-with-answers",
        "top-mcqs-on-binary-search-tree-bst-data-structure-with-answers",
        "top-mcqs-on-trie-data-structure-with-answers",
        "top-mcqs-on-recursion-algorithm-with-answers",
        "top-mcqs-on-sorting-algorithms-with-answers",
        "top-mcqs-on-mergesort-algorithm-with-answers",
        "top-mcqs-on-quicksort-algorithm-with-answers",
        "segment-trees-and-binary-indexed-trees-quiz-cip",
        "string-data-structure-quiz-for-beginners",
        "quiz-on-fibonacci-numbers",
    ]
    quiz_slugs.update(extra_slugs)

    def fetch_quiz_slug(slug: str):
        api_url = f"https://apiwrite.geeksforgeeks.org/quiz/gfg/{slug}/?page=1&page_size=60"
        raw = fetch(api_url, timeout=12)
        if not raw:
            return []
        try:
            data = json.loads(raw)
        except Exception:
            return []
        rows = data.get("results") or []
        out = []
        for r in rows:
            q_html = r.get("question") or ""
            q_soup = BeautifulSoup(q_html, "html.parser")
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
            out.append({
                "id": f"gfgq-dsa-{r.get('id', len(out))}",
                "topic": slug,
                "question": q_text,
                "options": opts[:4],
                "correctAnswer": corr_idx,
                "explanation": expl,
                "source": "gfg_quiz",
            })
        return out

    mcqs, seen = [], set()
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        for items in pool.map(fetch_quiz_slug, sorted(quiz_slugs)):
            for it in items:
                sig = hashlib.md5(it["question"].lower().encode("utf-8")).hexdigest()
                if sig not in seen:
                    seen.add(sig)
                    mcqs.append(it)
    return mcqs


# ---------------------------------------------------------------------------
# 7. IncludeHelp + TPointTech DSA MCQs + Local Testbank DSA Filter
# ---------------------------------------------------------------------------
def scrape_includehelp_dsa_mcqs() -> list:
    urls = [
        "https://www.includehelp.com/mcq/data-structure-and-algorithms-dsa-mcqs.aspx",
        "https://www.includehelp.com/mcq/algorithms-multiple-choice-questions.aspx",
    ]
    mcqs, seen = [], set()
    for url in urls:
        h = fetch(url)
        if not h:
            continue
        s = BeautifulSoup(h, "html.parser")
        for ol in s.find_all("ol"):
            lis = [clean_text(li.get_text(" ", strip=True)) for li in ol.find_all("li", recursive=False)]
            if len(lis) < 2 or len(lis) > 5:
                continue
            q_parts = []
            prev = ol.find_previous_sibling()
            steps = 0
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
            corr_idx, expl = -1, ""
            nxt = ol.find_next_sibling()
            fsteps = 0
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
            mcqs.append({
                "id": f"ih-dsa-{len(mcqs) + 1}",
                "topic": url.split("/")[-1].replace(".aspx", ""),
                "question": q_stem,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": expl or f"Correct answer: {opts[corr_idx]}",
                "source": "includehelp",
            })
    return mcqs


def scrape_tpointtech_dsa_mcqs() -> list:
    urls = [
        "https://www.tpointtech.com/data-structure-mcq",
        "https://www.tpointtech.com/data-structure-mcq-2",
        "https://www.tpointtech.com/daa-mcq",
    ]
    mcqs, seen = [], set()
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
                nxt = ol.find_next_sibling()
                steps = 0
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
            mcqs.append({
                "id": f"tpt-dsa-{len(mcqs) + 1}",
                "topic": url.split("/")[-1],
                "question": q_stem,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": expl,
                "source": "tpointtech",
            })
    return mcqs


def load_local_dsa_mcqs() -> list:
    if not LOCAL_TESTBANK_DIR.exists():
        return []
    kw_re = re.compile(
        r"\b(array|stack|queue|linked list|binary search|binary tree|bst|heap|hash|"
        r"graph|dfs|bfs|dijkstra|kruskal|prim|topological|dp|dynamic programming|"
        r"recursion|backtracking|complexity|big[- ]?o|sorting|quicksort|mergesort|"
        r"bubble sort|insertion sort|trie|segment tree|sliding window|two pointer)\b",
        re.I,
    )
    out, seen = [], set()
    for fp in sorted(LOCAL_TESTBANK_DIR.glob("*.json")):
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        for q in data.get("questions", []):
            qtxt = clean_text(str(q.get("question") or ""))
            if not qtxt or not kw_re.search(qtxt + " " + str(q.get("topic") or "")):
                continue
            opts = [clean_text(str(o.get("text", o) if isinstance(o, dict) else o)) for o in (q.get("options") or [])[:4]]
            if len(opts) < 2:
                continue
            while len(opts) < 4:
                opts.append("None of the above")
            raw_ans = q.get("correctAnswer", 0)
            if isinstance(raw_ans, int) and 0 <= raw_ans < len(opts):
                corr = raw_ans
            elif isinstance(raw_ans, str) and raw_ans.upper() in ("A", "B", "C", "D"):
                corr = "ABCD".index(raw_ans.upper())
            else:
                corr = 0
            sig = hashlib.md5(qtxt.lower().encode("utf-8")).hexdigest()
            if sig in seen:
                continue
            seen.add(sig)
            out.append({
                "id": f"tb-dsa-{len(out) + 1}",
                "topic": str(q.get("topic") or fp.stem),
                "question": qtxt,
                "options": opts,
                "correctAnswer": corr,
                "explanation": str(q.get("explanation") or "").strip() or f"Correct answer: {opts[corr]}",
                "source": f"testbank_{fp.stem}",
            })
    return out


def localize_existing_dsa_images() -> dict:
    """Download existing external diagram URLs referenced inside 02-dsa modules to local assets."""
    url_map = {}
    if not DSA_CATALOG_DIR.exists():
        return url_map
    urls = set()
    for mf in DSA_CATALOG_DIR.rglob("m*.json"):
        txt = mf.read_text(encoding="utf-8")
        for u in re.findall(r"!\[[^\]]*\]\((https?://[^)]+)\)", txt):
            urls.add(u)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for u, local in zip(sorted(urls), pool.map(lambda x: download_dsa_image(x, x, prefix="ext-dsa"), sorted(urls))):
            if local:
                url_map[u] = local
    return url_map


def main():
    t0 = time.time()
    print("Scraping Programiz DSA...")
    pz = scrape_programiz_dsa()
    print(f"  Programiz: {len(pz)} articles")

    print("Scraping W3Schools DSA...")
    w3 = scrape_w3schools_dsa()
    print(f"  W3Schools: {len(w3)} articles")

    print("Scraping CP-Algorithms...")
    cpa = scrape_cp_algorithms()
    print(f"  CP-Algorithms: {len(cpa)} articles")

    print("Scraping GeeksforGeeks DSA Tutorials...")
    gfg_a = scrape_gfg_dsa_articles()
    print(f"  GFG Tutorials: {len(gfg_a)} articles")

    print("Scraping PrepInsta DSA...")
    pi_a = scrape_prepinsta_dsa()
    print(f"  PrepInsta: {len(pi_a)} articles")

    print("Scraping GeeksforGeeks DSA Quizzes (API)...")
    gfg_q = scrape_gfg_dsa_mcqs()
    print(f"  GFG Quizzes: {len(gfg_q)} MCQs")

    print("Scraping IncludeHelp & TPointTech DSA MCQs...")
    ih_q = scrape_includehelp_dsa_mcqs()
    tpt_q = scrape_tpointtech_dsa_mcqs()
    tb_q = load_local_dsa_mcqs()
    print(f"  IncludeHelp={len(ih_q)}, TPointTech={len(tpt_q)}, LocalTestbank={len(tb_q)}")

    # Deduplicate MCQs globally across all sources
    all_mcqs, seen_q = [], set()
    for q in gfg_q + ih_q + tpt_q + tb_q:
        sig = hashlib.md5(q["question"].lower().encode("utf-8")).hexdigest()
        if sig not in seen_q:
            seen_q.add(sig)
            all_mcqs.append(q)

    print("Localizing existing external DSA images...")
    img_map = localize_existing_dsa_images()
    print(f"  Localized {len(img_map)} external image URLs")

    bundle = {
        "articles": pz + gfg_a + w3 + cpa + pi_a,
        "mcqs": all_mcqs,
        "localizedImageMap": img_map,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")

    img_cnt = len(list(PUBLIC_IMG_DIR.glob("*"))) if PUBLIC_IMG_DIR.exists() else 0
    print(f"Done in {time.time() - t0:.1f}s -> {OUT_JSON} (articles={len(bundle['articles'])}, mcqs={len(all_mcqs)}, local_imgs={img_cnt})")


if __name__ == "__main__":
    main()
