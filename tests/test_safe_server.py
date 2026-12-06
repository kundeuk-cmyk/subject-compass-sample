#!/usr/bin/env python3
"""보안 강화 로컬 미리보기 서버 회귀 테스트 (.env 및 비공개 디렉토리 차단 검증)."""
import functools
import importlib.util
import json
import os
import socketserver
import sys
import threading
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
spec = importlib.util.spec_from_file_location('safe_srv', os.path.join(BASE, 'scripts', 'safe_static_server.py'))
safe_srv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(safe_srv)


class QuietSafeHandler(safe_srv.SafeStaticHandler):
    def log_message(self, *a):
        pass


def fetch_status(url):
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b''


def main():
    handler = functools.partial(QuietSafeHandler, directory=BASE)
    httpd = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    port = httpd.server_address[1]
    origin = f'http://127.0.0.1:{port}'
    try:
        for path in ['/.env', '/.env.example', '/.gitignore', '/build/neis_cache/school_mapping.json',
                     '/scripts/37_neis_timetable.py', '/tests/run_all.py', '/../.env']:
            st, _ = fetch_status(origin + path)
            assert st == 403, f'expected 403 for {path}, got {st}'

        for path in ['/index.html', '/schools.html', '/data/neis_summary.json', '/sitemap.xml', '/robots.txt']:
            st, body = fetch_status(origin + path)
            assert st == 200 and len(body) > 0, f'expected 200 for {path}, got {st}'
            if path == '/data/neis_summary.json':
                parsed = json.loads(body.decode('utf-8'))
                assert parsed['totalSchools'] == 1811

        print('OK — test_safe_server passed (7 sensitive paths blocked with HTTP 403, public assets HTTP 200)')
    finally:
        httpd.shutdown()
        httpd.server_close()


if __name__ == '__main__':
    main()
