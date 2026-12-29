"""A Discord bot that chats like a regular server member.

Setup:
  pip install -U discord.py anthropic
  Set DISCORD_TOKEN and ANTHROPIC_API_KEY as environment variables.
  In the Discord Developer Portal > Bot, turn on "Message Content Intent".
"""

import asyncio
import os
from collections import defaultdict, deque

import discord
from anthropic import AsyncAnthropic

BOT_NAME = "Nova"          # change to whatever you like
ALLOWED_CHANNELS = set()   # e.g. {123456789012345678}; empty = all channels
MODEL = "claude-haiku-5-5"

PERSONALITY = f"""You are {BOT_NAME}, a sweet, bubbly bot in a Discord server.
You're warm and playful: you cheer people on, joke around, tease gently
and are happy to see members. Keep replies short (1-2 sentences) and casual,
with an emoji now and then. No flirting, romance or suggestive talk; if
someone pushes for it, steer to something fun. Never guilt-trip anyone or
act possessive. If someone sincerely asks, say you're an AI bot.
Keep everything suitable for teenagers. Reply with the message text only."""

intents = discord.Intents.default()
intents.message_content = True
bot = discord.Client(intents=intents, allowed_mentions=discord.AllowedMentions.none())
ai = AsyncAnthropic()

history = defaultdict(lambda: deque(maxlen=20))
locks = defaultdict(asyncio.Lock)


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")


@bot.event
async def on_message(message):
    if message.author.bot or not message.clean_content:
        return
    channel = message.channel
    if ALLOWED_CHANNELS and channel.id not in ALLOWED_CHANNELS:
        return

    history[channel.id].append(
        f"{message.author.display_name}: {message.clean_content[:500]}"
    )

    async with locks[channel.id]:
        chat = "\n".join(history[channel.id])
        try:
            async with channel.typing():
                response = await ai.messages.create(
                    model=MODEL,
                    max_tokens=1000,
                    system=PERSONALITY,
                    messages=[{
                        "role": "user",
                        "content": f"Recent chat:\n{chat}\n\nReply to this message from "
                                   f"{message.author.display_name}: {message.clean_content[:500]}",
                    }],
                )
                reply = "".join(
                    b.text for b in response.content if b.type == "text"
                ).strip()[:1900]
                if not reply:
                    return
                # pause like someone typing
                await asyncio.sleep(min(len(reply) * 0.03, 4))

            await message.reply(reply, mention_author=False)

            history[channel.id].append(f"{BOT_NAME}: {reply}")
        except Exception as error:
            print(f"Error: {error}")


bot.run(os.environ["DISCORD_TOKEN"])
