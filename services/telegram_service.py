import os
import requests
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from config import config

_API_BASE = "https://api.telegram.org/bot{token}/{method}"


class TelegramService:
    def __init__(self):
        self.bot_token = config.TELEGRAM_BOT_TOKEN
        self.chat_id = config.TELEGRAM_CHAT_ID

    def _is_configured(self) -> bool:
        return bool(
            self.bot_token and self.chat_id
            and self.bot_token not in ("", "YOUR_BOT_TOKEN_HERE")
            and self.chat_id not in ("", "YOUR_CHAT_ID_HERE")
        )

    def _url(self, method: str) -> str:
        return _API_BASE.format(token=self.bot_token, method=method)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(requests.RequestException),
        reraise=False,
    )
    def send_detection_notification(
        self,
        device_id: str,
        filename: str,
        total_objects: int,
        objects: list,
        image_path: str = None,
    ):
        if not self._is_configured():
            logger.warning("Telegram not configured. Skipping notification.")
            return

        # Build deduplicated object list
        seen: dict = {}
        for obj in objects:
            key = obj["class_name"]
            seen.setdefault(key, []).append(obj["confidence"])

        obj_lines = [
            f"- {cls} ({int(sum(confs)/len(confs)*100)}%)"
            for cls, confs in seen.items()
        ]
        obj_text = "\n".join(obj_lines) if obj_lines else "- (tidak ada)"

        caption = (
            f"\U0001f6a8 *Deteksi Objek*\n\n"
            f"*Device:* {device_id}\n"
            f"*File:* {filename}\n"
            f"*Jumlah Objek:* {total_objects}\n\n"
            f"*Daftar Objek:*\n{obj_text}"
        )

        try:
            if image_path and os.path.exists(image_path):
                with open(image_path, "rb") as photo:
                    resp = requests.post(
                        self._url("sendPhoto"),
                        data={"chat_id": self.chat_id, "caption": caption, "parse_mode": "Markdown"},
                        files={"photo": photo},
                        timeout=30,
                    )
                resp.raise_for_status()
                logger.info(f"Telegram photo notification sent: {filename}")
                return

            # Fallback: text only
            resp = requests.post(
                self._url("sendMessage"),
                json={"chat_id": self.chat_id, "text": caption, "parse_mode": "Markdown"},
                timeout=15,
            )
            resp.raise_for_status()
            logger.info(f"Telegram text notification sent: {filename}")

        except requests.RequestException as e:
            logger.error(f"Telegram notification failed: {e}")
            raise


telegram_service = TelegramService()
