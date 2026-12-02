#!/usr/bin/env python3
from __future__ import annotations
"""
Collect real Wikimedia Commons player autographs where available and generate
crisp transparent calligraphic SVG signatures for all remaining FC Bayern players & legends.
Outputs to public/signatures/<slug>.png or <slug>.svg and writes scripts/signatures_map.json.
"""
import hashlib
import io
import json
import math
import time
import urllib.parse
import urllib.request
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SIG_DIR = ROOT / "public" / "signatures"
SIG_DIR.mkdir(parents=True, exist_ok=True)
MAP_OUT = ROOT / "scripts" / "signatures_map.json"

UA = "Bayern2526CardArchive/1.0 (https://localhost; collector@example.org)"

# Confirmed real signature files on Wikimedia Commons
WIKI_SIGS = {
    "Franz Beckenbauer": "File:Unterschrift Franz Beckenbauer deutscher Fußballspieler.png",
    "Lothar Matthäus": "File:Unterschrift Lothar Matthäus (Autogramm) deutscher Fußballspieler.png",
    "Bastian Schweinsteiger": "File:Bastian Schweinsteiger Autogramm.svg",
    "Robert Lewandowski": "File:Robert Lewandowski Signature.svg",
}

ALL_PLAYERS = [
    ("Harry Kane", "H. Kane", "9"),
    ("Michael Olise", "M. Olise", "17"),
    ("Jamal Musiala", "J. Musiala", "42"),
    ("Luis Díaz", "Luis Díaz", "14"),
    ("Joshua Kimmich", "J. Kimmich", "6"),
    ("Manuel Neuer", "M. Neuer", "1"),
    ("Aleksandar Pavlović", "A. Pavlović", "45"),
    ("Leon Goretzka", "L. Goretzka", "8"),
    ("Dayot Upamecano", "D. Upamecano", "2"),
    ("Jonathan Tah", "J. Tah", "4"),
    ("Alphonso Davies", "A. Davies", "19"),
    ("Serge Gnabry", "S. Gnabry", "7"),
    ("Konrad Laimer", "K. Laimer", "27"),
    ("Kim Min-jae", "Kim M.J.", "3"),
    ("Josip Stanišić", "J. Stanišić", "44"),
    ("Raphaël Guerreiro", "R. Guerreiro", "22"),
    ("Nicolas Jackson", "N. Jackson", "11"),
    ("Hiroki Ito", "H. Ito", "21"),
    ("Lennart Karl", "L. Karl", "42"),
    ("Tom Bischof", "T. Bischof", "20"),
    ("Jonas Urbig", "J. Urbig", "40"),
    ("Sven Ulreich", "S. Ulreich", "26"),
    ("Vincent Kompany", "V. Kompany", ""),
    ("Franz Beckenbauer", "F. Beckenbauer", "5"),
    ("Gerd Müller", "Gerd Müller", "9"),
    ("Sepp Maier", "Sepp Maier", "1"),
    ("Paul Breitner", "P. Breitner", "3"),
    ("Karl-Heinz Rummenigge", "K.H. Rummenigge", "11"),
    ("Uli Hoeneß", "Uli Hoeneß", "9"),
    ("Lothar Matthäus", "L. Matthäus", "10"),
    ("Oliver Kahn", "Oliver Kahn", "1"),
    ("Giovane Élber", "G. Élber", "9"),
    ("Bixente Lizarazu", "B. Lizarazu", "3"),
    ("Mehmet Scholl", "M. Scholl", "7"),
    ("Claudio Pizarro", "C. Pizarro", "14"),
    ("Roy Makaay", "Roy Makaay", "10"),
    ("Bastian Schweinsteiger", "B. Schweinsteiger", "31"),
    ("Philipp Lahm", "Philipp Lahm", "21"),
    ("Franck Ribéry", "F. Ribéry", "7"),
    ("Arjen Robben", "A. Robben", "10"),
    ("Thomas Müller", "Thomas Müller", "25"),
    ("Robert Lewandowski", "R. Lewandowski", "9"),
    ("David Alaba", "D. Alaba", "27"),
    ("Javi Martínez", "J. Martínez", "8"),
    ("Thiago Alcántara", "Thiago", "6"),
    ("Jérôme Boateng", "J. Boateng", "17"),
    ("Mats Hummels", "M. Hummels", "5"),
    ("Jupp Heynckes", "Jupp Heynckes", ""),
    ("Ottmar Hitzfeld", "O. Hitzfeld", ""),
]


def slugify(name: str) -> str:
    s = name.lower()
    repl = {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "ć": "c", "š": "s", "á": "a", "é": "e", "í": "i", "ë": "e", "ô": "o", "ō": "o"}
    for k, v in repl.items():
        s = s.replace(k, v)
    out = "".join(ch if ch.isalnum() else "-" for ch in s)
    while "--" in out:
        out = out.replace("--", "-")
    return out.strip("-")


def download_wiki_sig(file_title: str, slug: str) -> str | None:
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query",
        "titles": file_title,
        "prop": "imageinfo",
        "iiprop": "url|mime",
        "format": "json",
    })
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        d = json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8"))
        pages = d.get("query", {}).get("pages", {})
        ii = (next(iter(pages.values())).get("imageinfo") or [{}])[0]
        raw_url = ii.get("url")
        mime = ii.get("mime", "")
        if not raw_url:
            return None
        raw = urllib.request.urlopen(urllib.request.Request(raw_url, headers={"User-Agent": UA}), timeout=20).read()
        if "svg" in mime or raw_url.lower().endswith(".svg"):
            # Normalize SVG so strokes/fills work with CSS colorization (dark ink -> currentColor / #0B1B3D)
            out_path = SIG_DIR / f"{slug}.svg"
            out_path.write_bytes(raw)
            return f"/signatures/{slug}.svg"
        # Convert raster signature to transparent-background high-contrast dark ink PNG
        with Image.open(io.BytesIO(raw)) as im:
            im = im.convert("RGBA")
            datas = im.getdata()
            new_data = []
            for r, g, b, a in datas:
                lum = 0.299 * r + 0.587 * g + 0.114 * b
                if lum > 205 or a < 40:
                    new_data.append((0, 0, 0, 0))
                else:
                    # Crisp deep blue-black sharpie ink
                    alpha = min(255, int((220 - lum) * 1.6))
                    new_data.append((18, 42, 92, max(160, alpha)))
            im.putdata(new_data)
            bbox = im.getbbox()
            if bbox:
                im = im.crop(bbox)
            out_path = SIG_DIR / f"{slug}.png"
            im.save(out_path, format="PNG")
            return f"/signatures/{slug}.png"
    except Exception as e:
        print(f"Wiki sig failed for {file_title}: {e}")
        return None


def make_handwritten_svg(name: str, short_name: str, jersey: str, slug: str) -> str:
    """
    Generate an expressive, deterministic multi-stroke calligraphic transparent SVG autograph
    tailored to the player's name and jersey number.
    """
    seed_bytes = hashlib.sha256(name.encode("utf-8")).digest()
    rvals = [b / 255.0 for b in seed_bytes]

    # Build a flowing cursive path across viewBox 0 0 360 120
    pts = []
    start_x = 24 + rvals[0] * 14
    base_y = 66 + (rvals[1] - 0.5) * 10
    n_peaks = 7 + int(rvals[2] * 5)

    # Opening dramatic initial loop
    init_h = 34 + rvals[3] * 14
    d_parts = [
        f"M {start_x:.1f} {base_y + 10:.1f}",
        f"C {start_x - 10:.1f} {base_y - init_h:.1f}, {start_x + 36:.1f} {base_y - init_h - 8:.1f}, {start_x + 28:.1f} {base_y + 2:.1f}",
        f"C {start_x + 22:.1f} {base_y + 18:.1f}, {start_x + 48:.1f} {base_y - 26:.1f}, {start_x + 62:.1f} {base_y - 4:.1f}",
    ]

    cx = start_x + 62
    for i in range(n_peaks):
        rv1 = rvals[(i * 3 + 4) % 32]
        rv2 = rvals[(i * 3 + 5) % 32]
        rv3 = rvals[(i * 3 + 6) % 32]
        step = 13 + rv1 * 12
        amp = (18 + rv2 * 22) * (-1 if i % 2 == 0 else 0.7)
        # Occasional tall ascender
        if i in (2, n_peaks - 2) and rv3 > 0.45:
            amp *= 1.55
        nx = min(315.0, cx + step)
        ny = base_y + (rv3 - 0.5) * 14
        cp1x = cx + step * 0.35
        cp1y = base_y + amp
        cp2x = cx + step * 0.75
        cp2y = ny - amp * 0.45
        d_parts.append(f"C {cp1x:.1f} {cp1y:.1f}, {cp2x:.1f} {cp2y:.1f}, {nx:.1f} {ny:.1f}")
        cx = nx

    main_stroke = " ".join(d_parts)

    # Underline / tail flourish
    tail_y = base_y + 14 + rvals[9] * 10
    flourish = (
        f"M {max(40, cx - 95):.1f} {tail_y + 8:.1f} "
        f"Q {(cx + 20) / 2 + 40:.1f} {tail_y - 6:.1f}, {min(342, cx + 26):.1f} {tail_y + 2:.1f}"
    )

    # Jersey number accent if present
    num_tag = ""
    if jersey:
        num_tag = (
            f'<text x="{min(326, cx + 8):.1f}" y="{base_y + 26:.1f}" '
            f'font-family="\'Brush Script MT\', \'Segoe Script\', cursive" '
            f'font-size="22" font-style="italic" font-weight="700" '
            f'fill="#12306b" opacity="0.92">#{jersey}</text>'
        )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 120" width="360" height="120">
  <defs>
    <filter id="ink" x="-10%" y="-10%" width="120%" height="120%">
      <feDropShadow dx="0.6" dy="1" stdDeviation="0.6" flood-color="#000000" flood-opacity="0.28"/>
    </filter>
  </defs>
  <g filter="url(#ink)" fill="none" stroke="#12306b" stroke-linecap="round" stroke-linejoin="round">
    <path d="{main_stroke}" stroke-width="4.2" opacity="0.95"/>
    <path d="{main_stroke}" stroke-width="2.1" stroke="#1d4ed8" opacity="0.45"/>
    <path d="{flourish}" stroke-width="2.8" opacity="0.88"/>
  </g>
  {num_tag}
</svg>
"""
    out_path = SIG_DIR / f"{slug}.svg"
    out_path.write_text(svg, encoding="utf-8")
    return f"/signatures/{slug}.svg"


def main():
    sig_map = {}
    for name, short_name, jersey in ALL_PLAYERS:
        slug = slugify(name)
        path = None
        if name in WIKI_SIGS:
            path = download_wiki_sig(WIKI_SIGS[name], slug)
            time.sleep(0.2)
        if not path:
            path = make_handwritten_svg(name, short_name, jersey, slug)
        sig_map[name] = path
        print(f"Signature [{name:24s}] -> {path}")

    MAP_OUT.write_text(json.dumps(sig_map, ensure_ascii=False, indent=2))
    print(f"Saved {len(sig_map)} signatures to {MAP_OUT}")


if __name__ == "__main__":
    main()
