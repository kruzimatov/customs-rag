"""Local embedding model (e.g. BAAI/bge-m3): free, runs on this machine, used when EMBED_PROVIDER=local.

It loads on first use (about 2 GB) and stays in memory. Vectors are normalised, so cosine distance works as with OpenAI.
"""
import logging
from functools import lru_cache

import numpy as np

from app import config

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _model():
    import torch  # heavy; imported only when the local model is used
    from sentence_transformers import SentenceTransformer

    gpu = torch.backends.mps.is_available() or torch.cuda.is_available()
    kwargs = {"torch_dtype": torch.float16} if gpu else {}
    model = SentenceTransformer(config.EMBED_MODEL, model_kwargs=kwargs)
    model.max_seq_length = config.EMBED_MAX_TOKENS
    log.info("local embedding model %s loaded on %s", config.EMBED_MODEL, model.device)
    return model


def encode(texts: list[str]) -> np.ndarray:
    """One normalised vector per text, as float32 rows."""
    vectors = _model().encode(texts, batch_size=config.EMBED_BATCH, normalize_embeddings=True)
    return np.asarray(vectors, dtype=np.float32)
