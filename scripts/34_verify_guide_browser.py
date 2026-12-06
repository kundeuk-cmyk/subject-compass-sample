"""이용 안내 <dialog> · 보완 경로 · 이수 조건 브라우저 검증 (V2 7페이지 IA 정정본 — DEC-008)."""
import functools
import http.server
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
SHOT = os.path.join(BASE, 'build', 'shots')
os.makedirs(SHOT, exist_ok=True)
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
    httpd, port = serve()
    origin = 'http://127.0.0.1:%d/' % port

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={'width': 1280, 'height': 950})
        page = ctx.new_page()
        errors, console = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: console.append(m.text) if m.type == 'error' else None)

        resp = page.goto(origin + 'index.html', wait_until='networkidle')
        check('HTTP 200', resp.status == 200)
        page.wait_for_timeout(300)
        check('스크립트 오류 없음', not errors)
        check('콘솔 오류 없음', not console)
        content = page.content()
        check('예전 미접속 경로 문자열 0건', ('교실온닷' not in content) and ('classon' not in content.lower()))

        print('[30초 이용 안내 <dialog>]')
        check('헤더 이용 안내 버튼 보임', page.locator('#btnOpenQuickGuide').is_visible())
        check('모달 초기 닫힘', page.evaluate("() => document.getElementById('quickGuideDialog').open === false"))
        page.click('#btnOpenQuickGuide')
        page.wait_for_timeout(150)
        check('모달 열림', page.evaluate("() => document.getElementById('quickGuideDialog').open === true"))
        check('6대 상태 정의 포함', '편성 확인' in page.inner_text('#quickGuideDialog') and '확인 불가' in page.inner_text('#quickGuideDialog'))
        page.screenshot(path=os.path.join(SHOT, 'p4-guide-modal.png'))
        page.keyboard.press('Escape')
        page.wait_for_timeout(150)
        check('ESC 로 닫힘', page.evaluate("() => document.getElementById('quickGuideDialog').open === false"))

        print('[입시 가이드 동적 정책 & 보완 경로]')
        page.goto(origin + 'guide.html', wait_until='networkidle')
        page.wait_for_timeout(300)
        check('192학점·84학점 동적 표시', '192학점' in page.inner_text('#policyDynamicOut') and '84학점' in page.inner_text('#policyDynamicOut'))
        check('16개 권역 수집 표', page.locator('#regionStatsTable tbody tr').count() == 16)

        s_uuid = '5d7e5684-e466-46e6-aa67-90e5dcb7423b'
        page.goto(f'{origin}planner.html?s={s_uuid}', wait_until='networkidle')
        page.wait_for_timeout(400)
        page.click('[data-ptab="remediation"]')
        page.wait_for_timeout(200)
        rem_txt = page.inner_text('#ptab-remediation')
        check('서울 보완 경로 + ㆍ 성적 규칙 표시', '서울' in rem_txt and 'ㆍ' in rem_txt)

        print('[360px 모바일]')
        mob = browser.new_context(viewport={'width': 360, 'height': 800}).new_page()
        mob.goto(origin + 'guide.html', wait_until='networkidle')
        mob.wait_for_timeout(300)
        mob.click('#btnOpenQuickGuide')
        mob.wait_for_timeout(150)
        ov = mob.evaluate('() => document.documentElement.scrollWidth - window.innerWidth')
        check('360px 넘침 0', ov <= 0, ov)
        mob.screenshot(path=os.path.join(SHOT, 'p4-guide-modal-mobile.png'))
        mob.keyboard.press('Escape')

        browser.close()

    httpd.shutdown()
    print('\nOK — 가이드·보완경로·이수조건 브라우저 검증 %d건 통과' % len(passed))


if __name__ == '__main__':
    main()
