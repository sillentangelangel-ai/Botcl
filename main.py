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
EMOJI_SPARK = "✨"
EMOJI_COIN = "🪙"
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
                data[k].setdefault(sk, json.loads(json.dumps(sv)) if isinstance(sv, (dict, list)) else sv)
    return data


def save_config(data: dict) -> None:
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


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
        _draw_outlined_text(draw, (tx, 34), t_ar, font=ft, fill=(255, 255, 255, 255), outline=(18, 18, 22, 235), width=4)

        pill_x1, pill_y1, pill_x2, pill_y2 = 155, 132, W - 155, 238
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gdraw = ImageDraw.Draw(glow)
        gdraw.rounded_rectangle([pill_x1 - 4, pill_y2 - 22, pill_x2 + 4, pill_y2 + 12], radius=28, fill=(accent[0], accent[1], accent[2], 145))
        img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(radius=14)))
        draw = ImageDraw.Draw(img)

        draw.rounded_rectangle([pill_x1, pill_y1, pill_x2, pill_y2], radius=24, fill=(16, 16, 19, 255), outline=(accent[0], accent[1], accent[2], 255), width=3)

        b_ar = ar(body_text)
        fb = get_font(40)
        bb = draw.textbbox((0, 0), b_ar, font=fb)
        bx = (W - (bb[2] - bb[0])) / 2
        by = pill_y1 + ((pill_y2 - pill_y1) - (bb[3] - bb[1])) / 2 - 4
        draw.text((bx, by), b_ar, fill=(255, 255, 255, 255), font=fb)

        fw = get_font(18)
        wb = draw.textbbox((0, 0), WATERMARK_TEXT, font=fw)
        wm_x = (W - (wb[2] - wb[0])) / 2
        _draw_outlined_text(draw, (wm_x, 272), WATERMARK_TEXT, font=fw, fill=(235, 235, 240, 255), outline=(18, 18, 22, 210), width=2)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        return buf

    W, H = 680, 210
    img = Image.new("RGBA", (W, H), (22, 22, 25, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([32, 28, W - 32, 142], radius=18, fill=(30, 30, 34, 255), outline=(accent[0], accent[1], accent[2], 255), width=3)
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
