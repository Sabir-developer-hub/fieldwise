"""fieldwise as an HTTP service: one document at a time, or batches run in the background.

    fieldwise serve --data data/            # http://127.0.0.1:8000, API docs at /docs

    POST /extract            one file -> its result (waits for it)
    POST /jobs               several files -> a job id, processed in the background
    GET  /jobs/{id}          progress, and each document's result when done
    GET  /jobs/{id}/export.xlsx | export.csv | line_items.csv | review.csv
    GET  /schemas, /health, /    (/ is a small upload page)

Each job is saved under --data (documents, one result JSON each), so `fieldwise review
data/jobs/<id>/results` and `fieldwise export` work on it, and jobs survive a restart.
Set FIELDWISE_API_TOKEN to require "Authorization: Bearer <token>" on every API call.
Needs `pip install "fieldwise[service]"`.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import tempfile
import threading
import time
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

try:  # module level, so FastAPI can resolve the annotations below
    from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
    from fastapi.responses import HTMLResponse, Response
except ImportError:  # pragma: no cover - depends on the install
    FastAPI = None  # type: ignore[assignment,misc]

from fieldwise.document import ROUTES, DocumentError, load_document
from fieldwise.export import tables, to_csv, to_xlsx
from fieldwise.extract import ExtractionError, extract
from fieldwise.images import IMAGE_SUFFIXES
from fieldwise.schema import SchemaError, builtin_names, load_schema

MAX_BYTES = 20 * 1024 * 1024
MAX_FILES = 50
SUFFIXES = {".pdf", ".txt", ".md", *IMAGE_SUFFIXES}


def _safe_name(name: str) -> str:
    base = Path(name or "document").name
    return re.sub(r"[^\w.\-]+", "_", base)[:120] or "document"


def _public(result: dict) -> dict:
    """A result without the raw model replies and OCR text (kept on disk for replay)."""
    return {k: v for k, v in result.items() if k not in ("recording", "input")}


class Jobs:
    """Background extraction jobs, saved to disk as they finish."""

    def __init__(self, data: Path, provider_factory: Callable[[], Any], workers: int = 2):
        self.root = data / "jobs"
        self.root.mkdir(parents=True, exist_ok=True)
        self.provider_factory = provider_factory
        self.pool = ThreadPoolExecutor(max_workers=workers)
        self.lock = threading.Lock()

    def _meta_path(self, job: str) -> Path:
        return self.root / job / "job.json"

    def get(self, job: str) -> dict | None:
        if not re.fullmatch(r"[0-9a-f]{32}", job):
            return None
        p = self._meta_path(job)
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None

    def _save(self, meta: dict) -> None:
        p = self._meta_path(meta["id"])
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(meta, indent=1), encoding="utf-8")
        tmp.replace(p)

    def submit(self, files: list[tuple[str, bytes]], schema_name: str, route: str,
               repairs: int) -> dict:
        job = uuid.uuid4().hex
        docs_dir = self.root / job / "documents"
        docs_dir.mkdir(parents=True)
        names = []
        for name, blob in files:
            target = docs_dir / _safe_name(name)
            n = 1
            while target.exists():
                target = docs_dir / f"{Path(_safe_name(name)).stem}-{n}{Path(name).suffix}"
                n += 1
            target.write_bytes(blob)
            names.append(target.name)
        meta = {"id": job, "status": "queued", "created": time.time(), "schema": schema_name,
                "route": route, "repairs": repairs,
                "documents": [{"name": n, "status": "queued"} for n in names]}
        self._save(meta)
        self.pool.submit(self._run, job)
        return meta

    def _update(self, job: str, i: int | None = None, **changes: Any) -> None:
        with self.lock:
            meta = self.get(job)
            assert meta is not None
            (meta if i is None else meta["documents"][i]).update(changes)
            self._save(meta)

    def _run(self, job: str) -> None:
        meta = self.get(job)
        assert meta is not None
        self._update(job, status="running")
        schema = load_schema(meta["schema"])
        provider = self.provider_factory()
        results = self.root / job / "results"
        results.mkdir(exist_ok=True)
        for i, d in enumerate(meta["documents"]):
            self._update(job, i, status="running")
            path = self.root / job / "documents" / d["name"]
            try:
                x = extract(load_document(path, meta["route"]), schema, provider,
                            repairs=meta["repairs"])
                result = {**x.to_json(), "source": str(path)}
                status = "done"
            except Exception as e:  # one bad document never stops the job
                result = {"document": d["name"], "data": {}, "fields": [],
                          "error": f"{type(e).__name__}: {e}"[:500], "source": str(path)}
                status = "failed"
            (results / f"{Path(d['name']).stem}.json").write_text(
                json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
            self._update(job, i, status=status, error=result.get("error"),
                         review=len(result.get("review", [])))
        self._update(job, status="done", finished=time.time())

    def results(self, job: str) -> list[dict]:
        """Finished results, in the order the documents were uploaded."""
        meta = self.get(job) or {"documents": []}
        out = []
        for d in meta["documents"]:
            f = self.root / job / "results" / f"{Path(d['name']).stem}.json"
            if f.is_file():
                out.append(json.loads(f.read_text(encoding="utf-8")))
        return out


def create_app(data: str | Path = "fieldwise-data", provider_factory: Callable[[], Any] | None
               = None, token: str | None = None, workers: int = 2):
    if FastAPI is None:  # pragma: no cover - depends on the install
        raise RuntimeError('the service needs extra packages: pip install "fieldwise[service]"')

    if provider_factory is None:
        from fieldwise.providers import get_provider

        def provider_factory():
            return get_provider(os.environ.get("FIELDWISE_PROVIDER", "gemini"),
                                os.environ.get("FIELDWISE_MODEL") or None)

    token = token if token is not None else os.environ.get("FIELDWISE_API_TOKEN") or None
    jobs = Jobs(Path(data), provider_factory, workers)
    app = FastAPI(title="fieldwise", version="0.1.0",
                  description="Extract checked, schema-shaped data from documents, scans "
                              "and photos, with evidence and a confidence for every field.")

    def auth(request: Request) -> None:
        if token is None:
            return
        given = request.headers.get("authorization", "")
        if not secrets.compare_digest(given, f"Bearer {token}"):
            raise HTTPException(401, "missing or wrong API token")

    async def read(upload: UploadFile) -> tuple[str, bytes]:
        name = upload.filename or "document"
        if Path(name).suffix.lower() not in SUFFIXES:
            raise HTTPException(415, f"{name}: use .pdf, an image, .txt or .md")
        blob = await upload.read(MAX_BYTES + 1)
        if len(blob) > MAX_BYTES:
            raise HTTPException(413, f"{name} is larger than {MAX_BYTES // 2**20} MB")
        if not blob:
            raise HTTPException(400, f"{name} is empty")
        return name, blob

    def check(schema: str, route: str) -> None:
        if route not in ROUTES:
            raise HTTPException(422, f"route must be one of {', '.join(ROUTES)}")
        try:
            load_schema(schema)
        except SchemaError as e:
            raise HTTPException(422, str(e)) from e

    @app.get("/health")
    def health() -> dict:
        return {"ok": True}

    @app.get("/schemas", dependencies=[Depends(auth)])
    def schemas() -> dict:
        return {"builtin": builtin_names()}

    @app.post("/extract", dependencies=[Depends(auth)])
    async def extract_one(file: UploadFile = File(...),
                          schema_name: str = Form("invoice", alias="schema"),
                          route: str = Form("auto"), repairs: int = Form(1)) -> dict:
        check(schema_name, route)
        name, blob = await read(file)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / _safe_name(name)
            path.write_bytes(blob)
            try:
                doc = load_document(path, route)
                x = extract(doc, load_schema(schema_name), provider_factory(), repairs=repairs)
            except (DocumentError, ExtractionError) as e:
                raise HTTPException(422, str(e)) from e
        return _public(x.to_json())

    @app.post("/jobs", dependencies=[Depends(auth)], status_code=202)
    async def create_job(files: list[UploadFile] = File(...),
                         schema_name: str = Form("invoice", alias="schema"),
                         route: str = Form("auto"), repairs: int = Form(1)) -> dict:
        check(schema_name, route)
        if len(files) > MAX_FILES:
            raise HTTPException(413, f"at most {MAX_FILES} files per job")
        got = [await read(f) for f in files]
        return jobs.submit(got, schema_name, route, repairs)

    @app.get("/jobs/{job}", dependencies=[Depends(auth)])
    def job_status(job: str) -> dict:
        meta = jobs.get(job)
        if meta is None:
            raise HTTPException(404, "no such job")
        done = [d for d in meta["documents"] if d["status"] in ("done", "failed")]
        meta["progress"] = f"{len(done)}/{len(meta['documents'])}"
        if meta["status"] == "done":
            meta["results"] = [_public(r) for r in jobs.results(job)]
        return meta

    def _tables(job: str):
        meta = jobs.get(job)
        if meta is None:
            raise HTTPException(404, "no such job")
        if meta["status"] != "done":
            raise HTTPException(409, "the job is still running")
        return tables(jobs.results(job), load_schema(meta["schema"]))

    @app.get("/jobs/{job}/export.xlsx", dependencies=[Depends(auth)])
    def export_xlsx(job: str) -> Response:
        with tempfile.TemporaryDirectory() as tmp:
            path = to_xlsx(_tables(job), Path(tmp) / "export.xlsx")
            blob = path.read_bytes()
        return Response(blob, media_type="application/vnd.openxmlformats-officedocument."
                        "spreadsheetml.sheet", headers={
                            "Content-Disposition": f'attachment; filename="fieldwise-{job[:8]}'
                                                   '.xlsx"'})

    @app.get("/jobs/{job}/{table}.csv", dependencies=[Depends(auth)])
    def export_csv(job: str, table: str) -> Response:
        all_tables = _tables(job)
        name = "documents" if table == "export" else table
        if name not in all_tables:
            raise HTTPException(404, f"tables: {', '.join(['export', *all_tables][1:])}")
        with tempfile.TemporaryDirectory() as tmp:
            blob = to_csv(all_tables[name], Path(tmp) / "t.csv").read_bytes()
        return Response(blob, media_type="text/csv; charset=utf-8", headers={
            "Content-Disposition": f'attachment; filename="fieldwise-{job[:8]}-{name}.csv"'})

    @app.get("/", response_class=HTMLResponse)
    def home() -> str:
        from importlib import resources

        return resources.files("fieldwise").joinpath("service.html").read_text(encoding="utf-8")

    app.state.jobs = jobs
    return app


def serve(host: str = "127.0.0.1", port: int = 8000, data: str = "fieldwise-data",
          workers: int = 2) -> None:
    import uvicorn

    app = create_app(data, workers=workers)
    print(f"fieldwise service on http://{host}:{port}  (API docs: /docs, data in {data})")
    uvicorn.run(app, host=host, port=port, log_level="warning")
