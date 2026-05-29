"""
Exercise Models - Pose angle calculation and rep counting logic
"""
import numpy as np
from dataclasses import dataclass, field
from typing import Optional, Tuple


def calculate_angle(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> float:
    """Calculate angle at point B given three 2D/3D points A, B, C."""
    a, b, c = np.array(a[:2]), np.array(b[:2]), np.array(c[:2])
    radians = np.arctan2(c[1] - b[1], c[0] - b[0]) - np.arctan2(a[1] - b[1], a[0] - b[0])
    angle = np.abs(np.degrees(radians))
    return 360 - angle if angle > 180 else angle


def get_landmark_coords(landmarks, idx, w, h) -> Optional[np.ndarray]:
    if landmarks and idx < len(landmarks.landmark):
        lm = landmarks.landmark[idx]
        return np.array([lm.x * w, lm.y * h, lm.z])
    return None


@dataclass
class ExerciseState:
    name: str
    reps: int = 0
    stage: str = "—"          # UP / DOWN / READY
    accuracy: float = 100.0
    form_feedback: str = "Ready"
    angle_display: float = 0.0
    is_correct_form: bool = True
    # internal
    _accuracy_history: list = field(default_factory=list)

    def reset(self):
        self.reps = 0
        self.stage = "—"
        self.accuracy = 100.0
        self.form_feedback = "Ready"
        self.angle_display = 0.0
        self.is_correct_form = True
        self._accuracy_history.clear()

    def _update_accuracy(self, score: float):
        self._accuracy_history.append(score)
        if len(self._accuracy_history) > 30:
            self._accuracy_history.pop(0)
        self.accuracy = round(np.mean(self._accuracy_history), 1)


# ─── MediaPipe landmark indices ────────────────────────────────────────────────
MP = {
    "nose": 0, "left_shoulder": 11, "right_shoulder": 12,
    "left_elbow": 13, "right_elbow": 14,
    "left_wrist": 15, "right_wrist": 16,
    "left_hip": 23, "right_hip": 24,
    "left_knee": 25, "right_knee": 26,
    "left_ankle": 27, "right_ankle": 28,
}


class PushUpExercise:
    NAME = "Push-Up"
    CALORIES_PER_REP = 0.32

    # angle thresholds per difficulty
    THRESHOLDS = {
        "Beginner":     {"down": 100, "up": 155},
        "Intermediate": {"down":  90, "up": 160},
        "Advanced":     {"down":  80, "up": 165},
    }

    def __init__(self, difficulty="Beginner"):
        self.state = ExerciseState(name=self.NAME)
        self.difficulty = difficulty

    def process(self, landmarks, w, h) -> ExerciseState:
        th = self.THRESHOLDS.get(self.difficulty, self.THRESHOLDS["Beginner"])

        # use left arm landmarks, fallback to right
        shoulder = get_landmark_coords(landmarks, MP["left_shoulder"], w, h)
        elbow    = get_landmark_coords(landmarks, MP["left_elbow"], w, h)
        wrist    = get_landmark_coords(landmarks, MP["left_wrist"], w, h)
        hip      = get_landmark_coords(landmarks, MP["left_hip"], w, h)

        if shoulder is None or elbow is None or wrist is None:
            self.state.form_feedback = "Cannot Detect Pose"
            return self.state

        angle = calculate_angle(shoulder, elbow, wrist)
        self.state.angle_display = round(angle, 1)

        # rep logic
        if angle < th["down"]:
            self.state.stage = "DOWN"
        if angle > th["up"] and self.state.stage == "DOWN":
            self.state.stage = "UP"
            self.state.reps += 1

        # form feedback
        score = 100.0
        if hip is not None:
            body_angle = calculate_angle(shoulder, hip, np.array([hip[0], hip[1] + 1, 0]))
            if body_angle < 160:
                self.state.form_feedback = "Straighten Body"
                score = max(score - 25, 0)
            else:
                self.state.form_feedback = "Perfect Form ✓" if self.state.stage == "DOWN" else "Good Position"
        else:
            self.state.form_feedback = "Good Form"

        self.state.is_correct_form = score >= 75
        self.state._update_accuracy(score)
        return self.state


class SquatExercise:
    NAME = "Squat"
    CALORIES_PER_REP = 0.40

    THRESHOLDS = {
        "Beginner":     {"down": 110, "up": 160},
        "Intermediate": {"down":  95, "up": 165},
        "Advanced":     {"down":  80, "up": 170},
    }

    def __init__(self, difficulty="Beginner"):
        self.state = ExerciseState(name=self.NAME)
        self.difficulty = difficulty

    def process(self, landmarks, w, h) -> ExerciseState:
        th = self.THRESHOLDS.get(self.difficulty, self.THRESHOLDS["Beginner"])

        hip   = get_landmark_coords(landmarks, MP["left_hip"], w, h)
        knee  = get_landmark_coords(landmarks, MP["left_knee"], w, h)
        ankle = get_landmark_coords(landmarks, MP["left_ankle"], w, h)

        if hip is None or knee is None or ankle is None:
            self.state.form_feedback = "Cannot Detect Pose"
            return self.state

        angle = calculate_angle(hip, knee, ankle)
        self.state.angle_display = round(angle, 1)

        if angle < th["down"]:
            self.state.stage = "DOWN"
        if angle > th["up"] and self.state.stage == "DOWN":
            self.state.stage = "UP"
            self.state.reps += 1

        score = 100.0
        if angle < th["down"] - 20:
            self.state.form_feedback = "Good Depth ✓"
        elif self.state.stage == "DOWN" and angle > th["down"] + 15:
            self.state.form_feedback = "Go Lower"
            score = 70
        else:
            self.state.form_feedback = "Keep Going"

        self.state.is_correct_form = score >= 75
        self.state._update_accuracy(score)
        return self.state


class BicepCurlExercise:
    NAME = "Bicep Curl"
    CALORIES_PER_REP = 0.18

    THRESHOLDS = {
        "Beginner":     {"down": 150, "up": 50},
        "Intermediate": {"down": 160, "up": 40},
        "Advanced":     {"down": 165, "up": 30},
    }

    def __init__(self, difficulty="Beginner"):
        self.state = ExerciseState(name=self.NAME)
        self.difficulty = difficulty

    def process(self, landmarks, w, h) -> ExerciseState:
        th = self.THRESHOLDS.get(self.difficulty, self.THRESHOLDS["Beginner"])

        shoulder = get_landmark_coords(landmarks, MP["right_shoulder"], w, h)
        elbow    = get_landmark_coords(landmarks, MP["right_elbow"], w, h)
        wrist    = get_landmark_coords(landmarks, MP["right_wrist"], w, h)

        if shoulder is None or elbow is None or wrist is None:
            self.state.form_feedback = "Cannot Detect Pose"
            return self.state

        angle = calculate_angle(shoulder, elbow, wrist)
        self.state.angle_display = round(angle, 1)

        if angle > th["down"]:
            self.state.stage = "DOWN"
        if angle < th["up"] and self.state.stage == "DOWN":
            self.state.stage = "UP"
            self.state.reps += 1

        score = 100.0
        if angle < th["up"] + 10:
            self.state.form_feedback = "Full Contraction ✓"
        elif angle > th["down"] - 10 and self.state.stage == "DOWN":
            self.state.form_feedback = "Full Extension ✓"
        else:
            self.state.form_feedback = "Control the Rep"

        self.state.is_correct_form = score >= 75
        self.state._update_accuracy(score)
        return self.state


class ShoulderPressExercise:
    NAME = "Shoulder Press"
    CALORIES_PER_REP = 0.28

    THRESHOLDS = {
        "Beginner":     {"down": 100, "up": 160},
        "Intermediate": {"down":  90, "up": 165},
        "Advanced":     {"down":  80, "up": 170},
    }

    def __init__(self, difficulty="Beginner"):
        self.state = ExerciseState(name=self.NAME)
        self.difficulty = difficulty

    def process(self, landmarks, w, h) -> ExerciseState:
        th = self.THRESHOLDS.get(self.difficulty, self.THRESHOLDS["Beginner"])

        shoulder = get_landmark_coords(landmarks, MP["left_shoulder"], w, h)
        elbow    = get_landmark_coords(landmarks, MP["left_elbow"], w, h)
        wrist    = get_landmark_coords(landmarks, MP["left_wrist"], w, h)

        if shoulder is None or elbow is None or wrist is None:
            self.state.form_feedback = "Cannot Detect Pose"
            return self.state

        angle = calculate_angle(shoulder, elbow, wrist)
        self.state.angle_display = round(angle, 1)

        if angle < th["down"]:
            self.state.stage = "DOWN"
        if angle > th["up"] and self.state.stage == "DOWN":
            self.state.stage = "UP"
            self.state.reps += 1

        if angle > th["up"] - 10:
            self.state.form_feedback = "Arms Extended ✓"
        elif angle < th["down"] + 10:
            self.state.form_feedback = "Elbows Lowered ✓"
        else:
            self.state.form_feedback = "Steady Press"

        self.state._update_accuracy(100.0)
        self.state.is_correct_form = True
        return self.state


class SitUpExercise:
    NAME = "Sit-Up"
    CALORIES_PER_REP = 0.25

    THRESHOLDS = {
        "Beginner":     {"down": 150, "up": 80},
        "Intermediate": {"down": 160, "up": 70},
        "Advanced":     {"down": 165, "up": 60},
    }

    def __init__(self, difficulty="Beginner"):
        self.state = ExerciseState(name=self.NAME)
        self.difficulty = difficulty

    def process(self, landmarks, w, h) -> ExerciseState:
        th = self.THRESHOLDS.get(self.difficulty, self.THRESHOLDS["Beginner"])

        shoulder = get_landmark_coords(landmarks, MP["left_shoulder"], w, h)
        hip      = get_landmark_coords(landmarks, MP["left_hip"], w, h)
        knee     = get_landmark_coords(landmarks, MP["left_knee"], w, h)

        if shoulder is None or hip is None or knee is None:
            self.state.form_feedback = "Cannot Detect Pose"
            return self.state

        angle = calculate_angle(shoulder, hip, knee)
        self.state.angle_display = round(angle, 1)

        if angle > th["down"]:
            self.state.stage = "DOWN"
        if angle < th["up"] and self.state.stage == "DOWN":
            self.state.stage = "UP"
            self.state.reps += 1

        if angle < th["up"] + 10:
            self.state.form_feedback = "Full Crunch ✓"
        elif angle > th["down"] - 10:
            self.state.form_feedback = "Lie Back ✓"
        else:
            self.state.form_feedback = "Keep Core Tight"

        self.state._update_accuracy(100.0)
        self.state.is_correct_form = True
        return self.state


# Registry
EXERCISE_CLASSES = {
    "Push-Up":       PushUpExercise,
    "Squat":         SquatExercise,
    "Bicep Curl":    BicepCurlExercise,
    "Shoulder Press":ShoulderPressExercise,
    "Sit-Up":        SitUpExercise,
}

EXERCISE_CALORIES = {
    "Push-Up":        PushUpExercise.CALORIES_PER_REP,
    "Squat":          SquatExercise.CALORIES_PER_REP,
    "Bicep Curl":     BicepCurlExercise.CALORIES_PER_REP,
    "Shoulder Press": ShoulderPressExercise.CALORIES_PER_REP,
    "Sit-Up":         SitUpExercise.CALORIES_PER_REP,
}
