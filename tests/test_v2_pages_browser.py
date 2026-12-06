#!/usr/bin/env python3
"""W4-09: 과목나침반 V2 7페이지 통합 브라우저 검증 (Chromium 1280px + 360px 모바일)."""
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
FORBIDDEN = ['합격 예측', '당락', '추천', '적합', '우수', '유리', '불리']


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Handler, directory=BASE)
    httpd = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def check_page_basics(page, origin, rel_url, errors, console):
    resp = page.goto(origin + rel_url, wait_until='networkidle')
    assert resp and resp.status == 200, f'{rel_url} HTTP {resp and resp.status}'
    page.wait_for_timeout(400)
    assert not errors, f'{rel_url} pageerror: {errors}'
    assert not console, f'{rel_url} console error: {console}'
    text = page.inner_text('body')
    for w in FORBIDDEN:
        assert w not in text, f'{rel_url} contains forbidden term "{w}"'


def main():
    httpd, port = serve()
    origin = f'http://127.0.0.1:{port}/'
    passed = 0

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={'width': 1280, 'height': 900})
        page = ctx.new_page()
        errors, console = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: console.append(m.text) if m.type == 'error' else None)

        # 1. 홈(index.html) + 동적 통계 + <dialog> 가이드
        check_page_basics(page, origin, 'index.html', errors, console)
        assert '1,811' in page.text_content('#statSchools'), page.text_content('#statSchools')
        assert '206' in page.text_content('#statUnis')
        page.click('#btnOpenQuickGuide')
        page.wait_for_timeout(150)
        assert page.evaluate("() => document.getElementById('quickGuideDialog').open === true")
        page.keyboard.press('Escape')
        page.wait_for_timeout(150)
        assert page.evaluate("() => document.getElementById('quickGuideDialog').open === false")
        passed += 4

        # 2. 고교 탐색(schools.html) + PDF 텍스트 세션 업로드
        check_page_basics(page, origin, 'schools.html', errors, console)
        page.fill('#pdfTextInput', '대수, 미적분Ⅰ, 미적분Ⅱ, 물리학, 화학, 생명과학, 역학과 에너지')
        page.click('#btnParseRawText')
        page.wait_for_timeout(200)
        pdf_id = page.evaluate("() => window.Store.getPdfSchool() && window.Store.getPdfSchool().id")
        assert pdf_id and pdf_id.startswith('pdf:'), f'expected pdf:... id, got {pdf_id}'
        passed += 2

        # 3. 7개 페이지 이동 간 sessionStorage PDF 유지 + 대학·전공 탐색(역방향 region_name 기본 정렬)
        check_page_basics(page, origin, 'universities.html', errors, console)
        assert page.evaluate("() => window.Store.getPdfSchool() && window.Store.getPdfSchool().id") == pdf_id
        page.click('[data-utab="roadmaps"]')
        page.wait_for_timeout(150)
        assert '의약학' in page.inner_text('#roadmapTabs')
        page.click('[data-utab="reverse"]')
        page.wait_for_timeout(200)
        assert '지역·학교명 가나다순' in page.inner_text('#revSchoolOut')
        passed += 3

        # 4. 진학 설계(planner.html) — PDF 세션 유지 + 목표 추가 + 4개 탭
        check_page_basics(page, origin, 'planner.html', errors, console)
        assert page.evaluate("() => window.Store.getPdfSchool() && window.Store.getPdfSchool().id") == pdf_id
        page.click('#btnAddTargetUnit')
        page.wait_for_timeout(250)
        for tab in ('feasibility', 'grid', 'remediation', 'matrix'):
            page.click(f'[data-ptab="{tab}"]')
            page.wait_for_timeout(150)
        assert len(page.inner_text('#ptab-matrix')) > 20
        passed += 2

        # 5. 내신 시뮬레이션(grades.html) — n=5 제15조 제10항 배너 + 100명 경계
        check_page_basics(page, origin, 'grades.html', errors, console)
        page.fill('#grCount', '5')
        page.wait_for_timeout(150)
        assert not page.is_hidden('#grSmallClassBanner')
        assert '제15조 제10항' in page.inner_text('#grSmallClassBanner')
        page.fill('#grCount', '100')
        page.fill('#grRank', '10')
        page.wait_for_timeout(150)
        assert '1등급' in page.inner_text('#grEvalResult')
        passed += 3

        # 6. 나의 계획(my-plan.html) — 비LLM 보고서 + 메모 공유URL 미포함 + API키 내보내기 제외
        check_page_basics(page, origin, 'my-plan.html', errors, console)
        assert page.evaluate("() => window.Store.getPdfSchool() && window.Store.getPdfSchool().id") == pdf_id
        page.fill('#localMemoInput', 'SECRET_MEMO_TOKEN_XYZ')
        page.click('#btnSaveMemo')
        page.click('#btnGenShareUrl')
        page.wait_for_timeout(150)
        share_text = page.inner_text('#shareUrlPreview')
        assert 'SECRET_MEMO_TOKEN_XYZ' not in share_text, 'memo leaked to share URL!'
        page.select_option('#setLlmProvider', 'openai')
        page.fill('#setLlmKey', 'sk-session-secret-999')
        page.click('#btnSaveSessionKey')
        exported = page.evaluate("() => JSON.stringify(window.Store.exportSettings())")
        assert 'sk-session-secret-999' not in exported, 'API key leaked in exportSettings!'
        assert '1. 대상 고등학교' in page.inner_text('#reportStudioBody')
        passed += 4

        # 7. 입시 가이드(guide.html) — 동적 정책표 + 16권역 표
        check_page_basics(page, origin, 'guide.html', errors, console)
        assert '192학점' in page.inner_text('#policyDynamicOut')
        assert '서울' in page.inner_text('#regionStatsTable')
        passed += 2

        # 8. 레거시 URL ?s=<uuid> 리다이렉트 호환 검증
        s_uuid = '5d7e5684-e466-46e6-aa67-90e5dcb7423b'
        page.goto(f'{origin}index.html?s={s_uuid}', wait_until='networkidle')
        page.wait_for_timeout(500)
        assert 'planner.html' in page.url and s_uuid in page.url
        passed += 1

        # 9. 모바일 360px 전 7페이지 가로 오버플로우 0px 검증
        mob_ctx = browser.new_context(viewport={'width': 360, 'height': 800})
        mp = mob_ctx.new_page()
        m_err, m_con = [], []
        mp.on('pageerror', lambda e: m_err.append(str(e)))
        mp.on('console', lambda m: m_con.append(m.text) if m.type == 'error' else None)
        for rel in ('index.html', 'schools.html', 'universities.html', 'planner.html', 'grades.html', 'my-plan.html', 'guide.html'):
            check_page_basics(mp, origin, rel, m_err, m_con)
            ov = mp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
            assert ov <= 0, f'{rel} mobile 360px overflow: {ov}px'
        assert mp.locator('#mobileNav .mob-tab').count() == 5
        passed += 8

        browser.close()

    httpd.shutdown()
    print(f'OK — test_v2_pages_browser passed ({passed} assertions across all 7 pages, 1280px & 360px)')


if __name__ == '__main__':
    main()
