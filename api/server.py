"""Public news and authenticated editorial API."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import date, datetime, time
import logging
import os
from pathlib import Path
import re
from secrets import compare_digest
import sys
from threading import Lock

from fastapi import APIRouter, Body, Depends, FastAPI, HTTPException, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, StrictBool

# Direct `python api/server.py` execution uses api/ as sys.path[0].
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from seishaber.operations import open_repository
from seishaber.database.editorial import EditorialRepository, STATUSES, CATEGORIES
from seishaber.services.collection import COLLECTORS, collect_sources

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application):
    try:
        with open_repository() as repository:
            repository.recover_interrupted_jobs()
    except Exception as exc:
        logger.error("Could not recover interrupted collection jobs: %s", type(exc).__name__)
    yield


app = FastAPI(title="seisHaber Management API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.environ.get("FRONTEND_ORIGIN", "http://localhost:5173")],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
_bearer = HTTPBearer(auto_error=False)
PUBLIC_STATUS = "APPROVED"


def require_editor(response: Response, credential: HTTPAuthorizationCredentials | None = Depends(_bearer)):
    token = os.environ.get("SEISHABER_EDITOR_TOKEN", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{43,}", token):
        raise HTTPException(status_code=503, detail="Editor access is not configured")
    if credential is None or not compare_digest(credential.credentials.encode(), token.encode()):
        raise HTTPException(status_code=401, detail="Invalid editor credentials",
                            headers={"WWW-Authenticate": "Bearer"})
    response.headers["Cache-Control"] = "no-store"


editor = APIRouter(dependencies=[Depends(require_editor)])


@editor.get("/api/admin/session", status_code=204)
def editor_session():
    return None


_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="seishaber-collect")
_active_lock = Lock()
_active_sources: set[str] = set()


class PublicArticle(BaseModel):
    id: int
    source_id: str
    source_name: str | None = None
    title: str
    description: str | None = None
    canonical_url: str | None = None
    original_url: str | None = None
    published_at: str | None = None
    collected_at: str
    author: str | None = None
    category: str | None = None
    tags: list[str] | None = None
    language: str | None = None


class Article(PublicArticle):
    saved: bool = False
    editorial_status: str = "NEW"
    editorial_category: str | None = None
    editorial_tags: list[str] | None = None


class PublicArticlePage(BaseModel):
    items: list[PublicArticle]
    total: int
    page: int
    page_size: int


class ArticlePage(BaseModel):
    items: list[Article]
    total: int
    page: int
    page_size: int


class Source(BaseModel):
    id: str
    enabled: bool


class SourcePatch(BaseModel):
    enabled: StrictBool


class SavedPatch(BaseModel):
    saved: StrictBool


class CollectionRequest(BaseModel):
    source: str | None = None


class CollectionAccepted(BaseModel):
    job_id: int
    status: str
    sources: list[str]


class Job(BaseModel):
    id: int
    requested_source: str | None = None
    status: str
    results: list[dict] | None = None
    created_at: str
    finished_at: str | None = None


class RunsResponse(BaseModel):
    jobs: list[Job]
    source_runs: list[dict]


def _database_error(exc):
    logger.error("Database operation failed: %s", type(exc).__name__)
    raise HTTPException(status_code=503, detail="Database unavailable or schema not migrated") from exc


def _public_results(results):
    safe = []
    for result in results:
        item = dict(result)
        if item.get("status") == "failed":
            match = re.search(r"HTTP (\d{3})", item.get("error", ""))
            item["error"] = f"Source returned HTTP {match.group(1)}" if match else "Source collection failed"
        safe.append(item)
    return safe


def _run_job(job_id, sources):
    try:
        with open_repository() as repository:
            repository.update_job(job_id, "running")
        results = collect_sources(sources)
        public = _public_results(results)
        outcome = ("succeeded" if all(row["status"] == "succeeded" for row in public)
                   else "failed" if all(row["status"] == "failed" for row in public)
                   else "partial")
        with open_repository() as repository:
            repository.update_job(job_id, outcome, public)
    except Exception:
        logger.error("Collection job %s failed", job_id)
        try:
            with open_repository() as repository:
                repository.update_job(job_id, "failed", [{"error": "Collection failed"}])
        except Exception:
            logger.error("Could not persist failure for job %s", job_id)
    finally:
        with _active_lock:
            _active_sources.difference_update(sources)


@app.get("/api/health")
def health():
    try:
        with open_repository() as repository:
            database = repository.status()
        return {"status": "ok", "database": "connected", "articles": database["articles"]}
    except Exception as exc:
        _database_error(exc)


def _enabled_sources(repository):
    settings = repository.source_settings()
    return [source for source in COLLECTORS if settings.get(source, False)]


@app.get("/api/articles", response_model=PublicArticlePage)
def public_articles(response: Response, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                    search: str | None = Query(None, min_length=1, max_length=200), source: str | None = None):
    response.headers["Cache-Control"] = "no-store"
    try:
        with open_repository() as repository:
            enabled = _enabled_sources(repository)
            if source is not None and source not in enabled:
                raise HTTPException(status_code=422, detail="Source is not available for public news")
            return repository.query_articles(page=page, page_size=page_size, search=search, source=source,
                                             source_ids=enabled, editorial_status=PUBLIC_STATUS)
    except HTTPException:
        raise
    except Exception as exc:
        _database_error(exc)


@app.get("/api/articles/{article_id}", response_model=PublicArticle)
def public_article(article_id: int, response: Response):
    response.headers["Cache-Control"] = "no-store"
    if article_id < 1:
        raise HTTPException(status_code=422, detail="Invalid article ID")
    try:
        with open_repository() as repository:
            record = repository.get_article(article_id, editorial_status=PUBLIC_STATUS,
                                            source_ids=_enabled_sources(repository))
    except Exception as exc:
        _database_error(exc)
    if record is None:
        raise HTTPException(status_code=404, detail="Article not found", headers={"Cache-Control": "no-store"})
    return record


@app.get("/api/sources", response_model=list[Source])
def public_sources():
    try:
        with open_repository() as repository:
            return [{"id": source, "enabled": True} for source in _enabled_sources(repository)]
    except Exception as exc:
        _database_error(exc)


@editor.get("/api/admin/articles", response_model=ArticlePage)
def articles(
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None, min_length=1, max_length=200),
    source: str | None = None,
    published_from: date | None = None, published_to: date | None = None,
    saved: bool | None = None,
    editorial_status: str | None = None, category: str | None = None, tag: str | None = None,
    sort_by: str = Query("published_at", pattern="^(published_at|collected_at)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
):
    if source is not None and source not in COLLECTORS:
        raise HTTPException(status_code=422, detail="Unknown source")
    if editorial_status and editorial_status not in STATUSES:
        raise HTTPException(status_code=422, detail="Invalid editorial status")
    if category and category not in CATEGORIES:
        raise HTTPException(status_code=422, detail="Invalid category")
    if published_from and published_to and published_from > published_to:
        raise HTTPException(status_code=422, detail="Invalid publication date range")
    start = datetime.combine(published_from, time.min) if published_from else None
    end = datetime.combine(published_to, time.max) if published_to else None
    try:
        with open_repository() as repository:
            return repository.query_articles(
                page=page, page_size=page_size, search=search, source=source,
                published_from=start, published_to=end, saved=saved,
                editorial_status=editorial_status, category=category, tag=tag,
                sort_by=sort_by, sort_order=sort_order)
    except Exception as exc:
        _database_error(exc)


@editor.get("/api/admin/articles/{article_id}", response_model=Article)
def article(article_id: int):
    if article_id < 1:
        raise HTTPException(status_code=422, detail="Invalid article ID")
    try:
        with open_repository() as repository:
            record = repository.get_article(article_id)
    except Exception as exc:
        _database_error(exc)
    if record is None:
        raise HTTPException(status_code=404, detail="Article not found")
    return record


@editor.get("/api/admin/sources", response_model=list[Source])
def sources():
    try:
        with open_repository() as repository:
            settings = repository.source_settings()
        return [{"id": source, "enabled": settings.get(source, False)} for source in COLLECTORS]
    except Exception as exc:
        _database_error(exc)


@editor.patch("/api/sources/{source_id}", response_model=Source)
def patch_source(source_id: str, patch: SourcePatch):
    if source_id not in COLLECTORS:
        raise HTTPException(status_code=404, detail="Source not found")
    try:
        with open_repository() as repository:
            updated = repository.set_source_enabled(source_id, patch.enabled)
    except Exception as exc:
        _database_error(exc)
    if not updated:
        raise HTTPException(status_code=404, detail="Source setting not found")
    return {"id": source_id, "enabled": patch.enabled}


@editor.post("/api/collect", response_model=CollectionAccepted, status_code=status.HTTP_202_ACCEPTED)
def start_collection(request: CollectionRequest = Body(default=CollectionRequest())):
    if request.source is not None and request.source not in COLLECTORS:
        raise HTTPException(status_code=404, detail="Source not found")
    try:
        with open_repository() as repository:
            settings = repository.source_settings()
            selected = [request.source] if request.source else [s for s in COLLECTORS if settings.get(s, False)]
    except Exception as exc:
        _database_error(exc)
    if not selected:
        raise HTTPException(status_code=409, detail="No sources enabled")
    with _active_lock:
        if _active_sources.intersection(selected):
            raise HTTPException(status_code=409, detail="Collection already running for a selected source")
        _active_sources.update(selected)
    try:
        with open_repository() as repository:
            job_id = repository.create_job(request.source)
        _executor.submit(_run_job, job_id, selected)
    except Exception as exc:
        with _active_lock:
            _active_sources.difference_update(selected)
        _database_error(exc)
    return {"job_id": job_id, "status": "queued", "sources": selected}


@editor.get("/api/runs", response_model=RunsResponse)
def runs(limit: int = Query(50, ge=1, le=100)):
    try:
        with open_repository() as repository:
            return {"jobs": repository.list_jobs(limit), "source_runs": repository.list_source_runs(limit)}
    except Exception as exc:
        _database_error(exc)


@editor.get("/api/runs/{job_id}", response_model=Job)
def run(job_id: int):
    if job_id < 1:
        raise HTTPException(status_code=422, detail="Invalid job ID")
    try:
        with open_repository() as repository:
            record = repository.get_job(job_id)
    except Exception as exc:
        _database_error(exc)
    if record is None:
        raise HTTPException(status_code=404, detail="Collection job not found")
    return record


@editor.patch("/api/articles/{article_id}/saved", response_model=Article)
def patch_saved(article_id: int, patch: SavedPatch):
    if article_id < 1:
        raise HTTPException(status_code=422, detail="Invalid article ID")
    try:
        with open_repository() as repository:
            updated = repository.set_saved(article_id, patch.saved)
            record = repository.get_article(article_id) if updated else None
    except Exception as exc:
        _database_error(exc)
    if record is None:
        raise HTTPException(status_code=404, detail="Article not found")
    return record



class NoteResponse(BaseModel):
    id: int
    article_id: int
    owner_id: str | None = None
    body: str
    created_at: str
    updated_at: str


class GroupMemberResponse(BaseModel):
    id: int
    source_id: str
    title: str


class GroupResponse(BaseModel):
    id: int
    status: str
    primary_article_id: int | None = None
    created_at: str
    updated_at: str
    articles: list[GroupMemberResponse]


class EditorialPatch(BaseModel):
    editorial_status: str | None = None
    editorial_category: str | None = None
    editorial_tags: list[str] | None = None


class BulkStatus(BaseModel):
    article_ids: list[int] = Field(min_length=1, max_length=100)
    status: str


class NoteBody(BaseModel):
    body: str = Field(min_length=1, max_length=5000)


class ManualGroup(BaseModel):
    article_ids: list[int] = Field(min_length=2, max_length=20)
    primary_article_id: int


class GroupDecision(BaseModel):
    primary_article_id: int | None = None


class MemberBody(BaseModel):
    article_id: int


def _editorial(repository):
    return EditorialRepository(repository.engine)


def _valid_status(value):
    if value not in STATUSES:
        raise HTTPException(status_code=422, detail="Invalid editorial status")


@editor.patch("/api/articles/{article_id}/editorial", response_model=Article)
def patch_editorial(article_id: int, patch: EditorialPatch):
    fields = patch.model_fields_set
    if not fields:
        raise HTTPException(status_code=422, detail="No editorial changes supplied")
    if "editorial_status" in fields:
        _valid_status(patch.editorial_status)
    if patch.editorial_category is not None and patch.editorial_category not in CATEGORIES:
        raise HTTPException(status_code=422, detail="Invalid category")
    if patch.editorial_tags is not None and (len(patch.editorial_tags) > 20 or
        any(not tag.strip() or len(tag) > 50 for tag in patch.editorial_tags)):
        raise HTTPException(status_code=422, detail="Invalid tags")
    try:
        with open_repository() as repository:
            updated = _editorial(repository).update_article(article_id,
                status=patch.editorial_status, category=patch.editorial_category,
                tags=patch.editorial_tags, fields=fields)
            record = repository.get_article(article_id) if updated else None
    except Exception as exc:
        _database_error(exc)
    if record is None:
        raise HTTPException(status_code=404, detail="Article not found")
    return record


@editor.post("/api/editorial/bulk-status")
def bulk_status(request: BulkStatus):
    _valid_status(request.status)
    if any(article_id < 1 for article_id in request.article_ids):
        raise HTTPException(status_code=422, detail="Invalid article ID")
    try:
        with open_repository() as repository:
            updated = _editorial(repository).bulk_status(request.article_ids, request.status)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        _database_error(exc)
    return {"updated": updated, "status": request.status}


@editor.get("/api/articles/{article_id}/notes", response_model=list[NoteResponse])
def notes(article_id: int):
    try:
        with open_repository() as repository:
            if repository.get_article(article_id) is None:
                raise HTTPException(status_code=404, detail="Article not found")
            return _editorial(repository).notes(article_id)
    except HTTPException:
        raise
    except Exception as exc:
        _database_error(exc)


@editor.post("/api/articles/{article_id}/notes", response_model=NoteResponse, status_code=201)
def create_note(article_id: int, request: NoteBody):
    try:
        with open_repository() as repository:
            note = _editorial(repository).create_note(article_id, request.body.strip())
    except Exception as exc:
        _database_error(exc)
    if note is None:
        raise HTTPException(status_code=404, detail="Article not found")
    return note


@editor.patch("/api/notes/{note_id}", response_model=NoteResponse)
def patch_note(note_id: int, request: NoteBody):
    try:
        with open_repository() as repository:
            note = _editorial(repository).update_note(note_id, request.body.strip())
    except Exception as exc:
        _database_error(exc)
    if note is None:
        raise HTTPException(status_code=404, detail="Note not found")
    return note


@editor.delete("/api/notes/{note_id}", status_code=204)
def remove_note(note_id: int):
    try:
        with open_repository() as repository:
            removed = _editorial(repository).delete_note(note_id)
    except Exception as exc:
        _database_error(exc)
    if not removed:
        raise HTTPException(status_code=404, detail="Note not found")


@editor.get("/api/editorial/categories", response_model=list[str])
def categories():
    return sorted(CATEGORIES)


@editor.post("/api/groups/suggestions/refresh")
def refresh_suggestions():
    try:
        with open_repository() as repository:
            return _editorial(repository).refresh_suggestions()
    except Exception as exc:
        _database_error(exc)


@editor.get("/api/groups", response_model=list[GroupResponse])
def groups(status: str | None = None, limit: int = Query(100, ge=1, le=200)):
    if status and status not in {"SUGGESTED", "CONFIRMED", "REJECTED"}:
        raise HTTPException(status_code=422, detail="Invalid group status")
    try:
        with open_repository() as repository:
            return _editorial(repository).groups(status, limit)
    except Exception as exc:
        _database_error(exc)


@editor.get("/api/groups/{group_id}", response_model=GroupResponse)
def group(group_id: int):
    try:
        with open_repository() as repository:
            result = _editorial(repository).group(group_id)
    except Exception as exc:
        _database_error(exc)
    if result is None:
        raise HTTPException(status_code=404, detail="Group not found")
    return result


@editor.post("/api/groups", response_model=GroupResponse, status_code=201)
def create_group(request: ManualGroup):
    if len(set(request.article_ids)) != len(request.article_ids) or request.primary_article_id not in request.article_ids:
        raise HTTPException(status_code=422, detail="Invalid group articles or primary")
    try:
        with open_repository() as repository:
            return _editorial(repository).create_group(request.article_ids, request.primary_article_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        _database_error(exc)


@editor.post("/api/groups/{group_id}/confirm", response_model=GroupResponse)
def confirm_group(group_id: int, request: GroupDecision):
    try:
        with open_repository() as repository:
            result = _editorial(repository).decide_group(group_id, "CONFIRMED", request.primary_article_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        _database_error(exc)
    if result is None:
        raise HTTPException(status_code=404, detail="Suggested group not found")
    return result


@editor.post("/api/groups/{group_id}/reject", response_model=GroupResponse)
def reject_group(group_id: int):
    try:
        with open_repository() as repository:
            result = _editorial(repository).decide_group(group_id, "REJECTED")
    except Exception as exc:
        _database_error(exc)
    if result is None:
        raise HTTPException(status_code=404, detail="Suggested group not found")
    return result


@editor.post("/api/groups/{group_id}/articles", response_model=GroupResponse)
def add_group_article(group_id: int, request: MemberBody):
    try:
        with open_repository() as repository:
            return _editorial(repository).add_member(group_id, request.article_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        _database_error(exc)


@editor.delete("/api/groups/{group_id}/articles/{article_id}", response_model=GroupResponse)
def remove_group_article(group_id: int, article_id: int):
    try:
        with open_repository() as repository:
            result = _editorial(repository).remove_member(group_id, article_id)
    except Exception as exc:
        _database_error(exc)
    if result is None:
        raise HTTPException(status_code=404, detail="Group member not found")
    return result


@editor.patch("/api/groups/{group_id}/primary", response_model=GroupResponse)
def set_group_primary(group_id: int, request: MemberBody):
    try:
        with open_repository() as repository:
            result = _editorial(repository).set_primary(group_id, request.article_id)
    except Exception as exc:
        _database_error(exc)
    if result is None:
        raise HTTPException(status_code=404, detail="Confirmed group member not found")
    return result

app.include_router(editor)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=os.environ.get("API_HOST", "127.0.0.1"),
                port=int(os.environ.get("API_PORT", "8000")))
