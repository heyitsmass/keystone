import json
import os
import threading

import discord
import requests
from PIL import Image, ImageFilter

intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)

WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
pending_images = []


def add_xp(user_id, name, amount):
    with open("stats.json") as f:
        stats = json.load(f)
    user = stats.get(str(user_id), {"name": name, "xp": 0, "messages": 0})
    user["xp"] += amount
    user["messages"] += 1
    stats[str(user_id)] = user
    with open("stats.json", "w") as f:
        json.dump(stats, f, indent=2)


def leaderboard():
    with open("stats.json") as f:
        stats = json.load(f)
    ranked = sorted(stats.values(), key=lambda u: u["xp"], reverse=True)
    return ranked[:10]


def make_meme(path, out):
    img = Image.open(path)
    for _ in range(5):
        img = img.filter(ImageFilter.GaussianBlur(3))
    img = img.resize((img.width * 2, img.height * 2))
    img.save(out)


@client.event
async def on_message(message):
    if message.author.bot:
        return

    add_xp(message.author.id, message.author.name, 10)

    if message.content.startswith("!top"):
        top = leaderboard()
        await message.channel.send("\n".join(f"{u['name']}: {u['xp']}" for u in top))

    if message.content.startswith("!weather"):
        r = requests.get(WEATHER_URL, params={"latitude": 52.5, "longitude": 13.4, "current_weather": True})
        await message.channel.send(str(r.json()["current_weather"]))

    if message.content.startswith("!meme") and message.attachments:
        att = message.attachments[0]
        path = f"tmp_{att.id}.png"
        await att.save(path)
        pending_images.append(path)
        t = threading.Thread(target=make_meme, args=(path, path.replace(".png", "_meme.png")))
        t.start()
        t.join()
        await message.channel.send(file=discord.File(path.replace(".png", "_meme.png")))
        pending_images.pop(0)


client.run(os.environ["DISCORD_TOKEN"])
