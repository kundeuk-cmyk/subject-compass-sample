"""라이브(GitHub Pages) 검증 — 배포본에서 사용설명서 팝업·이수 조건 판정·콘솔 오류 0 확인

  · HTTP 200 · 새 자산(conditions.js, guide.js) 로드
  · 콘솔/페이지 오류 0
  · 화면에 예전 미접속 보완 경로 문자열 0
  · 사용설명서 팝업 열기/닫기(ESC)와 '왜 만들었나요' 섹션
  · 실제 학교·모집단위 선택 시 이수 조건 개수 칩 렌더

실행:
  LD_LIBRARY_PATH=/workspace/tmp/sysroot/usr/lib/x86_64-linux-gnu python3 scripts/36_verify_live.py
"""
import os

from playwright.sync_api import sync_playwright

URL = 'https://kundeuk-cmyk.github.io/subject-compass-sample/'
SHOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'build', 'shots'))
os.makedirs(SHOT, exist_ok=True)
passed = []


def check(label, cond, extra=''):
    print('  %s %s%s' % ('✓' if cond else '✗', label, (' — ' + str(extra)) if extra else ''))
    passed.append(bool(cond))
    assert cond, label


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={'width': 1280, 'height': 950})
        page = ctx.new_page()
        errors, console = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: console.append(m.text) if m.type == 'error' else None)

        print('[라이브 로드]', URL)
        resp = page.goto(URL, wait_until='networkidle')
        check('HTTP 200', resp.status == 200, resp.status)
        page.wait_for_function('() => window.Data && Data.matchIndexLoaded === true', timeout=20000)
        check('새 자산 로드(Guide·Condition)', page.evaluate('() => !!window.Guide && !!window.Condition'))
        check('스크립트 오류 0', not errors, errors[:2])
        check('콘솔 오류 0', not console, console[:3])
        OLD_NAME = '\uad50\uc2e4\uc628\ub2f7'
        OLD_DOMAIN = 'cla' + 'sson'
        check('예전 미접속 보완 경로 문자열 0', OLD_NAME not in page.content() and OLD_DOMAIN not in page.content().lower())

        print('[사용설명서]')
        check('헤더 버튼 표시', page.locator('#btnGuide').is_visible())
        page.click('#btnGuide')
        page.wait_for_timeout(300)
        body = page.locator('#guideModal').inner_text()
        check('팝업 열림', page.locator('#guideModal').is_visible())
        check('왜 만들었나요 섹션', '왜 만들었나요' in body and '2022 개정 교육과정과 고교학점제' in body)
        check('3단계·배지 안내', '어떻게 보나요' in body and '직접 확인 필요' in body)
        check('이수 조건 안내', '이수 조건 2/3과목' in body)
        page.screenshot(path=os.path.join(SHOT, 'p4-live-guide.png'))
        page.keyboard.press('Escape')
        page.wait_for_timeout(250)
        check('ESC 로 닫힘', page.locator('#guideModal').is_hidden())

        print('[이수 조건 판정 — 라이브]')
        sid = page.evaluate("""() => {
          var s = Data.schools.filter(function (x) {
            return x.area === '서울' && x.dataStatus === 'verified' && x.subjCount > 30;
          })[0];
          return s ? s.id : null;
        }""")
        check('검증 학교 확보', bool(sid), sid)
        page.evaluate('(id) => App.selectSchool(id)', sid)
        page.wait_for_function('() => { var s = App.currentSchool(); return s && (s._detail || s._uploaded); }', timeout=15000)
        label = page.evaluate("""() => {
          var u = Data.universities.filter(function (x) { return x.name === '가톨릭대학교'; })[0];
          return u ? u.name + ' (' + u.units.length + ')' : null;
        }""")
        check('대학 옵션 확인', bool(label), label)
        page.select_option('#uniSelect', label=label)
        page.wait_for_timeout(400)
        target = page.evaluate("""() => {
          var u = Data.findUniversity('가톨릭대학교');
          var idx = -1;
          u.units.forEach(function (x, i) {
            if (idx === -1 && Condition.parseUnit(x).some(function (c) { return c.mode === 'group' && c.group === '수학'; })) idx = i;
          });
          return idx;
        }""")
        check('정형 조건 모집단위', target >= 0, target)
        page.select_option('#unitSelect', value=str(target))
        page.wait_for_timeout(600)
        res = page.locator('#resultBody').inner_text()
        check('이수 조건 개수 판정 블록', '이수 조건 개수 판정' in res)
        check('조건 칩 렌더', page.locator('#resultBody .cond-chip').count() >= 1,
              page.locator('#resultBody .cond-chip').count())
        check('결과에 NaN 없음', 'NaN' not in res)
        page.locator('#resultBody .cond-block').scroll_into_view_if_needed()
        page.wait_for_timeout(300)
        page.screenshot(path=os.path.join(SHOT, 'p4-live-condition.png'))

        print('[보완 경로 — 라이브]')
        page.click('#viewTabs [data-view="path"]')
        page.wait_for_timeout(500)
        path = page.locator('#pathCard').inner_text()
        check('보완 경로 탭 렌더', '보완 경로' in path)
        links = page.evaluate("""() => Array.from(document.querySelectorAll('#pathCard a[target="_blank"]'))
          .map(function (a) { return a.href; })""")
        check('공식 링크 표시', any('hscredit.kr' in u for u in links), links[:4])
        check('미접속 보완 경로 링크 없음', not any(OLD_DOMAIN in u for u in links))
        check('마지막까지 오류 0', not errors and not console, (errors[:2], console[:3]))
        browser.close()

    print('\nOK — 라이브 검증 %d건 통과' % len(passed))


if __name__ == '__main__':
    main()
