import os
import time
import requests
import cv2
import numpy as np
from pathlib import Path
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from config import config


class YoloService:
    def __init__(self):
        self.model = None
        self._load_model()
        os.makedirs(config.TEMP_DIR, exist_ok=True)
        os.makedirs(config.UPLOAD_DIR, exist_ok=True)

    def _load_model(self):
        from ultralytics import YOLO
        model_path = config.YOLO_MODEL
        logger.info(f"Loading YOLO model: {model_path}")
        try:
            self.model = YOLO(model_path)
            logger.info(f"YOLO model loaded successfully: {model_path}")
        except Exception as e:
            logger.error(f"Failed to load YOLO model: {e}")
            raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((requests.RequestException, IOError)),
        reraise=True,
    )
    def download_image(self, image_url: str, filename: str) -> str:
        """Download image from URL and save to temp directory."""
        temp_path = os.path.join(config.TEMP_DIR, filename)
        logger.info(f"Downloading image: {image_url}")

        headers = {
            "User-Agent": "Mozilla/5.0 (SmartCamera Worker)",
        }
        response = requests.get(image_url, timeout=30, headers=headers, stream=True)
        response.raise_for_status()

        with open(temp_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)

        logger.info(f"Image downloaded to: {temp_path}")
        return temp_path

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=5),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )
    def run_inference(self, image_path: str) -> list:
        """Run YOLO inference on image and return list of detected objects."""
        logger.info(f"Running YOLO inference on: {image_path}")

        results = self.model(
            image_path,
            conf=config.YOLO_CONFIDENCE_THRESHOLD,
            device=config.YOLO_DEVICE,
            verbose=False,
        )

        detected_objects = []
        for result in results:
            for box in result.boxes:
                class_id = int(box.cls[0])
                class_name = result.names[class_id]
                confidence = float(box.conf[0])
                x1, y1, x2, y2 = box.xyxy[0].tolist()

                detected_objects.append({
                    "class_name": class_name,
                    "confidence": round(confidence, 4),
                    "bbox": {
                        "x1": round(x1, 2),
                        "y1": round(y1, 2),
                        "x2": round(x2, 2),
                        "y2": round(y2, 2),
                    },
                })

        logger.info(f"Detected {len(detected_objects)} objects")
        return detected_objects

    def annotate_image(self, image_path: str, objects: list, filename: str) -> str:
        """Draw bounding boxes and labels on image, save to uploads/detection/."""
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Cannot read image: {image_path}")

        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.6
        thickness = 2

        # Color map for different classes
        color_map = {}

        for obj in objects:
            class_name = obj["class_name"]
            confidence = obj["confidence"]
            bbox = obj["bbox"]

            x1 = int(bbox["x1"])
            y1 = int(bbox["y1"])
            x2 = int(bbox["x2"])
            y2 = int(bbox["y2"])

            # Assign consistent color per class
            if class_name not in color_map:
                np.random.seed(hash(class_name) % (2**32))
                color_map[class_name] = tuple(np.random.randint(50, 200, 3).tolist())

            color = color_map[class_name]

            # Draw bounding box
            cv2.rectangle(img, (x1, y1), (x2, y2), color, thickness)

            # Draw label background
            label = f"{class_name} ({int(confidence * 100)}%)"
            (text_w, text_h), baseline = cv2.getTextSize(label, font, font_scale, thickness)
            label_y = max(y1 - 5, text_h + 5)
            cv2.rectangle(
                img,
                (x1, label_y - text_h - baseline),
                (x1 + text_w, label_y + baseline),
                color,
                cv2.FILLED,
            )

            # Draw label text
            cv2.putText(
                img, label, (x1, label_y), font, font_scale, (255, 255, 255), thickness
            )

        # Save annotated image
        output_filename = f"detected_{filename}"
        output_path = os.path.join(config.UPLOAD_DIR, output_filename)
        cv2.imwrite(output_path, img)

        logger.info(f"Annotated image saved: {output_path}")
        return output_path

    def cleanup_temp(self, temp_path: str):
        """Remove temporary image file."""
        try:
            if os.path.exists(temp_path):
                os.remove(temp_path)
                logger.debug(f"Temp file removed: {temp_path}")
        except Exception as e:
            logger.warning(f"Failed to remove temp file: {temp_path} — {e}")


yolo_service = YoloService()
