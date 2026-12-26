"""What one answer cost, as OpenRouter reports it in each response's usage.cost (no price table to keep current)."""
import logging
import threading

from langchain_core.callbacks import BaseCallbackHandler

log = logging.getLogger(__name__)


class CostMeter(BaseCallbackHandler):
    """Sums usage.cost over every chat call of one graph run; calls without it are counted and logged."""

    def __init__(self):
        self.usd = 0.0
        self.unpriced = 0
        self._lock = threading.Lock()  # graph steps and reranker batches call from worker threads

    def on_llm_end(self, response, **kwargs):
        cost = ((response.llm_output or {}).get("token_usage") or {}).get("cost")
        with self._lock:
            if cost is None:
                self.unpriced += 1
            else:
                self.usd += float(cost)

    def total(self) -> float:
        if self.unpriced:
            log.warning("%d chat calls had no usage.cost; the recorded cost is too low", self.unpriced)
        return self.usd
