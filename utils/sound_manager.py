"""
Sound Manager - Minimal audio cues using pygame or beep fallback
"""
import threading
import numpy as np

_pygame_ok = False
try:
    import pygame
    pygame.mixer.init(frequency=44100, size=-16, channels=1, buffer=512)
    _pygame_ok = True
except Exception:
    pass


def _generate_tone(freq: float, duration: float, volume: float = 0.4) -> np.ndarray:
    sr = 44100
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    wave = (np.sin(2 * np.pi * freq * t) * volume * 32767).astype(np.int16)
    # fade out
    fade_samples = int(sr * 0.05)
    if fade_samples < len(wave):
        wave[-fade_samples:] = (wave[-fade_samples:] * np.linspace(1, 0, fade_samples)).astype(np.int16)
    return wave


def _play_wave(wave: np.ndarray):
    if not _pygame_ok:
        return
    try:
        sound = pygame.sndarray.make_sound(wave)
        sound.play()
    except Exception:
        pass


def play_rep_sound():
    """Short clean tick on rep counted."""
    def _play():
        wave = _generate_tone(880, 0.08, 0.3)
        _play_wave(wave)
    threading.Thread(target=_play, daemon=True).start()


def play_warning_sound():
    """Two-tone warning."""
    def _play():
        w1 = _generate_tone(440, 0.12, 0.25)
        w2 = _generate_tone(350, 0.12, 0.25)
        _play_wave(np.concatenate([w1, w2]))
    threading.Thread(target=_play, daemon=True).start()


def play_session_complete():
    """Rising chime for session done."""
    def _play():
        freqs = [523, 659, 784, 1047]
        waves = [_generate_tone(f, 0.15, 0.35) for f in freqs]
        _play_wave(np.concatenate(waves))
    threading.Thread(target=_play, daemon=True).start()


def play_start_sound():
    def _play():
        waves = [_generate_tone(f, 0.1, 0.3) for f in [523, 784]]
        _play_wave(np.concatenate(waves))
    threading.Thread(target=_play, daemon=True).start()
