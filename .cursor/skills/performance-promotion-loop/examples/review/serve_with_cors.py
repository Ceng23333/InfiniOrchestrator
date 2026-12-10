#!/usr/bin/env python3
"""Serve a promo-facts review/ directory with CORS headers.

Foreign-origin embeds (GUI/Canvas panels) can only run **Fetch latest** when
the facts server answers with Access-Control-Allow-Origin. Serve review/ with:

    python3 serve_with_cors.py [port] [--directory review]

Then open http://127.0.0.1:<port>/index.html, or keep the page embedded in a
foreign origin and set fetch-config sources[].url to the absolute
http://127.0.0.1:<port>/facts.json.
"""
import functools
import http.server
import sys

port = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 8765
directory = "review"
if "--directory" in sys.argv:
    directory = sys.argv[sys.argv.index("--directory") + 1]


class CORSHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):
        pass


handler = functools.partial(CORSHandler, directory=directory)
print(f"serving {directory!r} on http://127.0.0.1:{port} (CORS: *)")
http.server.ThreadingHTTPServer(("127.0.0.1", port), handler).serve_forever()
