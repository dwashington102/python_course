#!/usr/bin/env python3

from datetime import datetime, time, timedelta, UTC
from zoneinfo import ZoneInfo
import pandas as pd
import re
import requests
from bs4 import BeautifulSoup
import shutil
import subprocess
import sys
import yfinance as yf

# Constants
FINVIZ_NEWS_URL = "https://finviz.com/news.ashx?v=3"
HEADERS = {"User-Agent": "Mozilla/5.0"}
TIME_WINDOW_MINUTES = 30  # Look back 30 minutes


def get_market_status_message(now_et: datetime | None = None) -> str:
    """Return market open/close countdown relative to 9:30 AM and 4:00 PM US Eastern."""
    eastern = ZoneInfo("America/New_York")
    current_et = now_et.astimezone(eastern) if now_et else datetime.now(eastern)

    open_today = datetime.combine(current_et.date(), time(9, 30), tzinfo=eastern)
    close_today = datetime.combine(current_et.date(), time(16, 0), tzinfo=eastern)

    if current_et > close_today:
        target = open_today + timedelta(days=1)
        prefix = "US markets will open in"
    elif current_et >= open_today:
        target = close_today
        prefix = "US markets will close in"
    else:
        target = open_today
        prefix = "US markets will open in"

    total_minutes = max(0, int((target - current_et).total_seconds() // 60))
    hours, minutes = divmod(total_minutes, 60)
    return f"{prefix} {hours}h {minutes}m"


def play_alert(repeats: int = 2) -> None:
    """Play an audible notification when matched ticker symbols are found."""
    sound_commands = []

    for candidate in (
        "/usr/share/sounds/freedesktop/stereo/complete.oga",
        "/usr/share/sounds/freedesktop/stereo/bell.oga",
        "/usr/share/sounds/alsa/Front_Center.wav",
    ):
        if shutil.which("paplay"):
            sound_commands.append(["paplay", candidate])
            break

    if not sound_commands and shutil.which("aplay"):
        for wav in (
            "/usr/share/sounds/alsa/Front_Center.wav",
            "/usr/share/sounds/sound-icons/prompt.wav",
        ):
            sound_commands.append(["aplay", "-q", wav])
            break

    if not sound_commands and shutil.which("play"):
        sound_commands.append(["play", "-q", "-n", "synth", "0.25", "sine", "880"])

    for _ in range(repeats):
        played = False
        for cmd in sound_commands:
            try:
                res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
                if res.returncode == 0:
                    played = True
                    break
            except Exception:
                continue

        if not played:
            # Terminal bell fallback
            sys.stdout.write("\a")
            sys.stdout.flush()


def get_recent_news():
    """Scrape Finviz news and extract tickers from headlines within the last 30 minutes."""
    response = requests.get(FINVIZ_NEWS_URL, headers=HEADERS)
    soup = BeautifulSoup(response.text, "html.parser")
    news_items = soup.select("table.fullview-news-outer tr")

    tickers = set()
    now = datetime.now(UTC)

    for row in news_items:
        time_tag = row.select_one("td:nth-of-type(1)")
        link_tag = row.select_one("a")

        if not time_tag or not link_tag:
            continue

        timestamp = time_tag.text.strip()

        if ':' in timestamp:  # e.g. "12:40PM"
            try:
                news_time_naive = datetime.strptime(timestamp, "%I:%M%p")
                news_time = now.replace(
                    hour=news_time_naive.hour,
                    minute=news_time_naive.minute,
                    second=0,
                    microsecond=0
                )
                # Adjust if future time due to day rollover
                if news_time > now:
                    news_time -= timedelta(days=1)

                if now - news_time > timedelta(minutes=TIME_WINDOW_MINUTES):
                    continue
            except Exception as e:
                print(f"[!] Time parsing error: {e}")
                continue
        else:
            continue  # Skip entries like "Jul-02-25"

        headline = link_tag.text.strip()
        found_tickers = re.findall(r'\b[A-Z]{2,5}\b', headline)

        for ticker in found_tickers:
            tickers.add(ticker)

    return list(tickers)


def get_stock_info(tickers):
    """Retrieve stock price and float using yfinance."""
    matched = []

    for ticker in tickers:
        try:
            stock = yf.Ticker(ticker)
            info = stock.info

            price = info.get('regularMarketPrice')
            float_shares = info.get('floatShares')

            if price is None or float_shares is None:
                continue

            float_millions = float_shares / 1_000_000

            if price >= 5 and float_millions < 11:
                matched.append({
                    "Ticker": ticker,
                    "Company": info.get("shortName", ""),
                    "Price": price,
                    "Float (M)": round(float_millions, 2)
                })
        except Exception as e:
            print(f"[!] Failed for {ticker}: {e}")
            continue

    return pd.DataFrame(matched)


def run_monitor():
    print(f"\n🕒 Scan at {datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    tickers = get_recent_news()
    print(f"📰 Tickers extracted from headlines: {tickers}")

    if tickers:
        df = get_stock_info(tickers)
        if not df.empty:
            print("\n✅ Matched Stocks:\n")
            print(df.to_string(index=False))
            play_alert()
        else:
            print("❌ No matches found with required price and float.")
    else:
        print("❌ No tickers found in the last 30 minutes of news.")
    print(get_market_status_message())


if __name__ == "__main__":
    run_monitor()
