#!/usr/bin/env python3
"""Presentation polish for the published static site.

Does NOT change content/posts/*.json picks, odds, or content/record.json results.
Rewrites HTML/CSS presentation: commercial labels, empty sections, record page
clarity, Greek decimal commas, and small UX cleanups.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString, Comment

ROOT = Path(__file__).resolve().parents[1]

LABEL_MAP = {
    "Καλύτερη της ημέρας – όχι value": "Κορυφαία της ημέρας",
    "Καλύτερη της ημέρας - όχι value": "Κορυφαία της ημέρας",
    "Όχι value": None,  # drop badge
    "Ευκαιρία της ημέρας": "Κορυφαία της ημέρας",
}

SECTION_RENAMES = {
    "Ευκαιρίες της ημέρας": "Κορυφαίες της ημέρας",
    "Ευκαιρίες της Ημέρας": "Κορυφαίες της ημέρας",
}

EMPTY_DAY_LEDE = (
    "Σήμερα δεν υπάρχουν προτάσεις. Ξανακοιτάμε το πρόγραμμα αύριο."
)
EMPTY_DAY_TITLE_RE = re.compile(
    r"^Σήμερα δεν παίζουμε\s*[—–-]\s*(.+)$"
)

# Visible decimal numbers like +1.0%, -6.94, @1.86 — not in attrs/scripts/svg
NUM_RE = re.compile(
    r"(?<![\w./-])([+-]?\d+)\.(\d+)(%?)"
)
AT_ODDS_RE = re.compile(r"(@)(\d+)\.(\d+)")


def greek_decimals(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        return f"{m.group(1)},{m.group(2)}{m.group(3)}"

    text = AT_ODDS_RE.sub(r"\1\2,\3", text)
    return NUM_RE.sub(repl, text)


def should_skip_text_parent(tag) -> bool:
    if tag is None:
        return True
    name = getattr(tag, "name", None)
    if name in {"script", "style", "svg", "code", "pre", "noscript"}:
        return True
    # Keep datetime / machine attrs out via text-only walk
    return False


def polish_text_nodes(soup: BeautifulSoup) -> None:
    for node in soup.find_all(string=True):
        if isinstance(node, Comment):
            continue
        parent = node.parent
        if should_skip_text_parent(parent):
            continue
        raw = str(node)
        if not raw or raw.isspace():
            continue
        # Skip pure URL / path fragments
        if raw.startswith("http") or "/football-picks/" in raw and " " not in raw.strip():
            continue
        new = raw
        for old, repl in SECTION_RENAMES.items():
            new = new.replace(old, repl)
        for old, repl in LABEL_MAP.items():
            if repl is None:
                continue
            new = new.replace(old, repl)
        # Soften common meta / anti-commercial phrases in visible copy
        new = new.replace(
            "Το μοντέλο μας δεν βρήκε σήμερα αρκετό πλεονέκτημα απέναντι στην αγορά, "
            "οπότε δεν υπάρχει πρόταση. Η αποχή είναι μέρος της μεθόδου.",
            EMPTY_DAY_LEDE,
        )
        new = new.replace(
            "Το μοντέλο μας δεν βρήκε σήμερα αρκετό πλεονέκτημα απέναντι στην αγορά, οπότε δεν υπάρχει πρόταση. Η αποχή είναι μέρος της μεθόδου.",
            EMPTY_DAY_LEDE,
        )
        # Soften repetitive "όχι value / μην το παίξετε" tone in card/body copy
        soft_pairs = [
            ("οπότε δεν είναι value — απλώς η πιο προσιτή επιλογή της ημέρας, μόνο για διασκέδαση με μικρό ποσό.",
             "απλώς μία από τις πιο προσιτές επιλογές της ημέρας."),
            ("άρα δεν είναι value — μόνο για διασκέδαση, με μικρό ποσό.",
             "μία ενδιαφέρουσα επιλογή για όποιον παρακολουθεί το ματς."),
            ("δεν είναι value — πρόκειται απλώς για ιστορική στατιστική παρατήρηση που δεν προτείνεται με βάση την πρόσφατη εικόνα.",
             "πρόκειται για ιστορική στατιστική παρατήρηση με βάση το μοτίβο της λίγκας."),
            ("δεν είναι value — μένει μια καθαρά στατιστική παρατήρηση για όποιον θέλει να παρακολουθήσει το παιχνίδι με έξτρα ενδιαφέρον.",
             "μένει μια στατιστική παρατήρηση για όποιον θέλει να παρακολουθήσει το παιχνίδι με έξτρα ενδιαφέρον."),
            ("οπότε δεν είναι value — τη σημειώνουμε απλώς για την εικόνα της ημέρας.",
             "τη σημειώνουμε για την εικόνα της ημέρας."),
            ("Δεν είναι value — μόνο για διασκέδαση, με μικρό ποσό.",
             "Μία από τις πιο καθαρές εικόνες της ημέρας."),
            ("γι' αυτό είναι η καλύτερη της ημέρας – όχι value: μόνο για διασκέδαση, με μικρό ποσό.",
             "γι' αυτό ξεχωρίζει ως κορυφαία της ημέρας."),
            ("γι' αυτό είναι η καλύτερη της ημέρας - όχι value: μόνο για διασκέδαση, με μικρό ποσό.",
             "γι' αυτό ξεχωρίζει ως κορυφαία της ημέρας."),
            ("δεν είναι value, είναι ιστορικό μοτίβο που δεν προτείνουμε για παιχνίδι.",
             "είναι ιστορικό μοτίβο από τη λίγκα."),
            ("Δεν είναι value, είναι ιστορικό μοτίβο που δεν προτείνουμε για παιχνίδι.",
             "Είναι ιστορικό μοτίβο από τη λίγκα."),
            ("Καλύτερη της ημέρας – όχι value", "Κορυφαία της ημέρας"),
            ("Καλύτερη της ημέρας - όχι value", "Κορυφαία της ημέρας"),
        ]
        for a, b in soft_pairs:
            new = new.replace(a, b)
        # Light cleanup of leftover "Δεν προτείνουμε επίσης..." editorial asides
        new = new.replace(" Δεν προτείνουμε επίσης ", " Επίσης σημειώνουμε ")
        new = new.replace("αλλά δεν την προτείνουμε.", "αλλά μένει οριακή.")
        new = greek_decimals(new)
        if new != raw:
            node.replace_with(new)


def remap_badges(soup: BeautifulSoup) -> None:
    for badge in list(soup.select(".badge, .badge-lab-none, .badge-lab-none_top, span.badge")):
        text = badge.get_text(strip=True)
        classes = badge.get("class") or []
        # Drop hard "don't play" badges — leave the reader to decide
        if "badge-norec" in classes or text in {"Δεν προτείνεται", "Όχι value"}:
            badge.decompose()
            continue
        if text in LABEL_MAP:
            repl = LABEL_MAP[text]
            if repl is None:
                badge.decompose()
            else:
                badge.string = repl
                # Promote commercial feel for top-of-day
                if "badge-lab-none_top" in classes:
                    classes = [c for c in classes if c != "badge-lab-none_top"]
                    classes.append("badge-lab-top")
                    badge["class"] = classes
                elif "badge-lab-none" in classes:
                    badge.decompose()


def rename_sections(soup: BeautifulSoup) -> None:
    for sec in soup.select("section.sec-board_top, section[aria-label]"):
        label = sec.get("aria-label")
        if label:
            for old, new in SECTION_RENAMES.items():
                if old in label:
                    sec["aria-label"] = label.replace(old, new)
        h2 = sec.find("h2")
        if h2:
            t = h2.get_text(strip=True)
            for old, new in SECTION_RENAMES.items():
                if t == old or old in t:
                    h2.string = t.replace(old, new)

    # Titles / og that are purely the section phrase
    for tag in soup.find_all(["title"]):
        if tag.string:
            s = tag.string
            for old, new in SECTION_RENAMES.items():
                s = s.replace(old, new)
            tag.string = s
    for meta in soup.find_all("meta"):
        for attr in ("content",):
            if meta.get(attr):
                val = meta[attr]
                for old, new in SECTION_RENAMES.items():
                    val = val.replace(old, new)
                for old, repl in LABEL_MAP.items():
                    if repl:
                        val = val.replace(old, repl)
                meta[attr] = val


def soften_fun2(soup: BeautifulSoup) -> None:
    for details in soup.select("details.legacy"):
        summary = details.find("summary")
        if summary:
            text = summary.get_text(" ", strip=True)
            # "Ιστορικά μοτίβα – δεν προτείνονται (2)" → commercial
            m = re.search(r"\((\d+)\)\s*$", text)
            n = m.group(1) if m else None
            summary.clear()
            if n:
                summary.append(f"Ιστορικά μοτίβα · Fun 2 ({n})")
            else:
                summary.append("Ιστορικά μοτίβα · Fun 2")
        for p in details.select("p.sec-desc"):
            p.clear()
            p.append("Στατιστικές παρατηρήσεις από ιστορικά μοτίβα. Μετράνε κανονικά στο ρεκόρ.")


def remove_board_intro(soup: BeautifulSoup) -> None:
    """Drop the orange callout that repeats the lede with anti-commercial labels."""
    for intro in soup.select("p.board-intro"):
        intro.decompose()


def hide_empty_sections_and_sort(soup: BeautifulSoup) -> None:
    board = soup.find(id="picksBoard")
    if not board:
        # Still hide orphan empty sections outside board if any
        return

    for sec in list(board.select("section.sec")):
        real = [
            c
            for c in sec.select("article.card")
            if "empty" not in (c.get("class") or [])
        ]
        if not real:
            sec.decompose()

    # Empty day: no real pick cards left
    remaining = [
        c
        for c in board.select("article.card")
        if "empty" not in (c.get("class") or [])
    ]
    if not remaining:
        for bar in soup.select(".sort-bar"):
            bar.decompose()
        # Soften empty-day titles
        for h in soup.select("main h1, main > h2"):
            t = h.get_text(strip=True)
            m = EMPTY_DAY_TITLE_RE.match(t)
            if m:
                h.string = f"Χωρίς προτάσεις — {m.group(1)}"
        # One short message only: rewrite lede, clear board (no second box)
        lede = soup.select_one("main p.lede")
        if lede:
            lede.clear()
            lede.append(EMPTY_DAY_LEDE)
        else:
            lede = soup.new_tag("p")
            lede["class"] = ["lede"]
            lede.string = EMPTY_DAY_LEDE
            board.insert_before(lede)
        board.clear()
        for extra in soup.select("p.empty-day"):
            extra.decompose()
    else:
        # Hide sort bar if somehow no sortable cards (defensive)
        if not board.select("article.card"):
            for bar in soup.select(".sort-bar"):
                bar.decompose()


def dedupe_match_title(soup: BeautifulSoup, path: Path) -> None:
    if "/match/" not in str(path).replace("\\", "/"):
        # also match pages are under ROOT/match/
        if path.parent.parent.name != "match" and path.parent.name != "match":
            # path like match/slug/index.html → parent.parent.name == 'match'
            parts = path.parts
            if "match" not in parts:
                return
    h1 = soup.select_one("main > h1")
    if not h1:
        return
    title = h1.get_text(strip=True)
    for h3 in soup.select("article.card > header.card-head > h3"):
        if h3.get_text(strip=True) == title:
            # Prefer showing the selection as the card heading when available
            sel = None
            for fact in soup.select("article.card .facts .fact"):
                dt = fact.find("dt")
                dd = fact.find("dd")
                if dt and dd and dt.get_text(strip=True) == "Επιλογή":
                    sel = dd.get_text(strip=True)
                    break
            if sel:
                h3.clear()
                h3.append(sel)
            else:
                h3.decompose()


def polish_record_page(soup: BeautifulSoup) -> None:
    main = soup.find("main")
    if not main:
        return
    h1 = main.find("h1")
    if not h1 or h1.get_text(strip=True) != "Ρεκόρ":
        return

    # Clearer lede + scope sentence (Fun 2 included)
    lede = main.select_one("p.lede")
    if lede:
        lede.clear()
        lede.append(
            "Πώς πάνε οι προτάσεις του site, μόνο από αγώνες που έχουν τελειώσει. "
            "Στο ρεκόρ μετράνε όλες οι δημοσιευμένες επιλογές — Σημεία, Γκολ, "
            "Κορυφαίες της ημέρας και Fun 2."
        )

    # Rename category table label
    for b in main.select("table.rec-tab b"):
        t = b.get_text(strip=True)
        if t == "Ευκαιρία της ημέρας":
            b.string = "Κορυφαίες της ημέρας"

    # Highlights strip from positive ROI category / market rows
    highlights = []
    for table in main.select("table.rec-tab"):
        for tr in table.select("tr"):
            cells = tr.find_all("td")
            if len(cells) < 4:
                continue
            name_el = cells[0].find("b") or cells[0]
            name = name_el.get_text(strip=True)
            roi_el = cells[3].select_one(".pos") or cells[4].select_one(".pos") if len(cells) > 4 else cells[3].select_one(".pos")
            # ROI is usually the 5th logical col (index 3 is units, 4 is ROI) — check structure
            # Columns: name, wl, success, units, roi
            roi_cell = cells[4] if len(cells) >= 5 else cells[3]
            pos = roi_cell.select_one(".pos")
            if not pos:
                continue
            roi_txt = pos.get_text(strip=True)
            if not roi_txt.startswith("+"):
                continue
            units_cell = cells[3]
            units_pos = units_cell.select_one(".pos")
            units_txt = units_pos.get_text(strip=True) if units_pos else ""
            highlights.append((name, roi_txt, units_txt))

    # Prefer distinctive highlights; de-dupe by name
    seen = set()
    uniq = []
    for h in highlights:
        if h[0] in seen:
            continue
        seen.add(h[0])
        uniq.append(h)
    # Put strongest first by parsing ROI percent roughly
    def roi_key(item):
        m = re.search(r"\+([\d]+)(?:,(\d+))?", item[1].replace(".", ","))
        if not m:
            return 0.0
        whole = float(m.group(1))
        frac = float(m.group(2) or 0) / (10 ** len(m.group(2) or "0"))
        return whole + frac

    uniq.sort(key=roi_key, reverse=True)
    top = uniq[:4]

    if top and not main.select_one(".rec-highlights"):
        box = soup.new_tag("section")
        box["class"] = ["rec-highlights"]
        box["aria-label"] = "Πού πάμε καλά"
        head = soup.new_tag("h2")
        head.string = "Πού πάμε καλά"
        box.append(head)
        sub = soup.new_tag("p")
        sub["class"] = ["rec-help"]
        sub.string = "Κατηγορίες και αγορές με θετικό ROI μέχρι σήμερα — για γρήγορη εικόνα."
        box.append(sub)
        ul = soup.new_tag("ul")
        ul["class"] = ["rec-hi-list"]
        for name, roi, units in top:
            li = soup.new_tag("li")
            strong = soup.new_tag("b")
            strong.string = name
            li.append(strong)
            li.append(" ")
            span = soup.new_tag("span")
            span["class"] = ["pos"]
            span.string = greek_decimals(roi) + " ROI"
            li.append(span)
            if units:
                li.append(" · ")
                u = soup.new_tag("span")
                u["class"] = ["pos"]
                u.string = greek_decimals(units) + " μον."
                li.append(u)
            ul.append(li)
        box.append(ul)
        # Insert after rec-cards / before or after rec-help
        cards = main.select_one(".rec-cards")
        if cards:
            cards.insert_after(box)
        else:
            h1.insert_after(box)

    # Recent results: clarify selection; note about same-match markets
    recent_h2 = None
    for h2 in main.find_all("h2"):
        if h2.get_text(strip=True) == "Τελευταία αποτελέσματα":
            recent_h2 = h2
            break
    if recent_h2:
        nxt = recent_h2.next_sibling
        while isinstance(nxt, NavigableString) and not str(nxt).strip():
            nxt = nxt.next_sibling
        already = (
            getattr(nxt, "name", None) == "p"
            and "rec-help" in (nxt.get("class") or [])
            and "Ίδιο ματς" in nxt.get_text()
        )
        if not already:
            note = soup.new_tag("p")
            note["class"] = ["rec-help"]
            note.string = (
                "Ίδιο ματς μπορεί να εμφανίζεται πάνω από μία φορά όταν υπάρχουν "
                "διαφορετικές αγορές (π.χ. GG και NG)· μετράνε χωριστά στο ρεκόρ."
            )
            recent_h2.insert_after(note)

    # Make selection line clearer on list items: "· Sel @odds" → emphasize sel
    for li in main.select("ul.rec-list > li"):
        mspan = li.select_one("span.m")
        if not mspan:
            continue
        # Structure: <a>match</a><br><span class="d">date · cat</span> · selection @odds
        # Add class on the selection portion if we can isolate it
        texts = list(mspan.children)
        # Soft rename "Ευκαιρία" category chip in .d
        d = mspan.select_one("span.d")
        if d and d.string:
            d.string = d.string.replace("Ευκαιρία", "Κορυφαία")
        # Wrap trailing " · Selection @x" text nodes for clarity
        for child in list(mspan.children):
            if isinstance(child, NavigableString):
                s = str(child)
                if "·" in s and "@" in s:
                    # e.g. " · Under 2.5 γκολ @1.86"
                    parts = s.split("·", 1)
                    prefix = parts[0]
                    rest = parts[1].strip() if len(parts) > 1 else ""
                    # rest like "Under 2.5 γκολ @1.86"
                    at = rest.rfind("@")
                    if at > 0:
                        sel = rest[:at].strip()
                        odds = rest[at:].strip()
                        new_nodes = []
                        if prefix:
                            new_nodes.append(NavigableString(prefix + "· "))
                        else:
                            new_nodes.append(NavigableString(" · "))
                        em = soup.new_tag("span")
                        em["class"] = ["rec-sel"]
                        em.string = greek_decimals(sel)
                        new_nodes.append(em)
                        new_nodes.append(NavigableString(" " + greek_decimals(odds)))
                        child.replace_with(new_nodes[0])
                        insert_at = new_nodes[0]
                        for nxt in new_nodes[1:]:
                            insert_at.insert_after(nxt)
                            insert_at = nxt


def polish_home_highlights(soup: BeautifulSoup, path: Path) -> None:
    if path.name != "index.html" or path.parent != ROOT:
        return
    main = soup.find("main")
    if not main:
        return
    # Build a compact "Πού πάμε καλά" from the recap market table if present
    if main.select_one(".home-highlights"):
        return
    recap = main.select_one("section.recap")
    if not recap:
        return
    rows = []
    # Prefer the "Ρεκόρ μέχρι χθες" table (has ROI in a .pos/.neg span)
    for table in recap.select("table"):
        for tr in table.select("tbody tr"):
            tds = tr.find_all("td")
            if len(tds) < 4:
                continue
            name = tds[0].get_text(strip=True)
            if not name:
                continue
            roi = None
            for td in tds:
                roi = td.select_one(".pos")
                if roi and "%" in roi.get_text():
                    break
                roi = None
            if not roi:
                continue
            rows.append((name, roi.get_text(strip=True)))
    if not rows:
        return

    def key(item: tuple[str, str]) -> float:
        raw = item[1].replace(",", ".")
        m = re.search(r"\+([\d.]+)", raw)
        return float(m.group(1)) if m else 0.0

    # Prefer markets over section totals when ROI is strong; keep Σημεία near top if positive
    rows.sort(key=key, reverse=True)
    top = rows[:6]
    box = soup.new_tag("section")
    box["class"] = ["home-highlights"]
    box["aria-label"] = "Πού πάμε καλά"
    h = soup.new_tag("h2")
    h.string = "Πού πάμε καλά"
    box.append(h)
    p = soup.new_tag("p")
    p["class"] = ["mut"]
    p.string = "Αγορές με θετικό ROI μέχρι χθες — για γρήγορη εικόνα πριν τις σημερινές επιλογές."
    box.append(p)
    ul = soup.new_tag("ul")
    ul["class"] = ["rec-hi-list"]
    for name, roi in top:
        li = soup.new_tag("li")
        b = soup.new_tag("b")
        b.string = name
        li.append(b)
        li.append(" ")
        s = soup.new_tag("span")
        s["class"] = ["pos"]
        s.string = greek_decimals(roi) + " ROI"
        li.append(s)
        ul.append(li)
    box.append(ul)
    # Place after hero / before today's heading when possible
    hero = main.select_one("section.hero")
    if hero:
        hero.insert_after(box)
    else:
        main.insert(0, box)


def polish_about(soup: BeautifulSoup, path: Path) -> None:
    if "about" not in path.parts:
        return
    for li in soup.select("main ul li"):
        text = li.get_text(" ", strip=True)
        if text.startswith("Fun 2:"):
            b = li.find("b")
            rest = " Στατιστικό μοτίβο από ιστορικά αποτελέσματα, με ελάχιστο δείγμα 30 αγώνων. Μετράει κανονικά στο ρεκόρ."
            li.clear()
            if b:
                li.append(b)
            else:
                strong = soup.new_tag("b")
                strong.string = "Fun 2:"
                li.append(strong)
            li.append(rest)
        if "μοντέλο μας" in text.lower() or text.startswith("Value:") or text.startswith("Fun:"):
            # Soften "Το μοντέλο μας" meta in category bullets if present
            for node in li.find_all(string=True):
                if "Το μοντέλο μας" in node:
                    node.replace_with(node.replace("Το μοντέλο μας", "Η ανάλυση"))


def process_file(path: Path) -> bool:
    raw = path.read_text(encoding="utf-8")
    soup = BeautifulSoup(raw, "html.parser")
    if not soup.find("main"):
        return False

    rename_sections(soup)
    remap_badges(soup)
    soften_fun2(soup)
    remove_board_intro(soup)
    hide_empty_sections_and_sort(soup)
    dedupe_match_title(soup, path)
    polish_record_page(soup)
    polish_home_highlights(soup, path)
    polish_about(soup, path)
    polish_text_nodes(soup)

    out = str(soup)
    # BeautifulSoup may alter doctype / quoting; keep a clean doctype
    if not out.lower().startswith("<!doctype"):
        out = "<!doctype html>\n" + out
    if out != raw:
        path.write_text(out, encoding="utf-8")
        return True
    return False


def main() -> int:
    paths = []
    paths.append(ROOT / "index.html")
    paths.append(ROOT / "404.html")
    for sub in ("about", "archive", "record"):
        p = ROOT / sub / "index.html"
        if p.exists():
            paths.append(p)
    paths.extend(sorted((ROOT / "posts").glob("*/index.html")))
    paths.extend(sorted((ROOT / "match").glob("*/index.html")))

    changed = 0
    for p in paths:
        if not p.exists():
            continue
        if process_file(p):
            changed += 1
            print(f"updated {p.relative_to(ROOT)}")
    print(f"done: {changed}/{len(paths)} files changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
