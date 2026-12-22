#!/usr/bin/env python3
'''
Web scrape testing

Sites:
x_pa
'''
import logging
import random
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

LOG_FILE = Path("/var/tmp/headless_pull.log")
REFERER = "https://www.xpaja.net/"
ARCHIVE_DIR = Path.cwd() / "archive"

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/119.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
]


def setup_logging(log_file: Path = LOG_FILE) -> logging.Logger:
    try:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        log_file.touch(exist_ok=True)
    except OSError:
        print("Unable to create log file...exit(102)")
        sys.exit(102)

    logging.basicConfig(
        filename=str(log_file),
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    return logging.getLogger(__name__)


def confirm_urls_file(filename: str = "urls.txt") -> Path:
    path = Path.cwd() / filename
    if not path.is_file():
        print("Unable to locate urls.txt...exit(101)")
        sys.exit(101)
    return path


def ensure_archive_dir(archive_dir: Path = ARCHIVE_DIR) -> Path:
    try:
        archive_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        print("Unable to create archive directory...exit(103)")
        sys.exit(103)
    return archive_dir


def read_urls(urls_file: Path) -> list[str]:
    with open(urls_file, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


def extract_video_url(page_url: str, user_agent: str, logger: logging.Logger) -> str | None:
    video_url = None

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(user_agent=user_agent)
        page = context.new_page()

        def handle_request(request):
            nonlocal video_url
            if video_url:
                return
            url = request.url
            if ".mp4" in url or ".m3u8" in url:
                video_url = url
                logger.info(f"Captured video URL: {video_url}")

        page.on("request", handle_request)

        try:
            page.goto(page_url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(8000)
        except Exception as e:
            logger.error(f"Failed to load {page_url}: {e}")
        finally:
            browser.close()

    return video_url


def download_video(video_url: str, user_agent: str, archive_dir: Path, logger: logging.Logger) -> bool:
    dts = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = str(archive_dir / f"{dts}.mp4")

    cmd = [
        "yt-dlp",
        "--referer", REFERER,
        "--user-agent", user_agent,
        "--output", output_path,
        "--no-playlist",
        "--retries", "3",
        "--fragment-retries", "3",
        video_url,
    ]

    logger.info(f"Running yt-dlp command: {' '.join(cmd)}")

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
        if result.returncode != 0:
            logger.error(f"yt-dlp failed ({result.returncode}): {result.stderr.strip()}")
            return False
        logger.info(f"Downloaded: {archive_dir / f'{dts}.mp4'}")
        return True
    except subprocess.TimeoutExpired:
        logger.error(f"yt-dlp timed out for {video_url}")
        return False
    except FileNotFoundError:
        logger.error("yt-dlp executable not found. Install with: pip install yt-dlp")
        return False
    except Exception as e:
        logger.error(f"Download failed for {video_url}: {e}")
        return False


def main():
    logger = setup_logging()
    logger.info("Script started")

    urls_file = confirm_urls_file()
    archive_dir = ensure_archive_dir()
    logger.info(f"Archive directory: {archive_dir}")

    urls = read_urls(urls_file)
    logger.info(f"Loaded {len(urls)} URLs from {urls_file}")

    for page_url in urls:
        logger.info(f"Processing: {page_url}")

        user_agent = random.choice(USER_AGENTS)
        logger.info(f"Selected UA: {user_agent}")

        video_url = extract_video_url(page_url, user_agent, logger)

        if not video_url:
            logger.warning(f"No video URL found for: {page_url}")
            continue

        success = download_video(video_url, user_agent, archive_dir, logger)

        if success:
            delay = random.randint(1, 13)
            logger.info(f"Sleeping {delay} seconds before next request")
            time.sleep(delay)


if __name__ == "__main__":
    main()