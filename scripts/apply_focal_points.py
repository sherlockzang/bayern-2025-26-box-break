#!/usr/bin/env python3
from __future__ import annotations
"""
Run macOS Apple Vision face & saliency detection on public/cards/FCB-*.jpg
and write exact CSS object-position (`photoPosition`: "X% Y%") into src/data/cards.json.
"""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CARDS_DIR = ROOT / "public" / "cards"
CARDS_JSON = ROOT / "src" / "data" / "cards.json"
SWIFT_SCRIPT = ROOT / "scripts" / "compute_focal_points.swift"


def compute_css_position(w: int, h: int, cx: float, cy: float, r_card: float = 2.5 / 3.5) -> str:
    r_img = w / max(1, h)
    if r_img > r_card * 1.02:
        k = r_card / r_img
        px = max(0.0, min(1.0, (cx - k / 2.0) / max(1e-6, 1.0 - k)))
        return f"{int(round(px * 100))}% 20%"
    if r_img < r_card * 0.98:
        k = r_img / r_card
        py = max(0.0, min(1.0, (cy - 0.28 * k) / max(1e-6, 1.0 - k)))
        return f"50% {int(round(py * 100))}%"
    return "50% 20%"


def main():
    proc = subprocess.run(
        ["swift", str(SWIFT_SCRIPT), str(CARDS_DIR)],
        capture_output=True,
        text=True,
        check=True,
    )
    items = json.loads(proc.stdout)
    by_file = {it["file"]: it for it in items}

    cards = json.loads(CARDS_JSON.read_text())
    stats = {}
    for c in cards:
        fname = Path(c["photoPath"]).name
        info = by_file.get(fname)
        if not info:
            c["photoPosition"] = "50% 20%"
            continue
        m = info["method"]
        stats[m] = stats.get(m, 0) + 1
        c["photoPosition"] = compute_css_position(info["w"], info["h"], info["cx"], info["cy"])

    CARDS_JSON.write_text(json.dumps(cards, ensure_ascii=False, indent=2))
    print("Applied photoPosition to", len(cards), "cards. Methods:", stats)
    for no in (1, 3, 4, 10, 18, 22, 40, 177):
        if no <= len(cards):
            print(f"  FCB-{no:03d}: {cards[no-1]['photoPosition']}")


if __name__ == "__main__":
    main()
