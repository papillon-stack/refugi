#!/usr/bin/env python3
"""
Refugi — build_data.py
Runs ONCE on the maintainer's machine. Reads the two source CSVs in tools/raw/
and writes data/refugi.json. The browser only ever reads that JSON.

All cleaning, parsing and Catalan->English translation happens here, never at
page load. Run from anywhere:  python tools/build_data.py
"""

import csv
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
RAW = os.path.join(HERE, "raw")
OUT = os.path.join(REPO, "data", "refugi.json")

SHELTERS_CSV = os.path.join(RAW, "opendatabcn_NP-NASIA_xarxa-refugis-climatics-csv.csv")
FOUNTAINS_CSV = os.path.join(RAW, "fonts_beure_2026.csv")

# The city's own outdoor-comfort warning, matched verbatim in values_value.
OUTDOOR_PHRASE = "espais exteriors poden no oferir el confort tèrmic necessari"

# ---------------------------------------------------------------------------
# Catalan -> English translation
# ---------------------------------------------------------------------------

MONTHS = {
    "gener": "January", "febrer": "February", "març": "March", "abril": "April",
    "maig": "May", "juny": "June", "juliol": "July", "agost": "August",
    "setembre": "September", "octubre": "October", "novembre": "November",
    "desembre": "December",
}
DAYS = {
    "dilluns": "Monday", "dimarts": "Tuesday", "dimecres": "Wednesday",
    "dijous": "Thursday", "divendres": "Friday",
    "dissabtes": "Saturdays", "dissabte": "Saturday",
    "diumenges": "Sundays", "diumenge": "Sunday",
}

# Multi-word phrases, applied (case-insensitive) before single-word rules.
# Order matters: longer / more specific first.
PHRASES = [
    (r"ampliació horària durant el període de tancament de la biblioteca[^.,;|]*",
     "extended hours during the library closure period"),
    (r"refugi climàtic d'estiu", "Summer climate shelter"),
    (r"la nit dels museus", "Museum Night"),
    (r"nit dels museus", "Museum Night"),
    (r"horari especial festiu", "Special public-holiday hours"),
    (r"horari d'estiu", "Summer hours"),
    (r"horari d’estiu", "Summer hours"),
    (r"horari d'hivern", "Winter hours"),
    (r"horari d’hivern", "Winter hours"),
    # d' is stripped by elision before these run, so match the bare forms too:
    (r"horari estiu", "Summer hours"),
    (r"horari hivern", "Winter hours"),
    (r"horari primavera-estiu", "Spring-Summer hours"),
    (r"horari tardor-hivern", "Autumn-Winter hours"),
    (r"horari habitual al llarg de l'any", "Regular hours year-round"),
    (r"horari al llarg de l'any", "Hours year-round"),
    (r"horari al llarg del curs", "Hours during the school year"),
    (r"horari habitual", "Regular hours"),
    (r"al llarg de l'any", "year-round"),
    (r"tot l'any", "year-round"),
    (r"tots els dies tancat", "Closed every day"),
    (r"tots els dies i festius", "Every day and public holidays"),
    (r"tots els dies", "Every day"),
    (r"tots el dies", "Every day"),
    (r"tots es dies", "Every day"),
    (r"tors els dies", "Every day"),
    (r"cada dia", "Every day"),
    (r"dies no dprefinits", "Other days"),
    (r"dies no predefinits", "Other days"),
    (r"festius tancats?", "public holidays closed"),
    (r"divendres sant", "Good Friday"),
]

# Single words / short tokens.
WORDS = {
    "excepte": "except",
    "tancada": "Closed",
    "tancat": "Closed",
    "tancat:": "Closed:",
    "obert": "open",
    "oberta": "open",
    "festius": "public holidays",
    "festiu": "public holiday",
    "estiu": "Summer",
    "hivern": "Winter",
    "primavera": "Spring",
    "tardor": "Autumn",
    "horaris": "Hours",
    "horari": "Hours",
    "especials": "special",
    "especial": "special",
    "edifici": "building",
    "exposicions": "exhibitions",
    "estan": "are",
    "és": "is",
    "però": "but",
    "les": "the",
    "museus": "museums",
}


def _apply_word_map(token: str, mapping: dict):
    """Translate a single word token, preserving a trailing punctuation mark."""
    # Capture any leading/trailing punctuation (commas, parens, colons) so a
    # token like "setembre)" or "(gener" still maps its core word.
    w = r"àèéíòóúïüçÀÈÉÍÒÓÚÏÜÇ'"
    m = re.match(rf"^([^\w{w}]*)([\w{w}]+)([^\w{w}]*)$", token)
    if not m:
        return None
    pre, core, post = m.group(1), m.group(2), m.group(3)
    low = core.lower()
    if low in mapping:
        return pre + mapping[low] + post
    return None


def translate(text: str) -> str:
    """Translate a Catalan timetable fragment into readable English."""
    t = html.unescape(text).replace("\xa0", " ").replace("﻿", " ")
    t = re.sub(r"\s+", " ", t).strip()
    if not t:
        return ""

    # Some source cells omit the space after a comma ("desembre,1 gener"),
    # which would hide a month name from the tokenizer. Restore it.
    t = re.sub(r",(?=\S)", ", ", t)

    # Elisions and articles that carry no meaning once translated.
    t = re.sub(r"(?i)\bde l'1\b", "1", t)
    t = re.sub(r"(?i)\ba l'1\b", "to 1", t)
    t = re.sub(r"(?i)\bde l'", "", t)
    t = re.sub(r"(?i)\bd'", "", t)   # d'agost -> agost, d'abril -> abril
    t = re.sub(r"(?i)\bl'", "", t)   # l'1 -> 1, l'any -> any

    # Multi-word phrases first.
    for pat, repl in PHRASES:
        t = re.sub(r"(?i)" + pat, repl, t)

    # Range / connective glue.
    t = re.sub(r"(?i)\bdel\b", "", t)     # "Del 15 agost" -> "15 agost"
    t = re.sub(r"(?i)\bde\b", "", t)      # "de juny" -> "juny"
    t = re.sub(r"(?i)\b(el|la|els)\b", "", t)  # drop Catalan articles: "Tancat el 25" -> "Closed 25"
    t = re.sub(r"(?i)\bfins al\b", "until", t)
    t = re.sub(r"(?i)\bfins el\b", "until", t)
    t = re.sub(r"(?i)\bfins\b", "until", t)
    t = re.sub(r"(?i)\bal\b", "to", t)
    t = re.sub(r"(?i)\ba\b", "to", t)
    t = re.sub(r"(?i)\bi\b", "and", t)

    # Word-by-word for months, days and remaining vocabulary.
    out = []
    for tok in t.split():
        rep = (_apply_word_map(tok, MONTHS)
               or _apply_word_map(tok, DAYS)
               or _apply_word_map(tok, WORDS))
        out.append(rep if rep is not None else tok)
    t = " ".join(out)

    # Singularize a day at the end of a range: "Monday to Sundays" -> "... Sunday".
    t = re.sub(r"\bto (Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)s\b",
               r"to \1", t)

    # Tidy: collapse spaces, fix spacing before punctuation, drop "any" leftovers.
    t = re.sub(r"\bany\b", "year", t)
    t = re.sub(r"\s+([.,;:])", r"\1", t)
    t = re.sub(r"\s{2,}", " ", t).strip()
    t = re.sub(r"^[,;:\s]+", "", t)
    return t


# ---------------------------------------------------------------------------
# Timetable HTML -> hours_text
# ---------------------------------------------------------------------------

def _clean_cell(inner: str) -> str:
    s = re.sub(r"(?i)<br\s*/?>", " / ", inner)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s).replace("\xa0", " ").replace("﻿", " ")
    return re.sub(r"\s+", " ", s).strip()


TIME = r"\d{1,2}[.:]\d{2}"


def parse_hours_cell(raw_hours: str) -> str:
    """Turn one 'Hores' cell into 'HH.MM–HH.MM and ...' or 'Closed'."""
    txt = _clean_cell(raw_hours)
    low = txt.lower()
    ranges = re.findall(rf"({TIME})\s*h?\s*(?:a|to)\s+(?:les\s+)?({TIME})", txt, re.I)
    parts = []
    for a, b in ranges:
        a = a.replace(":", ".")
        b = b.replace(":", ".")
        parts.append(f"{a}–{b}")
    if parts:
        return " and ".join(parts)
    if "tancat" in low:
        return "Closed"
    return ""  # unparseable


def _cell(td_html: str):
    m = re.search(r'class="([^"]*)"', td_html)
    cls = m.group(1) if m else ""
    rowspan = 1
    r = re.search(r'rowspan\s*=\s*"?(\d+)"?', td_html)
    if r:
        rowspan = int(r.group(1))
    inner = re.sub(r"^<td[^>]*>", "", td_html)
    return cls, rowspan, inner


def split_day_segments(day_inner_html: str):
    """Split a day cell into its <p> blocks.

    Day cells often pack several statements into one cell as separate <p>
    blocks, e.g.:
        <p>Cada dia i festius</p>
        <p>Excepte 24 i 31 de desembre i 5 de gener</p>
        <p>Tancat el 25 de desembre, 1 i 6 de gener</p>
    Only the FIRST block is the day spec (it gets the hours). The rest are
    qualifiers (Except / Closed) and must never have hours bound to them.
    Cells with no <p> are returned as a single segment; <br> inside a segment
    becomes a space so a date list like "24 desembre i <br>31 desembre" stays
    on one line.
    """
    ps = re.findall(r"<p\b[^>]*>(.*?)</p>", day_inner_html, re.S | re.I)
    raw_segments = ps if ps else [day_inner_html]
    out = []
    for seg in raw_segments:
        s = re.sub(r"(?i)<br\s*/?>", " ", seg)
        s = re.sub(r"<[^>]+>", " ", s)
        s = html.unescape(s).replace("\xa0", " ").replace("﻿", " ")
        s = re.sub(r"\s+", " ", s).strip()
        if s:
            out.append(s)
    return out


def _is_qualifier(segment: str) -> bool:
    """A day-cell <p> block that starts with Tancat/Excepte is a standalone
    qualifier (Closed / Except) and must never carry hours. Every other block
    is a continuation of the day spec."""
    return segment.lower().lstrip().startswith(("tancat", "excepte"))


def build_hours_text(timetable: str):
    """Convert the timetable HTML table into a LIST of readable English lines.

    Line structure is preserved so that qualifier clauses (Except / Closed)
    render on their own line and never read as operating hours. hours_text is
    a list; the browser renders one line per element. Period headers end ':'.
    """
    if not timetable or not timetable.strip():
        return ["Hours unknown"]

    trs = re.findall(r"<tr[^>]*>(.*?)</tr>", timetable, re.S | re.I)
    entries = []            # {period, day_raw, hours_raw}
    cur_period = None
    period_left = 0

    for tr in trs:
        if "timetable-header" in tr:
            continue
        tds = re.findall(r"(<td[^>]*>.*?</td>)", tr, re.S | re.I)
        period_here = None
        day_raw = ""
        hour_raw = ""
        for td in tds:
            cls, rowspan, inner = _cell(td)
            if "period" in cls:
                period_here = _clean_cell(inner)
                cur_period = period_here
                period_left = rowspan
            elif "day" in cls:
                day_raw = inner          # keep raw HTML so <p> blocks survive
            elif "hour" in cls:
                hour_raw = inner
        if period_here is None and period_left <= 0:
            cur_period = None
        entries.append({
            "period": cur_period,
            "day_raw": day_raw,
            "hours_raw": hour_raw,
        })
        if period_here is None and period_left > 0:
            period_left -= 1
        elif period_here is not None:
            period_left -= 1

    # Group by period, preserving order of first appearance.
    order = []
    groups = {}
    for e in entries:
        key = e["period"] if e["period"] else "__none__"
        if key not in groups:
            groups[key] = []
            order.append((key, e["period"]))
        groups[key].append(e)

    lines = []
    for key, period in order:
        entry_lines = []
        for e in groups[key]:
            raw_segs = split_day_segments(e["day_raw"])
            # Join all non-qualifier blocks into ONE day line (they are day-spec
            # continuations); keep Tancat/Excepte blocks as their own lines.
            day_spec = [s for s in raw_segs if not _is_qualifier(s)]
            quals = [s for s in raw_segs if _is_qualifier(s)]
            main_day = re.sub(r"\s+", " ",
                              " ".join(translate(s) for s in day_spec)).strip()
            hrs = parse_hours_cell(e["hours_raw"]) if e["hours_raw"] else ""
            if not main_day and not quals and not hrs:
                continue
            if main_day:
                dl = main_day.lower()
                if hrs == "Closed":
                    entry_lines.append("Closed" if ("every day" in dl or "closed" in dl)
                                       else f"{main_day} — Closed")
                elif hrs:
                    # Hours bind to the joined day line.
                    entry_lines.append(f"{main_day} — {hrs}")
                else:
                    entry_lines.append(main_day)
            elif hrs:
                entry_lines.append(hrs)
            # Qualifier blocks: their own lines, never with hours.
            for q in quals:
                entry_lines.append(translate(q))
        if not entry_lines:
            continue
        if period:
            lines.append(f"{translate(period)}:")
        lines.extend(entry_lines)

    # Capitalize the first letter of each display line so qualifier clauses read
    # "Except…" / "Closed…" rather than lowercase.
    lines = [(l[:1].upper() + l[1:]) if l[:1].isalpha() else l for l in lines]
    return lines if lines else ["Hours unknown"]


# ---------------------------------------------------------------------------
# Readers
# ---------------------------------------------------------------------------

def _f(row, *keys):
    for k in keys:
        v = row.get(k)
        if v is not None and str(v).strip():
            return str(v).strip()
    return ""


def to_float(v):
    v = (v or "").strip().replace(",", ".")
    try:
        return float(v)
    except ValueError:
        return None


def read_shelters():
    records = []
    skipped = 0
    with open(SHELTERS_CSV, encoding="utf-16", newline="") as fh:  # UTF-16 LE
        for row in csv.DictReader(fh):
            lat = to_float(row.get("geo_epgs_4326_lat"))
            lon = to_float(row.get("geo_epgs_4326_lon"))
            name = _f(row, "name")
            if lat is None or lon is None or not name:
                skipped += 1
                continue
            road = _f(row, "addresses_road_name")
            num = _f(row, "addresses_start_street_number")
            address = (road + " " + num).strip() if road else ""
            hours = build_hours_text(row.get("timetable") or "")
            warning = OUTDOOR_PHRASE in (row.get("values_value") or "")
            records.append({
                "kind": "shelter",
                "name": name,
                "address": address,
                "district": _f(row, "addresses_district_name"),
                "lat": lat,
                "lon": lon,
                "hours_text": hours,
                "outdoor_warning": warning,
            })
    return records, skipped


def read_fountains():
    records = []
    skipped = 0
    with open(FOUNTAINS_CSV, encoding="utf-8-sig", newline="") as fh:  # UTF-8 BOM
        for row in csv.DictReader(fh):
            lat = to_float(row.get("LATITUD"))
            lon = to_float(row.get("LONGITUD"))
            if lat is None or lon is None:
                skipped += 1
                continue
            carrer = _f(row, "CARRER")
            num = _f(row, "NUMERO_CARRER")
            if carrer:
                address = (carrer + " " + num).strip()
            else:
                address = ""  # 3 rows: no street -> no address line at all
            records.append({
                "kind": "fountain",
                "name": _f(row, "NOM"),   # may be "" for the 349 nameless
                "address": address,
                "district": _f(row, "NOM_DISTRICTE"),
                "lat": lat,
                "lon": lon,
            })
    return records, skipped


def main():
    shelters, s_skip = read_shelters()
    fountains, f_skip = read_fountains()
    records = shelters + fountains

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(records, fh, ensure_ascii=False, indent=1)

    unknown = sum(1 for r in shelters if r["hours_text"] == ["Hours unknown"])
    warned = sum(1 for r in shelters if r.get("outdoor_warning"))
    multiline = sum(1 for r in shelters if len(r["hours_text"]) > 1)
    print(f"Shelters written : {len(shelters)}  (skipped {s_skip})")
    print(f"Fountains written: {len(fountains)}  (skipped {f_skip})")
    print(f"Total records    : {len(records)}")
    print(f"Hours unknown    : {unknown}")
    print(f"Multi-line hours : {multiline}")
    print(f"Outdoor warning  : {warned}")
    print(f"Output           : {OUT}")


if __name__ == "__main__":
    main()
