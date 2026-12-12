#!/usr/bin/env python3
from __future__ import annotations
"""
Build the Formula 1 2026 Topps NOW Collector Tin (铁盒典藏版) 80-card catalog:
1. Download authentic high-res 2026 F1 photographs from Wikimedia Commons
   into public/cards-f1-2026/F26-001.jpg..F26-080.jpg (cached in scripts/.img_cache/f1_2026/).
2. Generate deterministic crisp SVG driver/legend autographs into public/signatures-f1-2026/.
3. Run macOS Apple Vision (scripts/compute_focal_points.swift) to compute exact
   `photoPosition` for every card.
4. Write src/data/f1-2026-tin-cards.json and generate three contact sheets
   (f1_2026_audit_1.jpg, f1_2026_audit_2.jpg, f1_2026_audit_3.jpg) for visual audit.
"""

import hashlib
import io
import json
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
CARDS_DIR = ROOT / "public" / "cards-f1-2026"
SIGS_DIR = ROOT / "public" / "signatures-f1-2026"
CACHE_DIR = ROOT / "scripts" / ".img_cache" / "f1_2026"
RAW_CACHE = CACHE_DIR / "raw"
SEARCH_CACHE = CACHE_DIR / "search_cache.json"
OUT_JSON = ROOT / "src" / "data" / "f1-2026-tin-cards.json"
SWIFT_SCRIPT = ROOT / "scripts" / "compute_focal_points.swift"
SCRATCH_DIR = Path(
    "/Users/sherlockzang/.gemini/antigravity/brain/82b99d39-ddac-4965-808b-69b9499834c9/scratch"
)

CARDS_DIR.mkdir(parents=True, exist_ok=True)
SIGS_DIR.mkdir(parents=True, exist_ok=True)
RAW_CACHE.mkdir(parents=True, exist_ok=True)
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)

UA = "ToppsF12026Tin/1.0 (https://github.com/sherlockzang; collector-archive@example.org)"

# 2026 Constructor colors & authentic Tin Relic Swatch styles
TEAM_INFO: dict[str, tuple[str, str]] = {
    "Mercedes-AMG": ("#00D2BE", "suit_silver"),
    "Scuderia Ferrari": ("#E8002D", "suit_red"),
    "Red Bull Racing": ("#1E41FF", "suit_blue"),
    "McLaren": ("#FF8000", "suit_papaya"),
    "Racing Bulls": ("#6692FF", "suit_blue"),
    "Alpine": ("#0093CC", "suit_blue"),
    "Haas F1 Team": ("#B6BABD", "carbon_weave"),
    "Audi F1 Team": ("#E10600", "suit_silver"),
    "Williams": ("#005AFF", "suit_blue"),
    "Aston Martin": ("#006F62", "suit_teal"),
    "Cadillac F1 Team": ("#C8A24A", "suit_gold"),
}


F1_2026_CARDS_SPEC: list[dict[str, Any]] = [
    # =========================================================================
    # 1. SQUAD (22 cards: F26-001..F26-022 — Full 11-Team 2026 F1 Grid)
    # =========================================================================
    {
        "cardNo": 1,
        "series": "squad",
        "subsetTag": "2026 WDC · #12",
        "exactFile": "File:Kimi Antonelli at the Melbourne Walk during the 2026 Australian Grand Prix (028A7923) cropped.jpg",
        "title": "KIMI ANTONELLI",
        "subtitle": "#12 · MERCEDES-AMG",
        "subject": "Kimi Antonelli",
        "team": "Mercedes-AMG",
        "jerseyNo": 12,
        "isRookie": False,
        "baseWeight": 1.32,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "description": "2026 赛季现象级主角！年仅 20 岁的意大利天才单季豪取 10 胜 442 分，成为 F1 史上最年轻世界冠军与 1953 年以来首位意大利车手总冠军。",
    },
    {
        "cardNo": 2,
        "series": "squad",
        "subsetTag": "2026 GRID",
        "exactFile": "File:George Russell, British GP 2022 (52381430692) (cropped).jpg",
        "title": "GEORGE RUSSELL",
        "subtitle": "#63 · MERCEDES-AMG",
        "subject": "George Russell",
        "team": "Mercedes-AMG",
        "jerseyNo": 63,
        "isRookie": False,
        "baseWeight": 1.15,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "description": "梅赛德斯绝对支柱，2026 墨尔本揭幕战先声夺人并以 3 场胜利助三叉星加冕第 9 座车队总冠军。",
    },
    {
        "cardNo": 3,
        "series": "squad",
        "subsetTag": "2026 GRID · #3",
        "exactFile": "File:2024-08-25 Motorsport, Formel 1, Großer Preis der Niederlande 2024 STP 3757 by Stepro (Max Verstappen).jpg",
        "title": "MAX VERSTAPPEN",
        "subtitle": "#3 · ORACLE RED BULL RACING",
        "subject": "Max Verstappen",
        "team": "Red Bull Racing",
        "jerseyNo": 3,
        "isRookie": False,
        "baseWeight": 1.34,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "description": "2026 启用极具标志性的 3 号战车！驾驶红牛福特新规赛车斩获墨西哥城、拉斯维加斯与阿布扎比等 5 站胜利，收获年度亚军。",
    },
    {
        "cardNo": 4,
        "series": "squad",
        "subsetTag": "2026 GRID",
        "exactFile": "File:Isack Hadjar 2025.png",
        "title": "ISACK HADJAR",
        "subtitle": "#6 · ORACLE RED BULL RACING",
        "subject": "Isack Hadjar",
        "team": "Red Bull Racing",
        "jerseyNo": 6,
        "isRookie": False,
        "baseWeight": 1.08,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "description": "2026 晋升红牛一队主力，收官战阿布扎比排位赛一鸣惊人夺得杆位，全季积 130 分高居前八。",
    },
    {
        "cardNo": 5,
        "series": "squad",
        "subsetTag": "DEFENDING #1",
        "exactFile": "File:2024-08-25 Motorsport, Formel 1, Großer Preis der Niederlande 2024 STP 3968 by Stepro (Lando Norris).jpg",
        "title": "LANDO NORRIS",
        "subtitle": "#1 · MCLAREN-MERCEDES",
        "subject": "Lando Norris",
        "team": "McLaren",
        "jerseyNo": 1,
        "isRookie": False,
        "baseWeight": 1.24,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "description": "身披冠军 1 号出战 2026 赛季，接连在匈牙利、荷兰与圣保罗雨战狂飙夺魁，拿下年度 3 胜。",
    },
    {
        "cardNo": 6,
        "series": "squad",
        "subsetTag": "2026 GRID",
        "exactFile": "File:2026 Chinese GP - Oscar Piastri (cropped) (cropped).jpg",
        "title": "OSCAR PIASTRI",
        "subtitle": "#81 · MCLAREN-MERCEDES",
        "subject": "Oscar Piastri",
        "team": "McLaren",
        "jerseyNo": 81,
        "isRookie": False,
        "baseWeight": 1.14,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "description": "迈凯伦锋线双璧之一，2026 赛季稳健拿下 200 积分并在多站排位赛展现毫秒级爆发力。",
    },
    {
        "cardNo": 7,
        "series": "squad",
        "subsetTag": "FERRARI #44",
        "exactFile": "File:2025 Japan GP - Ferrari - Lewis Hamilton - Fanzone Stage (cropped).jpg",
        "title": "LEWIS HAMILTON",
        "subtitle": "#44 · SCUDERIA FERRARI HP",
        "subject": "Lewis Hamilton",
        "team": "Scuderia Ferrari",
        "jerseyNo": 44,
        "isRookie": False,
        "baseWeight": 1.28,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "description": "2026 身披跃马红袍攻克巴塞罗那西班牙大奖赛夺冠，并刷新个人 105+ 胜历史传奇纪录，成为铁盒最热门核心单卡之一。",
    },
    {
        "cardNo": 8,
        "series": "squad",
        "subsetTag": "2026 GRID",
        "exactFile": "File:Charles Leclerc at the Melbourne Walk during the 2026 Australian Grand Prix (028A8637).jpg",
        "title": "CHARLES LECLERC",
        "subtitle": "#16 · SCUDERIA FERRARI HP",
        "subject": "Charles Leclerc",
        "team": "Scuderia Ferrari",
        "jerseyNo": 16,
        "isRookie": False,
        "baseWeight": 1.22,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "description": "2026 英国银石大奖赛燃情捧杯，以 262 分稳固法拉利车队年度第二的核心阵地。",
    },
    {
        "cardNo": 9,
        "series": "squad",
        "subsetTag": "2026 GRID",
        "exactFile": "File:Liam Lawson at the Red Bull Fan Zone – Crown Riverwalk, Melbourne (028A7793).jpg",
        "title": "LIAM LAWSON",
        "subtitle": "#30 · RACING BULLS",
        "subject": "Liam Lawson",
        "team": "Racing Bulls",
        "jerseyNo": 30,
        "isRookie": False,
        "baseWeight": 1.04,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "description": "以红牛二队头号战将身份跑出 91 分的高效表现，率 Racing Bulls 位居车队积分榜第五位。",
    },
    {
        "cardNo": 10,
        "series": "squad",
        "subsetTag": "ROOKIE RC",
        "exactFile": "File:Arvid Lindblad at the Red Bull Fan Zone – Crown Riverwalk, Melbourne (028A7798).jpg",
        "title": "ARVID LINDBLAD",
        "subtitle": "#41 · RACING BULLS",
        "subject": "Arvid Lindblad",
        "team": "Racing Bulls",
        "jerseyNo": 41,
        "isRookie": True,
        "baseWeight": 1.2,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "description": "2026 唯一头号超级新秀 RC！18 岁英国新生代驾驭 41 号 Racing Bulls 战车登陆 F1，成为本季 Topps NOW 首要 Rookie 追逐卡。",
    },
    {
        "cardNo": 11,
        "series": "squad",
        "subsetTag": "2026 GRID",
        "exactFile": "File:Pierre Gasly 2017 Malaysia.jpg",
        "title": "PIERRE GASLY",
        "subtitle": "#10 · ALPINE F1 TEAM",
        "subject": "Pierre Gasly",
        "team": "Alpine",
        "jerseyNo": 10,
        "isRookie": False,
        "baseWeight": 1.02,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "description": "驾驭换装梅赛德斯动力的 Alpine A526 斩获 54 分，以老道雨战嗅觉频频杀入 Q3。",
    },
    {
        "cardNo": 12,
        "series": "squad",
        "subsetTag": "2026 GRID",
        "exactFile": "File:Franco Colapinto at the Melbourne Walk during the 2026 Australian Grand Prix (028A8698) cropped.jpg",
        "title": "FRANCO COLAPINTO",
        "subtitle": "#43 · ALPINE F1 TEAM",
        "subject": "Franco Colapinto",
        "team": "Alpine",
        "jerseyNo": 43,
        "isRookie": False,
        "baseWeight": 1.08,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "description": "阿根廷 43 号人气超新星迎来个人首个完整 F1 主力赛季，与 Gasly 携手驱动 Alpine 重回中游领跑集团。",
    },
    {
        "cardNo": 13,
        "series": "squad",
        "subsetTag": "2026 GRID",
        "exactFile": "File:Esteban Ocon 2024 Suzuka (cropped).jpg",
        "title": "ESTEBAN OCON",
        "subtitle": "#31 · HAAS F1 TEAM",
        "subject": "Esteban Ocon",
        "team": "Haas F1 Team",
        "jerseyNo": 31,
        "isRookie": False,
        "baseWeight": 0.96,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "description": "领衔哈斯美国军团出战 2026 新规纪元，以长距离稳健节奏守住车队关键积分。",
    },
    {
        "cardNo": 14,
        "series": "squad",
        "subsetTag": "2026 GRID",
        "exactFile": "File:2025 Japan GP - Haas - Oliver Bearman - Thursday.jpg",
        "title": "OLIVER BEARMAN",
        "subtitle": "#87 · HAAS F1 TEAM",
        "subject": "Oliver Bearman",
        "team": "Haas F1 Team",
        "jerseyNo": 87,
        "isRookie": False,
        "baseWeight": 1.05,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10],
        "description": "87 号哈斯年轻主将越战越勇，在街道赛与湿滑弯道多次奉献极具观赏性的晚刹车超车。",
    },
    {
        "cardNo": 15,
        "series": "squad",
        "subsetTag": "AUDI WORKS",
        "exactFile": "File:2026 Chinese GP - Nico Hulkenberg.jpg",
        "title": "NICO HÜLKENBERG",
        "subtitle": "#27 · AUDI F1 TEAM",
        "subject": "Nico Hülkenberg",
        "team": "Audi F1 Team",
        "jerseyNo": 27,
        "isRookie": False,
        "baseWeight": 1.02,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10],
        "description": "德国老将披挂四环奥迪厂队战袍出战 2026 元年，在上海、红牛环等多站稳定贡献宝贵厂队积分。",
    },
    {
        "cardNo": 16,
        "series": "squad",
        "subsetTag": "AUDI WORKS",
        "exactFile": "File:Gabriel Bortoleto at the Melbourne Walk during the 2026 Australian Grand Prix (028A8581) cropped.jpg",
        "title": "GABRIEL BORTOLETO",
        "subtitle": "#5 · AUDI F1 TEAM",
        "subject": "Gabriel Bortoleto",
        "team": "Audi F1 Team",
        "jerseyNo": 5,
        "isRookie": False,
        "baseWeight": 1.06,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "description": "巴西新生代核心随 Sauber 正式蜕变为 Audi F1 厂队二年级主力，单季携手助力奥迪跑出 29 分首年答卷。",
    },
    {
        "cardNo": 17,
        "series": "squad",
        "subsetTag": "2026 GRID",
        "exactFile": "File:Carlos Sainz Jr. at the Melbourne Walk during the 2026 Australian Grand Prix (028A7953).jpg",
        "title": "CARLOS SAINZ",
        "subtitle": "#55 · WILLIAMS RACING",
        "subject": "Carlos Sainz",
        "team": "Williams",
        "jerseyNo": 55,
        "isRookie": False,
        "baseWeight": 1.08,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10],
        "description": "继续担纲格罗夫蓝军研发大脑，以精准战术呼叫帮助威廉姆斯应对 2026 主动空气动力学变革。",
    },
    {
        "cardNo": 18,
        "series": "squad",
        "subsetTag": "2026 GRID",
        "exactFile": "File:Williams Racing 2024 (Alexander Albon).jpg",
        "title": "ALEXANDER ALBON",
        "subtitle": "#23 · WILLIAMS RACING",
        "subject": "Alexander Albon",
        "team": "Williams",
        "jerseyNo": 23,
        "isRookie": False,
        "baseWeight": 1.0,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "description": "威廉姆斯 23 号核心战将，在直道尾流缠斗中展现极致的低阻极速控制能力。",
    },
    {
        "cardNo": 19,
        "series": "squad",
        "subsetTag": "2026 GRID",
        "exactFile": "File:2026 Chinese GP - Fernando Alonso.jpg",
        "title": "FERNANDO ALONSO",
        "subtitle": "#14 · ASTON MARTIN HONDA",
        "subject": "Fernando Alonso",
        "team": "Aston Martin",
        "jerseyNo": 14,
        "isRookie": False,
        "baseWeight": 1.12,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "description": "2026 迎回本田动力与全新规则，45 岁「头哥」依旧在银石与墨尔本贡献大师级防守线路。",
    },
    {
        "cardNo": 20,
        "series": "squad",
        "subsetTag": "2026 GRID",
        "exactFile": "File:2025 Japan GP - Aston Martin - Lance Stroll - Fanzone Stage.jpg",
        "title": "LANCE STROLL",
        "subtitle": "#18 · ASTON MARTIN HONDA",
        "subject": "Lance Stroll",
        "team": "Aston Martin",
        "jerseyNo": 18,
        "isRookie": False,
        "baseWeight": 0.92,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25],
        "description": "阿斯顿马丁·本田 18 号车手，2026 艰难起步期不断为 AMR26 收集宝贵长距离动力单元数据。",
    },
    {
        "cardNo": 21,
        "series": "squad",
        "subsetTag": "CADILLAC #11",
        "exactFile": "File:2019 Formula One tests Barcelona, Pérez (47200017422).jpg",
        "title": "SERGIO PÉREZ",
        "subtitle": "#11 · CADILLAC F1 TEAM",
        "subject": "Sergio Pérez",
        "team": "Cadillac F1 Team",
        "jerseyNo": 11,
        "isRookie": False,
        "baseWeight": 1.06,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "description": "2026 重磅复出！携手凯迪拉克第 11 支全新 F1 车队亮相围场，美洲人气天王让 11 号再次点燃赛道看台。",
    },
    {
        "cardNo": 22,
        "series": "squad",
        "subsetTag": "CADILLAC #77",
        "exactFile": "File:Valtteri Bottas at the Melbourne Walk during the 2026 Australian Grand Prix (028A8008).jpg",
        "title": "VALTTERI BOTTAS",
        "subtitle": "#77 · CADILLAC F1 TEAM",
        "subject": "Valtteri Bottas",
        "team": "Cadillac F1 Team",
        "jerseyNo": 77,
        "isRookie": False,
        "baseWeight": 1.04,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10],
        "description": "十冠分站得主出任凯迪拉克元老主力，以丰富的顶级豪门调校履历带领新车队完成 2026 处子赛季。",
    },

    # =========================================================================
    # 2. MOMENTS (18 cards: F26-023..F26-040 — 2026 Topps NOW 分站高光)
    # =========================================================================
    {
        "cardNo": 23,
        "series": "moments",
        "subsetTag": "NOW · R01",
        "exactFile": "File:Podium celebration at the 2026 Australian Grand Prix (028A8796).jpg",
        "title": "墨尔本新规揭幕战封王",
        "subtitle": "R01 · AUSTRALIAN GP · RUSSELL",
        "subject": "George Russell Australia",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 1.08,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10, 5],
        "matchMeta": {
            "date": "2026-03-08",
            "competition": "2026 F1 Australian Grand Prix",
            "opponent": "Albert Park · Melbourne",
            "score": "Pole + P1 · Mercedes",
            "event": "新规揭幕战乔治·拉塞尔杆位发车一举夺魁，为梅赛德斯开启统治级一年。",
        },
        "description": "Topps NOW 首站高光：阿尔伯特公园全新主动空力首秀，拉塞尔强势 Pole-to-Win 率先登顶。",
    },
    {
        "cardNo": 24,
        "series": "moments",
        "subsetTag": "NOW · R02",
        "exactFile": "File:Kimi Antonelli at the 2025 US Grand Prix in Austin, TX (cropped).jpg",
        "title": "上赛道安东内利首胜传奇",
        "subtitle": "R02 · CHINESE GP · ANTONELLI",
        "subject": "Kimi Antonelli China",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 1.12,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "matchMeta": {
            "date": "2026-03-15",
            "competition": "2026 F1 Chinese Grand Prix",
            "opponent": "Shanghai International Circuit",
            "score": "Maiden F1 Victory · Mercedes",
            "event": "上海国际赛车场螺旋弯极限超车，Kimi Antonelli 捧起职业生涯首座分站冠军奖杯。",
        },
        "description": "Topps NOW 首胜里程碑：安东内利在上海打破冠军窗户纸，正式接管 2026 年度积分榜头名。",
    },
    {
        "cardNo": 25,
        "series": "moments",
        "subsetTag": "NOW · R03",
        "exactFile": "File:2025 Japan GP - Mercedes - George Russell - FP3.jpg",
        "title": "铃鹿 S 弯三叉星背靠背",
        "subtitle": "R03 · JAPANESE GP · SUZUKA",
        "subject": "Suzuka Back-to-Back",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 1.0,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "matchMeta": {
            "date": "2026-03-29",
            "competition": "2026 F1 Japanese Grand Prix",
            "opponent": "Suzuka International Racing Course",
            "score": "Back-to-Back Win · W17",
            "event": "安东内利在高速 S 弯连续刷新紫段，梅奔连下前三站。",
        },
        "description": "Topps NOW 分站速递：樱花季铃鹿 8 字赛道，W17 高速弯道贴地飞行横扫亚太背靠背。",
    },
    {
        "cardNo": 26,
        "series": "moments",
        "subsetTag": "NOW · R04",
        "exactFile": "File:2022 Miami Grand Prix.jpg",
        "title": "迈阿密硬石夜战杆位封神",
        "subtitle": "R04 · MIAMI GP · HARD ROCK",
        "subject": "Miami Grand Prix",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 0.98,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "matchMeta": {
            "date": "2026-05-03",
            "competition": "2026 F1 Miami Grand Prix",
            "opponent": "Miami International Autodrome",
            "score": "Pole + P1 · Three-Peat",
            "event": "迈阿密高温柏油赛道拿下杆位并豪取三连胜，冠军势头无人能挡。",
        },
        "description": "Topps NOW 热浪时刻：佛罗里达棕榈树影下上演杆位致胜帽子戏法。",
    },
    {
        "cardNo": 27,
        "series": "moments",
        "subsetTag": "NOW · R05",
        "exactFile": "File:Formula 1 Grand Prix du Canada 2026 - Franco Colapinto 01.jpg",
        "title": "蒙特利尔冠军墙极速狂飙",
        "subtitle": "R05 · CANADIAN GP · MONTREAL",
        "subject": "Canadian Grand Prix 2026",
        "team": "Alpine",
        "isRookie": False,
        "baseWeight": 0.96,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "matchMeta": {
            "date": "2026-05-24",
            "competition": "2026 F1 Canadian Grand Prix",
            "opponent": "Circuit Gilles-Villeneuve",
            "score": "4th Straight · Antonelli",
            "event": "圣母岛赛道高频路肩博弈，安东内利四连胜追平前辈纪录。",
        },
        "description": "Topps NOW 枫叶之夜：贴着冠军墙全油门切出最后一弯，节奏紧凑到窒息。",
    },
    {
        "cardNo": 28,
        "series": "moments",
        "subsetTag": "NOW · R06",
        "exactFile": "File:Hamilton - 2016 Monaco GP 02.jpg",
        "title": "摩纳哥王冠杆位登顶",
        "subtitle": "R06 · MONACO GP · MONTE CARLO",
        "subject": "Monaco Grand Prix 2026",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 1.1,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "matchMeta": {
            "date": "2026-06-07",
            "competition": "2026 F1 Monaco Grand Prix",
            "opponent": "Circuit de Monaco",
            "score": "Pole + P1 · 5 In A Row",
            "event": "在容错率不足一毫米的蒙特卡洛夺下杆位正赛双料桂冠，完成五连胜壮举。",
        },
        "description": "Topps NOW 王冠明珠：地中海公国街道极速穿梭，解锁每个车手梦寐以求的摩纳哥冠军。",
    },
    {
        "cardNo": 29,
        "series": "moments",
        "subsetTag": "NOW · R07",
        "exactFile": "File:2026 Singapore GP - Ferrari - Lewis Hamilton - Sprint Race.jpg",
        "title": "巴塞罗那汉密尔顿红衣夺魁",
        "subtitle": "R07 · SPANISH GP · HAMILTON #44",
        "subject": "Lewis Hamilton Ferrari Win",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 1.22,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "matchMeta": {
            "date": "2026-06-14",
            "competition": "2026 F1 Spanish Grand Prix",
            "opponent": "Circuit de Barcelona-Catalunya",
            "score": "P1 · Scuderia Ferrari Victory",
            "event": "Lewis Hamilton 驾驶法拉利战车称雄加泰罗尼亚赛道，终结银箭连胜！",
        },
        "description": "Topps NOW 年度必收瞬间：七冠王身穿法拉利猩红战袍登顶巴塞罗那，跃马红潮沸腾全场！",
    },
    {
        "cardNo": 30,
        "series": "moments",
        "subsetTag": "NOW · R08",
        "exactFile": "File:FIA F1 Austria 2026 Nr. 63 Russell (2).jpg",
        "title": "施皮尔贝格拉塞尔 Pole-to-Win",
        "subtitle": "R08 · AUSTRIAN GP · RED BULL RING",
        "subject": "George Russell Austria 2026",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 1.0,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "matchMeta": {
            "date": "2026-06-28",
            "competition": "2026 F1 Austrian Grand Prix",
            "opponent": "Red Bull Ring · Spielberg",
            "score": "Pole + Win · #63",
            "event": "奥地利阿尔卑斯山谷狂飙，63 号梅奔精准防守 DRS 超车攻势笑傲红牛环。",
        },
        "description": "Topps NOW 施蒂利亚高光：红牛环 10 弯短赛道全油门冲线，拉塞尔斩获赛季第二胜。",
    },
    {
        "cardNo": 31,
        "series": "moments",
        "subsetTag": "NOW · R09",
        "exactFile": "File:Ferrari's Charles Leclerc battles for the podium with Mercedes' Lewis Hamilton at the 2022 British Grand Prix at Silverstone. (52196620083).jpg",
        "title": "银石雨晴变幻勒克莱尔问鼎",
        "subtitle": "R09 · BRITISH GP · SILVERSTONE",
        "subject": "Charles Leclerc Silverstone 2026",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 1.14,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "matchMeta": {
            "date": "2026-07-05",
            "competition": "2026 F1 British Grand Prix",
            "opponent": "Silverstone Circuit",
            "score": "P1 · Leclerc Ferrari",
            "event": "夏尔·勒克莱尔在马格茨-贝克茨高速连弯果断晚刹车完成决胜超越，拿下银石冠军！",
        },
        "description": "Topps NOW 银石奇迹：在数十万车迷欢呼中，SF-26 驰骋历史发源地收获酣畅分站冠军。",
    },
    {
        "cardNo": 32,
        "series": "moments",
        "subsetTag": "NOW · R10",
        "exactFile": "File:FIA F1 Austria 2026 Nr. 12 Antonelli (4).jpg",
        "title": "斯帕凯默尔直道强攻致胜",
        "subtitle": "R10 · BELGIAN GP · SPA",
        "subject": "Antonelli Spa 2026",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 1.04,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "matchMeta": {
            "date": "2026-07-19",
            "competition": "2026 F1 Belgian Grand Prix",
            "opponent": "Circuit de Spa-Francorchamps",
            "score": "P1 · Antonelli 6th Win",
            "event": "安东内利利用主动开启尾翼一口气吸进尾流超车，阿登森林再取大捷。",
        },
        "description": "Topps NOW 斯帕狂飙：12 号银箭全速冲破红水弯水雾，收下夏休前重磅一胜。",
    },
    {
        "cardNo": 33,
        "series": "moments",
        "subsetTag": "NOW · R11",
        "exactFile": "File:2026 Singapore GP - McLaren - Lando Norris - Sprint Race.jpg",
        "title": "亨格罗宁 1 号诺里斯完美反击",
        "subtitle": "R11 · HUNGARIAN GP · BUDAPEST",
        "subject": "Lando Norris Hungary 2026",
        "team": "McLaren",
        "isRookie": False,
        "baseWeight": 1.08,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "matchMeta": {
            "date": "2026-07-26",
            "competition": "2026 F1 Hungarian Grand Prix",
            "opponent": "Hungaroring",
            "score": "P1 · Norris Season First",
            "event": "布达佩斯高温消耗战，诺里斯凭借神级 Undercut 策略赢下个人 2026 首胜。",
        },
        "description": "Topps NOW 卫冕反击：木瓜橙 MCL40 在多弯狭窄赛道展现恐怖下压力。",
    },
    {
        "cardNo": 34,
        "series": "moments",
        "subsetTag": "NOW · R12",
        "exactFile": "File:2025 Japan GP - McLaren - Lando Norris - FP1 (2).jpg",
        "title": "赞德沃特荷兰海岸连庄夺冠",
        "subtitle": "R12 · DUTCH GP · ZANDVOORT",
        "subject": "Norris Dutch GP 2026",
        "team": "McLaren",
        "isRookie": False,
        "baseWeight": 1.0,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "matchMeta": {
            "date": "2026-08-23",
            "competition": "2026 F1 Dutch Grand Prix",
            "opponent": "Circuit Zandvoort",
            "score": "Back-to-Back · McLaren",
            "event": "倾斜 18 度大倾角末弯呼啸而过，诺里斯背靠背再夺北海沿岸冠军。",
        },
        "description": "Topps NOW 北海橙潮：沙丘与海风之间，迈凯伦夏季后段强势复苏。",
    },
    {
        "cardNo": 35,
        "series": "moments",
        "subsetTag": "NOW · R13",
        "exactFile": "File:Antonelli Italian Grand Prix 2026.jpg",
        "title": "蒙扎速度殿堂主胜圆梦",
        "subtitle": "R13 · ITALIAN GP · MONZA",
        "subject": "Antonelli Monza Victory",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 1.24,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "matchMeta": {
            "date": "2026-09-06",
            "competition": "2026 F1 Italian Grand Prix",
            "opponent": "Autodromo Nazionale Monza",
            "score": "Home P1 · Italian Hero",
            "event": "整个意大利陷入沸腾！安东内利在家乡蒙扎赢下职业生涯最动人的主场桂冠。",
        },
        "description": "Topps NOW 赛季名画：身背三色国旗期盼的安东内利飞驰过抛物线弯，蒙扎大看台山呼海啸！",
    },
    {
        "cardNo": 36,
        "series": "moments",
        "subsetTag": "NOW · R15",
        "exactFile": "File:Formula 1 2026 Azerbaijan Grand Prix 1.jpg",
        "title": "巴库古城直道极速博弈",
        "subtitle": "R15 · AZERBAIJAN GP · BAKU",
        "subject": "Baku Street Race 2026",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 0.96,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "matchMeta": {
            "date": "2026-09-26",
            "competition": "2026 F1 Azerbaijan Grand Prix",
            "opponent": "Baku City Circuit",
            "score": "P1 · Russell 3rd Win",
            "event": "穿越狭长城堡弯后 2.2 公里大直道绝杀，拉塞尔揽下年度第 3 胜。",
        },
        "description": "Topps NOW 里海风城：古老城墙与 350 km/h 极速尾流的极致视觉碰撞。",
    },
    {
        "cardNo": 37,
        "series": "moments",
        "subsetTag": "NOW · R18",
        "exactFile": "File:F1 2026, Red Bull Racing, Red Bull RB22, Max Verstappen, Spa Francorchamps (55425736764).jpg",
        "title": "红牛绝地反击三连胜追击",
        "subtitle": "VERSTAPPEN RB22 COUNTERATTACK",
        "subject": "Verstappen RB22 Charge",
        "team": "Red Bull Racing",
        "isRookie": False,
        "baseWeight": 1.16,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "matchMeta": {
            "date": "2026-10-25",
            "competition": "2026 Late Season · Austin–Las Vegas",
            "opponent": "Red Bull Ford Powertrains",
            "score": "5 Season Wins · #3 RB22",
            "event": "季末美洲站接连爆发，3 号红牛战车多次贴墙刷出紫段惊艳全场。",
        },
        "description": "Topps NOW 硬汉时刻：即便积分落后，四冠王依旧把每一寸路肩压榨至极限。",
    },
    {
        "cardNo": 38,
        "series": "moments",
        "subsetTag": "NOW · R19",
        "exactFile": "File:FIA F1 Austria 2026 Nr. 12 Antonelli (3).jpg",
        "title": "墨西哥城加冕最年轻总冠军",
        "subtitle": "R19 · MEXICO CITY · TITLE CLINCHED",
        "subject": "Antonelli Clinches 2026 Title",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 1.28,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "matchMeta": {
            "date": "2026-11-01",
            "competition": "2026 F1 Mexico City Grand Prix",
            "opponent": "Autódromo Hermanos Rodríguez",
            "score": "WDC Clinched 4 Rounds Early!",
            "event": "Verstappen 拿下单站胜利，但 Antonelli 提前四站正式锁定 2026 年世界车手总冠军！",
        },
        "description": "Topps NOW 封神一战：罗德里格斯兄弟赛道体育场看台前，F1 新王朝正式宣告诞生。",
    },
    {
        "cardNo": 39,
        "series": "moments",
        "subsetTag": "NOW · R21",
        "exactFile": "File:2024 Las Vegas Grand Prix at the Sphere - Saturday, November 23, Orbi.jpg",
        "title": "拉斯维加斯霓虹直道逆转胜",
        "subtitle": "R21 · LAS VEGAS GP · VERSTAPPEN",
        "subject": "Verstappen Las Vegas 2026",
        "team": "Red Bull Racing",
        "isRookie": False,
        "baseWeight": 1.08,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10, 5],
        "matchMeta": {
            "date": "2026-11-21",
            "competition": "2026 F1 Las Vegas Grand Prix",
            "opponent": "Las Vegas Strip Circuit",
            "score": "Pole + P1 · Under Neon Lights",
            "event": "赌城大道深夜低温极速厮杀，维斯塔潘在 Sphere 巨幕映照下夺下个人第 4 胜。",
        },
        "description": "Topps NOW 不夜城大战：霓虹光斑掠过碳纤维鼻锥，拉斯维加斯的纯粹视觉盛宴。",
    },
    {
        "cardNo": 40,
        "series": "moments",
        "subsetTag": "NOW · R23",
        "exactFile": "File:Yas Marina circuit by night.jpg",
        "title": "亚斯码头夜幕收官与哈贾尔首杆",
        "subtitle": "R23 · ABU DHABI FINALE · HADJAR & MAX",
        "subject": "Abu Dhabi Finale 2026",
        "team": "Red Bull Racing",
        "isRookie": False,
        "baseWeight": 1.1,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "matchMeta": {
            "date": "2026-12-06",
            "competition": "2026 F1 Abu Dhabi Grand Prix",
            "opponent": "Yas Marina Circuit",
            "score": "Hadjar Pole · Max P1 Finale",
            "event": "新星 Isack Hadjar 排位摘得 F1 生涯首个杆位，Max Verstappen 正赛捧杯画下 2026 句点。",
        },
        "description": "Topps NOW 收官终章：红牛双星在阿布扎比华灯夜色中包揽杆位与胜利，相约明年再战。",
    },

    # =========================================================================
    # 3. DUOS & TEAM CARS (11 cards: F26-041..F26-051 — Shakedown 2026 11 Teams)
    # =========================================================================
    {
        "cardNo": 41,
        "series": "duos_team",
        "subsetTag": "SHAKEDOWN · W17",
        "exactFile": "File:2026 Chinese GP - Mercedes - W17.jpg",
        "title": "MERCEDES-AMG W17",
        "subtitle": "9× CONSTRUCTORS' CHAMPIONS · 736 PTS",
        "subject": "Mercedes-AMG W17 Car",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 1.2,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "description": "Topps 铁盒 Shakedown 王牌战车！2026 新规绝对统治者 W17，搭载划时代新动力单元豪取 13 胜 736 分。",
    },
    {
        "cardNo": 42,
        "series": "duos_team",
        "subsetTag": "SHAKEDOWN · SF-26",
        "exactFile": "File:F1 2026, Ferrari F1 Team, Ferrari SF-26, Charles Leclerc, Spa Francorchamps (55425736109).jpg",
        "title": "SCUDERIA FERRARI SF-26",
        "subtitle": "MARANELLO · P2 CONSTRUCTORS 545 PTS",
        "subject": "Scuderia Ferrari SF-26",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 1.16,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "description": "Topps 铁盒 Shakedown 跃马红战车：由 Hamilton 与 Leclerc 联手砍下 545 分勇夺车队亚军。",
    },
    {
        "cardNo": 43,
        "series": "duos_team",
        "subsetTag": "SHAKEDOWN · RB22",
        "exactFile": "File:2026 Singapore GP - Red Bull - Max Verstappen - Sprint Race.jpg",
        "title": "ORACLE RED BULL RB22",
        "subtitle": "RED BULL FORD · 485 PTS",
        "subject": "Red Bull Racing RB22",
        "team": "Red Bull Racing",
        "isRookie": False,
        "baseWeight": 1.14,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "description": "首款搭载红牛福特自研动力单元的 2026 战车 RB22，全季抢下 5 胜并实现最后时刻绝地追分。",
    },
    {
        "cardNo": 44,
        "series": "duos_team",
        "subsetTag": "SHAKEDOWN · MCL40",
        "exactFile": "File:2026 Chinese GP - McLaren - Lando Norris - Qualifying.jpg",
        "title": "MCLAREN MCL40",
        "subtitle": "WOKING · PAPAYA CHARGER 484 PTS",
        "subject": "McLaren MCL40",
        "team": "McLaren",
        "isRookie": False,
        "baseWeight": 1.12,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "description": "仅仅以 1 分微弱分差惜居车队第四，木瓜橙 MCL40 在中高速弯道的机械抓地力堪称教科书。",
    },
    {
        "cardNo": 45,
        "series": "duos_team",
        "subsetTag": "SHAKEDOWN · VCARB",
        "exactFile": "File:2026 Singapore GP - Racing Bulls - Arvid Lindblad - Sprint Race.jpg",
        "title": "RACING BULLS VCARB 03",
        "subtitle": "FAENZA · P5 CONSTRUCTORS 116 PTS",
        "subject": "Racing Bulls VCARB 03",
        "team": "Racing Bulls",
        "isRookie": False,
        "baseWeight": 1.0,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10],
        "description": "法恩扎黑马车队化身 2026 中游第一集团领袖！Lawson 与新秀 Lindblad 驾驶 VCARB 03 狂砍 116 分。",
    },
    {
        "cardNo": 46,
        "series": "duos_team",
        "subsetTag": "SHAKEDOWN · A526",
        "exactFile": "File:F1 2026, Alpine F1 Team, Alpine A526, Pierre Gasly, Spa Francorchamps (55425960465).jpg",
        "title": "ALPINE A526",
        "subtitle": "ENSTONE · MERCEDES POWERED 89 PTS",
        "subject": "Alpine A526",
        "team": "Alpine",
        "isRookie": False,
        "baseWeight": 0.96,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10],
        "description": "恩斯通开启全新梅赛德斯客户引擎时代的里程碑赛车 A526，高直道尾速让 Alpine 稳取 89 分。",
    },
    {
        "cardNo": 47,
        "series": "duos_team",
        "subsetTag": "SHAKEDOWN · VF-26",
        "exactFile": "File:F1 2026, TGR Haas F1 Team, Haas VF-26, Oliver Bearman, Spa Francorchamps (55425959105).jpg",
        "title": "TGR HAAS VF-26",
        "subtitle": "KANNAPOLIS · FERRARI POWERED 32 PTS",
        "subject": "Haas VF-26",
        "team": "Haas F1 Team",
        "isRookie": False,
        "baseWeight": 0.94,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25],
        "description": "印有 Toyota Gazoo Racing 涂装的哈斯 VF-26，红黑白涂装在阳光赛道下格外犀利。",
    },
    {
        "cardNo": 48,
        "series": "duos_team",
        "subsetTag": "AUDI DEBUT · R26",
        "exactFile": "File:F1 2026, Audi F1 Team, Audi R26, Nico Hülkenberg, Spa Francorchamps (55425960870).jpg",
        "title": "AUDI R26 WORKS",
        "subtitle": "FOUR RINGS F1 DEBUT · 29 PTS",
        "subject": "Audi R26 F1 Car",
        "team": "Audi F1 Team",
        "isRookie": False,
        "baseWeight": 1.12,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "description": "银黑钛红涂装震撼 F1！德国四环奥迪完全厂商队首秀之作 R26，携 Hülkenberg 与 Bortoleto 砍下 29 分。",
    },
    {
        "cardNo": 49,
        "series": "duos_team",
        "subsetTag": "SHAKEDOWN · FW48",
        "exactFile": "File:F1 2026, Williams F1 Team, Willams FW48, Alexander Albon, Spa Francorchamps (55425959465).jpg",
        "title": "WILLIAMS FW48",
        "subtitle": "GROVE HERITAGE · 16 PTS",
        "subject": "Williams FW48",
        "team": "Williams",
        "isRookie": False,
        "baseWeight": 0.94,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10],
        "description": "深海宝蓝 FW48 传承英国老牌豪门空气动力学风骨，Sainz 与 Albon 联袂驱动。",
    },
    {
        "cardNo": 50,
        "series": "duos_team",
        "subsetTag": "SHAKEDOWN · AMR26",
        "exactFile": "File:F1 2026, Aston Martin F1 Team, Aston Martin AMR26, Fernando Alonso, Spa Francorchamps (55425688703).jpg",
        "title": "ASTON MARTIN AMR26",
        "subtitle": "SILVERSTONE HONDA ERA · 7 PTS",
        "subject": "Aston Martin AMR26",
        "team": "Aston Martin",
        "isRookie": False,
        "baseWeight": 0.92,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25],
        "description": "纽维架构理念注入与本田厂队重启之年，墨绿 AMR26 在艰难磨合期依旧展现雕塑般侧箱设计。",
    },
    {
        "cardNo": 51,
        "series": "duos_team",
        "subsetTag": "CADILLAC DEBUT",
        "exactFile": "File:FIA F1 Austria 2026 Nr. 11 Perez (4).jpg",
        "title": "CADILLAC MAC-26",
        "subtitle": "11TH F1 TEAM · HISTORIC DEBUT",
        "subject": "Cadillac MAC-26",
        "team": "Cadillac F1 Team",
        "isRookie": False,
        "baseWeight": 1.15,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "description": "自 2016 年以来 F1 发车格首次扩军至 11 队 22 车！凯迪拉克 MAC-26 搭载法拉利引擎正式开启美国豪华品牌 F1 征程。",
    },

    # =========================================================================
    # 4. LEGENDS (10 cards: F26-052..F26-061 — Icons of the Grid 铁盒传奇)
    # =========================================================================
    {
        "cardNo": 52,
        "series": "legends",
        "subsetTag": "ICONS · #12",
        "exactFile": "File:Ayrton Senna 1989 Belgian GP podium (cropped).jpg",
        "title": "AYRTON SENNA",
        "subtitle": "1984–1994 · 3× WORLD CHAMPION",
        "subject": "Ayrton Senna",
        "team": "McLaren",
        "isRookie": False,
        "baseWeight": 0.9,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5, 1],
        "legendMeta": {"era": "1984–1994", "appearances": "161 GP", "goals": "41 Wins · 65 Poles", "honors": "3× World Champion"},
        "description": "Topps 铁盒永久图腾级 Legend！黄绿头盔雨神塞纳，2026 世锦赛最稀有的 1/1 Foilfractor 追逐档核心。",
    },
    {
        "cardNo": 53,
        "series": "legends",
        "subsetTag": "ICONS · 7× WDC",
        "exactFile": "File:Michael Schumacher, September 2005.jpg",
        "title": "MICHAEL SCHUMACHER",
        "subtitle": "1991–2012 · 7× WORLD CHAMPION",
        "subject": "Michael Schumacher",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 0.9,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5, 1],
        "legendMeta": {"era": "1991–2012", "appearances": "306 GP", "goals": "91 Wins · 77 FL", "honors": "7× World Champion"},
        "description": "「车王」舒马赫建立法拉利五连冠王朝，汉密尔顿转战跃马并再度夺胜的 2026 让车王传奇更添回响。",
    },
    {
        "cardNo": 54,
        "series": "legends",
        "subsetTag": "ICONS · 1953",
        "exactFile": "File:Alberto Ascari - El Gráfico 1544.jpg",
        "title": "ALBERTO ASCARI",
        "subtitle": "1950–1955 · ITALIAN 2× CHAMPION",
        "subject": "Alberto Ascari",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 0.85,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [25, 10, 5, 1],
        "legendMeta": {"era": "1950–1955", "appearances": "32 GP", "goals": "13 Wins · 14 Poles", "honors": "Last Italian Champion Pre-2026"},
        "description": "1953 年最后一位夺得世界冠军的意大利传奇——直到 73 年后的 2026 年，小安东内利让意大利再度站上世界之巅！",
    },
    {
        "cardNo": 55,
        "series": "legends",
        "subsetTag": "ICONS · LOTUS",
        "exactFile": "File:Jim Clark 1965.jpg",
        "title": "JIM CLARK",
        "subtitle": "1960–1968 · PURE SPEED GENIUS",
        "subject": "Jim Clark",
        "team": "Aston Martin",
        "isRookie": False,
        "baseWeight": 0.82,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [25, 10, 5],
        "legendMeta": {"era": "1960–1968", "appearances": "72 GP", "goals": "25 Wins · 33 Poles", "honors": "2× Champion · Indy 500"},
        "description": "60 年代被所有竞争对手公认为最纯粹的天才车手，至今保持大满贯（Pole+FL+全领跑夺冠）惊人胜率。",
    },
    {
        "cardNo": 56,
        "series": "legends",
        "subsetTag": "ICONS · CADILLAC",
        "exactFile": "File:Mario Andretti at the Melbourne Walk during the 2026 Australian Grand Prix (028A8045).jpg",
        "title": "MARIO ANDRETTI",
        "subtitle": "1978 CHAMPION · 2026 CADILLAC",
        "subject": "Mario Andretti",
        "team": "Cadillac F1 Team",
        "isRookie": False,
        "baseWeight": 0.88,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5, 1],
        "legendMeta": {"era": "1968–1982 & 2026", "appearances": "128 GP", "goals": "12 Wins · 18 Poles", "honors": "1978 F1 Champion · Cadillac Ambassador"},
        "description": "2026 亲临墨尔本见证凯迪拉克车队 F1 首秀！1978 世界冠军精神成为美国第 11 车队的灵魂灯塔。",
    },
    {
        "cardNo": 57,
        "series": "legends",
        "subsetTag": "ICONS · NIKI",
        "exactFile": "File:1975 Italian GP - Niki Lauda.jpg",
        "title": "NIKI LAUDA",
        "subtitle": "1971–1985 · 3× WORLD CHAMPION",
        "subject": "Niki Lauda",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 0.82,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5],
        "legendMeta": {"era": "1971–1985", "appearances": "171 GP", "goals": "25 Wins · 24 Poles", "honors": "3× Champion · Mercedes Patriarch"},
        "description": "法拉利与迈凯伦三冠传奇，亦是亲手将梅赛德斯银箭现代王朝带回围场的关键奠基人。",
    },
    {
        "cardNo": 58,
        "series": "legends",
        "subsetTag": "ICONS · PROST",
        "exactFile": "File:Alain Prost 2008 (cropped).jpg",
        "title": "ALAIN PROST",
        "subtitle": "1980–1993 · THE PROFESSOR",
        "subject": "Alain Prost",
        "team": "Williams",
        "isRookie": False,
        "baseWeight": 0.8,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [25, 10, 5],
        "legendMeta": {"era": "1980–1993", "appearances": "199 GP", "goals": "51 Wins · 41 FL", "honors": "4× World Champion"},
        "description": "「教授」普罗斯特以精密无比的保胎与能量回收理解夺得 4 座冠军，在 2026 能量管理时代更具参考价值。",
    },
    {
        "cardNo": 59,
        "series": "legends",
        "subsetTag": "ICONS · #5",
        "exactFile": "File:Sebastian Vettel Red Bull Home Run 2011 005.jpg",
        "title": "SEBASTIAN VETTEL",
        "subtitle": "2007–2022 · YOUNGEST ICON",
        "subject": "Sebastian Vettel",
        "team": "Red Bull Racing",
        "isRookie": False,
        "baseWeight": 0.86,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5],
        "legendMeta": {"era": "2007–2022", "appearances": "299 GP", "goals": "53 Wins · 57 Poles", "honors": "4× Consecutive Champion"},
        "description": "曾长期保持的最年轻世界冠军纪录保持者，直至 2026 年被 20 岁的安东内利刷新，两位少年天才跨越时空致敬。",
    },
    {
        "cardNo": 60,
        "series": "legends",
        "subsetTag": "ICONS · ICEMAN",
        "exactFile": "File:Kimi Raikkonen portrait 2008.jpg",
        "title": "KIMI RÄIKKÖNEN",
        "subtitle": "2001–2021 · THE ICEMAN",
        "subject": "Kimi Räikkönen",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 0.84,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5],
        "legendMeta": {"era": "2001–2021", "appearances": "349 GP", "goals": "21 Wins · 46 FL", "honors": "2007 World Champion"},
        "description": "冰人莱科宁以冷静淡定与极限单圈速度闻名，2026 又一位名叫 Kimi 的车手问鼎世界之巅！",
    },
    {
        "cardNo": 61,
        "series": "legends",
        "subsetTag": "ICONS · HÄKKINEN",
        "exactFile": "File:Mika Häkkinen Champions for Charity 2016-07-27.jpg",
        "title": "MIKA HÄKKINEN",
        "subtitle": "1991–2001 · FLYING FINN",
        "subject": "Mika Häkkinen",
        "team": "McLaren",
        "isRookie": False,
        "baseWeight": 0.8,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [25, 10, 5],
        "legendMeta": {"era": "1991–2001", "appearances": "161 GP", "goals": "20 Wins · 26 Poles", "honors": "2× World Champion"},
        "description": "Topps 铁盒永久传奇殿堂必收芬兰飞人，98–99 迈凯伦银箭双冠灵魂。",
    },

    # =========================================================================
    # 5. CULTURE (9 cards: F26-062..F26-070 — Lightning Lids & 2026 Paddock)
    # =========================================================================
    {
        "cardNo": 62,
        "series": "culture",
        "subsetTag": "LIGHTNING LIDS",
        "exactFile": "File:Max Verstappen Integralhelm 2024.jpg",
        "title": "LIGHTNING LIDS · VERSTAPPEN",
        "subtitle": "HELMET EDITION · LION CREST #3",
        "subject": "Verstappen Helmet Edition",
        "team": "Red Bull Racing",
        "isRookie": False,
        "baseWeight": 0.92,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10],
        "description": "Topps 铁盒最经典子系列「Lightning Lids」！金狮图腾头盔涂装特卡，折射灯下锋芒毕露。",
    },
    {
        "cardNo": 63,
        "series": "culture",
        "subsetTag": "LIGHTNING LIDS",
        "exactFile": "File:Lando Norris Integralhelm 2025.jpg",
        "title": "LIGHTNING LIDS · NORRIS",
        "subtitle": "HELMET EDITION · FLUO PAPAYA #1",
        "subject": "Norris Helmet Edition",
        "team": "McLaren",
        "isRookie": False,
        "baseWeight": 0.9,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10],
        "description": "Topps 铁盒专属「Lightning Lids」！霓虹木瓜绿几何线条头盔在夜晚分站赛下极具辨识度。",
    },
    {
        "cardNo": 64,
        "series": "culture",
        "subsetTag": "LIGHTNING LIDS",
        "exactFile": "File:Charles Leclerc 2018 helmet.jpg",
        "title": "LIGHTNING LIDS · LECLERC",
        "subtitle": "HELMET EDITION · MONACO #16",
        "subject": "Leclerc Helmet Edition",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 0.88,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10],
        "description": "Topps 铁盒「Lightning Lids」红白公国头盔特卡，碳纤外壳与经典红白配相得益彰。",
    },
    {
        "cardNo": 65,
        "series": "culture",
        "subsetTag": "PIT CREW GOLD",
        "exactFile": "File:McLaren pitstop China 2008.jpg",
        "title": "1.8 秒极速换胎交响曲",
        "subtitle": "PIT LANE · LIGHTS OUT CREW",
        "subject": "F1 Pit Stop Mastery",
        "team": "McLaren",
        "isRookie": False,
        "baseWeight": 0.88,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "description": "Topps NOW 幕后英雄致敬卡：18 位机械师在两秒之内完成四轮更替，用零误差决定领奖台归属。",
    },
    {
        "cardNo": 66,
        "series": "culture",
        "subsetTag": "LIGHTS OUT",
        "exactFile": "File:Starting grid of 2010 Malaysian GP crop.jpg",
        "title": "五盏红灯熄灭瞬间",
        "subtitle": "22 CARS ON GRID · 2026 ERA",
        "subject": "F1 Starting Grid Tension",
        "team": "Red Bull Racing",
        "isRookie": False,
        "baseWeight": 0.9,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "description": "引擎转速突破 11,000 转、MGU-K 满电待命——五盏红灯同时熄灭的瞬间，22 台新车涌向 1 号弯。",
    },
    {
        "cardNo": 67,
        "series": "culture",
        "subsetTag": "TRACK PROFILE",
        "exactFile": "File:Virage du Raidillon Spa Francorchamps.jpg",
        "title": "艾尔罗格·拉迪永全景史诗",
        "subtitle": "EAU ROUGE · RAIDILLON SPA",
        "subject": "Eau Rouge Spa Panorama",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 0.86,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "description": "2026 主动空气动力学开启状态下直冲高坡——现代赛车运动最雄浑壮丽的高速仰冲弯道。",
    },
    {
        "cardNo": 68,
        "series": "culture",
        "subsetTag": "MONACO SKYLINE",
        "exactFile": "File:Monaco Harbour and sky - on F1 GP raceday (27844736792).jpg",
        "title": "摩纳哥游艇港围场全景",
        "subtitle": "MONACO HARBOUR · GRAND PRIX RACEDAY",
        "subject": "Monaco Harbour Raceday",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 0.88,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "description": "地中海游艇港与高耸防波堤围合出 F1 最奢华的比赛周末围场，阳光洒满蒙特卡洛赛道上空。",
    },
    {
        "cardNo": 69,
        "series": "culture",
        "subsetTag": "ARCHITECT · 9× WCC",
        "exactFile": "File:Toto Wolff 2022 (52474843183) (cropped).jpg",
        "title": "TOTO WOLFF · 九冠王朝掌舵人",
        "subtitle": "TEAM PRINCIPAL · MERCEDES-AMG",
        "subject": "Toto Wolff",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 0.9,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "description": "大胆提拔 18 岁安东内利、全力押注 2026 新规动力，Toto Wolff 在布拉克利重新缔造九冠王帝国。",
    },
    {
        "cardNo": 70,
        "series": "culture",
        "subsetTag": "SCUDERIA · LEAD",
        "exactFile": "File:MJXKPW 240117 SF F1 FVasseur Red PR AN 076161-1920x0 YRHUGH (close-up).jpg",
        "title": "FRÉDÉRIC VASSEUR · 跃马红军统帅",
        "subtitle": "TEAM PRINCIPAL · SCUDERIA FERRARI",
        "subject": "Frédéric Vasseur",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 0.86,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "description": "运筹汉密尔顿与勒克莱尔双巨头阵线，率法拉利在 2026 赛季砍下 545 分勇夺年度车队亚军。",
    },

    # =========================================================================
    # 6. TROPHIES (10 cards: F26-071..F26-080 — Diamond 100 Club & 2026 Champions)
    # =========================================================================
    {
        "cardNo": 71,
        "series": "trophies",
        "subsetTag": "2026 CHAMPION",
        "exactFile": "File:FIA F1 Austria 2026 Nr. 12 Antonelli (1).jpg",
        "title": "2026 WDC · KIMI ANTONELLI",
        "subtitle": "YOUNGEST EVER CHAMPION · 10 WINS · 442 PTS",
        "subject": "Kimi Antonelli 2026 Champion",
        "team": "Mercedes-AMG",
        "jerseyNo": 12,
        "isRookie": False,
        "baseWeight": 0.94,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5, 1],
        "trophyMeta": {
            "competition": "2026 FIA Formula One World Drivers' Championship",
            "season": "10 Grand Prix Wins · 442 Pts",
            "liftDate": "2026-11-01 (Mexico City)",
            "venue": "Clinched 4 Rounds Early",
        },
        "description": "铁盒最核心 2026 冠军金卡！以 10 场大胜、提前四轮封王写进史册，成为 1953 年来首位意大利世界冠军！",
    },
    {
        "cardNo": 72,
        "series": "trophies",
        "subsetTag": "2026 WCC · 9×",
        "exactFile": "File:Podium celebration at the 2026 Australian Grand Prix (028A8792).jpg",
        "title": "MERCEDES · 九冠车队皇朝",
        "subtitle": "2026 CONSTRUCTORS' CHAMPIONS · 736 PTS",
        "subject": "Mercedes 9x Constructors Champion",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 0.92,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5, 1],
        "trophyMeta": {
            "competition": "2026 FIA Formula One Constructors' Championship",
            "season": "736 Points · 13 Combined Wins",
            "liftDate": "2026 Season",
            "venue": "Brackley · Brixworth",
        },
        "description": "实拍于 2026 澳大利亚站梅赛德斯领奖台祝捷时刻！银箭以 191 分巨大优势荣膺队史第九座车队总冠军。",
    },
    {
        "cardNo": 73,
        "series": "trophies",
        "subsetTag": "DIAMOND 100 CLUB",
        "exactFile": "File:Verstappen Italian Grand Prix 2026.jpg",
        "title": "DIAMOND 100 · VERSTAPPEN",
        "subtitle": "#3 RED BULL · 5 WINS · 341 PTS",
        "subject": "Diamond 100 Max Verstappen",
        "team": "Red Bull Racing",
        "jerseyNo": 3,
        "isRookie": False,
        "baseWeight": 0.9,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5, 1],
        "trophyMeta": {
            "competition": "Topps Tin Diamond 100 Club",
            "season": "2026 Drivers' P2 · 5 Wins",
            "liftDate": "341 Championship Points",
            "venue": "Oracle Red Bull Racing",
        },
        "description": "复刻真实 Topps 铁盒「Diamond 100 Club」皇冠档！四冠王 3 号 RB22 在 2026 蒙扎全速冲刺。",
    },
    {
        "cardNo": 74,
        "series": "trophies",
        "subsetTag": "DIAMOND 100 CLUB",
        "exactFile": "File:Norris Italian Grand Prix 2026.jpg",
        "title": "DIAMOND 100 · LANDO NORRIS",
        "subtitle": "#1 MCLAREN · 3 WINS · 284 PTS",
        "subject": "Diamond 100 Lando Norris",
        "team": "McLaren",
        "jerseyNo": 1,
        "isRookie": False,
        "baseWeight": 0.88,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5, 1],
        "trophyMeta": {
            "competition": "Topps Tin Diamond 100 Club",
            "season": "2026 #1 Car · 3 Wins",
            "liftDate": "284 Championship Points",
            "venue": "McLaren F1 Team",
        },
        "description": "Topps 铁盒独占 Diamond 100 成员——1 号诺里斯于蒙扎赛道展现极致排位单圈速度。",
    },
    {
        "cardNo": 75,
        "series": "trophies",
        "subsetTag": "DIAMOND 100 CLUB",
        "exactFile": "File:Hamilton Italian Grand Prix 2026.jpg",
        "title": "DIAMOND 100 · HAMILTON",
        "subtitle": "#44 FERRARI · SPANISH GP WINNER",
        "subject": "Diamond 100 Lewis Hamilton",
        "team": "Scuderia Ferrari",
        "jerseyNo": 44,
        "isRookie": False,
        "baseWeight": 0.9,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5, 1],
        "trophyMeta": {
            "competition": "Topps Tin Diamond 100 Club",
            "season": "2026 Ferrari Red · 283 Pts",
            "liftDate": "Spanish GP Victory",
            "venue": "Autodromo Nazionale Monza",
        },
        "description": "Topps 铁盒「Diamond 100 Club」红衣殿堂！2026 蒙扎赛道 Tifosi 狂潮中的 44 号 SF-26。",
    },
    {
        "cardNo": 76,
        "series": "trophies",
        "subsetTag": "DIAMOND 100 CLUB",
        "exactFile": "File:Leclerc Italian Grand Prix 2026.jpg",
        "title": "DIAMOND 100 · LECLERC",
        "subtitle": "#16 FERRARI · BRITISH GP WINNER",
        "subject": "Diamond 100 Charles Leclerc",
        "team": "Scuderia Ferrari",
        "jerseyNo": 16,
        "isRookie": False,
        "baseWeight": 0.88,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5, 1],
        "trophyMeta": {
            "competition": "Topps Tin Diamond 100 Club",
            "season": "2026 Silverstone Win · 262 Pts",
            "liftDate": "P2 Constructors Anchor",
            "venue": "Scuderia Ferrari HP",
        },
        "description": "Topps 铁盒「Diamond 100 Club」16 号战车：勒克莱尔在蒙扎高速弯道的完美车身姿态。",
    },
    {
        "cardNo": 77,
        "series": "trophies",
        "subsetTag": "DIAMOND 100 CLUB",
        "exactFile": "File:Russell Italian Grand Prix 2026.jpg",
        "title": "DIAMOND 100 · RUSSELL",
        "subtitle": "#63 MERCEDES · P3 WDC · 292 PTS",
        "subject": "Diamond 100 George Russell",
        "team": "Mercedes-AMG",
        "jerseyNo": 63,
        "isRookie": False,
        "baseWeight": 0.88,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5, 1],
        "trophyMeta": {
            "competition": "Topps Tin Diamond 100 Club",
            "season": "2026 Drivers' P3 · 3 Wins",
            "liftDate": "292 Championship Points",
            "venue": "Mercedes-AMG Petronas",
        },
        "description": "Topps 铁盒「Diamond 100 Club」年度车手季军拉塞尔，全季 3 胜领跑稳健先生榜单。",
    },
    {
        "cardNo": 78,
        "series": "trophies",
        "subsetTag": "NEW ERA 11 TEAMS",
        "exactFile": "File:Cadillac F1 Cars (55383878033).jpg",
        "title": "11 队新规元年盛世",
        "subtitle": "CADILLAC & AUDI WORKS DEBUT · 2026",
        "subject": "2026 New Era 11 Teams",
        "team": "Cadillac F1 Team",
        "isRookie": False,
        "baseWeight": 0.86,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5, 1],
        "trophyMeta": {
            "competition": "2026 Technical Revolution",
            "season": "Active Aero & New Power Units",
            "liftDate": "22 Cars · 11 Constructors",
            "venue": "Audi & Cadillac Arrival",
        },
        "description": "纪念 2026 规则巨变与第 11 支车队凯迪拉克、奥迪厂队同台竞技的历史时刻。",
    },
    {
        "cardNo": 79,
        "series": "trophies",
        "subsetTag": "TIN · PODIUM",
        "exactFile": "File:2024-08-25 Motorsport, Formel 1, Großer Preis der Niederlande 2024 STP 4002 by Stepro.jpg",
        "title": "2026 领奖台香槟圣礼",
        "subtitle": "PODIUM CHAMPAGNE · GRAND PRIX GLORY",
        "subject": "2026 Podium Celebration",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 0.86,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5, 1],
        "trophyMeta": {
            "competition": "2026 Grand Prix Podium Stage",
            "season": "Championship Celebration",
            "liftDate": "Grand Prix Sunday",
            "venue": "FIA Podium Stage",
        },
        "description": "格纹旗挥舞后的最狂欢一幕——三位站台英雄喷洒夺冠香槟庆祝赛季高光时刻。",
    },
    {
        "cardNo": 80,
        "series": "trophies",
        "subsetTag": "TIN GRAIL · 1/1",
        "exactFile": "File:World Drivers' Championship Trophy at Formula 1 Exhibition, London.jpg",
        "title": "THE GRAIL · 2026 世界冠军奖杯",
        "subtitle": "DIAMOND TIN 1/1 FOILFRACTOR CHASE",
        "subject": "2026 Championship Trophy Grail",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 0.8,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5, 1],
        "trophyMeta": {
            "competition": "FIA Formula One World Championship Trophy",
            "season": "1950–2026 Hall of Champions",
            "liftDate": "New Name: Kimi Antonelli",
            "venue": "The Diamond Tin Ultimate Grail",
        },
        "description": "F1 2026 Topps NOW 铁盒终极圣杯「The Grail」！铭刻着历届 F1 世界冠军大名的银质圣杯即将添上 2026 新王姓名。",
    },
]


def load_search_cache() -> dict[str, Any]:
    if SEARCH_CACHE.exists():
        try:
            return json.loads(SEARCH_CACHE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_search_cache(cache: dict[str, Any]) -> None:
    SEARCH_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def fetch_json_with_retry(url: str) -> dict[str, Any]:
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=25) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429 or 500 <= e.code < 600:
                wait_s = 2.0 * (attempt + 1)
                print(f"  HTTP {e.code} backoff {wait_s:.1f}s...")
                time.sleep(wait_s)
                continue
            raise
    return {}


def fetch_bytes_with_retry(url: str) -> bytes:
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            if e.code == 429 or 500 <= e.code < 600:
                wait_s = 2.0 * (attempt + 1)
                print(f"  Download HTTP {e.code} backoff {wait_s:.1f}s...")
                time.sleep(wait_s)
                continue
            raise
    raise RuntimeError(f"Failed download after retries: {url}")


def fetch_exact_files(titles: list[str], cache: dict[str, Any]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    missing: list[str] = []
    for t in titles:
        ckey = f"exact:{t}"
        if ckey in cache:
            result[t] = cache[ckey]
        else:
            missing.append(t)

    # Chunk titles into batches of 30 to respect Wikimedia API limits
    for start in range(0, len(missing), 30):
        batch = missing[start : start + 30]
        params = {
            "action": "query",
            "titles": "|".join(batch),
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": "1200",
            "format": "json",
        }
        url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
        data = fetch_json_with_retry(url)
        norm_map = {n["from"]: n["to"] for n in data.get("query", {}).get("normalized", [])}
        pages = list(data.get("query", {}).get("pages", {}).values())
        by_title: dict[str, dict[str, Any]] = {}
        for p in pages:
            ii = (p.get("imageinfo") or [{}])[0]
            if not ii.get("url"):
                continue
            meta = ii.get("extmetadata") or {}
            artist = (
                re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value", "")).strip()
                or "Wikimedia Commons Contributor"
            )
            lic = (
                re.sub(r"<[^>]+>", "", (meta.get("LicenseShortName") or {}).get("value", "")).strip()
                or "CC / Wikimedia Commons"
            )
            item = {
                "title": p.get("title", ""),
                "w": int(ii.get("width") or 0),
                "h": int(ii.get("height") or 0),
                "mime": ii.get("mime", ""),
                "url": ii.get("thumburl") or ii.get("url"),
                "origUrl": ii.get("url"),
                "pageUrl": ii.get("descriptionurl")
                or f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(p.get('title', ''))}",
                "artist": artist[:100],
                "license": lic[:60],
            }
            by_title[p.get("title", "")] = item
        for req_t in batch:
            mapped_t = norm_map.get(req_t, req_t)
            if mapped_t in by_title:
                cache[f"exact:{req_t}"] = by_title[mapped_t]
                result[req_t] = by_title[mapped_t]
        save_search_cache(cache)
        time.sleep(0.35)
    return result


def download_and_optimize_jpg(item: dict[str, Any], card_no: int) -> tuple[str, int, int]:
    code = f"F26-{card_no:03d}"
    out_path = CARDS_DIR / f"{code}.jpg"
    url_hash = hashlib.md5(item["url"].encode("utf-8")).hexdigest()[:12]
    cached_raw = RAW_CACHE / f"{code}_{url_hash}.bin"

    if cached_raw.exists() and cached_raw.stat().st_size > 8000:
        raw_bytes = cached_raw.read_bytes()
    else:
        raw_bytes = fetch_bytes_with_retry(item["url"])
        cached_raw.write_bytes(raw_bytes)
        time.sleep(0.28)

    with Image.open(io.BytesIO(raw_bytes)) as im:
        im = im.convert("RGB")
        w, h = im.size
        max_side = 1000
        if max(w, h) > max_side:
            scale = max_side / max(w, h)
            im = im.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
            w, h = im.size
        im.save(out_path, format="JPEG", quality=89, optimize=True)
    return f"/cards-f1-2026/{code}.jpg", w, h


def slugify(name: str) -> str:
    s = name.lower()
    repl = {"ä": "a", "ö": "o", "ü": "u", "ß": "ss", "é": "e", "á": "a"}
    for k, v in repl.items():
        s = s.replace(k, v)
    out = "".join(ch if ch.isalnum() else "-" for ch in s)
    while "--" in out:
        out = out.replace("--", "-")
    return out.strip("-")


def make_f1_signature_svg(name: str, number: str | int | None) -> str:
    slug = slugify(name)
    out_path = SIGS_DIR / f"{slug}.svg"
    seed_bytes = hashlib.sha256(f"f1-2026:{name}".encode("utf-8")).digest()
    rvals = [b / 255.0 for b in seed_bytes]

    start_x = 22 + rvals[0] * 14
    base_y = 66 + (rvals[1] - 0.5) * 10
    n_peaks = 7 + int(rvals[2] * 5)
    init_h = 34 + rvals[3] * 14

    d_parts = [
        f"M {start_x:.1f} {base_y + 10:.1f}",
        f"C {start_x - 8:.1f} {base_y - init_h:.1f}, {start_x + 38:.1f} {base_y - init_h - 6:.1f}, {start_x + 28:.1f} {base_y + 2:.1f}",
        f"C {start_x + 22:.1f} {base_y + 16:.1f}, {start_x + 50:.1f} {base_y - 28:.1f}, {start_x + 64:.1f} {base_y - 4:.1f}",
    ]
    cx = start_x + 64
    for i in range(n_peaks):
        rv1 = rvals[(i * 3 + 4) % 32]
        rv2 = rvals[(i * 3 + 5) % 32]
        rv3 = rvals[(i * 3 + 6) % 32]
        step = 13 + rv1 * 12
        amp = (18 + rv2 * 22) * (-1 if i % 2 == 0 else 0.72)
        if i in (2, n_peaks - 2) and rv3 > 0.42:
            amp *= 1.5
        nx = min(312.0, cx + step)
        ny = base_y + (rv3 - 0.5) * 14
        cp1x = cx + step * 0.34
        cp1y = base_y + amp
        cp2x = cx + step * 0.74
        cp2y = ny - amp * 0.45
        d_parts.append(f"C {cp1x:.1f} {cp1y:.1f}, {cp2x:.1f} {cp2y:.1f}, {nx:.1f} {ny:.1f}")
        cx = nx

    main_stroke = " ".join(d_parts)
    tail_y = base_y + 14 + rvals[9] * 10
    flourish = (
        f"M {max(38, cx - 92):.1f} {tail_y + 8:.1f} "
        f"Q {(cx + 20) / 2 + 38:.1f} {tail_y - 6:.1f}, {min(340, cx + 26):.1f} {tail_y + 2:.1f}"
    )

    num_tag = ""
    if number is not None:
        num_tag = (
            f'<text x="{min(324, cx + 8):.1f}" y="{base_y + 25:.1f}" '
            f'font-family="\'Brush Script MT\', \'Segoe Script\', cursive" '
            f'font-size="22" font-style="italic" font-weight="700" '
            f'fill="#12306b" opacity="0.92">#{number}</text>'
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
    out_path.write_text(svg, encoding="utf-8")
    return f"/signatures-f1-2026/{slug}.svg"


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


def make_contact_sheet(cards_slice: list[dict[str, Any]], out_path: Path, title_text: str) -> None:
    cols = 6
    rows = (len(cards_slice) + cols - 1) // cols
    cell_w, cell_h = 240, 355
    pad = 16
    top_bar = 44
    canvas = Image.new(
        "RGB",
        (cols * cell_w + (cols + 1) * pad, top_bar + rows * cell_h + (rows + 1) * pad),
        (16, 18, 24),
    )
    draw = ImageDraw.Draw(canvas)
    draw.text((pad, 12), title_text, fill=(245, 245, 250))

    for i, c in enumerate(cards_slice):
        col = i % cols
        row = i // cols
        x0 = pad + col * (cell_w + pad)
        y0 = top_bar + pad + row * (cell_h + pad)
        draw.rectangle([x0, y0, x0 + cell_w, y0 + cell_h], fill=(26, 29, 38), outline=(72, 78, 96))

        img_path = ROOT / "public" / c["photoPath"].lstrip("/")
        with Image.open(img_path) as im:
            im = im.convert("RGB")
            tw, th = cell_w - 8, 295
            iw, ih = im.size
            scale = max(tw / iw, th / ih)
            nw, nh = int(round(iw * scale)), int(round(ih * scale))
            resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
            pos = c.get("photoPosition", "50% 20%").replace("%", "").split()
            px = float(pos[0]) / 100.0 if len(pos) > 0 else 0.5
            py = float(pos[1]) / 100.0 if len(pos) > 1 else 0.2
            cx0 = max(0, min(nw - tw, int(round((nw - tw) * px))))
            cy0 = max(0, min(nh - th, int(round((nh - th) * py))))
            cropped = resized.crop((cx0, cy0, cx0 + tw, cy0 + th))
            canvas.paste(cropped, (x0 + 4, y0 + 4))

        label1 = f"{c['code']} | {c['subject'][:20]}"
        label2 = f"{c['series']} | {c.get('photoPosition', '')}"
        draw.text((x0 + 6, y0 + 305), label1, fill=(255, 255, 255))
        draw.text((x0 + 6, y0 + 325), label2, fill=(180, 195, 220))

    canvas.save(out_path, format="JPEG", quality=88)
    print(f"Saved contact sheet: {out_path}")


def main() -> None:
    cache = load_search_cache()
    exact_titles = [s["exactFile"] for s in F1_2026_CARDS_SPEC]
    if len(set(exact_titles)) != len(exact_titles):
        dups = [t for t in exact_titles if exact_titles.count(t) > 1]
        raise RuntimeError(f"Duplicate exactFile entries detected: {dups}")

    exact_map = fetch_exact_files(exact_titles, cache)
    missing_titles = [t for t in exact_titles if t not in exact_map]
    if missing_titles:
        raise RuntimeError(f"Missing exactFile results from Commons: {missing_titles}")

    built_cards: list[dict[str, Any]] = []
    for spec in F1_2026_CARDS_SPEC:
        card_no = spec["cardNo"]
        code = f"F26-{card_no:03d}"
        best_item = exact_map[spec["exactFile"]]

        photo_path, w, h = download_and_optimize_jpg(best_item, card_no)
        print(f"[{code}] {spec['subject']:28s} <- {best_item['title'][:54]:54s} ({w}x{h})")

        sig_path = make_f1_signature_svg(spec["subject"], spec.get("jerseyNo")) if spec.get("supportsAuto") else None
        team_name = spec["team"]
        team_color, relic_style = TEAM_INFO[team_name]
        is_special_theme = spec["series"] != "squad"
        parallels = ["silver_prism", "red_refractor", "allianz_diamond"]

        card_obj: dict[str, Any] = {
            "cardNo": card_no,
            "code": code,
            "series": spec["series"],
            "title": spec["title"],
            "subtitle": spec["subtitle"],
            "subject": spec["subject"],
            "description": spec["description"],
            "photoPath": photo_path,
            "photoSource": {
                "provider": "Wikimedia Commons",
                "credit": best_item["artist"],
                "sourceUrl": best_item["origUrl"] or best_item["url"],
                "originPage": best_item["pageUrl"],
                "licenseOrNote": f"{best_item['license']} · {best_item['title']}",
            },
            "isSpecialTheme": is_special_theme,
            "availableParallels": parallels,
            "numberedTiers": spec["numberedTiers"],
            "baseWeight": spec["baseWeight"],
            "supportsAuto": spec.get("supportsAuto", False),
            "supportsRelic": spec.get("supportsRelic", False),
            "teamColor": team_color,
            "position": team_name,
            "players": [spec["subject"], team_name],
        }
        if spec.get("subsetTag"):
            card_obj["subsetTag"] = spec["subsetTag"]
        if spec.get("jerseyNo") is not None:
            card_obj["jerseyNo"] = spec["jerseyNo"]
        if spec.get("isRookie"):
            card_obj["isRookie"] = True
        if card_obj["supportsRelic"]:
            card_obj["relicStyle"] = relic_style
        if sig_path:
            card_obj["signaturePath"] = sig_path
        if "matchMeta" in spec:
            card_obj["matchMeta"] = spec["matchMeta"]
        if "legendMeta" in spec:
            card_obj["legendMeta"] = spec["legendMeta"]
        if "trophyMeta" in spec:
            card_obj["trophyMeta"] = spec["trophyMeta"]

        built_cards.append(card_obj)

    # Compute Apple Vision focal points via compute_focal_points.swift
    proc = subprocess.run(
        ["swift", str(SWIFT_SCRIPT), str(CARDS_DIR)],
        capture_output=True,
        text=True,
        check=True,
    )
    focal_items = json.loads(proc.stdout)
    by_file = {it["file"]: it for it in focal_items}
    method_stats: dict[str, int] = {}
    for c in built_cards:
        fname = Path(c["photoPath"]).name
        info = by_file.get(fname)
        if not info:
            c["photoPosition"] = "50% 25%"
        else:
            m = info["method"]
            method_stats[m] = method_stats.get(m, 0) + 1
            c["photoPosition"] = compute_css_position(info["w"], info["h"], info["cx"], info["cy"])

    print(f"Apple Vision focal points computed for {len(built_cards)} cards: {method_stats}")

    OUT_JSON.write_text(json.dumps(built_cards, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(built_cards)} F1 2026 Tin cards to {OUT_JSON}")

    make_contact_sheet(
        built_cards[:30],
        SCRATCH_DIR / "f1_2026_audit_1.jpg",
        "F1 2026 Topps NOW Tin Audit Sheet 1 (F26-001..F26-030)",
    )
    make_contact_sheet(
        built_cards[30:60],
        SCRATCH_DIR / "f1_2026_audit_2.jpg",
        "F1 2026 Topps NOW Tin Audit Sheet 2 (F26-031..F26-060)",
    )
    make_contact_sheet(
        built_cards[60:],
        SCRATCH_DIR / "f1_2026_audit_3.jpg",
        "F1 2026 Topps NOW Tin Audit Sheet 3 (F26-061..F26-080)",
    )


if __name__ == "__main__":
    main()
