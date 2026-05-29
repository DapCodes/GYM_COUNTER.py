# AI Gym Counter 🏋️

**Realtime Motion Tracking System** — Portfolio-grade Python AI fitness app

---

## Quick Start

```bash
# 1. Clone / extract project
cd ai_gym_counter

# 2. Run the one-step installer  ← solves the venv/pip issue automatically
python3 setup.py

# 3. Launch
./run.sh          # Linux / macOS
run.bat           # Windows
```

`setup.py` creates an isolated virtual environment (`./venv`), installs all
dependencies inside it, and generates `run.sh` / `run.bat` launcher scripts.
No `--break-system-packages`, no sudo, no conflicts.

---

## Manual install (alternative)

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

---

## Features

| Feature | Detail |
|---|---|
| **5 Exercises** | Push-Up · Squat · Bicep Curl · Shoulder Press · Sit-Up |
| **AI Pose Tracking** | MediaPipe Pose — 33 landmarks at 30 fps |
| **Auto Rep Counter** | Angle-based joint threshold detection |
| **Form Feedback** | Live posture correction overlaid on video |
| **3 Difficulty Levels** | Beginner / Intermediate / Advanced |
| **Session Stats** | Reps · Calories · Accuracy · Timer |
| **Workout History** | SQLite database, paginated table view |
| **Analytics** | Weekly bar chart + exercise distribution donut |
| **Sound Cues** | Minimal pygame audio on rep / warning / session end |
| **Dark UI** | Premium dark dashboard, animated rings, flash cards |

---

## Project Structure

```
ai_gym_counter/
├── main.py                     # App entry point + full Tkinter UI
├── setup.py                    # One-step venv + dependency installer
├── requirements.txt
├── README.md
├── exercises/
│   └── exercise_models.py      # Rep logic + angle calculation per exercise
├── models/
│   └── pose_detector.py        # MediaPipe wrapper + skeleton drawing
├── utils/
│   ├── camera_thread.py        # Non-blocking webcam + pose processing thread
│   └── sound_manager.py        # pygame audio cues
├── database/
│   └── db_manager.py           # SQLite session persistence + analytics queries
└── assets/
    └── workout_history.db      # Auto-created on first run
```

---

## How It Works

1. **Pose Estimation** — MediaPipe detects 33 body landmarks per frame via TFLite
2. **Angle Calculation** — `calculate_angle(A, B, C)` using `arctan2` on joint triplets
3. **Rep Logic** — Threshold crossing (DOWN → UP) increments counter
4. **Form Analysis** — Secondary angle checks flag posture issues in real time

### Angle Thresholds (Intermediate)

| Exercise | Joint | Down | Up |
|---|---|---|---|
| Push-Up | Shoulder→Elbow→Wrist | < 90° | > 160° |
| Squat | Hip→Knee→Ankle | < 95° | > 165° |
| Bicep Curl | Shoulder→Elbow→Wrist | > 160° | < 40° |
| Shoulder Press | Shoulder→Elbow→Wrist | < 90° | > 165° |
| Sit-Up | Shoulder→Hip→Knee | > 160° | < 70° |

---

## Stack

| Layer | Technology |
|---|---|
| Computer Vision | OpenCV 4.8+ |
| Pose AI | MediaPipe 0.10.13 (TFLite) |
| GUI | Tkinter (stdlib) |
| Charts | Matplotlib |
| Audio | pygame mixer |
| Database | SQLite3 (stdlib) |
| Image bridge | Pillow |

---

## Requirements

- Python 3.9+
- Webcam connected
- ~500 MB disk (venv + models)

