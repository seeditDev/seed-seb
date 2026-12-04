"""
Multi-site Knowledge Hub scraper for C, C++, Java, Python, JavaScript, and SQL
pulling official documentation and structured learning guides from:
  - C:          W3Schools C + cppreference C
  - C++:        LearnCpp + cppreference C++
  - Java:       Oracle Java Tutorials + W3Schools Java (with Dev.java guide links)
  - Python:     W3Schools Python + Python Official Docs (docs.python.org/3/tutorial/)
  - JavaScript: JavaScript.info + MDN JavaScript Guide
  - SQL:        SQLBolt + PostgreSQL Official Docs

Outputs:
  - Downloaded diagrams    -> unique/seed-seb/frontend/public/seed-contents/knowledge-hub-images/
  - Structured JSON bundle -> C:\\Users\\ashok\\Downloads\\Development Works\\PI Scrapper\\knowledge_hub_scraped_data.json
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
PUBLIC_IMG_DIR = FRONTEND_DIR / "public" / "seed-contents" / "knowledge-hub-images"
SCRAPPER_DIR = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper")
OUT_JSON = SCRAPPER_DIR / "knowledge_hub_scraped_data.json"

HEADERS_HTML = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

SKIP_IMG_TOKENS = (
    "logo", "favicon", "facebook", "twitter", "linkedin", "whatsapp", "instagram",
    "youtube", "avatar", "author", "banner", "promo", "badge", "btn", "icon",
    "spinner", "pixel", "share", "arrow", "appstore", "playstore", "/ads/", "_ads", "-ads",
    "advert", "subscribe", "telegram", "discord", "w3logo", "oracle_logo", "patreon",
)

TARGETS = [
    # --- C (W3Schools C + cppreference C) ---
    ("c", "w3schools", "https://www.w3schools.com/c/c_intro.php", "div#main"),
    ("c", "w3schools", "https://www.w3schools.com/c/c_syntax.php", "div#main"),
    ("c", "w3schools", "https://www.w3schools.com/c/c_variables.php", "div#main"),
    ("c", "w3schools", "https://www.w3schools.com/c/c_data_types.php", "div#main"),
    ("c", "w3schools", "https://www.w3schools.com/c/c_operators.php", "div#main"),
    ("c", "w3schools", "https://www.w3schools.com/c/c_conditions.php", "div#main"),
    ("c", "w3schools", "https://www.w3schools.com/c/c_switch.php", "div#main"),
    ("c", "w3schools", "https://www.w3schools.com/c/c_while_loop.php", "div#main"),
    ("c", "w3schools", "https://www.w3schools.com/c/c_for_loop.php", "div#main"),
    ("c", "w3schools", "https://www.w3schools.com/c/c_arrays.php", "div#main"),
    ("c", "w3schools", "https://www.w3schools.com/c/c_strings.php", "div#main"),
    ("c", "w3schools", "https://www.w3schools.com/c/c_pointers.php", "div#main"),
    ("c", "w3schools", "https://www.w3schools.com/c/c_functions.php", "div#main"),
    ("c", "w3schools", "https://www.w3schools.com/c/c_structs.php", "div#main"),
    ("c", "w3schools", "https://www.w3schools.com/c/c_files.php", "div#main"),
    ("c", "w3schools", "https://www.w3schools.com/c/c_memory_management.php", "div#main"),
    ("c", "w3schools", "https://www.w3schools.com/c/c_errors.php", "div#main"),
    ("c", "w3schools", "https://www.w3schools.com/c/c_macros.php", "div#main"),
    ("c", "cppreference", "https://en.cppreference.com/w/c/language", "#mw-content-text"),
    ("c", "cppreference", "https://en.cppreference.com/w/c/types", "#mw-content-text"),
    ("c", "cppreference", "https://en.cppreference.com/w/c/memory", "#mw-content-text"),
    ("c", "cppreference", "https://en.cppreference.com/w/c/header", "#mw-content-text"),
    ("c", "cppreference", "https://en.cppreference.com/w/c/io", "#mw-content-text"),
    ("c", "cppreference", "https://en.cppreference.com/w/c/error", "#mw-content-text"),

    # --- C++ (LearnCpp + cppreference C++) ---
    ("cpp", "learncpp", "https://www.learncpp.com/cpp-tutorial/introduction-to-cplusplus/", "div.entry-content"),
    ("cpp", "learncpp", "https://www.learncpp.com/cpp-tutorial/introduction-to-objects-and-variables/", "div.entry-content"),
    ("cpp", "learncpp", "https://www.learncpp.com/cpp-tutorial/introduction-to-fundamental-data-types/", "div.entry-content"),
    ("cpp", "learncpp", "https://www.learncpp.com/cpp-tutorial/operator-precedence-and-associativity/", "div.entry-content"),
    ("cpp", "learncpp", "https://www.learncpp.com/cpp-tutorial/if-statements-and-blocks/", "div.entry-content"),
    ("cpp", "learncpp", "https://www.learncpp.com/cpp-tutorial/introduction-to-functions/", "div.entry-content"),
    ("cpp", "learncpp", "https://www.learncpp.com/cpp-tutorial/introduction-to-pointers/", "div.entry-content"),
    ("cpp", "learncpp", "https://www.learncpp.com/cpp-tutorial/introduction-to-stdvector/", "div.entry-content"),
    ("cpp", "learncpp", "https://www.learncpp.com/cpp-tutorial/introduction-to-object-oriented-programming/", "div.entry-content"),
    ("cpp", "learncpp", "https://www.learncpp.com/cpp-tutorial/basic-inheritance-in-c/", "div.entry-content"),
    ("cpp", "learncpp", "https://www.learncpp.com/cpp-tutorial/virtual-functions/", "div.entry-content"),
    ("cpp", "learncpp", "https://www.learncpp.com/cpp-tutorial/the-need-for-exceptions/", "div.entry-content"),
    ("cpp", "learncpp", "https://www.learncpp.com/cpp-tutorial/intro-to-smart-pointers-move-semantics/", "div.entry-content"),
    ("cpp", "learncpp", "https://www.learncpp.com/cpp-tutorial/function-templates/", "div.entry-content"),
    ("cpp", "cppreference", "https://en.cppreference.com/w/cpp/standard_library", "#mw-content-text"),
    ("cpp", "cppreference", "https://en.cppreference.com/w/cpp/header", "#mw-content-text"),
    ("cpp", "cppreference", "https://en.cppreference.com/w/cpp/container", "#mw-content-text"),
    ("cpp", "cppreference", "https://en.cppreference.com/w/cpp/memory", "#mw-content-text"),
    ("cpp", "cppreference", "https://en.cppreference.com/w/cpp/error", "#mw-content-text"),
    ("cpp", "cppreference", "https://en.cppreference.com/w/cpp/algorithm", "#mw-content-text"),

    # --- Java (Oracle Java Tutorials + W3Schools Java) ---
    ("java", "oracle_java", "https://docs.oracle.com/javase/tutorial/java/nutsandbolts/index.html", "div#PageContent"),
    ("java", "oracle_java", "https://docs.oracle.com/javase/tutorial/java/nutsandbolts/datatypes.html", "div#PageContent"),
    ("java", "oracle_java", "https://docs.oracle.com/javase/tutorial/java/nutsandbolts/operators.html", "div#PageContent"),
    ("java", "oracle_java", "https://docs.oracle.com/javase/tutorial/java/nutsandbolts/flow.html", "div#PageContent"),
    ("java", "oracle_java", "https://docs.oracle.com/javase/tutorial/java/javaOO/classes.html", "div#PageContent"),
    ("java", "oracle_java", "https://docs.oracle.com/javase/tutorial/java/IandI/subclasses.html", "div#PageContent"),
    ("java", "oracle_java", "https://docs.oracle.com/javase/tutorial/java/generics/why.html", "div#PageContent"),
    ("java", "oracle_java", "https://docs.oracle.com/javase/tutorial/essential/exceptions/definition.html", "div#PageContent"),
    ("java", "oracle_java", "https://docs.oracle.com/javase/tutorial/collections/intro/index.html", "div#PageContent"),
    ("java", "oracle_java", "https://docs.oracle.com/javase/tutorial/essential/io/streams.html", "div#PageContent"),
    ("java", "oracle_java", "https://docs.oracle.com/javase/tutorial/essential/concurrency/procthread.html", "div#PageContent"),
    ("java", "w3schools", "https://www.w3schools.com/java/java_syntax.asp", "div#main"),
    ("java", "w3schools", "https://www.w3schools.com/java/java_oop.asp", "div#main"),
    ("java", "w3schools", "https://www.w3schools.com/java/java_inheritance.asp", "div#main"),
    ("java", "w3schools", "https://www.w3schools.com/java/java_polymorphism.asp", "div#main"),
    ("java", "w3schools", "https://www.w3schools.com/java/java_interface.asp", "div#main"),
    ("java", "w3schools", "https://www.w3schools.com/java/java_arraylist.asp", "div#main"),
    ("java", "w3schools", "https://www.w3schools.com/java/java_hashmap.asp", "div#main"),
    ("java", "w3schools", "https://www.w3schools.com/java/java_try_catch.asp", "div#main"),
    ("java", "w3schools", "https://www.w3schools.com/java/java_lambda.asp", "div#main"),
    ("java", "w3schools", "https://www.w3schools.com/java/java_threads.asp", "div#main"),

    # --- Python (W3Schools Python + Python Official Docs) ---
    ("python", "w3schools", "https://www.w3schools.com/python/python_syntax.asp", "div#main"),
    ("python", "w3schools", "https://www.w3schools.com/python/python_variables.asp", "div#main"),
    ("python", "w3schools", "https://www.w3schools.com/python/python_datatypes.asp", "div#main"),
    ("python", "w3schools", "https://www.w3schools.com/python/python_operators.asp", "div#main"),
    ("python", "w3schools", "https://www.w3schools.com/python/python_lists.asp", "div#main"),
    ("python", "w3schools", "https://www.w3schools.com/python/python_tuples.asp", "div#main"),
    ("python", "w3schools", "https://www.w3schools.com/python/python_sets.asp", "div#main"),
    ("python", "w3schools", "https://www.w3schools.com/python/python_dictionaries.asp", "div#main"),
    ("python", "w3schools", "https://www.w3schools.com/python/python_conditions.asp", "div#main"),
    ("python", "w3schools", "https://www.w3schools.com/python/python_for_loops.asp", "div#main"),
    ("python", "w3schools", "https://www.w3schools.com/python/python_functions.asp", "div#main"),
    ("python", "w3schools", "https://www.w3schools.com/python/python_classes.asp", "div#main"),
    ("python", "w3schools", "https://www.w3schools.com/python/python_iterators.asp", "div#main"),
    ("python", "w3schools", "https://www.w3schools.com/python/python_try_except.asp", "div#main"),
    ("python", "python_docs", "https://docs.python.org/3/tutorial/introduction.html", "div.body"),
    ("python", "python_docs", "https://docs.python.org/3/tutorial/controlflow.html", "div.body"),
    ("python", "python_docs", "https://docs.python.org/3/tutorial/datastructures.html", "div.body"),
    ("python", "python_docs", "https://docs.python.org/3/tutorial/modules.html", "div.body"),
    ("python", "python_docs", "https://docs.python.org/3/tutorial/inputoutput.html", "div.body"),
    ("python", "python_docs", "https://docs.python.org/3/tutorial/errors.html", "div.body"),
    ("python", "python_docs", "https://docs.python.org/3/tutorial/classes.html", "div.body"),
    ("python", "python_docs", "https://docs.python.org/3/tutorial/stdlib.html", "div.body"),
    ("python", "python_docs", "https://docs.python.org/3/tutorial/stdlib2.html", "div.body"),
    ("python", "python_docs", "https://docs.python.org/3/tutorial/venv.html", "div.body"),

    # --- JavaScript (JavaScript.info + MDN JavaScript Guide) ---
    ("javascript", "javascript_info", "https://javascript.info/getting-started", "div[itemprop='articleBody']"),
    ("javascript", "javascript_info", "https://javascript.info/variables", "div[itemprop='articleBody']"),
    ("javascript", "javascript_info", "https://javascript.info/types", "div[itemprop='articleBody']"),
    ("javascript", "javascript_info", "https://javascript.info/operators", "div[itemprop='articleBody']"),
    ("javascript", "javascript_info", "https://javascript.info/ifelse", "div[itemprop='articleBody']"),
    ("javascript", "javascript_info", "https://javascript.info/while-for", "div[itemprop='articleBody']"),
    ("javascript", "javascript_info", "https://javascript.info/function-basics", "div[itemprop='articleBody']"),
    ("javascript", "javascript_info", "https://javascript.info/arrow-functions-basics", "div[itemprop='articleBody']"),
    ("javascript", "javascript_info", "https://javascript.info/object", "div[itemprop='articleBody']"),
    ("javascript", "javascript_info", "https://javascript.info/array", "div[itemprop='articleBody']"),
    ("javascript", "javascript_info", "https://javascript.info/array-methods", "div[itemprop='articleBody']"),
    ("javascript", "javascript_info", "https://javascript.info/map-set", "div[itemprop='articleBody']"),
    ("javascript", "javascript_info", "https://javascript.info/closure", "div[itemprop='articleBody']"),
    ("javascript", "javascript_info", "https://javascript.info/class", "div[itemprop='articleBody']"),
    ("javascript", "javascript_info", "https://javascript.info/class-inheritance", "div[itemprop='articleBody']"),
    ("javascript", "javascript_info", "https://javascript.info/try-catch", "div[itemprop='articleBody']"),
    ("javascript", "javascript_info", "https://javascript.info/promise-basics", "div[itemprop='articleBody']"),
    ("javascript", "javascript_info", "https://javascript.info/async-await", "div[itemprop='articleBody']"),
    ("javascript", "mdn", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Grammar_and_types", "main"),
    ("javascript", "mdn", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Control_flow_and_error_handling", "main"),
    ("javascript", "mdn", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Functions", "main"),
    ("javascript", "mdn", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Working_with_objects", "main"),
    ("javascript", "mdn", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Using_classes", "main"),
    ("javascript", "mdn", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Keyed_collections", "main"),
    ("javascript", "mdn", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Using_promises", "main"),
    ("javascript", "mdn", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Closures", "main"),

    # --- SQL (SQLBolt + PostgreSQL Official Docs) ---
    ("sql", "sqlbolt", "https://sqlbolt.com/lesson/introduction", "div.lesson"),
    ("sql", "sqlbolt", "https://sqlbolt.com/lesson/select_queries_introduction", "div.lesson"),
    ("sql", "sqlbolt", "https://sqlbolt.com/lesson/select_queries_with_constraints", "div.lesson"),
    ("sql", "sqlbolt", "https://sqlbolt.com/lesson/filtering_sorting_query_results", "div.lesson"),
    ("sql", "sqlbolt", "https://sqlbolt.com/lesson/select_queries_with_joins", "div.lesson"),
    ("sql", "sqlbolt", "https://sqlbolt.com/lesson/select_queries_with_outer_joins", "div.lesson"),
    ("sql", "sqlbolt", "https://sqlbolt.com/lesson/select_queries_with_nulls", "div.lesson"),
    ("sql", "sqlbolt", "https://sqlbolt.com/lesson/select_queries_with_expressions", "div.lesson"),
    ("sql", "sqlbolt", "https://sqlbolt.com/lesson/select_queries_with_aggregates", "div.lesson"),
    ("sql", "sqlbolt", "https://sqlbolt.com/lesson/select_queries_with_aggregates_pt_2", "div.lesson"),
    ("sql", "sqlbolt", "https://sqlbolt.com/lesson/inserting_rows", "div.lesson"),
    ("sql", "sqlbolt", "https://sqlbolt.com/lesson/updating_rows", "div.lesson"),
    ("sql", "sqlbolt", "https://sqlbolt.com/lesson/deleting_rows", "div.lesson"),
    ("sql", "sqlbolt", "https://sqlbolt.com/lesson/creating_tables", "div.lesson"),
    ("sql", "sqlbolt", "https://sqlbolt.com/lesson/altering_tables", "div.lesson"),
    ("sql", "sqlbolt", "https://sqlbolt.com/lesson/dropping_tables", "div.lesson"),
    ("sql", "postgresql", "https://www.postgresql.org/docs/current/tutorial-sql.html", "#docContent"),
    ("sql", "postgresql", "https://www.postgresql.org/docs/current/tutorial-table.html", "#docContent"),
    ("sql", "postgresql", "https://www.postgresql.org/docs/current/tutorial-select.html", "#docContent"),
    ("sql", "postgresql", "https://www.postgresql.org/docs/current/tutorial-join.html", "#docContent"),
    ("sql", "postgresql", "https://www.postgresql.org/docs/current/tutorial-agg.html", "#docContent"),
    ("sql", "postgresql", "https://www.postgresql.org/docs/current/tutorial-transactions.html", "#docContent"),
    ("sql", "postgresql", "https://www.postgresql.org/docs/current/tutorial-window.html", "#docContent"),
    ("sql", "postgresql", "https://www.postgresql.org/docs/current/ddl-constraints.html", "#docContent"),
    ("sql", "postgresql", "https://www.postgresql.org/docs/current/indexes-intro.html", "#docContent"),
]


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


def download_hub_image(img_url: str, base_url: str, prefix: str = "hub") -> str:
    if not img_url or img_url.startswith("data:"):
        return ""
    full = urllib.parse.urljoin(base_url, img_url)
    if not full.startswith("http"):
        return ""
    low = full.lower()
    if any(tok in low for tok in SKIP_IMG_TOKENS):
        return ""
    ext = os.path.splitext(urllib.parse.urlparse(full).path)[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"):
        return ""

    PUBLIC_IMG_DIR.mkdir(parents=True, exist_ok=True)
    h = hashlib.md5(full.encode("utf-8")).hexdigest()[:12]
    local_name = f"{prefix}-{h}{ext}"
    local_path = PUBLIC_IMG_DIR / local_name
    if not local_path.exists():
        try:
            req = urllib.request.Request(full, headers=HEADERS_HTML)
            with urllib.request.urlopen(req, timeout=10) as r:
                data = r.read()
            if not data or len(data) < 600 or len(data) > 2_500_000:
                return ""
            local_path.write_bytes(data)
        except Exception:
            return ""
    return f"/seed-contents/knowledge-hub-images/{local_name}"


def scrape_target(item):
    lang, source, url, selector = item
    raw = fetch(url)
    if not raw:
        return None
    soup = BeautifulSoup(raw, "html.parser")
    node = soup.select_one(selector)
    if not node:
        return None

    for junk in node.select(
        "#mainLeaderboard, .nextprev, .w3-btn, form, script, style, .codeblock-buttons, "
        ".ezoic-ad, .code-block, .prevnext, #toc, .toc, .article-meta, .page-footer, nav, aside"
    ):
        junk.decompose()

    h1 = node.find("h1") or soup.find("h1")
    title = clean_text(h1.get_text(" ", strip=True)) if h1 else (
        clean_text(soup.title.get_text(" ", strip=True)) if soup.title else url.rstrip("/").split("/")[-1]
    )
    title = re.sub(r"\s*[|\-–]\s*(?:W3Schools|cppreference\.com|Learn C\+\+|MDN|PostgreSQL).*$", "", title).strip()

    # Localize any content images cleanly
    imgs = []
    for im in list(node.find_all("img")):
        src = im.get("data-src") or im.get("src") or ""
        local = download_hub_image(src, url, prefix=f"{lang}-{source[:3]}")
        if local:
            im["src"] = local
            imgs.append(local)
        else:
            im.decompose()

    # Unwrap links while preserving text cleanly
    for a in node.find_all("a"):
        a.unwrap()

    # Extract code blocks before markdownifying
    codes = []
    for blk in node.select("pre, div.w3-code"):
        for br in blk.find_all("br"):
            br.replace_with("\n")
        c = blk.get_text("", strip=False).strip("\n\r")
        if len(c) >= 22 and ("\n" in c or ";" in c or "SELECT " in c.upper()):
            codes.append(c)

    if len(node.get_text(" ", strip=True)) < 250:
        return None

    return {
        "source": source,
        "course": lang,
        "url": url,
        "slug": url.rstrip("/").split("/")[-1].replace(".php", "").replace(".asp", "").replace(".html", ""),
        "title": title,
        "html": str(node),
        "codeBlocks": codes[:6],
        "images": list(dict.fromkeys(imgs))[:3],
    }


def main():
    t0 = time.time()
    print(f"[1/2] Scraping {len(TARGETS)} official language tutorial & reference pages...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=14) as pool:
        results = [r for r in pool.map(scrape_target, TARGETS) if r]

    deduped, seen = [], set()
    for a in results:
        sig = hashlib.md5(f"{a['course']}:{a['url']}".encode("utf-8")).hexdigest()
        if sig not in seen:
            seen.add(sig)
            deduped.append(a)

    SCRAPPER_DIR.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps({"scrapedAt": time.strftime("%Y-%m-%d %H:%M:%S"), "articles": deduped}, ensure_ascii=False, indent=2), encoding="utf-8")
    img_cnt = len(list(PUBLIC_IMG_DIR.glob("*"))) if PUBLIC_IMG_DIR.exists() else 0
    print(f"[2/2] Saved {len(deduped)} articles and {img_cnt} localized diagrams in {time.time() - t0:.1f}s")
    print("      Articles by language:", dict(Counter(a["course"] for a in deduped)))
    print("      Articles by source:  ", dict(Counter(a["source"] for a in deduped)))


if __name__ == "__main__":
    main()
