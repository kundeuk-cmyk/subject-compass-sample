"""Phase 1-B 실제 브라우저 검증 — 로컬 http.server + Playwright(Chromium).
E1 비교함 · E2 역방향 · E3 공유 URL/인쇄 · U1 툴팁 · U2 원문 링크 · 360/768 레이아웃을 실제 DOM 에서 확인한다.
"""
import functools
import http.server
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
SHOT = os.path.join(BASE, 'build', 'shots')
os.makedirs(SHOT, exist_ok=True)

passed = []


def check(label, cond, extra=''):
    status = '✓' if cond else '✗'
    print('  %s %s%s' % (status, label, (' — ' + str(extra)) if extra else ''))
    passed.append(bool(cond))
    assert cond, label


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Handler, directory=BASE)
    httpd = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    httpd.daemon_threads = True
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, httpd.server_address[1]


def main():
    httpd, port = serve()
    origin = 'http://127.0.0.1:%d/' % port
    print('serve', origin)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={'width': 1440, 'height': 1000})
        page = ctx.new_page()
        errors, console = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: console.append(m.type + ': ' + m.text) if m.type == 'error' else None)

        print('[로드]')
        resp = page.goto(origin, wait_until='networkidle')
        check('HTTP 200', resp.status == 200, resp.status)
        check('스크립트 오류 없음', not errors, errors)
        check('콘솔 오류 없음', not console, console[:3])
        import json as _json
        _sd = _json.load(open(os.path.join(BASE, 'data', 'schools.json')))
        _total = _sd['meta']['total']
        _shown = page.locator('#schoolList .school-item').count()
        check('학교 %d개 중 첫 묶음 표시' % _total, _shown == min(_total, 60), _shown)
        _dist = page.locator('#districtRow .pill').count()
        check('지역 필터(서울 25 + 인천 군·구 11 + 경기 31 + 특목·자사)', _dist >= 60, _dist)
        check('대학 206개 옵션', page.locator('#uniSelect option').count() == 207,
              page.locator('#uniSelect option').count())

        print('[역방향 빈 상태]')
        page.click('[data-mode-tab="reverse"]')
        page.wait_for_timeout(250)
        check('모집단위 없을 때 안내', '희망 모집단위를 먼저 담아 주세요' in page.locator('#resultBody').inner_text())
        page.click('[data-mode-tab="school"]')
        page.wait_for_timeout(200)

        print('[U1 툴팁]')
        page.click('.term[data-term="권장과목 미지정"]')
        page.wait_for_timeout(150)
        check('툴팁 열림', page.locator('#termPop').is_visible())
        check('툴팁 문구', '권장과목' in page.locator('#termPop').inner_text())
        box = page.locator('#termPop').bounding_box()
        check('툴팁이 화면 안에 위치', box['x'] >= 0 and box['x'] + box['width'] <= 1440)
        page.keyboard.press('Escape')
        page.wait_for_timeout(100)
        check('Esc로 닫힘', page.locator('#termPop').is_hidden())

        print('[E1 단일 → 비교]')
        page.fill('#q', '휘문')
        page.wait_for_timeout(250)
        page.click('#schoolList .school-item')
        page.fill('#uniSearch', '서울대')
        page.wait_for_timeout(250)
        page.select_option('#uniSelect', label='서울대학교 (43)')
        page.wait_for_timeout(150)
        page.select_option('#unitSelect', index=19)  # 컴퓨터공학부
        page.wait_for_timeout(250)
        check('단일 결과 렌더', page.locator('#resultBody .res-title').count() > 0)
        check('핵심과목 표', '핵심과목' in page.locator('#resultBody').inner_text())
        check('학교알리미 원문 버튼', page.locator('#resultBody a[href*="SHL_IDF_CD="]').count() >= 1)
        check('인쇄 버튼', page.locator('#resultBody [data-print]').count() == 1)
        page.screenshot(path=os.path.join(SHOT, '1-single.png'), full_page=False)

        page.click('#btnAddTarget')  # 같은 모집단위는 중복 → 토스트
        page.wait_for_timeout(150)
        check('중복 추가 차단', page.locator('#compareCount').inner_text() == '1',
              page.locator('#compareCount').inner_text())

        page.fill('#uniSearch', '경희대')
        page.wait_for_timeout(250)
        page.select_option('#uniSelect', label='경희대학교 (20)')
        page.wait_for_timeout(120)
        page.select_option('#unitSelect', index=1)
        page.click('#btnAddTarget')
        page.wait_for_timeout(200)
        check('비교 목록 2개', page.locator('#compareCount').inner_text() == '2')
        check('비교 화면 전환', '지원처별 충족률' in page.locator('#resultBody').inner_text())
        check('공통 핵심 표', '공통 핵심 과목' in page.locator('#resultBody').inner_text())
        check('매트릭스 표', page.locator('#resultBody table.matrix').count() >= 1)
        check('모집단위별 이수 조건 표', '모집단위별 이수 조건' in page.locator('#resultBody').inner_text())

        page.fill('#uniSearch', '광운대')
        page.wait_for_timeout(250)
        page.select_option('#uniSelect', label='광운대학교 (14)')
        page.wait_for_timeout(120)
        page.select_option('#unitSelect', index=1)
        page.click('#btnAddTarget')
        page.wait_for_timeout(200)
        check('비교 목록 3개', page.locator('#compareCount').inner_text() == '3')
        check('매트릭스 열 3개', page.locator('#resultBody table.matrix').first.locator('th.mx-th').count() == 3,
              page.locator('#resultBody table.matrix').first.locator('th.mx-th').count())
        page.screenshot(path=os.path.join(SHOT, '2-compare.png'), full_page=False)

        print('[E3 공유 URL]')
        url = page.url
        check('URL에 학교·모집단위 반영', 's=' in url and 'u=' in url, url[-90:])
        check('URL 200자 이내', len(url) <= 200, len(url))
        ctx2 = browser.new_context(viewport={'width': 1440, 'height': 1000})
        p2 = ctx2.new_page()
        p2.goto(url, wait_until='networkidle')
        p2.wait_for_timeout(300)
        check('시크릿 창에서 동일 상태 복원', p2.locator('#compareCount').inner_text() == '3',
              p2.locator('#compareCount').inner_text())
        check('복원된 비교 화면', '지원처별 충족률' in p2.locator('#resultBody').inner_text())
        check('복원된 학교 선택', '휘문고등학교' in p2.locator('#resultBody').inner_text())
        ctx2.close()

        bad = origin + '?s=00000000-0000-0000-0000-000000000000&u=UXXXX-9,&m=reverse'
        p3 = ctx.new_page()
        p3.goto(bad, wait_until='networkidle')
        p3.wait_for_timeout(300)
        check('잘못된 파라미터에도 오류 화면 없음', p3.locator('body').is_visible())
        check('잘못된 파라미터 안내 토스트', '불러오지 못했습니다' in p3.locator('#toast').inner_text(),
              p3.locator('#toast').inner_text())
        p3.close()

        print('[E2 역방향]')
        page.click('[data-mode-tab="reverse"]')
        page.wait_for_timeout(300)
        check('역방향 모드 전환', page.locator('#reverseBar').is_visible())
        check('학교 목록 열 숨김', not page.locator('.col-school').is_visible())
        check('역방향 카드 표시', page.locator('.rev-card').count() >= 10, page.locator('.rev-card').count())
        check('정렬 기준 문장', '핵심 충족 수 → 권장 충족 수' in page.locator('#resultBody').inner_text())
        page.click('[data-rev-area="경기"]')
        page.wait_for_timeout(250)
        check('지역 필터 적용', '경기' in page.locator('#resultBody').inner_text())
        check('URL에 모드 반영', 'm=reverse' in page.url and 'a=' in page.url, page.url[-70:])
        page.screenshot(path=os.path.join(SHOT, '3-reverse.png'), full_page=False)

        page.click('#revManual')
        page.wait_for_timeout(250)
        check('직접 확인 필요 포함', 'man-fold' in page.locator('#resultBody').inner_html())
        page.click('[data-rev-area="all"]')
        page.wait_for_timeout(200)

        page.locator('.rev-card [data-pick-school]').first.click()
        page.wait_for_timeout(400)
        check('카드 → 학교 모드 복귀', page.locator('#reverseBar').is_hidden())
        check('선택 학교로 결과 갱신', page.locator('#resultBody .res-title, #resultBody .res-head').count() > 0)

        print('[인쇄 레이아웃]')
        page.click('[data-mode-tab="school"]')
        page.wait_for_timeout(200)
        page.emulate_media(media='print')
        page.wait_for_timeout(200)
        print_hidden = page.evaluate("""() => {
          const g = (s) => { const el = document.querySelector(s); return el ? getComputedStyle(el).display : 'none'; };
          return {topbar: g('.topbar'), hero: g('.hero'), school: g('.col-school'), uni: g('.col-uni'),
                  foot: g('.res-foot'), report: g('.report-head'), printonly: g('.rh-title'),
                  body: g('#resultBody')};
        }""")
        check('인쇄 시 상단·필터 숨김', print_hidden['topbar'] == 'none' and print_hidden['school'] == 'none' and print_hidden['uni'] == 'none', print_hidden)
        check('인쇄 시 버튼 숨김', print_hidden['foot'] == 'none')
        check('인쇄 시 리포트 머리말 표시', print_hidden['report'] != 'none' and print_hidden['printonly'] != 'none')
        page.emulate_media(media='screen')

        print('[모바일 360px]')
        m = browser.new_context(viewport={'width': 360, 'height': 780}, is_mobile=True, has_touch=True)
        mp = m.new_page()
        mp.goto(url, wait_until='networkidle')
        mp.wait_for_timeout(400)
        overflow = mp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        check('360px 가로 넘침 없음', overflow <= 1, overflow)
        check('모바일 비교 화면 표시', '지원처별 충족률' in mp.locator('#resultBody').inner_text())
        mp.screenshot(path=os.path.join(SHOT, '4-mobile360.png'), full_page=False)
        mp.click('[data-mode-tab="reverse"]')
        mp.wait_for_timeout(300)
        overflow2 = mp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        check('360px 역방향 넘침 없음', overflow2 <= 1, overflow2)
        mp.screenshot(path=os.path.join(SHOT, '5-mobile-reverse.png'), full_page=False)
        m.close()

        print('[768px 태블릿]')
        t = browser.new_context(viewport={'width': 768, 'height': 900})
        tp = t.new_page()
        tp.goto(origin, wait_until='networkidle')
        tp.wait_for_timeout(300)
        ov3 = tp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        check('768px 가로 넘침 없음', ov3 <= 1, ov3)
        t.close()

        check('실행 중 JS 오류 없음', not errors, errors)
        browser.close()

    httpd.shutdown()
    print('\nOK — 브라우저 검증 %d/%d 통과' % (sum(passed), len(passed)))
    print('스크린샷:', SHOT)


if __name__ == '__main__':
    try:
        main()
    except AssertionError as e:
        print('FAILED:', e)
        sys.exit(1)
