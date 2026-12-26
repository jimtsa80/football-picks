#!/usr/bin/env python3
"""Presentation polish for the published static site.

Does NOT change content/posts/*.json picks, odds, or content/record.json results.
Rewrites HTML/CSS presentation: commercial labels, empty sections, record page
clarity, Greek decimal commas, match-center cards, tabs, analytics KPIs,
theme-ready UI assets, and Open Graph / share meta.
"""

from __future__ import annotations

import json
import math
import re
import shutil
import sys
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString, Comment

ROOT = Path(__file__).resolve().parents[1]
SITE_UI_SRC = Path(__file__).resolve().parent / "site_ui"
SITE_BASE = "https://jimtsa80.github.io/football-picks"
ASSET_CSS = "site-ui.css"
ASSET_JS = "site-ui.js"
OG_IMAGE = "og-image.png"
LOGO_SOURCE = "logo-source.jpg"
BRAND_ASSETS = ("logo.png", "favicon.png", OG_IMAGE)
LOGO_SIZE = 512
FAVICON_SIZE = 128
# Keep ~8% breathing room around the emblem after crop (user: 8–10%).
LOGO_CROP_MARGIN = 0.08
HEADER_LOGO_PX = 62
HEADER_LOGO_PX_MOBILE = 50
HERO_LEDE = (
    "Μην πας κουβά στα τυφλά — δες τι λένε οι αριθμοί πριν τη σέντρα."
)
HERO_SUB = "Δημόσιο, επαληθευμένο ρεκόρ κάθε πρωί."
NAV_ITEMS = (
    ("Σήμερα", "/football-picks/", "home"),
    ("Ρεκόρ", "/football-picks/record/", "record"),
    ("Αρχείο", "/football-picks/archive/", "archive"),
    ("Μεθοδολογία", "/football-picks/about/", "about"),
)

LABEL_MAP = {
    "Καλύτερη της ημέρας – όχι value": "Κορυφαία της ημέρας",
    "Καλύτερη της ημέρας - όχι value": "Κορυφαία της ημέρας",
    "Όχι value": None,  # drop badge
    "Ευκαιρία της ημέρας": "Κορυφαία της ημέρας",
    # Public-facing category labels (Fun / Fun 2 / Value → Greek)
    "Fun 2 (στατιστικό μοτίβο)": "Ιστορικό μοτίβο",
    "Fun 2": "Ιστορικό μοτίβο",
    "Fun": "Στατιστική επιλογή",
    "Value": "Κορυφαία επιλογή",
    "Ευκαιρία": "Κορυφαία επιλογή",
}

# Short pills / tabs / value-column chips
CAT_SHORT = {
    "fun": "Στατιστική",
    "fun2": "Μοτίβο",
    "value": "Κορυφαία",
    "top": "Κορυφαία",
}
CAT_FULL = {
    "fun": "Στατιστική επιλογή",
    "fun2": "Ιστορικό μοτίβο",
    "value": "Κορυφαία επιλογή",
    "top": "Κορυφαία επιλογή",
}

SECTION_RENAMES = {
    "Ευκαιρίες της ημέρας": "Κορυφαίες της ημέρας",
    "Ευκαιρίες της Ημέρας": "Κορυφαίες της ημέρας",
}

# Legacy Unicode flags previously injected — strip these for Windows-safe SVG.
_LEGACY_FLAG_EMOJIS = sorted(
    {
        "🏴󠁧󠁢󠁥󠁮󠁧󠁿",
        "🏴󠁧󠁢󠁳󠁣󠁴󠁿",
        "🇬🇷",
        "🇪🇸",
        "🇮🇹",
        "🇩🇪",
        "🇫🇷",
        "🇳🇱",
        "🇵🇹",
        "🇧🇪",
        "🇹🇷",
        "🇦🇹",
        "🇨🇭",
        "🇩🇰",
        "🇸🇪",
        "🇳🇴",
        "🇵🇱",
        "🇷🇴",
        "🇨🇿",
        "🇭🇷",
        "🇯🇵",
        "🇺🇸",
        "🇲🇽",
        "🇦🇷",
        "🇧🇷",
        "🇪🇺",
        "🌎",
    },
    key=len,
    reverse=True,
)


def _star_points(cx: float, cy: float, r: float, n: int = 5) -> str:
    """Compact n-point star polygon for tiny flag emblems."""
    pts: list[str] = []
    inner = r * 0.4
    for i in range(n * 2):
        ang = -math.pi / 2 + i * math.pi / n
        rad = r if i % 2 == 0 else inner
        pts.append(f"{cx + rad * math.cos(ang):.2f},{cy + rad * math.sin(ang):.2f}")
    return " ".join(pts)


def _eu_star_ring() -> str:
    bits: list[str] = []
    for i in range(12):
        ang = -math.pi / 2 + i * (2 * math.pi / 12)
        cx = 9 + 3.55 * math.cos(ang)
        cy = 6 + 3.55 * math.sin(ang)
        bits.append(
            f'<polygon fill="#FFCC00" points="{_star_points(cx, cy, 0.85)}"/>'
        )
    return "".join(bits)


# Country key → inner SVG markup (viewBox 0 0 18 12). Crisp, minimal flags.
COUNTRY_FLAG_INNER: dict[str, str] = {
    # England — St. George's Cross
    "england": (
        '<rect width="18" height="12" fill="#FFF"/>'
        '<rect x="7.2" width="3.6" height="12" fill="#CF142B"/>'
        '<rect y="4.2" width="18" height="3.6" fill="#CF142B"/>'
    ),
    # Scotland — Saltire
    "scotland": (
        '<rect width="18" height="12" fill="#0065BF"/>'
        '<path d="M0 0L18 12M18 0L0 12" stroke="#FFF" stroke-width="2.6" fill="none"/>'
    ),
    # Greece — blue/white stripes + canton cross
    "greece": (
        '<rect width="18" height="12" fill="#0D5EAF"/>'
        '<rect y="1.33" width="18" height="1.33" fill="#FFF"/>'
        '<rect y="4" width="18" height="1.33" fill="#FFF"/>'
        '<rect y="6.67" width="18" height="1.33" fill="#FFF"/>'
        '<rect y="9.33" width="18" height="1.33" fill="#FFF"/>'
        '<rect width="6.5" height="6.67" fill="#0D5EAF"/>'
        '<rect x="2.5" width="1.5" height="6.67" fill="#FFF"/>'
        '<rect y="2.58" width="6.5" height="1.5" fill="#FFF"/>'
    ),
    # Spain — red / yellow / red
    "spain": (
        '<rect width="18" height="3" fill="#AA151B"/>'
        '<rect y="3" width="18" height="6" fill="#F1BF00"/>'
        '<rect y="9" width="18" height="3" fill="#AA151B"/>'
    ),
    # Italy — green / white / red
    "italy": (
        '<rect width="6" height="12" fill="#009246"/>'
        '<rect x="6" width="6" height="12" fill="#FFF"/>'
        '<rect x="12" width="6" height="12" fill="#CE2B37"/>'
    ),
    # Germany — black / red / gold
    "germany": (
        '<rect width="18" height="4" fill="#000"/>'
        '<rect y="4" width="18" height="4" fill="#D00"/>'
        '<rect y="8" width="18" height="4" fill="#FFCE00"/>'
    ),
    # France — blue / white / red
    "france": (
        '<rect width="6" height="12" fill="#002395"/>'
        '<rect x="6" width="6" height="12" fill="#FFF"/>'
        '<rect x="12" width="6" height="12" fill="#ED2939"/>'
    ),
    # Netherlands — red / white / blue
    "netherlands": (
        '<rect width="18" height="4" fill="#AE1C28"/>'
        '<rect y="4" width="18" height="4" fill="#FFF"/>'
        '<rect y="8" width="18" height="4" fill="#21468B"/>'
    ),
    # Portugal — green / red + gold emblem
    "portugal": (
        '<rect width="7.2" height="12" fill="#006600"/>'
        '<rect x="7.2" width="10.8" height="12" fill="#FF0000"/>'
        '<circle cx="7.2" cy="6" r="1.85" fill="#FFD700"/>'
    ),
    # Belgium — black / yellow / red
    "belgium": (
        '<rect width="6" height="12" fill="#000"/>'
        '<rect x="6" width="6" height="12" fill="#FFD90C"/>'
        '<rect x="12" width="6" height="12" fill="#F31830"/>'
    ),
    # Turkey — red field, white crescent & star
    "turkey": (
        '<rect width="18" height="12" fill="#E30A17"/>'
        '<circle cx="7.1" cy="6" r="3.15" fill="#FFF"/>'
        '<circle cx="8.15" cy="6" r="2.5" fill="#E30A17"/>'
        f'<polygon fill="#FFF" points="{_star_points(11.4, 6, 1.35)}"/>'
    ),
    # Sweden — blue with yellow Nordic cross
    "sweden": (
        '<rect width="18" height="12" fill="#006AA7"/>'
        '<rect x="5" width="2.2" height="12" fill="#FECC00"/>'
        '<rect y="4.9" width="18" height="2.2" fill="#FECC00"/>'
    ),
    # Norway — red with white/blue Nordic cross
    "norway": (
        '<rect width="18" height="12" fill="#BA0C2F"/>'
        '<rect x="4.8" width="3.2" height="12" fill="#FFF"/>'
        '<rect y="4.4" width="18" height="3.2" fill="#FFF"/>'
        '<rect x="5.55" width="1.7" height="12" fill="#00205B"/>'
        '<rect y="5.15" width="18" height="1.7" fill="#00205B"/>'
    ),
    # Denmark — red with white Nordic cross
    "denmark": (
        '<rect width="18" height="12" fill="#C8102E"/>'
        '<rect x="5.4" width="2.2" height="12" fill="#FFF"/>'
        '<rect y="4.9" width="18" height="2.2" fill="#FFF"/>'
    ),
    # Austria — red / white / red
    "austria": (
        '<rect width="18" height="4" fill="#ED2939"/>'
        '<rect y="4" width="18" height="4" fill="#FFF"/>'
        '<rect y="8" width="18" height="4" fill="#ED2939"/>'
    ),
    # Switzerland — red with white cross
    "switzerland": (
        '<rect width="18" height="12" fill="#FF0000"/>'
        '<rect x="7.5" y="2.4" width="3" height="7.2" fill="#FFF"/>'
        '<rect x="5.1" y="4.5" width="7.8" height="3" fill="#FFF"/>'
    ),
    # Poland — white / red
    "poland": (
        '<rect width="18" height="6" fill="#FFF"/>'
        '<rect y="6" width="18" height="6" fill="#DC143C"/>'
    ),
    # Romania — blue / yellow / red
    "romania": (
        '<rect width="6" height="12" fill="#002B7F"/>'
        '<rect x="6" width="6" height="12" fill="#FCD116"/>'
        '<rect x="12" width="6" height="12" fill="#CE1126"/>'
    ),
    # Czechia — white / red with blue triangle
    "czechia": (
        '<rect width="18" height="6" fill="#FFF"/>'
        '<rect y="6" width="18" height="6" fill="#D7141A"/>'
        '<polygon points="0,0 9,6 0,12" fill="#11457E"/>'
    ),
    # Croatia — red / white / blue (simplified)
    "croatia": (
        '<rect width="18" height="4" fill="#FF0000"/>'
        '<rect y="4" width="18" height="4" fill="#FFF"/>'
        '<rect y="8" width="18" height="4" fill="#171796"/>'
    ),
    # Argentina — light blue / white / light blue + sun
    "argentina": (
        '<rect width="18" height="4" fill="#74ACDF"/>'
        '<rect y="4" width="18" height="4" fill="#FFF"/>'
        '<rect y="8" width="18" height="4" fill="#74ACDF"/>'
        '<circle cx="9" cy="6" r="1.25" fill="#F6B40E"/>'
    ),
    # Brazil — green / yellow diamond / blue disc
    "brazil": (
        '<rect width="18" height="12" fill="#009B3A"/>'
        '<polygon points="9,1.4 16.2,6 9,10.6 1.8,6" fill="#FEDF00"/>'
        '<circle cx="9" cy="6" r="2.05" fill="#002776"/>'
    ),
    # Mexico — green / white / red + emblem
    "mexico": (
        '<rect width="6" height="12" fill="#006847"/>'
        '<rect x="6" width="6" height="12" fill="#FFF"/>'
        '<rect x="12" width="6" height="12" fill="#CE1126"/>'
        '<circle cx="9" cy="6" r="1.15" fill="#8B4513"/>'
    ),
    # USA — simplified stars & stripes
    "usa": (
        '<rect width="18" height="12" fill="#BF0A30"/>'
        '<rect y="0.92" width="18" height="0.92" fill="#FFF"/>'
        '<rect y="2.77" width="18" height="0.92" fill="#FFF"/>'
        '<rect y="4.62" width="18" height="0.92" fill="#FFF"/>'
        '<rect y="6.46" width="18" height="0.92" fill="#FFF"/>'
        '<rect y="8.31" width="18" height="0.92" fill="#FFF"/>'
        '<rect y="10.15" width="18" height="0.92" fill="#FFF"/>'
        '<rect width="7.4" height="6.5" fill="#002868"/>'
        '<circle cx="1.5" cy="1.4" r="0.35" fill="#FFF"/>'
        '<circle cx="3.2" cy="1.4" r="0.35" fill="#FFF"/>'
        '<circle cx="4.9" cy="1.4" r="0.35" fill="#FFF"/>'
        '<circle cx="6.6" cy="1.4" r="0.35" fill="#FFF"/>'
        '<circle cx="2.35" cy="2.6" r="0.35" fill="#FFF"/>'
        '<circle cx="4.05" cy="2.6" r="0.35" fill="#FFF"/>'
        '<circle cx="5.75" cy="2.6" r="0.35" fill="#FFF"/>'
        '<circle cx="1.5" cy="3.8" r="0.35" fill="#FFF"/>'
        '<circle cx="3.2" cy="3.8" r="0.35" fill="#FFF"/>'
        '<circle cx="4.9" cy="3.8" r="0.35" fill="#FFF"/>'
        '<circle cx="6.6" cy="3.8" r="0.35" fill="#FFF"/>'
        '<circle cx="2.35" cy="5.0" r="0.35" fill="#FFF"/>'
        '<circle cx="4.05" cy="5.0" r="0.35" fill="#FFF"/>'
        '<circle cx="5.75" cy="5.0" r="0.35" fill="#FFF"/>'
    ),
    # Japan — white with red disc
    "japan": (
        '<rect width="18" height="12" fill="#FFF"/>'
        '<circle cx="9" cy="6" r="3.3" fill="#BC002D"/>'
    ),
    # Europe (UEFA) — EU blue with gold star ring
    "europe": (
        '<rect width="18" height="12" fill="#003399"/>' + _eu_star_ring()
    ),
    # Copa Libertadores / CONMEBOL — deep blue with gold star
    "conmebol": (
        '<rect width="18" height="12" fill="#0A3D62"/>'
        f'<polygon fill="#F4C430" points="{_star_points(9, 6, 3.2)}"/>'
    ),
}

# League name → country key (covers every league_name seen in published HTML)
LEAGUE_COUNTRY: dict[str, str] = {
    "Premier League": "england",
    "Championship": "england",
    "League One": "england",
    "League Two": "england",
    "FA Cup": "england",
    "EFL Cup": "england",
    "Greek Super League": "greece",
    "Super League Ελλάδας": "greece",
    "Super League 2": "greece",
    "La Liga": "spain",
    "La Liga 2": "spain",
    "Segunda División": "spain",
    "Segunda Division": "spain",
    "Segunda": "spain",
    "Copa del Rey": "spain",
    "Serie A": "italy",
    "Serie B": "italy",
    "Bundesliga": "germany",
    "2. Bundesliga": "germany",
    "Ligue 1": "france",
    "Ligue 2": "france",
    "Primeira Liga": "portugal",
    "Liga Portugal": "portugal",
    "Eredivisie": "netherlands",
    "Jupiler Pro League": "belgium",
    "Pro League": "belgium",
    "First Division A": "belgium",
    "Süper Lig": "turkey",
    "Super Lig": "turkey",
    "Scottish Premiership": "scotland",
    "Scottish": "scotland",
    "Premiership": "scotland",
    "Bundesliga Αυστρίας": "austria",
    "Austrian Bundesliga": "austria",
    "Super League Ελβετίας": "switzerland",
    "Superliga": "denmark",
    "Allsvenskan": "sweden",
    "Eliteserien": "norway",
    "Ekstraklasa": "poland",
    "Liga I Ρουμανίας": "romania",
    "Fortuna Liga": "czechia",
    "HNL": "croatia",
    "J1 League": "japan",
    "MLS": "usa",
    "Liga MX": "mexico",
    "UEFA Champions League": "europe",
    "Champions League": "europe",
    "Europa League": "europe",
    "Conference League": "europe",
    "Copa Libertadores": "conmebol",
    "Brasileirão": "brazil",
    "Liga Profesional": "argentina",
}
# Longest names first so "Super League Ελλάδας" wins over shorter keys
_LEAGUE_FLAG_KEYS = sorted(LEAGUE_COUNTRY.keys(), key=len, reverse=True)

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
    # Skip all SVG descendants (text/title/etc.) — chart rebuild owns those labels
    for parent in getattr(tag, "parents", []):
        if getattr(parent, "name", None) == "svg":
            return True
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
        # Longer Fun labels first so "Fun 2" is not partially eaten by "Fun"
        for old, repl in sorted(
            ((k, v) for k, v in LABEL_MAP.items() if v is not None),
            key=lambda kv: -len(kv[0]),
        ):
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
            ("οπότε δεν είναι value. ", ""),
            ("οπότε δεν είναι value· ", "· "),
            ("οπότε δεν είναι value: ", ": "),
            ("άρα δεν είναι value. ", ""),
            ("άρα δεν είναι value — ", "— "),
            ("άρα δεν είναι value, ", ""),
            (": δεν είναι value. ", ". "),
            (": δεν είναι value, μόνο για ενημέρωση. ", ". "),
            ("δεν είναι value, αφού ", "αφού "),
            ("Παρ' όλα αυτά, δεν είναι value, ", "Παρ' όλα αυτά, "),
            ("Παρ' όλα αυτά, αφού η απόδοση", "Η απόδοση"),
        ]
        for a, b in soft_pairs:
            new = new.replace(a, b)
        # Generic leftover softener (keeps odds/picks untouched)
        new = re.sub(
            r"(?i)(?:,?\s*)(?:οπότε|άρα)?\s*δεν είναι value(?:\s*[—\-–:,·])?\s*",
            " ",
            new,
        )
        # Drop leftover "όχι value" without leaving dangling "και." / ",."
        new = re.sub(r"(?i)\s+και\s+όχι value\.?", ".", new)
        new = re.sub(r"(?i)\s*,\s*όχι value\.?", ".", new)
        new = re.sub(r"(?i)\s*\(\s*όχι value\s*\)\.?", "", new)
        new = re.sub(r"(?i)\s+όχι value\.?", ".", new)
        new = new.replace("και δεν είναι value", "· στατιστική παρατήρηση")
        # Repair dangling conjunctions left by prior Fun / value rewrites
        new = re.sub(r"\s+και\s*\.", ".", new)
        new = re.sub(r"\s+και\s*—", " —", new)
        new = re.sub(r"\s*,\s*\.", ".", new)
        new = re.sub(r"\(\s*\)", "", new)
        new = re.sub(r"\s{2,}", " ", new)
        # Don't strip spaces before middle-dot (·) — used as a separator in UI copy
        new = re.sub(r"\s+([.,;:])", r"\1", new)
        # Light cleanup of leftover "Δεν προτείνουμε επίσης..." editorial asides
        new = new.replace(" Δεν προτείνουμε επίσης ", " Επίσης σημειώνουμε ")
        new = new.replace("αλλά δεν την προτείνουμε.", "αλλά μένει οριακή.")
        # Leftover Fun / Fun 2 phrasing in footnotes & record lists
        new = new.replace(" · Fun 2", " · Μοτίβο")
        new = new.replace(" · Fun", " · Στατιστική")
        new = new.replace("Fun 2 (στατιστικό μοτίβο)", "Ιστορικό μοτίβο")
        new = re.sub(
            r"«Μοτίβο»\s*=\s*στατιστικό μοτίβο\s*\([^)]*\):",
            "«Μοτίβο» = ιστορικό στατιστικό μοτίβο:",
            new,
        )
        new = greek_decimals(new)
        if new != raw:
            node.replace_with(new)


def _rewrite_fun_phrasing(text: str) -> str:
    """Replace leftover Fun / Fun 2 / Value jargon in titles and short labels."""
    if not text:
        return text
    new = text
    for old, repl in sorted(
        ((k, v) for k, v in LABEL_MAP.items() if v is not None),
        key=lambda kv: -len(kv[0]),
    ):
        new = new.replace(old, repl)
    new = new.replace("Fun 2 μοτίβο", "Ιστορικό μοτίβο")
    new = new.replace("φίλτρο Fun", "φίλτρο Στατιστική")
    new = new.replace("κατηγορία Fun", "κατηγορία Στατιστική")
    return new


def remap_badges(soup: BeautifulSoup) -> None:
    for badge in list(soup.select(".badge, .badge-lab-none, .badge-lab-none_top, span.badge")):
        text = badge.get_text(strip=True)
        classes = badge.get("class") or []
        if badge.get("title"):
            badge["title"] = _rewrite_fun_phrasing(badge["title"])
        # Drop hard "don't play" badges — leave the reader to decide
        if "badge-norec" in classes or text in {"Δεν προτείνεται", "Όχι value"}:
            badge.decompose()
            continue
        # Category badges: Fun / Fun 2 / Value → clear Greek
        if "badge-cat-fun2" in classes or text in {
            "Fun 2",
            "Fun 2 (στατιστικό μοτίβο)",
            "Ιστορικό μοτίβο",
        }:
            badge.string = CAT_FULL["fun2"]
            continue
        if "badge-cat-fun" in classes or text in {"Fun", "Στατιστική επιλογή"}:
            badge.string = CAT_FULL["fun"]
            continue
        if "badge-cat-value" in classes or text in {"Value", "Κορυφαία επιλογή"}:
            badge.string = CAT_FULL["value"]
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
            # "Ιστορικά μοτίβα – δεν προτείνονται (2)" → commercial Greek
            m = re.search(r"\((\d+)\)\s*$", text)
            n = m.group(1) if m else None
            summary.clear()
            if n:
                summary.append(f"Ιστορικά μοτίβα ({n})")
            else:
                summary.append("Ιστορικά μοτίβα")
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


def _fmt_greek_units(value: float, digits: int = 2) -> str:
    """Format a number for visible Greek labels (comma decimal, keep sign)."""
    sign = "+" if value > 0 else ("−" if value < 0 else "")
    body = f"{abs(value):.{digits}f}".replace(".", ",")
    return f"{sign}{body}"


def _fmt_axis_tick(value: float) -> str:
    """Compact y-axis tick: whole numbers without ,00; Greek minus."""
    if abs(value) < 1e-9:
        return "0"
    if abs(value - round(value)) < 1e-9:
        n = int(round(value))
        if n > 0:
            return f"+{n}"
        return f"−{abs(n)}"
    return _fmt_greek_units(value, 1)


def _nice_ticks(lo: float, hi: float, target: int = 6) -> list[float]:
    """Nice inclusive ticks covering [lo, hi], preferring little empty overshoot."""
    if hi < lo:
        lo, hi = hi, lo
    if abs(hi - lo) < 1e-9:
        lo, hi = lo - 1.0, hi + 1.0
    span = hi - lo
    raw_step = span / max(target - 1, 1)
    exp = math.floor(math.log10(raw_step)) if raw_step > 0 else 0

    best: tuple[float, float, float] | None = None
    best_score = None
    for exp_adj in (-1, 0, 1):
        base = 10 ** (exp + exp_adj)
        for mult in (1.0, 2.0, 2.5, 5.0, 10.0):
            step = mult * base
            if step <= 0:
                continue
            tick_lo = math.floor(lo / step) * step
            tick_hi = math.ceil(hi / step) * step
            n = int(round((tick_hi - tick_lo) / step)) + 1
            if n < 4 or n > 14:
                continue
            # Must include 0 when data crosses it
            if lo <= 0 <= hi:
                # snap so 0 is on a tick
                if abs((0 - tick_lo) / step - round((0 - tick_lo) / step)) > 1e-9:
                    continue
            overshoot = (tick_hi - tick_lo) - span
            # Prefer low overshoot over hitting target tick count exactly
            score = (overshoot / span) * 10 + abs(n - target) * 0.35
            if best_score is None or score < best_score:
                best_score = score
                best = (tick_lo, tick_hi, step)

    if best is None:
        step = raw_step or 1.0
        tick_lo, tick_hi = lo, hi
    else:
        tick_lo, tick_hi, step = best

    ticks: list[float] = []
    x = tick_lo
    while x <= tick_hi + step * 0.5:
        ticks.append(round(x, 10))
        x += step
    if ticks and ticks[0] <= 0.0 <= ticks[-1] and all(abs(t) > 1e-9 for t in ticks):
        ticks.append(0.0)
        ticks = sorted(set(round(t, 10) for t in ticks))
    return ticks


def _extract_chart_points(svg) -> list[tuple[str, float]]:
    """Read (date_label, cumulative_units) from published chart circle titles."""
    points: list[tuple[str, float]] = []
    title_re = re.compile(
        r"(?P<label>\d{1,2}/\d{1,2})\s*:\s*(?P<sign>[+\-−])?(?P<num>\d+(?:[.,]\d+)?)"
    )
    for circ in svg.find_all("circle"):
        title = circ.find("title")
        if not title:
            continue
        m = title_re.search(title.get_text(" ", strip=True))
        if not m:
            continue
        num = float(m.group("num").replace(",", "."))
        sign = m.group("sign") or ""
        if sign in {"-", "−"}:
            num = -num
        points.append((m.group("label"), num))
    return points


def _pick_x_labels(
    labels: list[str], xs: list[float], min_gap: float
) -> list[tuple[float, str]]:
    """Choose non-overlapping x-axis labels; always keep first and last."""
    if not labels:
        return []
    n = len(labels)
    chosen: list[tuple[float, str]] = [(xs[0], labels[0])]
    last_x = xs[0]
    # Prefer roughly evenly spaced intermediates
    for i in range(1, n - 1):
        if xs[i] - last_x >= min_gap and (xs[-1] - xs[i]) >= min_gap:
            chosen.append((xs[i], labels[i]))
            last_x = xs[i]
    if n > 1:
        if xs[-1] - last_x < min_gap and len(chosen) > 1:
            # Drop previous intermediate if it collides with the final date
            chosen.pop()
        chosen.append((xs[-1], labels[-1]))
    return chosen


def build_profit_chart_svg(points: list[tuple[str, float]], soup: BeautifulSoup):
    """Build a clearer cumulative P/L SVG from (date, units) points."""
    if not points:
        return None

    # Geometry sized for ~390px phones first (user units ≈ CSS px there).
    # Wider desktops scale the SVG up; cap via CSS max-width so type stays sane.
    W, H = 390, 300
    pad_l, pad_r, pad_t, pad_b = 40, 36, 22, 36
    plot_w = W - pad_l - pad_r
    plot_h = H - pad_t - pad_b

    values = [0.0] + [v for _, v in points]
    data_lo = min(values)
    data_hi = max(values)
    pad = max(0.35, (data_hi - data_lo) * 0.03)
    y_lo = min(0.0, data_lo) - pad
    y_hi = max(0.0, data_hi) + pad
    # Prefer ticks that hug the data (less empty ± margin)
    ticks = _nice_ticks(y_lo, y_hi, target=10)
    y_lo = ticks[0]
    y_hi = ticks[-1]
    y_span = y_hi - y_lo or 1.0

    def x_at(i: int, n: int) -> float:
        if n <= 1:
            return pad_l + plot_w
        return pad_l + plot_w * (i / (n - 1))

    def y_at(v: float) -> float:
        return pad_t + plot_h * (1.0 - (v - y_lo) / y_span)

    n = len(points) + 1  # include origin
    coords: list[tuple[float, float, float, str | None]] = []
    coords.append((x_at(0, n), y_at(0.0), 0.0, None))
    for i, (label, val) in enumerate(points, start=1):
        coords.append((x_at(i, n), y_at(val), val, label))

    svg = soup.new_tag("svg")
    svg["viewBox"] = f"0 0 {W} {H}"
    svg["role"] = "img"
    svg["aria-label"] = "Κέρδος ή ζημιά σε μονάδες, αθροιστικά ανά ημέρα"
    svg["style"] = "color:var(--fg);width:100%;height:auto;display:block"

    # Soft band: above zero tint / below zero tint
    zero_y = y_at(0.0)
    pos_band = soup.new_tag("rect")
    pos_band["x"] = str(pad_l)
    pos_band["y"] = str(pad_t)
    pos_band["width"] = str(plot_w)
    pos_band["height"] = str(max(0.0, zero_y - pad_t))
    pos_band["fill"] = "var(--ok)"
    pos_band["fill-opacity"] = "0.05"
    svg.append(pos_band)
    neg_band = soup.new_tag("rect")
    neg_band["x"] = str(pad_l)
    neg_band["y"] = str(zero_y)
    neg_band["width"] = str(plot_w)
    neg_band["height"] = str(max(0.0, pad_t + plot_h - zero_y))
    neg_band["fill"] = "var(--bad)"
    neg_band["fill-opacity"] = "0.05"
    svg.append(neg_band)

    # Grid + y labels (grid on every tick; labels only on majors to avoid clutter)
    for t in ticks:
        yy = round(y_at(t), 1)
        is_zero = abs(t) < 1e-9
        # Label 0 and multiples of 5 only (skip ±12,5 next to ±10)
        is_major = is_zero or abs(t % 5) < 1e-9
        line = soup.new_tag("line")
        line["x1"] = str(pad_l)
        line["x2"] = str(pad_l + plot_w)
        line["y1"] = str(yy)
        line["y2"] = str(yy)
        if is_zero:
            line["stroke"] = "currentColor"
            line["stroke-opacity"] = "0.75"
            line["stroke-width"] = "2"
        else:
            line["stroke"] = "currentColor"
            line["stroke-opacity"] = "0.14" if not is_major else "0.2"
            line["stroke-width"] = "1"
            line["stroke-dasharray"] = "3 4"
        svg.append(line)
        if not is_major:
            continue
        lab = soup.new_tag("text")
        lab["x"] = str(pad_l - 8)
        lab["y"] = str(yy + 4)
        lab["text-anchor"] = "end"
        lab["class"] = "rec-chart-axis"
        lab["font-size"] = "12"
        lab["font-weight"] = "700" if is_zero else "600"
        lab["fill"] = "currentColor"
        lab["fill-opacity"] = "0.95" if is_zero else "0.85"
        lab.string = _fmt_axis_tick(t)
        svg.append(lab)

    # X labels — start marker + non-overlapping dates
    date_labels = ["αρχή"] + [lab for lab, _ in points]
    date_xs = [c[0] for c in coords]
    # ~48 units ≈ readable gap at font-size 12 in a 390-wide viewBox
    for xx, text in _pick_x_labels(date_labels, date_xs, min_gap=48):
        lab = soup.new_tag("text")
        lab["x"] = f"{xx:.1f}"
        lab["y"] = str(H - 12)
        lab["text-anchor"] = "middle"
        lab["class"] = "rec-chart-axis"
        lab["font-size"] = "12"
        lab["font-weight"] = "600"
        lab["fill"] = "currentColor"
        lab["fill-opacity"] = "0.85"
        lab.string = text
        svg.append(lab)

    # Segments colored by direction
    for i in range(1, len(coords)):
        x1, y1, _, _ = coords[i - 1]
        x2, y2, v2, _ = coords[i]
        seg = soup.new_tag("line")
        seg["x1"] = f"{x1:.1f}"
        seg["y1"] = f"{y1:.1f}"
        seg["x2"] = f"{x2:.1f}"
        seg["y2"] = f"{y2:.1f}"
        rising = v2 >= coords[i - 1][2]
        seg["stroke"] = "var(--ok)" if rising else "var(--bad)"
        seg["stroke-width"] = "3.2"
        seg["stroke-linecap"] = "round"
        seg["stroke-linejoin"] = "round"
        svg.append(seg)

    # Points
    for i, (xx, yy, val, label) in enumerate(coords):
        if i == 0:
            continue
        rising = val >= coords[i - 1][2]
        circ = soup.new_tag("circle")
        circ["cx"] = f"{xx:.1f}"
        circ["cy"] = f"{yy:.1f}"
        is_last = i == len(coords) - 1
        circ["r"] = "5" if is_last else "3.6"
        # Final marker: P/L sign; intermediates: segment direction
        if is_last:
            circ["fill"] = "var(--ok)" if val >= 0 else "var(--bad)"
        else:
            circ["fill"] = "var(--ok)" if rising else "var(--bad)"
        circ["stroke"] = "var(--card)"
        circ["stroke-width"] = "1.6"
        circ["data-date"] = label or ""
        circ["data-units"] = _fmt_greek_units(val)
        title = soup.new_tag("title")
        title.string = f"{label}: {_fmt_greek_units(val)} μονάδες"
        circ.append(title)
        svg.append(circ)

    # End value callout — offset so it never sits on the line
    last_x, last_y, last_v, _ = coords[-1]
    end = soup.new_tag("text")
    end["class"] = "rec-chart-end"
    end["font-size"] = "14"
    end["font-weight"] = "750"
    end["fill"] = "var(--ok)" if last_v >= 0 else "var(--bad)"
    label_txt = f"{_fmt_greek_units(last_v)} μον."
    # Prefer above the point when there is room; else below; keep inside plot
    above = last_y - pad_t > 24
    end_y = (last_y - 12) if above else (last_y + 18)
    # If near the right edge, anchor end and shift left of the point
    if last_x > pad_l + plot_w * 0.7:
        end["text-anchor"] = "end"
        end["x"] = f"{last_x - 8:.1f}"
    else:
        end["text-anchor"] = "start"
        end["x"] = f"{last_x + 8:.1f}"
    end["y"] = f"{end_y:.1f}"
    end.string = label_txt
    svg.append(end)

    return svg


def polish_profit_chart(soup: BeautifulSoup) -> None:
    """Rewrite the record-page P/L chart for readability (survives daily Publish)."""
    wrap = soup.select_one("div.rec-chart")
    if not wrap:
        return
    old = wrap.find("svg")
    if not old:
        return
    points = _extract_chart_points(old)
    if len(points) < 2:
        return
    new_svg = build_profit_chart_svg(points, soup)
    if new_svg is None:
        return
    old.replace_with(new_svg)


def polish_record_page(soup: BeautifulSoup) -> None:
    main = soup.find("main")
    if not main:
        return
    h1 = main.find("h1")
    if not h1 or h1.get_text(strip=True) != "Ρεκόρ":
        return

    # Clearer lede + scope sentence (historical patterns included)
    lede = main.select_one("p.lede")
    if lede:
        lede.clear()
        lede.append(
            "Πώς πάνε οι προτάσεις του site, μόνο από αγώνες που έχουν τελειώσει. "
            "Στο ρεκόρ μετράνε όλες οι δημοσιευμένες επιλογές — Σημεία, Γκολ, "
            "Κορυφαίες της ημέρας και ιστορικά μοτίβα."
        )

    polish_profit_chart(soup)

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
        ul["class"] = ["rec-hi-list", "hi-tiles"]
        for name, roi, units in top:
            ul.append(_hi_tile_li(soup, name, roi, units))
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
    ul["class"] = ["rec-hi-list", "hi-tiles"]
    for name, roi in top:
        ul.append(_hi_tile_li(soup, name, roi, None))
    box.append(ul)
    # Place after hero / before today's heading when possible
    hero = main.select_one("section.hero")
    if hero:
        hero.insert_after(box)
    else:
        main.insert(0, box)


def _roi_percent_only(roi_text: str) -> str:
    """'+36,0% ROI' / '+36,0%' → '+36,0%'."""
    m = re.search(r"([+−-]?\d+[.,]\d+\s*%)", roi_text or "")
    if m:
        return m.group(1)
    return (roi_text or "").replace(" ROI", "").strip()


def _hi_tile_li(soup: BeautifulSoup, name: str, roi: str, units: str | None):
    """One highlight tile: big ROI on top, market name below."""
    li = soup.new_tag("li")
    li["class"] = ["hi-tile"]
    roi_span = soup.new_tag("span")
    roi_span["class"] = ["hi-roi", "pos"]
    roi_span.string = greek_decimals(_roi_percent_only(roi))
    li.append(roi_span)
    name_span = soup.new_tag("span")
    name_span["class"] = ["hi-name"]
    name_span.string = name
    li.append(name_span)
    if units:
        u = soup.new_tag("span")
        u["class"] = ["hi-units", "pos"]
        u.string = greek_decimals(units) + " μον."
        li.append(u)
    return li


def polish_highlight_tiles(soup: BeautifulSoup) -> None:
    """Upgrade .rec-hi-list bullets into responsive ROI tile cards (idempotent)."""
    for ul in soup.select("ul.rec-hi-list"):
        classes = ul.get("class") or []
        if isinstance(classes, str):
            classes = [classes]
        items: list[tuple[str, str, str | None]] = []
        for li in ul.find_all("li", recursive=False):
            if "hi-tile" in (li.get("class") or []) and li.select_one(".hi-roi") and li.select_one(".hi-name"):
                name = li.select_one(".hi-name").get_text(strip=True)
                roi = li.select_one(".hi-roi").get_text(strip=True)
                units_el = li.select_one(".hi-units")
                units = units_el.get_text(strip=True).replace(" μον.", "") if units_el else None
                items.append((name, roi, units))
                continue
            name_el = li.find("b") or li.select_one(".hi-name")
            roi_el = li.select_one(".pos, .hi-roi")
            if not name_el or not roi_el:
                continue
            name = name_el.get_text(strip=True)
            roi = _roi_percent_only(roi_el.get_text(strip=True))
            units = None
            poses = li.select(".pos")
            if len(poses) >= 2 and "μον" in poses[1].get_text():
                units = poses[1].get_text(strip=True).replace(" μον.", "")
            items.append((name, roi, units))
        if not items:
            continue
        ul.clear()
        if "hi-tiles" not in classes:
            classes.append("hi-tiles")
        ul["class"] = classes
        for name, roi, units in items:
            ul.append(_hi_tile_li(soup, name, roi, units))


ABOUT_META_DESC = (
    "Στατιστική ανάλυση και τεχνητή νοημοσύνη για τις καθημερινές επιλογές "
    "ποδοσφαίρου — δημόσια καταγραφή πριν τη σέντρα και ανοιχτή εκκαθάριση."
)

ABOUT_INTRO = (
    "Κάθε πρωί, πριν τη σέντρα, αξιολογούμε το ποδοσφαιρικό πρόγραμμα της ημέρας "
    "μέσα από το δικό μας σύστημα στατιστικής ανάλυσης και τεχνητής νοημοσύνης. "
    "Κάθε επιλογή καταγράφεται δημόσια πριν την έναρξη του αγώνα, παραμένει "
    "αμετάβλητη στο αρχείο και εκκαθαρίζεται ανοιχτά μετά τη λήξη."
)

ABOUT_APPROACH = (
    (
        "Ιδιόκτητα στατιστικά μοντέλα",
        "Εκτιμούμε την πραγματική δυναμική κάθε αγώνα συνδυάζοντας πολυετή ιστορικά "
        "δεδομένα, προηγμένους δείκτες αγωνιστικής απόδοσης και χαρακτηριστικά κάθε πρωταθλήματος.",
    ),
    (
        "Ανάλυση αγοράς",
        "Συγκρίνουμε τις δικές μας εκτιμήσεις με τη συμπεριφορά της διεθνούς αγοράς, "
        "ώστε να ξεχωρίζουμε τις περιπτώσεις όπου η προσφερόμενη τιμή παρουσιάζει "
        "ουσιαστικό στατιστικό ενδιαφέρον.",
    ),
    (
        "Αγωνιστικό πλαίσιο",
        "Οι αριθμοί φιλτράρονται με βάση την τρέχουσα αγωνιστική εικόνα, τη δυναμική "
        "των ομάδων και τα βασικά νέα πριν τη σέντρα.",
    ),
    (
        "Αυστηρή επιλεκτικότητα",
        "Δημοσιεύουμε μόνο όσες επιλογές περνούν τους εσωτερικούς μας ελέγχους ποιότητας. "
        "Αν μια μέρα το πρόγραμμα δεν προσφέρει καθαρές ευκαιρίες, μένουμε χωρίς προτάσεις.",
    ),
)

ABOUT_ORG_BEFORE_RECORD = (
    "Οι επιλογές οργανώνονται σε Σημεία και Γκολ, με ξεχωριστή ανάδειξη για τις "
    "Κορυφαίες της ημέρας και τις επιλογές που προκύπτουν από Ιστορικά μοτίβα. "
    "Όλες οι προτάσεις μετρώνται ισότιμα με 1 μονάδα (flat staking), με πλήρες "
    "δημόσιο ιστορικό επιτυχίας, ROI ανά αγορά και δείκτες μακροχρόνιας ποιότητας "
    "στη σελίδα "
)
ABOUT_ORG_AFTER_RECORD = "."

ABOUT_RESPONSIBLE = (
    "Το περιεχόμενο αποτελεί στατιστική ανάλυση και όχι εγγύηση κέρδους. "
    "Οι αποδόσεις είναι ενδεικτικές τιμές αναφοράς τη στιγμή της δημοσίευσης. "
    "Δεν είμαστε στοιχηματική εταιρεία και δεν δεχόμαστε χρήματα. "
    "Ο ιστότοπος απευθύνεται αποκλειστικά σε άτομα άνω των 18 ετών."
)

ABOUT_RG_HTML = (
    "<b>18+· Παίξε υπεύθυνα.</b> Το περιεχόμενο είναι στατιστική ανάλυση, "
    "όχι στοιχηματική συμβουλή και δεν εγγυάται κέρδος. Ο στοιχηματισμός ενέχει "
    "κίνδυνο οικονομικής απώλειας και εθισμού. Δεν διαφημίζουμε ούτε συνεργαζόμαστε "
    "με στοιχηματικές εταιρείες. Πληροφορίες: "
    '<a href="https://www.gamingcommission.gov.gr/" rel="noopener">'
    "Ελληνική Επιτροπή Εποπτείας και Ελέγχου Παιγνίων (ΕΕΕΠ)</a>."
)


def polish_about(soup: BeautifulSoup, path: Path) -> None:
    """Replace Μεθοδολογία body with the approved closed scientific copy (idempotent)."""
    if "about" not in path.parts:
        return
    main = soup.find("main")
    if not main:
        return

    # Meta descriptions — keep closed / non-technical
    head = soup.find("head")
    if head:
        for attrs in (
            {"name": "description"},
            {"property": "og:description"},
            {"name": "twitter:description"},
        ):
            tag = head.find("meta", attrs=attrs)
            if tag is None:
                tag = soup.new_tag("meta")
                for k, v in attrs.items():
                    tag[k] = v
                head.append(tag)
            tag["content"] = ABOUT_META_DESC

    # Rebuild main content; share-row is re-inserted later by ensure_copy_link
    main.clear()

    h1 = soup.new_tag("h1")
    h1.string = "Μεθοδολογία"
    main.append(h1)

    intro = soup.new_tag("p")
    intro["class"] = ["lede"]
    intro.string = ABOUT_INTRO
    main.append(intro)

    h2_approach = soup.new_tag("h2")
    h2_approach.string = "Η προσέγγισή μας"
    main.append(h2_approach)

    grid = soup.new_tag("div")
    grid["class"] = ["about-pillars"]
    for title, body in ABOUT_APPROACH:
        # Use div.card (not article.card) so enhance_match_cards leaves these alone
        card = soup.new_tag("div")
        card["class"] = ["card"]
        h3 = soup.new_tag("h3")
        h3.string = title
        card.append(h3)
        p = soup.new_tag("p")
        p.string = body
        card.append(p)
        grid.append(card)
    main.append(grid)

    h2_org = soup.new_tag("h2")
    h2_org.string = "Οργάνωση & Διαφάνεια"
    main.append(h2_org)

    org = soup.new_tag("p")
    org.append(ABOUT_ORG_BEFORE_RECORD)
    link = soup.new_tag("a", href="/football-picks/record/")
    link.string = "Ρεκόρ"
    org.append(link)
    org.append(ABOUT_ORG_AFTER_RECORD)
    main.append(org)

    h2_resp = soup.new_tag("h2")
    h2_resp.string = "Υπεύθυνο παιχνίδι"
    main.append(h2_resp)

    resp = soup.new_tag("p")
    resp.string = ABOUT_RESPONSIBLE
    main.append(resp)

    rg = soup.new_tag("div")
    rg["class"] = ["rg"]
    frag = BeautifulSoup(f"<div>{ABOUT_RG_HTML}</div>", "html.parser")
    wrapper = frag.find("div")
    if wrapper:
        for child in list(wrapper.contents):
            rg.append(child)
    main.append(rg)


def ensure_chart_css(css_path: Path) -> bool:
    """Keep .rec-chart CSS readable after Publish (idempotent replace)."""
    if not css_path.exists():
        return False
    raw = css_path.read_text(encoding="utf-8")
    block = (
        ".rec-chart{background:var(--card);border:1px solid var(--line);"
        "border-radius:var(--radius);padding:14px 12px 10px;"
        "box-shadow:var(--card-shadow);margin:12px 0 16px}\n"
        ".rec-chart svg{display:block;width:100%;max-width:560px;height:auto;margin:0 auto}\n"
        "@media (max-width:560px){.rec-chart{padding:12px 6px 8px}}"
    )
    pattern = re.compile(
        r"\.rec-chart\{[^}]*\}\s*\.rec-chart svg\{[^}]*\}"
        r"(?:\s*\.rec-chart svg text\.rec-chart-axis\{[^}]*\})?"
        r"(?:\s*\.rec-chart svg text\.rec-chart-end\{[^}]*\})?"
        r"(?:\s*@media \(min-width:700px\)\{[^}]*\{[^}]*\}[^}]*\{[^}]*\}[^}]*\})?"
        r"(?:\s*@media \(max-width:560px\)\{\.rec-chart\{[^}]*\}\})?",
        re.MULTILINE,
    )
    if pattern.search(raw):
        new = pattern.sub(block, raw, count=1)
    elif ".rec-chart{" in raw:
        return False
    else:
        new = raw.rstrip() + "\n" + block + "\n"
    if new == raw:
        return False
    css_path.write_text(new, encoding="utf-8")
    return True


HEADER_HERO_CSS = """/* pk-header-hero */
.site-header .w{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;padding-top:10px;padding-bottom:10px}
.brand{display:inline-flex;align-items:center;gap:12px;color:var(--header-fg);text-decoration:none;font-weight:750;font-size:1.18rem;letter-spacing:.01em;min-width:0;line-height:1.15}
.brand img.logo{width:62px;height:62px;object-fit:contain;border-radius:14px;background:transparent;border:1px solid rgba(245,249,252,.22);box-shadow:0 4px 14px rgba(0,0,0,.28);flex:0 0 auto}
html[data-theme="dark"] .brand img.logo{border-color:rgba(76,194,90,.38);box-shadow:0 0 0 1px rgba(76,194,90,.12),0 6px 18px rgba(0,0,0,.45)}
.site-nav{display:flex;flex-wrap:wrap;gap:3px;margin-left:auto;align-items:center}
.site-nav a{color:var(--header-fg);text-decoration:none;padding:6px 10px;border-radius:999px;font-size:.9rem;opacity:.9}
.site-nav a:hover,.site-nav a:focus-visible{background:rgba(43,123,196,.35);outline:none;opacity:1}
.site-nav a.is-active,.site-nav a[aria-current="page"]{background:rgba(43,123,196,.45);opacity:1;font-weight:750;box-shadow:inset 0 0 0 1px rgba(245,249,252,.18)}
.hero{display:block;margin:14px 0 6px;padding:10px 0 4px;align-items:stretch}
.hero-logo{display:none!important}
.hero.hero-intro{display:flex;flex-direction:column;align-items:flex-start;gap:12px;margin:12px 0 8px;padding:4px 0 2px;text-align:left}
.hero-lede{font-size:clamp(1.15rem,2.8vw,1.45rem);line-height:1.35;font-weight:700;color:var(--heading);margin:0;max-width:38rem;text-wrap:pretty;text-align:left}
.hero-ctas{display:flex;flex-wrap:wrap;gap:8px;align-items:center;justify-content:flex-start}
.hero-pill{display:inline-flex;align-items:center;padding:6px 12px;border-radius:999px;border:1px solid var(--line);background:var(--card);color:var(--fg);text-decoration:none;font-size:.82rem;font-weight:750;line-height:1.2;box-shadow:var(--card-shadow)}
.hero-pill:hover,.hero-pill:focus-visible{border-color:var(--blue);outline:none}
.hero-pill-accent{background:var(--navy);color:#F5F9FC;border-color:var(--navy)}
html[data-theme="dark"] .hero-pill-accent{background:var(--acc);border-color:var(--acc);color:#0B1624}
@media(max-width:520px){
  .site-header .w{gap:6px 8px;padding-top:8px;padding-bottom:8px}
  .brand{font-size:1.02rem;gap:10px}
  .brand img.logo{width:50px;height:50px;border-radius:12px}
  .site-nav{margin-left:0;width:100%;gap:2px 4px}
  .site-nav a{padding:5px 8px;font-size:.8rem;white-space:nowrap}
  .theme-toggle{width:32px;height:32px;margin-left:auto}
  .hero.hero-intro{margin:8px 0 4px;gap:10px}
  .hero-lede{font-size:1.08rem;line-height:1.4}
  .hero-pill{font-size:.78rem;padding:5px 10px}
}
/* /pk-header-hero */
"""


def ensure_header_hero_css(css_path: Path) -> bool:
    """Idempotently inject slim header + editorial hero rules into style.css."""
    if not css_path.exists():
        return False
    raw = css_path.read_text(encoding="utf-8")
    block = HEADER_HERO_CSS.strip() + "\n"
    pattern = re.compile(
        r"/\* pk-header-hero \*/.*?/\* /pk-header-hero \*/\n?",
        re.DOTALL,
    )
    if pattern.search(raw):
        new = pattern.sub(block, raw, count=1)
    else:
        new = raw.rstrip() + "\n\n" + block
    if new == raw:
        return False
    css_path.write_text(new, encoding="utf-8")
    return True


def _page_url(path: Path) -> str:
    rel = path.relative_to(ROOT).as_posix()
    if rel == "index.html":
        return f"{SITE_BASE}/"
    if rel.endswith("/index.html"):
        return f"{SITE_BASE}/{rel[: -len('index.html')]}"
    return f"{SITE_BASE}/{rel}"


def _write_png_if_changed(path: Path, img) -> bool:
    """Save PNG only when bytes differ (idempotent for polish_site)."""
    import io

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    new_bytes = buf.getvalue()
    if path.exists() and path.read_bytes() == new_bytes:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(new_bytes)
    return True


def _content_bbox_rgb(img, threshold: int = 35) -> tuple[int, int, int, int]:
    """Bounding box of pixels that differ from corner background color."""
    rgb = img.convert("RGB")
    w, h = rgb.size
    try:
        import numpy as np  # type: ignore

        arr = np.asarray(rgb, dtype=np.int16)
        bg = arr[2, 2]
        diff = np.abs(arr - bg).sum(axis=2)
        ys, xs = np.where(diff > threshold)
        if xs.size == 0:
            return 0, 0, w - 1, h - 1
        return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())
    except Exception:
        pass
    pixels = rgb.load()
    bg = pixels[2, 2]
    min_x, min_y, max_x, max_y = w, h, 0, 0
    found = False
    for y in range(h):
        for x in range(w):
            r, g, b = pixels[x, y]
            if abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2]) > threshold:
                found = True
                if x < min_x:
                    min_x = x
                if y < min_y:
                    min_y = y
                if x > max_x:
                    max_x = x
                if y > max_y:
                    max_y = y
    if not found:
        return 0, 0, w - 1, h - 1
    return min_x, min_y, max_x, max_y


def _tight_square_crop(img, margin: float = LOGO_CROP_MARGIN):
    """Crop to a square around the emblem with ~margin fraction of breathing room."""
    from PIL import Image  # type: ignore

    rgb = img.convert("RGB")
    min_x, min_y, max_x, max_y = _content_bbox_rgb(rgb)
    cw = max_x - min_x + 1
    ch = max_y - min_y + 1
    side_content = max(cw, ch)
    # Expand so content + margin fills the square (margin each side).
    side = int(round(side_content / max(1e-6, (1.0 - 2.0 * margin))))
    cx = (min_x + max_x) / 2.0
    cy = (min_y + max_y) / 2.0
    half = side / 2.0
    left = int(round(cx - half))
    top = int(round(cy - half))
    right = left + side
    bottom = top + side
    w, h = rgb.size
    # Clamp within source; pad with background if needed.
    bg = rgb.getpixel((2, 2))
    pad_l = max(0, -left)
    pad_t = max(0, -top)
    pad_r = max(0, right - w)
    pad_b = max(0, bottom - h)
    crop = rgb.crop(
        (
            max(0, left),
            max(0, top),
            min(w, right),
            min(h, bottom),
        )
    )
    if pad_l or pad_t or pad_r or pad_b:
        canvas = Image.new("RGB", (side, side), bg)
        canvas.paste(crop, (pad_l, pad_t))
        return canvas
    if crop.size != (side, side):
        canvas = Image.new("RGB", (side, side), bg)
        canvas.paste(crop, (0, 0))
        return canvas
    return crop


def _build_og_image(logo_rgba):
    """1200×630 share card with the (tight) logo + brand title."""
    from PIL import Image, ImageDraw, ImageFont  # type: ignore

    W, H = 1200, 630
    img = Image.new("RGB", (W, H), "#0F2A4A")
    draw = ImageDraw.Draw(img)
    for i in range(H):
        t = i / H
        draw.line(
            [(0, i), (W, i)],
            fill=(int(15 + t * 8), int(42 + t * 20), int(74 + t * 30)),
        )
    draw.rectangle([0, 0, W, 8], fill="#2B7BC4")
    draw.rectangle([0, H - 8, W, H], fill="#4CC25A")
    logo_sz = 240
    logo = logo_rgba.convert("RGBA").resize(
        (logo_sz, logo_sz), Image.Resampling.LANCZOS
    )
    # Soft rounded plate behind logo so it sits on the gradient
    plate = Image.new("RGBA", (logo_sz + 16, logo_sz + 16), (0, 0, 0, 0))
    plate_draw = ImageDraw.Draw(plate)
    plate_draw.rounded_rectangle(
        [0, 0, logo_sz + 15, logo_sz + 15],
        radius=28,
        fill=(10, 18, 30, 220),
        outline=(76, 194, 90, 90),
        width=2,
    )
    img_rgba = img.convert("RGBA")
    lx, ly = 72, (H - logo_sz) // 2
    img_rgba.paste(plate, (lx - 8, ly - 8), plate)
    img_rgba.paste(logo, (lx, ly), logo)
    img = img_rgba.convert("RGB")
    draw = ImageDraw.Draw(img)
    try:
        font_lg = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 58
        )
        font_md = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 30
        )
    except Exception:
        font_lg = font_md = ImageFont.load_default()
    tx = lx + logo_sz + 48
    draw.text((tx, 210), "Πάμε Κουβά AI", font=font_lg, fill="#F5F9FC")
    draw.line([(tx, 288), (tx + 420, 288)], fill="#2B7BC4", width=3)
    draw.text(
        (tx, 308),
        "Στατιστικές προτάσεις ποδοσφαίρου",
        font=font_md,
        fill="#A8C4DE",
    )
    return img


def ensure_brand_logo_assets() -> list[str]:
    """Tight-crop logo-source.jpg → logo.png / favicon.png / og-image.png (idempotent)."""
    src = SITE_UI_SRC / LOGO_SOURCE
    if not src.exists():
        return []
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        print("warn: Pillow missing — skip brand logo regenerate", file=sys.stderr)
        return []

    changed: list[str] = []
    source = Image.open(src)
    cropped = _tight_square_crop(source, LOGO_CROP_MARGIN)
    logo = cropped.resize((LOGO_SIZE, LOGO_SIZE), Image.Resampling.LANCZOS).convert(
        "RGBA"
    )
    fav = cropped.resize(
        (FAVICON_SIZE, FAVICON_SIZE), Image.Resampling.LANCZOS
    ).convert("RGBA")
    og = _build_og_image(logo)

    for name, img in (
        ("logo.png", logo),
        ("favicon.png", fav),
        (OG_IMAGE, og),
    ):
        dest = SITE_UI_SRC / name
        if _write_png_if_changed(dest, img):
            changed.append(f"scripts/site_ui/{name}")
    return changed


def ensure_site_ui_assets() -> list[str]:
    """Copy site-ui CSS/JS/brand assets into assets/ (overwrite = idempotent)."""
    changed: list[str] = []
    dest_dir = ROOT / "assets"
    dest_dir.mkdir(parents=True, exist_ok=True)
    for name in (ASSET_CSS, ASSET_JS, *BRAND_ASSETS):
        src = SITE_UI_SRC / name
        if not src.exists():
            continue
        dest = dest_dir / name
        new_bytes = src.read_bytes()
        if dest.exists() and dest.read_bytes() == new_bytes:
            continue
        dest.write_bytes(new_bytes)
        changed.append(f"assets/{name}")
    # Keep root favicon in sync with assets (hosts often request /favicon.png)
    fav_src = dest_dir / "favicon.png"
    root_fav = ROOT / "favicon.png"
    if fav_src.exists():
        new_bytes = fav_src.read_bytes()
        if not root_fav.exists() or root_fav.read_bytes() != new_bytes:
            root_fav.write_bytes(new_bytes)
            changed.append("favicon.png")
    return changed


def _nav_section_for(path: Path) -> str | None:
    rel = path.relative_to(ROOT).as_posix()
    if rel == "index.html":
        return "home"
    if rel.startswith("record/"):
        return "record"
    if rel.startswith("archive/"):
        return "archive"
    if rel.startswith("about/"):
        return "about"
    if rel.startswith("posts/"):
        return "archive"
    return None


def polish_site_header(soup: BeautifulSoup, path: Path) -> None:
    """Slim sticky header: larger logo, brand title, nav + active state, theme toggle."""
    header = soup.select_one("header.site-header")
    if not header:
        return
    brand = header.select_one("a.brand")
    if brand:
        img = brand.find("img", class_="logo")
        if img:
            img["src"] = "/football-picks/assets/logo.png"
            img["width"] = str(HEADER_LOGO_PX)
            img["height"] = str(HEADER_LOGO_PX)
            img["alt"] = "Πάμε Κουβά AI"
            img["class"] = ["logo"]
        # Normalize brand text: logo + name with emerald «AI»
        for child in list(brand.children):
            if getattr(child, "name", None) == "img":
                continue
            child.extract()
        brand.append(" Πάμε Κουβά ")
        ai = soup.new_tag("span")
        ai["class"] = ["brand-ai"]
        ai.string = "AI"
        brand.append(ai)

    nav = header.select_one("nav.site-nav")
    if not nav:
        return
    section = _nav_section_for(path)
    # Preserve theme toggle; rebuild nav links for stable active state
    toggle = nav.find("button", id="themeToggle")
    for a in list(nav.find_all("a", recursive=False)):
        a.decompose()
    insert_at = 0
    for label, href, key in NAV_ITEMS:
        a = soup.new_tag("a", href=href)
        a.string = label
        if section == key:
            a["aria-current"] = "page"
            classes = a.get("class") or []
            if isinstance(classes, str):
                classes = [classes]
            if "is-active" not in classes:
                classes.append("is-active")
            a["class"] = classes
        nav.insert(insert_at, a)
        insert_at += 1
    if toggle and toggle.parent != nav:
        nav.append(toggle)


def _short_market_label(name: str) -> str:
    """Compact market chip for the hero pill (e.g. Διπλή ευκαιρία 1Χ → 1Χ)."""
    name = (name or "").strip()
    if not name:
        return name
    m = re.search(r"\(([12ΧX]|1Χ|Χ2|12)\)\s*$", name)
    if m:
        return m.group(1).replace("X", "Χ")
    m = re.search(
        r"(1Χ|Χ2|12|GG|NG|Over\s*[\d,]+|Under\s*[\d,]+)\s*$",
        name,
        re.IGNORECASE,
    )
    if m:
        return m.group(1)
    return name


def _top_positive_market(soup: BeautifulSoup) -> tuple[str, str] | None:
    """Best positive market (name, '+36,0%') from highlights tiles or list."""
    for li in soup.select(".home-highlights .rec-hi-list li"):
        name_el = li.select_one(".hi-name, b")
        roi_el = li.select_one(".hi-roi, .pos")
        if not name_el or not roi_el:
            continue
        name = name_el.get_text(strip=True)
        m = re.search(r"(\+\d+[.,]\d+\s*%)", roi_el.get_text())
        if name and m:
            return name, m.group(1)
    for span in soup.select("section.recap .pos"):
        text = span.get_text(strip=True)
        m = re.search(r"(\+\d+[.,]\d+\s*%)", text)
        if not m:
            continue
        tr = span.find_parent("tr")
        if not tr:
            continue
        td0 = tr.find("td")
        if not td0:
            continue
        name = td0.get_text(strip=True)
        if name:
            return name, m.group(1)
    return None


def polish_home_hero(soup: BeautifulSoup, path: Path) -> None:
    """Replace duplicated logo+title hero with a commercial editorial intro strip."""
    if path.name != "index.html" or path.parent != ROOT:
        return
    main = soup.find("main")
    if not main:
        return
    hero = main.select_one("section.hero")
    if not hero:
        hero = soup.new_tag("section")
        hero["class"] = ["hero", "hero-intro"]
        main.insert(0, hero)
    else:
        hero["class"] = ["hero", "hero-intro"]
        hero.clear()

    hero["aria-label"] = "Εισαγωγή"
    h1 = soup.new_tag("h1")
    h1["class"] = ["hero-lede"]
    h1["id"] = "hero-lede"
    h1.string = HERO_LEDE
    hero.append(h1)
    sub = soup.new_tag("p")
    sub["class"] = ["hero-sub"]
    sub.string = HERO_SUB
    hero.append(sub)

    ctas = soup.new_tag("div")
    ctas["class"] = ["hero-ctas"]
    top = _top_positive_market(soup)
    if top:
        name, roi = top
        short = _short_market_label(name)
        pill = soup.new_tag("a", href="#")
        if main.select_one(".home-highlights"):
            pill["href"] = "#home-highlights"
            hi = main.select_one(".home-highlights")
            if hi and not hi.get("id"):
                hi["id"] = "home-highlights"
        pill["class"] = ["hero-pill"]
        pill.string = f"Καλύτερη αγορά: {short} {roi} ROI"
        ctas.append(pill)
    rec = soup.new_tag("a", href="/football-picks/record/")
    rec["class"] = ["hero-pill", "hero-pill-accent"]
    rec.string = "Ρεκόρ →"
    ctas.append(rec)
    hero.append(ctas)


def ensure_asset_links(soup: BeautifulSoup) -> None:
    head = soup.find("head")
    if not head:
        return
    css_href = f"/football-picks/assets/{ASSET_CSS}"
    js_src = f"/football-picks/assets/{ASSET_JS}"
    if not head.find("link", href=css_href):
        link = soup.new_tag("link", href=css_href, rel="stylesheet")
        # After main style.css when present
        main_css = head.find("link", href="/football-picks/style.css")
        if main_css:
            main_css.insert_after(link)
        else:
            head.append(link)
    # Defer UI script once at end of body
    body = soup.find("body")
    if body and not body.find("script", src=js_src):
        script = soup.new_tag("script", src=js_src, defer=True)
        body.append(script)


def _fact_dd(card, label: str):
    for fact in card.select(".facts .fact"):
        dt = fact.find("dt")
        dd = fact.find("dd")
        if dt and dd and dt.get_text(strip=True) == label:
            return dd
    return None


def _parse_form_dots(form_text: str) -> list[str] | None:
    """Build up to 5 W/D/L dots from first '(W-D-L)' in form line."""
    if not form_text:
        return None
    m = re.search(r"\((\d+)\s*[-–]\s*(\d+)\s*[-–]\s*(\d+)\)", form_text)
    if not m:
        return None
    w, d, l = int(m.group(1)), int(m.group(2)), int(m.group(3))
    dots: list[str] = (["w"] * w) + (["d"] * d) + (["l"] * l)
    if not dots:
        return None
    if len(dots) > 5:
        dots = dots[:5]
    while len(dots) < 5:
        dots.append("na")
    return dots


def _card_cats(card, section) -> list[str]:
    cats: list[str] = []
    classes = (section.get("class") if section is not None else None) or []
    class_set = set(classes)
    data_sec = (card.get("data-section") or "").lower()
    if "sec-board_top" in class_set:
        cats.append("top")
    if (
        "sec-board_points" in class_set
        or "sec-points" in class_set
        or data_sec == "points"
    ):
        cats.append("points")
    if (
        "sec-board_goals" in class_set
        or "sec-goals" in class_set
        or data_sec == "goals"
    ):
        cats.append("goals")
    if section is not None and section.name == "details" and "legacy" in class_set:
        cats.append("fun2")
    # Badge-driven categories (Fun / Fun 2 / Value live inside market sections)
    for badge in card.select(".badge"):
        bcls = set(badge.get("class") or [])
        btxt = badge.get_text(strip=True)
        if "badge-cat-fun2" in bcls or btxt in {
            "Fun 2",
            "Ιστορικό μοτίβο",
            CAT_FULL["fun2"],
        }:
            cats.append("fun2")
        elif "badge-cat-fun" in bcls or btxt in {"Fun", "Στατιστική επιλογή", CAT_FULL["fun"]}:
            cats.append("fun")
        elif (
            "badge-cat-value" in bcls
            or "badge-lab-value" in bcls
            or btxt in {"Value", "Κορυφαία επιλογή", CAT_FULL["value"]}
        ):
            cats.append("top")
        elif "badge-lab-top" in bcls or "badge-lab-none_top" in bcls:
            cats.append("top")
    # Board top cards also belong to their market tab via data-section
    if "top" in cats and data_sec in {"points", "goals"} and data_sec not in cats:
        cats.append(data_sec)
    # Dedupe preserve order
    seen = set()
    out = []
    for c in cats:
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out or (["points"] if data_sec == "points" else ["goals"] if data_sec == "goals" else [])


def _strip_flag_prefix(text: str) -> str:
    """Remove a previously injected league-flag emoji from the start of a name."""
    text = (text or "").strip()
    for flag in _LEGACY_FLAG_EMOJIS:
        if text.startswith(flag):
            return text[len(flag) :].strip()
    # Also strip generic regional-indicator / tag-flag pairs left behind
    text = re.sub(
        r"^(?:[\U0001F1E0-\U0001F1FF]{2}|[\U0001F3F4][\U000E0060-\U000E007F]+\U000E007F|[\U0001F30D-\U0001F30F])\s*",
        "",
        text,
    )
    return text.strip()


def league_country_for(name: str) -> str | None:
    """Map a league label to a COUNTRY_FLAG_INNER key."""
    plain = _strip_flag_prefix(name)
    if not plain:
        return None
    if plain in LEAGUE_COUNTRY:
        return LEAGUE_COUNTRY[plain]
    for key in _LEAGUE_FLAG_KEYS:
        if plain == key:
            return LEAGUE_COUNTRY[key]
    # Fuzzy contains only for distinctive long names
    for key in _LEAGUE_FLAG_KEYS:
        if key in plain:
            return LEAGUE_COUNTRY[key]
    return None


def league_flag_for(name: str) -> str | None:
    """Return country key for a league name (compat alias)."""
    return league_country_for(name)


def _make_flag_svg(soup: BeautifulSoup, country: str):
    """Build a crisp inline SVG flag element for the given country key."""
    inner = COUNTRY_FLAG_INNER.get(country)
    if not inner:
        return None
    svg = soup.new_tag(
        "svg",
        attrs={
            "class": "lg-flag",
            "viewBox": "0 0 18 12",
            "width": "16",
            "height": "11",
            "aria-hidden": "true",
        },
    )
    frag = BeautifulSoup(f"<svg>{inner}</svg>", "html.parser")
    root = frag.svg
    if root is None:
        return None
    for child in list(root.children):
        svg.append(child)
    return svg


def _append_league_flag(parent, soup: BeautifulSoup, country: str | None) -> None:
    if not country:
        return
    flag_el = _make_flag_svg(soup, country)
    if flag_el is None:
        return
    parent.append(flag_el)
    parent.append(" ")


def _decorate_league_el(el, soup: BeautifulSoup) -> None:
    """Put a discreet inline SVG flag before a league name (idempotent)."""
    for old in list(el.select(".lg-flag")):
        old.decompose()
    plain = _strip_flag_prefix(el.get_text(" ", strip=True))
    if not plain:
        return
    country = league_country_for(plain)
    el.clear()
    _append_league_flag(el, soup, country)
    el.append(plain)


def _decorate_card_sub(sub, soup: BeautifulSoup) -> None:
    """Rebuild .card-sub with an SVG flag before the league token (keeps <time>)."""
    time_el = sub.find("time")
    raw = sub.get_text(" ", strip=True)
    parts = [p.strip() for p in re.split(r"\s*[·|]\s*", raw) if p.strip()]
    if len(parts) < 2:
        return
    league = _strip_flag_prefix(parts[-1])
    country = league_country_for(league)
    time_txt = time_el.get_text(strip=True) if time_el else parts[0]
    datetime = time_el.get("datetime") if time_el else None
    mid_parts = []
    for p in parts[1:-1]:
        mid_parts.append(_strip_flag_prefix(p))
    # If first part is the time, drop it from mid
    if mid_parts and mid_parts[0] == time_txt:
        mid_parts = mid_parts[1:]
    elif parts[0] == time_txt:
        pass
    sub.clear()
    if time_txt:
        tclone = soup.new_tag("time")
        if datetime:
            tclone["datetime"] = datetime
        tclone.string = time_txt
        sub.append(tclone)
    chunks: list[str] = []
    if mid_parts:
        chunks.extend(mid_parts)
    # Join mid with ·
    if chunks:
        sub.append(" · " + " · ".join(chunks))
    if league:
        sub.append(" · ")
        _append_league_flag(sub, soup, country)
        sub.append(league)


def inject_league_flags(soup: BeautifulSoup) -> None:
    """Add discreet SVG country flags before league names in the glance table + cards."""
    for el in soup.select(".ts-lg, .mc-league, span.badge-meta"):
        _decorate_league_el(el, soup)
    for sub in soup.select(".card-sub"):
        _decorate_card_sub(sub, soup)


def omit_uncovered_sharp(soup: BeautifulSoup) -> None:
    """Hide sharp badge + verdict when the sharp market does not cover the pick."""
    uncovered_re = re.compile(r"δεν\s+καλύπτεται", re.I)
    for badge in list(soup.select('.badge[title="sharp"], .badge[title="Sharp"]')):
        text = badge.get_text(" ", strip=True)
        if uncovered_re.search(text):
            badge.decompose()
    for verdict in list(soup.select(".verdict")):
        text = verdict.get_text(" ", strip=True)
        if re.search(r"sharp\s*αγορά", text, re.I) and uncovered_re.search(text):
            verdict.decompose()
        elif uncovered_re.search(text) and re.search(r"\bsharp\b", text, re.I):
            verdict.decompose()


def _slug_from_href(href: str | None) -> str | None:
    if not href:
        return None
    m = re.search(r"/match/([^/#]+)/?", href)
    return m.group(1) if m else None


def _load_day_picks_by_slug(date: str) -> dict[str, dict]:
    """Read-only lookup of published picks for stable data-id / pattern stats."""
    path = ROOT / "content" / "posts" / f"{date}.json"
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    out: dict[str, dict] = {}
    for pick in data.get("picks") or []:
        slug = pick.get("slug")
        if slug:
            out[str(slug)] = pick
    return out


def _card_category_kind(card) -> str:
    """fun | fun2 | value | top | board — from badges / section."""
    for badge in card.select(".badge"):
        classes = set(badge.get("class") or [])
        text = badge.get_text(strip=True)
        if "badge-cat-fun2" in classes or text in {
            "Fun 2",
            "Ιστορικό μοτίβο",
            CAT_FULL["fun2"],
        }:
            return "fun2"
        if "badge-cat-fun" in classes or text in {"Fun", "Στατιστική επιλογή", CAT_FULL["fun"]}:
            return "fun"
        if (
            "badge-cat-value" in classes
            or "badge-lab-value" in classes
            or text in {"Value", "Κορυφαία επιλογή", CAT_FULL["value"]}
        ):
            return "value"
        if "badge-lab-top" in classes or "badge-lab-none_top" in classes:
            return "top"
        if "Κορυφαία" in text:
            return "top"
    sec = card.find_parent(["section", "details"])
    if sec is not None and sec.name == "details" and "legacy" in (sec.get("class") or []):
        return "fun2"
    if sec is not None and "sec-board_top" in (sec.get("class") or []):
        return "top"
    return "board"


def _short_sel_label(sel: str) -> str:
    sel = greek_decimals((sel or "").strip())
    low = sel.lower()
    if "γκολ-γκολ" in low or re.search(r"\bgg\b", sel, re.I) or "και οι δύο σκοράρουν" in low:
        return "Γκολ-γκολ"
    if re.search(r"\bng\b", sel, re.I) or "δεν σκοράρουν" in low:
        return "NG"
    m = re.search(r"(Under|Over)\s*([\d.,]+)", sel, re.I)
    if m:
        return f"{m.group(1).title()} {greek_decimals(m.group(2))}"
    m = re.search(r"Νίκη γηπεδούχου\s*\(1\)", sel, re.I)
    if m:
        return "Άσσος (1)"
    m = re.search(r"Νίκη φιλοξενούμενου\s*\(2\)", sel, re.I)
    if m:
        return "Διπλό (2)"
    m = re.search(r"Ισοπαλία\s*\([ΧX]\)", sel, re.I)
    if m:
        return "Ισοπαλία (Χ)"
    short = _short_market_label(sel)
    return greek_decimals(short)


def _form_chip_from_card(card) -> str:
    for badge in card.select(".badge"):
        text = badge.get_text(strip=True)
        if text.startswith("φόρμα:"):
            status = text.split(":", 1)[-1].strip()
            return f"φόρμα τελ. 5: {status}"
    form_dd = _fact_dd(card, "Φόρμα (τελ. 5)")
    if form_dd:
        t = form_dd.get_text(" ", strip=True).lower()
        if "συμφωνεί" in t:
            return "φόρμα τελ. 5: συμφωνεί"
        if "διαφωνεί" in t or "αντίθετ" in t:
            return "φόρμα τελ. 5: διαφωνεί"
        if "ουδέτερ" in t:
            return "φόρμα τελ. 5: ουδέτερη"
    return ""


def _soft_value_badge(kind: str) -> tuple[str, str]:
    """Return (css_modifier_without_ts-val, label) for the Αξία column."""
    if kind in {"value", "top"}:
        return "ts-val-value", CAT_SHORT["value"]
    if kind == "fun2":
        return "ts-val-soft", CAT_SHORT["fun2"]
    if kind == "fun":
        return "ts-val-soft", CAT_SHORT["fun"]
    return "ts-val-soft", "—"


def _polish_existing_ts_row(tr, soup: BeautifulSoup) -> None:
    """Rename labels / soften Όχι value / greek odds on an existing glance row."""
    kind = (tr.get("data-kind") or "").lower()
    if "ts-pattern" in (tr.get("class") or []) or kind in {"pattern", "fun2", "legacy"}:
        cat_kind = "fun2"
    elif kind in {"value"}:
        cat_kind = "value"
    elif kind in {"top", "board"} and tr.select_one(".ts-sec-top"):
        cat_kind = "top"
    else:
        sec = tr.select_one(".ts-sec")
        st = sec.get_text(strip=True) if sec else ""
        if st in {"Μοτίβο", "Ιστορικό μοτίβο", "Fun 2"}:
            cat_kind = "fun2"
        elif st in {"Value", "Ευκαιρία", "Κορυφαία επιλογή", "Κορυφαία"}:
            cat_kind = "value" if st == "Value" else "top"
        elif st in {"Fun", "Στατιστική επιλογή", "Στατιστική"}:
            cat_kind = "fun"
        else:
            cat_kind = "board"

    sec = tr.select_one(".ts-sec")
    if sec is not None:
        if cat_kind == "fun2":
            sec.string = "Μοτίβο"
            classes = [c for c in (sec.get("class") or []) if c != "ts-sec-top"]
            if "ts-sec-pat" not in classes:
                classes.append("ts-sec-pat")
            sec["class"] = classes
            tr["data-kind"] = "pattern"
            classes_tr = tr.get("class") or []
            if "ts-pattern" not in classes_tr:
                classes_tr = list(classes_tr) + ["ts-pattern"]
                tr["class"] = classes_tr
        elif cat_kind in {"value", "top"}:
            sec.string = CAT_FULL["value"]
            classes = [c for c in (sec.get("class") or []) if c != "ts-sec-pat"]
            if "ts-sec-top" not in classes:
                classes.append("ts-sec-top")
            sec["class"] = classes
        elif cat_kind == "fun":
            sec.string = CAT_FULL["fun"]
            classes = [
                c
                for c in (sec.get("class") or [])
                if c not in {"ts-sec-pat", "ts-sec-top"}
            ]
            if "ts-sec-fun" not in classes:
                classes.append("ts-sec-fun")
            sec["class"] = classes
            tr["data-kind"] = "fun"

    # Soften Αξία column
    lab = tr.select_one("td.c-lab")
    if lab is not None:
        mod, label = _soft_value_badge(cat_kind if cat_kind != "board" else "board")
        # Keep ★ star notes if present
        star = lab.select_one(".ts-star")
        star_html = star if star else None
        lab.clear()
        wrap = soup.new_tag("span")
        wrap["class"] = ["ts-lab-wrap"]
        val = soup.new_tag("span")
        val["class"] = ["ts-val", mod]
        val.string = label
        wrap.append(val)
        if star_html is not None:
            # Soften star copy
            st = star_html.get_text(" ", strip=True)
            st = st.replace("Καλύτερη της ημέρας", "Κορυφαία της ημέρας")
            star_html.clear()
            star_html.append(st)
            wrap.append(star_html)
        lab.append(wrap)

    # Greek comma on @odds
    for num in tr.select(".ts-num"):
        t = num.get_text(strip=True)
        nt = greek_decimals(t)
        if nt != t:
            num.string = nt


def _build_ts_row_from_card(
    soup: BeautifulSoup,
    card,
    pick_meta: dict | None,
) -> object:
    """Build a #tsBody <tr> for a pick card that is missing from the glance table."""
    kind = _card_category_kind(card)
    href_a = card.select_one("header.card-head h3 a, h3 a")
    href = href_a.get("href") if href_a else ""
    match_name = href_a.get_text(" ", strip=True) if href_a else ""
    slug = _slug_from_href(href) or (pick_meta or {}).get("slug") or ""
    pick_id = (pick_meta or {}).get("id") or ""
    if not pick_id and card.get("id"):
        pick_id = re.sub(r"^pick-", "", card["id"])
    if not pick_id:
        pick_id = slug.replace("/", "-")[:12] or "pick"

    sub = card.select_one(".card-sub")
    time_el = sub.find("time") if sub else None
    ko = card.get("data-ko") or (time_el.get("datetime") if time_el else "") or ""
    hm = ""
    if time_el:
        hm = time_el.get_text(strip=True)
    elif ko and "T" in ko:
        hm = ko.split("T", 1)[1][:5]
    elif pick_meta and pick_meta.get("ko"):
        hm = str(pick_meta["ko"])

    league = ""
    if sub:
        parts = [p.strip() for p in re.split(r"\s*[·|]\s*", sub.get_text(" ", strip=True)) if p.strip()]
        if parts:
            league = _strip_flag_prefix(parts[-1])
    if not league and pick_meta:
        league = str(pick_meta.get("league_name") or "")

    sel_dd = _fact_dd(card, "Επιλογή")
    odds_dd = _fact_dd(card, "Απόδοση")
    sel_txt = sel_dd.get_text(" ", strip=True) if sel_dd else (pick_meta or {}).get("sel") or ""
    odds_raw = odds_dd.get_text(" ", strip=True) if odds_dd else ""
    if not odds_raw and pick_meta and pick_meta.get("price") is not None:
        odds_raw = str(pick_meta["price"])
    odds_raw = odds_raw.lstrip("@")
    odds_disp = f"@{greek_decimals(odds_raw)}" if odds_raw else ""

    prob = None
    if card.get("data-prob"):
        try:
            prob = float(card["data-prob"])
        except ValueError:
            prob = None
    if prob is None and pick_meta and pick_meta.get("p_model") is not None:
        try:
            prob = float(pick_meta["p_model"])
        except (TypeError, ValueError):
            prob = None
    form_chip = _form_chip_from_card(card)

    tr = soup.new_tag("tr")
    if kind == "fun2":
        tr["class"] = ["ts-pattern"]
        tr["data-kind"] = "pattern"
    elif kind == "fun":
        tr["class"] = ["ts-fun"]
        tr["data-kind"] = "fun"
    elif kind in {"value", "top"}:
        tr["class"] = ["ts-top"]
        tr["data-kind"] = "board"
    else:
        tr["data-kind"] = "board"

    tr["data-id"] = str(pick_id)
    if ko:
        tr["data-ko"] = ko
    if hm:
        tr["data-hm"] = hm
    # Pattern rows use historical hit_rate for sorting; model rows use p_model
    pattern = (pick_meta or {}).get("pattern") if kind == "fun2" else None
    if isinstance(pattern, dict) and pattern.get("hit_rate") is not None:
        tr["data-prob"] = f"{float(pattern['hit_rate']):.4g}"
    elif prob is not None:
        tr["data-prob"] = f"{prob:.4g}"
    tr["data-res"] = ""
    tr["data-ft"] = ""

    # Ώρα
    td_ko = soup.new_tag("td")
    td_ko["class"] = ["c-ko"]
    ko_span = soup.new_tag("span")
    ko_span["class"] = ["ts-ko"]
    small = soup.new_tag("small")
    small.string = "σέντρα"
    ko_span.append(small)
    ko_span.append(hm or "—")
    td_ko.append(ko_span)
    tr.append(td_ko)

    # Αγώνας
    td_m = soup.new_tag("td")
    td_m["class"] = ["c-match"]
    a = soup.new_tag("a")
    a["href"] = href or f"/football-picks/match/{slug}/"
    a.string = match_name or slug
    td_m.append(a)
    lg = soup.new_tag("span")
    lg["class"] = ["ts-lg"]
    lg.string = league
    _decorate_league_el(lg, soup)
    td_m.append(lg)
    tr.append(td_m)

    # Επιλογή
    td_sel = soup.new_tag("td")
    td_sel["class"] = ["c-sel"]
    sec = soup.new_tag("span")
    if kind == "fun2":
        sec["class"] = ["ts-sec", "ts-sec-pat"]
        sec.string = "Μοτίβο"
        if isinstance(pattern, dict) and pattern.get("text"):
            sec["title"] = str(pattern["text"])
    elif kind == "fun":
        sec["class"] = ["ts-sec", "ts-sec-fun"]
        sec.string = CAT_FULL["fun"]
    elif kind in {"value", "top"}:
        sec["class"] = ["ts-sec", "ts-sec-top"]
        sec.string = CAT_FULL["value"]
    else:
        sec["class"] = ["ts-sec"]
        section = card.find_parent("section")
        label = "Πρόταση"
        if section is not None:
            h2 = section.find("h2")
            if h2:
                label = h2.get_text(strip=True) or label
        sec.string = label
    td_sel.append(sec)
    selt = soup.new_tag("span")
    selt["class"] = ["ts-selt"]
    selt.string = _short_sel_label(sel_txt)
    td_sel.append(selt)
    if form_chip:
        form_el = soup.new_tag("span")
        form_el["class"] = ["ts-form"]
        form_el.string = form_chip
        td_sel.append(form_el)
    tr.append(td_sel)

    # Απόδοση · Πιθ.
    td_nums = soup.new_tag("td")
    td_nums["class"] = ["c-nums"]
    if odds_disp:
        num = soup.new_tag("span")
        num["class"] = ["ts-num"]
        num.string = odds_disp
        td_nums.append(num)
    if kind == "fun2" and isinstance(pattern, dict):
        hits = pattern.get("hits")
        sample = pattern.get("sample")
        rate = pattern.get("hit_rate")
        pct = int(round(float(rate) * 100)) if rate is not None else None
        if hits is not None and sample is not None and pct is not None:
            td_nums.append(soup.new_tag("br"))
            pat = soup.new_tag("span")
            pat["class"] = ["ts-pat"]
            pat["title"] = (
                "Ιστορικό ποσοστό επιτυχίας του μοτίβου, όχι πιθανότητα μοντέλου"
            )
            pat.append("ιστορικό ")
            b = soup.new_tag("b")
            b.string = f"{hits}/{sample} · {pct}%"
            pat.append(b)
            td_nums.append(pat)
            bar = soup.new_tag("span")
            bar["class"] = ["ts-bar", "ts-bar-pat"]
            fill = soup.new_tag("i")
            fill["style"] = f"width:{pct}%"
            bar.append(fill)
            td_nums.append(bar)
    elif prob is not None:
        pct = max(0.0, min(1.0, float(prob))) * 100.0
        pct_label = f"{pct:.0f}".replace(".", ",") + "%"
        if odds_disp:
            td_nums.append(" · ")
        num2 = soup.new_tag("span")
        num2["class"] = ["ts-num"]
        num2.string = pct_label
        td_nums.append(num2)
        bar = soup.new_tag("span")
        bar["class"] = ["ts-bar"]
        fill = soup.new_tag("i")
        fill["style"] = f"width:{pct:.0f}%"
        bar.append(fill)
        td_nums.append(bar)
    tr.append(td_nums)

    td_live = soup.new_tag("td")
    td_live["class"] = ["c-live"]
    td_live["aria-live"] = "polite"
    tr.append(td_live)

    td_lab = soup.new_tag("td")
    td_lab["class"] = ["c-lab"]
    wrap = soup.new_tag("span")
    wrap["class"] = ["ts-lab-wrap"]
    mod, label = _soft_value_badge(kind)
    val = soup.new_tag("span")
    val["class"] = ["ts-val", mod]
    val.string = label
    wrap.append(val)
    td_lab.append(wrap)
    tr.append(td_lab)
    return tr


def sync_today_summary(soup: BeautifulSoup, path: Path) -> None:
    """Ensure #todaySum lists every pick card from #picksBoard (idempotent)."""
    today = soup.find(id="todaySum")
    board = soup.find(id="picksBoard")
    tbody = soup.find(id="tsBody")
    if today is None or board is None or tbody is None:
        return

    date = today.get("data-date") or ""
    meta_by_slug = _load_day_picks_by_slug(date) if date else {}

    # Index existing rows
    existing_rows = [
        tr
        for tr in tbody.find_all("tr", recursive=False)
        if "ts-grp" not in (tr.get("class") or [])
    ]
    covered: set[str] = set()
    for tr in existing_rows:
        for key in (
            tr.get("data-id"),
            _slug_from_href(
                (tr.select_one("td.c-match a") or {}).get("href")
                if tr.select_one("td.c-match a")
                else None
            ),
        ):
            if key:
                covered.add(str(key))
        a = tr.select_one("td.c-match a")
        if a and a.get("href"):
            covered.add(a["href"])
            covered.add(a["href"].rstrip("/"))
        _polish_existing_ts_row(tr, soup)

    real_cards = [
        c
        for c in board.select("article.card")
        if "empty" not in (c.get("class") or [])
        and not c.find_parent(class_="about-pillars")
    ]

    missing_rows = []
    for card in real_cards:
        href_a = card.select_one("header.card-head h3 a, h3 a")
        href = (href_a.get("href") if href_a else "") or ""
        slug = _slug_from_href(href) or ""
        meta = meta_by_slug.get(slug) if slug else None
        pick_id = (meta or {}).get("id") or ""
        keys = {k for k in (href, href.rstrip("/"), slug, pick_id) if k}
        if keys & covered:
            continue
        row = _build_ts_row_from_card(soup, card, meta)
        missing_rows.append(row)
        covered |= keys
        if row.get("data-id"):
            covered.add(row["data-id"])

    if missing_rows:
        # Model / Fun picks before pattern rows (matches historical board ordering)
        first_pat = None
        for tr in tbody.find_all("tr", recursive=False):
            if "ts-pattern" in (tr.get("class") or []) or tr.get("data-kind") == "pattern":
                first_pat = tr
                break
        for row in missing_rows:
            if first_pat is not None:
                first_pat.insert_before(row)
            else:
                tbody.append(row)

    # Refresh league flags on all glance leagues
    for lg in tbody.select(".ts-lg"):
        _decorate_league_el(lg, soup)

    # Subtitle: total pick count
    n = len(
        [
            tr
            for tr in tbody.find_all("tr", recursive=False)
            if "ts-grp" not in (tr.get("class") or []) and tr.get("data-id")
        ]
    )
    sub = today.select_one(".ts-head .ts-sub")
    if sub is not None and n > 0:
        raw = sub.get_text(" ", strip=True)
        # Keep leading date, rewrite middle count phrase
        count_phrase = "1 πρόταση" if n == 1 else f"{n} προτάσεις"
        if "·" in raw:
            date_part = raw.split("·", 1)[0].strip()
            sub.clear()
            sub.append(
                f"{date_part} · {count_phrase} · ώρες Ελλάδας · πάτα μια γραμμή για το κείμενο"
            )
        else:
            sub.clear()
            sub.append(
                f"{count_phrase} · ώρες Ελλάδας · πάτα μια γραμμή για το κείμενο"
            )

    # Footnote under the table: drop Fun 2 jargon
    for p in today.select("p.ts-sub"):
        t = p.get_text(" ", strip=True)
        if "Μοτίβο" in t or "Fun" in t:
            p.clear()
            p.append(
                "✅/❌ μόνο στο τελικό σφύριγμα· στα ματς σε εξέλιξη το «στον δρόμο / πίσω» "
                "δείχνει αν περνάει με το τωρινό σκορ. «Μοτίβο» = ιστορικό στατιστικό μοτίβο: "
                "δείχνουμε πόσες φορές βγήκε ιστορικά (επιτυχίες/δείγμα), όχι πιθανότητα μοντέλου. "
                "Παίζουμε υπεύθυνα, χωρίς εγγυήσεις. 18+."
            )

    mark_featured_glance_rows(soup)


def mark_featured_glance_rows(soup: BeautifulSoup) -> None:
    """Mirror ★ Πρόταση της ημέρας onto matching «Σήμερα με μια ματιά» rows."""
    for pill in soup.select(".ts-feat-pill"):
        pill.decompose()
    for tr in soup.select("#tsBody tr.ts-featured, table.ts-table tr.ts-featured"):
        classes = [c for c in (tr.get("class") or []) if c != "ts-featured"]
        tr["class"] = classes

    tbody = soup.find(id="tsBody")
    if tbody is None:
        return

    featured_cards = [
        c
        for c in soup.select("article.card.pick-featured")
        if "empty" not in (c.get("class") or [])
    ]
    if not featured_cards:
        return

    keys: set[str] = set()
    for card in featured_cards:
        href_a = card.select_one("header.card-head h3 a, h3 a")
        href = (href_a.get("href") if href_a else "") or ""
        if href:
            keys.add(href)
            keys.add(href.rstrip("/"))
        slug = _slug_from_href(href)
        if slug:
            keys.add(slug)
        cid = card.get("id") or ""
        if cid:
            keys.add(cid)
            keys.add(re.sub(r"^pick-", "", cid))

    if not keys:
        return

    for tr in tbody.find_all("tr", recursive=False):
        if "ts-grp" in (tr.get("class") or []):
            continue
        row_keys: set[str] = set()
        if tr.get("data-id"):
            row_keys.add(str(tr["data-id"]))
        a = tr.select_one("td.c-match a")
        if a and a.get("href"):
            row_keys.add(a["href"])
            row_keys.add(a["href"].rstrip("/"))
            slug = _slug_from_href(a["href"])
            if slug:
                row_keys.add(slug)
        if not (row_keys & keys):
            continue

        classes = list(tr.get("class") or [])
        if "ts-featured" not in classes:
            classes.append("ts-featured")
        tr["class"] = classes

        pill = soup.new_tag("span")
        pill["class"] = ["ts-feat-pill"]
        pill["title"] = "Πρόταση της ημέρας"
        pill.string = "★ Πρόταση ημέρας"

        match_td = tr.select_one("td.c-match")
        sel_td = tr.select_one("td.c-sel")
        if match_td is not None:
            # Keep pill after match block so mobile grid still shows it under the name
            match_td.append(" ")
            match_td.append(pill)
        elif sel_td is not None:
            sel_td.append(" ")
            sel_td.append(pill)


def enhance_match_cards(soup: BeautifulSoup) -> None:
    """Match-center chrome: league/time pill, odds badge, prob bar, form dots."""
    boards = soup.select("#picksBoard, main")
    cards = soup.select("article.card")
    for card in cards:
        if "empty" in (card.get("class") or []):
            continue
        # Methodology pillars are not match picks
        if card.find_parent(class_="about-pillars"):
            continue
        # Strip previous polish chrome for idempotency
        for old_body in list(card.find_all("div", class_="mc-body", recursive=False)):
            old_body.unwrap()
        for old in card.select(".mc-top, .mc-pickrow, .mc-stats"):
            old.decompose()
        classes = [c for c in (card.get("class") or []) if c != "mc-card"]
        classes.append("mc-card")
        card["class"] = classes

        section = card.find_parent(["section", "details"])
        cats = _card_cats(card, section)
        if cats:
            card["data-cat"] = " ".join(cats)

        # League + kickoff from card-sub
        sub = card.select_one(".card-sub")
        time_el = sub.find("time") if sub else None
        league = ""
        if sub:
            raw_sub = sub.get_text(" ", strip=True)
            # "21:30 · Δευτέρα 21/12 · Segunda División"
            parts = [p.strip() for p in re.split(r"\s*[·|]\s*", raw_sub) if p.strip()]
            if parts:
                league = _strip_flag_prefix(parts[-1])
                if time_el and parts[0] == time_el.get_text(strip=True) and len(parts) > 1:
                    # last non-date-ish token
                    for p in reversed(parts):
                        plain = _strip_flag_prefix(p)
                        if plain != time_el.get_text(strip=True) and not re.match(
                            r"^(Δευτέρα|Τρίτη|Τετάρτη|Πέμπτη|Παρασκευή|Σάββατο|Κυριακή)",
                            plain,
                        ):
                            league = plain
                            break

        sel_dd = _fact_dd(card, "Επιλογή")
        odds_dd = _fact_dd(card, "Απόδοση")
        fair_dd = _fact_dd(card, "Δίκαιη")
        form_dd = _fact_dd(card, "Φόρμα (τελ. 5)")

        sel_txt = sel_dd.get_text(" ", strip=True) if sel_dd else ""
        odds_txt = odds_dd.get_text(" ", strip=True) if odds_dd else ""
        if odds_txt and not odds_txt.startswith("@"):
            odds_disp = f"@{greek_decimals(odds_txt)}"
        else:
            odds_disp = greek_decimals(odds_txt) if odds_txt else ""

        # Probability from data-prob or fair "(45%)"
        prob = None
        if card.get("data-prob"):
            try:
                prob = float(card["data-prob"])
            except ValueError:
                prob = None
        if prob is None and fair_dd:
            m = re.search(r"\((\d+(?:[.,]\d+)?)\s*%\)", fair_dd.get_text())
            if m:
                prob = float(m.group(1).replace(",", ".")) / 100.0

        form_text = form_dd.get_text(" ", strip=True) if form_dd else ""
        dots = _parse_form_dots(form_text)

        # Build mc-top rail
        top = soup.new_tag("div")
        top["class"] = ["mc-top"]
        pill = soup.new_tag("span")
        pill["class"] = ["mc-pill"]
        if league:
            lg = soup.new_tag("span")
            lg["class"] = ["mc-league"]
            lg.string = league
            pill.append(lg)
        if time_el is not None:
            tclone = soup.new_tag("time")
            if time_el.get("datetime"):
                tclone["datetime"] = time_el["datetime"]
            tclone.string = time_el.get_text(strip=True)
            if league:
                pill.append(" ")
            pill.append(tclone)
        if league or time_el is not None:
            top.append(pill)
        if odds_disp:
            ob = soup.new_tag("span")
            ob["class"] = ["mc-odds-pill"]
            ob.string = odds_disp
            top.append(ob)

        head = card.select_one("header.card-head")
        if head:
            head.insert_before(top)
        else:
            card.insert(0, top)

        # Selection row under title
        if sel_txt:
            pickrow = soup.new_tag("div")
            pickrow["class"] = ["mc-pickrow"]
            sel = soup.new_tag("span")
            sel["class"] = ["mc-sel"]
            sel.string = greek_decimals(sel_txt)
            pickrow.append(sel)
            insert_after = head if head else top
            # Prefer after badges if present
            badges = card.select_one(".badges")
            if badges:
                badges.insert_after(pickrow)
            else:
                insert_after.insert_after(pickrow)

        # Stats: probability + form
        if prob is not None or dots is not None:
            stats = soup.new_tag("div")
            stats["class"] = ["mc-stats"]
            if prob is not None:
                pct = max(0.0, min(1.0, prob)) * 100.0
                pct_label = f"{pct:.0f}".replace(".", ",") + "%"
                block = soup.new_tag("div")
                block["class"] = ["mc-prob"]
                lab = soup.new_tag("div")
                lab["class"] = ["mc-prob-label"]
                lab.append("Πιθανότητα")
                val = soup.new_tag("span")
                val["class"] = ["mc-prob-val"]
                val.string = pct_label
                lab.append(val)
                block.append(lab)
                bar = soup.new_tag("div")
                bar["class"] = ["mc-bar"]
                bar["aria-hidden"] = "true"
                fill = soup.new_tag("i")
                fill["style"] = f"width:{pct:.1f}%"
                bar.append(fill)
                block.append(bar)
                stats.append(block)
            if dots is not None:
                form_box = soup.new_tag("div")
                form_box["class"] = ["mc-form"]
                form_box["title"] = form_text[:180] if form_text else "Φόρμα τελευταίων 5"
                fl = soup.new_tag("span")
                fl["class"] = ["mc-form-label"]
                fl.string = "Φόρμα 5"
                form_box.append(fl)
                dots_el = soup.new_tag("span")
                dots_el["class"] = ["mc-dots"]
                dots_el["aria-label"] = "Φόρμα τελευταίων 5 αγώνων"
                for kind in dots:
                    dot = soup.new_tag("i")
                    dot["class"] = [kind]
                    dots_el.append(dot)
                form_box.append(dots_el)
                stats.append(form_box)
            elif form_text and "μη διαθέσιμ" not in form_text.lower() and "δεν υπάρχουν" not in form_text.lower():
                # status-only indicator (agrees / disagrees) without W-D-L
                form_box = soup.new_tag("div")
                form_box["class"] = ["mc-form"]
                form_box["title"] = form_text[:180]
                fl = soup.new_tag("span")
                fl["class"] = ["mc-form-label"]
                fl.string = "Φόρμα 5"
                form_box.append(fl)
                dots_el = soup.new_tag("span")
                dots_el["class"] = ["mc-dots"]
                for _ in range(5):
                    dot = soup.new_tag("i")
                    dot["class"] = ["na"]
                    dots_el.append(dot)
                form_box.append(dots_el)
                stats.append(form_box)

            # Insert before facts or after pickrow
            facts = card.select_one("dl.facts")
            pickrow = card.select_one(".mc-pickrow")
            if facts:
                facts.insert_before(stats)
            elif pickrow:
                pickrow.insert_after(stats)
            elif head:
                head.insert_after(stats)

        # Wrap everything after .mc-top in .mc-body for padding (idempotent)
        for old_body in list(card.find_all("div", class_="mc-body", recursive=False)):
            old_body.unwrap()
        top_el = None
        for ch in card.find_all("div", recursive=False):
            if "mc-top" in (ch.get("class") or []):
                top_el = ch
                break
        body = soup.new_tag("div")
        body["class"] = ["mc-body"]
        for child in list(card.contents):
            if child is top_el:
                continue
            if isinstance(child, NavigableString) and not str(child).strip():
                continue
            body.append(child.extract())
        if body.contents:
            if top_el:
                top_el.insert_after(body)
            else:
                card.append(body)


def ensure_pick_tabs(soup: BeautifulSoup) -> None:
    """Pill tabs for pick categories; hidden when the day has no picks."""
    board = soup.find(id="picksBoard")
    if not board:
        return
    # Fun 2 lives as a sibling after #picksBoard in generated HTML — fold into board
    # so category tabs can show/hide it with the same data-tab rules.
    for sib in list(board.find_next_siblings()):
        if getattr(sib, "name", None) == "details" and "legacy" in (sib.get("class") or []):
            board.append(sib.extract())
        elif getattr(sib, "name", None) in {"section", "div", "details"}:
            break
        elif getattr(sib, "name", None) is not None:
            break

    # Remove previous tabs (idempotent rebuild)
    for old in soup.select(".pick-tabs"):
        old.decompose()

    counts = {
        "all": 0,
        "top": 0,
        "points": 0,
        "goals": 0,
        "fun": 0,
        "fun2": 0,
    }
    real_cards = [
        c
        for c in board.select("article.card")
        if "empty" not in (c.get("class") or [])
    ]
    counts["all"] = len(real_cards)
    if counts["all"] == 0:
        return  # empty day — no tabs

    # Market / category counts from data-cat (μοτίβα inside Γκολ/Σημεία still count there)
    def _cats(card) -> list[str]:
        return (card.get("data-cat") or "").split()

    counts["top"] = sum(1 for c in real_cards if "top" in _cats(c))
    counts["points"] = sum(1 for c in real_cards if "points" in _cats(c))
    counts["goals"] = sum(1 for c in real_cards if "goals" in _cats(c))
    counts["fun"] = sum(1 for c in real_cards if "fun" in _cats(c))
    counts["fun2"] = sum(1 for c in real_cards if "fun2" in _cats(c))

    labels = [
        ("all", "Όλα"),
        ("top", "Κορυφαίες"),
        ("points", "Σημεία"),
        ("goals", "Γκολ"),
        ("fun", "Στατιστική"),
        ("fun2", "Μοτίβα"),
    ]
    visible = [(k, lab) for k, lab in labels if k == "all" or counts.get(k, 0) > 0]
    # Only "Όλα" → no need for tabs
    if len(visible) <= 1:
        return

    nav = soup.new_tag("div")
    nav["class"] = ["pick-tabs"]
    nav["role"] = "tablist"
    nav["aria-label"] = "Φίλτρο κατηγοριών"
    for key, lab in visible:
        btn = soup.new_tag("button")
        btn["type"] = "button"
        btn["class"] = ["pick-tab"]
        btn["role"] = "tab"
        btn["data-tab"] = key
        btn["aria-selected"] = "true" if key == "all" else "false"
        btn.append(lab)
        n = soup.new_tag("span")
        n["class"] = ["n"]
        n.string = str(counts.get(key, 0) if key != "all" else counts["all"])
        btn.append(n)
        nav.append(btn)

    # Place before board (after sort-bar when present)
    sort_bar = soup.select_one(".sort-bar")
    if sort_bar:
        sort_bar.insert_after(nav)
    else:
        board.insert_before(nav)
    board["data-tab"] = "all"


def enhance_record_analytics(soup: BeautifulSoup) -> None:
    """KPI tiles, recent-result filters, chart tip shell on Ρεκόρ page."""
    main = soup.find("main")
    if not main:
        return
    h1 = main.find("h1")
    if not h1 or h1.get_text(strip=True) != "Ρεκόρ":
        return

    # —— KPI strip from existing rec-cards + category table ——
    for old in main.select(".rec-kpi"):
        old.decompose()

    hit = units = roi = None
    cards = main.select_one(".rec-cards")
    if cards:
        for box in cards.find_all("div", recursive=False):
            label = (box.find("span").get_text(strip=True) if box.find("span") else "")
            b = box.find("b")
            if not b:
                continue
            val = b.get_text(strip=True)
            cls = b.get("class") or []
            if "επιτυχίας" in label.lower():
                hit = (val, cls)
            elif "κέρδος" in label.lower() or "ζημιά" in label.lower():
                units = (val, cls)
            elif label.strip().upper() == "ROI" or label.strip() == "ROI":
                roi = (val, cls)

    top_cat = None
    points_mkt = None
    for table in main.select("table.rec-tab"):
        for tr in table.select("tr"):
            tds = tr.find_all("td")
            if len(tds) < 5:
                continue
            name = (tds[0].find("b") or tds[0]).get_text(strip=True)
            success = tds[2].get_text(strip=True)
            roi_txt = tds[4].get_text(strip=True)
            if name in {"Κορυφαίες της ημέρας", "Ευκαιρία της ημέρας"} and top_cat is None:
                top_cat = (success, roi_txt)
            if name == "Σημεία" and points_mkt is None:
                points_mkt = (success, roi_txt)

    kpi = soup.new_tag("div")
    kpi["class"] = ["rec-kpi"]
    kpi["aria-label"] = "Βασικοί δείκτες"

    def add_rk(label: str, value: str, sub: str = "", kind: str = "", bcls=None):
        div = soup.new_tag("div")
        classes = ["rk"]
        if kind:
            classes.append(kind)
        div["class"] = classes
        sp = soup.new_tag("span")
        sp.string = label
        div.append(sp)
        b = soup.new_tag("b")
        if bcls:
            b["class"] = list(bcls)
        b.string = greek_decimals(value)
        div.append(b)
        if sub:
            sm = soup.new_tag("small")
            sm.string = greek_decimals(sub)
            div.append(sm)
        kpi.append(div)

    if hit:
        add_rk("Επιτυχία", hit[0], "σύνολο εκκαθαρισμένων", "rk-ok" if hit[0].rstrip("%").replace(",", ".").isdigit() and float(hit[0].rstrip("%").replace(",", ".")) >= 55 else "", hit[1])
    if top_cat:
        add_rk(
            "Κορυφαίες της ημέρας",
            top_cat[0],
            f"ROI {top_cat[1]}",
            "rk-hot",
            ["pos"] if top_cat[1].startswith("+") else (["neg"] if top_cat[1].startswith("-") else None),
        )
    if points_mkt:
        add_rk(
            "Σημεία",
            points_mkt[0],
            f"ROI {points_mkt[1]}",
            "rk-ok" if points_mkt[1].startswith("+") else "",
            ["pos"] if points_mkt[1].startswith("+") else (["neg"] if points_mkt[1].startswith("-") else None),
        )
    if roi:
        kind = "rk-ok" if (roi[1] and "pos" in roi[1]) or (roi[0].startswith("+")) else "rk-bad"
        add_rk("ROI", roi[0], "flat 1 μονάδα", kind, roi[1])
    elif units:
        kind = "rk-ok" if (units[1] and "pos" in units[1]) or units[0].startswith("+") else "rk-bad"
        add_rk("Κέρδος / ζημιά", units[0], "μονάδες", kind, units[1])

    if kpi.find("div") and cards:
        cards.insert_before(kpi)

    # —— Chart tip shell ——
    wrap = main.select_one("div.rec-chart")
    if wrap and not wrap.select_one(".chart-tip"):
        tip = soup.new_tag("div")
        tip["class"] = ["chart-tip"]
        tip["role"] = "tooltip"
        d = soup.new_tag("span")
        d["class"] = ["d"]
        tip.append(d)
        b = soup.new_tag("b")
        b["class"] = ["u"]
        tip.append(b)
        wrap.append(tip)

    # —— Recent filters ——
    for old in main.select(".rec-filters"):
        old.decompose()
    recent_h2 = None
    for h2 in main.find_all("h2"):
        if h2.get_text(strip=True) == "Τελευταία αποτελέσματα":
            recent_h2 = h2
            break
    if not recent_h2:
        return

    # Annotate list items
    # Find the first ul.rec-list after the heading (skip details/older)
    list_el = None
    for sib in recent_h2.find_all_next():
        if getattr(sib, "name", None) == "ul" and "rec-list" in (sib.get("class") or []):
            list_el = sib
            break
        if getattr(sib, "name", None) == "h2":
            break
    if not list_el:
        return

    list_el["data-rec-filterable"] = "1"
    list_el["data-filter"] = "all"
    for li in list_el.find_all("li", recursive=False):
        tags: list[str] = []
        d = li.select_one("span.d")
        dtxt = d.get_text(" ", strip=True).lower() if d else ""
        ic = li.select_one("span.ic")
        ial = (ic.get("aria-label") or ic.get_text() if ic else "") or ""
        if "κερδ" in ial.lower() or "✅" in (ic.get_text() if ic else ""):
            tags.append("won")
        if "χαμ" in ial.lower() or "❌" in (ic.get_text() if ic else "") or "✗" in (ic.get_text() if ic else ""):
            tags.append("lost")
        # Category heuristics from .d chip
        if any(x in dtxt for x in ("value", "σημεία", "κορυφα", "ευκαιρ", "1", "χ2", "άσος")):
            # Prefer market from selection text
            pass
        sel = li.select_one(".rec-sel")
        sel_t = (sel.get_text(" ", strip=True) if sel else "").lower()
        goals_kw = ("γκολ", "over", "under", "gg", "ng", "και τα δύο", "δεν σκοράρ")
        points_kw = ("νίκη", "ισοπαλία", "διπλή", "γηπεδούχ", "φιλοξενούμ", "(1)", "(2)", "(χ)", "1χ", "χ2")
        if any(k in sel_t for k in goals_kw) or "γκολ" in dtxt:
            tags.append("goals")
        elif any(k in sel_t for k in points_kw) or "σημεία" in dtxt or "value" in dtxt:
            tags.append("points")
        else:
            # Fun2 / other → treat as points-ish for filter breadth; still show under Όλα
            if "fun" in dtxt or "μοτίβο" in dtxt:
                tags.append("points")
            else:
                tags.append("points")
        li["data-rf"] = " ".join(dict.fromkeys(tags))

    bar = soup.new_tag("div")
    bar["class"] = ["rec-filters"]
    bar["role"] = "group"
    bar["aria-label"] = "Φίλτρο αποτελεσμάτων"
    for key, lab in (
        ("all", "Όλα"),
        ("points", "Σημεία"),
        ("goals", "Γκολ"),
        ("won", "Κερδισμένα"),
        ("lost", "Χαμένα"),
    ):
        btn = soup.new_tag("button")
        btn["type"] = "button"
        btn["class"] = ["rec-fbtn"]
        btn["data-filter"] = key
        btn["aria-pressed"] = "true" if key == "all" else "false"
        btn.string = lab
        bar.append(btn)

    # Insert after help note if present, else after h2
    note = recent_h2.find_next_sibling("p")
    if note and "rec-help" in (note.get("class") or []):
        note.insert_after(bar)
    else:
        recent_h2.insert_after(bar)


def ensure_share_meta(soup: BeautifulSoup, path: Path) -> None:
    """Absolute OG + Twitter Card tags on every page."""
    head = soup.find("head")
    if not head:
        return
    page_url = _page_url(path)
    title_el = head.find("title")
    title = title_el.get_text(strip=True) if title_el else "Πάμε Κουβά AI"
    desc_el = head.find("meta", attrs={"name": "description"})
    desc = desc_el.get("content") if desc_el else ""
    if not desc:
        desc = "Στατιστικές προτάσεις ποδοσφαίρου με επαληθευμένο ρεκόρ."
    # Soften empty-day OG description if still raw
    if "δεν βρήκε σήμερα αρκετό πλεονέκτημα" in desc:
        desc = EMPTY_DAY_LEDE
        if desc_el:
            desc_el["content"] = desc

    og_image = f"{SITE_BASE}/assets/{OG_IMAGE}"
    # Prefer existing og:title content when present
    existing_og_title = head.find("meta", attrs={"property": "og:title"})
    og_title = existing_og_title.get("content") if existing_og_title else title

    def upsert(prop: str | None = None, name: str | None = None, content: str = ""):
        attrs = {}
        if prop:
            attrs["property"] = prop
        if name:
            attrs["name"] = name
        tag = head.find("meta", attrs=attrs)
        if tag:
            tag["content"] = content
        else:
            tag = soup.new_tag("meta")
            if prop:
                tag["property"] = prop
            if name:
                tag["name"] = name
            tag["content"] = content
            head.append(tag)

    upsert(prop="og:title", content=og_title)
    upsert(prop="og:description", content=desc)
    upsert(prop="og:type", content="article" if "/posts/" in page_url or "/match/" in page_url else "website")
    upsert(prop="og:url", content=page_url)
    upsert(prop="og:image", content=og_image)
    upsert(prop="og:locale", content="el_GR")
    upsert(prop="og:site_name", content="Πάμε Κουβά AI")
    upsert(name="twitter:card", content="summary_large_image")
    upsert(name="twitter:title", content=og_title)
    upsert(name="twitter:description", content=desc)
    upsert(name="twitter:image", content=og_image)


def _make_share_button(soup: BeautifulSoup, path: Path):
    btn = soup.new_tag("button")
    btn["type"] = "button"
    btn["class"] = ["share-copy"]
    btn["data-url"] = _page_url(path)
    btn["aria-label"] = "Αντιγραφή συνδέσμου σελίδας"
    btn.string = "Αντιγραφή συνδέσμου"
    return btn


def ensure_copy_link(soup: BeautifulSoup, path: Path) -> None:
    """Place Copy-link beside the date / permanent-link meta row (not above the fold)."""
    main = soup.find("main")
    if not main:
        return
    for old in main.select(".share-row, .page-meta-row"):
        # Keep unwrapping meta content if we previously wrapped it
        if "page-meta-row" in (old.get("class") or []):
            for child in list(old.children):
                if getattr(child, "name", None) == "button":
                    child.decompose()
                else:
                    old.insert_before(child)
            old.decompose()
        else:
            old.decompose()
    for orphan in main.select("button.share-copy"):
        orphan.decompose()
    if path.name == "404.html":
        return

    btn = _make_share_button(soup, path)
    row = soup.new_tag("div")
    row["class"] = ["page-meta-row"]

    # Prefer the «μόνιμος σύνδεσμος» line, else a top-level date mut, else after h1
    target_p = None
    for a in main.select("a"):
        if "μόνιμος" in a.get_text(strip=True):
            parent = a.find_parent("p")
            if parent and parent.find_parent("main") is not None:
                target_p = parent
                break
    if target_p is None:
        for p in main.find_all("p", class_="mut", recursive=False):
            # Skip highlight blurbs
            if p.find_parent(class_="home-highlights") or p.find_parent(
                class_="rec-highlights"
            ):
                continue
            target_p = p
            break
    if target_p is None:
        # Posts sometimes nest mut after share; take first mut with a weekday/date
        for p in main.select("p.mut"):
            if p.find_parent(class_=["home-highlights", "rec-highlights", "hero"]):
                continue
            text = p.get_text(" ", strip=True)
            if re.search(
                r"(Δευτέρα|Τρίτη|Τετάρτη|Πέμπτη|Παρασκευή|Σάββατο|Κυριακή|\d{4})",
                text,
            ):
                target_p = p
                break

    if target_p is not None:
        target_p.insert_before(row)
        row.append(target_p.extract())
        row.append(btn)
        return

    h1 = main.find("h1")
    if h1:
        h1.insert_after(row)
        row.append(btn)
    else:
        main.insert(0, row)
        row.append(btn)


def polish_featured_pick(soup: BeautifulSoup, path: Path) -> None:
    """Mark the #1 tip of the day with a Featured accent (skip empty days)."""
    # Clear previous featured chrome (idempotent) — including stray match-page marks
    for badge in soup.select(".pick-featured-badge"):
        badge.decompose()
    for card in soup.select("article.card.pick-featured"):
        classes = [c for c in (card.get("class") or []) if c != "pick-featured"]
        card["class"] = classes

    # Only day boards: home + /posts/YYYY-MM-DD/ — not single-match pages
    rel = path.relative_to(ROOT).as_posix()
    is_home = rel == "index.html"
    is_day_post = bool(re.match(r"posts/\d{4}-\d{2}-\d{2}/index\.html$", rel))
    if not (is_home or is_day_post):
        return

    # Prefer Κορυφαίες της ημέρας (#1 / first), else first real pick card
    featured = soup.select_one(
        'section.sec-board_top article.card[data-rank="1"]:not(.empty), '
        'section.sec-top article.card[data-rank="1"]:not(.empty)'
    )
    if featured is None:
        featured = soup.select_one(
            "section.sec-board_top article.card:not(.empty), "
            "section.sec-top article.card:not(.empty)"
        )
    if featured is None:
        for card in soup.select("article.card.board-card, article.card.mc-card"):
            if "empty" in (card.get("class") or []):
                continue
            if card.find_parent(class_="about-pillars"):
                continue
            cats = (card.get("data-cat") or "").split()
            if "top" in cats:
                featured = card
                break
        if featured is None:
            for card in soup.select("#picksBoard article.card, main article.card.board-card"):
                if "empty" in (card.get("class") or []):
                    continue
                if card.find_parent(class_="about-pillars"):
                    continue
                if card.find_parent("section", class_=re.compile(r"recap")):
                    continue
                featured = card
                break

    if featured is None:
        return

    classes = list(featured.get("class") or [])
    if "pick-featured" not in classes:
        classes.append("pick-featured")
    featured["class"] = classes

    badge = soup.new_tag("span")
    badge["class"] = ["pick-featured-badge"]
    badge.string = "★ Πρόταση της ημέρας"

    badges = featured.select_one(".badges")
    if badges:
        badges.insert(0, badge)
        return
    mc_body = featured.select_one(".mc-body")
    if mc_body:
        mc_body.insert(0, badge)
        return
    featured.insert(0, badge)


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
    polish_highlight_tiles(soup)
    polish_home_hero(soup, path)
    polish_site_header(soup, path)
    polish_about(soup, path)
    enhance_match_cards(soup)
    polish_featured_pick(soup, path)
    ensure_pick_tabs(soup)
    sync_today_summary(soup, path)
    inject_league_flags(soup)
    omit_uncovered_sharp(soup)
    enhance_record_analytics(soup)
    ensure_share_meta(soup, path)
    ensure_copy_link(soup, path)
    ensure_asset_links(soup)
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
    brand_changes = ensure_brand_logo_assets()
    for rel in brand_changes:
        print(f"updated {rel}")
    asset_changes = ensure_site_ui_assets()
    for rel in asset_changes:
        print(f"updated {rel}")
    asset_changes = brand_changes + asset_changes

    paths = []
    paths.append(ROOT / "index.html")
    paths.append(ROOT / "404.html")
    for sub in ("about", "archive", "record"):
        p = ROOT / sub / "index.html"
        if p.exists():
            paths.append(p)
    paths.extend(sorted((ROOT / "posts").glob("*/index.html")))
    paths.extend(sorted((ROOT / "match").glob("*/index.html")))

    changed = len(asset_changes)
    for p in paths:
        if not p.exists():
            continue
        if process_file(p):
            changed += 1
            print(f"updated {p.relative_to(ROOT)}")
    if ensure_chart_css(ROOT / "style.css"):
        print("updated style.css (.rec-chart)")
        changed += 1
    if ensure_header_hero_css(ROOT / "style.css"):
        print("updated style.css (header/hero)")
        changed += 1
    print(f"done: {changed}/{len(paths)} files changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
