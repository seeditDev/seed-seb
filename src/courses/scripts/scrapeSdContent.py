"""
Multi-site System Design scraper for all 7 courses under:
  unique/seed-seb/frontend/src/courses/data/catalog/06-system-design/
  (cloud-architecture, distributed-systems, high-level-design, low-level-design,
   microservices, scalability, system-design-fundamentals)

Scrapes architecture tutorials, diagrams, code/design implementations, and MCQs from:
  1) GeeksforGeeks System Design, LLD/Design Patterns, Microservices & Cloud Tutorials
  2) System Design Primer (GitHub donnemartin/system-design-primer + diagrams)
  3) TPointTech Cloud Computing MCQs
  4) IncludeHelp Cloud, Docker & GCP MCQs
  5) GitHub Skill Assessment Quizzes (AWS, Azure, OOP/LLD, REST API, NoSQL)
  6) Reuses domain-filtered Caching/NoSQL/Networking/DB-Replication MCQs from local bundles

Outputs:
  - Downloaded diagrams    -> unique/seed-seb/frontend/public/seed-contents/sd-images/
  - Structured JSON bundle -> C:\\Users\\ashok\\Downloads\\Development Works\\PI Scrapper\\sd_scraped_data.json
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
PUBLIC_IMG_DIR = FRONTEND_DIR / "public" / "seed-contents" / "sd-images"
SCRAPPER_DIR = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper")
OUT_JSON = SCRAPPER_DIR / "sd_scraped_data.json"

HEADERS_HTML = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

SKIP_IMG_TOKENS = (
    "logo", "favicon", "facebook", "twitter", "linkedin", "whatsapp", "instagram",
    "youtube", "avatar", "author", "banner", "promo", "badge", "btn", "icon",
    "spinner", "pixel", "share", "arrow", "appstore", "playstore", "/ads/", "_ads", "-ads", "advert",
    "subscribe", "telegram", "discord",
)

ALL_SD_COURSES = [
    "cloud-architecture",
    "distributed-systems",
    "high-level-design",
    "low-level-design",
    "microservices",
    "scalability",
    "system-design-fundamentals",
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


def download_sd_image(img_url: str, base_url: str, prefix: str = "sd") -> str:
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
    return f"/seed-contents/sd-images/{local_name}"


def clean_text(text: str) -> str:
    text = text.replace("\xa0", " ").replace("\u200b", "").replace("¶", "")
    text = re.sub(r"[ \t\r]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def clean_container_imgs(container, base_url: str, prefix: str) -> list:
    imgs = []
    for im in list(container.find_all("img")):
        if not getattr(im, "attrs", None):
            continue
        src = im.get("src") or im.get("data-src") or ""
        local = download_sd_image(src, base_url, prefix=prefix)
        if local:
            im["src"] = local
            imgs.append(local)
        else:
            im.decompose()
    return imgs


# ---------------------------------------------------------------------------
# 1. GeeksforGeeks System Design, LLD, Microservices, Cloud Tutorials
# ---------------------------------------------------------------------------
GFG_SD_HUBS = [
    ("high-level-design", "https://www.geeksforgeeks.org/system-design/system-design-tutorial/", "/system-design/"),
    ("low-level-design", "https://www.geeksforgeeks.org/system-design/what-is-low-level-design-or-lld-learn-system-design/", "/system-design/"),
    ("low-level-design", "https://www.geeksforgeeks.org/system-design/software-design-patterns/", "/system-design/"),
    ("microservices", "https://www.geeksforgeeks.org/system-design/microservices/", "/system-design/"),
    ("cloud-architecture", "https://www.geeksforgeeks.org/cloud-computing/cloud-computing/", "/cloud-computing/"),
]


def scrape_gfg_sd() -> list:
    url_to_course = {}
    for course, hub_url, path_part in GFG_SD_HUBS:
        h = fetch(hub_url)
        if not h:
            continue
        url_to_course[hub_url] = course
        for m in re.findall(rf'https://www\.geeksforgeeks\.org{re.escape(path_part)}[a-z0-9-]+/?', h):
            if "quiz" not in m and "-gq" not in m and "interview-questions" not in m:
                url_to_course.setdefault(m, course)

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
            imgs = clean_container_imgs(art_soup, url, prefix=f"gfg-sd")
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

    items = sorted(url_to_course.items())[:175]
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        return [r for r in pool.map(parse_one, items) if r]


# ---------------------------------------------------------------------------
# 2. System Design Primer Case Studies & Diagrams
# ---------------------------------------------------------------------------
def scrape_system_design_primer() -> list:
    raw_base = "https://raw.githubusercontent.com/donnemartin/system-design-primer/master/"
    urls = [
        ("scalability", "README.md"),
        ("high-level-design", "solutions/system_design/pastebin/README.md"),
        ("high-level-design", "solutions/system_design/twitter/README.md"),
        ("high-level-design", "solutions/system_design/social_graph/README.md"),
        ("high-level-design", "solutions/system_design/web_crawler/README.md"),
        ("high-level-design", "solutions/system_design/mint/README.md"),
        ("high-level-design", "solutions/system_design/sales_rank/README.md"),
        ("high-level-design", "solutions/system_design/scaling_aws/README.md"),
        ("low-level-design", "solutions/object_oriented_design/lru_cache/README.md"),
        ("low-level-design", "solutions/object_oriented_design/hash_table/README.md"),
        ("low-level-design", "solutions/object_oriented_design/parking_lot/README.md"),
    ]
    arts = []
    for course, rel in urls:
        md = fetch(raw_base + rel)
        if not md or len(md) < 400:
            continue
        dir_url = raw_base + rel.rsplit("/", 1)[0] + "/" if "/" in rel else raw_base
        imgs = []

        def repl_img(m):
            alt, path = m.group(1), m.group(2)
            local = download_sd_image(path, dir_url, prefix="sdp")
            if local:
                imgs.append(local)
                return f"![{alt}]({local})"
            return ""

        md_clean = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", repl_img, md)
        md_clean = re.sub(r'<img[^>]+src="([^"]+)"[^>]*>', lambda m: (
            f"\n![Architecture Diagram]({download_sd_image(m.group(1), dir_url, prefix='sdp')})\n"
            if download_sd_image(m.group(1), dir_url, prefix="sdp") else ""
        ), md_clean)
        title = rel.split("/")[-2].replace("_", " ").title() if "/" in rel else "System Design Primer"
        arts.append({
            "source": "system-design-primer",
            "course": course,
            "url": raw_base + rel,
            "slug": title.lower().replace(" ", "-"),
            "title": f"Architecture Case Study: {title}",
            "markdown": md_clean,
            "codeBlocks": re.findall(r"```[a-z]*\n([\s\S]*?)```", md_clean)[:4],
            "images": list(dict.fromkeys(imgs))[:4],
        })
    return arts


# ---------------------------------------------------------------------------
# 3. Multi-Site System Design, Cloud, OOP/LLD & Distributed MCQs
# ---------------------------------------------------------------------------
def scrape_sd_mcqs() -> list:
    mcqs = []

    # A. GitHub Skill Assessment Markdown Quizzes (AWS, Azure, OOP/LLD, REST, NoSQL)
    eb_sources = [
        ("cloud-architecture", "aws/aws-quiz.md"),
        ("cloud-architecture", "microsoft-azure/microsoft-azure-quiz.md"),
        ("low-level-design", "object-oriented-programming/object-oriented-programming-quiz.md"),
        ("microservices", "rest-api/rest-api-quiz.md"),
        ("distributed-systems", "nosql/nosql-quiz.md"),
    ]
    for topic_tag, rel in eb_sources:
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
                "id": f"eb-sd-{len(mcqs) + 1}",
                "topic": topic_tag,
                "question": q_stem,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": expl or f"Correct answer: {opts[corr_idx]}",
                "source": "skill_assessment",
            })

    # B. IncludeHelp Cloud, Docker, GCP MCQs
    ih_urls = [
        ("cloud-architecture", "https://www.includehelp.com/mcq/cloud-computing-sw-mcqs.aspx"),
        ("microservices", "https://www.includehelp.com/mcq/docker-mcqs.aspx"),
        ("cloud-architecture", "https://www.includehelp.com/mcq/google-cloud-platform-mcqs.aspx"),
    ]
    for topic_tag, url in ih_urls:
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
                "id": f"ih-sd-{len(mcqs) + 1}",
                "topic": topic_tag,
                "question": q_stem,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": expl or f"Correct answer: {opts[corr_idx]}",
                "source": "includehelp",
            })

    # C. TPointTech Cloud Computing MCQ (140+ MCQs)
    tpt_h = fetch("https://www.tpointtech.com/cloud-computing-mcq")
    if tpt_h:
        s = BeautifulSoup(tpt_h, "html.parser")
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
                "id": f"tpt-sd-{len(mcqs) + 1}",
                "topic": "cloud-architecture",
                "question": q_stem,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": m_expl.group(1).strip() if m_expl else f"Correct answer: {opts[corr_idx]}",
                "source": "tpointtech",
            })

    # D. Supplement with domain-matched Distributed/Caching/Network/Microservices MCQs from local scraped bundles
    arch_kw = re.compile(
        r"\b(cac|redis|sharding|partition|replic|load balanc|consisten|availab|cap theorem|"
        r"latency|throughput|cdn|dns|http|load|proxy|rest|api|microservice|message queue|"
        r"kafka|docker|container|kubernetes|cloud|scalab|distribut|fault|design pattern|"
        r"singleton|factory|observer|solid|interface|polymorphism|inheritance|lock|transaction|index)\b",
        re.I,
    )
    for fname in ("db_scraped_data.json", "cs_scraped_data.json", "web_scraped_data.json"):
        fp = SCRAPPER_DIR / fname
        if not fp.exists():
            continue
        data = json.loads(fp.read_text(encoding="utf-8"))
        mobj = data.get("mcqs", {})
        items = mobj if isinstance(mobj, list) else [q for lst in mobj.values() for q in lst]
        for q in items:
            if arch_kw.search(q.get("question", "") + " " + q.get("topic", "")):
                mcqs.append({
                    "id": q.get("id", f"sup-{len(mcqs) + 1}"),
                    "topic": q.get("topic", "distributed-systems"),
                    "question": q["question"],
                    "options": q["options"],
                    "correctAnswer": q["correctAnswer"],
                    "explanation": q.get("explanation", ""),
                    "source": q.get("source", fname),
                })

    # Deduplicate globally
    uniq, seen = [], set()
    for q in mcqs:
        sig = hashlib.md5(q["question"].lower().encode("utf-8")).hexdigest()
        if sig not in seen:
            seen.add(sig)
            uniq.append(q)
    return uniq


def main():
    t0 = time.time()
    print("Scraping GFG System Design, LLD, Microservices & Cloud Tutorials...")
    gfg_arts = scrape_gfg_sd()
    print(f"  GFG articles: {len(gfg_arts)}")

    print("Scraping System Design Primer case studies & diagrams...")
    sdp_arts = scrape_system_design_primer()
    print(f"  SDP articles: {len(sdp_arts)}")

    print("Collecting System Design, Cloud, Distributed & OOP/LLD MCQs...")
    mcqs = scrape_sd_mcqs()
    print(f"  Total unique MCQs: {len(mcqs)}")

    bundle = {"articles": gfg_arts + sdp_arts, "mcqs": mcqs}
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")

    img_cnt = len(list(PUBLIC_IMG_DIR.glob("*"))) if PUBLIC_IMG_DIR.exists() else 0
    print(f"Done in {time.time() - t0:.1f}s -> {OUT_JSON} (articles={len(bundle['articles'])}, mcqs={len(mcqs)}, imgs={img_cnt})")


if __name__ == "__main__":
    main()
