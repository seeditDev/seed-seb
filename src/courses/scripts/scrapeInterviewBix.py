"""
Scrape all Aptitude, Logical Reasoning, Non-Verbal Reasoning, Verbal Ability, and Puzzles
questions + formulas + images from https://interviewbix.com/ into:
  C:\\Users\\ashok\\Downloads\\Development Works\\PI Scrapper\\interviewbix_aptitude.json
and download referenced images into:
  unique/seed-seb/frontend/public/seed-contents/aptitude-images/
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

BASE_URL = "https://interviewbix.com"
CATEGORIES = [
    ("arithmetic-aptitude", "Quants"),
    ("logical-reasoning", "Logical"),
    ("non-verbal-reasoning", "NonVerbal"),
    ("verbal-ability", "Verbal"),
    ("puzzles", "Puzzles"),
]

SCRIPT_PATH = Path(__file__).resolve()
FRONTEND_DIR = SCRIPT_PATH.parent.parent.parent.parent
PUBLIC_IMAGES_DIR = FRONTEND_DIR / "public" / "seed-contents" / "aptitude-images"
OUT_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\interviewbix_aptitude.json")

HEADERS_HTML = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}
HEADERS_AJAX = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "X-Requested-With": "XMLHttpRequest",
    "Accept": "application/json, text/javascript, */*; q=0.01",
}


def fetch_url(url, ajax=False, retries=3):
    req = urllib.request.Request(url, headers=HEADERS_AJAX if ajax else HEADERS_HTML)
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception:
            if attempt == retries - 1:
                return ""
            time.sleep(0.6 * (attempt + 1))
    return ""


def download_image(img_url: str) -> str:
    """Download InterviewBix image locally and return /seed-contents/aptitude-images/<file>."""
    if not img_url:
        return ""
    if img_url.startswith("/"):
        img_url = urllib.parse.urljoin(BASE_URL, img_url)
    if not img_url.startswith("http"):
        return ""
    # Skip static UI icons
    if "/asset/images/" in img_url:
        return ""

    PUBLIC_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    ext = os.path.splitext(urllib.parse.urlparse(img_url).path)[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"):
        ext = ".png"
    h = hashlib.md5(img_url.encode("utf-8")).hexdigest()[:12]
    local_name = f"ib-{h}{ext}"
    local_path = PUBLIC_IMAGES_DIR / local_name
    if not local_path.exists():
        try:
            req = urllib.request.Request(img_url, headers=HEADERS_HTML)
            with urllib.request.urlopen(req, timeout=20) as r:
                data = r.read()
            if data and len(data) > 64:
                local_path.write_bytes(data)
            else:
                return ""
        except Exception:
            return ""
    return f"/seed-contents/aptitude-images/{local_name}"


def clean_text(text: str) -> str:
    text = text.replace("\xa0", " ").replace("\u200b", "")
    text = re.sub(r"[ \t\r]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def discover_topics():
    topics = []
    seen = set()
    for cat_slug, group_label in CATEGORIES:
        html_txt = fetch_url(f"{BASE_URL}/{cat_slug}")
        if not html_txt:
            continue
        soup = BeautifulSoup(html_txt, "html.parser")
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if href.startswith(BASE_URL):
                href = href[len(BASE_URL):]
            m = re.match(rf"^/{re.escape(cat_slug)}/([^/]+)/(\d+)$", href)
            if m:
                chap_slug, sec_id = m.group(1), m.group(2)
                key = (cat_slug, chap_slug)
                if key not in seen:
                    seen.add(key)
                    title = clean_text(a.get_text(" ", strip=True)) or chap_slug.replace("-", " ").title()
                    topics.append({
                        "categorySlug": cat_slug,
                        "group": group_label,
                        "chapterSlug": chap_slug,
                        "topicTitle": title,
                        "defaultSectionId": sec_id,
                    })
    return topics


def inspect_topic_sections(topic):
    """Fetch topic HTML page to discover all section IDs + Important Formulas."""
    url = f"{BASE_URL}/{topic['categorySlug']}/{topic['chapterSlug']}/{topic['defaultSectionId']}"
    html_txt = fetch_url(url)
    section_ids = [topic["defaultSectionId"]]
    formulas_text = ""

    if html_txt:
        found = re.findall(r"section_change\(\s*'[^']+'\s*,\s*'[^']+'\s*,\s*'(\d+)'\s*\)", html_txt)
        for sid in found:
            if sid not in section_ids:
                section_ids.append(sid)
        soup = BeautifulSoup(html_txt, "html.parser")
        fb = soup.find(id="formula-body")
        if fb:
            formulas_text = clean_text(fb.get_text("\n", strip=True))

    return section_ids, formulas_text


def parse_questions_from_htmldata(htmldata: str, pagination_html: str, topic_meta: dict, section_id: str, page_num: int):
    soup = BeautifulSoup(htmldata, "html.parser")

    # Shared Directions box (e.g. Comprehension / DI / Verbal / Rules)
    directions_txt = ""
    dt = soup.find("text", class_=re.compile("dt_solve"))
    if dt and dt.parent:
        raw_dir = clean_text(dt.parent.get_text(" ", strip=True))
        raw_dir = re.sub(r"^Directions To Solve\s*", "", raw_dir, flags=re.I).strip()
        if raw_dir:
            directions_txt = raw_dir

    parsed = []
    opt_groups = soup.find_all(id=re.compile(r"^s_q_oc_(\d+)$"))
    for og in opt_groups:
        m = re.match(r"^s_q_oc_(\d+)$", og.get("id", ""))
        if not m:
            continue
        q_idx = m.group(1)
        card = og.parent
        if not card:
            continue

        li = card.find("li")
        if not li:
            continue

        imgs = []
        for im in li.find_all("img"):
            local_img = download_image(im.get("src", ""))
            if local_img and local_img not in imgs:
                imgs.append(local_img)

        raw_stem = clean_text(li.get_text("\n", strip=True))
        if not raw_stem and not imgs:
            continue

        # Attach reading passage / specific directions cleanly
        q_stem = raw_stem
        is_passage_topic = any(
            k in topic_meta["chapterSlug"]
            for k in ("comprehension", "cloze", "paragraph", "arrangement", "interpretation", "seating", "puzzle")
        )
        if directions_txt and (is_passage_topic or len(directions_txt) > 120):
            q_stem = f"{raw_stem}\n\n*Directions:* {directions_txt}" if raw_stem else directions_txt

        # Options A..D (E allowed if present, normalize to first 4 unless answer is E)
        options = []
        correct_letter = ""
        for o_num, letter in enumerate(("A", "B", "C", "D"), 1):
            opt_container = card.find(id=f"tdOptionNo_{letter}_{q_idx}")
            if opt_container and "answer" in (opt_container.get("class") or []) and "not-answer" not in (opt_container.get("class") or []):
                correct_letter = letter
            opt_body = card.find(id=f"s_qo_{o_num}_{q_idx}")
            opt_txt = ""
            if opt_body:
                opt_txt = clean_text(opt_body.get_text(" ", strip=True))
                for oim in opt_body.find_all("img"):
                    o_local = download_image(oim.get("src", ""))
                    if o_local:
                        if not opt_txt:
                            opt_txt = f"Figure {letter}"
                        if o_local not in imgs:
                            imgs.append(o_local)
            if opt_txt:
                options.append(opt_txt)

        if len(options) < 2:
            continue
        while len(options) < 4:
            options.append("None of the above")

        # Answer & Explanation from #divAnswer_{q_idx}
        ans_div = soup.find(id=f"divAnswer_{q_idx}")
        explanation = ""
        if ans_div:
            ans_b = ans_div.find(id=f"s_q_ans_{q_idx}")
            if ans_b:
                ans_val = clean_text(ans_b.get_text(strip=True)).upper()
                if ans_val in ("A", "B", "C", "D"):
                    correct_letter = ans_val
            expl_parts = []
            passed_expl_lbl = False
            for p in ans_div.find_all(["p", "div"]):
                cls = " ".join(p.get("class") or [])
                if "va_expla_txt" in cls:
                    passed_expl_lbl = True
                    continue
                if passed_expl_lbl:
                    txt = clean_text(p.get_text(" ", strip=True))
                    txt = re.sub(r"No answer description available for this question\.?", "", txt, flags=re.I)
                    txt = re.sub(r"Let us discuss\.?", "", txt, flags=re.I).strip()
                    if txt and txt not in expl_parts:
                        expl_parts.append(txt)
            explanation = " ".join(expl_parts).strip()

        if correct_letter not in ("A", "B", "C", "D"):
            correct_letter = "A"
        ans_idx = "ABCD".index(correct_letter)
        if not explanation:
            explanation = f"Correct answer: Option {correct_letter} ({options[ans_idx]})."

        q_obj = {
            "id": f"ib-{topic_meta['categorySlug']}-{topic_meta['chapterSlug']}-s{section_id}-p{page_num}-q{q_idx}",
            "category": topic_meta["group"],
            "categorySlug": topic_meta["categorySlug"],
            "chapterSlug": topic_meta["chapterSlug"],
            "topic": topic_meta["topicTitle"],
            "questionText": q_stem,
            "options": options[:4],
            "correctOption": correct_letter,
            "explanation": explanation,
            "source": "interviewbix",
        }
        if imgs:
            q_obj["imageUrl"] = imgs[0]
            q_obj["images"] = imgs
        parsed.append(q_obj)

    # Determine max page from pagination HTML fragment (payload["data"]["pagination"])
    max_page = page_num
    pag_source = BeautifulSoup(pagination_html, "html.parser") if pagination_html else soup
    pag_sec = pag_source.find(id="pagigd_fgr") or pag_source.find("ul", class_="pagination")
    if pag_sec:
        for a in pag_sec.find_all(["a", "span"]):
            href = a.get("href", "") or ""
            m_pg = re.search(r"[?&]page=(\d+)", href)
            if m_pg:
                max_page = max(max_page, int(m_pg.group(1)))
            txt = a.get_text(strip=True)
            if txt.isdigit():
                max_page = max(max_page, int(txt))

    return parsed, max_page


def scrape_single_topic(topic):
    section_ids, formulas_text = inspect_topic_sections(topic)
    all_questions = []
    seen_q_keys = set()

    for sec_id in section_ids:
        page = 1
        max_page = 1
        while page <= max_page and page <= 40:
            url = f"{BASE_URL}/get/{topic['categorySlug']}/{topic['chapterSlug']}/{sec_id}?page={page}"
            raw = fetch_url(url, ajax=True)
            if not raw:
                break
            try:
                payload = json.loads(raw)
                data_obj = payload.get("data", {}) or {}
                htmldata = data_obj.get("htmldata", "")
                pagination_html = data_obj.get("pagination", "")
            except Exception:
                break
            if not htmldata:
                break

            qs, discovered_max = parse_questions_from_htmldata(htmldata, pagination_html, topic, sec_id, page)
            max_page = max(max_page, discovered_max)
            for q in qs:
                sig = re.sub(r"\s+", " ", (q["questionText"] + "|" + "|".join(q["options"])).lower())
                k = hashlib.md5(sig.encode("utf-8")).hexdigest()
                if k not in seen_q_keys:
                    seen_q_keys.add(k)
                    all_questions.append(q)
            if not qs and page > 1:
                break
            page += 1

    return {
        "topic": topic,
        "formulas": formulas_text,
        "questions": all_questions,
    }


def main():
    t0 = time.time()
    topics = discover_topics()
    print(f"Discovered {len(topics)} InterviewBix aptitude topics across {len(CATEGORIES)} categories.")

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(scrape_single_topic, t): t for t in topics}
        for idx, fut in enumerate(concurrent.futures.as_completed(futures), 1):
            t = futures[fut]
            try:
                res = fut.result()
                results.append(res)
                if idx % 10 == 0 or idx == len(topics):
                    print(f"  [{idx}/{len(topics)}] {t['categorySlug']}/{t['chapterSlug']} -> {len(res['questions'])} Qs")
            except Exception as err:
                print(f"  ERR {t['categorySlug']}/{t['chapterSlug']}: {err}")

    total_qs = sum(len(r["questions"]) for r in results)
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    elapsed = round(time.time() - t0, 1)
    print(f"Done in {elapsed}s: {len(results)} topics, {total_qs} total questions saved to {OUT_JSON}")


if __name__ == "__main__":
    main()
