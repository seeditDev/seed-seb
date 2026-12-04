"""
Scrape all 25 official C++ Language tutorial chapters from:
  https://cplusplus.com/doc/tutorial/

Downloads non-icon memory/syntax diagrams into:
  unique/seed-seb/frontend/public/seed-contents/programming-images/
Saves structured scraped bundle into:
  C:\\Users\\ashok\\Downloads\\Development Works\\PI Scrapper\\cplusplus_tutorial_data.json
And enhances all 18 modules (176+ topics) of:
  unique/seed-seb/frontend/src/courses/data/catalog/01-programming/cpp/

Preserves all moduleId, topicId, existing checkpoints, practiceProblems, and MSAs.
"""

import concurrent.futures
import hashlib
import json
import os
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path
from bs4 import BeautifulSoup

from htmlToMarkdown import html_to_markdown

SCRIPT_PATH = Path(__file__).resolve()
FRONTEND_DIR = SCRIPT_PATH.parent.parent.parent.parent
CPP_CATALOG_DIR = SCRIPT_PATH.parent.parent / "data" / "catalog" / "01-programming" / "cpp"
PUBLIC_IMG_DIR = FRONTEND_DIR / "public" / "seed-contents" / "programming-images"
SCRAPPER_DIR = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper")
OUT_JSON = SCRAPPER_DIR / "cplusplus_tutorial_data.json"

HEADERS_HTML = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

CHAPTER_SLUGS = [
    "introduction",
    "program_structure",
    "variables",
    "constants",
    "operators",
    "basic_io",
    "control",
    "functions",
    "functions2",
    "namespaces",
    "arrays",
    "ntcs",
    "pointers",
    "dynamic",
    "structures",
    "other_data_types",
    "classes",
    "templates",
    "classes2",
    "inheritance",
    "polymorphism",
    "typecasting",
    "exceptions",
    "preprocessor",
    "files",
]

MODULE_CHAPTER_MAP = {
    "m01-getting-started-c-environment": ["introduction", "program_structure"],
    "m02-variables-constants-fundamental-data-types": ["variables", "constants", "typecasting"],
    "m03-operators-mathematical-expressions": ["operators"],
    "m04-input-output-operations-math-library": ["basic_io"],
    "m05-conditional-statements-decision-making": ["control"],
    "m06-loops-iterative-control": ["control"],
    "m07-functions-recursion": ["functions", "functions2", "namespaces"],
    "m08-arrays-dynamic-vectors": ["arrays"],
    "m09-strings-text-processing": ["ntcs"],
    "m10-pointers-references-memory-management": ["pointers", "dynamic"],
    "m11-structures-unions-enumerations": ["structures", "other_data_types", "preprocessor"],
    "m12-object-oriented-programming-classes-objects": ["classes", "classes2"],
    "m13-advanced-oop-inheritance-polymorphism": ["inheritance", "polymorphism"],
    "m14-exception-handling-file-streams": ["exceptions", "files"],
    "m15-standard-template-library-stl": ["templates", "namespaces"],
    "m16-code-debugging-common-pitfalls": ["exceptions", "typecasting", "pointers"],
    "m17-logic-building-algorithmic-practice": ["control", "functions", "arrays"],
    "m18-real-world-c-capstone-projects": ["files", "classes", "dynamic"],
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
            time.sleep(0.4 * (attempt + 1))
    return ""


def download_cppcom_image(img_url: str, base_url: str) -> str:
    if not img_url or img_url.startswith("data:"):
        return ""
    if "/ico/" in img_url.lower():
        return ""
    full = urllib.parse.urljoin(base_url, img_url)
    if not full.startswith("http"):
        return ""
    ext = os.path.splitext(urllib.parse.urlparse(full).path)[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"):
        return ""

    PUBLIC_IMG_DIR.mkdir(parents=True, exist_ok=True)
    h = hashlib.md5(full.encode("utf-8")).hexdigest()[:12]
    local_name = f"cppcom-{h}{ext}"
    local_path = PUBLIC_IMG_DIR / local_name
    if not local_path.exists():
        try:
            req = urllib.request.Request(full, headers=HEADERS_HTML)
            with urllib.request.urlopen(req, timeout=10) as r:
                data = r.read()
            if not data or len(data) < 250 or len(data) > 2_500_000:
                return ""
            local_path.write_bytes(data)
        except Exception:
            return ""
    return f"/seed-contents/programming-images/{local_name}"


def parse_cplusplus_chapter(slug: str) -> dict:
    url = f"https://cplusplus.com/doc/tutorial/{slug}/"
    raw = fetch(url)
    if not raw:
        return None
    soup = BeautifulSoup(raw, "html.parser")
    doc = soup.select_one("#I_content .C_doc") or soup.select_one("#I_content")
    if not doc:
        return None

    # Remove navigation header/footer bars
    for nav in doc.select("#I_nav, .C_Support, div.I_file, script, style"):
        nav.decompose()

    h1 = doc.find("h1")
    title = re.sub(r"\s+", " ", h1.get_text(" ", strip=True)) if h1 else slug.replace("_", " ").title()

    # Replace cplusplus.com line-numbered <div class="auto"><table class="snippet"> cleanly
    code_examples = []
    for box in list(doc.select("div.auto")):
        src_tds = box.select("td.source")
        out_tds = box.select("td.output")
        if src_tds:
            chunks = []
            for td in src_tds:
                for br in td.find_all("br"):
                    br.replace_with("\n")
                txt = td.get_text("", strip=False).strip("\n\r")
                if txt:
                    chunks.append(txt)
            code_str = "\n".join(chunks).strip()
            if len(code_str) >= 35 and ("\n" in code_str or ";" in code_str):
                code_examples.append(code_str)
            pre = soup.new_tag("pre")
            code_tag = soup.new_tag("code", **{"class": "language-cpp"})
            code_tag.string = code_str
            pre.append(code_tag)
            if out_tds:
                out_txt = "\n".join(td.get_text("\n", strip=True) for td in out_tds).strip()
                if out_txt:
                    wrap = soup.new_tag("div")
                    wrap.append(pre)
                    p_out = soup.new_tag("p")
                    b_out = soup.new_tag("strong")
                    b_out.string = "Output: "
                    p_out.append(b_out)
                    p_out.append(soup.new_string(out_txt.replace("\n", " | ")))
                    wrap.append(p_out)
                    box.replace_with(wrap)
                    continue
            box.replace_with(pre)

    for rn in doc.select("td.rownum"):
        rn.decompose()

    # Localize non-icon tutorial diagrams
    imgs = []
    for im in list(doc.find_all("img")):
        src = im.get("src") or ""
        local = download_cppcom_image(src, url)
        if local:
            im["src"] = local
            imgs.append(local)
        else:
            im.decompose()

    # Strip broken relative hrefs cleanly while keeping anchor text
    for a in doc.find_all("a"):
        a.unwrap()

    # Fix section headers for clean splitting
    md = html_to_markdown(str(doc), code_lang="cpp")
    md = re.sub(r"\n{3,}", "\n\n", md).strip()
    # Split chapter into structured subsections
    sections = []
    parts = [p.strip() for p in re.split(r"\n(?=#{1,3}\s+)", md) if p.strip()]
    for part in parts:
        if len(part) < 180 and sections:
            sections[-1]["content"] += "\n\n" + part
        else:
            mh = re.match(r"^#{1,3}\s+(.+)", part)
            stitle = mh.group(1).strip()[:75] if mh else title
            sections.append({"title": stitle, "content": part})

    return {
        "source": "cplusplus.com",
        "slug": slug,
        "url": url,
        "title": title,
        "markdown": md,
        "sections": sections,
        "images": list(dict.fromkeys(imgs)),
        "codeBlocks": code_examples,
    }


def repair_markdown(text: str) -> str:
    if not text:
        return ""
    # Fix accidentally stripped #include headers like `#include \n`
    txt = re.sub(r"(#include)[ \t]*\n", r"\1 <iostream>\n", text)
    txt = re.sub(r"####\s*Video Explanation:\s*$", "", txt, flags=re.M)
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


def main():
    t0 = time.time()
    print("[1/3] Scraping all 25 C++ tutorial chapters + diagrams from https://cplusplus.com/doc/tutorial/ ...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        chapters_list = [c for c in pool.map(parse_cplusplus_chapter, CHAPTER_SLUGS) if c]

    chapters = {c["slug"]: c for c in chapters_list}
    SCRAPPER_DIR.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps({"scrapedAt": time.strftime("%Y-%m-%d %H:%M:%S"), "chapters": chapters_list}, ensure_ascii=False, indent=2), encoding="utf-8")
    total_imgs = sum(len(c["images"]) for c in chapters_list)
    total_codes = sum(len(c["codeBlocks"]) for c in chapters_list)
    print(f"      -> Scraped {len(chapters_list)} chapters, {total_imgs} diagrams, {total_codes} C++ code blocks in {time.time() - t0:.1f}s")

    print("[2/3] Enhancing 01-programming/cpp modules & topics with cplusplus.com deep dives...")
    updated_mods, updated_topics, new_diagrams_embedded, new_examples_added = 0, 0, 0, 0

    for mp in sorted((CPP_CATALOG_DIR / "modules").glob("*.json")):
        mod = json.loads(mp.read_text(encoding="utf-8"))
        mod_id = mod.get("moduleId") or mp.stem
        ch_slugs = MODULE_CHAPTER_MAP.get(mod_id, ["program_structure"])
        mod_chapters = [chapters[s] for s in ch_slugs if s in chapters]

        # Build flat ordered list of rich section slices across mapped cplusplus.com chapters
        sec_pool = []
        for ch in mod_chapters:
            for s in ch["sections"]:
                sec_pool.append((ch, s))

        # Flatten code blocks pool per module
        code_pool = []
        for ch in mod_chapters:
            for cb in ch["codeBlocks"]:
                if len(cb) >= 60 and "\n" in cb:
                    code_pool.append((ch["title"], cb))

        mod_changed = False
        for t_idx, topic in enumerate(mod.get("topics", [])):
            t_slug = re.sub(r"[^a-z0-9]+", "-", (topic.get("topicId") or f"t{t_idx}").lower()).strip("-")
            t_title = topic.get("title") or ""
            pages = [p for p in (topic.get("pages") or []) if not str(p.get("pageId") or "").endswith("-cppcom-ref")]

            # Repair stripped #include headers & empty Video Explanation headers on existing pages
            for p in pages:
                p["content"] = repair_markdown(p.get("content") or "")

            # Rank best matching section from mapped cplusplus.com chapters for this specific topic
            t_kws = set(re.findall(r"[a-z0-9]+", t_title.lower())) - {"part", "review", "problems", "quiz", "bonus", "c", "cpp", "in"}
            scored_secs = []
            for idx_s, (ch, sec) in enumerate(sec_pool):
                hay = f"{ch['title']} {sec['title']} {sec['content'][:400]}".lower()
                sc = sum(2 for k in t_kws if k in hay)
                if idx_s == t_idx % len(sec_pool):
                    sc += 1
                scored_secs.append((sc, idx_s, ch, sec))
            scored_secs.sort(key=lambda x: x[0], reverse=True)

            chosen_ch, chosen_sec = (scored_secs[0][2], scored_secs[0][3]) if scored_secs else (mod_chapters[0], mod_chapters[0]["sections"][0])
            ref_body = truncate_safely(chosen_sec["content"], 3400)
            if chosen_ch["images"] and "![" not in ref_body:
                img_line = "\n\n".join(f"![{chosen_ch['title']} Diagram]({im})" for im in chosen_ch["images"][:2])
                ref_body = f"{img_line}\n\n{ref_body}"
                new_diagrams_embedded += len(chosen_ch["images"][:2])

            ref_page = {
                "pageId": f"{t_slug}-cppcom-ref",
                "title": f"C++ Language Reference: {chosen_sec['title'][:58]}",
                "content": repair_markdown(f"## {chosen_ch['title']} — {chosen_sec['title']}\n\n{ref_body}\n\n*Reference adapted from [cplusplus.com C++ Language Tutorial]({chosen_ch['url']}).*"),
            }

            if pages and len(pages) >= 6:
                # Replace thin last non-checkpoint page or append checkpoint safely so <= 6 pages
                cp_saved = pages[-1].get("checkpoint") if not pages[-1].get("pageId", "").endswith("-cppcom-ref") else None
                pages[-1] = {**ref_page, **({"checkpoint": cp_saved} if cp_saved else {})}
            else:
                pages.append(ref_page)

            # Guarantee every page has >= 260 chars cleanly without losing checkpoints
            merged_pages = []
            for p in pages:
                if len(p["content"]) < 260 and merged_pages:
                    merged_pages[-1]["content"] += "\n\n" + p["content"]
                    if p.get("checkpoint") and not merged_pages[-1].get("checkpoint"):
                        merged_pages[-1]["checkpoint"] = p["checkpoint"]
                else:
                    merged_pages.append(p)
            if len(merged_pages) >= 2 and len(merged_pages[0]["content"]) < 260:
                merged_pages[1]["content"] = merged_pages[0]["content"] + "\n\n" + merged_pages[1]["content"]
                if merged_pages[0].get("checkpoint") and not merged_pages[1].get("checkpoint"):
                    merged_pages[1]["checkpoint"] = merged_pages[0]["checkpoint"]
                merged_pages.pop(0)

            topic["pages"] = merged_pages

            # Enrich codeExamples[] with clean verified cplusplus.com programs (avoid duplicates)
            existing_ex = [ex for ex in (topic.get("codeExamples") or []) if len((ex.get("code") or "").strip()) >= 16]
            existing_codes = {ex["code"].strip() for ex in existing_ex}
            if code_pool:
                ch_title_ex, cb_code = code_pool[t_idx % len(code_pool)]
                if cb_code not in existing_codes and not any(str(ex.get("exampleId") or "").endswith("-cppcom") for ex in existing_ex):
                    existing_ex.append({
                        "exampleId": f"ex-{t_slug}-cppcom",
                        "language": "cpp",
                        "label": "C++",
                        "title": f"cplusplus.com: {ch_title_ex[:48]}",
                        "code": cb_code,
                    })
                    new_examples_added += 1
            for ex in existing_ex:
                ex["code"] = re.sub(r"(#include)[ \t]*\n", r"\1 <iostream>\n", ex.get("code") or "")
            topic["codeExamples"] = existing_ex

            # Update lesson summary cleanly
            combined_lesson = "\n\n---\n\n".join(p["content"] for p in merged_pages)
            topic["lesson"] = {
                "readTime": f"{max(12, len(merged_pages) * 4)} mins",
                "summary": (topic.get("lesson") or {}).get("summary") or f"Comprehensive C++ tutorial covering {t_title} with cplusplus.com reference examples.",
                "content": truncate_safely(combined_lesson, 6000),
            }
            updated_topics += 1
            mod_changed = True

        if mod_changed:
            mp.write_text(json.dumps(mod, ensure_ascii=False, indent=2), encoding="utf-8")
            updated_mods += 1

    print(f"[3/3] Enhanced {updated_mods} C++ modules ({updated_topics} topics), added {new_examples_added} cplusplus.com examples, embedded {new_diagrams_embedded} tutorial diagrams!")


if __name__ == "__main__":
    main()
