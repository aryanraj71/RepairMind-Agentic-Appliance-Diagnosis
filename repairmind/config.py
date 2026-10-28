"""Runtime configuration: project paths, .env loading and model settings."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

KNOWLEDGE_DIR = PROJECT_ROOT / "knowledge"
DOCS_DIR = KNOWLEDGE_DIR / "docs"
FAULT_MODEL_PATH = KNOWLEDGE_DIR / "fault_model.json"

# Manual library: downloaded / uploaded PDFs, their page chunks and embeddings.
MANUALS_DIR = KNOWLEDGE_DIR / "manuals"
MANUAL_FILES_DIR = MANUALS_DIR / "files"
MANUAL_INDEX_DIR = MANUALS_DIR / "index"
MANUAL_LIBRARY_PATH = MANUALS_DIR / "library.json"

OUTPUT_DIR = PROJECT_ROOT / "outputs"
WEB_DIST_DIR = PROJECT_ROOT / "web" / "dist"

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()

# Empty means "pick the first preferred model that this key can use" (see llm.py).
GROQ_CHAT_MODEL = os.getenv("GROQ_CHAT_MODEL", "").strip()
GROQ_SEARCH_MODEL = os.getenv("GROQ_SEARCH_MODEL", "").strip()
GROQ_VISION_MODEL = os.getenv("GROQ_VISION_MODEL", "").strip()

EMBEDDING_MODEL = os.getenv("REPAIRMIND_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")

# Set REPAIRMIND_OFFLINE=1 to disable the web manual search (cached manuals still work).
OFFLINE = os.getenv("REPAIRMIND_OFFLINE", "0").strip() in ("1", "true", "yes")
