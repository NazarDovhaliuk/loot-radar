import os
import json
import asyncio
import aiohttp
from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup

BOT_TOKEN = os.environ["BOT_TOKEN"]
MY_CHAT_ID = 2032579061
MIN_DISCOUNT = 50
HISTORY_FILE = "sent_deals.json"

STORES = {"1": "Steam", "25": "Epic Games Store"}

def load_sent() -> list:
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def save_sent(sent_list: list):
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(sent_list[-500:], f, indent=2)

async def fetch_store_deals(session):
    url = "https://www.cheapshark.com/api/1.0/deals?storeID=1,25&onSale=1&sortBy=Recent&pageSize=25"
    async with session.get(url, timeout=15) as resp:
        return await resp.json() if resp.status == 200 else []

async def fetch_epic_free(session):
    url = "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions?locale=en-US&country=UA&allowCountries=UA"
    free_games = []
    async with session.get(url, timeout=15) as resp:
        if resp.status != 200:
            return []
        data = await resp.json()
        elements = data.get("data", {}).get("Catalog", {}).get("searchStore", {}).get("elements", [])
        for game in elements:
            promos = game.get("promotions")
            if not promos:
                continue
            offers = promos.get("promotionalOffers", [])
            if offers and offers[0].get("promotionalOffers"):
                if offers[0]["promotionalOffers"][0].get("discountSetting", {}).get("discountPercentage") == 0:
                    slug = game.get("productSlug") or game.get("urlSlug")
                    if not slug and game.get("catalogNs", {}).get("mappings"):
                        slug = game["catalogNs"]["mappings"][0].get("pageSlug")
                    game_url = f"https://store.epicgames.com/en-US/p/{slug}" if slug else "https://store.epicgames.com/en-US/free-games"
                    image_url = next((img.get("url") for img in game.get("keyImages", []) if img.get("type") in ["OfferImageWide", "DieselStoreFrontWide", "Thumbnail"]), None)
                    free_games.append({
                        "id": f"egs_free_{game.get('id')}",
                        "title": game.get("title"),
                        "url": game_url,
                        "image": image_url
                    })
    return free_games

async def main():
    bot = Bot(token=BOT_TOKEN)
    is_first_run = not os.path.exists(HISTORY_FILE)
    sent_deals = load_sent()
    updated = is_first_run

    async with aiohttp.ClientSession() as session:
        for game in await fetch_epic_free(session):
            if game["id"] not in sent_deals:
                if not is_first_run:
                    caption = (
                        f"🎁 <b>FREE GIVEAWAY  |  EPIC GAMES</b>\n"
                        f"━━━━━━━━━━━━━━━━━━━━\n"
                        f"🎮 <b>{game['title']}</b>\n\n"
                        f"💰 <b>Price:</b> <b>FREE</b> <s>100% OFF</s>\n"
                        f"⏳ <i>Limited-time weekly giveaway</i>"
                    )
                    kb = InlineKeyboardMarkup([[InlineKeyboardButton("🎁 Claim Free on Epic Games", url=game["url"])]])
                    try:
                        if game.get("image"):
                            await bot.send_photo(chat_id=MY_CHAT_ID, photo=game["image"], caption=caption, parse_mode="HTML", reply_markup=kb)
                        else:
                            await bot.send_message(chat_id=MY_CHAT_ID, text=caption, parse_mode="HTML", reply_markup=kb)
                    except Exception:
                        await bot.send_message(chat_id=MY_CHAT_ID, text=caption, parse_mode="HTML", reply_markup=kb)
                    await asyncio.sleep(0.5)
                sent_deals.append(game["id"])
                updated = True

        for deal in await fetch_store_deals(session):
            deal_id = deal["dealID"]
            savings = int(float(deal["savings"]))
            if savings >= MIN_DISCOUNT and deal_id not in sent_deals:
                if not is_first_run:
                    store_name = STORES.get(str(deal.get("storeID")), "Store")
                    link = f"https://www.cheapshark.com/redirect?dealID={deal_id}"
                    steam_id = deal.get("steamAppID")
                    img = f"https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{steam_id}/header.jpg" if steam_id else deal.get("thumb")
                    price_line = "<b>FREE! 🎁</b>" if float(deal["salePrice"]) == 0 else f"<b>${deal['salePrice']}</b> <s>${deal['normalPrice']}</s>"
                    rating = f"\n⭐ <b>Reviews:</b> {deal['steamRatingPercent']}% ({deal['steamRatingText']})" if deal.get("steamRatingPercent") and deal.get("steamRatingText") else ""

                    caption = (
                        f"🔥 <b>-{savings}% OFF  |  {store_name.upper()}</b>\n"
                        f"━━━━━━━━━━━━━━━━━━━━\n"
                        f"🎮 <b>{deal['title']}</b>\n\n"
                        f"💰 <b>Price:</b> {price_line}{rating}"
                    )
                    kb = InlineKeyboardMarkup([[InlineKeyboardButton(f"🛒 Open in {store_name}", url=link)]])
                    try:
                        if img:
                            await bot.send_photo(chat_id=MY_CHAT_ID, photo=img, caption=caption, parse_mode="HTML", reply_markup=kb)
                        else:
                            await bot.send_message(chat_id=MY_CHAT_ID, text=caption, parse_mode="HTML", reply_markup=kb)
                    except Exception:
                        await bot.send_message(chat_id=MY_CHAT_ID, text=caption, parse_mode="HTML", reply_markup=kb)
                    await asyncio.sleep(0.5)
                sent_deals.append(deal_id)
                updated = True

    if is_first_run:
        await bot.send_message(
            chat_id=MY_CHAT_ID,
            text="🎯 <b>LootRadar is now active!</b>\nCurrent deals indexed silently. You will only receive alerts for <b>new</b> discounts (50%+) and freebies from now on.",
            parse_mode="HTML"
        )

    if updated:
        save_sent(sent_deals)

if __name__ == "__main__":
    asyncio.run(main())
