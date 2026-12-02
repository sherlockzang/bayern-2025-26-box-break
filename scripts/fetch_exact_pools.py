#!/usr/bin/env python3
"""
Fetch exact Wikimedia Commons category photos for all 2025-26 FC Bayern players,
legends, culture subjects, trophies, and dated Bayern match categories.
"""
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

UA = "Bayern2526CardArchive/1.0 (https://localhost; collector@example.org)"
BASE = Path(__file__).resolve().parent

def api_get(params):
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            time.sleep(0.8 * (attempt + 1))
    return {}

def fetch_category_files(cat, limit=50):
    d = api_get({
        "action": "query",
        "generator": "categorymembers",
        "gcmtitle": f"Category:{cat}",
        "gcmtype": "file",
        "gcmlimit": str(limit),
        "prop": "imageinfo|categories",
        "iiprop": "url|extmetadata|size|mime",
        "iiurlwidth": "900",
        "cllimit": "100",
        "format": "json",
    })
    out = []
    for p in d.get("query", {}).get("pages", {}).values():
        ii = (p.get("imageinfo") or [{}])[0]
        if ii.get("mime") not in ("image/jpeg", "image/png", "image/webp"):
            continue
        if ii.get("width", 0) < 420 or ii.get("height", 0) < 300:
            continue
        t = p.get("title", "")
        low = t.lower()
        if any(b in low for b in ("autograph", "signature", "logo", "flag", "jersey", "kit", "bust", "statue", "street", "plaque", "grave", "grab", "tomb", "memorial")):
            continue
        meta = ii.get("extmetadata", {})
        artist = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "Wikimedia Commons contributor")).strip()[:120]
        lic = meta.get("LicenseShortName", {}).get("value", "CC BY-SA")
        desc = re.sub(r"<[^>]+>", "", meta.get("ImageDescription", {}).get("value", "")).strip()[:260]
        fcats = [c["title"].replace("Category:", "") for c in p.get("categories", [])]
        out.append({
            "category": cat,
            "title": t,
            "thumburl": ii.get("thumburl") or ii.get("url"),
            "url": ii.get("url"),
            "descriptionurl": ii.get("descriptionurl"),
            "width": ii.get("width"),
            "height": ii.get("height"),
            "artist": artist or "Wikimedia Commons contributor",
            "license": lic,
            "description": desc,
            "categories": fcats,
        })
    return out

SUBJECT_CATS = {
    # 2025-26 Squad + Coach
    "Harry Kane": ["Harry Kane in 2026", "Harry Kane in 2025", "Harry Kane at FC Bayern München", "Harry Kane"],
    "Michael Olise": ["Michael Olise in 2026", "Michael Olise in 2025", "Michael Olise"],
    "Jamal Musiala": ["Jamal Musiala in 2025", "Jamal Musiala in 2024", "Jamal Musiala"],
    "Luis Díaz": ["Luis Díaz (Colombian footballer)"],
    "Joshua Kimmich": ["Joshua Kimmich in 2025", "Joshua Kimmich in 2024", "Joshua Kimmich"],
    "Manuel Neuer": ["Manuel Neuer in 2026", "Manuel Neuer in 2024", "Manuel Neuer in 2022", "Manuel Neuer in 2020", "Manuel Neuer"],
    "Aleksandar Pavlović": ["Aleksandar Pavlović"],
    "Leon Goretzka": ["Leon Goretzka in 2026", "Leon Goretzka in 2025", "Leon Goretzka"],
    "Dayot Upamecano": ["Dayot Upamecano in 2026", "Dayot Upamecano in 2025", "Dayot Upamecano"],
    "Jonathan Tah": ["Jonathan Tah in 2026", "Jonathan Tah in 2025", "Jonathan Tah"],
    "Alphonso Davies": ["Alphonso Davies in 2026", "Alphonso Davies in 2025", "Alphonso Davies in 2022", "Alphonso Davies"],
    "Serge Gnabry": ["Serge Gnabry in 2026", "Serge Gnabry in 2025", "Serge Gnabry"],
    "Konrad Laimer": ["Konrad Laimer in 2026", "Konrad Laimer in 2025", "Konrad Laimer"],
    "Kim Min-jae": ["Kim Min-jae (footballer) in 2026", "Kim Min-jae (footballer) in 2025", "Kim Min-jae (footballer)"],
    "Josip Stanišić": ["Josip Stanišić"],
    "Raphaël Guerreiro": ["Raphaël Guerreiro"],
    "Nicolas Jackson": ["Nicolas Jackson"],
    "Hiroki Ito": ["Hiroki Ito (footballer, born 1999)"],
    "Tom Bischof": ["Tom Bischof"],
    "Lennart Karl": ["Lennart Karl"],
    "Jonas Urbig": ["Jonas Urbig"],
    "Sven Ulreich": ["Sven Ulreich"],
    "Vincent Kompany": ["Vincent Kompany"],
    # Legends
    "Franz Beckenbauer": ["Franz Beckenbauer"],
    "Gerd Müller": ["Gerd Müller (footballer)"],
    "Sepp Maier": ["Sepp Maier"],
    "Paul Breitner": ["Paul Breitner"],
    "Karl-Heinz Rummenigge": ["Karl-Heinz Rummenigge"],
    "Uli Hoeneß": ["Uli Hoeneß"],
    "Lothar Matthäus": ["Lothar Matthäus"],
    "Stefan Effenberg": ["Stefan Effenberg"],
    "Oliver Kahn": ["Oliver Kahn"],
    "Giovane Élber": ["Giovane Élber"],
    "Bixente Lizarazu": ["Bixente Lizarazu"],
    "Mehmet Scholl": ["Mehmet Scholl"],
    "Claudio Pizarro": ["Claudio Pizarro"],
    "Roy Makaay": ["Roy Makaay"],
    "Bastian Schweinsteiger": ["Bastian Schweinsteiger in 2014", "Bastian Schweinsteiger in 2013", "Bastian Schweinsteiger in 2012", "Bastian Schweinsteiger"],
    "Philipp Lahm": ["Philipp Lahm"],
    "Franck Ribéry": ["Franck Ribéry"],
    "Arjen Robben": ["Arjen Robben"],
    "Thomas Müller": ["Thomas Müller in 2025", "Thomas Müller in 2022", "Thomas Müller in 2019", "Thomas Müller in 2015", "Thomas Müller"],
    "Robert Lewandowski": ["Robert Lewandowski in 2021", "Robert Lewandowski in 2020", "Robert Lewandowski in 2019", "Robert Lewandowski"],
    "David Alaba": ["David Alaba"],
    "Thiago Alcántara": ["Thiago Alcántara"],
    "Javi Martínez": ["Javi Martínez"],
    "Jérôme Boateng": ["Jérôme Boateng"],
    "Mats Hummels": ["Mats Hummels"],
    "Jupp Heynckes": ["Jupp Heynckes"],
    "Ottmar Hitzfeld": ["Ottmar Hitzfeld"],
    "Hansi Flick": ["Hansi Flick"],
}

MATCH_CATS = [
    "FC RB Salzburg gegen FC Bayern München (2026-01-06)",
    "FC Red Bull Salzburg gegen Bayern München (2025-01-06)",
    "FC Bayern Meisterschaftsfeier 2026",
    "FC Bayern Meisterschaftsfeier 2025",
    "2022-07-30 DFL-Supercup RB Leipzig - FC Bayern München",
    "FC Salzburg gegen FC Bayern München (Championsleague Achtelfinale Hinspiel 16. Februar 2022)",
    "2021-11-23 Dynamo Kyiv vs Bayern München",
    "DFB-Pokalfinale 2020",
    "2020 UEFA Super Cup",
    "2018-19 Bundesliga Match FC Bayern München - VfL Wolfsburg",
    "20190427 DFL Bundesliga Saison 2018/19 31.Spieltag 1. FC Nürnberg gegen FC Bayern München",
    "2015-02-17 Shakhtar Donetsk vs Bayern München",
    "Arsenal FC v Bayern Munich, 19 Feb 2014",
    "FC Bayern München - TSG 1899 Hoffenheim, 2014",
    "FC Bayern München - Werder Bremen, 2014",
    "FC Barcelona v FC Bayern Munich, 1 May 2013",
    "UEFA Champions League Final 2013",
    "2013 UEFA Super Cup",
    "UEFA Champions League Final 2012",
    "FC Bayern München v Hamburger SV, 12 March 2011",
    "Manchester City v Bayern Munich, 7 December 2011",
    "FC Bayern München v VfL Wolfsburg, 20 August 2010",
    "Manchester United v Bayern Munich, 7 April 2010",
    "UEFA Champions League Final 2010",
    "2001 Intercontinental Cup (association football)",
]

def main():
    subj_pool = {}
    for subj, cats in SUBJECT_CATS.items():
        merged = {}
        for c in cats:
            for item in fetch_category_files(c, 50):
                if item["title"] not in merged:
                    merged[item["title"]] = item
            time.sleep(0.12)
        subj_pool[subj] = list(merged.values())
        print(f"Subject [{subj:23s}] -> {len(subj_pool[subj]):2d}")

    (BASE / "exact_subject_pool_v2.json").write_text(json.dumps(subj_pool, ensure_ascii=False, indent=2))

    match_pool = {}
    for mc in MATCH_CATS:
        items = fetch_category_files(mc, 60)
        match_pool[mc] = items
        print(f"Match   [{mc[:45]:45s}] -> {len(items):2d}")
        time.sleep(0.12)

    (BASE / "match_cat_pool.json").write_text(json.dumps(match_pool, ensure_ascii=False, indent=2))
    print("Done saving exact_subject_pool_v2.json and match_cat_pool.json")

if __name__ == "__main__":
    main()
