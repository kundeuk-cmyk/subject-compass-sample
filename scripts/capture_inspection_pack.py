#!/usr/bin/env python3
"""Stage 5: Populated 9-view x 2-viewport (18 PNG) inspection pack + A4 report PDF generator."""
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SHOT_DIR = os.path.join(BASE, 'build', 'shots', 'inspection')
PDF_PATH = os.path.join(BASE, 'build', 'qa', 'sample_report_a4.pdf')


def start_server():
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=BASE, **kwargs)

        def log_message(self, format, *args):
            pass

    httpd = socketserver.TCPServer(('127.0.0.1', 0), QuietHandler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


def find_sample_ids():
    idx = json.load(open(os.path.join(BASE, 'data', 'schools_index.json'), encoding='utf-8'))
    unis = json.load(open(os.path.join(BASE, 'data', 'universities.json'), encoding='utf-8'))
    s1 = next((s['id'] for s in idx['schools'] if s['name'] == '중동고등학교'), idx['schools'][0]['id'])
    s2 = next((s['id'] for s in idx['schools'] if s['name'] == '대원외국어고등학교'), idx['schools'][1]['id'])
    cath = next((u for u in unis['universities'] if u['name'] == '가톨릭대학교'), unis['universities'][0])
    med = next((un for un in cath['units'] if '의예' in un['unit']), cath['units'][0])
    utok = f"{cath['id']}::{med['unit']}"
    return s1, s2, utok


def capture_viewport(browser, base_url, s1, s2, utok, vp_name, width, height, make_pdf=False):
    ctx = browser.new_context(viewport={'width': width, 'height': height})
    page = ctx.new_page()
    errors = []
    page.on('pageerror', lambda e: errors.append(f'{vp_name} pageerror: {e}'))
    page.on('console', lambda m: errors.append(f'{vp_name} console.{m.type}: {m.text}') if m.type == 'error' else None)

    saved = []

    def snap(slug, full=True):
        out = os.path.join(SHOT_DIR, f'{slug}_{vp_name}.png')
        page.wait_for_timeout(200)
        page.screenshot(path=out, full_page=full)
        assert os.path.exists(out) and os.path.getsize(out) > 5000, f'Screenshot missing/tiny: {out}'
        saved.append(out)

    # 1. index
    page.goto(f'{base_url}/index.html', wait_until='networkidle')
    page.wait_for_function("() => /\\d/.test((document.getElementById('statSchools')||{}).textContent||'')")
    page.fill('#homeUnifiedSearch', '컴퓨터')
    page.wait_for_function("() => (document.getElementById('homeSearchResults')||{}).innerHTML.includes('대학교')")
    snap('01_index')

    # 2. schools_profile
    page.goto(f'{base_url}/schools.html?s={s1}', wait_until='networkidle')
    page.wait_for_function("() => (document.getElementById('schoolProfileCard')||{}).textContent.includes('중동고등학교')")
    page.click('#btnAddCompare')
    snap('02_schools_profile')

    # 3. schools_compare (add 2nd school & scroll to comparison)
    page.goto(f'{base_url}/schools.html?s={s2}', wait_until='networkidle')
    page.wait_for_function("() => (document.getElementById('schoolProfileCard')||{}).textContent.includes('대원외국어고등학교')")
    page.click('#btnAddCompare')
    page.wait_for_function("() => (document.getElementById('schoolCompareBody')||{}).innerHTML.includes('table')")
    page.evaluate('window.scrollTo(0, 0)')
    snap('03_schools_compare')

    # 4. universities_roadmap
    page.goto(f'{base_url}/universities.html', wait_until='networkidle')
    page.click('[data-utab="roadmaps"]')
    page.wait_for_function("() => (document.getElementById('utab-roadmaps')||{}).innerHTML.includes('table')")
    snap('04_universities_roadmap')

    # 5. universities_reverse
    page.click('[data-utab="reverse"]')
    page.wait_for_function("() => document.querySelectorAll('#revUnitSelect option').length > 0")
    page.wait_for_function("() => (document.getElementById('revSchoolOut')||{}).innerHTML.includes('table')")
    snap('05_universities_reverse')

    # 6. planner
    page.goto(f'{base_url}/planner.html?s={s1}&c=2025&u={utok}&tab=feasibility', wait_until='networkidle')
    page.wait_for_function("() => (document.getElementById('ptab-feasibility')||{}).innerHTML.includes('badge')")
    snap('06_planner_feasibility')

    # 7. grades
    page.goto(f'{base_url}/grades.html', wait_until='networkidle')
    page.fill('#grSubjSearch', '미적분Ⅱ')
    page.wait_for_function("() => (document.getElementById('grBoundaryTable')||{}).innerHTML.includes('table')")
    snap('07_grades')

    # 8. my-plan report (+ A4 PDF on desktop pass)
    page.goto(f'{base_url}/my-plan.html', wait_until='networkidle')
    page.wait_for_function("() => (document.getElementById('reportStudioBody')||{}).textContent.includes('중동고등학교')")
    page.evaluate('window.scrollTo(0, 0)')
    snap('08_my_plan_report')
    if make_pdf:
        os.makedirs(os.path.dirname(PDF_PATH), exist_ok=True)
        page.emulate_media(media='print')
        page.pdf(path=PDF_PATH, format='A4', print_background=True, margin={'top': '14mm', 'right': '14mm', 'bottom': '14mm', 'left': '14mm'})
        page.emulate_media(media='screen')
        assert os.path.exists(PDF_PATH) and os.path.getsize(PDF_PATH) > 10000, f'A4 PDF tiny/missing: {PDF_PATH}'

    # 9. guide
    page.goto(f'{base_url}/guide.html', wait_until='networkidle')
    page.wait_for_function("() => document.querySelectorAll('main section, main .card').length > 0")
    snap('09_guide')

    assert not errors, f'Errors during {vp_name} inspection capture: {errors}'
    ctx.close()
    return saved


def main():
    os.makedirs(SHOT_DIR, exist_ok=True)
    s1, s2, utok = find_sample_ids()
    httpd, port = start_server()
    base_url = f'http://127.0.0.1:{port}'
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            d_files = capture_viewport(browser, base_url, s1, s2, utok, 'desktop', 1280, 900, make_pdf=True)
            m_files = capture_viewport(browser, base_url, s1, s2, utok, 'mobile', 360, 800, make_pdf=False)
            browser.close()
    finally:
        httpd.shutdown()
    print(f'OK — Captured {len(d_files) + len(m_files)} inspection screenshots + A4 PDF ({os.path.getsize(PDF_PATH)//1024}KB)')


if __name__ == '__main__':
    main()
