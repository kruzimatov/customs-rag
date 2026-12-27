"""Admin document work: add a draft, preview it against the live act, publish it in a background thread.

Rollback is publishing an older version again; unchanged пункты keep their vectors (ingest.load UPSERT_CHUNK).
"""
import base64
import binascii
import logging
import threading
import uuid

from app.api.admin_schemas import Job, Preview, PreviewChunk, VersionInfo
from app.api.admin_store import AdminStore
from app.api.errors import ApiError
from ingest import docx, lex_fetch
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


def add_upload(store: AdminStore, user_id: str, lex_id: str, content_base64: str) -> VersionInfo:
    try:
        markdown = docx.to_markdown(base64.b64decode(content_base64, validate=True), lex_id)
    except binascii.Error:
        raise ApiError(400, "invalid_document", "Файл повреждён при загрузке") from None
    except docx.DocxError as e:
        raise ApiError(400, "invalid_document", str(e)) from None
    return add_markdown(store, user_id, _keep_title(store, lex_id, markdown), "docx")


def _keep_title(store: AdminStore, lex_id: str, markdown: str) -> str:
    """Word often has the title in capitals; an act already loaded keeps its title, so пункт paths stay the same
    and unchanged пункты keep their vectors."""
    live = store.document(lex_id)
    if live is None:
        return markdown
    title = parse_header(markdown.splitlines())[0]["title"]
    return markdown.replace(f"# {title}\n", f"# {live.title}\n", 1).replace(f"## {title}\n", f"## {live.title}\n", 1)


def add_markdown(store: AdminStore, user_id: str, markdown: str, source: str) -> VersionInfo:
    try:
        lex_id = parse_header(markdown.splitlines())[0]["lex_id"]
    except (KeyError, IndexError):
        raise ApiError(400, "invalid_document", "В заголовке документа нет Lex ID") from None
    v = version_of(markdown, store.next_version(lex_id), "draft", source, user_id)
    store.add_version(v)
    store.add_audit(user_id, "draft_added", lex_id, f"v{v.version}, {source}")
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
        out.append("Пункты не найдены: документ пуст или его структура не распознана")
    if n := sum(c.inferred for c in chunks):
        out.append(f"Номера пунктов угаданы парсером ({n}); сверьте с источником")
    if n := len({c.id.split("#")[0] for c in chunks if "#" in c.id}):
        out.append(f"Пункты длиннее {MAX_CHARS} символов разбиты на части ({n})")
    if n := sum("~" in c.id for c in chunks):
        out.append(f"Номера пунктов повторяются в одной части акта ({n})")
    if doc["status"] == "repealed":
        out.append("На lex.uz акт отмечен как утративший силу; чат не ищет по таким актам")
    elif doc["status"] == "unknown":
        out.append("Статус акта неизвестен")
    if same_title:
        out.append(f"Акт с таким же названием уже загружен как {', '.join(same_title)}; публикация добавит вторую копию")
    if chunks and all(c.change == "same" for c in chunks):
        out.append("Отличий от действующего текста нет")
    return out


def publish(store: AdminStore, version_id: str, user_id: str) -> Job:
    v = store.version(version_id)
    if v is None:
        raise _missing()
    if not chunk_text(v.markdown, "check.md")[1]:
        raise ApiError(400, "invalid_document", "Пустой документ нельзя опубликовать")
    job_id = str(uuid.uuid4())
    store.add_job(job_id, "publish", version_id, user_id)
    threading.Thread(target=_run_publish, args=(store, job_id, version_id, user_id), daemon=True).start()
    return store.job(job_id)


def retry(store: AdminStore, job_id: str, user_id: str) -> Job:
    job = store.job(job_id)
    if job is None or job.version_id is None:
        raise ApiError(404, "not_found", "Задача не найдена")
    if job.state != "failed":
        raise ApiError(400, "invalid_document", "Повторить можно только задачу с ошибкой")
    return publish(store, job.version_id, user_id)


def _run_publish(store: AdminStore, job_id: str, version_id: str, user_id: str) -> None:
    # ponytail: one thread per publish, no queue; two admins publishing the same act wait on its row lock
    store.set_job(job_id, "running", 10)
    v = store.version(version_id)
    try:
        embedded = store.publish(version_id)
    except Exception as e:
        log.exception("publish job %s of version %s failed", job_id, version_id)
        store.set_job(job_id, "failed", 0, f"{type(e).__name__}: {e}"[:500])
        store.add_audit(user_id, "publish_failed", v.lex_id, f"v{v.version}")
        return
    store.set_job(job_id, "done", 100)
    store.add_audit(user_id, "published", v.lex_id, f"v{v.version}")
    log.info("publish job %s done: version %s live, %d пункты embedded", job_id, version_id, embedded)
