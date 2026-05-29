"""
Camera Thread - Non-blocking webcam capture with pose processing
"""
import threading
import time
import cv2
import numpy as np
from models.pose_detector import PoseDetector
from exercises.exercise_models import EXERCISE_CLASSES, EXERCISE_CALORIES
from utils.sound_manager import play_rep_sound, play_warning_sound


FRAME_W = 640
FRAME_H = 480


class CameraThread(threading.Thread):
    def __init__(self, camera_index=0):
        super().__init__(daemon=True)
        self.camera_index = camera_index
        self.running = False
        self.paused = False

        # shared state (read from UI thread)
        self.frame_display = None          # annotated frame for display
        self.fps = 0.0
        self.exercise_state = None
        self.calories = 0.0
        self.session_time = 0             # seconds
        self.total_reps_at_pause = 0

        # config
        self.current_exercise_name = "Push-Up"
        self.difficulty = "Beginner"

        self._lock = threading.Lock()
        self._detector = None
        self._exercise = None
        self._cap = None
        self._session_start = None
        self._last_reps = 0
        self._frame_count = 0
        self._fps_start = time.time()
        self._warning_cooldown = 0

    # ── Public API ────────────────────────────────────────────────────────────

    def set_exercise(self, name: str):
        with self._lock:
            self.current_exercise_name = name
            cls = EXERCISE_CLASSES.get(name)
            if cls:
                self._exercise = cls(difficulty=self.difficulty)
                self.calories = 0.0
                self._last_reps = 0

    def set_difficulty(self, diff: str):
        with self._lock:
            self.difficulty = diff
            self.set_exercise(self.current_exercise_name)

    def reset_session(self):
        with self._lock:
            if self._exercise:
                self._exercise.state.reset()
            self.calories = 0.0
            self._last_reps = 0
            self._session_start = time.time() if self.running and not self.paused else None
            self.session_time = 0

    def start_session(self):
        self.paused = False
        self._session_start = time.time()

    def pause_session(self):
        self.paused = True
        if self._session_start:
            self.session_time += int(time.time() - self._session_start)
            self._session_start = None

    def get_snapshot(self):
        """Thread-safe snapshot of current state."""
        with self._lock:
            frame = self.frame_display.copy() if self.frame_display is not None else None
            state = self.exercise_state
            return {
                "frame": frame,
                "fps": self.fps,
                "state": state,
                "calories": self.calories,
                "session_time": self.session_time + (
                    int(time.time() - self._session_start) if self._session_start else 0
                ),
            }

    # ── Thread loop ───────────────────────────────────────────────────────────

    def run(self):
        self._cap = cv2.VideoCapture(self.camera_index)
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_W)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_H)
        self._cap.set(cv2.CAP_PROP_FPS, 30)

        self._detector = PoseDetector()
        self.set_exercise(self.current_exercise_name)
        self.running = True

        while self.running:
            ret, frame = self._cap.read()
            if not ret:
                time.sleep(0.033)
                continue

            frame = cv2.flip(frame, 1)
            h, w = frame.shape[:2]

            # FPS calc
            self._frame_count += 1
            elapsed = time.time() - self._fps_start
            if elapsed >= 0.5:
                self.fps = round(self._frame_count / elapsed, 1)
                self._frame_count = 0
                self._fps_start = time.time()

            if self.paused:
                # just show frozen frame with PAUSED overlay
                self._overlay_paused(frame)
                with self._lock:
                    self.frame_display = frame
                time.sleep(0.033)
                continue

            # pose processing
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = self._detector.process(rgb)
            landmarks = self._detector.get_landmarks()

            state = None
            if landmarks and self._exercise:
                with self._lock:
                    state = self._exercise.process(landmarks, w, h)
                    self.exercise_state = state

                    # calories update
                    cal_per_rep = EXERCISE_CALORIES.get(self.current_exercise_name, 0.25)
                    new_reps = state.reps - self._last_reps
                    if new_reps > 0:
                        self.calories += new_reps * cal_per_rep
                        self._last_reps = state.reps
                        threading.Thread(target=play_rep_sound, daemon=True).start()

                    # warning sound for bad form
                    if not state.is_correct_form and self._warning_cooldown <= 0:
                        threading.Thread(target=play_warning_sound, daemon=True).start()
                        self._warning_cooldown = 30

                if self._warning_cooldown > 0:
                    self._warning_cooldown -= 1

                # draw skeleton
                correct = state.is_correct_form if state else True
                frame = self._detector.draw_skeleton(frame, is_correct=correct)

                # draw angle badge near elbow
                self._draw_angle_near_joint(frame, landmarks, w, h,
                                            state.angle_display if state else 0)

            # subtle vignette
            frame = self._apply_vignette(frame)

            with self._lock:
                self.frame_display = frame

        self._detector.close()
        self._cap.release()

    def stop(self):
        self.running = False

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _apply_vignette(self, frame: np.ndarray) -> np.ndarray:
        h, w = frame.shape[:2]
        Y = np.linspace(-1, 1, h)[:, None]
        X = np.linspace(-1, 1, w)[None, :]
        mask = 1 - np.clip((X**2 + Y**2) * 0.4, 0, 0.55)
        mask = (mask * 255).astype(np.uint8)
        mask_3ch = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
        return cv2.multiply(frame, mask_3ch, scale=1/255.0).astype(np.uint8)

    def _overlay_paused(self, frame: np.ndarray):
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (frame.shape[1], frame.shape[0]), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.5, frame, 0.5, 0, frame)
        cv2.putText(frame, "PAUSED", (frame.shape[1]//2 - 80, frame.shape[0]//2),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.5, (200, 200, 200), 2, cv2.LINE_AA)

    def _draw_angle_near_joint(self, frame, landmarks, w, h, angle):
        from exercises.exercise_models import MP
        try:
            lm = landmarks.landmark[MP["left_elbow"]]
            x, y = int(lm.x * w), int(lm.y * h)
            self._detector.draw_angle_badge(frame, (x, y - 20), angle)
        except Exception:
            pass
