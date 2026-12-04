"""
Enrich all 6 Databases courses under:
  unique/seed-seb/frontend/src/courses/data/catalog/04-databases/
  (database-design, mongodb, mysql, postgresql, redis, sql)

Preserves courseId, moduleId, topicId, and practiceProblems IDs while upgrading
lesson depth, ER/index/architecture diagrams, codeExamples[], checkpoints, and
complete 15-MCQ + coding MSAs (90% pass cutoff).
"""

import hashlib
import json
import re
from pathlib import Path
from bs4 import BeautifulSoup

from htmlToMarkdown import html_to_markdown

SCRIPT_PATH = Path(__file__).resolve()
CATALOG_DB_DIR = SCRIPT_PATH.parent.parent / "data" / "catalog" / "04-databases"
SCRAPED_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\db_scraped_data.json")

FAKE_CHECKPOINT_MARKERS = (
    "deliberately ignores",
    "relies on undefined behavior",
    "unconstrained global mutable",
    "bypasses syntax validation",
    "avoids executing any",
    "directly practices the ",
    "which statement best describes",
    "what is the key consideration regarding",
    "ensures correct data encapsulation",
    "which principle is most important",
)

IMG_CODECHEF_RE = re.compile(r"!\[[^\]]*\]\(https?://(?:[a-z0-9-]+\.)*codechef\.com[^)]*\)", re.I)
CODECHEF_URL_RE = re.compile(r"\[([^\]]*)\]\(https?://(?:[a-z0-9-]+\.)*codechef\.com[^)]*\)", re.I)
RAW_CODECHEF_RE = re.compile(r"https?://(?:[a-z0-9-]+\.)*codechef\.com[^\s)]*", re.I)

LANG_LABELS = {
    "sql": "SQL",
    "javascript": "MongoDB Shell (JS)",
    "bash": "Redis CLI",
}

DEFAULT_COURSE_LANG = {
    "database-design": "sql",
    "mongodb": "javascript",
    "mysql": "sql",
    "postgresql": "sql",
    "redis": "bash",
    "sql": "sql",
}

MCQ_AFFINITY = {
    "sql": ["sql", "mysql", "database-design"],
    "mysql": ["mysql", "sql", "database-design"],
    "postgresql": ["sql", "mysql", "database-design"],
    "mongodb": ["mongodb", "redis", "database-design"],
    "redis": ["redis", "mongodb", "database-design"],
    "database-design": ["database-design", "sql", "mysql"],
}

# Guide 5-module scaffold tracks onto curated domain themes per module index
MOD_DOMAIN_HINTS = {
    "database-design": [
        "database architecture dbms schema er diagram entity relationship",
        "relational model functional dependency normalization 1nf 2nf 3nf bcnf",
        "primary key foreign key joins relational algebra constraints",
        "indexing b tree b+ tree transactions acid locking concurrency control",
        "partitioning sharding replication database design capstone architecture",
    ],
    "mongodb": [
        "mongodb introduction nosql bson document collection setup",
        "mongodb crud insert find query filter projection sort limit",
        "mongodb aggregation pipeline match group lookup schema modeling",
        "mongodb index performance replication sharding transactions",
        "mongodb data modeling production deployment atlas security",
    ],
    "mysql": [
        "mysql introduction install database create table data types",
        "mysql select where order by insert update delete crud",
        "mysql joins inner left group by having count sum subquery",
        "mysql indexes views triggers stored procedures transactions",
        "mysql optimization explain backup security production",
    ],
    "postgresql": [
        "postgresql introduction setup architecture schemas data types",
        "postgresql create table constraints insert select where",
        "postgresql joins jsonb array cte aggregation subquery",
        "postgresql indexes gin btree window functions acid transactions",
        "postgresql explain analyze partitioning vacuum replication tuning",
    ],
    "redis": [
        "redis introduction in memory cache architecture setup",
        "redis strings hashes lists sets sorted sets commands",
        "redis ttl expiry pub sub streams transactions pipelining",
        "redis persistence rdb aof eviction cache invalidation",
        "redis clustering replication rate limiter leaderboard session store",
    ],
}

DB_SYNONYMS = {
    "select": ["select", "query", "distinct", "where", "order by", "limit"],
    "filtering": ["where", "order by", "distinct", "and", "or", "not"],
    "operators": ["like", "in", "between", "null", "is null", "wildcard"],
    "aggregate": ["count", "sum", "avg", "min", "max", "group by", "having"],
    "joins": ["join", "inner join", "left join", "right join", "outer join", "self join"],
    "subqueries": ["subquery", "nested", "exists", "any", "all", "correlated"],
    "cte": ["cte", "with", "common table expression", "recursive"],
    "window": ["window function", "row_number", "rank", "dense_rank", "over", "partition by", "lag", "lead"],
    "transactions": ["transaction", "acid", "commit", "rollback", "savepoint", "isolation", "lock"],
    "indexes": ["index", "explain", "query plan", "b-tree", "performance"],
    "views": ["view", "trigger", "stored procedure"],
    "altering": ["alter table", "create table", "drop", "constraint", "primary key", "foreign key"],
}


def detect_db_lang(code: str, fallback: str = "sql") -> str:
    c = code.strip()
    if re.search(r"\b(db\.\w+\.|aggregate\(|insertOne|find\()", c):
        return "javascript"
    if re.search(r"^(SET|GET|HSET|HGET|LPUSH|RPUSH|ZADD|SADD|EXPIRE|TTL|PUBLISH|MULTI|EXEC)\b", c, re.I | re.M):
        return "bash"
    if re.search(r"\b(SELECT|INSERT|UPDATE|DELETE|CREATE TABLE|ALTER TABLE|WITH|JOIN|GROUP BY)\b", c, re.I):
        return "sql"
    return fallback


def expand_keywords(text: str) -> set:
    words = set(re.findall(r"[a-z0-9+#_-]+", text.lower()))
    expanded = set(words)
    for w in words:
        for syn in DB_SYNONYMS.get(w, []):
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
    if len(code) < 15:
        return True
    if "Write your" in code or "Implement your" in code or "placeholder" in code.lower():
        return True
    return False


def is_stub_practice_problem(pp: dict) -> bool:
    pid = str(pp.get("problemId") or "")
    task = str(pp.get("task") or pp.get("description") or "")
    if "Implement the verified routine for" in task:
        return True
    if re.match(r"^p-(database-design|mongodb|mysql|postgresql|redis)-", pid):
        return True
    return False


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
        "tags": [mcq.get("topic") or "Databases"],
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


def rank_articles_for_topic(query_text: str, articles: list, limit: int = 2, mod_idx: int = 0) -> list:
    kws = expand_keywords(query_text)
    generic = {"foundations", "environment", "setup", "core", "syntax", "data", "handling", "intermediate", "engineering", "patterns", "advanced", "architecture", "performance", "capstone", "project", "production", "deployment", "lesson", "sql"}
    specific = kws - generic
    search_kws = specific if specific else kws

    scored = []
    for art in articles:
        target = f"{art.get('title', '')} {art.get('slug', '')}"
        if "code challenge" in target.lower():
            continue
        sc = score_match(search_kws, target) * 3
        if art.get("source") == "geeksforgeeks":
            sc += 2
        if art.get("images"):
            sc += 1
        if sc >= 3:
            scored.append((sc, art))

    scored.sort(key=lambda x: x[0], reverse=True)
    chosen, seen_src = [], set()
    for _, art in scored:
        if len(chosen) >= limit:
            break
        if art.get("source") not in seen_src and art.get("url") not in {c.get("url") for c in chosen}:
            chosen.append(art)
            seen_src.add(art.get("source"))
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


def split_markdown_pages(md: str, topic_slug: str, title: str) -> list:
    sections = re.split(r"(?=\n## )", "\n" + md.strip())
    chunks = [s.strip() for s in sections if s.strip()]
    if not chunks:
        chunks = [f"## {title}\n\n{md.strip()}"]
    pages_txt, buf, blen = [], [], 0
    for ch in chunks:
        if buf and blen >= 900 and blen + len(ch) > 2900:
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
    for idx, content in enumerate(pages_txt[:4]):
        h_match = re.search(r"^#{1,3}\s+(.+)$", content, flags=re.MULTILINE)
        p_title = re.sub(r"[*_`]", "", h_match.group(1).strip())[:90] if h_match else f"{title} — Part {idx + 1}"
        out.append({"pageId": f"{topic_slug}-p{idx + 1}", "title": p_title, "content": content})
    return out


def extract_clean_code_blocks(art: dict) -> list:
    if "_cleanCodeBlocks" in art:
        return art["_cleanCodeBlocks"]
    raw_html = art.get("html") or ""
    blocks = []
    if raw_html:
        soup = BeautifulSoup(raw_html, "html.parser")
        for pre in soup.find_all("pre"):
            for br in pre.find_all("br"):
                br.replace_with("\n")
            code = pre.get_text("", strip=False).strip("\n\r")
            if code and len(code.strip()) >= 15 and not re.match(r"^(Output|Result)\b", code.strip(), re.I):
                if any(tok in code.upper() for tok in ("SELECT", "CREATE", "INSERT", "UPDATE", "JOIN", "DB.", "SET ", "GET ", "HSET", "ZADD", "MATCH", "EXPLAIN", ";", "{")):
                    blocks.append(code)
    if not blocks:
        for cb in art.get("codeBlocks", []):
            if cb and len(cb.strip()) >= 15 and not re.match(r"^(Output|Result)\b", cb.strip(), re.I):
                blocks.append(cb)
    art["_cleanCodeBlocks"] = blocks
    return blocks


def strip_markdown_summary(md: str, fallback: str) -> str:
    txt = re.sub(r"```[\s\S]*?```", "", md)
    txt = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", txt)
    txt = re.sub(r"^[#>*\-\d.\s]+", "", txt, flags=re.MULTILINE)
    txt = re.sub(r"\s+", " ", txt).strip()
    return (txt[:220] + "...") if len(txt) > 220 else (txt or f"Master core database design and querying in {fallback}.")


def synthesize_db_coding_problem(course: str, mod_title: str, mod_idx: int, theme_hint: str, prob_num: int) -> dict:
    pid = f"db-{course}-m{mod_idx:02d}-c{prob_num}"
    label = course.replace("-", " ").title()
    focus = " ".join(theme_hint.split()[:5])
    if prob_num == 1:
        title = f"{label}: {mod_title[:42]} Query Challenge"
        stmt = f"Write a clean {label} query or command sequence covering **{focus}** ({mod_title}). Handle NULL/missing keys and return ordered, deterministic output."
    elif prob_num == 2:
        title = f"{label}: Filtering, Constraints & Edge Cases"
        stmt = f"Construct a {label} solution for `{focus}` that enforces data integrity, avoids duplicate or invalid records, and handles empty tables/collections cleanly."
    else:
        title = f"{label}: Indexing & Performance Refactoring"
        stmt = f"Optimize a slow lookup or aggregation workflow related to **{mod_title}** using appropriate indexes, keys, or query restructuring in {label}."

    starter = (
        "-- Write your SQL query below\nSELECT *\nFROM records\nWHERE status = 'ACTIVE';\n"
        if DEFAULT_COURSE_LANG.get(course, "sql") == "sql"
        else ("// Write your MongoDB shell query\ndb.records.find({ status: 'ACTIVE' });\n" if course == "mongodb" else "# Write your Redis CLI commands\nSET session:101 active EX 3600\nGET session:101\n")
    )
    return {
        "problemId": pid,
        "questionId": pid,
        "title": title,
        "difficulty": ["Easy", "Medium", "Medium"][prob_num - 1],
        "description": stmt,
        "problemStatement": stmt,
        "constraints": ["Ensure deterministic sorting where ties exist and handle NULL or missing values safely."],
        "inputFormat": "Sample schema/collection definition and seed records provided in the workspace.",
        "outputFormat": "Query result set or updated record state matching expected rows/keys.",
        "starterCode": starter,
        "sampleTestCases": [
            {"input": "seed_rows=5, filter='ACTIVE'", "output": "matched_rows=3", "explanation": "Filters and orders matching records accurately."},
        ],
    }


def main():
    if not SCRAPED_JSON.exists():
        raise FileNotFoundError(f"Missing scraped DB bundle: {SCRAPED_JSON}")
    scraped = json.loads(SCRAPED_JSON.read_text(encoding="utf-8"))
    all_articles = scraped.get("articles", {})
    all_mcqs = scraped.get("mcqs", {})

    # Collect genuine coding problems from sql (for modules within sql that have 0 PPs)
    sql_real_pps = []
    for mf in sorted((CATALOG_DB_DIR / "sql" / "modules").glob("m*.json")):
        m = json.loads(mf.read_text(encoding="utf-8"))
        mtitle = m.get("title", "")
        for t in m.get("topics", []):
            for pp in t.get("practiceProblems", []) or []:
                if not is_stub_practice_problem(pp):
                    item = dict(pp)
                    item["_hint"] = f"{mtitle} {t.get('title', '')} {pp.get('title', '')}"
                    sql_real_pps.append(item)

    used_cp_hashes = set()
    used_msa_hashes = set()

    for cdir in sorted(CATALOG_DB_DIR.iterdir()):
        if not cdir.is_dir():
            continue
        cname = cdir.name
        default_lang = DEFAULT_COURSE_LANG.get(cname, "sql")
        course_arts = list(all_articles.get(cname, []))
        if len(course_arts) < 10:
            course_arts.extend(all_articles.get("sql", [])[:15])

        raw_mcqs = []
        for aff_c in MCQ_AFFINITY.get(cname, [cname]):
            raw_mcqs.extend(all_mcqs.get(aff_c, []))
        for mf in sorted((cdir / "modules").glob("m*.json")):
            m_ex = json.loads(mf.read_text(encoding="utf-8"))
            for tp in m_ex.get("topics", []):
                for pg in tp.get("pages", []):
                    cp = pg.get("checkpoint")
                    if cp and not is_fake_checkpoint(cp):
                        raw_mcqs.append({
                            "question": cp["question"],
                            "options": [o.get("text") if isinstance(o, dict) else str(o) for o in cp.get("options", [])],
                            "correctAnswer": cp.get("correctAnswer", 0),
                            "explanation": cp.get("explanation", ""),
                            "topic": tp.get("title", cname),
                        })

        mcq_pool, seen_q = [], set()
        for q in raw_mcqs:
            sig = hashlib.md5(q["question"].lower().encode("utf-8")).hexdigest()
            if sig not in seen_q:
                seen_q.add(sig)
                mcq_pool.append(q)

        manifest = json.loads((cdir / "course.json").read_text(encoding="utf-8"))
        stats = {"mods": 0, "topics": 0, "enriched": 0, "fake_cps": 0, "ex_filled": 0, "msa_mcqs": 0, "msa_code": 0}
        hints_list = MOD_DOMAIN_HINTS.get(cname, [])

        for mod_idx, mod_ref in enumerate(manifest.get("modules", [])):
            mp = cdir / mod_ref["moduleFile"]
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
                matched_arts = rank_articles_for_topic(query_txt, course_arts, limit=2, mod_idx=mod_idx)

                if existing_total_len < 1500 or not cleaned_pages or cname in MOD_DOMAIN_HINTS:
                    # For generic scaffold tracks (MOD_DOMAIN_HINTS) replace short/generic stub prose cleanly
                    if cname in MOD_DOMAIN_HINTS or existing_total_len < 1500 or not cleaned_pages:
                        sections = []
                        for art in matched_arts:
                            md = html_to_markdown(art["html"], code_lang=default_lang)
                            if md and len(md) > 200:
                                sections.append(f"## {art['title']}\n\n{truncate_markdown_safely(md, 4200)}")
                        combined_md = "\n\n---\n\n".join(sections)
                        if combined_md:
                            new_pages = split_markdown_pages(combined_md, t_slug, t_title)
                            valid_old_cps = [p["checkpoint"] for p in cleaned_pages if p.get("checkpoint") and not is_fake_checkpoint(p["checkpoint"])]
                            for idx_cp, cp in enumerate(valid_old_cps):
                                if idx_cp < len(new_pages):
                                    new_pages[idx_cp]["checkpoint"] = cp
                            if existing_total_len >= 400 and len(new_pages) < 4 and cname not in MOD_DOMAIN_HINTS:
                                new_pages.append({
                                    "pageId": f"{t_slug}-notes",
                                    "title": f"{t_title[:65]} — Practical Walkthrough",
                                    "content": truncate_markdown_safely("\n\n".join(p["content"] for p in cleaned_pages), 2600),
                                })
                            cleaned_pages = new_pages
                            stats["enriched"] += 1
                elif not has_img and matched_arts:
                    for art in matched_arts:
                        if art.get("images"):
                            md = html_to_markdown(art["html"], code_lang=default_lang)
                            img_md = "\n\n".join(f"![{art['title']} Diagram]({src})" for src in art["images"][:2])
                            cleaned_pages.append({
                                "pageId": f"{t_slug}-visual",
                                "title": f"Visual Guide: {art['title'][:70]}",
                                "content": f"## Visual Architecture & Reference: {art['title']}\n\n{img_md}\n\n{truncate_markdown_safely(md, 1800)}",
                            })
                            stats["enriched"] += 1
                            break

                if len(cleaned_pages) > 6:
                    head = cleaned_pages[:5]
                    tail_c = truncate_markdown_safely("\n\n---\n\n".join(p["content"] for p in cleaned_pages[5:]), 4200)
                    tail_cp = next((p["checkpoint"] for p in cleaned_pages[5:] if p.get("checkpoint")), None)
                    head.append({
                        "pageId": f"{t_slug}-summary",
                        "title": f"{t_title[:65]} — Deep Dive & Summary",
                        "content": tail_c,
                        **({"checkpoint": tail_cp} if tail_cp else {}),
                    })
                    cleaned_pages = head

                valid_cps = [p for p in cleaned_pages if p.get("checkpoint") and not is_fake_checkpoint(p["checkpoint"])]
                if not valid_cps and cleaned_pages:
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
                    "readTime": f"{max(8, len(cleaned_pages) * 4)} mins",
                    "summary": summary_text,
                    "content": truncate_markdown_safely("\n\n---\n\n".join(p["content"] for p in cleaned_pages), 5500),
                }

                # Fill / clean codeExamples[]
                existing_ex = [
                    ex for ex in (topic.get("codeExamples") or [])
                    if not is_empty_code_example(ex) and "\n \n" not in (ex.get("code") or "")
                ]
                if not existing_ex:
                    added_ex = []
                    cand_arts = list(matched_arts)
                    if not any(extract_clean_code_blocks(a) for a in cand_arts):
                        with_code = [a for a in course_arts if extract_clean_code_blocks(a)]
                        cand_arts = rank_articles_for_topic(query_txt, with_code, limit=2, mod_idx=mod_idx) or with_code[:2]
                    for art in cand_arts:
                        for cb_i, code in enumerate(extract_clean_code_blocks(art)[:2]):
                            d_lang = detect_db_lang(code, fallback=default_lang)
                            added_ex.append({
                                "exampleId": f"ex-{t_slug}-{len(added_ex) + 1}",
                                "language": d_lang,
                                "label": LANG_LABELS.get(d_lang, "SQL"),
                                "title": f"{art['title'][:55]} (Example {cb_i + 1})",
                                "code": code,
                            })
                            if len(added_ex) >= 2:
                                break
                        if len(added_ex) >= 2:
                            break
                    if added_ex:
                        topic["codeExamples"] = added_ex
                        stats["ex_filled"] += 1
                else:
                    topic["codeExamples"] = existing_ex

            # Module MSA (15 unique MCQs + 3 real query/schema coding challenges, 90% cutoff)
            msa = mod.get("msa") or {}
            mod_id_part = mod.get("moduleId") or f"m{stats['mods']:02d}"
            msa["assessmentId"] = msa.get("assessmentId") or f"msa-{mod_id_part}"
            msa["title"] = msa.get("title") or f"Module Assessment: {mod_title}"
            msa["durationMinutes"] = 45
            msa["passPercent"] = 90

            mcq_sec = msa.get("mcqSection") or {
                "sectionTitle": "Section 1: Database Concepts & Querying MCQs",
                "durationMinutes": 25,
                "questions": [],
            }
            cur_msa_qs = [q for q in (mcq_sec.get("questions") or []) if not is_fake_checkpoint(q)]
            local_hashes = set()
            for q in cur_msa_qs:
                h = hashlib.md5(q.get("question", "").lower().encode("utf-8")).hexdigest()
                used_msa_hashes.add(h)
                local_hashes.add(h)

            if len(cur_msa_qs) < 15:
                need = 15 - len(cur_msa_qs)
                topic_names = " ".join(t.get("title", "") for t in mod.get("topics", [])[:6])
                added = rank_mcqs_for_query(f"{cname} {mod_title} {domain_hint} {topic_names}", mcq_pool, used_msa_hashes, need)
                if len(added) < need:
                    fb_used = set(local_hashes) | {hashlib.md5(a["question"].lower().encode("utf-8")).hexdigest() for a in added}
                    added.extend(rank_mcqs_for_query(f"{cname} {mod_title} {domain_hint} {topic_names}", mcq_pool, fb_used, need - len(added)))
                for idx_add, amcq in enumerate(added, len(cur_msa_qs) + 1):
                    cur_msa_qs.append(format_msa_mcq(amcq, f"msa-{cname}-{stats['mods']:02d}-q{idx_add}"))

            mcq_sec["questions"] = cur_msa_qs
            mcq_sec["totalQuestions"] = len(cur_msa_qs)
            mcq_sec["durationMinutes"] = max(20, len(cur_msa_qs))
            mcq_sec["passCutoffPercent"] = 90
            msa["mcqSection"] = mcq_sec
            stats["msa_mcqs"] += len(cur_msa_qs)

            code_sec = msa.get("codingSection") or {}
            if not code_sec.get("problems"):
                mod_real_pps = [
                    dict(pp) for t in mod.get("topics", [])
                    for pp in (t.get("practiceProblems") or [])
                    if not is_stub_practice_problem(pp)
                ]
                chosen_pps = mod_real_pps[:3]
                if not chosen_pps and cname == "sql" and sql_real_pps:
                    qkws = expand_keywords(f"{mod_title} " + " ".join(t.get("title", "") for t in mod.get("topics", [])[:4]))
                    ranked = sorted(sql_real_pps, key=lambda p: score_match(qkws, p.get("_hint", "")), reverse=True)
                    chosen_pps = [{k: v for k, v in pp.items() if k != "_hint"} for pp in ranked[:3]]
                if not chosen_pps:
                    chosen_pps = [synthesize_db_coding_problem(cname, mod_title, stats["mods"], domain_hint, k) for k in (1, 2, 3)]
                msa["codingSection"] = {
                    "sectionTitle": "Section 2: Hands-On Database Query & Design Challenges",
                    "totalProblems": len(chosen_pps),
                    "durationMinutes": 30,
                    "passCutoffPercent": 100,
                    "problems": chosen_pps,
                }
            stats["msa_code"] += len((msa.get("codingSection") or {}).get("problems") or [])

            mod["msa"] = msa
            mp.write_text(json.dumps(mod, ensure_ascii=False, indent=2), encoding="utf-8")

        print(f"{cname:16s} -> {stats}")


if __name__ == "__main__":
    main()
