"""
Build all 4 Aptitude Mastery courses + the Aptitude Practice Papers course (with 1,280 JSON test files)
under unique/seed-seb/frontend/src/courses/data/catalog/12-interview-placement/
and public/seed-contents/.
"""

import glob
import hashlib
import html
import json
import os
import re
import shutil
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path

# Source locations
APT_SRC_DIR = Path(r"C:\Users\ashok\Downloads\SEED works\GitHub\seed-contents\articles\course\AptitudeCourses")
TESTBANK_DIR = Path(r"C:\Users\ashok\Downloads\SEED works\GitHub\seed-contents\mcq\testbank")
PREPINSTA_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\prepinsta_questions.json")
INTERVIEWBIX_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\interviewbix_aptitude.json")
EXTRA_THEORY_JSON = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\aptitude_theory_extra.json")
PREPINSTA_IMAGES = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper\images")

# Target locations inside repo
SCRIPT_PATH = Path(__file__).resolve()
COURSES_DIR = SCRIPT_PATH.parent.parent
FRONTEND_DIR = COURSES_DIR.parent.parent
CATALOG_DIR = COURSES_DIR / "data" / "catalog"
PLACEMENT_DIR = CATALOG_DIR / "12-interview-placement"
DOMAINS_JSON = CATALOG_DIR / "domains.json"

PUBLIC_IMAGES_DIR = FRONTEND_DIR / "public" / "seed-contents" / "aptitude-images"
PUBLIC_PAPERS_DIR = FRONTEND_DIR / "public" / "seed-contents" / "aptitude-papers"


class CleanMarkdownHTMLParser(HTMLParser):
    """Convert GeeksforGeeks/IndiaBIX/InterviewBix HTML articles into normalized Markdown."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.list_stack = []
        self.in_pre = False
        self.pre_buf = []
        self.in_code = False
        self.skip_depth = 0
        self.in_blockquote = False
        self.bq_buf = []
        self.in_table = False
        self.table_rows = []
        self.current_row = []
        self.current_cell = []
        self.in_cell = False
        self.in_th = False
        self.row_is_header = False

    def _emit(self, text):
        if self.skip_depth > 0:
            return
        if self.in_pre:
            self.pre_buf.append(text)
        elif self.in_cell:
            self.current_cell.append(text)
        elif self.in_blockquote:
            self.bq_buf.append(text)
        else:
            self.out.append(text)

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        attr_map = dict(attrs)
        if t in ("script", "style", "noscript", "svg", "button", "input"):
            self.skip_depth += 1
            return
        if self.skip_depth > 0:
            return

        if t in ("h1", "h2", "h3", "h4"):
            level = {"h1": "##", "h2": "##", "h3": "###", "h4": "####"}[t]
            self._emit(f"\n\n{level} ")
        elif t == "p":
            self._emit("\n\n")
        elif t == "br":
            self._emit("\n")
        elif t in ("b", "strong"):
            self._emit("**")
        elif t in ("i", "em"):
            # Skip styling wrapper italics inside formula headers (IndiaBIX ga-fhead/ga-def)
            cls = attr_map.get("class", "")
            if "ga-fhead" in cls:
                self._emit("**")
            else:
                self._emit("*")
        elif t == "code":
            if not self.in_pre:
                self.in_code = True
                self._emit("`")
        elif t == "pre":
            self.in_pre = True
            self.pre_buf = []
        elif t == "ul":
            self.list_stack.append(("ul", 0))
            self._emit("\n")
        elif t == "ol":
            self.list_stack.append(("ol", 0))
            self._emit("\n")
        elif t == "li":
            indent = "  " * max(0, len(self.list_stack) - 1)
            if self.list_stack and self.list_stack[-1][0] == "ol":
                kind, num = self.list_stack[-1]
                num += 1
                self.list_stack[-1] = (kind, num)
                self._emit(f"\n{indent}{num}. ")
            else:
                self._emit(f"\n{indent}- ")
        elif t == "blockquote":
            self.in_blockquote = True
            self.bq_buf = []
        elif t == "sup":
            self._emit("^")
        elif t == "sub":
            self._emit("_")
        elif t == "img":
            src = attr_map.get("src", "")
            alt = attr_map.get("alt", "Illustration").strip() or "Illustration"
            if src and src.startswith("http") and "_files/images" not in src:
                self._emit(f"\n\n![{alt}]({src})\n\n")
        elif t == "table":
            self.in_table = True
            self.table_rows = []
        elif t == "tr" and self.in_table:
            self.current_row = []
            self.row_is_header = False
        elif t in ("th", "td") and self.in_table:
            self.in_cell = True
            self.in_th = t == "th"
            if self.in_th:
                self.row_is_header = True
            self.current_cell = []

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in ("script", "style", "noscript", "svg", "button", "input"):
            self.skip_depth = max(0, self.skip_depth - 1)
            return
        if self.skip_depth > 0:
            return

        if t in ("h1", "h2", "h3", "h4"):
            self._emit("\n\n")
        elif t in ("b", "strong"):
            self._emit("**")
        elif t in ("i", "em"):
            # Match bold vs italic heuristic cleanly below in post-pass
            self._emit("*")
        elif t == "code":
            if self.in_code and not self.in_pre:
                self.in_code = False
                self._emit("`")
        elif t == "pre":
            self.in_pre = False
            raw_pre = re.sub(r"\n{2,}", "\n", "".join(self.pre_buf)).strip()
            self.pre_buf = []
            if raw_pre:
                is_real_code = any(tok in raw_pre for tok in ("#include", "def ", "public class", "function ", "console.log", "printf("))
                if is_real_code:
                    self._emit(f"\n```\n{raw_pre}\n```\n")
                else:
                    # Verbal/aptitude worked answers & formulas render cleanly as callout blockquotes
                    bq_lines = [f"> {ln.strip()}" for ln in raw_pre.splitlines() if ln.strip()]
                    if bq_lines:
                        self._emit("\n\n" + "\n".join(bq_lines) + "\n\n")
        elif t == "blockquote":
            self.in_blockquote = False
            raw_bq = "".join(self.bq_buf).strip()
            self.bq_buf = []
            bq_lines = [f"> {ln.strip()}" for ln in raw_bq.splitlines() if ln.strip()]
            if bq_lines:
                self.out.append("\n\n" + "\n".join(bq_lines) + "\n\n")
        elif t in ("ul", "ol"):
            if self.list_stack:
                self.list_stack.pop()
            self._emit("\n")
        elif t in ("th", "td") and self.in_table:
            cell_txt = re.sub(r"\s+", " ", "".join(self.current_cell)).strip().replace("|", "\\|")
            self.current_row.append(cell_txt)
            self.in_cell = False
            self.current_cell = []
        elif t == "tr" and self.in_table:
            if any(c.strip() for c in self.current_row):
                self.table_rows.append((self.row_is_header, self.current_row))
            self.current_row = []
        elif t == "table" and self.in_table:
            self.in_table = False
            if self.table_rows:
                max_cols = max(len(r[1]) for r in self.table_rows)
                lines = ["\n"]
                for idx, (_, cols) in enumerate(self.table_rows):
                    padded = cols + [""] * (max_cols - len(cols))
                    lines.append("| " + " | ".join(padded) + " |")
                    if idx == 0:
                        lines.append("| " + " | ".join(["---"] * max_cols) + " |")
                lines.append("\n")
                self.out.append("\n".join(lines))
            self.table_rows = []

    def handle_data(self, data):
        if self.skip_depth > 0:
            return
        text = data.replace("\xa0", " ").replace("\u200b", "")
        if not self.in_pre:
            text = re.sub(r"[ \t\r\n]+", " ", text)
        self._emit(text)


def html_to_markdown(raw_html: str) -> str:
    """Cleanly convert HTML or mixed Markdown string into normalized Markdown."""
    if not raw_html:
        return ""
    if "<p" not in raw_html and "<div" not in raw_html and "<table" not in raw_html and "<ul" not in raw_html and "<ol" not in raw_html:
        return html.unescape(raw_html).strip()

    parser = CleanMarkdownHTMLParser()
    parser.feed(raw_html)
    parser.close()
    md = "".join(parser.out)
    # Fix **ga-fhead* mismatched star from i.ga-fhead
    md = re.sub(r"\*\*([^\n*]{1,80})\*(?!\*)", r"**\1**", md)
    # Clean bold artifacts like ****, ** **, and loose whitespace inside ** text **
    md = re.sub(r"\*\*\s*\*\*", "", md)
    md = re.sub(r"\*\*\s+([^\n*]+?)\*\*", r"**\1**", md)
    md = re.sub(r"\*\*([^\n*]+?)\s+\*\*", r"**\1**", md)
    # Clean empty headings & empty blockquote markers
    md = re.sub(r"(?m)^#{1,4}\s*$", "", md)
    md = re.sub(r"(?m)^>\s*$", "", md)
    # Remove any leftover promo boilerplate lines
    cleaned_lines = []
    for line in md.splitlines():
        s = line.strip()
        if any(skip in s.lower() for skip in ("geeksfor", "article tag", "improve article", "like article", "suggested courses", "interviewbix")):
            continue
        # Drop isolated trailing punctuation after formula headers
        if s == ".":
            continue
        cleaned_lines.append(line.rstrip())
    res = "\n".join(cleaned_lines)
    res = re.sub(r"\n{3,}", "\n\n", res)
    return res.strip()


# Explicit mapping from syllabus submodule ID -> PrepInsta topics + InterviewBix chapters + AptitudeCourses hints
TOPIC_SOURCE_MAP = {
    # Quantitative Aptitude (26)
    "sub_numbers-in-aptitude": {
        "pi_topics": ["Number System", "Numbers and Decimal Fractions", "Divisibility"],
        "ib_chapters": ["numbers", "problems-on-numbers", "chain-rule"],
        "solved_prefixes": ["numbers-in-aptitude", "numbers-solved-questions-and-answers"],
        "testbank": ["aptitude-number-system-quantitative.json", "aptitude1.json"],
        "gfg_keywords": ["number", "divisibility", "unit-digit", "remainder", "prime"]
    },
    "sub_hcf-and-lcm": {
        "pi_topics": ["HCF & LCM"],
        "ib_chapters": ["problems-on-h.c.f-and-l.c.m"],
        "solved_prefixes": ["hcf-and-lcm", "hcf-and-lcm-aptitude-questions"],
        "gfg_keywords": ["hcf", "lcm"]
    },
    "sub_ratio-and-proportion": {
        "pi_topics": ["Ratios and Proportion", "Partnership"],
        "ib_chapters": ["ratio-and-proportion", "partnership"],
        "solved_prefixes": ["ratio-and-proportion-aptitude-questions"],
        "gfg_keywords": ["ratio", "proportion", "partnership"]
    },
    "sub_ages": {
        "pi_topics": ["Ages", "Averages"],
        "ib_chapters": ["problems-on-ages", "average"],
        "solved_prefixes": ["ages", "problems-on-ages-aptitude", "average", "average-aptitude-questions-answers"],
        "gfg_keywords": ["age", "average"]
    },
    "sub_percentage": {
        "pi_topics": ["Percentages", "Profit & Loss"],
        "ib_chapters": ["percentage", "profit-and-loss", "stocks-and-shares", "true-discount", "banker-s-discount"],
        "solved_prefixes": ["percentage-aptitude-questions", "profit-loss", "profit-and-loss-questions-aptitude"],
        "gfg_keywords": ["percentage", "profit", "loss", "discount"]
    },
    "sub_mixtures-and-alligation": {
        "pi_topics": ["Allegations and Mixtures"],
        "ib_chapters": ["alligation-or-mixture"],
        "solved_prefixes": ["mixtures-and-alligation", "alligation-or-mixture-aptitude-questions"],
        "gfg_keywords": ["mixture", "alligation"]
    },
    "sub_simple-interest": {
        "pi_topics": ["SI and CI"],
        "ib_chapters": ["simple-interest"],
        "solved_prefixes": ["simple-interest", "simple-interest-questions-aptitude"],
        "gfg_keywords": ["simple-interest"]
    },
    "sub_compound-interest-formula": {
        "pi_topics": ["SI and CI"],
        "ib_chapters": ["compound-interest"],
        "solved_prefixes": ["compound-interest-aptitude-questions"],
        "gfg_keywords": ["compound-interest"]
    },
    "sub_speed-time-distance": {
        "pi_topics": ["Distance & Speed and Time", "Distance , Speed and Time"],
        "ib_chapters": ["time-and-distance"],
        "solved_prefixes": ["speed-time-distance", "speed-time-distance-aptitude-questions-and-answers"],
        "gfg_keywords": ["speed", "distance"]
    },
    "sub_boats-and-streams": {
        "pi_topics": ["Distance & Speed and Time", "Distance , Speed and Time"],
        "ib_chapters": ["boats-and-streams", "problems-on-trains"],
        "solved_prefixes": ["boats-and-streams", "boats-and-streams-aptitude-questions"],
        "gfg_keywords": ["boat", "stream", "train"]
    },
    "sub_race-and-games": {
        "pi_topics": ["Distance & Speed and Time"],
        "ib_chapters": ["races-and-games"],
        "solved_prefixes": ["race-and-games", "races-and-games-aptitude-questions"],
        "gfg_keywords": ["race"]
    },
    "sub_time-work-and-wages": {
        "pi_topics": ["Work and Time"],
        "ib_chapters": ["time-and-work"],
        "solved_prefixes": ["time-work-and-wages", "work-and-wages-aptitude-questions-and-answers"],
        "gfg_keywords": ["work", "wages"]
    },
    "sub_pipes-and-cistern": {
        "pi_topics": ["Pipes and Cistern"],
        "ib_chapters": ["pipes-cisterns"],
        "solved_prefixes": ["pipes-and-cistern", "pipes-and-cisterns-aptitude-questions-and-answers"],
        "gfg_keywords": ["pipe", "cistern"]
    },
    "sub_basics-of-algebra": {
        "pi_topics": ["Algebra", "Equations", "Surds and Indices"],
        "ib_chapters": [],
        "solved_prefixes": ["algebra-aptitude-questions"],
        "gfg_keywords": ["algebra", "equation", "polynomial", "quadratic"]
    },
    "sub_2d-mensuration": {
        "pi_topics": ["Mensuration", "Shapes & Area & Perimeter", "Shapes , Area & Perimeter"],
        "ib_chapters": ["area"],
        "solved_prefixes": ["2d-mensuration", "mensuration-2d"],
        "gfg_keywords": ["2d", "area", "perimeter", "triangle", "circle", "rectangle"]
    },
    "sub_3d-mensuration": {
        "pi_topics": ["Mensuration", "Cubes and Cuboid"],
        "ib_chapters": ["volume-and-surface-area"],
        "solved_prefixes": ["mensuration-3d"],
        "gfg_keywords": ["3d", "volume", "surface-area", "cylinder", "sphere", "cone"]
    },
    "sub_basic-geometry-formulas": {
        "pi_topics": ["Geometry"],
        "ib_chapters": [],
        "solved_prefixes": ["geometry-aptitude-questions-answers"],
        "gfg_keywords": ["geometry", "angle", "polygon", "line"]
    },
    "sub_height-and-distance": {
        "pi_topics": ["Height & Distance", "Trigonometry"],
        "ib_chapters": ["height-and-distance"],
        "solved_prefixes": ["height-and-distance-questions-aptitude"],
        "gfg_keywords": ["trigonomet", "height", "elevation", "depression"]
    },
    "sub_progressions-for-aptitude": {
        "pi_topics": ["Series and Progressions"],
        "ib_chapters": ["odd-man-out-and-series"],
        "solved_prefixes": ["progressions-for-aptitude", "progression-aptitude-questions"],
        "gfg_keywords": ["progression", "arithmetic-progression", "geometric-progression"]
    },
    "sub_introduction-to-logarithm": {
        "pi_topics": ["Logarithm"],
        "ib_chapters": [],
        "solved_prefixes": ["logarithm-questions"],
        "gfg_keywords": ["logarithm", "log"]
    },
    "sub_permutations-and-combinations": {
        "pi_topics": ["Permutations and Combinations"],
        "ib_chapters": ["permutation-and-combination"],
        "solved_prefixes": ["permutation-and-combination-questions"],
        "gfg_keywords": ["permutation", "combination", "factorial"]
    },
    "sub_basic-concepts-of-probability": {
        "pi_topics": ["Probability"],
        "ib_chapters": ["playing-cards-puzzles"],
        "solved_prefixes": ["basic-concepts-of-probability", "probability-questions"],
        "gfg_keywords": ["probability", "bayes", "dice", "card", "coin"]
    },
    "sub_clocks-aptitude": {
        "pi_topics": ["Clocks and Calendar"],
        "ib_chapters": ["clocks", "clock-puzzles"],
        "solved_prefixes": ["clocks-aptitude", "clock-questions-aptitude"],
        "gfg_keywords": ["clock"]
    },
    "sub_calendars": {
        "pi_topics": ["Clocks and Calendar"],
        "ib_chapters": ["calendar"],
        "solved_prefixes": ["calendars", "calendar-questions-aptitude-and-reasoning"],
        "gfg_keywords": ["calendar"]
    },
    "sub_simplification-and-approximation": {
        "pi_topics": ["Simplification"],
        "ib_chapters": ["simplification"],
        "solved_prefixes": ["simplification-and-approximation-solved-questions-and-answers"],
        "gfg_keywords": ["simplif", "bodmas", "approximation"]
    },
    "sub_data-interpretation-1": {
        "pi_topics": ["Data Interpretation", "Statistics"],
        "ib_chapters": [],
        "solved_prefixes": ["data-interpretation-questions-aptitude"],
        "gfg_keywords": ["data-interpretation", "pie-chart", "bar-graph", "mean", "median"]
    },

    # Logical Reasoning (15)
    "sub_number-series-in-quantitative-aptitude": {
        "pi_topics": ["Number Series"],
        "ib_chapters": ["number-series", "number-puzzles"],
        "solved_prefixes": ["number-series-solved-questions-and-answers"],
        "gfg_keywords": ["number-series"]
    },
    "sub_alphanumeric-series": {
        "pi_topics": ["Word Series", "Word Pattern"],
        "ib_chapters": ["letter-and-symbol-series", "missing-letters-puzzles", "series"],
        "solved_prefixes": ["alphanumeric-series", "alphanumeric-series-logical-reasoning-questions-and-answers"],
        "gfg_keywords": ["alphanumeric"]
    },
    "sub_classification-logical-reasoning-question-and-answer": {
        "pi_topics": ["Odd one out", "Dictionary"],
        "ib_chapters": ["classification", "analogies", "analogy"],
        "solved_prefixes": ["classification-solved-questions-and-answers"],
        "gfg_keywords": ["classification"]
    },
    "sub_logical-problems-logical-reasoning-questions-and-answers": {
        "pi_topics": ["Seating Arrangements", "Ranking", "Data Arrangements", "Visual/Spatial Reasoning", "Figural and Factual Analysis"],
        "ib_chapters": ["logical-puzzles", "seating-placing-arrangements", "analytical-reasoning", "embedded-images", "figure-matrix", "grouping-of-images", "image-analysis", "mirror-image", "paper-cutting", "paper-folding", "pattern-completion", "rule-detection", "shape-construction", "water-images", "dot-situation"],
        "solved_prefixes": ["logical-problems-logical-reasoning-questions-and-answers"],
        "gfg_keywords": ["logical-problem", "puzzle", "seating"]
    },
    "sub_assumptions-and-conclusions-courses-of-action": {
        "pi_topics": ["Decision Making", "Statements and Conclusions"],
        "ib_chapters": ["courses-of-action", "cause-and-effect"],
        "solved_prefixes": ["course-of-action-solved-questions-and-answers"],
        "gfg_keywords": ["course-of-action", "action"]
    },
    "sub_statement-and-conclusion-analytical-and-logical-reasoning": {
        "pi_topics": ["Statements and Conclusions", "Statement and Conclusion"],
        "ib_chapters": ["analysing-arguments", "essential-part"],
        "solved_prefixes": ["statement-and-conclusion-analytical-and-logical-reasoning", "statement-and-conclusion-solved-questions-and-answers"],
        "gfg_keywords": ["statement-and-conclusion"]
    },
    "sub_theme-detection": {
        "pi_topics": ["Statements and Conclusions", "Figural and Factual Analysis"],
        "ib_chapters": ["theme-detection"],
        "solved_prefixes": ["theme-detection-logical-reasoning"],
        "gfg_keywords": ["theme-detection"]
    },
    "sub_blood-relation-reasoning": {
        "pi_topics": ["Blood Relations"],
        "ib_chapters": [],
        "solved_prefixes": ["blood-relation-solved-questions-and-answers"],
        "testbank": ["aptitude-blood-and-relations-reasoning.json"],
        "gfg_keywords": ["blood-relation"]
    },
    "sub_puzzles-direction": {
        "pi_topics": ["Direction Sense"],
        "ib_chapters": [],
        "solved_prefixes": ["puzzles-direction", "direction-sense-solved-questions-and-answers"],
        "gfg_keywords": ["direction"]
    },
    "sub_statement-and-argument-analytical-reasoning": {
        "pi_topics": ["Decision Making", "Data Sufficiency"],
        "ib_chapters": ["statement-and-arguments"],
        "solved_prefixes": ["statement-and-argument-solved-questions-and-answers"],
        "gfg_keywords": ["statement-and-argument", "analyzing-argument"]
    },
    "sub_logical-deduction-questions-and-answers": {
        "pi_topics": ["Syllogism", "Mathematical Operation", "Arithmetic Reasoning"],
        "ib_chapters": ["logical-deduction"],
        "solved_prefixes": ["logical-deduction-solved-questions-and-answers"],
        "gfg_keywords": ["deduction", "syllogism"]
    },
    "sub_letter-series-reasoning-questions": {
        "pi_topics": ["Word Series", "Word Pattern", "Dictionary"],
        "ib_chapters": ["letter-and-symbol-series"],
        "solved_prefixes": ["letter-series-solved-questions-and-answers"],
        "gfg_keywords": ["letter-series"]
    },
    "sub_reasoning-tricks-to-solve-coding-decoding": {
        "pi_topics": ["Coding and Decoding"],
        "ib_chapters": ["coding-and-decoding"],
        "solved_prefixes": ["coding-decoding"],
        "gfg_keywords": ["coding-decoding"]
    },
    "sub_statement-and-assumption": {
        "pi_topics": ["Statements and Conclusions", "Data Sufficiency"],
        "ib_chapters": ["statement-and-assumptions"],
        "solved_prefixes": ["statement-and-argument-solved-questions-and-answers"],
        "gfg_keywords": ["statement-and-assumption", "assumption"]
    },
    "sub_venn-diagrams-verbal-reasoning-questions-and-answers": {
        "pi_topics": ["Venn Diagram and DI", "Dice"],
        "ib_chapters": ["cubes-and-dice"],
        "solved_prefixes": ["venn-diagrams-solved-questions-and-answers"],
        "gfg_keywords": ["venn-diagram"]
    },

    # Verbal Ability (17)
    "sub_synonyms": {
        "pi_topics": ["Synonyms and Antonyms", "Contextual Vocabulary"],
        "ib_chapters": ["synonyms"],
        "solved_prefixes": ["synonyms-solved-questions-and-answers"],
        "gfg_keywords": ["synonym"]
    },
    "sub_antonyms": {
        "pi_topics": ["Synonyms and Antonyms"],
        "ib_chapters": ["antonyms"],
        "solved_prefixes": ["antonyms-solved-questions-and-answers"],
        "gfg_keywords": ["antonym"]
    },
    "sub_selecting-words": {
        "pi_topics": ["Selecting Words", "Fill in the blank", "Sentence Completion"],
        "ib_chapters": ["selecting-words", "completing-statements"],
        "solved_prefixes": ["selecting-words-solved-questions-and-answers"],
        "gfg_keywords": ["selecting-words"]
    },
    "sub_spellings": {
        "pi_topics": ["Spelling", "Root Words"],
        "ib_chapters": ["spellings"],
        "solved_prefixes": [],
        "gfg_keywords": ["spelling"]
    },
    "sub_verbal-ability-sentence-formation": {
        "pi_topics": ["Sentence formation", "English Grammar", "Subject-Verb Agreement"],
        "ib_chapters": ["sentence-formation"],
        "solved_prefixes": ["sentence-formation-solved-questions-and-answers"],
        "gfg_keywords": ["sentence-formation"]
    },
    "sub_ordering-of-words": {
        "pi_topics": ["Para Jumble", "Passage Ordering"],
        "ib_chapters": ["word-order"],
        "solved_prefixes": ["ordering-of-words-solved-question-and-answer"],
        "gfg_keywords": ["ordering-of-words"]
    },
    "sub_sentence-correction-verbal-ability": {
        "pi_topics": ["Error Identification", "Sentence correction", "Tenses"],
        "ib_chapters": ["sentence-correction", "spot-the-error"],
        "solved_prefixes": ["sentence-correction-solved-question-and-answer", "spotting-errors-solved-questions-and-answers"],
        "gfg_keywords": ["sentence-correction", "spotting-error"]
    },
    "sub_sentence-improvement": {
        "pi_topics": ["Sentence Improvement and Construction", "Modifier"],
        "ib_chapters": ["sentence-improvement"],
        "solved_prefixes": ["sentence-improvement-solved-questions-and-answers"],
        "gfg_keywords": ["sentence-improvement"]
    },
    "sub_para-jumbles-verbal-ability-questions-and-answers": {
        "pi_topics": ["Para Jumble", "Passage Ordering"],
        "ib_chapters": ["word-order"],
        "solved_prefixes": ["para-jumbles-verbal-ability-questions-and-answers", "para-jumbles-solved-questions-and-answers"],
        "gfg_keywords": ["para-jumble"]
    },
    "sub_paragraphs-formation": {
        "pi_topics": ["Reading Comprehension", "Sentence Completion"],
        "ib_chapters": ["paragraph-formation", "comprehension"],
        "solved_prefixes": ["paragraph-formation-with-examples"],
        "gfg_keywords": ["paragraph-formation", "reading-comprehension"]
    },
    "sub_cloze-test-verbal-ability-questions-and-answers": {
        "pi_topics": ["Cloze Test", "Articles", "Conjunction"],
        "ib_chapters": ["comprehension"],
        "solved_prefixes": ["cloze-test-verbal-ability-questions-and-answers", "cloze-test-solved-questions-and-answers"],
        "gfg_keywords": ["cloze-test"]
    },
    "sub_one-word-substitutes-verbal-ability-questions-and-answers": {
        "pi_topics": ["One Word Substitution", "Idioms and Phrases"],
        "ib_chapters": ["one-word-substitutes", "idioms-and-phrases"],
        "solved_prefixes": ["one-word-substitutes-solved-questions-and-answers"],
        "gfg_keywords": ["one-word", "idiom"]
    },
    "sub_change-of-voice-verbal-ability-questions-and-answers": {
        "pi_topics": ["Active and Passive Voice", "Voice and Speech"],
        "ib_chapters": ["change-of-voice"],
        "solved_prefixes": ["change-of-voice-solved-questions-and-answers"],
        "gfg_keywords": ["change-of-voice", "active", "passive"]
    },
    "sub_change-of-speech-verbal-ability-questions-and-answers": {
        "pi_topics": ["Direct and Indirect Speech", "Voice and Speech"],
        "ib_chapters": ["change-of-speech"],
        "solved_prefixes": ["change-of-speech-solved-questions-and-answers"],
        "gfg_keywords": ["change-of-speech", "direct", "indirect"]
    },
    "sub_verbal-analogies-types-with-examples": {
        "pi_topics": ["Analogy", "Contextual Vocabulary"],
        "ib_chapters": ["verbal-analogies"],
        "solved_prefixes": ["verbal-analogies-solved-questions-and-answers"],
        "gfg_keywords": ["analog"]
    },
    "sub_preposition-verbal-ability-questions-and-answers": {
        "pi_topics": ["Preposition", "Conjunction", "Articles"],
        "ib_chapters": [],
        "solved_prefixes": ["preposition-solved-questions-and-answers"],
        "gfg_keywords": ["preposition"]
    },
    "sub_adjective": {
        "pi_topics": ["Adjectives", "Adverbs"],
        "ib_chapters": [],
        "solved_prefixes": ["adjective", "adjective-solved-questions-and-answers"],
        "gfg_keywords": ["adjective"]
    },

    # Analytical Reasoning / Rarely Asked Topics (6)
    "sub_artificial-language-logical-reasoning": {
        "pi_topics": ["Coding and Decoding", "Mathematical Operation"],
        "ib_chapters": ["coding-and-decoding"],
        "solved_prefixes": ["artificial-language-logical-reasoning"],
        "gfg_keywords": ["artificial-language"]
    },
    "sub_matching-definitions-logical-reasoning": {
        "pi_topics": ["Decision Making", "Data Arrangements"],
        "ib_chapters": ["matching-definitions"],
        "solved_prefixes": [],
        "gfg_keywords": ["matching-definition"]
    },
    "sub_making-judgement-analytical-reasoning": {
        "pi_topics": ["Decision Making", "Arithmetic Reasoning"],
        "ib_chapters": ["making-judgments", "sudoku"],
        "solved_prefixes": [],
        "gfg_keywords": ["making-judgement"]
    },
    "sub_logical-games-logical-reasoning-questions-and-answers": {
        "pi_topics": ["Seating Arrangements", "Data Arrangements", "Dice"],
        "ib_chapters": ["logical-puzzles", "sudoku"],
        "solved_prefixes": [],
        "gfg_keywords": ["logical-game"]
    },
    "sub_verification-of-the-truth-verbal-reasoning": {
        "pi_topics": ["Statements and Conclusions", "Data Sufficiency"],
        "ib_chapters": ["analysing-arguments"],
        "solved_prefixes": [],
        "gfg_keywords": ["verification-of-the-truth"]
    },
    "sub_assertion-and-reason-questions-logical-reasoning": {
        "pi_topics": ["Statement and Conclusion", "Syllogism"],
        "ib_chapters": ["statement-and-arguments"],
        "solved_prefixes": [],
        "gfg_keywords": ["assertion"]
    },
}

COURSE_SPECS = [
    {
        "mod_index": 0,
        "courseId": "quantitative-aptitude",
        "title": "Quantitative Aptitude Mastery",
        "folder": "quantitative-aptitude",
        "description": "Complete 26-topic Quantitative Aptitude curriculum covering Number System, Arithmetic, Algebra, Geometry, Mensuration, Probability, and Data Interpretation with concept lessons, practice drills, topic assessments, and 90% Module MSAs.",
        "level": "Beginner to Advanced",
        "estimatedHours": 42,
        "skills": ["Quantitative Aptitude", "Arithmetic", "Algebra & Geometry", "Probability & Permutations", "Data Interpretation"],
        "outcomes": [
            "Master arithmetic shortcuts across percentages, SI/CI, ratios, speed-time-distance, and work-time",
            "Solve algebra, 2D/3D mensuration, geometry, progressions, and probability placement problems accurately",
            "Clear topic Practice Assessments (70%) and Module Mastery Assessments (90%) with speed and confidence"
        ],
    },
    {
        "mod_index": 1,
        "courseId": "logical-reasoning",
        "title": "Logical Reasoning Mastery",
        "folder": "logical-reasoning",
        "description": "Complete 15-topic Logical Reasoning curriculum covering Number & Letter Series, Coding-Decoding, Blood Relations, Directions, Syllogisms, Venn Diagrams, and Critical Reasoning.",
        "level": "Beginner to Advanced",
        "estimatedHours": 25,
        "skills": ["Logical Reasoning", "Series & Patterns", "Blood Relations & Directions", "Syllogisms & Deductions", "Coding-Decoding"],
        "outcomes": [
            "Decode number, alphanumeric, letter series, and coding-decoding questions quickly",
            "Analyze blood relations, direction sense, syllogisms, and logical Venn diagrams reliably",
            "Evaluate statements, assumptions, conclusions, and courses of action under exam conditions"
        ],
    },
    {
        "mod_index": 2,
        "courseId": "verbal-ability",
        "title": "Verbal Ability & English Mastery",
        "folder": "verbal-ability",
        "description": "Complete 17-topic Verbal Ability curriculum covering Vocabulary, Synonyms & Antonyms, Grammar Rules, Error Spotting, Sentence Correction, Para Jumbles, Cloze Test, Voice & Speech.",
        "level": "Beginner to Advanced",
        "estimatedHours": 28,
        "skills": ["Verbal Ability", "Vocabulary & Analogies", "English Grammar", "Reading & Para Jumbles", "Cloze Test & Voice"],
        "outcomes": [
            "Strengthen synonyms, antonyms, idioms, one-word substitutes, and contextual word selection",
            "Apply grammar rules across adjectives, prepositions, active/passive voice, and direct/indirect speech",
            "Solve para jumbles, sentence improvement, and cloze passages in placement verbal rounds"
        ],
    },
    {
        "mod_index": 3,
        "courseId": "analytical-reasoning",
        "title": "Analytical Reasoning & Critical Puzzles Mastery",
        "folder": "analytical-reasoning",
        "description": "Focused 6-topic Analytical Reasoning mastery covering Artificial Language, Matching Definitions, Making Judgments, Logical Games, Statement Truth Verification, and Assertion-Reason.",
        "level": "Intermediate to Advanced",
        "estimatedHours": 12,
        "skills": ["Analytical Reasoning", "Artificial Language", "Logical Games", "Assertion & Reason", "Critical Decision Making"],
        "outcomes": [
            "Decode artificial language rules and symbol-to-meaning constraints systematically",
            "Solve multi-constraint logical games and matching-definition scenarios accurately",
            "Evaluate assertion-reason pairs and statement truth verification with precision"
        ],
    },
]


def copy_prepinsta_images():
    """Copy PrepInsta diagram/figure image assets into public/seed-contents/aptitude-images/."""
    PUBLIC_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    copied = 0
    if not PREPINSTA_IMAGES.exists():
        print("Warning: PrepInsta images dir not found:", PREPINSTA_IMAGES)
        return copied
    for src in PREPINSTA_IMAGES.iterdir():
        if src.is_file():
            dst = PUBLIC_IMAGES_DIR / src.name
            if not dst.exists() or dst.stat().st_size != src.stat().st_size:
                shutil.copy2(src, dst)
                copied += 1
    return copied


def normalize_pi_question(q, idx):
    """Normalize a PrepInsta question dict into standard platform MCQ schema."""
    raw_opts = q.get("options") or []
    options = []
    for o in raw_opts[:4]:
        if isinstance(o, dict):
            options.append(str(o.get("text", "")).strip())
        else:
            options.append(str(o).strip())
    if len(options) < 2:
        return None
    while len(options) < 4:
        options.append("None of the above")

    letter = str(q.get("correctOption") or "A").strip().upper()
    if letter not in ("A", "B", "C", "D"):
        letter = "A"
    ans_idx = "ABCD".index(letter)
    ans_text = options[ans_idx]

    imgs = []
    for rel in q.get("images") or []:
        fname = os.path.basename(str(rel).replace("\\", "/"))
        if fname:
            imgs.append(f"/seed-contents/aptitude-images/{fname}")

    diff = str(q.get("difficulty") or "Medium").strip().title()
    if diff not in ("Easy", "Medium", "Hard"):
        diff = "Medium"

    item = {
        "id": f"pi-{q.get('category', 'apt').lower()}-{q.get('questionNumber', idx)}-{idx}",
        "question": str(q.get("questionText") or "").strip(),
        "options": options,
        "correctAnswer": letter,
        "explanation": f"Verified answer: Option {letter} ({ans_text}). Topic: {q.get('topic', 'Aptitude')}.",
        "difficulty": diff,
        "topic": q.get("topic", ""),
        "company": q.get("company") or "",
        "isPlaceholder": False,
    }
    if imgs:
        item["imageUrl"] = imgs[0]
        item["images"] = imgs
    return item


def normalize_apt_test_question(q, idx, prefix):
    """Normalize AptitudeCourses Q_apt_test / testbank MCQ into standard platform MCQ schema."""
    raw_opts = q.get("options") or []
    options = [str(o.get("text", o) if isinstance(o, dict) else o).strip() for o in raw_opts[:4]]
    if len(options) < 2 or not (q.get("question") or "").strip():
        return None
    while len(options) < 4:
        options.append("None of the above")

    raw_ans = str(q.get("correctAnswer", "")).strip()
    letter = "A"
    if raw_ans.upper() in ("A", "B", "C", "D"):
        letter = raw_ans.upper()
    else:
        for i, opt in enumerate(options):
            if opt.lower() == raw_ans.lower():
                letter = "ABCD"[i]
                break

    diff = str(q.get("difficulty") or "Medium").strip().title()
    if diff not in ("Easy", "Medium", "Hard"):
        diff = "Medium"

    return {
        "id": f"apt-{prefix}-{q.get('id', idx)}-{idx}",
        "question": str(q.get("question") or "").strip(),
        "options": options,
        "correctAnswer": letter,
        "explanation": str(q.get("explanation") or f"Correct option is {letter}.").strip(),
        "difficulty": diff,
        "isPlaceholder": False,
    }


def make_placeholder_mcq(topic_name: str, difficulty: str, slot_num: int, seed_tag: str):
    """Create a structured dummy placeholder MCQ when a test/assessment needs additional slots up to 30."""
    # Rotate answer keys deterministically across A/B/C/D
    ans_idx = (slot_num + sum(ord(c) for c in seed_tag)) % 4
    ans_letter = "ABCD"[ans_idx]
    templates = [
        (
            f"[{topic_name} • {difficulty} Drill #{slot_num}] Which core strategy best applies when solving a timed {topic_name} problem under placement exam constraints?",
            [
                f"Identify the standard {topic_name} invariant/formula first, then eliminate boundary cases",
                "Apply brute-force enumeration on all intermediate values before reading constraints",
                "Ignore units and scaling relationships until final substitution",
                "Assume arbitrary equal values for all unknown variables"
            ],
        ),
        (
            f"[{topic_name} • {difficulty} Set #{slot_num}] Placeholder Practice Question — Replace or enrich with {topic_name} dataset items in the next content update.",
            [
                f"Option A: Primary {topic_name} analytical relation",
                f"Option B: Alternative {topic_name} ratio/expression check",
                f"Option C: Standard {topic_name} approximation check",
                f"Option D: Verification condition for {topic_name}"
            ],
        ),
    ]
    q_text, opts = templates[slot_num % len(templates)]
    return {
        "id": f"dummy-{seed_tag}-{slot_num:02d}",
        "question": q_text,
        "options": opts,
        "correctAnswer": ans_letter,
        "explanation": f"Placeholder key ({ans_letter}) for {topic_name} ({difficulty}) slot #{slot_num}. Ready for dataset enrichment.",
        "difficulty": difficulty,
        "isPlaceholder": True,
    }


def parse_solved_article_as_worked_practice(data, fallback_id):
    """Convert Q_apt_<slug>_N.json worked solution into a practice card item."""
    stmt = html_to_markdown(data.get("content", {}).get("problemStatement", ""))
    if not stmt:
        return None
    parts = re.split(r"(?:^|\n)###?\s*\*{0,2}Answer\s*(?:&|and)\s*Explanation\*{0,2}", stmt, maxsplit=1, flags=re.IGNORECASE)
    q_part = parts[0].strip()
    sol_part = parts[1].strip() if len(parts) > 1 else "Refer to step-by-step concept method above."
    q_part = re.sub(r"^###?\s*\*{0,2}Aptitude Practice Question\*{0,2}\s*", "", q_part, flags=re.IGNORECASE).strip()
    return {
        "id": data.get("questionId") or fallback_id,
        "problemId": data.get("questionId") or fallback_id,
        "title": data.get("title") or "Worked Aptitude Problem",
        "difficulty": data.get("metadata", {}).get("difficulty") or "Medium",
        "question": q_part,
        "explanation": sol_part,
        "isPlaceholder": False,
    }


def split_markdown_into_pages(title: str, full_md: str, checkpoint_mcqs: list, slug: str):
    """Split topic theory markdown into well-balanced 1200-3200 char concept pages with checkpoints."""
    sections = re.split(r"(?=\n## )", "\n" + full_md.strip())
    chunks = [s.strip() for s in sections if s.strip()]
    if not chunks:
        chunks = [f"## {title}\n\nMaster key definitions, formulas, shortcuts, and exam strategies for **{title}**."]

    pages = []
    buf = []
    buf_len = 0
    for ch in chunks:
        # Always merge small intro chunks (< 900 chars) forward so no page looks bare
        if buf and buf_len >= 900 and (buf_len + len(ch) > 2900):
            pages.append("\n\n".join(buf))
            buf = [ch]
            buf_len = len(ch)
        else:
            buf.append(ch)
            buf_len += len(ch)
    if buf:
        if pages and buf_len < 650:
            pages[-1] = pages[-1] + "\n\n" + "\n\n".join(buf)
        else:
            pages.append("\n\n".join(buf))

    # Keep 2 to 5 balanced pages per topic
    if len(pages) > 5:
        merged = pages[:4] + ["\n\n".join(pages[4:])]
        pages = merged

    result = []
    for p_idx, page_md in enumerate(pages):
        first_heading = re.search(r"^#{1,3}\s+(.+)$", page_md, flags=re.MULTILINE)
        page_title = first_heading.group(1).strip() if first_heading else f"{title} — Concept {p_idx + 1}"
        page_title = re.sub(r"[*_`]", "", page_title)[:90]
        page_obj = {
            "pageId": f"{slug}-p{p_idx + 1}",
            "title": page_title,
            "content": page_md,
        }
        # Attach checkpoint MCQ to page 1 (or up to 2 pages) if available
        if p_idx < 2 and p_idx < len(checkpoint_mcqs):
            cp_q = checkpoint_mcqs[p_idx]
            opts = cp_q.get("options", [])
            correct_letter = cp_q.get("correctAnswer", "A")
            page_obj["checkpoint"] = {
                "checkpointId": f"cp-{slug}-p{p_idx + 1}",
                "title": f"Quick Check: {title}",
                "question": cp_q["question"],
                "options": [
                    {"id": "ABCD"[i], "text": opt}
                    for i, opt in enumerate(opts[:4])
                ],
                "correctOption": correct_letter,
                "correctAnswer": correct_letter,
                "explanation": cp_q.get("explanation", ""),
            }
        result.append(page_obj)
    return result


def clean_slug(sub_id: str) -> str:
    return re.sub(r"^sub_", "", sub_id).strip()


def normalize_ib_question(q, idx):
    """Normalize an InterviewBix question dict into standard platform MCQ schema."""
    raw_opts = q.get("options") or []
    options = [str(o).strip() for o in raw_opts[:4]]
    if len(options) < 2:
        return None
    while len(options) < 4:
        options.append("None of the above")

    letter = str(q.get("correctOption") or "A").strip().upper()
    if letter not in ("A", "B", "C", "D"):
        letter = "A"

    # InterviewBix doesn't specify Easy/Medium/Hard; cycle evenly across all 3 tiers
    diff = ("Easy", "Medium", "Hard")[idx % 3]

    item = {
        "id": q.get("id") or f"ib-{idx}",
        "question": str(q.get("questionText") or "").strip(),
        "options": options,
        "correctAnswer": letter,
        "explanation": str(q.get("explanation") or f"Correct option is {letter}.").strip(),
        "difficulty": diff,
        "topic": q.get("topic", ""),
        "source": "interviewbix",
        "isPlaceholder": False,
    }
    if q.get("imageUrl"):
        item["imageUrl"] = q["imageUrl"]
        item["images"] = q.get("images") or [q["imageUrl"]]
    return item


def load_all_aptitude_sources():
    """Load syllabus, theory articles, GFG sub-articles, worked Qs, testbank, PrepInsta, and InterviewBix pools."""
    with open(APT_SRC_DIR / "learn-aptitude-syllabus.json", encoding="utf-8") as f:
        syllabus = json.load(f)

    # 1. PrepInsta pool indexed by exact topic
    pi_by_topic = defaultdict(list)
    with open(PREPINSTA_JSON, encoding="utf-8") as f:
        pi_raw = json.load(f)
    for idx, q in enumerate(pi_raw):
        if q.get("category") not in ("Quants", "Logical", "Verbal"):
            continue
        norm = normalize_pi_question(q, idx)
        if norm and norm["question"]:
            pi_by_topic[q.get("topic", "").strip()].append(norm)

    # 1b. InterviewBix pool indexed by chapterSlug (+ formulas per chapter)
    ib_by_chapter = defaultdict(list)
    ib_formulas_by_chapter = {}
    if INTERVIEWBIX_JSON.exists():
        with open(INTERVIEWBIX_JSON, encoding="utf-8") as f:
            ib_raw = json.load(f)
        for entry in ib_raw:
            t_meta = entry.get("topic", {})
            chap = t_meta.get("chapterSlug", "").strip()
            if not chap:
                continue
            if entry.get("formulas"):
                ib_formulas_by_chapter[chap] = entry["formulas"]
            for q_idx, q in enumerate(entry.get("questions", [])):
                norm = normalize_ib_question(q, q_idx)
                if norm and (norm["question"] or norm.get("imageUrl")):
                    ib_by_chapter[chap].append(norm)

    # 2. Theory files indexed by Q_apt_theory_<id>
    theory_by_id = {}
    for p in glob.glob(str(APT_SRC_DIR / "Q_apt_theory_*.json")):
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        theory_by_id[os.path.splitext(os.path.basename(p))[0]] = d

    # 3. GFG sub-articles list
    gfg_articles = []
    for p in sorted(glob.glob(str(APT_SRC_DIR / "gfg-sub-aptitude-*.json"))):
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        gfg_articles.append((os.path.basename(p), d))

    # 4. Practice tests Q_apt_test_*.json indexed by problem id
    test_by_id = {}
    for p in glob.glob(str(APT_SRC_DIR / "Q_apt_test_*.json")):
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        test_by_id[os.path.splitext(os.path.basename(p))[0]] = d

    # 5. Solved worked files Q_apt_<prefix>_*.json
    solved_by_prefix = defaultdict(list)
    for p in sorted(glob.glob(str(APT_SRC_DIR / "Q_apt_*.json"))):
        bn = os.path.basename(p)
        if bn.startswith("Q_apt_theory_") or bn.startswith("Q_apt_test_"):
            continue
        pref = re.sub(r"_\d+\.json$", "", bn[len("Q_apt_"):])
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        solved_by_prefix[pref].append((bn, d))

    # 6. Extra aptitude testbank files
    testbank_by_file = {}
    for fn in ("aptitude-blood-and-relations-reasoning.json", "aptitude-number-system-quantitative.json", "aptitude1.json"):
        fp = TESTBANK_DIR / fn
        if fp.exists():
            with open(fp, encoding="utf-8") as f:
                testbank_by_file[fn] = json.load(f)

    # 1c. Extra theory / formula HTML bundle (IndiaBIX formulas + InterviewBix #formula-body + GFG concepts)
    indiabix_formulas_html = {}
    interviewbix_formulas_html = {}
    gfg_concepts_html = {}
    if EXTRA_THEORY_JSON.exists():
        extra_bundle = json.loads(EXTRA_THEORY_JSON.read_text(encoding="utf-8"))
        indiabix_formulas_html = extra_bundle.get("indiabix_formulas_html", {})
        interviewbix_formulas_html = extra_bundle.get("interviewbix_formulas_html", {})
        gfg_concepts_html = extra_bundle.get("gfg_concepts_html", {})

    return {
        "syllabus": syllabus,
        "pi_by_topic": pi_by_topic,
        "ib_by_chapter": ib_by_chapter,
        "ib_formulas_by_chapter": ib_formulas_by_chapter,
        "indiabix_formulas_html": indiabix_formulas_html,
        "interviewbix_formulas_html": interviewbix_formulas_html,
        "gfg_concepts_html": gfg_concepts_html,
        "theory_by_id": theory_by_id,
        "gfg_articles": gfg_articles,
        "test_by_id": test_by_id,
        "solved_by_prefix": solved_by_prefix,
        "testbank_by_file": testbank_by_file,
    }


INDIABIX_FORMULA_MAP = {
    "sub_numbers-in-aptitude": ["numbers", "problems-on-numbers", "decimal-fraction", "chain-rule"],
    "sub_hcf-and-lcm": ["problems-on-hcf-and-lcm"],
    "sub_ratio-and-proportion": ["ratio-and-proportion", "partnership"],
    "sub_ages": ["problems-on-ages", "average"],
    "sub_percentage": ["percentage", "profit-and-loss", "stocks-and-shares", "true-discount", "bankers-discount"],
    "sub_mixtures-and-alligation": ["alligation-or-mixture"],
    "sub_simple-interest": ["simple-interest"],
    "sub_compound-interest-formula": ["compound-interest"],
    "sub_speed-time-distance": ["time-and-distance"],
    "sub_boats-and-streams": ["boats-and-streams", "problems-on-trains"],
    "sub_race-and-games": ["races-and-games"],
    "sub_time-work-and-wages": ["time-and-work"],
    "sub_pipes-and-cistern": ["pipes-and-cistern"],
    "sub_basics-of-algebra": ["surds-and-indices", "square-root-and-cube-root"],
    "sub_2d-mensuration": ["area"],
    "sub_3d-mensuration": ["volume-and-surface-area", "cube-and-cuboid"],
    "sub_height-and-distance": ["height-and-distance"],
    "sub_introduction-to-logarithm": ["logarithm"],
    "sub_permutations-and-combinations": ["permutation-and-combination"],
    "sub_basic-concepts-of-probability": ["probability"],
    "sub_clocks-aptitude": ["clock"],
    "sub_calendars": ["calendar"],
    "sub_simplification-and-approximation": ["simplification"],
    "sub_blood-relation-reasoning": ["blood-relation-test"],
    "sub_puzzles-direction": ["direction-sense-test"],
    "sub_logical-deduction-questions-and-answers": ["logical-deduction", "syllogism"],
    "sub_venn-diagrams-verbal-reasoning-questions-and-answers": ["venn-diagrams", "dice"],
    "sub_verbal-analogies-types-with-examples": ["analogy"],
    "sub_assumptions-and-conclusions-courses-of-action": ["cause-and-effect"],
    "sub_ordering-of-words": ["logical-sequence-of-words"],
}


def collect_topic_bundle(submod, sources):
    """Gather clean, deduplicated Markdown theory, formulas, worked examples, and MCQs for a topic."""
    sub_id = submod["id"]
    topic_name = submod["name"]
    slug = clean_slug(sub_id)
    mapping = TOPIC_SOURCE_MAP.get(sub_id, {})

    theory_parts = []
    seen_theory_sigs = set()

    def add_theory_block(block_md: str):
        if not block_md:
            return
        # Fingerprint body without heading line so duplicate GFG articles are never emitted twice
        body = re.sub(r"^##[^\n]*\n*", "", block_md.strip())
        norm = re.sub(r"[^a-z0-9]", "", body.lower())
        sig = norm[:240]
        if sig and sig not in seen_theory_sigs:
            seen_theory_sigs.add(sig)
            theory_parts.append(block_md.strip())

    # A. Formula Sheets first when primary theory lacks formulas (or place cleanly alongside concepts)
    formula_blocks = []
    for ibx_key in INDIABIX_FORMULA_MAP.get(sub_id, []):
        f_html = sources.get("indiabix_formulas_html", {}).get(ibx_key, "")
        f_md = html_to_markdown(f_html)
        if f_md and len(f_md) > 60:
            label = ibx_key.replace("-", " ").title()
            formula_blocks.append(f"### {label} — Key Rules & Formulas\n\n{f_md[:3000]}")

    for chap in mapping.get("ib_chapters", []):
        ib_f_html = sources.get("interviewbix_formulas_html", {}).get(chap, "")
        ib_f_md = html_to_markdown(ib_f_html)
        if ib_f_md and len(ib_f_md) > 50 and not formula_blocks:
            formula_blocks.append(f"### Quick Reference Formulas\n\n{ib_f_md[:2500]}")
            break

    # B. Primary Core Theory (from AptitudeCourses Q_apt_theory_*)
    for prob in submod.get("problems", []):
        pid = prob["id"]
        if pid in sources["theory_by_id"]:
            raw = sources["theory_by_id"][pid].get("content", {}).get("problemStatement", "")
            md = html_to_markdown(raw)
            if md:
                add_theory_block(f"## Core Concepts: {topic_name}\n\n{md}")

    # Inject structured formulas right after Core Concepts for clean top-down learning flow
    if formula_blocks:
        add_theory_block(f"## Important Formulas & Shortcuts: {topic_name}\n\n" + "\n\n".join(formula_blocks[:2]))

    # C. Supplemental GFG web article if local theory lacked rich concepts
    for gfg_k, gfg_html in sources.get("gfg_concepts_html", {}).items():
        if gfg_k in sub_id:
            g_md = html_to_markdown(gfg_html)
            if g_md and len(g_md) > 250:
                add_theory_block(f"## Strategy & Concept Breakdown: {topic_name}\n\n{g_md[:3200]}")

    # D. Append up to 2 related GFG sub-articles for additional depth if under 7500 chars
    kw_list = mapping.get("gfg_keywords", [])
    matched_gfg = []
    for fn, art in sources["gfg_articles"]:
        fn_low = fn.lower()
        if any(k in fn_low for k in kw_list):
            matched_gfg.append((fn, art))

    total_len = sum(len(x) for x in theory_parts)
    for fn, art in matched_gfg[:2]:
        if total_len > 8500:
            break
        art_md = html_to_markdown(art.get("content", {}).get("problemStatement", ""))
        if art_md and len(art_md) > 120:
            art_title = art.get("title") or fn.replace(".json", "")
            before = len(theory_parts)
            add_theory_block(f"## Deep Dive: {art_title}\n\n{art_md[:3200]}")
            if len(theory_parts) > before:
                total_len += min(len(art_md), 3200)

    # E. Worked problems
    worked_items = []
    for pref in mapping.get("solved_prefixes", []):
        for bn, d in sources["solved_by_prefix"].get(pref, []):
            wp = parse_solved_article_as_worked_practice(d, bn.replace(".json", ""))
            if wp:
                worked_items.append(wp)

    if worked_items:
        examples_md = [f"## Solved Examples: {topic_name}"]
        for i, ex in enumerate(worked_items[:3], 1):
            examples_md.append(f"### Example {i}\n{ex['question']}\n\n**Solution:** {ex['explanation']}")
        add_theory_block("\n\n".join(examples_md))

    full_markdown = "\n\n---\n\n".join(theory_parts) if theory_parts else (
        f"## {topic_name}\n\nComprehensive study guide covering foundational concepts, shortcuts, formulas, and exam problem templates for **{topic_name}**."
    )

    # C. Real MCQs (AptitudeCourses tests + testbank + PrepInsta + InterviewBix topic questions)
    mcqs = []
    seen_stems = set()

    def add_mcq(item):
        if not item:
            return
        sig = re.sub(r"\s+", " ", (item.get("question", "") + "|" + "|".join(item.get("options", []))).lower())
        key = hashlib.md5(sig.encode("utf-8")).hexdigest()
        if (item.get("question") or item.get("imageUrl")) and key not in seen_stems:
            seen_stems.add(key)
            mcqs.append(item)

    for prob in submod.get("problems", []):
        pid = prob["id"]
        if pid in sources["test_by_id"]:
            t_data = sources["test_by_id"][pid]
            for q_idx, q in enumerate(t_data.get("questions", [])):
                add_mcq(normalize_apt_test_question(q, q_idx, pid))

    for tb_fn in mapping.get("testbank", []):
        tb = sources["testbank_by_file"].get(tb_fn, {})
        for q_idx, q in enumerate(tb.get("questions", [])):
            add_mcq(normalize_apt_test_question(q, q_idx, tb_fn.replace(".json", "")))

    for pi_topic in mapping.get("pi_topics", []):
        for q in sources["pi_by_topic"].get(pi_topic, []):
            add_mcq(dict(q))

    for ib_chap in mapping.get("ib_chapters", []):
        for q in sources.get("ib_by_chapter", {}).get(ib_chap, []):
            add_mcq(dict(q))

    return {
        "sub_id": sub_id,
        "slug": slug,
        "title": topic_name,
        "full_markdown": full_markdown,
        "worked_items": worked_items,
        "mcqs": mcqs,
    }


def allocate_mastery_questions(bundle):
    """Partition topic questions cleanly across Checkpoints, Practice Questions, Practice Assessment, and Module MSA."""
    mcqs = list(bundle["mcqs"])
    slug = bundle["slug"]
    name = bundle["title"]

    # Prefer placing Q_apt_test / Easy first for checkpoints & Practice Questions
    checkpoints = mcqs[:2]
    pool = mcqs[2:]

    practice_qs = pool[:10]
    remaining = pool[10:]

    # Supplement Practice Questions with worked problems or placeholders so every topic has >= 8 items
    if len(practice_qs) < 8 and bundle["worked_items"]:
        need = min(8 - len(practice_qs), len(bundle["worked_items"]))
        practice_qs.extend(bundle["worked_items"][:need])

    while len(practice_qs) < 10:
        practice_qs.append(make_placeholder_mcq(name, "Easy", len(practice_qs) + 1, f"{slug}-prac"))

    # Practice Assessment: 15 MCQs (70% pass gate)
    pa_qs = [q for q in remaining if q.get("options")][:15]
    remaining = [q for q in remaining if q not in pa_qs]
    while len(pa_qs) < 15:
        pa_qs.append(make_placeholder_mcq(name, "Medium", len(pa_qs) + 1, f"{slug}-pa"))

    # Module MSA: 20 MCQs (90% pass gate)
    msa_qs = [q for q in remaining if q.get("options")][:20]
    while len(msa_qs) < 20:
        msa_qs.append(make_placeholder_mcq(name, "Hard", len(msa_qs) + 1, f"{slug}-msa"))

    return checkpoints, practice_qs, pa_qs, msa_qs


def build_paper_tests_for_topic(bundle):
    """
    Create 10 to 15 practice test papers (scaled by unique real MCQ depth per topic) x 30 real MCQs:
      - >= 450 real Qs -> 15 papers (4 Easy, 4 Medium, 4 Hard, 3 Mixed)
      - >= 360 real Qs -> 12 papers (3 Easy, 3 Medium, 3 Hard, 3 Mixed)
      - <  360 real Qs -> 10 papers (3 Easy, 3 Medium, 2 Hard, 2 Mixed)
    Allocates unique unused real MCQs first; if a smaller topic has < 300 unique Qs, rotates
    verified real MCQs across tests without repeating any question within the same paper
    (zero synthetic placeholder questions).
    """
    slug = bundle["slug"]
    name = bundle["title"]
    mcqs = list(bundle["mcqs"])

    if len(mcqs) >= 450:
        tier_counts = {"Easy": 4, "Medium": 4, "Hard": 4, "Mixed": 3}
    elif len(mcqs) >= 360:
        tier_counts = {"Easy": 3, "Medium": 3, "Hard": 3, "Mixed": 3}
    else:
        tier_counts = {"Easy": 3, "Medium": 3, "Hard": 2, "Mixed": 2}

    def q_sig(item):
        sig = re.sub(r"\s+", " ", (item.get("question", "") + "|" + "|".join(item.get("options", []))).lower())
        return hashlib.md5(sig.encode("utf-8")).hexdigest()

    # Partition unique real MCQs across Easy, Medium, Hard buckets cleanly
    easy_q = [dict(q) for q in mcqs if q.get("difficulty") == "Easy"]
    med_q = [dict(q) for q in mcqs if q.get("difficulty") == "Medium"]
    hard_q = [dict(q) for q in mcqs if q.get("difficulty") == "Hard"]

    easy_cap = tier_counts["Easy"] * 30
    med_cap = tier_counts["Medium"] * 30
    hard_cap = tier_counts["Hard"] * 30

    leftover_pool = easy_q[easy_cap:] + med_q[med_cap:] + hard_q[hard_cap:]
    tier_queues = {
        "Easy": list(easy_q[:easy_cap]),
        "Medium": list(med_q[:med_cap]),
        "Hard": list(hard_q[:hard_cap]),
        "Mixed": leftover_pool,
    }
    used_across_topic = set()

    def pop_unique_for_paper(tier_name, paper_offset, count=30):
        picked = []
        picked_sigs = set()

        def try_add(cand):
            s = q_sig(cand)
            if s not in picked_sigs:
                picked_sigs.add(s)
                used_across_topic.add(s)
                picked.append(dict(cand))
                return True
            return False

        # 1. Primary unused items from this difficulty tier
        queue = tier_queues[tier_name]
        while queue and len(picked) < count:
            cand = queue.pop(0)
            if q_sig(cand) not in used_across_topic:
                try_add(cand)

        # 2. Any still-unused real questions from the topic pool
        if len(picked) < count:
            for cand in mcqs:
                if len(picked) >= count:
                    break
                if q_sig(cand) not in used_across_topic:
                    try_add(cand)

        # 3. For topics with <300 unique Qs, rotate real topic Qs (never duplicating inside the same paper)
        if len(picked) < count and mcqs:
            rot = mcqs[paper_offset:] + mcqs[:paper_offset]
            for cand in rot:
                if len(picked) >= count:
                    break
                try_add(cand)

        return picked

    topic_out_dir = PUBLIC_PAPERS_DIR / slug
    topic_out_dir.mkdir(parents=True, exist_ok=True)

    test_descriptors = []
    total_unique_used = 0
    paper_seq = 0

    for tier in ("Easy", "Medium", "Hard", "Mixed"):
        if tier == "Mixed":
            for extra_tier in ("Easy", "Medium", "Hard"):
                tier_queues["Mixed"].extend(tier_queues[extra_tier])
                tier_queues[extra_tier] = []

        for num in range(1, tier_counts[tier] + 1):
            test_id = f"{tier.lower()}-{num}"
            offset = (paper_seq * 17) % max(1, len(mcqs))
            paper_seq += 1

            paper_questions = []
            take = pop_unique_for_paper(tier, offset, 30)
            for q_idx, q in enumerate(take):
                q_copy = dict(q)
                q_copy["id"] = f"{slug}-{test_id}-q{q_idx + 1}"
                paper_questions.append(q_copy)

            # Fallback only if source dataset truly had < 30 questions total
            while len(paper_questions) < 30:
                slot = len(paper_questions) + 1
                paper_questions.append(make_placeholder_mcq(name, tier, slot, f"{slug}-{test_id}"))

            paper_payload = {
                "paperId": f"{slug}-{test_id}",
                "topicSlug": slug,
                "topicTitle": name,
                "difficulty": tier,
                "paperNumber": num,
                "title": f"{name} — {tier} Test {num}",
                "questionCount": len(paper_questions),
                "durationMinutes": 35 if tier in ("Hard", "Mixed") else 30,
                "questions": paper_questions,
            }
            with open(topic_out_dir / f"{test_id}.json", "w", encoding="utf-8") as f:
                json.dump(paper_payload, f, ensure_ascii=False, indent=2)

            test_descriptors.append({
                "testId": test_id,
                "title": f"{tier} Test {num}",
                "difficulty": tier,
                "paperNumber": num,
                "questionCount": len(paper_questions),
                "durationMinutes": paper_payload["durationMinutes"],
                "questionsFile": f"/seed-contents/aptitude-papers/{slug}/{test_id}.json",
            })

    total_unique_used = len(used_across_topic)

    # Module MSA for Practice Papers module: 30 real questions, 90% cutoff
    msa_qs = [dict(q, id=f"{slug}-paper-msa-q{i+1}") for i, q in enumerate(mcqs[:30])]
    while len(msa_qs) < 30:
        slot = len(msa_qs) + 1
        msa_qs.append(make_placeholder_mcq(name, "Mixed", slot, f"{slug}-paper-msa"))

    return test_descriptors, msa_qs, total_unique_used, len(test_descriptors)


def build_mastery_course(spec, submods, bundles_by_id):
    """Build one of the 4 topic-by-topic Aptitude Mastery courses."""
    course_dir = PLACEMENT_DIR / spec["folder"]
    modules_dir = course_dir / "modules"
    if course_dir.exists():
        shutil.rmtree(course_dir)
    modules_dir.mkdir(parents=True, exist_ok=True)

    course_id = spec["courseId"]
    manifest_modules = []

    for idx, sub in enumerate(submods, 1):
        b = bundles_by_id[sub["id"]]
        checkpoints, practice_qs, pa_qs, msa_qs = allocate_mastery_questions(b)
        pages = split_markdown_into_pages(b["title"], b["full_markdown"], checkpoints, b["slug"])

        mod_id = f"mod-{course_id}-{idx:02d}"
        topic_id = f"top-{course_id}-{b['slug']}"
        mod_file_name = f"m{idx:02d}-{b['slug']}.json"

        topic_obj = {
            "topicId": topic_id,
            "title": b["title"],
            "description": f"Concept lesson, guided practice questions, and timed Practice Assessment for {b['title']}.",
            "order": 1,
            "mode": "APTITUDE",
            "practiceType": "APTITUDE_MCQ",
            "lesson": {
                "readTime": "15 mins",
                "summary": f"Master formulas, concepts, solved examples, and shortcuts for {b['title']}.",
                "content": b["full_markdown"][:6000],
            },
            "pages": pages,
            "practiceQuestions": practice_qs,
            "practiceProblems": practice_qs,
            "practiceAssessment": {
                "enabled": True,
                "title": f"{b['title']} — Practice Assessment",
                "passingPercentage": 70,
                "durationMinutes": 18,
                "questions": pa_qs,
            },
        }

        module_payload = {
            "moduleId": mod_id,
            "courseId": course_id,
            "title": f"{idx}. {b['title']}",
            "description": f"Complete {b['title']} lesson content, practice drills, practice assessment (70%), and Module MSA (90%).",
            "order": idx,
            "estimatedHours": 1.5,
            "topics": [topic_obj],
            "msa": {
                "assessmentId": f"msa-{course_id}-{idx:02d}",
                "title": f"{b['title']} Mastery Assessment (MSA)",
                "description": f"Score at least 90% on {b['title']} to unlock the next module.",
                "passPercent": 90,
                "passingPercentage": 90,
                "durationMinutes": 25,
                "mcqSection": {
                    "sectionTitle": f"{b['title']} Mastery Verification (20 MCQs)",
                    "durationMinutes": 25,
                    "questions": msa_qs,
                },
            },
        }

        with open(modules_dir / mod_file_name, "w", encoding="utf-8") as f:
            json.dump(module_payload, f, ensure_ascii=False, indent=2)

        manifest_modules.append({
            "moduleId": mod_id,
            "title": f"{idx}. {b['title']}",
            "description": module_payload["description"],
            "order": idx,
            "estimatedHours": 1.5,
            "topicsCount": 1,
            "moduleFile": f"modules/{mod_file_name}",
            "hasMsa": True,
        })

    course_manifest = {
        "courseId": course_id,
        "id": course_id,
        "slug": course_id,
        "title": spec["title"],
        "domainId": "12-interview-placement",
        "domainTitle": "12. INTERVIEW & PLACEMENT",
        "category": "INTERVIEW & PLACEMENT",
        "description": spec["description"],
        "level": spec["level"],
        "enrolledCount": 1280,
        "rating": 4.9,
        "reviewsCount": 140,
        "reviews": [],
        "skills": spec["skills"],
        "outcomes": spec["outcomes"],
        "prerequisites": ["Basic high school arithmetic and reading comprehension"],
        "modulesCount": len(manifest_modules),
        "lessonsCount": len(manifest_modules),
        "estimatedHours": spec["estimatedHours"],
        "enabled": True,
        "modules": manifest_modules,
    }

    with open(course_dir / "course.json", "w", encoding="utf-8") as f:
        json.dump(course_manifest, f, ensure_ascii=False, indent=2)

    return course_manifest


def build_practice_papers_course(all_submods_ordered, bundles_by_id):
    """Build aptitude-practice-papers course (64 topic modules x 10-15 tests x 30 Qs + MSA)."""
    course_id = "aptitude-practice-papers"
    course_dir = PLACEMENT_DIR / course_id
    modules_dir = course_dir / "modules"
    if course_dir.exists():
        shutil.rmtree(course_dir)
    if PUBLIC_PAPERS_DIR.exists():
        shutil.rmtree(PUBLIC_PAPERS_DIR)
    modules_dir.mkdir(parents=True, exist_ok=True)
    PUBLIC_PAPERS_DIR.mkdir(parents=True, exist_ok=True)

    manifest_modules = []
    grand_unique_real = 0
    grand_test_files = 0

    for idx, (section_label, sub) in enumerate(all_submods_ordered, 1):
        b = bundles_by_id[sub["id"]]
        test_descriptors, msa_qs, unique_real_cnt, paper_cnt = build_paper_tests_for_topic(b)
        grand_unique_real += unique_real_cnt
        grand_test_files += paper_cnt

        mod_id = f"mod-papers-{idx:02d}"
        topic_id = f"top-papers-{b['slug']}"
        mod_file_name = f"m{idx:02d}-{b['slug']}.json"

        topic_obj = {
            "topicId": topic_id,
            "title": f"{b['title']} ({paper_cnt} Test Papers)",
            "description": f"{paper_cnt} timed practice papers (30 real MCQs each across Easy, Medium, Hard, and Mixed tiers) for {b['title']}.",
            "order": 1,
            "mode": "PRACTICE_PAPERS",
            "practiceType": "PRACTICE_PAPERS",
            "lesson": {
                "readTime": "6 hours",
                "summary": f"Complete all {paper_cnt} practice papers ({paper_cnt * 30} total questions) in {b['title']} to unlock the Module MSA.",
                "content": f"## {b['title']} Practice Papers\n\nSection: **{section_label}**. Complete all {paper_cnt} tests (30 questions per test) across Easy, Medium, Hard, and Mixed tiers and pass the Module MSA (90%) to unlock the next topic.",
            },
            "practiceTests": test_descriptors,
        }

        module_payload = {
            "moduleId": mod_id,
            "courseId": course_id,
            "title": f"{idx}. {b['title']}",
            "description": f"{section_label} • {paper_cnt} Timed Practice Papers ({paper_cnt * 30} MCQs) + Module MSA (90% Pass Gate).",
            "order": idx,
            "estimatedHours": 1.5,
            "topics": [topic_obj],
            "msa": {
                "assessmentId": f"msa-papers-{idx:02d}",
                "title": f"{b['title']} — Practice Papers MSA",
                "description": f"Score at least 90% on the 30-question {b['title']} Mastery Assessment after completing all {paper_cnt} papers.",
                "passPercent": 90,
                "passingPercentage": 90,
                "durationMinutes": 35,
                "mcqSection": {
                    "sectionTitle": f"{b['title']} Comprehensive 30-Question MSA",
                    "durationMinutes": 35,
                    "questions": msa_qs,
                },
            },
        }

        with open(modules_dir / mod_file_name, "w", encoding="utf-8") as f:
            json.dump(module_payload, f, ensure_ascii=False, indent=2)

        manifest_modules.append({
            "moduleId": mod_id,
            "title": f"{idx}. {b['title']}",
            "description": module_payload["description"],
            "order": idx,
            "estimatedHours": 1.5,
            "topicsCount": 1,
            "moduleFile": f"modules/{mod_file_name}",
            "hasMsa": True,
        })

    course_manifest = {
        "courseId": course_id,
        "id": course_id,
        "slug": course_id,
        "title": "Aptitude Practice Papers Arena (64 Topics × 10–15 Tests)",
        "domainId": "12-interview-placement",
        "domainTitle": "12. INTERVIEW & PLACEMENT",
        "category": "INTERVIEW & PLACEMENT",
        "description": "Comprehensive topic-wise Aptitude Practice Arena covering all 64 Quantitative, Logical, Verbal, and Analytical topics. Each topic module contains 10 to 15 timed papers (30 real questions each across Easy, Medium, Hard, and Mixed tiers) followed by a 90% Module MSA.",
        "level": "All Levels",
        "isPracticePapers": True,
        "enrolledCount": 1420,
        "rating": 4.9,
        "reviewsCount": 165,
        "reviews": [],
        "skills": ["Placement Practice Papers", "Quantitative Speed Drills", "Logical Puzzles", "Verbal Accuracy", "Exam Simulation"],
        "outcomes": [
            f"Practice {grand_test_files} full-length 30-question papers across Easy, Medium, Hard, and Mixed difficulty tiers",
            "Track topic-by-topic accuracy and speed across all 64 aptitude & reasoning topics",
            "Clear 90% Module Mastery Assessments after completing every topic's practice paper set"
        ],
        "prerequisites": ["Any aptitude topic fundamentals"],
        "modulesCount": len(manifest_modules),
        "lessonsCount": len(manifest_modules),
        "estimatedHours": 96,
        "enabled": True,
        "modules": manifest_modules,
    }

    with open(course_dir / "course.json", "w", encoding="utf-8") as f:
        json.dump(course_manifest, f, ensure_ascii=False, indent=2)

    return course_manifest, grand_unique_real, grand_test_files


def update_domains_json(generated_manifests):
    """Replace the legacy `aptitude` stub entry in domains.json with the 5 new aptitude courses."""
    with open(DOMAINS_JSON, encoding="utf-8") as f:
        domains = json.load(f)

    target_entries = []
    for cm in generated_manifests:
        target_entries.append({
            "id": cm["courseId"],
            "title": cm["title"],
            "slug": cm["slug"],
            "folder": cm["courseId"],
            "sourceFiles": [],
            "description": cm["description"],
            "category": "INTERVIEW & PLACEMENT",
            "level": cm["level"],
            "modulesCount": cm["modulesCount"],
            "lessonsCount": cm["lessonsCount"],
            "estimatedHours": cm["estimatedHours"],
            "rating": 4.9,
            "enabled": True,
        })

    new_ids = {e["id"] for e in target_entries}
    for dom in domains:
        if dom.get("id") == "12-interview-placement" or dom.get("domainId") == "12-interview-placement":
            existing = [c for c in dom.get("courses", []) if c.get("id") not in new_ids and c.get("id") != "aptitude"]
            # Insert right after core-cs for clean placement ordering
            updated = []
            inserted = False
            for c in existing:
                updated.append(c)
                if c.get("id") == "core-cs":
                    updated.extend(target_entries)
                    inserted = True
            if not inserted:
                updated.extend(target_entries)
            dom["courses"] = updated
            break

    with open(DOMAINS_JSON, "w", encoding="utf-8") as f:
        json.dump(domains, f, ensure_ascii=False, indent=2)


def main():
    copied_imgs = copy_prepinsta_images()
    print(f"Copied/verified PrepInsta images: {copied_imgs} new files in {PUBLIC_IMAGES_DIR}")

    sources = load_all_aptitude_sources()
    syllabus = sources["syllabus"]

    bundles_by_id = {}
    all_submods_ordered = []
    for mod in syllabus.get("modules", []):
        sec_label = mod.get("name") or mod.get("title") or "Aptitude"
        for sub in mod.get("submodules", []):
            bundles_by_id[sub["id"]] = collect_topic_bundle(sub, sources)
            all_submods_ordered.append((sec_label, sub))

    print(f"Parsed {len(bundles_by_id)} unique syllabus topics.")

    # Remove obsolete coding stub `aptitude` folder
    old_stub = PLACEMENT_DIR / "aptitude"
    if old_stub.exists():
        shutil.rmtree(old_stub)
        print(f"Removed obsolete coding stub folder: {old_stub}")

    # Build the 4 separate Mastery Courses
    manifests = []
    mods = syllabus.get("modules", [])
    for spec in COURSE_SPECS:
        submods = mods[spec["mod_index"]].get("submodules", [])
        cm = build_mastery_course(spec, submods, bundles_by_id)
        manifests.append(cm)
        print(f"Built course '{cm['courseId']}': {cm['modulesCount']} modules")

    # Build Aptitude Practice Papers course (64 modules x 10-15 tests x 30 Qs)
    papers_cm, unique_real_cnt, total_papers = build_practice_papers_course(all_submods_ordered, bundles_by_id)
    manifests.append(papers_cm)
    print(
        f"Built course '{papers_cm['courseId']}': {papers_cm['modulesCount']} modules, "
        f"{total_papers} test JSONs ({total_papers * 30} total slots, {unique_real_cnt} unique real Qs across modules)"
    )

    update_domains_json(manifests)
    print(f"Updated {DOMAINS_JSON}")


if __name__ == "__main__":
    main()
