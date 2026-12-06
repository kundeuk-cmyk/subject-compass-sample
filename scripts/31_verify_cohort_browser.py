"""입학년도 버전 공존 · partial 무손실 보존 — 실제 브라우저 검증 (V2 7페이지 IA 정정본 — DEC-008)."""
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
    meta = json.load(open(os.path.join(BASE, 'data', 'schools_index.json'), encoding='utf-8'))['meta']
    with_v, partial_null = None, None
    for _, slug in meta['areaSlug'].items():
        doc = json.load(open(os.path.join(BASE, 'data', 'schools', slug + '.json'), encoding='utf-8'))
        for s in doc['schools']:
            if s['dataStatus'] == 'partial' and not s.get('cohortYear') and not s.get('versions') and len(s.get('subjects') or []) >= 20:
                if not partial_null:
                    partial_null = s
            if s['dataStatus'] == 'verified' and '2026' in (s.get('versions') or {}) and len(s['versions']['2026']['subs']) >= 20:
                if not with_v:
                    with_v = s
            if with_v and partial_null:
                return with_v, partial_null
    return with_v, partial_null


def main():
    school_y, school_partial_null = pick_schools()
    httpd, port = serve()
    origin = 'http://127.0.0.1:%d/' % port

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={'width': 1280, 'height': 950})
        page = ctx.new_page()
        errors, console = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: console.append(m.text) if m.type == 'error' else None)

        resp = page.goto(f'{origin}planner.html?s={school_y["id"]}&c=2025', wait_until='networkidle')
        check('HTTP 200', resp.status == 200)
        page.wait_for_timeout(500)
        check('스크립트 오류 없음', not errors, errors[:2])
        check('콘솔 오류 없음', not console, console[:2])
        check('입학년도 선택기 4개 옵션', page.locator('#plCohortSelect option').count() == 4)
        check('URL ?c=2025 복원', page.locator('#plCohortSelect').input_value() == '2025')
        check('연도 버전 학교 이름 표시', school_y['name'] in page.inner_text('#plSchoolActiveLabel'))

        page.select_option('#plCohortSelect', '2027')
        page.wait_for_timeout(200)
        check('2027 선택 시 2028 참고 기준 안내 표시', '2028' in page.inner_text('#plNoticeBanner'))
        page.click('#btnAddTargetUnit')
        page.wait_for_timeout(300)
        for tab in ('feasibility', 'grid', 'matrix'):
            page.click(f'[data-ptab="{tab}"]')
            page.wait_for_timeout(150)
        check('수강계획·매칭 탭 정상 동작', len(page.inner_text('#ptab-matrix')) > 20)
        page.screenshot(path=os.path.join(SHOT, 'p4-cohort-versions.png'))

        # cohortYear=null partial 학교 과목 보존 확인 (BUG-01)
        page.goto(f'{origin}schools.html?s={school_partial_null["id"]}', wait_until='networkidle')
        page.wait_for_timeout(500)
        check('partial cohortYear=null 과목 테이블 보존',
              page.locator('#schoolProfileCard table tbody tr').count() == len(school_partial_null['subjects']))

        # 360px 모바일
        mob = browser.new_context(viewport={'width': 360, 'height': 800}).new_page()
        mob.goto(f'{origin}planner.html?s={school_y["id"]}&c=2026', wait_until='networkidle')
        mob.wait_for_timeout(300)
        ov = mob.evaluate('() => document.documentElement.scrollWidth - window.innerWidth')
        check('360px 모바일 넘침 0', ov <= 0, ov)

        browser.close()

    httpd.shutdown()
    print('\nOK — 입학년도 버전 브라우저 검증 %d건 통과' % len(passed))


if __name__ == '__main__':
    main()
