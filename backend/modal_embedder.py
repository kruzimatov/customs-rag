"""The local embedding model (app/rag/embed_local.py) on a Modal GPU, so embedding never loads this machine.

Deploy once: modal deploy modal_embedder.py   (Modal credit, no OpenAI cost)
Use: EMBED_PROVIDER=local with EMBED_BACKEND=modal (the default); the model and max length are passed from app config.
"""
import os

import modal

APP = os.environ.get("MODAL_EMBED_APP", "customs-rag-embedder")
GPU = os.environ.get("MODAL_EMBED_GPU", "L4,A10G,T4").split(",")  # first free type in this order is used
IDLE = int(os.environ.get("MODAL_EMBED_IDLE", "120"))  # seconds a warm GPU waits for the next call before it stops

image = modal.Image.debian_slim(python_version="3.12").pip_install(
    "torch==2.15.0", "sentence-transformers==6.3.0", "transformers==5.23.0"
).env({"HF_HOME": "/cache"})
cache = modal.Volume.from_name(f"{APP}-cache", create_if_missing=True)  # model weights survive cold starts
app = modal.App(APP, image=image)


@app.cls(gpu=GPU, volumes={"/cache": cache}, scaledown_window=IDLE, timeout=600)
class Embedder:
    model: str = modal.parameter()
    max_length: int = modal.parameter()

    @modal.enter()
    def load(self):
        import torch
        from sentence_transformers import SentenceTransformer

        self.encoder = SentenceTransformer(self.model, model_kwargs={"torch_dtype": torch.float16})
        self.encoder.max_seq_length = self.max_length
        cache.commit()

    @modal.method()
    def encode(self, texts: list[str], batch: int) -> list[list[float]]:
        return self.encoder.encode(texts, batch_size=batch, normalize_embeddings=True).tolist()
