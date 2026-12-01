#!/usr/bin/env python3
"""강남·서초·송파·구리 소재 학교의 학교종류를 학교알리미에서 확인해 일반고만 남긴다."""
import json, os, time, urllib.parse, urllib.request, http.cookiejar

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
OUT = os.path.join(BASE, 'build')
cj = http.cookiejar.MozillaCookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
op.addheaders = [('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/122.0 Safari/537.36'),
                 ('Referer', 'https://www.schoolinfo.go.kr/ei/ss/pneiss_a06_s0.do'), ('X-Requested-With', 'XMLHttpRequest')]
op.open('https://www.schoolinfo.go.kr/ei/ss/pneiss_a06_s0.do').read()

cache_path = os.path.join(OUT, 'school_kind.json')
cache = json.load(open(cache_path)) if os.path.exists(cache_path) else {}

schools = json.load(open(os.path.join(OUT, 'schools_base.json')))
out, dropped = [], []
for s in schools:
    # 앞 단계에서 같은 학교가 접미사 붙은 이름으로 중복 수집된 경우 정리
    if s['name'].endswith('(일반고)'):
        continue
    if s['kind'] == '일반고':
        key = s['shlIdfCd']
        if key not in cache:
            body = urllib.parse.urlencode({'SHL_IDF_CD': key}).encode()
            try:
                d = json.loads(op.open(urllib.request.Request(
                    'https://www.schoolinfo.go.kr/ei/ss/pneiss_a06_s0_school_json.do', data=body)).read().decode('utf-8', 'replace'))
                cache[key] = d.get('HS_KND_SC_NM', '')
            except Exception as e:
                cache[key] = 'error:' + str(e)[:60]
            time.sleep(0.25)
            json.dump(cache, open(cache_path, 'w'), ensure_ascii=False, indent=1)
        knd = cache[key]
        if knd != '일반고등학교':
            dropped.append((s['name'], knd))
            continue
        s['schoolKindName'] = knd
    else:
        s['schoolKindName'] = '일반고등학교' if s['kind'] == '일반고' else ('특수목적고등학교' if s['kind'] == '특목' else '자율고등학교')
    out.append(s)

json.dump(out, open(os.path.join(OUT, 'schools_base.json'), 'w'), ensure_ascii=False, indent=1)
from collections import Counter
print('남은 학교', len(out))
print(Counter((r['area'], r['district']) for r in out))
print('제외(일반고 아님):', dropped)
