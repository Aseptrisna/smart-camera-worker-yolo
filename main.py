import sys
import json
import signal
import time

import logger  # noqa: F401 — sets up loguru handlers
from loguru import logger as log
from config import config
from services.database import get_db
from services.rabbitmq import rabbitmq_service
from services.yolo_service import yolo_service
from services.telegram_service import telegram_service
from repositories.raw_image_repository import raw_image_repository
from repositories.detection_repository import detection_repository


def process_message(channel, method, properties, body):
    """Process a single detection.yolo message."""
    delivery_tag = method.delivery_tag
    attempt = 0
    max_retries = config.RABBITMQ_MAX_RETRIES

    raw = body.decode("utf-8")
    log.info(f"Message received from detection.yolo | body={raw[:200]}")

    while attempt <= max_retries:
        attempt += 1
        try:
            payload = json.loads(raw)

            raw_image_id = payload.get("raw_image_id")
            filename = payload.get("filename")
            device_id = payload.get("device_id")
            image_url = payload.get("image_url")

            if not all([raw_image_id, filename, device_id, image_url]):
                raise ValueError(f"Incomplete payload: {payload}")

            log.info(f"Processing: filename={filename} device={device_id}")

            # 1. Download image
            temp_path = yolo_service.download_image(image_url, filename)

            # 2. Run YOLO inference
            detected_objects = yolo_service.run_inference(temp_path)

            # 3. Annotate image
            annotated_path = None
            if detected_objects:
                annotated_path = yolo_service.annotate_image(temp_path, detected_objects, filename)

            # 4. Save detection to MongoDB
            detection_doc = {
                "raw_image_id": raw_image_id,
                "filename": filename,
                "device_id": device_id,
                "original_image_url": image_url,
                "detected_image_path": annotated_path,
                "total_objects": len(detected_objects),
                "objects": detected_objects,
            }
            saved_detection = detection_repository.create(detection_doc)

            log.info(
                f"Detection saved: id={saved_detection['_id']} "
                f"objects={len(detected_objects)}"
            )

            # 5. Update raw_image status to completed
            raw_image_repository.update_status(raw_image_id, "completed")

            # 6. Send Telegram notification if objects detected
            if detected_objects:
                telegram_service.send_detection_notification(
                    device_id=device_id,
                    filename=filename,
                    total_objects=len(detected_objects),
                    objects=detected_objects,
                    image_path=annotated_path,
                )

            # 7. Cleanup temp file
            yolo_service.cleanup_temp(temp_path)

            # Ack message
            rabbitmq_service.ack(channel, delivery_tag)
            log.info(f"Message acked: filename={filename}")
            return

        except Exception as e:
            log.error(
                f"Error processing message (attempt {attempt}/{max_retries}): {e}"
            )
            if attempt <= max_retries:
                wait_sec = 2 ** attempt
                log.warning(f"Retrying in {wait_sec}s...")
                time.sleep(wait_sec)
            else:
                log.error("Max retries reached. Sending to DLQ.")
                raw_image_id = None
                try:
                    payload = json.loads(raw)
                    raw_image_id = payload.get("raw_image_id")
                except Exception:
                    pass

                if raw_image_id:
                    try:
                        raw_image_repository.update_status(raw_image_id, "failed")
                    except Exception:
                        pass

                rabbitmq_service.nack(channel, delivery_tag, requeue=False)
                return


def main():
    log.info("=== YOLO Detection Worker Starting ===")

    # Connect MongoDB
    get_db()

    # Connect RabbitMQ
    rabbitmq_service.connect()

    # Start consuming
    log.info("=== YOLO Detection Worker Running ===")

    def handle_shutdown(signum, frame):
        log.info(f"Received signal {signum}. Shutting down...")
        rabbitmq_service.close()
        sys.exit(0)

    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)

    while True:
        try:
            rabbitmq_service.consume(process_message)
        except Exception as e:
            log.error(f"Consumer loop error: {e}. Reconnecting...")
            try:
                rabbitmq_service.reconnect()
            except Exception as re:
                log.error(f"Reconnect failed: {re}. Retrying in 10s...")
                time.sleep(10)


if __name__ == "__main__":
    main()
