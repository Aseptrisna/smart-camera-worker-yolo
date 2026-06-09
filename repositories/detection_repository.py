from datetime import datetime
from bson import ObjectId
from loguru import logger
from services.database import get_db


class DetectionRepository:
    def _collection(self):
        return get_db()["detections"]

    def create(self, data: dict) -> dict:
        try:
            data["detected_at"] = datetime.utcnow()
            result = self._collection().insert_one(data)
            data["_id"] = result.inserted_id
            logger.debug(f"Detection saved: {result.inserted_id}")
            return data
        except Exception as e:
            logger.error(f"Error saving detection: {e}")
            raise

    def find_by_id(self, detection_id: str):
        try:
            return self._collection().find_one({"_id": ObjectId(detection_id)})
        except Exception as e:
            logger.error(f"Error finding detection {detection_id}: {e}")
            return None


detection_repository = DetectionRepository()
