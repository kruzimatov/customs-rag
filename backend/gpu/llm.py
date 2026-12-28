"""An open chat model (Qwen) behind vLLM's OpenAI-compatible API on a Modal GPU, so no step needs OpenRouter.

Deploy once: LLM_API_KEY=... modal deploy gpu/llm.py   (Modal credit; the key guards the public URL)
Use: CHAT_BASE_URL / ANSWER_BASE_URL = <printed URL>/v1, every *_MODEL = qwen, key from LLM_API_KEY (.env.local-models).
A bigger model on several GPUs, as its own app: MODAL_LLM_APP=customs-rag-llm-big MODAL_LLM_NAME=qwen-big
MODAL_LLM_MODEL=Qwen/Qwen3-235B-A22B-Instruct-2507-FP8 MODAL_LLM_GPU=H100:4; fetch the weights first on a CPU machine with
`modal run gpu/llm.py::download` (same env) so the GPU start does not spend its timeout downloading.
"""
import os
import subprocess

import modal

APP = os.environ.get("MODAL_LLM_APP", "customs-rag-llm")
MODEL = os.environ.get("MODAL_LLM_MODEL", "Qwen/Qwen3-30B-A3B-Instruct-2507-FP8")
GPU = os.environ.get("MODAL_LLM_GPU", "L40S")  # "H100:4" = four GPUs, the model split across them
NAME = os.environ.get("MODAL_LLM_NAME", "qwen")  # served model name; a new name also keeps eval answer caches apart
IDLE = int(os.environ.get("MODAL_LLM_IDLE", "300"))  # seconds a warm GPU waits for the next request before it stops
MAX_LEN = os.environ.get("MODAL_LLM_MAX_LEN", "32768")  # tokens per request, prompt plus answer
PORT = 8000

# the container imports this file again: the settings travel in the image, or it would serve the defaults
VLLM = os.environ.get("MODAL_LLM_VLLM", "vllm==0.10.1.1,transformers==4.56.2").split(",")  # newer models need newer vLLM
image = modal.Image.debian_slim(python_version="3.12").pip_install(*VLLM).env(
    {"HF_HOME": "/cache", "MODAL_LLM_MODEL": MODEL, "MODAL_LLM_NAME": NAME, "MODAL_LLM_GPU": GPU, "MODAL_LLM_MAX_LEN": MAX_LEN})
cache = modal.Volume.from_name(f"{APP}-cache", create_if_missing=True)  # weights survive cold starts
if modal.is_local() and not os.environ.get("LLM_API_KEY"):
    raise SystemExit("LLM_API_KEY is empty: load .env.local-models first, or the server would be open to anyone")
key = modal.Secret.from_dict({"VLLM_API_KEY": os.environ.get("LLM_API_KEY", "")})  # read at deploy time only
app = modal.App(APP, image=image)


@app.function(volumes={"/cache": cache}, timeout=3600)
def download():
    from huggingface_hub import snapshot_download
    snapshot_download(MODEL)
    cache.commit()


@app.function(gpu=GPU, volumes={"/cache": cache}, secrets=[key], scaledown_window=IDLE, timeout=3600)
@modal.concurrent(max_inputs=16)
@modal.web_server(port=PORT, startup_timeout=1500)
def serve():
    gpus = GPU.split(":")[1] if ":" in GPU else "1"
    subprocess.Popen(["vllm", "serve", MODEL, "--served-model-name", NAME, "--host", "0.0.0.0", "--port", str(PORT),
                      "--max-model-len", MAX_LEN, "--tensor-parallel-size", gpus])
