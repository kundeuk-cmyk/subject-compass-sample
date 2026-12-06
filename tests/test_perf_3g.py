#!/usr/bin/env python3
"""W5-03: Chromium CDP 3G Fast 네트워크 스로틀링 성능 검증."""
import functools
import gzip
import http.server
import mimetypes
import os
import socketserver
import sys
import threading
import time

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        # Standard static hosting gzip support for JSON/JS/CSS/HTML under 3G emulation
        rel = self.path.split('?')[0].lstrip('/') or 'index.html'
        full = os.path.abspath(os.path.join(BASE, rel))
        if 'gzip' in (self.headers.get('Accept-Encoding') or '') and os.path.isfile(full) and full.endswith(('.json', '.js', '.css', '.html')):
            raw = open(full, 'rb').read()
            gz = gzip.compress(raw, compresslevel=6)
            ctype = mimetypes.guess_type(full)[0] or 'application/octet-stream'
            self.send_response(200)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Encoding', 'gzip')
            self.send_header('Content-Length', str(len(gz)))
            self.end_headers()
            self.wfile.write(gz)
            return
        super().do_GET()


def serve():
    handler = functools.partial(Handler, directory=BASE)
    httpd = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def main():
    httpd, port = serve()
    origin = f'http://127.0.0.1:{port}/'
    results = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        checks = [
            ('index.html', "() => /\\d/.test((document.getElementById('statSchools')||{}).textContent||'') && document.getElementById('homeUnifiedSearch') && !document.getElementById('homeUnifiedSearch').disabled"),
            ('schools.html', "() => document.querySelectorAll('#scAreaFilter option').length >= 17 && document.querySelectorAll('#scListBox [data-school-id]').length > 0"),
            ('planner.html', "() => document.querySelectorAll('#plUnitPicker option').length > 0 && document.getElementById('btnAddTargetUnit') && !document.getElementById('btnAddTargetUnit').disabled"),
        ]
        for rel, ready_js in checks:
            ctx = browser.new_context(viewport={'width': 1280, 'height': 900})
            page = ctx.new_page()
            cdp = ctx.new_cdp_session(page)
            cdp.send('Network.enable')
            # 3G Fast profile (~1.6 Mbps down, 750 Kbps up, 150ms latency)
            cdp.send('Network.emulateNetworkConditions', {
                'offline': False,
                'latency': 150,
                'downloadThroughput': int(1.6 * 1024 * 1024 / 8),
                'uploadThroughput': int(750 * 1024 / 8),
            })
            t0 = time.perf_counter()
            page.goto(origin + rel, wait_until='domcontentloaded')
            dcl_ms = round((time.perf_counter() - t0) * 1000)
            page.wait_for_function(ready_js, timeout=15000)
            page.evaluate('() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))')
            tti_ms = round((time.perf_counter() - t0) * 1000)
            page.wait_for_load_state('networkidle')
            idle_ms = round((time.perf_counter() - t0) * 1000)
            if rel == 'index.html':
                assert tti_ms <= 1500, f'index.html 3G Fast TTI too slow: {tti_ms}ms (>1500ms)'
            assert tti_ms < 8000, f'{rel} 3G Fast TTI too slow: {tti_ms}ms'
            assert idle_ms < 15000, f'{rel} 3G Fast load too slow: {idle_ms}ms'
            results.append((rel, dcl_ms, tti_ms, idle_ms))
            ctx.close()
        browser.close()

    httpd.shutdown()
    print('OK — test_perf_3g (3G Fast CDP) passed:', ', '.join(f'{r}: DCL={d}ms / TTI={t}ms / idle={i}ms' for r, d, t, i in results))


if __name__ == '__main__':
    main()
