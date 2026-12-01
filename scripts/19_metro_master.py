#!/usr/bin/env python3
"""Phase 3 — 수도권(서울 + 인천 + 경기) 고교 수집 대상 마스터.

- 서울: Phase 2-A 결과(data/schools.json, 240교)를 그대로 승계한다.
- 인천·경기: 학교알리미 학교 목록 API(`HG_JONGRYU_GB=04`)에서 전 지역을 받아
  일반고(01) · 자율고(자사고, 04) · 특목(02) 중 외국어고·국제고·과학고·영재학교만 포함한다.
  특성화고(03) · 예술고 · 체육고 · 마이스터고 · 해사고 등은 1차 기준과 동일하게 제외한다.
- 지역 키(`district`)는 서울=자치구, 인천=군·구, 경기=시·군 으로 맞춘다.
"""
import http.cookiejar, json, os, re, time, urllib.parse, urllib.request
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
BUILD = os.path.join(BASE, 'build')
os.makedirs(BUILD, exist_ok=True)
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/122.0 Safari/537.36')

SIDO = {'인천': '2800000000', '경기': '4100000000'}

# 특목 중 포함: 외국어고·국제고·과학고·영재학교
INCLUDE_SPECIAL = ('외국어고등학교', '국제고등학교', '과학고등학교', '영재학교')
# 제외: 예술·체육·마이스터·해사·특성화 계열
EXCLUDE_SPECIAL = ('예술고등학교', '체육고등학교', '마이스터고등학교', '해사고등학교',
                   '미디어고등학교', '디자인고등학교', '게임고등학교', '하이텍고등학교')


def session():
    cj = http.cookiejar.MozillaCookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.addheaders = [('User-Agent', UA), ('Referer', 'https://www.schoolinfo.go.kr/ei/ss/pneiss_a06_s0.do')]
    op.open('https://www.schoolinfo.go.kr/ei/ss/pneiss_a06_s0.do').read()
    return op


def list_sido(op, sido_code):
    rows, page = [], 1
    while True:
        body = urllib.parse.urlencode({'HG_JONGRYU_GB': '04', 'SIDO_CODE': sido_code, 'GUGUN_CODE': '',
                                       'HG_NM': '', 'PAGENUMBER': str(page)}, encoding='euc-kr').encode()
        d = json.loads(op.open(urllib.request.Request(
            'https://www.schoolinfo.go.kr/ei/ss/pneiss_a06_s0_schoollist_json.do', data=body),
            timeout=60).read().decode('utf-8', 'replace'))
        lst = d.get('schoolList') or []
        rows += lst
        mp = d.get('multiPage') or {}
        if not lst or mp.get('endRow', 0) >= mp.get('totalRowSize', 0):
            break
        page += 1
        time.sleep(0.1)
    return rows


def district_of(area, addr):
    """서울=자치구, 인천=군·구, 경기=시·군"""
    a = addr.strip()
    if area == '서울':
        m = re.search(r'서울(?:특별시)?\s+(\S+?구)\s', a)
        return m.group(1) if m else ''
    if area == '인천':
        m = re.search(r'인천(?:광역시)?\s+(\S+?(?:구|군))\s', a)
        return m.group(1) if m else ''
    if area == '경기':
        m = re.search(r'경기도\s+(\S+?(?:시|군))\s', a)
        if not m:
            return ''
        d = m.group(1)
        # 시 안의 구(수원시 장안구 등)는 시 단위로 묶는다
        return d
    return ''


def kind_of(name, code):
    if code == '01':
        return '일반고', '일반고'
    if code == '04':
        return '자사고', '자율형사립고'
    if code == '02':
        if name.endswith(INCLUDE_SPECIAL) or any(name.endswith(x) for x in INCLUDE_SPECIAL):
            if '외국어고등학교' in name:
                return '특목', '외국어고'
            if '국제고등학교' in name:
                return '특목', '국제고'
            if '영재학교' in name:
                return '특목', '과학영재학교'
            return '특목', '과학고'
        return None, None
    return None, None


def main():
    prev = json.load(open(os.path.join(BASE, 'data', 'schools.json')))['schools']
    seoul = []
    for s in prev:
        if s['area'] == '서울':
            seoul.append({'name': s['name'], 'area': '서울', 'district': s['district'],
                          'kind': s['kind'], 'subkind': s['subkind'], 'address': s['address'],
                          'shlIdfCd': s['id'], 'homepage': s.get('homepage', ''), 'sido': '서울특별시',
                          'hsTypeCode': {'일반고': '01', '자사고': '04', '특목': '02'}.get(s['kind'], '')})
    print('서울 승계', len(seoul))

    op = session()
    out, seen = [], {s['shlIdfCd'] for s in seoul}

    for area, code in SIDO.items():
        cache = os.path.join(BUILD, f'meta_hs_{area}.json')
        rows = json.load(open(cache)) if os.path.exists(cache) else list_sido(op, code)
        if not os.path.exists(cache):
            json.dump(rows, open(cache, 'w'), ensure_ascii=False)
        cnt = Counter(r.get('HSH_KND_SC_CD') for r in rows)
        print(f'{area} 고등학교 전체 {len(rows)}', dict(cnt))
        dropped = Counter()
        for r in rows:
            nm = r['SHL_NM']
            rcode = str(r.get('HSH_KND_SC_CD', ''))
            addr = (r.get('SHL_ROAD_NM_ADDR') or '').strip() or (r.get('ADDR_CN') or '').strip()
            kind, subkind = kind_of(nm, rcode)
            if not kind:
                dropped[rcode + ':' + subkind if subkind else rcode] += 1
                continue
            if kind == '특목' and any(nm.endswith(x) for x in EXCLUDE_SPECIAL):
                dropped['특목제외'] += 1
                continue
            did = r['SHL_IDF_CD']
            if not did or did in seen:
                continue
            seen.add(did)
            dist = district_of(area, addr)
            if not dist:
                print('  [지역 미검출]', nm, addr)
            # 특목·자사는 서울과 같은 규칙으로 '특목·자사' 묶음에 둔다(주소의 시·군·구는 gu 에 남긴다)
            shown = '특목·자사' if kind in ('특목', '자사고') else dist
            out.append({'name': nm, 'area': area, 'district': shown, 'gu': dist, 'kind': kind, 'subkind': subkind,
                        'address': addr, 'shlIdfCd': did, 'shlCd': r.get('SHL_CD'),
                        'homepage': r.get('HMPG_ADDR', ''), 'sido': r.get('LCTN_NM', area + '광역시' if area == '인천' else '경기도'),
                        'hsTypeCode': rcode})
        print(f'  {area} 제외', dict(dropped))

    allrows = seoul + out
    order = {'서울': 0, '인천': 1, '경기': 2}
    allrows.sort(key=lambda r: (order.get(r['area'], 9),
                                0 if r['district'] == '특목·자사' else 1, r['district'], r['name']))
    json.dump(allrows, open(os.path.join(BUILD, 'schools_base_v3.json'), 'w'), ensure_ascii=False, indent=1)

    print('수집 대상', len(allrows))
    print('지역', dict(Counter(r['area'] for r in allrows)))
    print('유형', dict(Counter(r['subkind'] for r in allrows)))
    print('시·군·구', {a: len({r['district'] for r in allrows if r['area'] == a}) for a in ('서울', '인천', '경기')})
    print('중복 id?', len({r['shlIdfCd'] for r in allrows}) == len(allrows))
    print('지역 없음', [r['name'] for r in allrows if not r['district']])


if __name__ == '__main__':
    main()
