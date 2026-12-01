#!/usr/bin/env python3
"""Phase 4 — 전국 17개 시도 고교 수집 대상 마스터.

- 서울·인천·경기(750교)는 Phase 3 결과(build/schools_base_v3.json)를 그대로 승계한다.
- 나머지 14개 시도는 학교알리미 학교 목록 API(`HG_JONGRYU_GB=04`)에서 전 지역을 받아
  일반고(01) · 자율고(04, 자사고/자공고) · 특목(02) 중 외국어고·국제고·과학고·영재학교만 포함한다.
  특성화고(03) · 예술고 · 체육고 · 마이스터고 · 해사고 등은 Phase 1 기준과 동일하게 제외한다.
- 지역 키(`district`)는 지리 단위로 통일한다(시도 → 시군구/시 → 학교유형 3단 드릴다운).
  Phase 3까지 서울·인천·경기의 특목·자사는 `district='특목·자사'` 로 묶여 있었으므로
  실제 시군구로 되돌리고, `gu` 에 상세 주소의 구를 남긴다.
- `fndn`(설립구분)으로 자율고를 자사고/자공고로 나눈다.
결과: build/schools_base_v4.json
"""
import http.cookiejar, json, os, re, time, urllib.parse, urllib.request
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
BUILD = os.path.join(BASE, 'build')
os.makedirs(BUILD, exist_ok=True)
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/122.0 Safari/537.36')

# 시도 → 학교알리미 SIDO_CODE(행정표준코드 10자리). 강원·전북은 특별자치도 코드(51·52)를 쓴다.
SIDO = [
    ('부산', '2600000000', '부산광역시', 'metro'),
    ('대구', '2700000000', '대구광역시', 'metro'),
    ('전남광주', '1200000000', '전남광주통합특별시', 'metro'),
    ('대전', '3000000000', '대전광역시', 'metro'),
    ('울산', '3100000000', '울산광역시', 'metro'),
    ('세종', '3600000000', '세종특별자치시', 'single'),
    ('강원', '5100000000', '강원특별자치도', 'do'),
    ('충북', '4300000000', '충청북도', 'do'),
    ('충남', '4400000000', '충청남도', 'do'),
    ('전북', '5200000000', '전북특별자치도', 'do'),
    ('경북', '4700000000', '경상북도', 'do'),
    ('경남', '4800000000', '경상남도', 'do'),
    ('제주', '5000000000', '제주특별자치도', 'do'),
]
# 2026년 행정통합으로 광주광역시·전라남도는 '전남광주통합특별시' 한 지역으로 조회된다(학교알리미 코드 12).
AREA_ORDER = ['서울', '부산', '대구', '인천', '전남광주', '대전', '울산', '세종',
              '경기', '강원', '충북', '충남', '전북', '경북', '경남', '제주']

INCLUDE_SPECIAL = ('외국어고등학교', '국제고등학교', '과학고등학교', '영재학교')
EXCLUDE_SPECIAL = ('예술고등학교', '체육고등학교', '마이스터고등학교', '해사고등학교',
                   '미디어고등학교', '디자인고등학교', '게임고등학교', '하이텍고등학교',
                   '국악고등학교', '전통예술고등학교')


def session():
    cj = http.cookiejar.MozillaCookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.addheaders = [('User-Agent', UA), ('Referer', 'https://www.schoolinfo.go.kr/ei/ss/pneiss_a06_s0.do')]
    op.open('https://www.schoolinfo.go.kr/ei/ss/pneiss_a06_s0.do', timeout=60).read()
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
        time.sleep(0.15)
    return rows


def strip_sido(addr, sido_full):
    a = (addr or '').strip()
    m = re.match(r'\s*' + re.escape(sido_full) + r'\s*', a)
    if m:
        return a[m.end():]
    short = (sido_full.replace('특별자치도', '').replace('광역시', '')
             .replace('특별시', '').replace('특별자치시', ''))
    m = re.match(r'\s*' + re.escape(short) + r'\s*', a)
    return a[m.end():] if m else a


def district_of(addr, sido_full, mode):
    """시도 → 시군구(광역시·서울: 구/군, 도: 시/군, 세종: 세종시)"""
    a = strip_sido(addr, sido_full)
    toks = a.split()
    if not toks:
        return '', ''
    if mode == 'single':
        return '세종시', ''
    if mode == 'metro':
        for t in toks[:3]:
            if t.endswith(('구', '군', '시')):
                return t, ''
        return '', ''
    # 도 지역: 첫 시/군. 시 안의 구(수원시 장안구)는 시로 묶고 구는 gu 에 남긴다.
    for i, t in enumerate(toks[:3]):
        if t.endswith(('시', '군')):
            gu = ''
            if i + 1 < len(toks) and toks[i + 1].endswith('구'):
                gu = toks[i + 1]
            return t, gu
    return '', ''


def kind_of(name, code, fndn):
    if code == '01':
        return '일반고', '일반고'
    if code == '04':
        # 설립구분: 1=국립, 2=사립, 3=공립 (학교알리미 FNDN_SC_CD)
        if fndn == '3':
            return '자율고', '자공고'
        return '자율고', '자사고'
    if code == '02':
        if any(name.endswith(x) for x in EXCLUDE_SPECIAL):
            return None, None
        if any(name.endswith(x) for x in INCLUDE_SPECIAL):
            if '외국어고등학교' in name:
                return '특목', '외국어고'
            if '국제고등학교' in name:
                return '특목', '국제고'
            if '영재학교' in name:
                return '특목', '과학영재학교'
            return '특목', '과학고'
        return None, None
    return None, None


def norm_base(rows):
    """Phase 3 마스터를 Phase 4 스키마로 맞춘다(특목·자사 → 실제 지역, 설립구분 보강)."""
    out = []
    for r in rows:
        addr = r['address']
        sido_full = r.get('sido') or {'서울': '서울특별시', '인천': '인천광역시', '경기': '경기도'}.get(r['area'], '')
        mode = 'metro' if r['area'] in ('서울', '인천') else 'do'
        dist = r.get('gu') or r['district']
        if r['district'] == '특목·자사':
            dist = r.get('gu') or district_of(addr, sido_full, mode)[0]
        else:
            dist = district_of(addr, sido_full, mode)[0] or dist
        sub = r.get('subkind') or ''
        kind = '자율고' if r.get('kind') == '자사고' else r.get('kind')
        if r.get('hsTypeCode') == '04' or r['kind'] in ('자사고', '자율고'):
            # Phase 3 는 자율고를 모두 자사고로 표기했다 — 주소·설립 표기가 없으므로 이름으로 보정하지 않는다
            sub = '자사고' if sub in ('자율형사립고', '자사고', '') else sub
        out.append({'name': r['name'], 'area': r['area'], 'district': dist,
                    'gu': r.get('gu', ''), 'kind': kind, 'subkind': sub,
                    'address': addr, 'shlIdfCd': r['shlIdfCd'], 'shlCd': r.get('shlCd', ''),
                    'homepage': r.get('homepage', ''), 'sido': sido_full,
                    'hsTypeCode': r.get('hsTypeCode', ''), 'fndn': ''})
    return out


def main():
    prev = json.load(open(os.path.join(BUILD, 'schools_base_v3.json')))
    out = norm_base(prev)
    seen = {r['shlIdfCd'] for r in out}
    print('수도권 승계', len(out))

    op = session()
    for area, code, full, mode in SIDO:
        cache = os.path.join(BUILD, f'meta_hs_{area}.json')
        if os.path.exists(cache):
            rows = json.load(open(cache))
        else:
            rows = list_sido(op, code)
            json.dump(rows, open(cache, 'w'), ensure_ascii=False)
            time.sleep(0.3)
        cnt = Counter(str(r.get('HSH_KND_SC_CD')) for r in rows)
        added, dropped = 0, Counter()
        for r in rows:
            nm = r['SHL_NM']
            rcode = str(r.get('HSH_KND_SC_CD', ''))
            fndn = str(r.get('FNDN_SC_CD', ''))
            addr = (r.get('SHL_ROAD_NM_ADDR') or '').strip() or (r.get('ADDR_CN') or '').strip()
            kind, sub = kind_of(nm, rcode, fndn)
            if not kind:
                dropped[rcode] += 1
                continue
            did = r['SHL_IDF_CD']
            if not did or did in seen:
                continue
            dist, gu = district_of(addr, full, mode)
            if not dist and mode == 'single':
                dist = '세종시'
            if not dist:
                dropped['지역미검출'] += 1
                print('  [지역 미검출]', nm, addr)
            seen.add(did)
            out.append({'name': nm, 'area': area, 'district': dist, 'gu': gu,
                        'kind': kind, 'subkind': sub, 'address': addr,
                        'shlIdfCd': did, 'shlCd': r.get('SHL_CD', ''),
                        'homepage': r.get('HMPG_ADDR', ''), 'sido': full,
                        'hsTypeCode': rcode, 'fndn': fndn})
            added += 1
        print(f'{area}: 전체 {len(rows)} {dict(cnt)} → 추가 {added} / 제외 {dict(dropped)}')

    allrows = [r for r in out if r['district']]
    order = {a: i for i, a in enumerate(AREA_ORDER)}
    kindrank = {'일반고': 1, '특목': 0, '자율고': 0}
    allrows.sort(key=lambda r: (order.get(r['area'], 99), kindrank.get(r['kind'], 1),
                                r['district'], r['name']))
    json.dump(allrows, open(os.path.join(BUILD, 'schools_base_v4.json'), 'w'), ensure_ascii=False, indent=1)

    print('\n수집 대상', len(allrows))
    print('시도', dict(Counter(r['area'] for r in allrows)))
    print('유형', dict(Counter(r['subkind'] for r in allrows)))
    print('시군구 수', {a: len({r['district'] for r in allrows if r['area'] == a}) for a in AREA_ORDER})
    print('중복 id?', len({r['shlIdfCd'] for r in allrows}) == len(allrows))
    print('지역 없음', len([r for r in out if not r['district']]))


if __name__ == '__main__':
    main()
