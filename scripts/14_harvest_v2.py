#!/usr/bin/env python3
"""Phase 2-A — 서울 25개 구 전체 일반고 + 특목·자사·경기 대상 2-가(교육과정 편성·운영·평가) 첨부파일 수집.

- `build/schools_base_v2.json` 목록을 훑으며 `build/harvest_v2.json` 에 진행 상황을 남긴다(재개 가능).
- 한 번 실행에 `--budget` 초까지만 돌고 멈춘다(장시간 수집을 나눠 돌리기 위한 장치).
- 3-가-1(학교 현황) 2026년 학년별 학생 수·학급 수를 함께 받는다.
"""
import argparse, json, os, re, time, urllib.parse, urllib.request, http.cookiejar

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
BUILD = os.path.join(BASE, 'build')
FILES = os.path.join(BUILD, 'files_v2')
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


def new_session():
    cj = http.cookiejar.MozillaCookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.addheaders = [('User-Agent', UA), ('Referer', 'https://www.schoolinfo.go.kr/ei/ss/pneiss_a03_s0.do'),
                     ('X-Requested-With', 'XMLHttpRequest')]
    op.open('https://www.schoolinfo.go.kr/ei/ss/pneiss_a03_s0.do').read()
    return op


def post_html(op, url, data, timeout=60):
    body = urllib.parse.urlencode(data, encoding='euc-kr').encode()
    return op.open(urllib.request.Request(url, data=body), timeout=timeout).read().decode('euc-kr', 'replace')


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


def ext_of(raw, title):
    ext = os.path.splitext(title)[1].lower()
    if raw[:4] == b'%PDF':
        return '.pdf'
    if raw[:2] == b'PK':
        return ext if ext in ('.hwpx', '.xlsx', '.zip', '.docx') else '.hwpx'
    if raw[:4] == b'\xd0\xcf\x11\xe0':
        return ext if ext in ('.hwp', '.xls', '.doc') else '.hwp'
    return ext or '.bin'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--budget', type=float, default=240.0)
    ap.add_argument('--sleep', type=float, default=0.25)
    ap.add_argument('--worker', type=int, default=0)
    ap.add_argument('--workers', type=int, default=1)
    args = ap.parse_args()

    schools = json.load(open(os.path.join(BUILD, 'schools_base_v2.json')))
    tag = '' if args.workers == 1 else f'_{args.worker}'
    res_path = os.path.join(BUILD, f'harvest_v2{tag}.json')
    result = json.load(open(res_path)) if os.path.exists(res_path) else {}
    op = new_session()
    t0 = time.time()
    done_now = 0

    todo = [s for i, s in enumerate(schools)
            if i % args.workers == args.worker and not result.get(s['shlIdfCd'], {}).get('done')]
    print(f'남은 학교 {len(todo)} / 전체 {len(schools)}')
    for i, s in enumerate(todo):
        if time.time() - t0 > args.budget:
            print('예산 소진 — 다음 실행에서 이어서')
            break
        key = s['shlIdfCd']
        rec = result.get(key, {'name': s['name'], 'district': s['district'], 'area': s['area']})
        try:
            if not rec.get('counts'):
                html = post_html(op, 'https://www.schoolinfo.go.kr/ei/pp/Pneipp_b01_s0p.do',
                                 dict(STUDENT_PARAMS, SHL_IDF_CD=key))
                rec['counts'] = parse_counts(html)
            html = post_html(op, 'https://www.schoolinfo.go.kr/ei/pp/Pneipp_b14_s0p.do',
                             dict(CURR_PARAMS, SHL_IDF_CD=key))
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
                raw = op.open('https://www.schoolinfo.go.kr/servlets/EiFileDownLoad.do?' + q, timeout=180).read()
                ext = ext_of(raw, c['title'])
                base = re.sub(r'[^\w가-힣.\-]+', '_', f"{s['name']}__{c['title']}")[-120:]
                fn = base if os.path.splitext(base)[1].lower() == ext else base + ext
                path = os.path.join(FILES, fn)
                open(path, 'wb').write(raw)
                picked.append({'title': c['title'], 'file': fn, 'bytes': len(raw), 'ext': ext, 'score': score(c['title'])})
            rec['downloaded'] = picked
            rec['done'] = True
            rec.pop('status', None)
            rec.pop('reason', None)
        except Exception as e:
            rec['status'] = 'error'
            rec['reason'] = f'{type(e).__name__}: {str(e)[:180]}'
            rec['attempts'] = rec.get('attempts', 0) + 1
            if rec['attempts'] >= 3:
                rec['done'] = True
            try:
                op = new_session()
            except Exception:
                pass
        result[key] = rec
        json.dump(result, open(res_path, 'w'), ensure_ascii=False, indent=1)
        done_now += 1
        n_files = len(rec.get('downloaded') or [])
        mb = sum(x['bytes'] for x in (rec.get('downloaded') or [])) / 1e6
        print(f"[{done_now}/{len(todo)}] {s['name']}({s['district']}): 첨부 {len(rec.get('files') or [])}건, "
              f"받음 {n_files}건 {mb:.1f}MB {rec.get('reason', '')[:70]}", flush=True)
        time.sleep(args.sleep)

    total_done = sum(1 for i, s in enumerate(schools)
                     if i % args.workers == args.worker and result.get(s['shlIdfCd'], {}).get('done'))
    print(f'진행 {total_done}/{len(todo)} (worker {args.worker})')


if __name__ == '__main__':
    main()
