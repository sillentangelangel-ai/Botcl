import asyncio
import io
import json
import math
import os
import random
from threading import Thread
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

app = Flask(__name__)


@app.route("/")
def home():
    return "Botcl (Colors & SoloGames) is Online!"


def run_web():
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)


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
        solo = int(raw.get("solo", 0))
        group = int(raw.get("group", 0))
        shop = int(raw.get("shop", 0))
        return {"solo": solo, "group": group, "shop": shop}
    val = int(raw or 0)
    return {"solo": val, "group": 0, "shop": 0}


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


def ar(text: str) -> str:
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


# --- مكتبة كلمات ودول وألغاز موسعة ---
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
        ty = 34
        _draw_outlined_text(
            draw,
            (tx, ty),
            t_ar,
            font=ft,
            fill=(255, 255, 255, 255),
            outline=(18, 18, 22, 235),
            width=4,
        )

        # كبسولة داكنة مع توهج برتقالي سفلي (بخلفية شفافة خارجها)
        pill_x1, pill_y1, pill_x2, pill_y2 = 155, 132, W - 155, 238
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gdraw = ImageDraw.Draw(glow)
        gdraw.rounded_rectangle(
            [pill_x1 - 4, pill_y2 - 22, pill_x2 + 4, pill_y2 + 12],
            radius=28,
            fill=(*accent, 145),
        )
        img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(radius=14)))
        draw = ImageDraw.Draw(img)

        draw.rounded_rectangle(
            [pill_x1, pill_y1, pill_x2, pill_y2],
            radius=24,
            fill=(16, 16, 19, 255),
            outline=(*accent, 255),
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
        wm_x, wm_y = (W - (wb[2] - wb[0])) / 2, 272
        _draw_outlined_text(
            draw,
            (wm_x, wm_y),
            WATERMARK_TEXT,
            font=fw,
            fill=(235, 235, 240, 255),
            outline=(18, 18, 22, 210),
            width=2,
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
        outline=(*accent, 255),
        width=3,
    )
    t_ar = ar(title_text)
    b_ar = ar(body_text)
    ft = get_font(18)
    fb = get_font(34)
    tb = draw.textbbox((0, 0), t_ar, font=ft)
    draw.text(((W - (tb[2] - tb[0])) / 2, 36), t_ar, fill=(*accent, 255), font=ft)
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

    banner = Image.new("RGBA", (W, 175), (42, 34, 48, 255))
    bdraw = ImageDraw.Draw(banner)
    bdraw.rectangle([0, 0, W, 175], fill=(46, 36, 52, 255))
    bdraw.ellipse([W - 260, -90, W + 90, 220], fill=(217, 119, 45, 70))
    img.paste(banner, (0, 0))

    draw.rounded_rectangle(
        [14, 14, W - 14, H - 14],
        radius=26,
        outline=(65, 68, 78, 255),
        width=2,
    )

    cx, rad = W // 2, 58
    cy = 145
    draw.ellipse([cx - rad - 5, cy - rad - 5, cx + rad + 5, cy + rad + 5], fill=(24, 25, 29, 255), outline=(217, 119, 45, 255), width=4)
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

    totals = {
        uid: rec["solo"] + rec["group"] + rec["shop"]
        for uid, rec in guild_records.items()
    }
    sorted_ids = [uid for uid, _ in sorted(totals.items(), key=lambda x: x[1], reverse=True)]
    uid_str = str(member.id)
    rank_server = sorted_ids.index(uid_str) + 1 if uid_str in sorted_ids else len(sorted_ids) + 1
    rec = guild_records.get(uid_str, {"solo": 0, "group": 0, "shop": 0})
    rank_global = 1000 + rank_server * 27

    fr = get_font(34)
    fl = get_font(15)
    r1 = f"#{rank_server}"
    r2 = f"#{rank_global}"
    r1b = draw.textbbox((0, 0), r1, font=fr)
    r2b = draw.textbbox((0, 0), r2, font=fr)
    draw.text((210 - (r1b[2] - r1b[0]) / 2, 330), r1, fill=(56, 217, 178, 255), font=fr)
    draw.text((550 - (r2b[2] - r2b[0]) / 2, 330), r2, fill=(235, 145, 75, 255), font=fr)

    l1 = ar("رانك السيرفر")
    l2 = ar("رانك عالمي")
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
    for i, (label, val, col) in enumerate(rows):
        y = 410 + i * 44
        draw.rounded_rectangle([48, y, W - 48, y + 36], radius=10, fill=(30, 32, 37, 255), outline=(48, 50, 58, 255), width=1)
        draw.text((66, y + 6), val, fill=(255, 255, 255, 255), font=fv)
        lb = draw.textbbox((0, 0), label, font=get_font(18))
        draw.text((W - 68 - (lb[2] - lb[0]), y + 8), label, fill=col, font=get_font(18))

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


async def create_top_card(guild, guild_records):
    W, H = 760, 500
    img = Image.new("RGBA", (W, H), (22, 22, 25, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(
        [12, 12, W - 12, H - 12],
        radius=22,
        fill=(26, 26, 30, 255),
        outline=(217, 119, 45, 255),
        width=2,
    )
    badge_txt = ar("التوب العام")
    font_badge = get_font(18)
    draw.rounded_rectangle(
        [30, 28, 185, 66],
        radius=16,
        fill=(38, 35, 32, 255),
        outline=(217, 119, 45, 255),
        width=2,
    )
    bb = draw.textbbox((0, 0), badge_txt, font=font_badge)
    draw.text((30 + (155 - (bb[2] - bb[0])) / 2, 35), badge_txt, fill=(245, 220, 190, 255), font=font_badge)

    totals = {
        uid: rec["solo"] + rec["group"] + rec["shop"]
        for uid, rec in guild_records.items()
    }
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
        draw.text((cx - 11, cy - rad - 15), f"#{idx+1}", fill=(20, 20, 20, 255), font=get_font(13))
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
        draw.text((92, y + 8), f"#{idx+1}", fill=(217, 119, 45, 255), font=font_pts)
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
        wdraw.pieslice([cx - rad, cy - rad, cx + rad, cy + rad], start=start, end=end, fill=(*col, 255), outline=(22, 22, 25, 255), width=3)
        mid = math.radians(start + step / 2)
        tx, ty = cx + math.cos(mid) * (rad * 0.63), cy + math.sin(mid) * (rad * 0.63)
        label = ar(f"{i+1}.{p.display_name[:8]}")
        fl = get_font(15)
        lb = wdraw.textbbox((0, 0), label, font=fl)
        wdraw.text((tx - (lb[2] - lb[0]) / 2, ty - (lb[3] - lb[1]) / 2), label, fill=(255, 255, 255, 255), font=fl)
    wheel_rot = wheel.rotate(-angle_deg, center=(cx, cy), resample=Image.BICUBIC)
    img = Image.alpha_composite(img, wheel_rot)
    draw = ImageDraw.Draw(img)
    draw.ellipse([cx - rad - 5, cy - rad - 5, cx + rad + 5, cy + rad + 5], outline
