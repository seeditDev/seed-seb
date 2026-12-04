"""
Enrich all 7 DSA courses under:
  unique/seed-seb/frontend/src/courses/data/catalog/02-dsa/

Courses covered:
  - dsa-foundation
  - dsa-core
  - dsa-problem-solving
  - competitive-programming
  - advanced-dsa
  - advanced-competitive-programming
  - visual-algorithm-lectures

Preserves courseId, moduleId, topicId, practiceProblems, YouTube video metadata,
and existing valid checkpoints/coding problems while upgrading content depth, diagrams,
codeExamples[], checkpoints, and complete 15-MCQ + coding MSAs (90% pass cutoff).
"""

import hashlib
import json
import re
from pathlib import Path
from bs4 import BeautifulSoup

from htmlToMarkdown import html_to_markdown

SCRIPT_PATH = Path(__file__).resolve()
CATALOG_DSA_DIR = SCRIPT_PATH.parent.parent / "data" / "catalog" / "02-dsa"
SCRAPED_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\dsa_scraped_data.json")

FAKE_CHECKPOINT_MARKERS = (
    "deliberately ignores",
    "relies on undefined behavior",
    "unconstrained global mutable",
    "bypasses syntax validation",
    "avoids executing any",
    "directly practices the ",
    "which statement best describes",
    "which dp idea is central",
    "which principle is most important when working",
    "ignore the input specification",
    "ignore previously computed states",
    "what is the key consideration regarding",
    "ensures correct data encapsulation",
)

IMG_CODECHEF_RE = re.compile(r"!\[[^\]]*\]\(https?://(?:[a-z0-9-]+\.)*codechef\.com[^)]*\)", re.I)
CODECHEF_URL_RE = re.compile(r"\[([^\]]*)\]\(https?://(?:[a-z0-9-]+\.)*codechef\.com[^)]*\)", re.I)
RAW_CODECHEF_RE = re.compile(r"https?://(?:[a-z0-9-]+\.)*codechef\.com[^\s)]*", re.I)

LANG_LABELS = {
    "cpp": "C++",
    "java": "Java",
    "python": "Python",
    "c": "C",
}

DSA_SYNONYMS = {
    "complexity": ["time complexity", "space complexity", "big o", "asymptotic", "analysis", "notation"],
    "time": ["time complexity", "big o", "asymptotic", "running time"],
    "space": ["space complexity", "memory", "auxiliary space"],
    "array": ["array", "two pointers", "sliding window", "subarray", "prefix sum"],
    "arrays": ["array", "two pointers", "sliding window", "subarray", "prefix"],
    "two-pointer": ["two pointers", "two pointer", "pair", "sorted array"],
    "pointer": ["two pointers", "pointer", "sliding window"],
    "matrix": ["matrix", "2d array", "grid", "traversal", "transpose"],
    "grid": ["matrix", "grid", "bfs", "dfs", "islands"],
    "string": ["string", "kmp", "rabin", "anagram", "palindrome", "pattern matching"],
    "strings": ["string", "substring", "pattern", "palindrome"],
    "recursion": ["recursion", "recursive", "backtracking", "call stack", "base case"],
    "backtracking": ["backtracking", "n queens", "permutation", "subset", "recursion"],
    "binary": ["binary search", "lower bound", "upper bound", "rotated", "bit", "bitwise"],
    "search": ["binary search", "linear search", "lower bound", "upper bound", "ternary"],
    "rotated": ["rotated sorted array", "pivot", "binary search", "peak", "mountain"],
    "sorting": ["sort", "quicksort", "mergesort", "merge sort", "quick sort", "heap sort", "counting sort", "insertion sort", "bubble sort"],
    "linked": ["linked list", "singly", "doubly", "circular", "floyd", "cycle"],
    "stack": ["stack", "monotonic stack", "postfix", "infix", "parentheses", "next greater"],
    "queue": ["queue", "circular queue", "deque", "priority queue", "bfs"],
    "hash": ["hashing", "hash table", "hash map", "collision", "chaining", "open addressing"],
    "tree": ["binary tree", "bst", "binary search tree", "traversal", "inorder", "preorder", "lca", "avl"],
    "trees": ["binary tree", "bst", "avl", "segment tree", "trie", "traversal"],
    "heap": ["heap", "priority queue", "min heap", "max heap", "heapify", "heap sort"],
    "graph": ["graph", "bfs", "dfs", "adjacency", "connected components", "cycle", "bipartite"],
    "graphs": ["graph", "bfs", "dfs", "dijkstra", "kruskal", "prim", "topological", "dsu"],
    "topological": ["topological sort", "dag", "kahn", "indegree", "directed acyclic"],
    "dsu": ["disjoint set", "union find", "path compression", "union by rank", "kruskal"],
    "shortest": ["dijkstra", "bellman ford", "floyd warshall", "shortest path", "bfs"],
    "greedy": ["greedy", "activity selection", "interval", "huffman", "fractional knapsack"],
    "dp": ["dynamic programming", "memoization", "tabulation", "knapsack", "lis", "lcs", "subarray", "kadane"],
    "dynamic": ["dynamic programming", "memoization", "tabulation", "knapsack", "subsequence"],
    "bit": ["bitwise", "bit manipulation", "xor", "bitmask", "set bit", "power of two"],
    "trie": ["trie", "prefix tree", "autocomplete", "dictionary"],
    "prime": ["prime", "factorization", "sieve", "eratosthenes", "primality"],
    "gcd": ["gcd", "lcm", "euclidean", "extended euclid"],
    "modular": ["modular arithmetic", "modulo", "binary exponentiation", "fermat", "inverse"],
    "combinatronics": ["combinatorics", "permutation", "combination", "ncr", "binomial", "inclusion exclusion", "pigeonhole"],
    "combinatorics": ["combinatorics", "permutation", "combination", "ncr", "inclusion exclusion"],
    "sieve": ["sieve of eratosthenes", "prime", "segmented sieve"],
    "sliding": ["sliding window", "window", "subarray", "two pointers"],
    "prefix": ["prefix sum", "difference array", "range query"],
    "debug": ["debug", "edge case", "overflow", "complexity", "off by one"],
    "math": ["math", "gcd", "prime", "modulo", "divisor", "number theory"],
    "logic": ["logic", "pattern", "loop", "conditional", "number"],
}


def detect_code_lang(code: str, fallback: str = "cpp") -> str:
    c = code.strip()
    if "public class " in c or "System.out" in c or "ArrayList<" in c:
        return "java"
    if "#include" in c or "std::" in c or "cout" in c or "vector<" in c:
        return "cpp" if ("iostream" in c or "vector" in c or "std::" in c or "cout" in c or "namespace" in c) else "c"
    if re.search(r"(^|\n)\s*def\s+[a-zA-Z_]", c) or "print(" in c or "elif " in c or "len(" in c:
        return "python"
    return fallback


def expand_keywords(text: str) -> set:
    words = set(re.findall(r"[a-z0-9+]+", text.lower()))
    expanded = set(words)
    for w in words:
        for syn in DSA_SYNONYMS.get(w, []):
            expanded.update(re.findall(r"[a-z0-9+]+", syn))
    return expanded


def score_match(query_kws: set, target_text: str) -> int:
    t_words = set(re.findall(r"[a-z0-9+]+", target_text.lower()))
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


def clean_existing_markdown(text: str, img_map: dict) -> str:
    if not text:
        return ""
    txt = text
    for old_u, local_u in img_map.items():
        if old_u in txt:
            txt = txt.replace(old_u, local_u)
    txt = IMG_CODECHEF_RE.sub("", txt)
    txt = re.sub(
        r"!\[[^\]]*\]\((?!/seed-contents/[^\s)]+\.(?:png|jpe?g|gif|webp|svg)|https?://[^\s)]+\.(?:png|jpe?g|gif|webp|svg))[^)]*\)?",
        "",
        txt,
        flags=re.I,
    )
    txt = re.sub(r"`?\s*\[GFGTABS\][^\n]*", "", txt)
    txt = CODECHEF_URL_RE.sub(lambda m: f"**{m.group(1)}**" if m.group(1).strip() else "", txt)
    txt = RAW_CODECHEF_RE.sub("", txt)
    txt = re.sub(r"\bOn CodeChef and other platforms\b", "In competitive and technical coding", txt, flags=re.I)
    txt = re.sub(r"\bclass Codechef\b", "class Main", txt)
    txt = re.sub(r"\bnew Codechef\b", "new Main", txt)
    txt = re.sub(r"\bCodechef\b", "Main", txt, flags=re.I)
    txt = txt.replace("CodeChef", "Practice Platform").replace("¶", "")
    txt = re.sub(r"(?is)###\s*Concept Assessment:.*$", "", txt).strip()
    txt = re.sub(r"\n{3,}", "\n\n", txt)
    return txt.strip()


def repair_markdown_fences(text: str, default_lang: str = "cpp") -> str:
    if not text:
        return ""
    txt = re.sub(r"`?\s*\[GFGTABS\][^\n]*", "", text)
    lines = txt.splitlines()
    fence_indices = [i for i, ln in enumerate(lines) if ln.strip().startswith("```")]
    if len(fence_indices) % 2 == 1:
        first_idx = fence_indices[0]
        last_idx = fence_indices[-1]
        if len(fence_indices) == 1 and lines[first_idx].strip() == "```":
            code_start = None
            for k in range(first_idx - 1, -1, -1):
                s = lines[k].strip()
                if not s and k < first_idx - 1:
                    prev_s = lines[k - 1].strip() if k > 0 else ""
                    if prev_s and not re.match(r"^(#|int |void |public |class |def |for\b|while\b|if\b|else|return|printf|cout|cin|System\.|using |\})", prev_s):
                        code_start = k + 1
                        break
                if re.match(r"^(#include|int |void |public |class |def |import |using namespace)", s):
                    code_start = k
            if code_start is not None and code_start < first_idx:
                lines.insert(code_start, f"```{default_lang}")
                return "\n".join(lines).strip()
        lines.append("```")
    return "\n".join(lines).strip()


def is_fake_checkpoint(cp: dict) -> bool:
    if not cp or not isinstance(cp, dict):
        return True
    blob = json.dumps(cp).lower()
    if any(m in blob for m in FAKE_CHECKPOINT_MARKERS):
        return True
    opts = cp.get("options") or []
    return len(opts) < 2 or not (cp.get("question") or "").strip()


def is_empty_code_example(ex: dict) -> bool:
    code = (ex.get("code") or "").strip()
    if len(code) < 18:
        return True
    if "Write your" in code or "Implement your" in code or "placeholder" in code.lower():
        return True
    if not any(tok in code for tok in (";", "{", "def ", "print(", "class ", "return", "for ", "while ", "#include", "public ", "import ", "vector", "cout", "printf", "=")):
        return True
    return False


def format_checkpoint_from_mcq(mcq: dict, cp_id: str, topic_title: str) -> dict:
    raw_opts = mcq.get("options") or []
    opts = [{"id": "ABCD"[i], "text": (o.get("text") if isinstance(o, dict) else str(o))} for i, o in enumerate(raw_opts[:4])]
    raw_ans = mcq.get("correctAnswer", 0)
    if isinstance(raw_ans, int) and 0 <= raw_ans < len(opts):
        ans_idx = raw_ans
    elif isinstance(raw_ans, str) and raw_ans.upper() in ("A", "B", "C", "D"):
        ans_idx = "ABCD".index(raw_ans.upper())
    else:
        ans_idx = 0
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
    if isinstance(raw_ans, int) and 0 <= raw_ans < len(opts):
        ans_idx = raw_ans
    elif isinstance(raw_ans, str) and raw_ans.upper() in ("A", "B", "C", "D"):
        ans_idx = "ABCD".index(raw_ans.upper())
    else:
        ans_idx = 0
    return {
        "questionId": q_id,
        "question": mcq["question"],
        "options": opts,
        "correctAnswer": ans_idx,
        "explanation": mcq.get("explanation") or f"Correct answer: {opts[ans_idx]}",
        "tags": [mcq.get("topic") or "DSA"],
    }


def merge_small_pages(pages: list, img_map: dict, preserve_first: bool = False) -> list:
    cleaned = []
    for idx, p in enumerate(pages):
        c = clean_existing_markdown(p.get("content") or "", img_map)
        keep_anyway = preserve_first and idx == 0 and bool(c)
        if not keep_anyway and (not c or len(c) < 60):
            if p.get("checkpoint") and not is_fake_checkpoint(p["checkpoint"]):
                if cleaned and not cleaned[-1].get("checkpoint"):
                    cleaned[-1]["checkpoint"] = p["checkpoint"]
            continue
        item = dict(p)
        item["content"] = c
        if item.get("checkpoint") and is_fake_checkpoint(item["checkpoint"]):
            item.pop("checkpoint", None)
        cleaned.append(item)

    if preserve_first and cleaned:
        first = [cleaned[0]]
        rest = cleaned[1:]
    else:
        first = []
        rest = cleaned

    merged = []
    for p in rest:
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
    return first + merged


def rank_articles_for_topic(topic_title: str, module_title: str, articles: list, limit: int = 2) -> list:
    kws = expand_keywords(f"{topic_title} {module_title}")
    generic = {
        "introduction", "basics", "operations", "part", "review", "problems",
        "quiz", "test", "using", "more", "getting", "started", "recap",
        "continued", "conceptual", "practice", "visual", "learn", "through", "explained",
    }
    specific_kws = kws - generic
    search_kws = specific_kws if specific_kws else kws

    scored = []
    for art in articles:
        target = f"{art.get('title', '')} {art.get('slug', '')}"
        if "code challenge" in target.lower():
            continue
        sc = score_match(search_kws, target) * 3
        if art.get("source") in ("programiz", "cp-algorithms"):
            sc += 2
        elif art.get("source") == "geeksforgeeks":
            sc += 1
        if art.get("images"):
            sc += 1
        if sc >= 3:
            scored.append((sc, art))

    scored.sort(key=lambda x: x[0], reverse=True)
    chosen, seen_sources = [], set()
    # First pick across distinct sites for multi-website coverage
    for _, art in scored:
        if len(chosen) >= limit:
            break
        if art.get("source") not in seen_sources and art.get("url") not in {c.get("url") for c in chosen}:
            chosen.append(art)
            seen_sources.add(art.get("source"))
    for _, art in scored:
        if len(chosen) >= limit:
            break
        if art.get("url") not in {c.get("url") for c in chosen}:
            chosen.append(art)
    if not chosen and articles:
        chosen = articles[:1]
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
    code_tokens = (";", "{", "def ", "print(", "class ", "return", "for ", "while ", "#include", "public ", "vector", "cout", "printf", "=")
    if raw_html:
        soup = BeautifulSoup(raw_html, "html.parser")
        for pre in soup.find_all("pre"):
            for br in pre.find_all("br"):
                br.replace_with("\n")
            code = pre.get_text("", strip=False).strip("\n\r")
            if code and len(code.strip()) >= 18 and not re.match(r"^(Output|Result|Input)\b", code.strip(), re.I):
                if any(tok in code for tok in code_tokens) and "codechef" not in code.lower():
                    blocks.append(code)
    if not blocks:
        for cb in art.get("codeBlocks", []):
            if cb and len(cb.strip()) >= 18 and not re.match(r"^(Output|Result|Input)\b", cb.strip(), re.I):
                if any(tok in cb for tok in code_tokens) and "codechef" not in cb.lower():
                    blocks.append(cb)
    art["_cleanCodeBlocks"] = blocks
    return blocks


def strip_markdown_summary(md: str, fallback: str) -> str:
    txt = re.sub(r"```[\s\S]*?```", "", md)
    txt = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", txt)
    txt = re.sub(r"^[#>*\-\d.\s]+", "", txt, flags=re.MULTILINE)
    txt = re.sub(r"\s+", " ", txt).strip()
    return (txt[:220] + "...") if len(txt) > 220 else (txt or f"Master core patterns and analysis in {fallback}.")


def collect_global_dsa_problems() -> list:
    """Gather all verified practiceProblems across 02-dsa so problem-less courses get real MSA coding tasks."""
    pool, seen = [], set()
    for mf in sorted(CATALOG_DSA_DIR.glob("*/modules/m*.json")):
        m = json.loads(mf.read_text(encoding="utf-8"))
        mtitle = m.get("title", "")
        for t in m.get("topics", []):
            for pp in t.get("practiceProblems", []) or []:
                pid = pp.get("problemId") or pp.get("questionId") or pp.get("title")
                if not pid or pid in seen:
                    continue
                seen.add(pid)
                item = dict(pp)
                item["_match_hint"] = f"{mtitle} {t.get('title', '')} {pp.get('title', '')}"
                pool.append(item)
    return pool


def main():
    if not SCRAPED_JSON.exists():
        raise FileNotFoundError(f"Missing scraped DSA bundle: {SCRAPED_JSON}")
    scraped = json.loads(SCRAPED_JSON.read_text(encoding="utf-8"))
    articles = scraped.get("articles", [])
    img_map = scraped.get("localizedImageMap", {})

    # Seed MCQ pool with scraped MCQs + valid existing checkpoints across 02-dsa
    raw_mcqs = list(scraped.get("mcqs", []))
    for mf in sorted(CATALOG_DSA_DIR.glob("*/modules/m*.json")):
        m = json.loads(mf.read_text(encoding="utf-8"))
        for tp in m.get("topics", []):
            for pg in tp.get("pages", []):
                cp = pg.get("checkpoint")
                if cp and not is_fake_checkpoint(cp):
                    raw_mcqs.append({
                        "question": cp["question"],
                        "options": [o.get("text") if isinstance(o, dict) else str(o) for o in cp.get("options", [])],
                        "correctAnswer": cp.get("correctAnswer", 0),
                        "explanation": cp.get("explanation", ""),
                        "topic": tp.get("title", m.get("title", "DSA")),
                    })

    mcq_pool, seen_q = [], set()
    for m in raw_mcqs:
        sig = hashlib.md5(m["question"].lower().encode("utf-8")).hexdigest()
        if sig not in seen_q:
            seen_q.add(sig)
            mcq_pool.append(m)

    global_pps = collect_global_dsa_problems()
    used_cp_hashes = set()
    used_msa_hashes = set()

    for cdir in sorted(CATALOG_DSA_DIR.iterdir()):
        if not cdir.is_dir():
            continue
        cname = cdir.name
        is_val = cname == "visual-algorithm-lectures"
        manifest = json.loads((cdir / "course.json").read_text(encoding="utf-8"))
        stats = {"mods": 0, "topics": 0, "enriched": 0, "fake_cps": 0, "ex_filled": 0, "msa_mcqs": 0, "msa_code": 0}

        for mod_ref in manifest.get("modules", []):
            mp = cdir / mod_ref["moduleFile"]
            mod = json.loads(mp.read_text(encoding="utf-8"))
            stats["mods"] += 1
            mod_title = mod.get("title", "")

            for topic in mod.get("topics", []):
                stats["topics"] += 1
                t_title = topic.get("title", "")
                t_slug = re.sub(r"[^a-z0-9]+", "-", (topic.get("topicId") or t_title).lower()).strip("-")

                old_pages = topic.get("pages") or []
                for p in old_pages:
                    if p.get("checkpoint") and is_fake_checkpoint(p["checkpoint"]):
                        stats["fake_cps"] += 1

                cleaned_pages = merge_small_pages(old_pages, img_map, preserve_first=is_val)
                existing_total_len = sum(len(p["content"]) for p in cleaned_pages)
                has_img = any("![" in p["content"] for p in cleaned_pages)
                matched_arts = rank_articles_for_topic(t_title, mod_title, articles, limit=2)

                if is_val:
                    # Preserve YouTube video page 0, append deep multi-site notes + diagram page
                    extra_sections = []
                    for art in matched_arts:
                        md = html_to_markdown(art["html"], code_lang="cpp")
                        if md and len(md) > 200:
                            extra_sections.append(f"## {art['title']} ({art['source'].title()})\n\n{truncate_markdown_safely(md, 2400)}")
                    if extra_sections:
                        cleaned_pages.append({
                            "pageId": f"{t_slug}-deepdive",
                            "title": f"{t_title[:65]} — Pattern & Analysis",
                            "content": "\n\n---\n\n".join(extra_sections[:2]),
                        })
                        stats["enriched"] += 1
                elif existing_total_len < 1500 or not cleaned_pages:
                    sections = []
                    for art in matched_arts:
                        md = html_to_markdown(art["html"], code_lang="cpp")
                        if md and len(md) > 200:
                            sections.append(f"## {art['title']}\n\n{truncate_markdown_safely(md, 4200)}")
                    combined_md = "\n\n---\n\n".join(sections)
                    if combined_md:
                        new_pages = split_markdown_pages(combined_md, t_slug, t_title)
                        valid_old_cps = [p["checkpoint"] for p in cleaned_pages if p.get("checkpoint") and not is_fake_checkpoint(p["checkpoint"])]
                        for idx_cp, cp in enumerate(valid_old_cps):
                            if idx_cp < len(new_pages):
                                new_pages[idx_cp]["checkpoint"] = cp
                        if existing_total_len >= 400 and len(new_pages) < 4:
                            new_pages.append({
                                "pageId": f"{t_slug}-notes",
                                "title": f"{t_title[:65]} — Worked Notes",
                                "content": truncate_markdown_safely("\n\n".join(p["content"] for p in cleaned_pages), 2600),
                            })
                        cleaned_pages = new_pages
                        stats["enriched"] += 1
                elif not has_img and matched_arts:
                    for art in matched_arts:
                        if art.get("images"):
                            md = html_to_markdown(art["html"], code_lang="cpp")
                            img_md = "\n\n".join(f"![{art['title']} Diagram]({src})" for src in art["images"][:2])
                            cleaned_pages.append({
                                "pageId": f"{t_slug}-visual",
                                "title": f"Visual Guide: {art['title'][:70]}",
                                "content": f"## Visual Architecture & Reference: {art['title']}\n\n{img_md}\n\n{truncate_markdown_safely(md, 1800)}",
                            })
                            stats["enriched"] += 1
                            break

                # Cap over-fragmented topics cleanly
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

                # Ensure every topic has >= 1 (up to 2) real technical checkpoints (0 fake!)
                valid_cps = [p for p in cleaned_pages if p.get("checkpoint") and not is_fake_checkpoint(p["checkpoint"])]
                if not valid_cps and cleaned_pages:
                    real_qs = rank_mcqs_for_query(f"{t_title} {mod_title}", mcq_pool, used_cp_hashes, min(2, len(cleaned_pages)))
                    if len(real_qs) < min(2, len(cleaned_pages)):
                        real_qs = rank_mcqs_for_query(f"{t_title} {mod_title}", mcq_pool, set(), min(2, len(cleaned_pages)))
                    for p_i, r_mcq in enumerate(real_qs):
                        cleaned_pages[p_i]["checkpoint"] = format_checkpoint_from_mcq(r_mcq, f"cp-{t_slug}-{p_i + 1}", t_title)
                elif is_val and len(cleaned_pages) >= 2 and not cleaned_pages[-1].get("checkpoint"):
                    r_qs = rank_mcqs_for_query(f"{t_title} {mod_title}", mcq_pool, used_cp_hashes, 1)
                    if r_qs:
                        cleaned_pages[-1]["checkpoint"] = format_checkpoint_from_mcq(r_qs[0], f"cp-{t_slug}-deep", t_title)

                for p in cleaned_pages:
                    p["content"] = repair_markdown_fences(clean_existing_markdown(p.get("content") or "", img_map))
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
                for ex in existing_ex:
                    if "codechef" in (ex.get("code") or "").lower():
                        ex["code"] = clean_existing_markdown(ex["code"], img_map)
                if not existing_ex:
                    added_ex = []
                    cand_arts = list(matched_arts)
                    if not any(extract_clean_code_blocks(a) for a in cand_arts):
                        with_code = [a for a in articles if extract_clean_code_blocks(a)]
                        cand_arts = rank_articles_for_topic(f"{t_title} {mod_title}", mod_title, with_code, limit=2) or with_code[:2]
                    for art in cand_arts:
                        for cb_i, code in enumerate(extract_clean_code_blocks(art)[:2]):
                            d_lang = detect_code_lang(code)
                            added_ex.append({
                                "exampleId": f"ex-{t_slug}-{len(added_ex) + 1}",
                                "language": d_lang,
                                "label": LANG_LABELS.get(d_lang, "C++"),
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

            # Module MSA (15 unique MCQs + up to 3 real coding challenges, 90% cutoff)
            msa = mod.get("msa") or {}
            mod_id_part = mod.get("moduleId") or f"m{stats['mods']:02d}"
            msa["assessmentId"] = msa.get("assessmentId") or f"msa-{mod_id_part}"
            msa["title"] = msa.get("title") or f"Module Assessment: {mod_title}"
            msa["durationMinutes"] = 45
            msa["passPercent"] = 90

            mcq_sec = msa.get("mcqSection") or {
                "sectionTitle": "Section 1: Conceptual & Algorithmic MCQs",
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
                added = rank_mcqs_for_query(f"{mod_title} {topic_names}", mcq_pool, used_msa_hashes, need)
                if len(added) < need:
                    fb_used = set(local_hashes) | {hashlib.md5(a["question"].lower().encode("utf-8")).hexdigest() for a in added}
                    added.extend(rank_mcqs_for_query(f"{mod_title} {topic_names}", mcq_pool, fb_used, need - len(added)))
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
                mod_pps = [dict(pp) for t in mod.get("topics", []) for pp in (t.get("practiceProblems") or [])]
                chosen_pps = mod_pps[:3]
                if not chosen_pps and global_pps:
                    q_kws = expand_keywords(f"{mod_title} " + " ".join(t.get("title", "") for t in mod.get("topics", [])[:4]))
                    ranked_pps = sorted(global_pps, key=lambda p: score_match(q_kws, p.get("_match_hint", "")), reverse=True)
                    chosen_pps = [{k: v for k, v in pp.items() if k != "_match_hint"} for pp in ranked_pps[:3]]
                if chosen_pps:
                    msa["codingSection"] = {
                        "sectionTitle": "Section 2: Hands-On Coding Challenges",
                        "totalProblems": len(chosen_pps),
                        "durationMinutes": 30,
                        "passCutoffPercent": 100,
                        "problems": chosen_pps,
                    }
            stats["msa_code"] += len((msa.get("codingSection") or {}).get("problems") or [])

            mod["msa"] = msa
            mp.write_text(json.dumps(mod, ensure_ascii=False, indent=2), encoding="utf-8")

        print(f"{cname:32s} -> {stats}")


if __name__ == "__main__":
    main()
