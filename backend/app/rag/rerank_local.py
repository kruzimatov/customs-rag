"""Local cross-encoder: scores how well each пункт answers the question. Free, runs on this machine,
or on a Modal GPU when RERANK_BACKEND=modal (modal_reranker.py, deployed once).

The model reads the question and the пункт together, so it orders candidates better than search ranks do.
It loads on first use (about 2 GB) and stays in memory.
"""
import logging
from functools import lru_cache

from app import config

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _model():
    import torch  # heavy; imported only when the reranker is switched on
    from sentence_transformers import CrossEncoder

    gpu = torch.backends.mps.is_available() or torch.cuda.is_available()
    kwargs = {"torch_dtype": torch.float16} if gpu else {}  # half precision: faster, same order
    model = CrossEncoder(config.LOCAL_RERANK_MODEL, max_length=config.LOCAL_RERANK_MAX_LENGTH, model_kwargs=kwargs)
    log.info("local reranker %s loaded on %s", config.LOCAL_RERANK_MODEL, model.device)
    return model


@lru_cache(maxsize=1)
def _remote():
    import modal

    cls = modal.Cls.from_name(config.MODAL_RERANK_APP, "Reranker")
    return cls(model=config.LOCAL_RERANK_MODEL, max_length=config.LOCAL_RERANK_MAX_LENGTH)


def scores(question: str, texts: list[str]) -> list[float]:
    """One relevance score per text, higher is better."""
    if config.RERANK_BACKEND == "modal":  # errors propagate; the Modal function has its own 120 s timeout
        return _remote().scores.remote(question, texts, config.LOCAL_RERANK_BATCH)
    pairs = [(question, text) for text in texts]
    return [float(s) for s in _model().predict(pairs, batch_size=config.LOCAL_RERANK_BATCH)]
