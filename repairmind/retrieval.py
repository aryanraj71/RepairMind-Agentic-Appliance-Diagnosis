"""BM25 retrieval over the local prototype knowledge base.

Documents in knowledge/docs are split into paragraph chunks. The query is built
from the extracted symptom tags plus the display names of the two leading
hypotheses, so retrieval follows the belief state rather than the raw complaint.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import numpy as np
from rank_bm25 import BM25Okapi
from rich.box import ROUNDED
from rich.table import Table

from . import embeddings, ui

DOCS_DIR = Path(__file__).resolve().parent.parent / "knowledge" / "docs"
SOURCE_LINE_PREFIX = "Source:"

TOKEN_RE = re.compile(r"[a-z0-9]+")
STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "is", "it", "that", "this", "on",
    "for", "with", "as", "at", "by", "from", "are", "be", "not", "but", "if", "so",
}


@dataclass
class Chunk:
    doc_id: str
    title: str
    source: str
    index: int
    text: str

    @property
    def ref(self) -> str:
        return f"{self.doc_id}#{self.index}"

    def snippet(self, length: int = 140) -> str:
        flat = re.sub(r"\s+", " ", self.text).strip()
        return flat if len(flat) <= length else flat[: length - 1].rstrip() + "…"


def tokenize(text: str) -> List[str]:
    return [t for t in TOKEN_RE.findall(text.lower()) if t not in STOPWORDS and len(t) > 1]


def load_chunks(docs_dir: Path = DOCS_DIR) -> List[Chunk]:
    chunks: List[Chunk] = []
    for path in sorted(docs_dir.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        lines = raw.splitlines()
        title = lines[0].lstrip("# ").strip() if lines else path.stem
        source = next((ln.strip() for ln in lines if ln.startswith(SOURCE_LINE_PREFIX)),
                      "Source: RepairMind prototype knowledge base")
        body = "\n".join(ln for ln in lines
                         if not ln.startswith("#") and not ln.startswith(SOURCE_LINE_PREFIX))
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
        for i, paragraph in enumerate(paragraphs):
            chunks.append(Chunk(doc_id=path.stem, title=title, source=source,
                                index=i, text=paragraph))
    if not chunks:
        raise RuntimeError(f"No knowledge-base documents found in {docs_dir}")
    return chunks


class KnowledgeBase:
    """Thin BM25 wrapper - the retrieval half of the prototype RAG pipeline."""

    def __init__(self, docs_dir: Path = DOCS_DIR):
        self.chunks = load_chunks(docs_dir)
        self.bm25 = BM25Okapi([tokenize(c.title + " " + c.text) for c in self.chunks])

    @property
    def n_documents(self) -> int:
        return len({c.doc_id for c in self.chunks})

    def build_query(self, symptom_tags: Sequence[str], hypothesis_names: Sequence[str],
                    symptom_names: Dict[str, str] = None) -> str:
        parts: List[str] = []
        for tag in symptom_tags:
            parts.append(tag.replace("_", " "))
            if symptom_names and tag in symptom_names:
                parts.append(symptom_names[tag])
        parts.extend(hypothesis_names)
        return " ".join(parts) if parts else "washing machine noise diagnosis"

    def search(self, query: str, k: int = 3) -> List[dict]:
        scores = self.bm25.get_scores(tokenize(query))
        order = sorted(range(len(self.chunks)), key=lambda i: scores[i], reverse=True)[:k]
        return [{
            "ref": self.chunks[i].ref,
            "doc_id": self.chunks[i].doc_id,
            "title": self.chunks[i].title,
            "source": self.chunks[i].source,
            "score": round(float(scores[i]), 3),
            "snippet": self.chunks[i].snippet(),
        } for i in order if scores[i] > 0]


def render_results(query: str, results: List[dict]) -> None:
    ui.note(f"  query: {query}")
    if not results:
        ui.warn("No knowledge-base chunks matched the query.")
        return
    table = Table(box=ROUNDED, border_style="blue", title="Top retrieved evidence (BM25)",
                  title_style="bold white", expand=False)
    table.add_column("#", justify="right", style="dim", width=2)
    table.add_column("Document", style="cyan", width=34)
    table.add_column("Score", justify="right", width=6)
    table.add_column("Snippet", style="white", width=58)
    for i, result in enumerate(results, start=1):
        table.add_row(str(i), result["title"], f"{result['score']:.2f}", result["snippet"])
    ui.console.print(table)


def retrieve_for_state(kb: KnowledgeBase, symptom_tags: Sequence[str],
                       beliefs: Dict[str, float], fault_names: Dict[str, str],
                       symptom_names: Dict[str, str], k: int = 3) -> tuple:
    """Build a belief-aware query and run it. Returns (query, results)."""
    top = sorted(beliefs.items(), key=lambda kv: kv[1], reverse=True)[:2]
    # The leading hypothesis is repeated so BM25 term frequency reflects the
    # belief ranking rather than treating both candidates as equally likely.
    names = [fault_names[top[0][0]], fault_names[top[0][0]]]
    if len(top) > 1:
        names.append(fault_names[top[1][0]])
    query = kb.build_query(symptom_tags, names, symptom_names)
    return query, kb.search(query, k=k)


# --------------------------------------------------------------------------- #
# v1.0 hybrid retrieval: BM25 + dense embeddings, fused with reciprocal rank
# --------------------------------------------------------------------------- #

@dataclass
class Passage:
    """A retrievable unit from any source (knowledge base chunk or manual page chunk)."""
    ref: str
    title: str
    source: str
    text: str
    page: Optional[int] = None
    origin: str = "kb"          # "kb" | "manual"

    def snippet(self, length: int = 220) -> str:
        flat = re.sub(r"\s+", " ", self.text).strip()
        return flat if len(flat) <= length else flat[: length - 1].rstrip() + "…"

    def to_dict(self) -> dict:
        return {"ref": self.ref, "title": self.title, "source": self.source,
                "text": self.text, "page": self.page, "origin": self.origin}

    @classmethod
    def from_dict(cls, data: dict) -> "Passage":
        return cls(ref=data["ref"], title=data["title"], source=data.get("source", ""),
                   text=data["text"], page=data.get("page"), origin=data.get("origin", "kb"))


class HybridIndex:
    """Sparse (BM25) and dense (sentence-embedding) retrieval fused with RRF.

    Each retriever ranks the passages independently; a passage's fused score is
    sum(1 / (RRF_K + rank)) over the retrievers that returned it. BM25 catches exact
    tokens such as error codes and part names, embeddings catch paraphrases. If
    embeddings are unavailable the index degrades to BM25 only.
    """

    RRF_K = 60

    def __init__(self, passages: List[Passage], vectors: Optional[np.ndarray] = None,
                 use_dense: bool = True):
        if not passages:
            raise ValueError("HybridIndex needs at least one passage")
        self.passages = passages
        self.bm25 = BM25Okapi([tokenize(p.title + " " + p.text) for p in passages])
        if vectors is None and use_dense:
            vectors = embeddings.encode([p.title + ". " + p.text for p in passages])
        self.vectors = vectors

    @property
    def dense(self) -> bool:
        return self.vectors is not None

    def search(self, query: str, k: int = 3, pool: int = 25) -> List[dict]:
        sparse = self.bm25.get_scores(tokenize(query))
        sparse_order = [i for i in np.argsort(-sparse)[:pool] if sparse[i] > 0]

        dense_scores = None
        dense_order: List[int] = []
        if self.vectors is not None:
            q = embeddings.encode([query])
            if q is not None:
                dense_scores = self.vectors @ q[0]
                dense_order = list(np.argsort(-dense_scores)[:pool])

        fused: Dict[int, float] = {}
        for order in (sparse_order, dense_order):
            for rank, idx in enumerate(order):
                fused[int(idx)] = fused.get(int(idx), 0.0) + 1.0 / (self.RRF_K + rank + 1)

        best = sorted(fused, key=lambda i: fused[i], reverse=True)[:k]
        results = []
        for i in best:
            p = self.passages[i]
            results.append({
                "ref": p.ref, "title": p.title, "source": p.source, "page": p.page,
                "origin": p.origin, "snippet": p.snippet(), "text": p.text,
                "score": round(fused[i], 4),
                "bm25": round(float(sparse[i]), 3),
                "dense": round(float(dense_scores[i]), 3) if dense_scores is not None else None,
            })
        return results


def kb_passages(docs_dir: Path = DOCS_DIR) -> List[Passage]:
    return [Passage(ref=c.ref, title=c.title, source=c.source.replace("Source: ", ""),
                    text=c.text, page=None, origin="kb")
            for c in load_chunks(docs_dir)]


_kb_index: Optional[HybridIndex] = None


def kb_index() -> HybridIndex:
    """Shared hybrid index over the generic washing-machine knowledge base."""
    global _kb_index
    if _kb_index is None:
        _kb_index = HybridIndex(kb_passages())
    return _kb_index


def belief_query(symptom_tags: Sequence[str], beliefs: Dict[str, float],
                 fault_names: Dict[str, str], symptom_names: Dict[str, str]) -> str:
    """Same belief-aware query as retrieve_for_state, usable with any index."""
    top = sorted(beliefs.items(), key=lambda kv: kv[1], reverse=True)[:2]
    parts: List[str] = []
    for tag in symptom_tags:
        parts.append(symptom_names.get(tag, tag.replace("_", " ")))
    parts.extend([fault_names[top[0][0]], fault_names[top[0][0]]])
    if len(top) > 1:
        parts.append(fault_names[top[1][0]])
    return " ".join(parts) if parts else "washing machine noise diagnosis"


def rerank_with_cross_encoder(query: str, results: List[dict]) -> List[dict]:
    """PLANNED: hybrid retrieval with dense vectors and cross-encoder reranking.

    v1.0 implements the BM25 + dense fusion (HybridIndex above); cross-encoder
    reranking of the fused candidates remains future work.
    """
    raise NotImplementedError("Dense retrieval + reranking is planned future work.")
