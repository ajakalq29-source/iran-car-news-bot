
import os
import json
import re
import hashlib
import html
import requests
import feedparser

from urllib.parse import quote_plus

BOT_TOKEN = os.getenv("BOT_TOKEN")
CHANNEL_ID = os.getenv("CHANNEL_ID")

STATE_FILE = "data.json"

SOURCES = [
    ("اخبار خودرو", "https://www.pedal.ir/feed/"),
    ("اخبار خودرو", "https://car.ir/feed"),
]

SEARCHES = [
    ("طرح فروش خودرو", "طرح فروش خودرو ایران"),
    ("بخشنامه فروش", "بخشنامه فروش خودرو ایران"),
    ("ثبت نام خودرو", "ثبت نام خودرو ایران"),
    ("اخبار خودروسازان", "اخبار ایران خودرو سایپا خودروسازان"),
]

def load_state():
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return []

def save_state(items):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(items[-500:], f, ensure_ascii=False)

def clean_text(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    value = html.unescape(value)
    return " ".join(value.split())[:500]

def send_message(message):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    response = requests.post(
        url,
        data={
            "chat_id": CHANNEL_ID,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        },
        timeout=20
    )

    response.raise_for_status()

    result = response.json()

    if not result.get("ok"):
        raise Exception("Telegram API error")

def get_feeds():
    feeds = list(SOURCES)

    for category, query in SEARCHES:
        url = (
            "https://news.google.com/rss/search?q="
            + quote_plus(query)
            + "&hl=fa&gl=IR&ceid=IR:fa"
        )
        feeds.append((category, url))

    return feeds

def main():
    if not BOT_TOKEN or not CHANNEL_ID:
        raise ValueError("Missing Telegram secrets")

    sent = load_state()
    sent_set = set(sent)

    new_items = []

    for category, url in get_feeds():
        try:
            response = requests.get(
                url,
                timeout=25,
                headers={"User-Agent": "IranCarNewsBot/1.0"}
            )
            response.raise_for_status()

            feed = feedparser.parse(response.content)

            for entry in feed.entries[:20]:
                title = clean_text(entry.get("title", ""))
                link = entry.get("link", "")

                if not title or not link:
                    continue

                key = hashlib.sha256(
                    link.encode("utf-8")
                ).hexdigest()

                if key in sent_set:
                    continue

                summary = clean_text(
                    entry.get("summary", "")
                )

                new_items.append({
                    "key": key,
                    "category": category,
                    "title": title,
                    "summary": summary,
                    "link": link
                })

        except Exception as error:
            print("Feed error:", error)

    # انتشار قدیمی‌ترها قبل از خبرهای جدیدتر
    new_items = new_items[:5]

    for item in new_items:
        title = html.escape(item["title"])
        summary = html.escape(item["summary"])
        link = html.escape(item["link"], quote=True)

        message = (
            "🚗 <b>IranCarNews24</b>\n"
            "━━━━━━━━━━━━━━\n"
            f"📌 <b>{html.escape(item['category'])}</b>\n\n"
            f"<b>{title}</b>\n\n"
            f"{summary}\n\n"
            f"🔗 <a href=\"{link}\">مشاهده منبع خبر</a>\n"
            "━━━━━━━━━━━━━━\n"
            "📢 @IranCarNews24"
        )

        try:
            send_message(message)
            sent.append(item["key"])
            sent_set.add(item["key"])
            print("Published:", item["title"])

        except Exception as error:
            print("Telegram error:", error)

    save_state(sent)

    print("Bot finished successfully.")

if __name__ == "__main__":
    main()
