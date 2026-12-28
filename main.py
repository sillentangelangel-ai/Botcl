import asyncio
from datetime import datetime, timedelta, timezone
import io
import json
import math
import os
import random
import re
import sys
from threading import Thread
from typing import Optional

import arabic_reshaper
from bidi.algorithm import get_display
import discord
from discord import app_commands
from discord.ext import commands
from flask import Flask
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import requests

WATERMARK_TEXT = "S O L O G A M E S"
EMOJI_SPARK = "<:sparkler:1587019252555317340>"
EMOJI_COIN = "<:Coin:1587019370494693518>"
PREFIX = "-"
JAIL_ROLE_NAME = "سجين"
MAX_DISCORD_TIMEOUT_DAYS = 28

app = Flask(__name__)


@app.route("/")
def home():
    return "Botcl (Colors, SoloGames & System) is Online!"


def run_web():
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port, use_reloader=False)


# ---------------- System Config & Jail Storage ----------------

CONFIG_FILE = "config.json"
PRISON_FILE = "prison_data.json"

DEFAULT_CONFIG = {
    "logs": {
        "messages": None,
        "bans": None,
        "kicks": None,
        "timeouts": None,
        "jails": None,
        "channels": None,
        "roles": None,
        "members": None,
    },
    "staff_roles": {
        "lock": [],
        "unlock": [],
        "ban": [],
        "kick": [],
        "role": [],
        "timeout": [],
        "jail": [],
    },
    "auto_replies": {},
}


def save_config(data: dict) -> None:
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_config() -> dict:
    if not os.path.exists(CONFIG_FILE):
        save_config(DEFAULT_CONFIG)
        return json.loads(json.dumps(DEFAULT_CONFIG))
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}
    if not isinstance(data, dict):
        data = {}
    for k, v in DEFAULT_CONFIG.items():
        if k not in data or not isinstance(data[k], type(v)):
            data[k] = json.loads(json.dumps(v))
        elif isinstance(v, dict):
            for sk, sv in v.items():
                data[k].setdefault(
                    sk,
                    json.loads(json.dumps(sv)) if isinstance(sv, (dict, list)) else sv,
                )
    return data


def load_prison() -> dict:
    if not os.path.exists(PRISON_FILE):
        return {}
    try:
        with open(PRISON_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_prison(data: dict) -> None:
    with open(PRISON_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


config = load_config()
prison_data = load_prison()


# ---------------- Points Storage ----------------

POINTS_FILE = "points.json"


def load_points():
    if os.path.exists(POINTS_FILE):
        try:
            with open(POINTS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception:
            return {}
    return {}


def save_points(data):
    with open(POINTS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _normalize_user_record(raw):
    if isinstance(raw, dict):
        return {
            "solo": int(raw.get("solo", 0)),
            "group": int(raw.get("group", 0)),
            "shop": int(raw.get("shop", 0)),
        }
    return {"solo": int(raw or 0), "group": 0, "shop": 0}


def get_guild_records(guild_id):
    raw_guild = load_points().get(str(guild_id), {})
    return {str(uid): _normalize_user_record(rec) for uid, rec in raw_guild.items()}


def add_point(guild_id, user_id, amount=1, category="solo"):
    data = load_points()
    gid, uid = str(guild_id), str(user_id)
    data.setdefault(gid, {})
    rec = _normalize_user_record(data[gid].get(uid))
    if category not in ("solo", "group", "shop"):
        category = "solo"
    rec[category] = rec.get(category, 0) + amount
    data[gid][uid] = rec
    save_points(data)
    return rec["solo"] + rec["group"] + rec["shop"], rec


# ---------------- Arabic & Image Helpers ----------------

def ar(text):
    if not text:
        return ""
    if not any("\u0600" <= ch <= "\u06FF" for ch in text):
        return text
    return get_display(arabic_reshaper.reshape(text))


FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


def get_font(size):
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def fetch_avatar(user, size):
    try:
        url = user.display_avatar.replace(size=256).url
        resp = requests.get(url, timeout=4)
        av = Image.open(io.BytesIO(resp.content)).convert("RGBA")
        av = av.resize((size, size), Image.Resampling.LANCZOS)
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, size, size], fill=255)
        out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        out.paste(av, (0, 0), mask)
        return out
    except Exception:
        return None


FAST_WORDS = [
    "صحراء", "شجرة", "محيط", "بركان", "مجرة", "شهاب", "سراب", "واحة", "وادي", "هضبة",
    "شلال", "ينبوع", "جزيرة", "أرخبيل", "عاصفة", "نسيم", "صقيع", "جليد", "ضباب", "غيم",
    "كيبورد", "سماعة", "شاحن", "معالج", "راوتر", "خادم", "برمجة", "شاشة", "عدسة", "ميكروفون",
    "بطارية", "كابل", "تطبيق", "منصة", "تشفير", "سحابة", "بيانات", "مجلد", "محرك", "حساس",
    "طائرة", "غواصة", "قطار", "صاروخ", "يخت", "دراجة", "شاحنة", "حافلة", "منطاد", "مركبة",
    "مفتاح", "بوصلة", "ساعة", "مرآة", "مصباح", "خنجر", "درع", "خوذة", "فانوس", "مخطوطة",
    "تمساح", "صقر", "ذئب", "فهد", "نمر", "غزال", "بومة", "حوت", "دلفين", "أخطبوط",
    "قنفذ", "سنجاب", "ثعلب", "طاووس", "بطريق", "فقمة", "حرباء", "كنغر", "باندا", "زرافة",
    "رمان", "تين", "زيتون", "تمر", "أناناس", "مانجو", "فراولة", "كيوي", "برتقال", "ليمون",
    "بطيخ", "كرز", "خوخ", "مشمش", "توت", "جوز", "لوز", "فستق", "زعفران", "قرفة",
    "مكتبة", "متحف", "مسرح", "استوديو", "مختبر", "مرصد", "ميناء", "مطار", "قلعة", "قصر",
    "حديقة", "نافورة", "جسر", "نفق", "برج", "منارة", "سوق", "مقهى", "فندق", "جامعة",
    "لوحة", "قصيدة", "رواية", "سيمفونية", "نحت", "فسيفساء", "ألحان", "مخطط", "إلهام", "خيال",
    "مغامرة", "أسطورة", "كنز", "لغز", "شفرة", "رحلة", "اكتشاف", "أفق", "شفق", "فجر",
]

FLAGS_DATA = [
    ("sa", ["السعودية", "المملكة العربية السعودية", "سعودية"]),
    ("kw", ["الكويت", "كويت"]),
    ("ae", ["الامارات", "الإمارات", "امارات"]),
    ("qa", ["قطر"]),
    ("bh", ["البحرين", "بحرين"]),
    ("om", ["عمان", "سلطنة عمان"]),
    ("eg", ["مصر"]),
    ("jo", ["الاردن", "الأردن"]),
    ("iq", ["العراق"]),
    ("sy", ["سوريا"]),
    ("lb", ["لبنان"]),
    ("ma", ["المغرب"]),
    ("dz", ["الجزائر"]),
    ("tn", ["تونس"]),
    ("ly", ["ليبيا"]),
    ("sd", ["السودان"]),
    ("ye", ["اليمن"]),
    ("ps", ["فلسطين"]),
    ("mr", ["موريتانيا"]),
    ("so", ["الصومال"]),
    ("dj", ["جيبوتي"]),
    ("km", ["جزر القمر"]),
    ("tr", ["تركيا"]),
    ("ir", ["ايران", "إيران"]),
    ("pk", ["باكستان"]),
    ("af", ["افغانستان", "أفغانستان"]),
    ("in", ["الهند"]),
    ("jp", ["اليابان"]),
    ("kr", ["كوريا", "كوريا الجنوبية"]),
    ("cn", ["الصين"]),
    ("id", ["اندونيسيا", "إندونيسيا"]),
    ("my", ["ماليزيا"]),
    ("th", ["تايلاند"]),
    ("vn", ["فيتنام"]),
    ("ph", ["الفلبين"]),
    ("za", ["جنوب افريقيا", "جنوب أفريقيا"]),
    ("ng", ["نيجيريا"]),
    ("ke", ["كينيا"]),
    ("et", ["اثيوبيا", "إثيوبيا"]),
    ("gh", ["غانا"]),
    ("sn", ["السنغال"]),
    ("au", ["استراليا", "أستراليا"]),
    ("nz", ["نيوزيلندا"]),
    ("br", ["البرازيل"]),
    ("ar", ["الارجنتين", "الأرجنتين"]),
    ("pe", ["بيرو"]),
    ("cl", ["تشيلي"]),
    ("co", ["كولومبيا"]),
    ("mx", ["المكسيك"]),
    ("ca", ["كندا"]),
    ("us", ["امريكا", "أمريكا", "الولايات المتحدة"]),
    ("fr", ["فرنسا"]),
    ("de", ["المانيا", "ألمانيا"]),
    ("it", ["ايطاليا", "إيطاليا"]),
    ("es", ["اسبانيا", "إسبانيا"]),
    ("pt", ["البرتغال"]),
    ("gb", ["بريطانيا", "المملكة المتحدة"]),
    ("nl", ["هولندا"]),
    ("be", ["بلجيكا"]),
    ("ch", ["سويسرا"]),
    ("se", ["السويد"]),
    ("no", ["النرويج"]),
    ("dk", ["الدنمارك"]),
    ("fi", ["فنلندا"]),
    ("pl", ["بولندا"]),
    ("gr", ["اليونان"]),
    ("ru", ["روسيا"]),
    ("ua", ["اوكرانيا", "أوكرانيا"]),
]

EMOJI_POOL = [
    "🎯", "🔥", "⚡", "🌙", "🛸", "🎲", "💎", "🧭", "🐉", "🌋",
    "⏳", "🪞", "🗝️", "🧊", "🌊", "🦅", "🦊", "🛰️", "🎭", "🧩",
]

GUESS_POOL = [
    ("قمر", "يدور حول الأرض ويعكس ضوء الشمس ليلاً"),
    ("بوصلة", "أداة تشير دائماً نحو الشمال"),
    ("بركان", "جبل يثور ويقذف الحمم والرماد"),
    ("ساعة", "لها عقارب ولا تمشي بقدمين"),
    ("مرآة", "تريك صورتك دون أن تنطق"),
    ("خريطة", "عالم مصغر مرسوم على ورق"),
    ("ظل", "يتبعك في النور ويختفي في الظلام"),
    ("صدى", "صوت يرد عليك في الجبال والوديان"),
    ("غواصة", "سفينة تبحر تحت سطح الماء"),
    ("مغناطيس", "يجذب الحديد دون أن يلمسه"),
    ("شلال", "ماء يهبط من علو شاهق"),
    ("سحابة", "كتلة بيضاء تحمل المطر في السماء"),
    ("نحلة", "تصنع العسل وتطير بين الأزهار"),
    ("بطريق", "طائر لا يطير ويعيش في الجليد"),
    ("فانوس", "مصباح تقليدي يضيء الممرات"),
    ("مكتبة", "مكان يسكنه آلاف الكتب"),
    ("واحة", "بقعة خضراء بالماء والنخيل وسط الصحراء"),
    ("مفتاح", "صغير الحجم لكنه يفتح أبواباً كبيرة"),
    ("رمل", "يتشكل من فتات الصخور ويمتص حرارة الشمس"),
    ("قوس قزح", "ألوان تظهر في السماء بعد المطر"),
    ("تلسكوب", "أداة تقرّب النجوم والكواكب"),
    ("منارة", "برج يهدي السفن ليلاً قرب السواحل"),
    ("أخطبوط", "كائن بحري بثلاثة قلوب وثمانية أذرع"),
    ("كيبورد", "لوحة مفاتيح تكتب بها على الحاسوب"),
    ("قلم", "يجري على الورق ليترك أثراً دون أقدام"),
]


def _draw_outlined_text(draw, xy, text, font, fill, outline=(0, 0, 0, 230), width=3):
    x, y = xy
    for dx in range(-width, width + 1):
        for dy in range(-width, width + 1):
            if dx == 0 and dy == 0:
                continue
            if dx * dx + dy * dy <= width * width:
                draw.text((x + dx, y + dy), text, font=font, fill=outline)
    draw.text((x, y), text, font=font, fill=fill)


def create_card(title_text, body_text, accent=(217, 119, 45), clean_fast=False):
    if clean_fast:
        W, H = 960, 320
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        t_ar = ar(title_text)
        ft = get_font(54)
        tb = draw.textbbox((0, 0), t_ar, font=ft)
        tx = (W - (tb[2] - tb[0])) / 2
        _draw_outlined_text(
            draw, (tx, 34), t_ar, font=ft, fill=(255, 255, 255, 255), outline=(18, 18, 22, 235), width=4
        )

        pill_x1, pill_y1, pill_x2, pill_y2 = 155, 132, W - 155, 238
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gdraw = ImageDraw.Draw(glow)
        gdraw.rounded_rectangle(
            [pill_x1 - 4, pill_y2 - 22, pill_x2 + 4, pill_y2 + 12],
            radius=28,
            fill=(accent[0], accent[1], accent[2], 145),
        )
        img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(radius=14)))
        draw = ImageDraw.Draw(img)

        draw.rounded_rectangle(
            [pill_x1, pill_y1, pill_x2, pill_y2],
            radius=24,
            fill=(16, 16, 19, 255),
            outline=(accent[0], accent[1], accent[2], 255),
            width=3,
        )

        b_ar = ar(body_text)
        fb = get_font(40)
        bb = draw.textbbox((0, 0), b_ar, font=fb)
        bx = (W - (bb[2] - bb[0])) / 2
        by = pill_y1 + ((pill_y2 - pill_y1) - (bb[3] - bb[1])) / 2 - 4
        draw.text((bx, by), b_ar, fill=(255, 255, 255, 255), font=fb)

        fw = get_font(18)
        wb = draw.textbbox((0, 0), WATERMARK_TEXT, font=fw)
        wm_x = (W - (wb[2] - wb[0])) / 2
        _draw_outlined_text(
            draw, (wm_x, 272), WATERMARK_TEXT, font=fw, fill=(235, 235, 240, 255), outline=(18, 18, 22, 210), width=2
        )
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        return buf

    W, H = 680, 210
    img = Image.new("RGBA", (W, H), (22, 22, 25, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(
        [32, 28, W - 32, 142],
        radius=18,
        fill=(30, 30, 34, 255),
        outline=(accent[0], accent[1], accent[2], 255),
        width=3,
    )
    t_ar = ar(title_text)
    b_ar = ar(body_text)
    ft = get_font(18)
    fb = get_font(34)
    tb = draw.textbbox((0, 0), t_ar, font=ft)
    draw.text(((W - (tb[2] - tb[0])) / 2, 36), t_ar, fill=(accent[0], accent[1], accent[2], 255), font=ft)
    bb = draw.textbbox((0, 0), b_ar, font=fb)
    draw.text(((W - (bb[2] - bb[0])) / 2, 74), b_ar, fill=(255, 255, 255, 255), font=fb)
    fw = get_font(15)
    wb = draw.textbbox((0, 0), WATERMARK_TEXT, font=fw)
    draw.text(((W - (wb[2] - wb[0])) / 2, 165), WATERMARK_TEXT, fill=(200, 200, 208, 255), font=fw)
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


def create_flag_card(country_code):
    W, H = 640, 310
    img = Image.new("RGBA", (W, H), (22, 22, 25, 255))
    draw = ImageDraw.Draw(img)
    flag_w, flag_h = 260, 165
    fx, fy = (W - flag_w) // 2, 55
    try:
        resp = requests.get(f"https://flagcdn.com/w320/{country_code}.png", timeout=5)
        flag_img = Image.open(io.BytesIO(resp.content)).convert("RGBA").resize((flag_w, flag_h))
        mask = Image.new("L", (flag_w, flag_h), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, flag_w, flag_h], radius=16, fill=255)
        img.paste(flag_img, (fx, fy), mask)
    except Exception:
        draw.rounded_rectangle([fx, fy, fx + flag_w, fy + flag_h], radius=16, fill=(60, 60, 65, 255))
    draw.rounded_rectangle(
        [fx - 3, fy - 3, fx + flag_w + 3, fy + flag_h + 3],
        radius=18,
        outline=(217, 119, 45, 255),
        width=3,
    )
    fw = get_font(16)
    wb = draw.textbbox((0, 0), WATERMARK_TEXT, font=fw)
    draw.text(((W - (wb[2] - wb[0])) / 2, 245), WATERMARK_TEXT, fill=(210, 210, 215, 255), font=fw)
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


async def create_points_card(member, guild_records):
    W, H = 760, 560
    img = Image.new("RGBA", (W, H), (20, 21, 25, 255))
    draw = ImageDraw.Draw(img)

    banner = Image.new("RGBA", (W, 175), (46, 36, 52, 255))
    bdraw = ImageDraw.Draw(banner)
    bdraw.ellipse([W - 260, -90, W + 90, 220], fill=(217, 119, 45, 70))
    img.paste(banner, (0, 0))

    draw.rounded_rectangle([14, 14, W - 14, H - 14], radius=26, outline=(65, 68, 78, 255), width=2)

    cx, cy, rad = W // 2, 145, 58
    draw.ellipse(
        [cx - rad - 5, cy - rad - 5, cx + rad + 5, cy + rad + 5],
        fill=(24, 25, 29, 255),
        outline=(217, 119, 45, 255),
        width=4,
    )
    avatar = fetch_avatar(member, rad * 2)
    if avatar:
        img.paste(avatar, (cx - rad, cy - rad), avatar)
    else:
        draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(60, 62, 70, 255))

    name_txt = ar(member.display_name[:22])
    fn = get_font(30)
    nb = draw.textbbox((0, 0), name_txt, font=fn)
    draw.text(((W - (nb[2] - nb[0])) / 2, 212), name_txt, fill=(255, 255, 255, 255), font=fn)

    sub_txt = f"@{member.name[:16]}  •  ID {str(member.id)[-4:]}"
    fs = get_font(16)
    sb = draw.textbbox((0, 0), sub_txt, font=fs)
    draw.text(((W - (sb[2] - sb[0])) / 2, 250), sub_txt, fill=(165, 170, 182, 255), font=fs)

    badge_txt = ar("SoloGames")
    fb = get_font(16)
    draw.rounded_rectangle([cx - 64, 280, cx + 64, 312], radius=14, fill=(32, 46, 44, 255), outline=(72, 185, 155, 255), width=2)
    bb = draw.textbbox((0, 0), badge_txt, font=fb)
    draw.text((cx - (bb[2] - bb[0]) / 2, 285), badge_txt, fill=(140, 235, 205, 255), font=fb)

    totals = {uid: rec["solo"] + rec["group"] + rec["shop"] for uid, rec in guild_records.items()}
    sorted_ids = [uid for uid, _ in sorted(totals.items(), key=lambda x: x[1], reverse=True)]
    uid_str = str(member.id)
    rank_server = sorted_ids.index(uid_str) + 1 if uid_str in sorted_ids else len(sorted_ids) + 1
    rec = guild_records.get(uid_str, {"solo": 0, "group": 0, "shop": 0})
    rank_global = 1000 + rank_server * 27

    fr = get_font(34)
    fl = get_font(15)
    r1, r2 = f"#{rank_server}", f"#{rank_global}"
    r1b = draw.textbbox((0, 0), r1, font=fr)
    r2b = draw.textbbox((0, 0), r2, font=fr)
    draw.text((210 - (r1b[2] - r1b[0]) / 2, 330), r1, fill=(56, 217, 178, 255), font=fr)
    draw.text((550 - (r2b[2] - r2b[0]) / 2, 330), r2, fill=(235, 145, 75, 255), font=fr)

    l1, l2 = ar("رانك السيرفر"), ar("رانك عالمي")
    l1b = draw.textbbox((0, 0), l1, font=fl)
    l2b = draw.textbbox((0, 0), l2, font=fl)
    draw.text((210 - (l1b[2] - l1b[0]) / 2, 372), l1, fill=(140, 145, 158, 255), font=fl)
    draw.text((550 - (l2b[2] - l2b[0]) / 2, 372), l2, fill=(140, 145, 158, 255), font=fl)

    rows = [
        (ar("نقاط الألعاب الفردية"), str(rec["solo"]), (235, 155, 65, 255)),
        (ar("نقاط الألعاب الجماعية"), str(rec["group"]), (245, 185, 75, 255)),
        (ar("نقاط المتاجر"), str(rec["shop"]), (217, 119, 45, 255)),
    ]
    fv = get_font(22)
    flabel = get_font(18)
    for i, (label, val, col) in enumerate(rows):
        y = 410 + i * 44
        draw.rounded_rectangle([48, y, W - 48, y + 36], radius=10, fill=(30, 32, 37, 255), outline=(48, 50, 58, 255), width=1)
        draw.text((66, y + 6), val, fill=(255, 255, 255, 255), font=fv)
        lb = draw.textbbox((0, 0), label, font=flabel)
        draw.text((W - 68 - (lb[2] - lb[0]), y + 8), label, fill=col, font=flabel)

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


async def create_top_card(guild, guild_records):
    W, H = 760, 500
    img = Image.new("RGBA", (W, H), (22, 22, 25, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([12, 12, W - 12, H - 12], radius=22, fill=(26, 26, 30, 255), outline=(217, 119, 45, 255), width=2)

    badge_txt = ar("التوب العام")
    font_badge = get_font(18)
    draw.rounded_rectangle([30, 28, 185, 66], radius=16, fill=(38, 35, 32, 255), outline=(217, 119, 45, 255), width=2)
    bb = draw.textbbox((0, 0), badge_txt, font=font_badge)
    draw.text((30 + (155 - (bb[2] - bb[0])) / 2, 35), badge_txt, fill=(245, 220, 190, 255), font=font_badge)

    totals = {uid: rec["solo"] + rec["group"] + rec["shop"] for uid, rec in guild_records.items()}
    sorted_users = sorted(totals.items(), key=lambda x: x[1], reverse=True)[:8]
    font_name = get_font(18)
    font_pts = get_font(16)
    podium = [
        (380, 120, 48, (255, 205, 65, 255)),
        (185, 165, 40, (217, 119, 45, 255)),
        (575, 165, 40, (175, 125, 85, 255)),
    ]
    for idx in range(min(3, len(sorted_users))):
        uid_str, pts = sorted_users[idx]
        cx, cy, rad, ring_col = podium[idx]
        member = guild.get_member(int(uid_str))
        if not member:
            try:
                member = await guild.fetch_member(int(uid_str))
            except Exception:
                member = None
        name_txt = ar((member.display_name if member else f"User {uid_str[-4:]}")[:14])
        pts_txt = ar(f"{pts} نقطة")
        draw.ellipse([cx - rad - 4, cy - rad - 4, cx + rad + 4, cy + rad + 4], outline=ring_col, width=4)
        avatar = fetch_avatar(member, rad * 2) if member else None
        if avatar:
            img.paste(avatar, (cx - rad, cy - rad), avatar)
        else:
            draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(55, 55, 62, 255))
        draw.rounded_rectangle([cx - 18, cy - rad - 16, cx + 18, cy - rad + 6], radius=8, fill=ring_col)
        draw.text((cx - 11, cy - rad - 15), f"#{idx + 1}", fill=(20, 20, 20, 255), font=get_font(13))
        nb = draw.textbbox((0, 0), name_txt, font=font_name)
        draw.text((cx - (nb[2] - nb[0]) / 2, cy + rad + 10), name_txt, fill=(255, 255, 255, 255), font=font_name)
        pb = draw.textbbox((0, 0), pts_txt, font=font_pts)
        draw.text((cx - (pb[2] - pb[0]) / 2, cy + rad + 34), pts_txt, fill=(235, 185, 85, 255), font=font_pts)

    start_y = 275
    for idx in range(3, len(sorted_users)):
        uid_str, pts = sorted_users[idx]
        member = guild.get_member(int(uid_str))
        name_txt = ar((member.display_name if member else f"User {uid_str[-4:]}")[:20])
        y = start_y + (idx - 3) * 42
        draw.rounded_rectangle([70, y, W - 70, y + 35], radius=10, fill=(34, 34, 38, 255))
        draw.text((92, y + 8), f"#{idx + 1}", fill=(217, 119, 45, 255), font=font_pts)
        avatar = fetch_avatar(member, 26) if member else None
        if avatar:
            img.paste(avatar, (135, y + 4), avatar)
        draw.text((172, y + 7), name_txt, fill=(255, 255, 255, 255), font=font_pts)
        pts_txt = ar(f"{pts} نقطة")
        pb = draw.textbbox((0, 0), pts_txt, font=font_pts)
        draw.text((W - 95 - (pb[2] - pb[0]), y + 7), pts_txt, fill=(235, 185, 85, 255), font=font_pts)

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


def create_wheel_image(players, angle_deg, title="روليت"):
    W, H = 640, 680
    img = Image.new("RGBA", (W, H), (22, 22, 25, 255))
    draw = ImageDraw.Draw(img)
    t_txt = ar(title)
    ft = get_font(26)
    tb = draw.textbbox((0, 0), t_txt, font=ft)
    draw.text(((W - (tb[2] - tb[0])) / 2, 18), t_txt, fill=(255, 255, 255, 255), font=ft)
    cx, cy, rad = 320, 365, 235
    n = max(1, len(players))
    step = 360.0 / n
    palette = [(217, 119, 45), (55, 58, 70), (165, 78, 34), (40, 42, 50), (195, 145, 55)]
    wheel = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    wdraw = ImageDraw.Draw(wheel)
    for i, p in enumerate(players):
        start, end = i * step, (i + 1) * step
        col = palette[i % len(palette)]
        wdraw.pieslice(
            [cx - rad, cy - rad, cx + rad, cy + rad],
            start=start,
            end=end,
            fill=(col[0], col[1], col[2], 255),
            outline=(22, 22, 25, 255),
            width=3,
        )
        mid = math.radians(start + step / 2)
        tx, ty = cx + math.cos(mid) * (rad * 0.63), cy + math.sin(mid) * (rad * 0.63)
        label = ar(f"{i + 1}.{p.display_name[:8]}")
        fl = get_font(15)
        lb = wdraw.textbbox((0, 0), label, font=fl)
        wdraw.text((tx - (lb[2] - lb[0]) / 2, ty - (lb[3] - lb[1]) / 2), label, fill=(255, 255, 255, 255), font=fl)
    wheel_rot = wheel.rotate(-angle_deg, center=(cx, cy), resample=Image.BICUBIC)
    img = Image.alpha_composite(img, wheel_rot)
    draw = ImageDraw.Draw(img)
    draw.ellipse([cx - rad - 5, cy - rad - 5, cx + rad + 5, cy + rad + 5], outline=(240, 165, 70, 255), width=5)
    draw.ellipse([cx - 32, cy - 32, cx + 32, cy + 32], fill=(22, 22, 25, 255), outline=(240, 165, 70, 255), width=4)
    pointer = [(cx, cy - rad + 18), (cx - 20, cy - rad - 24), (cx + 20, cy - rad - 24)]
    draw.polygon(pointer, fill=(255, 75, 75, 255), outline=(255, 255, 255, 255))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


# ---------------- Games Views & Colors ----------------

class ScoreBadgeView(discord.ui.View):
    def __init__(self, new_total, delta=1):
        super().__init__(timeout=None)
        btn = discord.ui.Button(
            label=f"{new_total} (+{delta}) | {new_total} (+{delta})",
            style=discord.ButtonStyle.secondary,
            emoji=discord.PartialEmoji.from_str(EMOJI_COIN),
            disabled=True,
        )
        self.add_item(btn)


class LobbyView(discord.ui.View):
    def __init__(self, mode, host, guild):
        super().__init__(timeout=60)
        self.mode = mode
        self.host = host
        self.guild = guild
        self.players = [host]
        self.started = False
        self.cancelled = False
        self.message = None
        self.remaining = 60

    def build_embed(self, status_text=None):
        title = "🎡 لوبي الروليت" if self.mode == "roulette" else "💀 لوبي عجلة الموت"
        joined = "\n".join(f"{i + 1}. {p.mention}" for i, p in enumerate(self.players)) or "لا يوجد"
        desc = status_text or (
            f"المنشئ: {self.host.mention}\n"
            f"الوقت المتبقي: **{self.remaining} ثانية** (يُلغى تلقائياً إذا لم يبدأ خلال دقيقة)"
        )
        emb = discord.Embed(title=title, description=desc, color=0xD9772D)
        emb.add_field(name=f"✅ المنضمين ({len(self.players)}/12)", value=joined, inline=False)
        return emb

    async def countdown_loop(self):
        while self.remaining > 0 and not self.started and not self.cancelled:
            await asyncio.sleep(10)
            if self.started or self.cancelled:
                return
            self.remaining = max(0, self.remaining - 10)
            if self.message:
                try:
                    await self.message.edit(embed=self.build_embed(), view=self)
                except Exception:
                    pass
        if not self.started and not self.cancelled:
            self.cancelled = True
            for child in self.children:
                child.disabled = True
            if self.message:
                try:
                    await self.message.edit(
                        embed=self.build_embed("⛔ انتهى الوقت (60 ثانية) ولم تبدأ اللعبة — تم الإلغاء."),
                        view=self,
                    )
                except Exception:
                    pass

    @discord.ui.button(label="انضم", style=discord.ButtonStyle.success, emoji="🪑")
    async def join_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.started or self.cancelled:
            await interaction.response.send_message("اللوبي مغلق.", ephemeral=True)
            return
        if any(p.id == interaction.user.id for p in self.players):
            await interaction.response.send_message("أنت منضم بالفعل.", ephemeral=True)
            return
        if len(self.players) >= 12:
            await interaction.response.send_message("اللوبي ممتلئ (12 لاعب).", ephemeral=True)
            return
        self.players.append(interaction.user)
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="ابدأ الجولة", style=discord.ButtonStyle.primary, emoji="🎡")
    async def start_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.host.id:
            await interaction.response.send_message("فقط منشئ اللوبي يمكنه البدء.", ephemeral=True)
            return
        if len(self.players) < 2:
            await interaction.response.send_message("نحتاج لاعبين على الأقل للبدء.", ephemeral=True)
            return
        self.started = True
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(embed=self.build_embed("🚀 بدأت الجولة!"), view=self)
        asyncio.create_task(run_wheel_game(interaction.channel, self.mode, self.players[:]))


class KickSelectView(discord.ui.View):
    def __init__(self, picker, alive, on_decide):
        super().__init__(timeout=30)
        self.picker = picker
        self.alive = alive
        self.on_decide = on_decide
        options = [
            discord.SelectOption(label=f"#{i + 1} {p.display_name[:25]}", value=str(p.id))
            for i, p in enumerate(alive)
            if p.id != picker.id
        ][:25]
        if options:
            sel = discord.ui.Select(placeholder="اختر لاعباً لإقصائه خلال 30 ثانية...", options=options)
            sel.callback = self.pick_callback
            self.add_item(sel)

    async def pick_callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.picker.id:
            await interaction.response.send_message("هذا الدور ليس دورك.", ephemeral=True)
            return
        target_id = int(interaction.data["values"][0])
        target = next((p for p in self.alive if p.id == target_id), None)
        await interaction.response.defer()
        await self.on_decide("kick", target)

    @discord.ui.button(label="انسحب", style=discord.ButtonStyle.danger)
    async def quit_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.picker.id:
            await interaction.response.send_message("هذا الدور ليس دورك.", ephemeral=True)
            return
        await interaction.response.defer()
        await self.on_decide("quit", self.picker)


class BoxView(discord.ui.View):
    def __init__(self, player, traps, on_pick):
        super().__init__(timeout=30)
        self.player = player
        self.traps = set(traps)
        self.on_pick = on_pick
        for idx in range(6):
            btn = discord.ui.Button(label=f"صندوق {idx + 1}", style=discord.ButtonStyle.secondary)
            btn.callback = self.make_cb(idx)
            self.add_item(btn)

    def make_cb(self, idx):
        async def cb(interaction: discord.Interaction):
            if interaction.user.id != self.player.id:
                await interaction.response.send_message("هذا الصندوق ليس لك.", ephemeral=True)
                return
            await interaction.response.defer()
            await self.on_pick(idx in self.traps)
        return cb


async def run_wheel_game(channel, mode, alive):
    round_num = 1
    while len(alive) > 1:
        chosen = random.choice(alive)
        idx = alive.index(chosen)
        step = 360.0 / len(alive)
        target_angle = (idx * step + step / 2 - 270) % 360
        spin_angle = target_angle + random.choice([720, 1080])
        wheel_img = create_wheel_image(alive, spin_angle, title="روليت" if mode == "roulette" else "عجلة الموت")
        await channel.send(
            content=f"**الجولة {round_num}** — وقفت العجلة على {chosen.mention}",
            file=discord.File(wheel_img, filename="wheel.png"),
        )
        event = asyncio.Event()
        result = {"action": "timeout", "target": chosen}

        if mode == "roulette":
            async def on_decide(action, target):
                result["action"] = action
                result["target"] = target
                event.set()

            view = KickSelectView(chosen, alive, on_decide)
            msg = await channel.send(
                f"{chosen.mention} لديك **30 ثانية** لاختيار لاعب لطرده أو الضغط على **انسحب**.",
                view=view,
            )
            try:
                await asyncio.wait_for(event.wait(), timeout=30.0)
            except asyncio.TimeoutError:
                result["action"] = "timeout"
                result["target"] = chosen
            for c in view.children:
                c.disabled = True
            await msg.edit(view=view)

            victim = result["target"]
            if result["action"] == "quit":
                await channel.send(f"انسحب {victim.mention} من المباراة.")
            elif result["action"] == "timeout":
                await channel.send(f"انتهى الوقت! تم إقصاء {victim.mention} تلقائياً.")
            else:
                await channel.send(f"تم إقصاء {victim.mention} بقرار {chosen.mention}.")
            if victim in alive:
                alive.remove(victim)
        else:
            traps = random.sample(range(6), k=2)

            async def on_pick(is_trap):
                result["action"] = "trap" if is_trap else "safe"
                event.set()

            view = BoxView(chosen, traps, on_pick)
            msg = await channel.send(f"{chosen.mention} اختر أحد الصناديق الستة خلال 30 ثانية!", view=view)
            try:
                await asyncio.wait_for(event.wait(), timeout=30.0)
            except asyncio.TimeoutError:
                result["action"] = "trap"
            for c in view.children:
                c.disabled = True
            await msg.edit(view=view)

            if result["action"] == "safe":
                await channel.send(f"نجا {chosen.mention}! الصندوق كان آمناً.")
            else:
                await channel.send(f"فخ! تم إقصاء {chosen.mention}.")
                alive.remove(chosen)

        round_num += 1
        await asyncio.sleep(2)

    winner = alive[0]
    total, _ = add_point(channel.guild.id, winner.id, 3, category="group")
    await channel.send(f"فاز {winner.mention} باللقب وحصل على **+3** نقاط (المجموع: {total})!")


class XOView(discord.ui.View):
    def __init__(self, p1, p2):
        super().__init__(timeout=120)
        self.players = [p1, p2]
        self.turn = 0
        self.board = [None] * 9
        for i in range(9):
            btn = discord.ui.Button(label="·", style=discord.ButtonStyle.secondary, row=i // 3)
            btn.callback = self.make_cb(i)
            self.add_item(btn)

    def check_winner(self):
        wins = [
            (0, 1, 2), (3, 4, 5), (6, 7, 8),
            (0, 3, 6), (1, 4, 7), (2, 5, 8),
            (0, 4, 8), (2, 4, 6),
        ]
        for a, b, c in wins:
            if self.board[a] and self.board[a] == self.board[b] == self.board[c]:
                return self.board[a]
        return "DRAW" if all(self.board) else None

    def make_cb(self, idx):
        async def cb(interaction: discord.Interaction):
            current = self.players[self.turn]
            if interaction.user.id != current.id:
                await interaction.response.send_message("ليس دورك.", ephemeral=True)
                return
            if self.board[idx] is not None:
                await interaction.response.send_message("المربع مشغول.", ephemeral=True)
                return
            mark = "X" if self.turn == 0 else "O"
            self.board[idx] = mark
            btn = self.children[idx]
            btn.label = mark
            btn.disabled = True
            btn.style = discord.ButtonStyle.danger if mark == "X" else discord.ButtonStyle.primary
            res = self.check_winner()
            if res:
                for c in self.children:
                    c.disabled = True
                if res == "DRAW":
                    txt = "تعادل!"
                else:
                    winner = self.players[0] if res == "X" else self.players[1]
                    total, _ = add_point(interaction.guild.id, winner.id, 2, category="group")
                    txt = f"فاز {winner.mention} وحصل على **+2** نقطة (المجموع: {total})!"
                await interaction.response.edit_message(content=txt, view=self)
            else:
                self.turn = 1 - self.turn
                await interaction.response.edit_message(content=f"الدور على {self.players[self.turn].mention}", view=self)
        return cb


class XOInviteView(discord.ui.View):
    def __init__(self, challenger, opponent):
        super().__init__(timeout=60)
        self.challenger = challenger
        self.opponent = opponent
        self.resolved = False
        self.message = None

    @discord.ui.button(label="قبول", style=discord.ButtonStyle.success)
    async def accept_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.opponent.id:
            await interaction.response.send_message("هذه الدعوة موجهة لخصمك فقط.", ephemeral=True)
            return
        self.resolved = True
        await interaction.response.edit_message(
            content=f"تحدي XO بين {self.challenger.mention} و {self.opponent.mention} — الدور على {self.challenger.mention}",
            view=XOView(self.challenger, self.opponent),
        )

    @discord.ui.button(label="رفض", style=discord.ButtonStyle.danger)
    async def decline_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.opponent.id:
            await interaction.response.send_message("هذه الدعوة موجهة لخصمك فقط.", ephemeral=True)
            return
        self.resolved = True
        for c in self.children:
            c.disabled = True
        await interaction.response.edit_message(content=f"⛔ رفض {self.opponent.mention} تحدي XO.", view=self)

    async def on_timeout(self):
        if not self.resolved and self.message:
            for c in self.children:
                c.disabled = True
            try:
                await self.message.edit(content="⛔ انتهى وقت الدعوة (60 ثانية) ولم يقبل الخصم — تم الإلغاء.", view=self)
            except Exception:
                pass


COLORS = [
    ("1", "#141414"), ("2", "#525252"), ("3", "#9E9E9E"), ("4", "#F4A4B8"), ("5", "#B388B8"),
    ("6", "#9E3B6E"), ("7", "#8A1CE8"), ("8", "#C81D25"), ("9", "#D95D39"), ("10", "#F7E733"),
    ("11", "#E5B822"), ("12", "#4EB869"), ("13", "#1C7C7D"), ("14", "#47555E"), ("15", "#192638"),
    ("16", "#232547"), ("17", "#67E8F9"), ("18", "#99F6E4"), ("19", "#FFFFFF"), ("20", "#D1D5DB"),
    ("21", "#FEF08A"), ("22", "#FDBA74"), ("23", "#9A6B56"), ("24", "#8C3B2B"), ("25", "#EA580C"),
    ("26", "#84CC16"), ("27", "#22C55E"), ("28", "#0F5132"), ("29", "#A21CAF"), ("30", "#F472B6"),
]


def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def generate_palette_image():
    W, H = 900, 340
    base = Image.new("RGBA", (W, H), (34, 34, 38, 255))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    for idx, (_, hc) in enumerate(COLORS):
        cx, cy = 65 + (idx % 10) * 85, 65 + (idx // 10) * 100
        rgb = hex_to_rgb(hc)
        gdraw.ellipse([cx - 33, cy - 33, cx + 33, cy + 33], fill=(rgb[0], rgb[1], rgb[2], 180))
    base = Image.alpha_composite(base, glow.filter(ImageFilter.GaussianBlur(radius=9)))
    draw = ImageDraw.Draw(base)
    font = get_font(20)
    for idx, (num, hc) in enumerate(COLORS):
        cx, cy = 65 + (idx % 10) * 85, 65 + (idx // 10) * 100
        rgb = hex_to_rgb(hc)
        draw.ellipse([cx - 27, cy - 27, cx + 27, cy + 27], fill=rgb)
        brightness = (rgb[0] * 299 + rgb[1] * 587 + rgb[2] * 114) / 1000
        fg = (20, 20, 20) if brightness > 145 else (255, 255, 255)
        bb = draw.textbbox((0, 0), num, font=font)
        draw.text((cx - (bb[2] - bb[0]) / 2, cy - (bb[3] - bb[1]) / 2 - 2), num, fill=fg, font=font)
    buf = io.BytesIO()
    base.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


class ColorSelect(discord.ui.Select):
    def __init__(self, s, e):
        opts = [discord.SelectOption(label=f"لون رقم {n}", value=f"Color {n}") for n, _ in COLORS[s - 1 : e]]
        super().__init__(placeholder=f"اختر ({s} - {e})...", options=opts)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        role = discord.utils.get(interaction.guild.roles, name=self.values[0])
        if not role:
            await interaction.followup.send("شغّل `/setup_colors` أولاً.", ephemeral=True)
            return
        names = {f"Color {n}" for n, _ in COLORS}
        old = [r for r in interaction.user.roles if r.name in names]
        if old:
            await interaction.user.remove_roles(*old)
        await interaction.user.add_roles(role)
        await interaction.followup.send(f"تم تغيير لونك إلى **{self.values[0]}**.", ephemeral=True)


class PickerView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
        self.add_item(ColorSelect(1, 15))
        self.add_item(ColorSelect(16, 30))


class MainColorView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="اختر", style=discord.ButtonStyle.secondary, custom_id="choose_color_btn")
    async def choose_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("اختر رقم اللون:", view=PickerView(), ephemeral=True)

    @discord.ui.button(label="حذف", style=discord.ButtonStyle.secondary, custom_id="remove_color_btn")
    async def remove_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        names = {f"Color {n}" for n, _ in COLORS}
        old = [r for r in interaction.user.roles if r.name in names]
        if old:
            await interaction.user.remove_roles(*old)
            await interaction.followup.send("تم حذف لونك.", ephemeral=True)
        else:
            await interaction.followup.send("لا يوجد لون حالياً.", ephemeral=True)


# ---------------- Bot Setup ----------------

class MainBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.guilds = True
        intents.members = True
        intents.presences = True
        intents.message_content = True
        intents.moderation = True
        super().__init__(command_prefix=PREFIX, intents=intents, help_command=None)
        self.active_games = set()
        self.jail_tasks = {}

    async def setup_hook(self):
        self.add_view(MainColorView())
        try:
            synced = await self.tree.sync()
            print(f"Synced {len(synced)} slash commands.")
        except Exception as e:
            print(f"Sync error: {e}")


bot = MainBot()


# ---------------- System Helpers ----------------

def has_staff_permission(member: discord.Member, action: str) -> bool:
    if member.guild_permissions.administrator:
        return True
    allowed_ids = set(config["staff_roles"].get(action, []))
    if not allowed_ids:
        return False
    return any(r.id in allowed_ids for r in member.roles)


async def mark_ok(message: discord.Message) -> None:
    try:
        await message.add_reaction("✅")
    except discord.HTTPException:
        pass


async def mark_fail(message: discord.Message) -> None:
    try:
        await message.add_reaction("❌")
    except discord.HTTPException:
        pass


async def send_log(guild: discord.Guild, log_type: str, embed: discord.Embed) -> None:
    channel_id = config["logs"].get(log_type)
    if not channel_id:
        return
    channel = guild.get_channel(channel_id)
    if isinstance(channel, discord.TextChannel):
        embed.timestamp = datetime.now(timezone.utc)
        try:
            await channel.send(embed=embed)
        except discord.HTTPException:
            pass


def parse_duration(raw: Optional[str]) -> tuple[Optional[timedelta], str]:
    if not raw:
        return None, "نهائي"
    txt = raw.strip().lower()
    if txt in {"perm", "permanent", "forever", "نهائي", "مؤبد", "0"}:
        return None, "نهائي"
    m = re.fullmatch(r"(\d+)\s*([smhdw]|ث|ثانية|د|دقيقة|س|ساعة|ي|يوم|أسبوع)?", txt)
    if not m:
        return None, "نهائي"
    val = int(m.group(1))
    unit = m.group(2) or "m"
    if val <= 0:
        return None, "نهائي"
    if unit in {"s", "ث", "ثانية"}:
        td = timedelta(seconds=val)
        label = f"{val} ثانية"
    elif unit in {"d", "ي", "يوم"}:
        td = timedelta(days=val)
        label = f"{val} يوم"
    elif unit in {"w", "أسبوع"}:
        td = timedelta(weeks=val)
        label = f"{val} أسبوع"
    elif unit in {"h", "س", "ساعة"}:
        td = timedelta(hours=val)
        label = f"{val} ساعة"
    else:
        td = timedelta(minutes=val)
        label = f"{val} دقيقة"
    return td, label


async def resolve_member(ctx: commands.Context, raw: Optional[str]) -> Optional[discord.Member]:
    if ctx.message.reference and ctx.message.reference.message_id:
        try:
            ref_msg = ctx.message.reference.resolved
            if not isinstance(ref_msg, discord.Message):
                ref_msg = await ctx.channel.fetch_message(ctx.message.reference.message_id)
            if isinstance(ref_msg.author, discord.Member):
                return ref_msg.author
        except discord.HTTPException:
            pass

    if not raw:
        return None

    converter = commands.MemberConverter()
    try:
        return await converter.convert(ctx, raw)
    except commands.BadArgument:
        digits = "".join(ch for ch in raw if ch.isdigit())
        if digits:
            return ctx.guild.get_member(int(digits))
        return None


async def resolve_user_id(ctx: commands.Context, raw: Optional[str]) -> Optional[int]:
    member = await resolve_member(ctx, raw)
    if member:
        return member.id
    if raw:
        digits = "".join(ch for ch in raw if ch.isdigit())
        if digits:
            return int(digits)
    return None


async def get_or_create_jail_role(guild: discord.Guild) -> Optional[discord.Role]:
    role = discord.utils.get(guild.roles, name=JAIL_ROLE_NAME)
    if role:
        return role
    try:
        role = await guild.create_role(name=JAIL_ROLE_NAME, reason="Auto-created jail role")
        return role
    except discord.Forbidden:
        return None


async def unjail_member(
    guild: discord.Guild,
    user_id: int,
    moderator_text: str = "انتهاء المدة / النظام",
    reason: str = "Unjailed",
) -> bool:
    gid, uid = str(guild.id), str(user_id)
    key = (guild.id, user_id)
    task = bot.jail_tasks.pop(key, None)
    if task and not task.done():
        task.cancel()

    member = guild.get_member(user_id)
    jail_role = discord.utils.get(guild.roles, name=JAIL_ROLE_NAME)
    saved_ids = prison_data.get(gid, {}).pop(uid, [])
    save_prison(prison_data)

    if not member:
        return False

    restore_roles = [
        guild.get_role(rid)
        for rid in saved_ids
        if guild.get_role(rid)
        and guild.get_role(rid) < guild.me.top_role
        and not guild.get_role(rid).managed
    ]
    try:
        if jail_role and jail_role in member.roles:
            await member.remove_roles(jail_role, reason=reason)
        if restore_roles:
            await member.add_roles(*restore_roles, reason=reason)
    except discord.HTTPException:
        return False

    embed = discord.Embed(title="🔓 فك سجن (Unjail)", color=discord.Color.green())
    embed.add_field(name="العضو", value=f"{member.mention} (`{member.id}`)", inline=False)
    embed.add_field(name="بواسطة", value=moderator_text, inline=True)
    embed.add_field(name="السبب", value=reason, inline=True)
    await send_log(guild, "jails", embed)
    return True


async def schedule_unjail(guild: discord.Guild, user_id: int, delay: timedelta) -> None:
    key = (guild.id, user_id)
    old = bot.jail_tasks.pop(key, None)
    if old and not old.done():
        old.cancel()

    async def _runner():
        try:
            await asyncio.sleep(delay.total_seconds())
            await unjail_member(
                guild,
                user_id,
                moderator_text="انتهاء مدة السجن تلقائياً",
                reason="Jail duration expired",
            )
        except asyncio.CancelledError:
            pass

    bot.jail_tasks[key] = asyncio.create_task(_runner())


# ---------------- Events & Logging ----------------

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")


@bot.event
async def on_message_delete(message: discord.Message):
    if not message.guild or message.author.bot:
        return
    embed = discord.Embed(
        title="🗑️ حذف رسالة",
        color=discord.Color.orange(),
        description=message.content[:1500] if message.content else "*بدون نص (قد تحتوي على مرفقات)*",
    )
    embed.add_field(name="الكاتب", value=f"{message.author.mention} (`{message.author.id}`)", inline=True)
    embed.add_field(name="الروم", value=message.channel.mention, inline=True)
    await send_log(message.guild, "messages", embed)


@bot.event
async def on_message_edit(before: discord.Message, after: discord.Message):
    if not before.guild or before.author.bot or before.content == after.content:
        return
    embed = discord.Embed(title="✏️ تعديل رسالة", color=discord.Color.blurple())
    embed.add_field(name="الكاتب", value=f"{before.author.mention} (`{before.author.id}`)", inline=False)
    embed.add_field(name="قبل", value=(before.content or "*فارغ*")[:1000], inline=False)
    embed.add_field(name="بعد", value=(after.content or "*فارغ*")[:1000], inline=False)
    embed.add_field(name="الروم", value=before.channel.mention, inline=True)
    await send_log(before.guild, "messages", embed)


@bot.event
async def on_member_ban(guild: discord.Guild, user: discord.User):
    reason = "غير محدد"
    moderator = "غير معروف"
    try:
        async for entry in guild.audit_logs(limit=1, action=discord.AuditLogAction.ban):
            if entry.target and entry.target.id == user.id:
                moderator = f"{entry.user.mention} (`{entry.user.id}`)" if entry.user else "غير معروف"
                reason = entry.reason or reason
                break
    except discord.Forbidden:
        pass

    embed = discord.Embed(title="🔨 حظر عضو (Ban)", color=discord.Color.red())
    embed.add_field(name="العضو", value=f"{user} (`{user.id}`)", inline=False)
    embed.add_field(name="بواسطة", value=moderator, inline=True)
    embed.add_field(name="السبب", value=reason, inline=True)
    await send_log(guild, "bans", embed)


@bot.event
async def on_member_unban(guild: discord.Guild, user: discord.User):
    embed = discord.Embed(title="🕊️ فك حظر (Unban)", color=discord.Color.green())
    embed.add_field(name="العضو", value=f"{user} (`{user.id}`)", inline=False)
    await send_log(guild, "bans", embed)


@bot.event
async def on_member_join(member: discord.Member):
    embed = discord.Embed(title="📥 دخول عضو", color=discord.Color.green())
    embed.add_field(name="العضو", value=f"{member.mention} (`{member.id}`)", inline=False)
    await send_log(member.guild, "members", embed)


@bot.event
async def on_member_remove(member: discord.Member):
    guild = member.guild
    kicked = False
    try:
        async for entry in guild.audit_logs(limit=3, action=discord.AuditLogAction.kick):
            if entry.target and entry.target.id == member.id:
                delta = (datetime.now(timezone.utc) - entry.created_at).total_seconds()
                if delta < 10:
                    kicked = True
                    mod = f"{entry.user.mention} (`{entry.user.id}`)" if entry.user else "غير معروف"
                    embed = discord.Embed(title="👢 طرد عضو (Kick)", color=discord.Color.dark_orange())
                    embed.add_field(name="العضو", value=f"{member} (`{member.id}`)", inline=False)
                    embed.add_field(name="بواسطة", value=mod, inline=True)
                    embed.add_field(name="السبب", value=entry.reason or "غير محدد", inline=True)
                    await send_log(guild, "kicks", embed)
                break
    except discord.Forbidden:
        pass

    if not kicked:
        embed = discord.Embed(title="📤 خروج عضو", color=discord.Color.light_grey())
        embed.add_field(name="العضو", value=f"{member} (`{member.id}`)", inline=False)
        await send_log(guild, "members", embed)


@bot.event
async def on_member_update(before: discord.Member, after: discord.Member):
    guild = after.guild
    if before.timed_out_until != after.timed_out_until:
        if after.timed_out_until and after.timed_out_until > datetime.now(timezone.utc):
            embed = discord.Embed(title="🔇 لوق تايم أوت", color=discord.Color.orange())
            embed.add_field(name="العضو", value=f"{after.mention} (`{after.id}`)", inline=False)
            embed.add_field(name="ينتهي", value=discord.utils.format_dt(after.timed_out_until, style="R"), inline=True)
            await send_log(guild, "timeouts", embed)
        elif before.timed_out_until:
            embed = discord.Embed(title="🔊 لوق فك تايم أوت", color=discord.Color.green())
            embed.add_field(name="العضو", value=f"{after.mention} (`{after.id}`)", inline=False)
            await send_log(guild, "timeouts", embed)

    if before.roles != after.roles:
        added = [r.mention for r in after.roles if r not in before.roles]
        removed = [r.mention for r in before.roles if r not in after.roles]
        if added or removed:
            embed = discord.Embed(title="🎭 تحديث رتب عضو", color=discord.Color.teal())
            embed.add_field(name="العضو", value=f"{after.mention} (`{after.id}`)", inline=False)
            if added:
                embed.add_field(name="أُضيفت", value=", ".join(added), inline=True)
            if removed:
                embed.add_field(name="أُزيلت", value=", ".join(removed), inline=True)
            await send_log(guild, "members", embed)


@bot.event
async def on_guild_channel_create(channel: discord.abc.GuildChannel):
    embed = discord.Embed(title="📁 إنشاء روم", color=discord.Color.green())
    embed.add_field(name="الاسم", value=f"{channel.mention} (`{channel.id}`)", inline=True)
    embed.add_field(name="النوع", value=str(channel.type), inline=True)
    await send_log(channel.guild, "channels", embed)


@bot.event
async def on_guild_channel_delete(channel: discord.abc.GuildChannel):
    embed = discord.Embed(title="🗑️ حذف روم", color=discord.Color.dark_red())
    embed.add_field(name="الاسم", value=f"`{channel.name}` (`{channel.id}`)", inline=True)
    embed.add_field(name="النوع", value=str(channel.type), inline=True)
    await send_log(channel.guild, "channels", embed)


@bot.event
async def on_guild_role_create(role: discord.Role):
    embed = discord.Embed(title="🏷️ إنشاء رتبة", color=discord.Color.teal())
    embed.add_field(name="الرتبة", value=f"{role.mention} (`{role.id}`)", inline=True)
    await send_log(role.guild, "roles", embed)


@bot.event
async def on_guild_role_delete(role: discord.Role):
    embed = discord.Embed(title="❌ حذف رتبة", color=discord.Color.dark_grey())
    embed.add_field(name="الاسم", value=f"`{role.name}` (`{role.id}`)", inline=True)
    await send_log(role.guild, "roles", embed)


# ---------------- Prefix Moderation Commands ----------------

@bot.command(name="قفل")
async def lock_cmd(ctx: commands.Context, channel: Optional[discord.TextChannel] = None):
    if not has_staff_permission(ctx.author, "lock"):
        return await mark_fail(ctx.message)
    target = channel or ctx.channel
    overwrite = target.overwrites_for(ctx.guild.default_role)
    overwrite.send_messages = False
    try:
        await target.set_permissions(ctx.guild.default_role, overwrite=overwrite, reason=f"Locked by {ctx.author}")
        await mark_ok(ctx.message)
    except discord.Forbidden:
        await mark_fail(ctx.message)


@bot.command(name="افتح")
async def unlock_cmd(ctx: commands.Context, channel: Optional[discord.TextChannel] = None):
    if not has_staff_permission(ctx.author, "unlock"):
        return await mark_fail(ctx.message)
    target = channel or ctx.channel
    overwrite = target.overwrites_for(ctx.guild.default_role)
    overwrite.send_messages = None
    try:
        await target.set_permissions(ctx.guild.default_role, overwrite=overwrite, reason=f"Unlocked by {ctx.author}")
        await mark_ok(ctx.message)
    except discord.Forbidden:
        await mark_fail(ctx.message)


@bot.command(name="لف")
async def ban_cmd(ctx: commands.Context, target_or_reason: Optional[str] = None, *, reason: Optional[str] = None):
    if not has_staff_permission(ctx.author, "ban"):
        return await mark_fail(ctx.message)

    is_reply = bool(ctx.message.reference and ctx.message.reference.message_id)
    user_id = await resolve_user_id(ctx, None if is_reply else target_or_reason)
    final_reason = (
        (" ".join(p for p in [target_or_reason, reason] if p) if is_reply else reason)
        or f"Banned by {ctx.author}"
    )

    if not user_id:
        return await mark_fail(ctx.message)

    member = ctx.guild.get_member(user_id)
    if member and member.top_role >= ctx.guild.me.top_role:
        return await mark_fail(ctx.message)

    try:
        await ctx.guild.ban(discord.Object(id=user_id), reason=final_reason[:500], delete_message_days=7)
        await mark_ok(ctx.message)
    except discord.HTTPException:
        await mark_fail(ctx.message)


@bot.command(name="طرد")
async def kick_cmd(ctx: commands.Context, target_or_reason: Optional[str] = None, *, reason: Optional[str] = None):
    if not has_staff_permission(ctx.author, "kick"):
        return await mark_fail(ctx.message)

    member = await resolve_member(ctx, target_or_reason)
    if not member or member.top_role >= ctx.guild.me.top_role:
        return await mark_fail(ctx.message)

    final_reason = reason or f"Kicked by {ctx.author}"
    try:
        await member.kick(reason=final_reason[:500])
        await mark_ok(ctx.message)
    except discord.HTTPException:
        await mark_fail(ctx.message)


@bot.command(name="رول")
async def role_cmd(ctx: commands.Context, member_arg: Optional[str] = None, role: Optional[discord.Role] = None):
    if not has_staff_permission(ctx.author, "role"):
        return await mark_fail(ctx.message)

    member = await resolve_member(ctx, member_arg)
    if not member or not role or role >= ctx.guild.me.top_role:
        return await mark_fail(ctx.message)

    try:
        if role in member.roles:
            await member.remove_roles(role, reason=f"Role toggled by {ctx.author}")
        else:
            await member.add_roles(role, reason=f"Role toggled by {ctx.author}")
        await mark_ok(ctx.message)
    except discord.HTTPException:
        await mark_fail(ctx.message)


@bot.command(name="تايم", aliases=["اص"])
async def timeout_cmd(
    ctx: commands.Context,
    member_arg: Optional[str] = None,
    duration_or_reason: Optional[str] = None,
    *,
    reason: Optional[str] = None,
):
    if not has_staff_permission(ctx.author, "timeout"):
        return await mark_fail(ctx.message)

    is_reply = bool(ctx.message.reference and ctx.message.reference.message_id)
    member = await resolve_member(ctx, None if is_reply else member_arg)
    if not member or member.top_role >= ctx.guild.me.top_role:
        return await mark_fail(ctx.message)

    raw_dur = member_arg if is_reply else duration_or_reason
    td, label = parse_duration(raw_dur)
    if td is None:
        td = timedelta(days=MAX_DISCORD_TIMEOUT_DAYS)
        label = "نهائي (28 يوم - أقصى حد)"
        final_reason = (" ".join(p for p in [raw_dur, reason] if p) if raw_dur else reason) or f"Timeout by {ctx.author}"
    else:
        if td > timedelta(days=MAX_DISCORD_TIMEOUT_DAYS):
            td = timedelta(days=MAX_DISCORD_TIMEOUT_DAYS)
            label = f"{label} (مقيد بـ 28 يوم)"
        final_reason = reason or f"Timeout by {ctx.author}"

    try:
        await member.timeout(td, reason=final_reason[:500])
        await mark_ok(ctx.message)
        embed = discord.Embed(title="🔇 تايم أوت", color=discord.Color.orange())
        embed.add_field(name="العضو", value=f"{member.mention} (`{member.id}`)", inline=False)
        embed.add_field(name="بواسطة", value=f"{ctx.author.mention} (`{ctx.author.id}`)", inline=True)
        embed.add_field(name="المدة", value=label, inline=True)
        embed.add_field(name="السبب", value=final_reason, inline=False)
        await send_log(ctx.guild, "timeouts", embed)
    except discord.HTTPException:
        await mark_fail(ctx.message)


@bot.command(name="تكلم", aliases=["انبح", "لاتايم"])
async def untimeout_cmd(ctx: commands.Context, member_arg: Optional[str] = None, *, reason: Optional[str] = None):
    if not has_staff_permission(ctx.author, "timeout"):
        return await mark_fail(ctx.message)

    member = await resolve_member(ctx, member_arg)
    if not member or member.top_role >= ctx.guild.me.top_role:
        return await mark_fail(ctx.message)

    final_reason = reason or f"Timeout removed by {ctx.author}"
    try:
        await member.timeout(None, reason=final_reason[:500])
        await mark_ok(ctx.message)
        embed = discord.Embed(title="🔊 فك تايم أوت", color=discord.Color.green())
        embed.add_field(name="العضو", value=f"{member.mention} (`{member.id}`)", inline=False)
        embed.add_field(name="بواسطة", value=f"{ctx.author.mention} (`{ctx.author.id}`)", inline=True)
        embed.add_field(name="السبب", value=final_reason, inline=True)
        await send_log(ctx.guild, "timeouts", embed)
    except discord.HTTPException:
        await mark_fail(ctx.message)


@bot.command(name="سجن")
async def jail_cmd(
    ctx: commands.Context,
    member_arg: Optional[str] = None,
    duration_or_reason: Optional[str] = None,
    *,
    reason: Optional[str] = None,
):
    if not has_staff_permission(ctx.author, "jail"):
        return await mark_fail(ctx.message)

    is_reply = bool(ctx.message.reference and ctx.message.reference.message_id)
    member = await resolve_member(ctx, None if is_reply else member_arg)
    if not member or member.top_role >= ctx.guild.me.top_role:
        return await mark_fail(ctx.message)

    jail_role = await get_or_create_jail_role(ctx.guild)
    if not jail_role or jail_role >= ctx.guild.me.top_role:
        return await mark_fail(ctx.message)

    raw_dur = member_arg if is_reply else duration_or_reason
    td, label = parse_duration(raw_dur)
    if raw_dur and re.fullmatch(r"\d+\s*([smhdw]|ث|ثانية|د|دقيقة|س|ساعة|ي|يوم|أسبوع)?", raw_dur.strip().lower()):
        final_reason = reason or f"Jailed by {ctx.author}"
    else:
        td, label = None, "نهائي"
        final_reason = (" ".join(p for p in [raw_dur, reason] if p) if raw_dur else reason) or f"Jailed by {ctx.author}"

    removable_roles = [
        r
        for r in member.roles
        if r != ctx.guild.default_role and r != jail_role and r < ctx.guild.me.top_role and not r.managed
    ]

    gid, uid = str(ctx.guild.id), str(member.id)
    prison_data.setdefault(gid, {})
    if uid not in prison_data[gid]:
        prison_data[gid][uid] = [r.id for r in removable_roles]
        save_prison(prison_data)

    try:
        if removable_roles:
            await member.remove_roles(*removable_roles, reason=f"Jailed by {ctx.author}")
        await member.add_roles(jail_role, reason=final_reason[:500])
        await mark_ok(ctx.message)

        if td is not None:
            await schedule_unjail(ctx.guild, member.id, td)

        embed = discord.Embed(title="🔒 سجن عضو", color=discord.Color.dark_red())
        embed.add_field(name="العضو", value=f"{member.mention} (`{member.id}`)", inline=False)
        embed.add_field(name="بواسطة", value=f"{ctx.author.mention} (`{ctx.author.id}`)", inline=True)
        embed.add_field(name="المدة", value=label, inline=True)
        embed.add_field(name="الرتب المسحوبة", value=str(len(removable_roles)), inline=True)
        embed.add_field(name="السبب", value=final_reason, inline=False)
        await send_log(ctx.guild, "jails", embed)
    except discord.HTTPException:
        await mark_fail(ctx.message)


@bot.command(name="فك_سجن", aliases=["افراج", "فكسجن"])
async def unjail_cmd(ctx: commands.Context, member_arg: Optional[str] = None, *, reason: Optional[str] = None):
    if not has_staff_permission(ctx.author, "jail"):
        return await mark_fail(ctx.message)

    member = await resolve_member(ctx, member_arg)
    if not member:
        return await mark_fail(ctx.message)

    ok = await unjail_member(
        ctx.guild,
        member.id,
        moderator_text=f"{ctx.author.mention} (`{ctx.author.id}`)",
        reason=reason or f"Unjailed by {ctx.author}",
    )
    if ok:
        await mark_ok(ctx.message)
    else:
        await mark_fail(ctx.message)


# ---------------- Slash Commands ----------------

@bot.tree.command(name="setup_colors", description="إنشاء رتب الألوان الـ 30 وإرسال اللوحة")
@app_commands.checks.has_permissions(manage_roles=True)
async def setup_colors(interaction: discord.Interaction, channel: discord.TextChannel):
    await interaction.response.defer(ephemeral=True)
    for num, hc in reversed(COLORS):
        name = f"Color {num}"
        if not discord.utils.get(interaction.guild.roles, name=name):
            r, g, b = hex_to_rgb(hc)
            await interaction.guild.create_role(name=name, color=discord.Color.from_rgb(r, g, b))
    await channel.send(file=discord.File(generate_palette_image(), filename="palette.png"), view=MainColorView())
    await interaction.followup.send("تم الإرسال.", ephemeral=True)


@bot.tree.command(name="play", description="بدء لعبة جماعية (روليت / عجلة الموت / XO)")
@app_commands.choices(
    game=[
        app_commands.Choice(name="روليت (عجلة)", value="roulette"),
        app_commands.Choice(name="عجلة الموت", value="deathwheel"),
        app_commands.Choice(name="XO ضد عضو", value="xo"),
    ]
)
async def play_cmd(interaction: discord.Interaction, game: app_commands.Choice[str], opponent: discord.Member = None):
    if game.value == "xo":
        if not opponent or opponent.bot or opponent.id == interaction.user.id:
            await interaction.response.send_message("اختر خصماً حقيقياً مع الأمر.", ephemeral=True)
            return
        inv_view = XOInviteView(interaction.user, opponent)
        await interaction.response.send_message(
            f"📨 دعوة XO من {interaction.user.mention} إلى {opponent.mention} — لديك **60 ثانية** للقبول أو الرفض.",
            view=inv_view,
        )
        inv_view.message = await interaction.original_response()
        return

    view = LobbyView(game.value, interaction.user, interaction.guild)
    await interaction.response.send_message(embed=view.build_embed(), view=view)
    view.message = await interaction.original_response()
    asyncio.create_task(view.countdown_loop())


@bot.tree.command(name="log-all", description="تحديد روم واحد لكل اللوقات دفعة واحدة")
@app_commands.default_permissions(administrator=True)
async def log_all(interaction: discord.Interaction, channel: discord.TextChannel):
    for key in config["logs"]:
        config["logs"][key] = channel.id
    save_config(config)
    await interaction.response.send_message(f"✅ تم تعيين {channel.mention} لجميع اللوقات.", ephemeral=True)


@bot.tree.command(name="log-set", description="تحديد روم لوق معين")
@app_commands.choices(
    log_type=[
        app_commands.Choice(name="الرسائل (حذف/تعديل)", value="messages"),
        app_commands.Choice(name="الباندات", value="bans"),
        app_commands.Choice(name="الطرد", value="kicks"),
        app_commands.Choice(name="التايم أوت", value="timeouts"),
        app_commands.Choice(name="السجن", value="jails"),
        app_commands.Choice(name="الرومات", value="channels"),
        app_commands.Choice(name="الرتب", value="roles"),
        app_commands.Choice(name="الأعضاء والرتب", value="members"),
    ]
)
@app_commands.default_permissions(administrator=True)
async def log_set(interaction: discord.Interaction, log_type: app_commands.Choice[str], channel: discord.TextChannel):
    config["logs"][log_type.value] = channel.id
    save_config(config)
    await interaction.response.send_message(f"✅ تم تعيين لوق **{log_type.name}** إلى {channel.mention}.", ephemeral=True)


@bot.tree.command(name="staff-role", description="إضافة أو إزالة رتبة إدارية لأمر معين")
@app_commands.choices(
    action=[
        app_commands.Choice(name="قفل", value="lock"),
        app_commands.Choice(name="افتح", value="unlock"),
        app_commands.Choice(name="لف (باند)", value="ban"),
        app_commands.Choice(name="طرد", value="kick"),
        app_commands.Choice(name="رول", value="role"),
        app_commands.Choice(name="تايم", value="timeout"),
        app_commands.Choice(name="سجن", value="jail"),
    ]
)
@app_commands.default_permissions(administrator=True)
async def staff_role(interaction: discord.Interaction, action: app_commands.Choice[str], role: discord.Role):
    roles_list = config["staff_roles"][action.value]
    if role.id in roles_list:
        roles_list.remove(role.id)
        status = "تمت إزالة"
    else:
        roles_list.append(role.id)
        status = "تمت إضافة"
    save_config(config)
    await interaction.response.send_message(f"✅ {status} {role.mention} لأمر **-{action.name}**.", ephemeral=True)


@bot.tree.command(name="auto-add", description="إضافة رد تلقائي")
@app_commands.default_permissions(manage_guild=True)
async def auto_add(interaction: discord.Interaction, trigger: str, reply: str):
    config["auto_replies"][trigger.strip().lower()] = reply
    save_config(config)
    await interaction.response.send_message(f"✅ تم حفظ الرد التلقائي للكلمة: `{trigger.strip()}`", ephemeral=True)


@bot.tree.command(name="auto-remove", description="حذف رد تلقائي")
@app_commands.default_permissions(manage_guild=True)
async def auto_remove(interaction: discord.Interaction, trigger: str):
    key = trigger.strip().lower()
    if key in config["auto_replies"]:
        del config["auto_replies"][key]
        save_config(config)
        await interaction.response.send_message(f"✅ تم حذف الرد التلقائي: `{trigger}`", ephemeral=True)
    else:
        await interaction.response.send_message("❌ الكلمة غير موجودة.", ephemeral=True)


@bot.tree.command(name="auto-list", description="عرض جميع الردود التلقائية")
async def auto_list(interaction: discord.Interaction):
    items = config["auto_replies"]
    if not items:
        return await interaction.response.send_message("لا توجد ردود تلقائية حالياً.", ephemeral=True)
    lines = [f"• `{k}` ← {v}" for k, v in list(items.items())[:25]]
    embed = discord.Embed(title="🤖 الردود التلقائية", description="\n".join(lines), color=discord.Color.blurple())
    await interaction.response.send_message(embed=embed, ephemeral=True)


# ---------------- Unified on_message ----------------

@bot.event
async def on_message(message: discord.Message):
    if message.author.bot or not message.guild:
        return

    content = message.content.strip()
    cid = message.channel.id

    async def start_text_round(card_file, answers, timeout=15.0, reveal="", header=None):
        if cid in bot.active_games:
            return
        bot.active_games.add(cid)
        if header:
            await message.channel.send(content=header, file=card_file)
        else:
            await message.channel.send(file=card_file)

        def check(m):
            return (
                m.channel.id == cid
                and not m.author.bot
                and m.content.strip().lower() in [a.lower() for a in answers]
            )

        try:
            win = await bot.wait_for("message", timeout=timeout, check=check)
            total, _ = add_point(message.guild.id, win.author.id, 1, category="solo")
            await win.reply(f"## اجابة صحيحه! , {EMOJI_SPARK}", view=ScoreBadgeView(total, delta=1))
        except asyncio.TimeoutError:
            await message.channel.send(f"### انتهى الوقت! {reveal}")
        finally:
            bot.active_games.discard(cid)

    if content.startswith(PREFIX):
        await bot.process_commands(message)
        return

    if content in ["اسرع", "أسرع"]:
        w = random.choice(FAST_WORDS)
        await start_text_round(discord.File(create_card("اسرع", w, clean_fast=True), "fast.png"), [w], reveal=f"الكلمة: **{w}**")
    elif content in ["اعلام", "أعلام", "خمن الدولة", "خمن الدوله"]:
        code, ans = random.choice(FLAGS_DATA)
        await start_text_round(discord.File(create_flag_card(code), "flag.png"), ans, reveal=f"الدولة: **{ans[0]}**", header="## خمن الدولة")
    elif content == "فكك":
        single_words = [x for x in FAST_WORDS if " " not in x]
        w = random.choice(single_words)
        await start_text_round(discord.File(create_card("فكك", " ".join(list(w))), "split.png"), [w], reveal=f"الكلمة: **{w}**", header="## فكك")
    elif content == "ترتيب":
        digits = random.sample(range(1, 10), 5)
        target = "".join(map(str, sorted(digits)))
        await start_text_round(
            discord.File(create_card("ترتيب", " ".join(map(str, digits))), "sort.png"),
            [target, " ".join(map(str, sorted(digits)))],
            reveal=f"الترتيب: **{target}**",
            header="## ترتيب",
        )
    elif content == "حرف":
        candidates = [x for x in FAST_WORDS if " " not in x and len(x) >= 4]
        w = random.choice(candidates)
        pos = random.randint(1, len(w) - 2)
        masked = w[:pos] + "[_]" + w[pos + 1 :]
        await start_text_round(discord.File(create_card("حرف", masked), "letter.png"), [w[pos], w], reveal=f"الحرف: **{w[pos]}** ({w})", header="## حرف")
    elif content == "ايموجي":
        em = random.choice(EMOJI_POOL)
        await start_text_round(discord.File(create_card("ايموجي", em), "emoji.png"), [em], reveal=f"الإيموجي: {em}", header="## ايموجي")
    elif content in ["خمن", "خمّن"]:
        word, hint = random.choice(GUESS_POOL)
        await start_text_round(discord.File(create_card("تلميح", hint), "guess.png"), [word], timeout=25.0, reveal=f"الكلمة: **{word}**", header="## خمن")
    elif content in ["نقاطي", "نقاط"]:
        records = get_guild_records(message.guild.id)
        card = await create_points_card(message.author, records)
        await message.channel.send(file=discord.File(card, filename="points.png"))
    elif content == "توب":
        records = get_guild_records(message.guild.id)
        if not records:
            await message.channel.send("لا توجد نقاط مسجلة بعد.")
            return
        card = await create_top_card(message.guild, records)
        await message.channel.send(file=discord.File(card, filename="top.png"))
    else:
        reply = config["auto_replies"].get(content.lower())
        if reply:
            try:
                await message.reply(reply, mention_author=False)
            except discord.HTTPException:
                pass


if __name__ == "__main__":
    Thread(target=run_web, daemon=True).start()
    token = os.environ.get("BOT_TOKEN") or os.environ.get("DISCORD_TOKEN")
    if not token:
        print("ERROR: Missing BOT_TOKEN or DISCORD_TOKEN environment variable.", file=sys.stderr)
        sys.exit(1)
    try:
        bot.run(token)
    except Exception as e:
        print(f"FATAL: Bot crashed: {e}", file=sys.stderr)
        sys.exit(1)
