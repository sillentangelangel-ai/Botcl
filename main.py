import io
import json
import os
import random
from threading import Thread
import discord
from discord import app_commands
from discord.ext import commands
from flask import Flask
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import requests

# ==========================================================
# ⚙️ إعدادات الشكل والإيموجيات المخصصة (بدّلها بأكواد إيموجيات سيرفرك)
# ==========================================================
WATERMARK_TEXT = "S O L O G A M E S"  # النص اللي يظهر أسفل الكروت
EMOJI_SPARK = "✨"  # بدّلها بكود إيموجي الشرارات من سيرفرك مثل: "<:spark:123456789>"
EMOJI_COIN = (
    "🪙"  # بدّلها بكود إيموجي العملة من سيرفرك مثل: "<:coin:123456789>"
)
EMOJI_CROWN = (
    "👑"  # بدّلها بكود إيموجي التاج للتوب مثل: "<:crown:123456789>"
)

# --- 1. خادم ويب مصغر لإبقاء البوت شغال 24/7 ---
app = Flask(__name__)


@app.route("/")
def home():
  return "Botcl (Colors & Games) is Online!"


def run_web():
  port = int(os.environ.get("PORT", 8080))
  app.run(host="0.0.0.0", port=port)


# --- 2. حفظ النقاط ---
POINTS_FILE = "points.json"


def load_points():
  if os.path.exists(POINTS_FILE):
    try:
      with open(POINTS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)
    except Exception:
      return {}
  return {}


def save_points(data):
  with open(POINTS_FILE, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)


def add_point(guild_id, user_id, amount=1):
  data = load_points()
  gid = str(guild_id)
  uid = str(user_id)
  if gid not in data:
    data[gid] = {}
  data[gid][uid] = data[gid].get(uid, 0) + amount
  save_points(data)
  return data[gid][uid]


# --- 3. بيانات الألعاب (أسرع + أعلام) ---
FAST_WORDS = [
    "شريط لاصق",
    "ship",
    "كيبورد",
    "سماعة",
    "شاحن",
    "طاولة",
    "قهوة",
    "مفتاح",
    "نظارة",
    "ساعة",
    "مصباح",
    "دفتر",
    "قلم",
    "حقيبة",
    "مظلة",
    "وسادة",
    "مرآة",
    "نافذة",
    "ستارة",
    "سجادة",
    "ثلاجة",
    "غسالة",
    "مكيف",
    "تلفاز",
    "جوال",
    "لابتوب",
    "ماوس",
    "شاشة",
    "كاميرا",
    "ميكروفون",
    "دراجة",
    "سيارة",
    "طائرة",
    "سفينة",
    "قطار",
    "صاروخ",
    "نجمة",
    "قمر",
    "شمس",
    "سحابة",
    "مطر",
    "برق",
    "رعد",
    "ثلج",
    "جبل",
    "نهر",
    "بحر",
    "صحراء",
    "غابة",
    "جزيرة",
]

FLAGS_DATA = [
    ("sa", ["السعودية", "المملكة العربية السعودية", "سعودية"]),
    ("kw", ["الكويت", "كويت"]),
    ("ae", ["الامارات", "الإمارات", "امارات"]),
    ("qa", ["قطر"]),
    ("bh", ["البحرين", "بحرين"]),
    ("om", ["عمان", "سلطنة عمان"]),
    ("eg", ["مصر"]),
    ("jo", ["الاردن", "الأردن", "اردن"]),
    ("iq", ["العراق", "عراق"]),
    ("sy", ["سوريا", "سورية"]),
    ("lb", ["لبنان"]),
    ("ps", ["فلسطين"]),
    ("ye", ["اليمن", "يمن"]),
    ("ma", ["المغرب", "مغرب"]),
    ("dz", ["الجزائر", "جزائر"]),
    ("tn", ["تونس"]),
    ("ly", ["ليبيا"]),
    ("sd", ["السودان", "سودان"]),
    ("za", ["جنوب افريقيا", "جنوب أفريقيا"]),
    ("au", ["استراليا", "أستراليا"]),
    ("pe", ["بيرو"]),
    ("jp", ["اليابان", "يابان"]),
    ("kr", ["كوريا", "كوريا الجنوبية"]),
    ("cn", ["الصين", "صين"]),
    ("br", ["البرازيل", "برازيل"]),
    ("ar", ["الارجنتين", "الأرجنتين"]),
    ("us", ["امريكا", "أمريكا", "الولايات المتحدة"]),
    ("ca", ["كندا"]),
    ("gb", ["بريطانيا", "المملكة المتحدة", "انجلترا"]),
    ("fr", ["فرنسا"]),
    ("de", ["المانيا", "ألمانيا"]),
    ("it", ["ايطاليا", "إيطاليا"]),
    ("es", ["اسبانيا", "إسبانيا"]),
    ("tr", ["تركيا"]),
    ("ru", ["روسيا"]),
    ("in", ["الهند", "هند"]),
    ("mx", ["المكسيك", "مكسيك"]),
    ("se", ["السويد", "سويد"]),
    ("ch", ["سويسرا"]),
    ("pt", ["البرتغال", "برتغال"]),
]

# --- 4. دوال رسم كروت الألعاب (نفس ستايل الصور) ---
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def get_font(size):
  try:
    return ImageFont.truetype(FONT_PATH, size)
  except Exception:
    return ImageFont.load_default()


def create_fast_card(word):
  W, H = 640, 175
  img = Image.new("RGBA", (W, H), (22, 22, 25, 255))
  draw = ImageDraw.Draw(img)

  # الإطار البرتقالي الدائري
  box_margin_x, box_top, box_bottom = 35, 35, 115
  draw.rounded_rectangle(
      [box_margin_x, box_top, W - box_margin_x, box_bottom],
      radius=18,
      fill=(30, 30, 34, 255),
      outline=(217, 119, 45, 255),
      width=3,
  )

  # الكلمة في المنتصف
  font_word = get_font(34)
  bbox = draw.textbbox((0, 0), word, font=font_word)
  tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
  draw.text(
      ((W - tw) / 2, box_top + (box_bottom - box_top - th) / 2 - 4),
      word,
      fill=(255, 255, 255, 255),
      font=font_word,
  )

  # التوقيع السفلي S O L O G A M E S
  font_wm = get_font(15)
  wbbox = draw.textbbox((0, 0), WATERMARK_TEXT, font=font_wm)
  ww = wbbox[2] - wbbox[0]
  draw.text(
      ((W - ww) / 2, 134),
      WATERMARK_TEXT,
      fill=(210, 210, 215, 255),
      font=font_wm,
  )

  buf = io.BytesIO()
  img.convert("RGB").save(buf, format="PNG")
  buf.seek(0)
  return buf


def create_flag_card(country_code):
  W, H = 640, 310
  img = Image.new("RGBA", (W, H), (22, 22, 25, 255))
  draw = ImageDraw.Draw(img)

  # تحميل صورة العلم
  flag_w, flag_h = 260, 165
  fx, fy = (W - flag_w) // 2, 55
  try:
    url = f"https://flagcdn.com/w320/{country_code}.png"
    resp = requests.get(url, timeout=5)
    flag_img = (
        Image.open(io.BytesIO(resp.content))
        .convert("RGBA")
        .resize((flag_w, flag_h))
    )

    # قص حواف العلم بشكل دائري
    mask = Image.new("L", (flag_w, flag_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, flag_w, flag_h], radius=16, fill=255
    )
    img.paste(flag_img, (fx, fy), mask)
  except Exception:
    draw.rounded_rectangle(
        [fx, fy, fx + flag_w, fy + flag_h], radius=16, fill=(60, 60, 65, 255)
    )

  # إطار برتقالي حول العلم
  draw.rounded_rectangle(
      [fx - 3, fy - 3, fx + flag_w + 3, fy + flag_h + 3],
      radius=18,
      outline=(217, 119, 45, 255),
      width=3,
  )

  # التوقيع السفلي
  font_wm = get_font(16)
  wbbox = draw.textbbox((0, 0), WATERMARK_TEXT, font=font_wm)
  ww = wbbox[2] - wbbox[0]
  draw.text(
      ((W - ww) / 2, 245),
      WATERMARK_TEXT,
      fill=(210, 210, 215, 255),
      font=font_wm,
  )

  buf = io.BytesIO()
  img.convert("RGB").save(buf, format="PNG")
  buf.seek(0)
  return buf


def create_top_card(guild, guild_points):
  W, H = 720, 480
  img = Image.new("RGBA", (W, H), (22, 22, 25, 255))
  draw = ImageDraw.Draw(img)

  # إطار خارجي
  draw.rounded_rectangle(
      [12, 12, W - 12, H - 12],
      radius=22,
      fill=(26, 26, 30, 255),
      outline=(160, 95, 45, 255),
      width=2,
  )

  # شارة "التوب العام"
  draw.rounded_rectangle(
      [35, 30, 175, 65],
      radius=16,
      fill=(38, 35, 32, 255),
      outline=(217, 119, 45, 255),
      width=2,
  )
  font_title = get_font(17)
  draw.text(
      (56, 38), "التوب العام", fill=(245, 220, 190, 255), font=font_title
  )

  sorted_users = sorted(guild_points.items(), key=lambda x: x[1], reverse=True)[
      :8
  ]
  font_name = get_font(18)
  font_pts = get_font(16)

  # المراكز الثلاثة الأولى (دوائر)
  podium_coords = [
      (360, 95, 42, (255, 200, 60, 255)),  # المركز 1
      (215, 145, 36, (217, 119, 45, 255)),  # المركز 2
      (505, 155, 36, (180, 120, 80, 255)),  # المركز 3
  ]

  for idx in range(min(3, len(sorted_users))):
    uid_str, pts = sorted_users[idx]
    cx, cy, rad, ring_col = podium_coords[idx]
    member = guild.get_member(int(uid_str))
    name = member.display_name[:12] if member else f"User {uid_str[:4]}"

    draw.ellipse(
        [cx - rad - 3, cy - rad - 3, cx + rad + 3, cy + rad + 3],
        outline=ring_col,
        width=3,
    )
    draw.ellipse(
        [cx - rad, cy - rad, cx + rad, cy + rad], fill=(55, 55, 62, 255)
    )

    # رقم المركز
    draw.text((cx - 6, cy - 10), f"#{idx+1}", fill=ring_col, font=font_name)
    # الاسم والنقاط بجانب الدائرة
    draw.text(
        (cx + rad + 12, cy - 15), name, fill=(255, 255, 255, 255), font=font_name
    )
    draw.text(
        (cx + rad + 12, cy + 8),
        f"{pts} نقطة",
        fill=(235, 180, 80, 255),
        font=font_pts,
    )

  # المراكز من 4 إلى 8 (صفوف)
  start_y = 230
  for idx in range(3, len(sorted_users)):
    uid_str, pts = sorted_users[idx]
    member = guild.get_member(int(uid_str))
    name = member.display_name[:18] if member else f"User {uid_str[:4]}"
    y = start_y + (idx - 3) * 44

    draw.rounded_rectangle(
        [95, y, W - 95, y + 36], radius=10, fill=(34, 34, 38, 255)
    )
    draw.text(
        (115, y + 8), f"{idx+1}", fill=(180, 180, 185, 255), font=font_pts
    )
    draw.text((155, y + 8), name, fill=(255, 255, 255, 255), font=font_pts)
    draw.text(
        (W - 180, y + 8),
        f"{pts} pts",
        fill=(235, 180, 80, 255),
        font=font_pts,
    )

  buf = io.BytesIO()
  img.convert("RGB").save(buf, format="PNG")
  buf.seek(0)
  return buf


# زر عرض النقاط بعد الفوز (نفس الزر الرمادي في الصورة)
class ScoreBadgeView(discord.ui.View):

  def __init__(self, new_total):
    super().__init__(timeout=None)
    btn = discord.ui.Button(
        label=f"{new_total} (+1)",
        style=discord.ButtonStyle.secondary,
        emoji=discord.PartialEmoji.from_str(EMOJI_COIN),
        disabled=True,
    )
    self.add_item(btn)


# --- 5. قسم الألوان (كما هو بدون تغيير) ---
COLORS = [
    ("1", "#141414"),
    ("2", "#525252"),
    ("3", "#9E9E9E"),
    ("4", "#F4A4B8"),
    ("5", "#B388B8"),
    ("6", "#9E3B6E"),
    ("7", "#8A1CE8"),
    ("8", "#C81D25"),
    ("9", "#D95D39"),
    ("10", "#F7E733"),
    ("11", "#E5B822"),
    ("12", "#4EB869"),
    ("13", "#1C7C7D"),
    ("14", "#47555E"),
    ("15", "#192638"),
    ("16", "#232547"),
    ("17", "#67E8F9"),
    ("18", "#99F6E4"),
    ("19", "#FFFFFF"),
    ("20", "#D1D5DB"),
    ("21", "#FEF08A"),
    ("22", "#FDBA74"),
    ("23", "#9A6B56"),
    ("24", "#8C3B2B"),
    ("25", "#EA580C"),
    ("26", "#84CC16"),
    ("27", "#22C55E"),
    ("28", "#0F5132"),
    ("29", "#A21CAF"),
    ("30", "#F472B6"),
]


def hex_to_rgb(hex_color):
  hex_color = hex_color.lstrip("#")
  return tuple(int(hex_color[i : i + 2], 16) for i in (0, 2, 4))


def generate_palette_image():
  width, height = 900, 340
  base = Image.new("RGBA", (width, height), (34, 34, 38, 255))
  glow_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
  glow_draw = ImageDraw.Draw(glow_layer)

  cols, rows = 10, 3
  start_x, start_y = 65, 65
  gap_x, gap_y = 85, 100
  radius = 27

  for idx, (num, hex_code) in enumerate(COLORS):
    r_idx, c_idx = idx // cols, idx % cols
    cx, cy = start_x + c_idx * gap_x, start_y + r_idx * gap_y
    rgb = hex_to_rgb(hex_code)
    glow_draw.ellipse(
        [cx - radius - 6, cy - radius - 6, cx + radius + 6, cy + radius + 6],
        fill=(*rgb, 180),
    )

  glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=9))
  base = Image.alpha_composite(base, glow_layer)
  draw = ImageDraw.Draw(base)
  font = get_font(20)

  for idx, (num, hex_code) in enumerate(COLORS):
    r_idx, c_idx = idx // cols, idx % cols
    cx, cy = start_x + c_idx * gap_x, start_y + r_idx * gap_y
    rgb = hex_to_rgb(hex_code)
    draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=rgb)
    brightness = (rgb[0] * 299 + rgb[1] * 587 + rgb[2] * 114) / 1000
    text_color = (20, 20, 20) if brightness > 145 else (255, 255, 255)
    bbox = draw.textbbox((0, 0), num, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text((cx - tw / 2, cy - th / 2 - 2), num, fill=text_color, font=font)

  buf = io.BytesIO()
  base.convert("RGB").save(buf, format="PNG")
  buf.seek(0)
  return buf


class ColorSelect(discord.ui.Select):

  def __init__(self, start_num, end_num):
    options = [
        discord.SelectOption(
            label=f"لون رقم {num}",
            value=f"Color {num}",
            description=f"اختيار اللون رقم {num}",
        )
        for num, _ in COLORS[start_num - 1 : end_num]
    ]
    super().__init__(
        placeholder=f"اختر رقم اللون ({start_num} - {end_num})...",
        min_values=1,
        max_values=1,
        options=options,
    )

  async def callback(self, interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    role_name = self.values[0]
    target_role = discord.utils.get(interaction.guild.roles, name=role_name)
    if not target_role:
      await interaction.followup.send(
          "رتب الألوان غير موجودة! شغّل `/setup_colors` أولاً.", ephemeral=True
      )
      return
    color_role_names = {f"Color {num}" for num, _ in COLORS}
    roles_to_remove = [
        r for r in interaction.user.roles if r.name in color_role_names
    ]
    if roles_to_remove:
      await interaction.user.remove_roles(*roles_to_remove)
    await interaction.user.add_roles(target_role)
    await interaction.followup.send(
        f"تم تغيير لونك إلى **{role_name}** بنجاح!", ephemeral=True
    )


class PickerView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=60)
    self.add_item(ColorSelect(1, 15))
    self.add_item(ColorSelect(16, 30))


class MainColorView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=None)

  @discord.ui.button(
      label="اختر",
      style=discord.ButtonStyle.secondary,
      custom_id="choose_color_btn",
  )
  async def choose_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_message(
        "اختر رقم اللون:", view=PickerView(), ephemeral=True
    )

  @discord.ui.button(
      label="حذف",
      style=discord.ButtonStyle.secondary,
      custom_id="remove_color_btn",
  )
  async def remove_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.defer(ephemeral=True)
    color_role_names = {f"Color {num}" for num, _ in COLORS}
    roles_to_remove = [
        r for r in interaction.user.roles if r.name in color_role_names
    ]
    if roles_to_remove:
      await interaction.user.remove_roles(*roles_to_remove)
      await interaction.followup.send("تم حذف لونك بنجاح!", ephemeral=True)
    else:
      await interaction.followup.send("ما عندك أي لون حالياً.", ephemeral=True)


# --- 6. تشغيل البوت والأوامر ---
class MainBot(commands.Bot):

  def __init__(self):
    intents = discord.Intents.default()
    intents.guilds = True
    intents.members = True
    intents.message_content = True  # مهم لقراءة كلمات الألعاب (اسرع / اعلام / توب)
    super().__init__(command_prefix="!", intents=intents)
    self.active_games = set()

  async def setup_hook(self):
    self.add_view(MainColorView())
    await self.tree.sync()


bot = MainBot()


@bot.event
async def on_ready():
  print(f"Logged in as {bot.user}")


@bot.tree.command(
    name="setup_colors",
    description="إنشاء رتب الألوان الـ 30 تلقائياً وإرسال اللوحة",
)
@app_commands.describe(channel="اختر الروم اللي تبي البوت يرسل فيه لوحة الألوان")
@app_commands.checks.has_permissions(manage_roles=True)
async def setup_colors(
    interaction: discord.Interaction, channel: discord.TextChannel
):
  await interaction.response.defer(ephemeral=True)
  guild = interaction.guild
  created_count = 0
  for num, hex_code in reversed(COLORS):
    role_name = f"Color {num}"
    if not discord.utils.get(guild.roles, name=role_name):
      r, g, b = hex_to_rgb(hex_code)
      await guild.create_role(name=role_name, color=discord.Color.from_rgb(r, g, b))
      created_count += 1
  file = discord.File(fp=generate_palette_image(), filename="colors_palette.png")
  await channel.send(file=file, view=MainColorView())
  await interaction.followup.send(
      f"تم إنشاء {created_count} رتبة وإرسال اللوحة في {channel.mention}!",
      ephemeral=True,
  )


# --- 7. أوامر الألعاب النصية المباشرة في الشات ---
@bot.event
async def on_message(message: discord.Message):
  if message.author.bot or not message.guild:
    return

  content = message.content.strip()
  cid = message.channel.id

  # لعبة: أسرع
  if content in ["اسرع", "أسرع"]:
    if cid in bot.active_games:
      return
    bot.active_games.add(cid)
    word = random.choice(FAST_WORDS)
    card = create_fast_card(word)
    await message.channel.send(
        content="## أسرع", file=discord.File(card, filename="fast.png")
    )

    def check(m):
      return (
          m.channel.id == cid
          and not m.author.bot
          and m.content.strip().lower() == word.lower()
      )

    try:
      winner_msg = await bot.wait_for("message", timeout=15.0, check=check)
      total = add_point(message.guild.id, winner_msg.author.id, 1)
      await winner_msg.reply(
          f"## اجابة صحيحه! , {EMOJI_SPARK}", view=ScoreBadgeView(total)
      )
    except Exception:
      await message.channel.send(f"### انتهى الوقت! الكلمة كانت: **{word}**")
    finally:
      bot.active_games.discard(cid)

  # لعبة: أعلام
  elif content in ["اعلام", "أعلام"]:
    if cid in bot.active_games:
      return
    bot.active_games.add(cid)
    code, answers = random.choice(FLAGS_DATA)
    card = create_flag_card(code)
    await message.channel.send(
        content="## أعلام", file=discord.File(card, filename="flag.png")
    )

    def check(m):
      return (
          m.channel.id == cid
          and not m.author.bot
          and m.content.strip() in answers
      )

    try:
      winner_msg = await bot.wait_for("message", timeout=15.0, check=check)
      total = add_point(message.guild.id, winner_msg.author.id, 1)
      await winner_msg.reply(
          f"## اجابة صحيحه! , {EMOJI_SPARK}", view=ScoreBadgeView(total)
      )
    except Exception:
      await message.channel.send(
          f"### انتهى الوقت! الدولة كانت: **{answers[0]}**"
      )
    finally:
      bot.active_games.discard(cid)

  # أمر: توب
  elif content == "توب":
    data = load_points().get(str(message.guild.id), {})
    if not data:
      await message.channel.send("لا يوجد نقاط مسجلة حتى الآن!")
      return
    card = create_top_card(message.guild, data)
    await message.channel.send(file=discord.File(card, filename="top.png"))

  await bot.process_commands(message)


if __name__ == "__main__":
  Thread(target=run_web).start()
  TOKEN = os.environ.get("BOT_TOKEN")
  bot.run(TOKEN)
