"""
Enrich all 8 AI & Machine Learning courses under:
  unique/seed-seb/frontend/src/courses/data/catalog/07-ai-ml/

Courses covered:
  ai-fundamentals, ai-ml-mastery, computer-vision, deep-learning,
  generative-ai, llm-engineering, machine-learning, nlp

Preserves courseId, moduleId, topicId, real practiceProblems, and rich
ai-ml-mastery / deep-learning / machine-learning prose while upgrading thin
modules (NumPy, Pandas, Matplotlib, empty projects, and 5 scaffold tracks),
attaching local diagrams, Python/PyTorch code examples, real checkpoints,
and full 15-MCQ + coding MSAs (90% pass cutoff).
"""

import hashlib
import json
import re
from pathlib import Path
from bs4 import BeautifulSoup

from htmlToMarkdown import html_to_markdown

SCRIPT_PATH = Path(__file__).resolve()
CATALOG_AI_DIR = SCRIPT_PATH.parent.parent / "data" / "catalog" / "07-ai-ml"
SCRAPED_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\ai_scraped_data.json")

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

MOD_DOMAIN_HINTS = {
    "ai-fundamentals": [
        "artificial intelligence introduction intelligent agents problem formulation",
        "search algorithms bfs dfs a star heuristic minimax alpha beta",
        "knowledge representation propositional logic bayesian networks uncertainty",
        "machine learning supervised unsupervised reinforcement learning q learning",
        "ai ethics safety deployment capstone applications",
    ],
    "computer-vision": [
        "computer vision image representation pixels channels filtering opencv",
        "edge detection sobel canny features sift orb keypoints",
        "convolutional neural networks cnn pooling padding stride architectures",
        "object detection yolo rcnn semantic segmentation mask unet",
        "image generation vision transformers clip deployment capstone",
    ],
    "generative-ai": [
        "generative ai discriminative vs generative models probability latent space",
        "autoencoders vae variational inference gan generator discriminator",
        "diffusion models forward reverse denoising ddpm stable diffusion",
        "transformer autoregressive text generation sampling temperature top k top p",
        "multimodal generation evaluation safety rlhf alignment capstone",
    ],
    "llm-engineering": [
        "large language models transformers self attention positional encoding tokenization",
        "prompt engineering zero shot few shot chain of thought structured outputs",
        "retrieval augmented generation rag embeddings vector databases chunking",
        "fine tuning lora qlora peft instruction tuning dpo rlhf",
        "llm agents tool calling evaluation kv cache quantization deployment",
    ],
    "nlp": [
        "natural language processing text preprocessing tokenization stemming lemmatization",
        "text representation bag of words tfidf word2vec embeddings cosine similarity",
        "sequence models rnn lstm gru bidirectional attention mechanism",
        "transformers bert gpt masked language modeling fine tuning",
        "named entity recognition sentiment analysis machine translation summarization",
    ],
}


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
    return False


def is_stub_practice_problem(pp: dict) -> bool:
    pid = str(pp.get("problemId") or "")
    task = str(pp.get("task") or pp.get("description") or "")
    return "Implement the verified routine for" in task or bool(re.match(r"^p-(ai-fundamentals|computer-vision|generative-ai|llm-engineering|nlp)-", pid))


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
        "tags": [mcq.get("topic") or "AI & ML"],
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


def rank_articles_for_topic(query_text: str, articles: list, limit: int = 2, mod_idx: int = 0, prefer_course: str = "") -> list:
    kws = expand_keywords(query_text)
    generic = {"foundations", "environment", "setup", "core", "syntax", "data", "handling", "intermediate", "engineering", "patterns", "advanced", "architecture", "performance", "capstone", "project", "projects", "production", "deployment", "introduction", "module", "series", "part"}
    specific = kws - generic
    search_kws = specific if specific else kws

    scored = []
    for art in articles:
        target = f"{art.get('title', '')} {art.get('slug', '')}"
        sc = score_match(search_kws, target) * 3
        if prefer_course and art.get("course") == prefer_course:
            sc += 2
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
        pool = [a for a in articles if a.get("course") == prefer_course] or articles
        step = max(1, len(pool) // 6)
        start = (mod_idx * step) % len(pool)
        chosen = pool[start:start + limit] or pool[:limit]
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


def split_markdown_pages(md: str, topic_slug: str, title: str, max_pages: int = 4) -> list:
    sections = re.split(r"(?=\n## )", "\n" + md.strip())
    chunks = [s.strip() for s in sections if s.strip()]
    if not chunks:
        chunks = [f"## {title}\n\n{md.strip()}"]
    pages_txt, buf, blen = [], [], 0
    for ch in chunks:
        if buf and blen >= 900 and blen + len(ch) > 3100:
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
            if code and len(code.strip()) >= 18 and not re.match(r"^(Output|Result)\b", code.strip(), re.I):
                if any(tok in code for tok in ("import ", "def ", "np.", "pd.", "plt.", "torch.", "sklearn", "print(", "return", "=")):
                    blocks.append(code)
    if not blocks:
        for cb in art.get("codeBlocks", []):
            if cb and len(cb.strip()) >= 18 and not re.match(r"^(Output|Result)\b", cb.strip(), re.I):
                blocks.append(cb)
    art["_cleanCodeBlocks"] = blocks
    return blocks


def fallback_ai_code_example(topic_title: str, t_slug: str) -> dict:
    tl = topic_title.lower()
    if any(k in tl for k in ("attention", "transformer", "bert", "gpt", "token", "llm", "rag")):
        title, code = "Scaled Dot-Product Attention & Softmax", (
            "import numpy as np\n\ndef scaled_dot_product_attention(Q, K, V):\n"
            "    d_k = K.shape[-1]\n    scores = (Q @ K.T) / np.sqrt(d_k)\n"
            "    weights = np.exp(scores - np.max(scores, axis=-1, keepdims=True))\n"
            "    weights /= weights.sum(axis=-1, keepdims=True)\n    return weights @ V, weights\n"
        )
    elif any(k in tl for k in ("activation", "relu", "sigmoid", "backprop", "gradient", "loss", "neural")):
        title, code = "Activation & Numerical Gradient Step", (
            "import numpy as np\n\ndef relu(x):\n    return np.maximum(0.0, x)\n\n"
            "def sigmoid(x):\n    return 1.0 / (1.0 + np.exp(-np.clip(x, -40, 40)))\n\n"
            "def mse_loss(y_true, y_pred):\n    return float(np.mean((y_true - y_pred) ** 2))\n"
        )
    elif any(k in tl for k in ("cosine", "embedding", "similarity", "vector")):
        title, code = "Cosine Similarity for Embeddings", (
            "import numpy as np\n\ndef cosine_similarity(a, b):\n"
            "    denom = np.linalg.norm(a) * np.linalg.norm(b)\n"
            "    return float(np.dot(a, b) / denom) if denom > 0 else 0.0\n"
        )
    else:
        title, code = "Feature Standardization & Evaluation", (
            "import numpy as np\n\ndef zscore_normalize(X):\n"
            "    mean = X.mean(axis=0)\n    std = np.where(X.std(axis=0) == 0, 1.0, X.std(axis=0))\n"
            "    return (X - mean) / std\n"
        )
    return {
        "exampleId": f"ex-{t_slug}-1",
        "language": "python",
        "label": "Python",
        "title": f"{topic_title[:42]} — {title}",
        "code": code,
    }


def synthesize_ai_coding_problem(course: str, mod_title: str, mod_idx: int, theme_hint: str, prob_num: int) -> dict:
    pid = f"ai-{course[:5]}-m{mod_idx:02d}-c{prob_num}"
    label = course.replace("-", " ").title()
    focus = " ".join(theme_hint.split()[:5])
    if prob_num == 1:
        title = f"{label}: {mod_title[:38]} Tensor/Metric Routine"
        stmt = f"Implement a vectorized Python/NumPy function covering **{focus}** (`{mod_title}`), avoiding division-by-zero or numerical overflow."
    elif prob_num == 2:
        title = f"{label}: Preprocessing & Edge-Case Pipeline"
        stmt = f"Handle NaN/empty batches, feature scaling, or sequence padding cleanly for `{focus}` before feeding inputs into the model pipeline."
    else:
        title = f"{label}: Evaluation Metric & Loss Computation"
        stmt = f"Compute deterministic loss or validation metrics (accuracy, precision/recall, or MSE) for **{mod_title}** across arbitrary prediction batches."
    return {
        "problemId": pid,
        "questionId": pid,
        "title": title,
        "difficulty": ["Easy", "Medium", "Medium"][prob_num - 1],
        "description": stmt,
        "problemStatement": stmt,
        "constraints": ["Handle empty or zero-variance inputs safely without NaN outputs."],
        "inputFormat": "1D or 2D numerical arrays/lists matching sample test cases.",
        "outputFormat": "Normalized array or scalar floating-point metric rounded cleanly.",
        "starterCode": "import numpy as np\n\ndef solve(X):\n    return np.asarray(X, dtype=float)\n",
        "sampleTestCases": [
            {"input": "[1.0, 2.0, 3.0]", "output": "[-1.22, 0.0, 1.22]", "explanation": "Zero-mean unit-variance standardization."},
        ],
    }


def strip_markdown_summary(md: str, fallback: str) -> str:
    txt = re.sub(r"```[\s\S]*?```", "", md)
    txt = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", txt)
    txt = re.sub(r"^[#>*\-\d.\s]+", "", txt, flags=re.MULTILINE)
    txt = re.sub(r"\s+", " ", txt).strip()
    return (txt[:220] + "...") if len(txt) > 220 else (txt or f"Master core AI & Machine Learning workflows in {fallback}.")


def main():
    if not SCRAPED_JSON.exists():
        raise FileNotFoundError(f"Missing scraped AI bundle: {SCRAPED_JSON}")
    scraped = json.loads(SCRAPED_JSON.read_text(encoding="utf-8"))
    articles = scraped.get("articles", [])
    raw_mcqs = list(scraped.get("mcqs", []))

    # Gather valid existing checkpoints across 07-ai-ml into mcq_pool
    for mf in sorted(CATALOG_AI_DIR.glob("*/modules/m*.json")):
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
                        "topic": tp.get("title", "AI/ML"),
                    })

    mcq_pool, seen_q = [], set()
    for q in raw_mcqs:
        sig = hashlib.md5(q["question"].lower().encode("utf-8")).hexdigest()
        if sig not in seen_q:
            seen_q.add(sig)
            mcq_pool.append(q)

    used_cp_hashes = set()
    used_msa_hashes = set()

    for cdir in sorted(CATALOG_AI_DIR.iterdir()):
        if not cdir.is_dir():
            continue
        cname = cdir.name
        is_mastery = cname == "ai-ml-mastery"
        manifest = json.loads((cdir / "course.json").read_text(encoding="utf-8"))
        hints_list = MOD_DOMAIN_HINTS.get(cname, [])
        stats = {"mods": 0, "topics": 0, "enriched": 0, "fake_cps": 0, "ex_filled": 0, "msa_mcqs": 0, "msa_code": 0}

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
                matched_arts = rank_articles_for_topic(query_txt, articles, limit=2, mod_idx=mod_idx, prefer_course=cname)

                if cname in MOD_DOMAIN_HINTS or existing_total_len < 1400 or not cleaned_pages:
                    sections = []
                    for art in matched_arts:
                        md = html_to_markdown(art["html"], code_lang="python")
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
                                "title": f"{t_title[:65]} — Practical Notes",
                                "content": truncate_markdown_safely("\n\n".join(p["content"] for p in cleaned_pages), 2600),
                            })
                        cleaned_pages = new_pages
                        stats["enriched"] += 1
                else:
                    if len(cleaned_pages) == 1 and len(cleaned_pages[0]["content"]) > 3000:
                        cleaned_pages = split_markdown_pages(cleaned_pages[0]["content"], t_slug, t_title, max_pages=4)
                    if not has_img and matched_arts:
                        for art in matched_arts:
                            if art.get("images"):
                                md = html_to_markdown(art["html"], code_lang="python")
                                img_md = "\n\n".join(f"![{art['title']} Diagram]({src})" for src in art["images"][:2])
                                cleaned_pages.append({
                                    "pageId": f"{t_slug}-visual",
                                    "title": f"Visual Guide: {art['title'][:65]}",
                                    "content": f"## Reference Architecture & Theory: {art['title']}\n\n{img_md}\n\n{truncate_markdown_safely(md, 1800)}",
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
                    for art in matched_arts:
                        for cb_i, code in enumerate(extract_clean_code_blocks(art)[:2]):
                            added_ex.append({
                                "exampleId": f"ex-{t_slug}-{len(added_ex) + 1}",
                                "language": "python",
                                "label": "Python",
                                "title": f"{art['title'][:52]} (Example {cb_i + 1})",
                                "code": code,
                            })
                            if len(added_ex) >= 2:
                                break
                        if len(added_ex) >= 2:
                            break
                    if not added_ex:
                        added_ex.append(fallback_ai_code_example(t_title, t_slug))
                    topic["codeExamples"] = added_ex
                    stats["ex_filled"] += 1
                else:
                    topic["codeExamples"] = existing_ex

            # Module MSA (15 unique MCQs + up to 3 Python/ML coding challenges, 90% pass cutoff)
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
                "sectionTitle": "Section 1: AI/ML Conceptual & Mathematical MCQs",
                "totalQuestions": len(cur_msa_qs),
                "durationMinutes": max(20, len(cur_msa_qs)),
                "passCutoffPercent": 90,
                "questions": [format_msa_mcq(q, f"msa-{cname[:5]}-{stats['mods']:02d}-q{i}") for i, q in enumerate(cur_msa_qs, 1)],
            }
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
                    chosen_pps = [synthesize_ai_coding_problem(cname, mod_title, stats["mods"], domain_hint, k) for k in (1, 2, 3)]
                msa["codingSection"] = {
                    "sectionTitle": "Section 2: Hands-On ML & Python Implementation",
                    "totalProblems": len(chosen_pps),
                    "durationMinutes": 30,
                    "passCutoffPercent": 100,
                    "problems": chosen_pps,
                }
            stats["msa_code"] += len((msa.get("codingSection") or {}).get("problems") or [])

            mod["msa"] = msa
            mp.write_text(json.dumps(mod, ensure_ascii=False, indent=2), encoding="utf-8")

        print(f"{cname:20s} -> {stats}")


if __name__ == "__main__":
    main()
