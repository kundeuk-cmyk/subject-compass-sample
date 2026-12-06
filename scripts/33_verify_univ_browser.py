"""대학 권장과목 보완 · 상태 구분 · 금지 어휘 0건 브라우저 검증 (V2 7페이지 IA 정정본 — DEC-008)."""
import functools
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
SHOT = os.path.join(BASE, 'build', 'shots')
os.makedirs(SHOT, exist_ok=True)
FORBIDDEN = ['합격 예측', '당락', '추천', '적합', '우수', '유리', '불리']
passed = []


def check(label, cond, extra=''):
    print('  %s %s%s' % ('✓' if cond else '✗', label, (' — ' + str(extra)) if extra else ''))
    passed.append(bool(cond))
    assert cond, label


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
    unis = {u['name']: u for u in json.load(open(os.path.join(BASE, 'data', 'universities.json'), encoding='utf-8'))['universities']}
    ewha, knue = unis['이화여자대학교'], unis['한국교원대학교']
    sook, sejong = unis['숙명여자대학교'], unis['세종대학교']

    httpd, port = serve()
    origin = 'http://127.0.0.1:%d/' % port

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={'width': 1280, 'height': 950})
        page = ctx.new_page()
        errors, console = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: console.append(m.text) if m.type == 'error' else None)

        resp = page.goto(origin + 'universities.html', wait_until='networkidle')
        check('HTTP 200', resp.status == 200)
        page.wait_for_timeout(500)
        check('스크립트 오류 없음', not errors, errors[:2])
        check('콘솔 오류 없음', not console, console[:2])
        check('206개 대학 검색 카운트', '206개 대학' in page.text_content('#uniSearchMeta'))

        for u, expect_txt in ((ewha, f'{len(ewha["units"])}개'), (knue, f'{len(knue["units"])}개'),
                              (sook, f'{len(sook["units"])}개'), (sejong, 'unspecified')):
            page.fill('#uniQuery', u['name'])
            page.wait_for_timeout(150)
            body = page.inner_text('#uniSearchList')
            check(f'{u["name"]} 상태/단위 표기', u['name'] in body and expect_txt in body, body[:80])

        page.fill('#uniQuery', '이화여자대학교')
        page.wait_for_timeout(200)
        check('이화여대 의예과 표기', '의예과' in page.inner_text('#uniSearchList'))
        page.screenshot(path=os.path.join(SHOT, 'p4-univ-expansion.png'))

        page.click('[data-utab="roadmaps"]')
        page.wait_for_timeout(200)
        check('8대 계열 로드맵 렌더', page.locator('#roadmapTabs button').count() == 8)

        text = page.inner_text('body')
        for w in FORBIDDEN:
            check(f'금지 어휘 "{w}" 0건', w not in text)

        mob = browser.new_context(viewport={'width': 360, 'height': 800}).new_page()
        mob.goto(origin + 'universities.html', wait_until='networkidle')
        mob.wait_for_timeout(300)
        ov = mob.evaluate('() => document.documentElement.scrollWidth - window.innerWidth')
        check('360px 모바일 넘침 0', ov <= 0, ov)

        browser.close()

    httpd.shutdown()
    print('\nOK — 대학 확장 브라우저 검증 %d건 통과' % len(passed))


if __name__ == '__main__':
    main()
