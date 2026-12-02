#!/usr/bin/env python3
from __future__ import annotations
"""
Fetch real 2025-26 FC Bayern Munich editorial match & player photos from
Get Football News Germany WordPress REST API (2025-07-01 .. 2026-06-30 + Bayern tags).
Outputs scripts/editorial_2526_pool.json.
"""
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

OUT_PATH = Path(__file__).resolve().parent / "editorial_2526_pool.json"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"

SEARCH_TERMS = [
    "Bayern Munich",
    "Harry Kane Bayern",
    "Michael Olise Bayern",
    "Jamal Musiala Bayern",
    "Luis Diaz Bayern",
    "Joshua Kimmich Bayern",
    "Manuel Neuer Bayern",
    "Aleksandar Pavlovic",
    "Leon Goretzka Bayern",
    "Dayot Upamecano Bayern",
    "Jonathan Tah Bayern",
    "Alphonso Davies Bayern",
    "Serge Gnabry Bayern",
    "Konrad Laimer Bayern",
    "Kim Min-jae Bayern",
    "Lennart Karl",
    "Tom Bischof Bayern",
    "Jonas Urbig",
    "Vincent Kompany Bayern",
    "Bayern Munich DFB-Pokal",
    "Bayern Munich Bundesliga champions",
    "Bayern Munich Supercup",
]

EXCLUDED_IMAGE_TOKENS = (
    "england", "germany-v-", "v-germany", "world-cup", "euro-2024", "nations-league",
    "france-v-", "colombia", "senegal", "liverpool", "tottenham", "chelsea",
    "ggfnsquare", "ggfnwhitesquare", "hertha-bsc-dfb-cup-2026-27",
    "bundesliga-2026-27", "champions-league-2026-27",
)

def strip_html(text: str) -> str:
    s = re.sub(r"<[^>]+>", " ", text or "")
    s = re.sub(r"\s+", " ", s).strip()
    return s

def fetch_posts(params: dict) -> list[dict]:
    url = "https://www.getfootballnewsgermany.com/wp-json/wp/v2/posts?" + urllib.parse.urlencode(params)
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            time.sleep(0.7 * (attempt + 1))
    return []

def main():
    by_img = {}

    # 1. Paginate all Bayern-related posts inside 2025-07-01 .. 2026-06-30
    for term in SEARCH_TERMS:
        for page in (1, 2):
            posts = fetch_posts({
                "search": term,
                "after": "2025-07-01T00:00:00",
                "before": "2026-06-30T23:59:59",
                "per_page": "50",
                "page": str(page),
                "_embed": "1",
            })
            if not posts:
                break
            for p in posts:
                fm = (p.get("_embedded", {}).get("wp:featuredmedia") or [{}])[0]
                src = fm.get("source_url")
                if not src:
                    continue
                low_src = src.lower()
                if any(tok in low_src for tok in EXCLUDED_IMAGE_TOKENS):
                    continue
                # Must look like a Bayern photo or match photo
                if "bayern" not in low_src and "kane" not in low_src and "kompany" not in low_src and "musiala" not in low_src and "olise" not in low_src and "neuer" not in low_src and "kimmich" not in low_src:
                    # Check post title too
                    ptitle = strip_html(p.get("title", {}).get("rendered", "")).lower()
                    if "bayern" not in ptitle:
                        continue
                cap = strip_html(fm.get("caption", {}).get("rendered", ""))
                alt = strip_html(fm.get("alt_text", ""))
                ptitle = strip_html(p.get("title", {}).get("rendered", ""))
                if src not in by_img:
                    by_img[src] = {
                        "title": f"GFNG:{Path(urllib.parse.urlparse(src).path).name}",
                        "thumburl": src,
                        "url": src,
                        "descriptionurl": p.get("link", "https://www.getfootballnewsgermany.com"),
                        "provider": "Get Football News Germany",
                        "artist": "Imago / Editorial Archive",
                        "license": "Editorial Match Photography",
                        "date": (p.get("date") or "")[:10],
                        "postTitle": ptitle,
                        "description": cap or alt or ptitle,
                        "searchTerms": [term],
                    }
                else:
                    if term not in by_img[src]["searchTerms"]:
                        by_img[src]["searchTerms"].append(term)
            if len(posts) < 50:
                break
            time.sleep(0.15)
        print(f"Term [{term:34s}] -> total unique Bayern 25-26 photos = {len(by_img)}")
        time.sleep(0.15)

    # Also fetch 2024-07 .. 2025-06 Bayern photos for Kompany's 1st season / Kane Bayern red-kit depth
    for term in ["Harry Kane Bayern", "Michael Olise Bayern", "Jamal Musiala Bayern", "Bayern Munich"]:
        posts = fetch_posts({
            "search": term,
            "after": "2024-08-01T00:00:00",
            "before": "2025-06-30T23:59:59",
            "per_page": "60",
            "_embed": "1",
        })
        for p in posts:
            fm = (p.get("_embedded", {}).get("wp:featuredmedia") or [{}])[0]
            src = fm.get("source_url")
            if not src:
                continue
            low_src = src.lower()
            if any(tok in low_src for tok in EXCLUDED_IMAGE_TOKENS):
                continue
            if "bayern" not in low_src and "kane" not in low_src:
                continue
            cap = strip_html(fm.get("caption", {}).get("rendered", ""))
            alt = strip_html(fm.get("alt_text", ""))
            ptitle = strip_html(p.get("title", {}).get("rendered", ""))
            if src not in by_img:
                by_img[src] = {
                    "title": f"GFNG:{Path(urllib.parse.urlparse(src).path).name}",
                    "thumburl": src,
                    "url": src,
                    "descriptionurl": p.get("link", "https://www.getfootballnewsgermany.com"),
                    "provider": "Get Football News Germany",
                    "artist": "Imago / Editorial Archive",
                    "license": "Editorial Match Photography",
                    "date": (p.get("date") or "")[:10],
                    "postTitle": ptitle,
                    "description": cap or alt or ptitle,
                    "searchTerms": [term],
                }
        time.sleep(0.15)

    OUT_PATH.write_text(json.dumps(list(by_img.values()), ensure_ascii=False, indent=2))
    print(f"Saved {len(by_img)} editorial Bayern photos to {OUT_PATH}")

if __name__ == "__main__":
    main()
