"""Manual agent: find, validate, index and cache the user manual for a model.

Lookup order:
    local library (cache + uploads + seeded manuals)
 -> web search (Groq Compound, server-side search)
 -> download (one hop from an HTML page to its PDF links)
 -> verify the PDF names the brand and the requested model (exact) or its series (similar)
 -> page-aware chunks -> hybrid BM25 + embedding index -> cached in knowledge/manuals/

A manual is only used automatically when it is an exact match. A similar-model manual
is returned as "similar" so the caller can ask the user before relying on it - the
same rule the prototype applies to model numbers: never silently substitute.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import threading
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple
from urllib.parse import urljoin, urlparse

import numpy as np

from . import config, embeddings, llm
from .retrieval import HybridIndex, Passage

LogFn = Callable[..., None]

USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
DOWNLOAD_TIMEOUT = 20
MAX_PDF_BYTES = 60 * 1024 * 1024
MAX_DOWNLOADS = 6
SEARCH_BUDGET_SECONDS = 90
MIN_TEXT_CHARS = 200

CHUNK_SIZE = 900
CHUNK_OVERLAP = 150
MIN_CHUNK_CHARS = 60

SERIES_RE = re.compile(r"^[A-Z]+\d+[A-Z]*\d+")
# Model-number-like tokens in manual text, including wildcard forms such as WW8*T554D**.
MODEL_TOKEN_RE = re.compile(r"(?<![A-Z0-9*])[A-Z]{1,5}[0-9][A-Z0-9*]{3,14}(?:/[A-Z0-9]{1,4})?(?![A-Z0-9*])")

MANUFACTURER_DOMAINS = (
    "samsung.com", "downloadcenter.samsung.com", "lg.com", "gscs.lge.com", "lge.com",
    "bosch-home", "bosch-home.in", "media3.bosch-home.com", "ifbappliances.com", "ifbindustries",
    "whirlpool", "whirlpoolindia.com", "haier", "panasonic", "siemens-home", "electrolux",
    "aeg.", "beko", "hotpoint", "indesit", "miele", "godrej", "voltas",
)
MANUAL_SITES = ("manualslib", "manua.ls", "manuall", "manualsfile", "libble", "safe-manuals",
                "manualzz", "usermanual.wiki", "manualsdir", "manualowl", "device.report")
BLOCKED_DOMAINS = ("amazon.", "flipkart.", "ebay.", "youtube.", "youtu.be", "reddit.", "facebook.",
                   "instagram.", "twitter.", "x.com", "cashify", "smartprix", "mysmartprice",
                   "croma.", "reliancedigital", "currys.", "ao.com", "argos.", "pinterest.",
                   "tatacliq", "vijaysales", "91mobiles", "gadgets360", "wikipedia.")
SEARCH_ENGINES = ("google.", "bing.", "duckduckgo.", "yahoo.", "baidu.", "yandex.", "ecosia.")
SKIP_EXTENSIONS = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".mp4", ".zip")

ENGLISH_HINTS = {"the", "and", "to", "of", "is", "in", "for", "with", "not", "your", "if",
                 "be", "do", "on", "or", "this", "that", "you", "are", "when", "can", "may"}

_lock = threading.RLock()
_index_cache: Dict[str, HybridIndex] = {}


# --------------------------------------------------------------------------- #
# Records
# --------------------------------------------------------------------------- #

@dataclass
class ManualRecord:
    id: str
    title: str
    brand: str
    models: List[str]
    source_url: str
    source_domain: str
    file: str            # PDF path relative to MANUALS_DIR
    pages: int
    chunks: int
    origin: str          # "web" | "upload" | "seed"
    added: str           # ISO timestamp

    def to_public(self) -> dict:
        data = asdict(self)
        data.pop("file", None)
        return data


@dataclass
class ManualLookup:
    status: str                    # "exact" | "similar" | "not_found" | "skipped"
    record: Optional[ManualRecord]
    matched_model: str
    message: str
    tried: List[str] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# Model matching
# --------------------------------------------------------------------------- #

def canonical_model(model: str) -> str:
    value = (model or "").strip().upper()
    value = value.split("/")[0]
    return re.sub(r"[\s\-_.]", "", value)


def model_series(model: str) -> str:
    value = canonical_model(model)
    match = SERIES_RE.match(value)
    return match.group(0) if match else value[:6]


def _wildcard_matches(pattern: str, model: str) -> bool:
    pattern = canonical_model(pattern)
    if "*" not in pattern:
        return False
    regex = "".join("." if ch == "*" else re.escape(ch) for ch in pattern)
    return re.fullmatch(regex, canonical_model(model)) is not None


def _common_prefix(a: str, b: str) -> int:
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def match_level(requested: str, manual_models: Sequence[str]) -> Tuple[Optional[str], str]:
    """("exact" | "similar" | None, matched_model) for a requested model number."""
    req = canonical_model(requested)
    if not req or req in ("UNKNOWN", "NA", "NONE"):
        return None, ""
    # Exact only when the manual prints this model number itself. A series pattern such
    # as "WW8*T******" covering it is a weaker claim, so the user gets to decide.
    literal = [c for c in manual_models if "*" not in c]
    for candidate in literal:
        if canonical_model(candidate) == req:
            return "exact", candidate
    req_series = model_series(req)
    similar = [c for c in literal if req_series and model_series(c) == req_series]
    if similar:
        best = max(similar, key=lambda c: (_common_prefix(canonical_model(c), req), len(c)))
        return "similar", best
    if any("*" in c and _wildcard_matches(c, req) for c in manual_models):
        # Name a real model from the manual in the pop-up rather than the raw pattern.
        if literal:
            return "similar", max(literal, key=lambda c: _common_prefix(canonical_model(c), req))
        return "similar", next(c for c in manual_models if "*" in c and _wildcard_matches(c, req))
    return None, ""


def detect_models(text: str, model_hint: str) -> List[str]:
    """Model numbers in the manual text that belong to the hint's series (or cover it)."""
    series = model_series(model_hint)
    found: List[str] = []
    for token in MODEL_TOKEN_RE.findall((text or "").upper()):
        if not any(ch.isdigit() for ch in token) or len(token) < 6:
            continue
        canon = canonical_model(token)
        keep = model_series(canon) == series or _wildcard_matches(canon, model_hint)
        if keep and canon not in found:
            found.append(canon)
    # Most specific first: exact-looking codes before wildcard patterns.
    found.sort(key=lambda m: ("*" in m, -_common_prefix(m, canonical_model(model_hint))))
    return found[:12]


# --------------------------------------------------------------------------- #
# Library storage
# --------------------------------------------------------------------------- #

def _ensure_dirs() -> None:
    config.MANUAL_FILES_DIR.mkdir(parents=True, exist_ok=True)
    config.MANUAL_INDEX_DIR.mkdir(parents=True, exist_ok=True)


def _read_library() -> List[dict]:
    path = config.MANUAL_LIBRARY_PATH
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("manuals", [])
    except (json.JSONDecodeError, OSError):
        return []


def _write_library(entries: List[dict]) -> None:
    config.MANUALS_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"version": 1, "manuals": entries}
    config.MANUAL_LIBRARY_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def library() -> List[ManualRecord]:
    """Manuals that are ready to use. Entries whose index is missing (e.g. a fresh clone,
    where PDFs and indexes are git-ignored) are skipped until restored or re-added."""
    with _lock:
        records = []
        for entry in _read_library():
            try:
                record = ManualRecord(**entry)
            except TypeError:
                continue
            if _chunks_path(record.id).exists():
                records.append(record)
        return records


def missing_manuals() -> List[ManualRecord]:
    """Library entries whose index is missing (restore with scripts/add_manual.py --restore)."""
    with _lock:
        records = []
        for entry in _read_library():
            try:
                record = ManualRecord(**entry)
            except TypeError:
                continue
            if not _chunks_path(record.id).exists():
                records.append(record)
        return records


def get_record(manual_id: str) -> Optional[ManualRecord]:
    return next((r for r in library() if r.id == manual_id), None)


def remove_manual(manual_id: str) -> bool:
    """Delete a manual (library entry, PDF, chunks and embeddings)."""
    with _lock:
        entries = _read_library()
        keep = [e for e in entries if e.get("id") != manual_id]
        if len(keep) == len(entries):
            return False
        for entry in entries:
            if entry.get("id") == manual_id:
                (config.MANUALS_DIR / entry.get("file", "")).unlink(missing_ok=True)
        _chunks_path(manual_id).unlink(missing_ok=True)
        _vectors_path(manual_id).unlink(missing_ok=True)
        _index_cache.pop(manual_id, None)
        _write_library(keep)
        return True


def _chunks_path(manual_id: str) -> Path:
    return config.MANUAL_INDEX_DIR / f"{manual_id}.json"


def _vectors_path(manual_id: str) -> Path:
    return config.MANUAL_INDEX_DIR / f"{manual_id}.npy"


def get_index(manual_id: str) -> HybridIndex:
    with _lock:
        if manual_id in _index_cache:
            return _index_cache[manual_id]
        record = get_record(manual_id)
        if record is None:
            raise KeyError(f"Manual '{manual_id}' is not in the library")
        raw = json.loads(_chunks_path(manual_id).read_text(encoding="utf-8"))
        passages = [Passage.from_dict(p) for p in raw]
        vectors = None
        vpath = _vectors_path(manual_id)
        if vpath.exists():
            loaded = np.load(vpath)
            if loaded.shape[0] == len(passages):
                vectors = loaded
        index = HybridIndex(passages, vectors=vectors, use_dense=vectors is None)
        _index_cache[manual_id] = index
        return index


# --------------------------------------------------------------------------- #
# PDF parsing and chunking
# --------------------------------------------------------------------------- #

def _is_pdf(data: bytes) -> bool:
    return bool(data) and b"%PDF" in data[:1024]


def parse_pdf(pdf_bytes: bytes) -> Tuple[List[Tuple[int, str]], str]:
    """Return ([(page_number, text)], metadata_title). Raises ValueError if unusable."""
    if not _is_pdf(pdf_bytes):
        raise ValueError("The file is not a PDF document.")
    pages: List[Tuple[int, str]] = []
    meta_title = ""
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(pdf_bytes))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception:
                pass
        try:
            meta_title = str((reader.metadata or {}).get("/Title", "") or "").strip()
        except Exception:
            meta_title = ""
        for number, page in enumerate(reader.pages, start=1):
            try:
                pages.append((number, page.extract_text() or ""))
            except Exception:
                pages.append((number, ""))
    except Exception:
        pages = []

    if sum(len(t.strip()) for _, t in pages) < MIN_TEXT_CHARS:
        try:
            import pdfplumber
            with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
                pages = [(n, (p.extract_text() or "")) for n, p in enumerate(pdf.pages, start=1)]
        except Exception:
            pass

    if not pages:
        raise ValueError("The PDF could not be opened - it may be damaged or password protected.")
    if not has_text_layer(pages):
        raise ValueError(SCANNED_PDF_MESSAGE)
    return pages, meta_title


SCANNED_PDF_MESSAGE = ("This PDF has no readable text layer (it looks like a scanned or "
                       "image-only manual), so RepairMind cannot search it. Please use a "
                       "text-based PDF manual.")


def has_text_layer(pages: List[Tuple[int, str]]) -> bool:
    """Enough pages carry real text - image-only manuals fail this."""
    texty = sum(1 for _, t in pages if len(t.strip()) >= 80)
    total = sum(len(t.strip()) for _, t in pages)
    return total >= 1500 and texty >= max(3, int(0.25 * len(pages)))


OCR_PROMPT = ("This is one page of a washing-machine user manual. Transcribe all of the "
              "English text on the page exactly as written, including headings, table cells, "
              "error codes and model numbers. Output plain text only - no commentary.")


def ocr_pages(pdf_bytes: bytes, log: LogFn = lambda m, lvl="info": None,
              resolution: int = 110) -> List[Tuple[int, str]]:
    """Read an image-only manual page by page with the Groq vision model (slow; seeding only)."""
    import pdfplumber
    from io import BytesIO

    pages: List[Tuple[int, str]] = []
    vision_model = llm.models()["vision"]
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        total = len(pdf.pages)
        for number, page in enumerate(pdf.pages, start=1):
            image = page.to_image(resolution=resolution).original.convert("RGB")
            buffer = BytesIO()
            image.save(buffer, format="JPEG", quality=80)
            import base64
            data_url = "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
            messages = [{"role": "user", "content": [
                {"type": "text", "text": OCR_PROMPT},
                {"type": "image_url", "image_url": {"url": data_url}},
            ]}]
            try:
                text = llm.chat(messages, model=vision_model, max_tokens=2500, temperature=0.0)
            except Exception as exc:
                log(f"OCR failed on page {number}: {_short_error(exc)}", "warn")
                text = ""
            text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL).strip()
            pages.append((number, text))
            log(f"OCR page {number}/{total}: {len(text)} chars", "info")
    return pages


def _latin_ratio(text: str) -> float:
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for ch in letters if ch.isascii()) / len(letters)


def _english_ratio(text: str) -> float:
    words = re.findall(r"[a-z]+", text.lower())
    if not words:
        return 0.0
    return sum(1 for w in words if w in ENGLISH_HINTS) / len(words)


def _split_page(text: str) -> List[str]:
    flat = re.sub(r"\s+", " ", text).strip()
    if len(flat) <= CHUNK_SIZE:
        return [flat] if flat else []
    pieces, start = [], 0
    while start < len(flat):
        end = min(len(flat), start + CHUNK_SIZE)
        if end < len(flat):
            # Break on a sentence end or at least a space near the window end.
            window = flat[start:end]
            cut = max(window.rfind(". "), window.rfind("? "), window.rfind("! "))
            if cut < CHUNK_SIZE * 0.5:
                cut = window.rfind(" ")
            if cut > CHUNK_SIZE * 0.3:
                end = start + cut + 1
        pieces.append(flat[start:end].strip())
        if end >= len(flat):
            break
        start = max(end - CHUNK_OVERLAP, start + 1)
        # Do not start mid-word.
        space = flat.find(" ", start)
        if 0 <= space - start < 40:
            start = space + 1
    return [p for p in pieces if p]


def chunk_pages(pages: List[Tuple[int, str]]) -> List[Tuple[int, str]]:
    raw = [(n, piece) for n, text in pages for piece in _split_page(text)]
    raw = [(n, t) for n, t in raw if len(t) >= MIN_CHUNK_CHARS and _latin_ratio(t) >= 0.7]
    # Multi-language manuals: keep the English pages when the manual has enough of them.
    english = [(n, t) for n, t in raw if _english_ratio(t) >= 0.05]
    if len(english) >= max(8, 0.3 * len(raw)):
        return english
    return raw


# --------------------------------------------------------------------------- #
# Ingestion
# --------------------------------------------------------------------------- #

def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:48] or "manual"


def _domain(url: str) -> str:
    try:
        host = urlparse(url).netloc.lower()
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


def _good_meta_title(title: str) -> bool:
    t = (title or "").strip()
    if len(t) < 6 or len(t) > 120:
        return False
    bad = ("untitled", "microsoft word", ".indd", ".doc", ".pdf", "document")
    return not any(b in t.lower() for b in bad)


def _ingest(pdf_bytes: bytes, pages: List[Tuple[int, str]], meta_title: str, brand: str,
            model_hint: str, *, title: str, source_url: str, origin: str) -> ManualRecord:
    sha = hashlib.sha1(pdf_bytes).hexdigest()
    with _lock:
        for record in library():
            if sha[:12] in record.file:
                return record

        full_text = "\n".join(t for _, t in pages)
        models = detect_models(full_text, model_hint)
        if not models:
            models = [canonical_model(model_hint)] if model_hint else []

        chunks = chunk_pages(pages)
        if not chunks:
            raise ValueError("No usable English text was found in this PDF.")

        brand_label = (brand or "").strip() or "Unknown brand"
        hint = canonical_model(model_hint)
        literal = [m for m in models if "*" not in m]
        covering = next((m for m in models if hint and _wildcard_matches(m, hint)), "")
        if covering and hint not in models:
            # The manual names a model pattern (e.g. WW8*T******) that covers the hint:
            # record the hint explicitly so library lookups and the UI read naturally.
            models.insert(0, hint)
            literal.insert(0, hint)
        primary = literal[0] if literal else (models[0] if models else "manual")
        if not title:
            if _good_meta_title(meta_title):
                title = meta_title
            elif covering:
                title = f"{brand_label} {covering} series user manual"
            else:
                title = f"{brand_label} {primary} user manual"

        base_id = _slug(f"{brand_label}_{primary}")
        existing = {r.id for r in library()}
        manual_id = base_id if base_id not in existing else f"{base_id}_{sha[:6]}"

        _ensure_dirs()
        pdf_name = f"{manual_id}_{sha[:12]}.pdf"
        (config.MANUAL_FILES_DIR / pdf_name).write_bytes(pdf_bytes)

        domain = _domain(source_url) if source_url else ""
        source_label = domain or ("uploaded manual" if origin == "upload" else "local manual")
        passages = []
        per_page: Dict[int, int] = {}
        for page, text in chunks:
            per_page[page] = per_page.get(page, 0) + 1
            passages.append(Passage(ref=f"{manual_id}#p{page}-{per_page[page]}", title=title,
                                    source=source_label, text=text, page=page, origin="manual"))
        _chunks_path(manual_id).write_text(json.dumps([p.to_dict() for p in passages], indent=1),
                                           encoding="utf-8")
        vectors = embeddings.encode([p.title + ". " + p.text for p in passages])
        if vectors is not None:
            np.save(_vectors_path(manual_id), vectors)

        record = ManualRecord(
            id=manual_id, title=title, brand=brand_label, models=models,
            source_url=source_url or "", source_domain=domain,
            file=f"files/{pdf_name}", pages=len(pages), chunks=len(passages),
            origin=origin, added=datetime.now().isoformat(timespec="seconds"),
        )
        # manual_id never collides with a usable record, so an entry with the same id is
        # a stale one (index missing): replace it instead of keeping a duplicate.
        entries = [e for e in _read_library() if e.get("id") != manual_id]
        entries.append(asdict(record))
        _write_library(entries)
        _index_cache[manual_id] = HybridIndex(passages, vectors=vectors, use_dense=vectors is None)
        return record


def add_manual_pdf(pdf_bytes: bytes, brand: str, model_hint: str, *, title: str = "",
                   source_url: str = "", origin: str = "upload", ocr: bool = False,
                   log: LogFn = lambda m, lvl="info": None) -> Tuple[ManualRecord, Optional[str], str]:
    """Validate, index and store a manual PDF. Returns (record, match_level, matched_model).

    ocr=True reads image-only manuals with the vision model instead of rejecting them
    (one LLM call per page - used when seeding the library, not in a live session).
    """
    try:
        pages, meta_title = parse_pdf(pdf_bytes)
    except ValueError as exc:
        if not (ocr and str(exc) == SCANNED_PDF_MESSAGE and llm.available()):
            raise
        log("No text layer - reading the pages with the vision model (OCR)…", "info")
        pages, meta_title = ocr_pages(pdf_bytes, log), ""
        if not has_text_layer(pages):
            raise ValueError("OCR could not read enough text from this PDF.")
    record = _ingest(pdf_bytes, pages, meta_title, brand, model_hint,
                     title=title, source_url=source_url, origin=origin)
    level, matched = match_level(model_hint, record.models)
    return record, level, matched


# --------------------------------------------------------------------------- #
# Download
# --------------------------------------------------------------------------- #

def _http():
    import requests
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT,
                            "Accept": "application/pdf,text/html;q=0.9,*/*;q=0.8",
                            "Accept-Language": "en-GB,en;q=0.9"})
    return session


def _download(session, url: str) -> Tuple[bytes, str]:
    """GET a URL with size cap. Returns (body, content_type)."""
    with session.get(url, stream=True, timeout=DOWNLOAD_TIMEOUT, allow_redirects=True) as resp:
        resp.raise_for_status()
        ctype = resp.headers.get("Content-Type", "").lower()
        body, total = [], 0
        for block in resp.iter_content(chunk_size=256 * 1024):
            total += len(block)
            if total > MAX_PDF_BYTES:
                raise ValueError("file larger than 60 MB")
            body.append(block)
        return b"".join(body), ctype


def _pdf_links(html: bytes, base_url: str, limit: int = 4) -> List[str]:
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    links: List[str] = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        label = (a.get_text(" ") or "").lower()
        low = href.lower()
        looks_pdf = ".pdf" in low
        looks_download = ("download" in low or "download" in label) and ("manual" in low or "manual" in label or "pdf" in label)
        if looks_pdf or looks_download:
            full = urljoin(base_url, href)
            if full.startswith("http") and full not in links:
                links.append(full)
    links.sort(key=lambda u: ".pdf" not in u.lower())
    return links[:limit]


def fetch_pdf(url: str, log: LogFn = lambda m, lvl="info": None, budget: Optional[dict] = None) -> Optional[Tuple[bytes, str]]:
    """Download a PDF from a URL, following one hop from an HTML page. Returns (bytes, final_url)."""
    budget = budget if budget is not None else {"downloads": MAX_DOWNLOADS, "deadline": time.time() + 120}
    session = _http()

    def attempt(target: str) -> Optional[Tuple[bytes, str]]:
        if budget["downloads"] <= 0 or time.time() > budget["deadline"]:
            return None
        budget["downloads"] -= 1
        body, ctype = _download(session, target)
        if _is_pdf(body):
            return body, target
        if "html" in ctype or body[:200].lstrip().lower().startswith((b"<!doctype", b"<html")):
            return ("html", body)  # type: ignore[return-value]
        return None

    try:
        first = attempt(url)
    except Exception as exc:
        log(f"Download failed from {_domain(url)}: {_short_error(exc)}", "warn")
        return None
    if first is None:
        return None
    if first[0] != "html":
        return first
    for link in _pdf_links(first[1], url):
        if budget["downloads"] <= 0 or time.time() > budget["deadline"]:
            break
        log(f"Page on {_domain(url)} links to a document - trying {_domain(link)}…", "info")
        try:
            result = attempt(link)
        except Exception as exc:
            log(f"Download failed from {_domain(link)}: {_short_error(exc)}", "warn")
            continue
        if result is not None and result[0] != "html":
            return result
    return None


def _short_error(exc: Exception) -> str:
    text = str(exc) or exc.__class__.__name__
    return text if len(text) <= 120 else text[:117] + "…"


# --------------------------------------------------------------------------- #
# Web search
# --------------------------------------------------------------------------- #

def _clean_url(url: str) -> str:
    """Undo markdown/JSON escaping that LLM answers add to URLs (e.g. 'SM\\_WW6000T')."""
    url = url.replace("\\u0026", "&").replace("&amp;", "&").replace("\\", "")
    return url.rstrip(".,;:)]}>'\"*")


# Document-type hints in URLs: real user manuals vs. energy labels, quick guides, etc.
GOOD_DOC_HINTS = ("cdctttype=um", "user_manual", "usermanual", "owner", "_ib_", "manual")
BAD_DOC_HINTS = ("quickguide", "quick_guide", "energy", "eu_ev", "fiche", "psti", "declaration",
                 "warranty", "cdctttype=eu", "cdctttype=em", "cdctttype=cd", "brochure",
                 "spec_sheet", "datasheet", "installation_guide")


def _rank_urls(urls: Sequence[str]) -> List[str]:
    scored = []
    seen_files = set()
    for raw in urls:
        url = _clean_url(raw)
        low = url.lower()
        # The same file is often listed for several regions - keep one copy.
        file_key = re.sub(r"[?&]cdsite=[^&]*", "", low)
        if file_key in seen_files:
            continue
        seen_files.add(file_key)
        domain = _domain(url)
        if not domain or any(b in domain for b in BLOCKED_DOMAINS):
            continue
        path = urlparse(url).path.lower()
        if path.endswith(SKIP_EXTENSIONS):
            continue
        score = 0.0
        if path.endswith(".pdf") or ".pdf" in low:
            score += 3
        if any(m in domain for m in MANUFACTURER_DOMAINS):
            score += 2
        if any(s in domain for s in MANUAL_SITES):
            score += 0.5
        if any(h in low for h in GOOD_DOC_HINTS) or "user" in low:
            score += 1
        if any(h in low for h in BAD_DOC_HINTS):
            score -= 2.5
        if "/search" in path or "search?" in low or any(s in domain for s in SEARCH_ENGINES):
            continue
        if score <= 0:
            continue  # no sign this link is a manual at all
        scored.append((score, url))
    scored.sort(key=lambda s: -s[0])
    return [u for _, u in scored]


def _search_prompt(brand: str, model: str) -> str:
    who = f"{brand} {model}" if brand else model
    return (
        f"Find the official user manual (owner's manual) PDF for the {who} washing machine. "
        "I need direct links to the PDF file itself. Prefer the manufacturer's own website or "
        "download CDN (for example samsung.com, downloadcenter.samsung.com, lg.com, gscs.lge.com, "
        "bosch-home.com, ifbappliances.com, whirlpool), then reputable manual sites such as "
        "manualslib or manua.ls. If the exact model is not available, give manuals for the same "
        "model series. List every URL you find on its own line."
    )


def _lookup_message(status: str, brand: str, model: str, record: Optional[ManualRecord],
                    matched: str) -> str:
    who = f"{brand} {model}".strip() if brand and brand.lower() != "unknown" else model
    if status == "exact" and record:
        where = record.source_domain or ("your upload" if record.origin == "upload" else "the local library")
        return f"Found the exact manual for {model}: {record.title} ({record.pages} pages, {where})."
    if status == "similar" and record:
        return (f"Exact manual for {model} not found. Found a manual for a similar model: "
                f"{matched} (same {model_series(model)} series).")
    if status == "skipped":
        return "Model number unknown - manual search skipped; using generic washing-machine knowledge."
    return f"No manual found for {who}."


def find_manual(brand: str, model: str, log: LogFn = lambda m, lvl="info": None) -> ManualLookup:
    """Find the best manual for a model. Never raises."""
    brand = (brand or "").strip()
    brand_known = brand.lower() not in ("", "unknown", "n/a", "none")
    req = canonical_model(model)
    if not req or req in ("UNKNOWN", "NA", "NONE", "?"):
        log("Model number unknown - skipping the manual search.", "warn")
        return ManualLookup("skipped", None, "", _lookup_message("skipped", brand, model, None, ""))

    try:
        return _find_manual(brand if brand_known else "", model, log)
    except Exception as exc:  # the manual agent must never break a diagnosis
        log(f"Manual agent error: {_short_error(exc)}", "warn")
        return ManualLookup("not_found", None, "", _lookup_message("not_found", brand, model, None, ""))


def _best_in_library(brand: str, model: str) -> Tuple[Optional[str], Optional[ManualRecord], str]:
    best: Tuple[Optional[str], Optional[ManualRecord], str] = (None, None, "")
    for record in library():
        if brand and record.brand.lower() not in ("unknown brand", brand.lower()):
            continue
        level, matched = match_level(model, record.models)
        if level == "exact":
            return level, record, matched
        if level == "similar" and best[0] is None:
            best = (level, record, matched)
    return best


def _find_manual(brand: str, model: str, log: LogFn) -> ManualLookup:
    log("Checking the local manual library…", "info")
    level, record, matched = _best_in_library(brand, model)
    if level == "exact":
        log(f"Exact manual already in library: {record.title}.", "ok")
        return ManualLookup("exact", record, matched, _lookup_message("exact", brand, model, record, matched))
    if level == "similar":
        # Ask the user right away instead of making them wait for a slow web search.
        log(f"Similar-model manual in the library: {record.title} ({matched}).", "warn")
        return ManualLookup("similar", record, matched, _lookup_message("similar", brand, model, record, matched))
    log("No matching manual in the library.", "info")

    best_similar = None

    def finish() -> ManualLookup:
        if best_similar:
            rec, m = best_similar
            log(f"Best available: similar-model manual {m}.", "warn")
            return ManualLookup("similar", rec, m, _lookup_message("similar", brand, model, rec, m))
        log("No usable manual found - continuing without one.", "warn")
        return ManualLookup("not_found", None, "", _lookup_message("not_found", brand, model, None, ""))

    if config.OFFLINE:
        log("Offline mode is on - web manual search disabled.", "warn")
        return finish()
    if not llm.available():
        log("Web search unavailable (GROQ_API_KEY not set).", "warn")
        return finish()

    who = f"{brand} {model}".strip()
    log(f"Searching the web for the {who} manual… (this can take up to a minute)", "info")
    try:
        _, urls = llm.web_search(_search_prompt(brand, model))
    except Exception as exc:
        log(f"Web search failed: {_short_error(exc)}", "warn")
        return finish()
    # The download budget starts once the (slow) search has returned.
    deadline = time.time() + SEARCH_BUDGET_SECONDS

    candidates = _rank_urls(urls)[:MAX_DOWNLOADS * 2]
    if not candidates:
        log(f"Web search returned {len(urls)} link(s), none of them a likely manual.", "warn")
        return finish()
    log(f"Web search returned {len(urls)} link(s); {len(candidates)} look like manuals.", "info")

    budget = {"downloads": MAX_DOWNLOADS, "deadline": deadline}
    tried: List[str] = []
    series = model_series(model)
    for n, url in enumerate(candidates, start=1):
        if budget["downloads"] <= 0 or time.time() > deadline:
            log("Download budget used up.", "warn")
            break
        tried.append(url)
        log(f"Downloading candidate {n}/{len(candidates)} from {_domain(url)}…", "info")
        fetched = fetch_pdf(url, log, budget)
        if fetched is None:
            log(f"Rejected {_domain(url)}: no PDF manual at that link.", "warn")
            continue
        pdf_bytes, final_url = fetched
        try:
            pages, meta_title = parse_pdf(pdf_bytes)
        except ValueError as exc:
            log(f"Rejected {_domain(final_url)}: {exc}", "warn")
            continue
        text = "\n".join(t for _, t in pages)
        if brand and not re.search(rf"\b{re.escape(brand)}\b", text, re.IGNORECASE):
            log(f"Rejected {_domain(final_url)}: PDF does not mention {brand}.", "warn")
            continue
        found_models = detect_models(text, model)
        level, matched = match_level(model, found_models)
        if level is None:
            log(f"Rejected {_domain(final_url)}: PDF does not mention the {series} series.", "warn")
            continue
        try:
            record = _ingest(pdf_bytes, pages, meta_title, brand, model, title="",
                             source_url=final_url, origin="web")
        except ValueError as exc:
            log(f"Rejected {_domain(final_url)}: {exc}", "warn")
            continue
        level, matched = match_level(model, record.models)
        if level == "exact":
            log(f"Found exact manual: {record.title} ({record.pages} pages, {record.source_domain}).", "ok")
            return ManualLookup("exact", record, matched,
                                _lookup_message("exact", brand, model, record, matched), tried)
        if level == "similar":
            log(f"Found a similar-model manual ({matched}) on {record.source_domain}.", "info")
            if best_similar is None:
                best_similar = (record, matched)

    lookup = finish()
    lookup.tried = tried
    return lookup
