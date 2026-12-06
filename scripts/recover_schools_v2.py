#!/usr/bin/env python3
"""Stage B (W2-01, W2-02, W2-03): Real schoolinfo.go.kr recovery, multi-attachment parsing,
and source audit harvesting without losing existing permanent UUIDs or degrading verified data.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
import glob
import io
import json
import os
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
import http.cookiejar
import zipfile
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(BASE, 'scripts'))

import subjectdict
_p15_mod = __import__('15_parse_v2')
_p26_mod = __import__('26_build_data_v4')
_aud_mod = __import__('audit_partial_quality')

DATA = os.path.join(BASE, 'data')
BUILD = os.path.join(BASE, 'build')
QA_DIR = os.path.join(BUILD, 'qa')
FILES_DIR = os.path.join(BUILD, 'files_v2_recovery')
HARVEST_CACHE = os.path.join(QA_DIR, 'w2_recovery_harvest.json')
LOG_PATH = os.path.join(QA_DIR, 'w2_recovery_log.json')
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/122.0 Safari/537.36')

CURR_PARAMS = {
    'GS_HANGMOK_CD': '14',
    'GS_HANGMOK_NO': '2-가',
    'GS_HANGMOK_NM': '학교교육과정 편성ㆍ운영 및 평가에 관한 사항',
    'GS_BURYU_CD': 'JG100',
    'JG_BURYU_CD': 'JG020',
    'JG_HANGMOK_CD': '05',
    'JG_GUBUN': '1',
    'GS_TYPE': 'Y',
    'JG_YEAR': '2026',
    'JG_YEAR2': '2026',
    'CHOSEN_JG_YEAR': '2026',
    'PRE_JG_YEAR': '2026',
}

_local = threading.local()
_lock = threading.Lock()


def new_session():
    cj = http.cookiejar.MozillaCookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.addheaders = [
        ('User-Agent', UA),
        ('Referer', 'https://www.schoolinfo.go.kr/ei/ss/pneiss_a03_s0.do'),
        ('X-Requested-With', 'XMLHttpRequest'),
    ]
    op.open('https://www.schoolinfo.go.kr/ei/ss/pneiss_a03_s0.do', timeout=45).read()
    return op


def get_op():
    o = getattr(_local, 'op', None)
    if o is None:
        o = _local.op = new_session()
    return o


def post_html(url, data, timeout=45):
    body = urllib.parse.urlencode(data, encoding='euc-kr').encode()
    return get_op().open(urllib.request.Request(url, data=body), timeout=timeout).read().decode('euc-kr', 'replace')


def parse_attachments(html):
    files = []
    for m in re.finditer(r'getEiFile\d+\(\'(\d+)\'\);?"\s+title="([^"]*)"', html):
        t = re.sub(r'\s+(pdf문서|한글문서|엑셀문서|알수없는)\s*첨부파일\s*$', '', m.group(2)).strip()
        files.append({'seq': m.group(1), 'title': t})
    return files


def score_title(title):
    t = (title or '').replace(' ', '')
    s = 0
    if '교육과정' in t: s += 8
    if '편성' in t and '운영' in t: s += 8
    if '편제' in t: s += 14
    if '학점' in t and '배당' in t: s += 10
    if '교육계획' in t: s += 4
    if '입학생' in t: s += 5
    if re.search(r'2025학년도\s*(?:입학생|신입생|특목고)', t): s += 32
    elif re.search(r'2025.*(?:입학생|신입생)', t): s += 28
    elif '2025' in t: s += 14
    if re.search(r'2026학년도\s*(?:입학생|신입생)', t): s += 8
    if re.search(r'2023학년도|2024학년도', t): s -= 10
    if '학사일정' in t: s -= 22
    if '창의적' in t or '창체' in t or '체험활동' in t: s -= 20
    if '평가계획' in t and '편성' not in t and '편제' not in t: s -= 12
    low = (title or '').lower()
    if low.endswith(('.xlsx', '.xls')): s += 8
    if low.endswith('.zip'): s += 5
    if low.endswith('.pdf'): s += 3
    if low.endswith('.hwp'): s -= 1
    return s


def detect_ext(raw, title):
    ext = os.path.splitext(title or '')[1].lower()
    if raw[:4] == b'%PDF':
        return '.pdf'
    if raw[:2] == b'PK':
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                names = z.namelist()
                if any(n.startswith('xl/') for n in names):
                    return '.xlsx'
                if any(n.startswith('Contents/') for n in names):
                    return '.hwpx'
        except Exception:
            pass
        return ext if ext in ('.xlsx', '.hwpx', '.zip', '.docx') else '.zip'
    if raw[:4] == b'\xd0\xcf\x11\xe0':
        # Check OLE streams: Book/Workbook => .xls, FileHeader => .hwp
        try:
            import olefile
            with olefile.OleFileIO(io.BytesIO(raw)) as ole:
                streams = ['/'.join(p) for p in ole.listdir()]
                if 'Workbook' in streams or 'Book' in streams:
                    return '.xls'
                if 'FileHeader' in streams and any(s.startswith('BodyText/') for s in streams):
                    return '.hwp'
        except Exception:
            pass
        return ext if ext in ('.hwp', '.xls', '.doc') else '.hwp'
    return ext or '.bin'


def download_school_files(school_entry):
    sid = school_entry['id']
    rec = {'id': sid, 'name': school_entry['name'], 'area': school_entry.get('area', ''), 'files': [], 'downloaded': []}
    try:
        html = post_html('https://www.schoolinfo.go.kr/ei/pp/Pneipp_b14_s0p.do', dict(CURR_PARAMS, SHL_IDF_CD=sid))
        files = parse_attachments(html)
        rec['files'] = files
        cands = sorted(files, key=lambda f: score_title(f['title']), reverse=True)
        for c in cands[:6]:
            q = urllib.parse.urlencode({
                'SHL_IDF_CD': sid,
                'JG_BURYU_CD': 'JG020',
                'JG_HANGMOK_CD': '05',
                'JG_GUBUN': '1',
                'JG_YEAR': '2026',
                'JG_CHASU': '1',
                'USE_YN': 'Y',
                'FILE_SEQ': c['seq'],
            })
            raw = get_op().open('https://www.schoolinfo.go.kr/servlets/EiFileDownLoad.do?' + q, timeout=90).read()
            ext = detect_ext(raw, c['title'])
            safe = re.sub(r'[^\w가-힣.\-]+', '_', f"{sid[:8]}_{c['seq']}_{c['title']}")[-110:]
            fn = safe if os.path.splitext(safe)[1].lower() == ext else safe + ext
            path = os.path.join(FILES_DIR, fn)
            with open(path, 'wb') as f:
                f.write(raw)
            rec['downloaded'].append({
                'seq': c['seq'],
                'title': c['title'],
                'file': fn,
                'bytes': len(raw),
                'ext': ext,
                'score': score_title(c['title']),
            })
        rec['done'] = True
    except Exception as e:
        rec['done'] = False
        rec['error'] = f'{type(e).__name__}: {str(e)[:150]}'
        _local.op = None
    return sid, rec


_MASTER_CACHE = None


def _get_master_lookup():
    global _MASTER_CACHE
    if _MASTER_CACHE is None:
        _MASTER_CACHE = _aud_mod.load_master_lookup()
    return _MASTER_CACHE


def parsed_to_clean_subjects(best_res, sc_meta, src_title):
    """Convert raw rows_to_subjects dict into cleaned data/schools format preserving provenance & pickLimit."""
    raw_subs = best_res.get('subjects') or {}
    out_subs = []
    seen = set()
    by_rev_key, by_key = _get_master_lookup()
    cohort = str(best_res.get('cohortYear') or sc_meta.get('cohortYear') or '')
    pref_rev = '2015' if cohort in ('2023', '2024') else '2022'
    src_url = sc_meta.get('homepage') or ''
    ext_method = best_res.get('format') or 'unknown'

    for _k, v in sorted(raw_subs.items(), key=lambda kv: kv[1].get('name', '')):
        nm = re.sub(r'^[\s★☆※○●◎◇◆*·\-–]+', '', v.get('name', ''))
        nm = re.sub(r'[\s★☆※○●◎◇◆*·\-–]+$', '', nm)
        nm = re.sub(r'\s+', ' ', nm).strip()
        nm = _p26_mod.strip_header_prefix(nm)
        nm = _p26_mod.strip_type_artifact(nm)
        kk = _p26_mod.key_of(nm)
        if kk in _p26_mod.CANON_DISPLAY:
            nm = _p26_mod.CANON_DISPLAY[kk]
        elif subjectdict.is_known(nm):
            nm = subjectdict.DICT_KEYS.get(subjectdict.key_of(nm), nm)
        if kk in seen or not _p26_mod.valid_name(nm):
            continue
        if not subjectdict.is_known(nm) and _aud_mod.key_of(nm) not in by_key:
            continue
        seen.add(kk)

        mk = _aud_mod.key_of(nm)
        entry = by_rev_key.get((pref_rev, mk)) or by_key.get(mk)
        cr = v.get('credit')
        has_cr = isinstance(cr, (int, float)) and 0 < cr <= 12
        cr_val = (int(cr) if float(cr).is_integer() else float(cr)) if has_cr else None
        pick_val = v.get('pickLimit') if isinstance(v.get('pickLimit'), int) and v['pickLimit'] > 0 else None

        item = {
            'name': nm,
            'gua': (v.get('gua') if v.get('gua') in _p15_mod.GUA_SET else None) or _p26_mod.gua(nm),
            'grades': v.get('grades') or [],
            'terms': v.get('terms') or [],
            'conditional': bool(v.get('conditional') or pick_val is not None),
            'serviceSubjectId': entry['serviceSubjectId'] if entry else None,
            'curriculumRevision': entry['curriculumRevision'] if entry else 'unknown',
            'courseType': _aud_mod.infer_course_type(nm, v.get('gua', ''), entry),
            'gradeScalePolicy': _aud_mod.infer_grade_policy(nm, v.get('gua', ''), entry),
            'provenance': {
                'sourceFile': src_title,
                'cohortYear': best_res.get('cohortYear'),
                'extractionMethod': ext_method,
                'sourceUrl': src_url,
                'sourcePage': v.get('sourcePage'),
                'rowRef': v.get('rowRef'),
            },
            'pickLimit': pick_val,
            'creditConfirmed': has_cr,
        }
        if has_cr:
            item['credit'] = cr_val
        elif entry and entry.get('defaultCredits') is not None:
            item['defaultCreditHint'] = entry['defaultCredits']
        else:
            item['defaultCreditHint'] = None
        if v.get('group'):
            item['group'] = v['group']
        out_subs.append(item)
    return out_subs


def school_quality_tuple(sc):
    subs = sc.get('subjects') or []
    st = sc.get('dataStatus', 'needs_manual')
    st_rank = 2 if st == 'verified' else (1 if st == 'partial' else 0)
    non_trunc = 1 if len(subs) >= 15 else 0
    has_2025 = 1 if sc.get('cohortYear') == '2025' else 0
    has_credit = sum(1 for s in subs if s.get('creditConfirmed'))
    has_pick = sum(1 for s in subs if s.get('pickLimit'))
    has_terms = sum(1 for s in subs if s.get('terms'))
    has_clean_cr = 1 if (has_credit >= 15 and len(subs) >= 25) else 0
    return (st_rank, non_trunc, has_2025, has_clean_cr, len(subs), has_credit, has_pick, has_terms)


def parse_best_for_school(harvest_rec, sc_meta):
    downloads = sorted(harvest_rec.get('downloaded') or [], key=lambda d: d.get('score', 0), reverse=True)
    candidates = []
    attempts = []
    for d in downloads:
        if d.get('score', 0) <= -12 and candidates:
            continue
        path = os.path.join(FILES_DIR, d['file'])
        if not os.path.exists(path):
            continue
        try:
            r = _p15_mod.parse_file(path, d['ext'])
        except Exception as e:
            attempts.append({'file': d['title'], 'ext': d['ext'], 'error': f'{type(e).__name__}: {str(e)[:80]}'})
            continue
        if not r:
            attempts.append({'file': d['title'], 'ext': d['ext'], 'subjects': 0})
            continue
        subs = parsed_to_clean_subjects(r, sc_meta, d['title'])
        status = r.get('status') or 'needs_manual'
        reason = r.get('reason') or ''
        with_sem = sum(1 for s in subs if s.get('terms'))
        # Strict integrity: verified ONLY with cohort 2025 + >=20 subs + >=5 semester rows + no partial reason
        if len(subs) < 5:
            status = 'needs_manual'
            reason = f'편제표에서 과목명을 5개 이상 확인하지 못함(확인 {len(subs)}개)'
        elif len(subs) < 20:
            status = 'partial'
            reason = f'편제표 일부만 인식(과목 {len(subs)}개) — 학년·학기 귀속 일부만 확인'
        elif r.get('cohortYear') == '2025' and with_sem >= 5 and status == 'verified' and not reason:
            status = 'verified'
        elif status == 'verified':
            status = 'partial'
            reason = reason or '입학년도 2025 또는 학기 귀속 기준 미달'

        cand = {
            'dataStatus': status,
            'cohortYear': r.get('cohortYear') if status != 'needs_manual' else None,
            'parseFormat': r.get('format'),
            'sourceFile': d['title'],
            'reason': reason,
            'subjects': subs,
        }
        attempts.append({
            'file': d['title'],
            'ext': d['ext'],
            'status': status,
            'cohort': cand['cohortYear'],
            'subjects': len(subs),
            'credits': sum(1 for s in subs if s.get('creditConfirmed')),
            'picks': sum(1 for s in subs if s.get('pickLimit')),
        })
        candidates.append((cand, d.get('score', 0)))

    if not candidates:
        return None, attempts

    best_sc, _best_score = max(candidates, key=lambda pair: school_quality_tuple(pair[0]))
    # 동일 입학년도 분할 첨부(예: 공통 편제표 + 선택과목 안내) 보완 병합
    best_coh = best_sc.get('cohortYear')
    seen_keys = {_p26_mod.key_of(s['name']): s for s in best_sc['subjects']}
    for cand, dscore in candidates:
        if cand is best_sc or dscore < 0:
            continue
        c_coh = cand.get('cohortYear')
        if not best_coh or c_coh != best_coh:
            continue
        if len(cand.get('subjects') or []) < 10:
            continue
        for s in cand['subjects']:
            sk = _p26_mod.key_of(s['name'])
            if sk not in seen_keys:
                best_sc['subjects'].append(s)
                seen_keys[sk] = s
    best_sc['subjects'].sort(key=lambda x: x.get('name', ''))
    return best_sc, attempts


def _worker_parse_one(args_pair):
    sc_meta, hrec = args_pair
    cand, attempts = parse_best_for_school(hrec, sc_meta)
    return sc_meta['id'], cand, attempts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--target', choices=['priority', 'partial_rest', 'credits_rest', 'all_target', 'harvested_all'], default='priority')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--threads', type=int, default=10)
    ap.add_argument('--harvest-only', action='store_true')
    ap.add_argument('--parse-only', action='store_true')
    ap.add_argument('--apply-data', action='store_true', help='Update local data/schools/*.json with improved records')
    args = ap.parse_args()

    os.makedirs(QA_DIR, exist_ok=True)
    os.makedirs(FILES_DIR, exist_ok=True)

    split = json.load(open(os.path.join(QA_DIR, 'sample_split.json'), encoding='utf-8'))
    split_ids = set(split['dev_sample_ids']) | set(split['qa_holdout_ids'])

    school_files = sorted(glob.glob(os.path.join(DATA, 'schools', '*.json')))
    docs = {p: json.load(open(p, encoding='utf-8')) for p in school_files}
    id_to_ref = {}
    for p, doc in docs.items():
        for sc in doc.get('schools', []):
            id_to_ref[sc['id']] = (p, sc)

    harvest = json.load(open(HARVEST_CACHE, encoding='utf-8')) if os.path.exists(HARVEST_CACHE) else {}

    targets = []
    for sid, (_p, sc) in id_to_ref.items():
        st = sc.get('dataStatus')
        nsubs = len(sc.get('subjects') or [])
        cr_cnt = sum(1 for s in (sc.get('subjects') or []) if s.get('creditConfirmed'))
        if args.target == 'priority':
            if st == 'needs_manual' or (st == 'partial' and nsubs < 15) or sid in split_ids:
                targets.append(sc)
        elif args.target == 'partial_rest':
            if st == 'partial':
                targets.append(sc)
        elif args.target == 'credits_rest':
            if st != 'needs_manual' and cr_cnt == 0:
                targets.append(sc)
        elif args.target == 'harvested_all':
            if (harvest.get(sid) or {}).get('downloaded'):
                targets.append(sc)
        else:
            if st != 'verified' or cr_cnt == 0 or sid in split_ids:
                targets.append(sc)

    if args.limit > 0:
        targets = targets[:args.limit]
    print(f'Target={args.target}: {len(targets)} schools selected')

    if not args.parse_only:
        todo = [sc for sc in targets if not harvest.get(sc['id'], {}).get('done')]
        print(f'Harvesting from schoolinfo.go.kr: {len(todo)} pending (cached {len(targets) - len(todo)})')
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=args.threads) as ex:
            futs = {ex.submit(download_school_files, sc): sc for sc in todo}
            done_n = 0
            for fut in as_completed(futs):
                sid, rec = fut.result()
                harvest[sid] = rec
                done_n += 1
                if done_n % 25 == 0 or done_n == len(todo):
                    with open(HARVEST_CACHE + '.tmp', 'w', encoding='utf-8') as f:
                        json.dump(harvest, f, ensure_ascii=False)
                    os.replace(HARVEST_CACHE + '.tmp', HARVEST_CACHE)
                    print(f'  [{done_n}/{len(todo)}] elapsed {time.time() - t0:.1f}s (files={len(rec.get("downloaded", []))})', flush=True)
        with open(HARVEST_CACHE + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(harvest, f, ensure_ascii=False)
        os.replace(HARVEST_CACHE + '.tmp', HARVEST_CACHE)

    if args.harvest_only:
        return

    logs = json.load(open(LOG_PATH, encoding='utf-8')) if os.path.exists(LOG_PATH) else {}
    improved = 0
    upgraded_status = Counter()
    parse_jobs = []
    for sc in targets:
        sid = sc['id']
        hrec = harvest.get(sid)
        if not hrec or not hrec.get('downloaded'):
            logs[sid] = {'id': sid, 'name': sc['name'], 'oldStatus': sc.get('dataStatus'), 'outcome': 'no_files', 'attempts': []}
        else:
            sc_light = {'id': sid, 'name': sc['name'], 'cohortYear': sc.get('cohortYear'), 'homepage': sc.get('homepage', '')}
            parse_jobs.append((sc_light, hrec))

    t_parse = time.time()
    workers = max(1, min(6, args.threads))
    with ProcessPoolExecutor(max_workers=workers) as pex:
        futs = {pex.submit(_worker_parse_one, job): job[0]['id'] for job in parse_jobs}
        for idx, fut in enumerate(as_completed(futs), 1):
            sid = futs[fut]
            sc = id_to_ref[sid][1]
            try:
                _sid, cand, attempts = fut.result()
            except Exception as e:
                logs[sid] = {'id': sid, 'name': sc['name'], 'oldStatus': sc.get('dataStatus'), 'outcome': 'worker_error', 'error': str(e)[:120], 'attempts': []}
                continue
            old_q = school_quality_tuple(sc)
            new_q = school_quality_tuple(cand) if cand else (-1,)
            if cand and new_q > old_q:
                old_st = sc.get('dataStatus')
                improved += 1
                upgraded_status[f"{old_st}->{cand['dataStatus']}"] += 1
                logs[sid] = {
                    'id': sid,
                    'name': sc['name'],
                    'oldStatus': old_st,
                    'newStatus': cand['dataStatus'],
                    'oldSubs': len(sc.get('subjects') or []),
                    'newSubs': len(cand['subjects']),
                    'newCredits': sum(1 for s in cand['subjects'] if s.get('creditConfirmed')),
                    'newPicks': sum(1 for s in cand['subjects'] if s.get('pickLimit')),
                    'outcome': 'improved',
                    'attempts': attempts,
                }
                if args.apply_data:
                    sc['dataStatus'] = cand['dataStatus']
                    sc['cohortYear'] = cand['cohortYear']
                    sc['parseFormat'] = cand['parseFormat']
                    sc['sourceFile'] = cand['sourceFile']
                    sc['reason'] = cand['reason']
                    sc['subjects'] = cand['subjects']
                    if cand['dataStatus'] != 'needs_manual':
                        sc.pop('reasonCode', None)
                        sc.pop('reasonSummary', None)
                    sc['coverageScope'] = _aud_mod.compute_coverage_scope(sc)
                    sc['groupExtractionStatus'] = _aud_mod.compute_group_extraction_status(sc)
            else:
                logs[sid] = {
                    'id': sid,
                    'name': sc['name'],
                    'oldStatus': sc.get('dataStatus'),
                    'newStatus': sc.get('dataStatus'),
                    'outcome': 'kept_existing',
                    'attempts': attempts,
                }
            if idx % 25 == 0 or idx == len(parse_jobs):
                print(f'  parsed [{idx}/{len(parse_jobs)}] ({time.time() - t_parse:.1f}s) improved={improved} {dict(upgraded_status)}', flush=True)

    with open(LOG_PATH + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(logs, f, ensure_ascii=False, indent=1)
    os.replace(LOG_PATH + '.tmp', LOG_PATH)

    if args.apply_data:
        for p, doc in docs.items():
            with open(p + '.tmp', 'w', encoding='utf-8') as f:
                json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
            os.replace(p + '.tmp', p)
        print('Applied improved records to data/schools/*.json')

    print(f'DONE target={args.target}: processed={len(targets)}, improved={improved}, transitions={dict(upgraded_status)}')


if __name__ == '__main__':
    main()
