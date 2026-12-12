#!/usr/bin/env python3
from __future__ import annotations
"""
Build the Formula 1 2025 (75th Anniversary Topps Chrome) 60-card catalog:
1. Search & download authentic high-res F1 photographs from Wikimedia Commons
   into public/cards-f1/F1-001.jpg..F1-060.jpg (cached in scripts/.img_cache/f1/).
2. Generate deterministic crisp SVG driver/legend autographs into public/signatures-f1/.
3. Run macOS Apple Vision (scripts/compute_focal_points.swift) to compute exact
   `photoPosition` for every card.
4. Write src/data/f1-cards.json and generate two 30-card contact sheets
   (f1_audit_1.jpg, f1_audit_2.jpg) in the scratch directory for visual audit.
"""

import hashlib
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
CARDS_DIR = ROOT / "public" / "cards-f1"
SIGS_DIR = ROOT / "public" / "signatures-f1"
CACHE_DIR = ROOT / "scripts" / ".img_cache" / "f1"
RAW_CACHE = CACHE_DIR / "raw"
SEARCH_CACHE = CACHE_DIR / "search_cache.json"
OUT_JSON = ROOT / "src" / "data" / "f1-cards.json"
SWIFT_SCRIPT = ROOT / "scripts" / "compute_focal_points.swift"
SCRATCH_DIR = Path(
    "/Users/sherlockzang/.gemini/antigravity/brain/82b99d39-ddac-4965-808b-69b9499834c9/scratch"
)

CARDS_DIR.mkdir(parents=True, exist_ok=True)
SIGS_DIR.mkdir(parents=True, exist_ok=True)
RAW_CACHE.mkdir(parents=True, exist_ok=True)
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)

UA = "ToppsF12025BoxBreak/1.0 (https://github.com/sherlockzang; collector-archive@example.org)"

# Constructor colors & relic styles
TEAM_INFO = {
    "Red Bull Racing": ("#1E41FF", "suit_blue"),
    "Scuderia Ferrari": ("#E8002D", "suit_red"),
    "McLaren": ("#FF8000", "suit_papaya"),
    "Mercedes-AMG": ("#00D2BE", "suit_teal"),
    "Aston Martin": ("#006F62", "suit_teal"),
    "Williams": ("#005AFF", "suit_blue"),
    "Alpine": ("#0093CC", "suit_blue"),
    "Haas F1 Team": ("#B6BABD", "carbon_weave"),
    "Racing Bulls": ("#6692FF", "suit_blue"),
    "Kick Sauber": ("#52E252", "carbon_weave"),
}

# Reject filenames containing obvious non-photo tokens
REJECT_TITLE_TOKENS = (
    "logo",
    "flag",
    "map",
    "circuit_map",
    "layout",
    "diagram",
    "icon",
    "helmet",
    "signature",
    "autograph",
    "silhouette",
    "svg",
    "coat_of_arms",
    "emblem",
    "chart",
    "graph",
    "location",
    "locator",
    "stamp",
    "poster",
    "banner",
    "trophy_icon",
    "track_map",
)

# 60 Curated F1 2025 Cards (F1-001..F1-060)
F1_CARDS_SPEC: list[dict[str, Any]] = [
    # ===== 1. SQUAD (20 cards: F1-001..F1-020 — 2025 Grid) =====
    {
        "cardNo": 1,
        "series": "squad",
        "title": "MAX VERSTAPPEN",
        "subtitle": "#1 · RED BULL RACING",
        "subject": "Max Verstappen",
        "team": "Red Bull Racing",
        "jerseyNo": 1,
        "isRookie": False,
        "baseWeight": 1.35,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "queries": [
            "Max Verstappen 2024 OR 2025 portrait OR podium",
            "Max Verstappen Red Bull Racing",
        ],
        "mustInclude": ["verstappen"],
        "rejectWords": ["car", "rb19", "rb20", "rb18", "model", "scale"],
        "preferPortrait": True,
        "description": "四届 F1 世界冠军与红牛车队领军人。2025 赛季驾驶 1 号赛车继续以极致单圈速度与强硬轮对轮防守领跑围场。",
    },
    {
        "cardNo": 2,
        "exactFile": "File:2025 Japan GP - Ferrari - Lewis Hamilton - Fanzone Stage (cropped).jpg",
        "series": "squad",
        "title": "LEWIS HAMILTON",
        "subtitle": "#44 · SCUDERIA FERRARI",
        "subject": "Lewis Hamilton",
        "team": "Scuderia Ferrari",
        "jerseyNo": 44,
        "isRookie": False,
        "baseWeight": 1.32,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "queries": [
            "Lewis Hamilton 2024 OR 2025 portrait OR podium",
            "Lewis Hamilton Formula One driver",
        ],
        "mustInclude": ["hamilton"],
        "rejectWords": ["car", "w14", "w15", "model", "wax"],
        "preferPortrait": True,
        "description": "七届世界冠军 2025 赛季震撼转投马拉内罗法拉利车队！身披跃马战袍开启 44 号传奇全新篇章。",
    },
    {
        "cardNo": 3,
        "series": "squad",
        "title": "CHARLES LECLERC",
        "subtitle": "#16 · SCUDERIA FERRARI",
        "subject": "Charles Leclerc",
        "team": "Scuderia Ferrari",
        "jerseyNo": 16,
        "isRookie": False,
        "baseWeight": 1.25,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "queries": [
            "Charles Leclerc 2024 OR 2025 OR 2023 driver",
            "Charles Leclerc Ferrari portrait",
        ],
        "mustInclude": ["leclerc"],
        "rejectWords": ["car", "sf-23", "sf-24", "sf21"],
        "preferPortrait": True,
        "description": "「摩纳哥之王」与跃马旗帜车手，兼备排位赛极限飞驰圈天赋与蒙扎、摩纳哥主场高光统治力。",
    },
    {
        "cardNo": 4,
        "series": "squad",
        "title": "LANDO NORRIS",
        "subtitle": "#4 · MCLAREN",
        "subject": "Lando Norris",
        "team": "McLaren",
        "jerseyNo": 4,
        "isRookie": False,
        "baseWeight": 1.28,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "queries": [
            "Lando Norris 2024 OR 2025 driver",
            "Lando Norris McLaren",
        ],
        "mustInclude": ["norris"],
        "rejectWords": ["car", "mcl38", "mcl36", "mcl60"],
        "preferPortrait": True,
        "description": "木瓜橙军团王牌车手，率迈凯伦夺回年度车队总冠军后于 2025 赛季全面向个人车手总冠军发起冲击。",
    },
    {
        "cardNo": 5,
        "exactFile": "File:2026 Chinese GP - Oscar Piastri (cropped) (cropped).jpg",
        "series": "squad",
        "title": "OSCAR PIASTRI",
        "subtitle": "#81 · MCLAREN",
        "subject": "Oscar Piastri",
        "team": "McLaren",
        "jerseyNo": 81,
        "isRookie": False,
        "baseWeight": 1.18,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "queries": [
            "Oscar Piastri 2024 OR 2025 OR 2023",
            "Oscar Piastri driver",
        ],
        "mustInclude": ["piastri"],
        "rejectWords": ["car", "mcl38", "mcl60"],
        "preferPortrait": True,
        "description": "冷静如冰的澳洲天才车手，2025 赛季持续以精准晚刹车超车与大心脏表现巩固争冠核心地位。",
    },
    {
        "cardNo": 6,
        "series": "squad",
        "title": "GEORGE RUSSELL",
        "subtitle": "#63 · MERCEDES-AMG",
        "subject": "George Russell",
        "team": "Mercedes-AMG",
        "jerseyNo": 63,
        "isRookie": False,
        "baseWeight": 1.12,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "queries": [
            "George Russell 2024 OR 2023 OR 2022 Mercedes",
            "George Russell racing driver",
        ],
        "mustInclude": ["russell"],
        "rejectWords": ["car", "w14", "w15", "w13"],
        "preferPortrait": True,
        "description": "银箭军团新任一号队长，排位赛执行力出众，2025 赛季担纲梅赛德斯领军重任。",
    },
    {
        "cardNo": 7,
        "series": "squad",
        "title": "KIMI ANTONELLI",
        "subtitle": "#12 · MERCEDES-AMG",
        "subject": "Kimi Antonelli",
        "team": "Mercedes-AMG",
        "jerseyNo": 12,
        "isRookie": True,
        "baseWeight": 1.25,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "queries": [
            "Andrea Kimi Antonelli",
            "Kimi Antonelli Mercedes OR Formula",
        ],
        "mustInclude": ["antonelli"],
        "rejectWords": [],
        "preferPortrait": True,
        "description": "备受瞩目的 2025 赛季超级新秀！年仅 18 岁接棒梅赛德斯席位，以 12 号战车迎战 F1 首秀赛季。",
    },
    {
        "cardNo": 8,
        "series": "squad",
        "title": "FERNANDO ALONSO",
        "subtitle": "#14 · ASTON MARTIN",
        "subject": "Fernando Alonso",
        "team": "Aston Martin",
        "jerseyNo": 14,
        "isRookie": False,
        "baseWeight": 1.15,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "queries": [
            "Fernando Alonso 2024 OR 2023 Aston Martin",
            "Fernando Alonso portrait",
        ],
        "mustInclude": ["alonso"],
        "rejectWords": ["car", "amr23", "amr24"],
        "preferPortrait": True,
        "description": "两届世界冠军、围场常青树「头哥」，历经两代以上规则变革仍以老辣赛道阅读与斗志征战 2025 赛季。",
    },
    {
        "cardNo": 9,
        "exactFile": "File:Carlos Sainz Jr. at the Melbourne Walk during the 2026 Australian Grand Prix (028A7953).jpg",
        "series": "squad",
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
        "queries": [
            "Carlos Sainz Jr 2024 OR 2025 portrait",
            "Carlos Sainz Jr Formula One 2022 OR 2023",
        ],
        "mustInclude": ["sainz"],
        "rejectWords": ["senior", "rally", "dakar", "car", "sf-24", "tests", "barcelona"],
        "preferPortrait": True,
        "description": "「Smooth Operator」2025 赛季加盟威廉姆斯车队，以分站冠军级经验与细腻轮胎管理带动老牌豪门复兴。",
    },
    {
        "cardNo": 10,
        "series": "squad",
        "title": "ALEXANDER ALBON",
        "subtitle": "#23 · WILLIAMS RACING",
        "subject": "Alexander Albon",
        "team": "Williams",
        "jerseyNo": 23,
        "isRookie": False,
        "baseWeight": 1.0,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10],
        "queries": [
            "Alex Albon OR Alexander Albon Williams",
            "Alexander Albon racing",
        ],
        "mustInclude": ["albon"],
        "rejectWords": ["car", "fw45", "fw46"],
        "preferPortrait": True,
        "description": "威廉姆斯车队中流砥柱，防守稳健、长距离节奏出色，2025 赛季与塞恩斯组成格罗夫强力搭档。",
    },
    {
        "cardNo": 11,
        "exactFile": "File:Pierre Gasly 2017 Malaysia.jpg",
        "series": "squad",
        "title": "PIERRE GASLY",
        "subtitle": "#10 · BWT ALPINE",
        "subject": "Pierre Gasly",
        "team": "Alpine",
        "jerseyNo": 10,
        "isRookie": False,
        "baseWeight": 0.98,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10],
        "queries": [
            "Pierre Gasly 2023 OR 2024 Alpine",
            "Pierre Gasly Formula",
        ],
        "mustInclude": ["gasly"],
        "rejectWords": ["car", "a523", "a524"],
        "preferPortrait": True,
        "description": "法国名将与蒙扎分站冠军得主，2025 赛季作为阿尔卑车队 10 号核心领衔出战。",
    },
    {
        "cardNo": 12,
        "series": "squad",
        "title": "YUKI TSUNODA",
        "subtitle": "#22 · RED BULL / RACING BULLS",
        "subject": "Yuki Tsunoda",
        "team": "Racing Bulls",
        "jerseyNo": 22,
        "isRookie": False,
        "baseWeight": 1.02,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10],
        "queries": [
            "Yuki Tsunoda 2024 OR 2023",
            "Yuki Tsunoda Formula",
        ],
        "mustInclude": ["tsunoda"],
        "rejectWords": ["car", "vcarb", "at04"],
        "preferPortrait": True,
        "description": "日本闪电车手角田裕毅，以犀利发车进攻与高光排位赛表现持续书写亚洲 F1 车手新纪录。",
    },
    {
        "cardNo": 13,
        "exactFile": "File:Esteban Ocon 2024 Suzuka (cropped).jpg",
        "series": "squad",
        "title": "ESTEBAN OCON",
        "subtitle": "#31 · HAAS F1 TEAM",
        "subject": "Esteban Ocon",
        "team": "Haas F1 Team",
        "jerseyNo": 31,
        "isRookie": False,
        "baseWeight": 0.95,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25],
        "queries": [
            "Esteban Ocon 2023 OR 2024",
            "Esteban Ocon driver",
        ],
        "mustInclude": ["ocon"],
        "rejectWords": ["car", "a523", "a524"],
        "preferPortrait": True,
        "description": "匈牙利站冠军得主 2025 赛季转投哈斯车队，为美国车队注入稳定积分收获能力。",
    },
    {
        "cardNo": 14,
        "exactFile": "File:2019 Formula One tests Barcelona, Hulkenberg (40287128313).jpg",
        "series": "squad",
        "title": "NICO HÜLKENBERG",
        "subtitle": "#27 · KICK SAUBER",
        "subject": "Nico Hülkenberg",
        "team": "Kick Sauber",
        "jerseyNo": 27,
        "isRookie": False,
        "baseWeight": 0.96,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25],
        "queries": [
            "Nico Hulkenberg 2023 OR 2024",
            "Nico Hülkenberg",
        ],
        "mustInclude": ["hulkenberg", "hülkenberg"],
        "rejectWords": ["car", "vf-23", "vf-24"],
        "preferPortrait": True,
        "description": "排位赛实力派老将 2025 赛季领衔索伯车队，为 2026 奥迪厂队时代铺路。",
    },
    {
        "cardNo": 15,
        "series": "squad",
        "title": "LANCE STROLL",
        "subtitle": "#18 · ASTON MARTIN",
        "subject": "Lance Stroll",
        "team": "Aston Martin",
        "jerseyNo": 18,
        "isRookie": False,
        "baseWeight": 0.9,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25],
        "queries": [
            "Lance Stroll 2023 OR 2024",
            "Lance Stroll Aston Martin",
        ],
        "mustInclude": ["stroll"],
        "rejectWords": ["car", "amr23", "amr24"],
        "preferPortrait": True,
        "description": "雨战嗅觉敏锐的加拿大车手，2025 赛季继续驾驶阿斯顿·马丁 18 号战车出赛。",
    },
    {
        "cardNo": 16,
        "series": "squad",
        "title": "LIAM LAWSON",
        "subtitle": "#30 · RED BULL / RACING BULLS",
        "subject": "Liam Lawson",
        "team": "Red Bull Racing",
        "jerseyNo": 30,
        "isRookie": True,
        "baseWeight": 1.05,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10],
        "queries": [
            "Liam Lawson racing driver",
            "Liam Lawson Formula OR AlphaTauri OR DTM",
        ],
        "mustInclude": ["lawson"],
        "rejectWords": [],
        "preferPortrait": True,
        "description": "新西兰新生代悍将，迎战首个完整赛季并用凌厉防守证明红牛体系接班实力。",
    },
    {
        "cardNo": 17,
        "series": "squad",
        "title": "OLIVER BEARMAN",
        "subtitle": "#87 · HAAS F1 TEAM",
        "subject": "Oliver Bearman",
        "team": "Haas F1 Team",
        "jerseyNo": 87,
        "isRookie": True,
        "baseWeight": 1.12,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "queries": [
            "Oliver Bearman Formula",
            "Oliver Bearman driver",
        ],
        "mustInclude": ["bearman"],
        "rejectWords": [],
        "preferPortrait": True,
        "description": "吉达代班法拉利一战成名后，这位英国 87 号新秀 2025 赛季作为哈斯正式车手迎战全季。",
    },
    {
        "cardNo": 18,
        "series": "squad",
        "title": "ISACK HADJAR",
        "subtitle": "#6 · RACING BULLS",
        "subject": "Isack Hadjar",
        "team": "Racing Bulls",
        "jerseyNo": 6,
        "isRookie": True,
        "baseWeight": 1.06,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10],
        "queries": [
            "Isack Hadjar Formula",
            "Isack Hadjar",
        ],
        "mustInclude": ["hadjar"],
        "rejectWords": [],
        "preferPortrait": True,
        "description": "F2 亚军晋升红牛二队，2025 赛季携 6 号战车踏上 F1 新秀 Debut Patch 焦点舞台。",
    },
    {
        "cardNo": 19,
        "exactFile": "File:Gabriel Bortoleto at the Melbourne Walk during the 2026 Australian Grand Prix (028A8581) cropped.jpg",
        "series": "squad",
        "title": "GABRIEL BORTOLETO",
        "subtitle": "#5 · KICK SAUBER",
        "subject": "Gabriel Bortoleto",
        "team": "Kick Sauber",
        "jerseyNo": 5,
        "isRookie": True,
        "baseWeight": 1.08,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "queries": [
            "Gabriel Bortoleto Formula",
            "Gabriel Bortoleto",
        ],
        "mustInclude": ["bortoleto"],
        "rejectWords": [],
        "preferPortrait": True,
        "description": "背靠背夺得 F3 与 F2 总冠军的巴西超级新星，让巴西国旗在 2025 赛季正式重返 F1 发车格。",
    },
    {
        "cardNo": 20,
        "exactFile": "File:Jack Doohan 2023.jpg",
        "series": "squad",
        "title": "JACK DOOHAN",
        "subtitle": "#7 · BWT ALPINE",
        "subject": "Jack Doohan",
        "team": "Alpine",
        "jerseyNo": 7,
        "isRookie": True,
        "baseWeight": 0.96,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25],
        "queries": [
            "Jack Doohan Formula OR Alpine",
            "Jack Doohan racing",
        ],
        "mustInclude": ["doohan"],
        "rejectWords": ["mick"],
        "preferPortrait": True,
        "description": "名宿之子、澳洲 7 号新秀，在 2025 赛季正式作为阿尔卑车队主力车手出征。",
    },

    # ===== 2. MOMENTS (10 cards: F1-021..F1-030 — Grand Prix Moments) =====
    {
        "cardNo": 21,
        "exactFile": "File:Hamilton - 2016 Monaco GP 02.jpg",
        "series": "moments",
        "title": "摩纳哥街道巅峰对决",
        "subtitle": "MONACO GP · MONTE CARLO",
        "subject": "Monaco Grand Prix",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 1.05,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10, 5],
        "queries": [
            "Monaco Grand Prix Ferrari 2022 OR 2023 OR 2024",
            "Formula 1 Monaco Grand Prix Leclerc OR Verstappen OR Hamilton",
        ],
        "mustInclude": ["monaco"],
        "rejectWords": ["alboreto", "f3", "1980", "historic", "nissan", "safety", "vehicule"],
        "preferPortrait": False,
        "matchMeta": {
            "date": "2025-05-25",
            "competition": "Formula 1 Grand Prix de Monaco",
            "opponent": "Circuit de Monaco",
            "score": "78 Laps · Street Circuit",
            "event": "摩纳哥主冠荣誉争夺战，贴墙极限走线彰显顶尖控车艺术。",
        },
        "description": "Topps Chrome 比赛高光卡：地中海畔蒙特卡洛街道赛，一毫米容错率下的传奇角逐。",
    },
    {
        "cardNo": 22,
        "series": "moments",
        "title": "银石主场雨战突围",
        "subtitle": "BRITISH GP · SILVERSTONE",
        "subject": "British Grand Prix",
        "team": "McLaren",
        "isRookie": False,
        "baseWeight": 1.0,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "queries": [
            "British Grand Prix Silverstone 2024 OR 2023 OR 2022 Formula",
            "Silverstone Formula One race",
        ],
        "mustInclude": ["silverstone", "british"],
        "rejectWords": [],
        "preferPortrait": False,
        "matchMeta": {
            "date": "2025-07-06",
            "competition": "Formula 1 British Grand Prix",
            "opponent": "Silverstone Circuit",
            "score": "52 Laps · High-Speed",
            "event": "赛车起源地银石赛道，Maggotts 与 Becketts 高速连弯上演极限下压力较量。",
        },
        "description": "Topps Chrome 比赛高光卡：1950 年首届 F1 举办地银石迎战 75 周年，英国车迷狂欢见证主场胜利。",
    },
    {
        "cardNo": 23,
        "series": "moments",
        "title": "蒙扎红海极速狂飙",
        "subtitle": "ITALIAN GP · TEMPLE OF SPEED",
        "subject": "Italian Grand Prix",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 1.05,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "queries": [
            "Italian Grand Prix Monza Ferrari",
            "Monza Formula One 2024 OR 2023 OR 2022",
        ],
        "mustInclude": ["monza", "italian"],
        "rejectWords": [],
        "preferPortrait": False,
        "matchMeta": {
            "date": "2025-09-07",
            "competition": "Formula 1 Gran Premio d'Italia",
            "opponent": "Autodromo Nazionale Monza",
            "score": "53 Laps · 350+ km/h",
            "event": "低风阻尾翼搭配Tifosi红色浪潮，350公里时速直道尾流博弈。",
        },
        "description": "Topps Chrome 比赛高光卡：速度圣殿蒙扎，法拉利主场红色Tifosi海洋淹没发车直道。",
    },
    {
        "cardNo": 24,
        "series": "moments",
        "title": "铃鹿 S 弯极速节奏",
        "subtitle": "JAPANESE GP · SUZUKA CIRCUIT",
        "subject": "Japanese Grand Prix",
        "team": "Red Bull Racing",
        "isRookie": False,
        "baseWeight": 0.98,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "queries": [
            "2025 Japan GP - Ferrari",
            "Japanese Grand Prix 2018 OR 2019 OR 2023 Formula",
        ],
        "mustInclude": ["japan", "suzuka"],
        "rejectWords": ["station", "ino"],
        "preferPortrait": False,
        "matchMeta": {
            "date": "2025-04-06",
            "competition": "Formula 1 Japanese Grand Prix",
            "opponent": "Suzuka International Racing Course",
            "score": "53 Laps · Figure-8",
            "event": "穿越第一赛段连续 S 弯与 130R 高速左弯，测试空气动力学终极水准。",
        },
        "description": "Topps Chrome 比赛高光卡：全球车手最钟爱的铃鹿 8 字形赛道，樱花季上演高速缠斗。",
    },
    {
        "cardNo": 25,
        "exactFile": "File:2024 Las Vegas Grand Prix at the Sphere - Saturday, November 23, Orbi.jpg",
        "series": "moments",
        "title": "拉斯维加斯霓虹夜战",
        "subtitle": "LAS VEGAS GP · THE STRIP",
        "subject": "Las Vegas Grand Prix",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 1.0,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10, 5],
        "queries": [
            "Las Vegas Grand Prix Formula One car",
            "Las Vegas Grand Prix Ferrari OR Red Bull OR Mercedes",
        ],
        "mustInclude": ["vegas"],
        "rejectWords": ["skid", "marks", "safety car", "medical"],
        "preferPortrait": False,
        "matchMeta": {
            "date": "2025-11-22",
            "competition": "Formula 1 Las Vegas Grand Prix",
            "opponent": "Las Vegas Strip Circuit",
            "score": "50 Laps · Night Race",
            "event": "霓虹大道直道极速突破 345 km/h，尾流多重超车精彩纷呈。",
        },
        "description": "Topps Chrome 主题特卡（Vegas at Night）：沙漠夜幕灯光倒映在碳纤维鼻锥上的科幻级速度大片。",
    },
    {
        "cardNo": 26,
        "series": "moments",
        "title": "斯帕雨林冲刺突袭",
        "subtitle": "BELGIAN GP · SPA-FRANCORCHAMPS",
        "subject": "Belgian Grand Prix",
        "team": "McLaren",
        "isRookie": False,
        "baseWeight": 0.96,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "queries": [
            "Belgian Grand Prix Spa Formula",
            "Spa-Francorchamps Formula One car",
        ],
        "mustInclude": ["spa", "belgian"],
        "rejectWords": [],
        "preferPortrait": False,
        "matchMeta": {
            "date": "2025-07-27",
            "competition": "Formula 1 Belgian Grand Prix",
            "opponent": "Circuit de Spa-Francorchamps",
            "score": "44 Laps · Ardennes",
            "event": "穿越海拔落差巨大的 Eau Rouge / Raidillon 爬坡弯，全油门挑战地球重力。",
        },
        "description": "Topps Chrome 比赛高光卡：阿登森林暴雨与晴天瞬间切换，只有勇者敢全油门通过红水弯。",
    },
    {
        "cardNo": 27,
        "exactFile": "File:Fórmula 1 – Grande Prêmio do Brasil de F1 2019 (49080039653).jpg",
        "series": "moments",
        "title": "英特拉格斯雨中逆袭",
        "subtitle": "SÃO PAULO GP · INTERLAGOS",
        "subject": "São Paulo Grand Prix",
        "team": "Red Bull Racing",
        "isRookie": False,
        "baseWeight": 1.02,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "queries": [
            "Brazilian Grand Prix Interlagos Formula",
            "Sao Paulo Grand Prix Formula One",
        ],
        "mustInclude": ["interlagos", "brazilian", "paulo"],
        "rejectWords": [],
        "preferPortrait": False,
        "matchMeta": {
            "date": "2025-11-09",
            "competition": "Formula 1 Grande Prêmio de São Paulo",
            "opponent": "Autódromo José Carlos Pace",
            "score": "71 Laps · Classic Track",
            "event": "「Dancing in the Rain」湿地轮胎搏杀与塞纳 S 弯外线绝杀。",
        },
        "description": "Topps Chrome 主题特卡（Dancing in the Rain）：巴西英特拉格斯向来出戏剧性雨战奇迹。",
    },
    {
        "cardNo": 28,
        "exactFile": "File:2024-08-25 Motorsport, Formel 1, Großer Preis der Niederlande 2024 STP 3857 by Stepro.jpg",
        "series": "moments",
        "title": "赞德沃特橙海主场",
        "subtitle": "DUTCH GP · CIRCUIT ZANDVOORT",
        "subject": "Dutch Grand Prix",
        "team": "Red Bull Racing",
        "isRookie": False,
        "baseWeight": 0.94,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25],
        "queries": [
            "2024-08-25 Motorsport Formel 1",
            "Dutch Grand Prix Zandvoort 2022 OR 2023 OR 2024",
        ],
        "mustInclude": ["niederlande", "zandvoort", "dutch"],
        "rejectWords": ["1970", "rindt", "historic"],
        "preferPortrait": False,
        "matchMeta": {
            "date": "2025-08-31",
            "competition": "Formula 1 Dutch Grand Prix",
            "opponent": "Circuit Zandvoort",
            "score": "72 Laps · Banked Corners",
            "event": "18度倾角倾斜弯道与北海沙丘橙色烟火的感官盛宴。",
        },
        "description": "Topps Chrome 比赛高光卡：荷兰沙丘赛道橙色看台翻涌，车手挑战罕见高倾角倾斜弯道。",
    },
    {
        "cardNo": 29,
        "series": "moments",
        "title": "新加坡滨海湾夜赛",
        "subtitle": "SINGAPORE GP · MARINA BAY",
        "subject": "Singapore Grand Prix",
        "team": "McLaren",
        "isRookie": False,
        "baseWeight": 0.96,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "queries": [
            "Singapore Grand Prix Formula One car",
            "Marina Bay Formula 1 night",
        ],
        "mustInclude": ["singapore", "marina bay"],
        "rejectWords": ["laser", "concert", "crowd"],
        "preferPortrait": False,
        "matchMeta": {
            "date": "2025-10-05",
            "competition": "Formula 1 Singapore Grand Prix",
            "opponent": "Marina Bay Street Circuit",
            "score": "62 Laps · Night Endurance",
            "event": "高湿高温夜赛 62 圈体能极限考验，刹车碟火光划破城市天际线。",
        },
        "description": "Topps Chrome 比赛高光卡：高湿度夜赛与紧密街道护墙带来围场最耗体能的 2 小时鏖战。",
    },
    {
        "cardNo": 30,
        "exactFile": "File:Yas Marina circuit by night.jpg",
        "series": "moments",
        "title": "阿布扎比收官黄昏",
        "subtitle": "ABU DHABI GP · YAS MARINA",
        "subject": "Abu Dhabi Grand Prix",
        "team": "McLaren",
        "isRookie": False,
        "baseWeight": 1.02,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "queries": [
            "Abu Dhabi Grand Prix Formula 1 car",
            "Yas Marina Circuit Formula One",
        ],
        "mustInclude": ["abu dhabi", "yas marina"],
        "rejectWords": ["mexicans", "fans", "support"],
        "preferPortrait": False,
        "matchMeta": {
            "date": "2025-12-07",
            "competition": "Formula 1 Etihad Airways Abu Dhabi GP",
            "opponent": "Yas Marina Circuit",
            "score": "58 Laps · Season Finale",
            "event": "从沙漠日落开跑到华灯夜幕收官，决定年度王座归属的终极战场。",
        },
        "description": "Topps Chrome 主题特卡（Abu Dhabi At Night）：亚斯码头从日暮过渡到璀璨灯光下的赛季最终章。",
    },

    # ===== 3. DUOS & TEAM CARS (10 cards: F1-031..F1-040 — 10 Constructor Cars) =====
    {
        "cardNo": 31,
        "exactFile": "File:2025 Japan GP - Ferrari - Charles Leclerc - FP1.jpg",
        "series": "duos_team",
        "title": "SCUDERIA FERRARI SF",
        "subtitle": "PRANCING HORSE · MARANELLO",
        "subject": "Scuderia Ferrari Car",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 1.1,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "queries": [
            "Ferrari SF-24 Formula One car",
            "Scuderia Ferrari Formula 1 car 2024 OR 2023",
        ],
        "mustInclude": ["ferrari"],
        "rejectWords": [],
        "preferPortrait": False,
        "description": "跃马猩红厂队赛车与双星组合——勒克莱尔与汉密尔顿携手驾驶法拉利战车驰骋赛道。",
    },
    {
        "cardNo": 32,
        "series": "duos_team",
        "title": "ORACLE RED BULL RACING",
        "subtitle": "MILTON KEYNES · F1 MACHINE",
        "subject": "Red Bull Racing Car",
        "team": "Red Bull Racing",
        "isRookie": False,
        "baseWeight": 1.08,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "queries": [
            "Red Bull Racing RB20 OR RB19 Formula One car",
            "Max Verstappen Red Bull car",
        ],
        "mustInclude": ["red bull"],
        "rejectWords": [],
        "preferPortrait": False,
        "description": "极致的地面效应空气动力学杰作——深蓝磨砂哑光涂装搭配经典黄红公牛徽章。",
    },
    {
        "cardNo": 33,
        "series": "duos_team",
        "title": "MCLAREN PAPAYA CHARGER",
        "subtitle": "WOKING · CHAMPIONS CONSTRUCTORS",
        "subject": "McLaren F1 Car",
        "team": "McLaren",
        "isRookie": False,
        "baseWeight": 1.08,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "queries": [
            "McLaren MCL38 OR MCL60 Formula One car",
            "Lando Norris McLaren car",
        ],
        "mustInclude": ["mclaren"],
        "rejectWords": [],
        "preferPortrait": False,
        "description": "沃金卫冕车队总冠军木瓜橙战车，诺里斯与皮亚斯特里联袂打造围场最快长距离速度。",
    },
    {
        "cardNo": 34,
        "series": "duos_team",
        "title": "MERCEDES SILVER ARROW",
        "subtitle": "BRACKLEY · PETRONAS F1",
        "subject": "Mercedes-AMG F1 Car",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 1.02,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10],
        "queries": [
            "Mercedes F1 W15 OR W14 Formula One car",
            "Mercedes AMG Petronas Formula car",
        ],
        "mustInclude": ["mercedes"],
        "rejectWords": [],
        "preferPortrait": False,
        "description": "银黑涂装点缀碧青腰线，拉塞尔与超新星安东内利驾驶的布拉克利银箭战车。",
    },
    {
        "cardNo": 35,
        "series": "duos_team",
        "title": "ASTON MARTIN ARAMCO",
        "subtitle": "SILVERSTONE · BRITISH RACING GREEN",
        "subject": "Aston Martin F1 Car",
        "team": "Aston Martin",
        "isRookie": False,
        "baseWeight": 0.94,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25],
        "queries": [
            "Aston Martin AMR24 OR AMR23 Formula One car",
            "Fernando Alonso Aston Martin car",
        ],
        "mustInclude": ["aston martin"],
        "rejectWords": [],
        "preferPortrait": False,
        "description": "经典英国赛车绿涂装搭配青柠荧光拉花，汇聚顶级银石风洞基地心血。",
    },
    {
        "cardNo": 36,
        "series": "duos_team",
        "title": "WILLIAMS RACING",
        "subtitle": "GROVE · HERITAGE CONSTRUCTORS",
        "subject": "Williams F1 Car",
        "team": "Williams",
        "isRookie": False,
        "baseWeight": 0.95,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [50, 25],
        "queries": [
            "2025 Japan GP - Williams",
            "Williams FW45 OR FW46",
        ],
        "mustInclude": ["williams", "fw4"],
        "rejectWords": ["sargeant", "albon"],
        "preferPortrait": False,
        "description": "手握 9 座车队总冠军的传统豪门，2025 赛季集结阿尔本与塞恩斯全面提速。",
    },
    {
        "cardNo": 37,
        "series": "duos_team",
        "title": "BWT ALPINE F1 TEAM",
        "subtitle": "ENSTONE · FRENCH TRICOLORE",
        "subject": "Alpine F1 Car",
        "team": "Alpine",
        "isRookie": False,
        "baseWeight": 0.9,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25],
        "queries": [
            "Alpine A524 OR A523 Formula One car",
            "2025 Japan GP - Alpine",
        ],
        "mustInclude": ["alpine"],
        "rejectWords": [],
        "preferPortrait": False,
        "description": "恩斯通与维里引擎部门合力打造的蓝粉战车，巴西站双车登台震撼围场。",
    },
    {
        "cardNo": 38,
        "series": "duos_team",
        "title": "MONEYGRAM HAAS F1",
        "subtitle": "KANNAPOLIS · AMERICAN TEAM",
        "subject": "Haas F1 Car",
        "team": "Haas F1 Team",
        "isRookie": False,
        "baseWeight": 0.88,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25],
        "queries": [
            "2025 Japan GP - Haas",
            "Haas VF-23 OR VF-24",
        ],
        "mustInclude": ["haas"],
        "rejectWords": ["grosjean", "remains", "exhibition", "thursday", "bearman", "ocon"],
        "preferPortrait": False,
        "description": "碳黑与白红撞色涂装，小松礼雄执掌下的哈斯车队在中游集团效率大增。",
    },
    {
        "cardNo": 39,
        "series": "duos_team",
        "title": "VISA CASH APP RACING BULLS",
        "subtitle": "FAENZA · ITALIAN SQUAD",
        "subject": "Racing Bulls F1 Car",
        "team": "Racing Bulls",
        "isRookie": False,
        "baseWeight": 0.9,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25],
        "queries": [
            "VCARB 01 OR AlphaTauri AT04 Formula One car",
            "Yuki Tsunoda car Formula One",
        ],
        "mustInclude": ["vcarb", "alphatauri", "toro rosso", "racing bulls", "tsunoda"],
        "rejectWords": [],
        "preferPortrait": False,
        "description": "意大利法恩扎青年近卫军，以醒目金属亮蓝涂装培养出一批批顶尖年轻车手。",
    },
    {
        "cardNo": 40,
        "series": "duos_team",
        "title": "STAKE F1 KICK SAUBER",
        "subtitle": "HINWIL · FUTURE AUDI WORKS",
        "subject": "Kick Sauber F1 Car",
        "team": "Kick Sauber",
        "isRookie": False,
        "baseWeight": 0.88,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25],
        "queries": [
            "Sauber C44 OR Alfa Romeo C43 Formula One car",
            "Stake F1 Team Kick Sauber car",
        ],
        "mustInclude": ["sauber", "c44", "alfa romeo"],
        "rejectWords": [],
        "preferPortrait": False,
        "description": "源自瑞士欣维尔的荧光绿黑涂装战车，由霍肯伯格与新秀博托莱托携手驾驶。",
    },

    # ===== 4. LEGENDS (8 cards: F1-041..F1-048 — Hall of Fame) =====
    {
        "cardNo": 41,
        "exactFile": "File:Ayrton Senna 1989 Belgian GP podium (cropped).jpg",
        "series": "legends",
        "title": "AYRTON SENNA",
        "subtitle": "1984–1994 · 3× WORLD CHAMPION",
        "subject": "Ayrton Senna",
        "team": "McLaren",
        "isRookie": False,
        "baseWeight": 0.95,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "queries": [
            "Ayrton Senna Formula One",
            "Ayrton Senna portrait",
        ],
        "mustInclude": ["senna"],
        "rejectWords": ["statue", "grave", "monument"],
        "preferPortrait": True,
        "legendMeta": {
            "era": "1984–1994 · 黄金时代",
            "position": "3届F1世界冠军 (1988, 1990, 1991)",
            "honors": "41座分站冠军 · 65个杆位 · 雨神与摩纳哥六冠王传奇",
        },
        "description": "「车神」埃尔顿·塞纳，黄绿蓝头盔与极致雨战控制成为世界赛车史永恒的精神图腾。",
    },
    {
        "cardNo": 42,
        "exactFile": "File:Michael Schumacher, September 2005.jpg",
        "series": "legends",
        "title": "MICHAEL SCHUMACHER",
        "subtitle": "1991–2012 · 7× WORLD CHAMPION",
        "subject": "Michael Schumacher",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 0.95,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5, 1],
        "queries": [
            "Michael Schumacher Ferrari OR Benetton",
            "Michael Schumacher portrait",
        ],
        "mustInclude": ["schumacher"],
        "rejectWords": ["mick", "ralf"],
        "preferPortrait": True,
        "legendMeta": {
            "era": "1991–2012 · 红魔王朝",
            "position": "7届F1世界冠军 (94–95, 2000–2004五连冠)",
            "honors": "91座分站冠军 · 开创法拉利世纪初五连冠黄金霸业",
        },
        "description": "「车王」舒马赫，带领法拉利终结 21 年冠军荒并缔造史无前例的车手五连冠王朝。",
    },
    {
        "cardNo": 43,
        "series": "legends",
        "title": "NIKI LAUDA",
        "subtitle": "1971–1985 · 3× WORLD CHAMPION",
        "subject": "Niki Lauda",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 0.85,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10, 5],
        "queries": [
            "Niki Lauda Formula",
            "Niki Lauda portrait",
        ],
        "mustInclude": ["lauda"],
        "rejectWords": ["statue", "aircraft", "air"],
        "preferPortrait": True,
        "legendMeta": {
            "era": "1971–1985 · 铁血时代",
            "position": "3届F1世界冠军 (1975, 1977, 1984)",
            "honors": "代表法拉利与迈凯伦两度封王 · 浴火重生重返赛道的钢铁意志化身",
        },
        "description": "1976 年纽伯格林重伤仅六周后奇迹重返蒙扎赛场，集工程头脑与无畏勇气于一身的传奇。",
    },
    {
        "cardNo": 44,
        "series": "legends",
        "title": "ALAIN PROST",
        "subtitle": "1980–1993 · THE PROFESSOR",
        "subject": "Alain Prost",
        "team": "McLaren",
        "isRookie": False,
        "baseWeight": 0.85,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "queries": [
            "Alain Prost Formula",
            "Alain Prost portrait",
        ],
        "mustInclude": ["prost"],
        "rejectWords": ["nicolas"],
        "preferPortrait": True,
        "legendMeta": {
            "era": "1980–1993 · 四届冠军",
            "position": "4届F1世界冠军 (85, 86, 89, 93)",
            "honors": "51座分站冠军 · 外号「教授」，以精准策略与机械顺滑驾驶闻名",
        },
        "description": "法国首位 F1 世界冠军「教授」阿兰·普罗斯特，用冷静计算与细腻走线四度捧起年度奖杯。",
    },
    {
        "cardNo": 45,
        "series": "legends",
        "title": "SEBASTIAN VETTEL",
        "subtitle": "2007–2022 · 4× WORLD CHAMPION",
        "subject": "Sebastian Vettel",
        "team": "Red Bull Racing",
        "isRookie": False,
        "baseWeight": 0.92,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [50, 25, 10, 5],
        "queries": [
            "Sebastian Vettel Ferrari OR Red Bull",
            "Sebastian Vettel portrait",
        ],
        "mustInclude": ["vettel"],
        "rejectWords": ["car", "rb9", "sf90"],
        "preferPortrait": True,
        "legendMeta": {
            "era": "2007–2022 · 四冠王朝",
            "position": "4届F1世界冠军 (2010–2013四连冠)",
            "honors": "53座分站冠军 · 最年轻世界冠军纪录保持者 · 单季九连胜",
        },
        "description": "德国天才车手维特尔，2010–2013 年率红牛车队完成四连冠壮举，夺冠指天手势深入人心。",
    },
    {
        "cardNo": 46,
        "series": "legends",
        "title": "KIMI RÄIKKÖNEN",
        "subtitle": "2001–2021 · THE ICEMAN",
        "subject": "Kimi Räikkönen",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 0.9,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10, 5],
        "queries": [
            "Kimi Raikkonen Ferrari OR Lotus",
            "Kimi Räikkönen portrait",
        ],
        "mustInclude": ["raikkonen", "räikkönen"],
        "rejectWords": ["car", "sf71h", "f2007"],
        "preferPortrait": True,
        "legendMeta": {
            "era": "2001–2021 · 冰人传奇",
            "position": "2007年F1世界冠军",
            "honors": "法拉利迄今最近一位车手世界冠军 · 出战349场大奖赛",
        },
        "description": "寡言少语却速度飞快的芬兰「冰人」，2007 年收官站一分逆转夺冠写就法拉利绝唱。",
    },
    {
        "cardNo": 47,
        "series": "legends",
        "title": "NIGEL MANSELL",
        "subtitle": "1980–1995 · RED FIVE",
        "subject": "Nigel Mansell",
        "team": "Williams",
        "isRookie": False,
        "baseWeight": 0.82,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "queries": [
            "Nigel Mansell Formula",
            "Nigel Mansell Williams",
        ],
        "mustInclude": ["mansell"],
        "rejectWords": [],
        "preferPortrait": True,
        "legendMeta": {
            "era": "1980–1995 · 雄狮红5",
            "position": "1992年F1世界冠军",
            "honors": "31座分站冠军 · 威廉姆斯主动悬挂时代绝对王者 · 人气雄狮",
        },
        "description": "「红5」奈杰尔·曼塞尔以极具侵略性的贴身超车风靡英国乃至全球赛车迷。",
    },
    {
        "cardNo": 48,
        "series": "legends",
        "title": "MIKA HÄKKINEN",
        "subtitle": "1991–2001 · FLYING FINN",
        "subject": "Mika Häkkinen",
        "team": "McLaren",
        "isRookie": False,
        "baseWeight": 0.82,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "queries": [
            "Mika Hakkinen McLaren",
            "Mika Häkkinen Formula",
        ],
        "mustInclude": ["hakkinen", "häkkinen"],
        "rejectWords": [],
        "preferPortrait": True,
        "legendMeta": {
            "era": "1991–2001 · 芬兰飞人",
            "position": "2届F1世界冠军 (1998, 1999)",
            "honors": "迈凯伦银箭双冠王 · 舒马赫公认最强宿敌",
        },
        "description": "令车王舒马赫都肃然起敬的「芬兰飞人」，2000 年斯帕直道左右套圈超越佐塔名垂青史。",
    },

    # ===== 5. CULTURE & CIRCUIT (6 cards: F1-049..F1-054) =====
    {
        "cardNo": 49,
        "series": "culture",
        "title": "蒙特卡洛发卡弯奇观",
        "subtitle": "FAIRMOUNT HAIRPIN · MONACO",
        "subject": "Monaco Hairpin",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 0.86,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "queries": [
            "Fairmont Hairpin Monaco Grand Prix",
            "Monaco Grand Prix hairpin Formula",
        ],
        "mustInclude": ["monaco"],
        "rejectWords": [],
        "preferPortrait": False,
        "description": "F1 全年赛历最慢却最具标志性的弯角——赛车以仅约 50 km/h 的速度绕过费尔蒙特酒店门前。",
    },
    {
        "cardNo": 50,
        "exactFile": "File:McLaren pitstop China 2008.jpg",
        "series": "culture",
        "title": "2 秒极速进站换胎",
        "subtitle": "PIT LANE · LIGHTS OUT STOP",
        "subject": "F1 Pit Stop",
        "team": "Red Bull Racing",
        "isRookie": False,
        "baseWeight": 0.88,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "queries": [
            "pit stop Formula One Williams OR Ferrari OR Red Bull OR Mercedes",
            "Pit Stop Practice at Williams",
        ],
        "mustInclude": ["pit"],
        "rejectWords": ["nascar", "darlington", "oreca", "formula e", "pavilion", "museum"],
        "preferPortrait": False,
        "description": "18 位技师在不到 2 秒时间内完成四轮拆装，将团队协作精准度推向人类工业极限。",
    },
    {
        "cardNo": 51,
        "series": "culture",
        "title": "五盏红灯熄灭发车",
        "subtitle": "LIGHTS OUT & AWAY WE GO",
        "subject": "F1 Starting Grid",
        "team": "Red Bull Racing",
        "isRookie": False,
        "baseWeight": 0.9,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "queries": [
            "Formula One starting grid",
            "France GP Grid Paul Ricard",
        ],
        "mustInclude": ["grid", "start"],
        "rejectWords": ["donington"],
        "preferPortrait": False,
        "description": "全场心跳静止的三秒钟！五盏红灯依次点亮又骤然熄灭，20 台混动猛兽齐声咆哮冲向一号弯。",
    },
    {
        "cardNo": 52,
        "series": "culture",
        "title": "斯帕红水弯全景",
        "subtitle": "EAU ROUGE · RAIDILLON",
        "subject": "Eau Rouge Spa",
        "team": "McLaren",
        "isRookie": False,
        "baseWeight": 0.86,
        "supportsAuto": False,
        "supportsRelic": False,
        "numberedTiers": [50, 25],
        "queries": [
            "Eau Rouge Raidillon",
            "Spa-Francorchamps Raidillon OR Belgian Grand Prix",
        ],
        "mustInclude": ["rouge", "raidillon", "spa", "belgian"],
        "rejectWords": ["belgique horticole", "maladies"],
        "preferPortrait": False,
        "description": "顺坡俯冲再急剧抬升的经典连续组合弯，赛车贴地火花四溅，检验胆量与车架极限。",
    },
    {
        "cardNo": 53,
        "series": "culture",
        "title": "TOTO WOLFF · 领队运筹",
        "subtitle": "TEAM PRINCIPAL · MERCEDES-AMG",
        "subject": "Toto Wolff",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 0.84,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "queries": [
            "Toto Wolff Mercedes",
            "Toto Wolff Formula",
        ],
        "mustInclude": ["wolff"],
        "rejectWords": [],
        "preferPortrait": True,
        "description": "围场传奇车队领队，运筹车队策略与车手阵容变革，打造现代 F1 车队八连冠管理哲学。",
    },
    {
        "cardNo": 54,
        "series": "culture",
        "title": "FRÉDÉRIC VASSEUR · 红色统帅",
        "subtitle": "TEAM PRINCIPAL · SCUDERIA FERRARI",
        "subject": "Frédéric Vasseur",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 0.84,
        "supportsAuto": True,
        "supportsRelic": False,
        "numberedTiers": [50, 25, 10],
        "queries": [
            "Frederic Vasseur OR Frédéric Vasseur",
            "Vasseur Ferrari OR Sauber",
        ],
        "mustInclude": ["vasseur"],
        "rejectWords": [],
        "preferPortrait": True,
        "description": "法拉利车队掌门人，亲手促成汉密尔顿转会并大幅提升马拉内罗进站执行与策略水准。",
    },

    # ===== 6. TROPHIES (6 cards: F1-055..F1-060 — Championship & 75th Chase) =====
    {
        "cardNo": 55,
        "exactFile": "File:World Drivers' Championship Trophy at Formula 1 Exhibition, London.jpg",
        "series": "trophies",
        "title": "F1 四连冠荣耀时刻",
        "subtitle": "WORLD DRIVERS' CHAMPION · 4×",
        "subject": "Max Verstappen Champion",
        "team": "Red Bull Racing",
        "isRookie": False,
        "baseWeight": 0.88,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5, 1],
        "queries": [
            "FIA F1 Austria 2022 Podium",
            "2018 Austrian Grand Prix podium Verstappen",
        ],
        "mustInclude": ["podium", "verstappen"],
        "rejectWords": [],
        "preferPortrait": False,
        "trophyMeta": {
            "competition": "FIA Formula One World Drivers' Championship",
            "season": "Champion Era · Red Bull #1",
            "liftDate": "2024–2025",
            "venue": "FIA Prize Giving & Podium",
        },
        "description": "Topps Chrome 高光追逐卡：锁定连续四座世界冠军的荣耀瞬间，主打低编折射与 1/1 Superfractor。",
    },
    {
        "cardNo": 56,
        "exactFile": "File:2024-08-25 Motorsport, Formel 1, Großer Preis der Niederlande 2024 STP 3975 by Stepro (cropped2).jpg",
        "series": "trophies",
        "title": "迈凯伦年度车队王座",
        "subtitle": "CONSTRUCTORS' CHAMPIONS · PAPAYA",
        "subject": "McLaren Podium Celebration",
        "team": "McLaren",
        "isRookie": False,
        "baseWeight": 0.86,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5, 1],
        "queries": [
            "Großer Preis der Niederlande 2024 Lando Norris",
            "2025 Japan GP - McLaren - Oscar Piastri",
        ],
        "mustInclude": ["norris", "mclaren", "piastri"],
        "rejectWords": ["1975", "lauda"],
        "preferPortrait": True,
        "trophyMeta": {
            "competition": "FIA Formula One Constructors' Championship",
            "season": "Defending Champions",
            "liftDate": "2024–2025",
            "venue": "Yas Marina Podium",
        },
        "description": "时隔 26 年重夺 F1 车队总冠军奖杯！木瓜橙军团迎战 2025 赛季卫冕之旅。",
    },
    {
        "cardNo": 57,
        "series": "trophies",
        "title": "领奖台香槟礼赞",
        "subtitle": "PODIUM CELEBRATION · CHAMPAGNE",
        "subject": "F1 Podium Champagne",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 0.82,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5, 1],
        "queries": [
            "Formula 1 podium champagne trophy winner",
            "Charles Leclerc podium champagne",
        ],
        "mustInclude": ["podium", "leclerc", "hamilton", "champagne"],
        "rejectWords": [],
        "preferPortrait": True,
        "trophyMeta": {
            "competition": "Grand Prix Victory Podium",
            "season": "Formula 1 75th",
            "liftDate": "Grand Prix Sunday",
            "venue": "Podium Stage",
        },
        "description": "格纹旗挥舞后的最欢腾一幕——冠军车手站上最高台阶喷洒气泡香槟。",
    },
    {
        "cardNo": 58,
        "series": "trophies",
        "title": "红魔领奖台登顶时刻",
        "subtitle": "LECLERC GRAND PRIX VICTORY",
        "subject": "Charles Leclerc Podium",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 0.84,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5, 1],
        "queries": [
            "Charles Leclerc Monaco 2024 podium OR trophy",
            "Charles Leclerc podium winner",
        ],
        "mustInclude": ["leclerc"],
        "rejectWords": [],
        "preferPortrait": True,
        "trophyMeta": {
            "competition": "Formula 1 Grand Prix Victory",
            "season": "Scuderia Ferrari",
            "liftDate": "Grand Prix Sunday",
            "venue": "FIA Podium Stage",
        },
        "description": "法拉利 16 号车手站上大奖赛最高领奖台高举双臂，与台下跃马红海共同庆祝酣畅淋漓的胜利。",
    },
    {
        "cardNo": 59,
        "series": "trophies",
        "title": "F1 75 周年银石盛典",
        "subtitle": "75TH ANNIVERSARY · 1950–2025",
        "subject": "F1 75th Heritage",
        "team": "Scuderia Ferrari",
        "isRookie": False,
        "baseWeight": 0.8,
        "supportsAuto": False,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5, 1],
        "queries": [
            "1950 British Grand Prix Silverstone OR Alfa Romeo 158",
            "Ferrari 500 Formula One historic car",
        ],
        "mustInclude": ["silverstone", "alfa", "ferrari", "1950", "195"],
        "rejectWords": [],
        "preferPortrait": False,
        "trophyMeta": {
            "competition": "Formula 1 75th Anniversary",
            "season": "1950–2025 Diamond Jubilee",
            "liftDate": "May 13, 1950 → 2025",
            "venue": "Silverstone Heritage",
        },
        "description": "致敬世界一级方程式锦标赛 75 周年！从 1950 年银石首战驶向 2025 混合动力新时代。",
    },
    {
        "cardNo": 60,
        "exactFile": "File:2014 Chinese Grand Prix - Lewis Hamilton holding winners' trophy with Nico Rosberg and Fernando Alonso.jpg",
        "series": "trophies",
        "title": "THE GRAIL · 冠军三巨头",
        "subtitle": "75TH DIAMOND CHASE · SUPERFRACTOR",
        "subject": "Lewis Hamilton Podium",
        "team": "Mercedes-AMG",
        "isRookie": False,
        "baseWeight": 0.78,
        "supportsAuto": True,
        "supportsRelic": True,
        "numberedTiers": [25, 10, 5, 1],
        "queries": [
            "Lewis Hamilton podium Formula One",
            "2024 British Grand Prix Lewis Hamilton",
        ],
        "mustInclude": ["hamilton"],
        "rejectWords": [],
        "preferPortrait": False,
        "trophyMeta": {
            "competition": "Silverstone 9× King & 75th Chase",
            "season": "Formula 1 75th · The Grail",
            "liftDate": "105+ Career Victories",
            "venue": "Silverstone & All Circuits",
        },
        "description": "Topps Chrome 终极圣杯「The Grail」追逐档！105 胜、104 杆历史纪录保持者高捧银石冠军奖杯。",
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


def commons_search(query: str, limit: int, cache: dict[str, Any]) -> list[dict[str, Any]]:
    key = f"{limit}:{query}"
    if key in cache:
        return cache[key]
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": query,
        "gsrnamespace": "6",
        "gsrlimit": str(limit),
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": "1200",
        "format": "json",
    }
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    data = fetch_json_with_retry(url)
    pages = list(data.get("query", {}).get("pages", {}).values())
    items: list[dict[str, Any]] = []
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        mime = ii.get("mime", "")
        if "image/jpeg" not in mime and "image/png" not in mime:
            continue
        w = int(ii.get("width") or 0)
        h = int(ii.get("height") or 0)
        if w < 480 or h < 480:
            continue
        title = p.get("title", "")
        meta = ii.get("extmetadata") or {}
        artist = re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value", "")).strip() or "Wikimedia Commons Contributor"
        lic = re.sub(r"<[^>]+>", "", (meta.get("LicenseShortName") or {}).get("value", "")).strip() or "CC / Wikimedia Commons"
        items.append({
            "title": title,
            "w": w,
            "h": h,
            "mime": mime,
            "url": ii.get("thumburl") or ii.get("url"),
            "origUrl": ii.get("url"),
            "pageUrl": ii.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(title)}",
            "artist": artist[:100],
            "license": lic[:60],
        })
    cache[key] = items
    save_search_cache(cache)
    time.sleep(0.6)
    return items


def score_candidate(item: dict[str, Any], spec: dict[str, Any], used_urls: set[str]) -> float:
    url = item["url"]
    if url in used_urls:
        return -9999.0
    t_low = item["title"].lower()
    if any(tok in t_low for tok in REJECT_TITLE_TOKENS):
        return -9999.0
    if any(rw in t_low for rw in spec.get("rejectWords", [])):
        return -500.0
    must = spec.get("mustInclude", [])
    if must and not any(m in t_low for m in must):
        return -400.0

    w, h = item["w"], item["h"]
    ratio = w / max(1, h)
    # Topps cards are 2.5:3.5 (0.714) portrait; mild landscape up to 1.95 works cleanly via focal crop
    if ratio > 1.95 or ratio < 0.46:
        return -300.0

    score = 0.0
    if spec.get("preferPortrait"):
        if 0.62 <= ratio <= 0.92:
            score += 40.0
        elif ratio <= 1.25:
            score += 20.0
        elif ratio <= 1.55:
            score += 5.0
    else:
        if 0.72 <= ratio <= 1.45:
            score += 30.0

    # Prefer recent 2024/2025/2023 photos over dated ones for current squad
    if spec["series"] in ("squad", "duos_team", "moments"):
        if "2025" in t_low:
            score += 35.0
        elif "2024" in t_low:
            score += 28.0
        elif "2023" in t_low:
            score += 18.0
        elif "2022" in t_low:
            score += 8.0
        elif any(y in t_low for y in ("2010", "2011", "2012", "2013", "2014", "2015", "2016")):
            score -= 12.0

    # Bonus for high resolution
    score += min(20.0, (min(w, h) - 520) / 80.0)
    # Avoid crop/cropped thumbnails or collage if clean alternatives exist
    if "cropped" in t_low or "crop" in t_low:
        score += 4.0  # portrait crops from Commons are often very clean
    if "podium" in t_low or "trophy" in t_low or "champagne" in t_low:
        if spec["series"] == "trophies":
            score += 25.0
    if "pit" in t_low and spec["cardNo"] == 50:
        score += 30.0
    if "f2" in t_low or "formula 2" in t_low or "formula_2" in t_low or "prema" in t_low:
        if spec.get("isRookie"):
            score += 14.0  # crisp F2 rookie photo is often best for 2025 rookies
    return score


def download_and_optimize_jpg(item: dict[str, Any], card_no: int) -> tuple[str, int, int]:
    code = f"F1-{card_no:03d}"
    out_path = CARDS_DIR / f"{code}.jpg"
    url_hash = hashlib.md5(item["url"].encode("utf-8")).hexdigest()[:12]
    cached_raw = RAW_CACHE / f"{code}_{url_hash}.bin"

    if cached_raw.exists() and cached_raw.stat().st_size > 8000:
        raw_bytes = cached_raw.read_bytes()
    else:
        raw_bytes = fetch_bytes_with_retry(item["url"])
        cached_raw.write_bytes(raw_bytes)
        time.sleep(0.4)

    with Image.open(io.BytesIO(raw_bytes)) as im:
        im = im.convert("RGB")
        w, h = im.size
        max_side = 1000
        if max(w, h) > max_side:
            scale = max_side / max(w, h)
            im = im.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
            w, h = im.size
        im.save(out_path, format="JPEG", quality=88, optimize=True)
    return f"/cards-f1/{code}.jpg", w, h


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
    seed_bytes = hashlib.sha256(f"f1:{name}".encode("utf-8")).digest()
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
    if number:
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
    return f"/signatures-f1/{slug}.svg"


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
    canvas = Image.new("RGB", (cols * cell_w + (cols + 1) * pad, top_bar + rows * cell_h + (rows + 1) * pad), (18, 20, 28))
    draw = ImageDraw.Draw(canvas)
    draw.text((pad, 12), title_text, fill=(245, 245, 250))

    for i, c in enumerate(cards_slice):
        col = i % cols
        row = i // cols
        x0 = pad + col * (cell_w + pad)
        y0 = top_bar + pad + row * (cell_h + pad)
        draw.rectangle([x0, y0, x0 + cell_w, y0 + cell_h], fill=(28, 31, 42), outline=(70, 76, 95))

        img_path = ROOT / "public" / c["photoPath"].lstrip("/")
        with Image.open(img_path) as im:
            im = im.convert("RGB")
            # Simulate card crop using photoPosition!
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

        label1 = f"{c['code']} | {c['title'][:19]}"
        label2 = f"{c['series']} | {c.get('photoPosition', '')}"
        draw.text((x0 + 6, y0 + 305), label1, fill=(255, 255, 255))
        draw.text((x0 + 6, y0 + 325), label2, fill=(180, 195, 220))

    canvas.save(out_path, format="JPEG", quality=88)
    print(f"Saved contact sheet: {out_path}")


def fetch_exact_files(titles: list[str], cache: dict[str, Any]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    missing: list[str] = []
    for t in titles:
        ckey = f"exact:{t}"
        if ckey in cache:
            result[t] = cache[ckey]
        else:
            missing.append(t)

    if missing:
        params = {
            "action": "query",
            "titles": "|".join(missing),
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
            artist = re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value", "")).strip() or "Wikimedia Commons Contributor"
            lic = re.sub(r"<[^>]+>", "", (meta.get("LicenseShortName") or {}).get("value", "")).strip() or "CC / Wikimedia Commons"
            item = {
                "title": p.get("title", ""),
                "w": int(ii.get("width") or 0),
                "h": int(ii.get("height") or 0),
                "mime": ii.get("mime", ""),
                "url": ii.get("thumburl") or ii.get("url"),
                "origUrl": ii.get("url"),
                "pageUrl": ii.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(p.get('title', ''))}",
                "artist": artist[:100],
                "license": lic[:60],
            }
            by_title[p.get("title", "")] = item
        for req_t in missing:
            mapped_t = norm_map.get(req_t, req_t)
            if mapped_t in by_title:
                cache[f"exact:{req_t}"] = by_title[mapped_t]
                result[req_t] = by_title[mapped_t]
        save_search_cache(cache)
    return result


def main() -> None:
    cache = load_search_cache()
    used_urls: set[str] = set()
    built_cards: list[dict[str, Any]] = []

    exact_titles = [s["exactFile"] for s in F1_CARDS_SPEC if s.get("exactFile")]
    exact_map = fetch_exact_files(exact_titles, cache) if exact_titles else {}

    for spec in F1_CARDS_SPEC:
        card_no = spec["cardNo"]
        code = f"F1-{card_no:03d}"

        if spec.get("exactFile") and spec["exactFile"] in exact_map:
            best_item = exact_map[spec["exactFile"]]
            best_score = 999.0
        else:
            candidates: list[tuple[float, dict[str, Any]]] = []
            for q in spec["queries"]:
                try:
                    items = commons_search(q, 24, cache)
                except Exception as exc:
                    print(f"Search warn [{code} {q}]: {exc}")
                    items = []
                for it in items:
                    sc = score_candidate(it, spec, used_urls)
                    candidates.append((sc, it))

            valid = [c for c in candidates if c[0] > -200.0]
            if not valid:
                for q in spec["queries"]:
                    try:
                        items = commons_search(q.split(" OR ")[0], 30, cache)
                    except Exception:
                        items = []
                    for it in items:
                        spec_relaxed = {**spec, "mustInclude": []}
                        sc = score_candidate(it, spec_relaxed, used_urls)
                        candidates.append((sc, it))
                valid = [c for c in candidates if c[0] > -200.0]

            if not valid:
                raise RuntimeError(f"No suitable image found for {code} ({spec['subject']})")

            valid.sort(key=lambda x: x[0], reverse=True)
            best_score, best_item = valid[0]

        used_urls.add(best_item["url"])

        photo_path, w, h = download_and_optimize_jpg(best_item, card_no)
        print(f"[{code}] {spec['subject']:24s} <- {best_item['title'][:58]:58s} ({w}x{h}, score={best_score:.1f})")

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
    print(f"Wrote {len(built_cards)} F1 cards to {OUT_JSON}")

    make_contact_sheet(built_cards[:30], SCRATCH_DIR / "f1_audit_1.jpg", "F1 2025 Chrome Audit Sheet 1 (F1-001 .. F1-030)")
    make_contact_sheet(built_cards[30:], SCRATCH_DIR / "f1_audit_2.jpg", "F1 2025 Chrome Audit Sheet 2 (F1-031 .. F1-060)")


if __name__ == "__main__":
    main()
