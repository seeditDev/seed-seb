"""
Multi-site Cloud & DevOps scraper for all 8 courses under:
  unique/seed-seb/frontend/src/courses/data/catalog/08-cloud-devops/
  (aws, azure, ci-cd, docker, gcp, git-github, kubernetes, linux)

Scrapes architecture tutorials, localized diagrams, bash/YAML/CLI snippets, and MCQs from:
  1) GeeksforGeeks Cloud, AWS, Azure, GCP, Docker, Kubernetes, DevOps/CI-CD, Linux & Git hubs
  2) W3Schools Git & GitHub tutorial pages
  3) GeeksforGeeks Quiz JSON API (DevOps, Kubernetes, Docker, Git, Linux categories)
  4) GitHub Skill Assessment Markdown Quizzes (AWS, AWS Lambda, Azure, GCP, Git, Linux, Bash)
  5) IncludeHelp Cloud, Docker, AWS, Azure, GCP & Linux MCQs
  6) Domain-filtered Cloud/Container/DevOps MCQs from cached sd_scraped_data.json

Outputs:
  - Downloaded diagrams    -> unique/seed-seb/frontend/public/seed-contents/devops-images/
  - Structured JSON bundle -> C:\\Users\\ashok\\Downloads\\Development Works\\PI Scrapper\\devops_scraped_data.json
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
PUBLIC_IMG_DIR = FRONTEND_DIR / "public" / "seed-contents" / "devops-images"
SCRAPPER_DIR = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper")
SD_SCRAPED_JSON = SCRAPPER_DIR / "sd_scraped_data.json"
OUT_JSON = SCRAPPER_DIR / "devops_scraped_data.json"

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
    "aws": ("aws", "ec2", "s3", "iam", "vpc", "lambda", "cloudformation", "rds", "eks", "ecs", "cloudfront", "ebs", "efs", "beanstalk", "cloudwatch", "cloudtrail", "route53", "dynamodb", "sqs", "sns"),
    "azure": ("azure", "entra", "arm", "bicep", "aks", "blob", "vnet", "cosmos", "app-service", "azure-devops"),
    "gcp": ("gcp", "google-cloud", "gke", "bigquery", "cloud-run", "compute-engine", "app-engine", "dataflow", "pub-sub", "cloud-storage"),
    "docker": ("docker", "dockerfile", "container", "compose", "registry", "image", "volume"),
    "kubernetes": ("kubernetes", "k8s", "pod", "deployment", "helm", "kubectl", "statefulset", "ingress", "configmap", "taint", "probe", "network-policies", "orchestration"),
    "ci-cd": ("ci-cd", "cicd", "jenkins", "github-actions", "gitlab", "pipeline", "terraform", "ansible", "devops", "continuous", "argocd", "gitops", "monitoring"),
    "linux": ("linux", "unix", "bash", "shell", "chmod", "chown", "grep", "awk", "sed", "systemd", "process", "cron", "ssh", "filesystem", "permission", "pipe"),
    "git-github": ("git", "github", "branch", "merge", "rebase", "commit", "cherry-pick", "stash", "pull-request", "fork", "clone"),
}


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


def download_devops_image(img_url: str, base_url: str, prefix: str = "devops") -> str:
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
    return f"/seed-contents/devops-images/{local_name}"


def clean_container_imgs(container, base_url: str, prefix: str) -> list:
    imgs = []
    for im in list(container.find_all("img")):
        if not getattr(im, "attrs", None):
            continue
        src = im.get("data-src") or im.get("src") or ""
        local = download_devops_image(src, base_url, prefix=prefix)
        if local:
            im["src"] = local
            imgs.append(local)
        else:
            im.decompose()
    return imgs


def infer_course(text: str, default_course: str = "ci-cd") -> str:
    low = text.lower()
    best_course, best_hits = default_course, 0
    for c, kws in COURSE_PRIORITY.items():
        hits = sum(1 for k in kws if k in low)
        if hits > best_hits:
            best_hits = hits
            best_course = c
    return best_course


# ---------------------------------------------------------------------------
# 1. GeeksforGeeks Multi-Domain Cloud & DevOps Tutorials + Diagrams
# ---------------------------------------------------------------------------
GFG_DEVOPS_HUBS = [
    ("aws", "https://www.geeksforgeeks.org/cloud-computing/aws-tutorial/", ("/cloud-computing/", "/devops/")),
    ("azure", "https://www.geeksforgeeks.org/cloud-computing/microsoft-azure/", ("/cloud-computing/", "/devops/")),
    ("gcp", "https://www.geeksforgeeks.org/cloud-computing/google-cloud-platform-tutorial/", ("/cloud-computing/", "/devops/")),
    ("docker", "https://www.geeksforgeeks.org/devops/docker-tutorial/", ("/devops/", "/cloud-computing/")),
    ("kubernetes", "https://www.geeksforgeeks.org/devops/kubernetes-tutorial/", ("/devops/", "/cloud-computing/")),
    ("ci-cd", "https://www.geeksforgeeks.org/devops/devops-tutorial/", ("/devops/", "/cloud-computing/")),
    ("linux", "https://www.geeksforgeeks.org/linux-unix/linux-tutorial/", ("/linux-unix/", "/devops/")),
    ("git-github", "https://www.geeksforgeeks.org/git/git-tutorial/", ("/git/", "/devops/")),
]

EXPLICIT_GFG_URLS = [
    ("ci-cd", "https://www.geeksforgeeks.org/devops/deploying-an-application-using-jenkinsfile/"),
    ("ci-cd", "https://www.geeksforgeeks.org/devops/how-to-create-a-basic-ci-workflow-using-github-actions/"),
    ("ci-cd", "https://www.geeksforgeeks.org/devops/how-to-write-ci-cd-pipeline-using-gitlab/"),
    ("ci-cd", "https://www.geeksforgeeks.org/devops/gitlab/"),
    ("ci-cd", "https://www.geeksforgeeks.org/cloud-computing/aws-cloudformation/"),
    ("ci-cd", "https://www.geeksforgeeks.org/devops/git-and-devops-integrating-version-control-with-ci-cd-pipelines/"),
    ("docker", "https://www.geeksforgeeks.org/devops/architecture-of-docker/"),
    ("docker", "https://www.geeksforgeeks.org/devops/docker-compose/"),
    ("docker", "https://www.geeksforgeeks.org/devops/basics-of-docker-networking/"),
    ("docker", "https://www.geeksforgeeks.org/cloud-computing/what-is-dockerfile/"),
    ("docker", "https://www.geeksforgeeks.org/cloud-computing/data-storage-in-docker/"),
    ("docker", "https://www.geeksforgeeks.org/devops/docker-instruction-commands/"),
    ("kubernetes", "https://www.geeksforgeeks.org/cloud-computing/kubernetes-introduction-to-container-orchestration/"),
    ("kubernetes", "https://www.geeksforgeeks.org/devops/fundamental-kubernetes-components-and-their-role-in-container-orchestration/"),
    ("kubernetes", "https://www.geeksforgeeks.org/devops/how-to-use-kubernetes-liveness-and-readiness-probes/"),
    ("kubernetes", "https://www.geeksforgeeks.org/devops/how-to-use-kubernetes-statefulsets/"),
    ("kubernetes", "https://www.geeksforgeeks.org/devops/how-to-use-kubernetes-network-policies/"),
    ("kubernetes", "https://www.geeksforgeeks.org/devops/how-to-use-kubernetes-taints-and-tolerations/"),
    ("kubernetes", "https://www.geeksforgeeks.org/cloud-computing/kubernetes-create-config-map-from-files/"),
    ("kubernetes", "https://www.geeksforgeeks.org/devops/devops-best-practices-for-kubernetes/"),
    ("aws", "https://www.geeksforgeeks.org/cloud-computing/aws-management-console/"),
    ("aws", "https://www.geeksforgeeks.org/cloud-computing/cloudfront-distribution-in-aws-for-s3-bucket/"),
    ("aws", "https://www.geeksforgeeks.org/cloud-computing/difference-between-aws-cloudwatch-and-aws-cloudtrail/"),
    ("aws", "https://www.geeksforgeeks.org/cloud-computing/aws-ebs-elastic-block-store-snapshot/"),
    ("aws", "https://www.geeksforgeeks.org/cloud-computing/introduction-to-aws-elastic-file-systemefs/"),
    ("aws", "https://www.geeksforgeeks.org/cloud-computing/launching-an-application-on-aws-beanstalk/"),
    ("aws", "https://www.geeksforgeeks.org/devops/how-to-use-aws-ecs-to-deploy-and-manage-containerized-applications/"),
    ("linux", "https://www.geeksforgeeks.org/cloud-computing/role-of-linux-in-cloud-computing-and-devops/"),
]


def scrape_gfg_devops() -> list:
    per_course = {c: [] for c, _, _ in GFG_DEVOPS_HUBS}
    seen_url = set()

    for course, u in EXPLICIT_GFG_URLS:
        if u not in seen_url:
            seen_url.add(u)
            per_course[course].append(u)

    for course, hub_url, prefixes in GFG_DEVOPS_HUBS:
        h = fetch(hub_url)
        if not h:
            continue
        if hub_url not in seen_url:
            seen_url.add(hub_url)
            per_course[course].append(hub_url)
        kws = COURSE_PRIORITY[course]
        cands = []
        for pref in prefixes:
            cands.extend(re.findall(rf'https://www\.geeksforgeeks\.org{re.escape(pref)}[a-z0-9-]+/?', h))
        for m in dict.fromkeys(cands):
            low = m.lower()
            if any(bad in low for bad in ("quiz", "-gq", "interview-questions", "cheat-sheet-all", "courses/")):
                continue
            if not any(k in low for k in kws) and course != "linux":
                continue
            if m not in seen_url:
                seen_url.add(m)
                per_course[course].append(m)

    # Cap evenly up to 34 articles per course (~270 articles total) so scraping finishes fast
    items = []
    for course, urls in per_course.items():
        for u in urls[:34]:
            items.append((u, course))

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
                "course": infer_course(f"{title} {url}", course),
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
        return [r for r in pool.map(parse_one, items) if r]


# ---------------------------------------------------------------------------
# 2. W3Schools Git & GitHub Tutorials
# ---------------------------------------------------------------------------
def scrape_w3schools_git() -> list:
    hub = "https://www.w3schools.com/git/"
    h = fetch(hub)
    if not h:
        return []
    links = sorted(set(re.findall(r'href="((?:/git/)?git[a-z0-9_]*\.asp)"', h)))
    urls = []
    for ln in links:
        if any(b in ln for b in ("quiz", "exercise", "exam", "challenges")):
            continue
        full = urllib.parse.urljoin(hub, ln)
        if full not in urls:
            urls.append(full)
    urls = urls[:32]

    def parse_w3(u):
        try:
            p = fetch(u)
            if not p:
                return None
            s = BeautifulSoup(p, "html.parser")
            main = s.find("div", id="main")
            if not main:
                return None
            for junk in main.select("#mainLeaderboard, .nextprev, .w3-btn, form, script, style"):
                junk.decompose()
            h1 = main.find("h1")
            title = clean_text(h1.get_text(" ", strip=True)) if h1 else u.split("/")[-1]
            imgs = clean_container_imgs(main, u, prefix="w3-git")
            codes = []
            for blk in main.select("div.w3-code, pre"):
                c = clean_text(blk.get_text("\n", strip=False))
                if len(c) >= 14:
                    codes.append(c)
            if len(str(main)) < 300:
                return None
            return {
                "source": "w3schools",
                "course": "git-github",
                "url": u,
                "slug": u.rstrip("/").split("/")[-1].replace(".asp", ""),
                "title": title,
                "html": str(main),
                "codeBlocks": codes[:5],
                "images": imgs[:3],
            }
        except Exception:
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        return [r for r in pool.map(parse_w3, urls) if r]


# ---------------------------------------------------------------------------
# 3. Multi-Site MCQs: GFG Quiz API + Ebazhanov + IncludeHelp + sd_scraped
# ---------------------------------------------------------------------------
def scrape_gfg_quizzes() -> list:
    mcqs = []
    quiz_list_endpoints = [
        ("devops", "https://apiwrite.geeksforgeeks.org/quiz/gfg/?category=5416&page=1&page_size=50"),
        ("devops", "https://apiwrite.geeksforgeeks.org/quiz/gfg/?category=5416&page=2&page_size=50"),
        ("kubernetes", "https://apiwrite.geeksforgeeks.org/quiz/gfg/?search=kubernetes&page_size=20"),
        ("docker", "https://apiwrite.geeksforgeeks.org/quiz/gfg/?search=docker&page_size=20"),
        ("git-github", "https://apiwrite.geeksforgeeks.org/quiz/gfg/?category=5243&page=1&page_size=30"),
        ("linux", "https://apiwrite.geeksforgeeks.org/quiz/gfg/?category=4337&page=1&page_size=30"),
    ]
    slug_items = []
    seen_slugs = set()
    for default_tag, url in quiz_list_endpoints:
        raw = fetch(url)
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except Exception:
            continue
        for qz in data.get("results", []):
            slug = qz.get("slug")
            if not slug or slug in seen_slugs:
                continue
            seen_slugs.add(slug)
            slug_items.append((slug, qz.get("title") or slug, default_tag))

    def parse_quiz(item):
        slug, qz_title, default_tag = item
        raw = fetch(f"https://apiwrite.geeksforgeeks.org/quiz/gfg/{slug}/")
        if not raw:
            return []
        try:
            data = json.loads(raw)
        except Exception:
            return []
        out = []
        for q in data.get("results", []):
            q_html = q.get("question") or ""
            q_txt = clean_text(BeautifulSoup(q_html, "html.parser").get_text(" ", strip=True))
            if not q_txt or len(q_txt) < 10:
                continue
            answers = sorted(q.get("answers") or [], key=lambda a: a.get("sort_order", 0))
            opts, corr_idx = [], -1
            for a in answers[:4]:
                ot = clean_text(BeautifulSoup(a.get("answer") or "", "html.parser").get_text(" ", strip=True))
                if not ot:
                    continue
                if a.get("correct") and corr_idx == -1:
                    corr_idx = len(opts)
                opts.append(ot[:350])
            if len(opts) < 2 or corr_idx == -1:
                continue
            while len(opts) < 4:
                opts.append("None of the above")
            expl = clean_text(BeautifulSoup(q.get("explanation") or "", "html.parser").get_text(" ", strip=True))
            tag = infer_course(f"{qz_title} {slug} {q_txt}", default_tag if default_tag != "devops" else "ci-cd")
            out.append({
                "id": f"gfg-{q.get('id', len(out))}",
                "topic": tag,
                "question": q_txt,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": expl or f"Correct answer: {opts[corr_idx]}",
                "source": "geeksforgeeks_quiz",
            })
        return out

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        for res in pool.map(parse_quiz, slug_items[:120]):
            mcqs.extend(res)
    return mcqs


def scrape_ebazhanov_quizzes() -> list:
    mcqs = []
    sources = [
        ("aws", "aws/aws-quiz.md"),
        ("aws", "aws-lambda/aws-lambda-quiz.md"),
        ("azure", "microsoft-azure/microsoft-azure-quiz.md"),
        ("gcp", "google-cloud-platform/google-cloud-platform-quiz.md"),
        ("git-github", "git/git-quiz.md"),
        ("linux", "linux/linux-quiz.md"),
        ("linux", "bash/bash-quiz.md"),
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
                "id": f"eb-dev-{len(mcqs) + 1}",
                "topic": topic_tag,
                "question": q_stem,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": expl or f"Correct answer: {opts[corr_idx]}",
                "source": "skill_assessment",
            })
    return mcqs


def scrape_includehelp_devops() -> list:
    mcqs = []
    ih_urls = [
        ("aws", "https://www.includehelp.com/mcq/aws-mcqs.aspx"),
        ("azure", "https://www.includehelp.com/mcq/microsoft-azure-mcqs.aspx"),
        ("gcp", "https://www.includehelp.com/mcq/google-cloud-platform-mcqs.aspx"),
        ("docker", "https://www.includehelp.com/mcq/docker-mcqs.aspx"),
        ("linux", "https://www.includehelp.com/mcq/linux-mcqs.aspx"),
        ("ci-cd", "https://www.includehelp.com/mcq/cloud-computing-sw-mcqs.aspx"),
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
                "id": f"ih-dev-{len(mcqs) + 1}",
                "topic": topic_tag,
                "question": q_stem,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": expl or f"Correct answer: {opts[corr_idx]}",
                "source": "includehelp",
            })
    return mcqs


def load_cached_cloud_mcqs() -> list:
    if not SD_SCRAPED_JSON.exists():
        return []
    sd = json.loads(SD_SCRAPED_JSON.read_text(encoding="utf-8"))
    out = []
    for m in sd.get("mcqs", []):
        blob = f"{m.get('topic', '')} {m.get('question', '')}".lower()
        if any(k in blob for k in ("aws", "azure", "gcp", "google cloud", "docker", "kubernetes", "container", "ci/cd", "pipeline", "cloud computing", "serverless", "lambda", "s3", "ec2")):
            q_copy = dict(m)
            q_copy["topic"] = infer_course(blob, "aws")
            out.append(q_copy)
    return out


def main():
    t0 = time.time()
    print("[1/4] Scraping GeeksforGeeks Cloud & DevOps tutorials + diagrams...")
    gfg_arts = scrape_gfg_devops()
    print(f"      -> {len(gfg_arts)} GFG articles")

    print("[2/4] Scraping W3Schools Git & GitHub tutorials...")
    w3_arts = scrape_w3schools_git()
    print(f"      -> {len(w3_arts)} W3Schools Git articles")

    all_arts, seen_art = [], set()
    for a in gfg_arts + w3_arts:
        sig = hashlib.md5(re.sub(r"[^a-z0-9]+", "", (a.get("title") or "").lower()).encode("utf-8")).hexdigest()
        if sig not in seen_art:
            seen_art.add(sig)
            all_arts.append(a)

    print("[3/4] Scraping Multi-Site MCQs (GFG Quizzes, Ebazhanov, IncludeHelp, Cached Cloud)...")
    raw_mcqs = []
    raw_mcqs.extend(scrape_gfg_quizzes())
    print(f"      -> after GFG quizzes: {len(raw_mcqs)}")
    raw_mcqs.extend(scrape_ebazhanov_quizzes())
    print(f"      -> after Ebazhanov:   {len(raw_mcqs)}")
    raw_mcqs.extend(scrape_includehelp_devops())
    print(f"      -> after IncludeHelp: {len(raw_mcqs)}")
    raw_mcqs.extend(load_cached_cloud_mcqs())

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
    print(f"[4/4] Saved {len(all_arts)} articles, {len(mcqs)} unique MCQs, {img_cnt} local diagrams in {time.time() - t0:.1f}s")
    print("      Articles by course:", dict(Counter(a["course"] for a in all_arts)))
    print("      MCQs by topic:     ", dict(Counter(q["topic"] for q in mcqs)))


if __name__ == "__main__":
    main()
