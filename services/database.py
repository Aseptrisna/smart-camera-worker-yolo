import time
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError
from loguru import logger
from config import config


_client: MongoClient = None
_db = None


def get_db():
    global _client, _db
    if _db is not None:
        return _db

    retries = 0
    max_retries = 5
    while retries < max_retries:
        try:
            _client = MongoClient(
                config.MONGODB_URI,
                serverSelectionTimeoutMS=10000,
                connectTimeoutMS=10000,
                socketTimeoutMS=45000,
                maxPoolSize=10,
            )
            # Ping to verify connection
            _client.admin.command("ping")
            _db = _client.get_default_database()
            logger.info(f"MongoDB connected: {config.MONGODB_URI.split('@')[-1]}")
            _ensure_indexes(_db)
            return _db
        except (ConnectionFailure, ServerSelectionTimeoutError) as e:
            retries += 1
            logger.error(f"MongoDB connection failed (attempt {retries}/{max_retries}): {e}")
            if retries < max_retries:
                time.sleep(5)
    raise RuntimeError("Failed to connect to MongoDB after multiple retries")


def _ensure_indexes(db):
    try:
        db.raw_images.create_index([("filename", ASCENDING)])
        db.raw_images.create_index([("device_id", ASCENDING)])
        db.raw_images.create_index([("received_at", DESCENDING)])
        db.raw_images.create_index([("status", ASCENDING)])

        db.detections.create_index([("filename", ASCENDING)])
        db.detections.create_index([("device_id", ASCENDING)])
        db.detections.create_index([("detected_at", DESCENDING)])
        db.detections.create_index([("objects.class_name", ASCENDING)])

        logger.info("MongoDB indexes ensured")
    except Exception as e:
        logger.warning(f"Failed to create indexes: {e}")
