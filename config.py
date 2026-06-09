import os
from dotenv import load_dotenv

load_dotenv()

# Absolute path of this file's directory (worker_yolo/)
_WORKER_DIR = os.path.dirname(os.path.abspath(__file__))


def _resolve(raw: str) -> str:
    """Resolve path relative to worker_yolo/ if it is not absolute."""
    return raw if os.path.isabs(raw) else os.path.normpath(os.path.join(_WORKER_DIR, raw))


class Config:
    # Application
    ENV: str = os.getenv("ENV", "development")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    # RabbitMQ
    RABBITMQ_HOST: str = os.getenv("RABBITMQ_HOST", "localhost")
    RABBITMQ_PORT: int = int(os.getenv("RABBITMQ_PORT", 5672))
    RABBITMQ_USERNAME: str = os.getenv("RABBITMQ_USERNAME", "guest")
    RABBITMQ_PASSWORD: str = os.getenv("RABBITMQ_PASSWORD", "guest")
    RABBITMQ_VHOST: str = os.getenv("RABBITMQ_VHOST", "/")
    RABBITMQ_URL: str = os.getenv("RABBITMQ_URL", "")
    RABBITMQ_QUEUE_CONSUME: str = os.getenv("RABBITMQ_QUEUE_CONSUME", "detection.yolo")
    RABBITMQ_QUEUE_DLQ: str = os.getenv("RABBITMQ_QUEUE_DLQ", "detection.yolo.dlq")
    RABBITMQ_PREFETCH: int = int(os.getenv("RABBITMQ_PREFETCH", 1))
    RABBITMQ_RECONNECT_DELAY: int = int(os.getenv("RABBITMQ_RECONNECT_DELAY", 5))
    RABBITMQ_MAX_RETRIES: int = int(os.getenv("RABBITMQ_MAX_RETRIES", 3))

    # MongoDB
    MONGODB_URI: str = os.getenv("MONGODB_URI", "mongodb://localhost:27017/smart-camera")

    # YOLO
    YOLO_MODEL: str = os.getenv("YOLO_MODEL", "yolov8n.pt")
    YOLO_CONFIDENCE_THRESHOLD: float = float(os.getenv("YOLO_CONFIDENCE_THRESHOLD", 0.5))
    YOLO_DEVICE: str = os.getenv("YOLO_DEVICE", "cpu")

    # Telegram
    TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    TELEGRAM_CHAT_ID: str = os.getenv("TELEGRAM_CHAT_ID", "")

    # Storage — always resolved to absolute paths from worker_yolo/
    TEMP_DIR: str = _resolve(os.getenv("TEMP_DIR", "temp"))
    UPLOAD_DIR: str = _resolve(os.getenv("UPLOAD_DIR", "uploads/detection"))

    def get_rabbitmq_url(self) -> str:
        if self.RABBITMQ_URL:
            return self.RABBITMQ_URL
        from urllib.parse import quote_plus
        vhost = quote_plus(self.RABBITMQ_VHOST)
        return (
            f"amqp://{self.RABBITMQ_USERNAME}:{self.RABBITMQ_PASSWORD}"
            f"@{self.RABBITMQ_HOST}:{self.RABBITMQ_PORT}/{vhost}"
        )


config = Config()
