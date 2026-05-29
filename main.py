"""
AI Gym Counter — Main Application UI
Clean, dark, premium fitness dashboard
"""
import sys
import os
import time
import math
import threading
from datetime import datetime
from pathlib import Path

# Ensure project root is on path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

import tkinter as tk
from tkinter import font as tkfont
import cv2
from PIL import Image, ImageTk
import numpy as np

from utils.camera_thread import CameraThread
from utils.sound_manager import play_start_sound, play_session_complete
from database.db_manager import save_session, get_all_sessions, get_weekly_stats, get_summary_stats


# ── Color palette ─────────────────────────────────────────────────────────────
BG_DEEP     = "#0c0c0c"
BG_MAIN     = "#111111"
BG_CARD     = "#181818"
BG_CARD2    = "#1e1e1e"
BG_HOVER    = "#222222"
ACCENT_W    = "#f0f0f0"
ACCENT_DIM  = "#888888"
ACCENT_BLUE = "#7eb8d4"
ACCENT_BLUE2= "#4a9aba"
GREEN       = "#4ade80"
RED         = "#f87171"
YELLOW      = "#fbbf24"
BORDER      = "#2a2a2a"
TEXT_MAIN   = "#eeeeee"
TEXT_SUB    = "#888888"
TEXT_MUTED  = "#555555"

EXERCISES   = ["Push-Up", "Squat", "Bicep Curl", "Shoulder Press", "Sit-Up"]
DIFFICULTIES= ["Beginner", "Intermediate", "Advanced"]


class RingCanvas(tk.Canvas):
    """Animated progress ring widget."""

    def __init__(self, parent, size=80, color=ACCENT_BLUE, **kw):
        super().__init__(parent, width=size, height=size,
                         bg=BG_CARD, highlightthickness=0, **kw)
        self.size = size
        self.color = color
        self._value = 0.0       # 0-1
        self._label = ""
        self._sub_label = ""
        self._target = 0.0
        self._draw()

    def set_value(self, value: float, label: str = "", sub: str = ""):
        self._target = max(0.0, min(1.0, value))
        self._label = label
        self._sub_label = sub
        self._animate()

    def _animate(self):
        diff = self._target - self._value
        if abs(diff) > 0.005:
            self._value += diff * 0.2
            self._draw()
            self.after(16, self._animate)
        else:
            self._value = self._target
            self._draw()

    def _draw(self):
        self.delete("all")
        s = self.size
        pad = 8
        r = s // 2
        cx, cy = r, r

        # background track
        self.create_oval(pad, pad, s - pad, s - pad,
                         outline="#2a2a2a", width=4)

        # progress arc
        extent = self._value * 359.9
        if extent > 0:
            self.create_arc(pad, pad, s - pad, s - pad,
                            start=90, extent=-extent,
                            outline=self.color, width=4, style="arc")

        # center text
        if self._label:
            self.create_text(cx, cy - 3, text=self._label,
                             fill=ACCENT_W, font=("Arial", 12, "bold"))
        if self._sub_label:
            self.create_text(cx, cy + 12, text=self._sub_label,
                             fill=TEXT_SUB, font=("Arial", 7))


class StatCard(tk.Frame):
    def __init__(self, parent, title: str, value: str = "—",
                 sub: str = "", accent_color: str = ACCENT_BLUE, **kw):
        super().__init__(parent, bg=BG_CARD, **kw)
        self.configure(padx=14, pady=12)

        self._title_lbl = tk.Label(self, text=title.upper(),
                                   font=("Arial", 7, "bold"),
                                   fg=TEXT_MUTED, bg=BG_CARD,
                                   anchor="w")
        self._title_lbl.pack(anchor="w")

        self._val_lbl = tk.Label(self, text=value,
                                 font=("Arial", 22, "bold"),
                                 fg=accent_color, bg=BG_CARD,
                                 anchor="w")
        self._val_lbl.pack(anchor="w")

        self._sub_lbl = tk.Label(self, text=sub,
                                 font=("Arial", 8),
                                 fg=TEXT_SUB, bg=BG_CARD,
                                 anchor="w")
        self._sub_lbl.pack(anchor="w")

    def update_value(self, value: str, sub: str = "", color: str = None):
        self._val_lbl.configure(text=value)
        if sub:
            self._sub_lbl.configure(text=sub)
        if color:
            self._val_lbl.configure(fg=color)


class PillButton(tk.Label):
    def __init__(self, parent, text: str, command=None,
                 active_color: str = ACCENT_BLUE, size: str = "md", **kw):
        colors = {"sm": 7, "md": 9, "lg": 11}
        fsize = colors.get(size, 9)
        super().__init__(parent, text=text,
                         font=("Arial", fsize, "bold"),
                         bg=BG_CARD2, fg=TEXT_MAIN,
                         cursor="hand2",
                         padx=16, pady=8, **kw)
        self._active_color = active_color
        self._is_active = False

        if command:
            self.bind("<Button-1>", lambda e: command())
            self.bind("<Enter>", lambda e: self._on_enter())
            self.bind("<Leave>", lambda e: self._on_leave())

    def set_active(self, active: bool):
        self._is_active = active
        self.configure(
            bg=self._active_color if active else BG_CARD2,
            fg=BG_DEEP if active else TEXT_MAIN
        )

    def _on_enter(self):
        if not self._is_active:
            self.configure(bg=BG_HOVER)

    def _on_leave(self):
        if not self._is_active:
            self.configure(bg=BG_CARD2)


class FeedbackBadge(tk.Label):
    def __init__(self, parent, **kw):
        super().__init__(parent,
                         text="Ready to Start",
                         font=("Arial", 10, "bold"),
                         bg=BG_CARD2, fg=ACCENT_BLUE,
                         padx=14, pady=6, **kw)
        self._pulse_state = 0

    def set_feedback(self, text: str, is_good: bool = True):
        color = GREEN if is_good else RED
        if "warn" in text.lower() or "slow" in text.lower():
            color = YELLOW
        self.configure(text=text, fg=color)


class WorkoutPage(tk.Frame):
    """Main workout tracking page."""

    def __init__(self, master, app, **kw):
        super().__init__(master, bg=BG_MAIN, **kw)
        self.app = app
        self._session_active = False
        self._rep_flash = 0
        self._prev_reps = 0
        self._build()

    def _build(self):
        # ── Left: camera panel ─────────────────────────────────────────────
        self.cam_frame = tk.Frame(self, bg=BG_DEEP,
                                  width=640, height=480)
        self.cam_frame.pack(side="left", padx=(16, 8), pady=16,
                            fill="y")
        self.cam_frame.pack_propagate(False)

        # camera label
        self.cam_label = tk.Label(self.cam_frame, bg=BG_DEEP,
                                  text="", cursor="none")
        self.cam_label.pack(fill="both", expand=True)

        # no-camera placeholder
        self.no_cam_label = tk.Label(
            self.cam_frame,
            text="📷\n\nCamera initializing...\n\nEnsure webcam is connected",
            font=("Arial", 12), fg=TEXT_MUTED, bg=BG_DEEP,
            justify="center"
        )

        # ── Right: dashboard ───────────────────────────────────────────────
        right = tk.Frame(self, bg=BG_MAIN)
        right.pack(side="left", fill="both", expand=True,
                   padx=(0, 16), pady=16)

        # --- Exercise selector
        ex_frame = tk.Frame(right, bg=BG_CARD, pady=10)
        ex_frame.pack(fill="x", padx=2, pady=(0, 8))

        tk.Label(ex_frame, text="EXERCISE", font=("Arial", 7, "bold"),
                 fg=TEXT_MUTED, bg=BG_CARD).pack(pady=(4, 6))

        btn_row = tk.Frame(ex_frame, bg=BG_CARD)
        btn_row.pack(padx=8)

        self._ex_buttons = {}
        self._diff_buttons = {}

        icons = {"Push-Up": "↑", "Squat": "⬇", "Bicep Curl": "💪",
                 "Shoulder Press": "▲", "Sit-Up": "◎"}

        for i, ex in enumerate(EXERCISES):
            icon = icons.get(ex, "")
            short = ex.replace(" ", "\n")
            b = PillButton(btn_row, f"{icon} {ex}", size="sm",
                           command=lambda e=ex: self.app.set_exercise(e),
                           active_color=ACCENT_BLUE2)
            b.grid(row=0, column=i, padx=3, pady=4)
            self._ex_buttons[ex] = b

        # difficulty
        diff_row = tk.Frame(ex_frame, bg=BG_CARD)
        diff_row.pack(pady=(2, 6))
        tk.Label(diff_row, text="LEVEL:", font=("Arial", 7),
                 fg=TEXT_MUTED, bg=BG_CARD).pack(side="left", padx=(8, 6))
        for d in DIFFICULTIES:
            b = PillButton(diff_row, d, size="sm",
                           command=lambda x=d: self.app.set_difficulty(x),
                           active_color=ACCENT_BLUE)
            b.pack(side="left", padx=3)
            self._diff_buttons[d] = b

        # --- Rings
        ring_row = tk.Frame(right, bg=BG_MAIN)
        ring_row.pack(fill="x", pady=(0, 8))

        ring_card1 = tk.Frame(ring_row, bg=BG_CARD, padx=16, pady=12)
        ring_card1.pack(side="left", fill="x", expand=True, padx=(2, 4))

        tk.Label(ring_card1, text="REP PROGRESS",
                 font=("Arial", 7, "bold"), fg=TEXT_MUTED,
                 bg=BG_CARD).pack()
        self.rep_ring = RingCanvas(ring_card1, size=90, color=ACCENT_BLUE)
        self.rep_ring.pack(pady=4)

        ring_card2 = tk.Frame(ring_row, bg=BG_CARD, padx=16, pady=12)
        ring_card2.pack(side="left", fill="x", expand=True, padx=(0, 2))

        tk.Label(ring_card2, text="FORM QUALITY",
                 font=("Arial", 7, "bold"), fg=TEXT_MUTED,
                 bg=BG_CARD).pack()
        self.form_ring = RingCanvas(ring_card2, size=90, color=GREEN)
        self.form_ring.pack(pady=4)

        # --- Stats grid
        stats_frame = tk.Frame(right, bg=BG_MAIN)
        stats_frame.pack(fill="x", pady=(0, 8))

        self.card_reps = StatCard(stats_frame, "Total Reps", "0",
                                  accent_color=ACCENT_W)
        self.card_reps.grid(row=0, column=0, padx=(2, 4), pady=2, sticky="nsew")

        self.card_stage = StatCard(stats_frame, "Stage", "—",
                                   accent_color=ACCENT_BLUE)
        self.card_stage.grid(row=0, column=1, padx=(0, 4), pady=2, sticky="nsew")

        self.card_accuracy = StatCard(stats_frame, "Accuracy", "—%",
                                      accent_color=GREEN)
        self.card_accuracy.grid(row=0, column=2, padx=(0, 2), pady=2, sticky="nsew")

        self.card_calories = StatCard(stats_frame, "Calories", "0.0",
                                      sub="kcal estimated",
                                      accent_color=YELLOW)
        self.card_calories.grid(row=1, column=0, padx=(2, 4), pady=2, sticky="nsew")

        self.card_timer = StatCard(stats_frame, "Session Time", "00:00",
                                   accent_color=ACCENT_DIM)
        self.card_timer.grid(row=1, column=1, padx=(0, 4), pady=2, sticky="nsew")

        self.card_angle = StatCard(stats_frame, "Joint Angle", "—°",
                                   accent_color=TEXT_SUB)
        self.card_angle.grid(row=1, column=2, padx=(0, 2), pady=2, sticky="nsew")

        for c in range(3):
            stats_frame.columnconfigure(c, weight=1)

        # --- Feedback badge
        fb_frame = tk.Frame(right, bg=BG_MAIN)
        fb_frame.pack(fill="x", pady=(0, 8))
        tk.Label(fb_frame, text="FORM FEEDBACK",
                 font=("Arial", 7, "bold"), fg=TEXT_MUTED,
                 bg=BG_MAIN).pack(anchor="w", padx=4)
        self.feedback_badge = FeedbackBadge(fb_frame)
        self.feedback_badge.pack(anchor="w", padx=4, pady=4, fill="x")

        # --- Control buttons
        ctrl = tk.Frame(right, bg=BG_MAIN)
        ctrl.pack(fill="x", pady=(0, 4))

        self.btn_start = PillButton(ctrl, "▶  Start Session",
                                    command=self.app.start_session,
                                    active_color=GREEN, size="md")
        self.btn_start.pack(side="left", padx=(2, 4))

        self.btn_pause = PillButton(ctrl, "⏸  Pause",
                                    command=self.app.pause_session,
                                    active_color=YELLOW, size="md")
        self.btn_pause.pack(side="left", padx=(0, 4))

        self.btn_reset = PillButton(ctrl, "↺  Reset",
                                    command=self.app.reset_session,
                                    size="md")
        self.btn_reset.pack(side="left", padx=(0, 4))

        self.btn_save = PillButton(ctrl, "💾  Save Session",
                                   command=self.app.save_session,
                                   active_color=ACCENT_BLUE, size="md")
        self.btn_save.pack(side="left", padx=(0, 2))

        self._update_exercise_buttons("Push-Up")
        self._update_diff_buttons("Beginner")

    # ── Update methods ────────────────────────────────────────────────────────

    def update_frame(self, frame: np.ndarray):
        if frame is None:
            return
        try:
            img = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil = Image.fromarray(img)
            pil = pil.resize((640, 480), Image.LANCZOS)
            photo = ImageTk.PhotoImage(pil)
            self.cam_label.configure(image=photo, bg=BG_DEEP)
            self.cam_label.image = photo
            self.no_cam_label.pack_forget()
            self.cam_label.pack(fill="both", expand=True)
        except Exception:
            pass

    def update_stats(self, data: dict):
        state = data.get("state")
        if state is None:
            return

        reps = state.reps
        if reps != self._prev_reps:
            self._prev_reps = reps
            self._flash_rep_card()

        self.card_reps.update_value(str(reps))
        self.card_stage.update_value(
            state.stage if state.stage != "—" else "READY",
            color=GREEN if state.stage == "UP" else ACCENT_BLUE
        )
        acc = state.accuracy
        self.card_accuracy.update_value(
            f"{acc:.0f}%",
            color=GREEN if acc >= 80 else (YELLOW if acc >= 60 else RED)
        )
        self.card_calories.update_value(f"{data.get('calories', 0):.1f}", sub="kcal")
        self.card_angle.update_value(f"{state.angle_display:.0f}°")

        secs = data.get("session_time", 0)
        m, s = divmod(int(secs), 60)
        self.card_timer.update_value(f"{m:02d}:{s:02d}")

        self.rep_ring.set_value(
            (reps % 10) / 10,
            label=str(reps),
            sub="reps"
        )
        self.form_ring.set_value(
            acc / 100,
            label=f"{acc:.0f}",
            sub="form %"
        )
        self.form_ring.color = GREEN if acc >= 80 else (YELLOW if acc >= 60 else RED)

        self.feedback_badge.set_feedback(
            state.form_feedback,
            is_good=state.is_correct_form
        )

    def _flash_rep_card(self):
        original_bg = self.card_reps.cget("bg")
        self.card_reps.configure(bg=ACCENT_BLUE2)
        for w in self.card_reps.winfo_children():
            try:
                w.configure(bg=ACCENT_BLUE2)
            except Exception:
                pass
        self.after(180, lambda: self._restore_rep_card())

    def _restore_rep_card(self):
        self.card_reps.configure(bg=BG_CARD)
        for w in self.card_reps.winfo_children():
            try:
                w.configure(bg=BG_CARD)
            except Exception:
                pass

    def _update_exercise_buttons(self, active: str):
        for ex, btn in self._ex_buttons.items():
            btn.set_active(ex == active)

    def _update_diff_buttons(self, active: str):
        for d, btn in self._diff_buttons.items():
            btn.set_active(d == active)


class HistoryPage(tk.Frame):
    def __init__(self, master, app, **kw):
        super().__init__(master, bg=BG_MAIN, **kw)
        self.app = app
        self._build()

    def _build(self):
        hdr = tk.Frame(self, bg=BG_MAIN)
        hdr.pack(fill="x", padx=20, pady=(20, 8))
        tk.Label(hdr, text="Workout History",
                 font=("Arial", 18, "bold"), fg=ACCENT_W,
                 bg=BG_MAIN).pack(side="left")
        refresh_btn = PillButton(hdr, "↻ Refresh",
                                 command=self.refresh, size="sm")
        refresh_btn.pack(side="right")

        # summary cards
        sum_row = tk.Frame(self, bg=BG_MAIN)
        sum_row.pack(fill="x", padx=20, pady=(0, 12))
        stats = get_summary_stats()

        for title, val, clr in [
            ("Total Sessions", str(stats.get("total_sessions", 0)), ACCENT_BLUE),
            ("Total Reps", str(stats.get("total_reps", 0)), GREEN),
            ("Calories Burned", f"{stats.get('total_calories', 0):.0f}", YELLOW),
        ]:
            c = StatCard(sum_row, title, val, accent_color=clr)
            c.pack(side="left", padx=(0, 8), pady=4)

        # table
        table_frame = tk.Frame(self, bg=BG_CARD)
        table_frame.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        # header
        cols = ["Date", "Exercise", "Reps", "Duration", "Calories", "Accuracy", "Level"]
        widths = [150, 130, 60, 90, 80, 80, 100]
        hdr_row = tk.Frame(table_frame, bg=BG_CARD2)
        hdr_row.pack(fill="x")
        for col, w in zip(cols, widths):
            tk.Label(hdr_row, text=col.upper(),
                     font=("Arial", 7, "bold"), fg=TEXT_MUTED,
                     bg=BG_CARD2, width=w//8,
                     anchor="w").pack(side="left", padx=8, pady=6)

        # scrollable list
        canvas = tk.Canvas(table_frame, bg=BG_CARD, highlightthickness=0)
        scrollbar = tk.Scrollbar(table_frame, orient="vertical",
                                 command=canvas.yview)
        self.scroll_frame = tk.Frame(canvas, bg=BG_CARD)

        self.scroll_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0, 0), window=self.scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self._canvas = canvas
        self.refresh()

    def refresh(self):
        for w in self.scroll_frame.winfo_children():
            w.destroy()

        sessions = get_all_sessions(50)
        if not sessions:
            tk.Label(self.scroll_frame, text="No sessions recorded yet.",
                     font=("Arial", 11), fg=TEXT_SUB,
                     bg=BG_CARD).pack(pady=40)
            return

        for i, s in enumerate(sessions):
            row_bg = BG_CARD if i % 2 == 0 else BG_CARD2
            row = tk.Frame(self.scroll_frame, bg=row_bg)
            row.pack(fill="x")

            m, sec = divmod(s.get("duration_seconds", 0), 60)
            dur_str = f"{m}m {sec}s"

            vals = [
                s.get("date", "")[:16],
                s.get("exercise", ""),
                str(s.get("total_reps", 0)),
                dur_str,
                f"{s.get('calories', 0):.1f} kcal",
                f"{s.get('avg_accuracy', 0):.0f}%",
                s.get("difficulty", ""),
            ]
            widths = [150, 130, 60, 90, 80, 80, 100]

            for val, w in zip(vals, widths):
                tk.Label(row, text=val,
                         font=("Arial", 9), fg=TEXT_MAIN,
                         bg=row_bg, width=w//8,
                         anchor="w").pack(side="left", padx=8, pady=7)


class AnalyticsPage(tk.Frame):
    def __init__(self, master, app, **kw):
        super().__init__(master, bg=BG_MAIN, **kw)
        self.app = app
        self._build()

    def _build(self):
        tk.Label(self, text="Analytics",
                 font=("Arial", 18, "bold"), fg=ACCENT_W,
                 bg=BG_MAIN).pack(anchor="w", padx=20, pady=(20, 12))

        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
            import matplotlib.ticker as mticker

            stats = get_weekly_stats()
            days  = list(stats.keys())
            reps  = list(stats.values())
            short_days = [d[5:] for d in days]   # MM-DD

            fig, axes = plt.subplots(1, 2, figsize=(9, 3.5))
            fig.patch.set_facecolor(BG_CARD)

            # Bar chart – weekly reps
            ax1 = axes[0]
            ax1.set_facecolor(BG_CARD)
            bars = ax1.bar(short_days, reps,
                           color=ACCENT_BLUE2, width=0.6,
                           edgecolor="none")
            for bar, v in zip(bars, reps):
                if v > 0:
                    ax1.text(bar.get_x() + bar.get_width() / 2, v + 0.5,
                             str(v), ha="center", va="bottom",
                             color=TEXT_MAIN, fontsize=8)
            ax1.set_title("Weekly Reps", color=TEXT_MAIN, fontsize=10, pad=8)
            ax1.tick_params(colors=TEXT_SUB, labelsize=7)
            ax1.spines[:].set_color(BORDER)
            ax1.yaxis.set_major_locator(mticker.MaxNLocator(integer=True))
            ax1.set_ylim(bottom=0)

            # Donut – exercise distribution
            ax2 = axes[1]
            ax2.set_facecolor(BG_CARD)
            sessions = get_all_sessions(200)
            ex_counts: dict = {}
            for s in sessions:
                ex = s.get("exercise", "Other")
                ex_counts[ex] = ex_counts.get(ex, 0) + s.get("total_reps", 0)

            if ex_counts:
                colors = [ACCENT_BLUE, GREEN, YELLOW, "#c084fc", "#fb923c"]
                wedges, _, autotexts = ax2.pie(
                    ex_counts.values(),
                    labels=ex_counts.keys(),
                    autopct="%1.0f%%",
                    startangle=90,
                    colors=colors[:len(ex_counts)],
                    wedgeprops=dict(width=0.55, edgecolor=BG_CARD),
                    textprops={"color": TEXT_MAIN, "fontsize": 7}
                )
                for at in autotexts:
                    at.set_color(BG_DEEP)
                    at.set_fontsize(7)
                ax2.set_title("Rep Distribution", color=TEXT_MAIN,
                              fontsize=10, pad=8)
            else:
                ax2.text(0.5, 0.5, "No data yet",
                         ha="center", va="center",
                         color=TEXT_SUB, fontsize=10,
                         transform=ax2.transAxes)
                ax2.axis("off")

            fig.tight_layout(pad=2)
            canvas = FigureCanvasTkAgg(fig, master=self)
            canvas.draw()
            canvas.get_tk_widget().pack(fill="both", expand=True,
                                         padx=20, pady=(0, 20))
        except ImportError:
            tk.Label(self, text="Install matplotlib for analytics.\npip install matplotlib",
                     font=("Arial", 11), fg=TEXT_SUB, bg=BG_MAIN,
                     justify="center").pack(pady=60)


class LoadingScreen(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.overrideredirect(True)
        self.configure(bg=BG_DEEP)
        w, h = 420, 260
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")

        tk.Label(self, text="AI GYM", font=("Arial", 32, "bold"),
                 fg=ACCENT_W, bg=BG_DEEP).pack(pady=(40, 0))
        tk.Label(self, text="C O U N T E R", font=("Arial", 13, "bold"),
                 fg=ACCENT_BLUE, bg=BG_DEEP).pack()
        tk.Label(self, text="Realtime Motion Tracking System",
                 font=("Arial", 8), fg=TEXT_MUTED,
                 bg=BG_DEEP).pack(pady=(4, 20))

        self._msg = tk.Label(self, text="Loading...",
                             font=("Arial", 9), fg=TEXT_SUB,
                             bg=BG_DEEP)
        self._msg.pack()

        self._bar_canvas = tk.Canvas(self, width=280, height=3,
                                     bg=BORDER, highlightthickness=0)
        self._bar_canvas.pack(pady=10)
        self._bar = self._bar_canvas.create_rectangle(0, 0, 0, 3,
                                                       fill=ACCENT_BLUE,
                                                       outline="")
        self._progress = 0
        self._animate_bar()

    def set_message(self, msg: str):
        self._msg.configure(text=msg)

    def _animate_bar(self):
        self._progress = min(self._progress + 2, 100)
        w = int(280 * self._progress / 100)
        self._bar_canvas.coords(self._bar, 0, 0, w, 3)
        if self._progress < 100:
            self.after(30, self._animate_bar)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AI Gym Counter")
        self.configure(bg=BG_DEEP)
        self.minsize(1100, 660)

        # center window
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = 1200, 700
        self.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")

        self._current_exercise = "Push-Up"
        self._current_difficulty = "Beginner"
        self._session_active = False
        self._camera_thread: CameraThread = None
        self._current_page = "workout"

        self._show_loading()

    def _show_loading(self):
        self.withdraw()
        self._loader = LoadingScreen(self)
        self._loader.lift()

        def _init():
            time.sleep(0.3)
            self._loader.set_message("Initializing MediaPipe Pose...")
            self._camera_thread = CameraThread(camera_index=0)
            time.sleep(0.4)
            self._loader.set_message("Starting camera feed...")
            self._camera_thread.start()
            time.sleep(0.6)
            self._loader.set_message("Loading interface...")
            time.sleep(0.4)
            self.after(0, self._finish_loading)

        threading.Thread(target=_init, daemon=True).start()

    def _finish_loading(self):
        self._loader.destroy()
        self._build_ui()
        self.deiconify()
        self._poll_camera()

    def _build_ui(self):
        # ── Top header ─────────────────────────────────────────────────────
        header = tk.Frame(self, bg=BG_DEEP, height=52)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        # left: brand
        brand = tk.Frame(header, bg=BG_DEEP)
        brand.pack(side="left", padx=16, pady=8)
        tk.Label(brand, text="AI GYM COUNTER",
                 font=("Arial", 14, "bold"), fg=ACCENT_W,
                 bg=BG_DEEP).pack(side="left")
        tk.Label(brand, text=" · Realtime Motion Tracking",
                 font=("Arial", 9), fg=TEXT_MUTED,
                 bg=BG_DEEP).pack(side="left", pady=2)

        # right: clock + fps + cam indicator
        right_info = tk.Frame(header, bg=BG_DEEP)
        right_info.pack(side="right", padx=16)

        self.cam_dot = tk.Label(right_info, text="●",
                                font=("Arial", 10), fg=RED,
                                bg=BG_DEEP)
        self.cam_dot.pack(side="right", padx=(4, 0))
        tk.Label(right_info, text="CAM",
                 font=("Arial", 7), fg=TEXT_MUTED,
                 bg=BG_DEEP).pack(side="right")

        self.fps_label = tk.Label(right_info, text="0 FPS",
                                  font=("Arial", 8), fg=TEXT_MUTED,
                                  bg=BG_DEEP)
        self.fps_label.pack(side="right", padx=12)

        self.clock_label = tk.Label(right_info, text="--:--:--",
                                    font=("Arial", 10), fg=TEXT_SUB,
                                    bg=BG_DEEP)
        self.clock_label.pack(side="right", padx=8)
        self._update_clock()

        # ── Nav bar ────────────────────────────────────────────────────────
        nav = tk.Frame(self, bg=BG_CARD, height=40)
        nav.pack(fill="x")
        nav.pack_propagate(False)

        self._nav_buttons = {}
        for page, label in [("workout", "⚡ Workout"), ("history", "📋 History"), ("analytics", "📊 Analytics")]:
            b = tk.Label(nav, text=label,
                         font=("Arial", 9, "bold"),
                         fg=TEXT_SUB, bg=BG_CARD,
                         padx=20, pady=10, cursor="hand2")
            b.pack(side="left")
            b.bind("<Button-1>", lambda e, p=page: self._navigate(p))
            b.bind("<Enter>", lambda e, btn=b: btn.configure(fg=ACCENT_W))
            b.bind("<Leave>", lambda e, btn=b, p=page: btn.configure(
                fg=ACCENT_BLUE if self._current_page == p else TEXT_SUB))
            self._nav_buttons[page] = b

        # ── Page container ────────────────────────────────────────────────
        self.page_container = tk.Frame(self, bg=BG_MAIN)
        self.page_container.pack(fill="both", expand=True)

        self.pages = {}
        self.pages["workout"]   = WorkoutPage(self.page_container, self)
        self.pages["history"]   = HistoryPage(self.page_container, self)
        self.pages["analytics"] = AnalyticsPage(self.page_container, self)

        self._navigate("workout")

        # ── Status bar ────────────────────────────────────────────────────
        status = tk.Frame(self, bg=BG_DEEP, height=22)
        status.pack(fill="x", side="bottom")
        status.pack_propagate(False)
        self.status_label = tk.Label(
            status,
            text="Ready  ·  Select an exercise and press Start",
            font=("Arial", 7), fg=TEXT_MUTED, bg=BG_DEEP
        )
        self.status_label.pack(side="left", padx=12)

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _navigate(self, page: str):
        self._current_page = page
        for p, frame in self.pages.items():
            frame.pack_forget()
        self.pages[page].pack(fill="both", expand=True)

        for p, btn in self._nav_buttons.items():
            btn.configure(fg=ACCENT_BLUE if p == page else TEXT_SUB,
                          bg=BG_CARD)

        if page == "analytics":
            # rebuild analytics to refresh data
            self.pages["analytics"].destroy()
            self.pages["analytics"] = AnalyticsPage(self.page_container, self)
            self.pages["analytics"].pack(fill="both", expand=True)

    # ── Camera poll ───────────────────────────────────────────────────────────

    def _poll_camera(self):
        if not self._camera_thread:
            self.after(33, self._poll_camera)
            return

        data = self._camera_thread.get_snapshot()
        frame = data.get("frame")
        fps   = data.get("fps", 0)

        if frame is not None:
            self.cam_dot.configure(fg=GREEN)
            self.fps_label.configure(text=f"{fps:.0f} FPS")
            if self._current_page == "workout":
                self.pages["workout"].update_frame(frame)
        else:
            self.cam_dot.configure(fg=RED)

        if self._current_page == "workout" and self._session_active:
            self.pages["workout"].update_stats(data)

        self.after(33, self._poll_camera)   # ~30 fps UI update

    # ── Session controls ──────────────────────────────────────────────────────

    def start_session(self):
        self._session_active = True
        self._camera_thread.start_session()
        play_start_sound()
        self.pages["workout"].btn_start.set_active(True)
        self.pages["workout"].btn_pause.set_active(False)
        self.status_label.configure(
            text=f"Session active  ·  {self._current_exercise}  ·  {self._current_difficulty}")

    def pause_session(self):
        if self._session_active:
            self._camera_thread.pause_session()
            self.pages["workout"].btn_pause.set_active(True)
            self.pages["workout"].btn_start.set_active(False)
            self.status_label.configure(text="Session paused")

    def reset_session(self):
        self._session_active = False
        self._camera_thread.reset_session()
        self.pages["workout"].btn_start.set_active(False)
        self.pages["workout"].btn_pause.set_active(False)
        self.status_label.configure(text="Session reset  ·  Ready")

    def save_session(self):
        if not self._camera_thread:
            return
        data = self._camera_thread.get_snapshot()
        state = data.get("state")
        if state is None or state.reps == 0:
            self.status_label.configure(
                text="Nothing to save — do some reps first!")
            return

        save_session(
            exercise=self._current_exercise,
            total_reps=state.reps,
            duration_seconds=data.get("session_time", 0),
            calories=data.get("calories", 0),
            avg_accuracy=state.accuracy,
            difficulty=self._current_difficulty,
        )
        play_session_complete()
        self.status_label.configure(
            text=f"Session saved ✓  —  {state.reps} reps  ·  {self._current_exercise}")
        self.reset_session()

    def set_exercise(self, name: str):
        self._current_exercise = name
        self._camera_thread.set_exercise(name)
        self.pages["workout"]._update_exercise_buttons(name)
        self.status_label.configure(text=f"Exercise: {name}")

    def set_difficulty(self, diff: str):
        self._current_difficulty = diff
        self._camera_thread.set_difficulty(diff)
        self.pages["workout"]._update_diff_buttons(diff)

    # ── Clock ─────────────────────────────────────────────────────────────────

    def _update_clock(self):
        now = datetime.now().strftime("%H:%M:%S")
        self.clock_label.configure(text=now)
        self.after(1000, self._update_clock)

    def _on_close(self):
        if self._camera_thread:
            self._camera_thread.stop()
        self.destroy()


# ── __init__ files ────────────────────────────────────────────────────────────

def create_init_files():
    for pkg in ["ui", "models", "utils", "exercises", "database"]:
        p = ROOT / pkg / "__init__.py"
        if not p.exists():
            p.touch()


if __name__ == "__main__":
    create_init_files()
    app = App()
    app.mainloop()
