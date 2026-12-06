#!/usr/bin/env python3
"""Phase 4 — 연간 갱신 배치(신규 공시 감지 → 파싱 → diff 리포트).

1회성 수집을 상시 운영으로 넘기기 위한 배치다. 학교알리미 2-가 첨부 목록을 다시 조회해
  · 지난 회차 매니페스트에 없던 첨부(신규 공시)
  · 파일 크기가 바뀐 첨부(교체 공시)
를 찾고, 바뀐 학교만 내려받아 파싱한 뒤 배포 데이터(data/schools/{sido}.json)와 비교해
diff 리포트를 만든다. 사이트 데이터는 --apply 를 줄 때만 바꾼다(기본 dry-run).

  사용 예
    python3 scripts/27_refresh.py --bootstrap            # 지금 수집 결과로 매니페스트 생성
    python3 scripts/27_refresh.py --dry-run --limit 24    # 24개교 표본 감지·재파싱·diff만
    python3 scripts/27_refresh.py --apply --area 부산     # 부산만 실제 갱신
    python3 scripts/27_refresh.py --report-only           # 저장된 diff 로 리포트만 다시 출력

산출물: build/yearly/{year}/manifest.json, diff_report.md, diff.json, failures.txt, files/
"""
import argparse, datetime, hashlib, importlib.util, json, os, re, sys, time
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
BUILD = os.path.join(BASE, 'build')
DATA = os.path.join(BASE, 'data')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# HWP 변환 도구(hwp5proc·hwp5html)는 사용자 로컬 bin 에 있다 — 배치에서도 찾도록 PATH 를 채운다
os.environ['PATH'] = '/workspace/.local/bin:' + os.environ.get('PATH', '')

AREA_ORDER = ['서울', '부산', '대구', '인천', '전남광주', '대전', '울산', '세종',
              '경기', '강원', '충북', '충남', '전북', '경북', '경남', '제주']


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def paths_for(year):
    d = os.path.join(BUILD, 'yearly', str(year))
    os.makedirs(os.path.join(d, 'files'), exist_ok=True)
    return d


def published_data():
    """배포 중인 data/schools/{sido}.json 을 학교 id 로 펼친다."""
    out = {}
    idx_path = os.path.join(DATA, 'schools_index.json')
    slugs = {}
    if os.path.exists(idx_path):
        meta = json.load(open(idx_path, encoding='utf-8')).get('meta', {})
        slugs = meta.get('areaSlug') or {}
    for area, slug in slugs.items():
        p = os.path.join(DATA, 'schools', slug + '.json')
        if not os.path.exists(p):
            continue
        for s in json.load(open(p, encoding='utf-8')).get('schools', []):
            out[s['id']] = s
    return out


def base_schools():
    p = os.path.join(BUILD, 'schools_base_v4.json')
    if os.path.exists(p):
        return json.load(open(p, encoding='utf-8'))
    pub = published_data()
    return [
        {
            'shlIdfCd': s['id'],
            'name': s['name'],
            'area': s.get('area', ''),
            'district': s.get('district', ''),
            'kind': s.get('kind', ''),
        }
        for s in pub.values()
    ]


def manifest_from_harvest(year, harvest_path=None):
    """지금까지 받아 둔 첨부 목록으로 매니페스트를 만든다(최초 1회)."""
    harvest_path = harvest_path or os.path.join(BUILD, 'harvest_v4.json')
    h = json.load(open(harvest_path))
    files = {}
    for k, rec in h.items():
        # 첨부 '목록' 전체를 남긴다(내려받지 않은 첨부까지) — 다음 회차 비교의 기준
        src = rec.get('files') or rec.get('downloaded') or []
        files[k] = [{'title': d.get('title'), 'bytes': d.get('bytes'), 'ext': d.get('ext')} for d in src]
    return {'version': str(year), 'createdAt': datetime.date.today().isoformat(),
            'source': 'build/harvest_v4.json', 'schools': files}


def changed_files(old, new):
    """첨부 목록 비교 → (신규 제목, 사라진 제목, 크기 변경 제목)"""
    oldm = {(f.get('title') or ''): f.get('bytes') for f in (old or [])}
    newm = {(f.get('title') or ''): f.get('bytes') for f in (new or [])}
    added = [t for t in newm if t not in oldm]
    removed = [t for t in oldm if t not in newm]
    resized = [t for t in newm if t in oldm and oldm[t] != newm[t]]
    return added, removed, resized


def pick_sample(schools, limit, area=None, pub=None):
    """지역별로 고르게, 상태가 낮은 학교를 우선해 표본을 만든다(결정적)."""
    pool = [s for s in schools if not area or s['area'] == area]
    if not limit or limit >= len(pool):
        return pool
    by_area = {}
    for s in pool:
        by_area.setdefault(s['area'], []).append(s)
    rank = {'needs_manual': 0, 'partial': 1, 'verified': 2}
    pub = pub or {}
    for a in by_area:
        by_area[a].sort(key=lambda s: (rank.get((pub.get(s['shlIdfCd']) or {}).get('dataStatus'), 3), s['name']))
    out, i = [], 0
    areas = [a for a in AREA_ORDER if a in by_area]
    while len(out) < limit and areas:
        for a in list(areas):
            lst = by_area[a]
            if i < len(lst):
                out.append(lst[i])
                if len(out) >= limit:
                    break
            else:
                areas.remove(a)
        i += 1
    return out


def _as_list(v):
    """파서는 {키: 과목} 사전을, 배포 데이터는 목록을 쓴다 — 둘 다 받는다."""
    if isinstance(v, dict):
        return list(v.values())
    return v or []


def subjects_diff(old, new):
    """과목 목록 비교 — 이름 기준"""
    o = {x['name']: x for x in _as_list(old)}
    n = {x['name']: x for x in _as_list(new)}
    added = sorted(set(n) - set(o))
    removed = sorted(set(o) - set(n))
    changed = []
    for k in sorted(set(o) & set(n)):
        a, b = o[k], n[k]
        fields = []
        if sorted(a.get('grades') or []) != sorted(b.get('grades') or []):
            fields.append('학년 ' + ','.join(map(str, a.get('grades') or [])) + '→' + ','.join(map(str, b.get('grades') or [])))
        if sorted(a.get('terms') or []) != sorted(b.get('terms') or []):
            fields.append('학기 ' + ','.join(map(str, a.get('terms') or [])) + '→' + ','.join(map(str, b.get('terms') or [])))
        if a.get('credit') != b.get('credit'):
            fields.append('학점 ' + str(a.get('credit')) + '→' + str(b.get('credit')))
        if bool(a.get('conditional')) != bool(b.get('conditional')):
            fields.append('택1 ' + str(bool(a.get('conditional'))) + '→' + str(bool(b.get('conditional'))))
        if fields:
            changed.append({'name': k, 'fields': fields})
    return added, removed, changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--year', type=int, default=datetime.date.today().year + 1)
    ap.add_argument('--dry-run', action='store_true', default=True)
    ap.add_argument('--apply', dest='dry_run', action='store_false')
    ap.add_argument('--limit', type=int, default=24, help='표본 학교 수(0=전체)')
    ap.add_argument('--area', default=None, help='시·도 하나만')
    ap.add_argument('--budget', type=float, default=240.0, help='네트워크 작업 시간 상한(초)')
    ap.add_argument('--bootstrap', action='store_true', help='현재 수집 결과로 매니페스트 생성 후 종료')
    ap.add_argument('--report-only', action='store_true', help='저장된 diff.json 으로 리포트만 다시 쓴다')
    ap.add_argument('--reparse', action='store_true',
                    help='첨부가 그대로여도 현재 공시 파일을 다시 파싱해 배포 데이터와 대조한다(파서 개선 점검)')
    ap.add_argument('--offline-preflight', action='store_true',
                    help='외부 네트워크 호출 없이 모듈 로드·1,811교 색인·diff 로직만 오프라인 점검')
    a = ap.parse_args()

    year = a.year
    d = paths_for(year)
    man_path = os.path.join(d, 'manifest.json')
    diff_path = os.path.join(d, 'diff.json')

    if a.bootstrap:
        man = manifest_from_harvest(year)
        json.dump(man, open(man_path, 'w'), ensure_ascii=False, indent=1)
        print(f'매니페스트 생성 {man_path} — {len(man["schools"])}교')
        return

    if a.report_only:
        if not os.path.exists(diff_path):
            print('diff.json 이 없습니다 — 먼저 --dry-run 으로 한 번 돌리세요')
            return
        report = json.load(open(diff_path))
        write_report(d, report, year)
        print('리포트 재작성', os.path.join(d, 'diff_report.md'))
        return

    harvest = load_module('hv4', os.path.join(BASE, 'scripts', '25_harvest_v4.py'))
    parse = load_module('pv2', os.path.join(BASE, 'scripts', '15_parse_v2.py'))

    schools = base_schools()
    pub = published_data()
    sample = pick_sample(schools, a.limit, a.area, pub)
    if a.offline_preflight:
        assert len(pub) == 1811 and len(schools) == 1811, f'unexpected schools count: pub={len(pub)}, base={len(schools)}'
        assert hasattr(harvest, 'parse_attachments') and hasattr(parse, 'parse_file')
        print(f'OFFLINE_PREFLIGHT_OK: schools={len(pub)}, sample={len(sample)}, mode={"dry-run" if a.dry_run else "apply"}')
        return
    man = json.load(open(man_path)) if os.path.exists(man_path) else {'schools': {}}
    man_schools = man.setdefault('schools', {})

    harvested = json.load(open(os.path.join(BUILD, 'harvest_v4.json'))) if a.reparse else {}

    print(f'대상 {len(sample)}교 · {"모의(dry-run)" if a.dry_run else "실제 갱신"} · 매니페스트 {len(man_schools)}교')

    t0 = time.time()
    changes, failures, skipped, checked, unchanged = [], [], [], 0, 0
    for s in sample:
        if time.time() - t0 > a.budget:
            print('  …예산 소진, 다음 회차로 넘깁니다')
            skipped.append({'id': s['shlIdfCd'], 'name': s['name'], 'reason': '시간 예산 초과로 미확인'})
            continue
        key = s['shlIdfCd']
        rec = {'id': key, 'name': s['name'], 'area': s['area'], 'district': s['district']}
        try:
            html = harvest.post_html('https://www.schoolinfo.go.kr/ei/pp/Pneipp_b14_s0p.do',
                                     dict(harvest.CURR_PARAMS, SHL_IDF_CD=key))
            files = harvest.parse_attachments(html)
            rec['filesNow'] = files
            old = man_schools.get(key, [])
            added, removed, resized = changed_files(old, files)
            rec['added'], rec['removed'], rec['resized'] = added, removed, resized
            checked += 1
            if not (added or removed or resized):
                unchanged += 1
                if not a.reparse:
                    continue
                # 파서 개선 점검: 지금 배포 중인 출처 파일을 다시 파싱해 대조한다
                pub_school = pub.get(key) or {}
                src = None
                for f in harvested.get(key, {}).get('downloaded', []):
                    if f.get('title') == pub_school.get('sourceFile'):
                        src = f
                        break
                if not src:
                    continue
                path = os.path.join(BUILD, 'files_v4', src['file'])
                if not os.path.exists(path):
                    continue
                r = parse.parse_file(path, src['ext'])
                rec['reparsed'] = [{'file': src['title'], 'status': r['status'],
                                    'subjects': len(r.get('subjects') or {}), 'cohortYear': r.get('cohortYear'),
                                    'note': '첨부 동일 · 재파싱'}]
                add, rem, chg = subjects_diff(pub_school.get('subjects'), r.get('subjects') or {})
                if not (add or rem or chg) and r['status'] == pub_school.get('dataStatus'):
                    continue
                rec['diff'] = {'oldStatus': pub_school.get('dataStatus'), 'newStatus': r['status'],
                               'oldCohort': pub_school.get('cohortYear'), 'newCohort': r.get('cohortYear'),
                               'subjectsAdded': add[:40], 'subjectsRemoved': rem[:40], 'subjectsChanged': chg[:40],
                               'countAdded': len(add), 'countRemoved': len(rem), 'countChanged': len(chg),
                               'kind': 'reparse'}
                rec['kind'] = 'reparse'
                changes.append(rec)
                continue
            # 바뀐 첨부만 받아 파싱한다(점수 높은 순, 최대 2건)
            cands = sorted([f for f in files if f['title'] in set(added) | set(resized)],
                           key=lambda f: harvest.score(f['title']), reverse=True)[:2]
            rec['reparsed'] = []
            for c in cands:
                q = harvest.urllib.parse.urlencode({'SHL_IDF_CD': key, 'JG_BURYU_CD': 'JG020', 'JG_HANGMOK_CD': '05',
                                                    'JG_GUBUN': '1', 'JG_YEAR': '2026', 'JG_CHASU': '1',
                                                    'USE_YN': 'Y', 'FILE_SEQ': c['seq']})
                raw = harvest.op().open('https://www.schoolinfo.go.kr/servlets/EiFileDownLoad.do?' + q, timeout=180).read()
                ext = harvest.ext_of(raw, c['title'])
                fn = re.sub(r'[^\w가-힣.\-]+', '_', f"{s['name']}__{c['title']}")[-120:]
                fn = fn if os.path.splitext(fn)[1].lower() == ext else fn + ext
                path = os.path.join(d, 'files', fn)
                open(path, 'wb').write(raw)
                r = parse.parse_file(path, ext)
                r['file'] = c['title']
                rec['reparsed'].append({'file': c['title'], 'bytes': len(raw), 'sha1': hashlib.sha1(raw).hexdigest()[:12],
                                        'status': r['status'], 'subjects': len(r.get('subjects') or {}),
                                        'cohortYear': r.get('cohortYear'), 'path': path})
                old_pub = pub.get(key)
                if old_pub and r.get('subjects'):
                    add, rem, chg = subjects_diff(old_pub.get('subjects'), r['subjects'])
                    rec['diff'] = {'oldStatus': old_pub.get('dataStatus'), 'newStatus': r['status'],
                                   'oldCohort': old_pub.get('cohortYear'), 'newCohort': r.get('cohortYear'),
                                   'subjectsAdded': add[:40], 'subjectsRemoved': rem[:40], 'subjectsChanged': chg[:40],
                                   'countAdded': len(add), 'countRemoved': len(rem), 'countChanged': len(chg)}
            changes.append(rec)
        except Exception as e:
            failures.append({'id': key, 'name': s['name'], 'reason': f'{type(e).__name__}: {str(e)[:160]}'})
            harvest._local.op = None

    report = {
        'generatedAt': datetime.datetime.now().isoformat(timespec='seconds'),
        'year': year, 'mode': 'dry-run' if a.dry_run else 'apply',
        'targets': len(sample), 'checked': checked, 'unchanged': unchanged,
        'changedSchools': len(changes), 'failures': failures, 'skipped': skipped,
        'changes': changes,
        'note': 'dry-run 은 사이트 데이터를 바꾸지 않는다. 매니페스트도 갱신하지 않는다.' if a.dry_run else '적용 회차',
    }
    json.dump(report, open(diff_path, 'w'), ensure_ascii=False, indent=1)
    write_report(d, report, year)

    if not a.dry_run:
        # 매니페스트 갱신 — 확인한 학교의 현재 첨부 목록을 남긴다
        for c in changes:
            man_schools[c['id']] = [{'title': f['title'], 'bytes': None} for f in c.get('filesNow', [])]
        man['updatedAt'] = report['generatedAt']
        json.dump(man, open(man_path, 'w'), ensure_ascii=False, indent=1)
        n = archive_years(changes)
        print(f'연도별 버전 아카이브 — {n}교에 연도 추가·보강')

    print(f'확인 {checked}교 · 변경 없음 {unchanged}교 · 변경 {len(changes)}교 · 실패 {len(failures)}교 · 예산 미확인 {len(skipped)}교')
    print('리포트', os.path.join(d, 'diff_report.md'))


def archive_years(changes):
    """새로 받은 공시 파일에서 읽은 입학년도별 편제를 배포 데이터의 `versions` 에 **누적**한다.

    원칙
      · 기존 연도 데이터는 지우지 않는다. 같은 연도의 새 읽기가 더 나은 경우(부분 → 완전)만 보강한다.
      · 기본 버전(cohortYear)은 건드리지 않는다 — 기본이 바뀌는 경우는 diff 리포트로만 알리고
        사람이 확인한 뒤 별도 빌드(30_build_versions.py)로 반영한다.
      · 표제를 잘못 읽은 연도(2024~2027 밖)는 담지 않는다.
    """
    import cohortdocs
    import cohort_store
    v30 = load_module('v30r', os.path.join(BASE, 'scripts', '30_build_versions.py'))
    subj = json.load(open(os.path.join(DATA, 'subjects.json'), encoding='utf-8'))
    dict_keys = {v30.key_of(x['name']) for x in subj['subjects']}
    v30._init(dict_keys)

    by_area = {}
    for c in changes:
        paths = [r.get('path') for r in (c.get('reparsed') or [])
                 if r.get('path') and os.path.exists(r['path'])]
        if paths:
            by_area.setdefault(c['area'], []).append((c, paths))

    written = 0
    for area, items in by_area.items():
        doc = cohort_store.load_area(area)
        smap = {s['id']: s for s in doc['schools']}
        for c, paths in items:
            s = smap.get(c['id'])
            if not s:
                continue
            got, seen = {}, set()
            for p in paths:
                try:
                    vs = cohortdocs.doc_versions(p, os.path.splitext(p)[1])
                except Exception:
                    continue
                for y, d in vs.items():
                    if y not in v30.YEARS:
                        continue
                    seen.add(y)
                    subs = v30.clean(d.get('subjects'), v30.DICT_KEYS)
                    if len(subs) < v30.MIN_SUBJECTS:
                        continue
                    with_terms = sum(1 for x in subs if x['terms'])
                    known = sum(1 for x in subs if v30.subjectdict.is_known(x['name']))
                    old = got.get(y)
                    if old and (old['with_terms'], old['known'], len(old['subjects'])) >= (with_terms, known, len(subs)):
                        continue
                    st = 'verified' if known >= v30.VERIFIED_SUBJECTS and with_terms >= 5 else 'partial'
                    reason = '' if st == 'verified' else '%s학년도 입학생 편제표 일부만 인식(과목 %d개)' % (y, len(subs))
                    got[y] = {'st': st, 'r': reason, 'f': os.path.basename(p), 'subjects': subs,
                              'with_terms': with_terms, 'known': known}
            if not got:
                continue
            base_year = s.get('cohortYear')
            cur = cohort_store.decode_versions(doc, s)
            keep = {}
            for y, v in got.items():
                if base_year and str(base_year) == y:
                    continue
                if y in cur and cur[y].get('st') == 'verified':
                    continue
                keep[y] = v
            if not keep:
                continue
            cohort_store.set_versions(doc, s, keep, seen=seen, base_year=base_year)
            written += 1
        cohort_store.save_area(area, doc)
    if written:
        cnt = cohort_store.refresh_index()
        print('연도별 학교 수:', cnt)
    return written


def write_report(d, report, year):
    lines = [f'# 연간 갱신 diff 리포트 — {year}학년도 공시 기준', '',
             f"- 실행: {report['generatedAt']} ({report['mode']})",
             f"- 대상 {report['targets']}교 · 확인 {report['checked']}교 · 변경 없음 {report['unchanged']}교 · "
             f"변경 {report['changedSchools']}교 · 실패 {len(report['failures'])}교 · 예산으로 미확인 {len(report.get('skipped') or [])}교",
             '- 단계: 2-가 첨부 목록 재조회 → 신규/교체 첨부 감지 → 해당 학교만 내려받아 재파싱 → 배포 데이터와 diff', '',
             '## 1. 신규·교체 공시 감지', '']
    attach = [c for c in report['changes'] if c.get('kind') != 'reparse']
    reparsed = [c for c in report['changes'] if c.get('kind') == 'reparse']
    if not attach:
        lines.append('이번 회차에는 신규·교체 첨부가 없었습니다. (같은 공시를 다시 확인한 결과입니다.)')
    else:
        lines += ['| 학교 | 지역 | 신규 첨부 | 교체 | 새 상태 | 과목 증감 |', '|---|---|---|---|---|---|']
        for c in attach:
            df = c.get('diff') or {}
            lines.append('| {name} | {area} {district} | {add} | {res} | {old}→{new} | +{ca} / -{cr} |'.format(
                name=c['name'], area=c['area'], district=c['district'],
                add=', '.join(c.get('added') or []) or '–', res=', '.join(c.get('resized') or []) or '–',
                old=df.get('oldStatus', '–'), new=df.get('newStatus', '–'),
                ca=df.get('countAdded', 0), cr=df.get('countRemoved', 0)))
    lines += ['', '## 1-B. 재파싱 대조(첨부 동일 · 파서 개선 점검)', '',
              '> 재파싱 값은 파서가 뽑은 원출력이다. 배포 데이터는 과목명 검증(표준 과목명·빈도)을 한 번 더 거치므로,',
              '> 여기서 과목이 늘어난 학교가 곧바로 사이트 과목이 늘어난다는 뜻은 아니다. 검토 후 반영 여부를 정한다.', '']
    if not reparsed:
        lines.append('재파싱으로 달라진 학교가 없습니다.')
    else:
        lines += ['| 학교 | 지역 | 이전 상태 | 재파싱 상태 | 과목 + | 과목 − | 항목 변경 |', '|---|---|---|---|---|---|---|']
        for c in reparsed:
            df = c.get('diff') or {}
            lines.append('| {name} | {area} {district} | {old} | {new} | +{ca} | -{cr} | {cc} |'.format(
                name=c['name'], area=c['area'], district=c['district'], old=df.get('oldStatus'), new=df.get('newStatus'),
                ca=df.get('countAdded', 0), cr=df.get('countRemoved', 0), cc=df.get('countChanged', 0)))
    lines += ['', '## 2. 학교별 상세', '']
    for c in report['changes']:
        df = c.get('diff')
        lines.append(f"### {c['name']} ({c['area']} {c['district']})")
        lines.append(f"- 첨부: 신규 {c.get('added') or '없음'} · 교체 {c.get('resized') or '없음'} · 사라짐 {c.get('removed') or '없음'}")
        for r in c.get('reparsed', []):
            lines.append(f"- 재파싱: 「{r['file']}」 {r['status']} · 과목 {r['subjects']} · 입학년도 {r.get('cohortYear')}"
                     + (f" (sha1 {r['sha1']})" if r.get('sha1') else '')
                     + (f" — {r['note']}" if r.get('note') else ''))
        if df:
            lines.append(f"- 상태: {df.get('oldStatus')} → {df.get('newStatus')} · 기준 학년도 {df.get('oldCohort')} → {df.get('newCohort')}")
            lines.append(f"- 과목: +{df.get('countAdded')} / -{df.get('countRemoved')} / 변경 {df.get('countChanged')}")
            if df.get('subjectsAdded'):
                lines.append('  - 추가: ' + ', '.join(df['subjectsAdded']))
            if df.get('subjectsRemoved'):
                lines.append('  - 삭제: ' + ', '.join(df['subjectsRemoved']))
            for ch in (df.get('subjectsChanged') or [])[:10]:
                lines.append(f"  - 변경: {ch['name']} ({'; '.join(ch['fields'])})")
        lines.append('')
    if report.get('skipped'):
        lines += ['### 예산으로 확인하지 못한 학교(다음 회차 자동 재확인)', '']
        for f in report['skipped']:
            lines.append(f"- {f['name']} ({f['id']})")
        lines.append('')
    lines += ['## 3. 미갱신·실패 목록(자동 산출)', '']
    if report['failures']:
        for f in report['failures']:
            lines.append(f"- {f['name']} ({f['id']}): {f['reason']}")
    else:
        lines.append('없음')
    lines += ['', '## 4. 다음 회차', '', '- 신규 공시는 보통 3월 말~4월 초에 2-가가 갱신됩니다.',
              '- `--dry-run`으로 먼저 확인하고, diff를 검토한 뒤 `--apply`로 반영하세요.',
              '- 실패 학교는 다음 회차에 자동으로 다시 확인됩니다(매니페스트에 남지 않으므로 재확인).', '']
    open(os.path.join(d, 'diff_report.md'), 'w', encoding='utf-8').write('\n'.join(lines))
    if report['failures']:
        open(os.path.join(d, 'failures.txt'), 'w', encoding='utf-8').write(
            '\n'.join(f"{f['name']}\t{f['id']}\t{f['reason']}" for f in report['failures']))


if __name__ == '__main__':
    main()
