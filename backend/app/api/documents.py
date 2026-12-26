"""Admin document work: add a draft, preview it against the live act, publish it in a background thread.

Rollback is publishing an older version again; unchanged пункты keep their vectors (ingest.load UPSERT_CHUNK).
"""
import logging
import threading
import uuid

from app.api.admin_schemas import Job, Preview, PreviewChunk, VersionInfo
from app.api.admin_store import AdminStore
from app.api.errors import ApiError
from ingest import lex_fetch
from ingest.chunker import MAX_CHARS, chunk_text, parse_header
from ingest.versions import version_of

log = logging.getLogger(__name__)


def _missing() -> ApiError:
    return ApiError(404, "not_found", "Версия не найдена")


def add_link(store: AdminStore, user_id: str, url: str) -> VersionInfo:
    try:
        _, markdown = lex_fetch.fetch(url)
    except lex_fetch.LexError as e:
        raise ApiError(400, "invalid_document", str(e)) from None
    return add_markdown(store, user_id, markdown, "lex_url")


def add_markdown(store: AdminStore, user_id: str, markdown: str, source: str) -> VersionInfo:
    try:
        lex_id = parse_header(markdown.splitlines())[0]["lex_id"]
    except (KeyError, IndexError):
        raise ApiError(400, "invalid_document", "The document has no Lex ID in its header") from None
    v = version_of(markdown, store.next_version(lex_id), "draft", source, user_id)
    store.add_version(v)
    log.info("draft %s of act %s added from %s", v.version, lex_id, source)
    return store.version_info(v.id)


def preview(store: AdminStore, version_id: str) -> Preview:
    v = store.version(version_id)
    if v is None:
        raise _missing()
    doc, chunks = chunk_text(v.markdown, "preview.md")
    live = store.live_chunks(v.lex_id)
    items = [PreviewChunk(id=c["id"], path=c["path"], text=c["text"], inferred=c["inferred"],
                          change="added" if c["id"] not in live else
                          "same" if live[c["id"]] == (c["path"], c["text"]) else "changed") for c in chunks]
    warnings = _warnings(doc, items, store.same_title(doc["title"], v.lex_id))
    return Preview(version=store.version_info(version_id), title=doc["title"], status=doc["status"],
                   entry_into_force=doc["entry_into_force"], chunks=items,
                   removed=sorted(live.keys() - {c.id for c in items}), warnings=warnings)


def _warnings(doc: dict, chunks: list[PreviewChunk], same_title: list[str]) -> list[str]:
    out = []
    if not chunks:
        out.append("No пункты found: the document is empty or its structure was not recognised")
    if n := sum(c.inferred for c in chunks):
        out.append(f"{n} пункт numbers were guessed by the parser; check them against the source")
    if n := len({c.id.split("#")[0] for c in chunks if "#" in c.id}):
        out.append(f"{n} пункты are longer than {MAX_CHARS} characters and were split into pieces")
    if n := sum("~" in c.id for c in chunks):
        out.append(f"{n} пункт numbers appear twice in one part of the act")
    if doc["status"] == "repealed":
        out.append("lex.uz marks this act as repealed; the chatbot does not search repealed acts")
    elif doc["status"] == "unknown":
        out.append("The act status is unknown")
    if same_title:
        out.append(f"An act with the same title is already loaded as {', '.join(same_title)}; publishing adds a second copy")
    if chunks and all(c.change == "same" for c in chunks):
        out.append("No changes against the live text")
    return out


def publish(store: AdminStore, version_id: str, user_id: str) -> Job:
    v = store.version(version_id)
    if v is None:
        raise _missing()
    if not chunk_text(v.markdown, "check.md")[1]:
        raise ApiError(400, "invalid_document", "An empty document cannot be published")
    job_id = str(uuid.uuid4())
    store.add_job(job_id, "publish", version_id, user_id)
    threading.Thread(target=_run_publish, args=(store, job_id, version_id), daemon=True).start()
    return store.job(job_id)


def retry(store: AdminStore, job_id: str, user_id: str) -> Job:
    job = store.job(job_id)
    if job is None or job.version_id is None:
        raise ApiError(404, "not_found", "Задача не найдена")
    if job.state != "failed":
        raise ApiError(400, "invalid_document", "Only a failed job can be retried")
    return publish(store, job.version_id, user_id)


def _run_publish(store: AdminStore, job_id: str, version_id: str) -> None:
    # ponytail: one thread per publish, no queue; two admins publishing the same act wait on its row lock
    store.set_job(job_id, "running", 10)
    try:
        embedded = store.publish(version_id)
    except Exception as e:
        log.exception("publish job %s of version %s failed", job_id, version_id)
        store.set_job(job_id, "failed", 0, f"{type(e).__name__}: {e}"[:500])
        return
    store.set_job(job_id, "done", 100)
    log.info("publish job %s done: version %s live, %d пункты embedded", job_id, version_id, embedded)
