"""The local cross-encoder (app/rag/rerank.py) on a Modal GPU, so reranking does not load this machine.

Deploy once: modal deploy gpu/reranker.py   (Modal credit, no OpenAI cost)
Use: RERANK_BACKEND=modal in .env; the model and max length are passed from app config on every call.
Qwen3-Reranker models are causal LMs, not cross-encoders: the score is P("yes") that the пункт answers the question
(model card format). Deploy those as their own app: MODAL_RERANK_APP=customs-rag-reranker-qwen MODAL_RERANK_GPU=L40S.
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
QWEN_TASK = "Given a question about Uzbekistan customs law, judge whether the legal provision helps answer it"
QWEN_PREFIX = ("<|im_start|>system\nJudge whether the Document meets the requirements based on the Query and the Instruct "
               'provided. Note that the answer can only be "yes" or "no".<|im_end|>\n<|im_start|>user\n')
QWEN_SUFFIX = "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"


@app.cls(gpu=GPU, volumes={"/cache": cache}, scaledown_window=IDLE, timeout=120)
class Reranker:
    model: str = modal.parameter()
    max_length: int = modal.parameter()

    @modal.enter()
    def load(self):
        import torch
        from sentence_transformers import CrossEncoder

        self.qwen = "Qwen3-Reranker" in self.model
        if self.qwen:
            from transformers import AutoModelForCausalLM, AutoTokenizer
            self.tok = AutoTokenizer.from_pretrained(self.model, padding_side="left")
            self.lm = AutoModelForCausalLM.from_pretrained(self.model, torch_dtype=torch.float16).cuda().eval()
            self.yes, self.no = self.tok.convert_tokens_to_ids("yes"), self.tok.convert_tokens_to_ids("no")
        else:
            self.encoder = CrossEncoder(self.model, max_length=self.max_length, model_kwargs={"torch_dtype": torch.float16})
        cache.commit()

    @modal.method()
    def scores(self, question: str, texts: list[str], batch: int) -> list[float]:
        if not self.qwen:
            return [float(s) for s in self.encoder.predict([(question, t) for t in texts], batch_size=batch)]
        import torch
        out = []
        for i in range(0, len(texts), batch):
            prompts = [f"{QWEN_PREFIX}<Instruct>: {QWEN_TASK}\n<Query>: {question}\n<Document>: {t}{QWEN_SUFFIX}"
                       for t in texts[i:i + batch]]
            # no truncation: it would cut the suffix; the app sends windows of RERANK_WINDOW_CHARS
            enc = self.tok(prompts, padding=True, return_tensors="pt").to("cuda")
            with torch.no_grad():
                last = self.lm(**enc).logits[:, -1, :]
            out += torch.log_softmax(last[:, [self.no, self.yes]].float(), dim=-1)[:, 1].exp().tolist()
        return out
