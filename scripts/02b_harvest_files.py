#!/usr/bin/env python3
"""2-가 공시 첨부파일 중 2028 대입 대상(2025학년도 입학생) 편제 자료를 골라 내려받는다."""
import json, os, re, sys, time, urllib.parse, urllib.request, http.cookiejar

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
OUT = os.path.join(BASE, 'build')
PDF = os.path.join(OUT, 'files')
os.makedirs(PDF, exist_ok=True)
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36'

def new_session():
    cj = http.cookiejar.MozillaCookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.addheaders = [('User-Agent', UA), ('Referer', 'https://www.schoolinfo.go.kr/ei/ss/pneiss_a03_s0.do'),
                     ('X-Requested-With', 'XMLHttpRequest')]
    op.open('https://www.schoolinfo.go.kr/ei/ss/pneiss_a03_s0.do').read()
    return op

def post_html(op, url, data):
    body = urllib.parse.urlencode(data, encoding='euc-kr').encode()
    return op.open(urllib.request.Request(url, data=body)).read().decode('euc-kr', 'replace')

STUDENT_PARAMS = {'GS_HANGMOK_CD': '01', 'GS_HANGMOK_NO': '3-가-1', 'GS_HANGMOK_NM': '학교 현황',
                  'GS_BURYU_CD': 'JG010', 'JG_BURYU_CD': 'JG030', 'JG_HANGMOK_CD': '62', 'JG_GUBUN': '1',
                  'GS_TYPE': 'Y', 'JG_YEAR': '2026', 'JG_YEAR2': '2026',
                  'CHOSEN_JG_YEAR': '2026', 'PRE_JG_YEAR': '2026'}
CURR_PARAMS = {'GS_HANGMOK_CD': '14', 'GS_HANGMOK_NO': '2-가',
               'GS_HANGMOK_NM': '학교교육과정 편성ㆍ운영 및 평가에 관한 사항',
               'GS_BURYU_CD': 'JG100', 'JG_BURYU_CD': 'JG020', 'JG_HANGMOK_CD': '05', 'JG_GUBUN': '1',
               'GS_TYPE': 'Y', 'JG_YEAR': '2026', 'JG_YEAR2': '2026',
               'CHOSEN_JG_YEAR': '2026', 'PRE_JG_YEAR': '2026'}

def parse_counts(html):
    out = {}
    for key, tag in (('classes', '학급수'), ('students', '학생수')):
        m = re.search(r'<a id="chart\d+"[^>]*>\s*' + tag + r'(.*?)</a>', html, re.S)
        if not m:
            continue
        seg = m.group(1)
        d = {}
        for g, v in re.findall(r'(\d학년)\s*:\s*([\d.]+)', seg):
            try:
                d[g] = int(float(v))
            except ValueError:
                pass
        if d:
            out[key] = d
    return out

def parse_attachments(html):
    files = []
    for m in re.finditer(r'getEiFile\d+\(\'(\d+)\'\);?"\s+title="([^"]*)"', html):
        t = re.sub(r'\s+(pdf문서|한글문서|엑셀문서|알수없는)\s*첨부파일\s*$', '', m.group(2)).strip()
        files.append({'seq': m.group(1), 'title': t})
    return files

def score(title):
    t = title
    s = 0
    if '교육과정' in t: s += 8
    if '편제' in t: s += 10
    if '학점' in t and '배당' in t: s += 6
    if '학교교육계획' in t or '교육계획' in t: s += 4
    if '입학생' in t: s += 4
    if re.search(r'2025학년도\s*(입학생|특목고)', t): s += 30
    elif re.search(r'2025.*입학생', t): s += 28
    elif '2025학년도' in t: s += 12
    if re.search(r'2026학년도\s*입학생', t): s += 10
    if re.search(r'2023학년도|2024학년도', t): s -= 12
    if '교육과정' in t or '편제' in t or '학점' in t:
        if '학사일정' in t: s -= 6
        if '창의적' in t or '창체' in t or '체험활동' in t: s -= 6
    else:
        if '학사일정' in t: s -= 25
        if '창의적' in t or '창체' in t or '체험활동' in t: s -= 25
    if t.lower().endswith('.zip'): s += 5
    if '평가' in t and '교육과정' not in t: s -= 8
    if '운영계획' in t and '창체' in t: s -= 10
    if t.lower().endswith(('.xlsx', '.xls')): s += 2
    if t.lower().endswith('.hwp'): s -= 1
    return s

def main():
    schools = json.load(open(os.path.join(OUT, 'schools_base.json')))
    res_path = os.path.join(OUT, 'harvest.json')
    result = json.load(open(res_path)) if os.path.exists(res_path) else {}
    op = new_session()
    for i, s in enumerate(schools):
        key = s['shlIdfCd']
        rec = result.get(key, {'name': s['name']})
        if rec.get('downloaded'):
            continue
        try:
            if not rec.get('counts'):
                html = post_html(op, 'https://www.schoolinfo.go.kr/ei/pp/Pneipp_b01_s0p.do', dict(STUDENT_PARAMS, SHL_IDF_CD=key))
                rec['counts'] = parse_counts(html)
            html = post_html(op, 'https://www.schoolinfo.go.kr/ei/pp/Pneipp_b14_s0p.do', dict(CURR_PARAMS, SHL_IDF_CD=key))
            files = parse_attachments(html)
            rec['files'] = files
            cands = sorted(files, key=lambda f: score(f['title']), reverse=True)
            rec['candidates'] = [{'title': c['title'], 'score': score(c['title'])} for c in cands]
            picked, downloaded = [], []
            for c in cands[:3]:
                if score(c['title']) < 0 and len(cands) > 1:
                    continue
                q = urllib.parse.urlencode({'SHL_IDF_CD': key, 'JG_BURYU_CD': 'JG020', 'JG_HANGMOK_CD': '05',
                                             'JG_GUBUN': '1', 'JG_YEAR': '2026', 'JG_CHASU': '1',
                                             'USE_YN': 'Y', 'FILE_SEQ': c['seq']})
                raw = op.open('https://www.schoolinfo.go.kr/servlets/EiFileDownLoad.do?' + q).read()
                ext = os.path.splitext(c['title'])[1].lower()
                if raw[:4] == b'%PDF': ext = '.pdf'
                elif raw[:2] == b'PK' and ext not in ('.hwpx', '.xlsx'): ext = '.hwpx'
                elif raw[:4] == b'\xd0\xcf\x11\xe0': ext = ext if ext in ('.hwp', '.xls') else '.hwp'
                fn = re.sub(r'[^\w가-힣.\-]+', '_', f"{s['name']}__{c['title']}")[-90:] + ext
                path = os.path.join(PDF, fn)
                open(path, 'wb').write(raw)
                c2 = dict(c, file=os.path.relpath(path, PDF), bytes=len(raw), ext=ext)
                picked.append(c2)
                downloaded.append(c2)
            rec['downloaded'] = picked
        except Exception as e:
            rec['status'] = 'error'
            rec['reason'] = str(e)[:200]
            op = new_session()
        result[key] = rec
        json.dump(result, open(res_path, 'w'), ensure_ascii=False, indent=1)
        print(f"{i+1}/{len(schools)} {s['name']}: files={len(rec.get('files',[]))} got={len(rec.get('downloaded',[]))}", flush=True)
        time.sleep(0.3)

if __name__ == '__main__':
    main()
