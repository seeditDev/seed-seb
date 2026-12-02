"""
Scrape concept theory, Important Formulas, and structured rules from:
  1) IndiaBIX (/aptitude/, /logical-reasoning/, /verbal-reasoning/, /verbal-ability/) /formulas
  2) InterviewBix (#formula-body raw HTML + topic intro directions)
  3) GeeksforGeeks aptitude concept articles for topics needing richer theory
Saves output to:
  C:\\Users\\ashok\\Downloads\\Development Works\\PI Scrapper\\aptitude_theory_extra.json
"""

import concurrent.futures
import json
import re
import time
import urllib.request
from pathlib import Path
from bs4 import BeautifulSoup

IB_RAW_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\interviewbix_aptitude.json")
OUT_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\aptitude_theory_extra.json")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

INDIABIX_SECTIONS = [
    "https://www.indiabix.com/aptitude/questions-and-answers/",
    "https://www.indiabix.com/data-interpretation/questions-and-answers/",
    "https://www.indiabix.com/logical-reasoning/questions-and-answers/",
    "https://www.indiabix.com/verbal-reasoning/questions-and-answers/",
    "https://www.indiabix.com/verbal-ability/questions-and-answers/",
]

GFG_CONCEPT_URLS = {
    "matching-definitions": "https://www.geeksforgeeks.org/aptitude/matching-definitions-logical-reasoning/",
    "making-judgement": "https://www.geeksforgeeks.org/aptitude/making-judgement-analytical-reasoning/",
    "logical-games": "https://www.geeksforgeeks.org/aptitude/logical-games-logical-reasoning-questions-and-answers/",
    "verification-of-the-truth": "https://www.geeksforgeeks.org/aptitude/verification-of-the-truth-verbal-reasoning/",
    "assertion-and-reason": "https://www.geeksforgeeks.org/aptitude/assertion-and-reason-questions-logical-reasoning/",
    "time-work-and-wages": "https://www.geeksforgeeks.org/aptitude/time-and-work-formula/",
    "progressions": "https://www.geeksforgeeks.org/aptitude/progressions-aptitude-formulas-concepts/",
    "sentence-formation": "https://www.geeksforgeeks.org/english-grammar/sentence-structure-in-english/",
    "logical-problems": "https://www.geeksforgeeks.org/aptitude/logical-reasoning-puzzles/",
}


def fetch(url, retries=3):
    req = urllib.request.Request(url, headers=HEADERS)
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception:
            if attempt == retries - 1:
                return ""
            time.sleep(0.5 * (attempt + 1))
    return ""


def clean_indiabix_fraction_tables(container):
    """
    IndiaBIX renders inline fractions using <table class="ga-tbl-answer"> with
    ga-td-divident / ga-td-divisor and spacer .gif images. Replace each such table
    cleanly with readable plain text before converting HTML -> Markdown.
    """
    for tbl in container.find_all("table", class_=re.compile("ga-tbl-answer")):
        for img in tbl.find_all("img"):
            src = img.get("src", "")
            alt = img.get("alt", "")
            if "oparen" in src:
                img.replace_with("(")
            elif "cparen" in src:
                img.replace_with(")")
            elif alt:
                img.replace_with(alt)
            else:
                img.decompose()

        parts = []
        rows = tbl.find_all("tr")
        if len(rows) == 2 and tbl.find(class_="ga-td-divisor"):
            # Build numerator / denominator segments cleanly
            top_cells = rows[0].find_all(["td", "th"])
            bot_cells = rows[1].find_all(["td", "th"])
            bot_idx = 0
            for td in top_cells:
                cls = " ".join(td.get("class") or [])
                txt = re.sub(r"\s+", " ", td.get_text(" ", strip=True)).strip()
                if "ga-td-divident" in cls:
                    denom = ""
                    if bot_idx < len(bot_cells):
                        denom = re.sub(r"\s+", " ", bot_cells[bot_idx].get_text(" ", strip=True)).strip()
                        bot_idx += 1
                    if denom:
                        parts.append(f"({txt}) / ({denom})")
                    elif txt:
                        parts.append(txt)
                elif txt:
                    parts.append(txt)
            tbl.replace_with(" " + " ".join(parts) + " ")
        else:
            txt = re.sub(r"\s+", " ", tbl.get_text(" ", strip=True)).strip()
            tbl.replace_with(" " + txt + " ")

    # Remove remaining spacer gif images inside formula blocks
    for img in container.find_all("img"):
        src = img.get("src", "")
        if "/_files/images/" in src and src.endswith(".gif"):
            img.decompose()


def scrape_indiabix_formulas():
    """Discover all IndiaBIX topic URLs and fetch /formulas HTML content."""
    topic_urls = []
    seen = set()
    for sec_url in INDIABIX_SECTIONS:
        html_txt = fetch(sec_url)
        if not html_txt:
            continue
        soup = BeautifulSoup(html_txt, "html.parser")
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if (
                href.startswith("https://www.indiabix.com/")
                and "/questions-and-answers" not in href
                and not re.search(r"/\d+$", href)
                and any(k in href for k in ("/aptitude/", "/data-interpretation/", "/logical-reasoning/", "/verbal-reasoning/", "/verbal-ability/"))
            ):
                clean = href.rstrip("/")
                if clean not in seen and clean.count("/") == 4:
                    seen.add(clean)
                    topic_urls.append(clean)

    results = {}

    def fetch_topic(u):
        slug = u.split("/")[-1]
        for suffix in ("/formulas", "/introduction"):
            html_txt = fetch(u + suffix)
            if not html_txt:
                continue
            soup = BeautifulSoup(html_txt, "html.parser")
            sc = soup.find(class_="static-content")
            if sc and len(sc.get_text(strip=True)) > 80:
                clean_indiabix_fraction_tables(sc)
                return slug, str(sc)
        return slug, ""

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for slug, content_html in pool.map(fetch_topic, topic_urls):
            if content_html:
                results[slug] = content_html

    print(f"IndiaBIX formulas/intros scraped: {len(results)} / {len(topic_urls)} topics")
    return results


def scrape_interviewbix_formula_html():
    """Fetch #formula-body raw HTML for all InterviewBix topics."""
    if not IB_RAW_JSON.exists():
        return {}
    ib_entries = json.loads(IB_RAW_JSON.read_text(encoding="utf-8"))
    urls = []
    for entry in ib_entries:
        if entry.get("formulas"):
            t = entry["topic"]
            urls.append((t["chapterSlug"], f"https://interviewbix.com/{t['categorySlug']}/{t['chapterSlug']}/{t['defaultSectionId']}"))

    results = {}

    def fetch_fb(item):
        chap, u = item
        h = fetch(u)
        if not h:
            return chap, ""
        soup = BeautifulSoup(h, "html.parser")
        fb = soup.find(id="formula-body")
        return chap, str(fb) if fb else ""

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for chap, fb_html in pool.map(fetch_fb, urls):
            if fb_html:
                results[chap] = fb_html

    print(f"InterviewBix #formula-body HTML scraped: {len(results)} chapters")
    return results


def scrape_gfg_concepts():
    """Scrape targeted GeeksforGeeks concept articles for topics needing richer theory."""
    results = {}
    for key, u in GFG_CONCEPT_URLS.items():
        h = fetch(u)
        if not h:
            continue
        soup = BeautifulSoup(h, "html.parser")
        art = soup.find("article") or soup.find(class_=re.compile("article--viewer|entry-content|text"))
        if art and len(art.get_text(strip=True)) > 300:
            # Drop nav/promo clutter inside article
            for rm in art.find_all(["script", "style", "nav", "aside", "form", "button"]):
                rm.decompose()
            results[key] = str(art)
    print(f"GFG supplemental concept articles scraped: {len(results)} / {len(GFG_CONCEPT_URLS)}")
    return results


def main():
    t0 = time.time()
    payload = {
        "indiabix_formulas_html": scrape_indiabix_formulas(),
        "interviewbix_formulas_html": scrape_interviewbix_formula_html(),
        "gfg_concepts_html": scrape_gfg_concepts(),
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved extra aptitude theory bundle in {time.time() - t0:.1f}s -> {OUT_JSON}")


if __name__ == "__main__":
    main()
