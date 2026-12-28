"""Admin routes, mounted at /api/v1/admin. Every route depends on AdminDep: the role is checked on the server."""
from fastapi import APIRouter

from app.api import documents, people
from app.api.admin_schemas import (AddLink, AuditRow, DocumentDetail, DocumentRow, FeedbackKind, FeedbackRow, Job, Overview,
                                   Preview, QuestionDetail, QuestionKind, QuestionRow, Revealed, Searchable, Upload, Usage,
                                   UserPatch, UserRow, VersionInfo)
from app.api.deps import AdminDep, AdminStoreDep
from app.api.errors import ApiError
from app.api.settings import DAILY_LIMIT_USD

router = APIRouter(prefix="/api/v1/admin")


@router.get("/documents")
def list_documents(_: AdminDep, store: AdminStoreDep) -> list[DocumentRow]:
    return store.documents()


@router.post("/documents", status_code=201)
def add_document(body: AddLink, session: AdminDep, store: AdminStoreDep) -> VersionInfo:
    return documents.add_link(store, session.user.id, body.url)


@router.post("/documents/upload", status_code=201)
def upload_document(body: Upload, session: AdminDep, store: AdminStoreDep) -> VersionInfo:
    return documents.add_upload(store, session.user.id, body.lex_id, body.content_base64)


@router.get("/documents/{lex_id}")
def get_document(lex_id: str, _: AdminDep, store: AdminStoreDep) -> DocumentDetail:
    detail = DocumentDetail(document=store.document(lex_id), versions=store.versions(lex_id))
    if detail.document is None and not detail.versions:
        raise ApiError(404, "not_found", "Документ не найден")
    return detail


@router.patch("/documents/{lex_id}/searchable")
def set_searchable(lex_id: str, body: Searchable, session: AdminDep, store: AdminStoreDep) -> DocumentRow:
    if not store.set_searchable(lex_id, body.searchable):
        raise ApiError(404, "not_found", "Документ не найден")
    store.add_audit(session.user.id, "shown" if body.searchable else "hidden", lex_id)
    return store.document(lex_id)


@router.get("/versions/{version_id}/preview")
def preview(version_id: str, _: AdminDep, store: AdminStoreDep) -> Preview:
    return documents.preview(store, version_id)


@router.post("/versions/{version_id}/publish", status_code=202)
def publish(version_id: str, session: AdminDep, store: AdminStoreDep) -> Job:
    """Also the rollback: publishing an older version makes it live again."""
    return documents.publish(store, version_id, session.user.id)


@router.get("/jobs")
def list_jobs(_: AdminDep, store: AdminStoreDep) -> list[Job]:
    return store.jobs()


@router.get("/jobs/{job_id}")
def get_job(job_id: str, _: AdminDep, store: AdminStoreDep) -> Job:
    job = store.job(job_id)
    if job is None:
        raise ApiError(404, "not_found", "Задача не найдена")
    return job


@router.post("/jobs/{job_id}/retry", status_code=202)
def retry_job(job_id: str, session: AdminDep, store: AdminStoreDep) -> Job:
    return documents.retry(store, job_id, session.user.id)


@router.get("/usage")
def usage(_: AdminDep, store: AdminStoreDep, days: int = 30) -> Usage:
    return Usage(days=store.usage(min(max(days, 1), 365)), limit_usd=DAILY_LIMIT_USD or None)


@router.get("/feedback")
def feedback(_: AdminDep, store: AdminStoreDep, kind: FeedbackKind = "all") -> list[FeedbackRow]:
    return store.feedback(kind)


@router.get("/overview")
def overview(_: AdminDep, store: AdminStoreDep, days: int = 7) -> Overview:
    return store.overview(min(max(days, 1), 365))


@router.get("/users")
def list_users(_: AdminDep, store: AdminStoreDep) -> list[UserRow]:
    return store.users()


@router.patch("/users/{user_id}")
def update_user(user_id: str, body: UserPatch, session: AdminDep, store: AdminStoreDep) -> UserRow:
    return people.update(store, session.user.id, user_id, body)


@router.get("/audit")
def audit(_: AdminDep, store: AdminStoreDep) -> list[AuditRow]:
    return store.audit()


@router.get("/questions")
def questions(_: AdminDep, store: AdminStoreDep, kind: QuestionKind = "all") -> list[QuestionRow]:
    return store.questions(kind)


@router.get("/questions/{message_id}")
def question(message_id: str, _: AdminDep, store: AdminStoreDep) -> QuestionDetail:
    detail = store.question(message_id)
    if detail is None:
        raise ApiError(404, "not_found", "Вопрос не найден")
    return detail


@router.post("/questions/{message_id}/reveal")
def reveal(message_id: str, session: AdminDep, store: AdminStoreDep) -> Revealed:
    """The asker's email, for when an admin must contact them; every reveal is written to the audit log."""
    email = store.asker_email(message_id)
    if email is None:
        raise ApiError(404, "not_found", "Вопрос не найден")
    store.add_audit(session.user.id, "user_revealed", email, f"вопрос {message_id[:8]}")
    return Revealed(email=email)
