#!/usr/bin/env python3
"""
setup.py — AI Gym Counter installer
Creates a virtual environment and installs all dependencies automatically.
Works on Linux, macOS, and Windows.
"""
import subprocess
import sys
import os
from pathlib import Path

ROOT = Path(__file__).parent
VENV = ROOT / "venv"

GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
BLUE   = "\033[94m"
RESET  = "\033[0m"
BOLD   = "\033[1m"


def print_step(msg):   print(f"{BLUE}▶{RESET}  {msg}")
def print_ok(msg):     print(f"{GREEN}✓{RESET}  {msg}")
def print_warn(msg):   print(f"{YELLOW}⚠{RESET}  {msg}")
def print_err(msg):    print(f"{RED}✗{RESET}  {msg}")
def print_header():
    print(f"""
{BOLD}╔══════════════════════════════════════╗
║       AI GYM COUNTER — Setup         ║
╚══════════════════════════════════════╝{RESET}
""")


def check_python():
    major, minor = sys.version_info.major, sys.version_info.minor
    if major < 3 or minor < 9:
        print_err(f"Python 3.9+ required. You have {major}.{minor}")
        sys.exit(1)
    print_ok(f"Python {major}.{minor} detected")


def create_venv():
    if VENV.exists():
        print_warn(f"Virtual environment already exists at ./venv — skipping creation")
        return
    print_step("Creating virtual environment...")
    subprocess.check_call([sys.executable, "-m", "venv", str(VENV)])
    print_ok("Virtual environment created at ./venv")


def get_pip():
    if os.name == "nt":
        return str(VENV / "Scripts" / "pip.exe")
    return str(VENV / "bin" / "pip")


def get_python():
    if os.name == "nt":
        return str(VENV / "Scripts" / "python.exe")
    return str(VENV / "bin" / "python")


def install_packages():
    pip = get_pip()
    print_step("Upgrading pip...")
    subprocess.check_call([pip, "install", "--upgrade", "pip", "-q"])

    packages = [
        ("opencv-python",  ">=4.8.0"),
        ("mediapipe",      "==0.10.13"),
        ("numpy",          ">=1.24.0"),
        ("Pillow",         ">=10.0.0"),
        ("matplotlib",     ">=3.7.0"),
        ("pygame",         ">=2.5.0"),
    ]

    for pkg, ver in packages:
        spec = f"{pkg}{ver}"
        print_step(f"Installing {spec}...")
        try:
            subprocess.check_call(
                [pip, "install", spec, "-q"],
                stderr=subprocess.DEVNULL
            )
            print_ok(f"{pkg} installed")
        except subprocess.CalledProcessError:
            print_err(f"Failed to install {pkg} — check your internet connection")
            sys.exit(1)


def write_run_scripts():
    python = get_python()

    # run.sh (Linux / macOS)
    sh = ROOT / "run.sh"
    sh.write_text(f'#!/bin/bash\ncd "$(dirname "$0")"\n"{python}" main.py\n')
    sh.chmod(0o755)
    print_ok("Created run.sh")

    # run.bat (Windows)
    bat = ROOT / "run.bat"
    bat.write_text(f'@echo off\ncd /d "%~dp0"\n"{python}" main.py\npause\n')
    print_ok("Created run.bat")


def print_done():
    python = get_python()
    print(f"""
{GREEN}{BOLD}══════════════════════════════════════{RESET}
{GREEN}{BOLD}  Setup complete! 🎉{RESET}
{GREEN}{BOLD}══════════════════════════════════════{RESET}

  To run the app:

  {BOLD}Linux / macOS:{RESET}
    ./run.sh
    — or —
    {python} main.py

  {BOLD}Windows:{RESET}
    run.bat
    — or —
    {python.replace('/', os.sep)} main.py

  {YELLOW}Note:{RESET} Make sure your webcam is connected.
""")


if __name__ == "__main__":
    print_header()
    check_python()
    create_venv()
    install_packages()
    write_run_scripts()
    print_done()
