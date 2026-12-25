"""Local-only settings UI. Binds to 127.0.0.1; every API call needs the per-run token."""
import hmac, json, os, secrets, subprocess, sys, tempfile, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from . import assets, build, config as c

WEB = Path(__file__).parent / "web"
STATIC = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/style.css": ("style.css", "text/css")}
MAX_ZIP = 2 * 1024 ** 3
CFG_LOCK = threading.Lock()


class Job:
    """One apply run at a time; the page polls its log."""
    def __init__(self): self.lock, self.log, self.state = threading.Lock(), [], "idle"
    def start(self, comps):
        with self.lock:
            if self.state == "running": raise c.ConfigError("이미 적용 중입니다")
            self.state, self.log = "running", []
        threading.Thread(target=self.run, args=(comps,), daemon=True).start()
    def run(self, comps):
        try:
            p = subprocess.Popen([sys.executable, "-m", "batheme", "apply", "--components", ",".join(comps)], cwd=c.ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={**os.environ, "PYTHONUNBUFFERED": "1"})
            for line in p.stdout: self.log.append(line.rstrip("\n"))
            self.state = "done" if p.wait() == 0 else "failed"
        except Exception as e: self.log.append(str(e)); self.state = "failed"


def make_server(port, token):
    job = Job()

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        def log_message(self, *a): pass

        def send(self, body, mime="application/json", code=200):
            if not isinstance(body, bytes): body = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code); h = self.send_header
            h("Content-Type", mime + ("; charset=utf-8" if mime.startswith(("text", "application")) else "")); h("Content-Length", str(len(body))); h("Cache-Control", "no-store")
            h("X-Content-Type-Options", "nosniff"); h("Referrer-Policy", "no-referrer"); h("Cross-Origin-Resource-Policy", "same-origin")
            h("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            if code >= 400: h("Connection", "close"); self.close_connection = True   # body may be unread
            self.end_headers(); self.wfile.write(body)

        def body(self, limit):
            try: n = int(self.headers.get("Content-Length", ""))
            except ValueError: raise c.ConfigError("Content-Length 가 필요합니다")
            if not 0 <= n <= limit: raise c.ConfigError("파일이 너무 큽니다")
            return n

        def state(self):
            slots = [dict({k: s[k] for k in ("id", "label", "use", "hint", "pack")}, file=s["member"].split("/")[-1], ready=c.slot_path(s["id"]).exists(), v=c.slot_path(s["id"]).stat().st_mtime_ns // 1000 if c.slot_path(s["id"]).exists() else 0) for s in c.SLOTS]
            return dict(schema=c.SCHEMA, config=c.load(), slots=slots, goods=c.GOODS_URL, components=c.COMPONENTS)

        def handle_any(self):
            # Host check blocks DNS rebinding, the token blocks other sites and other local users.
            if self.headers.get("Host") not in {f"{h}:{self.server.server_port}" for h in ("127.0.0.1", "localhost")}: return self.send({"error": "bad host"}, code=403)
            path = urlsplit(self.path).path; m = self.command
            if m == "GET" and path in STATIC: f, t = STATIC[path]; return self.send((WEB / f).read_bytes(), t)
            if m == "GET" and path == "/favicon.ico": return self.send(b"", "image/x-icon")
            if not hmac.compare_digest(self.headers.get("X-Token", "").encode(), token.encode()): return self.send({"error": "토큰이 없습니다. 터미널에 나온 주소로 다시 열어 주세요"}, code=403)
            try:
                r = path.strip("/").split("/")
                if r[0] != "api": return self.send({"error": "not found"}, code=404)
                match (m, *r[1:]):
                    case ("GET", "state"): return self.send(self.state())
                    case ("GET", "preview", name): return self.send(*build.preview(name))
                    case ("GET", "image", slot):
                        p = c.slot_path(slot)
                        if not p.exists(): return self.send({"error": "없음"}, code=404)
                        import io; im = build.load(slot).copy(); im.thumbnail((360, 240)); b = io.BytesIO(); im.save(b, "PNG"); return self.send(b.getvalue(), "image/png")
                    case ("GET", "job"): return self.send(dict(state=job.state, log=job.log[-400:]))
                    case ("PUT", "config"):
                        d = json.loads(self.rfile.read(self.body(100_000)))
                        with CFG_LOCK: return self.send(c.save(c.merge(c.load(), d)))
                    case ("POST", "reset", sec):
                        d = c.defaults()
                        if sec not in d: raise c.ConfigError("알 수 없는 항목")
                        with CFG_LOCK: c.save({**c.load(), sec: d[sec]})
                        return self.send(self.state())
                    case ("PUT", "image", slot):
                        c.slot_path(slot); data = self.rfile.read(self.body(assets.MAX_IMAGE))
                        with CFG_LOCK: assets.store(slot, data)
                        return self.send(self.state())
                    case ("DELETE", "image", slot): c.slot_path(slot).unlink(missing_ok=True); return self.send(self.state())
                    case ("PUT", "goods"):
                        n = self.body(MAX_ZIP); cache = c.ROOT / ".cache"; cache.mkdir(exist_ok=True)
                        with tempfile.NamedTemporaryFile(dir=cache, suffix=".zip") as t:
                            while n:
                                chunk = self.rfile.read(min(n, 1 << 20))
                                if not chunk: raise c.ConfigError("업로드가 중간에 끊겼습니다")
                                t.write(chunk); n -= len(chunk)
                            t.flush()
                            with CFG_LOCK: done = assets.import_goods(t.name)
                        return self.send(dict(self.state(), imported=done))
                    case ("POST", "apply"):
                        comps = json.loads(self.rfile.read(self.body(1000)))
                        if not isinstance(comps, list) or not comps or any(x not in c.COMPONENTS for x in comps): raise c.ConfigError("적용할 항목을 골라 주세요")
                        need = c.missing(comps)
                        if need: raise c.ConfigError("이미지를 먼저 업로드해 주세요: " + ", ".join(s["label"] for s in need))
                        job.start(comps); return self.send({"ok": True})
                return self.send({"error": "not found"}, code=404)
            except (c.ConfigError, json.JSONDecodeError, UnicodeDecodeError) as e: return self.send({"error": str(e)}, code=400)
            except BrokenPipeError: pass
            except Exception as e: print("server error:", repr(e), file=sys.stderr); return self.send({"error": f"서버 오류: {e}"}, code=500)
        do_GET = do_PUT = do_POST = do_DELETE = handle_any

    ThreadingHTTPServer.daemon_threads = True
    return ThreadingHTTPServer(("127.0.0.1", port), H)


def serve(port, browser=True):
    token = secrets.token_urlsafe(24); srv = make_server(port, token); url = f"http://127.0.0.1:{srv.server_port}/#{token}"
    print("설정 화면:", url, "\n끝내려면 Ctrl+C", flush=True)
    if browser: threading.Timer(.3, webbrowser.open, (url,)).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
