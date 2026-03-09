import cv2
import face_recognition
import numpy as np
from typing import List, Optional, Tuple

from config.settings import CAMERA_INDEX, FACE_DISTANCE_THRESHOLD


class FaceRecognizer:
    def __init__(self) -> None:
        self.camera = cv2.VideoCapture(CAMERA_INDEX)

    def release(self) -> None:
        if self.camera.isOpened():
            self.camera.release()

    def capture_frame(self) -> Optional[np.ndarray]:
        if not self.camera.isOpened():
            return None
        ret, frame = self.camera.read()
        if not ret:
            return None
        return frame

    def encode_face(self, frame: np.ndarray) -> Optional[np.ndarray]:
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        face_locations = face_recognition.face_locations(rgb_frame)
        if not face_locations:
            return None
        face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)
        return face_encodings[0] if face_encodings else None

    def match_face(
        self, face_encoding: np.ndarray, known_encodings: List[Tuple[int, np.ndarray]]
    ) -> Optional[int]:
        if not known_encodings:
            return None
        ids, encodings = zip(*known_encodings)
        distances = face_recognition.face_distance(np.array(encodings), face_encoding)
        best_match_index = np.argmin(distances)
        if distances[best_match_index] <= FACE_DISTANCE_THRESHOLD:
            return ids[best_match_index]
        return None
