#!/usr/bin/env python3
"""W5-03: 7개 페이지 접근성(WCAG 명도 대비 ≥ 4.5:1 · 랜드마크 · 라벨 · 키보드 · 라이트 테마) 자동 감사."""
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
AXE_PATH = os.path.join(BASE, 'node_modules', 'axe-core', 'axe.min.js')
AXE_OUT = os.path.join(BASE, 'build', 'qa', 'axe_results.json')
PAGES = ['index.html', 'schools.html', 'universities.html', 'planner.html', 'grades.html', 'my-plan.html', 'guide.html']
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


AUDIT_JS = """() => {
  function parseRgb(str) {
    var m = /rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)/.exec(str || '');
    return m ? [Number(m[1]), Number(m[2]), Number(m[3])] : [255, 255, 255];
  }
  function lum(rgb) {
    var a = rgb.map(function (v) {
      v /= 255;
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * a[0] + 0.7152 * a[1] + 0.0722 * a[2];
  }
  function contrast(c1, c2) {
    var l1 = lum(parseRgb(c1)), l2 = lum(parseRgb(c2));
    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  }

  var bodyStyle = getComputedStyle(document.body);
  var bodyLum = lum(parseRgb(bodyStyle.backgroundColor));
  var bodyContrast = contrast(bodyStyle.color, bodyStyle.backgroundColor);

  var primBtn = document.querySelector('.btn-primary');
  var primStyle = primBtn ? getComputedStyle(primBtn) : null;
  var primContrast = primStyle ? contrast(primStyle.color, primStyle.backgroundColor) : 7.0;

  var unlabeled = [];
  document.querySelectorAll('input, select, textarea').forEach(function (el) {
    if (!el.getClientRects().length) return;
    if (el.type === 'hidden') return;
    var hasLabel = Boolean(el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || el.getAttribute('title') ||
      (el.id && document.querySelector('label[for="' + el.id + '"]')) || el.closest('label'));
    if (!hasLabel) unlabeled.push(el.tagName + '#' + (el.id || '?'));
  });

  var emptyBtns = [];
  document.querySelectorAll('button').forEach(function (b) {
    if (!b.getClientRects().length) return;
    var txt = (b.innerText || b.textContent || '').trim() || b.getAttribute('aria-label') || b.getAttribute('title') || '';
    if (!txt) emptyBtns.push(b.id || b.className);
  });

  return {
    lang: document.documentElement.getAttribute('lang'),
    hasMain: document.querySelectorAll('main').length === 1,
    hasHeader: !!document.querySelector('header'),
    hasFooter: !!document.querySelector('footer'),
    hasSkip: !!document.querySelector('.skip-link'),
    bodyLum: Number(bodyLum.toFixed(3)),
    bodyContrast: Number(bodyContrast.toFixed(2)),
    primContrast: Number(primContrast.toFixed(2)),
    unlabeled: unlabeled,
    emptyBtns: emptyBtns,
    overflow: document.documentElement.scrollWidth - window.innerWidth,
    text: document.body.innerText
  };
}"""


def main():
    assert os.path.exists(AXE_PATH), f'missing real axe-core bundle: {AXE_PATH}'
    axe_src = open(AXE_PATH, encoding='utf-8').read()
    httpd, port = serve()
    origin = f'http://127.0.0.1:{port}/'
    checks = 0
    axe_report = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for vp in ({'width': 1280, 'height': 900}, {'width': 360, 'height': 800}):
            ctx = browser.new_context(viewport=vp)
            page = ctx.new_page()
            for rel in PAGES:
                page.goto(origin + rel, wait_until='networkidle')
                page.wait_for_timeout(300)
                res = page.evaluate(AUDIT_JS)
                assert res['lang'] == 'ko', f'{rel} lang={res["lang"]}'
                assert res['hasMain'] and res['hasHeader'] and res['hasFooter'] and res['hasSkip'], f'{rel} landmarks failed'
                assert res['bodyLum'] > 0.75, f'{rel} non-light background luminance {res["bodyLum"]}'
                assert res['bodyContrast'] >= 4.5, f'{rel} body contrast {res["bodyContrast"]} < 4.5'
                assert res['primContrast'] >= 4.5, f'{rel} btn-primary contrast {res["primContrast"]} < 4.5'
                assert not res['unlabeled'], f'{rel} ({vp["width"]}px) unlabeled controls: {res["unlabeled"]}'
                assert not res['emptyBtns'], f'{rel} ({vp["width"]}px) empty buttons: {res["emptyBtns"]}'
                assert res['overflow'] <= 0, f'{rel} ({vp["width"]}px) overflow={res["overflow"]}px'
                for w in FORBIDDEN:
                    assert w not in res['text'], f'{rel} contains forbidden word "{w}"'

                # Real axe-core audit
                page.add_script_tag(content=axe_src)
                axe_res = page.evaluate("""async () => {
                  return await axe.run(document, {
                    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21aa'] }
                  });
                }""")
                crit_ser = [
                    {
                        'id': v['id'],
                        'impact': v.get('impact'),
                        'help': v.get('help'),
                        'nodes': [n.get('target') for n in v.get('nodes', [])[:3]],
                    }
                    for v in axe_res.get('violations', [])
                    if v.get('impact') in ('critical', 'serious')
                ]
                axe_report.append({
                    'page': rel,
                    'viewport': vp['width'],
                    'passes': len(axe_res.get('passes', [])),
                    'violationsTotal': len(axe_res.get('violations', [])),
                    'criticalSerious': crit_ser,
                })
                assert not crit_ser, f'axe-core critical/serious on {rel} ({vp["width"]}px): {crit_ser}'
                checks += 1
        browser.close()

    httpd.shutdown()
    os.makedirs(os.path.dirname(AXE_OUT), exist_ok=True)
    with open(AXE_OUT, 'w', encoding='utf-8') as f:
        json.dump(axe_report, f, ensure_ascii=False, indent=2)
    print(f'OK — test_a11y_axe passed ({checks} page×viewport real axe-core + WCAG/contrast audits, 0 critical/serious)')


if __name__ == '__main__':
    main()
