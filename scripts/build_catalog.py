#!/usr/bin/env python3
from __future__ import annotations
"""
Build the complete 280-card FC Bayern Munich 2025-26 Team Box catalog
curated to authentic Topps NOW editorial sports photography standards:
  - 001..120 (120): squad      (当季球员 — 2024–26 pro match action & celebrations)
  - 121..170 ( 50): moments    (比赛纪念 — 2024–26 pro match highlights & goals)
  - 171..200 ( 30): duos_team  (双人卡与队卡 — pro multi-player celebrations & XIs)
  - 201..240 ( 40): legends    (拜仁名宿 — in-kit match action & trophy lifts ONLY)
  - 241..258 ( 18): culture    (俱乐部文化 — Allianz Arena, Südkurve choreo, atmosphere)
  - 259..280 ( 22): trophies   (冠军捧杯 — real trophy lifts, confetti & Marienplatz)

Downloads high-res editorial photographs locally into public/cards/FCB-001.jpg..280.jpg,
enforces zero SHA-256 or perceptual dHash/aHash duplicates, enforces zero raw English
Getty datelines on Chinese card backs, and emits src/data/cards.json.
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

UA_WEB = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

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


def clean_text(s: str | None) -> str:
    return re.sub(r"\s+", " ", html.unescape(s or "")).strip()


def norm_ascii(s: str | None) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", clean_text(s)) if not unicodedata.combining(c)
    ).lower()


def item_text(it: dict) -> str:
    return norm_ascii(" ".join([
        it.get("url", ""),
        it.get("title", ""),
        it.get("slug", ""),
        it.get("mediaTitle", ""),
        it.get("alt", ""),
        it.get("caption", ""),
        it.get("description", ""),
    ]))


def canonical_stem(url: str) -> str:
    name = urllib.parse.urlparse(url).path.rsplit("/", 1)[-1].lower()
    name = re.sub(r"-e\d{10,}", "", name)
    name = re.sub(r"-\d+x\d+(-\d+)?", "", name)
    name = re.sub(r"(-scaled)?(-\d+)?\.(jpe?g|png|webp)$", "", name)
    return name


def cache_key_for_url(url: str) -> str:
    return hashlib.sha1(url.encode("utf-8")).hexdigest() + ".jpg"


def fetch_and_process_image(url: str) -> tuple[bytes, int, int, int, int] | None:
    ck = CACHE_DIR / cache_key_for_url(url)
    raw = None
    if ck.exists() and ck.stat().st_size > 8192:
        raw = ck.read_bytes()
    else:
        headers = {"User-Agent": UA_WEB}
        for attempt in range(4):
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=22) as r:
                    raw = r.read()
                if len(raw) > 8192:
                    ck.write_bytes(raw)
                    break
            except Exception as e:
                wait = 1.0 * (attempt + 1)
                if "429" in str(e):
                    wait = 3.5 * (attempt + 1)
                time.sleep(wait)
        if not raw:
            return None

    try:
        with Image.open(io.BytesIO(raw)) as im:
            im = im.convert("RGB")
            w, h = im.size
            if w < 500 or h < 340:
                return None
            max_side = 900
            if max(w, h) > max_side:
                if w >= h:
                    nh = max(320, int(h * max_side / w))
                    im = im.resize((max_side, nh), Image.Resampling.LANCZOS)
                else:
                    nw = int(w * max_side / h)
                    if nw < 340:
                        return None
                    im = im.resize((nw, max_side), Image.Resampling.LANCZOS)
            rw, rh = im.size
            if rw < 340 or rh < 320:
                return None
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=86, optimize=True)
            jpg_bytes = buf.getvalue()
            if len(jpg_bytes) < 10000:
                return None
            return jpg_bytes, dhash(im), center_dhash(im, 0.12), center_dhash(im, 0.22), ahash(im)
    except Exception:
        return None


def make_source(item: dict, note_override: str | None = None) -> dict:
    src_url = item.get("url") or item.get("thumburl")
    desc_url = item.get("descriptionurl") or src_url
    artist = clean_text(item.get("artist") or "Getty Images / IMAGO Editorial Archive")
    lic = clean_text(item.get("license") or "Editorial Match Photography")
    title = item.get("title", "")
    return {
        "provider": item.get("provider", "Get Football News Germany"),
        "credit": artist,
        "sourceUrl": src_url,
        "originPage": desc_url,
        "licenseOrNote": note_override or f"{lic} · {title}",
    }


GLOBAL_REJECT_FRAGMENTS = (
    # Off-subject, wrong club, women/youth, 2026-27 future fixtures, suits/trainings
    "women", "frauen", "google-pixel", "google pixel", "lohmann", "zadrazil",
    "schuller", "schüller", "oberdorf", "stanway", "naschenweng", "caruso",
    "regionalliga", "bayern-ii", "muenchen-ii", "munchen-ii",
    "bundesliga-2026-27", "bundesliga 2026/27", "champions-league-2026-27",
    "dfb-cup-2026-27", "hertha-bsc-dfb-cup-2026-27", "saison 2026/2027",
    "oktoberfest", "lederhosen", "press-conference", "press conference",
    "pressekonferenz", "training-session", "training session", "warming up",
    "warm-up", "warm up", "looks on, while sitting", "looks on while sitting",
    "sits in the stands", "watching from the stands", "special exhibition",
    "bildschirmfoto", "fotomontage", "editors note", "composite of images",
    "previews", "unsplash", "football-on-grass", "ggfnsquare", "ggfnwhitesquare",
    "ko itakura", "fc schalke 04", "47484271-scaled", "47482588", "47482593",
    "arminia bielefeld", "patrik schick", "edmond tapsoba", "fabian huerzeler",
    "patrick mainka", "ismael saibari", "alex grimaldo", "budu zivzivadze",
    "daniel peretz representing hamburg", "charles de ketelaere",
    "anthony gordon", "newcastle-united", "psv-eindhoven-v-ssc-napoli",
    "whitecaps", "real-salt-lake", "world cup", "world-cup", "euro-202",
    "euro 202", "nations league", "nations-league", "three lions",
    "of england", "england v ", " v england", "england national",
    "tottenham", "chelsea", "liverpool", "france-v-", "v-germany", "germany-v-",
    "austria v ", " v austria", "austria national", "group-j-fifa",
    "keep off the pitch", "betreten verboten", "annual general meeting",
    "memorial-service", "beckenbauer-statue", "denkmal-an-gerd",
    "25-11-2021-fc-bayern-jahreshauptversammlung", "karl-heinz-rummenigge-das-aktuelle",
    "hainer-vertrag", "gettyimages-492903636", "rummenigge-fanshop",
    "paul-breitner.jpg", "sepp-liga.jpg", "franz-beckenbauer-1.jpg",
    "kaiser-fcb.jpg", "imago000054304h", "imago0006320470h",
    # Flagged in v5 5-sheet audit (opponent heroes, Bayern Women Sevens, coach portraits, awkward crops)
    "world-sevens", "alexander straus", "niko kovac", "of bayer leverkusen",
    "luka vuskovic", "finn dahmen", "robert glatzel", "haris tabakovic",
    "julian brandt", "robin hranac", "fisnik asllani", "lautaro martinez",
    "hamburger-sv-v-vfb-stuttgart", "fc-st-pauli-v-borussia-monchengladbach",
    "eintracht-frankfurt-v-borussia-dortmund", "fc-st-pauli-v-tsg-hoffenheim",
    "sv-werder-bremen-v-fc-bayern-munchen-bundesliga-12-scaled.jpg",
    "vfb-stuttgart-v-fc-bayern-munchen-bundesliga-18-scaled.jpg",
    "fc-bayern-munchen-v-eintracht-frankfurt-bundesliga-7-scaled.jpg",
    "sv-werder-bremen-v-fc-bayern-munchen-bundesliga-1-3-scaled.jpg",
    "1-fsv-mainz-05-v-fc-bayern-munchen-bundesliga-1-2-scaled.jpg",
    "fc-bayern-munchen-v-club-brugge-kv-uefa-champions-league-2025-26-league-phase-md3-3-scaled.jpg",
    "franz-beckenbauer-und-sepp-maier.jpg",
    "bayern-munich-v-barcelona-franz-beckenbauer-cup.jpg",
    "borussia-dortmund-v-fc-bayern-muenchen-dfl-supercup-2016.jpg",
    "fc-bayern-munich-players-celebrate.jpg",
    "uefa-champions-league-bayern-munich-v-real-madrid.jpg",
    "max eberl", "board member for sport", "sporting director",
    "nagelsmann", "back in 2022", "mosquera",
    "gettyimages-621211476-lahmmuelleralaba.jpg",
    "1520095-scaled-e1631817744706.jpg",
    "1-fc-koln-v-fc-bayern-munchen-bundesliga-12-scaled.jpg",
    "fc-bayern-munchen-v-1-fc-heidenheim-1846-bundesliga-2-1-scaled.jpg",
    "fc-bayern-munchen-v-rb-leipzig-bundesliga-18-scaled.jpg",
    # Previous visual-audit exclusions
    "paris-saint-germain-v-fc-bayern-munchen-uefa-champions-league-2025-26-league-phase-md4-scaled.jpg",
    "fc-bayern-munchen-v-1-fc-union-berlin-bundesliga-1-5-scaled-e1778052320148.jpg",
    "paris-saint-germain-v-fc-bayern-munchen-uefa-champions-league-2025-26-league-phase-md4-3-scaled.jpg",
    "bayer-04-leverkusen-v-fc-bayern-munchen-bundesliga-3-3-scaled.jpg",
    "bayer-04-leverkusen-v-fc-bayern-munchen-bundesliga-23-scaled.jpg",
    "fc-bayern-munchen-v-paris-saint-germain-uefa-champions-league-2025-26-semi-final-second-leg-1-scaled-e1778136663192.jpg",
    "fc-bayern-munchen-v-hamburger-sv-bundesliga-4-scaled.jpg",
    "atalanta-bc-v-fc-bayern-munchen-uefa-champions-league-2025-26-round-of-16-first-leg-1-1-scaled.jpg",
    "fc-bayern-munchen-v-eintracht-frankfurt-bundesliga-15.jpg",
    "fc-bayern-munchen-v-bayer-04-leverkusen-bundesliga-2-4-scaled.jpg",
    "paris-saint-germain-v-fc-bayern-munchen-uefa-champions-league-2025-26-league-phase-md4-1-scaled.jpg",
    "atalanta-bc-v-fc-bayern-munchen-uefa-champions-league-2025-26-round-of-16-first-leg-2-scaled.jpg",
    "1-fc-heidenheim-1846-v-fc-bayern-munchen-bundesliga-7-scaled.jpg",
    "transparent-protest", "imago1067892595",
    # Flagged in v7 5-sheet audit & semantic editorial quality filters
    "fails to make a save", "fails to save", "looks dejected", "dejected",
    "warms up", "as a substitute", "reacts to referee", "reacts towards referee",
    "paul wanner", "inspects teammate", "looks on following", "looks on after",
    "tsg-hoffenheim-v-fc-bayern-munchen-bundesliga-13-scaled.jpg",
    "fc-bayern-munchen-v-borussia-monchengladbach-bundesliga-1-4-scaled.jpg",
    "rb-leipzig-v-fc-bayern-munchen-bundesliga-23-scaled.jpg",
    "eintracht-frankfurt-v-fc-bayern-munchen-bundesliga-21-scaled.jpg",
    "hamburger-sv-v-fc-bayern-munchen-bundesliga-4-scaled.jpg",
    "fc-bayern-munchen-v-paris-saint-germain-uefa-champions-league-2025-26-semi-final-second-leg-2-1-scaled-e1778261708355.jpg",
    "vfb-stuttgart-v-fc-bayern-munchen-bundesliga-16-scaled.jpg",
    "fc-bayern-munchen-v-1-fsv-mainz-05-bundesliga-9-scaled.jpg",
    "fc-bayern-munchen-v-1-fc-union-berlin-bundesliga-scaled.jpg",
    "fc-bayern-munchen-v-fc-st-pauli-1910-bundesliga-3-scaled.jpg",
    "vfb-stuttgart-v-fc-bayern-munchen-bundesliga-10-scaled.jpg",
    "fc-barcelona-v-fc-bayern-munchen-uefa-champions-league-2024-25-league-phase-md3-4-scaled.jpg",
    "fc-bayern-munchen-v-real-madrid-cf-uefa-champions-league-2025-26-quarter-final-second-leg-3-scaled.jpg",
    "psv-eindhoven-v-fc-bayern-munchen-uefa-champions-league-2025-26-league-phase-md8-scaled.jpg",
    "sv-werder-bremen-v-fc-bayern-munchen-bundesliga-16-scaled.jpg",
    "fc-bayern-munchen-v-rb-leipzig-bundesliga-23-scaled.jpg",
)


def is_rejected(item: dict) -> bool:
    hay = item_text(item)
    if "teams-celebrate-winning-the-leagues-scaled" in hay:
        return False
    if "nicolas jackson playing for bundesliga loan club bayern munich" in hay:
        return False
    if any(tok in hay for tok in GLOBAL_REJECT_FRAGMENTS):
        return True
    # Reject Getty opponent celebration/hero captions (e.g. "Player of Hamburger SV celebrates")
    cap = norm_ascii(clean_text(item.get("caption") or item.get("description") or ""))
    if re.search(r"\bof (?!fc bayern|bayern|munchen|muenchen)[a-z0-9.\- ]{3,32}\b (celebrates|celebrate|scores|scoring|applauds|lifts)", cap):
        return True
    return False


def merge_pro_pools() -> list[dict]:
    pro = load_json("pro_editorial_pool.json")
    gfng = load_json("editorial_2526_pool.json")
    if not isinstance(pro, list):
        pro = []
    if not isinstance(gfng, list):
        gfng = []

    by_stem: dict[str, dict] = {}
    for src in (gfng + pro):
        url = src.get("url") or src.get("thumburl") or ""
        if not url or is_rejected(src):
            continue
        stem = canonical_stem(url)
        if stem not in by_stem:
            by_stem[stem] = src
        else:
            prev = by_stem[stem]
            prev_cap = len(clean_text(prev.get("caption") or prev.get("description") or ""))
            curr_cap = len(clean_text(src.get("caption") or src.get("description") or ""))
            # Prefer richer Getty dateline caption or higher resolution
            if curr_cap > prev_cap + 15 or (
                curr_cap >= prev_cap and (src.get("width") or 0) > (prev.get("width") or 0)
            ):
                by_stem[stem] = src
    return list(by_stem.values())


# Fragments reserved strictly for Legends / Culture / Trophies so early sections do not steal them
RESERVED_HERO_FRAGMENTS = (
    # Trophies & Marienplatz / Berlin
    "2277877644", "2277881472", "dfb-cup-final-2026-4-scaled", "dfb-cup-final-2026-2-scaled",
    "eintracht-frankfurt-v-fc-bayern-munchen-bundesliga-24", "fcb-meisterschale-aa",
    "fc-bayern-munchen-v-1-fc-koln-bundesliga-scaled",
    "fc-bayern-munchen-v-1-fc-koln-bundesliga-1-1-scaled",
    "franz-beckenbauer-supercup-2025-1-1-scaled",
    "fc-bayern-munchen-v-rb-leipzig-dfb-cup-quarter-final-scaled",
    "teams-celebrate-winning-the-leagues-scaled",
    "mueller-sane",
    "winning-the-bundesliga-championship-at-marienplatz-1-1",
    "fc-bayern-munchen-v-borussia-monchengladbach-bundesliga-18",
    "fc-bayern-muenchen-v-fc-augsburg-bundesliga-6",
    "1-fc-koln-v-fc-bayern-munchen-bundesliga-3-3-scaled",
    "1-fc-koln-v-fc-bayern-munchen-bundesliga-2-2-scaled",
    "paris-saint-germain-v-bayern-munich-uefa-champions-league-final-scaled",
    "fc-bayern-munich-v-fc-sevilla-uefa-super-cup-20201",
    "bayer-04-leverkusen-v-fc-bayern-muenchen-dfb-cup-final-scaled",
    "borussia-dortmund-v-fc-bayern-muenchen-uefa-champions-league-final",
    "fc-bayern-muenchen-champions-league-sieger-2001",
    "luca-ton-1", "1002799461-scaled", "24054126-scaled",
    "fbl-ger-supercup-bayern-munich-dortmund",
    "fc-bayern-muenchen-celebrates-winning-the-bundesliga-scaled",
    # Culture / Berni / Choreos / Allianz Arena
    "gettyimages-628959498-robben", "fcb-rma-choreo", "fcb-choreo-stuggi-2",
    "psg-fcb-choreo", "robben-ribery-batman-choreo-fcbbvb", "fcb-boc-choreo",
    "bayern-augsburg-choreo", "bayern-real-choreo", "franz-choreo-2",
    "landauer_choreo", "arena-suedkurve-fans", "pyro-allianz-arena",
    "champions-league-2025-26-league-phase-md6-1-1-scaled",
    "villarreal-cf-quarter-final-leg-two-uefa-champions-league",
    "allianz-arena-6", "illuminated-allianz-arena-scaled",
    "/bayern-muenchen-v-darmstadt-98-dfb-cup.jpg", "fcb-ultras", "allianz-arena-fans",
    "suedkurve-muenchen-ruhe-nebenblock", "fcb-arena",
    # Vintage Legends
    "47431455-scaled", "9394-1524770680", "franz-wm1974", "1005654841__01",
    "gerd-ballondor", "sepp-maier.jpg", "jordi-cruyff-of-barcelona",
    "getafe-v-bayern-munich", "fc-bayern-munich-players-celebrate.jpg",
    "soccer-c1-final-bayern-munich-valencia", "ottmar-hitzfeld-scaled",
    "mehmet-scholl-celebrates", "bayern-munich-v-werder-bremen",
)


def is_reserved_for_special_series(item: dict) -> bool:
    hay = item_text(item)
    return any(frag in hay for frag in RESERVED_HERO_FRAGMENTS)


OPPONENT_CN = {
    "borussia dortmund": "多特蒙德", "dortmund": "多特蒙德",
    "bayer 04 leverkusen": "勒沃库森", "leverkusen": "勒沃库森",
    "rb leipzig": "RB莱比锡", "leipzig": "RB莱比锡",
    "vfb stuttgart": "斯图加特", "stuttgart": "斯图加特",
    "eintracht frankfurt": "法兰克福", "frankfurt": "法兰克福",
    "borussia monchengladbach": "门兴", "monchengladbach": "门兴",
    "1. fc koln": "科隆", "koln": "科隆", "cologne": "科隆",
    "tsg hoffenheim": "霍芬海姆", "hoffenheim": "霍芬海姆",
    "sport-club freiburg": "弗赖堡", "sc freiburg": "弗赖堡", "freiburg": "弗赖堡",
    "vfl wolfsburg": "沃尔夫斯堡", "wolfsburg": "沃尔夫斯堡",
    "1. fsv mainz": "美因茨", "mainz": "美因茨",
    "fc st. pauli": "圣保利", "st. pauli": "圣保利",
    "sv werder bremen": "云达不莱梅", "werder bremen": "云达不莱梅",
    "1. fc heidenheim": "海登海姆", "heidenheim": "海登海姆",
    "fc augsburg": "奥格斯堡", "augsburg": "奥格斯堡",
    "1. fc union berlin": "柏林联合", "union berlin": "柏林联合",
    "hamburger sv": "汉堡", "vfl bochum": "波鸿", "holstein kiel": "荷尔斯泰因基尔",
    "real madrid": "皇家马德里", "paris saint-germain": "巴黎圣日耳曼",
    "atalanta": "亚特兰大", "club brugge": "布鲁日",
    "union saint-gilloise": "圣吉罗斯联合", "celtic": "凯尔特人",
    "aston villa": "阿斯顿维拉", "barcelona": "巴塞罗那",
    "benfica": "本菲卡", "feyenoord": "费耶诺德",
    "inter": "国际米兰", "internazionale": "国际米兰",
    "arsenal": "阿森纳", "shakhtar donetsk": "顿涅茨克矿工",
    "slovan bratislava": "布拉迪斯拉发", "ssv ulm": "乌尔姆",
    "wehen wiesbaden": "韦恩威斯巴登", "dynamo": "萨格勒布迪纳摩",
    "olympique lyonnais": "里昂",
    "psv eindhoven": "埃因霍温", "psv": "埃因霍温",
}


PLAYER_LOOKUP = [
    ("Harry Kane", "KANE", "哈里·凯恩"),
    ("Michael Olise", "OLISE", "迈克尔·奥利塞"),
    ("Jamal Musiala", "MUSIALA", "贾马尔·穆西亚拉"),
    ("Luis Diaz", "DÍAZ", "路易斯·迪亚斯"),
    ("Joshua Kimmich", "KIMMICH", "约书亚·基米希"),
    ("Manuel Neuer", "NEUER", "曼努埃尔·诺伊尔"),
    ("Lennart Karl", "KARL", "伦纳特·卡尔"),
    ("Aleksandar Pavlovic", "PAVLOVIĆ", "亚历山大·帕夫洛维奇"),
    ("Leon Goretzka", "GORETZKA", "莱昂·格雷茨卡"),
    ("Dayot Upamecano", "UPAMECANO", "达约特·于帕梅卡诺"),
    ("Jonathan Tah", "TAH", "若纳坦·塔"),
    ("Alphonso Davies", "DAVIES", "阿方索·戴维斯"),
    ("Serge Gnabry", "GNABRY", "塞尔日·格纳布里"),
    ("Konrad Laimer", "LAIMER", "康拉德·莱默尔"),
    ("Kim Min-jae", "KIM", "金玟哉"),
    ("Josip Stanisic", "STANIŠIĆ", "约西普·斯塔尼希奇"),
    ("Raphael Guerreiro", "GUERREIRO", "拉斐尔·格雷罗"),
    ("Tom Bischof", "BISCHOF", "汤姆·比朔夫"),
    ("Jonas Urbig", "URBIG", "约纳斯·乌尔比希"),
    ("Nicolas Jackson", "JACKSON", "尼古拉·雅克松"),
    ("Hiroki Ito", "ITO", "伊藤洋辉"),
    ("Sven Ulreich", "ULREICH", "斯文·乌尔赖希"),
    ("Vincent Kompany", "KOMPANY", "文森特·孔帕尼"),
    ("Thomas Muller", "MÜLLER", "托马斯·穆勒"),
    ("Thomas Mueller", "MÜLLER", "托马斯·穆勒"),
    ("Leroy Sane", "SANÉ", "勒鲁瓦·萨内"),
    ("Kingsley Coman", "COMAN", "金斯利·科曼"),
    ("Eric Dier", "DIER", "埃里克·戴尔"),
]


def detect_opponent_cn(hay: str) -> str:
    for eng, cn in OPPONENT_CN.items():
        if re.search(r"\b" + re.escape(eng) + r"\b", hay):
            return cn
    return "德甲及欧战劲旅"


def detect_competition(hay: str) -> tuple[str, str]:
    if "champions league" in hay or "champions-league" in hay or "eur-c1" in hay:
        return "欧冠联赛", "UEFA CHAMPIONS LEAGUE"
    if "dfb cup" in hay or "dfb-cup" in hay or "pokal" in hay:
        return "德国杯", "DFB-POKAL"
    if "supercup" in hay:
        return "德国超级杯", "SUPERCUP"
    return "德甲联赛", "BUNDESLIGA"


def detect_players_in_caption(it: dict) -> list[tuple[str, str, str]]:
    txt = norm_ascii(clean_text(it.get("caption") or it.get("description") or it.get("alt") or ""))
    found = []
    seen_last = set()
    for asc, last, cn in PLAYER_LOOKUP:
        if last in seen_last:
            continue
        if asc.lower() in txt:
            found.append((asc, last, cn))
            seen_last.add(last)
    return found


def score_matchday_drama(it: dict) -> int:
    hay = item_text(it)
    dt = it.get("date", "")
    s = 0
    if "2025-07-01" <= dt <= "2026-06-30":
        s += 260
    elif "2024-08-01" <= dt < "2025-07-01":
        s += 170
    if any(w in hay for w in ("celebrates scoring", "celebrates his", "scores his team", "scoring")):
        s += 110
    elif any(w in hay for w in ("celebrat", "lifts the", "trophy", "victory", "winner")):
        s += 85
    if any(w in hay for w in ("shoots", "controls the ball", "runs with the ball", "challenges", "saves")):
        s += 35
    if "friendly" in hay or "pre-season" in hay or "telekom cup" in hay:
        s -= 80
    if "injury" in hay or "injured" in hay or "treatment" in hay or "red card" in hay or "yellow card" in hay:
        s -= 140
    if "looks on" in hay or "sits" in hay:
        s -= 90
    return s


class CatalogBuilder:
    def __init__(self):
        self.used_titles = set()
        self.used_stems = set()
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
        if not item or is_rejected(item):
            return False
        tkey = item.get("title", "")
        url = item.get("thumburl") or item.get("url") or ""
        if not url or url in self.used_urls:
            return False
        stem = canonical_stem(url)
        if stem and stem in self.used_stems:
            return False

        res = fetch_and_process_image(url)
        if not res:
            return False
        jpg_bytes, dh, cdh12, cdh22, ah = res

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
            if min_dh <= 9 or (min_dh <= 13 and ah_d <= 8) or (stem and stem == prev_stem):
                return False

        no = self.next_no
        code = f"FCB-{no:03d}"
        out_file = CARDS_OUT_DIR / f"{code}.jpg"
        out_file.write_bytes(jpg_bytes)

        self.used_titles.add(tkey)
        if stem:
            self.used_stems.add(stem)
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


def find_first(pool: list[dict], *frags: str, must_contain: tuple[str, ...] = ()) -> dict | None:
    for frag in frags:
        fl = frag.lower()
        for it in pool:
            hay = item_text(it)
            if fl in hay and all(mc.lower() in hay for mc in must_contain):
                return it
    return None


def main():
    pool = merge_pro_pools()
    print(f"Merged pro Getty/IMAGO pool size: {len(pool)}")
    sig_map = load_json("signatures_map.json")
    builder = CatalogBuilder()

    # =========================================================================
    # 1. SQUAD (120 cards: FCB-001 .. FCB-120) — 100% 2024–26 Pro Editorial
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
    SQUAD_KEYS = {
        "Harry Kane": ["harry kane"],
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
        "Kim Min-jae": ["kim min-jae", "min-jae kim", "minjae kim", "kim min jae"],
        "Josip Stanišić": ["josip stanisic"],
        "Raphaël Guerreiro": ["raphael guerreiro"],
        "Nicolas Jackson": ["nicolas jackson"],
        "Hiroki Ito": ["hiroki ito"],
        "Sven Ulreich": ["sven ulreich"],
        "Vincent Kompany": ["vincent kompany"],
    }
    POS_CODE_MAP = {
        "前锋 ST": "FW", "新星中场/前锋": "AM / FW", "中场 CM": "CM",
        "门将 GK": "GK", "右边锋 RW": "RW", "前腰 CAM": "CAM", "左边锋 LW": "LW",
        "后腰 CDM": "CDM", "中后卫 CB": "CB", "左后卫 LB": "LB",
        "边锋/前腰": "WG / AM", "右后卫/中场": "RB / CM", "后卫 DF": "DF",
        "左后卫/中场": "LB / CM", "主教练 Head Coach": "HEAD COACH",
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

    SQUAD_EXCLUDE_FRAGMENTS = (
        "fc-bayern-munchen-v-1-fc-heidenheim-1846-bundesliga-2-1-scaled.jpg",
        "rb-leipzig-v-fc-bayern-munchen-bundesliga-8-1-scaled.jpg",
        "fc-bayern-munchen-v-rb-leipzig-bundesliga-18-scaled.jpg",
        "fbl-ger-cup-leipzig-bayern-munich.jpg",
        "rb-leipzig-v-fc-bayern-munchen-bundesliga-2.jpg",
    )

    def is_primary_squad_subject(it: dict, eng_name: str, keys: list[str]) -> bool:
        hay_all = item_text(it)
        if any(frag in hay_all for frag in SQUAD_EXCLUDE_FRAGMENTS):
            return False
        raw_cap = html.unescape(it.get("caption") or it.get("description") or "")
        low_cap = norm_ascii(raw_cap)
        # Never pick solo cards where player is absent, hidden, conceding, or technical placeholder
        if any(bad in low_cap for bad in (
            "not pictured", "obscured", "fails to make a save", "according to dfb rules",
            "final appearance for hamburg", "representing hamburg", "while sitting",
        )):
            return False

        # Bare credit captions (IMAGO/Getty without sentence): rely cleanly on alt + mediaTitle + slug
        stripped_cap = low_cap.strip()
        if not stripped_cap or stripped_cap.startswith(("photo:", "foto:", "imago", "getty")):
            meta_txt = norm_ascii(" ".join([it.get("alt") or "", it.get("mediaTitle") or "", it.get("slug") or ""]))
            return any(k in meta_txt for k in keys)

        # Full Getty/editorial sentence: verify player is the leading grammatical subject before verbs/prepositions
        m = re.search(r"[A-Z]{3,}[A-Z0-9,\-\s\u2013\u2014]+:\s*(.+)", raw_cap)
        body = norm_ascii(m.group(1) if m else raw_cap)
        gram_subj = re.split(
            r"\b(celebrates|celebrate|scores|scoring|runs|controls|shoots|gestures|reacts|looks|applauds|waves|hugs|speaks|talks|poses|lifts|battles|challenges|tackles|is challenged|is fouled|vies|competes|duels|in action|during|walks|claps|kicks|passes|heads|blocks|saves|dives)\b",
            body,
        )[0]
        # Only match the FIRST person named before "and" / "," so "Kimmich (L) and Luis Diaz" doesn't assign to Luis Diaz
        gram_first = re.split(r"\band\b|,", gram_subj)[0]
        return any(k in gram_first for k in keys)

    def squad_candidates(eng_name: str, require_recent: bool = True) -> list[dict]:
        keys = SQUAD_KEYS.get(eng_name, [norm_ascii(eng_name)])
        hits = []
        for it in pool:
            if is_reserved_for_special_series(it):
                continue
            dt = it.get("date", "")
            if require_recent and not ("2024-08-01" <= dt <= "2026-06-30"):
                continue
            cap_text = norm_ascii(" ".join([
                it.get("caption") or "", it.get("alt") or "",
                it.get("mediaTitle") or "", it.get("description") or "",
            ]))
            if "bayern" not in cap_text and "munchen" not in cap_text and "muenchen" not in cap_text:
                continue
            if any(t in cap_text for t in ("team photograph", "team photo")):
                continue
            if not is_primary_squad_subject(it, eng_name, keys):
                continue
            if eng_name == "Jonathan Tah" and "of bayer" in cap_text:
                continue
            if eng_name == "Luis Díaz" and "of liverpool" in cap_text:
                continue
            if eng_name == "Tom Bischof" and "of tsg" in cap_text:
                continue
            hits.append(it)
        hits.sort(key=lambda x: (
            # Strongly prioritize true solo hero portraits/celebrations over multi-player teammate huddles
            1 if not any(d in item_text(x) for d in ("with his team mate", "with team mate", "with teammate", "teammates", "team mates", "players celebrate")) else 0,
            score_matchday_drama(x),
            x.get("date", ""),
        ), reverse=True)
        return hits

    # Flagship FCB-001 Harry Kane guarantee (peak celebration in red Bayern kit)
    kane_hero = find_first(
        pool,
        "fc-bayern-munchen-v-1-fc-koln-bundesliga-2-1",
        "fc-bayern-munchen-v-rb-leipzig-bundesliga-2-6",
        "fc-bayern-munchen-v-eintracht-frankfurt-bundesliga-4",
        must_contain=("harry kane", "celebrates"),
    )

    for eng_name, cn_name, jersey, pos, target_cnt, tiers, weight in SQUAD_SPEC:
        cands = squad_candidates(eng_name, require_recent=True)
        if len(cands) < target_cnt:
            cands.extend(squad_candidates(eng_name, require_recent=False))
        if eng_name == "Harry Kane" and kane_hero:
            cands = [kane_hero] + [c for c in cands if c.get("url") != kane_hero.get("url")]

        pos_code = POS_CODE_MAP.get(pos, pos)
        topps_sub = f"#{jersey} · {pos_code} · FC BAYERN" if jersey else f"{pos_code} · FC BAYERN"
        added = 0
        for item in cands:
            if added >= target_cnt or builder.next_no > 120:
                break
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
        print(f"Squad [{eng_name:20s}]: {added}/{target_cnt}")

    if builder.next_no <= 120:
        for eng_name, cn_name, jersey, pos, _, tiers, weight in SQUAD_SPEC:
            if builder.next_no > 120:
                break
            pos_code = POS_CODE_MAP.get(pos, pos)
            topps_sub = f"#{jersey} · {pos_code} · FC BAYERN" if jersey else f"{pos_code} · FC BAYERN"
            for item in squad_candidates(eng_name, require_recent=True):
                if builder.next_no > 120:
                    break
                builder.try_add_card(
                    item=item,
                    series="squad",
                    title=eng_name.upper(),
                    subtitle=topps_sub,
                    subject=eng_name,
                    description=SQUAD_BIOS.get(eng_name, ""),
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
    # 2. MOMENTS (50 cards: FCB-121 .. FCB-170) — 100% 2024–26 Getty/IMAGO Action
    # =========================================================================
    CURATED_MOMENTS = [
        ("tsg-hoffenheim-v-fc-bayern-munchen-bundesliga-1-7", {
            "date": "2025-09-20", "competition": "2025–26 德甲第4轮",
            "opponent": "霍芬海姆", "score": "4–1（客胜）",
            "event": "哈里·凯恩客场上演帽子戏法并冷静命中点球，率领拜仁大胜霍芬海姆",
        }, "凯恩帽子戏法", "Harry Kane"),
        ("vfb-stuttgart-v-fc-bayern-munchen-franz-beckenbauer-supercup-2025-2-scaled", {
            "date": "2025-08-16", "competition": "2025 弗朗茨·贝肯鲍尔超级杯",
            "opponent": "斯图加特", "score": "2–1（夺冠）",
            "event": "路易斯·迪亚斯在斯图加特超级杯破门建功，助拜仁夺得赛季首冠",
        }, "迪亚斯超级杯首球", "Luis Díaz"),
        ("borussia-dortmund-v-fc-bayern-munchen-bundesliga-23", {
            "date": "2026-02-28", "competition": "2025–26 德甲国家德比",
            "opponent": "多特蒙德", "score": "3–2（客胜）",
            "event": "基米希在威斯特法伦球场打入反超第三球后激情怒吼庆祝，国家德比客场带走三分",
        }, "国家德比制胜怒吼", "Joshua Kimmich"),
        ("fc-bayern-munchen-v-borussia-monchengladbach-bundesliga-22", {
            "date": "2026-03-06", "competition": "2025–26 德甲联赛",
            "opponent": "门兴", "score": "4–1（主场大胜）",
            "event": "贾马尔·穆西亚拉安联主场破门并张开双臂欢呼庆祝",
        }, "4–1 门兴破门夜", "Jamal Musiala"),
        ("atalanta-bc-v-fc-bayern-munchen-uefa-champions-league-2025-26-round-of-16-first-leg", {
            "date": "2026-03-10", "competition": "2025–26 欧冠 1/8 决赛首回合",
            "opponent": "亚特兰大", "score": "6–1（客胜）",
            "event": "迈克尔·奥利塞客战贝加莫破门庆祝，拜仁单场轰入六球大胜亚特兰大",
        }, "欧冠 6–1 亚特兰大", "Michael Olise"),
        ("fc-bayern-munchen-v-atalanta-bc-uefa-champions-league-2025-26-round-of-16-second-leg", {
            "date": "2026-03-18", "competition": "2025–26 欧冠 1/8 决赛次回合",
            "opponent": "亚特兰大", "score": "强势晋级八强",
            "event": "哈里·凯恩安联主场再度破门锁定胜局，拜仁双杀亚特兰大晋级欧冠八强",
        }, "凯恩破门挺进八强", "Harry Kane"),
        ("fc-bayern-munchen-v-real-madrid-cf-uefa-champions-league-2025-26-quarter-final-second-leg-1", {
            "date": "2026-04-15", "competition": "2025–26 欧冠 1/4 决赛次回合",
            "opponent": "皇家马德里", "score": "安联淘汰皇马",
            "event": "路易斯·迪亚斯攻入关键第三球后与队友激情相拥，安联球场见证拜仁击败皇马挺进半决赛",
        }, "安联激战击退皇马", "Luis Díaz"),
        ("paris-saint-germain-v-fc-bayern-munchen-uefa-champions-league-2025-26-semi-final-first-leg-3", {
            "date": "2026-04-28", "competition": "2025–26 欧冠半决赛首回合",
            "opponent": "巴黎圣日耳曼", "score": "王子公园战报",
            "event": "哈里·凯恩在王子公园球场洞穿巴黎防线后激情庆祝，客场占得先机",
        }, "王子公园欧冠破门", "Harry Kane"),
        ("rb-leipzig-v-fc-bayern-munchen-bundesliga-19", {
            "date": "2026-01-17", "competition": "2025–26 德甲第18轮",
            "opponent": "RB莱比锡", "score": "5–1（客胜）",
            "event": "迈克尔·奥利塞攻入拜仁第五球后振臂庆祝，下半程客战红牛竞技场大胜而归",
        }, "5–1 大胜莱比锡", "Michael Olise"),
        ("fc-bayern-munchen-v-r-union-saint-gilloise-uefa-champions-league-2025-26-league-phase-md7", {
            "date": "2026-01-21", "competition": "2025–26 欧冠联赛阶段第7轮",
            "opponent": "圣吉罗斯联合", "score": "主场取胜",
            "event": "哈里·凯恩欧冠赛场梅开二度后与队友热情击掌庆祝",
        }, "欧冠凯恩梅开二度", "Harry Kane"),
        ("fc-bayern-munchen-v-tsg-hoffenheim-bundesliga-7", {
            "date": "2026-02-08", "competition": "2025–26 德甲第21轮",
            "opponent": "霍芬海姆", "score": "主场大胜",
            "event": "哈里·凯恩稳稳命中点球后振臂高呼，安联冬日主场奏凯",
        }, "冬日安联点射建功", "Harry Kane"),
        ("borussia-monchengladbach-v-fc-bayern-munchen-bundesliga-18-scaled", {
            "date": "2025-10-25", "competition": "2025–26 德甲第8轮",
            "opponent": "门兴", "score": "客场大胜",
            "event": "拜仁小将伦纳特·卡尔客战普鲁士公园球场轰入第三球，握拳怒吼庆祝",
        }, "卡尔攻破门兴球门", "Lennart Karl"),
        ("fc-bayern-munchen-v-vfl-wolfsburg-bundesliga-24-scaled", {
            "date": "2026-01-11", "competition": "2025–26 德甲联赛",
            "opponent": "沃尔夫斯堡", "score": "主场狂胜",
            "event": "奥利塞攻入球队第七粒进球后高举双臂，安联见证拜仁狂潮级进攻表现",
        }, "七球大胜沃尔夫斯堡", "Michael Olise"),
        ("fc-bayern-munchen-v-sport-club-freiburg-bundesliga-22-scaled", {
            "date": "2025-11-22", "competition": "2025–26 德甲第11轮",
            "opponent": "弗赖堡", "score": "主场取胜",
            "event": "伦纳特·卡尔接队友直塞破门后热情回应南看台球迷",
        }, "卡尔安联破门瞬间", "Lennart Karl"),
        ("fc-bayern-munchen-v-club-brugge-kv-uefa-champions-league-2025-26-league-phase-md3-scaled", {
            "date": "2025-10-22", "competition": "2025–26 欧冠联赛阶段",
            "opponent": "布鲁日", "score": "主场大胜",
            "event": "伦纳特·卡尔打入个人首个欧冠正赛进球，张开双臂奔向南看台",
        }, "卡尔欧冠处子球", "Lennart Karl"),
        ("vfb-stuttgart-v-fc-bayern-munchen-bundesliga-17-scaled", {
            "date": "2025-12-06", "competition": "2025–26 德甲第13轮",
            "opponent": "斯图加特", "score": "客场大胜",
            "event": "哈里·凯恩罚中点球助拜仁打入第四球后优雅敬礼庆祝",
        }, "凯恩客场点射破门", "Harry Kane"),
        ("fc-bayern-munchen-v-1-fc-union-berlin-bundesliga-1-4", {
            "date": "2026-03-21", "competition": "2025–26 德甲联赛",
            "opponent": "柏林联合", "score": "主场取胜",
            "event": "塞尔日·格纳布里主场攻入关键进球后做出标志性庆祝动作",
        }, "格纳布里安联破门", "Serge Gnabry"),
        ("bayer-04-leverkusen-v-fc-bayern-munchen-dfb-cup-semi-final", {
            "date": "2026-04-22", "competition": "2025–26 德国杯半决赛",
            "opponent": "勒沃库森", "score": "客胜晋级决赛",
            "event": "德国杯半决赛客战拜耳竞技场，哈里·凯恩破门帮助拜仁闯入柏林决赛",
        }, "德国杯半决赛破门", "Harry Kane"),
    ]

    for url_frag, mmeta, mtitle, sig_eng in CURATED_MOMENTS:
        if builder.next_no > 170:
            break
        item = find_first(pool, url_frag)
        if not item or is_reserved_for_special_series(item):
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

    # Strict check: MOMENTS must depict actual Bayern matches where Bayern is the hero/celebrating side
    # Reserve multi-player teammate/group frames for DUOS_TEAM so DUOS_TEAM stays rich
    moment_pool = [
        it for it in pool
        if not is_reserved_for_special_series(it)
        and ("2024-08-01" <= it.get("date", "") <= "2026-06-30")
        and any(m in (it.get("url") or "").lower() for m in ("bayern-munchen", "bayern-munich", "bayern-muenchen", "bayern", "supercup"))
        and any(b in norm_ascii(clean_text(it.get("caption") or it.get("description") or "")) for b in ("of bayern", "of fc bayern", "of munchen", "of muenchen", "bayern munich", "fc bayern"))
        and any(w in item_text(it) for w in ("celebrat", "scores", "scoring", "victory", "winner", "champions", "action"))
        and not any(dup in item_text(it) for dup in ("team photograph", "team photo", "teammate", "celebrates with"))
        and not any(b in item_text(it) for b in (
            "friendly", "pre-season", "injury", "injured", "red card", "yellow card",
            "looks on while", "telekom cup", "head coach", "back in 20",
            "robert lewandowski", "lewandowski", "thiago", "robben", "ribery", "david alaba",
            "2020/", "2021/", "2022/",
        ))
    ]
    moment_pool.sort(key=lambda x: (score_matchday_drama(x), x.get("date", "")), reverse=True)

    for it in moment_pool:
        if builder.next_no > 170:
            break
        hay = item_text(it)
        dt = it.get("date") or "2025–26"
        comp_cn, comp_en = detect_competition(hay)
        opp_cn = detect_opponent_cn(hay)
        matched_pl = detect_players_in_caption(it)
        hero_eng, _, hero_cn = matched_pl[0] if matched_pl else ("Harry Kane", "KANE", "拜仁全队")
        last_name = hero_cn.split("·")[-1]
        is_keeper = hero_eng in ("Manuel Neuer", "Jonas Urbig", "Sven Ulreich")

        if is_keeper:
            m_title = f"{last_name}门线神扑"
            verb = "高接抵挡守护拜仁城门，定格关键扑救瞬间"
        elif "celebrates scoring" in hay or "scores" in hay:
            m_title = f"{last_name}攻破{opp_cn}" if opp_cn != "德甲及欧战劲旅" else f"{last_name}破门瞬间"
            verb = "破门得分并振臂庆祝，点燃赛场红白浪潮"
        elif "celebrates with teammates" in hay or "celebrates after" in hay:
            m_title = f"{last_name}与队友欢庆" if len(matched_pl) >= 1 else f"激战{opp_cn}高光"
            verb = "与队友并肩欢庆胜利瞬间，定格南部之星高燃时刻"
        else:
            m_title = f"激战{opp_cn}时刻" if opp_cn != "德甲及欧战劲旅" else f"25–26 {comp_cn}激战"
            verb = "全神贯注投入攻防对抗，展现拜仁慕尼黑的铁血比赛气质"

        if len(m_title) > 10:
            m_title = m_title[:10]

        desc_cn = f"{dt} {comp_cn}对阵{opp_cn}，{hero_cn}在场上{verb}。"
        builder.try_add_card(
            item=it,
            series="moments",
            title=m_title,
            subtitle=f"{dt} · {comp_en}",
            subject=opp_cn,
            description=desc_cn,
            available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
            numbered_tiers=[50, 25, 10, 5],
            base_weight=1.0,
            players=[hero_eng] if matched_pl else None,
            match_meta={
                "date": dt,
                "competition": comp_cn,
                "opponent": opp_cn,
                "score": "Topps NOW 比赛高光",
                "event": f"{hero_cn}{verb}",
            },
            supports_auto=bool(sig_map.get(hero_eng)),
            supports_relic=True,
            signature_path=sig_map.get(hero_eng) or sig_map.get("Harry Kane"),
            relic_style="gold_patch" if hero_eng == "Harry Kane" else "home_red",
        )
    print(f"After MOMENTS: next_no = {builder.next_no} (target 171)")

    # =========================================================================
    # 3. DUOS & TEAM (30 cards: FCB-171 .. FCB-200) — 100% Pro Team & Multi-Player
    # =========================================================================
    CURATED_DUOS_TEAM = [
        (find_first(pool, "gettyimages-2272749639"),
         "FC BAYERN XI", "2026-04-22 · DFB-POKAL SEMIFINAL", "FC Bayern XI",
         "2026 年 4 月 22 日德国杯半决赛客战勒沃库森赛前，拜仁首发十一人整齐合影定格出征瞬间。",
         ["FC Bayern XI"], "Harry Kane", "gold_patch"),
        (find_first(pool, "paris-saint-germain-v-fc-bayern-munchen-uefa-champions-league-2025-26-league-phase-md4-5"),
         "FC BAYERN XI", "2025-11-04 · UCL PARIS", "FC Bayern XI",
         "2025 年 11 月 4 日欧冠客战巴黎圣日耳曼赛前，拜仁慕尼黑首发阵容于王子公园球场合影。",
         ["FC Bayern XI"], "Harry Kane", "gold_patch"),
        (find_first(pool, "fc-bayern-munchen-v-1-fc-union-berlin-bundesliga-10-scaled"),
         "OLISE × KANE", "2026-03-21 · FC BAYERN DUOS", "Michael Olise × Harry Kane",
         "2026 年 3 月 21 日安联主场迎战柏林联合，Michael Olise 破门后与 Harry Kane 激动击掌庆祝。",
         ["Michael Olise", "Harry Kane", "迈克尔·奥利塞", "哈里·凯恩"], "Harry Kane", "gold_patch"),
        (find_first(pool, "holstein-kiel-v-fc-bayern-munchen-bundesliga-1-1-scaled"),
         "OLISE × KANE", "2024-09-14 · FC BAYERN DUOS", "Michael Olise × Harry Kane",
         "德甲客战荷尔斯泰因基尔，Michael Olise 扩大比分后与 Harry Kane 并肩欢呼。",
         ["Michael Olise", "Harry Kane", "迈克尔·奥利塞", "哈里·凯恩"], "Harry Kane", "gold_patch"),
        (find_first(pool, "fc-st-pauli-1910-v-fc-bayern-munchen-bundesliga-1-1-scaled"),
         "FC BAYERN TEAM", "2024-11-09 · AWAY FANS", "FC Bayern Team",
         "德甲客场取胜后，拜仁全队走向客队看台鼓掌致谢远征助威的红白球迷。",
         ["FC Bayern Team"], "Joshua Kimmich", "away_white"),
        (find_first(pool, "bayer-04-leverkusen-v-fc-bayern-munchen-bundesliga2-scaled"),
         "MUSIALA × KIMMICH", "2025-02-15 · FC BAYERN TRIO", "Jamal Musiala × Joshua Kimmich",
         "强强对话焦点战中，Jamal Musiala、Joshua Kimmich 与 Dayot Upamecano 赛场即时交流战术。",
         ["Jamal Musiala", "Joshua Kimmich", "Dayot Upamecano"], "Joshua Kimmich", "captain_band"),
        (find_first(pool, "fc-bayern-munchen-v-bayer-04-leverkusen-uefa-champions-league-2024-25-round-of-16-first-leg-2-scaled"),
         "NEUER × URBIG", "2025-03-05 · BAYERN GOALKEEPERS", "Manuel Neuer × Jonas Urbig",
         "欧冠淘汰赛安联主场，老队长 Manuel Neuer 与年轻门将 Jonas Urbig 场边击掌传递门神火炬。",
         ["Manuel Neuer", "Jonas Urbig"], "Manuel Neuer", "captain_band"),
        (find_first(pool, "fc-bayern-munchen-v-1-fsv-mainz-05-bundesliga-2-scaled"),
         "FC BAYERN TEAM", "2024-12-14 · SÜDKURVE APPLAUSE", "FC Bayern Team",
         "安联主场战罢，拜仁全队集体面向南看台鼓掌向第十二人致意。",
         ["FC Bayern Team"], "Joshua Kimmich", "home_red"),
        (find_first(pool, "imago1068105420"),
         "FC BAYERN TEAM", "2025-10-22 · UCL VICTORY", "FC Bayern Team",
         "欧冠主场取胜后，拜仁全队在安联南看台前共同欢庆胜利。",
         ["FC Bayern Team"], "Harry Kane", "home_red"),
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

    # Fill remaining DUOS_TEAM up to 200 strictly from Getty Bayern multi-player & team celebration shots
    duo_cands = [
        it for it in pool
        if not is_reserved_for_special_series(it)
        and ("2024-08-01" <= it.get("date", "") <= "2026-06-30")
        and any(m in (it.get("url") or "").lower() for m in ("bayern-munchen", "bayern-munich", "bayern-muenchen", "bayern"))
        and any(b in norm_ascii(clean_text(it.get("caption") or it.get("description") or "")) for b in ("of bayern", "of fc bayern", "players of", "celebrate with", "celebrates with"))
        and (
            any(tok in item_text(it) for tok in (
                "teammate", "celebrates with", "celebrating with", "team photograph",
                "team photo", "jubel", "players of fc bayern",
                "players of bayern", "congratulated by", "group hug", "huddle",
                "players celebrate"
            ))
            or len(detect_players_in_caption(it)) >= 2
        )
        and not any(bad in item_text(it) for bad in (
            "friendly", "pre-season", "injured", "injury", "treatment", "telekom cup", "head coach",
            "robert lewandowski", "lewandowski", "thiago", "robben", "ribery", "david alaba",
            "2020/", "2021/", "2022/",
        ))
    ]
    duo_cands.sort(key=lambda x: (score_matchday_drama(x), x.get("date", "")), reverse=True)

    for it in duo_cands:
        if builder.next_no > 200:
            break
        hay = item_text(it)
        dt = it.get("date") or "2025–26"
        comp_cn, _ = detect_competition(hay)
        matched_pl = detect_players_in_caption(it)
        if "team photograph" in hay or "team photo" in hay:
            d_title = "FC BAYERN XI"
            d_sub = f"{dt} · STARTING XI"
            d_subj = "FC Bayern XI"
            d_desc = f"{dt} {comp_cn}赛前，拜仁慕尼黑首发十一人并肩列队合影留念。"
            pl_list = ["FC Bayern XI"]
            sig_pick = "Harry Kane"
        elif len(matched_pl) >= 2:
            d_title = f"{matched_pl[0][1]} × {matched_pl[1][1]}"
            d_sub = f"{dt} · FC BAYERN DUOS"
            d_subj = f"{matched_pl[0][0]} × {matched_pl[1][0]}"
            d_desc = f"{dt} {comp_cn}赛场实景：{matched_pl[0][2]}与{matched_pl[1][2]}并肩击掌欢庆，展现拜仁前场默契连线。"
            pl_list = [p[0] for p in matched_pl[:3]] + [p[2] for p in matched_pl[:3]]
            sig_pick = "Harry Kane" if any(p[0] == "Harry Kane" for p in matched_pl) else matched_pl[0][0]
        elif len(matched_pl) == 1:
            d_title = f"{matched_pl[0][1]} & TEAMMATES"
            d_sub = f"{dt} · FC BAYERN TEAM"
            d_subj = f"{matched_pl[0][0]} & Teammates"
            d_desc = f"{dt} {comp_cn}高光瞬间：{matched_pl[0][2]}进球后与队友紧握双手共同欢庆胜利。"
            pl_list = [matched_pl[0][0], matched_pl[0][2]]
            sig_pick = matched_pl[0][0]
        else:
            d_title = "FC BAYERN TEAM"
            d_sub = f"{dt} · TEAM CELEBRATION"
            d_subj = "FC Bayern Team"
            d_desc = f"{dt} {comp_cn}赛场画面：拜仁慕尼黑众将相拥庆祝，红色浪潮凝聚团队信念。"
            pl_list = ["FC Bayern Team"]
            sig_pick = "Joshua Kimmich"

        builder.try_add_card(
            item=it,
            series="duos_team",
            title=d_title,
            subtitle=d_sub,
            subject=d_subj,
            description=d_desc,
            available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
            numbered_tiers=[50, 25, 10, 5, 1],
            base_weight=1.08 if "KANE" in d_title else 0.96,
            players=pl_list,
            supports_auto=True,
            supports_relic=True,
            signature_path=sig_map.get(sig_pick) or sig_map.get("Harry Kane"),
            relic_style="gold_patch" if "KANE" in d_title or "XI" in d_title else "home_red",
        )
    assert builder.next_no == 201, f"DUOS_TEAM ended at {builder.next_no}, expected 201"
    print(f"After DUOS_TEAM: next_no = {builder.next_no} (target 201)")

    # =========================================================================
    # 4. LEGENDS (40 cards: FCB-201 .. FCB-240) — In-Kit & Trophy Lifts ONLY
    # =========================================================================
    LEGENDS_CARDS = [
        ("47431455-scaled", "Franz Beckenbauer", "弗朗茨·贝肯鲍尔", "1964–1977", "清道夫 / 主教练",
         "4座德甲 · 欧冠三连冠 · 足球皇帝", "1966-06-04 · DFB-POKAL 4–2",
         "1966 年德国杯决赛经典黑白影像：年轻的 Franz Beckenbauer 破门锁定 4–2 胜局，开启足球皇帝的红白王朝。", ("1966-06-04", "杜伊斯堡", "4–2")),
        ("9394-1524770680", "Franz Beckenbauer", "弗朗茨·贝肯鲍尔", "1964–1977", "清道夫 / 冠军主帅",
         "球员与主帅双料德甲冠军 · 欧冠三连冠", "1994-05-07 · MEISTERSCHALE LIFT",
         "1994 年救火出山率拜仁重夺德甲银盘，Franz Beckenbauer 在奥林匹克球场高举 Meisterschale。", None),
        ("1005654841__01", "Gerd Müller", "盖德·穆勒", "1964–1979", "中锋 ST",
         "7届德甲金靴 · 4座德甲 · 欧冠三连冠", "1964–1979 · DER BOMBER #9",
         "永远的禁区轰炸机：身穿经典 9 号战袍的 Gerd Müller 留下拜仁队史 566 粒正式比赛进球的永恒神迹。", None),
        ("gerd-ballondor", "Gerd Müller", "盖德·穆勒", "1964–1979", "中锋 ST",
         "1970 金球奖得主 · 欧冠三连冠传奇", "1970 · BALLON D'OR & TORJÄGER",
         "手捧金球荣誉的 Gerd Müller，以无与伦比的门前嗅觉与转身扫射定义了一代锋线标杆。", None),
        ("/sepp-maier.jpg", "Sepp Maier", "塞普·迈耶", "1962–1979", "门将 GK",
         "4座德甲 · 欧冠三连冠 · 灵猫门神", "1962–1979 · TROPHY CELEBRATION",
         "连续 442 场德甲全勤的门神“灵猫”Sepp Maier 高举冠军奖杯，守护拜仁七十年代欧冠三连冠霸业。", None),
        ("jordi-cruyff-of-barcelona", "Lothar Matthäus", "洛塔尔·马特乌斯", "1984–1988, 1992–2000", "中场 / 清道夫",
         "7座德甲 · 1990 金球奖 · 1996 联盟杯冠军", "1996-04-02 · UEFA CUP VS BARCELONA",
         "1996 年欧洲联盟杯半决赛，队长 Lothar Matthäus 身披拜仁战袍在绿茵场正面迎战巴塞罗那并最终率队捧杯。", ("1996-04-02", "巴塞罗那", "2–2 / 晋级决赛")),
        ("imago0003599062h", "Oliver Kahn", "奥利弗·卡恩", "1994–2008", "门将 GK",
         "8座德甲 · 2001 欧冠冠军 · 狮王传奇", "1999–2002 · DER TITAN #1",
         "“狮王”Oliver Kahn 黄金战袍经典影像，以铁血斗志与令前锋窒息的扑救气场捍卫拜仁球门十四载。", None),
        ("fc-bayern-muenchen-dynamo-kiew-1-0", "Oliver Kahn", "奥利弗·卡恩", "1994–2008", "门将 / 传奇队长",
         "8座德甲 · 6座德国杯 · 1999 欧冠半决赛", "1999-04-21 · UCL OLYMPIASTADION",
         "1999 年欧冠半决赛奥林匹克球场激战基辅迪纳摩，门神 Oliver Kahn 指挥防线力保主场胜果杀入决赛。", None),
        ("getafe-v-bayern-munich", "Oliver Kahn", "奥利弗·卡恩", "1994–2008", "门将 / 传奇队长",
         "8座德甲 · 欧冠冠军 · 不屈狮王", "2008-04-10 · GETAFE MIRACLE",
         "2008 年联盟杯客战赫塔费加时逆转晋级后，Oliver Kahn 振臂高呼庆祝这场载入队史的惊天逆转。", ("2008-04-10", "赫塔费", "3–3（加时绝平晋级）")),
        ("soccer-c1-final-bayern-munich-valencia", "Bixente Lizarazu", "比森特·利扎拉祖", "1997–2006", "左后卫 LB",
         "6座德甲 · 2001 欧冠冠军", "2001-05-23 · SAN SIRO UCL CHAMPIONS",
         "2001 年 5 月 23 日米兰圣西罗球场，Bixente Lizarazu 与萨尼奥尔捧着欧冠大耳朵杯飞奔欢庆。", ("2001-05-23", "瓦伦西亚", "1–1 (点球5–4)")),
        ("mehmet-scholl-celebrates", "Mehmet Scholl", "梅赫梅特·绍尔", "1992–2007", "中场 CAM",
         "8座德甲 · 2001 欧冠 · 慕尼黑技术大师", "2000s · BUNDESLIGA GOAL CELEBRATION",
         "奥林匹克球场时代的人气偶像 Mehmet Scholl 进球后振臂滑跪与巴拉克相拥，灵动任意球至今令人怀念。", None),
        ("fc-bayern-munchen-v-sport-club-freiburg-bundesliga-1.jpg", "Thomas Müller", "托马斯·穆勒", "2008–2025", "前腰 · 空间阅读者",
         "13座德甲纪录 · 队史出场王 · 安联灵魂", "2024-09-01 · ANFIELD NO, ALLIANZ GOAL",
         "安联主场破门后张开双臂飞奔欢呼的 Thomas Müller，十七载红白生涯留下 250 球传奇印记。", None),
        ("bayern-munich-v-werder-bremen", "Roy Makaay", "罗伊·马凯", "2003–2007", "前锋 ST",
         "2座德甲 · 欧冠最快进球纪录(10.12秒)", "2005-11-05 · GOAL CELEBRATION",
         "“禁区幽灵”Roy Makaay 破门后与代斯勒、巴拉克紧握欢呼，2007 年他曾写下开场 10.12 秒攻破皇马的欧冠神迹。", ("2007-03-07", "皇家马德里", "2–1")),
        ("fussball-cl-02-03-fc-bayern-muenchen-ac-mailand", "Claudio Pizarro", "克劳迪奥·皮萨罗", "2001–2007, 2012–2015", "前锋 ST",
         "6座德甲 · 2013 三冠王成员", "2002–03 · UCL OLIMPIASTADION",
         "绿茵常青树 Claudio Pizarro 效力拜仁两大时期斩获六座德甲冠军与三冠王殊荣，门前抢点优雅致命。", None),
        ("borussia-dortmund-v-bayern-muenchen-dfb-cup-final-2014", "Claudio Pizarro", "克劳迪奥·皮萨罗", "2001–2007, 2012–2015", "前锋 ST",
         "6座德甲 · 5座德国杯 · 2013 三冠王", "2014-05-17 · BERLIN DFB-POKAL WIN",
         "2014 年柏林奥林匹克球场德国杯决赛加时 2–0 击败多特蒙德后，Claudio Pizarro 与拉姆、范比滕列队欢庆。", None),
        ("fc-bayern-muenchen-v-borussia-dortmund-dfb-cup-semi-final", "Bastian Schweinsteiger", "巴斯蒂安·施魏因斯泰格", "2002–2015", "中场 CM",
         "8座德甲 · 7座德国杯 · 2013 三冠王", "2015 · BAVARIAN HEARTBEAT",
         "永远的拜仁队副“小猪”Bastian Schweinsteiger，用十七载铁血奔跑诠释安联中场灵魂。", None),
        ("bayern-munichs-midfielder-bastian-schwe", "Bastian Schweinsteiger", "巴斯蒂安·施魏因斯泰格", "2002–2015", "中场 CM",
         "8座德甲 · 2012 伯纳乌点球绝杀 · 三冠王", "2012-04-25 · BERNABÉU SEMIFINAL",
         "2012 年 4 月 25 日伯纳乌球场点球大战一锤定音后，Bastian Schweinsteiger 激情咆哮率队闯入欧冠决赛。", ("2012-04-25", "皇家马德里", "1–2 (点球3–1晋级)")),
        ("bayern-muenchen-v-vfb-stuttgart-bundesliga.jpg", "Bastian Schweinsteiger", "巴斯蒂安·施魏因斯泰格", "2002–2015", "中场 CM",
         "8座德甲 · 7座德国杯 · 足球传奇", "2014-05-10 · MEISTERSCHALE LIFT",
         "安联球场夺冠庆典，Bastian Schweinsteiger 高举个人第 7 座德甲冠军银盘与南看台同庆。", None),
        ("fc-bayern-muenchen-v-inter-milan-uefa-champions-league-scaled", "Philipp Lahm", "菲利普·拉姆", "2002–2017", "右后卫 / 队长",
         "8座德甲 · 2013 三冠王队长", "2011 · UCL VS INTER MILAN",
         "身高虽小却零红牌零失误的传奇队长 Philipp Lahm 在欧冠赛场带领红白将士镇守慕尼黑防线。", None),
        ("bayern-muenchen-v-sc-freiburg-bundesliga-scaled", "Philipp Lahm", "菲利普·拉姆", "2002–2017", "右后卫 / 传奇队长",
         "8座德甲 · 6座德国杯 · 传奇谢幕战", "2017-05-20 · LEGEND FAREWELL",
         "2017 年 5 月 20 日安联收官战，传奇队长 Philipp Lahm 与阿隆索夺冠谢幕，定格红白生涯完美终点。", None),
        ("fbl-ger-bundesliga-bayern-munich-werder-bremen", "Philipp Lahm", "菲利普·拉姆", "2002–2017", "右后卫 / 队长",
         "8座德甲 · 2013 温布利三冠王队长", "2010s · ALLIANZ ARENA CAPTAIN",
         "队长 Philipp Lahm 身披红袍出战德甲焦点战，十余年如一日稳坐慕尼黑右路长城。", None),
        ("bayern-munich-v-1860-munich-dfb-cup", "Franck Ribéry", "弗兰克·里贝里", "2007–2019", "左边锋 LW",
         "9座德甲 · 2013 欧足联最佳球员 · 国王", "2008-02-27 · MUNICH DERBY WINNER",
         "慕尼黑同城德比加时 1–0 破门后，“安联国王”Franck Ribéry 振臂高呼点燃全场。", None),
        ("fbl-ger-bundesliga-fc-augsburg-bayern-munich", "Franck Ribéry", "弗兰克·里贝里", "2007–2019", "左边锋 LW",
         "9座德甲纪录 · 2013 欧洲最佳球员", "2017 · KING FRANCK & ROBBEN",
         "与“罗贝里”时代共同统治边路的 Franck Ribéry，凭借华丽盘带与无解突破十二载征服德甲防线。", None),
        ("fc-bayern-muenchen-v-hertha-bsc-bundesliga", "Franck Ribéry", "弗兰克·里贝里", "2007–2019", "左边锋 LW",
         "9座德甲 · 6座德国杯 · 欧冠冠军", "2010–2019 · ROBBERY ERA",
         "左路狂飙的 Franck Ribéry 用无数次犀利内切与助攻书写拜仁近代最华丽的进攻篇章。", None),
        ("rb-leipzig-v-bayern-muenchen-bundesliga.jpg", "Arjen Robben", "阿尔扬·罗本", "2009–2019", "右边锋 RW",
         "8座德甲 · 2013 温布利绝杀英雄", "2017-05-13 · 95' WINNER LEIPZIG",
         "2017 年客战莱比锡 5–4 史诗逆转之夜，Arjen Robben 补时读秒一条龙挑射绝杀后狂喜滑跪。", ("2017-05-13", "RB莱比锡", "5–4（95分钟绝杀）")),
        ("manchester-united-v-bayern-muenchen-uefa-champions-league", "Arjen Robben", "阿尔扬·罗本", "2009–2019", "右边锋 RW",
         "8座德甲 · 2010 老特拉福德世界波", "2010-04-07 · OLD TRAFFORD VOLLEY",
         "2010 年老特拉福德欧冠 1/4 决赛，Arjen Robben 轰出惊天角球凌空抽射晋级，高呼庆祝名留青史。", ("2010-04-07", "曼联", "2–3（总比分4–4客场进球晋级）")),
        ("bayern-dortmund-header.jpg", "Arjen Robben", "阿尔扬·罗本", "2009–2019", "右边锋 RW",
         "8座德甲 · 2013 温布利绝杀英雄", "2017-04-08 · DER KLASSIKER GOAL",
         "2017 年 4 月 8 日安联球场国家德比 4–1 大胜多特蒙德，Arjen Robben 标志性内切破门后振臂怒吼与队友欢庆。", ("2017-04-08", "多特蒙德", "4–1")),
        ("fc-bayern-muenchen-v-fc-augsburg-bundesliga-scaled", "Thomas Müller", "托马斯·穆勒", "2008–2025", "前腰 / 空间阅读者",
         "13座德甲纪录 · 两度三冠王 · 队史出场王", "2022-05-22 · RAUMDEUTER LIFTS TROPHY",
         "拜仁队史出场王 Thomas Müller 高高举起德甲十连冠银盘，13 座联赛冠军缔造足坛前无古人传奇。", None),
        ("fbl-eur-c1-bayern-munich-barcelona", "Thomas Müller", "托马斯·穆勒", "2008–2025", "前腰 / 空间阅读者",
         "13座德甲 · 8–2 巴萨神战", "2020-08-14 · LISBON 8–2 BARÇA",
         "2020 年里斯本欧冠 1/4 决赛 8–2 横扫巴塞罗那，Thomas Müller 梅开二度带领拜仁所向披靡。", ("2020-08-14", "巴塞罗那", "8–2")),
        ("1005803606-scaled", "Thomas Müller", "托马斯·穆勒", "2008–2025", "前腰 / 拜仁队魂",
         "2013 & 2020 两度三冠王 · 传奇 25 号", "2021-08-17 · TRIBUTE TO GERD",
         "2021 年超级杯赛前，同为拜仁传奇射手的 Thomas Müller 手举盖德·穆勒 9 号球衣致敬慕尼黑不朽传奇。", None),
        ("fc-bayern-muenchen-v-fc-augsburg-bundesliga2", "Robert Lewandowski", "罗伯特·莱万多夫斯基", "2014–2022", "中锋 ST",
         "8座德甲 · 单季41球神迹 · 2020 六冠王", "2021-05-22 · 41-GOAL TORJÄGERKANONE",
         "2021 年 5 月 22 日第 90 分钟绝杀打入单季德甲第 41 球后，Robert Lewandowski 捧起第 6 座德甲小钢炮金靴。", ("2021-05-22", "奥格斯堡", "5–2（单季第41球）")),
        ("fc-bayern-muenchen-v-vfl-wolfsburg-bundesliga-scaled", "Robert Lewandowski", "罗伯特·莱万多夫斯基", "2014–2022", "中锋 ST",
         "8座德甲 · 9分钟5球吉尼斯神迹", "2015-09-22 · 5 GOALS IN 9 MINUTES",
         "2015 年 9 月 22 日安联之夜，Robert Lewandowski 替补出战短短 9 分钟连入 5 球震古烁今。", ("2015-09-22", "沃尔夫斯堡", "5–1（9分钟5球）")),
        ("im-text-2020-alexander-hassenstein", "Robert Lewandowski", "罗伯特·莱万多夫斯基", "2014–2022", "中锋 ST",
         "2届世界足球先生 · 344球传奇射手", "2020 · TREBLE & SEXTUPLE MACHINE",
         "单核火力全开的 Robert Lewandowski 在六冠王巅峰季横扫德甲、德国杯与欧冠三大金靴。", None),
        ("gettyimages-495656384-1", "David Alaba", "大卫·阿拉巴", "2010–2021", "左后卫 / 中卫",
         "10座德甲 · 两度三冠王防线指挥官", "2015-11-04 · 5–1 ARSENAL VOLLEY",
         "2015 年欧冠主场 5–1 大胜阿森纳，David Alaba 轰出左脚世界波后凌空飞跃欢呼庆祝。", None),
        ("martinez_fcbmufc", "Javi Martínez", "哈维·马丁内斯", "2012–2021", "后腰 / 中卫",
         "9座德甲 · 2013 & 2020 欧超杯英雄", "2013–2020 · IRON DEFENSIVE MIDFIELDER",
         "两次以关键进球助拜仁赢得欧洲超级杯的铁血冠军基石 Javi Martínez，两度三冠王无可替代。", ("2013-08-30", "切尔西", "2–2 (点球5–4)")),
        ("fbl-eur-c1-bayern-munich-arsenal", "Thiago Alcántara", "蒂亚戈·阿尔坎塔拉", "2013–2020", "中场 CM",
         "7座德甲 · 2020 欧冠决赛中场大师", "2017-02-15 · UCL 5–1 ARSENAL",
         "中场魔术师 Thiago Alcántara 在欧冠淘汰赛梅开二度 5–1 横扫阿森纳后激情跃起庆祝。", None),
        ("boateng-augsburg-scaled", "Jérôme Boateng", "热罗姆·博阿滕", "2011–2021", "中后卫 CB",
         "9座德甲 · 两度三冠王主力中卫", "2013–2020 · IMPERIAL CENTER BACK",
         "Jérôme Boateng 以精准长传与强悍正面防线统治拜仁后场十年，两度随队登顶三冠王与六冠王。", None),
        ("fbl-ger-cup-jena-bayern-munich", "Mats Hummels", "马茨·胡梅尔斯", "2007–2009, 2016–2019", "中后卫 CB",
         "3座德甲 · 拜仁青训世界冠军", "2016-08-19 · DFB-POKAL GOAL",
         "出自赛本纳青训的 Mats Hummels 回归拜仁首秀即破门建功，随后连夺三座德甲冠军堪称防线支柱。", None),
        ("gettyimages-schweinsteiger-heynckes", "Jupp Heynckes", "尤普·海因克斯", "1987–1991, 2011–2013, 2017–2018", "传奇主教练",
         "4座德甲 · 2013 德国足球首个三冠王主帅", "2013 · TREBLE ARCHITECT",
         "功勋教头 Jupp Heynckes 与队长团并肩缔造 2012–13 赛季横扫欧冠、德甲、德国杯的历史首个三冠王。", None),
        ("ottmar-hitzfeld-scaled", "Ottmar Hitzfeld", "奥特马尔·希斯菲尔德", "1998–2004, 2007–2008", "传奇主教练",
         "5座德甲 · 2001 欧冠冠军主帅", "2001-05-23 · SAN SIRO CHAMPIONS",
         "2001 年米兰圣西罗欧冠夺冠夜，“将军”Ottmar Hitzfeld 被欢呼的拜仁将士高高抛起并手捧大耳朵杯。", ("2001-05-23", "瓦伦西亚", "1–1 (点球5–4)")),
    ]

    for frag, eng, cn, era, pos, honors, leg_sub, desc_cn, hist_match in LEGENDS_CARDS:
        if builder.next_no > 240:
            break
        it = find_first(pool, frag)
        if not it:
            print(f"  [WARN] Legend miss for frag={frag} ({eng})")
            continue
        lmeta = {"era": era, "position": pos, "honors": honors}
        if hist_match:
            lmeta["matchDate"], lmeta["opponent"], lmeta["score"] = hist_match
        builder.try_add_card(
            item=it,
            series="legends",
            title=eng.upper(),
            subtitle=f"{era} · {leg_sub.split('·')[0].strip()} · CLUB LEGEND",
            subject=eng,
            description=desc_cn,
            available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
            numbered_tiers=[50, 25, 10, 5, 1],
            base_weight=0.92,
            position=pos,
            players=[eng, cn],
            legend_meta=lmeta,
            supports_auto=bool(sig_map.get(eng)),
            supports_relic=True,
            signature_path=sig_map.get(eng),
            relic_style="gold_patch" if builder.next_no % 2 == 1 else "home_red",
        )
    # Emergency clean Legend top-up if any dedupe skipped one
    if builder.next_no <= 240:
        backup_legends = [
            ("mario-gomez-bayern-stuttgart", "Mario Gómez", "马里奥·戈麦斯", "2009–2013", "中锋 ST", "2013 历史三冠王成员 · 2011 德甲金靴", "2013 年德国杯决赛破门助拜仁成就德国首个男足三冠王后，Mario Gómez 与罗本激情击掌庆祝。"),
            ("bayern-muenchen-v-rb-leipzig-bundesliga-1", "Xabi Alonso", "哈维·阿隆索", "2014–2017", "后腰 CDM", "3座德甲 · 优雅节拍器", "大师级中场 Xabi Alonso 为拜仁破门建功后振臂庆祝，精准长传至今令人赞叹。"),
            ("gettyimages-celticfcbayern", "Kingsley Coman", "金斯利·科曼", "2015–2025", "边锋 WG", "2020 欧冠决赛制胜进球 · 9座德甲", "边路闪电侠 Kingsley Coman 欧冠破门后与队友纵情庆祝，速度与爆发力铸就无数荣耀。"),
            ("gettyimages-632908094-alaba", "David Alaba", "大卫·阿拉巴", "2010–2021", "左后卫 / 中卫", "10座德甲 · 2013 & 2020 两度三冠王", "David Alaba 客场破门后与罗本相拥庆祝，十年左路走廊留下无数经典瞬间。"),
            ("gettyimages-leverkusen-fcbayern", "Javi Martínez", "哈维·马丁内斯", "2012–2021", "后腰 / 中卫", "9座德甲 · 两度欧超杯英雄", "客战勒沃库森铁血中场 Javi Martínez 握拳振臂高呼，标志性的硬汉气质鼓舞全队。"),
            ("bayern-munich-v-borussia-dortmund.jpg", "Michael Ballack", "迈克尔·巴拉克", "2002–2006", "中场 CM", "3座德甲 · 3座德国杯双冠王核心", "效力拜仁四载斩获三座双冠王的中场领袖 Michael Ballack，安联谢幕战前动情相拥告别慕尼黑。"),
        ]
        for frag, eng, cn, era, pos, honors, desc_cn in backup_legends:
            if builder.next_no > 240:
                break
            it = find_first(pool, frag)
            if not it:
                continue
            builder.try_add_card(
                item=it,
                series="legends",
                title=eng.upper(),
                subtitle=f"{era} · CLUB LEGEND",
                subject=eng,
                description=desc_cn,
                available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
                numbered_tiers=[50, 25, 10, 5],
                base_weight=0.88,
                position=pos,
                players=[eng, cn],
                legend_meta={"era": era, "position": pos, "honors": honors},
                supports_auto=bool(sig_map.get(eng)),
                supports_relic=True,
                signature_path=sig_map.get(eng) or sig_map.get("Philipp Lahm"),
                relic_style="home_red",
            )
    assert builder.next_no == 241, f"LEGENDS ended at {builder.next_no}, expected 241"
    print(f"After LEGENDS: next_no = {builder.next_no} (target 241)")

    # =========================================================================
    # 5. CULTURE (18 cards: FCB-241 .. FCB-258) — 100% Pro Stadium, Choreo & Vibe
    # =========================================================================
    CULTURE_PRO_CARDS = [
        ("gettyimages-628959498-robben", "吉祥物伯尼熊", "Official Mascot · Berni", "伯尼熊",
         "安联球场边经典一幕：Arjen Robben 破门后兴奋跑向场边，与拜仁官方吉祥物伯尼熊（Berni）热情拥抱庆祝。", True),
        ("fcb-rma-choreo", "欧冠巅峰全看台 Tifo", "Südkurve Choreo · Real Madrid", "南看台 Choreo",
         "欧冠焦点之夜，拜仁南看台与全场上万红白球迷齐举拼图，以气吞山河的主场声势震慑皇马。", False),
        ("fcb-choreo-stuggi-2", "1900 建队百年传承 Tifo", "27. Februar 1900 · Südkurve", "拜仁建队日记忆",
         "南看台震撼亮出“27. Februar 1900”巨幅拼图与复古红白队徽，铭记俱乐部百年创立初心。", False),
        ("psg-fcb-choreo", "ALLES GEBEN 全力以赴", "UCL Choreo · Südkurve München", "南看台助威",
         "“ALLES GEBEN（全力以赴）”震撼横幅覆盖整片南看台，诠释慕尼黑主场对胜利的永不妥协。", False),
        ("robben-ribery-batman-choreo-fcbbvb", "罗贝里蝙蝠侠经典 Tifo", "Robben & Ribéry · Batman Choreo", "罗贝里传奇助威",
         "足坛最经典的南看台 Tifo 之一：致敬“罗贝里”组合化身超级英雄护卫慕尼黑，震撼德国国家德比。", False),
        ("fcb-boc-choreo", "红白海洋 FCB 主场颂", "Allianz Arena · Full Bowl Choreo", "安联红白海洋",
         "全座满员的安联球场化作整片红白旗帜与拼图海洋，南北看台共同托起 FCB 巨型图腾。", False),
        ("bayern-augsburg-choreo", "巴伐利亚红白菱格 Tifo", "Südkurve Choreo · Allianz Arena", "安联球场 Choreo",
         "南看台整区拼出拜仁慕尼黑经典圆形队徽与巴伐利亚红白条纹，展现世界顶级球迷文化。", False),
        ("bayern-real-choreo", "慕尼黑红袍传奇致敬 Tifo", "Kaiser Choreo · Allianz Arena", "传奇 Tifo",
         "拜仁南看台巨幅 5 号经典战袍拼图铺满整片看台，向俱乐部历史脊梁致以崇高敬意。", False),
        ("franz-choreo-2", "永远的足球皇帝 Tifo", "Franz Beckenbauer Tribute · Südkurve", "足球皇帝纪念",
         "“Kaiser für immer”——安联南看台点亮巨幅黑白传奇画卷，永远怀念伟大的弗朗茨·贝肯鲍尔。", False),
        ("landauer_choreo", "库尔特·兰道尔纪念日 Tifo", "Kurt Landauer · Remembrance Choreo", "俱乐部历史文化",
         "每年德国足球纪念日，南看台都会用巨大拼图追念带领拜仁走出黑暗、奠定现代基础的主席 Kurt Landauer。", False),
        ("arena-suedkurve-fans", "南看台 1972 红白旗舰海", "SÜDKURVE MÜNCHEN 1972", "南看台 1972",
         "“SÜDKURVE MÜNCHEN 1972”标志性标语前挥舞满场红白大旗，五十年来始终是拜仁最炽热的心跳。", False),
        ("champions-league-2025-26-league-phase-md6-1-1-scaled", "25–26 欧冠红焰之夜", "2025–26 UCL · Südkurve Flares", "欧冠主场氛围",
         "2025–26 赛季欧冠主场灯光夜，南看台燃起熊熊红光映照满场助威围巾，点燃欧洲最炽热主场。", False),
        ("pyro-allianz-arena", "北境红雾与看台战旗", "Pyro & Flags · Südkurve", "主场红焰旗海",
         "赛前安联球场南看台弥漫拜仁红烟雾与巨幅飘扬战旗，赛场荷尔蒙与仪式感瞬间拉满。", False),
        ("bayern-munchen-v-villarreal-cf-quarter-final-leg-two-uefa-champions-league", "欧冠淘汰赛红白浪潮", "UCL Quarter-Final · Stadium Tifo", "安联欧冠之夜",
         "广角俯瞰视角下整座安联球场化作红白条纹看台堡垒，迎接欧冠淘汰赛关键大战的到来。", False),
        ("allianz-arena-6", "安联夜战璀璨内场全景", "Allianz Arena · UCL Floodlights", "安联球场",
         "欧冠主题夜灯光洒满绿茵草皮，七万五千名球迷坐镇的安联堡垒在慕尼黑夜空下熠熠生辉。", False),
        ("illuminated-allianz-arena-scaled", "安联落日火红菱格穹顶", "Allianz Arena · Crimson Facade", "安联外立面",
         "黄昏落霞与亮起的拜仁红色 ETFE 气垫交相辉映，展现安联球场极具视觉震撼的建筑美感。", False),
        ("/bayern-muenchen-v-darmstadt-98-dfb-cup.jpg", "兰道尔广场纪念雕塑揭幕", "Kurt-Landauer-Platz · Allianz Arena", "拜仁人文地标",
         "安联球场外广场矗立的库尔特·兰道尔主席铜像，见证慕尼黑百年历史与“Mia san Mia”风骨。", False),
        ("allianz-arena-fans", "赛后南看台致谢时刻", "Südkurve · Post-Match Salute", "球迷文化",
         "胜局终场哨响后满场挥舞围巾的红白看台，“Mia san Mia”永远由场内将士与七万拥趸共同书写。", False),
    ]

    CULTURE_BACKUPS = [
        ("bayern-suedkurve", "南看台助威横幅墙", "Südkurve Banners · Matchday", "南看台",
         "看台护栏前悬挂的各式拜仁官方球迷会旗帜，来自巴伐利亚及世界各地的忠实拥趸共同守护主场。"),
        ("fcb-ultras", "慕尼黑铁杆红白阵列", "Ultras Bayern · Allianz Arena", "拜仁球迷",
         "比赛开场瞬间南看台高高扬起的红白旗帜森林，凝聚起南部之星代代相传的热爱。"),
        ("fcb-rma-arena", "欧冠夜战全座安联球场", "Allianz Arena · Champions Night", "安联球场",
         "大赛之夜座无虚席的安联球场内部广角，绿茵草皮与看台红潮交相呼应。"),
        ("fc-bayern-muenchen-v-fc-kobenhavn", "慕尼黑雪夜安联激战", "Allianz Arena · Winter UCL", "安联雪夜",
         "慕尼黑冬雪纷飞中的欧冠主场之夜，银装素裹更显拜仁红战袍的炽烈本色。"),
    ]

    for frag, c_title, c_sub, c_subj, c_desc, is_berni in CULTURE_PRO_CARDS:
        if builder.next_no > 258:
            break
        it = find_first(pool, frag)
        if not it:
            print(f"  [WARN] Culture miss frag={frag}")
            continue
        builder.try_add_card(
            item=it,
            series="culture",
            title=c_title,
            subtitle=c_sub,
            subject=c_subj,
            description=c_desc,
            available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
            numbered_tiers=[50, 25, 10, 5, 1] if is_berni else [50, 25, 10, 5],
            base_weight=0.92 if is_berni else 0.88,
            supports_auto=False,
            supports_relic=is_berni,
            relic_style="gold_patch" if is_berni else "home_red",
        )
    for frag, c_title, c_sub, c_subj, c_desc in CULTURE_BACKUPS:
        if builder.next_no > 258:
            break
        it = find_first(pool, frag)
        if not it:
            continue
        builder.try_add_card(
            item=it,
            series="culture",
            title=c_title,
            subtitle=c_sub,
            subject=c_subj,
            description=c_desc,
            available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
            numbered_tiers=[50, 25, 10, 5],
            base_weight=0.86,
        )
    assert builder.next_no == 259, f"CULTURE ended at {builder.next_no}, expected 259"
    print(f"After CULTURE: next_no = {builder.next_no} (target 259)")

    # =========================================================================
    # 6. TROPHIES (22 cards: FCB-259 .. FCB-280) — 100% Trophy Lifts & Celebrations
    # =========================================================================
    TROPHY_CARDS = [
        ("2277877644", "德国杯第21冠", "2025–26 DFB-Pokal · Berlin", "德国杯冠军（第21冠）",
         "2026 年 5 月 23 日柏林奥林匹克球场德国杯决赛，队长曼努埃尔·诺伊尔高高举起金杯，率拜仁加冕赛季国内双冠王。",
         "2025–26", "2026-05-23", "柏林奥林匹克体育场", "Manuel Neuer"),
        ("2277881472", "凯恩柏林捧起德国杯", "Harry Kane · DFB-Pokal Champion 2026", "德国杯冠军（第21冠）",
         "2026 年 5 月 23 日柏林奥林匹克球场，哈里·凯恩手捧德国杯金杯，与狂欢的拜仁球迷共同定格双冠荣耀。",
         "2025–26", "2026-05-23", "柏林奥林匹克体育场", "Harry Kane"),
        ("dfb-cup-final-2026-4-scaled", "德国杯与冠军鹦鹉卡卡杜", "DFB-Pokal Trophy & Meisterpapagei", "柏林双冠纪念",
         "2026 年柏林德国杯决赛现场特写：金光闪耀的德国杯奖杯与拜仁夺冠幸运护身符瓷鹦鹉“卡卡杜”同框登场。",
         "2025–26", "2026-05-23", "柏林奥林匹克体育场", "Harry Kane"),
        ("fcb-meisterschale-aa", "2025–26 德甲第35冠银盘", "35th Bundesliga · Meisterschale", "德甲冠军银盘（第35冠）",
         "坐镇安联球场绿茵中央的德甲冠军银盘（Meisterschale）。孔帕尼率领拜仁 2025–26 赛季轰入创纪录 122 球强势力压群雄。",
         "2025–26", "2026-05-16", "慕尼黑安联球场", "Harry Kane"),
        ("fc-bayern-munchen-v-1-fc-koln-bundesliga-scaled", "第35冠收官沙拉盘交接", "Meisterschale Ceremony · 2026", "德甲冠军（第35冠）",
         "2026 年 5 月 16 日安联收官战捧盘时刻，莱昂·格雷茨卡接过并传递德甲冠军银盘，全场红白欢声雷动。",
         "2025–26", "2026-05-16", "慕尼黑安联球场", "Leon Goretzka"),
        ("fc-bayern-munchen-v-1-fc-koln-bundesliga-1-1-scaled", "奥利塞同庆德甲第35冠", "Michael Olise · 2026 Champions", "德甲冠军（第35冠）",
         "2026 年 5 月 16 日德甲冠军收官夜，Michael Olise 携奖杯元素与球迷共庆单赛季破百球的冠军征程。",
         "2025–26", "2026-05-16", "慕尼黑安联球场", "Michael Olise"),
        ("franz-beckenbauer-supercup-2025-1-1-scaled", "2025 贝肯鲍尔超级杯", "Harry Kane Lifts 2025 Supercup", "德国超级杯冠军",
         "2025 年 8 月 16 日斯图加特之夜，哈里·凯恩捧起以足球皇帝命名的首届弗朗茨·贝肯鲍尔超级杯冠军奖杯。",
         "2025–26", "2025-08-16", "斯图加特 MHP 竞技场", "Harry Kane"),
        ("fc-bayern-munchen-v-rb-leipzig-dfb-cup-quarter-final-scaled", "2026 德国杯淘汰赛狂欢", "2025–26 DFB-Pokal · Road to Berlin", "德国杯冠军征程",
         "2026 年德国杯 1/4 决赛主场过关瞬间，拜仁众将相拥怒吼，向柏林决赛稳步迈进并最终笑傲捧杯。",
         "2025–26", "2026-02-11", "慕尼黑安联球场", "Harry Kane"),
        ("fc-bayern-munchen-v-vfb-stuttgart-dfb-cup-final-2026-2-scaled", "柏林看台双冠红白浪潮", "Berlin 2026 · DFB-Pokal Final Fans", "德国杯第21冠",
         "2026 年 5 月 23 日柏林奥林匹克球场看台化作慕尼黑客场，万千红白球迷高举旗帜迎接第 21 座德国杯。",
         "2025–26", "2026-05-23", "柏林奥林匹克体育场", None),
        ("eintracht-frankfurt-v-fc-bayern-munchen-bundesliga-24", "德甲荣耀银盘特写", "The Bundesliga Meisterschale", "德甲冠军银盘",
         "镌刻三十五次拜仁慕尼黑辉煌名字的德国甲级联赛冠军银盘特写，象征德甲霸主的绝对统治力。",
         "2025–26", "2026-05-16", "慕尼黑安联球场", None),
        ("teams-celebrate-winning-the-leagues-scaled", "2025 凯恩职业生涯首冠", "Harry Kane · First Major Trophy", "2024–25 德甲第34冠",
         "2025 年 5 月 18 日慕尼黑玛利亚广场阳台，Harry Kane 笑逐颜开高举职业生涯首座顶级联赛冠军银盘。",
         "2024–25", "2025-05-18", "慕尼黑玛利亚广场", "Harry Kane"),
        ("winning-the-bundesliga-championship-at-marienplatz-1-1", "孔帕尼市政厅高举银盘", "Vincent Kompany · Marienplatz 2025", "德甲冠军（第34冠）",
         "主教练 Vincent Kompany 在慕尼黑市政厅阳台双手高举 Meisterschale，向玛利亚广场数万红白拥趸致敬。",
         "2024–25", "2025-05-18", "慕尼黑玛利亚广场", "Vincent Kompany"),
        ("mueller-sane", "2025 穆勒与萨内共享沙拉盘", "Müller & Sané · 34th League Title", "德甲冠军（第34冠）",
         "2025 年 5 月 10 日安联主场夺冠日，Thomas Müller 与 Leroy Sané 并肩高举第 34 座德甲银盘绽放灿烂笑容。",
         "2024–25", "2025-05-10", "慕尼黑安联球场", "Thomas Müller"),
        ("fc-bayern-munchen-v-borussia-monchengladbach-bundesliga-18", "穆勒生涯第13座德甲银盘", "Thomas Müller · 13× Champion", "德甲第34冠",
         "传奇空间阅读者 Thomas Müller 手捧个人第 13 座德甲冠军银盘向安联南看台致敬，缔造联赛历史夺冠纪录。",
         "2024–25", "2025-05-10", "慕尼黑安联球场", "Thomas Müller"),
        ("fc-bayern-muenchen-v-fc-augsburg-bundesliga-6", "格雷茨卡怀抱德甲银盘", "Goretzka & Meisterschale", "德甲冠军银盘",
         "夺冠夜场上庆祝中的莱昂·格雷茨卡怀抱德甲冠军银盘留影，绽放红白战士的无尽骄傲。",
         "2024–25", "2025-05-10", "慕尼黑安联球场", "Leon Goretzka"),
        ("1-fc-koln-v-fc-bayern-munchen-bundesliga-3-3-scaled", "2023 诺伊尔绝杀夜举盘", "Neuer Lifts Meisterschale · Cologne", "德甲11连冠成就",
         "2023 年 5 月 27 日科隆客场终场绝杀翻盘夺冠，队长诺伊尔高高举起德甲银盘，铸就史无前例十一连冠伟业。",
         "2022–23", "2023-05-27", "科隆莱茵能源球场", "Manuel Neuer"),
        ("1-fc-koln-v-fc-bayern-munchen-bundesliga-2-2-scaled", "穆西亚拉与戴维斯夺冠合影", "Musiala & Davies · 2023 Champions", "德甲冠军（第33冠）",
         "绝杀功臣 Jamal Musiala 与 Alphonso Davies 并肩捧起 Meisterschale，青春风暴定格十一连冠传奇瞬间。",
         "2022–23", "2023-05-27", "科隆莱茵能源球场", "Jamal Musiala"),
        ("paris-saint-germain-v-bayern-munich-uefa-champions-league-final-scaled", "2020 里斯本全胜欧冠六冠", "2020 UCL Champions · Lisbon", "欧冠冠军（第6冠）",
         "2020 年 8 月 23 日里斯本光明球场，全胜夺冠的拜仁众将围抱大耳朵杯怒吼，开启史无前例年度六冠王伟业。",
         "2019–20", "2020-08-23", "里斯本光明球场", "Joshua Kimmich"),
        ("fc-bayern-munich-v-fc-sevilla-uefa-super-cup-20201", "2020 布达佩斯欧洲超级杯", "Javi Martínez · UEFA Super Cup 2020", "欧洲超级杯冠军",
         "2020 年 9 月 24 日布达佩斯，绝杀英雄 Javi Martínez 与全队共举欧洲超级杯金杯完成五冠加冕。",
         "2020–21", "2020-09-24", "布达佩斯普斯卡什竞技场", "Javi Martínez"),
        ("bayer-04-leverkusen-v-fc-bayern-muenchen-dfb-cup-final-scaled", "2020 柏林德国杯第20冠", "2020 DFB-Pokal Winners · Berlin", "德国杯冠军（第20冠）",
         "2020 年 7 月 4 日柏林奥林匹克球场，博阿滕与全队高举德国杯金杯，锁定国内双冠王迈向三冠。",
         "2019–20", "2020-07-04", "柏林奥林匹克体育场", None),
        ("borussia-dortmund-v-fc-bayern-muenchen-uefa-champions-league-final", "2013 温布利首夺三冠王", "Wembley 2013 · Lahm Lifts UCL", "欧冠冠军（第5冠）",
         "2013 年 5 月 25 日伦敦温布利大球场，队长拉姆与施魏因斯泰格携手举起大耳朵杯，奠定德国足坛首个三冠王。",
         "2012–13", "2013-05-25", "伦敦温布利大球场", "Philipp Lahm"),
        ("fc-bayern-muenchen-champions-league-sieger-2001", "2001 欧冠市政厅阳台欢庆", "2001 UCL Winners · Marienplatz", "欧冠冠军（第4冠）",
         "2001 年 5 月 24 日慕尼黑市政厅阳台，卡恩、埃芬伯格率欧冠英雄们高举大耳朵杯与啤酒杯接受全城朝拜。",
         "2000–01", "2001-05-24", "慕尼黑玛利亚广场", "Oliver Kahn"),
    ]

    TROPHY_BACKUPS = [
        ("bayern-munichs-italian-striker-luca-ton-1", "2008 德甲夺冠彩带狂欢", "2008 Champions · Kahn & Toni", "德甲双冠荣耀",
         "2008 年漫天金色纸屑中，卡恩、卢卡·托尼与里贝里高举德甲银盘与啤酒杯欢庆卡恩职业生涯最后双冠。", "2007–08", "2008-05-17", "慕尼黑安联球场", "Oliver Kahn"),
        ("1002799461-scaled", "2021 弗里克与九连冠银盘", "Hansi Flick · 2021 Meisterschale", "德甲九连冠（第31冠）",
         "2021 年 5 月 22 日主帅汉斯·弗里克双手捧起 Meisterschale，完美告别执教两年狂揽七冠的传奇周期。", "2020–21", "2021-05-22", "慕尼黑安联球场", None),
        ("24054126-scaled", "2016 柏林德国杯冠军之夜", "2016 DFB-Pokal · Berlin Celebration", "德国杯冠军（第18冠）",
         "2016 年柏林德国杯点球大战夺冠后，拉姆、莱万多夫斯基与里贝里共同围在银杯旁激情欢庆双冠王。", "2015–16", "2016-05-21", "柏林奥林匹克体育场", "Philipp Lahm"),
        ("fbl-ger-supercup-bayern-munich-dortmund", "2020 德国超级杯五冠加冕", "2020 DFL-Supercup Champions", "德国超级杯冠军",
         "基米希绝杀多特蒙德后，拜仁将士在安联球场高高捧起 2020 年德国超级杯金杯。", "2020–21", "2020-09-30", "慕尼黑安联球场", "Joshua Kimmich"),
    ]

    for frag, t_title, t_sub, t_comp, t_desc, t_season, t_date, t_venue, hero_p in TROPHY_CARDS + TROPHY_BACKUPS:
        if builder.next_no > 280:
            break
        it = find_first(pool, frag)
        if not it:
            print(f"  [WARN] Trophy miss frag={frag}")
            continue
        players_arr = [hero_p] if hero_p else None
        if hero_p == "Harry Kane":
            players_arr = ["Harry Kane", "哈里·凯恩"]
        sig_key = hero_p if hero_p in sig_map else "Harry Kane"
        builder.try_add_card(
            item=it,
            series="trophies",
            title=t_title,
            subtitle=t_sub,
            subject=t_comp,
            description=t_desc,
            available_parallels=["silver_prism", "red_refractor", "allianz_diamond"],
            numbered_tiers=[25, 10, 5, 1],
            base_weight=0.95 if "2025" in t_season or "2024" in t_season else 0.85,
            players=players_arr,
            trophy_meta={
                "competition": t_comp,
                "season": t_season,
                "liftDate": t_date,
                "venue": t_venue,
            },
            supports_auto=True,
            supports_relic=True,
            signature_path=sig_map.get(sig_key),
            relic_style="gold_patch",
        )

    print(f"FINAL CARD COUNT: {len(builder.cards)} (next_no={builder.next_no})")
    CARDS_JSON.parent.mkdir(parents=True, exist_ok=True)
    CARDS_JSON.write_text(json.dumps(builder.cards, ensure_ascii=False, indent=2))
    print(f"Wrote {CARDS_JSON}")


if __name__ == "__main__":
    main()
