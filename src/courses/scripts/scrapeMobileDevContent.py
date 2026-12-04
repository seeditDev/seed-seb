"""
Multi-site Mobile Development scraper for all 5 courses under:
  unique/seed-seb/frontend/src/courses/data/catalog/09-mobile-development/
  (android, flutter, ios-swift, kotlin, react-native)

Scrapes tutorials, localized diagrams, Dart/Kotlin/Swift/JS code snippets, and MCQs from:
  1) GeeksforGeeks Android, Flutter, Dart, Swift, Kotlin, React Native hubs
  2) W3Schools Kotlin step-by-step tutorials (m01..m15 coverage)
  3) GitHub Skill Assessment Quizzes (Android, Kotlin, Swift, Objective-C, React, OOP)
  4) TPointTech MCQs (Android, ReactJS, Mobile Computing)
  5) GeeksforGeeks Quiz API (Android-Kotlin, React/TypeScript, Arrays/Strings/OOP)
  6) Curated verified Flutter & Dart engineering MCQ bank

Outputs:
  - Downloaded diagrams    -> unique/seed-seb/frontend/public/seed-contents/mobile-images/
  - Structured JSON bundle -> C:\\Users\\ashok\\Downloads\\Development Works\\PI Scrapper\\mobile_scraped_data.json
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
PUBLIC_IMG_DIR = FRONTEND_DIR / "public" / "seed-contents" / "mobile-images"
SCRAPPER_DIR = Path(r"C:\Users\ashok\Downloads\Development Works\PI Scrapper")
OUT_JSON = SCRAPPER_DIR / "mobile_scraped_data.json"

HEADERS_HTML = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

SKIP_IMG_TOKENS = (
    "logo", "favicon", "facebook", "twitter", "linkedin", "whatsapp", "instagram",
    "youtube", "avatar", "author", "banner", "promo", "badge", "btn", "icon",
    "spinner", "pixel", "share", "arrow", "appstore", "playstore", "/ads/", "_ads", "-ads", "advert",
    "subscribe", "telegram", "discord", "gfg_200",
)

COURSE_PRIORITY = {
    "android": ("android", "activity", "fragment", "recyclerview", "jetpack", "viewmodel", "livedata", "room", "gradle", "manifest", "intent", "apk"),
    "flutter": ("flutter", "dart", "widget", "stateless", "stateful", "pubspec", "scaffold", "bloc", "riverpod", "isolate", "future", "stream", "materialapp"),
    "ios-swift": ("swift", "ios", "swiftui", "uikit", "xcode", "optional", "protocol", "closure", "arc", "delegate", "cocoapods", "struct"),
    "kotlin": ("kotlin", "println", "readline", "val ", "var ", "null", "coroutine", "dataclass", "sealed", "extension", "array", "string", "loop", "when "),
    "react-native": ("react native", "react-native", "expo", "flatlist", "stylesheet", "asyncstorage", "navigation", "jsx", "hooks", "useeffect", "usestate", "redux"),
}

FLUTTER_DART_MCQS = [
    ("Which widget should you extend when a Flutter UI component never manages mutable internal state?", ["StatefulWidget", "StatelessWidget", "InheritedNotifier", "AnimatedWidget"], 1, "StatelessWidget is immutable and rebuilds only when its parent passes new configuration."),
    ("Where does mutable state live for a StatefulWidget in Flutter?", ["Directly inside the StatefulWidget constructor", "In a separate companion State<T> object returned by createState()", "Inside the global MaterialApp singleton", "Inside RenderBox.paint()"], 1, "Flutter decouples the immutable Widget configuration from its long-lived mutable State<T> instance."),
    ("What happens when you call setState(() { ... }) inside a Flutter State subclass?", ["Recompiles the entire APK from scratch", "Marks the State's Element as dirty so Flutter schedules a build() rebuild on the next frame", "Clears SharedPreferences storage", "Restarts the Dart VM isolate"], 1, "Calling setState notifies the framework that internal state changed and queues a frame rebuild."),
    ("What does BuildContext represent in Flutter's build(BuildContext context) method?", ["A persistent SQLite database connection", "A handle to the widget's location inside the Element tree", "The native iOS or Android Activity instance", "The compiled AOT binary buffer"], 1, "BuildContext is the Element interface locating a widget in the tree for Theme.of, MediaQuery, and ancestors."),
    ("What is the purpose of pubspec.yaml in a Flutter project?", ["Storing SQLite schema migrations", "Declaring project metadata, SDK constraints, dependencies, fonts, and asset paths", "Defining Android ProGuard obfuscation rules", "Compiling C++ FFI binaries"], 1, "pubspec.yaml is the manifest for packages, fonts, images, and Flutter asset configuration."),
    ("How does Flutter's Hot Reload differ from Hot Restart?", ["Hot Reload injects updated Dart source code into the running VM while preserving app state", "Hot Reload wipes all State objects and runs main() again", "Hot Restart only works in release AOT builds", "Hot Reload compiles Dart to JavaScript"], 0, "Hot Reload updates modified methods in the JIT VM without destroying active State objects."),
    ("Which Dart keyword guarantees a compile-time constant whose value is canonicalized before runtime?", ["final", "const", "late", "var"], 1, "const values must be known at compile time and share identical canonical instances."),
    ("What does the Dart `late` modifier signal to the compiler?", ["The variable is evaluated synchronously at compile time", "A non-nullable variable will be initialized before it is read later at runtime", "The variable may freely hold null forever", "The variable runs on a background Isolate"], 1, "`late` defers initialization of non-nullable variables while asserting assignment occurs before first read."),
    ("Which operator returns the right-hand fallback expression when the left-hand expression in Dart is null?", ["!.", "??", "=>", ".."], 1, "The null-coalescing operator `a ?? b` evaluates to `b` when `a` is null."),
    ("What does Dart's cascade notation (`..`) enable?", ["Chaining asynchronous Futures sequentially", "Calling multiple methods or setters on the same receiver object cleanly", "Importing libraries lazily", "Catching unhandled Isolate errors"], 1, "Cascade notation (`..`) invokes multiple operations on the same object without repeating its reference."),
    ("Why does Dart use Isolates instead of shared-memory OS threads for heavy CPU computation?", ["Isolates have independent memory heaps and communicate via message passing, preventing data races", "Dart cannot spawn OS threads at all", "Isolates run exclusively inside the Android UI thread", "Isolates automatically disable garbage collection"], 0, "Isolates never share mutable state; they communicate asynchronously via SendPort/ReceivePort."),
    ("Which Flutter widget builds long scrollable lists lazily as items enter the viewport?", ["Column inside SingleChildScrollView", "ListView.builder", "Stack", "Wrap"], 1, "ListView.builder constructs only visible children plus cache extent instead of rendering thousands up front."),
    ("Which three parallel trees does Flutter maintain internally during rendering?", ["Widget tree, Element tree, and RenderObject tree", "DOM tree, CSSOM tree, and Fiber tree", "ViewModel tree, LiveData tree, and XML tree", "AST tree, Bytecode tree, and Thread tree"], 0, "Flutter separates immutable Widget descriptions, lifecycle-managing Elements, and layout/paint RenderObjects."),
    ("When must you pass a `Key` (such as `ValueKey` or `ObjectKey`) to widgets in a Flutter list?", ["Whenever two siblings have the same type and can reorder, insert, or get removed dynamically", "On every Text widget regardless of context", "Only on MaterialApp", "Only when compiling for Windows desktop"], 0, "Keys allow Flutter's Element reconciliation to match preserved State objects across reordered siblings."),
    ("Which lifecycle method on State<T> is called exactly once when the State object is inserted into the tree?", ["build()", "initState()", "didUpdateWidget()", "dispose()"], 1, "initState() runs once per State object creation and is paired with dispose() for controller cleanup."),
    ("Where should AnimationControllers, ScrollControllers, and StreamSubscriptions be released in Flutter?", ["Inside build()", "Inside dispose()", "Inside createState()", "Inside main()"], 1, "Releasing resources in dispose() avoids memory leaks after the State leaves the tree permanently."),
    ("How does InheritedWidget optimize data sharing down the Flutter widget tree?", ["It copies data into global static variables", "Descendant widgets register via dependOnInheritedWidgetOfExactType and rebuild only when updateShouldNotify returns true", "It forces every widget in the entire app to rebuild every 16ms", "It serializes state into SharedPreferences"], 1, "InheritedWidget provides O(1) ancestor lookup and targeted dependent rebuilds."),
    ("Which widget constrains its child to fill remaining available space inside a Row or Column while forcing tight sizing?", ["Flexible(fit: FlexFit.loose)", "Expanded", "Align", "Padding"], 1, "Expanded is shorthand for Flexible with FlexFit.tight, occupying all remaining main-axis space."),
    ("What happens if an unbounded Column contains a ListView without height constraints?", ["Flutter triggers an unbounded height viewport layout assertion", "Flutter silently hides the ListView", "The app compiles only for iOS", "ListView converts itself into a GridView"], 0, "A vertical ListView inside an unbounded vertical Column lacks finite height unless wrapped in Expanded or SizedBox."),
    ("Which Dart asynchronous type emits a sequence of multiple asynchronous values over time?", ["Future<T>", "Stream<T>", "Isolate", "Completer<T>"], 1, "A Future yields a single async result or error, whereas a Stream delivers multiple async events over time."),
    ("Which Flutter widget rebuilds declaratively whenever a Future completes or changes ConnectionState?", ["StreamBuilder", "FutureBuilder", "AnimatedBuilder", "ValueListenableBuilder"], 1, "FutureBuilder tracks AsyncSnapshot states (waiting, active, done) for a given Future."),
    ("What is the role of `flutter pub run` / `dart run build_runner` in packages like Freezed or json_serializable?", ["Generating boilerplate Dart source code cleanly at build time", "Publishing packages directly to npm", "Translating Swift code into Kotlin", "Inspecting GPU shader compilation times"], 0, "build_runner runs code generators statically before compilation so runtime reflection isn't needed."),
    ("How does Flutter communicate with platform-specific Android (Kotlin) or iOS (Swift) APIs?", ["MethodChannel / EventChannel", "DOM postMessage exclusively", "Raw JDBC drivers inside Dart", "WebAssembly POSIX pipes"], 0, "Platform channels serialize messages between the Dart isolate and native Android/iOS host hosts."),
    ("Why does Flutter render using Skia / Impeller instead of wrapping OEM UI views?", ["Custom Skia/Impeller drawing gives consistent 60/120 FPS pixel control across iOS and Android without OEM bridge overhead", "Because Android lacks native UI components", "Because Dart only generates HTML canvas tags", "To force apps to require an internet connection"], 0, "Impeller/Skia renders directly onto GPU surfaces, eliminating platform widget parity quirks and bridge latency."),
    ("Which widget prevents UI elements from overlapping hardware notches, rounded corners, or OS status bars?", ["SafeArea", "ClipRRect", "IgnorePointer", "Hero"], 0, "SafeArea queries MediaQuery padding and insets its child away from system obstructions."),
    ("What does `LayoutBuilder` pass into its builder callback?", ["BoxConstraints specifying the parent's minimum and maximum width/height", "HTTP response headers", "The AndroidManifest.xml document", "Compiled GPU shaders"], 0, "LayoutBuilder exposes incoming BoxConstraints so widgets adapt responsively to available space."),
    ("Which navigation method pushes a route and removes previous routes up to a predicate condition (e.g. after login)?", ["Navigator.pop()", "Navigator.pushAndRemoveUntil()", "Navigator.canPop()", "Navigator.maybePop()"], 1, "pushAndRemoveUntil navigates forward while clearing auth/onboarding routes from the back stack."),
    ("In BLoC state management, what are the two primary streams flowing into and out of a Bloc?", ["Events go in, and States flow out", "CSS rules go in, and HTML DOM comes out", "SQLite queries go in, and JSON files come out", "Callbacks go in, and Widgets get serialized"], 0, "BLoC maps incoming UI Events cleanly into immutable UI State emissions."),
    ("What command verifies widget behavior deterministically in headless unit/widget test files?", ["flutter run --profile", "flutter test", "flutter doctor -v", "dart format"], 1, "`flutter test` runs unit and WidgetTester tests without launching a full device emulator."),
    ("Which build mode enables AOT compilation with full optimizations and disables debugging assertions?", ["Debug mode", "Profile mode", "Release mode", "JIT mode"], 2, "Release builds strip debug assertions/service extensions and compile Dart AOT to native ARM machine code."),
    ("What does `flutter doctor` check when setting up a Flutter environment?", ["Validates Flutter SDK, Dart toolchain, Android SDK/licenses, Xcode, and IDE plugins", "Deploys builds to Google Play Store", "Optimizes PNG asset sizes automatically", "Upgrades iOS system firmware"], 0, "`flutter doctor` diagnoses missing SDKs, licenses, or connected device tooling."),
    ("In Dart null safety, how does a nullable type `String?` differ from `String`?", ["`String?` explicitly permits holding either a String or null; `String` cannot be null", "`String?` lazily downloads strings from disk", "They behave identically in release builds", "`String?` converts numbers to strings automatically"], 0, "Sound null safety distinguishes nullable (`T?`) and non-nullable (`T`) types statically."),
    ("Which Flutter widget animates a widget smoothly across two different routes sharing the same tag?", ["AnimatedOpacity", "Hero", "SliverAppBar", "InkWell"], 1, "Hero transitions a shared tagged element visually across Navigation route pushes and pops."),
    ("Why is placing asynchronous I/O calls directly inside a widget's `build()` method an anti-pattern?", ["build() can run dozens of times per second during animations or parent rebuilds, triggering duplicate requests", "Dart prohibits async functions inside classes", "initState() is removed in Flutter 3", "build() executes before main()"], 0, "build() must remain pure and side-effect-free; async triggers belong in initState, Bloc, or Provider."),
    ("Which widget enables smooth scrolling of combined headers, lists, and grids using slivers?", ["CustomScrollView", "Column", "Row", "SizedBox"], 0, "CustomScrollView coordinates SliverAppBar, SliverList, and SliverGrid inside one unified scrollable viewport."),
    ("What is a `GlobalKey` typically reserved for in Flutter?", ["Accessing State of a child widget across rebuilds or preserving identity across tree reparenting (used sparingly due to cost)", "Applying dark mode colors globally", "Registering network interceptors", "Creating infinite loops in Isolate ports"], 0, "GlobalKey guarantees app-wide uniqueness and exposes `.currentState` or RenderBox bounds, though overusing it harms performance."),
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


def download_mobile_image(img_url: str, base_url: str, prefix: str = "mob") -> str:
    if not img_url or img_url.startswith("data:"):
        return ""
    if img_url.startswith("//"):
        img_url = "https:" + img_url
    elif img_url.startswith("/") or not img_url.startswith("http"):
        img_url = urllib.parse.urljoin(base_url, img_url)
    if not img_url.startswith("http"):
        return ""

    low = img_url.lower()
    if any(tok in low for tok in SKIP_IMG_TOKENS):
        return ""
    ext = os.path.splitext(urllib.parse.urlparse(img_url).path)[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"):
        return ""

    PUBLIC_IMG_DIR.mkdir(parents=True, exist_ok=True)
    h = hashlib.md5(img_url.encode("utf-8")).hexdigest()[:12]
    local_name = f"{prefix}-{h}{ext}"
    local_path = PUBLIC_IMG_DIR / local_name
    if not local_path.exists():
        try:
            req = urllib.request.Request(img_url, headers=HEADERS_HTML)
            with urllib.request.urlopen(req, timeout=10) as r:
                data = r.read()
            if not data or len(data) < 2000 or len(data) > 2_500_000:
                return ""
            local_path.write_bytes(data)
        except Exception:
            return ""
    return f"/seed-contents/mobile-images/{local_name}"


def clean_container_imgs(container, base_url: str, prefix: str) -> list:
    imgs = []
    for im in list(container.find_all("img")):
        if not getattr(im, "attrs", None):
            continue
        src = im.get("data-src") or im.get("src") or ""
        local = download_mobile_image(src, base_url, prefix=prefix)
        if local:
            im["src"] = local
            imgs.append(local)
        else:
            im.decompose()
    return imgs


def infer_course(text: str, default_course: str) -> str:
    low = text.lower()
    best_c, best_h = default_course, 0
    for c, kws in COURSE_PRIORITY.items():
        h = sum(1 for k in kws if k in low)
        if h > best_h:
            best_h = h
            best_c = c
    return best_c


# ---------------------------------------------------------------------------
# 1. GeeksforGeeks Mobile Tutorials + Localized Diagrams
# ---------------------------------------------------------------------------
GFG_MOBILE_HUBS = [
    ("android", "https://www.geeksforgeeks.org/android/android-tutorial/", ("/android/",)),
    ("flutter", "https://www.geeksforgeeks.org/flutter/flutter-tutorial/", ("/flutter/",)),
    ("flutter", "https://www.geeksforgeeks.org/dart/dart-tutorial/", ("/dart/",)),
    ("ios-swift", "https://www.geeksforgeeks.org/swift/swift-tutorial/", ("/swift/",)),
    ("kotlin", "https://www.geeksforgeeks.org/kotlin/kotlin-programming-language/", ("/kotlin/",)),
    ("react-native", "https://www.geeksforgeeks.org/react-native/react-native/", ("/react-native/",)),
]


def scrape_gfg_mobile() -> list:
    per_course = {c: [] for c in COURSE_PRIORITY}
    seen_url = set()

    for course, hub_url, prefixes in GFG_MOBILE_HUBS:
        h = fetch(hub_url)
        if not h:
            continue
        if hub_url not in seen_url:
            seen_url.add(hub_url)
            per_course[course].append(hub_url)
        cands = []
        for pref in prefixes:
            cands.extend(re.findall(rf'https://www\.geeksforgeeks\.org{re.escape(pref)}[a-z0-9-]+/?', h))
        for m in dict.fromkeys(cands):
            low = m.lower()
            if any(b in low for b in ("quiz", "-gq", "interview-questions", "cheat-sheet", "projects")):
                continue
            if m not in seen_url:
                seen_url.add(m)
                per_course[course].append(m)

    items = []
    for course, urls in per_course.items():
        cap = 45 if course == "kotlin" else 34
        for u in urls[:cap]:
            items.append((u, course))

    def parse_one(item):
        url, course = item
        try:
            p = fetch(url)
            if not p:
                return None
            ps = BeautifulSoup(p, "html.parser")
            nd = ps.find("script", id="__NEXT_DATA__")
            if not nd or not nd.string:
                return None
            pp = json.loads(nd.string).get("props", {}).get("pageProps", {})
            post = pp.get("postDataFromWriteApi") or pp.get("postData") or {}
            post_html = post.get("post_content") or ""
            title = clean_text(post.get("post_title") or url.rstrip("/").split("/")[-1])
            if len(post_html) < 400:
                return None
            art_soup = BeautifulSoup(post_html, "html.parser")
            imgs = clean_container_imgs(art_soup, url, prefix=f"gfg-{course[:4]}")
            codes = []
            for pre in art_soup.find_all("pre"):
                for br in pre.find_all("br"):
                    br.replace_with("\n")
                c = pre.get_text("", strip=False).strip("\n\r")
                if len(c) >= 18:
                    codes.append(c)
            return {
                "source": "geeksforgeeks",
                "course": course,
                "url": url,
                "slug": url.rstrip("/").split("/")[-1],
                "title": title,
                "html": str(art_soup),
                "codeBlocks": codes[:6],
                "images": imgs[:3],
            }
        except Exception:
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=14) as pool:
        return [r for r in pool.map(parse_one, items) if r]


# ---------------------------------------------------------------------------
# 2. W3Schools Kotlin Tutorials
# ---------------------------------------------------------------------------
def scrape_w3schools_kotlin() -> list:
    hub = "https://www.w3schools.com/kotlin/"
    h = fetch(hub)
    if not h:
        return []
    links = sorted(set(re.findall(r'href="((?:/kotlin/)?kotlin_[a-z0-9_]*\.php)"', h)))
    urls = []
    for ln in links:
        if any(b in ln for b in ("quiz", "exercise", "exam")):
            continue
        full = urllib.parse.urljoin(hub, ln)
        if full not in urls:
            urls.append(full)
    urls = urls[:32]

    def parse_w3(u):
        try:
            p = fetch(u)
            if not p:
                return None
            s = BeautifulSoup(p, "html.parser")
            main = s.find("div", id="main")
            if not main:
                return None
            for junk in main.select("#mainLeaderboard, .nextprev, .w3-btn, form, script, style"):
                junk.decompose()
            h1 = main.find("h1")
            title = clean_text(h1.get_text(" ", strip=True)) if h1 else u.split("/")[-1]
            imgs = clean_container_imgs(main, u, prefix="w3-kt")
            codes = []
            for blk in main.select("div.w3-code, pre"):
                c = clean_text(blk.get_text("\n", strip=False))
                if len(c) >= 14:
                    codes.append(c)
            if len(str(main)) < 300:
                return None
            return {
                "source": "w3schools",
                "course": "kotlin",
                "url": u,
                "slug": u.rstrip("/").split("/")[-1].replace(".php", ""),
                "title": title,
                "html": str(main),
                "codeBlocks": codes[:5],
                "images": imgs[:2],
            }
        except Exception:
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        return [r for r in pool.map(parse_w3, urls) if r]


# ---------------------------------------------------------------------------
# 3. Multi-Site MCQs: Ebazhanov + TPointTech + GFG Quiz API + Flutter/Dart Bank
# ---------------------------------------------------------------------------
def scrape_ebazhanov_mobile() -> list:
    mcqs = []
    sources = [
        ("android", "android/android-quiz.md"),
        ("kotlin", "kotlin/kotlin-quiz.md"),
        ("ios-swift", "swift/swift-quiz.md"),
        ("ios-swift", "objective-c/objective-c-quiz.md"),
        ("react-native", "reactjs/reactjs-quiz.md"),
        ("kotlin", "object-oriented-programming/object-oriented-programming-quiz.md"),
    ]
    for topic_tag, rel in sources:
        md = fetch(f"https://raw.githubusercontent.com/Ebazhanov/linkedin-skill-assessments-quizzes/main/{rel}")
        if not md:
            continue
        for blk in re.split(r"\n(?=####\s+Q\d+\.)", "\n" + md):
            m_hdr = re.match(r"####\s+Q\d+\.\s*(.+)", blk.strip())
            if not m_hdr:
                continue
            body = blk.strip()[m_hdr.end():]
            opt_split = re.split(r"\n(?=-\s+\[[xX ]\])", body, maxsplit=1)
            if len(opt_split) < 2:
                continue
            stem_extra = opt_split[0].strip()
            if "![" in stem_extra:
                continue
            q_stem = (m_hdr.group(1).strip() + ("\n\n" + stem_extra if stem_extra else "")).strip()
            raw_opts = re.split(r"(?:^|\n)(?=-\s+\[[xX ]\])", opt_split[1])
            opts, corr_idx, expl = [], -1, ""
            for o_raw in raw_opts:
                om = re.match(r"-\s+\[([xX ])\]\s*(.*)", o_raw, re.S)
                if not om:
                    continue
                is_corr = om.group(1).lower() == "x"
                o_body = om.group(2)
                exp_m = re.search(r"\n\*\*Explanation:\*\*\s*(.*)", o_body, re.S)
                if exp_m:
                    expl = clean_text(exp_m.group(1).split("\n[")[0])
                    o_body = o_body[:exp_m.start()]
                o_body = re.sub(r"\n\[[^\]]+\]\(https?://[^)]+\)\.?\s*$", "", o_body.strip(), flags=re.M)
                o_body = o_body.replace("&shy;", "").strip()
                o_body = re.sub(r"```[a-zA-Z0-9]*\n([\s\S]*?)```", lambda cm: re.sub(r"\s*\n\s*", " ", cm.group(1)).strip(), o_body)
                o_txt = clean_text(re.sub(r"\s+", " ", o_body))
                if not o_txt:
                    continue
                if is_corr and corr_idx == -1:
                    corr_idx = len(opts)
                opts.append(o_txt[:350])
            if len(opts) < 2 or corr_idx == -1 or corr_idx >= 4:
                continue
            opts = opts[:4]
            while len(opts) < 4:
                opts.append("None of the above")
            mcqs.append({
                "id": f"eb-mob-{len(mcqs) + 1}",
                "topic": topic_tag,
                "question": q_stem,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": expl or f"Correct answer: {opts[corr_idx]}",
                "source": "skill_assessment",
            })
    return mcqs


def scrape_tpt_mobile() -> list:
    mcqs = []
    urls = [
        ("android", "https://www.tpointtech.com/android-mcq"),
        ("react-native", "https://www.tpointtech.com/reactjs-mcq"),
        ("flutter", "https://www.tpointtech.com/mobile-computing-mcq"),
    ]
    for topic_tag, url in urls:
        h = fetch(url)
        if not h:
            continue
        s = BeautifulSoup(h, "html.parser")
        for ol in s.find_all("ol"):
            lis = [clean_text(li.get_text(" ", strip=True)) for li in ol.find_all("li", recursive=False)]
            if len(lis) < 2 or len(lis) > 5:
                continue
            prev = ol.find_previous_sibling()
            if not prev:
                continue
            q_txt = re.sub(r"^\d+[\.)]\s*", "", clean_text(prev.get_text(" ", strip=True))).strip()
            if len(q_txt) < 10:
                continue
            ta = ol.find_next_sibling("div", class_="testanswer")
            if not ta:
                continue
            ta_txt = clean_text(ta.get_text(" ", strip=True))
            m_ans = re.search(r"Answer:\s*\(?([A-Da-d])\)?\b", ta_txt, re.I)
            if not m_ans:
                continue
            corr_idx = "ABCD".index(m_ans.group(1).upper())
            if corr_idx >= len(lis):
                continue
            opts = lis[:4]
            while len(opts) < 4:
                opts.append("None of the above")
            expl = re.sub(r"^.*?Explanation:\s*", "", ta_txt, flags=re.I).strip()
            mcqs.append({
                "id": f"tpt-mob-{len(mcqs) + 1}",
                "topic": topic_tag,
                "question": q_txt,
                "options": opts,
                "correctAnswer": corr_idx,
                "explanation": expl if len(expl) > 10 and expl != ta_txt else f"Correct answer: {opts[corr_idx]}",
                "source": "tpointtech",
            })
    return mcqs


def scrape_gfg_mobile_quizzes() -> list:
    mcqs = []
    endpoints = [
        ("react-native", "https://apiwrite.geeksforgeeks.org/quiz/gfg/?search=react&page=1&page_size=25"),
        ("react-native", "https://apiwrite.geeksforgeeks.org/quiz/gfg/?search=typescript&page=1&page_size=15"),
        ("android", "https://apiwrite.geeksforgeeks.org/quiz/gfg/?search=android&page=1&page_size=10"),
        ("kotlin", "https://apiwrite.geeksforgeeks.org/quiz/gfg/?search=array&page=1&page_size=15"),
        ("kotlin", "https://apiwrite.geeksforgeeks.org/quiz/gfg/?search=string&page=1&page_size=12"),
    ]
    explicit_slugs = [
        ("kotlin", "inheritance-2-gq", "OOP Inheritance"),
        ("kotlin", "abstract-class-and-interface-in-java-gq", "Abstract Classes & Interfaces"),
        ("kotlin", "arrays-gq", "Arrays"),
        ("kotlin", "string-gq", "Strings"),
        ("kotlin", "data-types-2-gq", "Data Types"),
        ("kotlin", "constructors-2-gq", "Constructors"),
        ("kotlin", "android-with-kotlin-introduction-to-android-development", "Android Kotlin"),
    ]

    slug_items = list(explicit_slugs)
    seen = {s for _, s, _ in slug_items}
    for tag, url in endpoints:
        raw = fetch(url)
        if not raw:
            continue
        for qz in json.loads(raw).get("results", []):
            slug = qz.get("slug")
            if not slug or slug in seen:
                continue
            seen.add(slug)
            slug_items.append((tag, slug, qz.get("title") or slug))

    def parse_qz(item):
        tag, slug, _ = item
        raw = fetch(f"https://apiwrite.geeksforgeeks.org/quiz/gfg/{slug}/")
        if not raw:
            return []
        try:
            data = json.loads(raw)
        except Exception:
            return []
        out = []
        for q in data.get("results", []):
            qt = clean_text(BeautifulSoup(q.get("question") or "", "html.parser").get_text(" ", strip=True))
            if len(qt) < 12 or "c language" in qt.lower() or "printf" in qt.lower():
                continue
            answers = sorted(q.get("answers") or [], key=lambda a: a.get("sort_order", 0))
            opts, corr = [], -1
            for a in answers[:4]:
                ot = clean_text(BeautifulSoup(a.get("answer") or "", "html.parser").get_text(" ", strip=True))
                if not ot:
                    continue
                if a.get("correct") and corr == -1:
                    corr = len(opts)
                opts.append(ot[:350])
            if len(opts) < 2 or corr == -1:
                continue
            while len(opts) < 4:
                opts.append("None of the above")
            expl = clean_text(BeautifulSoup(q.get("explanation") or "", "html.parser").get_text(" ", strip=True))
            out.append({
                "id": f"gfg-mob-{q.get('id', len(out))}",
                "topic": tag,
                "question": qt,
                "options": opts,
                "correctAnswer": corr,
                "explanation": expl or f"Correct answer: {opts[corr]}",
                "source": "geeksforgeeks_quiz",
            })
        return out

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        for res in pool.map(parse_qz, slug_items[:60]):
            mcqs.extend(res)
    return mcqs


def load_flutter_bank() -> list:
    return [
        {
            "id": f"flt-{idx}",
            "topic": "flutter",
            "question": q,
            "options": opts,
            "correctAnswer": corr,
            "explanation": expl,
            "source": "flutter_docs_verified",
        }
        for idx, (q, opts, corr, expl) in enumerate(FLUTTER_DART_MCQS, 1)
    ]


def main():
    t0 = time.time()
    print("[1/4] Scraping GeeksforGeeks Mobile tutorials + localized diagrams...")
    gfg_arts = scrape_gfg_mobile()
    print(f"      -> {len(gfg_arts)} GFG articles")

    print("[2/4] Scraping W3Schools Kotlin tutorials...")
    w3_arts = scrape_w3schools_kotlin()
    print(f"      -> {len(w3_arts)} W3Schools Kotlin articles")

    all_arts, seen_art = [], set()
    for a in gfg_arts + w3_arts:
        sig = hashlib.md5(re.sub(r"[^a-z0-9]+", "", (a.get("title") or "").lower()).encode("utf-8")).hexdigest()
        if sig not in seen_art:
            seen_art.add(sig)
            all_arts.append(a)

    print("[3/4] Scraping Multi-Site MCQs (Ebazhanov, TPointTech, GFG Quizzes, Flutter/Dart)...")
    raw_mcqs = []
    raw_mcqs.extend(load_flutter_bank())
    raw_mcqs.extend(scrape_ebazhanov_mobile())
    print(f"      -> after Flutter + Ebazhanov: {len(raw_mcqs)}")
    raw_mcqs.extend(scrape_tpt_mobile())
    print(f"      -> after TPointTech:          {len(raw_mcqs)}")
    raw_mcqs.extend(scrape_gfg_mobile_quizzes())
    print(f"      -> after GFG quizzes:         {len(raw_mcqs)}")

    mcqs, seen_q = [], set()
    for q in raw_mcqs:
        sig = hashlib.md5(re.sub(r"\s+", " ", q["question"].lower()).strip().encode("utf-8")).hexdigest()
        if sig not in seen_q:
            seen_q.add(sig)
            mcqs.append(q)

    SCRAPPER_DIR.mkdir(parents=True, exist_ok=True)
    bundle = {
        "scrapedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
        "articles": all_arts,
        "mcqs": mcqs,
    }
    OUT_JSON.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")

    img_cnt = len(list(PUBLIC_IMG_DIR.glob("*"))) if PUBLIC_IMG_DIR.exists() else 0
    print(f"[4/4] Saved {len(all_arts)} articles, {len(mcqs)} unique MCQs, {img_cnt} local diagrams in {time.time() - t0:.1f}s")
    print("      Articles by course:", dict(Counter(a["course"] for a in all_arts)))
    print("      MCQs by topic:     ", dict(Counter(q["topic"] for q in mcqs)))


if __name__ == "__main__":
    main()
