"""
Enrich all 7 System Design courses under:
  unique/seed-seb/frontend/src/courses/data/catalog/06-system-design/

Courses covered:
  cloud-architecture, distributed-systems, high-level-design, low-level-design,
  microservices, scalability, system-design-fundamentals

Preserves existing HLD long-form essays (splitting long 1-page lessons cleanly into
multi-page sections + adding local diagrams, checkpoints, code examples & MSAs),
and builds full multi-page tutorials + diagrams + checkpoints + MSAs for the 6
core architecture tracks.
"""

import hashlib
import json
import re
from pathlib import Path
from bs4 import BeautifulSoup

from htmlToMarkdown import html_to_markdown

SCRIPT_PATH = Path(__file__).resolve()
CATALOG_SD_DIR = SCRIPT_PATH.parent.parent / "data" / "catalog" / "06-system-design"
SCRAPED_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\sd_scraped_data.json")

LANG_LABELS = {
    "python": "Python",
    "javascript": "JavaScript",
    "java": "Java",
    "yaml": "YAML / Config",
}

MOD_DOMAIN_HINTS = {
    "system-design-fundamentals": [
        "system design scalability latency throughput back of the envelope",
        "load balancing reverse proxy cdn dns routing",
        "caching strategies write through write back evictions redis",
        "database scaling replication partitioning sharding consistent hashing",
        "message queues async processing rate limiting capstone",
    ],
    "scalability": [
        "vertical horizontal scaling stateless architecture bottlenecks",
        "load balancers layer 4 layer 7 health checks cdn edge caching",
        "database read replicas sharding keys consistent hashing hot keys",
        "distributed caching cache stampede eviction lru lfu",
        "high throughput queues backpressure auto scaling production",
    ],
    "distributed-systems": [
        "distributed systems cap theorem pacelec consistency availability partition",
        "replication leader follower quorum consensus raft paxos",
        "distributed transactions two phase commit saga idempotency",
        "consistent hashing distributed lock vector clocks gossip",
        "fault tolerance circuit breaker replication storage capstone",
    ],
    "microservices": [
        "monolith vs microservices domain driven design bounded context",
        "api gateway service discovery load balancing sync rest grpc",
        "event driven architecture message broker kafka rabbitmq async",
        "circuit breaker retry backoff saga distributed tracing observability",
        "containers docker kubernetes deployment resilience security",
    ],
    "cloud-architecture": [
        "cloud computing iaas paas saas regions availability zones",
        "compute storage object s3 block network vpc subnets routing",
        "managed databases serverless functions auto scaling load balancers",
        "cloud security iam kms zero trust observability monitoring",
        "disaster recovery multi region high availability cost optimization",
    ],
    "low-level-design": [
        "object oriented design solid principles single responsibility dependency inversion",
        "creational design patterns singleton factory builder prototype",
        "structural design patterns adapter decorator proxy facade",
        "behavioral design patterns strategy observer state command",
        "lld case study parking lot elevator lru cache design",
    ],
}

SD_SYNONYMS = {
    "twitter": ["twitter", "timeline", "fanout", "social network", "feed"],
    "url": ["url shortener", "pastebin", "base62", "hashing"],
    "uber": ["uber", "geohash", "quadtree", "location", "maps"],
    "netflix": ["netflix", "youtube", "streaming", "cdn", "video"],
    "whatsapp": ["chat", "messaging", "websocket", "slack", "notification"],
    "amazon": ["ecommerce", "payment", "inventory", "checkout", "order"],
    "dropbox": ["cloud storage", "google drive", "sync", "chunking", "s3"],
    "search": ["search engine", "web crawler", "inverted index", "trie", "autocomplete"],
    "kafka": ["kafka", "message queue", "pub sub", "event streaming"],
    "caching": ["cache", "redis", "memcached", "cdn", "eviction", "lru"],
    "load": ["load balancer", "reverse proxy", "nginx", "consistent hashing"],
    "rate": ["rate limiter", "token bucket", "leaky bucket", "sliding window"],
}


def expand_keywords(text: str) -> set:
    words = set(re.findall(r"[a-z0-9+#_-]+", text.lower()))
    expanded = set(words)
    for w in words:
        for syn in SD_SYNONYMS.get(w, []):
            expanded.update(re.findall(r"[a-z0-9+#_-]+", syn))
    return expanded


def score_match(query_kws: set, target_text: str) -> int:
    t_words = set(re.findall(r"[a-z0-9+#_-]+", target_text.lower()))
    return len(query_kws & t_words)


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
    txt = re.sub(r"!\[[^\]]*\]\((?!/seed-contents/[^\s)]+\.(?:png|jpe?g|gif|webp|svg)|https?://[^\s)]+\.(?:png|jpe?g|gif|webp|svg))[^)]*\)?", "", text, flags=re.I)
    txt = re.sub(r"`?\s*\[GFGTABS\][^\n]*", "", txt)
    txt = re.sub(r"\bCodeChef\b", "Practice Platform", txt, flags=re.I)
    txt = txt.replace("¶", "")
    txt = re.sub(r"\n{3,}", "\n\n", txt)
    return txt.strip()


def repair_markdown_fences(text: str) -> str:
    if not text:
        return ""
    lines = text.splitlines()
    if sum(1 for ln in lines if ln.strip().startswith("```")) % 2 == 1:
        lines.append("```")
    return "\n".join(lines).strip()


def is_stub_practice_problem(pp: dict) -> bool:
    pid = str(pp.get("problemId") or "")
    task = str(pp.get("task") or pp.get("description") or "")
    return "Implement the verified routine for" in task or pid.startswith("p-")


def format_checkpoint_from_mcq(mcq: dict, cp_id: str, topic_title: str) -> dict:
    raw_opts = mcq.get("options") or []
    opts = [{"id": "ABCD"[i], "text": (o.get("text") if isinstance(o, dict) else str(o))} for i, o in enumerate(raw_opts[:4])]
    raw_ans = mcq.get("correctAnswer", 0)
    ans_idx = raw_ans if (isinstance(raw_ans, int) and 0 <= raw_ans < len(opts)) else 0
    return {
        "checkpointId": cp_id,
        "title": f"Architecture Check: {topic_title[:60]}",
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
        "tags": [mcq.get("topic") or "System Design"],
    }


def split_markdown_pages(md: str, topic_slug: str, title: str, max_pages: int = 4) -> list:
    sections = re.split(r"(?=\n## )", "\n" + md.strip())
    chunks = [s.strip() for s in sections if s.strip()]
    if not chunks:
        chunks = [f"## {title}\n\n{md.strip()}"]
    pages_txt, buf, blen = [], [], 0
    for ch in chunks:
        if buf and blen >= 900 and blen + len(ch) > 3200:
            pages_txt.append("\n\n".join(buf))
            buf, blen = [ch], len(ch)
        else:
            buf.append(ch)
            blen += len(ch)
    if buf:
        if pages_txt and blen < 550:
            pages_txt[-1] += "\n\n" + "\n\n".join(buf)
        else:
            pages_txt.append("\n\n".join(buf))

    out = []
    for idx, content in enumerate(pages_txt[:max_pages]):
        h_match = re.search(r"^#{1,3}\s+(.+)$", content, flags=re.MULTILINE)
        p_title = re.sub(r"[*_`]", "", h_match.group(1).strip())[:90] if h_match else f"{title} — Part {idx + 1}"
        out.append({"pageId": f"{topic_slug}-p{idx + 1}", "title": p_title, "content": content})
    return out


def article_to_md(art: dict) -> str:
    if art.get("markdown"):
        return clean_existing_markdown(art["markdown"])
    return html_to_markdown(art.get("html") or "", code_lang="python")


def rank_articles_for_topic(query_text: str, articles: list, limit: int = 2, mod_idx: int = 0, prefer_course: str = "") -> list:
    kws = expand_keywords(query_text)
    generic = {"foundations", "environment", "setup", "core", "syntax", "data", "handling", "intermediate", "engineering", "patterns", "advanced", "architecture", "performance", "capstone", "project", "production", "deployment", "design", "module", "system"}
    specific = kws - generic
    search_kws = specific if specific else kws

    scored = []
    for art in articles:
        target = f"{art.get('title', '')} {art.get('slug', '')}"
        sc = score_match(search_kws, target) * 3
        if prefer_course and art.get("course") == prefer_course:
            sc += 2
        if art.get("images"):
            sc += 2
        if sc >= 3:
            scored.append((sc, art))

    scored.sort(key=lambda x: x[0], reverse=True)
    chosen = []
    for _, art in scored:
        if len(chosen) >= limit:
            break
        if art.get("url") not in {c.get("url") for c in chosen}:
            chosen.append(art)
    if not chosen and articles:
        step = max(1, len(articles) // 6)
        start = (mod_idx * step) % len(articles)
        chosen = articles[start:start + limit] or articles[:limit]
    return chosen


def rank_mcqs_for_query(query_text: str, pool: list, used_hashes: set, count: int) -> list:
    kws = expand_keywords(query_text)
    scored = []
    for q in pool:
        sig = hashlib.md5(q["question"].lower().encode("utf-8")).hexdigest()
        if sig in used_hashes:
            continue
        sc = score_match(kws, f"{q.get('topic', '')} {q['question']}")
        scored.append((sc, sig, q))
    scored.sort(key=lambda x: x[0], reverse=True)
    picked = []
    for _, sig, q in scored:
        if len(picked) >= count:
            break
        used_hashes.add(sig)
        picked.append(q)
    return picked


def synthesize_sd_code_example(topic_title: str, t_slug: str) -> dict:
    """Provide domain-accurate System Design / LLD implementation example."""
    tl = topic_title.lower()
    if any(k in tl for k in ("rate limit", "gateway", "throttle", "api")):
        title, code = "Token Bucket Rate Limiter", (
            "import time\n\nclass TokenBucket:\n    def __init__(self, capacity: int, refill_per_sec: float):\n"
            "        self.capacity = capacity\n        self.tokens = float(capacity)\n"
            "        self.refill_rate = refill_per_sec\n        self.last_ts = time.monotonic()\n\n"
            "    def allow_request(self) -> bool:\n        now = time.monotonic()\n"
            "        self.tokens = min(self.capacity, self.tokens + (now - self.last_ts) * self.refill_rate)\n"
            "        self.last_ts = now\n        if self.tokens >= 1.0:\n            self.tokens -= 1.0\n            return True\n"
            "        return False\n"
        )
    elif any(k in tl for k in ("hash", "shard", "partition", "consistent")):
        title, code = "Consistent Hashing Ring with Virtual Nodes", (
            "import bisect, hashlib\n\nclass HashRing:\n    def __init__(self, replicas: int = 3):\n"
            "        self.replicas = replicas\n        self.ring = {}\n        self.keys = []\n\n"
            "    def _hash(self, key: str) -> int:\n"
            "        return int(hashlib.md5(key.encode()).hexdigest(), 16)\n\n"
            "    def add_node(self, node: str):\n        for i in range(self.replicas):\n"
            "            h = self._hash(f'{node}#{i}')\n            self.ring[h] = node\n            bisect.insort(self.keys, h)\n\n"
            "    def get_node(self, key: str) -> str:\n        h = self._hash(key)\n"
            "        idx = bisect.bisect(self.keys, h) % len(self.keys)\n        return self.ring[self.keys[idx]]\n"
        )
    elif any(k in tl for k in ("url", "pastebin", "tinyurl", "id")):
        title, code = "Base62 Short-URL Encoder", (
            "ALPHABET = '0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'\n\n"
            "def encode_base62(num: int) -> str:\n    if num == 0:\n        return ALPHABET[0]\n"
            "    chars = []\n    while num > 0:\n        num, rem = divmod(num, 62)\n        chars.append(ALPHABET[rem])\n"
            "    return ''.join(reversed(chars))\n"
        )
    elif any(k in tl for k in ("cache", "lru", "cdn", "redis")):
        title, code = "O(1) LRU Cache Core Structure", (
            "from collections import OrderedDict\n\nclass LRUCache:\n    def __init__(self, capacity: int):\n"
            "        self.cap = capacity\n        self.cache = OrderedDict()\n\n"
            "    def get(self, key: int) -> int:\n        if key not in self.cache:\n            return -1\n"
            "        self.cache.move_to_end(key)\n        return self.cache[key]\n\n"
            "    def put(self, key: int, value: int) -> None:\n        self.cache[key] = value\n"
            "        self.cache.move_to_end(key)\n        if len(self.cache) > self.cap:\n            self.cache.popitem(last=False)\n"
        )
    else:
        title, code = "Circuit Breaker Resilience Pattern", (
            "import time\n\nclass CircuitBreaker:\n    def __init__(self, failure_threshold: int = 3, recovery_sec: float = 30.0):\n"
            "        self.threshold = failure_threshold\n        self.recovery_sec = recovery_sec\n"
            "        self.failures = 0\n        self.opened_at = 0.0\n\n"
            "    def can_attempt(self) -> bool:\n        if self.failures < self.threshold:\n            return True\n"
            "        return (time.monotonic() - self.opened_at) >= self.recovery_sec\n\n"
            "    def record_failure(self):\n        self.failures += 1\n"
            "        if self.failures >= self.threshold:\n            self.opened_at = time.monotonic()\n"
        )
    return {
        "exampleId": f"ex-{t_slug}-1",
        "language": "python",
        "label": "Python",
        "title": f"{topic_title[:45]} — {title}",
        "code": code,
    }


def synthesize_sd_coding_problem(course: str, mod_title: str, mod_idx: int, theme_hint: str, prob_num: int) -> dict:
    pid = f"sd-{course[:5]}-m{mod_idx:02d}-c{prob_num}"
    label = course.replace("-", " ").title()
    focus = " ".join(theme_hint.split()[:5])
    if prob_num == 1:
        title = f"{label}: Core Mechanism for {mod_title[:36]}"
        stmt = f"Implement a thread-safe or deterministic building block covering **{focus}** (`{mod_title}`), handling scale constraints and edge cases cleanly."
    elif prob_num == 2:
        title = f"{label}: Capacity & Failure Handling Drill"
        stmt = f"Design and implement state transitions, eviction/sharding logic, or retry-with-backoff handling for `{focus}` under node/partition failures."
    else:
        title = f"{label}: Low-Latency Optimization Challenge"
        stmt = f"Optimize lookup and routing throughput for **{mod_title}** to maintain P99 latency bounds under skewed traffic."
    return {
        "problemId": pid,
        "questionId": pid,
        "title": title,
        "difficulty": ["Easy", "Medium", "Medium"][prob_num - 1],
        "description": stmt,
        "problemStatement": stmt,
        "constraints": ["O(1) or O(log N) per request operation", "Deterministic behavior on boundary inputs."],
        "inputFormat": "Sequence of operations or traffic events.",
        "outputFormat": "Operation return values or aggregated system metrics.",
        "starterCode": "class SystemComponent:\n    def handle(self, event):\n        return event\n",
        "sampleTestCases": [
            {"input": "requests=100, capacity=10", "output": "handled=10, rejected=90", "explanation": "Enforces capacity & latency invariants."},
        ],
    }


def strip_markdown_summary(md: str, fallback: str) -> str:
    txt = re.sub(r"```[\s\S]*?```", "", md)
    txt = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", txt)
    txt = re.sub(r"^[#>*\-\d.\s]+", "", txt, flags=re.MULTILINE)
    txt = re.sub(r"\s+", " ", txt).strip()
    return (txt[:220] + "...") if len(txt) > 220 else (txt or f"Master core distributed architecture principles in {fallback}.")


def main():
    if not SCRAPED_JSON.exists():
        raise FileNotFoundError(f"Missing scraped SD bundle: {SCRAPED_JSON}")
    scraped = json.loads(SCRAPED_JSON.read_text(encoding="utf-8"))
    articles = scraped.get("articles", [])
    mcq_pool = scraped.get("mcqs", [])

    used_cp_hashes = set()
    used_msa_hashes = set()

    for cdir in sorted(CATALOG_SD_DIR.iterdir()):
        if not cdir.is_dir():
            continue
        cname = cdir.name
        is_hld = cname == "high-level-design"
        manifest = json.loads((cdir / "course.json").read_text(encoding="utf-8"))
        hints_list = MOD_DOMAIN_HINTS.get(cname, [])
        stats = {"mods": 0, "topics": 0, "enriched": 0, "ex_filled": 0, "msa_mcqs": 0, "msa_code": 0}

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
                query_txt = f"{t_title} {mod_title} {domain_hint}"
                matched_arts = rank_articles_for_topic(query_txt, articles, limit=2, mod_idx=mod_idx, prefer_course=cname)

                if is_hld and old_pages:
                    # Preserve rich HLD essays, split 1 giant page cleanly + attach local architecture diagrams
                    raw_c = clean_existing_markdown("\n\n---\n\n".join(p.get("content") or "" for p in old_pages))
                    cleaned_pages = split_markdown_pages(raw_c, t_slug, t_title, max_pages=4)
                    if not any("![" in p["content"] for p in cleaned_pages):
                        for art in matched_arts:
                            if art.get("images"):
                                img_md = "\n\n".join(f"![{art['title']} Architecture Diagram]({src})" for src in art["images"][:2])
                                md_extra = article_to_md(art)
                                cleaned_pages.append({
                                    "pageId": f"{t_slug}-diagram",
                                    "title": f"Architecture Diagram: {art['title'][:65]}",
                                    "content": f"## Reference Architecture Diagram: {art['title']}\n\n{img_md}\n\n{truncate_markdown_safely(md_extra, 1800)}",
                                })
                                break
                    stats["enriched"] += 1
                else:
                    sections = []
                    for art in matched_arts:
                        md = article_to_md(art)
                        if md and len(md) > 200:
                            sections.append(f"## {art['title']}\n\n{truncate_markdown_safely(md, 4200)}")
                    combined_md = "\n\n---\n\n".join(sections)
                    cleaned_pages = split_markdown_pages(combined_md, t_slug, t_title, max_pages=4) if combined_md else old_pages
                    if combined_md:
                        stats["enriched"] += 1

                if cleaned_pages:
                    real_qs = rank_mcqs_for_query(f"{cname} {query_txt}", mcq_pool, used_cp_hashes, min(2, len(cleaned_pages)))
                    if len(real_qs) < min(2, len(cleaned_pages)):
                        real_qs = rank_mcqs_for_query(f"{cname} {query_txt}", mcq_pool, set(), min(2, len(cleaned_pages)))
                    for p_i, r_mcq in enumerate(real_qs):
                        cleaned_pages[p_i]["checkpoint"] = format_checkpoint_from_mcq(r_mcq, f"cp-{t_slug}-{p_i + 1}", t_title)

                for p in cleaned_pages:
                    p["content"] = repair_markdown_fences(clean_existing_markdown(p.get("content") or ""))
                topic["pages"] = cleaned_pages

                summary_text = strip_markdown_summary(cleaned_pages[0]["content"] if cleaned_pages else "", t_title)
                topic["lesson"] = {
                    "readTime": f"{max(10, len(cleaned_pages) * 5)} mins",
                    "summary": summary_text,
                    "content": truncate_markdown_safely("\n\n---\n\n".join(p["content"] for p in cleaned_pages), 5500),
                }

                # Populate codeExamples[] with clean architecture/pattern code
                ex_list = [synthesize_sd_code_example(t_title, t_slug)]
                for art in matched_arts:
                    for cb in (art.get("codeBlocks") or [])[:1]:
                        if cb and len(cb.strip()) >= 25 and not re.match(r"^(Output|Result)\b", cb.strip(), re.I):
                            lang = "java" if "public class " in cb else ("javascript" if "const " in cb or "function " in cb else "python")
                            ex_list.append({
                                "exampleId": f"ex-{t_slug}-{len(ex_list) + 1}",
                                "language": lang,
                                "label": LANG_LABELS.get(lang, "Python"),
                                "title": f"{art['title'][:50]} (Reference)",
                                "code": cb.strip(),
                            })
                            break
                    if len(ex_list) >= 2:
                        break
                topic["codeExamples"] = ex_list
                stats["ex_filled"] += 1

            # Module MSA (15 unique MCQs + 3 architecture/coding challenges, 90% pass cutoff)
            msa = mod.get("msa") or {}
            mod_id_part = mod.get("moduleId") or f"m{stats['mods']:02d}"
            msa["assessmentId"] = msa.get("assessmentId") or f"msa-{mod_id_part}"
            msa["title"] = msa.get("title") or f"Module Assessment: {mod_title}"
            msa["durationMinutes"] = 45
            msa["passPercent"] = 90

            topic_names = " ".join(t.get("title", "") for t in mod.get("topics", [])[:6])
            cur_msa_qs = rank_mcqs_for_query(f"{cname} {mod_title} {domain_hint} {topic_names}", mcq_pool, used_msa_hashes, 15)
            if len(cur_msa_qs) < 15:
                fb_used = {hashlib.md5(q["question"].lower().encode("utf-8")).hexdigest() for q in cur_msa_qs}
                cur_msa_qs.extend(rank_mcqs_for_query(f"{cname} {mod_title} {domain_hint} {topic_names}", mcq_pool, fb_used, 15 - len(cur_msa_qs)))

            msa["mcqSection"] = {
                "sectionTitle": "Section 1: Architecture & Trade-Off Analysis MCQs",
                "totalQuestions": len(cur_msa_qs),
                "durationMinutes": max(20, len(cur_msa_qs)),
                "passCutoffPercent": 90,
                "questions": [format_msa_mcq(q, f"msa-{cname[:5]}-{stats['mods']:02d}-q{i}") for i, q in enumerate(cur_msa_qs, 1)],
            }
            stats["msa_mcqs"] += len(cur_msa_qs)

            chosen_pps = [synthesize_sd_coding_problem(cname, mod_title, stats["mods"], domain_hint, k) for k in (1, 2, 3)]
            msa["codingSection"] = {
                "sectionTitle": "Section 2: Architecture Implementation Challenges",
                "totalProblems": len(chosen_pps),
                "durationMinutes": 30,
                "passCutoffPercent": 100,
                "problems": chosen_pps,
            }
            stats["msa_code"] += len(chosen_pps)

            mod["msa"] = msa
            mp.write_text(json.dumps(mod, ensure_ascii=False, indent=2), encoding="utf-8")

        print(f"{cname:28s} -> {stats}")


if __name__ == "__main__":
    main()
