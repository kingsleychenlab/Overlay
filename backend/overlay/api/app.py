"""FastAPI app: upload two floor plans -> structured, color-coded diff.

Endpoints
    GET  /api/health         liveness + whether the YOLO model is loaded
    GET  /api/config         element types, colors, change colors (for the UI)
    POST /api/detect         one image  -> element graph
    POST /api/diff           two images -> {before, after, changes, counts}

Run: uvicorn overlay.api.app:app --reload  (or python scripts/serve.py)
"""

from __future__ import annotations

from functools import lru_cache

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from overlay import __version__
from overlay.api.service import DiffService

app = FastAPI(title="Overlay API", version=__version__)

# Dev-friendly CORS so the Next.js frontend can call this directly.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@lru_cache(maxsize=1)
def get_service() -> DiffService:
    return DiffService()


@app.get("/api/health")
def health() -> dict:
    svc = get_service()
    return {"status": "ok", "version": __version__, "yolo_loaded": svc.has_yolo}


@app.get("/api/config")
def config() -> dict:
    return get_service().config()


async def _read(upload: UploadFile) -> bytes:
    data = await upload.read()
    if not data:
        raise HTTPException(status_code=400, detail=f"Empty file: {upload.filename}")
    return data


@app.post("/api/detect")
async def detect(image: UploadFile = File(...)) -> dict:
    svc = get_service()
    try:
        _, graph = svc.detect(await _read(image))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return graph.to_dict()


@app.post("/api/diff")
async def diff(before: UploadFile = File(...), after: UploadFile = File(...)) -> dict:
    svc = get_service()
    try:
        return svc.diff(await _read(before), await _read(after))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
