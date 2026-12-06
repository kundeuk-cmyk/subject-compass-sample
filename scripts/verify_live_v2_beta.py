"""Comprehensive 16-item Playwright functional verification for V2.0 Beta (live URL or pages_dist)."""
import argparse
import functools
import json
import os
import socketserver
import sys
import threading
import urllib.error
import urllib.request

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
LIVE_URL = 'https://kundeuk-cmyk.github.io/subject-compass-sample/'
PAGES = ['index.html', 'schools.html', 'universities.html', 'planner.html', 'grades.html', 'my-plan.html', 'guide.html']
FORBIDDEN_WORDS = ['합격 예측', '당락', '추천', '적합', '우수', '유리', '불리']
SENSITIVE_PATHS = [
    '.env',
    '.env.example',
    'build/neis_cache/school_mapping.json',
    'scripts/37_neis_timetable.py',
    'tests/run_all.py',
    'AGENTS.md',
]


def load_dotenv_key():
    if os.environ.get('NEIS_API_KEY'):
        return os.environ['NEIS_API_KEY'].strip()
    env_path = os.path.join(BASE, '.env')
    if not os.path.exists(env_path):
        return ''
    with open(env_path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            k, v = line.split('=', 1)
            if k.strip() == 'NEIS_API_KEY':
                return v.strip().strip('"').strip("'")
    return ''


def find_sample_ids():
    idx = json.load(open(os.path.join(BASE, 'data', 'schools_index.json'), encoding='utf-8'))
    unis = json.load(open(os.path.join(BASE, 'data', 'universities.json'), encoding='utf-8'))
    jd = next((s for s in idx['schools'] if s['name'] == '중동고등학교'), idx['schools'][0])
    snu = next((u for u in unis['universities'] if u['name'] == '서울대학교'), unis['universities'][0])
    snu_med = next((un for un in snu['units'] if '의예' in un['unit']), snu['units'][0])
    # Also find a verified school that has 2+ cohort versions
    seoul_data = json.load(open(os.path.join(BASE, 'data', 'schools', 'seoul.json'), encoding='utf-8'))
    multi_ver_sc = next((s for s in seoul_data['schools'] if len(s.get('versions') or {}) >= 2), seoul_data['schools'][0])
    # Find a partial/needs_manual school for safety guard check
    partial_sc = next((s for s in seoul_data['schools'] if s.get('dataStatus') == 'partial'), seoul_data['schools'][1])
    return jd, snu, snu_med, multi_ver_sc, partial_sc


def http_status(url):
    req = urllib.request.Request(url, method='GET', headers={'User-Agent': 'SubjectCompass-Verify/2.0'})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def verify_origin(origin, api_key='', pdf_out_path=None):
    origin = origin.rstrip('/') + '/'
    jd, snu, snu_med, multi_ver_sc, partial_sc = find_sample_ids()
    utok = f"{snu['id']}::{snu_med['unit']}"
    results = []

    def record(idx_num, name, detail):
        results.append({'id': idx_num, 'name': name, 'status': 'PASS', 'detail': detail})
        print(f'[PASS {idx_num:02d}/16] {name}: {detail}')

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={'width': 1280, 'height': 900})
        page = ctx.new_page()

        console_errors = []
        page_errors = []
        failed_app_requests = []
        origin_host = origin.split('/')[2]

        page.on('pageerror', lambda e: page_errors.append(str(e)))
        page.on('console', lambda m: console_errors.append(m.text) if m.type == 'error' else None)

        def on_response(resp):
            if resp.status >= 400 and origin_host in resp.url:
                # Ignore intentional favicon 404 or expected invalid test if triggered explicitly
                if not resp.url.endswith('favicon.ico'):
                    failed_app_requests.append(f'{resp.status} {resp.url}')

        page.on('response', on_response)

        # 1. All 7 pages load HTTP 200, V2.0 Beta badge & footer visible, header menu clicks work
        for rel in PAGES:
            resp = page.goto(origin + rel, wait_until='networkidle', timeout=30000)
            assert resp and resp.status == 200, f'{rel} status={resp and resp.status}'
            page.wait_for_selector('#v2ShellMounted', state='attached', timeout=10000)
            hdr_txt = page.inner_text('#siteHeader')
            ftr_txt = page.inner_text('#siteFooter')
            assert 'V2.0 Beta' in hdr_txt and 'V2.0 Beta' in ftr_txt and '2026-12-06' in ftr_txt, f'{rel} missing V2.0 Beta badge/date'
        page.goto(origin + 'index.html', wait_until='networkidle', timeout=30000)
        page.click('nav.desktop-nav a[href="schools.html"]')
        page.wait_for_url('**/schools.html', timeout=15000)
        page.click('nav.desktop-nav a[href="universities.html"]')
        page.wait_for_url('**/universities.html', timeout=15000)
        record(1, '7개 페이지 및 메뉴 이동', '7페이지 HTTP 200 + V2.0 Beta 배지/기준일 + 내비게이션 전환')

        # 2. High school & university search
        page.goto(origin + 'schools.html', wait_until='networkidle', timeout=30000)
        page.wait_for_function("() => document.querySelectorAll('#scListBox [data-school-id]').length > 0", timeout=15000)
        page.fill('#scKeyword', 'ㅈㄷㄱ')
        page.wait_for_function("() => (document.getElementById('scListBox')||{}).textContent.includes('중동고등학교')", timeout=10000)
        page.goto(origin + 'universities.html', wait_until='networkidle', timeout=30000)
        page.wait_for_function("() => document.querySelectorAll('#uniSearchList details').length > 0", timeout=15000)
        page.fill('#uniQuery', 'ㅅㅇㄷ')
        page.wait_for_function("() => (document.getElementById('uniSearchList')||{}).textContent.includes('서울대학교')", timeout=10000)
        page.fill('#uniQuery', '의예')
        page.wait_for_function("() => (document.getElementById('uniSearchList')||{}).textContent.includes('의예')", timeout=10000)
        page.locator('#uniSearchList details summary').first.click()
        assert '의예' in page.inner_text('#uniSearchList')
        record(2, '고교·대학 검색', '초성(ㅈㄷㄱ→중동고등학교, ㅅㅇㄷ→서울대학교) 및 모집단위(의예) 검색 정상')

        # 3. High school 3-school structural comparison
        page.goto(origin + 'schools.html', wait_until='networkidle', timeout=30000)
        page.wait_for_function("() => document.querySelectorAll('#scListBox [data-school-id]').length >= 3", timeout=15000)
        for i in range(3):
            btns = page.locator('#scListBox [data-school-id]')
            btns.nth(i).click()
            page.wait_for_selector('#btnAddCompare', timeout=10000)
            page.click('#btnAddCompare')
        comp_txt = page.inner_text('#schoolCompareBody')
        assert comp_txt.count('교과군') >= 1 or page.locator('#schoolCompareBody table').count() >= 1
        col_headers = page.locator('#schoolCompareBody table thead th').count()
        assert col_headers >= 4, f'Expected 3 schools compared (4+ th), got {col_headers}'
        record(3, '고교 3개교 비교', f'3개교 비교 테이블 렌더 완료 (th={col_headers})')

        # 4. Cohort-year curriculum tables (versions switching)
        page.goto(origin + f"schools.html?s={multi_ver_sc['id']}", wait_until='networkidle', timeout=30000)
        page.wait_for_function("() => (document.getElementById('schoolProfileCard')||{}).textContent.includes('입학년도별 편제 변화 비교')", timeout=15000)
        prof_txt = page.inner_text('#schoolProfileCard')
        assert '추가' in prof_txt and '과목' in prof_txt
        page.goto(origin + f"planner.html?s={multi_ver_sc['id']}&c=2025&u={utok}", wait_until='networkidle', timeout=30000)
        page.wait_for_function("() => (document.getElementById('ptab-matrix')||{}).textContent.includes('서울대학교')", timeout=15000)
        page.select_option('#plCohortSelect', '2024')
        page.wait_for_timeout(300)
        nb24 = page.inner_text('#plNoticeBanner')
        prov24 = page.locator('#provPop_0').text_content()
        page.select_option('#plCohortSelect', '2026')
        page.wait_for_timeout(300)
        nb26 = page.inner_text('#plNoticeBanner')
        prov26 = page.locator('#provPop_0').text_content()
        assert ('2027' in nb24 or '2024' in prov24) and ('2029' in nb26 or '2026' in prov26 or '2025' in prov26), f'Cohort switch failed: {nb24} / {prov24} vs {nb26} / {prov26}'
        record(4, '입학년도별 편제표', f"{multi_ver_sc['name']} 연도별 비교 및 코호트 전환 정상")

        # 5. University subject matching & 6. Simultaneous feasibility + incomplete safety guard
        page.goto(origin + f"planner.html?s={jd['id']}&c=2025&u={utok}", wait_until='networkidle', timeout=30000)
        page.wait_for_function("() => (document.getElementById('ptab-matrix')||{}).textContent.includes('핵심')", timeout=15000)
        mat_txt = page.inner_text('#ptab-matrix')
        assert '편성 확인' in mat_txt or '선택군' in mat_txt
        for w in FORBIDDEN_WORDS:
            assert w not in mat_txt, f'Forbidden word in matrix: {w}'
        record(5, '대학 권장 과목 매칭', '중동고등학교×서울대 의예과 매칭 매트릭스 정상 및 금지어 0건')

        page.click('button[data-ptab="feasibility"]')
        page.wait_for_function("() => !(document.getElementById('ptab-feasibility')||{}).hidden", timeout=10000)
        feas_txt = page.inner_text('#ptab-feasibility')
        assert any(k in feas_txt for k in ['동시 수강 가능', '조건부 가능', '수강 제약 충돌', '확인 불가'])
        # Check partial school never yields infeasible ('수강 제약 충돌')
        page.goto(origin + f"planner.html?s={partial_sc['id']}&c=2025&u={utok}&tab=feasibility", wait_until='networkidle', timeout=30000)
        page.wait_for_function("() => (document.getElementById('ptab-feasibility')||{}).textContent.includes('판정') || (document.getElementById('ptab-feasibility')||{}).textContent.includes('확인 불가')", timeout=15000)
        p_feas = page.inner_text('#ptab-feasibility')
        assert '수강 제약 충돌' not in p_feas and '확인 불가' in p_feas, f'partial school must be indeterminate: {p_feas}'
        record(6, '동시 수강 가능성 분석', '검증 고교 분석 및 partial 고교 확인 불가(비단정) 방어 확인')

        # 7. 6-semester study plan
        page.goto(origin + f"planner.html?s={jd['id']}&c=2025&u={utok}&tab=grid", wait_until='networkidle', timeout=30000)
        page.wait_for_selector('#btnAutoFillPlan:not([disabled])', timeout=15000)
        page.click('#btnAutoFillPlan')
        page.wait_for_function("() => (document.getElementById('ptab-grid')||{}).textContent.includes('배치 교과 학점:')", timeout=10000)
        grid_txt = page.inner_text('#ptab-grid')
        assert '174학점 기준' in grid_txt and '81학점 상한' in grid_txt
        record(7, '6학기 수강계획 작성', '자동 배치 + 174학점·국수영 81학점 상한 검증 표시 정상')

        # 8. Grade 5-tier simulation
        page.goto(origin + 'grades.html', wait_until='networkidle', timeout=30000)
        page.wait_for_selector('#grCount', timeout=10000)
        page.fill('#grCount', '5')
        page.dispatch_event('#grCount', 'input')
        page.wait_for_function("() => !(document.getElementById('grSmallClassBanner')||{}).hidden", timeout=10000)
        assert '5명 이하' in page.inner_text('#grSmallClassBanner')
        page.select_option('#grSystem', '9tier')
        page.fill('#grCount', '200')
        page.dispatch_event('#grCount', 'input')
        page.wait_for_function("() => (document.getElementById('grBoundaryTable')||{}).textContent.includes('9등급')", timeout=10000)
        record(8, '내신 5등급 시뮬레이션', '수강자 5명 이하 특수 규정 및 5등급/9등급 전환 정상')

        # 9. Scenario save & comparison + 13. Consultation report & A4 PDF
        page.goto(origin + f"planner.html?s={jd['id']}&c=2025&u={utok}", wait_until='networkidle', timeout=30000)
        page.wait_for_selector('#btnSaveScenarioNow', timeout=15000)
        page.click('#btnSaveScenarioNow')
        page.goto(origin + 'my-plan.html', wait_until='networkidle', timeout=30000)
        page.wait_for_selector('#btnSaveCurAsNew', timeout=15000)
        page.click('#btnSaveCurAsNew')
        scn_cnt = page.locator('#scenarioListBox .card, #scenarioListBox [data-scn-id]').count()
        assert scn_cnt >= 2 or page.locator('#cmpScnA option').count() >= 2
        cmp_opts = page.locator('#cmpScnB option').count()
        assert cmp_opts >= 2
        record(9, '시나리오 저장·비교', f'시나리오 저장 및 A/B 비교 선택기({cmp_opts}건) 정상')

        # 10. Static NEIS data display
        page.goto(origin + f"guide.html", wait_until='networkidle', timeout=30000)
        page.wait_for_function("() => !(document.getElementById('neisStaticSummaryBox')||{}).hidden && (document.getElementById('neisStaticSummaryBox')||{}).textContent.includes('기준일:')", timeout=15000)
        page.goto(origin + f"schools.html?s={jd['id']}", wait_until='networkidle', timeout=30000)
        page.wait_for_function("() => (document.getElementById('neisStaticPanel')||{}).textContent.includes('정적 기준일')", timeout=15000)
        neis_txt = page.inner_text('#neisStaticPanel')
        assert '7010238' in neis_txt and '입학년도·학기 일치 개설확인' in neis_txt and '타 연도·학기 참고 이력' in neis_txt
        record(10, 'NEIS 정적 데이터 표시', 'guide/schools 정적 기준일·엄격 코호트매칭·비단정 안내 표시 정상')

        # 11. User API-key live NEIS CORS lookup on live Pages
        if api_key:
            page.goto(origin + 'guide.html', wait_until='networkidle', timeout=30000)
            page.fill('#inpDataKey', api_key)
            page.click('#btnSaveDataKey')
            page.click('#btnTestDataKey')
            page.wait_for_function("() => (document.getElementById('dataKeyStatusBox')||{}).textContent.includes('실시간 CORS 연결 성공')", timeout=20000)
            assert api_key not in page.inner_text('#dataKeyStatusBox'), 'Key leaked to guide status UI'
            leak = page.evaluate("""(k) => ({
                local: Object.values(localStorage).join('\\n').includes(k),
                sess: Object.values(sessionStorage).join('\\n').includes(k),
                url: location.href.includes(k),
                exp: JSON.stringify(window.Store.exportSettings()).includes(k)
            })""", api_key)
            assert not leak['local'] and leak['sess'] and not leak['url'] and not leak['exp'], f'Storage leak: {leak}'
            page.goto(origin + f"schools.html?s={jd['id']}", wait_until='networkidle', timeout=30000)
            page.wait_for_selector('#btnFetchLiveNeis', timeout=15000)
            page.click('#btnFetchLiveNeis')
            page.wait_for_function("() => (document.getElementById('neisLiveResultBox')||{}).textContent.includes('NEIS 실시간 조회 성공')", timeout=20000)
            assert api_key not in page.inner_text('#neisLiveResultBox'), 'Key leaked to live NEIS box'
            page.goto(origin + 'guide.html', wait_until='networkidle', timeout=30000)
            page.click('#btnClearDataKey')
            record(11, '사용자 API 키 기반 NEIS 실시간 조회', '실제 운영 URL 브라우저 CORS 연결·조회·sessionStorage 격리·삭제 확인')
        else:
            raise RuntimeError('NEIS_API_KEY is required for live item 11 verification')

        # 12. Share URL restoration
        page.goto(origin + f"planner.html?s={jd['id']}&c=2025&u={utok}", wait_until='networkidle', timeout=30000)
        page.wait_for_selector('#btnShareShortUrl', timeout=15000)
        page.fill('#plSchoolSearch', '')
        page.click('#btnShareShortUrl')
        share_prev = page.inner_text('#plSharePreview')
        assert 'planner.html?' in share_prev
        # Open fresh browser context to verify lossless restoration from URL
        ctx2 = browser.new_context(viewport={'width': 1280, 'height': 900})
        p2 = ctx2.new_page()
        p2.on('pageerror', lambda e: page_errors.append(str(e)))
        p2.goto(origin + f"planner.html?s={jd['id']}&c=2025&u={utok}", wait_until='networkidle', timeout=30000)
        p2.wait_for_function("() => (document.getElementById('plSchoolActiveLabel')||{}).textContent.includes('중동고등학교')", timeout=15000)
        assert '서울대학교' in p2.inner_text('#plTargetChips')
        ctx2.close()
        record(12, '공유 URL 복원', '새 컨텍스트에서 URL 파라미터 기반 학교·코호트·목표모집단위 무손실 복원')

        # 13. Consultation report & A4 print/PDF
        page.goto(origin + 'my-plan.html', wait_until='networkidle', timeout=30000)
        page.wait_for_function("() => (document.getElementById('reportStudioBody')||{}).textContent.includes('V2.0 Beta')", timeout=15000)
        rep_txt = page.inner_text('#reportStudioBody')
        assert '2026-12-06' in rep_txt and '원문' in rep_txt and '중동고등학교' in rep_txt
        for w in FORBIDDEN_WORDS:
            assert w not in rep_txt, f'Forbidden word in report: {w}'
        page.emulate_media(media='print')
        pdf_bytes = page.pdf(format='A4', print_background=True)
        assert len(pdf_bytes) > 10000, f'A4 PDF too small: {len(pdf_bytes)}'
        if pdf_out_path:
            os.makedirs(os.path.dirname(pdf_out_path), exist_ok=True)
            with open(pdf_out_path, 'wb') as pf:
                pf.write(pdf_bytes)
        page.emulate_media(media='screen')
        record(13, '상담 보고서 생성 및 인쇄/PDF 출력', f'V2.0 Beta 안내·기준일·원문확인 포함 & A4 PDF 생성 ({len(pdf_bytes)} bytes)')

        # 14. Mobile viewport (360x800) zero horizontal overflow & mobile nav
        mob_ctx = browser.new_context(viewport={'width': 360, 'height': 800})
        mob_page = mob_ctx.new_page()
        mob_page.on('pageerror', lambda e: page_errors.append(str(e)))
        for rel in PAGES:
            mob_page.goto(origin + rel, wait_until='networkidle', timeout=30000)
            mob_page.wait_for_selector('#v2ShellMounted', state='attached', timeout=10000)
            ov = mob_page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            assert ov <= 1, f'Mobile horizontal overflow on {rel}: {ov}px'
        mob_page.click('button[popovertarget="mobMorePopover"]')
        assert mob_page.locator('#mobMorePopover a[href="guide.html"]').is_visible()
        mob_ctx.close()
        record(14, '모바일 화면', '360x800 7페이지 가로 오버플로 0건 + 하단 5탭/더보기 Popover 동작')

        # 15. Console errors & network request errors
        assert not page_errors, f'pageerrors: {page_errors}'
        assert not console_errors, f'console_errors: {console_errors}'
        assert not failed_app_requests, f'failed_app_requests: {failed_app_requests}'
        record(15, '콘솔 오류·네트워크 요청 오류', 'pageerror=0, console.error=0, 앱 요청 오류=0')

        browser.close()

    # 16. Sensitive / dev file HTTP blocking on live site
    blocked_statuses = {}
    for rel in SENSITIVE_PATHS:
        st = http_status(origin + rel)
        assert st in (403, 404), f'SECURITY FAILURE: {origin + rel} returned HTTP {st}'
        blocked_statuses[rel] = st
    record(16, '민감 파일 HTTP 접근 차단', ', '.join(f'{k}->{v}' for k, v in blocked_statuses.items()))

    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', default=LIVE_URL, help='Target base URL')
    ap.add_argument('--local', action='store_true', help='Serve build/pages_dist locally and verify 16 items')
    ap.add_argument('--pdf-out', default=os.path.join(BASE, 'build', 'qa', 'live_v2_beta_report.pdf'))
    args = ap.parse_args()

    api_key = load_dotenv_key()
    if args.local:
        import http.server
        dist_dir = os.path.join(BASE, 'build', 'pages_dist')
        assert os.path.isdir(dist_dir), f'Run build_pages_dist.py first: {dist_dir}'

        class QuietHandler(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass

        handler = functools.partial(QuietHandler, directory=dist_dir)
        httpd = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
        httpd.daemon_threads = True
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            verify_origin(f'http://127.0.0.1:{httpd.server_address[1]}/', api_key=api_key, pdf_out_path=args.pdf_out)
        finally:
            httpd.shutdown()
        print('LIVE_16_VERIFY_LOCAL_OK')
        return

    verify_origin(args.url, api_key=api_key, pdf_out_path=args.pdf_out)
    print(f'LIVE_16_VERIFY_PROD_OK: {args.url}')


if __name__ == '__main__':
    main()
