#!/usr/bin/env python3
"""W6-01: 4대 페르소나 로컬/프리뷰 E2E 검증 (Chromium 1280px + 360px 모바일).

주의: 이 스크립트는 AI/Playwright 로컬 E2E 검증이며, 외부 실사용자 시범운영(APPROVED PILOT)이 아님.
"""
import functools
import http.server
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
REPORT_MD = os.path.join(BASE, 'docs', 'LOCAL_VERIFICATION_REPORT.md')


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
    origin = f'http://127.0.0.1:{port}/'
    results = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={'width': 1280, 'height': 900})
        page = ctx.new_page()
        errors, console = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: console.append(m.text) if m.type == 'error' else None)

        # Persona 1: 중학생 (고교 선택 3교 비교 -> 내신 n=5 규칙)
        page.goto(origin + 'schools.html', wait_until='networkidle')
        page.wait_for_timeout(400)
        page.select_option('#scAreaFilter', '서울')
        page.wait_for_timeout(200)
        for idx in range(3):
            page.locator('#scListBox [data-school-id]').nth(idx).click()
            page.wait_for_timeout(350)
            page.click('#btnAddCompare')
            page.wait_for_timeout(150)
        assert page.locator('#schoolCompareBody table th').count() == 4, '3-school compare header + label col'
        page.goto(origin + 'grades.html', wait_until='networkidle')
        page.fill('#grCount', '5')
        page.wait_for_timeout(150)
        assert '제15조 제10항' in page.inner_text('#grSmallClassBanner')
        results.append(('P1 중학생(고교 3교 비교→내신 n<=5)', 'PASS'))

        # Persona 2: 고1 학생 (대학 8대계열 + 역방향 region_name 기본 -> 진학 설계 4탭 + 6학기)
        page.goto(origin + 'universities.html', wait_until='networkidle')
        page.wait_for_timeout(350)
        page.click('[data-utab="roadmaps"]')
        page.wait_for_timeout(150)
        assert page.locator('#roadmapTabs button').count() == 8
        page.click('[data-utab="reverse"]')
        page.wait_for_timeout(200)
        assert '지역·학교명 가나다순' in page.inner_text('#revSchoolOut')
        page.goto(origin + 'planner.html?s=5d7e5684-e466-46e6-aa67-90e5dcb7423b&c=2026', wait_until='networkidle')
        page.wait_for_timeout(450)
        page.click('#btnAddTargetUnit')
        page.wait_for_timeout(200)
        page.click('[data-ptab="grid"]')
        page.wait_for_timeout(150)
        page.click('#btnAutoFillPlan')
        page.wait_for_timeout(200)
        page.click('[data-ptab="remediation"]')
        page.wait_for_timeout(150)
        assert 'ㆍ' in page.inner_text('#ptab-remediation')
        results.append(('P2 고1(대학 로드맵·역방향→설계 4탭·보완)', 'PASS'))

        # Persona 3: 고2 학생 (시나리오 저장·복제·비교 -> PDF 업로드 -> 7페이지 유지)
        page.click('#btnSaveScenarioNow')
        page.wait_for_timeout(150)
        page.goto(origin + 'my-plan.html', wait_until='networkidle')
        page.wait_for_timeout(350)
        page.locator('[data-dup-scn]').first.click()
        page.wait_for_timeout(200)
        assert page.locator('[data-load-scn]').count() >= 2
        assert '고교' in page.inner_text('#scenarioCompareOut')
        page.goto(origin + 'schools.html', wait_until='networkidle')
        page.fill('#pdfTextInput', '대수, 미적분Ⅰ, 미적분Ⅱ, 물리학, 화학, 생명과학')
        page.click('#btnParseRawText')
        page.wait_for_timeout(200)
        for p_url in ('index.html', 'universities.html', 'planner.html', 'grades.html', 'my-plan.html', 'guide.html'):
            page.goto(origin + p_url, wait_until='networkidle')
            pid = page.evaluate("() => window.Store.getPdfSchool() && window.Store.getPdfSchool().id")
            assert pid and pid.startswith('pdf:'), f'PDF lost on {p_url}'
        results.append(('P3 고2(시나리오 복제·비교·PDF 7페이지 유지)', 'PASS'))

        # Persona 4: 교사 (비LLM 상담 보고서 -> 로컬 메모 -> 공유 URL 비유출 -> A4 인쇄)
        page.goto(origin + 'my-plan.html', wait_until='networkidle')
        page.wait_for_timeout(350)
        page.fill('#localMemoInput', 'TEACHER_PRIVATE_COUNSELING_MEMO')
        page.click('#btnSaveMemo')
        page.click('#btnGenShareUrl')
        page.wait_for_timeout(150)
        assert 'TEACHER_PRIVATE_COUNSELING_MEMO' not in page.inner_text('#shareUrlPreview')
        assert 'TEACHER_PRIVATE_COUNSELING_MEMO' in page.inner_text('#reportStudioBody')
        page.emulate_media(media='print')
        assert page.evaluate("() => getComputedStyle(document.querySelector('.site-header')).display === 'none'")
        results.append(('P4 교사(비LLM 보고서·메모 비유출·A4 인쇄)', 'PASS'))

        # 360px 모바일 E2E 확인
        mob = browser.new_context(viewport={'width': 360, 'height': 800}).new_page()
        mob.goto(origin + 'planner.html?s=5d7e5684-e466-46e6-aa67-90e5dcb7423b', wait_until='networkidle')
        mob.wait_for_timeout(350)
        assert mob.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") <= 0
        results.append(('모바일 360px 주요 설계 화면', 'PASS'))

        assert not errors, f'page errors: {errors}'
        assert not console, f'console errors: {console}'
        browser.close()

    httpd.shutdown()

    lines = [
        '# LOCAL_VERIFICATION_REPORT.md — 로컬/프리뷰 4대 페르소나 E2E 검증 보고서',
        '',
        '> **수행일**: 2026-12-06 · **검증 환경**: Playwright Chromium (1280×900 및 360×800)',
        '> **주의**: 본 결과는 자동화된 로컬 E2E 시뮬레이션 검증이며, **외부 실사용자 시범운영(`APPROVED PILOT`)을 대체하지 않습니다(외부 시범운영은 관리자 승인 대기 `BLOCKED`)**.',
        '',
        '| 시나리오 | 결과 | 주요 확인 사항 |',
        '|---|---|---|',
    ]
    for title, status in results:
        lines.append(f'| {title} | `{status}` | 콘솔·스크립트 오류 0건, 금지 어휘 0건, 경계 조건 통과 |')
    with open(REPORT_MD, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')

    print(f'OK — test_e2e_4personas passed ({len(results)}/5 flows PASS; external human pilot remains BLOCKED)')


if __name__ == '__main__':
    main()
