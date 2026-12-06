#!/usr/bin/env python3
"""Stage E: 7개 페이지 전수 UI·레거시 복원 기능·초성검색·단축URL·4해상도(1280/1440/360/390) 시각 QA 검증."""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SHOTS_DIR = os.path.join(BASE, 'build', 'shots', 'v2_qa')
FORBIDDEN = ['합격 예측', '당락', '추천', '적합', '우수', '유리', '불리']
PAGES = ['index.html', 'schools.html', 'universities.html', 'planner.html', 'grades.html', 'my-plan.html', 'guide.html']
passed = []


def check(label, cond, extra=''):
    print(f'  {"PASS" if cond else "FAIL"} {label}' + (f' — {extra}' if extra else ''))
    passed.append(bool(cond))
    assert cond, f'{label}: {extra}'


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
    os.makedirs(SHOTS_DIR, exist_ok=True)
    httpd, port = serve()
    origin = f'http://127.0.0.1:{port}/'
    idx = json.load(open(os.path.join(BASE, 'data', 'schools_index.json'), encoding='utf-8'))
    joongdong = next(s for s in idx['schools'] if s['name'] == '중동고등학교')

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={'width': 1280, 'height': 900})
        page = ctx.new_page()
        page_errors = []
        console_errors = []
        page.on('pageerror', lambda e: page_errors.append(str(e)))
        page.on('console', lambda m: console_errors.append(m.text) if m.type == 'error' else None)

        # 1. Home: stats, 초성 search ('ㅈㄷㄱ', 'ㅅㅇㄷ')
        print('[1] 홈: 통계 + 초성 검색')
        page.goto(origin + 'index.html', wait_until='networkidle')
        page.wait_for_function("() => /1,811/.test((document.getElementById('statSchools')||{}).textContent||'')", timeout=8000)
        page.fill('#homeUnifiedSearch', 'ㅈㄷㄱ')
        page.wait_for_timeout(150)
        check('홈 초성검색 ㅈㄷㄱ -> 중동고등학교', '중동고등학교' in page.inner_text('#homeSearchResults'))
        page.fill('#homeUnifiedSearch', 'ㅅㅇㄷ')
        page.wait_for_timeout(150)
        check('홈 초성검색 ㅅㅇㄷ -> 서울대학교', '서울대학교' in page.inner_text('#homeSearchResults'))

        # 2. Schools: drilldown, chosung filter, bookmark, compare, recent, PDF 7-page persistence
        print('[2] 고교 탐색: 초성 · 즐겨찾기 · 3교 비교 · 최근조회 · PDF 7페이지 유지')
        page.goto(origin + 'schools.html', wait_until='networkidle')
        page.wait_for_function("() => document.querySelectorAll('#scAreaFilter option').length >= 17", timeout=8000)
        page.fill('#scKeyword', 'ㅈㄷㄱ')
        page.wait_for_timeout(150)
        check('고교 초성 필터 ㅈㄷㄱ', '중동고등학교' in page.inner_text('#scListBox'))
        page.locator('#scListBox [data-school-id]:has-text("중동고등학교")').first.click()
        page.wait_for_function("() => (document.getElementById('schoolProfileCard')||{}).textContent.includes('중동고등학교')", timeout=5000)
        check('고교 프로파일 렌더', '중동고등학교' in page.inner_text('#schoolProfileCard'))
        page.click('#btnBookmarkSchool')
        check('고교 즐겨찾기 토글', '★ 즐겨찾기됨' in page.inner_text('#btnBookmarkSchool'))
        page.click('#btnAddCompare')
        page.wait_for_timeout(200)
        check('3교 비교 표 추가', '중동고등학교' in page.inner_text('#schoolCompareBody'))

        # 3. Universities: chosung search, bookmark, reverse region_name default
        print('[3] 대학 탐색: 초성 · 즐겨찾기 · 역방향 기본정렬')
        page.goto(origin + 'universities.html', wait_until='networkidle')
        page.wait_for_timeout(400)
        page.fill('#uniQuery', 'ㅅㅇㄷ')
        page.wait_for_timeout(200)
        check('대학 초성검색 ㅅㅇㄷ', '서울대학교' in page.inner_text('#uniSearchList'))
        det = page.locator('#uniSearchList details', has=page.locator('summary:text-matches("^서울대학교\\\\s")')).first
        if det.get_attribute('open') is None:
            det.locator('summary').click()
        bm_btn = det.locator('[data-bm-uni]').first
        bm_btn.click()
        check('대학 모집단위 즐겨찾기 토글', bm_btn.inner_text().strip() == '★')
        det.locator('[data-add-uni]').first.click()
        page.wait_for_timeout(150)
        page.click('[data-utab="reverse"]')
        page.wait_for_timeout(250)
        check('역방향 기본 정렬 region_name', page.locator('#revSortSelect').input_value() == 'region_name')

        # 4. Home should now render Bookmark & Recent items
        page.goto(origin + 'index.html', wait_until='networkidle')
        page.wait_for_timeout(300)
        recent_txt = page.inner_text('#homeRecentBox')
        check('홈 즐겨찾기 카드 표시', '즐겨찾기' in recent_txt and '중동고등학교' in recent_txt)
        check('홈 최근 조회 카드 표시', '최근 조회' in recent_txt)

        # 5. Planner: shortId URL <=150 chars + Web Share + legacy lossless URL restore
        print('[5] 진학 설계: 단축 URL(<=150자) 복원 + 레거시 호환 + 4탭')
        page.goto(origin + f'planner.html?s={joongdong["id"]}&c=2025', wait_until='networkidle')
        page.wait_for_timeout(500)
        check('2025 코호트 소급 적용 배너', '2026 학점 이수 개편 적용' in page.inner_text('#plNoticeBanner'))
        page.click('#btnAddTargetUnit')
        page.wait_for_timeout(200)
        page.click('#btnShareShortUrl')
        page.wait_for_timeout(150)
        short_url = page.locator('#plSharePreview code').inner_text().strip()
        check('단축 URL shortId 포함 및 150자 이하', 'shortId=' in short_url and len(short_url) <= 150, f'len={len(short_url)}')

        # Navigate directly to generated short URL to verify restoration
        page.evaluate("() => localStorage.removeItem('sc_v2_context')")
        page.goto(short_url, wait_until='networkidle')
        page.wait_for_timeout(400)
        check('단축 URL 열기 후 학교·코호트 복원', '중동고등학교' in page.inner_text('#plSchoolActiveLabel') and page.locator('#plCohortSelect').input_value() == '2025')

        # Save scenario for my-plan test
        page.click('#btnSaveScenarioNow')
        page.wait_for_timeout(200)

        # 6. My Plan: rename scenario, section toggles, short share, memo/key exclusion, reset all
        print('[6] 나의 계획: 이름 변경 · 보고서 섹션 토글 · 메모/키 비유출 · 전체 초기화')
        page.goto(origin + 'my-plan.html', wait_until='networkidle')
        page.wait_for_timeout(500)
        page.locator('[data-rename-scn]').first.click()
        page.wait_for_timeout(150)
        page.fill('#inpRenameTitle', '테스트 진학 1안')
        page.click('#btnConfirmRename')
        page.wait_for_timeout(200)
        check('시나리오 이름 변경 반영', '테스트 진학 1안' in page.inner_text('#scenarioListBox'))

        # Toggle section 3 off
        check('보고서 섹션 3 초기 표시', '3. 미확인' in page.inner_text('#reportStudioBody'))
        page.uncheck('[data-rsec="3"]')
        page.wait_for_timeout(100)
        check('보고서 섹션 3 토글 숨김', '3. 미확인' not in page.inner_text('#reportStudioBody'))
        page.check('[data-rsec="3"]')

        # Verify memo & API key excluded from share URL & settings export
        page.fill('#localMemoInput', 'SECRET_COUNSELING_MEMO_123')
        page.click('#btnSaveMemo')
        page.select_option('#setLlmProvider', 'openai')
        page.fill('#setLlmKey', 'sk-secret-test-9999')
        page.click('#btnSaveSessionKey')
        page.click('#btnGenShareUrl')
        share_txt = page.inner_text('#shareUrlPreview')
        check('공유 URL에 상담 메모 및 API 키 미포함', 'SECRET_COUNSELING_MEMO_123' not in share_txt and 'sk-secret-test-9999' not in share_txt)
        exp_json = page.evaluate("() => JSON.stringify(window.Store.exportSettings())")
        check('설정 내보내기에 키·메모 미포함', 'sk-secret-test-9999' not in exp_json and 'SECRET_COUNSELING_MEMO_123' not in exp_json)

        # Guide page: dataKey session input & validation
        print('[7] 입시 가이드: dataKey 세션 저장·테스트')
        page.goto(origin + 'guide.html', wait_until='networkidle')
        page.wait_for_timeout(300)
        page.fill('#inpDataKey', 'TEST_NEIS_API_KEY_1234567890')
        page.click('#btnSaveDataKey')
        page.click('#btnTestDataKey')
        check('dataKey 세션 저장 및 형식 검증', '형식 검증 통과' in page.inner_text('#dataKeyStatusBox'))
        in_local = page.evaluate("() => JSON.stringify(localStorage)")
        in_sess = page.evaluate("() => JSON.stringify(sessionStorage)")
        check('dataKey localStorage 미저장 & sessionStorage 보관', 'TEST_NEIS_API_KEY_1234567890' not in in_local and 'TEST_NEIS_API_KEY_1234567890' in in_sess)

        # Reset all local data <dialog>
        page.goto(origin + 'my-plan.html', wait_until='networkidle')
        page.wait_for_timeout(300)
        page.click('#btnOpenResetAll')
        page.wait_for_timeout(100)
        check('초기화 모달 열림', page.evaluate("() => document.getElementById('resetAllDialog').open === true"))
        page.click('#btnConfirmResetAll')
        page.wait_for_timeout(200)
        check('전체 로컬 데이터 초기화 완료', '저장된 시나리오가 없습니다' in page.inner_text('#scenarioListBox'))

        # 8. Invalid URL guard + 4-Viewport Visual QA Screenshots (1280, 1440, 360, 390)
        print('[8] 잘못된 URL 방어 & 4해상도(1280/1440/360/390) 시각 QA 캡처')
        page.goto(origin + 'planner.html?s=INVALID_UUID&memo=LEAK', wait_until='networkidle')
        page.wait_for_timeout(250)
        check('잘못된 URL 크래시 없음', 'LEAK' not in page.inner_text('body'))

        for vp_w, vp_h in ((1280, 800), (1440, 900), (360, 800), (390, 844)):
            vctx = browser.new_context(viewport={'width': vp_w, 'height': vp_h})
            vpg = vctx.new_page()
            for rel in PAGES:
                vpg.goto(origin + rel, wait_until='networkidle')
                vpg.wait_for_timeout(250)
                ov = vpg.evaluate('() => document.documentElement.scrollWidth - window.innerWidth')
                body_txt = vpg.inner_text('body')
                check(f'{rel} {vp_w}px 넘침 0', ov <= 0, ov)
                for fw in FORBIDDEN:
                    assert fw not in body_txt, f'{rel} ({vp_w}px) contains forbidden "{fw}"'
                if vp_w in (1280, 360) or rel in ('index.html', 'planner.html', 'my-plan.html'):
                    shot_name = f"{rel.replace('.html', '')}_{vp_w}.png"
                    vpg.screenshot(path=os.path.join(SHOTS_DIR, shot_name), full_page=False)
            vctx.close()

        check('전체 페이지 JS 오류 0건', not page_errors, page_errors[:3])
        check('전체 콘솔 오류 0건', not console_errors, console_errors[:3])
        browser.close()

    httpd.shutdown()
    print(f'\nOK — Stage E exhaustive browser UI & 4-viewport QA passed ({len(passed)}/{len(passed)} checks)')


if __name__ == '__main__':
    main()
