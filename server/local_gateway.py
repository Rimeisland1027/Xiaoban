#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Local dev gateway for 小伴 (port 8088).

Serves pages from web/xiaoban/ and reverse-proxies /xiaoban/api/*
to the local 8092 service, so browser, device and firmware can share one origin.

Usage:  python server/local_gateway.py [--port 8088] [--api http://127.0.0.1:8092]
"""
import argparse
import json
from contextlib import ExitStack
import ipaddress
import os
import re
import socket
import sys
from threading import Thread
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_DIR = os.path.join(ROOT, "web", "xiaoban")
API_BASE = "http://127.0.0.1:8092"
KNOWLEDGE_BASE = "http://127.0.0.1:8096"
KNOWLEDGE_PREFIX = "/xiaoban/api/knowledge/v1"
LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
KNOWLEDGE_ASSETS = {
    "/xiaoban/knowledge.html": ("knowledge.html", "text/html; charset=utf-8"),
    "/xiaoban/knowledge.css": ("knowledge.css", "text/css; charset=utf-8"),
    "/xiaoban/knowledge.js": ("knowledge.js", "text/javascript; charset=utf-8"),
    "/xiaoban/knowledge-tree.html": ("knowledge-tree.html", "text/html; charset=utf-8"),
    "/xiaoban/knowledge-tree.css": ("knowledge-tree.css", "text/css; charset=utf-8"),
    "/xiaoban/knowledge-tree.js": ("knowledge-tree.js", "text/javascript; charset=utf-8"),
    # 年级学期筛选，四个页面共用
    "/xiaoban/book-filter.js": ("book-filter.js", "text/javascript; charset=utf-8"),
}
# 题库语音试听页（E:/CosyVoice3/CosyVoice3/xiaoban_question_audio_v1/review.html）
AUDIO_REVIEW_DIR = os.environ.get(
    "XIAOBAN_AUDIO_REVIEW_DIR", r"E:/CosyVoice3/CosyVoice3/xiaoban_question_audio_v1"
)
PASS_HEADERS = ("authorization", "x-xiaoban-debug-device", "content-type", "accept")
LAN_NETWORKS = tuple(map(ipaddress.ip_network, (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16",
)))


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "xiaoban-dev-gateway/1.0"

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    # ---------- helpers ----------
    def _send(self, code, body, ctype="application/octet-stream", extra=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _serve_file(self, name, ctype):
        path = os.path.join(WEB_DIR, name)
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError as exc:
            self._send(404, "not found: %s" % exc, "text/plain; charset=utf-8")
            return
        headers = {"X-Content-Type-Options": "nosniff",
                   "Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'"}
        self._send(200, data, ctype, headers if name.startswith("knowledge.") else None)

    def _send_path(self, path, ctype):
        try:
            size = os.path.getsize(path)
        except OSError as exc:
            self._send(404, "not found: %s" % exc, "text/plain; charset=utf-8")
            return
        start, end, status = 0, size - 1, 200
        range_header = self.headers.get("Range")
        if range_header:
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", range_header.strip())
            if match:
                first, last = match.group(1), match.group(2)
                if first:
                    start = int(first)
                    end = min(int(last), size - 1) if last else size - 1
                elif last:
                    start = max(size - int(last), 0)
                if start >= size or start > end:
                    self.send_response(416)
                    self.send_header("Content-Range", "bytes */%d" % size)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    self.close_connection = True
                    return
                status = 206
        with open(path, "rb") as handle:
            if start:
                handle.seek(start)
            data = handle.read(end - start + 1)
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-store")
        if status == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.end_headers()
        self.wfile.write(data)

    def _serve_audio_review(self, path):
        if not self._debug_browser():
            self._send(403, "Use a local or LAN address", "text/plain; charset=utf-8")
            return
        rel = path[len("/xiaoban/audio-review"):].lstrip("/")
        if rel in ("", "index.html", "review.html"):
            rel, ctype = "review.html", "text/html; charset=utf-8"
        elif rel == "manifest.json":
            ctype = "application/json; charset=utf-8"
        elif rel == "review_index.tsv":
            ctype = "text/tab-separated-values; charset=utf-8"
        elif rel.startswith("audio/") and re.fullmatch(r"[0-9a-f]{64}\.wav", rel[6:]):
            ctype = "audio/wav"
        else:
            self._send(404, "not found", "text/plain; charset=utf-8")
            return
        self._send_path(os.path.join(AUDIO_REVIEW_DIR, *rel.split("/")), ctype)

    def _proxy(self, method, base=None, rest_override=None):
        parsed = urlsplit(self.path)
        # /xiaoban/api/<rest>  ->  <API_BASE>/api/<rest>?query
        rest = rest_override or parsed.path[len("/xiaoban"):]
        target = (base or API_BASE) + rest
        if parsed.query:
            target += "?" + parsed.query
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0:
            self.close_connection = True
            self._send(400, '{"ok":false,"error":"请求长度无效"}', "application/json; charset=utf-8")
            return
        body = self.rfile.read(length) if length else None
        req = urllib.request.Request(target, data=body, method=method)
        for key in PASS_HEADERS:
            value = self.headers.get(key)
            if value:
                req.add_header(key, value)
        try:
            # Local grading and display traffic must not leave through a system proxy.
            with LOCAL_OPENER.open(req, timeout=5 if base else 30) as resp:
                data = resp.read()
                ctype = resp.headers.get("Content-Type", "application/octet-stream")
                if rest == "/api/display.json" and resp.status == 200:
                    display = json.loads(data)
                    card = urlsplit(display.get("card_url") or "")
                    if card.path == "/xiaoban/api/card.bin":
                        addr,port = self.connection.getsockname()[:2]
                        display["card_url"] = f"http://{addr}:{port}{card.path}?{card.query}"
                        data = json.dumps(display, ensure_ascii=False).encode()
                self._send(resp.status, data, ctype)
        except urllib.error.HTTPError as exc:
            data = exc.read()
            ctype = exc.headers.get("Content-Type", "application/json; charset=utf-8")
            self._send(exc.code, data, ctype)
        except Exception as exc:  # upstream down
            if base:
                self._send(502, '{"error":"Knowledge service unavailable"}', "application/json")
                return
            self._send(502, '{"ok": false, "error": "upstream %s"}' % exc,
                       "application/json; charset=utf-8")

    def _local_browser(self):
        host = self.headers.get("Host", "").partition(":")[0].lower()
        origin = self.headers.get("Origin")
        return (ipaddress.ip_address(self.client_address[0]).is_loopback
                and host in ("localhost", "127.0.0.1")
                and (not origin or origin == "http://" + self.headers["Host"]))

    def _debug_browser(self):
        peer = ipaddress.ip_address(self.client_address[0])
        if not (peer.is_loopback or any(peer in network for network in LAN_NETWORKS)):
            return False
        host_header = self.headers.get("Host", "")
        try:
            address = urlsplit("//" + host_header)
            host = address.hostname
            port = address.port or 80
        except ValueError:
            return False
        local_ip, local_port = self.connection.getsockname()[:2]
        allowed_hosts = {local_ip, socket.gethostname().lower()}
        if peer.is_loopback:
            allowed_hosts.update(("127.0.0.1", "localhost"))
        origin = self.headers.get("Origin")
        return (host in allowed_hosts and port == local_port
                and not (address.username or address.path or address.query or address.fragment)
                and (origin is None or origin.lower() == "http://" + host_header.lower()))

    def _local_debug(self, path):
        if not self._debug_browser():
            self._send(403, '{"error":"Use a local or LAN address"}', "application/json")
            return
        self._proxy(self.command, API_BASE, path.removeprefix("/xiaoban"))

    # ---------- routes ----------
    def do_GET(self):
        path = urlsplit(self.path).path
        if path in ("/", "/xiaoban", "/xiaoban/", "/xiaoban/index.html"):
            self._serve_file("index.html", "text/html; charset=utf-8")
        elif path in ("/xiaoban/debug", "/xiaoban/debug.html"):
            self._serve_file("debug.html", "text/html; charset=utf-8")
        elif path in KNOWLEDGE_ASSETS:
            self._serve_file(*KNOWLEDGE_ASSETS[path])
        elif path.startswith("/xiaoban/bodies/") and re.fullmatch(r"/xiaoban/bodies/[a-z0-9-]+\.png", path):
            self._serve_file("bodies/" + path.rsplit("/", 1)[-1], "image/png")
        elif path == "/xiaoban/audio-review" or path.startswith("/xiaoban/audio-review/"):
            self._serve_audio_review(path)
        elif path.startswith("/xiaoban/api/local-debug/"):
            self._local_debug(path)
        elif path in (KNOWLEDGE_PREFIX + "/local/outline", KNOWLEDGE_PREFIX + "/local/students") or path.startswith(KNOWLEDGE_PREFIX + "/local/students/"):
            if not self._debug_browser():
                self._send(403, '{"error":"Use the local parent page"}', "application/json")
                return
            self._proxy("GET", getattr(self.server, "knowledge_base", KNOWLEDGE_BASE))
        elif path == KNOWLEDGE_PREFIX + "/students" or path.startswith(KNOWLEDGE_PREFIX + "/students/"):
            host = self.headers.get("Host", "").partition(":")[0].lower()
            if not ipaddress.ip_address(self.client_address[0]).is_loopback or host not in ("localhost", "127.0.0.1"):
                self._send(403, '{"error":"Use the local parent page"}', "application/json")
                return
            self._proxy("GET", getattr(self.server, "knowledge_base", KNOWLEDGE_BASE))
        elif path.startswith(KNOWLEDGE_PREFIX):
            self._send(404, "not found", "text/plain; charset=utf-8")
        elif path.startswith("/xiaoban/api/"):
            self._proxy("GET")
        else:
            self._send(404, "not found", "text/plain; charset=utf-8")

    def do_POST(self):
        path = urlsplit(self.path).path
        if path.startswith("/xiaoban/api/local-debug/"):
            self._local_debug(path)
        elif path.startswith("/xiaoban/api/") and not path.startswith(KNOWLEDGE_PREFIX):
            self._proxy("POST")
        else:
            self._send(404, "not found", "text/plain; charset=utf-8")


def main():
    global API_BASE
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("XIAOBAN_WEB_PORT", "8088")))
    ap.add_argument("--api", default=os.environ.get("XIAOBAN_API_BASE", API_BASE))
    ap.add_argument("--knowledge-demo", action="store_true", help="Serve isolated demo data on loopback")
    args = ap.parse_args()
    API_BASE = args.api.rstrip("/")
    os.chdir(ROOT)
    with ExitStack() as stack:
        bind = "127.0.0.1" if args.knowledge_demo else "0.0.0.0"
        httpd = stack.enter_context(ThreadingHTTPServer((bind, args.port), Handler))
        if args.knowledge_demo:
            from tempfile import TemporaryDirectory
            from knowledge_identity import IdentityServer
            from knowledge_web import build_demo

            scratch = stack.enter_context(TemporaryDirectory(prefix="xiaoban-kg-demo-"))
            database, demo = build_demo(scratch, include_credentials=True)
            api = stack.enter_context(IdentityServer(database, 0))
            Thread(target=api.serve_forever, daemon=True).start()
            stack.callback(api.shutdown)
            httpd.knowledge_base = f"http://127.0.0.1:{api.server_port}"
            print(f"演示页面 http://127.0.0.1:{httpd.server_port}/xiaoban/knowledge.html?demo=1", flush=True)
        else:
            from lan_discovery import serve
            Thread(target=serve, name="lan-discovery", daemon=True).start()
            sys.stderr.write(f"xiaoban dev gateway on {bind}:{httpd.server_port} -> {API_BASE}\n")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
