"""REST API. Run: uvicorn app.main:app   (interactive docs at http://localhost:8000/docs)"""
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from psycopg import sql

from app import config
from app.api import errors
from app.api.gate import GateMiddleware
from app.api.seal import SealMiddleware, load_private_key
from app.api.admin import router as admin_router
from app.api.deps import get_admin_store
from app.api.routes import router
from app.api.settings import APP_ENV, APP_URL, MAX_BODY_BYTES, MAX_UPLOAD_BYTES, PROXY_SECRET, SEAL_PRIVATE_KEY
from app.db import pool
from app.graph import ask, build, postgres_checkpointer
from app.schemas import AskRequest, AskResponse

APP_SQL = Path(__file__).parent.parent / "sql" / "app.sql"


@asynccontextmanager
async def lifespan(app: FastAPI):
    with pool.connection() as conn:  # a half-embedded column hides chunks from vector search
        missing = conn.execute(sql.SQL("SELECT count(*) FROM chunks WHERE {} IS NULL").format(
            sql.Identifier(config.EMBED_COLUMN))).fetchone()[0]
    if missing:
        raise RuntimeError(f"{missing} chunks have no {config.EMBED_COLUMN} vector; run the embed step first")
    with pool.connection() as conn:  # API v1 tables; every statement is IF NOT EXISTS
        conn.execute(APP_SQL.read_text())
    if failed := get_admin_store().fail_unfinished_jobs():
        log.warning("%d admin jobs were cut off by the last restart; marked failed", failed)
    app.state.graph = build(postgres_checkpointer())
    yield


DEV = APP_ENV == "dev"  # API docs only in dev
app = FastAPI(title="Customs regulations Q&A", lifespan=lifespan,
              docs_url="/docs" if DEV else None, redoc_url="/redoc" if DEV else None, openapi_url="/openapi.json" if DEV else None)
errors.install(app)
app.add_middleware(SealMiddleware, private_key=load_private_key(SEAL_PRIVATE_KEY))  # inside CORS: preflights are never sealed
app.add_middleware(CORSMiddleware, allow_origins=[APP_URL], allow_credentials=True,  # only the web app may call with cookies
                   allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Content-Type", "X-CSRF-Token", "X-Seal-Key"],
                   expose_headers=["X-Sealed"])
app.add_middleware(GateMiddleware, secret=PROXY_SECRET, max_body=MAX_BODY_BYTES, max_upload=MAX_UPLOAD_BYTES)  # outermost: refused calls touch nothing
app.include_router(router)
app.include_router(admin_router)


@app.get("/health")
def health():
    with pool.connection() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok"}


# Open and paid with the server's own key, so dev only; the web app uses /api/v1 with each user's key.
@app.post("/ask", response_model=AskResponse, include_in_schema=APP_ENV == "dev")
def ask_question(req: AskRequest, request: Request):
    if APP_ENV != "dev":
        raise errors.ApiError(404, "not_found", "Not found")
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
