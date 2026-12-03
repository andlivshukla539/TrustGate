"""Pytest bootstrap: put the API package on sys.path and keep tests offline."""
from __future__ import annotations

import os
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

# Assign rather than setdefault: an empty value in the environment wins over
# `load_dotenv`, so a real key in apps/api/.env can never make the suite spend
# credits. A test asserts this holds (tests/test_api.py).
os.environ["TRUSTGATE_RATE_LIMIT"] = "off"
os.environ["GEMINI_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
