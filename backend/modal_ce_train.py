"""Fine-tune the cross-encoder on eval/ce_data.py rows, on a Modal GPU (Modal credit, no OpenAI cost).

  modal run modal_ce_train.py --data eval/ce-train.jsonl --name v1

The model is saved in the reranker's volume, so modal_reranker.py serves it with LOCAL_RERANK_MODEL=/cache/tuned/v1.
Loss: softmax over each question's positive and negatives, the positive should win. A held-out slice reports how often
the positive ranks first, before and after training.
"""
import json
import os

import modal

BASE = os.environ.get("CE_BASE_MODEL", "BAAI/bge-reranker-v2-m3")
RERANK_APP = os.environ.get("MODAL_RERANK_APP", "customs-rag-reranker")
GPU = os.environ.get("MODAL_TRAIN_GPU", "L40S,A100-40GB,A10G").split(",")  # first free type in this order is used
LR = float(os.environ.get("CE_LR", "1e-5"))
GROUPS = int(os.environ.get("CE_GROUPS", "4"))  # questions per step, each with its positive and negatives
MAX_LENGTH = int(os.environ.get("LOCAL_RERANK_MAX_LENGTH", "512"))  # same as serving
HOLDOUT = int(os.environ.get("CE_HOLDOUT", "150"))  # rows kept out of training to measure

image = modal.Image.debian_slim(python_version="3.12").pip_install(
    "torch==2.15.0", "sentence-transformers==6.3.0", "transformers==5.23.0"
).env({"HF_HOME": "/cache"})
cache = modal.Volume.from_name(f"{RERANK_APP}-cache", create_if_missing=True)  # shared with modal_reranker.py
app = modal.App("customs-rag-ce-train", image=image)


@app.function(gpu=GPU, volumes={"/cache": cache}, timeout=3 * 3600)
def train(data: str, name: str, base: str, lr: float, groups: int, max_length: int, holdout: int) -> dict:
    import random

    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

    rows = [json.loads(line) for line in open(f"/cache/{data}", encoding="utf-8") if line.strip()]
    assert len({len(r["negatives"]) for r in rows}) == 1, "every row needs the same number of negatives"
    random.Random(0).shuffle(rows)
    test, rows = rows[:holdout], rows[holdout:]
    tok = AutoTokenizer.from_pretrained(base)
    model = AutoModelForSequenceClassification.from_pretrained(base).cuda()
    model.gradient_checkpointing_enable()  # XLM-R large with 32 long pairs per step; trades time for memory

    def scores(batch):  # (questions, 1 + negatives); column 0 is the positive
        pairs = [(r["question"], t) for r in batch for t in [r["positive"], *r["negatives"]]]
        enc = tok([q for q, _ in pairs], [t for _, t in pairs], truncation="only_second", max_length=max_length,
                  padding=True, return_tensors="pt").to("cuda")
        with torch.autocast("cuda", dtype=torch.bfloat16):
            return model(**enc).logits.view(len(batch), -1).float()

    @torch.no_grad()
    def positive_first(part):
        model.eval()
        hits = sum((scores(part[i : i + groups]).argmax(1) == 0).sum().item() for i in range(0, len(part), groups))
        model.train()
        return hits / len(part)

    before = positive_first(test)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    steps = (len(rows) + groups - 1) // groups
    sched = get_linear_schedule_with_warmup(opt, steps // 10, steps)
    model.train()
    for step, i in enumerate(range(0, len(rows), groups)):
        out = scores(rows[i : i + groups])
        loss = torch.nn.functional.cross_entropy(out, torch.zeros(len(out), dtype=torch.long, device="cuda"))
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        sched.step()
        opt.zero_grad()
        if step % 50 == 0:
            print(f"step {step}/{steps} loss {loss.item():.3f}", flush=True)
    after = positive_first(test)
    path = f"/cache/tuned/{name}"
    model.save_pretrained(path)
    tok.save_pretrained(path)
    cache.commit()
    return {"trained_on": len(rows), "held_out": len(test), "positive_first_before": round(before, 3),
            "positive_first_after": round(after, 3), "saved": path}


@app.local_entrypoint()
def main(data: str, name: str):
    remote = f"train/{name}.jsonl"
    with cache.batch_upload(force=True) as batch:
        batch.put_file(data, remote)
    print(train.remote(remote, name, BASE, LR, GROUPS, MAX_LENGTH, HOLDOUT))
