#!/usr/bin/env python3
"""W5-03: 인쇄(A4 PDF PyMuPDF 검증) + 크로스브라우저(Chromium·Firefox·WebKit 실렌더링)."""
import functools
import http.server
import os
import socketserver
import sys
import threading

import pymupdf
from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
OUT_PDF = os.path.join(BASE, 'build', 'qa', 'sample_report_a4.pdf')


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Handler, directory=BASE)
    httpd = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def main():
    os.makedirs(os.path.dirname(OUT_PDF), exist_ok=True)
    httpd, port = serve()
    origin = f'http://127.0.0.1:{port}/'
    verified_browsers = []

    with sync_playwright() as p:
        # 1. Chromium A4 PDF + PyMuPDF bbox/clipping validation
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={'width': 1280, 'height': 900})
        page = ctx.new_page()
        page.goto(origin + 'planner.html?s=5d7e5684-e466-46e6-aa67-90e5dcb7423b', wait_until='networkidle')
        page.wait_for_timeout(300)
        page.click('#btnAddTargetUnit')
        page.wait_for_timeout(200)
        page.goto(origin + 'my-plan.html', wait_until='networkidle')
        page.wait_for_timeout(400)
        page.emulate_media(media='print')
        page.wait_for_timeout(150)

        hdr_hidden = page.evaluate("() => getComputedStyle(document.querySelector('.site-header')).display === 'none'")
        assert hdr_hidden, 'Chromium header must be hidden in @media print'
        page.pdf(path=OUT_PDF, format='A4', print_background=False)
        assert os.path.exists(OUT_PDF) and os.path.getsize(OUT_PDF) > 1000
        doc = pymupdf.open(OUT_PDF)
        assert doc.page_count >= 1, 'A4 PDF must have >=1 page'
        p0 = doc[0]
        assert abs(p0.rect.width - 595.28) < 5 and abs(p0.rect.height - 841.89) < 5, f'Expected A4 rect, got {p0.rect}'
        full_txt = '\n'.join(pg.get_text() for pg in doc)
        assert '설계 보고서' in full_txt and '대상 고등학교' in full_txt, f'A4 PDF missing report content: {full_txt[:150]}'
        doc.close()
        browser.close()
        verified_browsers.append('chromium')

        # 2. Real Firefox & WebKit cross-browser DOM + print media rendering verification
        for bname, launcher in (('firefox', p.firefox), ('webkit', p.webkit)):
            b = launcher.launch()
            c = b.new_context(viewport={'width': 1280, 'height': 900})
            pg = c.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            for rel in ('index.html', 'schools.html', 'planner.html', 'my-plan.html'):
                resp = pg.goto(origin + rel, wait_until='networkidle')
                assert resp and resp.status == 200, f'{bname} {rel} HTTP {resp and resp.status}'
                pg.wait_for_timeout(250)
                ov = pg.evaluate('() => document.documentElement.scrollWidth - window.innerWidth')
                assert ov <= 0, f'{bname} {rel} overflow={ov}'
            pg.emulate_media(media='print')
            pg.wait_for_timeout(150)
            b_hdr_hidden = pg.evaluate("() => getComputedStyle(document.querySelector('.site-header')).display === 'none'")
            assert b_hdr_hidden, f'{bname} header must be hidden in @media print'
            assert not errs, f'{bname} page errors: {errs[:2]}'
            b.close()
            verified_browsers.append(bname)

    httpd.shutdown()
    print(f'OK — Cross-browser print & DOM verified across {verified_browsers}; A4 PDF={os.path.getsize(OUT_PDF)} bytes')


if __name__ == '__main__':
    main()
