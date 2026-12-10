"""
Semantic similarity with Sentence Transformers (plus a keyword fallback).

Key idea
--------
A Sentence-Transformer model converts a piece of text into an "embedding": a
list of 384 numbers that captures its meaning. Texts with similar meaning get
embeddings that point in a similar direction, which we measure with cosine
similarity:

    cosine(a, b) = (a . b) / (|a| * |b|)       -> roughly 0 (unrelated) to 1 (same meaning)

Because we ask the model for *normalised* embeddings (length 1), the cosine
similarity is simply the dot product, which makes the maths very cheap.

Model: sentence-transformers/all-MiniLM-L6-v2
    - about 90 MB, runs on a normal laptop CPU
    - downloaded automatically on first use, then cached on disk

If the model cannot be loaded (no internet on first run, missing packages...)
the analyzer switches to keyword overlap and says so clearly in its output.
"""

import logging
import re
import threading

import numpy as np

logger = logging.getLogger(__name__)

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

# Model state is shared by all requests. The lock stops two requests from
# loading the model at the same time.
_model = None
_load_error = None
_load_attempted = False
_lock = threading.Lock()

# Cache of embeddings for short texts that repeat across requests (the skill
# descriptions from the dictionary), so they are only computed once.
_embedding_cache = {}


def load_model():
    """
    Load the Sentence-Transformer model once. Returns True if it is available.

    The import is inside the function so the app still starts (in fallback
    mode) even if sentence-transformers / torch are not installed.
    """
    global _model, _load_error, _load_attempted
    with _lock:
        if _load_attempted:
            return _model is not None
        _load_attempted = True
        try:
            from sentence_transformers import SentenceTransformer
            logger.info("Loading AI model %s (first run downloads about 90 MB)...", MODEL_NAME)
            _model = SentenceTransformer(MODEL_NAME, device="cpu")
            logger.info("AI model loaded.")
        except Exception as exc:  # network errors, missing packages, corrupted cache...
            _load_error = f"{type(exc).__name__}: {exc}"
            logger.error("Could not load AI model, using keyword fallback. Reason: %s", _load_error)
        return _model is not None


def is_available():
    """True if semantic analysis can be used (loads the model on first call)."""
    return load_model()


def get_status():
    """Describe the model state for the /api/health endpoint."""
    if _model is not None:
        return {"ready": True, "mode": "semantic", "model": MODEL_NAME}
    if _load_attempted:
        return {"ready": False, "mode": "keyword_fallback", "model": MODEL_NAME,
                "message": "Semantic model unavailable: " + str(_load_error)}
    return {"ready": False, "mode": "not_loaded", "model": MODEL_NAME,
            "message": "Model loads on first analysis."}


def embed(texts, use_cache=False):
    """
    Convert a list of texts into a 2-D numpy array of normalised embeddings
    (one row per text). Requires the model to be loaded.
    """
    if _model is None:
        raise RuntimeError("Semantic model is not loaded.")
    if not texts:
        return np.zeros((0, 384), dtype=np.float32)

    if not use_cache:
        return _model.encode(texts, normalize_embeddings=True, convert_to_numpy=True,
                             batch_size=32, show_progress_bar=False)

    missing = [t for t in dict.fromkeys(texts) if t not in _embedding_cache]
    if missing:
        vectors = _model.encode(missing, normalize_embeddings=True, convert_to_numpy=True,
                                batch_size=32, show_progress_bar=False)
        for text, vector in zip(missing, vectors):
            _embedding_cache[text] = vector
    return np.vstack([_embedding_cache[t] for t in texts])


def similarity_matrix(texts_a, texts_b, use_cache=False):
    """
    Cosine similarity between every text in A and every text in B.
    Result shape: (len(A), len(B)). Values are rounded to 4 decimals so that
    identical inputs always give identical results.
    """
    emb_a = embed(texts_a, use_cache)
    emb_b = embed(texts_b, use_cache)
    # Normalised vectors -> dot product == cosine similarity.
    return np.round(emb_a @ emb_b.T, 4)


def average_best_match(query_segments, reference_segments):
    """
    For every query segment (e.g. a job-description sentence), find the most
    similar reference segment (e.g. a resume sentence) and average those best
    scores. This answers: "on average, how well is each job requirement
    covered by something written in the resume?"
    """
    if not query_segments or not reference_segments:
        return 0.0
    matrix = similarity_matrix(query_segments, reference_segments)
    return round(float(matrix.max(axis=1).mean()), 4)


# ---------------------------------------------------------------------------
# Keyword fallback (NOT semantic AI - used only when the model is unavailable)
# ---------------------------------------------------------------------------
_STOP_WORDS = set("""
a an and are as at be been but by can for from has have in into is it its of on or our
that the their this to we will with you your they them who what which while about across
also any all able other more most such than then there these those through using use used
work working team role job candidate experience strong good ability skills knowledge
""".split())


def _content_words(text):
    return {word for word in re.findall(r"[a-z][a-z0-9+#.]*", text.lower())
            if len(word) > 2 and word not in _STOP_WORDS}


def keyword_overlap(job_text, resume_text):
    """
    Fraction of the job description's content words that also appear in the
    resume (0..1). A transparent, purely lexical measure.
    """
    job_words = _content_words(job_text)
    if not job_words:
        return 0.0
    resume_words = _content_words(resume_text)
    return round(len(job_words & resume_words) / len(job_words), 4)
