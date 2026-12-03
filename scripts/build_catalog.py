#!/usr/bin/env python3
from __future__ import annotations
"""
Build the complete 280-card FC Bayern Munich 2025-26 Team Box catalog:
  - 001..120 (120): squad      (当季球员)
  - 121..170 ( 50): moments    (比赛纪念)
  - 171..200 ( 30): duos_team  (双人卡与队卡)
  - 201..240 ( 40): legends    (拜仁名宿)
  - 241..258 ( 18): culture    (俱乐部文化)
  - 259..280 ( 22): trophies   (冠军捧杯)

Downloads real photographs locally into public/cards/FCB-001.jpg .. FCB-280.jpg,
resizes them cleanly with Pillow, enforces zero SHA-256 or dHash duplicates,
and emits src/data/cards.json.
"""
import hashlib
import html
import io
import json
import re
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
CACHE_DIR = SCRIPTS / ".img_cache"
CARDS_OUT_DIR = ROOT / "public" / "cards"
CARDS_JSON = ROOT / "src" / "data" / "cards.json"

UA_WIKI = "Bayern2526CardArchive/1.0 (https://localhost; collector@example.org)"
UA_WEB = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"

CACHE_DIR.mkdir(parents=True, exist_ok=True)
CARDS_OUT_DIR.mkdir(parents=True, exist_ok=True)


def dhash(img: Image.Image, hash_size: int = 8) -> int:
    gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(gray.getdata())
    val = 0
    bit_idx = 0
    for row in range(hash_size):
        row_start = row * (hash_size + 1)
        for col in range(hash_size):
            if pixels[row_start + col] > pixels[row_start + col + 1]:
                val |= 1 << bit_idx
            bit_idx += 1
    return val


def ahash(img: Image.Image, hash_size: int = 8) -> int:
    gray = img.convert("L").resize((hash_size, hash_size), Image.Resampling.LANCZOS)
    pixels = list(gray.getdata())
    avg = sum(pixels) / len(pixels)
    val = 0
    for idx, px in enumerate(pixels):
        if px >= avg:
            val |= 1 << idx
    return val


def center_dhash(img: Image.Image, margin: float = 0.15) -> int:
    w, h = img.size
    box = (int(w * margin), int(h * margin), int(w * (1.0 - margin)), int(h * (1.0 - margin)))
    if box[2] - box[0] < 100 or box[3] - box[1] < 100:
        return dhash(img)
    return dhash(img.crop(box))


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def load_json(name: str):
    p = SCRIPTS / name
    return json.loads(p.read_text()) if p.exists() else {}


def build_global_index():
    """Index all discovered Wikimedia items by title for lookup."""
    by_title = {}
    for fn in ["commons_pool.json", "commons_extra_pool.json"]:
        for it in load_json(fn):
            by_title.setdefault(it["title"], it)
    for fn in ["exact_subject_pool_v2.json", "match_cat_pool.json", "culture_trophy_pool.json", "bayern_trophies_pool.json", "extra_trophies_culture.json", "training_culture_pool.json"]:
        d = load_json(fn)
        if isinstance(d, dict):
            for arr in d.values():
                for it in arr:
                    by_title.setdefault(it["title"], it)
    return by_title


def cache_key_for_url(url: str) -> str:
    return hashlib.sha1(url.encode("utf-8")).hexdigest() + ".jpg"


def fetch_and_process_image(url: str) -> tuple[bytes, int, int, int, int] | None:
    """Download image (with local cache + polite retry), convert to crisp RGB JPEG <= 800px, return (bytes, dh, cdh12, cdh22, ah)."""
    ck = CACHE_DIR / cache_key_for_url(url)
    raw = None
    if ck.exists() and ck.stat().st_size > 8192:
        raw = ck.read_bytes()
    else:
        headers = {"User-Agent": UA_WIKI if "wikimedia.org" in url else UA_WEB}
        for attempt in range(5):
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=25) as r:
                    raw = r.read()
                if len(raw) > 4096:
                    ck.write_bytes(raw)
                    break
            except Exception as e:
                wait = 1.2 * (attempt + 1)
                if "429" in str(e):
                    wait = 4.0 * (attempt + 1)
                time.sleep(wait)
        if not raw:
            return None

    try:
        with Image.open(io.BytesIO(raw)) as im:
            im = im.convert("RGB")
            w, h = im.size
            if w < 300 or h < 220:
                return None
            max_side = 800
            if max(w, h) > max_side:
                if w >= h:
                    nh = max(240, int(h * max_side / w))
                    im = im.resize((max_side, nh), Image.Resampling.LANCZOS)
                else:
                    nw = int(w * max_side / h)
                    if nw < 300:
                        return None
                    im = im.resize((nw, max_side), Image.Resampling.LANCZOS)
            rw, rh = im.size
            if rw < 300 or rh < 220:
                return None
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=84, optimize=True)
            jpg_bytes = buf.getvalue()
            if len(jpg_bytes) < 8192:
                return None
            return jpg_bytes, dhash(im), center_dhash(im, 0.12), center_dhash(im, 0.22), ahash(im)
    except Exception:
        return None


def clean_text(s: str | None) -> str:
    return re.sub(r"\s+", " ", html.unescape(s or "")).strip()


def norm_ascii(s: str | None) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", clean_text(s)) if not unicodedata.combining(c)
    ).lower()


def make_source(item: dict, note_override: str | None = None) -> dict:
    title = item.get("title", "")
    desc_url = item.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(title)}"
    src_url = item.get("url") or item.get("thumburl")
    artist = clean_text(item.get("artist") or "Wikimedia Commons contributor")
    lic = clean_text(item.get("license") or "CC BY-SA")
    return {
        "provider": item.get("provider", "Wikimedia Commons"),
        "credit": artist,
        "sourceUrl": src_url,
        "originPage": desc_url,
        "licenseOrNote": note_override or f"{lic} · {title}",
    }


EXCLUDED_MEDIA_FRAGMENTS = (
    # Non-football / off-subject Wikimedia items
    "blue rs4 sedan",
    "scholl cl medal",
    "weihnachtskrippe",
    "file:bixente lizarazu.jpg",
    "bixente lizarazu (cropped)",
    "franck ribéry und bastian schweinsteiger 2632",
    "arjen robben mats hummels training 2018-05-08 fc bayern muenchen-1.jpg",
    "philipp lahm training 2016-11 fc bayern muenchen-10",
    "philipp lahm training 2016-11 fc bayern muenchen-1.jpg",
    "vfl wolfsburg stp 2680",
    "2025-01-06 testspiel) 18.jpg",
    "2025-01-06 testspiel) 20.jpg",
    # Empty COVID stadium parking lots / opponent-only / non-player Wikimedia frames
    "unter besonderen bedingungen",
    "1296937",
    "1296941",
    "1296945",
    "2026-01-06 testspiel) 01.jpg",
    "2026-01-06 testspiel) 09.jpg",
    "2025-01-06 testspiel) 03.jpg",
    "2026-01-06 testspiel) 32.jpg",
    "2026-01-06 testspiel) 47.jpg",
    "camp nou, fc barcelona - fc bayern munich, 2013 - 03",
    "allianz arena 05082008",
    "fußball arena musée munich",
    "1dx 3150",
    "1dx 3157",
    "1dx 3193",
    "1dx 3195",
    "1dx 3321",
    # Awkward / injury / crying / ref / mascot-blocked / duplicate GFNG shots
    "paris-saint-germain-v-fc-bayern-munchen-uefa-champions-league-2025-26-league-phase-md4-scaled.jpg",
    "fc-bayern-munchen-v-1-fc-union-berlin-bundesliga-1-5-scaled-e1778052320148.jpg",
    "hertha-bsc-dfb-cup-2026-27-round-of-16",
    "paris-saint-germain-v-fc-bayern-munchen-uefa-champions-league-2025-26-league-phase-md4-3-scaled.jpg",
    "bayer-04-leverkusen-v-fc-bayern-munchen-bundesliga-3-3-scaled.jpg",
    "bayer-04-leverkusen-v-fc-bayern-munchen-bundesliga-23-scaled.jpg",
    "fc-bayern-munchen-v-paris-saint-germain-uefa-champions-league-2025-26-semi-final-second-leg-1-scaled-e1778136663192.jpg",
    "fc-bayern-munchen-v-hamburger-sv-bundesliga-4-scaled.jpg",
    "atalanta-bc-v-fc-bayern-munchen-uefa-champions-league-2025-26-round-of-16-first-leg-1-1-scaled.jpg",
    "fc-bayern-munchen-v-eintracht-frankfurt-bundesliga-15.jpg",
    "fc-bayern-munchen-v-bayer-04-leverkusen-bundesliga-2-4-scaled.jpg",
    "fc-bayern-munchen-training-session-and-press-conference-uefa-champions-league-2025-26-semi-final-first-leg-scaled.jpg",
    # Remaining v2 visual audit exclusions
    "paris-saint-germain-v-fc-bayern-munchen-uefa-champions-league-2025-26-league-phase-md4-1-scaled.jpg",
    "atalanta-bc-v-fc-bayern-munchen-uefa-champions-league-2025-26-round-of-16-first-leg-2-scaled.jpg",
    "1-fc-heidenheim-1846-v-fc-bayern-munchen-bundesliga-7-scaled.jpg",
    "2026-01-06 testspiel) 35.jpg",
    "uefa-champions-league-2025-26-semi-final-previews-scaled.jpg",
    "2026-01-06 testspiel) 08.jpg",
    "2026-01-06 testspiel) 15.jpg",
    "2025-01-06 testspiel) 02.jpg",
    "1296957",
    "stp 2528",
    "2012-05-19 finale01",
    "stp 2581",
    "16-04-11-pressekonferenz ard und zdf",
    "philipp lahm training 2016-11 fc bayern muenchen-11",
    "philipp lahm training 2016-11 fc bayern muenchen-12",
    "philipp lahm training 2016-11 fc bayern muenchen-2.jpg",
    "philipp lahm training 2016-11 fc bayern muenchen-3.jpg",
    "philipp lahm training 2016-11 fc bayern muenchen-4.jpg",
    "philipp lahm training 2016-11 fc bayern muenchen-5.jpg",
    "philipp lahm training 2016-11 fc bayern muenchen-6.jpg",
    "philipp lahm training 2016-11 fc bayern muenchen-7.jpg",
    "philipp lahm training 2016-11 fc bayern muenchen-8.jpg",
    "philipp lahm training 2016-11 fc bayern muenchen-9.jpg",
    "ak8i1645",
    "arjen robben sandro wagner training 2018-10-09",
    "2025-01-06 testspiel) 58.jpg",
    "jerome boateng training 2017-03 fc bayern muenchen-1.jpg",
    "2016-05-15 vidal - robben 2601",
    "1dx 3208",
    "ank kumar",
    "allianz arena stadium 01.jpg",
    "allianz arena stadium 15.jpg",
    # Remaining v3 visual audit exclusions
    "-previews-scaled.jpg",
    "2026-01-06 testspiel) 02.jpg",
    "2026-01-06 testspiel) 11.jpg",
    "2025-01-06 testspiel) 112.jpg",
    "1296965",
    "stp 2571",
    "2012-05-19 finale02",
    "2025-01-06 testspiel) 106.jpg",
    "stp 2617",
    "penalty kick lahm cech",
    "2025-01-06 testspiel) 19.jpg",
    "2025-01-06 testspiel) 75.jpg",
    "justyna lewańska",
    "1dx 3258",
    "dfl ligapokal 02.jpg",
    "1dx 3375",
    "1dx 3376",
    "1dx 3377",
    "1dx 3378",
    "stp 2645",
    # Redundant warmup / mismatched / crowd-only shots
    "1dx 3161 by stepro-2.jpg",
    "1dx 3161 by stepro.jpg",
    "stp 2591",
    "stp 2620",
)


def is_excluded_media(item: dict) -> bool:
    t = item.get("title", "").lower()
    u = (item.get("url") or item.get("thumburl") or "").lower()
    for frag in EXCLUDED_MEDIA_FRAGMENTS:
        if frag in t or frag in u:
            return True
    return False


def is_clean_photo(item: dict, allow_opponents: bool = False, bayern_squad_only: bool = False) -> bool:
    if is_excluded_media(item):
        return False
    t = item.get("title", "").lower()
    d = (item.get("description") or "").lower()
    pt = (item.get("postTitle") or "").lower()
    u = (item.get("url") or "").lower()
    cats = " ".join(item.get("categories") or []).lower()
    hay = f"{t} {d} {pt} {u} {cats}"
    bad_words = [
        "logo", "flag", "map", "diagram", "autograph", "signature", "plaque",
        "stamp", "shirt", "jersey", "kit", "statue", "denkmal", "grab", "grave",
        "tomb", "memorial", "basketball", "euroleague", "schach", "chess",
        "lufthansa", "airbus", "frau", "women", "damen", "u17", "u19", "u16",
        "juniorinnen", "eishockey", "porsche", "bvb-fans",
        "hamburg", "hsv", "manchester city", "liverpool", "anfield",
        "book", "lesung", "buchmesse", "actor", "politician", "golf", "weihnachtsmarkt",
    ]
    if not allow_opponents:
        bad_words.extend(["dortmund", "borussia dortmund", "leverkusen", "stuttgart", "barcelona"])
    for bw in bad_words:
        if bw in t or bw in d:
            return False
    if "film actor" in cats or "politician" in cats:
        return False

    if bayern_squad_only:
        off_kit_tokens = [
            "england", "three lions", "world cup", "world-cup", "uefa euro", "euro 202", "euro_202",
            "nations league", "tottenham", "spurs", "chelsea", "fulham", "crystal palace", "crystal_palace",
            "ajax", "colombia", "senegal", "france ", "u21", "u20", "1. fc heidenheim",
            "2016-", "2017-", "2018-", "2019-", "2020-", "2021-",
        ]
        for tok in off_kit_tokens:
            if tok in hay:
                return False
        if item.get("provider") != "Get Football News Germany":
            if not any(bk in hay for bk in ("bayern", "münchen", "muenchen", "salzburg", "säbener", "allianz")):
                return False
    return True


def prioritize_bayern_photos(items: list[dict]) -> list[dict]:
    def score(it):
        t = it.get("title", "").lower()
        d = (it.get("description") or "").lower()
        cats = " ".join(it.get("categories") or []).lower()
        prov = it.get("provider", "")
        dt = it.get("date", "")
        s = 0
        if prov == "Get Football News Germany":
            if "2025-07-01" <= dt <= "2026-06-30":
                s += 220
            elif "2024-08-01" <= dt < "2025-07-01":
                s += 155
            else:
                s += 95
        if "2026-01-06" in t:
            s += 110
        elif "2025-01-06" in t:
            s += 90
        elif "2026" in t or "2026" in cats:
            s += 75
        elif "2025" in t or "2025" in cats:
            s += 65
        if "bayern" in t or "bayern" in d or "bayern" in cats:
            s += 40
        if "cropped" in t:
            s -= 35
        if "training" in t:
            s += 15
        if "2022-07-30" in t or "2021-11-23" in t or "2022-02-16" in t:
            s += 25
        return -s
    return sorted(items, key=score)


def normalize_media_key(title: str) -> str:
    s = re.sub(r"\s*\(cropped[^)]*\)", "", title, flags=re.IGNORECASE)
    return s.strip().lower()


def event_stem_for_url(url: str) -> str:
    if "getfootballnewsgermany.com" not in url:
        return ""
    name = urllib.parse.urlparse(url).path.rsplit("/", 1)[-1].lower()
    name = re.sub(r"-e\d{10,}", "", name)
    name = re.sub(r"(-\d+)*-scaled\.jpg$", "", name)
    name = re.sub(r"\.jpg$", "", name)
    return name


class CatalogBuilder:
    def __init__(self):
        self.used_titles = set()
        self.used_norm_titles = set()
        self.used_urls = set()
        self.used_sha = set()
        self.used_hashes = []
        self.cards = []
        self.next_no = 1

    def try_add_card(
        self,
        item: dict,
        series: str,
        title: str,
        subtitle: str,
        subject: str,
        description: str,
        available_parallels: list[str],
        numbered_tiers: list[int],
        base_weight: float = 1.0,
        jersey_no: int | None = None,
        position: str | None = None,
        players: list[str] | None = None,
        match_meta: dict | None = None,
        legend_meta: dict | None = None,
        trophy_meta: dict | None = None,
        note_override: str | None = None,
        supports_auto: bool = False,
        supports_relic: bool = False,
        signature_path: str | None = None,
        relic_style: str = "home_red",
    ) -> bool:
        if is_excluded_media(item):
            return False
        tkey = item.get("title", "")
        nkey = normalize_media_key(tkey)
        if tkey in self.used_titles or (nkey and nkey in self.used_norm_titles):
            return False

        url = item.get("thumburl") or item.get("url")
        if not url or url in self.used_urls:
            return False

        res = fetch_and_process_image(url)
        if not res:
            return False
        jpg_bytes, dh, cdh12, cdh22, ah = res
        stem = event_stem_for_url(url)

        sha = hashlib.sha256(jpg_bytes).hexdigest()
        if sha in self.used_sha:
            return False
        for prev_dh, prev_c12, prev_c22, prev_ah, prev_stem in self.used_hashes:
            min_dh = min(
                hamming(dh, prev_dh),
                hamming(cdh12, prev_c12),
                hamming(cdh12, prev_dh),
                hamming(dh, prev_c12),
                hamming(cdh22, prev_dh),
                hamming(dh, prev_c22),
            )
            ah_d = hamming(ah, prev_ah)
            if min_dh <= 9 or (min_dh <= 13 and ah_d <= 8) or (stem and stem == prev_stem and min_dh <= 15):
                return False

        no = self.next_no
        code = f"FCB-{no:03d}"
        out_file = CARDS_OUT_DIR / f"{code}.jpg"
        out_file.write_bytes(jpg_bytes)

        self.used_titles.add(tkey)
        if nkey:
            self.used_norm_titles.add(nkey)
        self.used_urls.add(url)
        self.used_sha.add(sha)
        self.used_hashes.append((dh, cdh12, cdh22, ah, stem))
        self.next_no += 1

        card = {
            "cardNo": no,
            "code": code,
            "series": series,
            "title": title,
            "subtitle": subtitle,
            "subject": subject,
            "description": description,
            "photoPath": f"/cards/{code}.jpg",
            "photoSource": make_source(item, note_override),
            "isSpecialTheme": series != "squad",
            "availableParallels": available_parallels,
            "numberedTiers": numbered_tiers,
            "baseWeight": base_weight,
            "supportsAuto": supports_auto,
            "supportsRelic": supports_relic,
            "relicStyle": relic_style,
        }
        if signature_path:
            card["signaturePath"] = signature_path
        if jersey_no is not None:
            card["jerseyNo"] = jersey_no
        if position:
            card["position"] = position
        if players:
            card["players"] = players
        if match_meta:
            card["matchMeta"] = match_meta
        if legend_meta:
            card["legendMeta"] = legend_meta
        if trophy_meta:
            card["trophyMeta"] = trophy_meta

        self.cards.append(card)
        return True


def main():
    subj_pool = load_json("exact_subject_pool_v2.json")
    match_pool = load_json("match_cat_pool.json")
    salzburg_cats = load_json("salzburg_cats.json")
    culture_trophy = load_json("culture_trophy_pool.json")
    bayern_trophies = load_json("bayern_trophies_pool.json")
    extra_tc = load_json("extra_trophies_culture.json")
    training_pool = load_json("training_culture_pool.json")
    gfng_pool = load_json("editorial_2526_pool.json")
    if not isinstance(gfng_pool, list):
        gfng_pool = []
    sig_map = load_json("signatures_map.json")
    by_title = build_global_index()
    for it in gfng_pool:
        by_title.setdefault(it["title"], it)

    builder = CatalogBuilder()

    SQUAD_PLAYER_KEYS = {
        "Harry Kane": ["harry kane", "kane of fc bayern", "kane of bayern"],
        "Lennart Karl": ["lennart karl"],
        "Tom Bischof": ["tom bischof"],
        "Jonas Urbig": ["jonas urbig"],
        "Michael Olise": ["michael olise"],
        "Jamal Musiala": ["jamal musiala"],
        "Luis Díaz": ["luis diaz"],
        "Joshua Kimmich": ["joshua kimmich"],
        "Manuel Neuer": ["manuel neuer"],
        "Aleksandar Pavlović": ["aleksandar pavlovic", "pavlovic"],
        "Leon Goretzka": ["leon goretzka"],
        "Dayot Upamecano": ["dayot upamecano"],
        "Jonathan Tah": ["jonathan tah"],
        "Alphonso Davies": ["alphonso davies"],
        "Serge Gnabry": ["serge gnabry"],
        "Konrad Laimer": ["konrad laimer"],
        "Kim Min-jae": ["kim min-jae", "kim min jae", "min-jae kim", "kim min"],
        "Josip Stanišić": ["josip stanisic"],
        "Raphaël Guerreiro": ["raphael guerreiro"],
        "Nicolas Jackson": ["nicolas jackson"],
        "Hiroki Ito": ["hiroki ito"],
        "Sven Ulreich": ["sven ulreich"],
        "Vincent Kompany": ["vincent kompany"],
    }

    def gfng_player_candidates(eng_name: str) -> list[dict]:
        keys = SQUAD_PLAYER_KEYS.get(eng_name, [norm_ascii(eng_name)])
        hits = []
        for it in gfng_pool:
            img_desc = norm_ascii(it.get("description", ""))
            img_title = norm_ascii(it.get("title", ""))
            hay = f"{img_desc} {img_title}"
            if "bayern" not in hay and "franz-beckenbauer-supercup" not in img_title and "dfb cup" not in img_desc:
                continue
            if any(k in hay for k in keys):
                # Ensure the subject isn't strictly an opposing player in a generic headline
                if any(opp in img_desc for opp in ("sebastian hoeness", "julian brandt", "haris tabakovic", "matthias ginter", "daniel peretz representing hamburg")):
                    continue
                hits.append(it)
        return sorted(hits, key=lambda x: x.get("date", ""), reverse=True)

    # =========================================================================
    # 1. SQUAD (120 cards: FCB-001 .. FCB-120) — Higher Harry Kane share (26 cards)
    # =========================================================================
    SQUAD_SPEC = [
        ("Harry Kane", "哈里·凯恩", 9, "前锋 ST", 26, [50, 25, 10, 5, 1], 1.35),
        ("Lennart Karl", "伦纳特·卡尔", 42, "新星中场/前锋", 2, [50, 25, 10, 5], 1.0),
        ("Tom Bischof", "汤姆·比朔夫", 20, "中场 CM", 2, [50, 25, 10], 1.0),
        ("Jonas Urbig", "约纳斯·乌尔比希", 40, "门将 GK", 2, [50, 25, 10], 1.0),
        ("Michael Olise", "迈克尔·奥利塞", 17, "右边锋 RW", 9, [50, 25, 10, 5, 1], 1.12),
        ("Jamal Musiala", "贾马尔·穆西亚拉", 42, "前腰 CAM", 8, [50, 25, 10, 5, 1], 1.12),
        ("Luis Díaz", "路易斯·迪亚斯", 14, "左边锋 LW", 7, [50, 25, 10, 5], 1.05),
        ("Joshua Kimmich", "约书亚·基米希", 6, "中场 CM", 7, [50, 25, 10, 5], 1.05),
        ("Manuel Neuer", "曼努埃尔·诺伊尔", 1, "门将 GK", 7, [50, 25, 10, 5, 1], 1.05),
        ("Aleksandar Pavlović", "亚历山大·帕夫洛维奇", 45, "后腰 CDM", 5, [50, 25, 10], 1.0),
        ("Leon Goretzka", "莱昂·格雷茨卡", 8, "中场 CM", 5, [50, 25, 10], 1.0),
        ("Dayot Upamecano", "达约特·于帕梅卡诺", 2, "中后卫 CB", 5, [50, 25, 10], 1.0),
        ("Jonathan Tah", "若纳坦·塔", 4, "中后卫 CB", 4, [50, 25, 10], 1.0),
        ("Alphonso Davies", "阿方索·戴维斯", 19, "左后卫 LB", 4, [50, 25, 10], 1.0),
        ("Serge Gnabry", "塞尔日·格纳布里", 7, "边锋/前腰", 4, [50, 25, 10], 1.0),
        ("Konrad Laimer", "康拉德·莱默尔", 27, "右后卫/中场", 4, [50, 25, 10], 0.95),
        ("Kim Min-jae", "金玟哉", 3, "中后卫 CB", 3, [50, 25], 0.95),
        ("Josip Stanišić", "约西普·斯塔尼希奇", 44, "后卫 DF", 3, [50, 25], 0.95),
        ("Raphaël Guerreiro", "拉斐尔·格雷罗", 22, "左后卫/中场", 3, [50, 25], 0.95),
        ("Nicolas Jackson", "尼古拉·雅克松", 11, "前锋 ST", 3, [50, 25], 0.95),
        ("Hiroki Ito", "伊藤洋辉", 21, "后卫 DF", 3, [50, 25], 0.9),
        ("Sven Ulreich", "斯文·乌尔赖希", 26, "门将 GK", 2, [50, 25], 0.9),
        ("Vincent Kompany", "文森特·孔帕尼", None, "主教练 Head Coach", 2, [50, 25, 10, 5], 1.0),
    ]
    POS_CODE_MAP = {
        "前锋 ST": "FW",
        "新星中场/前锋": "AM / FW",
        "中场 CM": "CM",
        "门将 GK": "GK",
        "右边锋 RW": "RW",
        "前腰 CAM": "CAM",
        "左边锋 LW": "LW",
        "后腰 CDM": "CDM",
        "中后卫 CB": "CB",
        "左后卫 LB": "LB",
        "边锋/前腰": "WG / AM",
        "右后卫/中场": "RB / CM",
        "后卫 DF": "DF",
        "左后卫/中场": "LB / CM",
        "主教练 Head Coach": "HEAD COACH",
    }

    SQUAD_BIOS = {
        "Harry Kane": "拜仁慕尼黑锋线核心与头号射手。2025–26 赛季率队以单季 122 球的德甲纪录斩获第 35 座联赛冠军并加冕德国杯，禁区终结、回撤策应与点球主罚均属世界顶级。",
        "Lennart Karl": "拜仁青训营涌现的左脚进攻新星，盘带灵动、门前嗅觉敏锐，2025–26 赛季在孔帕尼麾下迎来一线队突破表现。",
        "Tom Bischof": "德国新生代技术型中场，视野开阔且左脚传射俱佳，加盟拜仁后迅速融入球队高压传控体系。",
        "Jonas Urbig": "拜仁新一代主力潜力门将，门线反应迅捷、脚下出球冷静稳健，在多项关键战中证明大心脏气质。",
        "Michael Olise": "南部之星右路爆点与助攻引擎，擅长内切兜射与精准传中，2025–26 赛季与凯恩组成令欧洲防线胆寒的进攻连线。",
        "Jamal Musiala": "拜仁中前场魔术师，狭小空间连续变向过人与关键时刻破僵能力冠绝德甲，是球队未来的进攻旗帜。",
        "Luis Díaz": "速度与爆发力兼备的边路尖刀，反抢积极、内切果断，在 2025 超级杯与欧冠淘汰赛屡建奇功。",
        "Joshua Kimmich": "拜仁中场节拍器与精神领袖，精准长传调度、定位球主罚与永不枯竭的斗志支撑起球队攻防转换。",
        "Manuel Neuer": "拜仁慕尼黑传奇队长与门卫打法开创者，2025–26 赛季率队捧起德甲第 35 冠与德国杯第 21 冠。",
        "Aleksandar Pavlović": "出自赛本纳大街青训的本土后腰新核，出球果断、覆盖面积大，沉着冷静掌控中场节奏。",
        "Leon Goretzka": "兼具冲击力与覆盖能力的全能中场，后插上抢点与中场对抗强度在硬仗中价值十足。",
        "Dayot Upamecano": "身体素质出众的现代中卫，回追速度极快且善于向前输送穿透性传球，稳固拜仁高位防线。",
        "Jonathan Tah": "德国国脚级防线定海神针，高空争顶与防线指挥经验丰富，为拜仁后场带来坚实保障。",
        "Alphonso Davies": "世界足坛最具爆发力的左路飞翼，电光火石般的边路往返回追与套上传中令对手防不胜防。",
        "Serge Gnabry": "经验丰富的冠军级攻击手，左右脚均衡且大赛属性突出，屡次在欧冠与德甲焦点战打破僵局。",
        "Konrad Laimer": "不知疲倦的全能铁人，可胜任右后卫与中场多个位置，以高强度逼抢点燃全队比赛节奏。",
        "Kim Min-jae": "作风硬朗的亚洲顶级中卫，正面拦截果断、对抗强悍，在拜仁高位压迫体系中扛起防守重任。",
        "Josip Stanišić": "慕尼黑本土成长起来的多面手后卫，选位稳健、战术执行力极强，攻防两端皆值得信赖。",
        "Raphaël Guerreiro": "脚法细腻的左路技术大师，内收组织与外围远射极具威胁，丰富球队阵地战进攻层次。",
        "Nicolas Jackson": "机动性强、冲刺犀利的锋线尖刀，积极跑动拉扯防线，为拜仁前场注入纵深冲击力。",
        "Hiroki Ito": "左脚出球精准的日本国脚后卫，兼顾中卫与左后卫职责，防守冷静沉稳。",
        "Sven Ulreich": "拜仁阵中最可靠的资深门将，多年来始终以高度职业精神守护球队最后一道防线。",
        "Vincent Kompany": "拜仁慕尼黑主教练，以极具侵略性的高位压迫与流畅进攻足球率队豪取 2025–26 赛季国内双冠王。",
    }

    salzburg_multi_titles = set()
    for st_t, st_cats in salzburg_cats.items():
        joined_c = " | ".join(st_cats)
        matched_c = [p for p in [sp[0] for sp in SQUAD_SPEC] + ["Thomas Müller", "Leroy Sané"] if p in joined_c]
        if len(matched_c) >= 2:
            salzburg_multi_titles.add(st_t)

    for eng_name, cn_name, jersey, pos, target_cnt, tiers, weight in SQUAD_SPEC:
        raw_cands = gfng_player_candidates(eng_name)
        wiki_cands = [it for it in subj_pool.get(eng_name, []) if is_clean_photo(it, bayern_squad_only=True)]
        if eng_name == "Harry Kane":
            wiki_cands = [
                it for it in wiki_cands
                if "rice" not in it.get("title", "").lower()
                and "rice" not in (it.get("description") or "").lower()
                and "kane" in (it.get("title", "") + " " + (it.get("description") or "") + " " + " ".join(it.get("categories") or [])).lower()
            ]
        wiki_cands = [it for it in wiki_cands if it.get("title") not in salzburg_multi_titles]

        # Also pull matching tagged Salzburg 2025/2026 photos if not already in raw_cands
        seen_t = {c["title"] for c in raw_cands + wiki_cands}
        for title, cats in salzburg_cats.items():
            if title in salzburg_multi_titles:
                continue
            if any(eng_name.lower() in c.lower() for c in cats) and title not in seen_t and title in by_title:
                if is_clean_photo(by_title[title], bayern_squad_only=True):
                    wiki_cands.append(by_title[title])
                    seen_t.add(title)

        cands = prioritize_bayern_photos(raw_cands) + prioritize_bayern_photos(wiki_cands)
        pos_code = POS_CODE_MAP.get(pos, pos)
        topps_sub = f"#{jersey} · {pos_code} · FC BAYERN" if jersey else f"{pos_code} · FC BAYERN"
        added = 0
        for idx, item in enumerate(cands):
            if added >= target_cnt:
                break
            clean_desc = clean_text(item.get("description") or "")
            ok = builder.try_add_card(
                item=item,
                series="squad",
                title=eng_name.upper(),
                subtitle=topps_sub,
                subject=eng_name,
                description=SQUAD_BIOS.get(eng_name, f"2025–26 赛季拜仁慕尼黑一线队主力成员 {eng_name}（{cn_name}，{pos}）。"),
                available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
                numbered_tiers=tiers if added == 0 else [t for t in tiers if t >= 10],
                base_weight=weight,
                jersey_no=jersey,
                position=pos,
                players=[eng_name, cn_name],
                supports_auto=True,
                supports_relic=True,
                signature_path=sig_map.get(eng_name),
                relic_style="captain_band" if eng_name in ("Manuel Neuer", "Joshua Kimmich") else ("gold_patch" if eng_name == "Harry Kane" and added % 3 == 0 else ("away_white" if added % 2 == 1 else "home_red")),
            )
            if ok:
                added += 1
        print(f"Squad [{eng_name}]: {added}/{target_cnt}")

    # Top up squad to exactly 120 using verified 2025-26 Bayern GFNG & Bayern-kit photos
    if builder.next_no <= 120:
        for eng_name, cn_name, jersey, pos, _, tiers, weight in SQUAD_SPEC:
            if builder.next_no > 120:
                break
            pos_code = POS_CODE_MAP.get(pos, pos)
            topps_sub = f"#{jersey} · {pos_code} · FC BAYERN" if jersey else f"{pos_code} · FC BAYERN"
            for item in prioritize_bayern_photos(gfng_player_candidates(eng_name)):
                if builder.next_no > 120:
                    break
                clean_desc = clean_text(item.get("description") or "")
                builder.try_add_card(
                    item=item,
                    series="squad",
                    title=eng_name.upper(),
                    subtitle=topps_sub,
                    subject=eng_name,
                    description=SQUAD_BIOS.get(eng_name, f"2025–26 赛季拜仁慕尼黑一线队主力成员 {eng_name}（{cn_name}，{pos}）。"),
                    available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
                    numbered_tiers=[50, 25, 10],
                    base_weight=weight,
                    jersey_no=jersey,
                    position=pos,
                    players=[eng_name, cn_name],
                    supports_auto=True,
                    supports_relic=True,
                    signature_path=sig_map.get(eng_name),
                    relic_style="gold_patch" if eng_name == "Harry Kane" else "home_red",
                )
    print(f"After SQUAD: next_no = {builder.next_no} (target 121)")

    # =========================================================================
    # 2. MOMENTS (50 cards: FCB-121 .. FCB-170)
    # =========================================================================
    GFNG_2526_MOMENTS = [
        ("tsg-hoffenheim-v-fc-bayern-munchen-bundesliga-1-7", {
            "date": "2025-09-20",
            "competition": "2025–26 德甲第4轮",
            "opponent": "霍芬海姆",
            "score": "4–1（客胜）",
            "event": "凯恩客场上演帽子戏法并完成点球破门，延续赛季火热脚感",
        }, "凯恩帽子戏法", "Harry Kane"),
        ("vfb-stuttgart-v-fc-bayern-munchen-franz-beckenbauer-supercup-2025-scaled", {
            "date": "2025-08-16",
            "competition": "2025 弗朗茨·贝肯鲍尔超级杯",
            "opponent": "斯图加特",
            "score": "2–1（夺冠）",
            "event": "迪亚斯首秀破门建功，凯恩先拔头筹助拜仁夺得赛季首冠",
        }, "超级杯 2–1 夺冠", "Luis Díaz"),
        ("borussia-dortmund-v-fc-bayern-munchen-bundesliga-23", {
            "date": "2026-02-28",
            "competition": "2025–26 德甲国家德比",
            "opponent": "多特蒙德",
            "score": "3–2（客胜）",
            "event": "基米希伊杜纳信号公园攻入第三球后怒吼庆祝，国家德比带走三分",
        }, "国家德比制胜", "Joshua Kimmich"),
        ("fc-bayern-munchen-v-borussia-monchengladbach-bundesliga-22", {
            "date": "2026-03-06",
            "competition": "2025–26 德甲主场",
            "opponent": "门兴格拉德巴赫",
            "score": "4–1（胜）",
            "event": "穆西亚拉破门后与队友相拥庆祝，安联主场高奏凯歌",
        }, "4–1 门兴大胜", "Jamal Musiala"),
        ("atalanta-bc-v-fc-bayern-munchen-uefa-champions-league-2025-26-round-of-16-first-leg", {
            "date": "2026-03-10",
            "competition": "2025–26 欧冠 1/8 决赛首回合",
            "opponent": "亚特兰大",
            "score": "6–1（客胜）",
            "event": "奥利塞客场攻入第5球后与队友庆祝，贝加莫大胜奠定晋级基调",
        }, "欧冠 6–1 亚特兰大", "Michael Olise"),
        ("fc-bayern-munchen-v-atalanta-bc-uefa-champions-league-2025-26-round-of-16-second-leg", {
            "date": "2026-03-18",
            "competition": "2025–26 欧冠 1/8 决赛次回合",
            "opponent": "亚特兰大",
            "score": "主场晋级",
            "event": "凯恩破门锁定胜局，拜仁强势挺进欧冠八强",
        }, "欧冠晋级八强", "Harry Kane"),
        ("fc-bayern-munchen-v-real-madrid-cf-uefa-champions-league-2025-26-quarter-final-second-leg-1", {
            "date": "2026-04-15",
            "competition": "2025–26 欧冠 1/4 决赛次回合",
            "opponent": "皇家马德里",
            "score": "安联淘汰皇马",
            "event": "路易斯·迪亚斯攻入关键第三球后与全队激情庆祝，安联沸腾晋级半决赛",
        }, "安联击退皇马", "Luis Díaz"),
        ("paris-saint-germain-v-fc-bayern-munchen-uefa-champions-league-2025-26-semi-final-first-leg-3", {
            "date": "2026-04-28",
            "competition": "2025–26 欧冠半决赛首回合",
            "opponent": "巴黎圣日耳曼",
            "score": "王子公园战平/客战",
            "event": "凯恩在王子公园球场攻破巴黎大门后庆祝，占得两回合先机",
        }, "王子公园破门", "Harry Kane"),
        ("fc-bayern-munchen-v-1-fc-koln-bundesliga-2-1", {
            "date": "2026-05-16",
            "competition": "2025–26 德甲第34轮收官战",
            "opponent": "科隆",
            "score": "第35冠收官日",
            "event": "德甲收官战安联主场狂欢，凯恩进球庆祝单赛季122球纪录诞生",
        }, "第35冠收官破门", "Harry Kane"),
        ("rb-leipzig-v-fc-bayern-munchen-bundesliga-19", {
            "date": "2026-01-17",
            "competition": "2025–26 德甲客场",
            "opponent": "RB莱比锡",
            "score": "5–1（客胜）",
            "event": "奥利塞攻入第五球并与队友庆祝，下半程开门红",
        }, "5–1 大胜莱比锡", "Michael Olise"),
        ("fc-bayern-munchen-v-r-union-saint-gilloise-uefa-champions-league-2025-26-league-phase-md7", {
            "date": "2026-01-21",
            "competition": "2025–26 欧冠联赛阶段第7轮",
            "opponent": "圣吉罗斯联合",
            "score": "主场取胜",
            "event": "凯恩梅开二度后与基米希等队友击掌庆祝",
        }, "欧冠凯恩双响", "Harry Kane"),
        ("fc-bayern-munchen-v-tsg-hoffenheim-bundesliga-7", {
            "date": "2026-02-08",
            "competition": "2025–26 德甲第21轮",
            "opponent": "霍芬海姆",
            "score": "主场大胜",
            "event": "凯恩主罚命中并迅速与队友围拢庆祝，火力全开",
        }, "冬雪安联胜局", "Harry Kane"),
        ("borussia-monchengladbach-v-fc-bayern-munchen-bundesliga-18-scaled", {
            "date": "2025-10-25",
            "competition": "2025–26 德甲第8轮",
            "opponent": "门兴格拉德巴赫",
            "score": "客场大胜",
            "event": "小将伦纳特·卡尔攻入球队第三球后挥拳庆祝",
        }, "卡尔攻破门兴", "Lennart Karl"),
        ("fc-bayern-munchen-v-vfl-wolfsburg-bundesliga-24-scaled", {
            "date": "2026-01-11",
            "competition": "2025–26 德甲主场",
            "opponent": "沃尔夫斯堡",
            "score": "主场大胜",
            "event": "奥利塞攻入拜仁第七球后振臂欢呼，安联主场火力狂潮",
        }, "奥利塞大胜狼堡", "Michael Olise"),
        ("fc-red-bull-salzburg-v-fc-bayern-munchen-friendly-match-1-scaled", {
            "date": "2026-01-06",
            "competition": "冬歇期热身赛",
            "opponent": "萨尔茨堡红牛",
            "score": "5–0（客胜）",
            "event": "伦纳特·卡尔热身赛破门后庆祝，展现一线队冲击力",
        }, "卡尔热身赛破门", "Lennart Karl"),
        ("fc-bayern-munchen-v-sport-club-freiburg-bundesliga-22-scaled", {
            "date": "2025-11-22",
            "competition": "2025–26 德甲第11轮",
            "opponent": "弗赖堡",
            "score": "主场取胜",
            "event": "伦纳特·卡尔接应破门后欢呼庆祝，为球队打开胜利之门",
        }, "卡尔主场建功", "Lennart Karl"),
        ("fc-bayern-munchen-v-club-brugge-kv-uefa-champions-league-2025-26-league-phase-md3-scaled", {
            "date": "2025-10-22",
            "competition": "2025–26 欧冠联赛阶段",
            "opponent": "布鲁日",
            "score": "主场取胜",
            "event": "伦纳特·卡尔欧冠赛场打入精彩进球，点燃安联南看台",
        }, "卡尔欧冠破门", "Lennart Karl"),
        ("vfb-stuttgart-v-fc-bayern-munchen-bundesliga-17-scaled", {
            "date": "2025-12-06",
            "competition": "2025–26 德甲客场",
            "opponent": "斯图加特",
            "score": "客场大胜",
            "event": "凯恩冷静主罚点球打入拜仁第四球后张开双臂庆祝",
        }, "凯恩点射斯图加特", "Harry Kane"),
        ("fc-bayern-munchen-v-borussia-dortmund-bundesliga-24-scaled", {
            "date": "2025-10-18",
            "competition": "2025–26 德甲国家德比",
            "opponent": "多特蒙德",
            "score": "主场全取三分",
            "event": "哈里·凯恩在德国国家德比高压逼抢下带球向前推进",
        }, "国家德比推进", "Harry Kane"),
        ("rb-leipzig-v-fc-bayern-munchen-bundesliga-8-1-scaled", {
            "date": "2026-01-17",
            "competition": "2025–26 德甲第18轮",
            "opponent": "RB莱比锡",
            "score": "5–1（客胜）",
            "event": "奥利塞客战红牛竞技场边路强突摆脱防守",
        }, "奥利塞客战莱比锡", "Michael Olise"),
        ("borussia-dortmund-v-fc-bayern-munchen-bundesliga-18-scaled", {
            "date": "2024-11-04",
            "competition": "德甲国家德比",
            "opponent": "多特蒙德",
            "score": "客场大胜",
            "event": "哈里·凯恩伊杜纳信号公园攻入拜仁第四球后庆祝",
        }, "凯恩国家德比破门", "Harry Kane"),
    ]

    for url_frag, mmeta, mtitle, sig_eng in GFNG_2526_MOMENTS:
        if builder.next_no > 170:
            break
        sig_last = norm_ascii(sig_eng).split()[-1]
        item = next(
            (
                it for it in gfng_pool
                if (url_frag in it["title"].lower() or url_frag in it["url"].lower())
                and "bayern" in norm_ascii(it.get("description", ""))
                and sig_last in norm_ascii(it.get("description", ""))
            ),
            None,
        )
        if not item:
            continue
        builder.try_add_card(
            item=item,
            series="moments",
            title=mtitle,
            subtitle=f"{mmeta['date']} · {mmeta['competition']}",
            subject=mmeta["opponent"],
            description=f"{mmeta['date']} {mmeta['competition']}对阵{mmeta['opponent']}（{mmeta['score']}）。{mmeta['event']}。",
            available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
            numbered_tiers=[50, 25, 10, 5, 1],
            base_weight=1.08,
            players=[sig_eng, "哈里·凯恩"] if sig_eng == "Harry Kane" else [sig_eng],
            match_meta=mmeta,
            supports_auto=True,
            supports_relic=True,
            signature_path=sig_map.get(sig_eng),
            relic_style="gold_patch" if sig_eng == "Harry Kane" else "home_red",
        )

    MOMENT_CAMPAIGNS = [
        ("FC RB Salzburg gegen FC Bayern München (2026-01-06)", 6, {
            "date": "2026-01-06",
            "competition": "冬歇期热身赛",
            "opponent": "萨尔茨堡红牛",
            "score": "5–0（客胜）",
            "event": "拜仁冬歇期赴奥地利热身赛以 5–0 完胜萨尔茨堡红牛，一线队与新星轮番登场磨合",
        }, "5–0 萨尔茨堡"),
        ("FC Bayern Meisterschaftsfeier 2026", 1, {
            "date": "2026-05-17",
            "competition": "2025–26 德甲冠军庆典",
            "opponent": "德甲第35冠庆典",
            "score": "89分·122球夺冠",
            "event": "玛利亚广场第35冠全城狂欢，纪念拜仁单赛季狂轰122球的德甲冠军征程",
        }, "第35冠市政厅庆典"),
        ("FC Red Bull Salzburg gegen Bayern München (2025-01-06)", 5, {
            "date": "2025-01-06",
            "competition": "冬歇热身赛",
            "opponent": "萨尔茨堡红牛",
            "score": "6–0（客胜）",
            "event": "拜仁冬歇期热身赛客场 6–0 大胜萨尔茨堡红牛，全队展现出火热竞技状态",
        }, "6–0 萨尔茨堡"),
        ("FC Bayern Meisterschaftsfeier 2025", 2, {
            "date": "2025-05-18",
            "competition": "2024–25 德甲冠军庆典",
            "opponent": "德甲第34冠庆典",
            "score": "重夺德甲银盘",
            "event": "全队登上慕尼黑新市政厅阳台展示德甲冠军银盘，与玛利亚广场红白海洋同庆",
        }, "第34冠重夺银盘"),
        ("2022-07-30 DFL-Supercup RB Leipzig - FC Bayern München", 4, {
            "date": "2022-07-30",
            "competition": "德国超级杯决赛",
            "opponent": "RB莱比锡",
            "score": "5–3（胜）",
            "event": "2022 年德国超级杯客战红牛竞技场，拜仁 5–3 力克 RB 莱比锡捧起赛季首冠",
        }, "超级杯 5–3 莱比锡"),
        ("2021-11-23 Dynamo Kyiv vs Bayern München", 4, {
            "date": "2021-11-23",
            "competition": "欧冠小组赛第5轮",
            "opponent": "基辅迪纳摩",
            "score": "2–1（客胜）",
            "event": "基辅大雪夜欧冠客场激战，拜仁 2–1 击败基辅迪纳摩豪取小组赛五连胜",
        }, "基辅雪夜 2–1 客胜"),
        ("2018-19 Bundesliga Match FC Bayern München - VfL Wolfsburg", 5, {
            "date": "2019-03-09",
            "competition": "德甲第25轮",
            "opponent": "沃尔夫斯堡",
            "score": "6–0（主场大胜）",
            "event": "安联球场德甲第 25 轮实景，拜仁全场压制并以 6–0 主场横扫沃尔夫斯堡",
        }, "安联 6–0 狼堡"),
        ("20190427 DFL Bundesliga Saison 2018/19 31.Spieltag 1. FC Nürnberg gegen FC Bayern München", 2, {
            "date": "2019-04-27",
            "competition": "德甲第31轮",
            "opponent": "纽伦堡",
            "score": "1–1（平）",
            "event": "巴伐利亚德比客场激战，拜仁在纽伦堡抢回关键 1 分稳住争冠先机",
        }, "巴伐利亚德比"),
        ("FC Barcelona v FC Bayern Munich, 1 May 2013", 3, {
            "date": "2013-05-01",
            "competition": "欧冠半决赛次回合",
            "opponent": "巴塞罗那",
            "score": "3–0（总比分7–0）",
            "event": "诺坎普球场欧冠半决赛次回合现场，拜仁客场 3–0 完胜巴萨、两回合 7–0 晋级决赛",
        }, "2013 诺坎普欧冠夜"),
        ("UEFA Champions League Final 2012", 2, {
            "date": "2012-05-19",
            "competition": "欧冠决赛",
            "opponent": "切尔西",
            "score": "1–1（点球3–4）",
            "event": "2012 年安联主场欧冠决赛之日，慕尼黑全城球迷汇聚见证红蓝决战",
        }, "2012 欧冠决赛慕尼黑"),
        ("FC Bayern München v VfL Wolfsburg, 20 August 2010", 1, {
            "date": "2010-08-20",
            "competition": "德甲揭幕战",
            "opponent": "沃尔夫斯堡",
            "score": "2–1（绝杀）",
            "event": "安联球场 2010–11 赛季德甲揭幕战赛前入场仪式，拜仁最终 2–1 绝杀沃尔夫斯堡",
        }, "2010–11 德甲揭幕战"),
    ]

    BAYERN_MOMENT_NAMES = [sp[0] for sp in SQUAD_SPEC] + ["Thomas Müller", "Leroy Sané", "Kingsley Coman", "Robert Lewandowski", "Mathys Tel", "Dayot Upamecano", "Alphonso Davies", "FC Bayern"]

    def is_bayern_moment_item(it: dict, cat_name: str) -> bool:
        if not is_clean_photo(it, allow_opponents=True):
            return False
        tl = it.get("title", "").lower()
        dl = norm_ascii(it.get("description", ""))
        if "anrie chase" in tl or "anrie chase" in dl:
            return False
        if "salzburg" in cat_name.lower():
            cats = salzburg_cats.get(it.get("title", ""), [])
            joined = " | ".join(cats)
            if not any(bn in joined for bn in BAYERN_MOMENT_NAMES):
                return False
        if "supercup" in cat_name.lower() or "wolfsburg" in cat_name.lower():
            if "bayern" not in dl:
                return False
            if any(opp in dl for opp in ("tedesco", "rangnick", "mintzlaff", "nkunku", "forsberg", "tv-experte", "bundestrainer", "zuschauer", "pokal und spielball", "weghorst", "casteels", "wolfsburg)")):
                return False
        if any(opp_only in dl for opp_only in ("scamacca", "de ketelaere", "alexander schlager", "tim trummer")):
            return False
        return True

    for cat_name, quota, mmeta, title_base in MOMENT_CAMPAIGNS:
        arr = match_pool.get(cat_name, [])
        added = 0
        for item in arr:
            if added >= quota or builder.next_no > 170:
                break
            if item.get("title") in salzburg_multi_titles:
                continue
            if not is_bayern_moment_item(item, cat_name):
                continue
            is_kane_era = any(y in mmeta["date"] for y in ("2025", "2026"))
            is_celebration = "庆典" in mmeta["competition"]
            m_desc = (
                f"{mmeta['date']} {mmeta['competition']}（{mmeta['score']}）。{mmeta['event']}。"
                if is_celebration
                else f"{mmeta['date']} {mmeta['competition']}对阵{mmeta['opponent']}（{mmeta['score']}）。{mmeta['event']}。"
            )
            ok = builder.try_add_card(
                item=item,
                series="moments",
                title=title_base,
                subtitle=f"{mmeta['date']} · {mmeta['competition']}",
                subject=mmeta["opponent"],
                description=m_desc,
                available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
                numbered_tiers=[50, 25, 10, 5],
                base_weight=1.05 if is_kane_era else 0.92,
                match_meta=mmeta,
                supports_auto=True,
                supports_relic=True,
                signature_path=sig_map.get("Harry Kane") if is_kane_era else sig_map.get("Thomas Müller"),
                relic_style="gold_patch" if is_kane_era else "home_red",
            )
            if ok:
                added += 1
        print(f"Moments [{title_base}]: {added}/{quota}")

    # Top up remaining moments up to 170 using clean match_pool items with their true match info
    if builder.next_no <= 170:
        for cat_name, quota, mmeta, title_base in MOMENT_CAMPAIGNS:
            for item in match_pool.get(cat_name, []):
                if builder.next_no > 170:
                    break
                if not is_bayern_moment_item(item, cat_name):
                    continue
                is_kane_era = any(y in mmeta["date"] for y in ("2025", "2026"))
                is_celebration = "庆典" in mmeta["competition"]
                m_desc = (
                    f"{mmeta['date']} {mmeta['competition']}（{mmeta['score']}）。{mmeta['event']}。"
                    if is_celebration
                    else f"{mmeta['date']} {mmeta['competition']}对阵{mmeta['opponent']}（{mmeta['score']}）。{mmeta['event']}。"
                )
                builder.try_add_card(
                    item=item,
                    series="moments",
                    title=title_base,
                    subtitle=f"{mmeta['date']} · {mmeta['competition']}",
                    subject=mmeta["opponent"],
                    description=m_desc,
                    available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
                    numbered_tiers=[50, 25, 10],
                    base_weight=0.9,
                    match_meta=mmeta,
                    supports_auto=True,
                    supports_relic=True,
                    signature_path=sig_map.get("Harry Kane") if is_kane_era else sig_map.get("Thomas Müller"),
                    relic_style="away_white",
                )
    if builder.next_no <= 170:
        for it in prioritize_bayern_photos(gfng_pool):
            if builder.next_no > 170:
                break
            if not is_clean_photo(it, allow_opponents=True):
                continue
            dl = norm_ascii(it.get("description", ""))
            if "bayern" not in dl or not any(w in dl for w in ("celebrates", "scores", "lifts", "victory")):
                continue
            dt = it.get("date") or "2025–26"
            builder.try_add_card(
                item=it,
                series="moments",
                title="拜仁 25–26 制胜时刻",
                subtitle=f"{dt} · TOPPS NOW MOMENTS",
                subject="拜仁慕尼黑",
                description=f"2025–26 赛季拜仁慕尼黑比赛纪念瞬间（{dt}），记录南部之星攻城拔寨与全队欢庆时刻。",
                available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
                numbered_tiers=[50, 25, 10, 5],
                base_weight=1.0,
                match_meta={
                    "date": dt,
                    "competition": "2025–26 赛季经典战役",
                    "opponent": "拜仁慕尼黑焦点战",
                    "score": "关键胜利瞬间",
                    "event": "拜仁将士在 2025–26 赛季双冠征程中的赛场高光瞬间",
                },
                supports_auto=True,
                supports_relic=True,
                signature_path=sig_map.get("Harry Kane"),
                relic_style="home_red",
            )
    print(f"After MOMENTS: next_no = {builder.next_no} (target 171)")

    # =========================================================================
    # 3. DUOS & TEAM (30 cards: FCB-171 .. FCB-200)
    # =========================================================================
    CURATED_DUOS_TEAM = [
        (next((it for it in gfng_pool if "gettyimages-2272749639" in it["title"].lower()), None),
         "FC BAYERN XI", "2026-04-22 · DFB-POKAL SEMIFINAL", "FC Bayern XI",
         "2026 年 4 月 22 日德国杯半决赛客战勒沃库森赛前，拜仁首发十一人整齐合影。",
         ["FC Bayern XI"], "Harry Kane", "gold_patch"),
        (next((it for it in gfng_pool if "paris-saint-germain-v-fc-bayern-munchen-uefa-champions-league-2025-26-league-phase-md4-5-scaled" in it["title"].lower()), None),
         "FC BAYERN XI", "2025-11-04 · UCL PARIS", "FC Bayern XI",
         "2025 年 11 月 4 日欧冠客战巴黎圣日耳曼赛前，拜仁首发阵容在王子公园球场合影留念。",
         ["FC Bayern XI"], "Harry Kane", "gold_patch"),
        (next((it for it in gfng_pool if "fc-st-pauli-1910-v-fc-bayern-munchen-bundesliga-1-1-scaled" in it["title"].lower()), None),
         "FC BAYERN TEAM", "2024-11-09 · AWAY FANS", "FC Bayern Team",
         "德甲客场取胜后，拜仁全队走向客队看台鼓掌致谢远征助威的红白球迷。",
         ["FC Bayern Team"], "Joshua Kimmich", "away_white"),
        (next((it for it in gfng_pool if "fc-bayern-munchen-v-1-fc-union-berlin-bundesliga-10-scaled" in it["title"].lower()), None),
         "OLISE × KANE", "2026-03-21 · FC BAYERN DUOS", "Michael Olise × Harry Kane",
         "2026 年 3 月 21 日安联主场迎战柏林联合，Michael Olise 首开纪录后与 Harry Kane 激情庆祝。",
         ["Michael Olise", "Harry Kane", "迈克尔·奥利塞", "哈里·凯恩"], "Harry Kane", "gold_patch"),
        (next((it for it in gfng_pool if "holstein-kiel-v-fc-bayern-munchen-bundesliga-1-1-scaled" in it["title"].lower()), None),
         "OLISE × KANE", "2024-09-14 · FC BAYERN DUOS", "Michael Olise × Harry Kane",
         "德甲客战荷尔斯泰因基尔，Michael Olise 破门后与 Harry Kane 并肩击掌庆祝。",
         ["Michael Olise", "Harry Kane", "迈克尔·奥利塞", "哈里·凯恩"], "Harry Kane", "gold_patch"),
        (next((it for it in gfng_pool if "bayer-04-leverkusen-v-fc-bayern-munchen-bundesliga2-scaled" in it["title"].lower()), None),
         "MUSIALA × KIMMICH", "2025-02-15 · FC BAYERN TRIO", "Jamal Musiala × Joshua Kimmich",
         "德甲焦点战中，Jamal Musiala、Joshua Kimmich 与 Dayot Upamecano 赛场即时交流战术。",
         ["Jamal Musiala", "Joshua Kimmich", "Dayot Upamecano"], "Joshua Kimmich", "captain_band"),
        (next((it for it in gfng_pool if "fc-bayern-munchen-v-bayer-04-leverkusen-uefa-champions-league-2024-25-round-of-16-first-leg-2-scaled" in it["title"].lower()), None),
         "NEUER × URBIG", "2025-03-05 · BAYERN GOALKEEPERS", "Manuel Neuer × Jonas Urbig",
         "欧冠淘汰赛安联主场，老队长 Manuel Neuer 与年轻门将 Jonas Urbig 场边交流传承。",
         ["Manuel Neuer", "Jonas Urbig"], "Manuel Neuer", "captain_band"),
        (next((it for it in gfng_pool if "fc-bayern-munchen-v-sv-werder-bremen-bundesliga-8-scaled" in it["title"].lower()), None),
         "MUSIALA × DIER", "2025-02-07 · FC BAYERN DUOS", "Jamal Musiala × Eric Dier",
         "安联主场赛后，Jamal Musiala 与队友 Eric Dier 在场上轻松交流。",
         ["Jamal Musiala", "Eric Dier"], "Jamal Musiala", "home_red"),
        (by_title.get("File:2016-05-15 Lahm -Rummenigge - Starke 2346.JPG"),
         "LAHM × RUMMENIGGE", "2016-05-15 · MARIENPLATZ", "Philipp Lahm × Karl-Heinz Rummenigge",
         "2016 年 5 月 15 日慕尼黑市政厅阳台，队长 Philipp Lahm 与 Karl-Heinz Rummenigge 共同展示德甲银盘。",
         ["Philipp Lahm", "Karl-Heinz Rummenigge"], "Philipp Lahm", "gold_patch"),
    ]
    for it, d_title, d_sub, d_subj, d_desc, d_players, sig_p, r_style in CURATED_DUOS_TEAM:
        if builder.next_no > 200 or not it:
            continue
        builder.try_add_card(
            item=it,
            series="duos_team",
            title=d_title,
            subtitle=d_sub,
            subject=d_subj,
            description=d_desc,
            available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
            numbered_tiers=[50, 25, 10, 5, 1],
            base_weight=1.08 if "Harry Kane" in d_players or "XI" in d_title else 0.96,
            players=d_players,
            supports_auto=True,
            supports_relic=True,
            signature_path=sig_map.get(sig_p),
            relic_style=r_style,
        )

    # 0) 2025-26 GFNG real teammate/celebration frames
    for it in sorted(gfng_pool, key=lambda x: x.get("date", ""), reverse=True):
        if builder.next_no > 186:
            break
        tl_it = it.get("title", "").lower()
        # Reserve Harry Kane holding Meisterschale for Trophies and skip mismatched Jackson/26-27 Leipzig photo
        if "teams-celebrate-winning-the-leagues-scaled" in tl_it or "bundesliga-2026-27-scaled" in tl_it:
            continue
        desc_c = clean_text(it.get("description", ""))
        dl = norm_ascii(desc_c)
        if "bayern" not in dl:
            continue
        if "teammate" not in dl and "celebrates with" not in dl:
            continue
        matched_en = []
        matched_last = []
        matched_cn = []
        sig_pick = "Harry Kane"
        for eng_ascii, eng_disp, last_disp, cn in [
            ("Harry Kane", "Harry Kane", "KANE", "哈里·凯恩"),
            ("Michael Olise", "Michael Olise", "OLISE", "迈克尔·奥利塞"),
            ("Jamal Musiala", "Jamal Musiala", "MUSIALA", "贾马尔·穆西亚拉"),
            ("Joshua Kimmich", "Joshua Kimmich", "KIMMICH", "约书亚·基米希"),
            ("Luis Diaz", "Luis Díaz", "DÍAZ", "路易斯·迪亚斯"),
            ("Manuel Neuer", "Manuel Neuer", "NEUER", "曼努埃尔·诺伊尔"),
            ("Lennart Karl", "Lennart Karl", "KARL", "伦纳特·卡尔"),
            ("Leon Goretzka", "Leon Goretzka", "GORETZKA", "莱昂·格雷茨卡"),
            ("Dayot Upamecano", "Dayot Upamecano", "UPAMECANO", "达约特·于帕梅卡诺"),
            ("Konrad Laimer", "Konrad Laimer", "LAIMER", "康拉德·莱默尔"),
            ("Jonas Urbig", "Jonas Urbig", "URBIG", "约纳斯·乌尔比希"),
            ("Jonathan Tah", "Jonathan Tah", "TAH", "若纳坦·塔"),
            ("Alphonso Davies", "Alphonso Davies", "DAVIES", "阿方索·戴维斯"),
            ("Serge Gnabry", "Serge Gnabry", "GNABRY", "塞尔日·格纳布里"),
            ("Kim Min-jae", "Kim Min-jae", "KIM", "金玟哉"),
            ("Raphael Guerreiro", "Raphaël Guerreiro", "GUERREIRO", "拉斐尔·格雷罗"),
            ("Tom Bischof", "Tom Bischof", "BISCHOF", "汤姆·比朔夫"),
            ("Aleksandar Pavlovic", "Aleksandar Pavlović", "PAVLOVIĆ", "亚历山大·帕夫洛维奇"),
            ("Nicolas Jackson", "Nicolas Jackson", "JACKSON", "尼古拉·雅克松"),
        ]:
            if norm_ascii(eng_ascii) in dl or eng_ascii.split()[-1].lower() in dl:
                matched_en.append(eng_disp)
                matched_last.append(last_disp)
                matched_cn.append(cn)
                if len(matched_en) == 1:
                    sig_pick = eng_disp
        if not matched_en:
            continue
        if len(matched_en) >= 2:
            duo_title = " × ".join(matched_last[:2])
            duo_subj = " × ".join(matched_en[:3])
        elif "teammate" in dl:
            duo_title = f"{matched_last[0]} & TEAMMATES"
            duo_subj = f"{matched_en[0]} & Teammates"
        else:
            continue
        builder.try_add_card(
            item=it,
            series="duos_team",
            title=duo_title,
            subtitle=f"{it.get('date', '2025–26')} · FC BAYERN DUOS",
            subject=duo_subj,
            description=f"2025–26 赛季拜仁慕尼黑赛场同框纪念。{'、'.join(matched_en)} 在攻防两端默契呼应，定格南部之星并肩欢庆的高光瞬间。",
            available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
            numbered_tiers=[50, 25, 10, 5, 1],
            base_weight=1.1 if "Harry Kane" in matched_en else 0.96,
            players=matched_en + matched_cn,
            supports_auto=True,
            supports_relic=True,
            signature_path=sig_map.get("Harry Kane" if "Harry Kane" in matched_en else sig_pick),
            relic_style="gold_patch" if "Harry Kane" in matched_en else "home_red",
        )

    PLAYERS_CN = {
        "Harry Kane": ("KANE", "哈里·凯恩"), "Michael Olise": ("OLISE", "迈克尔·奥利塞"), "Jamal Musiala": ("MUSIALA", "贾马尔·穆西亚拉"),
        "Joshua Kimmich": ("KIMMICH", "约书亚·基米希"), "Manuel Neuer": ("NEUER", "曼努埃尔·诺伊尔"), "Leon Goretzka": ("GORETZKA", "莱昂·格雷茨卡"),
        "Dayot Upamecano": ("UPAMECANO", "达约特·于帕梅卡诺"), "Alphonso Davies": ("DAVIES", "阿方索·戴维斯"), "Serge Gnabry": ("GNABRY", "塞尔日·格纳布里"),
        "Konrad Laimer": ("LAIMER", "康拉德·莱默尔"), "Kim Min-jae": ("KIM", "金玟哉"), "Josip Stanišić": ("STANIŠIĆ", "约西普·斯塔尼希奇"),
        "Raphaël Guerreiro": ("GUERREIRO", "拉斐尔·格雷罗"), "Hiroki Ito": ("ITO", "伊藤洋辉"), "Tom Bischof": ("BISCHOF", "汤姆·比朔夫"),
        "Lennart Karl": ("KARL", "伦纳特·卡尔"), "Jonas Urbig": ("URBIG", "约纳斯·乌尔比希"), "Sven Ulreich": ("ULREICH", "斯文·乌尔赖希"),
        "Aleksandar Pavlović": ("PAVLOVIĆ", "亚历山大·帕夫洛维奇"), "Vincent Kompany": ("KOMPANY", "文森特·孔帕尼"),
        "Thomas Müller": ("MÜLLER", "托马斯·穆勒"), "Leroy Sané": ("SANÉ", "勒鲁瓦·萨内"), "Jonathan Tah": ("TAH", "若纳坦·塔"),
        "Luis Díaz": ("DÍAZ", "路易斯·迪亚斯"),
    }

    # 1) Verified multi-player frames from Salzburg 2025 & 2026
    for title, cats in sorted(salzburg_cats.items()):
        if builder.next_no > 195:
            break
        joined = " | ".join(cats)
        matched = [pl for pl in PLAYERS_CN if pl in joined]
        if len(matched) < 2:
            continue
        item = by_title.get(title)
        if not item or not is_clean_photo(item):
            continue
        last_list = [PLAYERS_CN[p][0] for p in matched]
        cn_list = [PLAYERS_CN[p][1] for p in matched]
        is_team = len(matched) >= 4
        card_title = "FC BAYERN XI" if is_team else " × ".join(last_list[:2])
        date_str = "2026-01-06" if "2026-01-06" in title else "2025-01-06"
        lead_eng = matched[0]
        builder.try_add_card(
            item=item,
            series="duos_team",
            title=card_title,
            subtitle=f"{date_str} · FC BAYERN TEAM" if is_team else f"{date_str} · FC BAYERN DUOS",
            subject="FC Bayern XI" if is_team else " × ".join(matched[:3]),
            description=f"{date_str} 拜仁慕尼黑客战萨尔茨堡真实同框镜头，出镜球员包括：{'、'.join(matched)}。",
            available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
            numbered_tiers=[50, 25, 10, 5, 1] if not is_team else [25, 10, 5, 1],
            base_weight=1.1 if "Harry Kane" in matched else 0.95,
            players=matched + cn_list,
            supports_auto=True,
            supports_relic=True,
            signature_path=sig_map.get("Harry Kane") if "Harry Kane" in matched else sig_map.get(lead_eng),
            relic_style="gold_patch" if "Harry Kane" in matched else "home_red",
        )

    # 2) Fill remaining duos_team slots up to 200 with real multi-player match action/celebration photos
    EXTRA_DUO_SOURCES = [
        (training_pool.get("Training FC Bayern Muenchen", []), "赛本纳合练同框", "Säbener Straße Training"),
        (match_pool.get("2022-07-30 DFL-Supercup RB Leipzig - FC Bayern München", []), "超级杯并肩作战", "Supercup Team Action"),
        (match_pool.get("2021-11-23 Dynamo Kyiv vs Bayern München", []), "欧冠并肩作战", "UCL Squad Together"),
        (match_pool.get("2018-19 Bundesliga Match FC Bayern München - VfL Wolfsburg", []), "拜仁赛场对抗瞬间", "FC Bayern Match Action"),
    ]
    for arr, c_title, c_sub in EXTRA_DUO_SOURCES:
        for it in arr:
            if builder.next_no > 200:
                break
            if not is_clean_photo(it):
                continue
            tl = it["title"].lower()
            desc_text = it.get("description") or c_title
            dl = desc_text.lower()
            if any(solo in tl or solo in dl for solo in ("leonie maier", "sebatian rode", "serdar tasci", "lukas raeder", "mitchell weiser", "hansi flick", "casteels", "domenico tedesco", "rangnick", "mintzlaff", "nkunku", "forsberg", "tv-experte", "zuschauer", "supercup-pokal", "tolisso", "rudy", "weghorst", "wolfsburg)")):
                continue
            if "bayern" not in dl and "fcb" not in tl:
                continue
            if "jubel" in dl or "celebration" in dl or "und" in dl or "team" in dl:
                builder.try_add_card(
                    item=it,
                    series="duos_team",
                    title=c_title,
                    subtitle=c_sub,
                    subject="拜仁赛场同框",
                    description=f"拜仁慕尼黑{c_title}真实赛场镜头，记录红白军团并肩作战的团队配合。",
                    available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
                    numbered_tiers=[50, 25, 10, 5],
                    base_weight=0.9,
                    players=["FC Bayern Team"],
                    supports_auto=True,
                    supports_relic=True,
                    signature_path=sig_map.get("Joshua Kimmich"),
                    relic_style="away_white",
                )
    if builder.next_no <= 200:
        for mc_key in [
            "FC RB Salzburg gegen FC Bayern München (2026-01-06)",
            "FC Red Bull Salzburg gegen Bayern München (2025-01-06)",
            "2021-11-23 Dynamo Kyiv vs Bayern München",
            "2018-19 Bundesliga Match FC Bayern München - VfL Wolfsburg",
        ]:
            for it in match_pool.get(mc_key, []):
                if builder.next_no > 200:
                    break
                if not is_clean_photo(it):
                    continue
                tl = it["title"].lower()
                dl = (it.get("description") or "").lower()
                if any(bad in tl or bad in dl for bad in ("casteels", "koen", "wolfsburg)", "weghorst", "flick", "nagelsmann", "tedesco", "rangnick", "zuschauer", "tv-experte", "nkunku")):
                    continue
                if "bayern" not in dl and "salzburg" not in tl:
                    continue
                builder.try_add_card(
                    item=it,
                    series="duos_team",
                    title="拜仁赛场对抗瞬间",
                    subtitle="FC Bayern Matchday Frame",
                    subject="拜仁赛场同框",
                    description="拜仁慕尼黑比赛日真实赛场同框瞬间，记录红白将士攻防配合。",
                    available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
                    numbered_tiers=[50, 25, 10, 5],
                    base_weight=0.9,
                    players=["FC Bayern Team"],
                    supports_auto=True,
                    supports_relic=True,
                    signature_path=sig_map.get("Harry Kane"),
                    relic_style="home_red",
                )
    print(f"After DUOS_TEAM: next_no = {builder.next_no} (target 201)")

    # =========================================================================
    # 4. LEGENDS (40 cards: FCB-201 .. FCB-240)
    # =========================================================================
    LEGENDS_SPEC = [
        ("Franz Beckenbauer", "弗朗茨·贝肯鲍尔", "1964–1977", "清道夫 / 主教练", "4座德甲 · 欧冠三连冠 · 足球皇帝", 2, None),
        ("Gerd Müller", "盖德·穆勒", "1964–1979", "中锋 ST", "4座德甲 · 7次德甲金靴 · 轰炸机", 2, None),
        ("Sepp Maier", "塞普·迈耶", "1962–1979", "门将 GK", "4座德甲 · 欧冠三连冠 · 门神灵猫", 1, None),
        ("Paul Breitner", "保罗·布莱特纳", "1970–1983", "中场 / 边卫", "5座德甲 · 1974欧冠冠军", 1, None),
        ("Karl-Heinz Rummenigge", "卡尔-海因茨·鲁梅尼格", "1974–1984", "前锋 / 董事会主席", "2届金球奖 · 2座欧冠 · 2座德甲", 2, None),
        ("Uli Hoeneß", "乌利·赫内斯", "1970–1979", "前锋 / 名誉主席", "欧冠三连冠 · 拜仁现代王朝缔造者", 1, None),
        ("Lothar Matthäus", "洛塔尔·马特乌斯", "1984–1988, 1992–2000", "中场 / 清道夫", "7座德甲 · 金球奖得主 · 队长传奇", 2, None),
        ("Oliver Kahn", "奥利弗·卡恩", "1994–2008", "门将 GK", "8座德甲 · 2001欧冠冠军(点球扑救封神)", 2, ("2001-05-23", "瓦伦西亚", "1–1 (点球5–4)")),
        ("Giovane Élber", "吉奥瓦尼·埃尔伯", "1997–2003", "前锋 ST", "4座德甲 · 2001欧冠冠军 · 桑巴射手", 1, None),
        ("Bixente Lizarazu", "比森特·利扎拉祖", "1997–2006", "左后卫 LB", "6座德甲 · 2001欧冠冠军", 1, None),
        ("Mehmet Scholl", "梅赫梅特·绍尔", "1992–2007", "中场 CAM", "8座德甲 · 2001欧冠 · 安联技术代表", 1, None),
        ("Claudio Pizarro", "克劳迪奥·皮萨罗", "2001–2007, 2012–2015", "前锋 ST", "6座德甲 · 2013三冠王成员", 1, None),
        ("Roy Makaay", "罗伊·马凯", "2003–2007", "前锋 ST", "2座德甲 · 欧冠最快进球纪录(10.12秒)", 1, ("2007-03-07", "皇家马德里", "2–1")),
        ("Bastian Schweinsteiger", "巴斯蒂安·施魏因斯泰格", "2002–2015", "中场 CM", "8座德甲 · 7座德国杯 · 2013三冠王", 2, ("2010-08-20", "沃尔夫斯堡", "2–1")),
        ("Philipp Lahm", "菲利普·拉姆", "2002–2017", "右后卫 / 队长", "8座德甲 · 2013三冠王队长", 3, ("2013-05-25", "多特蒙德", "2–1")),
        ("Franck Ribéry", "弗兰克·里贝里", "2007–2019", "左边锋 LW", "9座德甲 · 2013欧足联最佳球员", 2, ("2013-05-25", "多特蒙德", "2–1")),
        ("Arjen Robben", "阿尔扬·罗本", "2009–2019", "右边锋 RW", "8座德甲 · 2013温布利89分钟绝杀英雄", 2, ("2013-05-25", "多特蒙德", "2–1")),
        ("Thomas Müller", "托马斯·穆勒", "2008–2025", "前腰 / 空间阅读者", "13座德甲纪录 · 两度三冠王 · 队史出场王", 3, ("2013-05-01", "巴塞罗那", "3–0")),
        ("Robert Lewandowski", "罗伯特·莱万多夫斯基", "2014–2022", "中锋 ST", "8座德甲 · 单季41球纪录 · 2020六冠王", 2, ("2015-09-22", "沃尔夫斯堡", "5–1（9分钟5球）")),
        ("David Alaba", "大卫·阿拉巴", "2010–2021", "左后卫 / 中卫", "10座德甲 · 两度三冠王主力", 1, None),
        ("Javi Martínez", "哈维·马丁内斯", "2012–2021", "后腰 / 中卫", "9座德甲 · 2013欧超杯绝平 · 铁血铁腰", 1, ("2013-08-30", "切尔西", "2–2 (点球5–4)")),
        ("Thiago Alcántara", "蒂亚戈·阿尔坎塔拉", "2013–2020", "中场 CM", "7座德甲 · 2020欧冠决赛中场大师", 1, None),
        ("Jérôme Boateng", "热罗姆·博阿滕", "2011–2021", "中后卫 CB", "9座德甲 · 两度三冠王主力中卫", 1, None),
        ("Mats Hummels", "马茨·胡梅尔斯", "2007–2009, 2016–2019", "中后卫 CB", "3座德甲 · 拜仁青训出身世界冠军中卫", 1, None),
        ("Jupp Heynckes", "尤普·海因克斯", "1987–1991, 2011–2013, 2017–2018", "传奇主教练", "4座德甲 · 2013历史首个德国三冠王主帅", 2, None),
        ("Ottmar Hitzfeld", "奥特马尔·希斯菲尔德", "1998–2004, 2007–2008", "传奇主教练", "5座德甲 · 2001欧冠冠军主帅", 1, None),
    ]

    # Add Thiago from training pool if exact_subject_pool_v2 missed him
    thiago_items = [
        it for it in training_pool.get("Training FC Bayern Muenchen", [])
        if "thiago" in it["title"].lower() and "rudy" not in it["title"].lower()
    ]
    if thiago_items:
        subj_pool["Thiago Alcántara"] = thiago_items

    for eng, cn, era, pos, honors, quota, hist_match in LEGENDS_SPEC:
        raw_cands = [it for it in subj_pool.get(eng, []) if is_clean_photo(it)]
        # Prefer Bayern-era photos first for legends
        cands = prioritize_bayern_photos(raw_cands)
        added = 0
        for item in cands:
            if added >= quota or builder.next_no > 240:
                break
            lmeta = {"era": era, "position": pos, "honors": honors}
            if hist_match:
                lmeta["matchDate"], lmeta["opponent"], lmeta["score"] = hist_match
            ok = builder.try_add_card(
                item=item,
                series="legends",
                title=eng.upper(),
                subtitle=f"{era} · CLUB LEGEND",
                subject=eng,
                description=f"拜仁名宿 {eng}（{cn}，效力拜仁：{era}，{pos}）。主要荣誉：{honors}。",
                available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
                numbered_tiers=[50, 25, 10, 5, 1] if added == 0 else [50, 25, 10],
                base_weight=0.9,
                position=pos,
                players=[eng, cn],
                legend_meta=lmeta,
                supports_auto=True,
                supports_relic=True,
                signature_path=sig_map.get(eng),
                relic_style="gold_patch" if added == 0 else "home_red",
            )
            if ok:
                added += 1
        print(f"Legend [{eng}]: {added}/{quota}")

    # Top up legends to 240 if any legend had fewer candidates
    if builder.next_no <= 240:
        for eng, cn, era, pos, honors, quota, hist_match in LEGENDS_SPEC:
            for item in prioritize_bayern_photos([it for it in subj_pool.get(eng, []) if is_clean_photo(it)]):
                if builder.next_no > 240:
                    break
                lmeta = {"era": era, "position": pos, "honors": honors}
                builder.try_add_card(
                    item=item,
                    series="legends",
                    title=eng.upper(),
                    subtitle=f"{era} · CLUB LEGEND",
                    subject=eng,
                    description=f"拜仁名宿 {eng}（{cn}，{era}）珍贵影像记录。",
                    available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
                    numbered_tiers=[50, 25, 10],
                    base_weight=0.85,
                    position=pos,
                    players=[eng, cn],
                    legend_meta=lmeta,
                    supports_auto=True,
                    supports_relic=True,
                    signature_path=sig_map.get(eng),
                    relic_style="home_red",
                )
    print(f"After LEGENDS: next_no = {builder.next_no} (target 241)")

    # =========================================================================
    # 5. CULTURE (18 cards: FCB-241 .. FCB-258)
    # =========================================================================
    def find_by_substr(substr: str):
        for t, it in by_title.items():
            if substr.lower() in t.lower():
                return it
        return None

    CULTURE_FIXED = [
        ("File:Berni Bayern.jpg", "吉祥物伯尼熊", "Official Mascot · Berni", "伯尼熊",
         "拜仁慕尼黑官方吉祥物伯尼熊（Berni），自 2004 年诞生起便活跃于安联球场与玛利亚广场庆典，是球队与球迷之间最具亲和力的红白象征。", None),
        ("File:Edmund otto per KPM, cacatua, berlino 1911.jpg", "冠军鹦鹉卡卡杜", "Meisterpapagei · 幸运护身符", "冠军鹦鹉卡卡杜",
         "2025 年夺冠庆典期间拜仁球员从慕尼黑 Käfer 餐厅“顺走”的瓷质凤头鹦鹉（Kakadu）摆件，此后被全队奉为冠军护身符并登上官方夺冠T恤。",
         "CC0 / Public Domain · 柏林装饰艺术博物馆 KPM 瓷凤头鹦鹉藏品"),
        ("File:FCB-Gebäude Säbener Str.JPG", "赛本纳大街 53 号", "Säbener Straße · 俱乐部总部", "赛本纳大街",
         "位于慕尼黑吉辛区的赛本纳大街（Säbener Straße），集一线队训练场、俱乐部总部与青训中心于一体，是“Mia san Mia”精神的日常发源地。", None),
        ("File:FCB HQ-entrance.JPG", "赛本纳总部正门", "FC Bayern Headquarters", "赛本纳大街",
         "拜仁慕尼黑俱乐部总部入口大楼，见证无数重磅签约、新闻发布与备战早晨。", None),
        ("File:FC Bayern München Servicecenter.jpg", "赛本纳球迷中心", "Servicecenter · Säbener Straße", "赛本纳大街",
         "赛本纳大街基地的球迷服务大厅，每天迎接来自世界各地朝圣的拜仁球迷。", None),
        ("File:Letztes Training von Olli Kahn beim FC Bayern München (10560996875).jpg", "卡恩训练场记忆", "Training Ground · 2008", "赛本纳大街训练场",
         "2008 年 5 月 15 日奥利弗·卡恩在赛本纳大街训练场的最后一练，绿茵草皮留存拜仁代代传承的职业精神。", None),
        ("File:Meisterschaftsfeier FC Bayern 2026.jpg", "玛利亚广场庆典", "Marienplatz · 2026-05-17", "玛利亚广场庆典",
         "2026 年 5 月 17 日慕尼黑玛利亚广场，数万名拜仁球迷高举围巾迎接德甲第 35 冠英雄凯旋。", None),
        ("File:FC Bayern Fanmuseum (403987733).jpg", "拜仁球迷博物馆", "FC Bayern Fanmuseum · Archive", "拜仁球迷博物馆",
         "拜仁球迷博物馆内陈列的珍贵历史球衣、老照片与球迷助威藏品，见证南部之星百年传承。", None),
        ("File:Fans (6247554977).jpg", "弗洛特马宁夜行", "Matchday Walk · Fröttmaning", "拜仁球迷",
         "比赛结束后的弗洛特马宁地铁站步道，满场红白球衣的球迷携手穿行夜色。", None),
        ("File:Denkmal FC Bayern München.jpg", "拜仁建队纪念碑", "Est. 27.02.1900 · Munich", "建队纪念碑",
         "纪念 1900 年 2 月 27 日弗朗茨·约翰等 11 位创始人在慕尼黑吉塞拉咖啡馆创立拜仁慕尼黑的纪念碑。", None),
    ]

    for exact_title, c_title, c_sub, c_subj, c_desc, note_ov in CULTURE_FIXED:
        if builder.next_no > 258:
            break
        item = by_title.get(exact_title) or find_by_substr(exact_title.replace("File:", ""))
        if item:
            is_mascot = "Berni" in exact_title or "cacatua" in exact_title
            builder.try_add_card(
                item=item,
                series="culture",
                title=c_title,
                subtitle=c_sub,
                subject=c_subj,
                description=c_desc,
                available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
                numbered_tiers=[50, 25, 10, 5, 1],
                base_weight=0.9,
                note_override=note_ov,
                supports_auto=False,
                supports_relic=is_mascot,
                relic_style="gold_patch" if is_mascot else "home_red",
            )

    # Strict 1-to-1 curated Säbener Straße & Allianz Arena exterior landmarks (no cyclic labels)
    CULTURE_LANDMARKS_CURATED = [
        ("File:FCB-Trainingsplatz.JPG", "赛本纳训练基地", "Säbener Straße · Training Pitch", "赛本纳大街",
         "位于慕尼黑赛本纳大街 53 号的拜仁一线队室外训练场与基地建筑实景，是球队日常备战的大本营。"),
        ("File:FCB-Gebäude und Trainingsgelände.JPG", "赛本纳基地建筑群", "Säbener Straße · Club Complex", "赛本纳大街",
         "慕尼黑吉辛区赛本纳大街拜仁俱乐部大楼与外场训练区风貌。"),
        ("File:FC Bayern München offices and shop.jpeg", "赛本纳办公与商店", "FC Bayern Shop · Säbener Straße", "赛本纳大街",
         "赛本纳大街拜仁官方办公区与球迷周边商店实景。"),
        ("File:2017-11-19 AllianzArena (26752975359).jpg", "安联球场红夜立面", "Allianz Arena · Red Night Exterior", "安联球场",
         "夜幕下点亮经典拜仁红外墙灯光的安联球场弧形外立面，菱形气垫在慕尼黑夜空中格外醒目。"),
        ("File:Allianz Arena (389465926).jpg", "安联球场红光夜景", "Allianz Arena · Red Illumination", "安联球场",
         "比赛之夜整座安联球场外墙亮起炽热拜仁红光，映照球场外围通道与夜空。"),
        ("File:Allianz Arena (6224962315).jpg", "安联标志灯牌与外墙", "Allianz Arena · Iconic Facade", "安联球场",
         "近景视角下的安联球场标志灯牌与发光红白菱形 ETFE 气垫外墙。"),
        ("File:Allianz Arena (6225481122).jpg", "安联菱格气垫特写", "ETFE Facade · Red Diamonds", "安联球场",
         "由 2,760 块发光菱形气垫组成的安联球场外墙近景，展现标志性的拜仁红纹理。"),
        ("File:Allianz Arena (6225481484).jpg", "安联红色气垫穹顶", "Red Fortress · Night Glow", "安联球场",
         "夜战时通体流光溢彩的安联球场红宝石外观，是欧洲足坛极具辨识度的主场建筑地标。"),
        ("File:Allianz Arena after soccer game.jpg", "安联散场红夜远景", "Allianz Arena · Post-Match Night", "安联球场",
         "比赛结束后的慕尼黑夜色中，远处依然亮起拜仁红灯光的安联球场剪影。"),
        ("File:Allianz Arena (6225481306).jpg", "安联外立面红夜光影", "Allianz Arena · Red Facade", "安联球场",
         "仰视视角下的安联球场亮红发光菱形气垫外立面，展现现代体育场建筑张力。"),
        ("File:Allianz Arena (6225481806).jpg", "安联夜战外墙剪影", "Allianz Arena · Crimson Glow", "安联球场",
         "夜幕下通体泛出深邃红光的安联球场建筑外立面剪影。"),
        ("File:Allianz Arena 2 0 (8573147304).jpg", "安联夜色远景灯影", "Allianz Arena · Munich North", "安联球场",
         "慕尼黑北郊夜色中整座通红点亮的安联球场全景灯光剪影。"),
    ]
    for exact_title, t_cn, t_sub, t_subj, t_desc in CULTURE_LANDMARKS_CURATED:
        if builder.next_no > 258:
            break
        it = by_title.get(exact_title)
        if it:
            builder.try_add_card(
                item=it,
                series="culture",
                title=t_cn,
                subtitle=t_sub,
                subject=t_subj,
                description=t_desc,
                available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
                numbered_tiers=[50, 25, 10, 5],
                base_weight=0.85,
            )
    print(f"After CULTURE: next_no = {builder.next_no} (target 259)")

    # =========================================================================
    # 6. TROPHIES (22 cards: FCB-259 .. FCB-280)
    # =========================================================================
    # Authentic Bayern celebrations, Meisterschale, DFB-Pokal, Supercup & Bayern Museum trophies ONLY.
    TROPHY_ENTRIES = [
        (
            by_title.get("File:FC Bayern Meisterschaftsfeier 2026.jpg"),
            "2025–26 德甲第35冠",
            "35th German Championship · Marienplatz",
            "德甲冠军（第35冠）",
            "2025–26 赛季孔帕尼率拜仁在德甲 34 轮狂轰 122 球夺得队史第 35 座德国顶级联赛冠军（4月19日提前夺冠，5月16日收官捧盘），5月17日全队登上玛利亚广场欢庆。",
            {"competition": "德国足球甲级联赛（第35冠）", "season": "2025–26", "liftDate": "2026-05-16 / 2026-05-17", "venue": "安联球场 & 玛利亚广场"},
        ),
        (
            next((it for it in gfng_pool if "2277877644" in it["title"]), None),
            "德国杯第21冠",
            "2025–26 DFB-Pokal · Berlin",
            "德国杯冠军（第21冠）",
            "2026 年 5 月 23 日柏林奥林匹克球场德国杯决赛，队长诺伊尔率全队高高举起德国杯金杯，拜仁第 21 次夺得德国杯加冕国内双冠王。",
            {"competition": "德国杯 DFB-Pokal（第21冠）", "season": "2025–26", "liftDate": "2026-05-23", "venue": "柏林奥林匹克体育场"},
        ),
        (
            next((it for it in gfng_pool if "2277881472" in it["title"]), None),
            "凯恩柏林捧起德国杯",
            "Harry Kane · DFB-Pokal Champion 2026",
            "德国杯冠军（第21冠）",
            "2026 年 5 月 23 日柏林奥林匹克球场，哈里·凯恩手捧德国杯金杯与球迷共同庆祝赛季国内双冠荣耀。",
            {"competition": "德国杯 DFB-Pokal（第21冠）", "season": "2025–26", "liftDate": "2026-05-23", "venue": "柏林奥林匹克体育场"},
        ),
        (
            next((it for it in gfng_pool if "eintracht-frankfurt-v-fc-bayern-munchen-bundesliga-24" in it["title"].lower()), None) or by_title.get("File:Meisterschale und DFB-Pokal, 2024-08-10, Saisoneröffnung Bayer 04, Leverkusen (1).jpg"),
            "德甲冠军银盘特写",
            "2025–26 Bundesliga · 122 Goals Record",
            "德甲冠军银盘",
            "安联球场内金光熠熠的德甲冠军银盘（Meisterschale）。拜仁慕尼黑在 2025–26 赛季打破队史单赛季进球纪录（122球）强势加冕。",
            {"competition": "德国足球甲级联赛 Meisterschale", "season": "2025–26", "liftDate": "2026-05-16", "venue": "慕尼黑安联球场"},
        ),
        (
            next((it for it in gfng_pool if "vfb-stuttgart-v-fc-bayern-munchen-franz-beckenbauer-supercup-2025-2-scaled" in it["title"].lower()), None) or by_title.get("File:2022-07-30 Fußball, Männer, DFL-Supercup, RB Leipzig - FC Bayern München 1DX 3143 by Stepro.jpg"),
            "2025 德国超级杯",
            "Franz Beckenbauer Supercup · 2–1 Stuttgart",
            "德国超级杯冠军",
            "2025 年 8 月 16 日在斯图加特进行的 2025 弗朗茨·贝肯鲍尔超级杯中，拜仁 2–1 击败斯图加特，凯恩与全队捧起赛季首座冠军奖杯。",
            {"competition": "弗朗茨·贝肯鲍尔超级杯", "season": "2025–26", "liftDate": "2025-08-16", "venue": "斯图加特 MHP 竞技场"},
        ),
        (
            by_title.get("File:FC Bayern Balkon.jpg"),
            "2024–25 德甲第34冠",
            "34th German Championship · 2025-05-18",
            "德甲冠军（第34冠）",
            "2025 年 5 月 18 日慕尼黑市政厅阳台，拜仁慕尼黑全队展示第 34 座德甲冠军银盘，卡恩之后凯恩职业生涯首座顶级联赛冠军。",
            {"competition": "德国足球甲级联赛（第34冠）", "season": "2024–25", "liftDate": "2025-05-18", "venue": "慕尼黑市政厅阳台"},
        ),
        (
            by_title.get("File:FC Bayern Herren Balkon.jpg"),
            "2025 市政厅阳台庆典",
            "Marienplatz Balcony · 2025",
            "德甲冠军（第34冠）",
            "2025 年 5 月 18 日拜仁男足在慕尼黑新市政厅阳台上向广场球迷挥手致意，红白彩带漫天飞舞。",
            {"competition": "德国足球甲级联赛", "season": "2024–25", "liftDate": "2025-05-18", "venue": "慕尼黑玛利亚广场"},
        ),
        (
            by_title.get("File:FC Bayern München Marienplatz.jpg"),
            "玛利亚广场盛典",
            "Marienplatz Crowd · 2025",
            "德甲冠军庆典",
            "慕尼黑玛利亚广场挤满身穿红白球衣的拜仁球迷，共同见证第 34 冠市政厅盛典。",
            {"competition": "德国足球甲级联赛", "season": "2024–25", "liftDate": "2025-05-18", "venue": "慕尼黑玛利亚广场"},
        ),
        (
            by_title.get("File:FC Bayern München Empfang.jpg"),
            "市政厅金牌大厅授礼",
            "Munich Town Hall · 2025",
            "德甲男女足双料冠军",
            "2025 年 5 月慕尼黑市长迪特尔·赖特在市政厅接见拜仁男女足双料冠军成员并颁发纪念礼。",
            {"competition": "德国足球甲级联赛", "season": "2024–25", "liftDate": "2025-05-18", "venue": "慕尼黑新市政厅"},
        ),
        (
            by_title.get("File:Bayern hattrick champions league trophies.jpg"),
            "1974–76 欧冠三连冠",
            "European Cup Hat-Trick · 1974–1976",
            "欧冠三连冠（1974–1976）",
            "贝肯鲍尔与盖德·穆勒率领的黄金拜仁在 1974、1975、1976 年连续三年夺得欧洲冠军杯，得以永久保留三座大耳朵杯荣耀。",
            {"competition": "欧洲冠军杯（三连冠）", "season": "1973–76", "liftDate": "1976-05-12", "venue": "布鲁塞尔 / 巴黎 / 格拉斯哥"},
        ),
        (
            by_title.get("File:Christian Ude 2760.jpg"),
            "2013 历史三冠王",
            "Historic Treble · 2012–13",
            "2013 三冠王（欧冠·德甲·德国杯）",
            "2013 年海因克斯率队拿下德国足坛历史上首个男足三冠王，穆尼黑市政厅展示三冠王奖杯风采。",
            {"competition": "欧洲冠军联赛 & 国内双冠", "season": "2012–13", "liftDate": "2013-06-02", "venue": "慕尼黑新市政厅"},
        ),
        (
            by_title.get("File:Bayern Munchen 2013.jpg"),
            "2013 欧洲超级杯",
            "UEFA Super Cup · Prague",
            "欧洲超级杯冠军",
            "2013 年 8 月 30 日布拉格伊甸园球场，拜仁点球击败切尔西首次捧起欧洲超级杯。",
            {"competition": "欧洲超级杯 UEFA Super Cup", "season": "2013–14", "liftDate": "2013-08-30", "venue": "布拉格伊甸园竞技场"},
        ),
        (
            by_title.get("File:2014-05-18-Pierre Emile Højbjerg.jpg"),
            "2014 德国双冠王",
            "Domestic Double · Marienplatz",
            "德甲 & 德国杯双冠王",
            "2014 年 5 月 18 日拜仁在玛利亚广场市政厅阳台庆祝德甲与德国杯双冠，年轻球员手举德国杯金杯致意。",
            {"competition": "德国杯 DFB-Pokal", "season": "2013–14", "liftDate": "2014-05-18", "venue": "慕尼黑玛利亚广场"},
        ),
        (
            by_title.get("File:FC-Bayern - Double 9239.jpg"),
            "2014 双冠阳台庆典",
            "Double Celebration · 2014",
            "2014 双冠王",
            "2014 年 5 月 18 日拜仁慕尼黑双冠庆典现场，全队在市政厅阳台上共同举杯。",
            {"competition": "德甲 & 德国杯双冠王", "season": "2013–14", "liftDate": "2014-05-18", "venue": "慕尼黑玛利亚广场"},
        ),
        (
            by_title.get("File:2016-05-15 Lahm -Rummenigge - Starke 2346.JPG"),
            "2016 德甲四连冠",
            "Four-in-a-Row Bundesliga · 2016",
            "德甲四连冠（2013–2016）",
            "2016 年 5 月 15 日，队长菲利普·拉姆与鲁梅尼格在市政厅共同高举 Meisterschale，成就德甲史无前例的四连冠。",
            {"competition": "德国足球甲级联赛（第26冠）", "season": "2015–16", "liftDate": "2016-05-15", "venue": "慕尼黑玛利亚广场"},
        ),
        (
            by_title.get("File:2016-05-15 Mueller - reiter 2439.JPG"),
            "2016 穆勒夺冠夜",
            "Müller · 26th League Title",
            "德甲冠军（第26冠）",
            "2016 年 5 月 15 日托马斯·穆勒身着冠军纪念衫亮相玛利亚广场，与球迷共庆德甲四连冠。",
            {"competition": "德国足球甲级联赛", "season": "2015–16", "liftDate": "2016-05-15", "venue": "慕尼黑玛利亚广场"},
        ),
        (
            by_title.get("File:2022-07-30 Fußball, Männer, DFL-Supercup, RB Leipzig - FC Bayern München 1DX 3386 by Stepro (Manuel Neuer).jpg"),
            "2022 德国超级杯",
            "2022 DFL-Supercup · 5–3 Leipzig",
            "德国超级杯冠军",
            "2022 年 7 月 30 日拜仁 5–3 击败 RB 莱比锡夺得队史第 10 座德国超级杯冠军。",
            {"competition": "德国超级杯 DFL-Supercup", "season": "2022–23", "liftDate": "2022-07-30", "venue": "莱比锡红牛竞技场"},
        ),
        (
            by_title.get("File:2022-07-30 Fußball, Männer, DFL-Supercup, RB Leipzig - FC Bayern München 1DX 3258 by Stepro.jpg"),
            "诺伊尔举起超级杯",
            "Neuer Lifts DFL-Supercup · 2022",
            "德国超级杯冠军",
            "2022 年 7 月 30 日，拜仁队长诺伊尔率队捧起新赛季首冠。",
            {"competition": "德国超级杯 DFL-Supercup", "season": "2022–23", "liftDate": "2022-07-30", "venue": "莱比锡红牛竞技场"},
        ),
        (
            by_title.get("File:Tschammer-Pokal Trophy 01.jpg"),
            "1957 德国杯银杯",
            "FC Bayern Museum · Heritage Cup",
            "德国杯历史传承",
            "安联球场拜仁体验世界博物馆陈列的传统德国杯银杯复刻珍品，见证南部之星百年杯赛传统。",
            {"competition": "德国杯历史馆藏", "season": "历史传承", "liftDate": "1957-12-29", "venue": "拜仁博物馆 · 安联球场"},
        ),
    ]

    for item, t_title, t_sub, t_subj, t_desc, tmeta in TROPHY_ENTRIES:
        if builder.next_no > 280:
            break
        if not item:
            continue
        is_recent = "2025" in t_title or "2025–26" in t_sub or "凯恩" in t_title
        builder.try_add_card(
            item=item,
            series="trophies",
            title=t_title,
            subtitle=t_sub,
            subject=t_subj,
            description=t_desc,
            available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
            numbered_tiers=[25, 10, 5, 1],
            base_weight=0.92 if is_recent else 0.82,
            players=["Harry Kane", "哈里·凯恩"] if "凯恩" in t_title else None,
            trophy_meta=tmeta,
            supports_auto=True,
            supports_relic=True,
            signature_path=sig_map.get("Harry Kane") if is_recent else sig_map.get("Philipp Lahm"),
            relic_style="gold_patch",
        )

    # Top up remaining trophy cards up to 280 from real Bayern championship celebrations & silverware
    extra_trophy_cands = [
        (next((it for it in gfng_pool if "paris-saint-germain-v-bayern-munich-uefa-champions-league-final" in it["title"].lower()), None),
         "2020 欧冠全胜六冠王", "2020 UCL Champions · Lisbon", "欧冠冠军（第6冠）", "2020年8月23日里斯本光明球场，拜仁全胜战绩夺得队史第6座欧冠冠军奖杯，加冕历史六冠王。", "2019–20", "2020-08-23", "里斯本光明球场"),
        (next((it for it in gfng_pool if "fc-bayern-muenchen-v-fc-augsburg-bundesliga-6" in it["title"].lower()), None),
         "格雷茨卡怀抱沙拉盘", "Meisterschale · Allianz Arena", "德甲冠军银盘", "拜仁中场格雷茨卡赛后怀抱德甲冠军银盘庆祝球队夺得联赛冠军荣耀。", "2024–25", "2025-05-10", "慕尼黑安联球场"),
        (next((it for it in gfng_pool if "fc-bayern-munchen-v-borussia-monchengladbach-bundesliga-18" in it["title"].lower()), None),
         "穆勒与德甲冠军银盘", "Thomas Müller · Meisterschale", "德甲第34冠", "拜仁传奇 Thomas Müller（托马斯·穆勒）在安联主场高举第13座个人德甲冠军银盘与球迷同庆。", "2024–25", "2025-05-10", "慕尼黑安联球场"),
        (next((it for it in gfng_pool if "teams-celebrate-winning-the-leagues-scaled" in it["title"].lower()), None),
         "凯恩捧起德甲银盘", "Harry Kane · Meisterschale 2025", "德甲冠军银盘", "2025年5月18日慕尼黑市政厅，Harry Kane 手捧职业生涯首座德甲冠军银盘庆祝夺冠。", "2024–25", "2025-05-18", "慕尼黑新市政厅"),
        (next((it for it in gfng_pool if "fc-bayern-muenchen-teams-celebrate-winning-the-leagues-2" in it["title"].lower()), None),
         "赫内斯见证夺冠庆典", "Uli Hoeneß · Champions Celebration 2025", "德甲冠军庆典", "2025年5月拜仁德甲冠军庆典现场，名誉主席 Uli Hoeneß 出席见证球队重夺德甲银盘。", "2024–25", "2025-05-18", "慕尼黑新市政厅"),
        (next((it for it in gfng_pool if "franz-beckenbauer-supercup-2025-1-1-scaled" in it["title"].lower()), None),
         "迪亚斯超级杯建功", "2025 Supercup · Goalscorer", "德国超级杯冠军", "2025年8月16日弗朗茨·贝肯鲍尔超级杯，Luis Díaz 攻入关键第二球助拜仁2–1捧杯。", "2025–26", "2025-08-16", "斯图加特 MHP 竞技场"),
        (next((it for it in gfng_pool if "borussia-dortmund-v-fc-bayern-munchen-franz-beckenbauer-supercup-scaled" in it["title"].lower()), None),
         "贝肯鲍尔超级杯胜局", "Franz Beckenbauer Supercup", "德国超级杯冠军", "Michael Olise 在德国超级杯赛场破门庆祝，助拜仁不断延续超级杯王者统治力。", "超级杯荣誉", "2025-08-16", "德国超级杯赛场"),
        (by_title.get("File:DFL Ligapokal 01.jpg"),
         "德国联赛杯冠军奖杯", "DFL-Ligapokal · Record 6 Wins", "德国联赛杯（6冠纪录）", "拜仁慕尼黑创纪录 6 次夺得德国联赛杯，俱乐部荣誉陈列室珍藏冠军奖杯。", "1997–2007", "2007-07-28", "莱比锡"),
        (by_title.get("File:Trophäen. (35275204581).jpg"),
         "拜仁俱乐部冠军陈列", "FC Bayern Museum · Trophies", "俱乐部冠军荣誉", "拜仁慕尼黑荣誉展厅内成排陈列的联赛银盘、德国杯与国际大赛奖杯。", "历史传承", "2026-05-16", "拜仁博物馆 · 安联球场"),
        (by_title.get("File:FC Bayern Munich, Allianz Arena Stadium 10.jpg"),
         "2013 历史五冠王展柜", "Rekordjahr 2013 · Museum Display", "2013 历史五冠王", "2013 创纪录年份专柜集中展示欧冠、德甲、德国杯、欧洲超级杯与世俱杯五座金杯。", "2012–13", "2013-12-21", "拜仁博物馆 · 安联球场"),
        (by_title.get("File:Replica of Viktoria.JPG"),
         "1932 队史首冠维多利亚杯", "1932 German Champions · Viktoria", "1932 德国足球首冠", "1932 年拜仁慕尼黑首夺德国全国冠军所捧起的维多利亚女神冠军奖杯复刻珍品。", "1931–32", "1932-06-12", "纽伦堡 / 拜仁博物馆"),
        (by_title.get("File:Replik des DFL Supercup, FC Bayern Erlebniswelt.jpg"),
         "德国超级杯官方展杯", "DFL-Supercup · FC Bayern Museum", "德国超级杯荣誉", "安联球场拜仁体验世界博物馆展出的德国超级杯冠军银杯珍藏。", "2010–2025", "2025-08-16", "拜仁博物馆 · 安联球场"),
        (by_title.get("File:DFL Ligapokal 02.jpg"),
         "联赛杯冠军奖杯珍藏", "DFL-Ligapokal · Trophy Vault", "德国联赛杯（6冠纪录）", "拜仁慕尼黑创纪录 6 次称雄德国联赛杯所留存的官方奖杯馆藏。", "1997–2007", "2007-07-28", "拜仁博物馆 · 安联球场"),
        (by_title.get("File:2022-07-30 Fußball, Männer, DFL-Supercup, RB Leipzig - FC Bayern München 1DX 3143 by Stepro.jpg"),
         "2022 超级杯金杯与用球", "2022 DFL-Supercup Trophy", "德国超级杯冠军", "2022 年德国超级杯赛前场边陈列的官方冠军奖杯与决赛比赛用球。", "2022–23", "2022-07-30", "莱比锡红牛竞技场"),
        (next((it for it in gfng_pool if "fc-bayern-munchen-v-rb-leipzig-dfb-cup-quarter-final-scaled" in it["title"].lower()), None),
         "2026 德国杯淘汰赛胜局", "2025–26 DFB-Pokal · Quarter-Final", "德国杯冠军（第21冠）", "2026 年 2 月 11 日安联球场德国杯 1/4 决赛击败莱比锡后，拜仁全队相拥庆祝挺进四强并最终夺冠。", "2025–26", "2026-02-11", "慕尼黑安联球场"),
        (next((it for it in gfng_pool if "fc-bayern-munchen-v-vfb-stuttgart-dfb-cup-final-2026-2-scaled" in it["title"].lower()), None),
         "柏林德国杯决赛盛景", "2025–26 DFB-Pokal Final · Berlin", "德国杯冠军（第21冠）", "2026 年 5 月 23 日柏林奥林匹克球场德国杯决赛前夕，看台上的拜仁球迷展示冠军助威横幅与红白旗帜。", "2025–26", "2026-05-23", "柏林奥林匹克体育场"),
        (next((it for it in gfng_pool if "fc-bayern-munchen-v-borussia-dortmund-bundesliga-1-10-scaled" in it["title"].lower()), None),
         "国家德比制胜狂欢", "2025–26 Bundesliga Champions Run", "德甲第35冠征程", "2025–26 赛季德甲国家德比关键胜局，哈里·凯恩赛后激动庆祝全取三分，为第35座联赛冠军奠定关键积分优势。", "2025–26", "2025-10-18", "慕尼黑安联球场"),
        (by_title.get("File:Eröffnungszeremonie Wembley 2013.jpg"),
         "2013 温布利欧冠决赛夜", "Wembley 2013 · UCL Champions", "2013 欧冠冠军（第5冠）", "2013 年 5 月 25 日伦敦温布利大球场欧冠决赛盛大开幕式，拜仁最终 2–1 登顶欧洲之巅。", "2012–13", "2013-05-25", "伦敦温布利大球场"),
        (by_title.get("File:Meisterfeier.JPG"),
         "慕尼黑全城冠军游行", "Munich Championship Parade", "德甲冠军庆典", "慕尼黑街头与广场化作红白欢乐海洋，数万球迷同庆拜仁捧起德甲银盘。", "冠军庆典", "2016-05-15", "慕尼黑市政厅广场"),
        (by_title.get("File:2022-07-30 Fußball, Männer, DFL-Supercup, RB Leipzig - FC Bayern München 1DX 3381 by Stepro (Joshua Zirkzee y Jamal Musiala).jpg"),
         "穆西亚拉超级杯胜利拥抱", "2022 DFL-Supercup Winners", "德国超级杯冠军", "2022年超级杯决赛终场后，Jamal Musiala 与队友激动相拥共庆赛季首冠。", "2022–23", "2022-07-30", "莱比锡红牛竞技场"),
    ]
    for it, mt_title, mt_sub, mt_comp, mt_desc, mt_season, mt_date, mt_venue in extra_trophy_cands:
        if builder.next_no > 280:
            break
        if not it:
            continue
        builder.try_add_card(
            item=it,
            series="trophies",
            title=mt_title,
            subtitle=mt_sub,
            subject=mt_comp,
            description=mt_desc,
            available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
            numbered_tiers=[25, 10, 5, 1],
            base_weight=0.84,
            players=["Harry Kane", "哈里·凯恩"] if "凯恩" in mt_title else None,
            trophy_meta={
                "competition": mt_comp,
                "season": mt_season,
                "liftDate": mt_date,
                "venue": mt_venue,
            },
            supports_auto=False,
            supports_relic=True,
            relic_style="gold_patch",
        )
    if builder.next_no <= 280:
        safe_tokens = ("trophäen", "ligapokal", "replik", "viktoria", "1dx 337")
        museum_items = [
            it for it in (extra_tc.get("FC Bayern Erlebniswelt", []) + bayern_trophies.get("FC Bayern Museum", []))
            if any(tok in it["title"].lower() for tok in safe_tokens)
        ]
        for it in museum_items:
            if builder.next_no > 280:
                break
            builder.try_add_card(
                item=it,
                series="trophies",
                title="拜仁荣誉陈列殿堂",
                subtitle="FC Bayern Museum · Silverware",
                subject="俱乐部荣誉殿堂",
                description="安联球场拜仁慕尼黑官方博物馆冠军奖杯陈列大厅，展现南部之星辉煌历史。",
                available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
                numbered_tiers=[25, 10, 5, 1],
                base_weight=0.8,
                trophy_meta={
                    "competition": "俱乐部荣誉殿堂",
                    "season": "历史传承",
                    "liftDate": "2026-05-16",
                    "venue": "慕尼黑拜仁博物馆",
                },
                supports_auto=False,
                supports_relic=True,
                relic_style="gold_patch",
            )

    print(f"FINAL CARD COUNT: {len(builder.cards)} (next_no={builder.next_no})")
    CARDS_JSON.parent.mkdir(parents=True, exist_ok=True)
    CARDS_JSON.write_text(json.dumps(builder.cards, ensure_ascii=False, indent=2))
    print(f"Wrote {CARDS_JSON}")


if __name__ == "__main__":
    main()
