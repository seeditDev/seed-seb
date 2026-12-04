"""
Enrich Priority-1 Programming courses (C, C++, Java, Python) under:
  unique/seed-seb/frontend/src/courses/data/catalog/01-programming/{c, cpp, java, python}

Uses scraped tutorials, diagrams, code examples, and MCQs from:
  - C:\\Users\\ashok\\Downloads\\Development Works\\PI Scrapper\\prog_scraped_data.json
  - C:\\Users\\ashok\\Downloads\\SEED works\\GitHub\\seed-contents\\mcqs\\testBank\\*.json

Preserves courseId, moduleId, topicId, practiceProblems, and codingSection.problems
to maintain 100% backward compatibility with existing student progress records.
"""

import argparse
import glob
import hashlib
import json
import re
from pathlib import Path
from bs4 import BeautifulSoup

from htmlToMarkdown import html_to_markdown

SCRIPT_PATH = Path(__file__).resolve()
CATALOG_PROG_DIR = SCRIPT_PATH.parent.parent / "data" / "catalog" / "01-programming"
SCRAPED_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\prog_scraped_data.json")
LOCAL_TESTBANK_DIR = Path(r"C:\Users\ashok\Downloads\SEED works\GitHub\seed-contents\mcqs\testBank")

FAKE_CHECKPOINT_MARKERS = (
    "deliberately ignores",
    "relies on undefined behavior",
    "unconstrained global mutable",
    "bypasses syntax validation",
    "avoids executing any",
    "directly practices the ",
    "which statement best describes",
)

IMG_CODECHEF_RE = re.compile(r"!\[[^\]]*\]\(https?://(?:[a-z0-9-]+\.)*codechef\.com[^)]*\)", re.I)
CODECHEF_URL_RE = re.compile(r"\[([^\]]*)\]\(https?://(?:[a-z0-9-]+\.)*codechef\.com[^)]*\)", re.I)
RAW_CODECHEF_RE = re.compile(r"https?://(?:[a-z0-9-]+\.)*codechef\.com[^\s)]*", re.I)

LANG_LABELS = {
    "c": "C",
    "cpp": "C++",
    "java": "Java",
    "python": "Python",
    "csharp": "C#",
    "javascript": "JavaScript",
    "go": "Go",
    "php": "PHP",
    "r": "R",
    "rust": "Rust",
}

SYNONYMS = {
    "conditionals": ["if", "else", "switch", "conditional", "decision", "branch"],
    "conditional": ["if", "else", "switch", "decision"],
    "loops": ["loop", "while", "for", "do-while", "iteration", "break", "continue"],
    "loop": ["while", "for", "iteration", "break", "continue"],
    "iteration": ["loop", "while", "for", "iterable"],
    "iterations": ["loop", "while", "for", "range"],
    "tokens": ["keyword", "identifier", "token", "literal", "comment"],
    "syntax": ["syntax", "statement", "hello", "introduction", "getting started"],
    "variables": ["variable", "identifier", "declaration", "type", "constant"],
    "data types": ["datatype", "data type", "int", "float", "char", "primitive", "bool"],
    "operators": ["operator", "arithmetic", "relational", "logical", "bitwise", "precedence"],
    "input": ["input", "scanf", "cin", "scanner", "printf", "cout", "print"],
    "output": ["output", "printf", "cout", "print", "format"],
    "arrays": ["array", "matrix", "vector", "list", "2d", "multidimensional"],
    "array": ["array", "matrix", "list", "element"],
    "vector": ["vector", "stl", "dynamic array"],
    "strings": ["string", "char", "stringbuilder", "stringbuffer", "substring", "regex"],
    "string": ["string", "char", "format", "slicing", "method"],
    "functions": ["function", "method", "parameter", "return", "overloading", "recursion", "scope"],
    "recursion": ["recursion", "recursive", "base case", "call stack"],
    "pointers": ["pointer", "address", "dereference", "malloc", "calloc", "free", "dynamic memory"],
    "pointer": ["pointer", "address", "dereference", "null", "arithmetic"],
    "references": ["reference", "alias", "pass by reference"],
    "structures": ["struct", "structure", "typedef", "union", "enum"],
    "unions": ["union", "struct", "memory layout"],
    "oop": ["class", "object", "oop", "encapsulation", "constructor", "destructor", "this"],
    "classes": ["class", "object", "constructor", "method", "static", "inner"],
    "constructors": ["constructor", "destructor", "init", "static"],
    "inheritance": ["inheritance", "extends", "base", "derived", "super", "override"],
    "polymorphism": ["polymorphism", "overloading", "overriding", "virtual", "abstract", "interface"],
    "interfaces": ["interface", "abstract", "implements", "multiple inheritance"],
    "exception": ["exception", "try", "catch", "except", "finally", "throw", "raise"],
    "file": ["file", "fopen", "fstream", "bufferedreader", "open", "with", "nio", "serialization"],
    "collections": ["collection", "arraylist", "linkedlist", "hashset", "hashmap", "treemap", "list", "dict", "set"],
    "generics": ["generic", "template", "wildcard", "bounds", "lambda", "stream"],
    "multithreaded": ["thread", "multithreading", "runnable", "callable", "synchronization", "lock", "concurrency"],
    "decorators": ["decorator", "wrapper", "closure", "higher order"],
    "generators": ["generator", "yield", "iterator", "next"],
    "iterators": ["iterator", "iter", "next", "iterable"],
    "regex": ["regex", "regular expression", "re module", "pattern"],
    "modules": ["module", "import", "package", "pip"],
    "stl": ["stl", "vector", "map", "set", "algorithm", "iterator"],
    "unit testing": ["test", "assert", "unittest", "edge case", "debug"],
    "check-points": ["debug", "problem solving", "complexity", "edge case"],
    "practice": ["practice", "problem solving", "algorithm", "debugging"],
    "outputting": ["print", "output", "console", "echo", "fmt", "println", "cat", "writeline"],
    "math": ["math", "arithmetic", "operator", "operators", "numbers"],
    "ownership": ["ownership", "borrow", "borrowing", "move", "lifetime", "reference"],
    "linq": ["linq", "query", "lambda", "collection", "enumerable"],
    "async": ["async", "await", "promise", "task", "goroutine", "channel", "concurrency"],
    "dom": ["dom", "document", "event", "element", "selector"],
    "debug": ["debug", "debugging", "error", "panic", "exception", "handling"],
    "algorithmic": ["algorithm", "problem", "array", "string", "loop", "function"],
    "slices": ["slice", "array", "append", "capacity", "vector"],
    "superglobals": ["superglobal", "post", "get", "session", "cookie", "form"],
    "dataframe": ["data frame", "vector", "matrix", "factor", "list"],
}


def load_local_testbank_mcqs():
    """Load real C++ and Java MCQs from local seed-contents/mcqs/testBank."""
    out = {"c": [], "cpp": [], "java": [], "python": []}
    if not LOCAL_TESTBANK_DIR.exists():
        return out

    seen = set()

    def ingest_file(fp: Path, lang: str):
        try:
            d = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            return
        for q_idx, q in enumerate(d.get("questions", [])):
            qtxt = str(q.get("question") or "").strip()
            opts = [str(o.get("text", o) if isinstance(o, dict) else o).strip() for o in (q.get("options") or [])[:4]]
            if not qtxt or len(opts) < 2:
                continue
            while len(opts) < 4:
                opts.append("None of the above")
            raw_ans = q.get("correctAnswer")
            corr_idx = 0
            if isinstance(raw_ans, int) and 0 <= raw_ans < len(opts):
                corr_idx = raw_ans
            elif isinstance(raw_ans, str):
                up = raw_ans.strip().upper()
                if up in ("A", "B", "C", "D"):
                    corr_idx = "ABCD".index(up)
                else:
                    for i, o in enumerate(opts):
                        if o.lower() == raw_ans.strip().lower():
                            corr_idx = i
                            break
            sig = hashlib.md5((lang + "|" + qtxt.lower()).encode("utf-8")).hexdigest()
            if sig in seen:
                continue
            seen.add(sig)
            out[lang].append({
                "id": f"tb-{lang}-{fp.stem}-{q_idx}",
                "lang": lang,
                "topic": str(d.get("topic") or fp.stem).lower(),
                "question": qtxt,
                "options": opts[:4],
                "correctAnswer": corr_idx,
                "explanation": str(q.get("explanation") or f"Correct answer: {opts[corr_idx]}").strip(),
                "source": "local_testbank",
            })

    cpp_f = LOCAL_TESTBANK_DIR / "cplusplustest1.json"
    if cpp_f.exists():
        ingest_file(cpp_f, "cpp")

    for pattern in ("JavaMCQ360.json", "javamcq360test2.json", "javaweeklytest1.json", "javatest*.json"):
        for fp in sorted(LOCAL_TESTBANK_DIR.glob(pattern)):
            ingest_file(fp, "java")

    return out


def expand_keywords(text: str) -> set:
    words = set(re.findall(r"[a-z0-9+#]{2,}", text.lower()))
    expanded = set(words)
    for w in words:
        for syn in SYNONYMS.get(w, []):
            expanded.update(re.findall(r"[a-z0-9+#]{2,}", syn))
    return expanded


def score_match(query_kws: set, target_text: str) -> int:
    t_words = set(re.findall(r"[a-z0-9+#]{2,}", target_text.lower()))
    return len(query_kws & t_words)


def truncate_markdown_safely(text: str, max_chars: int) -> str:
    """Truncate markdown cleanly on paragraph/line boundaries without breaking images or code fences."""
    if not text or len(text) <= max_chars:
        return (text or "").strip()
    cut = text.rfind("\n\n", 0, max_chars)
    if cut < int(max_chars * 0.5):
        cut = text.rfind("\n", 0, max_chars)
    if cut < int(max_chars * 0.4):
        cut = max_chars
    out = text[:cut].rstrip()
    # Strip dangling incomplete markdown image tag if any
    out = re.sub(r"!\[[^\]]*(?:\]\([^)]*)?$", "", out).rstrip()
    # Ensure fenced code blocks stay balanced
    if out.count("```") % 2 == 1:
        last_fence = out.rfind("```")
        out = out[:last_fence].rstrip()
    return out


def clean_existing_markdown(text: str) -> str:
    if not text:
        return ""
    txt = IMG_CODECHEF_RE.sub("", text)
    # Strip any truncated/broken local image tags (e.g., '![alt](/se') missing an image extension
    txt = re.sub(r"!\[[^\]]*\]\((?!/seed-contents/[^\s)]+\.(?:png|jpe?g|gif|webp|svg)|https?://[^\s)]+)[^)]*\)?", "", txt, flags=re.I)
    txt = re.sub(r"`?\s*\[GFGTABS\][^\n]*", "", txt)
    txt = CODECHEF_URL_RE.sub(lambda m: f"**{m.group(1)}**" if m.group(1).strip() else "", txt)
    txt = RAW_CODECHEF_RE.sub("", txt)
    txt = re.sub(r"\bOn CodeChef and other platforms\b", "In competitive and technical coding", txt, flags=re.I)
    txt = re.sub(r"\bclass Codechef\b", "class Main", txt)
    txt = re.sub(r"\bnew Codechef\b", "new Main", txt)
    txt = re.sub(r"\bCodechef\b", "Main", txt, flags=re.I)
    txt = txt.replace("Beginner DSA in Python Mastery", "Python Mastery")
    txt = txt.replace("Beginner DSA in Java Mastery", "Java Mastery")
    txt = txt.replace("Beginner DSA in C++ Mastery", "C++ Mastery")
    txt = re.sub(r"(?is)###\s*Concept Assessment:.*$", "", txt).strip()
    txt = re.sub(r"\n{3,}", "\n\n", txt)
    return txt.strip()


def repair_markdown_fences(text: str, lang: str = "") -> str:
    """Ensure every markdown page has an even number of fenced code delimiters."""
    if not text:
        return ""
    txt = re.sub(r"`?\s*\[GFGTABS\][^\n]*", "", text)
    lines = txt.splitlines()
    fence_indices = [i for i, ln in enumerate(lines) if ln.strip().startswith("```")]
    if len(fence_indices) % 2 == 1:
        first_idx = fence_indices[0]
        last_idx = fence_indices[-1]
        # Case A: lone closing fence ``` with no opening fence before it -> wrap preceding code block
        if len(fence_indices) == 1 and lines[first_idx].strip() == "```":
            # Look backward for start of code lines (#include, int main, public, def, class, std::, printf, cout)
            code_start = None
            for k in range(first_idx - 1, -1, -1):
                s = lines[k].strip()
                if not s and k < first_idx - 1:
                    # stop at prose paragraph before code if preceding line looks like prose
                    prev_s = lines[k - 1].strip() if k > 0 else ""
                    if prev_s and not re.match(r"^(#|int |void |char |float |double |bool |public |private |class |def |for\b|while\b|if\b|else|return|printf|cout|cin|System\.|using |\})", prev_s):
                        code_start = k + 1
                        break
                if re.match(r"^(#include|int |void |public |class |def |import |using namespace)", s):
                    code_start = k
            if code_start is not None and code_start < first_idx:
                lines.insert(code_start, f"```{lang}")
                return "\n".join(lines).strip()
        # Case B: trailing unclosed opening fence ```lang -> close it cleanly
        if lines[last_idx].strip() != "```" or len(fence_indices) % 2 == 1:
            # Remove half-truncated trailing line if it ends mid-identifier without ; } )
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
    if "Write your" in code and "code here" in code:
        return True
    if "Implement your solution here" in code:
        return True
    if not any(tok in code for tok in (
        ";", "{", "def ", "fn ", "func ", "function ", "let ", "var ", "const ",
        "print", "Console.", "console.log", "fmt.", "println!", "echo", "<-", "c(",
        "class ", "return", "for ", "while ", "#include", "public ", "import ", "using ",
        "package ", "<?php", "System.", "cout", "printf", "="
    )):
        return True
    return False


def format_checkpoint_from_mcq(mcq: dict, cp_id: str, topic_title: str) -> dict:
    raw_opts = mcq.get("options") or []
    opts = [
        {"id": "ABCD"[i], "text": (o.get("text") if isinstance(o, dict) else str(o))}
        for i, o in enumerate(raw_opts[:4])
    ]
    raw_ans = mcq.get("correctAnswer", 0)
    if isinstance(raw_ans, int) and 0 <= raw_ans < len(opts):
        ans_idx = raw_ans
    elif isinstance(raw_ans, str) and raw_ans.upper() in ("A", "B", "C", "D"):
        ans_idx = "ABCD".index(raw_ans.upper())
    else:
        ans_idx = 0
    return {
        "checkpointId": cp_id,
        "title": f"Concept Check: {topic_title}",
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
        "tags": [mcq.get("topic") or "Core Concepts"],
    }


def merge_small_pages(pages: list, title: str) -> list:
    """Clean existing pages and coalesce tiny <260 char pages without dropping checkpoints."""
    cleaned = []
    for p in pages:
        c = clean_existing_markdown(p.get("content") or "")
        if not c or len(c) < 60:
            # Skip pure empty scaffold pages unless they hold a real checkpoint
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


def rank_articles_for_topic(topic_title: str, module_title: str, articles: list, limit: int = 2) -> list:
    kws = expand_keywords(f"{topic_title} {module_title}")
    # Penalize generic words so specific topic matches win cleanly
    generic = {"introduction", "basics", "operations", "part", "review", "problems", "quiz", "test", "using", "write", "your", "first", "program"}
    specific_kws = kws - generic
    search_kws = specific_kws if specific_kws else kws
    wants_file = "file" in f"{topic_title} {module_title}".lower()
    wants_fw = any(w in f"{topic_title} {module_title}".lower() for w in ("react", "angular", "vue", "node", "jquery", "django"))

    scored = []
    for art in articles:
        target = f"{art.get('title', '')} {art.get('slug', '')}"
        tlow = target.lower()
        if not wants_file and "file" in tlow:
            continue
        if "code challenge" in tlow or "resulterror" in (art.get("html") or "").lower():
            continue
        if not wants_fw and any(fw in tlow for fw in ("reactjs", "angular", "vue.js", "nodejs", "express", "jquery")):
            continue
        sc = score_match(search_kws, target) * 3
        # Slight bonus for Programiz/GFG depth
        if art.get("source") == "programiz":
            sc += 2
        elif art.get("source") == "geeksforgeeks":
            sc += 1
        # Extra boost when images/diagrams exist
        if art.get("images"):
            sc += 1
        if sc >= 3:
            scored.append((sc, art))

    scored.sort(key=lambda x: x[0], reverse=True)
    # Pick diverse sources when possible
    chosen = []
    used_sources = set()
    for _, art in scored:
        if len(chosen) >= limit:
            break
        if art.get("url") not in {c.get("url") for c in chosen}:
            chosen.append(art)
            used_sources.add(art.get("source"))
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
    for sc, sig, q in scored:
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
    pages_txt = []
    buf = []
    blen = 0
    for ch in chunks:
        if buf and blen >= 900 and blen + len(ch) > 2800:
            pages_txt.append("\n\n".join(buf))
            buf = [ch]
            blen = len(ch)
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
        out.append({
            "pageId": f"{topic_slug}-p{idx + 1}",
            "title": p_title,
            "content": content,
        })
    return out


def extract_clean_code_blocks(art: dict) -> list:
    """Re-extract clean <pre> code blocks directly from article HTML preserving indentation without token linebreaks."""
    if "_cleanCodeBlocks" in art:
        return art["_cleanCodeBlocks"]
    raw_html = art.get("html") or ""
    blocks = []
    code_tokens = (
        ";", "{", "def ", "fn ", "func ", "function ", "let ", "var ", "const ",
        "print", "Console.", "console.log", "fmt.", "println!", "echo", "<-", "c(",
        "class ", "return", "for ", "while ", "#include", "public ", "import ",
        "using ", "package ", "<?php", "="
    )
    if raw_html:
        soup = BeautifulSoup(raw_html, "html.parser")
        for pre in soup.find_all("pre"):
            for br in pre.find_all("br"):
                br.replace_with("\n")
            code = pre.get_text("", strip=False).strip("\n\r")
            if code and len(code.strip()) >= 18 and not re.match(r"^(Output|Result)\b", code.strip(), re.I):
                if any(tok in code for tok in code_tokens):
                    blocks.append(clean_existing_markdown(code) if "codechef" in code.lower() else code)
    if not blocks:
        for cb in art.get("codeBlocks", []):
            if cb and len(cb.strip()) >= 18 and not re.match(r"^(Output|Result)\b", cb.strip(), re.I):
                if any(tok in cb for tok in code_tokens):
                    blocks.append(clean_existing_markdown(cb) if "codechef" in cb.lower() else cb)
    art["_cleanCodeBlocks"] = blocks
    return blocks


def enrich_language(lang: str, scraped: dict, testbank_mcqs: list):
    cdir = CATALOG_PROG_DIR / lang
    cj_path = cdir / "course.json"
    course_manifest = json.loads(cj_path.read_text(encoding="utf-8"))

    articles = scraped.get("articles", {}).get(lang, [])
    # Deduplicate MCQs for this language across scraped + local testbank + valid existing checkpoints
    raw_mcqs = list(scraped.get("mcqs", {}).get(lang, [])) + list(testbank_mcqs)
    for mod_ref in course_manifest.get("modules", []):
        m_existing = json.loads((cdir / mod_ref["moduleFile"]).read_text(encoding="utf-8"))
        for tp in m_existing.get("topics", []):
            for pg in tp.get("pages", []):
                cp = pg.get("checkpoint")
                if cp and not is_fake_checkpoint(cp):
                    raw_mcqs.append({
                        "question": cp["question"],
                        "options": [o.get("text") if isinstance(o, dict) else str(o) for o in cp.get("options", [])],
                        "correctAnswer": cp.get("correctAnswer", 0),
                        "explanation": cp.get("explanation", ""),
                        "topic": tp.get("title", mod_ref.get("title", lang)),
                    })
    mcq_pool = []
    seen_q = set()
    for m in raw_mcqs:
        sig = hashlib.md5(m["question"].lower().encode("utf-8")).hexdigest()
        if sig not in seen_q:
            seen_q.add(sig)
            mcq_pool.append(m)

    used_cp_hashes = set()
    used_msa_hashes = set()

    stats = {
        "modules": 0,
        "topics": 0,
        "enriched_topics": 0,
        "codechef_removed": 0,
        "fake_cps_replaced": 0,
        "examples_filled": 0,
        "msa_mcqs_total": 0,
    }

    for mod_ref in course_manifest.get("modules", []):
        mp = cdir / mod_ref["moduleFile"]
        mod = json.loads(mp.read_text(encoding="utf-8"))
        stats["modules"] += 1
        mod_title = mod.get("title", "")

        for t_idx, topic in enumerate(mod.get("topics", [])):
            stats["topics"] += 1
            t_title = topic.get("title", "")
            t_slug = re.sub(r"[^a-z0-9]+", "-", (topic.get("topicId") or t_title).lower()).strip("-")

            # 1. Clean existing pages & count removed junk
            old_pages = topic.get("pages") or []
            for p in old_pages:
                if "codechef.com" in (p.get("content") or "").lower():
                    stats["codechef_removed"] += 1
                if p.get("checkpoint") and is_fake_checkpoint(p["checkpoint"]):
                    stats["fake_cps_replaced"] += 1

            cleaned_pages = merge_small_pages(old_pages, t_title)
            existing_total_len = sum(len(p["content"]) for p in cleaned_pages)
            has_img = any("![" in p["content"] for p in cleaned_pages)

            matched_arts = rank_articles_for_topic(t_title, mod_title, articles, limit=2)

            # 2. Enrich thin or missing topics, OR append diagram/deep guide page if helpful
            if existing_total_len < 1300 or not cleaned_pages:
                sections = []
                for art in matched_arts:
                    md = html_to_markdown(art["html"], code_lang=lang)
                    if md and len(md) > 200:
                        sections.append(f"## {art['title']}\n\n{truncate_markdown_safely(md, 4200)}")
                combined_md = "\n\n---\n\n".join(sections)
                if combined_md:
                    new_pages = split_markdown_pages(combined_md, t_slug, t_title)
                    # Preserve existing valid checkpoints from old_pages onto new pages
                    valid_old_cps = [
                        p["checkpoint"] for p in cleaned_pages
                        if p.get("checkpoint") and not is_fake_checkpoint(p["checkpoint"])
                    ]
                    for idx_cp, cp in enumerate(valid_old_cps):
                        if idx_cp < len(new_pages):
                            new_pages[idx_cp]["checkpoint"] = cp
                    # Also keep strongest existing worked content if non-trivial
                    if existing_total_len >= 400 and len(new_pages) < 4:
                        new_pages.append({
                            "pageId": f"{t_slug}-notes",
                            "title": f"{t_title} — Practical Walkthrough",
                            "content": truncate_markdown_safely("\n\n".join(p["content"] for p in cleaned_pages), 2600),
                        })
                    cleaned_pages = new_pages
                    stats["enriched_topics"] += 1
            elif not has_img and matched_arts:
                # Attach scraped conceptual diagram / deep reference card cleanly if available
                for art in matched_arts:
                    if art.get("images"):
                        md = html_to_markdown(art["html"], code_lang=lang)
                        img_md = "\n\n".join(f"![{art['title']} Diagram]({src})" for src in art["images"][:2])
                        cleaned_pages.append({
                            "pageId": f"{t_slug}-visual",
                            "title": f"Visual Guide: {art['title'][:70]}",
                            "content": f"## Visual Architecture & Reference: {art['title']}\n\n{img_md}\n\n{truncate_markdown_safely(md, 1800)}",
                        })
                        stats["enriched_topics"] += 1
                        break

            # Cap excessively fragmented Java/C++ topics (> 6 pages) by merging tail pages cleanly
            if len(cleaned_pages) > 6:
                head = cleaned_pages[:5]
                tail_content = truncate_markdown_safely("\n\n---\n\n".join(p["content"] for p in cleaned_pages[5:]), 4200)
                tail_cp = next((p["checkpoint"] for p in cleaned_pages[5:] if p.get("checkpoint")), None)
                head.append({
                    "pageId": f"{t_slug}-summary",
                    "title": f"{t_title} — Deep Dive & Summary",
                    "content": tail_content,
                    **({"checkpoint": tail_cp} if tail_cp else {}),
                })
                cleaned_pages = head

            # 3. Ensure every topic has at least 1 real technical checkpoint (and 0 fake ones!)
            valid_cps = [p for p in cleaned_pages if p.get("checkpoint") and not is_fake_checkpoint(p["checkpoint"])]
            if not valid_cps and cleaned_pages:
                needed_q = min(2, len(cleaned_pages))
                real_qs = rank_mcqs_for_query(f"{lang} {t_title} {mod_title}", mcq_pool, used_cp_hashes, needed_q)
                for p_i, r_mcq in enumerate(real_qs):
                    cleaned_pages[p_i]["checkpoint"] = format_checkpoint_from_mcq(
                        r_mcq, f"cp-{t_slug}-{p_i + 1}", t_title
                    )

            for p in cleaned_pages:
                p["content"] = repair_markdown_fences(clean_existing_markdown(p.get("content") or ""), lang=lang)
            topic["pages"] = cleaned_pages

            # Populate topic.lesson cleanly so CourseLearningPage.jsx cache freshness & overview stay valid
            summary_text = strip_markdown_summary(cleaned_pages[0]["content"] if cleaned_pages else "", t_title)
            topic["lesson"] = {
                "readTime": f"{max(8, len(cleaned_pages) * 4)} mins",
                "summary": summary_text,
                "content": truncate_markdown_safely("\n\n---\n\n".join(p["content"] for p in cleaned_pages), 5500),
            }

            # 4. Upgrade / fill codeExamples[] cleanly (strip empty/tokenized/codechef stubs)
            existing_ex = [
                ex for ex in (topic.get("codeExamples") or [])
                if not is_empty_code_example(ex) and "\n \n" not in (ex.get("code") or "")
            ]
            for ex in existing_ex:
                if "codechef" in (ex.get("code") or "").lower():
                    ex["code"] = clean_existing_markdown(ex["code"])
            if not existing_ex:
                added_ex = []
                cand_arts = list(matched_arts)
                if not any(extract_clean_code_blocks(a) for a in cand_arts):
                    with_code = [a for a in articles if extract_clean_code_blocks(a)]
                    cand_arts = rank_articles_for_topic(f"{t_title} {mod_title}", mod_title, with_code, limit=2) or with_code[:2]
                for art in cand_arts:
                    for cb_i, code in enumerate(extract_clean_code_blocks(art)[:2]):
                        added_ex.append({
                            "exampleId": f"ex-{t_slug}-{cb_i + 1}",
                            "language": lang,
                            "label": LANG_LABELS[lang],
                            "title": f"{art['title'][:55]} (Example {cb_i + 1})",
                            "code": code,
                        })
                        if len(added_ex) >= 2:
                            break
                    if len(added_ex) >= 2:
                        break
                if added_ex:
                    topic["codeExamples"] = added_ex
                    stats["examples_filled"] += 1
            else:
                topic["codeExamples"] = existing_ex

        # 5. Upgrade or synthesize Module MSA (preserve verified codingSection + non-fake MCQs, expand to 15 MCQs)
        msa = mod.get("msa") or {}
        if not msa.get("assessmentId"):
            mod_id_part = mod.get("moduleId") or f"m{stats['modules']:02d}"
            msa["assessmentId"] = f"msa-{mod_id_part}"
        if not msa.get("title"):
            msa["title"] = f"Module Assessment: {mod_title}"
        if not msa.get("durationMinutes"):
            msa["durationMinutes"] = 45

        mcq_sec = msa.get("mcqSection") or {
            "sectionTitle": "Section 1: Conceptual & Technical MCQs",
            "durationMinutes": 25,
            "questions": [],
        }
        cur_msa_qs = [q for q in (mcq_sec.get("questions") or []) if not is_fake_checkpoint(q)]
        local_msa_hashes = set()
        for q in cur_msa_qs:
            h = hashlib.md5(q.get("question", "").lower().encode("utf-8")).hexdigest()
            used_msa_hashes.add(h)
            local_msa_hashes.add(h)

        target_msa_count = 15
        if len(cur_msa_qs) < target_msa_count:
            extra_needed = target_msa_count - len(cur_msa_qs)
            topic_names = " ".join(t.get("title", "") for t in mod.get("topics", [])[:6])
            added_qs = rank_mcqs_for_query(f"{lang} {mod_title} {topic_names}", mcq_pool, used_msa_hashes, extra_needed)
            if len(added_qs) < extra_needed:
                # Last-resort fill from remaining pool items not already in this module's MSA
                still_need = extra_needed - len(added_qs)
                fallback_used = set(local_msa_hashes) | {
                    hashlib.md5(a["question"].lower().encode("utf-8")).hexdigest() for a in added_qs
                }
                added_qs.extend(rank_mcqs_for_query(f"{lang} {mod_title} {topic_names}", mcq_pool, fallback_used, still_need))
            for idx_add, amcq in enumerate(added_qs, len(cur_msa_qs) + 1):
                cur_msa_qs.append(format_msa_mcq(amcq, f"msa-{lang}-{stats['modules']:02d}-q{idx_add}"))

        mcq_sec["questions"] = cur_msa_qs
        mcq_sec["totalQuestions"] = len(cur_msa_qs)
        mcq_sec["durationMinutes"] = max(20, len(cur_msa_qs))
        mcq_sec["passCutoffPercent"] = 90
        msa["mcqSection"] = mcq_sec

        # Synthesize codingSection from module's own real practiceProblems when missing
        code_sec = msa.get("codingSection") or {}
        if not code_sec.get("problems"):
            mod_pps = [dict(pp) for t in mod.get("topics", []) for pp in (t.get("practiceProblems") or [])]
            chosen_pps = mod_pps[:3]
            if chosen_pps:
                msa["codingSection"] = {
                    "sectionTitle": "Section 2: Hands-On Coding Challenges",
                    "totalProblems": len(chosen_pps),
                    "durationMinutes": 25,
                    "passCutoffPercent": 100,
                    "problems": chosen_pps,
                }

        msa["passPercent"] = 90
        mod["msa"] = msa
        stats["msa_mcqs_total"] += len(cur_msa_qs)

        mp.write_text(json.dumps(mod, ensure_ascii=False, indent=2), encoding="utf-8")

    return stats


def strip_markdown_summary(md: str, fallback: str) -> str:
    txt = re.sub(r"```[\s\S]*?```", "", md)
    txt = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", txt)
    txt = re.sub(r"^[#>*\-\d.\s]+", "", txt, flags=re.MULTILINE)
    txt = re.sub(r"\s+", " ", txt).strip()
    return (txt[:220] + "...") if len(txt) > 220 else (txt or f"Master core concepts and patterns in {fallback}.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--langs",
        default="csharp,javascript,go,php,r,rust",
        help="Comma-separated languages to build, or 'all'",
    )
    args = parser.parse_args()
    all_langs = ["c", "cpp", "java", "python", "csharp", "javascript", "go", "php", "r", "rust"]
    target_langs = all_langs if args.langs.strip().lower() == "all" else [
        l.strip().lower() for l in args.langs.split(",") if l.strip().lower() in all_langs
    ]

    if not SCRAPED_JSON.exists():
        raise FileNotFoundError(f"Missing scraped bundle: {SCRAPED_JSON}")
    scraped = json.loads(SCRAPED_JSON.read_text(encoding="utf-8"))
    tb_mcqs = load_local_testbank_mcqs()

    for lang in target_langs:
        st = enrich_language(lang, scraped, tb_mcqs.get(lang, []))
        print(f"{lang.upper():10s} -> {st}")


if __name__ == "__main__":
    main()
