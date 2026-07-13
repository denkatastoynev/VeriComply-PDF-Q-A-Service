"""In-memory FAISS vector store for per-document chunk embeddings."""

from typing import List, Dict, Tuple
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer

# Shared embedding model — loaded once at import time.
_MODEL_NAME = "all-MiniLM-L6-v2"
_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer(_MODEL_NAME)
    return _model


# document_id -> {"index": faiss.IndexFlatL2, "chunks": List[str]}
_store: Dict[str, Dict] = {}


def embed(texts: List[str]) -> np.ndarray:
    """Return a float32 numpy array of shape (N, dim) for the given texts."""
    model = _get_model()
    vectors = model.encode(texts, convert_to_numpy=True, show_progress_bar=False)
    return vectors.astype(np.float32)


def add_document(document_id: str, chunks: List[str]) -> None:
    """Embed chunks and store them in a new FAISS index for the given document."""
    vectors = embed(chunks)
    dim = vectors.shape[1]
    index = faiss.IndexFlatL2(dim)
    index.add(vectors)
    _store[document_id] = {"index": index, "chunks": chunks}


def query_document(document_id: str, question: str, top_k: int = 3) -> List[str]:
    """Return the top_k most relevant chunks for the given question."""
    if document_id not in _store:
        raise KeyError(f"Document '{document_id}' not found.")

    entry = _store[document_id]
    q_vector = embed([question])
    distances, indices = entry["index"].search(q_vector, top_k)

    results: List[str] = []
    for idx in indices[0]:
        if idx != -1:
            results.append(entry["chunks"][idx])
    return results


def document_exists(document_id: str) -> bool:
    return document_id in _store
