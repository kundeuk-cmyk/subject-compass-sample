"""3단계 주요 대학 권장과목 보완 — 실제 브라우저 검증(로컬 http.server + Playwright)

확인 항목
  · 새로 반영한 대학이 대학 선택기에서 상태 라벨과 함께 보이는가
      - 이화여자대학교 25개 모집단위(입학처 원문 파싱) · 한국교원대학교 6개
      - 숙명여자대학교 '확인 필요'(선택교과맵 그림) · 세종대학교 '권장과목 미지정'
  · 모집단위 선택 시 권장과목·출처 표기가 화면에 나오는가(이화여대 의예과/수학과)
  · 미지정 대학은 "왜 없는지" 사유 문구가 보이는가
  · 360px 모바일에서 가로 넘침 0 · 콘솔/페이지 오류 0 · 판정 어휘 0
  · 스크린샷: build/shots/p4-univ-expansion.png

실행:
  LD_LIBRARY_PATH=/workspace/tmp/sysroot/usr/lib/x86_64-linux-gnu python3 scripts/33_verify_univ_browser.py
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


def main():
    unis = {u['name']: u for u in json.load(open(os.path.join(BASE, 'data', 'universities.json'),
                                                encoding='utf-8'))['universities']}
    ewha, knue = unis['이화여자대학교'], unis['한국교원대학교']
    sook, sejong = unis['숙명여자대학교'], unis['세종대학교']
    print('이화여대 모집단위', len(ewha['units']), '/ 교원대', len(knue['units']),
          '/ 숙명', sook['specStatus'], '/ 세종', sejong['specStatus'])

    httpd, port = serve()
    origin = 'http://127.0.0.1:%d/' % port

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={'width': 1280, 'height': 950})
        page = ctx.new_page()
        errors, console = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: console.append(m.text) if m.type == 'error' else None)

        print('[기본 로드]')
        resp = page.goto(origin, wait_until='networkidle')
        check('HTTP 200', resp.status == 200, resp.status)
        page.wait_for_function('() => window.Data && Data.matchIndexLoaded === true', timeout=9000)
        check('스크립트 오류 없음', not errors, errors[:2])
        check('콘솔 오류 없음', not console, console[:3])
        check('대학 206교 로드', page.evaluate('() => Data.universities.length') == 206,
              page.evaluate('() => Data.universities.length'))

        print('[대학 선택기 상태 라벨]')
        opts = page.locator('#uniSelect option').all_inner_texts()
        joined = ' | '.join(opts)
        check('이화여자대학교 25개 표기', any('이화여자대학교 (25)' in o for o in opts),
              [o for o in opts if '이화여자대학교' in o][:1])
        check('한국교원대학교 6개 표기', any('한국교원대학교 (6)' in o for o in opts),
              [o for o in opts if '한국교원대학교' in o][:1])
        check('숙명여자대학교 확인 필요 표기', any('숙명여자대학교' in o and '확인 필요' in o for o in opts),
              [o for o in opts if '숙명여자대학교' in o][:1])
        check('세종대학교 권장과목 미지정 표기',
              any('세종대학교' in o and '권장과목 미지정' in o for o in opts),
              [o for o in opts if '세종대학교' in o][:1])

        print('[조회용 고등학교 선택]')
        sid = page.evaluate("""() => {
          var s = Data.schools.filter(function (x) { return x.area === '서울' && x.dataStatus === 'verified' && x.subjCount >= 30; })[0];
          return s ? s.id : null;
        }""")
        page.evaluate("(id) => App.selectSchool(id)", sid)
        page.wait_for_function('() => { var s = App.currentSchool(); return s && s._detail; }', timeout=9000)
        page.wait_for_timeout(300)
        check('서울 검증 학교 선택', page.evaluate('() => !!App.currentSchool()'))

        print('[이화여자대학교 — 입학처 원문 파싱]')
        page.fill('#uniSearch', '이화여')
        page.wait_for_timeout(300)
        page.select_option('#uniSelect', value='이화여자대학교')
        page.wait_for_timeout(500)
        check('모집단위 25개', page.locator('#unitSelect option').count() == 26,
              page.locator('#unitSelect option').count())
        note = page.text_content('#unitNote') or ''
        check('입학처 원문 배지', '입학처 원문' in note, note[:80])
        check('모집단위 25개 안내', '모집단위 25개' in note, note[:80])
        unit_texts = page.locator('#unitSelect option').all_inner_texts()
        check('의예과·약학전공 존재', any('의예과' in u for u in unit_texts) and any('약학전공' in u for u in unit_texts))
        idx = [i for i, u in enumerate(unit_texts) if '의예과' in u][0]
        page.select_option('#unitSelect', index=idx)   # option 0 = 안내 문구
        page.wait_for_timeout(700)
        body = page.locator('#resultBody').inner_text()
        check('의예과 권장과목 화면 표시', '화학' in body and '생명과학' in body, body[:120].replace('\n', ' '))
        check('화학 반응의 세계 표기', '화학 반응의 세계' in body)
        check('판정 어휘 없음(이화여대)', not any(w in body for w in ('유불리', '합격 예측', '합격 가능성')))

        idx2 = [i for i, u in enumerate(unit_texts) if '수학과' in u][0]
        page.select_option('#unitSelect', index=idx2)
        page.wait_for_timeout(600)
        body2 = page.locator('#resultBody').inner_text()
        check('수학과 권장과목 화면 표시', '미적분' in body2 or '기하' in body2, body2[:120].replace('\n', ' '))
        page.screenshot(path=os.path.join(SHOT, 'p4-univ-expansion.png'), full_page=False)

        print('[한국교원대학교 — 붙임1 표 파싱]')
        page.fill('#uniSearch', '교원대')
        page.wait_for_timeout(300)
        page.select_option('#uniSelect', value='한국교원대학교')
        page.wait_for_timeout(500)
        check('모집단위 6개', page.locator('#unitSelect option').count() == 7,
              page.locator('#unitSelect option').count())
        kn = page.locator('#unitSelect option').all_inner_texts()
        check('수학교육과·환경교육과 존재', any('수학교육과' in u for u in kn) and any('환경교육과' in u for u in kn))
        i3 = [i for i, u in enumerate(kn) if '수학교육과' in u][0]
        page.select_option('#unitSelect', index=i3)
        page.wait_for_timeout(600)
        body3 = page.locator('#resultBody').inner_text()
        check('수학교육과 기하·미적분Ⅱ 표시', ('기하' in body3 and '미적분' in body3), body3[:120].replace('\n', ' '))

        print('[숙명여대 확인 필요 · 세종대 미지정 사유]')
        page.fill('#uniSearch', '숙명')
        page.wait_for_timeout(300)
        page.select_option('#uniSelect', value='숙명여자대학교')
        page.wait_for_timeout(500)
        sn = page.text_content('#unitNote') or ''
        check('숙명 확인 필요 사유 표시', '확인 필요' in sn and '선택교과맵' in sn, sn[:120])
        page.fill('#uniSearch', '세종')
        page.wait_for_timeout(300)
        page.select_option('#uniSelect', value='세종대학교')
        page.wait_for_timeout(500)
        sj = page.text_content('#unitNote') or ''
        check('세종 미지정 사유 표시', '미지정' in sj and '시행계획' in sj, sj[:120])

        print('[360px 모바일]')
        m = ctx.new_page()
        m.set_viewport_size({'width': 360, 'height': 800})
        m.goto(origin, wait_until='networkidle')
        m.wait_for_function('() => window.Data && Data.matchIndexLoaded === true', timeout=9000)
        m.select_option('#uniSelect', value='이화여자대학교')
        m.wait_for_timeout(600)
        overflow = m.evaluate('() => document.documentElement.scrollWidth - window.innerWidth')
        check('가로 넘침 0', overflow <= 1, overflow)
        m.screenshot(path=os.path.join(SHOT, 'p4-univ-expansion-mobile.png'), full_page=False)
        m.close()

        check('세션 전체 스크립트 오류 없음', not errors, errors[:2])
        check('세션 전체 콘솔 오류 없음', not console, console[:3])
        browser.close()
    httpd.shutdown()
    print('\nOK — 대학 확장 브라우저 검증 %d건 통과' % len(passed))


if __name__ == '__main__':
    main()
