"""
Pose Detector - MediaPipe wrapper with skeleton drawing
"""
import cv2
import mediapipe as mp
import numpy as np
from typing import Optional, Tuple


mp_pose = mp.solutions.pose
mp_drawing = mp.solutions.drawing_utils
mp_drawing_styles = mp.solutions.drawing_styles

# Color palette (BGR)
CLR_SKELETON  = (200, 200, 200)
CLR_JOINT     = (255, 255, 255)
CLR_HIGHLIGHT = (180, 220, 255)   # soft blue-white
CLR_ANGLE_BG  = (20, 20, 20)


class PoseDetector:
    def __init__(self, min_detection_confidence=0.7, min_tracking_confidence=0.7):
        self.pose = mp_pose.Pose(
            static_image_mode=False,
            model_complexity=1,
            smooth_landmarks=True,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )
        self.results = None

    def process(self, frame_rgb: np.ndarray):
        self.results = self.pose.process(frame_rgb)
        return self.results

    def draw_skeleton(self, frame: np.ndarray, is_correct: bool = True) -> np.ndarray:
        if not self.results or not self.results.pose_landmarks:
            return frame

        h, w = frame.shape[:2]
        landmarks = self.results.pose_landmarks.landmark

        # custom connections
        connections = mp_pose.POSE_CONNECTIONS
        color = (100, 220, 100) if is_correct else (80, 80, 220)  # green or red (BGR)

        for conn in connections:
            start_idx, end_idx = conn
            lm_start = landmarks[start_idx]
            lm_end   = landmarks[end_idx]

            if lm_start.visibility < 0.5 or lm_end.visibility < 0.5:
                continue

            sx, sy = int(lm_start.x * w), int(lm_start.y * h)
            ex, ey = int(lm_end.x * w), int(lm_end.y * h)

            # draw thick line with slight transparency effect via color blending
            cv2.line(frame, (sx, sy), (ex, ey), color, 2, cv2.LINE_AA)

        # draw joints
        for lm in landmarks:
            if lm.visibility < 0.5:
                continue
            cx, cy = int(lm.x * w), int(lm.y * h)
            cv2.circle(frame, (cx, cy), 5, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(frame, (cx, cy), 7, color, 1, cv2.LINE_AA)

        return frame

    def draw_angle_badge(self, frame: np.ndarray, point: Tuple[int, int],
                         angle: float, label: str = "") -> np.ndarray:
        x, y = point
        text = f"{angle:.0f}°"
        font = cv2.FONT_HERSHEY_SIMPLEX
        fs = 0.45
        thick = 1
        (tw, th), _ = cv2.getTextSize(text, font, fs, thick)
        pad = 6
        x1, y1 = x - tw // 2 - pad, y - th - pad - 2
        x2, y2 = x + tw // 2 + pad, y + pad

        overlay = frame.copy()
        cv2.rectangle(overlay, (x1, y1), (x2, y2), (15, 15, 15), -1, cv2.LINE_AA)
        cv2.addWeighted(overlay, 0.7, frame, 0.3, 0, frame)
        cv2.putText(frame, text, (x - tw // 2, y), font, fs, (200, 230, 255), thick, cv2.LINE_AA)
        return frame

    def get_landmarks(self):
        if self.results and self.results.pose_landmarks:
            return self.results.pose_landmarks
        return None

    def close(self):
        self.pose.close()
