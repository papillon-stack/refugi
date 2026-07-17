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
    m = re.match(r"^([\wàèéíòóúïüçÀÈÉÍÒÓÚÏÜÇ']+)([.,;:]?)$", token)
    if not m:
        return None
    core, punct = m.group(1), m.group(2)
    low = core.lower()
    if low in mapping:
        return mapping[low] + punct
    return None


def translate(text: str) -> str:
    """Translate a Catalan timetable fragment into readable English."""
    t = html.unescape(text).replace("\xa0", " ").replace("﻿", " ")
    t = re.sub(r"\s+", " ", t).strip()
    if not t:
        return ""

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


def build_hours_text(timetable: str) -> str:
    """Convert the timetable HTML table into short readable English."""
    if not timetable or not timetable.strip():
        return "Hours unknown"

    trs = re.findall(r"<tr[^>]*>(.*?)</tr>", timetable, re.S | re.I)
    entries = []            # list of dicts: {period, day, hours}
    cur_period = None
    period_left = 0

    for tr in trs:
        if "timetable-header" in tr:
            continue
        tds = re.findall(r"(<td[^>]*>.*?</td>)", tr, re.S | re.I)
        period_here = None
        day_here = ""
        hour_here = ""
        for td in tds:
            cls, rowspan, inner = _cell(td)
            text = _clean_cell(inner)
            if "period" in cls:
                period_here = text
                cur_period = text
                period_left = rowspan
            elif "day" in cls:
                day_here = text
            elif "hour" in cls:
                hour_here = text
        if period_here is None and period_left <= 0:
            cur_period = None
        entries.append({
            "period": cur_period,
            "day": day_here,
            "hours": hour_here,
        })
        if period_here is None and period_left > 0:
            period_left -= 1
        elif period_here is not None:
            period_left -= 1

    # Format grouped by period, preserving order of first appearance.
    groups = []            # list of (period_or_None, [ "Day HH.MM-HH.MM", ...])
    index = {}
    any_content = False
    for e in entries:
        day_en = translate(e["day"]) if e["day"] else ""
        hrs_en = parse_hours_cell(e["hours"]) if e["hours"] else ""
        if not day_en and not hrs_en:
            continue
        if day_en and hrs_en:
            if hrs_en == "Closed":
                # Fully-closed entry. If the day text also means "closed"/"every
                # day", just say "Closed"; otherwise keep the specific day.
                dl = day_en.lower()
                if "every day" in dl or "closed" in dl:
                    line = "Closed"
                else:
                    line = f"{day_en} — Closed"
            else:
                # ALWAYS separate day text from hours with an em dash, so a day
                # cell ending in a date can never run into the hours and read
                # as "open on that date". This is the core no-false-statement rule.
                line = f"{day_en} — {hrs_en}"
        elif day_en:
            line = day_en
        else:
            line = hrs_en
        any_content = True
        key = e["period"] if e["period"] else "__none__"
        if key not in index:
            index[key] = len(groups)
            groups.append((e["period"], []))
        groups[index[key]][1].append(line)

    if not any_content:
        return "Hours unknown"

    chunks = []
    for period, lines in groups:
        body = "; ".join(lines)
        if period:
            chunks.append(f"{translate(period)}: {body}")
        else:
            chunks.append(body)
    result = " | ".join(chunks).strip()
    return result if result else "Hours unknown"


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

    unknown = sum(1 for r in shelters if r["hours_text"] == "Hours unknown")
    warned = sum(1 for r in shelters if r.get("outdoor_warning"))
    print(f"Shelters written : {len(shelters)}  (skipped {s_skip})")
    print(f"Fountains written: {len(fountains)}  (skipped {f_skip})")
    print(f"Total records    : {len(records)}")
    print(f"Hours unknown    : {unknown}")
    print(f"Outdoor warning  : {warned}")
    print(f"Output           : {OUT}")


if __name__ == "__main__":
    main()
