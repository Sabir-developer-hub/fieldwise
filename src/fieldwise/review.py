"""A local review page: check low-confidence fields against the page, correct them, and
save the result as a new answer key, so every reviewed document becomes test data.

    fieldwise extract invoices/*.pdf --out results/
    fieldwise review results/ --save-to reviewed/
    fieldwise eval reviewed/            # the corrections are now an eval set

Standard library only (http.server), bound to 127.0.0.1: nothing leaves the machine.
Page images need the scans extra (pypdfium2); without it the page view says so.
"""

from __future__ import annotations

import copy
import json
import re
import shutil
import sys
from datetime import date
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from fieldwise.evals import leaves
from fieldwise.schema import parse_number


class ReviewError(ValueError):
    pass


# --- loading results -------------------------------------------------------------------

def load_results(results: Path, docs: Path | None = None) -> list[dict]:
    """Every saved result under `results`, with the document it came from."""
    files = sorted(results.rglob("*.json")) if results.is_dir() else [results]
    items = []
    for f in files:
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(r, dict) or "fields" not in r or "data" not in r:
            continue  # scores.json and other files
        items.append({"result": r, "file": f, "source": _source(r, f, docs)})
    if not items:
        raise ReviewError(f"no extraction results in {results}: run "
                          "`fieldwise extract <files> --out DIR` first")
    return items


def _source(result: dict, file: Path, docs: Path | None) -> Path | None:
    for candidate in (result.get("source"),
                      docs / result.get("document", "") if docs else None):
        if candidate and Path(candidate).is_file():
            return Path(candidate)
    return None


# --- turning edits into an answer key --------------------------------------------------

def coerce(text: Any, t: str) -> Any:
    """A value typed into the page, as the schema type; empty means null."""
    if text is None or (isinstance(text, str) and not text.strip()):
        return None
    if not isinstance(text, str):
        return text
    s = text.strip()
    if t in ("number", "integer"):
        n = parse_number(s)
        if n is None:
            raise ReviewError(f"{s!r} is not a number")
        return int(n) if t == "integer" and float(n).is_integer() else n
    if t == "boolean":
        if s.lower() not in ("true", "false", "yes", "no"):
            raise ReviewError(f"{s!r} is not true or false")
        return s.lower() in ("true", "yes")
    return s


_STEP = re.compile(r"([^.\[\]]+)|\[(\d+)\]")


def set_path(data: dict, path: str, value: Any) -> None:
    """Set "line_items[2].amount" style paths, creating objects and rows as needed."""
    steps: list[str | int] = [name or int(i) for name, i in _STEP.findall(path)]
    node: Any = data
    for k, key in enumerate(steps):
        if isinstance(key, int):
            while len(node) <= key:
                node.append(None)
        if k == len(steps) - 1:
            node[key] = value
            return
        child = node[key] if isinstance(key, int) else node.get(key)
        if not isinstance(child, (list, dict)):
            node[key] = [] if isinstance(steps[k + 1], int) else {}
        node = node[key]


def corrected(schema: dict, data: dict, edits: dict[str, Any]) -> tuple[dict, list[str]]:
    """The extraction with the reviewer's edits applied, and the paths that changed."""
    before = leaves(schema, data)
    out = copy.deepcopy(data)
    changed = []
    for path, text in edits.items():
        t = before[path][0] if path in before else _type_at(schema, path)
        value = coerce(text, t)
        if path not in before or value != before[path][2]:
            changed.append(path)
        set_path(out, path, value)
    return out, changed


def _type_at(schema: dict, path: str) -> str:
    node = schema
    for name, index in _STEP.findall(path):
        node = node["items"] if index else node["properties"][name]
    return node.get("type", "string")


def save_key(item: dict, data: dict, changed: list[str], save_to: Path) -> Path:
    """Write the answer key, and copy the document beside it, so `fieldwise eval` can use it."""
    save_to.mkdir(parents=True, exist_ok=True)
    name = item["result"].get("document") or item["file"].stem
    stem = Path(name).stem
    key = save_to / f"{stem}.json"
    src = item["source"]
    if src is not None:
        target = save_to / src.name
        if not target.exists() or target.resolve() != src.resolve():
            shutil.copy2(src, target)
    note = {"date": date.today().isoformat(), "changed": changed}
    key.write_text(json.dumps({**data, "_reviewed": note}, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    item["saved"] = str(key)
    return key


# --- the web page ----------------------------------------------------------------------

def page_html() -> str:
    from importlib import resources

    return resources.files("fieldwise").joinpath("review.html").read_text(encoding="utf-8")


def _page_jpeg(item: dict, n: int) -> bytes:
    cache = item.setdefault("pages", {})
    if n not in cache:
        from fieldwise.images import encode, page_images

        imgs = page_images(item["source"])
        if not 1 <= n <= len(imgs):
            raise ReviewError("no such page")
        cache[n] = encode(imgs[n - 1], 1600).data
    return cache[n]


def make_handler(items: list[dict], schema: dict, save_to: Path):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: Any) -> None:  # quiet
            pass

        def _send(self, body: bytes, ctype: str, status: int = 200) -> None:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj: Any, status: int = 200) -> None:
            self._send(json.dumps(obj, ensure_ascii=False).encode(), "application/json", status)

        def _item(self, raw: str) -> dict:
            if not raw.isdigit() or int(raw) >= len(items):
                raise ReviewError("no such document")
            return items[int(raw)]

        def do_GET(self) -> None:  # noqa: N802 - http.server API
            parts = self.path.split("?")[0].strip("/").split("/")
            try:
                if parts == [""]:
                    self._send(page_html().encode(), "text/html; charset=utf-8")
                elif parts == ["api", "docs"]:
                    self._json([_summary(i, it) for i, it in enumerate(items)])
                elif len(parts) == 3 and parts[:2] == ["api", "doc"]:
                    it = self._item(parts[2])
                    self._json({**_summary(int(parts[2]), it), "fields": it["result"]["fields"],
                                "violations": it["result"].get("rules", {}).get("violations",
                                                                               [])})
                elif len(parts) == 4 and parts[:2] == ["api", "page"]:
                    it = self._item(parts[2])
                    if it["source"] is None:
                        raise ReviewError("the document file was not found: pass --docs")
                    self._send(_page_jpeg(it, int(parts[3])), "image/jpeg")
                else:
                    self._json({"error": "not found"}, HTTPStatus.NOT_FOUND)
            except Exception as e:  # shown in the page, never a crash
                self._json({"error": str(e)}, HTTPStatus.BAD_REQUEST)

        def do_POST(self) -> None:  # noqa: N802 - http.server API
            parts = self.path.strip("/").split("/")
            try:
                if len(parts) != 3 or parts[:2] != ["api", "doc"]:
                    raise ReviewError("not found")
                it = self._item(parts[2])
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                data, changed = corrected(schema, it["result"]["data"], body.get("edits", {}))
                key = save_key(it, data, changed, save_to)
                self._json({"saved": str(key), "changed": changed})
            except Exception as e:
                self._json({"error": str(e)}, HTTPStatus.BAD_REQUEST)

    return Handler


def _summary(i: int, it: dict) -> dict:
    r = it["result"]
    return {"id": i, "document": r.get("document"), "pages": r.get("stats", {}).get("pages", 1),
            "fields": len(r["fields"]), "review": r.get("review", []),
            "has_image": it["source"] is not None, "saved": it.get("saved")}


def serve(results: Path, schema: dict, save_to: Path, docs: Path | None = None,
          port: int = 8765, open_browser: bool = True) -> None:
    items = load_results(results, docs)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(items, schema, save_to))
    url = f"http://127.0.0.1:{server.server_port}/"
    queued = sum(bool(it["result"].get("review")) for it in items)
    print(f"reviewing {len(items)} document(s), {queued} with fields to check: {url}\n"
          f"corrections are saved as answer keys in {save_to}  (Ctrl+C to stop)",
          file=sys.stderr)
    if open_browser:
        import webbrowser

        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
