#!/usr/bin/env python3
from __future__ import annotations
"""
Verify integrity of the 280-card FC Bayern 2025-26 catalog:
- Exactly 280 cards, cardNo 1..280 with no gaps or duplicates
- Every local photo exists, opens cleanly via Pillow, >= 300x220, > 8KB
- Zero SHA-256 duplicates and zero near-identical perceptual dHash collisions
- Required metadata fields populated per series & photoSource complete
"""
import hashlib
import json
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
CARDS_JSON = ROOT / "src" / "data" / "cards.json"
PUBLIC_DIR = ROOT / "public"

def dhash(img: Image.Image, hash_size: int = 8) -> int:
    gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(gray.getdata())
    diff = []
    for row in range(hash_size):
        row_start = row * (hash_size + 1)
        for col in range(hash_size):
            diff.append(pixels[row_start + col] > pixels[row_start + col + 1])
    val = 0
    for i, bit in enumerate(diff):
        if bit:
            val |= 1 << i
    return val

def center_dhash(img: Image.Image, margin: float = 0.15) -> int:
    w, h = img.size
    box = (int(w * margin), int(h * margin), int(w * (1.0 - margin)), int(h * (1.0 - margin)))
    if box[2] - box[0] < 100 or box[3] - box[1] < 100:
        return dhash(img)
    return dhash(img.crop(box))


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")

def main() -> int:
    if not CARDS_JSON.exists():
        print(f"ERROR: {CARDS_JSON} not found")
        return 1

    cards = json.loads(CARDS_JSON.read_text())
    errors = []

    if len(cards) != 280:
        errors.append(f"Expected 280 cards, found {len(cards)}")

    nos = [c.get("cardNo") for c in cards]
    if sorted(nos) != list(range(1, 281)):
        errors.append("cardNo does not cover 1..280 cleanly")

    series_counts = {}
    sha_seen = {}
    dhashes = []

    for c in cards:
        no = c["cardNo"]
        s = c.get("series")
        series_counts[s] = series_counts.get(s, 0) + 1

        for req in ("code", "title", "subtitle", "subject", "description", "photoPath", "photoSource"):
            if not c.get(req):
                errors.append(f"Card #{no}: missing {req}")

        ps = c.get("photoSource", {})
        for req_ps in ("provider", "credit", "sourceUrl", "originPage", "licenseOrNote"):
            if not ps.get(req_ps):
                errors.append(f"Card #{no}: missing photoSource.{req_ps}")

        if s == "squad":
            ps_hay = f"{ps.get('sourceUrl', '')} {ps.get('licenseOrNote', '')}".lower()
            for bad_kit in ("england", "world-cup", "world_cup", "tottenham", "colombia", "senegal", "nations-league"):
                if bad_kit in ps_hay:
                    errors.append(f"Card #{no}: off-kit squad source ({bad_kit})")
            if "chelsea" in ps_hay and "bayern" not in ps_hay:
                errors.append(f"Card #{no}: off-kit squad source (chelsea)")

        if s == "moments":
            mm = c.get("matchMeta") or {}
            for k in ("date", "competition", "opponent", "score", "event"):
                if not mm.get(k):
                    errors.append(f"Card #{no}: missing matchMeta.{k}")
        elif s == "legends":
            lm = c.get("legendMeta") or {}
            for k in ("era", "position", "honors"):
                if not lm.get(k):
                    errors.append(f"Card #{no}: missing legendMeta.{k}")
        elif s == "trophies":
            tm = c.get("trophyMeta") or {}
            for k in ("competition", "season", "liftDate", "venue"):
                if not tm.get(k):
                    errors.append(f"Card #{no}: missing trophyMeta.{k}")
            if 1 not in (c.get("numberedTiers") or []):
                errors.append(f"Card #{no}: trophy card missing 1/1 tier")

        rel = c["photoPath"].lstrip("/")
        img_path = PUBLIC_DIR / rel
        if not img_path.exists():
            errors.append(f"Card #{no}: image file missing at {img_path}")
            continue
        if img_path.stat().st_size < 8192:
            errors.append(f"Card #{no}: image suspiciously small ({img_path.stat().st_size} bytes)")
            continue

        raw = img_path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest in sha_seen:
            errors.append(f"Card #{no}: duplicate SHA-256 with card #{sha_seen[digest]}")
        else:
            sha_seen[digest] = no

        try:
            with Image.open(img_path) as im:
                w, h = im.size
                if w < 300 or h < 220:
                    errors.append(f"Card #{no}: image dimensions too small ({w}x{h})")
                dh = dhash(im)
                cdh12 = center_dhash(im, 0.12)
                cdh22 = center_dhash(im, 0.22)
                for prev_no, prev_dh, prev_c12, prev_c22 in dhashes:
                    min_dh = min(
                        hamming(dh, prev_dh),
                        hamming(cdh12, prev_c12),
                        hamming(cdh12, prev_dh),
                        hamming(dh, prev_c12),
                        hamming(cdh22, prev_dh),
                        hamming(dh, prev_c22),
                    )
                    if min_dh <= 8:
                        errors.append(f"Card #{no}: perceptual hash too close to #{prev_no} (min_dh={min_dh})")
                        break
                dhashes.append((no, dh, cdh12, cdh22))
        except Exception as e:
            errors.append(f"Card #{no}: PIL open error {e}")

    print("Series counts:", series_counts)
    print(f"Verified {len(cards)} cards, {len(sha_seen)} unique image hashes.")

    if errors:
        print(f"FAILED with {len(errors)} error(s):")
        for e in errors[:40]:
            print("  -", e)
        return 1

    print("ALL 280 CATALOG CHECKS PASSED!")
    return 0

if __name__ == "__main__":
    sys.exit(main())
