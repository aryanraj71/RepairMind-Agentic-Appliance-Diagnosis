"""Sentence-embedding helper for dense retrieval.

Loaded lazily and optional: if sentence-transformers or the model is unavailable,
retrieval silently falls back to BM25 only.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import List, Optional

import numpy as np

from . import config

_model = None
_failed = False
_lock = threading.Lock()


def _cached_locally(name: str) -> bool:
    cache = Path(os.getenv("HF_HOME", Path.home() / ".cache" / "huggingface")) / "hub"
    return (cache / ("models--" + name.replace("/", "--"))).exists()


def _load():
    global _model, _failed
    with _lock:
        if _model is not None or _failed:
            return _model
        try:
            if _cached_locally(config.EMBEDDING_MODEL):
                # Skip the hub update check so start-up works offline and fast.
                os.environ.setdefault("HF_HUB_OFFLINE", "1")
            from sentence_transformers import SentenceTransformer
            _model = SentenceTransformer(config.EMBEDDING_MODEL)
        except Exception:
            _failed = True
        return _model


def available() -> bool:
    return _load() is not None


def encode(texts: List[str]) -> Optional[np.ndarray]:
    """Unit-normalised embeddings (cosine similarity = dot product), or None."""
    model = _load()
    if model is None or not texts:
        return None
    vectors = model.encode(texts, batch_size=32, show_progress_bar=False,
                           normalize_embeddings=True)
    return np.asarray(vectors, dtype=np.float32)
