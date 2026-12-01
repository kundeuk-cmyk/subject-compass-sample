"""Phase 2-B 실제 브라우저 검증 — 로컬 http.server + Playwright(Chromium)
S1 수강 설계 · S2 보완 경로 · S3 브리핑 검증 · U4 모바일 3스텝 · U5 매트릭스 · U6 PDF 진행 피드백.

실행:
  LD_LIBRARY_PATH=/workspace/tmp/sysroot/usr/lib/x86_64-linux-gnu python3 scripts/18_verify_phase2b_browser.py
(Chromium 이 libnspr4.so 부재로 실패하므로 sysroot 경로를 지정해야 합니다 — UNRESOLVED_ITEMS O-03)
"""
import functools
import json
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
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def main():
    httpd, port = serve()
    origin = 'http://127.0.0.1:%d/' % port
    print('serve', origin)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={'width': 1280, 'height': 950})
        page = ctx.new_page()
        errors, console = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: console.append(m.type + ': ' + m.text) if m.type == 'error' else None)

        print('[로드]')
        resp = page.goto(origin, wait_until='networkidle')
        check('HTTP 200', resp.status == 200, resp.status)
        page.wait_for_timeout(300)
        check('스크립트 오류 없음', not errors, errors[:2])
        check('콘솔 오류 없음', not console, console[:3])
        _sd = json.load(open(os.path.join(BASE, 'data', 'schools.json')))
        _shown = page.locator('#schoolList .school-item').count()
        check('학교 %d개 중 첫 묶음 표시' % _sd['meta']['total'], _shown == min(_sd['meta']['total'], 60), _shown)
        check('대학 206개 옵션', page.locator('#uniSelect option').count() == 207,
              page.locator('#uniSelect option').count())
        check('스텝 3개 버튼', page.locator('#stepbar button.step').count() == 3)

        print('[S1·U5 공통 진입]')
        page.fill('#q', '휘문')
        page.wait_for_timeout(300)
        page.click('#schoolList .school-item')
        page.wait_for_timeout(300)
        check('보기 탭 표시(학교 선택 후)', page.locator('#viewTabs').is_visible())
        page.select_option('#uniSelect', label='서울대학교 (43)')
        page.wait_for_timeout(200)
        page.select_option('#unitSelect', index=18)
        page.wait_for_timeout(350)
        check('단일 결과 렌더', page.locator('#resultBody .res-title').count() == 1)
        facts1 = page.evaluate("() => UI.briefFacts()")
        check('비교 목록 없이도 단일 선택 브리핑 사실', facts1 and len(facts1['targets']) == 1,
              facts1 and len(facts1['targets']))

        print('[S2 보완 경로 탭]')
        # 미개설 과목이 있는 모집단위를 실제 데이터에서 찾아 적용
        found = page.evaluate("""() => {
          const sc = App.currentSchool();
          for (const u of Data.universities) {
            for (let i = 0; i < (u.units || []).length; i++) {
              const m = Match.match(sc, u.units[i]);
              if (m.totalSum.none > 0) {
                App.state.uniName = u.name; App.state.unitKey = String(i);
                App.state.result = m; UI.state.uniName = u.name;
                UI.state.unitKey = String(i); UI.state.result = m;
                return {uni: u.name, idx: i, none: m.totalSum.none};
              }
            }
          }
          return null;
        }""")
        check('미개설 과목이 있는 모집단위 선택', found and found['none'] > 0, found)
        page.click('#viewTabs [data-view="path"]')
        page.wait_for_timeout(400)
        check('보완 경로 카드', page.locator('#pathCard .rem-card').count() >= 1,
              page.locator('#pathCard .rem-card').count())
        check('기관 공고 확인 필요 고지', '기관 공고 확인 필요' in page.locator('#pathCard').inner_text())
        check('검색 대체 경로', page.locator('#pathCard a[href*="search.naver.com"]').count() >= 2)
        check('실제 기관 링크', page.locator('#pathCard a[href*="seoulhsc.sen.go.kr"], #pathCard a[href*="hscredit.kr"]').count() >= 1)
        page.screenshot(path=os.path.join(SHOT, '6-path.png'))

        print('[S1 수강 설계]')
        page.click('#viewTabs [data-view="plan"]')
        page.wait_for_timeout(400)
        check('수강 설계 카드 표시', page.locator('#planCard').is_visible())
        check('매칭 결과 카드 숨김', page.locator('#resultCard').is_hidden())
        check('학기 카드 6개', page.locator('#planCard .pl-term').count() >= 6,
              page.locator('#planCard .pl-term').count())
        check('학점 고지(과목별 확인 학점 또는 4학점 가정)',
              ('과목당 4학점' in page.locator('#planCard').inner_text())
              or ('확인된 과목별 학점' in page.locator('#planCard').inner_text()))
        # 택1 배지는 편제표에 택1 표시가 있는 학교에서 확인한다(학교 데이터에 따라 있음/없음)
        has_cond = page.evaluate("() => { var s = Data.bySchoolId[UI.state.schoolId];"
                                 " return !!(s && (s.subjects || []).some(function (x) { return x.conditional; })); }")
        if not has_cond:
            cond_name = page.evaluate("() => { var s = Data.schools.filter(function (x) {"
                                      " return (x.subjects || []).some(function (y) { return y.conditional; }); })[0];"
                                      " return s ? s.name : ''; }")
            page.fill('#q', cond_name)
            page.wait_for_timeout(300)
            page.click('#schoolList .school-item')
            page.wait_for_timeout(350)
            page.click('#viewTabs [data-view="plan"]')
            page.wait_for_timeout(350)
        check('택1 표시 배지', page.locator('#planCard .pl-subj .mini-tag').count() >= 1,
              page.locator('#planCard .pl-subj .mini-tag').count())

        # 학기 카드 펼쳐 과목 체크(기본으로 첫 학기가 펼쳐져 있음)
        if page.locator('#planCard .pl-term[open]').count() == 0:
            page.locator('#planCard .pl-term summary').first.click()
            page.wait_for_timeout(250)
        page.locator('#planCard .pl-term[open] .pl-subj').first.click()
        page.wait_for_timeout(350)
        check('과목 체크 반영', page.locator('#planCard .pl-subj input:checked').count() == 1,
              page.locator('#planCard .pl-subj input:checked').count())
        check('계획 요약에 선택 과목 수', '선택 과목' in page.locator('#planCard .plan-top').inner_text())

        page.click('#planCard [data-plan-autofill]')
        page.wait_for_timeout(400)
        auto_n = page.locator('#planCard .pl-subj input:checked').count()
        check('자동 배치로 요구 과목 추가', auto_n > 1, auto_n)
        cov_text = page.locator('#planCard .plan-cov').inner_text()
        check('확보 시뮬레이션 표', '추가하면 확보' in cov_text or '보완 경로 필요' in cov_text, cov_text[:60])
        check('URL에 계획 반영(p=)', 'p=' in page.url, page.url[-80:])

        # 새로고침해도 계획 유지
        plan_url = page.url
        page.goto(plan_url, wait_until='networkidle')
        page.wait_for_timeout(500)
        check('새로고침 후 계획 유지', page.locator('#planCard .pl-subj input:checked').count() == auto_n,
              page.locator('#planCard .pl-subj input:checked').count())
        check('새로고침 후 보기 탭 유지(수강 설계)', page.locator('#planCard').is_visible())

        # 판정 어휘 0건(수강 설계 화면)
        plan_text = page.locator('#planCard').inner_text()
        banned = [w for w in ['추천', '적합', '우수', '유리', '불리', '합격', '불합격'] if w in plan_text]
        check('판정 어휘 0건(수강 설계)', not banned, banned)
        page.screenshot(path=os.path.join(SHOT, '7-plan.png'), full_page=False)

        print('[U5 매트릭스]')
        page.click('#viewTabs [data-view="result"]')
        page.wait_for_timeout(300)
        page.fill('#uniSearch', '서울대')
        page.wait_for_timeout(300)
        page.select_option('#uniSelect', label='서울대학교 (43)')
        page.wait_for_timeout(200)
        page.select_option('#unitSelect', index=18)
        page.wait_for_timeout(250)
        page.click('#btnAddTarget')
        page.wait_for_timeout(300)
        page.fill('#uniSearch', '경희대')
        page.wait_for_timeout(250)
        page.select_option('#uniSelect', label='경희대학교 (20)')
        page.wait_for_timeout(150)
        page.select_option('#unitSelect', index=1)
        page.click('#btnAddTarget')
        page.wait_for_timeout(400)
        check('비교 화면', '지원처별 충족률' in page.locator('#resultBody').inner_text())
        check('매트릭스 필터 UI', page.locator('#resultBody [data-mx-filter]').count() == 3)
        check('열별 요약 행', page.locator('#resultBody table.matrix tfoot .mx-sum').count() >= 1)
        all_rows = page.locator('#resultBody table.matrix tbody tr').count()
        page.click('#resultBody [data-mx-filter="missing"]')
        page.wait_for_timeout(300)
        mis_rows = page.locator('#resultBody table.matrix tbody tr').count()
        check('미개설만 필터 적용', mis_rows <= all_rows, (all_rows, mis_rows))
        page.click('#resultBody [data-mx-filter="core"]')
        page.wait_for_timeout(300)
        check('공통 핵심만 필터 적용', page.locator('#resultBody table.matrix tbody tr').count() <= all_rows)
        page.click('#resultBody [data-mx-filter="all"]')
        page.wait_for_timeout(300)
        page.select_option('#mxSort', 'name')
        page.wait_for_timeout(300)
        check('정렬 선택 유지', page.locator('#mxSort').input_value() == 'name')
        page.screenshot(path=os.path.join(SHOT, '8-matrix.png'))
        page.select_option('#mxSort', 'default')
        page.wait_for_timeout(200)

        print('[모드 전환 시 보기 탭 정리]')
        page.click('#viewTabs [data-view="plan"]')
        page.wait_for_timeout(300)
        page.click('[data-mode-tab="reverse"]')
        page.wait_for_timeout(400)
        check('역방향에서 계획 탭·카드 숨김',
              page.locator('#planCard').is_hidden() and page.locator('#viewTabs').is_hidden())
        check('역방향 결과 표시', page.locator('#resultBody').is_visible())
        page.click('[data-mode-tab="school"]')
        page.wait_for_timeout(400)
        check('학교 모드 복귀 시 결과 표시', page.locator('#resultCard').is_visible() and page.locator('#viewTabs').is_visible())

        print('[S3 브리핑]')
        check('비교 결과에도 AI 버튼', page.locator('#btnAi').count() == 1)
        page.click('#btnAi')
        page.wait_for_timeout(300)
        check('브리핑 모달 열림', page.locator('#aiModal').is_visible())
        page.click('#btnAiRun')
        page.wait_for_timeout(300)
        ai_text = page.locator('#aiOutput').inner_text()
        check('키 없이 실행하면 안내', '설정' in ai_text and 'API 키' in ai_text, ai_text[:60])
        ver = page.evaluate("() => AI.PROMPT_VERSION")
        check('프롬프트 버전 상수', ver == 'phase2b-1.0.0', ver)
        facts = page.evaluate("() => UI.briefFacts()")
        check('다중 비교 사실 묶음', facts and len(facts['targets']) == 2 and facts.get('common'), facts and len(facts['targets']))
        prompt = page.evaluate("() => AI.buildPrompt(UI.briefFacts())")
        check('FACT/RULES/TASK 블록', '[FACTS]' in prompt and '[RULES]' in prompt and '[TASK]' in prompt)
        val = page.evaluate("""() => AI.validate('이 학교에는 세포와 물질대사 과목이 없습니다. 핵심 9/9입니다. 이 선택이 유리합니다.', UI.briefFacts())""")
        check('환각 검증 동작(과목·수치·어휘)',
              len(val['unknownSubjects']) >= 1 and len(val['numbers']) >= 1 and len(val['banned']) >= 1, val)
        page.keyboard.press('Escape')
        page.wait_for_timeout(200)
        check('AI 모달 Esc 닫힘', page.locator('#aiModal').is_hidden())

        print('[U6 PDF 업로드]')
        page.click('#btnUploadOpen')
        page.wait_for_timeout(300)
        check('업로드 모달', page.locator('#uploadModal').is_visible())
        page.dispatch_event('#dropZone', 'dragenter')
        page.dispatch_event('#dropZone', 'dragover')
        page.wait_for_timeout(150)
        check('드래그 오버 강조', 'is-over' in (page.get_attribute('#dropZone', 'class') or ''))
        page.dispatch_event('#dropZone', 'dragleave')
        page.wait_for_timeout(100)

        # 형식 오류
        bad = os.path.join(BASE, 'build', 'shots', 'notpdf.txt')
        with open(bad, 'w', encoding='utf-8') as fh:
            fh.write('not a pdf')
        page.set_input_files('#fileInput', bad)
        page.wait_for_timeout(500)
        check('형식 오류 안내', '형식 오류' in page.locator('#pdfResult').inner_text(), page.locator('#pdfResult').inner_text()[:60])
        check('실패 단계 표시', page.locator('#pdfSteps li.is-fail').count() == 1)
        check('대안 안내(학교알리미)', '학교알리미' in page.locator('#pdfResult').inner_text())

        # 실제 PDF (pdf.js CDN 접근 불가 시에도 단계 UI와 실패 안내가 동작해야 함)
        pdf = os.path.join(BASE, 'scratch_kj2028.pdf')
        page.set_input_files('#fileInput', pdf)
        page.wait_for_timeout(1500)
        steps = page.locator('#pdfSteps li').count()
        check('5단계 진행 UI', steps == 5, steps)
        page.wait_for_timeout(4000)
        txt = page.locator('#pdfResult').inner_text()
        ready = page.locator('#btnUsePdf').count() == 1
        failed = 'PDF를 처리하지 못했습니다' in txt or '스캔 이미지' in txt
        check('PDF 처리 성공 또는 사유 안내', ready or failed, txt[:80])
        if ready:
            page.click('#btnUsePdf')
            page.wait_for_timeout(700)
            cur = page.evaluate("() => { const s = App.currentSchool(); return s ? {name: s.name, area: s.area, n: (s.subjects||[]).length} : null; }")
            check('PDF 적용 후 학교 선택', cur and cur['area'] == 'PDF' and cur['n'] > 0, cur)
            check('PDF 학교로 매칭 화면 갱신', page.locator('#resultBody .res-head, #resultBody .empty').count() >= 1)
        else:
            page.keyboard.press('Escape')
            page.wait_for_timeout(200)
        page.screenshot(path=os.path.join(SHOT, '9-pdf.png'))

        print('[인쇄 레이아웃]')
        page.emulate_media(media='print')
        page.wait_for_timeout(200)
        st = page.evaluate("""() => {
          const g = (s) => { const el = document.querySelector(s); return el ? getComputedStyle(el).display : 'none'; };
          return {bar: g('#mobileBar'), tabs: g('#viewTabs'), result: g('#resultCard'), plan: g('#planCard')};
        }""")
        check('인쇄 시 하단바·탶 숨김', st['bar'] == 'none' and st['tabs'] == 'none', st)
        page.emulate_media(media='screen')

        print('[모바일 360px · U4]')
        m = browser.new_context(viewport={'width': 360, 'height': 780}, is_mobile=True, has_touch=True)
        mp = m.new_page()
        m_err = []
        mp.on('pageerror', lambda e: m_err.append(str(e)))
        mp.goto(origin, wait_until='networkidle')
        mp.wait_for_timeout(500)
        check('360px 가로 넘침 없음', mp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") <= 1)
        check('1단계: 학교 열만 표시', mp.locator('.col-school').is_visible() and mp.locator('.col-uni').is_hidden())
        check('하단 요약 바 고정', mp.locator('#mobileBar').is_visible())
        check('하단 바 초기 문구', '학교를 선택하세요' in mp.locator('#mbarSchool').inner_text())
        check('하단 바 버튼 비활성', mp.locator('#mbarBtn').is_disabled())
        bar_box = mp.locator('#mobileBar').bounding_box()
        check('하단 바가 화면 아래에 고정', bar_box and bar_box['y'] + bar_box['height'] >= 770, bar_box)

        mp.fill('#q', '휘문')
        mp.wait_for_timeout(300)
        mp.click('#schoolList .school-item')
        mp.wait_for_timeout(400)
        check('학교 선택 후 2단계로 이동', mp.get_attribute('body', 'data-wstep') == '2',
              mp.get_attribute('body', 'data-wstep'))
        check('2단계: 대학 열 표시', mp.locator('.col-uni').is_visible() and mp.locator('.col-school').is_hidden())
        check('하단 바에 학교명', '휘문고등학교' in mp.locator('#mbarSchool').inner_text())
        check('하단 바 요약(희망/충족)', '희망' in mp.locator('#mbarSum').inner_text())

        mp.click('#mbarBtn')
        mp.wait_for_timeout(400)
        check('하단 바 버튼으로 3단계', mp.get_attribute('body', 'data-wstep') == '3',
              mp.get_attribute('body', 'data-wstep'))
        mp.go_back()
        mp.wait_for_timeout(500)
        check('뒤로가기 → 2단계 복귀', mp.get_attribute('body', 'data-wstep') == '2',
              mp.get_attribute('body', 'data-wstep'))

        mp.select_option('#uniSelect', label='서울대학교 (43)')
        mp.wait_for_timeout(200)
        mp.select_option('#unitSelect', index=18)
        mp.wait_for_timeout(400)
        check('모집단위 선택 후 3단계 자동 이동', mp.get_attribute('body', 'data-wstep') == '3')
        check('3단계: 결과 표시', mp.locator('.col-result').is_visible())
        check('360px 결과 넘침 없음', mp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") <= 1)
        mp.screenshot(path=os.path.join(SHOT, '10-mobile-step3.png'))
        mp.go_back()
        mp.wait_for_timeout(500)
        check('뒤로가기 → 2단계(모집단위 선택 전)', mp.get_attribute('body', 'data-wstep') == '2',
              mp.get_attribute('body', 'data-wstep'))
        mp.go_forward()
        mp.wait_for_timeout(400)
        check('앞으로가기 → 3단계', mp.get_attribute('body', 'data-wstep') == '3')

        mp.reload(wait_until='networkidle')
        mp.wait_for_timeout(600)
        check('새로고침 후 선택 유지', '휘문고등학교' in mp.locator('#mbarSchool').inner_text())
        check('모바일 스크립트 오류 없음', not m_err, m_err[:2])

        mp.click('#stepbar [data-step="1"]')
        mp.wait_for_timeout(300)
        check('스텝 탭으로 1단계 이동', mp.locator('.col-school').is_visible())
        m.close()

        print('[모바일 375px]')
        m2 = browser.new_context(viewport={'width': 375, 'height': 812}, is_mobile=True, has_touch=True)
        p2 = m2.new_page()
        p2.goto(origin, wait_until='networkidle')
        p2.wait_for_timeout(400)
        check('375px 가로 넘침 없음', p2.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") <= 1)
        m2.close()

        print('[데스크톱 회귀 1024px / 경계 769px]')
        t = browser.new_context(viewport={'width': 1024, 'height': 900})
        tp = t.new_page()
        tp.goto(origin, wait_until='networkidle')
        tp.wait_for_timeout(400)
        check('1024px 3열 유지(열 숨김 없음)',
              tp.locator('.col-school').is_visible() and tp.locator('.col-uni').is_visible() and tp.locator('.col-result').is_visible())
        check('1024px 하단 바 숨김', tp.locator('#mobileBar').is_hidden())
        check('1024px 가로 넘침 없음', tp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") <= 1)
        t.close()

        t2 = browser.new_context(viewport={'width': 769, 'height': 900})
        tp2 = t2.new_page()
        tp2.goto(origin, wait_until='networkidle')
        tp2.wait_for_timeout(400)
        check('769px는 위자드 미적용(전 열 표시)',
              tp2.locator('.col-school').is_visible() and tp2.locator('.col-uni').is_visible())
        t2.close()

        check('실행 중 JS 오류 없음', not errors, errors[:3])
        browser.close()

    httpd.shutdown()
    print('\nOK — Phase 2-B 브라우저 검증 %d/%d 통과' % (sum(passed), len(passed)))
    print('스크린샷:', SHOT)


if __name__ == '__main__':
    try:
        main()
    except AssertionError as e:
        print('FAILED:', e)
        sys.exit(1)
