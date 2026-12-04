"""
Enrich all 7 Computer Science courses under:
  unique/seed-seb/frontend/src/courses/data/catalog/05-computer-science/

Courses covered:
  compiler-design, computer-architecture, computer-networks, dbms,
  electronics-hardware, operating-systems, software-engineering

Preserves courseId, moduleId, topicId, and real practiceProblems IDs while
upgrading lesson depth, diagrams, codeExamples[], checkpoints, and complete
15-MCQ + coding MSAs (90% pass cutoff).
"""

import hashlib
import json
import re
from pathlib import Path
from bs4 import BeautifulSoup

from htmlToMarkdown import html_to_markdown

SCRIPT_PATH = Path(__file__).resolve()
CATALOG_CS_DIR = SCRIPT_PATH.parent.parent / "data" / "catalog" / "05-computer-science"
SCRAPED_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\cs_scraped_data.json")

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
    "rearrange the following steps",
)

IMG_CODECHEF_RE = re.compile(r"!\[[^\]]*\]\(https?://(?:[a-z0-9-]+\.)*codechef\.com[^)]*\)", re.I)
CODECHEF_URL_RE = re.compile(r"\[([^\]]*)\]\(https?://(?:[a-z0-9-]+\.)*codechef\.com[^)]*\)", re.I)
RAW_CODECHEF_RE = re.compile(r"https?://(?:[a-z0-9-]+\.)*codechef\.com[^\s)]*", re.I)

LANG_LABELS = {
    "c": "C",
    "cpp": "C++",
    "python": "Python",
    "sql": "SQL",
    "bash": "Shell / CLI",
}

DEFAULT_COURSE_LANG = {
    "compiler-design": "c",
    "computer-architecture": "c",
    "computer-networks": "python",
    "dbms": "sql",
    "electronics-hardware": "c",
    "operating-systems": "c",
    "software-engineering": "python",
}

MCQ_AFFINITY = {
    "compiler-design": ["compiler-design", "computer-architecture"],
    "computer-architecture": ["computer-architecture", "electronics-hardware", "operating-systems"],
    "computer-networks": ["computer-networks", "operating-systems"],
    "dbms": ["dbms"],
    "electronics-hardware": ["electronics-hardware", "computer-architecture"],
    "operating-systems": ["operating-systems", "computer-architecture"],
    "software-engineering": ["software-engineering", "dbms"],
}

MOD_DOMAIN_HINTS = {
    "compiler-design": [
        "compiler phases lexical analysis tokenizer finite automata",
        "syntax analysis parsing cfg ll lr slr parser",
        "syntax directed translation type checking intermediate code ast",
        "runtime environment symbol table code optimization loop",
        "code generation register allocation peephole capstone",
    ],
    "computer-architecture": [
        "computer organization von neumann instruction cycle registers",
        "arithmetic logic alu binary addition booths pipelining hazards",
        "memory hierarchy cache mapping virtual memory tlb",
        "control unit microprogrammed hardwired risc cisc",
        "io organization dma interrupts parallel multiprocessor",
    ],
    "computer-networks": [
        "osi model tcp ip network topologies physical layer",
        "data link layer framing error detection crc mac csma ethernet",
        "network layer ip addressing subnetting routing ospf bgp",
        "transport layer tcp udp congestion control flow control",
        "application layer http dns smtp tls security firewall",
    ],
    "dbms": [
        "dbms architecture schema data independence er model",
        "relational model keys relational algebra sql queries",
        "functional dependencies normalization 1nf 2nf 3nf bcnf",
        "indexing b+ tree hashing transaction acid concurrency lock",
        "recovery log two phase commit query optimization",
    ],
    "software-engineering": [
        "sdlc waterfall agile scrum software process models",
        "requirements engineering srs uml use case modeling",
        "software design cohesion coupling modular architecture",
        "software testing unit integration black box white box regression",
        "maintenance metrics risk management cocomo devops",
    ],
}


def detect_cs_lang(code: str, fallback: str = "c") -> str:
    c = code.strip()
    if re.search(r"\b(SELECT|CREATE TABLE|INSERT INTO|UPDATE|JOIN|GROUP BY)\b", c, re.I):
        return "sql"
    if re.search(r"(^|\n)\s*(def\s+|import\s+socket|print\()", c):
        return "python"
    if "#include" in c or "printf" in c or "malloc" in c or "void setup" in c:
        return "cpp" if ("iostream" in c or "cout" in c or "vector<" in c) else "c"
    return fallback


def expand_keywords(text: str) -> set:
    return set(re.findall(r"[a-z0-9+#_-]+", text.lower()))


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
    if len(code) < 18:
        return True
    if "Write your" in code or "Implement your" in code or "placeholder" in code.lower():
        return True
    if not any(tok in code for tok in (";", "{", "def ", "print(", "class ", "return", "for ", "while ", "#include", "SELECT", "CREATE", "import ", "=")):
        return True
    return False


def is_stub_practice_problem(pp: dict) -> bool:
    pid = str(pp.get("problemId") or "")
    task = str(pp.get("task") or pp.get("description") or "")
    if "Implement the verified routine for" in task:
        return True
    if re.match(r"^p-(compiler-design|computer-architecture|computer-networks|dbms|software-engineering)-", pid):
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
        "tags": [mcq.get("topic") or "Computer Science"],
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
    generic = {"foundations", "environment", "setup", "core", "syntax", "data", "handling", "intermediate", "engineering", "patterns", "advanced", "architecture", "performance", "capstone", "project", "production", "deployment", "module", "series", "part"}
    specific = kws - generic
    search_kws = specific if specific else kws

    scored = []
    for art in articles:
        target = f"{art.get('title', '')} {art.get('slug', '')}"
        sc = score_match(search_kws, target) * 3
        if art.get("images"):
            sc += 1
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
    code_tokens = (";", "{", "def ", "print(", "class ", "return", "for ", "while ", "#include", "SELECT", "CREATE", "import ", "=")
    if raw_html:
        soup = BeautifulSoup(raw_html, "html.parser")
        for pre in soup.find_all("pre"):
            for br in pre.find_all("br"):
                br.replace_with("\n")
            code = pre.get_text("", strip=False).strip("\n\r")
            if code and len(code.strip()) >= 18 and not re.match(r"^(Output|Result|Input)\b", code.strip(), re.I):
                if any(tok in code for tok in code_tokens):
                    blocks.append(code)
    if not blocks:
        for cb in art.get("codeBlocks", []):
            if cb and len(cb.strip()) >= 18 and not re.match(r"^(Output|Result|Input)\b", cb.strip(), re.I):
                if any(tok in cb for tok in code_tokens):
                    blocks.append(cb)
    art["_cleanCodeBlocks"] = blocks
    return blocks


def fallback_code_example(course: str, topic_title: str, t_slug: str) -> dict:
    """Provide domain-accurate worked code/simulation example when theory articles contain diagrams without <pre> blocks."""
    templates = {
        "compiler-design": ("c", "Lexical Token Scanner Simulation", "#include <stdio.h>\n#include <ctype.h>\n#include <string.h>\n\nvoid tokenize(const char *src) {\n    for (int i = 0; src[i]; i++) {\n        if (isspace((unsigned char)src[i])) continue;\n        if (isalpha((unsigned char)src[i])) printf(\"IDENT:%c\\n\", src[i]);\n        else if (isdigit((unsigned char)src[i])) printf(\"NUM:%c\\n\", src[i]);\n        else printf(\"OP:%c\\n\", src[i]);\n    }\n}\nint main(void) { tokenize(\"x = a + 5;\"); return 0; }\n"),
        "computer-architecture": ("c", "Cache Direct-Mapped Address Breakdown", "#include <stdio.h>\n\nint main(void) {\n    unsigned int addr = 0x1A3C;\n    unsigned int offset = addr & 0xF;\n    unsigned int index = (addr >> 4) & 0x3F;\n    unsigned int tag = addr >> 10;\n    printf(\"Tag=0x%X Index=%u Offset=%u\\n\", tag, index, offset);\n    return 0;\n}\n"),
        "computer-networks": ("python", "CIDR Subnet Mask & Network Address Utility", "def network_info(ip_str: str, prefix: int):\n    octets = [int(x) for x in ip_str.split('.')]\n    ip_int = (octets[0] << 24) | (octets[1] << 16) | (octets[2] << 8) | octets[3]\n    mask = (0xFFFFFFFF << (32 - prefix)) & 0xFFFFFFFF\n    net = ip_int & mask\n    hosts = (1 << (32 - prefix)) - 2 if prefix < 31 else 0\n    return net, hosts\n\nprint(network_info('192.168.10.45', 24))\n"),
        "electronics-hardware": ("c", "GPIO Digital Filter & PWM Duty Cycle", "#include <stdint.h>\n#include <stdbool.h>\n\nbool debounce_button(uint8_t sample_history) {\n    return sample_history == 0xFF;\n}\n\nuint16_t pwm_duty_ticks(uint16_t period_ticks, uint8_t percent) {\n    return (uint16_t)((period_ticks * (uint32_t)percent) / 100U);\n}\n"),
        "software-engineering": ("python", "Cyclomatic Complexity & Test Guard", "def classify_grade(score: int) -> str:\n    if score < 0 or score > 100:\n        raise ValueError('Score out of range')\n    if score >= 90:\n        return 'A'\n    if score >= 75:\n        return 'B'\n    return 'C'\n"),
    }
    lang, ex_title, code = templates.get(course, templates["operating-systems"] if course == "operating-systems" else (
        "c", f"{topic_title[:45]} Routine", "#include <stdio.h>\nint main(void) { printf(\"Simulation ready\\n\"); return 0; }\n"
    ))
    return {
        "exampleId": f"ex-{t_slug}-1",
        "language": lang,
        "label": LANG_LABELS.get(lang, "C"),
        "title": f"{topic_title[:45]} — {ex_title}",
        "code": code,
    }


def strip_markdown_summary(md: str, fallback: str) -> str:
    txt = re.sub(r"```[\s\S]*?```", "", md)
    txt = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", txt)
    txt = re.sub(r"^[#>*\-\d.\s]+", "", txt, flags=re.MULTILINE)
    txt = re.sub(r"\s+", " ", txt).strip()
    return (txt[:220] + "...") if len(txt) > 220 else (txt or f"Master core principles in {fallback}.")


def synthesize_cs_coding_problem(course: str, mod_title: str, mod_idx: int, theme_hint: str, prob_num: int) -> dict:
    pid = f"cs-{course[:5]}-m{mod_idx:02d}-c{prob_num}"
    label = course.replace("-", " ").title()
    focus = " ".join(theme_hint.split()[:5])
    if prob_num == 1:
        title = f"{label}: {mod_title[:42]} Simulation"
        stmt = f"Implement a clean deterministic simulation or calculation module for **{focus}** (`{mod_title}`) in {label}, handling boundary inputs cleanly."
    elif prob_num == 2:
        title = f"{label}: State & Edge-Case Verification"
        stmt = f"Validate state transitions and constraint checks for `{focus}` so invalid frames/schedules/states are detected before execution."
    else:
        title = f"{label}: Throughput & Latency Optimization"
        stmt = f"Optimize a core {label} algorithm in **{mod_title}** to minimize overhead and guarantee deterministic O(N log N) or O(N) performance."
    lang = DEFAULT_COURSE_LANG.get(course, "c")
    starter = (
        "# Implement your solution below\ndef solve(data):\n    return data\n"
        if lang == "python"
        else ("-- Write your SQL schema/query\nSELECT 1;\n" if lang == "sql" else "#include <stdio.h>\nint main(void) { return 0; }\n")
    )
    return {
        "problemId": pid,
        "questionId": pid,
        "title": title,
        "difficulty": ["Easy", "Medium", "Medium"][prob_num - 1],
        "description": stmt,
        "problemStatement": stmt,
        "constraints": ["1 <= N <= 10^5", "Handle empty and boundary inputs cleanly."],
        "inputFormat": "Structured parameters matching the module exercise specification.",
        "outputFormat": "Computed metrics, sequence, or status flag printed cleanly.",
        "starterCode": starter,
        "sampleTestCases": [
            {"input": "N=4", "output": "OK", "explanation": "Processes baseline case within constraints."},
        ],
    }


def main():
    if not SCRAPED_JSON.exists():
        raise FileNotFoundError(f"Missing scraped CS bundle: {SCRAPED_JSON}")
    scraped = json.loads(SCRAPED_JSON.read_text(encoding="utf-8"))
    all_articles = scraped.get("articles", {})
    all_mcqs = scraped.get("mcqs", {})

    used_cp_hashes = set()
    used_msa_hashes = set()

    for cdir in sorted(CATALOG_CS_DIR.iterdir()):
        if not cdir.is_dir():
            continue
        cname = cdir.name
        default_lang = DEFAULT_COURSE_LANG.get(cname, "c")
        course_arts = list(all_articles.get(cname, []))
        # Add computer-architecture articles as secondary reference for electronics-hardware & compiler-design
        if cname == "electronics-hardware":
            course_arts.extend(all_articles.get("computer-architecture", [])[:15])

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
                matched_arts = rank_articles_for_topic(query_txt, course_arts, limit=2, mod_idx=mod_idx)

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
                                "title": f"{t_title[:65]} — Worked Notes",
                                "content": truncate_markdown_safely("\n\n".join(p["content"] for p in cleaned_pages), 2600),
                            })
                        cleaned_pages = new_pages
                        stats["enriched"] += 1
                elif not has_img and matched_arts:
                    # Append visual architecture/circuit diagram card cleanly (e.g. electronics-hardware / OS)
                    for art in matched_arts:
                        if art.get("images"):
                            md = html_to_markdown(art["html"], code_lang=default_lang)
                            img_md = "\n\n".join(f"![{art['title']} Diagram]({src})" for src in art["images"][:2])
                            cleaned_pages.append({
                                "pageId": f"{t_slug}-visual",
                                "title": f"Visual Guide: {art['title'][:70]}",
                                "content": f"## Reference Diagram & Theory: {art['title']}\n\n{img_md}\n\n{truncate_markdown_safely(md, 1800)}",
                            })
                            stats["enriched"] += 1
                            break

                # Ensure every long single-page electronics topic still gets structured cleanly & has >=1 real checkpoint
                if len(cleaned_pages) == 1 and len(cleaned_pages[0]["content"]) > 2600:
                    split_p = split_markdown_pages(cleaned_pages[0]["content"], t_slug, t_title)
                    if len(split_p) >= 2:
                        if cleaned_pages[0].get("checkpoint"):
                            split_p[0]["checkpoint"] = cleaned_pages[0]["checkpoint"]
                        cleaned_pages = split_p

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
                            d_lang = detect_cs_lang(code, fallback=default_lang)
                            added_ex.append({
                                "exampleId": f"ex-{t_slug}-{len(added_ex) + 1}",
                                "language": d_lang,
                                "label": LANG_LABELS.get(d_lang, "C"),
                                "title": f"{art['title'][:55]} (Example {cb_i + 1})",
                                "code": code,
                            })
                            if len(added_ex) >= 2:
                                break
                        if len(added_ex) >= 2:
                            break
                    if not added_ex:
                        added_ex.append(fallback_code_example(cname, t_title, t_slug))
                    topic["codeExamples"] = added_ex
                    stats["ex_filled"] += 1
                else:
                    topic["codeExamples"] = existing_ex

            # Module MSA (15 unique MCQs + 3 hands-on challenges, 90% pass cutoff)
            msa = mod.get("msa") or {}
            mod_id_part = mod.get("moduleId") or f"m{stats['mods']:02d}"
            msa["assessmentId"] = msa.get("assessmentId") or f"msa-{mod_id_part}"
            msa["title"] = msa.get("title") or f"Module Assessment: {mod_title}"
            msa["durationMinutes"] = 45
            msa["passPercent"] = 90

            mcq_sec = msa.get("mcqSection") or {
                "sectionTitle": "Section 1: Core Computer Science MCQs",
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
                    cur_msa_qs.append(format_msa_mcq(amcq, f"msa-{cname[:5]}-{stats['mods']:02d}-q{idx_add}"))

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
                if not chosen_pps:
                    chosen_pps = [synthesize_cs_coding_problem(cname, mod_title, stats["mods"], domain_hint, k) for k in (1, 2, 3)]
                msa["codingSection"] = {
                    "sectionTitle": "Section 2: Hands-On Systems & Design Challenges",
                    "totalProblems": len(chosen_pps),
                    "durationMinutes": 30,
                    "passCutoffPercent": 100,
                    "problems": chosen_pps,
                }
            stats["msa_code"] += len((msa.get("codingSection") or {}).get("problems") or [])

            mod["msa"] = msa
            mp.write_text(json.dumps(mod, ensure_ascii=False, indent=2), encoding="utf-8")

        print(f"{cname:22s} -> {stats}")


if __name__ == "__main__":
    main()
