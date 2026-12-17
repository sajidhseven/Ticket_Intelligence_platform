"""Single-origin local launcher: the React bundle and existing API share one port."""
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from main import app as api

DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"
app = FastAPI(title="ResolveMind AI local launcher", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/api", api)
app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


@app.get("/{path:path}", include_in_schema=False)
def frontend(path: str):
    # Support React deep links while keeping unknown files as a real 404.
    file = (DIST / path).resolve()
    if not file.is_relative_to(DIST.resolve()):
        raise HTTPException(404)
    if file.is_file():
        return FileResponse(file)
    if Path(path).suffix:
        raise HTTPException(404)
    return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-store"})
