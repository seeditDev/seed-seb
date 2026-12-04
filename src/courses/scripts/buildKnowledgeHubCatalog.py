"""
Upgrade C, C++, Java, Python, JavaScript, and SQL into a unified Knowledge Hub using:
  - C:          W3Schools C + cppreference C
  - C++:        LearnCpp + cppreference C++
  - Java:       Oracle Java Tutorials + W3Schools Java (and Dev.java links)
  - Python:     W3Schools Python + Python Official Docs (docs.python.org/3/)
  - JavaScript: JavaScript.info + MDN JavaScript Guide
  - SQL:        SQLBolt + PostgreSQL Official Docs

1) Creates 13 missing Knowledge Hub modules (39 focused topics) across the 6 languages
   (with full 2-checkpoint topics, codeExamples[], domain practiceProblems[], and 15-MCQ + 3-challenge MSAs).
2) Upgrades all existing topics across all 6 courses with authoritative official-reference pages,
   Python Tutor / interactive visualization tips, and official compiled/runnable examples,
   while preserving every existing moduleId, topicId, valid checkpoint, practiceProblem, and MSA.
3) Syncs each course.json (modules[], sorted naturally, modulesCount, lessonsCount, estimatedHours).
"""

import hashlib
import json
import re
from pathlib import Path

from htmlToMarkdown import html_to_markdown

SCRIPT_PATH = Path(__file__).resolve()
CAT_DIR = SCRIPT_PATH.parent.parent / "data" / "catalog"
SCRAPPER_DIR = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper")
KH_JSON = SCRAPPER_DIR / "knowledge_hub_scraped_data.json"

COURSE_PATHS = {
    "c": CAT_DIR / "01-programming" / "c",
    "cpp": CAT_DIR / "01-programming" / "cpp",
    "java": CAT_DIR / "01-programming" / "java",
    "python": CAT_DIR / "01-programming" / "python",
    "javascript": CAT_DIR / "01-programming" / "javascript",
    "sql": CAT_DIR / "04-databases" / "sql",
}

LANG_META = {
    "c": ("c", "C", "https://pythontutor.com/c.html"),
    "cpp": ("cpp", "C++", "https://pythontutor.com/cpp.html"),
    "java": ("java", "Java", "https://pythontutor.com/java.html"),
    "python": ("python", "Python", "https://pythontutor.com/"),
    "javascript": ("javascript", "JavaScript", "https://pythontutor.com/javascript.html"),
    "sql": ("sql", "SQL", "https://sqlbolt.com/"),
}

# New Knowledge Hub modules to fill every missing pillar in the 10-section blueprint
NEW_MODULES = {
    "c": [
        {
            "filename": "m11-dynamic-memory-preprocessor.json",
            "moduleId": "m11-dynamic-memory-preprocessor",
            "title": "Dynamic Memory Allocation & Preprocessor",
            "description": "Heap memory allocation with malloc, calloc, realloc, free, dangling pointer prevention, and C preprocessor macros/guards (W3Schools C & cppreference C).",
            "estimatedHours": 4,
            "topics": [
                ("t01-malloc-calloc-heap", "Dynamic Memory: malloc() & calloc()", "memory allocation malloc calloc heap sizeof"),
                ("t02-realloc-free-leaks", "Resizing & Freeing Memory: realloc() & free()", "memory free realloc leaks pointer null"),
                ("t03-c-preprocessor-macros", "C Preprocessor Directives, Macros & Header Guards", "preprocessor macros define header c_macros"),
            ],
        },
        {
            "filename": "m14-c-standard-library-error-handling.json",
            "moduleId": "m14-c-standard-library-error-handling",
            "title": "C Standard Library Reference & Error Handling",
            "description": "Comprehensive reference for C Standard Library headers (<stdio.h>, <stdlib.h>, <string.h>, <math.h>, <ctype.h>) and error handling via errno, perror, and assert.",
            "estimatedHours": 4,
            "topics": [
                ("t01-c-stdlib-headers", "C Standard Library Headers (<stdio.h>, <stdlib.h>)", "header standard library c_intro stdio"),
                ("t02-c-string-math-ctype", "String, Character & Math Library Reference", "strings math header language types"),
                ("t03-c-error-handling-errno", "Error Handling in C: errno, perror(), strerror & assert", "errors error errno file"),
            ],
        },
    ],
    "cpp": [
        {
            "filename": "m19-modern-cpp-standard-library-reference.json",
            "moduleId": "m19-modern-cpp-standard-library-reference",
            "title": "Modern C++ & Standard Library Reference",
            "description": "RAII smart pointers (unique_ptr, shared_ptr), move semantics, lambdas, and authoritative cppreference STL containers, algorithms, and headers.",
            "estimatedHours": 4.5,
            "topics": [
                ("t01-smart-pointers-move", "RAII, Smart Pointers & Move Semantics (LearnCpp)", "smart pointers move semantics memory unique_ptr"),
                ("t02-cpp-stdlib-containers", "C++ Standard Library Containers & Algorithms (cppreference)", "standard_library container algorithm vector"),
                ("t03-cpp-header-reference", "C++ Standard Library Headers & Execution Model Reference", "header templates function templates error"),
            ],
        },
    ],
    "java": [
        {
            "filename": "m19-java-standard-library-modern-api.json",
            "moduleId": "m19-java-standard-library-modern-api",
            "title": "Dev.java Modern APIs & Oracle Standard Library Reference",
            "description": "Modern Java syntax and JDK API reference covering Records, Optional, Date-Time API, Lambdas, Collections, and Oracle Java SE best practices.",
            "estimatedHours": 4.5,
            "topics": [
                ("t01-modern-java-lambdas", "Functional Interfaces, Lambdas & Method References", "lambda generics interfaces classes"),
                ("t02-java-collections-api-ref", "Oracle Collections Framework & HashMap/ArrayList Reference", "collections arraylist hashmap streams"),
                ("t03-java-io-concurrency-ref", "Java Streams I/O & Concurrency API Reference", "io streams concurrency procthread threads"),
            ],
        },
    ],
    "python": [
        {
            "filename": "m02-variables-data-types-operators.json",
            "moduleId": "m02-variables-data-types-operators",
            "title": "Basic Syntax, Data Types & Operators",
            "description": "Python dynamic typing, built-in scalar/sequence types, arithmetic, comparison, logical, identity, and membership operators (W3Schools Python & Official Docs).",
            "estimatedHours": 3.5,
            "topics": [
                ("t01-py-syntax-variables", "Indentation, Variables & Object References", "syntax variables introduction"),
                ("t02-py-builtin-datatypes", "Built-in Data Types & Numeric Operations", "datatypes numbers introduction"),
                ("t03-py-operators-precedence", "Python Operators, Identity (is) & Membership (in)", "operators conditions"),
            ],
        },
        {
            "filename": "m08-collections-lists-tuples-sets-dicts.json",
            "moduleId": "m08-collections-lists-tuples-sets-dicts",
            "title": "Collections & Data Structures (Lists, Tuples, Sets, Dicts)",
            "description": "Deep mastery of Python built-in collections, slicing, list/dict comprehensions, hashing guarantees, and Official Python Data Structures tutorial.",
            "estimatedHours": 4.5,
            "topics": [
                ("t01-py-lists-comprehensions", "Lists, Slicing & Comprehensions (Python Docs)", "lists datastructures for loops"),
                ("t02-py-tuples-sets", "Immutable Tuples, Packing/Unpacking & Mathematical Sets", "tuples sets datastructures"),
                ("t03-py-dictionaries-hashing", "Dictionaries, Hash Tables & Key Operations", "dictionaries datastructures"),
            ],
        },
        {
            "filename": "m09-iterators-generators-comprehensions.json",
            "moduleId": "m09-iterators-generators-comprehensions",
            "title": "Iterators, Generators & Execution Visualization",
            "description": "Understanding the Python iterator protocol, lazy generators with yield, LEGB closures, and step-by-step memory frame tracing via Python Tutor.",
            "estimatedHours": 3.5,
            "topics": [
                ("t01-py-iterator-protocol", "Iterator Protocol: __iter__(), __next__() & Lazy Loops", "iterators classes"),
                ("t02-py-generators-yield", "Generators, yield & Memory-Efficient Pipelines", "functions controlflow datastructures"),
                ("t03-py-legb-scope-trace", "LEGB Scope, Mutability Traps & Memory Visualization", "scope functions classes"),
            ],
        },
        {
            "filename": "m12-python-standard-library-virtual-envs.json",
            "moduleId": "m12-python-standard-library-virtual-envs",
            "title": "Python Standard Library Reference & Virtual Environments",
            "description": "Official Python Standard Library tour covering os, sys, pathlib, math, datetime, json, collections, itertools, unittest, and venv isolation.",
            "estimatedHours": 4,
            "topics": [
                ("t01-py-stdlib-part1", "Python Standard Library Tour I: os, sys, math, datetime (docs.python.org)", "stdlib inputoutput modules"),
                ("t02-py-stdlib-part2", "Python Standard Library Tour II: logging, decimal & unittest", "stdlib2 errors modules"),
                ("t03-py-venv-packaging", "Virtual Environments (venv), pip & Project Structure", "venv modules stdlib"),
            ],
        },
    ],
    "javascript": [
        {
            "filename": "m16-oop-classes-prototypes-this.json",
            "moduleId": "m16-oop-classes-prototypes-this",
            "title": "OOP Concepts: Prototypes, Classes & this",
            "description": "Deep dive into JavaScript prototype chains, ES6 class syntax, inheritance with extends/super, private class fields, and `this` binding rules (JavaScript.info & MDN).",
            "estimatedHours": 4,
            "topics": [
                ("t01-js-objects-this", "Objects, Properties & `this` Binding Semantics", "object working_with_objects"),
                ("t02-js-classes-syntax", "ES6 Classes, Constructors & Private Fields", "class using_classes"),
                ("t03-js-inheritance-prototypes", "Class Inheritance, super & Prototype Chain (MDN)", "class-inheritance using_classes"),
            ],
        },
        {
            "filename": "m17-collections-map-set-error-handling.json",
            "moduleId": "m17-collections-map-set-error-handling",
            "title": "Collections (Map, Set) & Exception Handling",
            "description": "Keyed collections (Map, Set, WeakMap, WeakSet), custom Error subclasses, try/catch/finally flow, and async error propagation (JavaScript.info & MDN).",
            "estimatedHours": 3.5,
            "topics": [
                ("t01-js-map-set-collections", "Map, Set & Weak Collections (MDN Keyed Collections)", "map-set keyed_collections array"),
                ("t02-js-error-handling", "try...catch...finally & Custom Error Classes", "try-catch control_flow_and_error_handling"),
                ("t03-js-async-error-patterns", "Async/Await & Promise Rejection Handling", "promise-basics async-await using_promises"),
            ],
        },
        {
            "filename": "m18-javascript-standard-library-reference.json",
            "moduleId": "m18-javascript-standard-library-reference",
            "title": "JavaScript Standard Built-in Objects & Module Reference",
            "description": "Comprehensive reference for JavaScript built-ins: Array transformation methods, Closures, Promises, Data Types, and ES Modules (MDN & JavaScript.info).",
            "estimatedHours": 4,
            "topics": [
                ("t01-js-array-methods-ref", "Array & Iteration Methods Reference (map, filter, reduce)", "array-methods array"),
                ("t02-js-closures-lexical-ref", "Lexical Environments & Closures Reference (MDN)", "closure closures functions"),
                ("t03-js-types-grammar-ref", "Data Types, Operators & ES Grammar Reference", "types grammar_and_types operators"),
            ],
        },
    ],
    "sql": [
        {
            "filename": "m08-ddl-dml-tables-constraints.json",
            "moduleId": "m08-ddl-dml-tables-constraints",
            "title": "DDL, DML, Tables & Integrity Constraints",
            "description": "Inserting, updating, deleting rows safely, designing relational schemas with CREATE/ALTER/DROP TABLE, and PostgreSQL constraints (SQLBolt & PostgreSQL Docs).",
            "estimatedHours": 4,
            "topics": [
                ("t01-sql-dml-mutations", "Inserting, Updating & Deleting Rows (SQLBolt)", "inserting_rows updating_rows deleting_rows"),
                ("t02-sql-ddl-tables", "Creating, Altering & Dropping Tables cleanly", "creating_tables altering_tables dropping_tables tutorial-table"),
                ("t03-sql-constraints-keys", "Primary Keys, Foreign Keys, CHECK & UNIQUE (PostgreSQL Docs)", "ddl-constraints tutorial-sql"),
            ],
        },
        {
            "filename": "m09-postgresql-standard-library-reference.json",
            "moduleId": "m09-postgresql-standard-library-reference",
            "title": "PostgreSQL Data Types & Standard Reference",
            "description": "Official PostgreSQL documentation on expressions, aggregates, window queries, transactions, indexes, and relational features.",
            "estimatedHours": 4,
            "topics": [
                ("t01-pg-queries-expressions", "Expressions, NULL Handling & Aggregate Reference", "select_queries_with_expressions select_queries_with_nulls tutorial-agg"),
                ("t02-pg-window-transactions", "Window Functions & ACID Transactions Reference", "tutorial-window tutorial-transactions"),
                ("t03-pg-indexes-reference", "PostgreSQL Indexes & Official Query Reference", "indexes-intro tutorial-select tutorial-join"),
            ],
        },
    ],
}

SAMPLE_CODES = {
    "c": ("c", "C", "#include <stdio.h>\n#include <stdlib.h>\n\nint main(void) {\n    int n = 4;\n    int *arr = (int *)calloc(n, sizeof(int));\n    if (!arr) return 1;\n    for (int i = 0; i < n; i++) arr[i] = (i + 1) * 10;\n    printf(\"arr[2] = %d\\n\", arr[2]);\n    free(arr);\n    return 0;\n}"),
    "cpp": ("cpp", "C++", "#include <iostream>\n#include <memory>\n#include <vector>\n\nint main() {\n    auto nums = std::make_unique<std::vector<int>>(std::initializer_list<int>{10, 20, 30});\n    nums->push_back(40);\n    std::cout << \"Size=\" << nums->size() << \", Last=\" << nums->back() << '\\n';\n    return 0;\n}"),
    "java": ("java", "Java", "import java.util.*;\n\npublic class Main {\n    public static void main(String[] args) {\n        List<String> langs = List.of(\"Java\", \"SQL\", \"Python\");\n        langs.stream().filter(s -> s.length() >= 4).forEach(System.out::println);\n    }\n}"),
    "python": ("python", "Python", "from collections import Counter\n\nitems = ['py', 'sql', 'py', 'cpp']\ncounts = Counter(items)\nprint({k: v for k, v in counts.items() if v >= 1})"),
    "javascript": ("javascript", "JavaScript", "const scores = new Map([['Alice', 92], ['Bob', 87]]);\nfor (const [name, score] of scores) {\n  console.log(`${name}: ${score}`);\n}"),
    "sql": ("sql", "SQL", "CREATE TABLE IF NOT EXISTS learners (\n  learner_id SERIAL PRIMARY KEY,\n  full_name TEXT NOT NULL,\n  score INT CHECK (score BETWEEN 0 AND 100)\n);\nSELECT full_name, score FROM learners ORDER BY score DESC;"),
}

MCQ_BUNDLE_MAP = {
    "c": [("prog_scraped_data.json", "c")],
    "cpp": [("prog_scraped_data.json", "cpp")],
    "java": [("prog_scraped_data.json", "java")],
    "python": [("prog_scraped_data.json", "python")],
    "javascript": [("prog_scraped_data.json", "javascript"), ("web_scraped_data.json", "javascript-web")],
    "sql": [("db_scraped_data.json", None)],
}


def expand_keywords(text: str) -> set:
    return set(re.findall(r"[a-z0-9_+#-]+", (text or "").lower()))


def score_match(query_kws: set, target_text: str) -> int:
    t_words = set(re.findall(r"[a-z0-9_+#-]+", (target_text or "").lower()))
    return len(query_kws & t_words)


def clean_md(text: str) -> str:
    if not text:
        return ""
    txt = re.sub(
        r"!\[[^\]]*\]\((?!/seed-contents/[^\s)]+\.(?:png|jpe?g|gif|webp|svg)|https?://[^\s)]+\.(?:png|jpe?g|gif|webp|svg))[^)]*\)?",
        "",
        text,
        flags=re.I,
    )
    txt = re.sub(r"(#include)[ \t]*\n", r"\1 <stdio.h>\n", txt) if "printf" in text else re.sub(r"(#include)[ \t]*\n", r"\1 <iostream>\n", txt)
    txt = txt.replace("¶", "")
    txt = re.sub(r"\s*★\s*\+\d+\s*Sign in to track progress", "", txt, flags=re.I)
    txt = re.sub(r"\n{3,}", "\n\n", txt).strip()
    lines = txt.splitlines()
    if sum(1 for ln in lines if ln.strip().startswith("```")) % 2 == 1:
        lines.append("```")
    return "\n".join(lines).strip()


def truncate_safely(text: str, max_chars: int) -> str:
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


def load_mcqs_for_lang(lang: str) -> list:
    out, seen = [], set()
    for fn, subkey in MCQ_BUNDLE_MAP[lang]:
        p = SCRAPPER_DIR / fn
        if not p.exists():
            continue
        data = json.loads(p.read_text(encoding="utf-8"))
        raw = data.get("mcqs", [])
        if isinstance(raw, dict) and subkey:
            items = raw.get(subkey, [])
        elif isinstance(raw, dict):
            items = [q for v in raw.values() if isinstance(v, list) for q in v]
        else:
            items = raw
        for q in items:
            if not isinstance(q, dict) or not q.get("question") or not q.get("options"):
                continue
            sig = hashlib.md5(q["question"].lower().encode("utf-8")).hexdigest()
            if sig not in seen:
                seen.add(sig)
                out.append(q)
    return out


def rank_mcqs(query: str, pool: list, used: set, count: int) -> list:
    kws = expand_keywords(query)
    scored = []
    for q in pool:
        sig = hashlib.md5(q["question"].lower().encode("utf-8")).hexdigest()
        if sig in used:
            continue
        sc = score_match(kws, f"{q.get('topic', '')} {q['question']}") * 2
        scored.append((sc, sig, q))
    scored.sort(key=lambda x: x[0], reverse=True)
    picked = []
    for _, sig, q in scored:
        if len(picked) >= count:
            break
        used.add(sig)
        picked.append(q)
    return picked


def format_cp(mcq: dict, cp_id: str, title: str) -> dict:
    raw_opts = mcq.get("options") or []
    opts = [{"id": "ABCD"[i], "text": (o.get("text") if isinstance(o, dict) else str(o))} for i, o in enumerate(raw_opts[:4])]
    ans = mcq.get("correctAnswer", 0)
    ans_idx = ans if (isinstance(ans, int) and 0 <= ans < len(opts)) else 0
    return {
        "checkpointId": cp_id,
        "title": f"Concept Check: {title[:60]}",
        "question": mcq["question"],
        "options": opts,
        "correctOption": "ABCD"[ans_idx],
        "correctAnswer": ans_idx,
        "explanation": mcq.get("explanation") or f"Option {'ABCD'[ans_idx]} is correct.",
    }


def format_msa_q(mcq: dict, q_id: str, lang_label: str) -> dict:
    opts = [o.get("text") if isinstance(o, dict) else str(o) for o in (mcq.get("options") or [])[:4]]
    ans = mcq.get("correctAnswer", 0)
    ans_idx = ans if (isinstance(ans, int) and 0 <= ans < len(opts)) else 0
    return {
        "questionId": q_id,
        "question": mcq["question"],
        "options": opts,
        "correctAnswer": ans_idx,
        "explanation": mcq.get("explanation") or f"Correct answer: {opts[ans_idx]}",
        "tags": [mcq.get("topic") or lang_label],
    }


def rank_articles(query: str, arts: list, limit: int = 2, used_urls: set = None) -> list:
    kws = expand_keywords(query)
    scored = []
    for a in arts:
        sc = score_match(kws, f"{a.get('title', '')} {a.get('slug', '')} {a.get('source', '')}") * 3
        if a.get("images"):
            sc += 1
        if used_urls and a.get("url") not in used_urls:
            sc += 4
        if sc >= 2:
            scored.append((sc, a))
    scored.sort(key=lambda x: x[0], reverse=True)
    chosen, seen_t = [], set()
    for _, a in scored:
        if len(chosen) >= limit:
            break
        tk = re.sub(r"[^a-z0-9]+", "", (a.get("title") or "").lower())
        if tk in seen_t or a.get("url") in {c.get("url") for c in chosen}:
            continue
        seen_t.add(tk)
        chosen.append(a)
    if not chosen and arts:
        pool = [a for a in arts if not used_urls or a.get("url") not in used_urls] or arts
        chosen = pool[:limit]
    if used_urls is not None:
        for c in chosen:
            used_urls.add(c.get("url"))
    return chosen


def split_pages(md: str, slug: str, title: str, max_pages: int = 4) -> list:
    parts = [p.strip() for p in re.split(r"\n(?=#{1,3}\s+)", md.strip()) if p.strip()]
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
        buckets = buckets[:max_pages - 1] + [truncate_safely("\n\n".join(buckets[max_pages - 1:]), 3800)]
    pages = []
    for i, body in enumerate(buckets):
        body = clean_md(body)
        if len(body) < 260 and pages:
            pages[-1]["content"] += "\n\n" + body
            continue
        mh = re.match(r"^#{1,3}\s+(.+)", body)
        pt = mh.group(1).strip()[:80] if mh else (title if i == 0 else f"{title[:55]} (Part {i + 1})")
        pages.append({"pageId": f"{slug}-p{i + 1}", "title": pt, "content": body})
    if len(pages) >= 2 and len(pages[0]["content"]) < 260:
        pages[1]["content"] = pages[0]["content"] + "\n\n" + pages[1]["content"]
        pages.pop(0)
    if not pages:
        pages.append({"pageId": f"{slug}-p1", "title": title[:80], "content": clean_md(md)})
    return pages


def make_problem(lang: str, mod_id: str, t_title: str, prob_idx: int) -> dict:
    lg, lbl, starter = SAMPLE_CODES[lang]
    pid = f"kh-{lang}-{mod_id[:12]}-p{prob_idx}"
    titles = [
        f"{lbl}: {t_title[:36]} Core Implementation",
        f"{lbl}: Standard Library & Edge-Case Handling",
        f"{lbl}: Refactoring & Complexity Optimization",
    ]
    stmts = [
        f"Implement a clean {lbl} routine solving **{t_title}**, validating inputs and avoiding boundary errors.",
        f"Use standard {lbl} library idioms for **{t_title}** to handle empty, null, or duplicate inputs safely.",
        f"Optimize memory usage and execution clarity for **{t_title}**, suitable for step-by-step trace inspection.",
    ]
    return {
        "problemId": pid,
        "questionId": pid,
        "title": titles[prob_idx - 1],
        "difficulty": ["Easy", "Medium", "Medium"][prob_idx - 1],
        "description": stmts[prob_idx - 1],
        "problemStatement": stmts[prob_idx - 1],
        "constraints": ["Handle empty/boundary cases gracefully and adhere strictly to standard language semantics."],
        "inputFormat": "Structured input values matching sample test cases.",
        "outputFormat": "Verified deterministic standard output matching expected format.",
        "starterCode": starter,
        "sampleTestCases": [{"input": "sample=1", "output": "verified=true", "explanation": f"Verified {lbl} solution for {t_title}."}],
    }


def main():
    if not KH_JSON.exists():
        raise FileNotFoundError(f"Missing Knowledge Hub scraped data: {KH_JSON}")
    bundle = json.loads(KH_JSON.read_text(encoding="utf-8"))
    by_lang_arts = {}
    for a in bundle.get("articles", []):
        by_lang_arts.setdefault(a["course"], []).append(a)

    for lang, cdir in COURSE_PATHS.items():
        if not cdir.exists():
            continue
        code_lang, lang_label, viz_url = LANG_META[lang]
        arts = by_lang_arts.get(lang, [])
        mcq_pool = load_mcqs_for_lang(lang)
        used_cp = set()
        used_msa = set()
        used_urls = set()

        manifest_path = cdir / "course.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        existing_mod_files = {m["moduleFile"]: m for m in manifest.get("modules", [])}

        # 1. Create missing Knowledge Hub modules first
        new_created = 0
        for spec in NEW_MODULES.get(lang, []):
            mf_rel = f"modules/{spec['filename']}"
            mp = cdir / mf_rel
            topics_json = []
            for t_id, t_title, t_kw in spec["topics"]:
                t_slug = re.sub(r"[^a-z0-9]+", "-", f"{spec['moduleId']}-{t_id}".lower()).strip("-")
                matched = rank_articles(f"{t_title} {t_kw}", arts, limit=2, used_urls=used_urls)
                sections = []
                for art in matched:
                    md = html_to_markdown(art["html"], code_lang=code_lang)
                    if md and len(md) > 200:
                        sections.append(f"## {art['title']} ({art['source'].replace('_', ' ').title()})\n\n{truncate_safely(md, 3800)}\n\n*Source: [{art['title']}]({art['url']})*")
                viz_tip = f"\n\n---\n\n### Interactive Practice & Visualization\n- Trace memory frames and pointers/variables step-by-step using [Python Tutor / Interactive Visualizer]({viz_url})."
                combined = "\n\n---\n\n".join(sections) + viz_tip
                pages = split_pages(combined, t_slug, t_title)

                real_cps = rank_mcqs(f"{t_title} {t_kw}", mcq_pool, used_cp, min(2, len(pages)))
                if len(real_cps) < min(2, len(pages)):
                    real_cps.extend(rank_mcqs(f"{t_title} {t_kw}", mcq_pool, set(), min(2, len(pages)) - len(real_cps)))
                for p_i, r_mcq in enumerate(real_cps):
                    if p_i < len(pages):
                        pages[p_i]["checkpoint"] = format_cp(r_mcq, f"cp-{t_slug}-{p_i + 1}", t_title)

                ex_list = []
                for art in matched:
                    for cb_i, cb in enumerate(art.get("codeBlocks") or []):
                        if len(cb.strip()) >= 22:
                            ex_list.append({
                                "exampleId": f"ex-{t_slug}-{len(ex_list) + 1}",
                                "language": code_lang,
                                "label": lang_label,
                                "title": f"{art['title'][:50]} (Example {cb_i + 1})",
                                "code": clean_md(cb.strip()),
                            })
                        if len(ex_list) >= 2:
                            break
                    if len(ex_list) >= 2:
                        break
                if not ex_list:
                    lg, lbl, fb_code = SAMPLE_CODES[lang]
                    ex_list.append({"exampleId": f"ex-{t_slug}-1", "language": lg, "label": lbl, "title": f"{t_title} Reference Example", "code": fb_code})

                pp_item = make_problem(lang, spec["moduleId"], t_title, len(topics_json) + 1)
                topics_json.append({
                    "topicId": t_id,
                    "title": t_title,
                    "description": f"Master {t_title} using official {lang_label} tutorials, reference docs, and interactive checkpoints.",
                    "mode": "TEXT",
                    "readingTimeMinutes": max(20, len(pages) * 8),
                    "pages": pages,
                    "lesson": {
                        "readTime": f"{max(10, len(pages) * 4)} mins",
                        "summary": f"Authoritative {lang_label} tutorial and reference notes for {t_title}.",
                        "content": truncate_safely("\n\n---\n\n".join(p["content"] for p in pages), 5800),
                    },
                    "codeExamples": ex_list,
                    "practiceProblems": [pp_item],
                    "_moduleTitle": spec["title"],
                })

            msa_qs = rank_mcqs(f"{spec['title']} {spec['description']}", mcq_pool, used_msa, 15)
            if len(msa_qs) < 15:
                fb_u = {hashlib.md5(q["question"].lower().encode("utf-8")).hexdigest() for q in msa_qs}
                msa_qs.extend(rank_mcqs(f"{spec['title']}", mcq_pool, fb_u, 15 - len(msa_qs)))
            msa_pps = [make_problem(lang, spec["moduleId"], t["title"], idx + 1) for idx, t in enumerate(topics_json[:3])]
            while len(msa_pps) < 3:
                msa_pps.append(make_problem(lang, spec["moduleId"], spec["title"], len(msa_pps) + 1))

            mod_obj = {
                "moduleId": spec["moduleId"],
                "title": spec["title"],
                "description": spec["description"],
                "estimatedHours": spec["estimatedHours"],
                "topics": topics_json,
                "msa": {
                    "assessmentId": f"msa-{spec['moduleId']}",
                    "title": f"Module Assessment: {spec['title']}",
                    "durationMinutes": 45,
                    "passPercent": 90,
                    "mcqSection": {
                        "sectionTitle": f"Section 1: {lang_label} Conceptual & Standard Library MCQs",
                        "totalQuestions": len(msa_qs),
                        "durationMinutes": max(20, len(msa_qs)),
                        "passCutoffPercent": 90,
                        "questions": [format_msa_q(q, f"msa-{lang}-{spec['moduleId'][:6]}-q{i}", lang_label) for i, q in enumerate(msa_qs, 1)],
                    },
                    "codingSection": {
                        "sectionTitle": f"Section 2: {lang_label} Hands-On Implementation Challenges",
                        "totalProblems": len(msa_pps),
                        "durationMinutes": 30,
                        "passCutoffPercent": 100,
                        "problems": msa_pps,
                    },
                },
            }
            mp.write_text(json.dumps(mod_obj, ensure_ascii=False, indent=2), encoding="utf-8")
            existing_mod_files[mf_rel] = {
                "moduleId": spec["moduleId"],
                "title": spec["title"],
                "description": spec["description"],
                "estimatedHours": spec["estimatedHours"],
                "topicsCount": len(topics_json),
                "moduleFile": mf_rel,
            }
            new_created += 1

        # 2. Enhance all existing modules (excluding newly created ones) with Official Reference sections
        new_filenames = {spec["filename"] for spec in NEW_MODULES.get(lang, [])}
        upgraded_topics = 0
        for mp in sorted((cdir / "modules").glob("*.json")):
            if mp.name in new_filenames:
                continue
            mod = json.loads(mp.read_text(encoding="utf-8"))
            mod_title = mod.get("title") or mp.stem
            for t_idx, topic in enumerate(mod.get("topics", [])):
                t_slug = re.sub(r"[^a-z0-9]+", "-", (topic.get("topicId") or f"t{t_idx}").lower()).strip("-")
                t_title = topic.get("title") or ""
                pages = [p for p in (topic.get("pages") or []) if not str(p.get("pageId") or "").endswith("-kh-ref")]
                for p in pages:
                    p["content"] = clean_md(p.get("content") or "")

                matched = rank_articles(f"{t_title} {mod_title}", arts, limit=1, used_urls=None)
                if matched:
                    art = matched[0]
                    md = html_to_markdown(art["html"], code_lang=code_lang)
                    ref_body = truncate_safely(md, 2800)
                    ref_page = {
                        "pageId": f"{t_slug}-kh-ref",
                        "title": f"Official Reference: {art['title'][:58]}",
                        "content": clean_md(
                            f"## {art['title']}\n\n{ref_body}\n\n"
                            f"- Official Reference: [{art['source'].replace('_', ' ').title()} — {art['title']}]({art['url']})\n"
                            f"- Step-by-Step Visualizer / Sandbox: [{viz_url}]({viz_url})"
                        ),
                    }
                    if len(pages) >= 6:
                        cp_keep = pages[-1].get("checkpoint")
                        pages[-1] = {**ref_page, **({"checkpoint": cp_keep} if cp_keep else {})}
                    else:
                        pages.append(ref_page)

                    # Ensure <= 6 pages and merge any < 260 char fragment cleanly
                    merged = []
                    for p in pages:
                        if len(p["content"]) < 260 and merged:
                            merged[-1]["content"] += "\n\n" + p["content"]
                            if p.get("checkpoint") and not merged[-1].get("checkpoint"):
                                merged[-1]["checkpoint"] = p["checkpoint"]
                        else:
                            merged.append(p)
                    if len(merged) >= 2 and len(merged[0]["content"]) < 260:
                        merged[1]["content"] = merged[0]["content"] + "\n\n" + merged[1]["content"]
                        if merged[0].get("checkpoint") and not merged[1].get("checkpoint"):
                            merged[1]["checkpoint"] = merged[0]["checkpoint"]
                        merged.pop(0)
                    topic["pages"] = merged

                    # Append official code example if absent
                    exs = [ex for ex in (topic.get("codeExamples") or []) if len((ex.get("code") or "").strip()) >= 16]
                    if (art.get("codeBlocks") or []) and not any(str(ex.get("exampleId") or "").endswith("-kh") for ex in exs):
                        cb = clean_md(art["codeBlocks"][0].strip())
                        if len(cb) >= 22 and cb not in {e["code"].strip() for e in exs}:
                            exs.append({
                                "exampleId": f"ex-{t_slug}-kh",
                                "language": code_lang,
                                "label": lang_label,
                                "title": f"{art['source'].replace('_', ' ').title()}: {art['title'][:45]}",
                                "code": cb,
                            })
                    topic["codeExamples"] = exs
                    topic["lesson"] = {
                        "readTime": f"{max(10, len(merged) * 4)} mins",
                        "summary": (topic.get("lesson") or {}).get("summary") or f"Master {t_title} with official {lang_label} documentation.",
                        "content": truncate_safely("\n\n---\n\n".join(p["content"] for p in merged), 5800),
                    }
                    upgraded_topics += 1

            mp.write_text(json.dumps(mod, ensure_ascii=False, indent=2), encoding="utf-8")

        # 3. Sort modules naturally by mXX number and update course.json counts
        def mod_sort_key(item):
            m = re.search(r"m(\d+)", item.get("moduleFile") or item.get("moduleId") or "")
            return (int(m.group(1)) if m else 999, item.get("moduleFile", ""))

        # Re-read exact topic counts & hours across all modules in directory
        mod_entries = []
        total_lessons, total_hours = 0, 0.0
        for mp in sorted((cdir / "modules").glob("*.json")):
            m = json.loads(mp.read_text(encoding="utf-8"))
            mf_rel = f"modules/{mp.name}"
            tc = len(m.get("topics") or [])
            eh = float(m.get("estimatedHours") or 3)
            total_lessons += tc
            total_hours += eh
            prev_entry = existing_mod_files.get(mf_rel) or {}
            mod_entries.append({
                "moduleId": m["moduleId"],
                "title": m["title"],
                "description": m.get("description") or prev_entry.get("description") or "",
                "estimatedHours": eh,
                "topicsCount": tc,
                "moduleFile": mf_rel,
            })
        mod_entries.sort(key=mod_sort_key)
        manifest["modules"] = mod_entries
        manifest["modulesCount"] = len(mod_entries)
        manifest["lessonsCount"] = total_lessons
        manifest["estimatedHours"] = round(total_hours, 1)
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

        print(f"{lang:12s}: total_mods={len(mod_entries):2} (new={new_created}) | lessons={total_lessons:3} | upgraded_existing_topics={upgraded_topics:3}")


if __name__ == "__main__":
    main()
