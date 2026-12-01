#!/usr/bin/env python3
"""Phase 2-A — 서울 25개 자치구 일반고 전체 + 기존 특목·자사·경기 목록을 합쳐 수집 대상 마스터를 만든다.

학교알리미 학교 목록 API의 `HSH_KND_SC_CD`로 학교 계열을 가른다(2026-12-01 확인).
  01 일반고 · 02 특수목적고(외국어·국제·과학·예술·체육·마이스터) · 03 특성화고 · 04 자율고(자사고)
원칙대로 특성화고·예체능고·마이스터고는 제외하고, 외고·국제고·과학고만 특목으로 포함한다.
"""
import json, os, re, time, urllib.parse, urllib.request, http.cookiejar
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
BUILD = os.path.join(BASE, 'build')
os.makedirs(BUILD, exist_ok=True)
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/122.0 Safari/537.36')

특목_외고 = {'대원외국어고등학교', '대일외국어고등학교', '명덕외국어고등학교', '서울외국어고등학교',
             '이화여자외국어고등학교', '한영외국어고등학교'}
특목_국제 = {'서울국제고등학교'}
특목_과학 = {'서울과학고등학교', '세종과학고등학교', '한성과학고등학교'}


def session():
    cj = http.cookiejar.MozillaCookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.addheaders = [('User-Agent', UA), ('Referer', 'https://www.schoolinfo.go.kr/ei/ss/pneiss_a06_s0.do')]
    op.open('https://www.schoolinfo.go.kr/ei/ss/pneiss_a06_s0.do').read()
    return op


def list_seoul(op):
    rows, page = [], 1
    while True:
        body = urllib.parse.urlencode({'HG_JONGRYU_GB': '04', 'SIDO_CODE': '1100000000', 'GUGUN_CODE': '',
                                       'HG_NM': '', 'PAGENUMBER': str(page)}, encoding='euc-kr').encode()
        d = json.loads(op.open(urllib.request.Request(
            'https://www.schoolinfo.go.kr/ei/ss/pneiss_a06_s0_schoollist_json.do', data=body)).read().decode('utf-8', 'replace'))
        lst = d.get('schoolList') or []
        rows += lst
        mp = d.get('multiPage') or {}
        if not lst or mp.get('endRow', 0) >= mp.get('totalRowSize', 0):
            break
        page += 1
        time.sleep(0.15)
    return rows


def gu_of(addr):
    m = re.search(r'서울(?:특별시)?\s+(\S+?구)\s', addr)
    if m:
        return m.group(1)
    m = re.search(r'(\S+?구)', addr)
    return m.group(1) if m else ''


def main():
    cache = os.path.join(BUILD, 'seoul_hs_list.json')
    if os.path.exists(cache):
        rows = json.load(open(cache))
    else:
        rows = list_seoul(session())
        json.dump(rows, open(cache, 'w'), ensure_ascii=False, indent=1)
    print('서울 고등학교 전체', len(rows), Counter(r.get('HSH_KND_SC_CD') for r in rows))

    prev = {s['name']: s for s in json.load(open(os.path.join(BASE, 'data', 'schools.json')))['schools']}
    out, seen_ids = [], set()

    for r in rows:
        nm = r['SHL_NM']
        code = str(r.get('HSH_KND_SC_CD', ''))
        addr = (r.get('SHL_ROAD_NM_ADDR') or '').strip() or (r.get('ADDR_CN') or '').strip()
        if code == '01':
            kind, subkind, district = '일반고', '일반고', gu_of(addr)
        elif code == '04':
            kind, subkind, district = '자사고', '자율형사립고', '특목·자사'
        elif code == '02' and nm in (특목_외고 | 특목_국제 | 특목_과학):
            kind = '특목'
            subkind = ('외국어고' if nm in 특목_외고 else '국제고' if nm in 특목_국제
                       else '과학영재학교' if nm == '서울과학고등학교' else '과학고')
            district = '특목·자사'
        else:
            continue  # 특성화고·예술고·체육고·마이스터고 제외
        if r['SHL_IDF_CD'] in seen_ids:
            continue
        seen_ids.add(r['SHL_IDF_CD'])
        out.append({'name': nm, 'area': '서울', 'district': district, 'kind': kind, 'subkind': subkind,
                    'address': addr, 'shlIdfCd': r['SHL_IDF_CD'], 'shlCd': r.get('SHL_CD'),
                    'homepage': r.get('HMPG_ADDR', ''), 'sido': r.get('LCTN_NM', ''),
                    'gu': gu_of(addr), 'hsTypeCode': code})

    # 경기(구리 일반고 + 경기 특목·자사)는 1차 범위를 그대로 유지한다
    for s in prev.values():
        if s['area'] != '경기' or s['id'] in seen_ids:
            continue
        seen_ids.add(s['id'])
        out.append(dict(s, shlIdfCd=s['id'], hshTypeCode='prev'))

    out.sort(key=lambda r: (0 if r['area'] == '서울' else 1,
                            0 if r['district'] == '특목·자사' else 1, r['district'], r['name']))
    json.dump(out, open(os.path.join(BUILD, 'schools_base_v2.json'), 'w'), ensure_ascii=False, indent=1)

    print('수집 대상', len(out))
    print('지역', Counter((r['area'], r['district']) for r in out))
    print('유형', Counter(r['subkind'] for r in out))
    print('서울 자치구 수', len({r['district'] for r in out if r['area'] == '서울' and r['district'] != '특목·자사'}))
    print('중복 id?', len({r['shlIdfCd'] for r in out}) == len(out))
    missing_gu = [r['name'] for r in out if r['area'] == '서울' and r['district'] != '특목·자사' and not r['district'].endswith('구')]
    print('자치구 미검출', missing_gu)


if __name__ == '__main__':
    main()
