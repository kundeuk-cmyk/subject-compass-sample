"""사용설명서 팝업 · 미접속 보완 경로 제거 · 링크 · 이수 조건 개수 판정 브라우저 검증

확인 항목
  · 헤더 '사용설명서' → 모달 열기(왜 만들었나요/무엇/3단계/배지), ✕·배경·ESC 닫기
  · 데스크톱·360px 모바일에서 넘침 0, 모달 내부 스크롤
  · 예전 미접속 보완 경로 문자열 0건(화면·링크), 보완 경로에 살아 있는 공식 링크
  · 이수 조건 개수 판정 표시(충족/부족/개별 확인)와 수강 설계 반영
  · 콘솔·페이지 오류 0
  · 스크린샷 build/shots/p4-guide-modal.png, p4-guide-modal-mobile.png, p4-condition-count.png

실행:
  LD_LIBRARY_PATH=/workspace/tmp/sysroot/usr/lib/x86_64-linux-gnu python3 scripts/34_verify_guide_browser.py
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


def pick_school(page, area='서울'):
    """서울 검증 학교 중 과목이 많은 학교를 고른다."""
    return page.evaluate("""(area) => {
      var s = Data.schools.filter(function (x) {
        return x.area === area && x.dataStatus === 'verified' && x.subjCount > 30;
      })[0];
      return s ? s.id : null;
    }""", area)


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
        page.on('console', lambda m: console.append(m.text) if m.type == 'error' else None)

        print('[로드]')
        resp = page.goto(origin, wait_until='networkidle')
        check('HTTP 200', resp.status == 200, resp.status)
        page.wait_for_function('() => window.Data && Data.matchIndexLoaded === true', timeout=10000)
        check('스크립트 오류 없음', not errors, errors[:2])
        check('콘솔 오류 없음', not console, console[:3])
        check('Guide 전역 로드', page.evaluate('() => !!window.Guide && !!window.Condition'))
        page_text = page.content()
        OLD_NAME = '\uad50\uc2e4\uc628\ub2f7'
        OLD_DOMAIN = 'cla' + 'sson'
        check('페이지에 예전 미접속 경로 문자열 없음',
              (OLD_NAME not in page_text) and (OLD_DOMAIN not in page_text.lower()))

        print('[사용설명서 — 열기·닫기]')
        check('헤더 사용설명서 버튼 보임', page.locator('#btnGuide').is_visible())
        check('팝업 처음엔 닫힘', page.locator('#guideModal').is_hidden())
        page.click('#btnGuide')
        page.wait_for_timeout(250)
        check('팝업 열림', page.locator('#guideModal').is_visible())
        check('배경 표시', page.locator('#guideBackdrop').is_visible())
        body = page.locator('#guideModal').inner_text()
        for label, needle in (
                ('왜 만들었나요 섹션', '왜 만들었나요'),
                ('2022 개정·고교학점제 배경', '2022 개정 교육과정과 고교학점제'),
                ('학교마다 다른 개설 과목', '고등학교마다 실제로 편성·개설한 선택과목이 서로 다릅니다'),
                ('공시 파일·대교협 대조 어려움', '학교알리미 공시 파일(PDF·HWP)'),
                ('무엇을 하는 곳인가요', '무엇을 하는 곳인가요'),
                ('3단계 안내', '어떻게 보나요'),
                ('배지 5종', '직접 확인 필요'),
                ('미지정 vs 미확인', '이수 제한 없음'),
                ('이수 조건 안내', '이수 조건 2/3과목'),
                ('개인정보 안내', '로그인·회원가입이 없습니다')):
            check(label, needle in body, needle)
        check('모달 내부 스크롤 가능', page.evaluate(
            "() => { var b = document.querySelector('#guideModal .modal-body'); return b.scrollHeight > b.clientHeight; }"))
        page.screenshot(path=os.path.join(SHOT, 'p4-guide-modal.png'))
        page.click('#btnGuideClose')
        page.wait_for_timeout(200)
        check('✕ 로 닫힘', page.locator('#guideModal').is_hidden())

        page.click('#btnGuide')
        page.wait_for_timeout(200)
        page.keyboard.press('Escape')
        page.wait_for_timeout(200)
        check('ESC 로 닫힘', page.locator('#guideModal').is_hidden())

        page.click('#btnGuideHero')
        page.wait_for_timeout(200)
        check('히어로 버튼으로 열림', page.locator('#guideModal').is_visible())
        page.mouse.click(6, 500)
        page.wait_for_timeout(200)
        check('배경 클릭으로 닫힘', page.locator('#guideModal').is_hidden())

        print('[미접속 보완 경로 제거 · 링크]')
        links = page.evaluate("""() => {
          var s = Data.schools.filter(function (x) { return x.area === '서울'; })[0];
          var r = Remediation.forSchool(s);
          return {insts: r.list.map(function (i) { return {id: i.id, url: i.url, ok: i.linkStatus}; }),
                  links: (r.links || []).map(function (l) { return l.url; }),
                  html: Remediation.cardsHtml(['미적분Ⅱ'], s, {})};
        }""")
        check('보완 기관 링크 모두 ok', all(i['ok'] == 'ok' for i in links['insts']), links['insts'])
        check('전국 포털 hscredit.kr 수록', any('hscredit.kr' in i['url'] for i in links['insts']))
        check('서울 지역 바로가기 표시', len(links['links']) >= 2, links['links'])
        check('보완 경로 카드에 예전 미접속 경로 없음',
              OLD_NAME not in links['html'] and OLD_DOMAIN not in links['html'].lower())
        check('보완 카드에 기본정보·링크', 'rem-card' in links['html'] and 'href="https://www.hscredit.kr/sido"' in links['html'])

        sid = pick_school(page)
        check('서울 검증 학교 선택 가능', bool(sid), sid)
        page.evaluate('(id) => App.selectSchool(id)', sid)
        page.wait_for_function('() => { var s = App.currentSchool(); return s && (s._detail || s._uploaded); }', timeout=10000)
        page.select_option('#uniSelect', label=page.evaluate(
            "() => { var u = Data.universities.filter(function (x) { return x.name === '가톨릭대학교'; })[0];"
            " return u.name + ' (' + u.units.length + ')'; }"))
        page.wait_for_timeout(300)

        print('[이수 조건 개수 판정 — 단일 매칭]')
        target = page.evaluate("""() => {
          var u = Data.findUniversity('가톨릭대학교');
          var idx = -1;
          u.units.forEach(function (x, i) {
            if (idx === -1 && Condition.parseUnit(x).some(function (c) { return c.mode === 'group' && c.group === '수학'; })) idx = i;
          });
          return idx;
        }""")
        check('정형 개수 조건이 있는 모집단위', target >= 0, target)
        page.select_option('#unitSelect', value=str(target))
        page.wait_for_timeout(600)
        res = page.locator('#resultBody').inner_text()
        check('결과에 이수 조건 개수 판정 블록', '이수 조건 개수 판정' in res, res[:120].replace('\n', ' | '))
        chips = page.locator('#resultBody .cond-chip')
        check('조건 칩 표시', chips.count() >= 1, chips.count())
        chip_texts = [chips.nth(i).inner_text() for i in range(chips.count())]
        check('충족/부족/개별 확인 형식', any(('/' in t and '과목' in t) or '개별 확인' in t or '학점' in t for t in chip_texts),
              chip_texts[:5])
        check('조건 원문 함께 표시', page.locator('#resultBody .cond-raw').count() >= 1)
        check('결과에 NaN 없음', 'NaN' not in res)
        page.locator('#resultBody .cond-block').scroll_into_view_if_needed()
        page.wait_for_timeout(300)
        page.screenshot(path=os.path.join(SHOT, 'p4-condition-count.png'))
        print('   칩:', chip_texts[:4])

        print('[이수 조건 — 수강 설계(계획 기준)]')
        page.click('#viewTabs [data-view="plan"]')
        page.wait_for_timeout(400)
        plan = page.locator('#planCard').inner_text()
        check('수강 설계에 조건 열', '이수 조건' in plan and '계획 기준' in plan, plan[:100].replace('\n', ' | '))
        page.click('#viewTabs [data-view="result"]')
        page.wait_for_timeout(200)

        print('[다중 비교 — 조건 표]')
        page.click('#btnAddTarget')
        page.wait_for_timeout(200)
        page.select_option('#unitSelect', value=str((target + 1) % max(1, page.locator('#unitSelect option').count() - 1)))
        page.wait_for_timeout(250)
        page.click('#btnAddTarget')
        page.wait_for_timeout(400)
        cmp = page.locator('#resultBody').inner_text()
        check('비교 화면에 과목 개수 표시', '과목 개수' in cmp and page.locator('#resultBody .cmp-cond .cond-chip').count() >= 1,
              page.locator('#resultBody .cmp-cond .cond-chip').count())
        check('비교 조건 표 렌더', page.locator('#condBlock').count() >= 1)

        print('[대학·학과 → 고교 찾기]')
        page.click('[data-mode-tab="reverse"]')
        page.wait_for_timeout(300)
        rev = page.locator('#resultBody').inner_text()
        check('역방향 결과 렌더', '.rev-card' and page.locator('.rev-card').count() > 0)
        check('역방향에 판정 어휘 없음', not any(w in rev for w in ('유불리', '합격 가능')))
        page.click('[data-mode-tab="school"]')
        page.wait_for_timeout(200)

        print('[360px 모바일]')
        m = browser.new_context(viewport={'width': 360, 'height': 780}, is_mobile=True, has_touch=True)
        mp = m.new_page()
        merr, mcon = [], []
        mp.on('pageerror', lambda e: merr.append(str(e)))
        mp.on('console', lambda msg: mcon.append(msg.text) if msg.type == 'error' else None)
        mp.goto(origin, wait_until='networkidle')
        mp.wait_for_function('() => window.Data && Data.matchIndexLoaded === true', timeout=10000)
        mp.wait_for_timeout(300)
        ov = mp.evaluate('() => document.documentElement.scrollWidth - document.documentElement.clientWidth')
        check('360px 기본 넘침 없음', ov <= 1, ov)
        check('360px 헤더 사용설명서 버튼 보임', mp.locator('#btnGuide').is_visible())
        mp.click('#btnGuide')
        mp.wait_for_timeout(300)
        check('360px 팝업 열림', mp.locator('#guideModal').is_visible())
        mov = mp.evaluate('() => document.documentElement.scrollWidth - document.documentElement.clientWidth')
        check('360px 팝업 열어도 가로 넘침 없음', mov <= 1, mov)
        ms = mp.evaluate("() => { var b = document.querySelector('#guideModal .modal-body');"
                         " return {sh: b.scrollHeight, ch: b.clientHeight, w: b.clientWidth, sw: b.scrollWidth}; }")
        check('360px 팝업 내부 세로 스크롤', ms['sh'] > ms['ch'], ms)
        check('360px 팝업 내부 가로 넘침 없음', ms['sw'] <= ms['w'] + 1, ms)
        check('360px 팝업 폭이 화면 폭', mp.evaluate("() => Math.round(document.getElementById('guideModal').getBoundingClientRect().width)") <= 360)
        mp.screenshot(path=os.path.join(SHOT, 'p4-guide-modal-mobile.png'))
        mp.keyboard.press('Escape')
        mp.wait_for_timeout(250)
        check('360px ESC 로 닫힘', mp.locator('#guideModal').is_hidden())
        check('360px 페이지 오류 없음', not merr, merr[:2])
        check('360px 콘솔 오류 없음', not mcon, mcon[:3])

        check('마지막까지 JS 오류 없음', not errors, errors[:2])
        check('마지막까지 콘솔 오류 없음', not console, console[:3])
        browser.close()
    httpd.shutdown()
    print('\nOK — 사용설명서·보완 경로·이수 조건 브라우저 검증 %d건 통과' % len(passed))
    print('스크린샷:', SHOT)


if __name__ == '__main__':
    main()
