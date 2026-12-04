"""
Enrich all 8 Cloud & DevOps courses under:
  unique/seed-seb/frontend/src/courses/data/catalog/08-cloud-devops/

Courses covered:
  aws, azure, ci-cd, docker, gcp, git-github, kubernetes, linux

Preserves courseId, moduleId, topicId, real practiceProblems (GITPROB* & seeded IDs),
and authentic git-github tutorials while upgrading placeholder codeExamples, fake
checkpoints, thin prompt pages, missing diagrams, and populating all 7 scaffold tracks
with multi-site tutorials, local diagrams, CLI/YAML/Dockerfile examples, real checkpoints,
and complete 15-MCQ + 3-challenge MSAs (90% pass cutoff).
"""

import hashlib
import json
import re
from pathlib import Path

from htmlToMarkdown import html_to_markdown

SCRIPT_PATH = Path(__file__).resolve()
CATALOG_DEVOPS_DIR = SCRIPT_PATH.parent.parent / "data" / "catalog" / "08-cloud-devops"
SCRAPED_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\devops_scraped_data.json")

FAKE_CHECKPOINT_MARKERS = (
    "deliberately ignores",
    "relies on undefined behavior",
    "unconstrained global mutable",
    "bypasses syntax validation",
    "avoids executing any",
    "directly practices the ",
    "which statement best captures the purpose of",
    "it bypasses git history",
    "what is the key consideration regarding",
    "ensures correct data encapsulation",
    "which principle is most important",
)

IMG_CODECHEF_RE = re.compile(r"!\[[^\]]*\]\(https?://(?:[a-z0-9-]+\.)*codechef\.com[^)]*\)", re.I)
CODECHEF_URL_RE = re.compile(r"\[([^\]]*)\]\(https?://(?:[a-z0-9-]+\.)*codechef\.com[^)]*\)", re.I)
RAW_CODECHEF_RE = re.compile(r"https?://(?:[a-z0-9-]+\.)*codechef\.com[^\s)]*", re.I)

MOD_DOMAIN_HINTS = {
    "aws": [
        "aws cloud computing overview management console iam account security setup",
        "aws ec2 elastic compute cloud lambda serverless vpc networking subnet",
        "aws s3 elastic block store ebs efs storage cloudfront cdn rds",
        "aws ecs eks containers cloudformation cloudwatch cloudtrail beanstalk",
        "aws architecture high availability auto scaling deployment production monitoring",
    ],
    "azure": [
        "microsoft azure fundamentals portal subscription active directory entra setup",
        "azure virtual machines vnet storage blob functions compute serverless",
        "azure app service aks kubernetes containers cosmos db sql database",
        "azure devops arm templates bicep defense in depth security monitor",
        "azure enterprise architecture governance backup scaling production deployment",
    ],
    "ci-cd": [
        "devops ci cd continuous integration continuous delivery lifecycle sdlc",
        "github actions workflow yaml triggers jobs steps runners automation",
        "jenkins jenkinsfile declarative pipeline stages gitlab ci cd build test",
        "infrastructure as code terraform aws cloudformation ansible configuration",
        "production deployment rollback canary blue green monitoring observability",
    ],
    "docker": [
        "docker architecture container virtual machine engine daemon installation",
        "dockerfile instructions image layers multi stage build docker hub registry",
        "docker volumes bind mounts data storage container persistence state",
        "docker networking bridge host overlay multi container docker compose yaml",
        "docker security image optimization backing up container production orchestration",
    ],
    "gcp": [
        "google cloud platform gcp overview console cloud shell iam setup",
        "gcp compute engine app engine cloud run functions serverless workload",
        "gcp cloud storage bigquery dataflow etl pub sub networking vpc",
        "google kubernetes engine gke cloud build artifact registry containers",
        "gcp cloud architecture security iam logging monitoring production deployment",
    ],
    "kubernetes": [
        "kubernetes k8s container orchestration control plane worker nodes architecture",
        "kubernetes pods replicasets deployments services clusterip nodeport loadbalancer",
        "kubernetes configmap secret volumes persistent volume statefulsets",
        "kubernetes liveness readiness probes taints tolerations network policies",
        "kubernetes helm autoscaling best practices ingress production security",
    ],
    "linux": [
        "linux unix overview kernel filesystem hierarchy terminal cloud devops setup",
        "linux file directory commands permissions chmod chown adduser grep awk sed",
        "bash shell scripting variables loops functions pipes redirection filtering",
        "linux process management systemd cron memory networking ssh troubleshooting",
        "linux server security logs disk archiving compression automation production",
    ],
}

FALLBACK_CODE = {
    "aws": ("bash", "Bash", "AWS CLI S3 & EC2 Inspection", "aws sts get-caller-identity\naws ec2 describe-instances --filters Name=instance-state-name,Values=running\naws s3 mb s3://seed-production-artifacts --region ap-south-1\naws s3 sync ./dist s3://seed-production-artifacts/ --delete"),
    "azure": ("bash", "Bash", "Azure CLI Resource Group & AKS Setup", "az login\naz group create --name seed-rg --location centralindia\naz acr create --resource-group seed-rg --name seedregistry --sku Basic\naz aks create --resource-group seed-rg --name seed-aks --node-count 2 --attach-acr seedregistry"),
    "ci-cd": ("yaml", "YAML", "GitHub Actions CI/CD Pipeline Workflow", "name: CI-CD Build and Deploy\non:\n  push:\n    branches: [main]\njobs:\n  build-test:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - run: npm ci && npm test\n      - run: npm run build"),
    "docker": ("dockerfile", "Dockerfile", "Multi-Stage Production Dockerfile", "FROM node:20-alpine AS builder\nWORKDIR /app\nCOPY package*.json ./\nRUN npm ci\nCOPY . .\nRUN npm run build\n\nFROM nginx:1.27-alpine\nCOPY --from=builder /app/dist /usr/share/nginx/html\nEXPOSE 80"),
    "gcp": ("bash", "Bash", "Google Cloud CLI Compute & GKE Workflow", "gcloud config set project seed-prod-platform\ngcloud config set compute/region asia-south1\ngcloud services enable container.googleapis.com run.googleapis.com\ngcloud run deploy api-service --image gcr.io/seed-prod-platform/api:v1 --allow-unauthenticated"),
    "git-github": ("bash", "Bash", "Feature Branch, Pull Request & Rebase Workflow", "git switch -c feat/auth-refresh\ngit add src/auth/refresh.ts\ngit commit -m \"feat: add token rotation handler\"\ngit fetch origin main && git rebase origin/main\ngit push -u origin feat/auth-refresh"),
    "kubernetes": ("yaml", "YAML", "Kubernetes Deployment & Readiness Probe Manifest", "apiVersion: apps/v1\nkind: Deployment\nmetadata:\n  name: web-api\nspec:\n  replicas: 3\n  selector:\n    matchLabels:\n      app: web-api\n  template:\n    metadata:\n      labels:\n        app: web-api\n    spec:\n      containers:\n        - name: api\n          image: nginx:1.27-alpine\n          ports:\n            - containerPort: 80\n          readinessProbe:\n            httpGet:\n              path: /healthz\n              port: 80"),
    "linux": ("bash", "Bash", "Linux Log Audit & Permission Hardening Script", "#!/usr/bin/env bash\nset -euo pipefail\nfind /var/log/nginx -name '*.log' -mtime -1 -print0 | xargs -0 grep -iE '50[0-9]|error' | tail -n 20\nchmod 0750 /opt/seed/deploy.sh\nsystemctl status nginx --no-pager"),
}


def expand_keywords(text: str) -> set:
    return set(re.findall(r"[a-z0-9+#_-]+", (text or "").lower()))


def score_match(query_kws: set, target_text: str) -> int:
    t_words = set(re.findall(r"[a-z0-9+#_-]+", (target_text or "").lower()))
    return len(query_kws & t_words)


def detect_code_lang(code: str, default_lang: str = "bash") -> tuple:
    low = (code or "").strip()
    if re.search(r"^(?:FROM|RUN|COPY|WORKDIR|CMD|ENTRYPOINT|EXPOSE)\s+", low, re.M):
        return "dockerfile", "Dockerfile"
    if re.search(r"(?:apiVersion:|kind:|jobs:|runs-on:|services:|steps:)", low):
        return "yaml", "YAML"
    if low.startswith("{") and ("Version" in low or "Statement" in low or "Effect" in low):
        return "json", "JSON"
    if re.search(r"(?:git |docker |kubectl |aws |az |gcloud |chmod |chown |grep |systemctl |terraform )", low):
        return "bash", "Bash"
    return default_lang, ("YAML" if default_lang == "yaml" else "Bash")


def truncate_markdown_safely(text: str, max_chars: int) -> str:
    if not text or len(text) <= max_chars:
        return (text or "").strip()
    cut = text.rfind("\n\n", 0, max_chars)
    if cut < int(max_chars * 0.5):
        cut = text.rfind("\n", 0, max_chars)
    if cut < int(max_chars * 0.4):
        cut = max_chars
    out = text[:cut].rstrip()
    out = re.sub(r"!\[[^\]]*(?:\]\([^)]*)?$", "", out).rstrip()
    if out.count("```") % 2 == 1:
        out = out[:out.rfind("```")].rstrip()
    return out


def clean_existing_markdown(text: str) -> str:
    if not text:
        return ""
    txt = IMG_CODECHEF_RE.sub("", text)
    txt = re.sub(
        r"!\[[^\]]*\]\((?!/seed-contents/[^\s)]+\.(?:png|jpe?g|gif|webp|svg)|https?://[^\s)]+\.(?:png|jpe?g|gif|webp|svg))[^)]*\)?",
        "",
        txt,
        flags=re.I,
    )
    txt = re.sub(r"`?\s*\[GFGTABS\][^\n]*", "", txt)
    txt = CODECHEF_URL_RE.sub(lambda m: f"**{m.group(1)}**" if m.group(1).strip() else "", txt)
    txt = RAW_CODECHEF_RE.sub("", txt)
    txt = re.sub(r"\bcodechef8899\b", "seed-practice", txt, flags=re.I)
    txt = re.sub(r"\bCodeChef\b", "Practice Platform", txt, flags=re.I)
    txt = txt.replace("¶", "")
    txt = re.sub(r"(?is)###\s*Concept Assessment:.*$", "", txt).strip()
    txt = re.sub(r"\n{3,}", "\n\n", txt)
    return txt.strip()


def repair_markdown_fences(text: str) -> str:
    if not text:
        return ""
    lines = text.splitlines()
    if sum(1 for ln in lines if ln.strip().startswith("```")) % 2 == 1:
        lines.append("```")
    return "\n".join(lines).strip()


def is_fake_checkpoint(cp: dict) -> bool:
    if not cp or not isinstance(cp, dict):
        return True
    blob = json.dumps(cp).lower()
    if any(m in blob for m in FAKE_CHECKPOINT_MARKERS):
        return True
    opts = cp.get("options")
    return not isinstance(opts, list) or len(opts) < 2 or not str(cp.get("question") or "").strip()


def is_empty_code_example(ex: dict) -> bool:
    code = (ex.get("code") or "").strip()
    if len(code) < 16:
        return True
    bad_markers = (
        "Review the lesson and use the Git command",
        "Write your",
        "Implement your",
        "solvePattern()",
        "placeholder",
    )
    return any(m.lower() in code.lower() for m in bad_markers)


def format_checkpoint_from_mcq(mcq: dict, cp_id: str, topic_title: str) -> dict:
    raw_opts = mcq.get("options") or []
    opts = [{"id": "ABCD"[i], "text": (o.get("text") if isinstance(o, dict) else str(o))} for i, o in enumerate(raw_opts[:4])]
    raw_ans = mcq.get("correctAnswer", 0)
    ans_idx = raw_ans if (isinstance(raw_ans, int) and 0 <= raw_ans < len(opts)) else 0
    return {
        "checkpointId": cp_id,
        "title": f"Concept Check: {topic_title[:65]}",
        "question": mcq["question"],
        "options": opts,
        "correctOption": "ABCD"[ans_idx],
        "correctAnswer": ans_idx,
        "explanation": mcq.get("explanation") or f"Option {'ABCD'[ans_idx]} is correct.",
    }


def format_msa_mcq(mcq: dict, q_id: str) -> dict:
    opts = [o.get("text") if isinstance(o, dict) else str(o) for o in (mcq.get("options") or [])[:4]]
    raw_ans = mcq.get("correctAnswer", 0)
    ans_idx = raw_ans if (isinstance(raw_ans, int) and 0 <= raw_ans < len(opts)) else 0
    return {
        "questionId": q_id,
        "question": mcq["question"],
        "options": opts,
        "correctAnswer": ans_idx,
        "explanation": mcq.get("explanation") or f"Correct answer: {opts[ans_idx]}",
        "tags": [mcq.get("topic") or "Cloud & DevOps"],
    }


def merge_small_pages(pages: list) -> list:
    cleaned = []
    for p in pages:
        c = clean_existing_markdown(p.get("content") or "")
        if not c or len(c) < 60:
            if p.get("checkpoint") and not is_fake_checkpoint(p["checkpoint"]):
                if cleaned and not cleaned[-1].get("checkpoint"):
                    cleaned[-1]["checkpoint"] = p["checkpoint"]
            continue
        item = dict(p)
        item["content"] = c
        if item.get("checkpoint") and is_fake_checkpoint(item["checkpoint"]):
            item.pop("checkpoint", None)
        cleaned.append(item)

    merged = []
    for p in cleaned:
        cur_small = len(p["content"]) < 260
        prev_small = bool(merged and len(merged[-1]["content"]) < 380)
        if merged and (prev_small or cur_small) and (len(merged[-1]["content"]) + len(p["content"]) < 3200):
            merged[-1]["content"] = merged[-1]["content"] + "\n\n" + p["content"]
            if p.get("checkpoint") and not merged[-1].get("checkpoint"):
                merged[-1]["checkpoint"] = p["checkpoint"]
        else:
            merged.append(p)
    if len(merged) >= 2 and len(merged[0]["content"]) < 260:
        merged[1]["content"] = merged[0]["content"] + "\n\n" + merged[1]["content"]
        if merged[0].get("checkpoint") and not merged[1].get("checkpoint"):
            merged[1]["checkpoint"] = merged[0]["checkpoint"]
        merged.pop(0)
    return merged


def rank_articles_for_topic(
    query_text: str,
    articles: list,
    limit: int = 2,
    prefer_course: str = "",
    used_urls: set = None,
) -> list:
    kws = expand_keywords(query_text)
    generic = {
        "foundations", "environment", "setup", "core", "syntax", "data", "handling",
        "intermediate", "engineering", "patterns", "advanced", "architecture",
        "performance", "capstone", "project", "projects", "production", "deployment",
        "introduction", "module", "series", "part", "overview", "basics",
    }
    specific = kws - generic
    search_kws = specific if specific else kws

    scored = []
    for art in articles:
        target = f"{art.get('title', '')} {art.get('slug', '')}"
        sc = score_match(search_kws, target) * 3
        if prefer_course and art.get("course") == prefer_course:
            sc += 5
        if art.get("images"):
            sc += 1
        if used_urls and art.get("url") not in used_urls:
            sc += 4
        if sc >= 4:
            scored.append((sc, art))

    scored.sort(key=lambda x: x[0], reverse=True)
    chosen, seen_titles = [], set()
    for _, art in scored:
        if len(chosen) >= limit:
            break
        t_key = re.sub(r"[^a-z0-9]+", "", (art.get("title") or "").lower())
        if t_key in seen_titles or art.get("url") in {c.get("url") for c in chosen}:
            continue
        seen_titles.add(t_key)
        chosen.append(art)
    if not chosen and articles:
        pool = [a for a in articles if a.get("course") == prefer_course and (not used_urls or a.get("url") not in used_urls)] or [a for a in articles if a.get("course") == prefer_course] or articles
        chosen = pool[:limit]
    if used_urls is not None:
        for c in chosen:
            used_urls.add(c.get("url"))
    return chosen


def split_markdown_pages(md: str, base_slug: str, topic_title: str, max_pages: int = 4) -> list:
    parts = [p.strip() for p in re.split(r"\n(?=#{2,3}\s+)", md.strip()) if p.strip()]
    buckets, cur = [], ""
    for part in parts:
        if len(cur) + len(part) < 1700 or len(cur) < 350:
            cur = (cur + "\n\n" + part).strip() if cur else part
        else:
            buckets.append(cur)
            cur = part
    if cur:
        buckets.append(cur)

    if len(buckets) > max_pages:
        head = buckets[:max_pages - 1]
        tail = "\n\n".join(buckets[max_pages - 1:])
        buckets = head + [truncate_markdown_safely(tail, 3800)]

    pages = []
    for idx, body in enumerate(buckets):
        body = repair_markdown_fences(clean_existing_markdown(body))
        if len(body) < 100:
            if pages:
                pages[-1]["content"] = pages[-1]["content"] + "\n\n" + body
            continue
        m_h = re.match(r"^#{1,3}\s+(.+)", body)
        title = m_h.group(1).strip()[:80] if m_h else (topic_title if idx == 0 else f"{topic_title[:55]} (Part {idx + 1})")
        pages.append({"pageId": f"{base_slug}-p{idx + 1}", "title": title, "content": body})
    if not pages:
        pages.append({"pageId": f"{base_slug}-p1", "title": topic_title[:80], "content": repair_markdown_fences(md)})
    return pages


def rank_mcqs_for_query(query: str, mcqs: list, exclude_hashes: set, count: int, prefer_course: str = "") -> list:
    kws = expand_keywords(query)
    scored = []
    for q in mcqs:
        sig = hashlib.md5(q["question"].lower().encode("utf-8")).hexdigest()
        if sig in exclude_hashes:
            continue
        sc = score_match(kws, f"{q.get('topic', '')} {q['question']}") * 2
        if prefer_course and q.get("topic") == prefer_course:
            sc += 8
        scored.append((sc, sig, q))
    scored.sort(key=lambda x: x[0], reverse=True)
    picked = []
    for _, sig, q in scored:
        if len(picked) >= count:
            break
        exclude_hashes.add(sig)
        picked.append(q)
    return picked


def extract_clean_code_blocks(art: dict) -> list:
    blocks = []
    for cb in (art.get("codeBlocks") or []):
        txt = cb.strip()
        if len(txt) >= 16 and not is_empty_code_example({"code": txt}):
            blocks.append(txt)
    if not blocks:
        for m in re.findall(r"```[a-zA-Z0-9]*\n([\s\S]*?)```", art.get("markdown") or art.get("html") or ""):
            txt = m.strip()
            if len(txt) >= 16:
                blocks.append(txt)
    return blocks


def synthesize_devops_problem(course: str, mod_title: str, mod_idx: int, theme_hint: str, prob_num: int) -> dict:
    pid = f"devops-{course[:5]}-m{mod_idx:02d}-c{prob_num}"
    label = course.upper() if course in ("aws", "gcp") else course.replace("-", " ").title()
    focus = " ".join(theme_hint.split()[:5])
    lang, _, ex_title, starter = FALLBACK_CODE.get(course, FALLBACK_CODE["linux"])
    if prob_num == 1:
        title = f"{label}: {mod_title[:36]} Configuration Challenge"
        stmt = f"Author a clean, idempotent configuration or CLI script for **{focus}** (`{mod_title}`) using least-privilege defaults and zero hardcoded secrets."
        test_in, test_out = "env=staging", "status=verified"
    elif prob_num == 2:
        title = f"{label}: Troubleshooting & Health Validation"
        stmt = f"Diagnose and repair misconfigured endpoints, permissions, or container probes in `{focus}` and output deterministic status verification."
        test_in, test_out = "check=readiness", "healthy=true"
    else:
        title = f"{label}: Production Hardening & Rollout Scenario"
        stmt = f"Implement automated rollback, scaling bounds, or backup verification for **{mod_title}** meeting production reliability SLA targets."
        test_in, test_out = "rollout=canary", "promoted=true"
    return {
        "problemId": pid,
        "questionId": pid,
        "title": title,
        "difficulty": ["Easy", "Medium", "Medium"][prob_num - 1],
        "description": stmt,
        "problemStatement": stmt,
        "constraints": [
            "Must avoid plain-text secrets, root execution where unnecessary, and unpinned mutable tags.",
            "Commands/manifests must be idempotent when re-applied.",
        ],
        "inputFormat": "Structured CLI flags or environment key=value configuration matching sample scenarios.",
        "outputFormat": "Verified resource status or deterministic CLI/YAML validation output.",
        "starterCode": starter,
        "sampleTestCases": [
            {"input": test_in, "output": test_out, "explanation": f"Verified {ex_title} output for {label}."},
        ],
    }


def strip_markdown_summary(md: str, fallback: str) -> str:
    txt = re.sub(r"```[\s\S]*?```", "", md)
    txt = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", txt)
    txt = re.sub(r"^[#>*\-\d.\s]+", "", txt, flags=re.MULTILINE)
    txt = re.sub(r"\s+", " ", txt).strip()
    return (txt[:220] + "...") if len(txt) > 220 else (txt or f"Master core Cloud & DevOps engineering workflows in {fallback}.")


def main():
    if not SCRAPED_JSON.exists():
        raise FileNotFoundError(f"Missing scraped Cloud & DevOps bundle: {SCRAPED_JSON}")
    scraped = json.loads(SCRAPED_JSON.read_text(encoding="utf-8"))
    articles = scraped.get("articles", [])
    raw_mcqs = list(scraped.get("mcqs", []))

    mcq_pool, seen_q = [], set()
    for q in raw_mcqs:
        sig = hashlib.md5(re.sub(r"\s+", " ", q["question"].lower()).strip().encode("utf-8")).hexdigest()
        if sig not in seen_q:
            seen_q.add(sig)
            mcq_pool.append(q)

    used_cp_hashes = set()
    used_msa_hashes = set()

    for cdir in sorted(CATALOG_DEVOPS_DIR.iterdir()):
        if not cdir.is_dir():
            continue
        cname = cdir.name
        is_git = cname == "git-github"
        manifest = json.loads((cdir / "course.json").read_text(encoding="utf-8"))
        hints_list = MOD_DOMAIN_HINTS.get(cname, [])
        used_art_urls = set()
        stats = {"mods": 0, "topics": 0, "enriched": 0, "fake_cps": 0, "ex_filled": 0, "msa_mcqs": 0, "msa_code": 0}
        default_lang = "yaml" if cname in ("kubernetes", "ci-cd") else ("dockerfile" if cname == "docker" else "bash")

        for mod_idx, mod_ref in enumerate(manifest.get("modules", [])):
            rel_mf = mod_ref.get("moduleFile") or mod_ref.get("file") or f"modules/{mod_ref['moduleId']}.json"
            mp = cdir / rel_mf
            mod = json.loads(mp.read_text(encoding="utf-8"))
            stats["mods"] += 1
            mod_title = mod.get("title", "")
            domain_hint = hints_list[mod_idx] if mod_idx < len(hints_list) else mod_title

            for topic in mod.get("topics", []):
                stats["topics"] += 1
                t_title = topic.get("title", "")
                t_slug = re.sub(r"[^a-z0-9]+", "-", (topic.get("topicId") or t_title).lower()).strip("-")

                old_pages = topic.get("pages") or []
                for p in old_pages:
                    if p.get("checkpoint") and is_fake_checkpoint(p["checkpoint"]):
                        stats["fake_cps"] += 1

                cleaned_pages = merge_small_pages(old_pages)
                existing_total_len = sum(len(p["content"]) for p in cleaned_pages)
                has_img = any("![" in p["content"] for p in cleaned_pages)
                query_txt = f"{t_title} {mod_title} {domain_hint}"
                matched_arts = rank_articles_for_topic(query_txt, articles, limit=2, prefer_course=cname, used_urls=used_art_urls)

                if (cname in MOD_DOMAIN_HINTS) or existing_total_len < 1200 or not cleaned_pages:
                    sections = []
                    for art in matched_arts:
                        md = html_to_markdown(art["html"], code_lang=default_lang) if art.get("html") else (art.get("markdown") or "")
                        if md and len(md) > 200:
                            sections.append(f"## {art['title']}\n\n{truncate_markdown_safely(md, 4200)}")
                    combined_md = "\n\n---\n\n".join(sections)
                    if combined_md:
                        new_pages = split_markdown_pages(combined_md, t_slug, t_title)
                        cleaned_pages = new_pages
                        stats["enriched"] += 1
                else:
                    if len(cleaned_pages) == 1 and len(cleaned_pages[0]["content"]) > 3000:
                        cleaned_pages = split_markdown_pages(cleaned_pages[0]["content"], t_slug, t_title, max_pages=4)
                    if not has_img and matched_arts:
                        for art in matched_arts:
                            if art.get("images"):
                                md = html_to_markdown(art["html"], code_lang=default_lang) if art.get("html") else ""
                                img_md = "\n\n".join(f"![{art['title']} Diagram]({src})" for src in art["images"][:2])
                                cleaned_pages.append({
                                    "pageId": f"{t_slug}-visual",
                                    "title": f"Visual Guide: {art['title'][:65]}",
                                    "content": f"## Workflow Reference: {art['title']}\n\n{img_md}\n\n{truncate_markdown_safely(md, 1600)}",
                                })
                                stats["enriched"] += 1
                                break

                if len(cleaned_pages) > 6:
                    head = cleaned_pages[:5]
                    tail_c = truncate_markdown_safely("\n\n---\n\n".join(p["content"] for p in cleaned_pages[5:]), 4200)
                    tail_cp = next((p["checkpoint"] for p in cleaned_pages[5:] if p.get("checkpoint")), None)
                    head.append({
                        "pageId": f"{t_slug}-summary",
                        "title": f"{t_title[:65]} — Summary & Review",
                        "content": tail_c,
                        **({"checkpoint": tail_cp} if tail_cp else {}),
                    })
                    cleaned_pages = head

                # Ensure 2 authentic domain-matched checkpoints per topic (zero fake/synthetic questions)
                valid_cps = [p for p in cleaned_pages if p.get("checkpoint") and not is_fake_checkpoint(p["checkpoint"])]
                needed_cp = max(0, min(2, len(cleaned_pages)) - len(valid_cps))
                if needed_cp > 0 and cleaned_pages:
                    real_qs = rank_mcqs_for_query(f"{cname} {query_txt}", mcq_pool, used_cp_hashes, needed_cp, prefer_course=cname)
                    if len(real_qs) < needed_cp:
                        real_qs.extend(rank_mcqs_for_query(f"{cname} {query_txt}", mcq_pool, set(), needed_cp - len(real_qs), prefer_course=cname))
                    target_pages = [p for p in cleaned_pages if not p.get("checkpoint")]
                    for p_i, r_mcq in enumerate(real_qs):
                        if p_i < len(target_pages):
                            target_pages[p_i]["checkpoint"] = format_checkpoint_from_mcq(r_mcq, f"cp-{t_slug}-{len(valid_cps) + p_i + 1}", t_title)

                for p in cleaned_pages:
                    p["content"] = repair_markdown_fences(clean_existing_markdown(p.get("content") or ""))
                topic["pages"] = cleaned_pages

                summary_text = strip_markdown_summary(cleaned_pages[0]["content"] if cleaned_pages else "", t_title)
                topic["lesson"] = {
                    "readTime": f"{max(8, len(cleaned_pages) * 4)} mins",
                    "summary": summary_text,
                    "content": truncate_markdown_safely("\n\n---\n\n".join(p["content"] for p in cleaned_pages), 5800),
                }

                # Fill / clean codeExamples[]
                existing_ex = [
                    ex for ex in (topic.get("codeExamples") or [])
                    if not is_empty_code_example(ex) and "\n \n" not in (ex.get("code") or "")
                ]
                if not existing_ex:
                    added_ex = []
                    for art in matched_arts:
                        for cb_i, code in enumerate(extract_clean_code_blocks(art)[:2]):
                            lg, lbl = detect_code_lang(code, default_lang)
                            added_ex.append({
                                "exampleId": f"ex-{t_slug}-{len(added_ex) + 1}",
                                "language": lg,
                                "label": lbl,
                                "title": f"{art['title'][:52]} (Example {cb_i + 1})",
                                "code": code,
                            })
                            if len(added_ex) >= 2:
                                break
                        if len(added_ex) >= 2:
                            break
                    if not added_ex:
                        lg, lbl, fb_title, fb_code = FALLBACK_CODE.get(cname, FALLBACK_CODE["linux"])
                        added_ex.append({
                            "exampleId": f"ex-{t_slug}-1",
                            "language": lg,
                            "label": lbl,
                            "title": fb_title,
                            "code": fb_code,
                        })
                    topic["codeExamples"] = added_ex
                    stats["ex_filled"] += 1
                else:
                    topic["codeExamples"] = existing_ex

                # Replace placeholder solvePattern() in topic["examples"] if present
                if topic.get("examples") and any("solvePattern" in (e.get("code") or "") for e in topic["examples"]):
                    topic["examples"] = [
                        {
                            "exampleId": ex["exampleId"],
                            "title": ex["title"],
                            "explanation": f"Applied {cname} engineering pattern for {t_title}.",
                            "code": ex["code"],
                        }
                        for ex in topic["codeExamples"][:2]
                    ]

            # Module MSA (15 unique verified MCQs + up to 3 hands-on Cloud/DevOps/Git challenges, 90% pass cutoff)
            msa = mod.get("msa") or {}
            mod_id_part = mod.get("moduleId") or f"m{stats['mods']:02d}"
            msa["assessmentId"] = msa.get("assessmentId") or f"msa-{mod_id_part}"
            msa["title"] = msa.get("title") or f"Module Assessment: {mod_title}"
            msa["durationMinutes"] = 45
            msa["passPercent"] = 90

            topic_names = " ".join(t.get("title", "") for t in mod.get("topics", [])[:6])
            cur_msa_qs = rank_mcqs_for_query(f"{cname} {mod_title} {domain_hint} {topic_names}", mcq_pool, used_msa_hashes, 15, prefer_course=cname)
            if len(cur_msa_qs) < 15:
                fb_used = {hashlib.md5(q["question"].lower().encode("utf-8")).hexdigest() for q in cur_msa_qs}
                cur_msa_qs.extend(rank_mcqs_for_query(f"{cname} {mod_title} {domain_hint} {topic_names}", mcq_pool, fb_used, 15 - len(cur_msa_qs), prefer_course=cname))

            msa["mcqSection"] = {
                "sectionTitle": "Section 1: Cloud, Containers & DevOps MCQs",
                "totalQuestions": len(cur_msa_qs),
                "durationMinutes": max(20, len(cur_msa_qs)),
                "passCutoffPercent": 90,
                "questions": [format_msa_mcq(q, f"msa-{cname[:5]}-{stats['mods']:02d}-q{i}") for i, q in enumerate(cur_msa_qs, 1)],
            }
            stats["msa_mcqs"] += len(cur_msa_qs)

            mod_real_pps = [
                dict(pp) for t in mod.get("topics", [])
                for pp in (t.get("practiceProblems") or [])
                if is_git and str(pp.get("problemId") or "").startswith("GITPROB")
            ]
            chosen_pps = mod_real_pps[:3]
            while len(chosen_pps) < 3:
                chosen_pps.append(synthesize_devops_problem(cname, mod_title, stats["mods"], domain_hint, len(chosen_pps) + 1))

            msa["codingSection"] = {
                "sectionTitle": "Section 2: Hands-On CLI, IaC & Pipeline Challenges",
                "totalProblems": len(chosen_pps),
                "durationMinutes": 30,
                "passCutoffPercent": 100,
                "problems": chosen_pps,
            }
            stats["msa_code"] += len(chosen_pps)

            mod["msa"] = msa
            mp.write_text(json.dumps(mod, ensure_ascii=False, indent=2), encoding="utf-8")

        print(f"{cname:18s} -> {stats}")


if __name__ == "__main__":
    main()
