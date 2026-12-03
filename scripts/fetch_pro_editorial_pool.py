#!/usr/bin/env python3
from __future__ import annotations
"""
Harvest clean, watermark-free Getty Images / Imago pro sports editorial
photographs of FC Bayern Munich from verified WordPress REST Media APIs:
  - miasanrot.de
  - www.getfootballnewsgermany.com
  - fcbinside.com
  - fcbinside.de

Outputs scripts/pro_editorial_pool.json with dimensions, captions, slugs,
dates, host provenance, and matched query tags for Topps NOW curation.
"""
import html
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

OUT_PATH = Path(__file__).resolve().parent / "pro_editorial_pool.json"
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

# Targeted search terms grouped by purpose so each series gets deep pro coverage
MIASANROT_QUERIES: list[tuple[str, int]] = [
    # Legends (in-kit match & trophy lifts)
    ("beckenbauer", 2),
    ("gerd muller", 1),
    ("oliver kahn", 2),
    ("philipp lahm", 2),
    ("schweinsteiger", 2),
    ("arjen robben", 2),
    ("franck ribery", 2),
    ("thomas muller", 2),
    ("thomas mueller", 2),
    ("lewandowski", 3),
    ("matthaus", 1),
    ("rummenigge", 2),
    ("heynckes", 2),
    ("hitzfeld", 1),
    ("thiago", 2),
    ("alaba", 2),
    ("javi martinez", 2),
    ("boateng", 2),
    ("hummels", 2),
    ("kingsley coman", 2),
    ("pizarro", 1),
    ("mario gomez", 1),
    ("mandzukic", 1),
    ("xabi alonso", 1),
    ("guardiola", 2),
    ("hansi flick", 2),
    ("uli hoeness", 1),
    # Culture (Stadium & Fan Atmosphere)
    ("allianz arena", 3),
    ("suedkurve", 2),
    ("fans", 2),
    ("choreo", 1),
    ("marienplatz", 1),
    ("berni", 1),
    ("general view", 2),
    # Trophies & Celebrations
    ("meisterschale", 2),
    ("dfb pokal", 2),
    ("champions league trophy", 2),
    ("supercup", 2),
    ("lissabon", 1),
    ("wembley", 1),
    ("weissbier", 1),
    ("champions celebration", 1),
    # 2024-26 Moments, Duos, Squad
    ("harry kane", 2),
    ("jamal musiala", 2),
    ("michael olise", 2),
    ("joshua kimmich", 2),
    ("manuel neuer", 2),
    ("jonathan tah", 1),
    ("alphonso davies", 2),
]

GFNG_MEDIA_QUERIES: list[tuple[str, int]] = [
    ("fc bayern munchen", 4),
    ("harry kane bayern", 3),
    ("jamal musiala bayern", 2),
    ("michael olise", 2),
    ("jonathan tah", 2),
    ("alphonso davies", 2),
    ("luis diaz", 2),
    ("joshua kimmich", 2),
    ("manuel neuer", 2),
    ("vincent kompany", 2),
    ("dfb cup bayern", 2),
    ("meisterschale", 1),
    ("franz beckenbauer supercup", 1),
    ("team photograph bayern", 2),
    ("champions league bayern", 3),
    ("robert lewandowski bayern", 1),
    ("thomas muller bayern", 2),
    ("arjen robben", 1),
    ("franck ribery", 1),
    ("beckenbauer", 1),
    ("borussia dortmund fc bayern", 2),
    ("real madrid fc bayern", 2),
    ("paris saint-germain fc bayern", 2),
]

FCBINSIDE_COM_QUERIES: list[tuple[str, int]] = [
    ("beckenbauer", 1),
    ("gerd mueller", 1),
    ("oliver kahn", 1),
    ("philipp lahm", 1),
    ("schweinsteiger", 1),
    ("robben", 1),
    ("ribery", 1),
    ("matthaus", 1),
    ("sepp maier", 1),
    ("breitner", 1),
    ("elber", 1),
    ("lizarazu", 1),
    ("scholl", 1),
    ("makaay", 1),
    ("ballack", 1),
    ("allianz arena", 2),
    ("suedkurve", 1),
    ("meisterschale", 2),
    ("dfb pokal", 1),
    ("celebrates", 2),
    ("harry kane", 2),
    ("jamal musiala", 2),
    ("alphonso davies", 1),
    ("jonathan tah", 1),
]

FCBINSIDE_DE_QUERIES: list[tuple[str, int]] = [
    ("Allianz Arena", 2),
    ("Südkurve", 1),
    ("Choreo", 1),
    ("Meisterschale", 2),
    ("DFB-Pokal", 1),
    ("Champions League", 1),
    ("Harry Kane", 2),
    ("Jamal Musiala", 2),
    ("Bastian Schweinsteiger", 1),
    ("Philipp Lahm", 1),
    ("Arjen Robben", 1),
    ("Franck Ribery", 1),
    ("Oliver Kahn", 1),
    ("Franz Beckenbauer", 1),
    ("Lothar Matthäus", 1),
    ("Gerd Müller", 1),
]

WOMEN_REJECT_TOKENS = (
    "women", "womens", "women's", "frauen", "damen", "google pixel", "google-pixel",
    "lohmann", "zadrazil", "schuller", "schüller", "buhl", "bühl", "oberdorf",
    "stanway", "harder", "magull", "grohs", "gwinn", "caruso", "naschenweng",
    "damnjanovic", "viggosdottir", "eriksson", "dallmann", "kett", "bayern-frauen",
    "munich-women", "feminine", "girls", "juniorinnen",
)

YOUTH_RESERVE_TOKENS = (
    "bayern ii", "bayern-ii", "muenchen-ii", "munchen-ii", "münchen ii",
    "regionalliga", "amateure", "u19", "u17", "u21", "u23", "u-19", "u-17",
    "youth league", "youth-league", "dfb-nachwuchsliga", "junior",
)

NON_BAYERN_CLUB_OR_NT = (
    "world cup", "world-cup", "weltmeisterschaft", "euro 202", "euro-202", "euro_202",
    "nations league", "nations-league", "international friendly",
    "three lions", "vancouver-whitecaps", "whitecaps", "real-salt-lake",
    "england v ", " v england", "germany v ", " v germany", "austria v ", " v austria",
    "france v ", " v france", "netherlands v ", " v netherlands", "spain v ", " v spain",
    "poland v ", " v poland", "canada v ", " v canada", "colombia v ", " v colombia",
    "south korea v", "v south korea", "switzerland v", "croatia v",
    "team usa", "dfB team", "dfb-team",
    "galatasaray-v-tottenham", "tottenham-hotspur-v", "v-tottenham-hotspur",
    "fc-barcelona-v-getafe", "fc-barcelona-v-real", "real-madrid-v-barcelona",
    "borussia-dortmund-v-real-madrid", "newcastle-united-v-sunderland",
    "psv-eindhoven-v-ssc-napoli", "al-nassr", "inter-miami",
    "bundesliga-2026-27", "bundesliga 2026/27", "champions-league-2026-27",
    "champions league 2026/27", "dfb-cup-2026-27", "dfb cup 2026/27",
    "2026/27 match", "saison 2026/2027", "season 2026/27", "hertha-bsc-dfb-cup-2026-27",
)

OFF_PITCH_LOW_DRAMA_TOKENS = (
    "press conference", "press-conference", "pressekonferenz",
    "oktoberfest", "ledernhose", "lederhosen", "paulaner", "weissbierglas",
    "exhibition", "museum", "opening", "attends", "attend ",
    "sits in the stands", "looks on from the stands", "watching from the stands",
    "vip box", "hospital", "airport", "arrives", "arriving",
    "media day", "media-day", "podcast", "youtube", "graphic", "collage",
    "composite", "editors note", "editor's note", "infographic", "previews",
    "unsplash", "football-on-grass", "ggfnsquare", "ggfnwhitesquare",
    "training-session", "training session", "trainingsauftakt", "warming up",
    "warm-up", "laureus", "ballon d'or ceremony", "gala dinner", "golf",
    "basketball", "eishockey", "ice hockey",
)


def strip_html(s: str | None) -> str:
    txt = html.unescape(s or "")
    txt = re.sub(r"<[^>]+>", " ", txt)
    return re.sub(r"\s+", " ", txt).strip()


def fetch_json(url: str) -> tuple[list | dict | None, str]:
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=14) as r:
                raw = r.read().decode("utf-8", "ignore")
                return json.loads(raw), r.headers.get("X-WP-TotalPages", "1")
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                return None, "0"
            time.sleep(0.5 * (attempt + 1))
        except Exception:
            time.sleep(0.6 * (attempt + 1))
    return None, "0"


def canonical_media_key(url: str) -> str:
    path = urllib.parse.urlparse(url).path.rsplit("/", 1)[-1].lower()
    # Strip WP crop/scale suffixes and timestamps to catch cross-site Getty duplicates
    path = re.sub(r"-e\d{10,}", "", path)
    path = re.sub(r"-\d+x\d+(-\d+)?", "", path)
    path = re.sub(r"-scaled(-\d+)?", "", path)
    path = re.sub(r"-\d+\.(jpe?g|png|webp)$", r".\1", path)
    return path


def passes_quality_gate(entry: dict) -> bool:
    url = entry["url"].lower()
    if any(ext in url for ext in (".svg", ".gif", ".mp4", ".pdf")):
        return False
    w = entry.get("width") or 0
    h = entry.get("height") or 0
    if w and h:
        if w < 800 or h < 500:
            return False
        ratio = w / float(h)
        if ratio > 2.3 or ratio < 0.52:
            return False

    hay = " ".join([
        entry.get("url", ""),
        entry.get("slug", ""),
        entry.get("title", ""),
        entry.get("caption", ""),
        entry.get("alt", ""),
    ]).lower()

    if any(tok in hay for tok in WOMEN_REJECT_TOKENS):
        return False
    if any(tok in hay for tok in YOUTH_RESERVE_TOKENS):
        return False
    if any(tok in hay for tok in NON_BAYERN_CLUB_OR_NT):
        return False
    if any(tok in hay for tok in OFF_PITCH_LOW_DRAMA_TOKENS):
        return False

    # Require actual FC Bayern relevance somewhere
    bayern_signals = (
        "bayern", "munchen", "muenchen", "münchen", "allianz", "suedkurve", "südkurve",
        "marienplatz", "meisterschale", "berni", "beckenbauer", "gerd m", "sepp maier",
        "breitner", "rummenigge", "matthaus", "matthäus", "oliver kahn", "lizarazu",
        "elber", "scholl", "makaay", "schweinsteiger", "lahm", "robben", "ribery",
        "ribéry", "heynckes", "hitzfeld", "lewandowski", "alaba", "javi martinez",
        "thiago", "boateng", "hummels", "hoeness", "hoeneß",
    )
    if not any(sig in hay for sig in bayern_signals):
        return False
    return True


def harvest_host(host: str, provider_name: str, queries: list[tuple[str, int]], records: dict[str, dict]) -> None:
    print(f"=== Harvesting {host} ({len(queries)} queries) ===")
    for query, max_pages in queries:
        for page in range(1, max_pages + 1):
            qs = urllib.parse.urlencode({"search": query, "per_page": "50", "page": str(page)})
            url = f"https://{host}/wp-json/wp/v2/media?{qs}"
            data, total_pages = fetch_json(url)
            if not isinstance(data, list) or not data:
                break
            for m in data:
                src = m.get("source_url") or ""
                if not src:
                    continue
                md = m.get("media_details") or {}
                w = md.get("width") or 0
                h = md.get("height") or 0
                tit = strip_html((m.get("title") or {}).get("rendered"))
                cap = strip_html((m.get("caption") or {}).get("rendered"))
                alt = strip_html(m.get("alt_text"))
                slug = (m.get("slug") or "").strip()
                dt = (m.get("date") or "")[:10]

                artist = "Getty Images / Editorial Archive"
                pm = re.search(r"\(Photo by ([^)]+)\)", cap, re.IGNORECASE)
                if pm:
                    artist = pm.group(1).strip()
                elif "imago" in cap.lower() or "imago" in src.lower():
                    artist = "IMAGO / Editorial Archive"

                entry = {
                    "title": f"PRO:{Path(urllib.parse.urlparse(src).path).name}",
                    "thumburl": src,
                    "url": src,
                    "descriptionurl": m.get("link") or f"https://{host}",
                    "provider": provider_name,
                    "artist": artist,
                    "license": "Editorial Match Photography",
                    "date": dt,
                    "width": w,
                    "height": h,
                    "mediaTitle": tit,
                    "caption": cap,
                    "description": cap or alt or tit,
                    "alt": alt,
                    "slug": slug,
                    "queries": [query],
                }
                if not passes_quality_gate(entry):
                    continue

                ckey = canonical_media_key(src)
                if ckey not in records:
                    records[ckey] = entry
                else:
                    # Prefer higher resolution or richer caption
                    existing = records[ckey]
                    if query not in existing["queries"]:
                        existing["queries"].append(query)
                    if len(cap) > len(existing.get("caption") or "") and (w >= (existing.get("width") or 0)):
                        entry["queries"] = existing["queries"]
                        records[ckey] = entry
            if len(data) < 50:
                break
            try:
                if page >= int(total_pages):
                    break
            except Exception:
                pass
            time.sleep(0.12)
        print(f"  [{host}] q='{query:28s}' -> pool={len(records)}")
        time.sleep(0.12)


def main() -> None:
    records: dict[str, dict] = {}
    harvest_host("miasanrot.de", "MiaSanRot / Getty Archive", MIASANROT_QUERIES, records)
    harvest_host("www.getfootballnewsgermany.com", "Get Football News Germany", GFNG_MEDIA_QUERIES, records)
    harvest_host("fcbinside.com", "FCBinside / IMAGO Archive", FCBINSIDE_COM_QUERIES, records)
    harvest_host("fcbinside.de", "FCBinside DE / IMAGO Archive", FCBINSIDE_DE_QUERIES, records)

    items = list(records.values())
    OUT_PATH.write_text(json.dumps(items, ensure_ascii=False, indent=2))
    print(f"\nSaved {len(items)} high-res clean Bayern pro editorial photos to {OUT_PATH}")


if __name__ == "__main__":
    main()
