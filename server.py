from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os, json
from pathlib import Path
from engine import solve


class Handler(BaseHTTPRequestHandler):
    def send(self, status, obj):
        html = isinstance(obj, bytes)
        out = obj if html else json.dumps(obj).encode()
        self.send_response(status)
        self.send_header(
            "Content-Type",
            ("text/html" if html else "application/json") + "; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def do_GET(self):
        if self.path == "/":
            self.send(200, (Path(__file__).parent / "public" / "index.html").read_bytes())
        elif self.path == "/health":
            self.send(200, {"ok": True})
        else:
            self.send(404, {})

    def do_POST(self):
        if self.path not in ("/api/context-war", "/api/explain"):
            return self.send(404, {})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 1048576:
                raise ValueError("Expected 1–1048576 bytes")
            result, detail = solve(json.loads(self.rfile.read(size)))
            self.send(200, result if self.path.endswith("war") else detail)
        except (ValueError, RecursionError) as e:
            self.send(400, {"error": str(e)})


if __name__ == "__main__":
    ThreadingHTTPServer(
        (os.getenv("HOST", "127.0.0.1"), int(os.getenv("PORT", 8080))), Handler
    ).serve_forever()
