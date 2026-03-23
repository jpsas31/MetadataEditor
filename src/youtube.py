from queue import Queue

import yt_dlp

from src.logging_config import setup_logging

logger = setup_logging(__name__)


class YoutubeLogger:
    def __init__(self, message_queue):
        logger.info(f"YoutubeLogger initialized with message_queue: {message_queue}")
        self.message_queue = message_queue

    def debug(self, msg):
        logger.info(f"YoutubeLogger debug: {msg}")
        self.message_queue.put(msg)

    def warning(self, msg):
        logger.info(f"YoutubeLogger warning: {msg}")
        self.message_queue.put(msg)

    def error(self, msg):
        logger.info(f"YoutubeLogger error: {msg}")
        self.message_queue.put(msg)


class Youtube:
    def __init__(self, parent):
        self.parent = parent
        self.message_queue = Queue()
        logger.info(f"Youtube initialized with parent: {self.parent}")

    def end_hook(self, d):
        if d["status"] == "finished":
            self.message_queue.put("Download is Done")
            logger.info("Download is Done")

    def youtube_descarga(self, link):
        download_options = {
            "format": "bestaudio/best",
            "no_warnings": True,
            "ignoreerrors": False,  # Turn off to see the actual error trace
            "logger": YoutubeLogger(self.message_queue),
            "outtmpl": "%(title)s.%(ext)s",
            # 1. Use a real browser session
            "cookiesfrombrowser": ("chrome",),
            # 2. Use mobile clients which are less restricted
            "extractor_args": {"youtube": {"player_client": ["ios", "android", "mweb"]}},
            "progress_hooks": [self.end_hook],
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }
            ],
        }

        with yt_dlp.YoutubeDL(download_options) as ydl:
            # Avoid removing cache every single time; it looks bot-like
            try:
                ydl.download([link])
            except Exception as e:
                logger.error(f"Download failed: {e}")
                raise
