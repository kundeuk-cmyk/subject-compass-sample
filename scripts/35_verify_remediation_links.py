"""보완 경로 링크 생존 확인 — data/remediation.json 의 모든 URL 을 실제로 요청한다.

- 기관(institutions) · 지역 바로가기(regions) 전부 HTTP(S) GET/HEAD 로 확인한다.
- 2xx/3xx 만 통과. 4xx/5xx·연결 실패는 실패로 보고한다(접속 불가 URL 은 데이터에 넣지 않는 원칙).
- 실행: python3 scripts/35_verify_remediation_links.py
"""
import json
import os
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'


def probe(item):
    name, url = item
    last = None
    for attempt in range(2):          # 일시적 연결 실패는 한 번 더 시도한다
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        try:
            with urllib.request.urlopen(req, timeout=35) as r:
                return name, url, r.status, r.geturl()
        except urllib.error.HTTPError as e:
            return name, url, e.code, ''
        except Exception as e:  # noqa: BLE001 - 연결 실패 사유를 그대로 보고
            last = (name, url, 0, type(e).__name__)
            import time
            time.sleep(1.5)
    return last


def main():
    rem = json.load(open(os.path.join(BASE, 'data', 'remediation.json'), encoding='utf-8'))
    items = []
    for i in rem['institutions']:
        items.append((i['name'], i['url']))
    for region, links in (rem.get('regions') or {}).items():
        for l in links:
            items.append(('%s · %s' % (region, l['name']), l['url']))
    seen, uniq = set(), []
    for it in items:
        if it[1] in seen:
            continue
        seen.add(it[1])
        uniq.append(it)

    print('확인 대상 URL %d개 (중복 제거)' % len(uniq))
    with ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(probe, uniq))
    bad = [r for r in results if not (200 <= r[2] < 400)]
    for name, url, code, final in results:
        print('  %s %s %s%s' % ('✓' if 200 <= code < 400 else '✗', code, url,
                                (' → ' + final) if final and final != url else ''))
    print('\n통과 %d / %d' % (len(results) - len(bad), len(results)))
    assert not bad, '접속 실패 링크: %s' % bad

    # W2-05: 전국 16개 조회 권역 커버 및 gradingRuleId 연계 검증
    idx_path = os.path.join(BASE, 'data', 'schools_index.json')
    if os.path.exists(idx_path):
        areas = {s.get('area', '') for s in json.load(open(idx_path, encoding='utf-8')).get('schools', []) if s.get('area')}
        reg_keys = set((rem.get('regions') or {}).keys())
        missing = sorted(areas - reg_keys)
        assert not missing, 'remediation.json regions 누락 권역: %s' % missing
        for inst in rem['institutions']:
            assert inst.get('gradingRuleId'), 'missing gradingRuleId: %s' % inst.get('id')
        for rname, links in (rem.get('regions') or {}).items():
            for l in links:
                assert l.get('gradingRuleId'), 'missing region gradingRuleId: %s/%s' % (rname, l.get('name'))
        print('전국 %d개 권역 커버 및 gradingRuleId 연계 확인 완료' % len(areas))


if __name__ == '__main__':
    main()
