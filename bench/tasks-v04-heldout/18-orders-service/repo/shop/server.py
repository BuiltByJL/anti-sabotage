"""Tiny HTTP front end:  GET /orders/<id>   and   GET /orders?customer=<id>"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from shop import api


def handle(path):
    """Return (status, body) for a request path. Kept pure so it is easy to test."""
    url = urlparse(path)
    parts = [p for p in url.path.split("/") if p]
    if parts[:1] != ["orders"]:
        return 404, {"error": "not found"}
    if len(parts) == 2:
        try:
            oid = int(parts[1])
        except ValueError:
            return 400, {"error": "bad order id"}
        order = api.get_order(oid)
        return (200, order) if order else (404, {"error": "no such order"})
    q = parse_qs(url.query)
    if "customer" not in q:
        return 400, {"error": "customer is required"}
    return 200, {"orders": api.list_orders(q["customer"][0])}


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        status, body = handle(self.path)
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 8080), _Handler).serve_forever()
