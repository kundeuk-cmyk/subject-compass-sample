#!/usr/bin/env python3
"""W2-07: 경량 색인 최적화 및 영구 ID(UUID) 무손실 유지 검증 (B-02).

규칙:
  - 1,811교 모든 학교의 영구 UUID `id` 를 100% 보존한다.
  - 선택적 shortId 는 UUID 를 대체하지 않고 보조 표시용으로만 부여한다.
  - data/schools_index.json <= 600KB, data/match_index.json <= 1.3MB 예산을 검증한다.
"""
import argparse
import glob
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DATA = os.path.join(BASE, 'data')
IDX_PATH = os.path.join(DATA, 'schools_index.json')
MATCH_PATH = os.path.join(DATA, 'match_index.json')
STATS_PATH = os.path.join(DATA, 'stats_summary.json')

UUID_RE = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', re.I)


def run(verify_only=False, data_dir=None, updated_at=None):
    data_root = os.path.abspath(data_dir) if data_dir else DATA
    idx_path = os.path.join(data_root, 'schools_index.json')
    match_path = os.path.join(data_root, 'match_index.json')
    stats_path = os.path.join(data_root, 'stats_summary.json')

    prev_idx = json.load(open(idx_path, encoding='utf-8'))
    prev_ids = {s['id'] for s in prev_idx.get('schools', [])}

    school_files = sorted(glob.glob(os.path.join(data_root, 'schools', '*.json')))
    by_id = {}
    for p in school_files:
        doc = json.load(open(p, encoding='utf-8'))
        file_changed = False
        for sc in doc.get('schools', []):
            if not verify_only:
                cy_str = str(sc['cohortYear']) if sc.get('cohortYear') else None
                vers = sc.get('versions') or {}
                if isinstance(vers, dict) and cy_str and cy_str in vers:
                    vers.pop(cy_str, None)
                    sc['versions'] = vers
                    file_changed = True
                new_cys = sorted(set(vers.keys()) | ({cy_str} if cy_str else set()))
                if sc.get('cohortYears') != new_cys:
                    sc['cohortYears'] = new_cys
                    file_changed = True
            by_id[sc['id']] = sc
        if file_changed and not verify_only:
            stmp = p + '.tmp'
            with open(stmp, 'w', encoding='utf-8') as f:
                json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
            os.replace(stmp, p)

    assert len(by_id) == 1811, f'expected 1811 schools, got {len(by_id)}'
    assert set(by_id.keys()) == prev_ids, 'permanent school UUID set changed!'
    bad_uuid = [sid for sid in by_id if not UUID_RE.match(sid)]
    assert not bad_uuid, f'invalid UUID format: {bad_uuid[:5]}'

    if verify_only:
        sz_idx = os.path.getsize(idx_path)
        sz_mat = os.path.getsize(match_path)
        assert sz_idx <= 600 * 1024, f'schools_index.json too large: {sz_idx}'
        assert sz_mat <= int(1.3 * 1024 * 1024), f'match_index.json too large: {sz_mat}'
        assert os.path.exists(stats_path) and os.path.getsize(stats_path) <= 2048, 'stats_summary.json missing or >2KB'
        sz_st = os.path.getsize(stats_path)
        for s in prev_idx['schools']:
            assert s.get('shortId') and s.get('cov') in ('F', 'P', 'N') and s.get('grpExt') in ('E', 'S', 'N')
        print(f'OK — W2-07 verified: 1811 permanent UUIDs intact, schools_index={sz_idx/1024:.1f}KB (<=600KB), match_index={sz_mat/1024:.1f}KB (<=1331KB), stats_summary={sz_st}B')
        return

    subj_doc = json.load(open(os.path.join(data_root, 'subjects.json'), encoding='utf-8'))
    def _k(s):
        return re.sub(r'[\s·ㆍ・()\[\]]+', '', str(s or '')).replace('Ⅰ', 'I').replace('Ⅱ', 'II').replace('Ⅲ', 'III').upper()
    subj_order = {_k(x['name']): i for i, x in enumerate(subj_doc.get('subjects', []))}

    cov_map = {'full': 'F', 'partial': 'P', 'none': 'N'}
    grp_map = {'extracted': 'E', 'none_in_source': 'S', 'not_extracted': 'N'}
    used_short = set()
    new_schools = []
    match_schools = {}
    status_count = {}
    status_by_area = {}
    cohort_count = {}
    cred_occ = grp_occ = tot_occ = 0

    for s in prev_idx.get('schools', []):
        sc = by_id[s['id']]
        short = sc['id'][:8]
        k = 8
        while short in used_short and k < len(sc['id']):
            k += 1
            short = sc['id'][:k]
        used_short.add(short)
        subs = sc.get('subjects') or []
        st = sc.get('dataStatus', 'needs_manual')
        area = sc.get('area', s.get('area', ''))
        status_count[st] = status_count.get(st, 0) + 1
        status_by_area.setdefault(area, {})
        status_by_area[area][st] = status_by_area[area].get(st, 0) + 1
        tot_occ += len(subs)
        cred_occ += sum(1 for x in subs if x.get('creditConfirmed'))
        grp_occ += sum(1 for x in subs if x.get('group'))
        cys = sc.get('cohortYears') or []
        for cy in cys:
            cohort_count[str(cy)] = cohort_count.get(str(cy), 0) + 1

        entry = dict(s)
        entry.pop('homepage', None)
        entry.pop('reasonCode', None)
        entry.pop('cohortYear', None)
        entry['ym'] = sum(
            1 << (int(y) - 2023)
            for y in cys
            if str(y).isdigit() and 2023 <= int(y) <= 2029
        )
        entry['dataStatus'] = st
        entry['subjCount'] = len(subs)
        entry['shortId'] = short
        entry['cov'] = cov_map.get((sc.get('coverageScope') or {}).get('completeness', 'partial'), 'P')
        entry['grpExt'] = grp_map.get(sc.get('groupExtractionStatus', 'not_extracted'), 'N')
        if sc.get('dataStatus') == 'needs_manual':
            if sc.get('reasonCode'):
                entry['reasonCode'] = sc['reasonCode']
            if sc.get('homepage'):
                entry['homepage'] = sc['homepage']
        new_schools.append(entry)

        compact = []
        for x in subs:
            sub_idx = subj_order.get(_k(x.get('name')))
            if sub_idx is None:
                continue
            gb = 0
            for g in (x.get('grades') or []):
                if g in (1, 2, 3):
                    gb |= 1 << (g - 1)
            compact.append([sub_idx, gb, 1 if x.get('conditional') else 0])
        match_schools[sc['id']] = compact

    prev_idx['schools'] = new_schools
    prev_idx['meta']['version'] = 'v4.2'
    prev_idx['meta']['updatedAt'] = updated_at or prev_idx['meta'].get('updatedAt') or '2026-12-06'
    prev_idx['meta']['totalSchools'] = len(new_schools)
    prev_idx['meta']['statusCount'] = status_count
    prev_idx['meta']['statusByArea'] = status_by_area
    prev_idx['meta']['cohortCount'] = cohort_count
    prev_idx['meta']['subjectKept'] = tot_occ
    prev_idx['meta']['subjectsWithCredit'] = cred_occ
    prev_idx['meta']['subjectsWithGroup'] = grp_occ

    tmp = idx_path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(prev_idx, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, idx_path)

    mtmp = match_path + '.tmp'
    with open(mtmp, 'w', encoding='utf-8') as f:
        json.dump({'meta': {'subjectsFrom': 'data/subjects.json', 'grades': 'bit1=1학년,bit2=2학년,bit4=3학년'},
                   'schools': match_schools}, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(mtmp, match_path)

    unis_doc = json.load(open(os.path.join(data_root, 'universities.json'), encoding='utf-8'))
    unis_list = unis_doc.get('universities', [])
    unit_count = sum(len(u.get('units') or []) for u in unis_list)
    full_cov_count = sum(1 for sc in by_id.values() if (sc.get('coverageScope') or {}).get('completeness') == 'full')
    neis_mapped = sum(1 for sc in by_id.values() if (sc.get('neis') or {}).get('mappedStatus') == 'mapped')
    neis_timetable = sum(1 for sc in by_id.values() if ((sc.get('neis') or {}).get('timetableSubjectCount') or 0) > 0)
    neis_ref_date = next(((sc.get('neis') or {}).get('referenceDate') for sc in by_id.values() if (sc.get('neis') or {}).get('referenceDate')), None)
    prev_gen_at = '2026-12-06'
    if os.path.exists(stats_path):
        try:
            prev_gen_at = json.load(open(stats_path, encoding='utf-8')).get('generatedAt') or prev_gen_at
        except Exception:
            pass
    stats_payload = {
        'schoolCount': len(new_schools),
        'areaCount': len(status_by_area),
        'uniCount': len(unis_list),
        'unitCount': unit_count,
        'verifiedCount': status_count.get('verified', 0),
        'fullCoverageCount': full_cov_count,
        'neisMappedCount': neis_mapped,
        'neisTimetableCount': neis_timetable,
        'neisReferenceDate': neis_ref_date,
        'generatedAt': updated_at or prev_gen_at,
    }
    stmp = stats_path + '.tmp'
    with open(stmp, 'w', encoding='utf-8') as f:
        json.dump(stats_payload, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(stmp, stats_path)

    sz_idx = os.path.getsize(idx_path)
    sz_mat = os.path.getsize(match_path)
    assert sz_idx <= 600 * 1024, f'schools_index.json exceeded 600KB budget: {sz_idx}'
    assert sz_mat <= int(1.3 * 1024 * 1024), f'match_index.json exceeded 1.3MB budget: {sz_mat}'
    print(f'W2-07 complete: schools_index={sz_idx/1024:.1f}KB, match_index={sz_mat/1024:.1f}KB, stats_summary={os.path.getsize(stats_path)}B')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--verify', action='store_true')
    ap.add_argument('--data-dir', default=None, help='검증/재구축할 데이터 디렉토리 경로(기본: data/)')
    ap.add_argument('--updated-at', default=None, help='실제 변경 반영 시 갱신 기준일(YYYY-MM-DD)')
    args = ap.parse_args()
    run(verify_only=args.verify, data_dir=args.data_dir, updated_at=args.updated_at)
