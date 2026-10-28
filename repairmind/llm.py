"""Groq LLM client: chat, JSON chat, web search, vision and speech-to-text.

The LLM assists the diagnostic engine and never replaces it: it reads language and
documents (complaints, manuals, rating plates), while every probability, question
choice and stopping decision stays with the Bayesian engine.
"""

from __future__ import annotations

import base64
import json
import re
import threading
from typing import Dict, List, Optional, Tuple

from . import config

# Each Groq model has its own daily token budget, so chat work falls through this list
# when one model is rate-limited. Web search (token-heavy) uses the gpt-oss models.
CHAT_PREFERENCE = [
    "qwen/qwen3.8-27b",
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
    "llama-3.3-70b-versatile",
    "qwen/qwen3-32b",
    "moonshotai/kimi-k2-instruct",
    "llama-3.1-8b-instant",
]
# Groq Compound systems search the web server-side. Keys without Compound access fall
# back to the built-in browser_search tool of the gpt-oss models.
SEARCH_PREFERENCE = ["groq/compound", "groq/compound-mini", "compound-beta"]
BROWSER_SEARCH_MODELS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
VISION_PREFERENCE = [
    "meta-llama/llama-4-scout-17b-16e-instruct",
    "meta-llama/llama-4-maverick-17b-128e-instruct",
    "qwen/qwen3.8-27b",
]

URL_RE = re.compile(r"https?://[^\s<>\"')\]【】†]+")

_client = None
_models: Optional[Dict[str, str]] = None
_ids: List[str] = []
_lock = threading.Lock()
_last_error = ""


class LLMUnavailable(RuntimeError):
    pass


def available() -> bool:
    return bool(config.GROQ_API_KEY)


def last_error() -> str:
    return _last_error


def client():
    global _client
    if not available():
        raise LLMUnavailable("GROQ_API_KEY is not set - add it to the .env file.")
    if _client is None:
        from groq import Groq
        # Few retries: on a rate limit we would rather fall back to another model.
        _client = Groq(api_key=config.GROQ_API_KEY, max_retries=1, timeout=90.0)
    return _client


def _pick(preference: List[str], available_ids: List[str], override: str) -> str:
    if override:
        return override
    for model_id in preference:
        if not available_ids or model_id in available_ids:
            return model_id
    return preference[0]


def models() -> Dict[str, str]:
    """Resolve which Groq models to use, preferring ones this key can access."""
    global _models, _ids, _last_error
    with _lock:
        if _models is not None:
            return _models
        ids: List[str] = []
        if available():
            try:
                ids = [m.id for m in client().models.list().data]
            except Exception as exc:  # network or auth problem - fall back to defaults
                _last_error = f"Could not list Groq models: {exc}"
        _ids = ids
        search = config.GROQ_SEARCH_MODEL
        if not search:
            compound = [m for m in SEARCH_PREFERENCE if m in ids]
            browser = [m for m in BROWSER_SEARCH_MODELS if m in ids]
            search = compound[0] if compound else (browser[0] if browser else SEARCH_PREFERENCE[0])
        _models = {
            "chat": _pick(CHAT_PREFERENCE, ids, config.GROQ_CHAT_MODEL),
            "search": search,
            "vision": _pick(VISION_PREFERENCE, ids, config.GROQ_VISION_MODEL),
        }
        return _models


def _is_compound(model_id: str) -> bool:
    return "compound" in model_id


def status() -> dict:
    if not available():
        return {"available": False, "chat_model": None, "search_model": None,
                "vision_model": None, "message": "GROQ_API_KEY not set - running rules-only"}
    chosen = models()
    search = chosen["search"] if _is_compound(chosen["search"]) else f"{chosen['search']} (browser search)"
    return {"available": True, "chat_model": chosen["chat"], "search_model": search,
            "vision_model": chosen["vision"],
            "message": _last_error or "Groq connected"}


def _is_rate_limit(exc: Exception) -> bool:
    return type(exc).__name__ == "RateLimitError" or "429" in str(exc) or "rate limit" in str(exc).lower()


def _fallbacks(first: str, pool: List[str]) -> List[str]:
    """`first`, then the other models in `pool` this key can use."""
    order = [first] + [m for m in pool if m != first and (not _ids or m in _ids)]
    return list(dict.fromkeys(order))


def _with_fallback(candidates: List[str], call):
    global _last_error
    last: Optional[Exception] = None
    for model_id in candidates:
        try:
            return call(model_id)
        except Exception as exc:
            if not _is_rate_limit(exc):
                raise
            last = exc
            _last_error = f"{model_id} rate-limited - falling back"
    raise last if last else LLMUnavailable("No Groq model available")


_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)


def chat(messages: List[dict], *, model: Optional[str] = None, json_mode: bool = False,
         temperature: float = 0.1, max_tokens: int = 1200) -> str:
    def call(model_id: str) -> str:
        kwargs = dict(model=model_id, messages=messages, temperature=temperature,
                      max_tokens=max_tokens)
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        response = client().chat.completions.create(**kwargs)
        return _THINK_RE.sub("", response.choices[0].message.content or "").strip()

    if model:  # explicit model (e.g. vision) - no fallback
        return call(model)
    return _with_fallback(_fallbacks(models()["chat"], CHAT_PREFERENCE), call)


def parse_json(text: str) -> dict:
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        match = re.search(r"\{.*\}", text or "", re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
    return {}


def chat_json(system: str, user: str, **kwargs) -> dict:
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    try:
        return parse_json(chat(messages, json_mode=True, **kwargs))
    except Exception as exc:
        # Some models reject response_format; retry once as plain text.
        if "response_format" in str(exc) or "json" in str(exc).lower():
            return parse_json(chat(messages, **kwargs))
        raise


def _to_plain(obj):
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if isinstance(obj, (list, tuple)):
        return [_to_plain(o) for o in obj]
    if isinstance(obj, dict):
        return {k: _to_plain(v) for k, v in obj.items()}
    return obj


def web_search(query: str) -> Tuple[str, List[str]]:
    """Server-side web search on Groq. Returns (answer, urls).

    Uses a Compound system when the key has one, otherwise the gpt-oss models'
    built-in browser_search tool (slower: typically 30-60 s per search).
    """
    def call(model_id: str):
        kwargs = dict(model=model_id, messages=[{"role": "user", "content": query}], max_tokens=1500)
        if not _is_compound(model_id):
            kwargs.update(tools=[{"type": "browser_search"}], tool_choice="required")
        return client().chat.completions.create(**kwargs)

    response = _with_fallback(_fallbacks(models()["search"], SEARCH_PREFERENCE + BROWSER_SEARCH_MODELS),
                              call)
    message = response.choices[0].message
    text = message.content or ""
    urls: List[str] = []

    # URLs the search tool actually returned rank first, then URLs quoted in the answer.
    executed = _to_plain(getattr(message, "executed_tools", None) or [])
    urls.extend(URL_RE.findall(json.dumps(executed)))
    urls.extend(URL_RE.findall(text))

    seen, unique = set(), []
    for url in urls:
        url = url.rstrip(".,;\\")
        if url not in seen:
            seen.add(url)
            unique.append(url)
    return text, unique


TRANSCRIBE_PREFERENCE = ["whisper-large-v3-turbo", "whisper-large-v3"]


def transcribe(audio_bytes: bytes, filename: str = "complaint.webm") -> dict:
    """Speech-to-text for spoken complaints (any language) with Groq Whisper."""
    try:
        ids = [m.id for m in client().models.list().data]
    except Exception:
        ids = []
    model = next((m for m in TRANSCRIBE_PREFERENCE if m in ids), TRANSCRIBE_PREFERENCE[-1])
    result = client().audio.transcriptions.create(
        file=(filename, audio_bytes), model=model, response_format="verbose_json")
    data = _to_plain(result)
    if not isinstance(data, dict):
        data = {"text": getattr(result, "text", str(result))}
    return {"text": (data.get("text") or "").strip(), "language": data.get("language", ""),
            "model": model}


def vision_json(prompt: str, image_bytes: bytes, mime: str = "image/jpeg") -> dict:
    data_url = f"data:{mime};base64,{base64.b64encode(image_bytes).decode('ascii')}"
    messages = [{"role": "user", "content": [
        {"type": "text", "text": prompt},
        {"type": "image_url", "image_url": {"url": data_url}},
    ]}]
    try:
        return parse_json(chat(messages, model=models()["vision"], json_mode=True, max_tokens=600))
    except Exception:
        return parse_json(chat(messages, model=models()["vision"], max_tokens=600))
