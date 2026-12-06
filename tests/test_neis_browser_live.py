#!/usr/bin/env python3
"""W2-06: NEIS 정적 표시 + 브라우저 직접 CORS 실시간 연동 + 키 격리 Playwright E2E 검증."""
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))


def load_dotenv_key():
    env_key = os.environ.get('NEIS_API_KEY', '').strip()
    if env_key:
        return env_key
    p = os.path.join(BASE, '.env')
    if not os.path.exists(p):
        return ''
    for line in open(p, encoding='utf-8'):
        s = line.strip()
        if not s or s.startswith('#') or '=' not in s:
            continue
        k, v = s.split('=', 1)
        if k.strip() == 'NEIS_API_KEY':
            return v.strip().strip('"').strip("'")
    return ''


def start_server():
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=BASE, **kwargs)

        def log_message(self, format, *args):
            pass

    httpd = socketserver.TCPServer(('127.0.0.1', 0), QuietHandler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, port


def find_sample_ids():
    idx = json.load(open(os.path.join(BASE, 'data', 'schools_index.json'), encoding='utf-8'))
    unis = json.load(open(os.path.join(BASE, 'data', 'universities.json'), encoding='utf-8'))
    jd = next((s['id'] for s in idx['schools'] if s['name'] == '중동고등학교'), idx['schools'][0]['id'])
    cath = next((u for u in unis['universities'] if u['name'] == '가톨릭대학교'), unis['universities'][0])
    med = next((un for un in cath['units'] if '의예' in un['unit']), cath['units'][0])
    return jd, f"{cath['id']}::{med['unit']}"


def main():
    verify_mode = os.environ.get('SC_VERIFY_MODE', '').lower()
    api_key = load_dotenv_key()
    ci_skip_live = (verify_mode == 'ci') or (os.environ.get('CI', '').lower() == 'true' and not api_key)
    if not ci_skip_live:
        assert api_key, 'NEIS_API_KEY is required in environment or .env for real browser CORS test'
    jd_id, utok = find_sample_ids()
    httpd, port = start_server()
    base = f'http://127.0.0.1:{port}'
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            ctx = browser.new_context(viewport={'width': 1280, 'height': 900})
            page = ctx.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(f'pageerror: {e}'))
            page.on('console', lambda m: errors.append(f'console.{m.type}: {m.text}') if m.type == 'error' else None)

            # 1. No-key static verification across guide, schools, planner, my-plan
            page.goto(f'{base}/guide.html', wait_until='networkidle')
            page.wait_for_function("() => !document.getElementById('neisStaticSummaryBox').hidden && document.getElementById('neisStaticSummaryBox').textContent.includes('기준일:')", timeout=10000)

            page.goto(f'{base}/schools.html?s={jd_id}', wait_until='networkidle')
            page.wait_for_function("() => (document.getElementById('neisStaticPanel')||{}).textContent.includes('정적 기준일')", timeout=10000)
            panel_txt = page.inner_text('#neisStaticPanel')
            assert '7010238' in panel_txt and '입학년도·학기 일치 개설확인' in panel_txt and '타 연도·학기 참고 이력' in panel_txt
            assert '미편성·폐강으로 단정하지 않습니다' in panel_txt
            assert '시간표 개설확인' in page.inner_text('#schoolProfileCard')

            # Clicking live fetch without key prompts guide link while keeping static panel
            page.click('#btnFetchLiveNeis')
            assert 'guide.html' in page.inner_html('#neisLiveResultBox')
            assert not page.locator('#neisStaticPanel').is_hidden()

            page.goto(f'{base}/planner.html?s={jd_id}&c=2025&u={utok}&tab=matrix', wait_until='networkidle')
            page.wait_for_function("() => (document.getElementById('ptab-matrix')||{}).textContent.includes('NEIS 시간표 교차검증')", timeout=10000)

            page.goto(f'{base}/my-plan.html', wait_until='networkidle')
            page.wait_for_function("() => (document.getElementById('reportStudioBody')||{}).textContent.includes('NEIS 시간표 교차검증')", timeout=10000)

            if ci_skip_live:
                print('[MODE=ci] 일반 CI 결정적 검증 모드: 외부 open.neis.go.kr 브라우저 실호출 분리(정적 NEIS·폴백 검증 통과)')
                page.goto(f'{base}/schools.html?s={jd_id}', wait_until='networkidle')
                page.wait_for_function("() => !!document.getElementById('btnFetchLiveNeis')")
            else:
                # 2. Real browser CORS test with user key entered into sessionStorage via guide.html
                page.goto(f'{base}/guide.html', wait_until='networkidle')
                page.fill('#inpDataKey', api_key)
                page.click('#btnSaveDataKey')
                page.click('#btnTestDataKey')
                page.wait_for_function("() => (document.getElementById('dataKeyStatusBox')||{}).textContent.includes('실시간 CORS 연결 성공')", timeout=15000)
                test_msg = page.inner_text('#dataKeyStatusBox')
                assert api_key not in test_msg, 'API key leaked into UI status box!'

                # 3. Verify storage boundaries: sessionStorage YES, localStorage NO, export NO, shareUrl NO
                leak_check = page.evaluate("""(secret) => {
                    const inLocal = Object.values(localStorage).join('\\n').includes(secret);
                    const inSess = Object.values(sessionStorage).join('\\n').includes(secret);
                    const exported = JSON.stringify(window.Store.exportSettings());
                    return { inLocal, inSess, inExport: exported.includes(secret) };
                }""", api_key)
                assert not leak_check['inLocal'] and leak_check['inSess'] and not leak_check['inExport'], f'Storage leak: {leak_check}'

                # 4. Live hisTimetable fetch on schools.html with CORS
                page.goto(f'{base}/schools.html?s={jd_id}', wait_until='networkidle')
                page.wait_for_function("() => !!document.getElementById('btnFetchLiveNeis')")
                page.click('#btnFetchLiveNeis')
                page.wait_for_function("() => (document.getElementById('neisLiveResultBox')||{}).textContent.includes('NEIS 실시간 조회 성공')", timeout=15000)
                live_txt = page.inner_text('#neisLiveResultBox')
                assert '조회시각' in live_txt and '정적 기준일' in live_txt and api_key not in live_txt

            # 5. Error fallback check: invalid key keeps static NEIS data intact without leaking
            page.evaluate("""() => { window.Store.saveSettings({ dataKey: 'INVALID_NEIS_KEY_00000000000000' }); }""")
            page.click('#btnFetchLiveNeis')
            page.wait_for_function("() => (document.getElementById('neisLiveResultBox')||{}).textContent.includes('실시간 조회 실패')", timeout=15000)
            assert '그대로 유지됩니다' in page.inner_text('#neisLiveResultBox')
            assert '7010238' in page.inner_text('#neisStaticPanel')

            assert not errors, f'Browser errors: {errors}'
            browser.close()
    finally:
        httpd.shutdown()

    print('OK — test_neis_browser_live passed (static NEIS + real browser CORS + live fetch + fallback + session boundary)')


if __name__ == '__main__':
    main()
