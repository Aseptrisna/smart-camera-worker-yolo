from bson import ObjectId
from loguru import logger
from services.database import get_db


class RawImageRepository:
    def _collection(self):
        return get_db()["raw_images"]

    def find_by_id(self, raw_image_id: str):
        try:
            doc = self._collection().find_one({"_id": ObjectId(raw_image_id)})
            return doc
        except Exception as e:
            logger.error(f"Error finding raw_image by id {raw_image_id}: {e}")
            return None

    def update_status(self, raw_image_id: str, status: str):
        try:
            result = self._collection().update_one(
                {"_id": ObjectId(raw_image_id)},
                {"$set": {"status": status}},
            )
            logger.debug(f"Updated raw_image {raw_image_id} status to {status}")
            return result.modified_count
        except Exception as e:
            logger.error(f"Error updating raw_image status: {e}")
            raise


raw_image_repository = RawImageRepository()
