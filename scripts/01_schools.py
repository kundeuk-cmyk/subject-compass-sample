#!/usr/bin/env python3
"""학교알리미 학교 목록 수집 → 1차 오픈 범위 학교 선별"""
import json, os, time, urllib.parse, urllib.request, http.cookiejar

OUT = os.path.join(os.path.dirname(__file__), '..', 'out')
os.makedirs(OUT, exist_ok=True)

cj = http.cookiejar.MozillaCookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
op.addheaders = [('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36'),
                 ('Referer', 'https://www.schoolinfo.go.kr/ei/ss/pneiss_a06_s0.do')]
op.open('https://www.schoolinfo.go.kr/ei/ss/pneiss_a06_s0.do').read()

def post_json(url, data):
    body = urllib.parse.urlencode(data, encoding='euc-kr').encode()
    raw = op.open(urllib.request.Request(url, data=body)).read().decode('utf-8', 'replace')
    return json.loads(raw)

def list_all(sido):
    rows, page = [], 1
    while True:
        d = post_json('https://www.schoolinfo.go.kr/ei/ss/pneiss_a06_s0_schoollist_json.do',
                      {'HG_JONGRYU_GB': '04', 'SIDO_CODE': sido, 'GUGUN_CODE': '',
                       'HG_NM': '', 'PAGENUMBER': str(page)})
        rows += d.get('schoolList', [])
        mp = d.get('multiPage', {})
        last = mp.get('endRow', 0) >= mp.get('totalRowSize', 0) or not d.get('schoolList')
        if last:
            break
        page += 1
        time.sleep(0.2)
    return rows

seoul = list_all('1100000000')
gyeonggi = list_all('4100000000')
print('서울', len(seoul), '경기', len(gyeonggi))

# --- 교육부 2026.3.1 기준 목록 ---
외고 = ['대원외국어고등학교','대일외국어고등학교','명덕외국어고등학교','서울외국어고등학교','이화여자외국어고등학교','한영외국어고등학교',
        '수원외국어고등학교','동두천외국어고등학교','성남외국어고등학교','고양외국어고등학교','김포외국어고등학교','과천외국어고등학교','안양외국어고등학교','경기외국어고등학교']
국제고 = ['서울국제고등학교','고양국제고등학교','동탄국제고등학교','청심국제고등학교']
과학영재 = ['서울과학고등학교','경기과학고등학교']          # 영재학교(과학)
과학고 = ['한성과학고등학교','세종과학고등학교','경기북과학고등학교']
자사고_서울 = ['경희고등학교','배재고등학교','보인고등학교','선덕고등학교','세화고등학교','세화여자고등학교','신일고등학교','양정고등학교',
              '이화여자고등학교','중동고등학교','중앙고등학교','한양대학교사범대학부속고등학교','현대고등학교','휘문고등학교','하나고등학교']
자사고_경기 = ['안산동산고등학교','용인한국외국어대학교부설고등학교']

특목 = set(외고) | set(국제고) | set(과학영재) | set(과학고)
자사 = set(자사고_서울) | set(자사고_경기)

def kind(name):
    if name in 외고: return ('특목', '외국어고')
    if name in 국제고: return ('특목', '국제고')
    if name in 과학영재: return ('특목', '과학영재학교')
    if name in 과학고: return ('특목', '과학고')
    if name in 자사: return ('자사고', '자율형사립고')
    return ('일반고', '일반고')

GU = ['강남구', '서초구', '송파구']
out, seen = [], set()
for s in seoul + gyeonggi:
    nm = s['SHL_NM']
    addr = s.get('SHL_ROAD_NM_ADDR') or ''
    sido = s.get('LCTN_NM', '')
    if nm in seen:  # 중복 제거
        continue
    k, sub = kind(nm)
    if sido.startswith('서울'):
        if k == '특목':
            area = '서울'; district = '특목·자사'; detail = '서울'
        elif k == '자사고':
            area = '서울'; district = '특목·자사'; detail = '서울'
        elif any(g in addr for g in GU):
            area = '서울'; district = next(g for g in GU if g in addr); detail = '강남·서초·송파'
        else:
            continue
    elif sido.startswith('경기'):
        if k in ('특목', '자사고'):
            area = '경기'; district = '특목·자사'; detail = '경기'
        elif '구리시' in addr:
            area = '경기'; district = '구리시'; detail = '구리'
        else:
            continue
    else:
        continue
    seen.add(nm)
    out.append({
        'name': nm, 'area': area, 'district': district, 'kind': k, 'subkind': sub,
        'address': addr, 'shlIdfCd': s['SHL_IDF_CD'], 'shlCd': s.get('SHL_CD'),
        'homepage': s.get('HMPG_ADDR', ''), 'sido': sido,
        'gu': next((g for g in GU if g in addr), ('구리시' if '구리시' in addr else '')),
    })

out.sort(key=lambda r: (r['area'], r['district'], r['name']))
json.dump(out, open(os.path.join(OUT, 'schools_base.json'), 'w'), ensure_ascii=False, indent=1)
from collections import Counter
print('총', len(out))
print(Counter((r['area'], r['district']) for r in out))
print(Counter(r['subkind'] for r in out))
missing = [n for n in list(특목) + list(자사) if n not in {r['name'] for r in out}]
print('목록에 없음:', missing)
