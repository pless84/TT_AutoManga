from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from ..storage.manager import storage, pages_base
from .project_lock import locked_project
from ..render.bubbles import sanitize_pages

router = APIRouter(prefix="/api/projects", tags=["projects"])


class Project(BaseModel):
    id: Optional[str] = None
    name: str
    panels: List[Dict[str, Any]] = []
    settings: Dict[str, Any] = {}
    createdAt: Optional[str] = None
    updatedAt: Optional[str] = None
    composerPages: List[Dict[str, Any]] = []


def project_summary(project: Dict[str, Any]) -> Dict[str, Any]:
    """What the project lists (Showcase, collections picker) need: a few
    hundred bytes instead of the full project (panels, pages, settings)."""
    settings = project.get("settings") or {}
    rating = str(settings.get("contentRating") or "").lower()
    # the Comics converter (automanga.js findProject/setRating) reads these
    # two from settings: keep that shape for it, nothing else of settings
    own = {k: settings[k] for k in ("comicScript", "contentRating") if settings.get(k)}
    return {
        "id": project.get("id"),
        "name": project.get("name", ""),
        "createdAt": project.get("createdAt"),
        "updatedAt": project.get("updatedAt"),
        # "" = the project sets none (the global default applies)
        "contentRating": rating if rating in ("sfw", "mature") else "",
        "comicScript": settings.get("comicScript") or None,
        "pageCount": len(project.get("composerPages") or []),
        "panelCount": len(project.get("panels") or []),
        "cover": project_cover_src(project),
        "settings": own,
    }


@router.get("/")
def list_projects():
    """Project summaries, newest first (``GET /api/projects/load/{id}`` has
    the full project)."""
    return {"projects": [project_summary(p) for p in storage.list_projects()]}


@router.post("/save")
@locked_project
def save_project(project: Project):
    data = project.model_dump()
    sanitize_pages(data.get("composerPages"))   # tailTip into the renderer's range
    # Data-loss guard: the composer autosave historically posted
    # panels: [] / settings: {detailLevel} for projects whose storyboard
    # was written by the agent API, wiping them on disk. When a save
    # carries an empty panel list while the stored project has panels,
    # the sender is not managing the storyboard — keep the stored one.
    # (A UI user deleting every panel goes through the storyboard store,
    # which sends the real list; the empty-list case is legacy clients.)
    existing = storage.load_project(project.id) if project.id else None
    if not data.get("panels") and existing and existing.get("panels"):
        data["panels"] = existing["panels"]
    # same guard for the composer pages: an empty list from a client
    # that never loaded them must not wipe agent-built pages
    if not data.get("composerPages") and existing \
            and existing.get("composerPages"):
        data["composerPages"] = existing["composerPages"]
    if existing:
        # settings are independent keys (UI edits detailLevel, the agent
        # writes style/characters/locations/bible): merge, never replace
        data["settings"] = {**existing.get("settings", {}),
                            **(data.get("settings") or {})}
    result = storage.save_project(data)
    return {"success": True, "project": result}


@router.get("/load/{project_id}")
def load_project(project_id: str):
    project = storage.load_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"project": project, "pagesBase": pages_base(project)}


class ComposerPagesUpdate(BaseModel):
    # full form: every page, in order (agents, MCP, older clients)
    pages: Optional[List[Dict[str, Any]]] = None
    # partial form (the Composer autosave): only the pages that changed or
    # were added, plus every page id in the new order; a stored page missing
    # from ``order`` is deleted, one listed but not sent is kept as stored
    changed: Optional[List[Dict[str, Any]]] = None
    order: Optional[List[str]] = None
    base: Optional[str] = None   # pagesBase the client last saw; None = force


class _PagesConflict(Exception):
    pass


def _merge_partial(stored: List[Dict[str, Any]], changed: List[Dict[str, Any]],
                   order: List[str]) -> List[Dict[str, Any]]:
    """The full page list from a partial update (see ComposerPagesUpdate)."""
    if len(set(order)) != len(order):
        raise HTTPException(status_code=400, detail="order has duplicate page ids")
    by_id = {p.get("id"): p for p in stored if isinstance(p, dict)}
    sent: Dict[str, Dict[str, Any]] = {}
    for page in changed:
        pid = page.get("id") if isinstance(page, dict) else None
        if not isinstance(pid, str) or not pid:
            raise HTTPException(status_code=400, detail="every changed page needs an id")
        if pid not in order:
            raise HTTPException(status_code=400,
                                detail=f"changed page {pid!r} is not in order")
        sent[pid] = page
    pages = []
    for pid in order:
        page = sent.get(pid) or by_id.get(pid)
        if page is None:
            # the client thinks the server has a page it does not have
            raise _PagesConflict(pid)
        pages.append(page)
    return pages


@router.put("/{project_id}/composer-pages")
def put_composer_pages(project_id: str, req: ComposerPagesUpdate):
    """Composer autosave: replace ONLY composerPages, with optimistic
    concurrency. ``base`` is the pagesBase from the last load/save; if the
    stored pages changed since (agent API, another tab) the write is
    refused with 409 instead of silently clobbering them. Takes either
    ``pages`` (all of them) or ``changed`` + ``order`` (see
    ComposerPagesUpdate); the returned base is that of the full list."""
    full = req.pages is not None
    if full == (req.order is not None):
        raise HTTPException(status_code=400,
                            detail="send either pages, or changed and order")
    try:
        with storage.edit_project(project_id) as project:
            current = pages_base(project)
            if req.base is not None and req.base != current:
                raise _PagesConflict(current)
            pages = req.pages if full else _merge_partial(
                project.get("composerPages") or [], req.changed or [], req.order or [])
            sanitize_pages(pages)       # tailTip into the renderer's range
            project["composerPages"] = pages
    except _PagesConflict:
        stored = storage.load_project(project_id)
        return JSONResponse(status_code=409, content={
            "detail": "pages changed elsewhere", "base": pages_base(stored)})
    return {"success": True, "base": pages_base(project),
            "updatedAt": project.get("updatedAt")}


def project_cover_src(project: Dict[str, Any], page_id: Optional[str] = None) -> Optional[str]:
    """First image src on a page (the first page by default) — the
    Showcase grid thumbnail (also used for collection covers)."""
    pages = project.get("composerPages") or []
    if not pages:
        return None
    page = next((p for p in pages if p.get("id") == page_id), None) if page_id else None
    for el in (page or pages[0]).get("elements", []):
        if el.get("type") == "image" and el.get("src"):
            return el["src"]
    return None


@router.get("/covers")
def list_project_covers():
    """Legacy: {id: cover src}. The project list carries ``cover`` now."""
    covers = {}
    for proj in storage.list_projects():
        src = project_cover_src(proj)
        if src:
            covers[proj["id"]] = src
    return {"covers": covers}


@router.post("/{project_id}/migrate-assets")
@locked_project
def migrate_project_assets(project_id: str):
    project = storage.load_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    saved = storage.save_project(project)   # save_project normalizes embedded images
    return {"success": True, "project": saved}


@router.delete("/delete/{project_id}")
def delete_project(project_id: str):
    if not storage.delete_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return {"success": True}
