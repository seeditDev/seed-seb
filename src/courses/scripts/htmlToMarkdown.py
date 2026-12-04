"""
Shared HTML-to-Markdown converter used across catalog generation scripts
(clean headings, tables, blockquotes, lists, images, and fenced code blocks).
"""

import html
import re
from html.parser import HTMLParser


class CleanMarkdownHTMLParser(HTMLParser):
    """Convert tutorial/concept HTML into normalized Markdown."""

    def __init__(self, code_lang: str = ""):
        super().__init__(convert_charrefs=True)
        self.code_lang = code_lang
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
            cls = attr_map.get("class", "")
            self._emit("**" if "ga-fhead" in cls else "*")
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
            alt = (attr_map.get("alt") or "Diagram").strip() or "Diagram"
            if src and (src.startswith("http") or src.startswith("/seed-contents/")) and "_files/images" not in src:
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
            self._emit("*")
        elif t == "code":
            if self.in_code and not self.in_pre:
                self.in_code = False
                self._emit("`")
        elif t == "pre":
            self.in_pre = False
            raw_pre = "".join(self.pre_buf).strip("\n\r")
            self.pre_buf = []
            if raw_pre.strip():
                if self.code_lang:
                    self._emit(f"\n\n```{self.code_lang}\n{raw_pre}\n```\n\n")
                else:
                    is_real_code = any(
                        tok in raw_pre
                        for tok in ("#include", "def ", "public class", "function ", "console.log", "printf(")
                    )
                    if is_real_code:
                        self._emit(f"\n\n```\n{raw_pre}\n```\n\n")
                    else:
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


SKIP_LINE_MARKERS = (
    "geeksforgeeks", "article tag", "improve article", "like article",
    "suggested courses", "interviewbix", "programiz pro", "try it yourself",
    "advertis", "next chapter", "previous chapter", "course index",
    "w3schools is optimized", "track your progress", "get certified"
)


def html_to_markdown(raw_html: str, code_lang: str = "") -> str:
    """Convert HTML into clean Markdown while preserving fenced code blocks without mangling indentation."""
    if not raw_html:
        return ""
    if not any(tag in raw_html for tag in ("<p", "<div", "<table", "<ul", "<ol", "<pre")):
        return html.unescape(raw_html).strip()

    parser = CleanMarkdownHTMLParser(code_lang=code_lang)
    parser.feed(raw_html)
    parser.close()
    md = "".join(parser.out)

    # Split by fenced code blocks so regex cleanups never mutate indented source code
    parts = re.split(r"(```[\s\S]*?```)", md)
    cleaned_parts = []
    for part in parts:
        if part.startswith("```") and part.endswith("```"):
            cleaned_parts.append(part)
            continue
        txt = re.sub(r"\*\*([^\n*]{1,80})\*(?!\*)", r"**\1**", part)
        txt = re.sub(r"\*\*\s*\*\*", "", txt)
        txt = re.sub(r"\*\*\s+([^\n*]+?)\*\*", r"**\1**", txt)
        txt = re.sub(r"\*\*([^\n*]+?)\s+\*\*", r"**\1**", txt)
        txt = re.sub(r"(?m)^#{1,4}\s*$", "", txt)
        txt = re.sub(r"(?m)^>\s*$", "", txt)
        lines = []
        for line in txt.splitlines():
            s = line.strip()
            low = s.lower()
            if any(m in low for m in SKIP_LINE_MARKERS):
                continue
            if s == ".":
                continue
            lines.append(line.rstrip())
        cleaned_parts.append("\n".join(lines))

    res = "".join(cleaned_parts)
    res = re.sub(r"\n{3,}", "\n\n", res)
    return res.strip()
