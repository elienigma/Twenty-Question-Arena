from pathlib import Path
from urllib.parse import urlsplit

import uvicorn
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

STATIC = Path(__file__).with_name("static")
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


def protect(app):
    @app.middleware("http")
    async def localhost_only(request, call_next):
        host = request.headers.get("host", "")
        try:
            authority = urlsplit(f"//{host}")
            allowed_host = authority.hostname in LOCAL_HOSTS and not any(
                (authority.username, authority.path, authority.query, authority.fragment)
            ) and "@" not in host
        except ValueError:
            allowed_host = False
        if not allowed_host:
            return JSONResponse({"detail": "Use a localhost address."}, status_code=400)
        if request.method == "POST":
            origin = request.headers.get("origin")
            expected = f"{request.url.scheme}://{host}"
            if origin not in (None, expected) or request.headers.get("sec-fetch-site") == "cross-site":
                return JSONResponse({"detail": "This page only accepts same-origin moves."}, status_code=403)
        return await call_next(request)


def serve_page(app):
    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")


def run(app, port):
    uvicorn.run(app, host="127.0.0.1", port=port, proxy_headers=False)
