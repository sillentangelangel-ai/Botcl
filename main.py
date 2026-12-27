import io
import os
from threading import Thread
import discord
from discord import app_commands
from discord.ext import commands
from flask import Flask
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# --- 1. خادم ويب مصغر لإبقاء البوت شغال 24/7 على الاستضافة المجانية ---
app = Flask(__name__)


@app.route("/")
def home():
  return "Discord Color Bot is Online!"


def run_web():
  port = int(os.environ.get("PORT", 8080))
  app.run(host="0.0.0.0", port=port)


# --- 2. قائمة الـ 30 لون (مطابقة لتدرجات الصورة) ---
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


# --- 3. دالة رسم لوحة الألوان تلقائياً ---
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
    r_idx = idx // cols
    c_idx = idx % cols
    cx = start_x + c_idx * gap_x
    cy = start_y + r_idx * gap_y
    rgb = hex_to_rgb(hex_code)
    glow_draw.ellipse(
        [cx - radius - 6, cy - radius - 6, cx + radius + 6, cy + radius + 6],
        fill=(*rgb, 180),
    )

  glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=9))
  base = Image.alpha_composite(base, glow_layer)
  draw = ImageDraw.Draw(base)

  try:
    font = ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20
    )
  except Exception:
    font = ImageFont.load_default()

  for idx, (num, hex_code) in enumerate(COLORS):
    r_idx = idx // cols
    c_idx = idx % cols
    cx = start_x + c_idx * gap_x
    cy = start_y + r_idx * gap_y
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


# --- 4. القوائم والأزرار التفاعلية ---
class ColorSelect(discord.ui.Select):

  def __init__(self, start_num, end_num):
    options = [
        discord.SelectOption(
            label=f"لون رقم {num}",
            value=f"Color {num}",
            description=f"اختيار اللون رقم {num}",
            emoji="🎨",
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
    guild = interaction.guild
    member = interaction.user

    target_role = discord.utils.get(guild.roles, name=role_name)
    if not target_role:
      await interaction.followup.send(
          "⚠️ رتب الألوان غير موجودة! اطلب من الإدارة تشغيل أمر `/setup_colors` أولاً.",
          ephemeral=True,
      )
      return

    color_role_names = {f"Color {num}" for num, _ in COLORS}
    roles_to_remove = [r for r in member.roles if r.name in color_role_names]
    if roles_to_remove:
      await member.remove_roles(*roles_to_remove)

    await member.add_roles(target_role)
    await interaction.followup.send(
        f"✅ تم تغيير لونك إلى **{role_name}** بنجاح!", ephemeral=True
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
      emoji="🖌️",
      custom_id="choose_color_btn",
  )
  async def choose_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_message(
        "اختر رقم اللون اللي يعجبك من القائمة:",
        view=PickerView(),
        ephemeral=True,
    )

  @discord.ui.button(
      label="حذف",
      style=discord.ButtonStyle.secondary,
      emoji="🗑️",
      custom_id="remove_color_btn",
  )
  async def remove_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.defer(ephemeral=True)
    member = interaction.user
    color_role_names = {f"Color {num}" for num, _ in COLORS}
    roles_to_remove = [r for r in member.roles if r.name in color_role_names]

    if roles_to_remove:
      await member.remove_roles(*roles_to_remove)
      await interaction.followup.send("🗑️ تم حذف لونك بنجاح!", ephemeral=True)
    else:
      await interaction.followup.send("ما عندك أي لون حالياً.", ephemeral=True)


# --- 5. إعداد البوت وأوامر السلاش ---
class ColorBot(commands.Bot):

  def __init__(self):
    intents = discord.Intents.default()
    intents.guilds = True
    intents.members = True
    super().__init__(command_prefix="!", intents=intents)

  async def setup_hook(self):
    self.add_view(MainColorView())
    await self.tree.sync()


bot = ColorBot()


@bot.event
async def on_ready():
  print(f"Logged in as {bot.user}")


@bot.tree.command(
    name="setup_colors",
    description="إنشاء رتب الألوان الـ 30 تلقائياً وإرسال اللوحة في الروم",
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
    existing = discord.utils.get(guild.roles, name=role_name)
    if not existing:
      r, g, b = hex_to_rgb(hex_code)
      await guild.create_role(
          name=role_name,
          color=discord.Color.from_rgb(r, g, b),
          reason="إنشاء رتب الألوان التلقائي",
      )
      created_count += 1

  img_buffer = generate_palette_image()
  file = discord.File(fp=img_buffer, filename="colors_palette.png")

  await channel.send(file=file, view=MainColorView())
  await interaction.followup.send(
      f"✅ تم إنشاء **{created_count}** رتبة لون جديدة وإرسال لوحة الألوان في {channel.mention}!\n"
      "⚠️ **ملاحظة مهمة:** تأكد من سحب رتبة البوت في إعدادات السيرفر (Roles) لتكون **فوق** رتب الألوان عشان يقدر يعطيها للأعضاء.",
      ephemeral=True,
  )


if __name__ == "__main__":
  Thread(target=run_web).start()
  TOKEN = os.environ.get("BOT_TOKEN")
  bot.run(TOKEN)
