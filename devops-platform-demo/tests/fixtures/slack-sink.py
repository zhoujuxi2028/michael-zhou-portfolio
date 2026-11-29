"""Mock Slack incoming-webhook endpoint for tests/test-alertmanager-delivery.sh.

Appends every POST body (one JSON object per line) to /out/requests.jsonl and replies 200 "ok".
"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

OUT = "/out/requests.jsonl"


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        with open(OUT, "a", encoding="utf-8") as f:
            f.write(json.dumps(json.loads(body)) + "\n")
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass


HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
