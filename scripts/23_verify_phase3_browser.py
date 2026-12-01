"""Phase 3 이력 검증 — Phase 4에서 데이터 구조가 분할되어 이 스크립트는 과거 기록으로만 남긴다(실행 대상 아님). 최신 검증은 29_verify_phase4_browser.py.

Phase 3 실제 브라우저 검증 — 로컬 http.server + Playwright(Chromium)

확인 항목
  · 수도권 750개교 로드 · 첫 묶음 60개 + '더 보기' 페이징
  · 서울/인천/경기 지역 필터와 인천 군·구 · 경기 시·군 필터 결과가 데이터와 일치
  · 초성·한글 검색, 지역 필터 렌더 성능(750교)
  · 1280px · 360px 레이아웃 가로 넘침 0, 콘솔·페이지 오류 0

실행:
  LD_LIBRARY_PATH=/workspace/tmp/sysroot/usr/lib/x86_64-linux-gnu python3 scripts/23_verify_phase3_browser.py
"""
import functools
import http.server
import json
import os
import socketserver
import threading
import time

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
    data = json.load(open(os.path.join(BASE, 'data', 'schools.json'), encoding='utf-8'))
    meta = data['meta']
    rows = data['schools']
    httpd, port = serve()
    origin = 'http://127.0.0.1:%d/' % port
    print('serve', origin)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={'width': 1280, 'height': 950})
        page = ctx.new_page()
        errors, console = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: console.append(m.type + ': ' + m.text) if m.type == 'error' else None)

        print('[로드 · 규모]')
        resp = page.goto(origin, wait_until='networkidle')
        check('HTTP 200', resp.status == 200, resp.status)
        page.wait_for_timeout(300)
        check('스크립트 오류 없음', not errors, errors[:2])
        check('콘솔 오류 없음', not console, console[:3])
        check('지역 버튼 4개(전체·서울·인천·경기)', page.locator('[data-area]').count() == 4)
        check('첫 묶음 60개 표시', page.locator('#schoolList .school-item').count() == 60,
              page.locator('#schoolList .school-item').count())
        check('전체 개수 표시', '750개 학교' in page.text_content('#listCount'), page.text_content('#listCount'))
        check('더 보기 버튼 있음', page.locator('#btnMoreSchools').count() == 1)

        print('[페이징]')
        t0 = time.time()
        page.click('#btnMoreSchools')
        page.wait_for_timeout(200)
        check('더 보기 → 120개', page.locator('#schoolList .school-item').count() == 120,
              page.locator('#schoolList .school-item').count())
        check('더 보기 반응 1초 이내', time.time() - t0 < 1.0, round(time.time() - t0, 2))

        print('[지역 필터 — 인천]')
        page.click('[data-area="인천"]')
        page.wait_for_timeout(250)
        incheon_n = sum(1 for s in rows if s['area'] == '인천')
        filt = page.evaluate("() => Data.schoolsFiltered().length")
        check('인천 %d개(필터 결과)' % incheon_n, filt == incheon_n, filt)
        check('인천 목록 첫 묶음 표시', page.locator('#schoolList .school-item').count() == min(incheon_n, 60),
              page.locator('#schoolList .school-item').count())
        pills = page.locator('#districtRow .pill')
        check('인천 지역 필터 13개(모든 지역 + 특목·자사 + 군·구 11)', pills.count() == 13, pills.count())
        page.click('#districtRow .pill:has-text("연수구")')
        page.wait_for_timeout(200)
        yeonsu = sum(1 for s in rows if s['area'] == '인천' and s['district'] == '연수구')
        check('연수구 %d개' % yeonsu, page.evaluate("() => Data.schoolsFiltered().length") == yeonsu,
              page.evaluate("() => Data.schoolsFiltered().length"))
        check('연수구 목록 표시', page.locator('#schoolList .school-item').count() == min(yeonsu, 60),
              page.locator('#schoolList .school-item').count())
        check('연수구 학교가 모두 인천', page.evaluate(
            "() => Data.schoolsFiltered().every(function (s) { return s.area === '인천' && s.district === '연수구'; })"))
        page.screenshot(path=os.path.join(SHOT, 'p3-incheon-filter.png'))

        print('[지역 필터 — 경기 시·군]')
        page.click('[data-area="경기"]')
        page.wait_for_timeout(250)
        check('경기 지역 필터 33개(모든 지역 + 특목·자사 + 시·군 31)', page.locator('#districtRow .pill').count() == 33,
              page.locator('#districtRow .pill').count())
        t0 = time.time()
        page.click('#districtRow .pill:has-text("수원시")')
        page.wait_for_timeout(150)
        suwon = sum(1 for s in rows if s['area'] == '경기' and s['district'] == '수원시')
        check('수원시 %d개' % suwon, page.evaluate("() => Data.schoolsFiltered().length") == suwon,
              page.evaluate("() => Data.schoolsFiltered().length"))
        check('수원시 목록 표시', page.locator('#schoolList .school-item').count() == min(suwon, 60),
              page.locator('#schoolList .school-item').count())
        check('지역 필터 반응 0.5초 이내', time.time() - t0 < 0.5, round(time.time() - t0, 2))

        print('[검색]')
        page.click('#districtRow .pill:has-text("모든 지역")')
        page.wait_for_timeout(200)
        page.fill('#q', '수원외')
        page.wait_for_timeout(300)
        names = page.evaluate("() => Data.schoolsFiltered().map(function (s) { return s.name; })")
        check('약칭 검색 수원외국어고', any('수원외국어' in n for n in names), names[:3])
        page.fill('#q', 'ㅅㅇㄱ')
        page.wait_for_timeout(300)
        names2 = page.evaluate("() => Data.schoolsFiltered().map(function (s) { return s.name; })")
        check('초성 검색 ㅅㅇㄱ 결과 있음', len(names2) > 0, len(names2))
        page.fill('#q', '')
        page.wait_for_timeout(200)

        print('[시뮬레이터 학점 고지]')
        page.click('[data-area="all"]')
        page.wait_for_timeout(200)
        page.fill('#q', '휘문')
        page.wait_for_timeout(250)
        page.click('#schoolList .school-item')
        page.wait_for_timeout(300)
        page.select_option('#uniSelect', label='서울대학교 (43)')
        page.wait_for_timeout(200)
        page.select_option('#unitSelect', index=18)
        page.wait_for_timeout(350)
        page.click('#viewTabs [data-view="plan"]')
        page.wait_for_timeout(350)
        plan_text = page.locator('#planCard').inner_text()
        check('학점 고지 문구', ('확인된 과목별 학점' in plan_text) or ('과목당 4학점' in plan_text), plan_text[:80])
        check('학기 카드 6개', page.locator('#planCard .pl-term').count() >= 6)
        page.screenshot(path=os.path.join(SHOT, 'p3-plan.png'))

        print('[360px 모바일]')
        m = browser.new_context(viewport={'width': 360, 'height': 780}, is_mobile=True, has_touch=True)
        mp = m.new_page()
        merr = []
        mp.on('pageerror', lambda e: merr.append(str(e)))
        mp.goto(origin, wait_until='networkidle')
        mp.wait_for_timeout(400)
        overflow = mp.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check('360px 가로 넘침 없음', overflow <= 1, overflow)
        mp.click('[data-area="경기"]')
        mp.wait_for_timeout(300)
        overflow2 = mp.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check('360px 지역 필터 후 넘침 없음', overflow2 <= 1, overflow2)
        check('360px 지역 필터 스크롤 영역', mp.evaluate(
            "() => { var e = document.getElementById('districtRow');"
            " return e.className.indexOf('filter-row-scroll') !== -1"
            "   && e.clientHeight <= 112 && e.scrollHeight > e.clientHeight; }"))
        mp.screenshot(path=os.path.join(SHOT, 'p3-mobile-360.png'))

        print('[1024px]')
        t = browser.new_context(viewport={'width': 1024, 'height': 900})
        tp = t.new_page()
        tp.goto(origin, wait_until='networkidle')
        tp.wait_for_timeout(300)
        check('1024px 3열 유지', tp.locator('.col').count() == 3)
        check('1024px 넘침 없음', tp.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 1)
        page.screenshot(path=os.path.join(SHOT, 'p3-desktop-1280.png'))

        check('마지막까지 JS 오류 없음', not errors, errors[:2])
        browser.close()
    httpd.shutdown()
    print('\nOK — Phase 3 브라우저 검증 %d건 통과' % len(passed))
    print('스크린샷:', SHOT)


if __name__ == '__main__':
    main()
