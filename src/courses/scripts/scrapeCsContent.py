"""
Multi-site Computer Science scraper for all 7 courses under:
  unique/seed-seb/frontend/src/courses/data/catalog/05-computer-science/
  (compiler-design, computer-architecture, computer-networks, dbms,
   electronics-hardware, operating-systems, software-engineering)

Scrapes tutorials, diagrams, code blocks, and MCQs from:
  1) GeeksforGeeks CS Tutorials + Quiz API (CD, COA, CN, DBMS, Digital Logic, OS, SE)
  2) TPointTech CS MCQs (CD, COA, CN, DBMS, Digital Electronics, OS, SE)
  3) IncludeHelp CS MCQs (OS, CN, COA, DBMS, DBMS Aptitude, Computer Hardware/Memory)
  4) InterviewBix /cse CS MCQs (OS, Networking, Database Systems, Language Processors, Hardware, Digital Electronics, System Analysis & Design)

Outputs:
  - Downloaded diagram images -> unique/seed-seb/frontend/public/seed-contents/cs-images/
  - Structured JSON bundle    -> C:\\Users\\ashok\\Downloads\\Development Works\\PI Scrapper\\cs_scraped_data.json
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
PUBLIC_IMG_DIR = FRONTEND_DIR / "public" / "seed-contents" / "cs-images"
OUT_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\cs_scraped_data.json")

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

ALL_CS_COURSES = [
    "compiler-design",
    "computer-architecture",
    "computer-networks",
    "dbms",
    "electronics-hardware",
    "operating-systems",
    "software-engineering",
]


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


def download_cs_image(img_url: str, base_url: str, prefix: str = "cs") -> str:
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
    return f"/seed-contents/cs-images/{local_name}"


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
        local = download_cs_image(src, base_url, prefix=prefix)
        if local:
            im["src"] = local
            imgs.append(local)
        else:
            im.decompose()
    return imgs


# ---------------------------------------------------------------------------
# 1. GeeksforGeeks CS Tutorials + Quiz Links Discovery
# ---------------------------------------------------------------------------
GFG_CS_HUBS = {
    "compiler-design": ("https://www.geeksforgeeks.org/compiler-design/compiler-design-tutorials/", "/compiler-design/"),
    "computer-architecture": ("https://www.geeksforgeeks.org/computer-organization-architecture/computer-organization-and-architecture-tutorials/", "/computer-organization-architecture/"),
    "computer-networks": ("https://www.geeksforgeeks.org/computer-networks/computer-network-tutorials/", "/computer-networks/"),
    "dbms": ("https://www.geeksforgeeks.org/dbms/dbms/", "/dbms/"),
    "electronics-hardware": ("https://www.geeksforgeeks.org/digital-logic/digital-electronics-logic-design-tutorials/", "/digital-logic/"),
    "operating-systems": ("https://www.geeksforgeeks.org/operating-systems/operating-systems/", "/operating-systems/"),
    "software-engineering": ("https://www.geeksforgeeks.org/software-engineering/software-engineering/", "/software-engineering/"),
}


def scrape_gfg_cs_course(course: str, hub_url: str, path_part: str):
    h = fetch(hub_url)
    if not h:
        return [], []
    art_urls = {hub_url}
    quiz_slugs = set()
    for m in re.findall(rf'https://www\.geeksforgeeks\.org{re.escape(path_part)}[a-z0-9-]+/?', h):
        if "quiz" in m or "-gq" in m:
            quiz_slugs.add(m.rstrip("/").split("/")[-1])
        elif "interview-questions" not in m:
            art_urls.add(m)
    for sl in re.findall(r'geeksforgeeks\.org/quizzes/([a-z0-9-]+)/?', h):
        if sl not in ("quizzes",):
            quiz_slugs.add(sl)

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
            imgs = clean_container_imgs(art_soup, url, prefix=f"gfg-{course[:5]}")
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
        arts = [r for r in pool.map(parse_one, sorted(art_urls)[:65]) if r]

    # Scrape GFG quizzes discovered + known quiz slugs
    mcqs = []
    seen = set()
    for slug in sorted(quiz_slugs)[:12]:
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
            sig = hashlib.md5(q_text.lower().encode("utf-8")).hexdigest()
            if sig in seen:
                continue
            seen.add(sig)
            mcqs.append({
                "id": f"gfgq-{course}-{r.get('id', len(mcqs))}",
                "topic": slug,
                "question": q_text,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": strip_html(r.get("explanation") or "") or f"Correct answer: {opts[corr_idx]}",
                "source": "gfg_quiz",
            })
    return arts, mcqs


# ---------------------------------------------------------------------------
# 2. TPointTech CS MCQs (all 7 CS tracks)
# ---------------------------------------------------------------------------
TPT_CS_MCQS = {
    "compiler-design": ["https://www.tpointtech.com/compiler-design-mcq"],
    "computer-architecture": ["https://www.tpointtech.com/computer-architecture-mcq"],
    "computer-networks": ["https://www.tpointtech.com/computer-network-mcq"],
    "dbms": ["https://www.tpointtech.com/dbms-mcq"],
    "electronics-hardware": ["https://www.tpointtech.com/digital-electronics-mcq"],
    "operating-systems": ["https://www.tpointtech.com/operating-system-mcq"],
    "software-engineering": ["https://www.tpointtech.com/software-engineering-mcq"],
}


def scrape_tpointtech_cs() -> dict:
    out = {c: [] for c in ALL_CS_COURSES}
    for course, urls in TPT_CS_MCQS.items():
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


# ---------------------------------------------------------------------------
# 3. IncludeHelp CS MCQs + Aptitude
# ---------------------------------------------------------------------------
IH_CS_MCQS = {
    "operating-systems": ["https://www.includehelp.com/mcq/operating-system-mcqs.aspx"],
    "computer-networks": ["https://www.includehelp.com/mcq/computer-network-mcqs.aspx"],
    "computer-architecture": [
        "https://www.includehelp.com/mcq/computer-organization-and-architecture-mcqs.aspx",
        "https://www.includehelp.com/mcq/computer-memory-mcqs.aspx",
        "https://www.includehelp.com/mcq/microprocessor-mcqs.aspx",
    ],
    "dbms": [
        "https://www.includehelp.com/mcq/dbms-multiple-choice-questions-mcqs-and-answers.aspx",
        "https://www.includehelp.com/dbms/aptitude-questions-and-answers.aspx",
    ],
}


def scrape_includehelp_cs() -> dict:
    out = {c: [] for c in ALL_CS_COURSES}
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
                "topic": course,
                "question": q_stem,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": expl or f"Correct answer: {opts[corr_idx]}",
                "source": "includehelp",
            })
        return res

    for course, urls in IH_CS_MCQS.items():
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
        for u in expanded[:15]:
            for it in parse_ih_page(u, course):
                sig = hashlib.md5(it["question"].lower().encode("utf-8")).hexdigest()
                if sig not in seen_q:
                    seen_q.add(sig)
                    out[course].append(it)
    return out


# ---------------------------------------------------------------------------
# 4. InterviewBix /cse CS MCQs (CD, COA/Hardware, CN, DBMS, Electronics, OS, SE)
# ---------------------------------------------------------------------------
IB_CS_MAP = {
    "language-processors": "compiler-design",
    "computer-hardware": "computer-architecture",
    "computer-fundamentals": "computer-architecture",
    "networking": "computer-networks",
    "database-systems": "dbms",
    "digital-computer-electronics": "electronics-hardware",
    "electronic-principles": "electronics-hardware",
    "operating-systems-concepts": "operating-systems",
    "unix": "operating-systems",
    "linux": "operating-systems",
    "system-analysis-and-design": "software-engineering",
}


def scrape_interviewbix_cs() -> dict:
    out = {c: [] for c in ALL_CS_COURSES}
    html_txt = fetch("https://interviewbix.com/cse")
    if not html_txt:
        return out
    soup = BeautifulSoup(html_txt, "html.parser")
    targets = []
    seen_chap = set()
    for a in soup.find_all("a", href=True):
        href = a["href"].split("#")[0]
        if href.startswith("https://interviewbix.com"):
            href = href[len("https://interviewbix.com"):]
        m = re.match(r"^/cse/([^/]+)/(\d+)$", href)
        if m:
            chap, sec_id = m.group(1), m.group(2)
            course = IB_CS_MAP.get(chap)
            if course and chap not in seen_chap:
                seen_chap.add(chap)
                targets.append((course, chap, sec_id))

    seen_sig = set()

    def scrape_one(item):
        course, chap, def_sec = item
        page_html = fetch(f"https://interviewbix.com/cse/{chap}/{def_sec}")
        sec_ids = [def_sec]
        for sid in re.findall(r"section_change\(\s*'[^']+'\s*,\s*'[^']+'\s*,\s*'(\d+)'\s*\)", page_html):
            if sid not in sec_ids:
                sec_ids.append(sid)
        res = []
        for sid in sec_ids:
            pg, max_pg = 1, 1
            while pg <= max_pg and pg <= 15:
                raw = fetch(f"https://interviewbix.com/get/cse/{chap}/{sid}?page={pg}", ajax=True)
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
                    res.append({
                        "id": f"ib-{course}-{chap}-s{sid}-p{pg}-q{q_idx}",
                        "topic": course,
                        "question": q_stem,
                        "options": opts,
                        "correctAnswer": corr_idx,
                        "explanation": f"Correct answer: {opts[corr_idx]}",
                        "source": "interviewbix",
                    })
                pg += 1
        return course, res

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for course, items in pool.map(scrape_one, targets):
            for it in items:
                sig = hashlib.md5(it["question"].lower().encode("utf-8")).hexdigest()
                if sig not in seen_sig:
                    seen_sig.add(sig)
                    out[course].append(it)
    return out


def main():
    t0 = time.time()
    articles_by_course = {c: [] for c in ALL_CS_COURSES}
    mcqs_by_course = {c: [] for c in ALL_CS_COURSES}

    for course, (hub_url, path_part) in GFG_CS_HUBS.items():
        print(f"Scraping GFG tutorials & quizzes for {course.upper()}...")
        arts, gfg_q = scrape_gfg_cs_course(course, hub_url, path_part)
        articles_by_course[course].extend(arts)
        mcqs_by_course[course].extend(gfg_q)
        print(f"  {course:22}: GFG_arts={len(arts)}, GFG_mcqs={len(gfg_q)}")

    print("Scraping CS MCQs (TPointTech, IncludeHelp, InterviewBix)...")
    for src_name, fn in (
        ("TPointTech", scrape_tpointtech_cs),
        ("IncludeHelp", scrape_includehelp_cs),
        ("InterviewBix", scrape_interviewbix_cs),
    ):
        res = fn()
        for c, items in res.items():
            if items:
                mcqs_by_course[c].extend(items)
                print(f"  {src_name:12} {c:22}: {len(items)}")

    for c in ALL_CS_COURSES:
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
