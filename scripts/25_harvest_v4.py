#!/usr/bin/env python3
"""Phase 4 — 전국 1,812교 2-가 편제표 첨부 수집.

20_harvest_v3.py 와 같은 규칙(첨부 제목 점수·상위 3건·3-가-1 학생 수)을 쓰되,
스레드로 병렬 수집하고 `--budget` 초마다 멈춰 이어 돌린다(재개 가능).
결과: build/harvest_v4.json, 첨부: build/files_v4/
"""
import argparse, json, os, re, threading, time, urllib.parse, urllib.request, http.cookiejar
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
BUILD = os.path.join(BASE, 'build')
FILES = os.path.join(BUILD, 'files_v4')
os.makedirs(FILES, exist_ok=True)
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/122.0 Safari/537.36')

STUDENT_PARAMS = {'GS_HANGMOK_CD': '01', 'GS_HANGMOK_NO': '3-가-1', 'GS_HANGMOK_NM': '학교 현황',
                  'GS_BURYU_CD': 'JG010', 'JG_BURYU_CD': 'JG030', 'JG_HANGMOK_CD': '62', 'JG_GUBUN': '1',
                  'GS_TYPE': 'Y', 'JG_YEAR': '2026', 'JG_YEAR2': '2026',
                  'CHOSEN_JG_YEAR': '2026', 'PRE_JG_YEAR': '2026'}
CURR_PARAMS = {'GS_HANGMOK_CD': '14', 'GS_HANGMOK_NO': '2-가',
               'GS_HANGMOK_NM': '학교교육과정 편성ㆍ운영 및 평가에 관한 사항',
               'GS_BURYU_CD': 'JG100', 'JG_BURYU_CD': 'JG020', 'JG_HANGMOK_CD': '05', 'JG_GUBUN': '1',
               'GS_TYPE': 'Y', 'JG_YEAR': '2026', 'JG_YEAR2': '2026',
               'CHOSEN_JG_YEAR': '2026', 'PRE_JG_YEAR': '2026'}

_local = threading.local()
_lock = threading.Lock()


def new_session():
    cj = http.cookiejar.MozillaCookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.addheaders = [('User-Agent', UA), ('Referer', 'https://www.schoolinfo.go.kr/ei/ss/pneiss_a03_s0.do'),
                     ('X-Requested-With', 'XMLHttpRequest')]
    op.open('https://www.schoolinfo.go.kr/ei/ss/pneiss_a03_s0.do', timeout=60).read()
    return op


def op():
    o = getattr(_local, 'op', None)
    if o is None:
        o = _local.op = new_session()
    return o


def post_html(url, data, timeout=90):
    body = urllib.parse.urlencode(data, encoding='euc-kr').encode()
    return op().open(urllib.request.Request(url, data=body), timeout=timeout).read().decode('euc-kr', 'replace')


def parse_counts(html):
    out = {}
    for key, tag in (('classes', '학급수'), ('students', '학생수')):
        m = re.search(r'<a id="chart\d+"[^>]*>\s*' + tag + r'(.*?)</a>', html, re.S)
        if not m:
            continue
        d = {}
        for g, v in re.findall(r'(\d학년)\s*:\s*([\d.]+)', m.group(1)):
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
    # '교육 과정'처럼 띄어 쓴 표제도 같은 말로 보도록 공백을 지운 사본으로 점수를 매긴다
    t = (title or '').replace(' ', '')
    s = 0
    if '교육과정' in t: s += 8
    if '편성' in t and '운영' in t: s += 8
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
    if title.lower().endswith('.zip'): s += 5
    if '평가' in t and '교육과정' not in t: s -= 8
    if '운영계획' in t and '창체' in t: s -= 10
    if title.lower().endswith(('.xlsx', '.xls')): s += 2
    if title.lower().endswith('.hwp'): s -= 1
    return s


def ext_of(raw, title):
    ext = os.path.splitext(title)[1].lower()
    if raw[:4] == b'%PDF':
        return '.pdf'
    if raw[:2] == b'PK':
        return ext if ext in ('.hwpx', '.xlsx', '.zip', '.docx') else '.hwpx'
    if raw[:4] == b'\xd0\xcf\x11\xe0':
        return ext if ext in ('.hwp', '.xls', '.doc') else '.hwp'
    return ext or '.bin'


def harvest_one(s):
    key = s['shlIdfCd']
    rec = {'name': s['name'], 'district': s['district'], 'area': s['area']}
    try:
        html = post_html('https://www.schoolinfo.go.kr/ei/pp/Pneipp_b01_s0p.do', dict(STUDENT_PARAMS, SHL_IDF_CD=key))
        rec['counts'] = parse_counts(html)
        html = post_html('https://www.schoolinfo.go.kr/ei/pp/Pneipp_b14_s0p.do', dict(CURR_PARAMS, SHL_IDF_CD=key))
        files = parse_attachments(html)
        rec['files'] = files
        cands = sorted(files, key=lambda f: score(f['title']), reverse=True)
        rec['candidates'] = [{'title': c['title'], 'score': score(c['title'])} for c in cands]
        picked = []
        for c in cands[:3]:
            if score(c['title']) < 0 and len(cands) > 1:
                continue
            q = urllib.parse.urlencode({'SHL_IDF_CD': key, 'JG_BURYU_CD': 'JG020', 'JG_HANGMOK_CD': '05',
                                        'JG_GUBUN': '1', 'JG_YEAR': '2026', 'JG_CHASU': '1',
                                        'USE_YN': 'Y', 'FILE_SEQ': c['seq']})
            raw = op().open('https://www.schoolinfo.go.kr/servlets/EiFileDownLoad.do?' + q, timeout=240).read()
            ext = ext_of(raw, c['title'])
            base = re.sub(r'[^\w가-힣.\-]+', '_', f"{s['name']}__{c['title']}")[-120:]
            fn = base if os.path.splitext(base)[1].lower() == ext else base + ext
            path = os.path.join(FILES, fn)
            open(path, 'wb').write(raw)
            picked.append({'title': c['title'], 'file': fn, 'bytes': len(raw), 'ext': ext, 'score': score(c['title'])})
        rec['downloaded'] = picked
        rec['done'] = True
    except Exception as e:
        rec['status'] = 'error'
        rec['reason'] = f'{type(e).__name__}: {str(e)[:180]}'
        rec['attempts'] = 1
        _local.op = None
    return key, rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--budget', type=float, default=270.0)
    ap.add_argument('--threads', type=int, default=8)
    a = ap.parse_args()

    schools = json.load(open(os.path.join(BUILD, 'schools_base_v4.json')))
    res_path = os.path.join(BUILD, 'harvest_v4.json')
    result = json.load(open(res_path)) if os.path.exists(res_path) else {}

    # Phase 3(수도권 750교)·Phase 2-A 첨부는 그대로 재사용한다(다시 내려받지 않는다)
    reused = 0
    for prev_name, prev_dir in (('harvest_v3.json', 'files_v3'), ('harvest_v2_all.json', 'files_v2')):
        prev_path = os.path.join(BUILD, prev_name)
        prev = json.load(open(prev_path)) if os.path.exists(prev_path) else {}
        pdir = os.path.join(BUILD, prev_dir)
        for s in schools:
            k = s['shlIdfCd']
            if k in result or k not in prev or not prev[k].get('downloaded'):
                continue
            rec = dict(prev[k], name=s['name'], district=s['district'], area=s['area'], done=True)
            moved = []
            for d in rec['downloaded']:
                src = os.path.join(pdir, d['file'])
                dst = os.path.join(FILES, d['file'])
                if os.path.exists(src) and not os.path.exists(dst):
                    try:
                        os.link(src, dst)
                    except OSError:
                        import shutil; shutil.copy2(src, dst)
                moved.append(d)
            rec['downloaded'] = moved
            result[k] = rec
            reused += 1
    print('재사용', reused)

    todo = [s for s in schools if not result.get(s['shlIdfCd'], {}).get('done')]
    print(f'남은 학교 {len(todo)} / 전체 {len(schools)}')
    t0 = time.time()
    n = 0
    with ThreadPoolExecutor(max_workers=a.threads) as ex:
        futs = {}
        it = iter(todo)
        # 예산 안에서만 새 작업을 던진다
        for s in it:
            if time.time() - t0 > a.budget:
                break
            futs[ex.submit(harvest_one, s)] = s
            time.sleep(0.05)
        for f in as_completed(futs):
            s = futs[f]
            try:
                key, rec = f.result()
            except Exception as e:
                key, rec = s['shlIdfCd'], {'name': s['name'], 'status': 'error', 'reason': str(e)[:120], 'attempts': 1}
            with _lock:
                old = result.get(key, {})
                if old.get('done') and not rec.get('done'):
                    continue
                result[key] = rec
                n += 1
                if n % 10 == 0:
                    json.dump(result, open(res_path, 'w'), ensure_ascii=False)
                print(f"[{n}/{len(futs)}] {s['name']}({s['district']}): 첨부 {len(rec.get('files') or [])}건, "
                      f"받음 {len(rec.get('downloaded') or [])}건 {rec.get('reason','')[:60]}", flush=True)
    json.dump(result, open(res_path, 'w'), ensure_ascii=False)
    done = sum(1 for s in schools if result.get(s['shlIdfCd'], {}).get('done'))
    print(f'진행 {done}/{len(schools)}  경과 {time.time()-t0:.0f}s')


if __name__ == '__main__':
    main()
