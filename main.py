
import os
import io
import json
import zipfile
import logging
from datetime import datetime, timezone

import discord
from discord import app_commands
from discord.ext import commands

logging.basicConfig(level=logging.INFO)

TOKEN = os.getenv("DISCORD_TOKEN")
OWNER_ID = int(os.getenv("OWNER_ID", "0"))
GUILD_ID = int(os.getenv("GUILD_ID", "0"))

if not TOKEN or not OWNER_ID:
    raise RuntimeError("Set DISCORD_TOKEN and OWNER_ID")

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

pending = {}
stats = {
    "designs": 0,
    "images": 0,
    "colors": 0
}

COLORS = {
    "Pink": "#FF69B4",
    "Purple": "#8B5CF6",
    "Blue": "#3498DB",
    "Sky Blue": "#87CEEB",
    "Red": "#FF3333",
    "Green": "#32CD32",
    "Orange": "#FF8C00",
    "Yellow": "#FFD700",
    "White": "#FFFFFF",
    "Black": "#111111",
    "Cyan": "#00FFFF",
    "Violet": "#9400D3",
    "Sunset": "#FF4500"
}


def owner(user):
    return user.id == OWNER_ID


def create_package(user, mode, color=None, image=None, ext=None):
    buffer = io.BytesIO()

    preset = {
        "name": "Series Citizen",
        "version": "1.0",
        "creator": str(user),
        "type": mode,
        "sky_color": color,
        "image": f"mods/sky/sky.{ext}" if image else None,
        "created": datetime.now(timezone.utc).isoformat()
    }

    readme = """
SERIES CITIZEN ULTIMATE

Citizen/
  sky_preset.json

Mods/
  sky/

This package contains a sky preset template.
It is not a complete installable GTA V/FiveM graphics mod.
A compatible client-side resource or mod is needed
to apply these settings inside FiveM.
"""

    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:

        z.writestr(
            "citizen/sky_preset.json",
            json.dumps(preset, indent=4)
        )

        z.writestr("README.txt", readme)
        z.writestr(
            "mods/README.txt",
            "Series Citizen sky assets folder."
        )

        if image:
            z.writestr(
                f"mods/sky/sky.{ext}",
                image
            )

    buffer.seek(0)
    return buffer


class ColorModal(discord.ui.Modal, title="Series Citizen Color"):

    color = discord.ui.TextInput(
        label="Sky Color",
        placeholder="Pink, Purple, Blue, #8B5CF6",
        max_length=40
    )

    async def on_submit(self, interaction):

        selected = self.color.value.strip()

        if not selected:
            await interaction.response.send_message(
                "Enter a color.",
                ephemeral=True
            )
            return

        data = create_package(
            interaction.user,
            "color",
            color=selected
        )

        stats["designs"] += 1
        stats["colors"] += 1

        embed = discord.Embed(
            title="SERIES CITIZEN",
            description=f"Your selected sky color: **{selected}**",
            color=discord.Color.purple()
        )

        await interaction.response.send_message(
            embed=embed,
            file=discord.File(
                data,
                filename="Series_Citizen_Color.zip"
            ),
            ephemeral=True
        )


class ColorSelect(discord.ui.Select):

    def __init__(self):

        options = [
            discord.SelectOption(
                label=name,
                value=name,
                description=value
            )
            for name, value in COLORS.items()
        ]

        super().__init__(
            placeholder="Choose a sky color",
            options=options,
            min_values=1,
            max_values=1
        )

    async def callback(self, interaction):

        selected = self.values[0]
        hex_color = COLORS[selected]

        data = create_package(
            interaction.user,
            "color",
            color=hex_color
        )

        stats["designs"] += 1
        stats["colors"] += 1

        embed = discord.Embed(
            title="SKY COLOR SELECTED",
            description=(
                f"Color: **{selected}**\n"
                f"HEX: `{hex_color}`"
            ),
            color=discord.Color.from_str(hex_color)
        )

        await interaction.response.send_message(
            embed=embed,
            file=discord.File(
                data,
                filename="Series_Citizen_Color.zip"
            ),
            ephemeral=True
        )


class ColorView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=180)
        self.add_item(ColorSelect())


class DesignSelect(discord.ui.Select):

    def __init__(self):

        options = [
            discord.SelectOption(
                label="Upload Sky Image",
                value="image",
                emoji="🖼️"
            ),
            discord.SelectOption(
                label="Choose Sky Color",
                value="color",
                emoji="🎨"
            ),
            discord.SelectOption(
                label="Custom Color",
                value="custom",
                emoji="✨"
            )
        ]

        super().__init__(
            placeholder="Choose your Citizen type",
            options=options,
            custom_id="series_citizen:design"
        )

    async def callback(self, interaction):

        choice = self.values[0]

        if choice == "color":
            await interaction.response.send_message(
                "Select your sky color:",
                view=ColorView(),
                ephemeral=True
            )
            return

        if choice == "custom":
            await interaction.response.send_modal(ColorModal())
            return

        pending[interaction.user.id] = True

        try:
            await interaction.user.send(
                "SERIES CITIZEN IMAGE UPLOAD\n\n"
                "Send your sky image here.\n"
                "Supported: PNG, JPG, JPEG, WEBP.\n"
                "Maximum: 8 MB."
            )

            await interaction.response.send_message(
                "Check your DMs to upload your sky image.",
                ephemeral=True
            )

        except discord.Forbidden:
            pending.pop(interaction.user.id, None)
            await interaction.response.send_message(
                "Enable Direct Messages and try again.",
                ephemeral=True
            )


class DesignView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(DesignSelect())


@bot.event
async def on_ready():

    try:
        if GUILD_ID:
            guild = discord.Object(id=GUILD_ID)
            bot.tree.copy_global_to(guild=guild)
            await bot.tree.sync(guild=guild)
        else:
            await bot.tree.sync()

    except Exception:
        logging.exception("Sync error")

    print(f"SERIES CITIZEN ONLINE: {bot.user}")


@bot.event
async def on_message(message):

    if message.author.bot:
        return

    if (
        isinstance(message.channel, discord.DMChannel)
        and message.author.id in pending
    ):

        if not message.attachments:
            await message.channel.send(
                "Please upload an image."
            )
            return

        attachment = message.attachments[0]

        formats = {
            "image/png": "png",
            "image/jpeg": "jpg",
            "image/webp": "webp"
        }

        ext = formats.get(attachment.content_type)

        if not ext:
            await message.channel.send(
                "Unsupported image format."
            )
            return

        if attachment.size > 8 * 1024 * 1024:
            await message.channel.send(
                "Maximum image size is 8 MB."
            )
            return

        image = await attachment.read()

        pending.pop(message.author.id, None)

        data = create_package(
            message.author,
            "image",
            image=image,
            ext=ext
        )

        stats["designs"] += 1
        stats["images"] += 1

        await message.channel.send(
            "Your Series Citizen ZIP is ready!",
            file=discord.File(
                data,
                filename="Series_Citizen_Sky.zip"
            )
        )

        return

    await bot.process_commands(message)


@bot.tree.command(
    name="setup",
    description="Publish the Citizen design panel"
)
async def setup(interaction):

    if not owner(interaction.user):
        await interaction.response.send_message(
            "Owner only.",
            ephemeral=True
        )
        return

    embed = discord.Embed(
        title="SERIES CITIZEN",
        description=(
            "FIVEM SKY DESIGNER\n\n"
            "Create your custom FiveM sky.\n\n"
            "🖼️ Upload Sky Image\n"
            "🎨 Choose Sky Color\n"
            "✨ Custom Color\n\n"
            "Select an option below."
        ),
        color=discord.Color.purple()
    )

    embed.set_footer(
        text="SERIES CITIZEN • ULTIMATE"
    )

    await interaction.response.send_message(
        embed=embed,
        view=DesignView()
    )


@bot.tree.command(
    name="design",
    description="Open Citizen designer"
)
async def design(interaction):

    await interaction.response.send_message(
        "SERIES CITIZEN DESIGNER",
        view=DesignView(),
        ephemeral=True
    )


@bot.tree.command(
    name="admin",
    description="Open owner dashboard"
)
async def admin(interaction):

    if not owner(interaction.user):
        await interaction.response.send_message(
            "Owner only.",
            ephemeral=True
        )
        return

    embed = discord.Embed(
        title="SERIES CITIZEN ADMIN",
        color=discord.Color.purple()
    )

    embed.add_field(
        name="Total Designs",
        value=str(stats["designs"])
    )

    embed.add_field(
        name="Uploaded Images",
        value=str(stats["images"])
    )

    embed.add_field(
        name="Color Designs",
        value=str(stats["colors"])
    )

    embed.add_field(
        name="Servers",
        value=str(len(bot.guilds))
    )

    await interaction.response.send_message(
        embed=embed,
        ephemeral=True
    )


@bot.tree.command(
    name="help",
    description="Show available commands"
)
async def help_command(interaction):

    embed = discord.Embed(
        title="SERIES CITIZEN COMMANDS",
        description=(
            "/setup — Publish design panel (Owner)\n"
            "/design — Open designer\n"
            "/admin — Owner dashboard\n"
            "/help — Commands"
        ),
        color=discord.Color.purple()
    )

    await interaction.response.send_message(
        embed=embed,
        ephemeral=True
    )


bot.run(TOKEN)
