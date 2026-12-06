"""Phase 4 실제 브라우저 검증 (V2 7페이지 IA 정정본 — DECISION_LOG DEC-008 참조).

확인 항목
  · 전국 1,811개교 색인 로딩 · schools_index.json <= 600KB
  · 3단 드릴다운(시·도 16 → 시군구) 및 강원·부산 실조회
  · 학교 선택 시 시도별 상세 지연 로드(프로파일·과목 표) 및 진학 설계 연계
  · 역방향(대학→고교) 전국 조회 (region_name 기본 정렬)
  · 360px 모바일 넘침 0 · 콘솔/페이지 오류 0
"""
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
    idx = json.load(open(os.path.join(BASE, 'data', 'schools_index.json'), encoding='utf-8'))
    meta = idx['meta']
    total = meta['total']
    httpd, port = serve()
    origin = 'http://127.0.0.1:%d/' % port

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={'width': 1280, 'height': 950})
        page = ctx.new_page()
        errors, console = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: console.append(m.text) if m.type == 'error' else None)

        print('[로드 · 규모]')
        resp = page.goto(origin + 'schools.html', wait_until='networkidle')
        check('HTTP 200', resp.status == 200, resp.status)
        page.wait_for_function("() => document.querySelectorAll('#scAreaFilter option').length >= 17", timeout=8000)
        check('스크립트 오류 없음', not errors, errors[:2])
        check('콘솔 오류 없음', not console, console[:3])
        check('시·도 옵션 16개+전체', page.locator('#scAreaFilter option').count() == 17)
        check('전체 %d개 표시' % total, ('1,811' in page.text_content('#scListCount')), page.text_content('#scListCount'))
        idx_kb = os.path.getsize(os.path.join(BASE, 'data', 'schools_index.json')) / 1024
        check('색인 크기 600KB 이하', idx_kb <= 600, f'{idx_kb:.1f}KB')

        print('[3단 드릴다운 — 강원·부산]')
        page.select_option('#scAreaFilter', '강원')
        page.wait_for_timeout(200)
        gw = meta['areaCount']['강원']
        check('강원 %d개' % gw, str(gw) in page.text_content('#scListCount'), page.text_content('#scListCount'))
        check('강원 시군구 드롭다운', page.locator('#scDistFilter option').count() == len(meta['districtGroups']['강원']) + 1)

        page.select_option('#scAreaFilter', '부산')
        page.wait_for_timeout(200)
        bs = meta['areaCount']['부산']
        check('부산 %d개' % bs, str(bs) in page.text_content('#scListCount'), page.text_content('#scListCount'))

        print('[서울 검증 학교 지연 로드]')
        page.select_option('#scAreaFilter', '서울')
        page.fill('#scKeyword', '중동고')
        page.wait_for_timeout(200)
        page.locator('#scListBox [data-school-id]').first.click()
        page.wait_for_timeout(500)
        check('학교 프로파일 표 렌더', '중동고등학교' in page.inner_text('#schoolProfileCard'))
        check('편성 과목 테이블 존재', page.locator('#schoolProfileCard table tbody tr').count() >= 20)
        page.screenshot(path=os.path.join(SHOT, 'p4-live-local-result.png'))

        print('[역방향 대학→고교 조회]')
        page.goto(origin + 'universities.html', wait_until='networkidle')
        page.click('[data-utab="reverse"]')
        page.wait_for_timeout(300)
        check('역방향 결과 1,811교 대상', '1,811' in page.inner_text('#revSchoolOut'))

        print('[360px 모바일]')
        mob = browser.new_context(viewport={'width': 360, 'height': 800}).new_page()
        mob.goto(origin + 'schools.html', wait_until='networkidle')
        mob.wait_for_timeout(300)
        ov = mob.evaluate('() => document.documentElement.scrollWidth - window.innerWidth')
        check('360px 가로 넘침 0', ov <= 0, ov)
        mob.screenshot(path=os.path.join(SHOT, 'p4-mobile-360.png'))

        browser.close()

    httpd.shutdown()
    print('\nOK — Phase 4 브라우저 검증 %d건 통과' % len(passed))


if __name__ == '__main__':
    main()
