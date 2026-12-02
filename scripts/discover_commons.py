#!/usr/bin/env python3
"""
Discover real FC Bayern Munich photographs from Wikimedia Commons API
with full provenance (artist, license, descriptionUrl, thumburl, dimensions).
"""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

UA = "Bayern2526CardArchive/1.0 (https://localhost; collector@example.org)"
OUT_PATH = Path(__file__).resolve().parent / "commons_pool.json"

SEARCH_QUERIES = [
    # 2025-26 First team players & coach
    ("Harry Kane", "Harry Kane Bayern OR Tottenham OR England", 40),
    ("Michael Olise", "Michael Olise", 25),
    ("Jamal Musiala", "Jamal Musiala", 25),
    ("Luis Díaz", "Luis Diaz Liverpool OR Colombia OR Bayern", 25),
    ("Joshua Kimmich", "Joshua Kimmich", 30),
    ("Manuel Neuer", "Manuel Neuer", 35),
    ("Aleksandar Pavlović", "Aleksandar Pavlovic", 15),
    ("Leon Goretzka", "Leon Goretzka", 30),
    ("Dayot Upamecano", "Dayot Upamecano", 25),
    ("Jonathan Tah", "Jonathan Tah", 25),
    ("Alphonso Davies", "Alphonso Davies", 25),
    ("Serge Gnabry", "Serge Gnabry", 25),
    ("Konrad Laimer", "Konrad Laimer", 25),
    ("Kim Min-jae", "Kim Min-jae", 20),
    ("Josip Stanišić", "Josip Stanisic", 15),
    ("Raphaël Guerreiro", "Raphael Guerreiro", 25),
    ("Nicolas Jackson", "Nicolas Jackson football", 15),
    ("Hiroki Ito", "Hiroki Ito football", 15),
    ("Tom Bischof", "Tom Bischof", 10),
    ("Jonas Urbig", "Jonas Urbig", 15),
    ("Sven Ulreich", "Sven Ulreich", 15),
    ("Vincent Kompany", "Vincent Kompany", 25),

    # Recent Bayern matches & celebrations
    ("SalzburgTest2026", "FC RB Salzburg gegen FC Bayern München 2026", 50),
    ("SalzburgTest2025", "FC Red Bull Salzburg gegen Bayern München 2025", 50),
    ("Meisterfeier2026", "FC Bayern Meisterschaftsfeier 2026", 15),
    ("Meisterfeier2025", "FC Bayern Balkon OR Meisterschaftsfeier 2025", 15),
    ("BayernMatch", "FC Bayern München Allianz Arena match", 40),
    ("BayernLineup", "FC Bayern München line-up OR Mannschaft", 25),

    # Legends
    ("Franz Beckenbauer", "Franz Beckenbauer", 25),
    ("Gerd Müller", "Gerd Muller Bayern", 20),
    ("Sepp Maier", "Sepp Maier", 15),
    ("Karl-Heinz Rummenigge", "Karl-Heinz Rummenigge", 20),
    ("Uli Hoeneß", "Uli Hoeness", 15),
    ("Lothar Matthäus", "Lothar Matthaus", 20),
    ("Stefan Effenberg", "Stefan Effenberg", 15),
    ("Oliver Kahn", "Oliver Kahn", 25),
    ("Giovane Élber", "Giovane Elber", 15),
    ("Bixente Lizarazu", "Bixente Lizarazu", 15),
    ("Mehmet Scholl", "Mehmet Scholl", 15),
    ("Claudio Pizarro", "Claudio Pizarro Bayern", 15),
    ("Roy Makaay", "Roy Makaay", 15),
    ("Bastian Schweinsteiger", "Bastian Schweinsteiger Bayern", 25),
    ("Philipp Lahm", "Philipp Lahm Bayern", 25),
    ("Franck Ribéry", "Franck Ribery Bayern", 25),
    ("Arjen Robben", "Arjen Robben Bayern", 25),
    ("Thomas Müller", "Thomas Muller Bayern", 35),
    ("Robert Lewandowski", "Robert Lewandowski Bayern", 30),
    ("David Alaba", "David Alaba Bayern", 20),
    ("Thiago Alcántara", "Thiago Alcantara Bayern", 15),
    ("Javi Martínez", "Javi Martinez Bayern", 15),
    ("Jérôme Boateng", "Jerome Boateng Bayern", 20),
    ("Mats Hummels", "Mats Hummels Bayern", 20),
    ("Jupp Heynckes", "Jupp Heynckes", 15),
    ("Ottmar Hitzfeld", "Ottmar Hitzfeld", 15),

    # Culture & Stadium & Trophies
    ("Allianz Arena", "Allianz Arena München", 40),
    ("Säbener Straße", "Säbener Straße Bayern", 20),
    ("Marienplatz", "Marienplatz FC Bayern", 20),
    ("Berni", "Berni Bayern", 10),
    ("Südkurve", "Südkurve Allianz Arena", 20),
    ("Meisterschale", "Meisterschale Bayern", 25),
    ("DFB-Pokal", "DFB-Pokal Bayern", 25),
    ("Champions League Trophy", "UEFA Champions League trophy Bayern", 20),
]

CATEGORIES = [
    "FC Bayern Meisterschaftsfeier 2026",
    "FC Bayern Meisterschaftsfeier 2025",
    "FC RB Salzburg gegen FC Bayern München (2026-01-06)",
    "FC Red Bull Salzburg gegen Bayern München (2025-01-06)",
    "FC Bayern München",
    "FC Bayern München headquarters",
    "Allianz Arena red illumination",
    "Allianz Arena at night",
    "DFB-Pokalfinale 2020",
]

def api_get(params):
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            time.sleep(0.7 * (attempt + 1))
    return {}

def extract_pages(data, tag):
    pages = data.get("query", {}).get("pages", {})
    items = []
    for p in pages.values():
        ii = (p.get("imageinfo") or [{}])[0]
        mime = ii.get("mime", "")
        if mime not in ("image/jpeg", "image/png", "image/webp"):
            continue
        w = ii.get("width", 0)
        h = ii.get("height", 0)
        if w < 420 or h < 300:
            continue
        title = p.get("title", "")
        low = title.lower()
        # Skip obvious non-photos (logos, kits, diagrams, maps, plaques, documents)
        if any(bad in low for bad in ("logo", "kit", "jersey", "flag", "map", "diagram", "autograph", "signature", "plaque", "stamp", "screenshot", "basketball", "euroleague", "women", "frauen", "u17", "u19", "ice_hockey", "eishockey")):
            continue
        meta = ii.get("extmetadata", {})
        artist = meta.get("Artist", {}).get("value", "Wikimedia Commons contributor")
        # Strip HTML tags from artist
        import re
        artist_clean = re.sub(r"<[^>]+>", "", artist).strip()
        if len(artist_clean) > 120:
            artist_clean = artist_clean[:117] + "..."
        lic = meta.get("LicenseShortName", {}).get("value", "CC BY-SA")
        desc = re.sub(r"<[^>]+>", "", meta.get("ImageDescription", {}).get("value", "")).strip()
        if len(desc) > 260:
            desc = desc[:257] + "..."
        date_val = meta.get("DateTimeOriginal", {}).get("value", "")
        date_clean = re.sub(r"<[^>]+>", "", date_val).strip()[:40]

        thumb = ii.get("thumburl") or ii.get("url")
        if not thumb:
            continue

        items.append({
            "tag": tag,
            "title": title,
            "thumburl": thumb,
            "url": ii.get("url"),
            "descriptionurl": ii.get("descriptionurl"),
            "width": w,
            "height": h,
            "artist": artist_clean or "Wikimedia Commons contributor",
            "license": lic,
            "description": desc,
            "date": date_clean,
        })
    return items

def main():
    all_by_title = {}

    for tag, q, limit in SEARCH_QUERIES:
        data = api_get({
            "action": "query",
            "generator": "search",
            "gsrsearch": q,
            "gsrnamespace": "6",
            "gsrlimit": str(limit),
            "prop": "imageinfo",
            "iiprop": "url|extmetadata|size|mime",
            "iiurlwidth": "900",
            "format": "json",
        })
        found = extract_pages(data, tag)
        for item in found:
            if item["title"] not in all_by_title:
                all_by_title[item["title"]] = item
            else:
                # keep track of additional tag
                existing = all_by_title[item["title"]]
                tags = existing.setdefault("tags", [existing["tag"]])
                if tag not in tags:
                    tags.append(tag)
        print(f"Search [{tag:22s}] -> +{len(found):2d} (total unique={len(all_by_title)})")
        time.sleep(0.2)

    for cat in CATEGORIES:
        data = api_get({
            "action": "query",
            "generator": "categorymembers",
            "gcmtitle": f"Category:{cat}",
            "gcmtype": "file",
            "gcmlimit": "60",
            "prop": "imageinfo",
            "iiprop": "url|extmetadata|size|mime",
            "iiurlwidth": "900",
            "format": "json",
        })
        found = extract_pages(data, cat)
        for item in found:
            if item["title"] not in all_by_title:
                all_by_title[item["title"]] = item
        print(f"Cat    [{cat[:22]:22s}] -> +{len(found):2d} (total unique={len(all_by_title)})")
        time.sleep(0.2)

    OUT_PATH.write_text(json.dumps(list(all_by_title.values()), ensure_ascii=False, indent=2))
    print(f"Saved {len(all_by_title)} candidate photos to {OUT_PATH}")

if __name__ == "__main__":
    main()
