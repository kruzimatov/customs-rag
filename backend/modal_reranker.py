"""The local cross-encoder (app/rag/rerank.py) on a Modal GPU, so reranking does not load this machine.

Deploy once: modal deploy modal_reranker.py   (Modal credit, no OpenAI cost)
Use: RERANK_BACKEND=modal in .env; the model and max length are passed from app config on every call.
"""
import os

import modal

APP = os.environ.get("MODAL_RERANK_APP", "customs-rag-reranker")
GPU = os.environ.get("MODAL_RERANK_GPU", "L4,A10G,T4").split(",")  # first free type in this order is used
IDLE = int(os.environ.get("MODAL_RERANK_IDLE", "120"))  # seconds a warm GPU waits for the next call before it stops

image = modal.Image.debian_slim(python_version="3.12").pip_install(
    "torch==2.15.0", "sentence-transformers==6.3.0", "transformers==5.23.0"
).env({"HF_HOME": "/cache"})
cache = modal.Volume.from_name(f"{APP}-cache", create_if_missing=True)  # model weights survive cold starts
app = modal.App(APP, image=image)


@app.cls(gpu=GPU, volumes={"/cache": cache}, scaledown_window=IDLE, timeout=120)
class Reranker:
    model: str = modal.parameter()
    max_length: int = modal.parameter()

    @modal.enter()
    def load(self):
        import torch
        from sentence_transformers import CrossEncoder

        self.encoder = CrossEncoder(self.model, max_length=self.max_length, model_kwargs={"torch_dtype": torch.float16})
        cache.commit()

    @modal.method()
    def scores(self, question: str, texts: list[str], batch: int) -> list[float]:
        return [float(s) for s in self.encoder.predict([(question, t) for t in texts], batch_size=batch)]
