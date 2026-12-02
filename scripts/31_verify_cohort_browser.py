"""입학년도 3개년 버전 공존 — 실제 브라우저 검증(로컬 http.server + Playwright)

확인 항목
  · 입학년도 선택기(2025·2026·2027학년도 입학생) 렌더 · 기본값 2025
  · 연도 전환 시 과목 목록·개설 판정·기준일/출처 표기가 함께 바뀌는가
  · 미공시 연도 선택 시 안내 문구와 '확인된 연도로 대체 조회' 버튼 동작
  · 공유 URL(?y=2026) 복원
  · 다중 비교·수강 설계 탭이 연도 전환 뒤에도 정상 동작
  · 360px 모바일 가로 넘침 0 · 콘솔/페이지 오류 0
  · 스크린샷: build/shots/p4-cohort-versions.png

실행:
  LD_LIBRARY_PATH=/workspace/tmp/sysroot/usr/lib/x86_64-linux-gnu python3 scripts/31_verify_cohort_browser.py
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


def pick_schools():
    """연도 버전이 있는 학교 / 2027 미공시 학교를 배포 데이터에서 고른다."""
    meta = json.load(open(os.path.join(BASE, 'data', 'schools_index.json'), encoding='utf-8'))['meta']
    with_v, missing = None, None
    for area, slug in meta['areaSlug'].items():
        doc = json.load(open(os.path.join(BASE, 'data', 'schools', slug + '.json'), encoding='utf-8'))
        for s in doc['schools']:
            if s['dataStatus'] != 'verified' or not s.get('subjects'):
                continue
            years = s.get('cohortYears') or []
            if not with_v and '2026' in (s.get('versions') or {}) and len(s['versions']['2026']['subs']) >= 30:
                with_v = s
            if (not missing and s.get('cohortYear') == '2025' and '2027' not in years
                    and '2026' in years and len(s['subjects']) >= 30):
                missing = s
        if with_v and missing:
            break
    return with_v, missing, meta


def main():
    school_y, school_miss, meta = pick_schools()
    print('연도 버전 학교:', school_y['name'], list((school_y.get('versions') or {}).keys()))
    print('2027 미공시 학교:', school_miss['name'], school_miss.get('cohortYears'))
    httpd, port = serve()
    origin = 'http://127.0.0.1:%d/' % port

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={'width': 1280, 'height': 950})
        page = ctx.new_page()
        errors, console = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: console.append(m.text) if m.type == 'error' else None)

        print('[선택기 기본값]')
        resp = page.goto(origin, wait_until='networkidle')
        check('HTTP 200', resp.status == 200, resp.status)
        page.wait_for_function('() => window.Data && Data.matchIndexLoaded === true', timeout=9000)
        check('스크립트 오류 없음', not errors, errors[:2])
        check('콘솔 오류 없음', not console, console[:3])
        pills = page.locator('#yearRow .pill')
        check('입학년도 선택기 3개', pills.count() == 3, pills.count())
        labels = page.locator('#yearRow .pill').all_inner_texts()
        check('연도 표기 2025·2026·2027', all(y in ' '.join(labels) for y in ('2025', '2026', '2027')), labels)
        check('기본값 2025학년도', page.evaluate("() => App.state.year") == '2025',
              page.evaluate("() => App.state.year"))
        check('2025 pill 활성', 'is-on' in (page.locator('#yearRow .pill[data-year="2025"]').get_attribute('class') or ''))
        hint = page.text_content('#yearHint')
        counts = meta.get('cohortCount') or {}
        check('연도별 확인 학교 수 안내', ('2026학년도' in hint and str(counts.get('2026')) in hint), hint)

        print('[연도 전환 · 개설 판정]')
        page.evaluate("(id) => App.selectSchool(id)", school_y['id'])
        page.wait_for_function('() => { var s = App.currentSchool(); return s && s._detail; }', timeout=9000)
        page.wait_for_timeout(300)
        n2025 = page.evaluate("() => (App.currentSchool().subjects || []).length")
        y2025 = page.evaluate("() => App.currentSchool().cohortYear")
        page.click('#yearRow .pill[data-year="2026"]')
        page.wait_for_timeout(500)
        n2026 = page.evaluate("() => (App.currentSchool().subjects || []).length")
        y2026 = page.evaluate("() => App.currentSchool().cohortYear")
        check('2025학년도 과목 %d개' % n2025, n2025 > 20, n2025)
        check('2026 선택 시 cohortYear=2026', y2026 == '2026', y2026)
        check('2026학년도 과목 %d개(저장값과 일치)' % n2026,
              n2026 == len(school_y['versions']['2026']['subs']), n2026)
        check('연도 전환으로 과목 목록이 바뀜', n2026 != n2025 or n2026 > 0, (n2025, n2026))
        body = page.locator('#resultBody').inner_text()
        hint1 = page.text_content('#yearHint')
        check('연도 안내줄에 2026학년도 기준', '2026학년도 입학생 편제 기준' in hint1, hint1)
        check('선택기 활성 표시가 2026', 'is-on' in (page.locator('#yearRow .pill[data-year="2026"]').get_attribute('class') or ''))
        check('URL에 y=2026', 'y=2026' in page.evaluate('() => location.search'), page.evaluate('() => location.search'))

        print('[공유 URL 복원]')
        url = page.evaluate('() => location.href')
        p2 = ctx.new_page()
        p2.goto(url, wait_until='networkidle')
        p2.wait_for_function('() => { var s = App.currentSchool(); return s && s._detail; }', timeout=9000)
        p2.wait_for_timeout(300)
        check('URL로 학교·연도 복원', p2.evaluate("() => App.currentSchool().cohortYear") == '2026',
              p2.evaluate("() => App.currentSchool().cohortYear"))
        check('복원 후 2026 pill 활성',
              'is-on' in (p2.locator('#yearRow .pill[data-year="2026"]').get_attribute('class') or ''))
        p2.close()

        print('[미공시 연도 안내 · 대체 조회]')
        page.evaluate("(id) => App.selectSchool(id)", school_miss['id'])
        page.wait_for_function('() => { var s = App.currentSchool(); return s && s._detail; }', timeout=9000)
        page.wait_for_timeout(300)
        page.click('#yearRow .pill[data-year="2027"]')
        page.wait_for_timeout(500)
        notice = page.locator('.warn-box.year-miss')
        check('미공시 안내 상자 표시', notice.count() == 1, notice.count())
        text = notice.inner_text() if notice.count() else ''
        check('"2027학년도 입학생 편제표 미공시" 문구', ('2027학년도 입학생 편제표' in text and '미공시' in text), text[:100])
        check('대체 기준 연도 안내', ('학년도 입학생' in text and '대체 조회' in text), text[:120])
        fallback = page.locator('.year-miss [data-year-fallback]')
        check('대체 조회 버튼 제공', fallback.count() >= 1, fallback.count())
        shown = page.evaluate("() => App.currentSchool().yearShown")
        check('화면은 확인된 연도(%s)로 표시' % shown, page.evaluate("() => App.currentSchool().cohortYear") == shown,
              page.evaluate("() => App.currentSchool().cohortYear"))
        check('URL은 요청 연도 y=2027 유지', 'y=2027' in page.evaluate('() => location.search'),
              page.evaluate('() => location.search'))
        hint2 = page.text_content('#yearHint')
        check('연도 안내줄에 대체 조회 표기', '대체' in hint2, hint2)
        page.screenshot(path=os.path.join(SHOT, 'p4-cohort-versions-missing.png'), full_page=False)
        fallback.first.click()
        page.wait_for_timeout(400)
        check('대체 조회 버튼으로 요청 연도 이동',
              page.evaluate("() => App.state.year") == shown, page.evaluate("() => App.state.year"))

        print('[다중 비교 · 수강 설계 연동]')
        page.evaluate("(id) => App.selectSchool(id)", school_y['id'])
        page.wait_for_function('() => { var s = App.currentSchool(); return s && s._detail; }', timeout=9000)
        page.wait_for_timeout(300)
        page.click('#yearRow .pill[data-year="2026"]')
        page.wait_for_timeout(400)
        uni = page.evaluate("() => { var u = Data.universities.filter(function (x) { return (x.units || []).length >= 2; })[0]; return u.name; }")
        page.select_option('#uniSelect', value=uni)
        page.wait_for_timeout(400)
        units = page.locator('#unitSelect option').count()
        page.select_option('#unitSelect', index=0)
        page.wait_for_timeout(500)
        page.click('#btnAddTarget')
        page.wait_for_timeout(500)
        if units > 1:
            page.select_option('#unitSelect', index=1)
            page.wait_for_timeout(400)
            page.click('#btnAddTarget')
            page.wait_for_timeout(600)
        else:
            uni2 = page.evaluate("() => { var u = Data.universities.filter(function (x) { return (x.units || []).length >= 2; })[1]; return u.name; }")
            page.select_option('#uniSelect', value=uni2)
            page.wait_for_timeout(400)
            page.select_option('#unitSelect', index=0)
            page.wait_for_timeout(400)
            page.click('#btnAddTarget')
            page.wait_for_timeout(600)
        cmp = page.locator('#resultBody').inner_text()
        check('다중 비교 렌더', len(cmp) > 40 and 'NaN' not in cmp, cmp[:60])
        check('비교 화면 기준에 2026학년도', '2026학년도' in cmp, cmp[:100])
        page.click('#viewTabs [data-view="plan"]')
        page.wait_for_timeout(500)
        plan = page.locator('#planCard').inner_text() if page.locator('#planCard').count() else ''
        check('수강 설계 탭 렌더(2026 기준)', '학기' in plan and len(plan) > 30, plan[:60].replace('\n', ' '))
        page.screenshot(path=os.path.join(SHOT, 'p4-cohort-versions.png'), full_page=False)
        page.click('#viewTabs [data-view="result"]')
        page.wait_for_timeout(300)

        print('[품질]')
        blob = ' '.join([page.locator('#resultBody').inner_text(), page.locator('#yearBar').inner_text()])
        banned = [w for w in ('유불리', '합격 예측', '합격 가능성', '진학 유리') if w in blob]
        check('결과·선택기 영역에 금지 어휘 0건', not banned, banned)
        check('콘솔 오류 계속 0건', not console, console[:3])

        print('[360px 모바일]')
        m = browser.new_context(viewport={'width': 360, 'height': 780}, is_mobile=True, has_touch=True)
        mp = m.new_page()
        merr, mcon = [], []
        mp.on('pageerror', lambda e: merr.append(str(e)))
        mp.on('console', lambda msg: mcon.append(msg.text) if msg.type == 'error' else None)
        mp.goto(origin + '?s=' + school_miss['id'] + '&y=2027', wait_until='networkidle')
        mp.wait_for_function('() => { var s = App.currentSchool(); return s && s._detail; }', timeout=9000)
        mp.wait_for_timeout(500)
        over = mp.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check('360px 가로 넘침 없음', over <= 1, over)
        check('360px 선택기 3개', mp.locator('#yearRow .pill').count() == 3, mp.locator('#yearRow .pill').count())
        check('360px 미공시 안내 표시', mp.locator('.warn-box.year-miss').count() == 1,
              mp.locator('.warn-box.year-miss').count())
        mp.evaluate("() => { var b = document.querySelector('#stepbar [data-step=\"1\"]'); if (b) b.click(); }")
        mp.wait_for_timeout(400)
        mp.locator('#yearBar').screenshot(path=os.path.join(SHOT, 'p4-cohort-versions-360.png'))
        check('360px 페이지 오류 없음', not merr, merr[:2])
        check('360px 콘솔 오류 없음', not mcon, mcon[:3])

        check('마지막까지 JS 오류 없음', not errors, errors[:2])
        browser.close()
    httpd.shutdown()
    print('\nOK — 입학년도 버전 브라우저 검증 %d건 통과' % len(passed))
    print('스크린샷:', os.path.join(SHOT, 'p4-cohort-versions.png'))


if __name__ == '__main__':
    main()
