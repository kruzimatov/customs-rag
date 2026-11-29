"""REST API. Run: uvicorn app.main:app   (interactive docs at http://localhost:8000/docs)"""
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from psycopg import sql

from app import config
from app.db import pool
from app.graph import ask, build, postgres_checkpointer
from app.schemas import AskRequest, AskResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    with pool.connection() as conn:  # a half-embedded column hides chunks from vector search
        missing = conn.execute(sql.SQL("SELECT count(*) FROM chunks WHERE {} IS NULL").format(
            sql.Identifier(config.EMBED_COLUMN))).fetchone()[0]
    if missing:
        raise RuntimeError(f"{missing} chunks have no {config.EMBED_COLUMN} vector; run the embed step first")
    app.state.graph = build(postgres_checkpointer())
    yield


app = FastAPI(title="Customs regulations Q&A", lifespan=lifespan)


@app.get("/health")
def health():
    with pool.connection() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask_question(req: AskRequest, request: Request):
    conversation_id = req.conversation_id or str(uuid.uuid4())
    r = ask(request.app.state.graph, req.question, conversation_id)
    cited = {cid for s in r["answer"] for cid in s["citation_ids"]}
    citations = [
        {"id": s["id"], "path": s["path"], "source_url": f"https://lex.uz/docs/{s['lex_id']}"}
        for s in r["sources"]
        if s["id"] in cited
    ]
    return AskResponse(
        conversation_id=conversation_id,
        status=r["status"],
        answer=r["text"],
        sentences=r["answer"],
        citations=citations,
        notes=["as_of_date is accepted but not applied yet"] if req.as_of_date else [],
    )
