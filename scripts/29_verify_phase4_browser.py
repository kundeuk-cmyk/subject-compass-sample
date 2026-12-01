"""Phase 4 실제 브라우저 검증 — 로컬 http.server + Playwright(Chromium)

확인 항목
  · 전국 1,811개교 색인 로딩 · 첫 묶음 60개 + '더 보기'
  · 3단 드릴다운(시·도 16 → 시군구 → 유형)과 비수도권(강원·부산) 실조회
  · 학교 선택 시 시도별 상세 지연 로드(과목·학점·학생 수)와 매칭 결과
  · 역방향(대학→고교) 전국 조회
  · 360px 모바일 넘침 0 · 콘솔/페이지 오류 0
  · 스크린샷: build/shots/p4-live-local-result.png, build/shots/p4-mobile-360.png

실행:
  LD_LIBRARY_PATH=/workspace/tmp/sysroot/usr/lib/x86_64-linux-gnu python3 scripts/29_verify_phase4_browser.py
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
    meta = json.load(open(os.path.join(BASE, 'data', 'schools_index.json'), encoding='utf-8'))['meta']
    total = meta['total']
    areas = meta['areaOrder']
    httpd, port = serve()
    origin = 'http://127.0.0.1:%d/' % port
    print('serve', origin, '· 학교', total)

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
        page.wait_for_function('() => window.Data && Data.matchIndexLoaded === true', timeout=8000)
        check('스크립트 오류 없음', not errors, errors[:2])
        check('콘솔 오류 없음', not console, console[:3])
        check('시·도 버튼 %d개(전국 + 16)' % (len(areas) + 1), page.locator('[data-area]').count() == len(areas) + 1,
              page.locator('[data-area]').count())
        check('전체 %d개 표시' % total, ('%d개 학교' % total) in page.text_content('#listCount'),
              page.text_content('#listCount'))
        check('첫 묶음 60개', page.locator('#schoolList .school-item').count() == 60,
              page.locator('#schoolList .school-item').count())
        first_paint = page.evaluate("() => performance.getEntriesByType('resource')"
                                    ".filter(function(e){return e.name.indexOf('schools_index.json')>=0})"
                                    ".map(function(e){return Math.round(e.transferSize/1024)})[0]")
        check('색인 전송 크기 600KB 이하', first_paint is not None and first_paint <= 600, first_paint)

        print('[3단 드릴다운 — 강원]')
        page.click('[data-area="강원"]')
        page.wait_for_timeout(200)
        gw = meta['areaCount']['강원']
        check('강원 %d개' % gw, page.evaluate("() => Data.schoolsFiltered().length") == gw,
              page.evaluate("() => Data.schoolsFiltered().length"))
        pills = page.locator('#districtRow .pill')
        check('강원 시군구 %d개 + 전체' % len(meta['districtGroups']['강원']),
              pills.count() == len(meta['districtGroups']['강원']) + 1, pills.count())
        page.click('#districtRow .pill:has-text("춘천시")')
        page.wait_for_timeout(200)
        chuncheon = page.evaluate("() => Data.schoolsFiltered().length")
        check('춘천시 결과 있음', chuncheon > 0, chuncheon)
        check('춘천시 결과가 모두 강원 춘천시', page.evaluate(
            "() => Data.schoolsFiltered().every(function (s) { return s.area === '강원' && s.district === '춘천시'; })"))
        page.click('#kindRow [data-kind="일반고"]')
        page.wait_for_timeout(150)
        check('유형 필터(일반고) 적용', page.evaluate(
            "() => Data.schoolsFiltered().every(function (s) { return s.kind === '일반고'; })"))
        page.click('#kindRow [data-kind="all"]')
        page.wait_for_timeout(100)

        print('[비수도권 학교 실조회 — 강원 춘천]')
        sid = page.evaluate("() => { var l = Data.schoolsFiltered();"
                            " var v = l.filter(function (s) { return s.dataStatus === 'verified' && s.subjCount > 20; })[0] || l[0];"
                            " return v.id; }")
        page.evaluate("(id) => App.selectSchool(id)", sid)
        page.wait_for_function('() => { var s = App.currentSchool(); return s && (s._detail || s._uploaded); }', timeout=8000)
        name = page.evaluate("() => App.currentSchool().name")
        nsub = page.evaluate("() => (App.currentSchool().subjects || []).length")
        check('상세 지연 로드 완료', page.evaluate("() => !!App.currentSchool()._detail"))
        check('과목 %d개 로드' % nsub, nsub > 10, nsub)
        page.select_option('#uniSelect', label='강원대학교 (78)')
        page.wait_for_timeout(250)
        page.select_option('#unitSelect', index=2)
        page.wait_for_timeout(400)
        res = page.locator('#resultBody').inner_text()
        print('   결과 미리보기:', res[:120].replace('\n', ' | '))
        check('결과 렌더 — 학교명 포함', name.replace(' ', '') in res.replace(' ', ''), name)
        check('결과에 NaN 없음', 'NaN' not in res)
        check('과목 판정 표 렌더', page.locator('#resultBody table').count() >= 1,
              page.locator('#resultBody table').count())
        check('매칭 요약에 핵심·권장 표기', ('핵심' in res and ('권장' in res or '미개설' in res)), res[:80])
        check('결과에 금지 어휘 없음', not any(w in res for w in ('유불리', '합격 가능', '합격 예측')),
              [w for w in ('유불리', '합격 가능', '합격 예측') if w in res])
        page.click('#viewTabs [data-view="plan"]')
        page.wait_for_timeout(350)
        plan = page.locator('#planCard').inner_text()
        check('수강 설계 탭 렌더', '학기' in plan and len(plan) > 40, plan[:40].replace('\n', ' '))
        page.click('#viewTabs [data-view="result"]')
        page.wait_for_timeout(250)

        print('[공유 URL 복원]')
        url = page.evaluate('() => location.href')
        page2 = ctx.new_page()
        page2.goto(url, wait_until='networkidle')
        page2.wait_for_function('() => { var s = App.currentSchool(); return s && (s._detail || s._uploaded); }', timeout=8000)
        check('URL로 학교·결과 복원', page2.evaluate("() => App.currentSchool().name") == name,
              page2.evaluate("() => App.currentSchool().name"))
        page2.close()

        print('[역방향 — 전국]')
        page.click('[data-mode-tab="reverse"]')
        page.wait_for_timeout(200)
        check('역방향 지역 버튼 %d개' % (len(areas) + 1), page.locator('[data-rev-area]').count() == len(areas) + 1,
              page.locator('[data-rev-area]').count())
        page.click('#btnAddTarget')
        page.wait_for_timeout(400)
        rev = page.locator('#resultBody').inner_text()
        check('역방향 순위 목록 렌더', page.locator('.rev-card').count() > 0, page.locator('.rev-card').count())
        check('역방향 전국 대상 수 표기', '대상 학교' in rev, rev[:60])
        page.click('[data-rev-area="부산"]')
        page.wait_for_timeout(300)
        busan_cards = page.locator('.rev-card').count()
        check('부산 역방향 결과 있음', busan_cards > 0, busan_cards)
        page.screenshot(path=os.path.join(SHOT, 'p4-reverse-busan.png'))
        page.click('[data-mode-tab="school"]')
        page.wait_for_timeout(200)

        print('[비수도권 결과 스크린샷]')
        page.click('#btnCompareClear')
        page.wait_for_timeout(150)
        page.click('[data-area="부산"]')
        page.wait_for_timeout(200)
        page.click('#districtRow .pill:has-text("금정구")')
        page.wait_for_timeout(200)
        sid2 = page.evaluate("() => { var l = Data.schoolsFiltered();"
                             " var v = l.filter(function (s) { return s.dataStatus === 'verified' && s.subjCount > 20; })[0] || l[0];"
                             " return v.id; }")
        page.evaluate("(id) => App.selectSchool(id)", sid2)
        page.wait_for_timeout(1200)
        page.select_option('#uniSelect', label='부산대학교 (29)')
        page.wait_for_timeout(250)
        page.select_option('#unitSelect', index=2)
        page.wait_for_timeout(600)
        page.screenshot(path=os.path.join(SHOT, 'p4-live-local-result.png'), full_page=False)
        check('데스크톱 렌더 오류 없음', not errors, errors[:2])

        print('[360px 모바일]')
        m = browser.new_context(viewport={'width': 360, 'height': 780}, is_mobile=True, has_touch=True)
        mp = m.new_page()
        merr, mcon = [], []
        mp.on('pageerror', lambda e: merr.append(str(e)))
        mp.on('console', lambda msg: mcon.append(msg.text) if msg.type == 'error' else None)
        mp.goto(origin, wait_until='networkidle')
        mp.wait_for_function('() => window.Data && Data.matchIndexLoaded === true', timeout=8000)
        mp.wait_for_timeout(300)
        overflow = mp.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check('360px 가로 넘침 없음', overflow <= 1, overflow)
        mp.click('[data-area="부산"]')
        mp.wait_for_timeout(250)
        overflow2 = mp.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check('360px 시·도 필터 후 넘침 없음', overflow2 <= 1, overflow2)
        check('360px 시군구 스크롤 영역', mp.evaluate(
            "() => { var e = document.getElementById('districtRow');"
            " return e.className.indexOf('filter-row-scroll') !== -1 && e.clientHeight <= 116; }"))
        mp.click('#districtRow .pill:has-text("금정구")')
        mp.wait_for_timeout(200)
        mp.evaluate("() => { var el = document.getElementById('match'); if (el && el.scrollIntoView) el.scrollIntoView({block:'start'}); }")
        mp.wait_for_timeout(250)
        mp.screenshot(path=os.path.join(SHOT, 'p4-mobile-360.png'))
        sid3 = mp.evaluate("() => { var l = Data.schoolsFiltered();"
                           " var v = l.filter(function (s) { return s.dataStatus === 'verified' && s.subjCount > 20; })[0] || l[0];"
                           " return v.id; }")
        mp.evaluate("(id) => App.selectSchool(id)", sid3)
        mp.wait_for_timeout(1200)
        mp.wait_for_timeout(200)
        check('360px 페이지 오류 없음', not merr, merr[:2])
        check('360px 콘솔 오류 없음', not mcon, mcon[:3])

        check('마지막까지 JS 오류 없음', not errors, errors[:2])
        browser.close()
    httpd.shutdown()
    print('\nOK — Phase 4 브라우저 검증 %d건 통과' % len(passed))
    print('스크린샷:', SHOT)


if __name__ == '__main__':
    main()
