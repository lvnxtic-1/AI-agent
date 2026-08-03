"""
Steve AI Assistant – Vision Module
===================================
Camera capture, face recognition, and image processing capabilities.
"""

import cv2
import numpy as np
import logging
import threading
from pathlib import Path
from typing import Optional, Callable, List, Any
from datetime import datetime
from dataclasses import dataclass

from config import settings, logger, PATHS


@dataclass
class CameraFrame:
    """Represents a captured camera frame."""
    image: np.ndarray
    timestamp: str
    faces_detected: int = 0


class Camera:
    """Camera controller for capturing video frames."""

    def __init__(self, camera_id: int = 0):
        self._camera_id = camera_id
        self._cap: Optional[cv2.VideoCapture] = None
        self._is_running = False
        self._frame_callback: Optional[Callable[[CameraFrame], None]] = None
        self._capture_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._latest_frame: Optional[CameraFrame] = None

        # Face detection cascade
        self._face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )

    def start(self, callback: Optional[Callable[[CameraFrame], None]] = None) -> bool:
        """Start camera capture."""
        try:
            self._cap = cv2.VideoCapture(self._camera_id)
            if not self._cap.isOpened():
                logger.error("Failed to open camera")
                return False

            self._frame_callback = callback
            self._is_running = True
            self._capture_thread = threading.Thread(
                target=self._capture_loop, daemon=True, name="Camera"
            )
            self._capture_thread.start()
            logger.info("Camera started")
            return True

        except Exception as e:
            logger.error(f"Camera start failed: {e}")
            return False

    def _capture_loop(self) -> None:
        """Background loop for capturing frames."""
        while self._is_running and self._cap:
            ret, frame = self._cap.read()
            if not ret:
                continue

            # Detect faces
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = self._face_cascade.detectMultiScale(gray, 1.1, 4)

            camera_frame = CameraFrame(
                image=frame,
                timestamp=datetime.now().isoformat(),
                faces_detected=len(faces),
            )

            with self._lock:
                self._latest_frame = camera_frame

            if self._frame_callback:
                self._frame_callback(camera_frame)

    def get_frame(self) -> Optional[CameraFrame]:
        """Get the latest captured frame."""
        with self._lock:
            return self._latest_frame

    def capture_image(self, filename: Optional[str] = None) -> Optional[Path]:
        """Capture a single image from the camera."""
        try:
            if not self._cap:
                self._cap = cv2.VideoCapture(self._camera_id)

            ret, frame = self._cap.read()
            if not ret:
                return None

            if not filename:
                filename = f"camera_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"

            save_path = PATHS["data"] / "camera" / filename
            save_path.parent.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(save_path), frame)
            logger.info(f"Image captured: {save_path}")
            return save_path

        except Exception as e:
            logger.error(f"Image capture failed: {e}")
            return None

    def stop(self) -> None:
        """Stop camera capture."""
        self._is_running = False
        if self._capture_thread and self._capture_thread.is_alive():
            self._capture_thread.join(timeout=2.0)
        if self._cap:
            self._cap.release()
            self._cap = None
        logger.info("Camera stopped")

    @property
    def is_running(self) -> bool:
        return self._is_running


class FaceRecognizer:
    """Face recognition for authentication and identification."""

    def __init__(self):
        self._known_faces: dict = {}
        self._recognition_enabled = settings.get("face_recognition", False)
        self._encoding_cache: dict = {}

        # Try to load face_recognition library
        try:
            import face_recognition
            self._fr = face_recognition
            self._available = True
        except ImportError:
            self._fr = None
            self._available = False
            logger.warning("face_recognition library not available")

    def register_face(self, name: str, image_path: Path) -> bool:
        """Register a known face."""
        if not self._available:
            return False
        try:
            image = self._fr.load_image_file(str(image_path))
            encodings = self._fr.face_encodings(image)
            if encodings:
                self._known_faces[name] = encodings[0]
                logger.info(f"Face registered: {name}")
                return True
            return False
        except Exception as e:
            logger.error(f"Face registration failed: {e}")
            return False

    def recognize(self, frame: np.ndarray) -> List[dict]:
        """Recognize faces in a frame."""
        if not self._available or not self._recognition_enabled:
            return []

        try:
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            face_locations = self._fr.face_locations(rgb_frame)
            face_encodings = self._fr.face_encodings(rgb_frame, face_locations)

            results = []
            for (top, right, bottom, left), encoding in zip(face_locations, face_encodings):
                matches = self._fr.compare_faces(
                    list(self._known_faces.values()), encoding
                )
                name = "Unknown"
                if True in matches:
                    matched_indices = [i for i, m in enumerate(matches) if m]
                    names = [list(self._known_faces.keys())[i] for i in matched_indices]
                    name = names[0] if names else "Unknown"

                results.append({
                    "name": name,
                    "location": {"top": top, "right": right, "bottom": bottom, "left": left},
                })

            return results

        except Exception as e:
            logger.error(f"Face recognition error: {e}")
            return []

    @property
    def is_available(self) -> bool:
        return self._available


# ─── Global Instances ────────────────────────────────────────────────────────
camera = Camera()
face_recognizer = FaceRecognizer()

