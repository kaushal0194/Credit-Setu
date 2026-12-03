"""
Vercel Python Serverless Function Entrypoint
============================================
Exposes the CreditSetu FastAPI application (`backend/main.py`) for Vercel.
"""

import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from main import app  # noqa: E402, F401
