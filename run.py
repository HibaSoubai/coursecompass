"""Lancement : python run.py  puis ouvrir http://127.0.0.1:5000"""
import os
from pathlib import Path

def load_env():
    env = Path(__file__).with_name(".env")
    if env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and not key.startswith("#") and value.strip():
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))

from webapp.server import create_app

if __name__ == "__main__":
    load_env()
    create_app().run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")))
