#!/usr/bin/env python3
import subprocess
import sys
import os
from pathlib import Path

ROOT = Path(__file__).parent
VENV = ROOT / ".venv"

def run(cmd):
    subprocess.check_call(cmd, shell=True)

def venv_python():
    if os.name == "nt":
        return ROOT / ".venv" / "Scripts" / "python.exe"
    else:
        return ROOT / ".venv" / "bin" / "python"

def ensure_venv():
    if not VENV.exists():
        print("Creating virtual environment...")
        run(f"{sys.executable} -m venv .venv")

def pip(cmd):
    run(f"{venv_python()} -m pip {cmd}")

def ensure_structure():
    for d in ["src", "tests", "notebooks", "data"]:
        (ROOT / d).mkdir(exist_ok=True)

def ensure_gitignore():
    gi = ROOT / ".gitignore"
    if not gi.exists():
        gi.write_text(
            ".venv/\n__pycache__/\n*.pyc\n.ipynb_checkpoints/\n"
        )

def main():
    ensure_venv()

    print("Upgrading base tooling...")
    pip("install --upgrade pip setuptools wheel pip-tools")

    if (ROOT / "requirements.in").exists():
        print("Compiling requirements...")
        run(f"{venv_python()} -m piptools compile requirements.in")

        print("Installing dependencies...")
        pip("install -r requirements.txt")
    else:
        print("No requirements.in found; skipping dependency setup.")

    print("Ensuring project structure...")
    ensure_structure()
    ensure_gitignore()

    print("Initialisation complete.")

if __name__ == "__main__":
    main()
