"""
Multi-site Software Engineering & Capstone Projects scraper for all 6 courses under:
  unique/seed-seb/frontend/src/courses/data/catalog/11-projects/
  (beginner-projects, intermediate-projects, full-stack-projects,
   ai-projects, advanced-projects, capstone-projects)

Scrapes real step-by-step project build guides, architecture case studies, and
localized diagrams from:
  1) GeeksforGeeks Python CLI/Scripting, React/Web/APIs, Node/MERN Full-Stack,
     AI/ML/DL Projects, and System Design Case Studies
  2) GitHub donnemartin/system-design-primer scalable architecture case studies
  3) Routes domain-specific verified MCQs from our multi-site cached pools
     (Python/JS, React/REST/Node, SQL/Full-Stack, AI/ML/LLM, Microservices/Scale,
      Cloud/DevOps/K8s)

Outputs:
  - Downloaded diagrams    -> unique/seed-seb/frontend/public/seed-contents/projects-images/
  - Structured JSON bundle -> C:\\Users\\ashok\\Downloads\\Development Works\\PI Scrapper\\projects_scraped_data.json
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
PUBLIC_IMG_DIR = FRONTEND_DIR / "public" / "seed-contents" / "projects-images"
SCRAPPER_DIR = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper")
OUT_JSON = SCRAPPER_DIR / "projects_scraped_data.json"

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

HUBS = [
    ("beginner-projects", "https://www.geeksforgeeks.org/python/python-projects-beginner-to-advanced/", ("python", "cli", "calculator", "todo", "password", "quiz", "scraper", "number-guessing", "file", "countdown", "weather", "rock-paper")),
    ("intermediate-projects", "https://www.geeksforgeeks.org/reactjs/reactjs-projects/", ("react", "weather", "todo", "quiz", "calculator", "url", "blog", "dashboard", "dictionary", "currency", "tracker")),
    ("full-stack-projects", "https://www.geeksforgeeks.org/node-js/nodejs-projects/", ("mern", "node", "express", "ecommerce", "auth", "chat", "polling", "compiler", "crud", "mongodb", "react", "social")),
    ("ai-projects", "https://www.geeksforgeeks.org/machine-learning/machine-learning-projects/", ("machine-learning", "deep-learning", "sentiment", "spam", "recommendation", "detection", "classification", "chatbot", "prediction", "nlp", "rag", "opencv")),
    ("advanced-projects", "https://www.geeksforgeeks.org/system-design/top-10-system-design-interview-questions-and-answers/", ("design", "url-shortener", "rate-limiter", "cache", "netflix", "uber", "whatsapp", "instagram", "notification", "chat", "crawler", "tiny")),
    ("capstone-projects", "https://www.geeksforgeeks.org/system-design/system-design-tutorial/", ("microservice", "scalable", "distributed", "load-balancer", "api-gateway", "kafka", "streaming", "payment", "sharding", "cdn")),
]

EXPLICIT_URLS = [
    ("beginner-projects", "https://www.geeksforgeeks.org/python/todo-list-app-in-python/"),
    ("beginner-projects", "https://www.geeksforgeeks.org/python/create-a-password-generator-in-python/"),
    ("beginner-projects", "https://www.geeksforgeeks.org/python/python-weather-app-using-tkinter/"),
    ("beginner-projects", "https://www.geeksforgeeks.org/python/number-guessing-game-in-python/"),
    ("beginner-projects", "https://www.geeksforgeeks.org/python/web-scraping-from-wikipedia-using-python-a-complete-guide/"),
    ("intermediate-projects", "https://www.geeksforgeeks.org/reactjs/create-a-weather-app-using-react/"),
    ("intermediate-projects", "https://www.geeksforgeeks.org/reactjs/how-to-build-a-todo-list-with-react-hooks/"),
    ("intermediate-projects", "https://www.geeksforgeeks.org/node-js/build-a-rest-api-with-node-js-and-express/"),
    ("intermediate-projects", "https://www.geeksforgeeks.org/node-js/how-to-create-a-url-shortener-using-node-js/"),
    ("intermediate-projects", "https://www.geeksforgeeks.org/reactjs/appointment-management-system-using-react/"),
    ("full-stack-projects", "https://www.geeksforgeeks.org/mern/build-an-online-code-compiler-using-react-js-and-node-js/"),
    ("full-stack-projects", "https://www.geeksforgeeks.org/mern/real-time-polling-app-with-node-and-react/"),
    ("full-stack-projects", "https://www.geeksforgeeks.org/mern/e-commerce-website-using-mern-stack/"),
    ("full-stack-projects", "https://www.geeksforgeeks.org/mern/jwt-authentication-with-node-js/"),
    ("full-stack-projects", "https://www.geeksforgeeks.org/mern/task-manager-app-using-mern-stack/"),
    ("ai-projects", "https://www.geeksforgeeks.org/deep-learning/cat-dog-classification-using-convolutional-neural-network-in-python/"),
    ("ai-projects", "https://www.geeksforgeeks.org/machine-learning/sms-spam-detection-using-python/"),
    ("ai-projects", "https://www.geeksforgeeks.org/machine-learning/movie-recommender-based-on-plot-summary-using-tf-idf-vectorization-and-cosine-similarity/"),
    ("ai-projects", "https://www.geeksforgeeks.org/machine-learning/twitter-sentiment-analysis-using-python/"),
    ("ai-projects", "https://www.geeksforgeeks.org/nlp/building-a-rag-pipeline-with-langchain/"),
    ("advanced-projects", "https://www.geeksforgeeks.org/system-design/system-design-url-shortening-service/"),
    ("advanced-projects", "https://www.geeksforgeeks.org/system-design/design-a-rate-limiter/"),
    ("advanced-projects", "https://www.geeksforgeeks.org/system-design/design-a-distributed-cache/"),
    ("advanced-projects", "https://www.geeksforgeeks.org/system-design/design-whatsapp-system-design/"),
    ("advanced-projects", "https://www.geeksforgeeks.org/system-design/design-a-notification-system/"),
    ("capstone-projects", "https://www.geeksforgeeks.org/system-design/design-netflix-a-system-design-interview-question/"),
    ("capstone-projects", "https://www.geeksforgeeks.org/system-design/design-uber-system-design-interview-question/"),
    ("capstone-projects", "https://www.geeksforgeeks.org/system-design/api-gateway-in-microservices/"),
    ("capstone-projects", "https://www.geeksforgeeks.org/devops/deploying-application-using-kubernetes-full-project-tutorial/"),
    ("capstone-projects", "https://www.geeksforgeeks.org/system-design/system-design-of-payment-gateway/"),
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


def download_project_image(img_url: str, base_url: str, prefix: str = "proj") -> str:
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
    return f"/seed-contents/projects-images/{local_name}"


def clean_container_imgs(container, base_url: str, prefix: str) -> list:
    imgs = []
    for im in list(container.find_all("img")):
        if not getattr(im, "attrs", None):
            continue
        src = im.get("data-src") or im.get("src") or ""
        local = download_project_image(src, base_url, prefix=prefix)
        if local:
            im["src"] = local
            imgs.append(local)
        else:
            im.decompose()
    return imgs


def scrape_gfg_projects() -> list:
    per_course = {c: [] for c, _, _ in HUBS}
    seen_url = set()

    for course, u in EXPLICIT_URLS:
        if u not in seen_url:
            seen_url.add(u)
            per_course[course].append(u)

    for course, hub_url, kws in HUBS:
        h = fetch(hub_url)
        if not h:
            continue
        links = sorted(set(re.findall(r'https://www\.geeksforgeeks\.org/[a-z-]+/[a-z0-9-]+/?', h)))
        for ln in links:
            low = ln.lower()
            if any(b in low for b in ("/category/", "/courses/", "quiz", "-gq", "interview-questions")):
                continue
            if ln in seen_url:
                continue
            slug = low.rstrip("/").split("/")[-1]
            if any(k in slug for k in kws):
                seen_url.add(ln)
                per_course[course].append(ln)

    items = []
    for c, urls in per_course.items():
        for u in urls[:18]:
            items.append((u, c))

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
                "images": imgs[:3],
            }
        except Exception:
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=14) as pool:
        return [r for r in pool.map(parse_one, items) if r]


def scrape_sdp_case_studies() -> list:
    raw_base = "https://raw.githubusercontent.com/donnemartin/system-design-primer/master/"
    targets = [
        ("advanced-projects", "solutions/system_design/pastebin/README.md"),
        ("advanced-projects", "solutions/system_design/twitter/README.md"),
        ("capstone-projects", "solutions/system_design/scaling_aws/README.md"),
        ("capstone-projects", "solutions/system_design/sales_rank/README.md"),
    ]
    out = []
    for course, rel in targets:
        md = fetch(raw_base + rel)
        if not md or len(md) < 400:
            continue
        dir_url = raw_base + rel.rsplit("/", 1)[0] + "/"
        imgs = []

        def repl_img(m):
            alt, path = m.group(1), m.group(2)
            local = download_project_image(path, dir_url, prefix="sdp-prj")
            if local:
                imgs.append(local)
                return f"![{alt}]({local})"
            return ""

        md_clean = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", repl_img, md)
        md_clean = re.sub(r'<img[^>]+src="([^"]+)"[^>]*>', "", md_clean)
        title = rel.split("/")[-2].replace("_", " ").title()
        out.append({
            "source": "system-design-primer",
            "course": course,
            "url": raw_base + rel,
            "slug": title.lower().replace(" ", "-"),
            "title": f"Architecture Case Study: {title}",
            "markdown": md_clean,
            "codeBlocks": re.findall(r"```[a-z]*\n([\s\S]*?)```", md_clean)[:4],
            "images": list(dict.fromkeys(imgs))[:3],
        })
    return out


def collect_domain_mcqs() -> list:
    mcqs = []
    # Load verified domain MCQs per project tier from existing scraped bundles
    sources = [
        ("prog_scraped_data.json", {"python": "beginner-projects", "javascript": "beginner-projects"}),
        ("web_scraped_data.json", {"javascript-web": "intermediate-projects", "nodejs": "intermediate-projects", "expressjs": "full-stack-projects", "react": "full-stack-projects", "django": "full-stack-projects"}),
        ("ai_scraped_data.json", {"ai-fundamentals": "ai-projects", "machine-learning": "ai-projects", "deep-learning": "ai-projects", "llm-engineering": "ai-projects", "nlp": "ai-projects"}),
        ("sd_scraped_data.json", {"microservices": "advanced-projects", "distributed-systems": "advanced-projects", "high-level-design": "advanced-projects", "scalability": "capstone-projects", "cloud-architecture": "capstone-projects"}),
        ("devops_scraped_data.json", {"docker": "capstone-projects", "kubernetes": "capstone-projects", "ci-cd": "capstone-projects"}),
    ]
    for fn, topic_map in sources:
        p = SCRAPPER_DIR / fn
        if not p.exists():
            continue
        data = json.loads(p.read_text(encoding="utf-8"))
        raw = data.get("mcqs", [])
        items = [q for v in raw.values() if isinstance(v, list) for q in v] if isinstance(raw, dict) else raw
        for q in items:
            if not isinstance(q, dict) or not q.get("question") or not q.get("options"):
                continue
            orig_t = str(q.get("topic") or q.get("language") or "").lower()
            mapped = topic_map.get(orig_t)
            if not mapped:
                continue
            qc = dict(q)
            qc["topic"] = mapped
            mcqs.append(qc)

    deduped, seen = [], set()
    for q in mcqs:
        sig = hashlib.md5(re.sub(r"\s+", " ", q["question"].lower()).strip().encode("utf-8")).hexdigest()
        if sig not in seen:
            seen.add(sig)
            deduped.append(q)
    return deduped


def main():
    t0 = time.time()
    print("[1/3] Scraping GeeksforGeeks & System Design Primer project guides + diagrams...")
    raw_arts = scrape_gfg_projects() + scrape_sdp_case_studies()
    all_arts, seen_art = [], set()
    for a in raw_arts:
        sig = hashlib.md5(re.sub(r"[^a-z0-9]+", "", (a.get("title") or "").lower()).encode("utf-8")).hexdigest()
        if sig not in seen_art:
            seen_art.add(sig)
            all_arts.append(a)
    print(f"      -> {len(all_arts)} deduplicated project tutorials")

    print("[2/3] Collecting tier-matched domain MCQs across all 6 project tracks...")
    mcqs = collect_domain_mcqs()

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
