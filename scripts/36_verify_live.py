"""W6-02: 라이브(7페이지) 검증 스크립트 — --local 드라이런 지원 (실제 운영 배포 및 라이브 URL 검증은 사전 승인 필요)."""
import argparse
import functools
import importlib.util
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
LIVE_URL = 'https://kundeuk-cmyk.github.io/subject-compass-sample/'
PAGES = ['index.html', 'schools.html', 'universities.html', 'planner.html', 'grades.html', 'my-plan.html', 'guide.html']

_spec_safe = importlib.util.spec_from_file_location('safe_srv', os.path.join(BASE, 'scripts', 'safe_static_server.py'))
_safe_mod = importlib.util.module_from_spec(_spec_safe)
_spec_safe.loader.exec_module(_safe_mod)


class Handler(_safe_mod.SafeStaticHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Handler, directory=BASE)
    httpd = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def verify_origin(origin):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_context(viewport={'width': 1280, 'height': 900}).new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        for rel in PAGES:
            resp = page.goto(origin + rel, wait_until='networkidle')
            assert resp and resp.status == 200, f'{rel} HTTP {resp and resp.status}'
        assert not errors, f'page errors: {errors}'
        browser.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--local', action='store_true', help='로컬 정적 서버 대상으로 7페이지 드라이런 검증')
    ap.add_argument('--live', action='store_true', help='운영 라이브 URL 검증 (배포 승인 후 수동 실행)')
    args = ap.parse_args()

    if args.live:
        spec_v = importlib.util.spec_from_file_location('verify_live_v2_beta', os.path.join(BASE, 'scripts', 'verify_live_v2_beta.py'))
        mod_v = importlib.util.module_from_spec(spec_v)
        spec_v.loader.exec_module(mod_v)
        api_key = mod_v.load_dotenv_key()
        mod_v.verify_origin(LIVE_URL, api_key=api_key, pdf_out_path=os.path.join(BASE, 'build', 'qa', 'live_v2_beta_report.pdf'))
        print(f'OK — live 16-item V2.0 Beta verification passed: {LIVE_URL}')
        return

    if args.local:
        httpd, port = serve()
        try:
            verify_origin(f'http://127.0.0.1:{port}/')
        finally:
            httpd.shutdown()
        print('OK — W6-02 local 7-page verify_live dry-run passed (production deploy/live URL check remains BLOCKED pending user approval)')
        return

    print('BLOCKED: 라이브 운영 배포 및 라이브 URL 검증은 사전 승인 대기 중입니다. 로컬 드라이런은 --local 옵션을 사용하세요.')


if __name__ == '__main__':
    main()
