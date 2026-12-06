#!/usr/bin/env python3
"""Phase 4 — 입학년도별 편제 버전 빌드(2025·2026·2027 공존).

배포 데이터(data/schools/{sido}.json)는 지금까지 학교당 편제표 **하나**(cohortYear)만 담았다.
이 스크립트는 build/files_v4 에 캐시된 2-가 첨부를 다시 읽어, 문서 안의 표를 **입학년도별로
나눠** 연도별 과목 목록을 만들고, 학교 레코드의 `versions` 에 실제로 확인된 연도만 심는다.

원칙
  · 없는 연도를 만들지 않는다 — 문서에 그 연도의 표가 있어야만 버전이 생긴다.
  · 기본 버전(cohortYear, 화면 기본값)은 건드리지 않는다 — versions 에는 그 밖의 연도만 담는다.
  · 기존 연도는 지우지 않는다(병합). 27_refresh 가 새 공시를 더할 때도 같은 규칙을 쓴다.

  python3 scripts/30_build_versions.py --workers 8
  python3 scripts/30_build_versions.py --only 가락고등학교,안동고등학교 --report
"""
import argparse
import importlib.util
import json
import os
import re
import sys
import time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.abspath(HERE + '/..')
BUILD = os.path.join(BASE, 'build')
DATA = os.path.join(BASE, 'data')
sys.path.insert(0, HERE)

import subjectdict  # noqa: E402
import cohort_store  # noqa: E402


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


p26 = load_module('p26', os.path.join(HERE, '26_build_data_v4.py'))
key_of = p26.key_of
gua_of = p26.gua

MIN_SUBJECTS = 12          # 이보다 적으면 그 연도는 '읽지 못한 표'로 보고 버전을 만들지 않는다
VERIFIED_SUBJECTS = 20     # 완전 인식 기준(기본 데이터와 같은 잣대)
YEARS = {str(y) for y in range(2024, 2028)}   # 담는 입학년도 — 표제 오인(2018·2043 등)을 막는다
FILE_LIMIT = 50            # 파일 하나에 쓸 시간 상한(초) — 스캔·초대형 PDF가 전체를 막지 않게


class _FileTimeout(Exception):
    pass


def _on_alarm(_sig, _frm):
    raise _FileTimeout()


def canon(nm):
    nm = re.sub(r'^[\s★☆※○●◎◇◆*·\-–]+', '', nm or '')
    nm = re.sub(r'[\s★☆※○●◎◇◆*·\-–]+$', '', nm)
    nm = re.sub(r'\s+', ' ', nm).strip()
    nm = p26.strip_header_prefix(nm)
    nm = p26.strip_type_artifact(nm)
    kk = key_of(nm)
    if kk in p26.CANON_DISPLAY:
        nm = p26.CANON_DISPLAY[kk]
    elif subjectdict.is_known(nm):
        nm = subjectdict.DICT_KEYS.get(subjectdict.key_of(nm), nm)
    return nm


def clean(raw, dict_keys):
    """rows_to_subjects 결과 → 배포 형식 과목 목록(기본 데이터와 같은 규칙)."""
    out = {}
    for k, v in (raw or {}).items():
        nm = canon(v.get('name', ''))
        if not nm or not p26.valid_name(nm):
            continue
        kk = key_of(nm)
        if not (subjectdict.is_known(nm) or kk in dict_keys):
            continue
        terms = [t for t in (v.get('terms') or []) if re.fullmatch(r'[1-3]-[12]', str(t))]
        grades = [g for g in (v.get('grades') or []) if g in (1, 2, 3)]
        for t in terms:
            g = int(t[0])
            if g not in grades:
                grades.append(g)
        item = {'name': nm, 'gua': v.get('gua') or gua_of(nm),
                'grades': sorted(grades), 'terms': sorted(terms),
                'conditional': bool(v.get('conditional'))}
        cr = v.get('credit')
        if isinstance(cr, (int, float)) and 0 < cr <= 12:
            item['credit'] = int(cr) if float(cr).is_integer() else cr
        if v.get('group') and len(terms) == 1:
            g = str(v['group'])
            if re.fullmatch(r'T[1-3]-[12]-[가-힣·]{1,6}', g):
                item['group'] = g
        pk = v.get('pickLimit')
        if isinstance(pk, int) and 0 < pk <= 20:
            item['pickLimit'] = pk
        old = out.get(kk)
        if old:
            old['grades'] = sorted(set(old['grades']) | set(item['grades']))
            old['terms'] = sorted(set(old['terms']) | set(item['terms']))
            old['conditional'] = old['conditional'] or item['conditional']
            if item.get('credit') and not old.get('credit'):
                old['credit'] = item['credit']
            if item.get('group') and not old.get('group'):
                old['group'] = item['group']
        else:
            out[kk] = item
    return sorted(out.values(), key=lambda x: x['name'])


DICT_KEYS = set()


def _init(dict_keys):
    global DICT_KEYS
    DICT_KEYS = set(dict_keys)


def build_one(job):
    sid, name, area, files = job
    import signal
    import cohortdocs
    signal.signal(signal.SIGALRM, _on_alarm)
    per_year = {}
    seen = set()
    errors = []
    for f in files:
        path = os.path.join(BUILD, 'files_v4', f['file'])
        if not os.path.exists(path):
            continue
        t0 = time.time()
        signal.setitimer(signal.ITIMER_REAL, FILE_LIMIT)
        try:
            vs = cohortdocs.doc_versions(path, f.get('ext') or os.path.splitext(path)[1])
        except _FileTimeout:
            errors.append('%s: 시간 상한 %d초 초과 — 읽지 못함' % (f.get('title', '')[:40], FILE_LIMIT))
            continue
        except Exception as e:
            errors.append('%s: %s %s' % (f.get('title', '')[:30], type(e).__name__, str(e)[:60]))
            continue
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
        dt = time.time() - t0
        if dt > 5:
            try:
                with open(os.path.join(BUILD, 'versions_slow.log'), 'a', encoding='utf-8') as sf:
                    sf.write('%.1f\t%s\t%s\n' % (dt, name, f.get('title', '')[:70]))
            except Exception:
                pass
        for y, d in vs.items():
            if not y:
                continue
            seen.add(str(y))
            subs = clean(d.get('subjects'), DICT_KEYS)
            with_terms = sum(1 for x in subs if x['terms'])
            known = sum(1 for x in subs if subjectdict.is_known(x['name']))
            per_year.setdefault(str(y), []).append({
                'subjects': subs, 'with_terms': with_terms, 'known': known,
                'file': f.get('title') or os.path.basename(path),
                'format': d.get('format'), 'rows': len(d.get('rows') or []),
                'rowsWithSemester': d.get('rowsWithSemester') or 0,
                'secs': round(dt, 1)})
    chosen = {}
    for y, cands in per_year.items():
        if y not in YEARS:
            continue
        cands.sort(key=lambda c: (c['with_terms'], c['known'], len(c['subjects'])), reverse=True)
        best = cands[0]
        if len(best['subjects']) < MIN_SUBJECTS:
            continue
        if best['known'] >= VERIFIED_SUBJECTS and best['with_terms'] >= 5:
            st, reason = 'verified', ''
        else:
            st = 'partial'
            reason = '%s학년도 입학생 편제표 일부만 인식(과목 %d개)' % (y, len(best['subjects']))
            if not best['with_terms']:
                reason += ' — 학기 배정 값 미확인'
        chosen[y] = {'st': st, 'r': reason, 'f': best['file'], 'subjects': best['subjects'],
                     'known': best['known'], 'with_terms': best['with_terms'],
                     'cands': len(cands)}
    return {'id': sid, 'name': name, 'area': area, 'years': chosen, 'seen': sorted(seen),
            'errors': errors}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workers', type=int, default=6)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--offset', type=int, default=0, help='앞에서부터 건너뛸 학교 수(긴 작업을 나눠 돌릴 때)')
    ap.add_argument('--no-index', action='store_true', help='색인 집계는 마지막 조각에서만 갱신한다')
    ap.add_argument('--progress', default=os.path.join(BUILD, 'versions_progress.jsonl'),
                    help='학교별 추출 결과를 한 줄씩 쌓는 진행 파일(중단되어도 이어서 한다)')
    ap.add_argument('--extract-only', action='store_true', help='추출만 하고 배포 데이터는 쓰지 않는다')
    ap.add_argument('--from-jsonl', action='store_true', help='진행 파일만 읽어 배포 데이터를 쓴다')
    ap.add_argument('--fresh', action='store_true', help='진행 파일을 무시하고 다시 추출한다')
    ap.add_argument('--only', default='', help='쉼표로 구분한 학교명')
    ap.add_argument('--report', action='store_true', help='배포 데이터를 쓰지 않고 결과만 본다')
    a = ap.parse_args()

    harvest = json.load(open(os.path.join(BUILD, 'harvest_v4.json'), encoding='utf-8'))
    idx = json.load(open(os.path.join(DATA, 'schools_index.json'), encoding='utf-8'))
    meta = idx['meta']
    base = {}
    for area, slug in meta['areaSlug'].items():
        for s in json.load(open(os.path.join(DATA, 'schools', slug + '.json'), encoding='utf-8'))['schools']:
            base[s['id']] = s
    subj = json.load(open(os.path.join(DATA, 'subjects.json'), encoding='utf-8'))
    dict_keys = {key_of(x['name']) for x in subj['subjects']}

    only = {x.strip() for x in a.only.split(',') if x.strip()}
    jobs = []
    for sid, h in harvest.items():
        s = base.get(sid)
        if not s:
            continue
        if only and s['name'] not in only:
            continue
        files = [d for d in (h.get('downloaded') or []) if d.get('file')]
        if not files:
            continue
        jobs.append((sid, s['name'], s['area'], files))
    if a.offset:
        jobs = jobs[a.offset:]
    if a.limit:
        jobs = jobs[:a.limit]
    print('버전 추출 대상 %d교 · 파일 %d개' % (len(jobs), sum(len(j[3]) for j in jobs)))

    done = {}
    if not a.fresh and os.path.exists(a.progress):
        for line in open(a.progress, encoding='utf-8'):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue          # 중단 시 잘린 마지막 줄
            done[r['id']] = r
    if a.from_jsonl:
        results = [done[j[0]] for j in jobs if j[0] in done]
        print('진행 파일에서 %d교를 읽었습니다' % len(results))
        if not results:
            return
        return finish(results, base, a)

    todo = [j for j in jobs if j[0] not in done]
    print('이미 추출 %d교 · 이번에 추출 %d교' % (len(jobs) - len(todo), len(todo)))

    t0 = time.time()
    prog = open(a.progress, 'a', encoding='utf-8')

    def _save(r):
        prog.write(json.dumps(r, ensure_ascii=False) + '\n')
        prog.flush()

    if a.workers <= 1:
        _init(dict_keys)
        results = []
        for i, j in enumerate(todo, 1):
            r = build_one(j)
            _save(r)
            results.append(r)
            if i % 50 == 0:
                print('  …%d/%d  %.0fs' % (i, len(todo), time.time() - t0), flush=True)
    else:
        from multiprocessing import Pool
        results = []
        with Pool(a.workers, initializer=_init, initargs=(dict_keys,)) as pool:
            for i, r in enumerate(pool.imap_unordered(build_one, todo, chunksize=4), 1):
                _save(r)
                results.append(r)
                if i % 100 == 0:
                    print('  …%d/%d  %.0fs' % (i, len(todo), time.time() - t0), flush=True)
    prog.close()
    print('추출 완료 %.0fs' % (time.time() - t0))
    if a.extract_only:
        print('추출만 마쳤습니다 — 이어서 --from-jsonl 로 배포 데이터를 쓰세요')
        return
    results = [done[j[0]] if j[0] in done else r for j, r in zip(jobs, results)]
    return finish(results, base, a)


def finish(results, base, a):

    # ---- 통계 ----
    year_schools = Counter()
    year_status = Counter()
    multi = Counter()
    for r in results:
        years = sorted(y for y in r['years'])
        r['seen'] = [y for y in (r.get('seen') or []) if y in YEARS]
        r['years'] = {y: v for y, v in r['years'].items() if y in YEARS}
        years = sorted(r['years'])
        multi[len(years)] += 1
        for y, v in r['years'].items():
            base_year = (base.get(r['id']) or {}).get('cohortYear')
            if base_year and str(base_year) == y:
                continue          # 기본 버전이 이미 그 연도를 담고 있다
            year_schools[y] += 1
            year_status[(y, v['st'])] += 1
    print('연도별 신규 버전(기본 버전 제외):', dict(sorted(year_schools.items())))
    print('연도×상태:', dict(sorted(year_status.items())))
    print('추출 연도 수 분포:', dict(sorted(multi.items())))

    raw = [{'id': r['id'], 'name': r['name'], 'years': {y: {k: v[k] for k in ('st', 'r', 'f', 'known', 'with_terms', 'cands')}
                                                          for y, v in r['years'].items()},
            'seen': r['seen'], 'errors': r['errors']} for r in results]
    json.dump({'generatedAt': time.strftime('%Y-%m-%dT%H:%M:%S'), 'count': len(raw),
               'yearSchoolCount': dict(year_schools), 'schools': raw},
              open(os.path.join(BUILD, 'cohort_versions.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)

    if a.report:
        for r in results[:40]:
            s = base.get(r['id']) or {}
            print('%-14s %-6s base=%-4s years=%s seen=%s' % (
                r['name'][:14], r['area'], s.get('cohortYear'),
                ','.join('%s(%s,%d)' % (y, v['st'][0], len(v['subjects'])) for y, v in sorted(r['years'].items())),
                ','.join(r['seen'])))
        return

    # ---- 배포 데이터에 심기 ----
    by_area = {}
    for r in results:
        by_area.setdefault(r['area'], []).append(r)
    total_written = 0
    for area, rows in by_area.items():
        doc = cohort_store.load_area(area)
        smap = {s['id']: s for s in doc['schools']}
        for r in rows:
            s = smap.get(r['id'])
            if not s:
                continue
            base_year = s.get('cohortYear')
            for y in [k for k in (s.get('versions') or {}) if k not in YEARS]:
                s['versions'].pop(y, None)     # 표제 오인으로 들어간 연도는 걷어낸다
            versions = {}
            for y, v in r['years'].items():
                if base_year and str(base_year) == y:
                    continue
                versions[y] = {'st': v['st'], 'r': v['r'], 'f': v['f'], 'subjects': v['subjects']}
            if not versions:
                # 새로 확인된 연도가 없어도, 이전에 저장된 연도는 그대로 둔다
                if s.get('versions'):
                    continue
                s['cohortYears'] = [str(base_year)] if base_year else []
                if r['seen']:
                    extra = sorted(set(r['seen']) - set(s['cohortYears']))
                    if extra:
                        s['cs'] = extra
                continue
            cohort_store.set_versions(doc, s, versions, seen=r['seen'], base_year=base_year)
            total_written += 1
        cohort_store.save_area(area, doc)
        print('  %s 상세 저장 — 버전 심은 학교 %d교' % (area, len(rows)))

    # ---- 색인: 연도 비트 + meta 집계 ----
    if a.no_index:
        print('색인 집계는 건너뜁니다(--no-index)')
        return
    cnt = cohort_store.refresh_index()
    print('색인 연도 집계:', cnt)
    print('버전을 심은 학교', total_written)
    for fn in ('schools_index.json',):
        print(fn, round(os.path.getsize(os.path.join(DATA, fn)) / 1024), 'KB')


if __name__ == '__main__':
    main()
