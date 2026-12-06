#!/usr/bin/env python3
"""보안 강화 로컬 정적 미리보기 HTTP 서버.

- `.env`, `.env.*`, `.git*`, `.github`, `build/`, `scripts/`, `tests/`, `*.py`, `*.ps1`, `..` 경로 순회를 HTTP 403으로 차단한다.
- 공개 정적 자산(`*.html`, `css/`, `js/`, `data/`, `sitemap.xml`, `robots.txt`)만 제공한다.
"""
import argparse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
import posixpath
import sys
import urllib.parse

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

BLOCKED_PREFIXES = (
    'build/', 'scripts/', 'tests/', 'docs/', '.git', '.github', '.vscode',
)
BLOCKED_EXTENSIONS = (
    '.py', '.pyc', '.ps1', '.sh', '.bat', '.cmd', '.env', '.md', '.jsonl', '.log', '.pdf',
)
ALLOWED_ROOT_FILES = {
    '', 'index.html', 'schools.html', 'universities.html', 'planner.html',
    'grades.html', 'my-plan.html', 'guide.html', 'sitemap.xml', 'robots.txt',
    'favicon.ico',
}
ALLOWED_DIRS = ('css', 'js', 'data')


def is_public_request_path(raw_path):
    """요청 URL 경로가 공개 가능한 정적 사이트 자원인지 엄격히 판정한다."""
    parsed = urllib.parse.urlsplit(raw_path or '/')
    clean = urllib.parse.unquote(parsed.path or '/')
    if '\\' in clean or '..' in clean.split('/'):
        return False
    norm = posixpath.normpath(clean).lstrip('/')
    if norm in ('.', ''):
        return True
    parts = [p for p in norm.split('/') if p]
    if any(p.startswith('.') for p in parts):
        return False
    low = norm.lower()
    if any(low == bp.rstrip('/') or low.startswith(bp) for bp in BLOCKED_PREFIXES):
        return False
    if any(low.endswith(ext) for ext in BLOCKED_EXTENSIONS):
        return False
    if len(parts) == 1:
        return parts[0] in ALLOWED_ROOT_FILES
    return parts[0] in ALLOWED_DIRS


class SafeStaticHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, directory=None, **kwargs):
        super().__init__(*args, directory=directory or BASE, **kwargs)

    def _guard(self):
        if not is_public_request_path(self.path):
            self.send_error(403, 'Forbidden: sensitive or non-public resource')
            return False
        return True

    def do_GET(self):
        if not self._guard():
            return
        super().do_GET()

    def do_HEAD(self):
        if not self._guard():
            return
        super().do_HEAD()

    def list_directory(self, path):
        self.send_error(403, 'Directory listing disabled')
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--host', default='127.0.0.1')
    ap.add_argument('--port', type=int, default=8000)
    args = ap.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), lambda *a, **kw: SafeStaticHandler(*a, directory=BASE, **kw))
    print(f'Safe static preview server listening on http://{args.host}:{args.port}/ (.env & internal dirs blocked)')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
