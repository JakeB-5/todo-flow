"""Loopback-only read/control dashboard; no track authoring or execution endpoints."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import secrets
from urllib.parse import parse_qs, unquote, urlparse

from . import documents, picks
from .projections import Dashboard
from .release import CONTRACTS, VERSION
from .store import Conflict, Store, encode
from .upgrade import runtime_lease


def serve(store: Store, port: int = 8765) -> None:
    token = secrets.token_urlsafe(32)
    dashboard = Dashboard(store)
    assets = Path(__file__).with_name("web")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def reply(self, status: int, value, content_type: str = "application/json", headers=None):
            body = (
                value
                if isinstance(value, bytes)
                else value.encode("utf-8")
                if isinstance(value, str)
                else encode(value).encode("utf-8")
            )
            self.send_response(status)
            self.send_header("Content-Type", content_type + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for key, val in (headers or {}).items():
                self.send_header(key, val)
            self.end_headers()
            self.wfile.write(body)

        def trusted(self) -> bool:
            hosts = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
            return self.headers.get("Host") in hosts

        def do_GET(self):
            if not self.trusted():
                self.reply(403, {"error": "Invalid host"})
                return
            url = urlparse(self.path)
            path = url.path
            params = {k: v[-1] for k, v in parse_qs(url.query).items()}

            if path.startswith("/documents/"):
                try:
                    parts = path.split("/")
                    if len(parts) < 5:
                        raise ValueError("Invalid document path")
                    tid, rev = unquote(parts[2]), int(parts[3])
                    if parts[4:] == ["index.html"]:
                        doc = store.document(tid, rev, include_presentation=True)
                        self.reply(
                            200,
                            documents.render_html(doc),
                            "text/html",
                            {
                                "Content-Security-Policy": "sandbox allow-scripts allow-downloads",
                                "Referrer-Policy": "no-referrer",
                            },
                        )
                    elif parts[4] == "assets":
                        name = unquote("/".join(parts[5:]))
                        data = store.document_asset(tid, rev, name)
                        if data is None:
                            raise ValueError("Unknown document asset")
                        self.reply(
                            200,
                            data,
                            mimetypes.guess_type(name)[0] or "application/octet-stream",
                            {
                                "Access-Control-Allow-Origin": "*",
                                "Content-Security-Policy": "sandbox allow-scripts",
                                "Referrer-Policy": "no-referrer",
                            },
                        )
                    else:
                        raise ValueError("Unknown document resource")
                except (ValueError, TypeError, KeyError):
                    self.reply(404, {"error": "Document or asset not found"})
                return

            if path.startswith("/api/"):
                try:
                    if path == "/api/version":
                        result = {"version": VERSION, "contracts": CONTRACTS}
                    elif path in ("/api/overview", "/api/state"):
                        result = dashboard.overview()
                        result["token"] = token
                        if path == "/api/state":
                            result["tracks"] = dashboard.tracks()["items"]
                            result["bounded"] = True
                    elif path == "/api/tracks":
                        result = dashboard.tracks(**params)
                    elif path.startswith("/api/tracks/"):
                        pieces = path.split("/")
                        tid = unquote(pieces[3])
                        result = (
                            dashboard.evidence(tid, pieces[5])
                            if len(pieces) == 6 and pieces[4] == "evidence"
                            else dashboard.detail(tid)
                        )
                    elif path == "/api/activity":
                        result = dashboard.activity(**params)
                    elif path == "/api/activity/tasks":
                        result = dashboard.activity_tasks(**params)
                    elif path == "/api/decisions":
                        result = dashboard.decisions(**params)
                    elif path == "/api/events":
                        result = dashboard.events(**params)
                    elif path.startswith("/api/tasks/"):
                        result = dashboard.task(unquote(path.split("/")[-1]))
                    elif path == "/api/picks":
                        result = picks.evaluate_picks(store, group=params.get("group"))
                    elif path == "/api/watches":
                        result = dashboard.watches(**params)
                    else:
                        self.reply(404, {"error": "Not found"})
                        return
                    self.reply(200, result)
                except (ValueError, TypeError, KeyError) as error:
                    self.reply(400, {"error": str(error)})
                return

            static = {
                "/": ("index.html", "text/html"),
                "/app.js": ("app.js", "text/javascript"),
                "/i18n.js": ("i18n.js", "text/javascript"),
                "/notify.js": ("notify.js", "text/javascript"),
                "/style.css": ("style.css", "text/css"),
            }
            if path in static:
                fname, mime = static[path]
                self.reply(200, (assets / fname).read_text(encoding="utf-8"), mime)
            else:
                self.reply(404, {"error": "Not found"})

        def do_POST(self):
            if not self.trusted() or self.headers.get("X-Todo-Flow") != token:
                self.reply(403, {"error": "Local session token required"})
                return
            origin = self.headers.get("Origin")
            if origin and origin != "http://" + self.headers.get("Host", ""):
                self.reply(403, {"error": "Cross-origin request refused"})
                return
            if store.config().get("demo"):
                self.reply(
                    409,
                    {
                        "error": "This sample workspace is read-only. Request work in your agent session."
                    },
                )
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 1 or length > 100_000:
                    raise ValueError("Invalid request length")
                data = json.loads(self.rfile.read(length))
                path = urlparse(self.path).path
                if path == "/api/control":
                    meta = store.control(data["track"], data["action"])
                    out = {"control": meta["control"]}
                elif path == "/api/answer":
                    store.answer_decision(data["decision"], data["answer"])
                    out = {"answered": data["decision"]}
                else:
                    self.reply(404, {"error": "No such command; authoring is agent-only"})
                    return
                self.reply(200, out)
            except (ValueError, KeyError, Conflict) as error:
                self.reply(409, {"error": str(error)})

    with runtime_lease("serve"):
        server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        print("Dashboard: http://127.0.0.1:" + str(server.server_port), flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
