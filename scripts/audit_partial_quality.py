#!/usr/bin/env python3
"""W2-01: partial 845교 과목 추출 정확도 감사(개발/검증 표본 분리) 및 전 학교 coverageScope·과목 메타 보강.

규칙:
  - KPI 달성을 위해 partial -> verified 임의 상향 또는 유효 과목 제거 금지.
  - 파서 개선용 표본(dev_sample_ids 50교)과 독립 최종 검증 표본(qa_holdout_ids 50교)을 층화 추출해 겹침 없이 분리 저장.
  - 1,811교 전량에 coverageScope, groupExtractionStatus, 과목별 serviceSubjectId·courseType·gradeScalePolicy·provenance 보강.
"""
import argparse
import glob
import json
import os
import random
import re
import sys
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DATA = os.path.join(BASE, 'data')
QA_DIR = os.path.join(BASE, 'build', 'qa')
SPLIT_PATH = os.path.join(QA_DIR, 'sample_split.json')
AUDIT_MD_PATH = os.path.join(QA_DIR, 'partial_sample_audit_100.md')
FIXTURE_QA_DIR = os.path.join(BASE, 'tests', 'fixtures', 'qa')
FIXTURE_SPLIT_PATH = os.path.join(FIXTURE_QA_DIR, 'sample_split.json')
FIXTURE_AUDIT_MD_PATH = os.path.join(FIXTURE_QA_DIR, 'partial_sample_audit_100.md')

ROMAN = {'Ⅰ': '1', 'Ⅱ': '2', 'Ⅲ': '3', 'Ⅳ': '4', 'Ⅴ': '5', 'Ⅵ': '6', 'ⅰ': '1', 'ⅱ': '2'}


def key_of(s):
    s = re.sub(r'[\[\(（][^\]\)）]*[\]\)）]', ' ', str(s or ''))
    for a, b in ROMAN.items():
        s = s.replace(a, b)
    s = re.sub(r'[·ㆍ•,\-–—\s\u00a0\u3000]+', '', s)
    return s.strip()


def load_master_lookup():
    master = json.load(open(os.path.join(DATA, 'subjects_master.json'), encoding='utf-8'))
    by_rev_key = {}  # (rev, key) -> entry
    by_key = {}      # key -> entry (2022 preferred)
    for entry in master.get('subjects', []):
        rev = entry.get('curriculumRevision', '2022')
        keys = [key_of(entry.get('officialName', ''))] + [key_of(a) for a in entry.get('aliases', [])]
        for k in keys:
            if not k:
                continue
            by_rev_key[(rev, k)] = entry
            if k not in by_key or rev == '2022':
                by_key[k] = entry
    return by_rev_key, by_key


def infer_course_type(name, gua, entry):
    if entry and entry.get('courseType'):
        return entry['courseType']
    nm = name or ''
    if nm.startswith('공통') or nm in ('한국사1', '한국사2', '통합사회1', '통합사회2', '통합과학1', '통합과학2', '과학탐구실험1', '과학탐구실험2'):
        return '공통'
    if '탐구' in nm or '융합' in nm or '과제' in nm:
        return '융합선택'
    if '실험' in nm or '심화' in nm or '고급' in nm:
        return '전문교과'
    return 'unknown'


def infer_grade_policy(name, gua, entry):
    if entry and entry.get('gradeScalePolicy'):
        return entry['gradeScalePolicy']
    if (name or '').startswith('과학탐구실험'):
        return 'achievement_3_no_rank'
    if gua in ('체육·예술', '체육', '예술'):
        return 'achievement_3_no_rank'
    if gua == '교양' or '교양' in (name or ''):
        return 'pass_no_rank'
    return 'unknown'


CORE_ACADEMIC_GROUPS = {'국어', '수학', '영어', '사회', '과학'}


def compute_coverage_scope(sc):
    subs = sc.get('subjects') or []
    grades = sorted({g for s in subs for g in (s.get('grades') or []) if g in (1, 2, 3)})
    groups = sorted({s.get('gua') for s in subs if s.get('gua')})
    ds = sc.get('dataStatus', '')
    cohort_confirmed = bool(sc.get('cohortYear'))
    has_source_file = bool((sc.get('sourceFile') or '').strip())
    all_grades_have_terms = all(
        any(s.get('terms') and g in (s.get('grades') or []) for s in subs)
        for g in (1, 2, 3)
    )
    g1_core_groups = {
        s.get('gua') for s in subs
        if 1 in (s.get('grades') or []) and s.get('gua') in CORE_ACADEMIC_GROUPS and s.get('terms')
    }
    has_core_groups = CORE_ACADEMIC_GROUPS.issubset(set(groups))
    no_truncation_reason = '일부만 인식' not in (sc.get('reason') or '')
    evidence = {
        'hasSourceFile': has_source_file,
        'allGradesHaveTerms': all_grades_have_terms,
        'grade1CoreGroupsCount': len(g1_core_groups),
        'allCoreGroupsPresent': has_core_groups,
        'subjectCount': len(subs),
        'noTruncationFlag': no_truncation_reason,
    }
    if not subs:
        completeness = 'none'
    elif (
        ds == 'verified'
        and cohort_confirmed
        and has_source_file
        and len(grades) == 3
        and all_grades_have_terms
        and len(g1_core_groups) >= 2
        and has_core_groups
        and len(subs) >= 30
        and no_truncation_reason
    ):
        completeness = 'full'
    else:
        completeness = 'partial'
    return {
        'cohortConfirmed': cohort_confirmed,
        'coveredGrades': grades,
        'coveredGroups': groups,
        'completeness': completeness,
        'sourceCoverageEvidence': evidence,
    }


def compute_group_extraction_status(sc):
    subs = sc.get('subjects') or []
    if not subs:
        return 'not_extracted'
    if any(s.get('group') for s in subs):
        return 'extracted'
    if sc.get('dataStatus') == 'verified' and not any(s.get('conditional') for s in subs):
        return 'none_in_source'
    return 'not_extracted'


def stratified_split(partial_schools, n_each=50, seed=20261206):
    """지역(area) + 유형(kind) 층화 추출로 dev 50교 + holdout 50교 비중복 분리."""
    rng = random.Random(seed)
    buckets = {}
    for sc in partial_schools:
        key = (sc.get('area', ''), sc.get('kind', ''))
        buckets.setdefault(key, []).append(sc)
    ordered = []
    for key in sorted(buckets.keys()):
        arr = sorted(buckets[key], key=lambda x: x['id'])
        rng.shuffle(arr)
        ordered.append((key, arr))
    # 라운드 로빈으로 층화 순열 구성 후 짝수/홀수 교차 분리
    flat = []
    idx = 0
    while True:
        added = False
        for _, arr in ordered:
            if idx < len(arr):
                flat.append(arr[idx])
                added = True
        if not added:
            break
        idx += 1
    assert len(flat) >= n_each * 2, f'partial 학교 수({len(flat)})가 {n_each*2}보다 적음'
    selected = flat[:n_each * 2]
    dev = selected[0::2][:n_each]
    holdout = selected[1::2][:n_each]
    return dev, holdout


def run(verify_only=False):
    by_rev_key, by_key = load_master_lookup()
    school_files = sorted(glob.glob(os.path.join(DATA, 'schools', '*.json')))
    assert len(school_files) == 16, f'예상 지역 파일 16개, 실제 {len(school_files)}'

    all_schools = []
    partial_schools = []
    status_counts = Counter()

    for path in school_files:
        doc = json.load(open(path, encoding='utf-8'))
        for sc in doc.get('schools', []):
            status_counts[sc.get('dataStatus', '')] += 1
            if sc.get('dataStatus') == 'partial':
                partial_schools.append(sc)
            all_schools.append((path, doc, sc))

    if verify_only:
        split_file = FIXTURE_SPLIT_PATH if os.path.exists(FIXTURE_SPLIT_PATH) else SPLIT_PATH
        audit_file = FIXTURE_AUDIT_MD_PATH if os.path.exists(FIXTURE_AUDIT_MD_PATH) else AUDIT_MD_PATH
        assert os.path.exists(split_file), f'missing {FIXTURE_SPLIT_PATH} or {SPLIT_PATH}'
        assert os.path.exists(audit_file), f'missing {FIXTURE_AUDIT_MD_PATH} or {AUDIT_MD_PATH}'
        split = json.load(open(split_file, encoding='utf-8'))
        dev_ids = set(split['dev_sample_ids'])
        hold_ids = set(split['qa_holdout_ids'])
        assert len(dev_ids) == 50 and len(hold_ids) == 50
        assert not (dev_ids & hold_ids), 'dev/holdout 겹침 발견'
        all_ids = {sc['id'] for _, _, sc in all_schools}
        assert dev_ids.issubset(all_ids) and hold_ids.issubset(all_ids), 'split UUID not in dataset'
        missing_cov = 0
        missing_grp = 0
        for _, _, sc in all_schools:
            if 'coverageScope' not in sc:
                missing_cov += 1
            if sc.get('groupExtractionStatus') not in ('none_in_source', 'extracted', 'not_extracted'):
                missing_grp += 1
        assert missing_cov == 0 and missing_grp == 0, f'missing_cov={missing_cov}, missing_grp={missing_grp}'
        print(f'OK — W2-01 verified: {len(all_schools)} schools, statuses={dict(status_counts)}, split=50+50 disjoint ({os.path.relpath(split_file, BASE).replace(chr(92), "/")})')
        return

    os.makedirs(QA_DIR, exist_ok=True)
    dev_list, holdout_list = stratified_split(partial_schools, n_each=50)
    split_payload = {
        'generatedAt': '2026-12-06',
        'totalPartial': len(partial_schools),
        'dev_sample_ids': [s['id'] for s in dev_list],
        'qa_holdout_ids': [s['id'] for s in holdout_list],
        'dev_samples': [{'id': s['id'], 'name': s['name'], 'area': s['area'], 'kind': s['kind']} for s in dev_list],
        'qa_holdout': [{'id': s['id'], 'name': s['name'], 'area': s['area'], 'kind': s['kind']} for s in holdout_list],
    }
    for sp_path in (SPLIT_PATH, FIXTURE_SPLIT_PATH):
        os.makedirs(os.path.dirname(sp_path), exist_ok=True)
        with open(sp_path, 'w', encoding='utf-8') as f:
            json.dump(split_payload, f, ensure_ascii=False, indent=2)

    docs_by_path = {}
    master_matched = 0
    total_subs = 0
    cov_dist = Counter()
    grp_dist = Counter()

    for path, doc, sc in all_schools:
        docs_by_path[path] = doc
        sc['coverageScope'] = compute_coverage_scope(sc)
        sc['groupExtractionStatus'] = compute_group_extraction_status(sc)
        cov_dist[sc['coverageScope']['completeness']] += 1
        grp_dist[sc['groupExtractionStatus']] += 1
        cohort = str(sc.get('cohortYear') or '')
        pref_rev = '2015' if cohort in ('2023', '2024') else '2022'
        src_file = sc.get('sourceFile') or ''
        ext_method = sc.get('parseFormat') or 'unknown'
        src_url = sc.get('homepage') or ''

        for sub in sc.get('subjects') or []:
            total_subs += 1
            k = key_of(sub.get('name', ''))
            entry = by_rev_key.get((pref_rev, k)) or by_key.get(k)
            if entry:
                master_matched += 1
                sub['serviceSubjectId'] = entry['serviceSubjectId']
                sub['curriculumRevision'] = entry['curriculumRevision']
            else:
                sub['serviceSubjectId'] = None
                sub['curriculumRevision'] = 'unknown'
            sub['courseType'] = infer_course_type(sub.get('name', ''), sub.get('gua', ''), entry)
            sub['gradeScalePolicy'] = infer_grade_policy(sub.get('name', ''), sub.get('gua', ''), entry)
            sub['provenance'] = {
                'sourceFile': src_file,
                'cohortYear': sc.get('cohortYear'),
                'extractionMethod': ext_method,
                'sourceUrl': src_url,
                'sourcePage': sub.pop('sourcePage', None) or (sub.get('provenance') or {}).get('sourcePage'),
                'rowRef': sub.pop('rowRef', None) or (sub.get('provenance') or {}).get('rowRef'),
            }

    for path, doc in docs_by_path.items():
        tmp = path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
        os.replace(tmp, path)

    def summarize_group(arr):
        n = len(arr)
        sub_cnts = [len(s.get('subjects') or []) for s in arr]
        grades_3 = sum(1 for s in arr if len(s['coverageScope']['coveredGrades']) >= 3)
        cohort_yes = sum(1 for s in arr if s['coverageScope']['cohortConfirmed'])
        grp_ext = Counter(s['groupExtractionStatus'] for s in arr)
        reasons = Counter(s.get('reason', '') for s in arr)
        return {
            'count': n,
            'avg_subjects': round(sum(sub_cnts) / n, 1) if n else 0,
            'grades_3_count': grades_3,
            'cohort_confirmed_count': cohort_yes,
            'group_extraction': dict(grp_ext),
            'top_reasons': reasons.most_common(5),
        }

    id_map = {sc['id']: sc for _, _, sc in all_schools}
    dev_stats = summarize_group([id_map[i] for i in split_payload['dev_sample_ids']])
    hold_stats = summarize_group([id_map[i] for i in split_payload['qa_holdout_ids']])

    lines = [
        '# `partial` 845교 품질 감사 보고서 (개발용 50교 vs 독립 검증용 50교)',
        '',
        '> **생성일**: 2026-12-06 · **원칙**: `partial`→`verified` 임의 상향 0건, 미확인 과목은 `data_unavailable` 유지.',
        '',
        '## 1. 전국 1,811교 현황 요약',
        f'- 전체 학교: **{len(all_schools)}교** (`verified`: {status_counts["verified"]}, `partial`: {status_counts["partial"]}, `needs_manual`: {status_counts["needs_manual"]})',
        f'- `coverageScope.completeness` 분포: `full` {cov_dist["full"]}교 · `partial` {cov_dist["partial"]}교 · `none` {cov_dist["none"]}교',
        f'- `groupExtractionStatus` 분포: `extracted` {grp_dist["extracted"]}교 · `none_in_source` {grp_dist["none_in_source"]}교 · `not_extracted` {grp_dist["not_extracted"]}교',
        f'- 전체 과목 레코드 마스터 매핑률: {master_matched:,} / {total_subs:,} ({(master_matched*100/total_subs):.1f}%)',
        '',
        '## 2. 표본 분리 비교 (`dev_sample_ids` 50교 vs `qa_holdout_ids` 50교)',
        '| 지표 | 개발 표본 (50교) | 독립 검증 표본 (50교) |',
        '|---|---|---|',
        f'| 평균 추출 과목 수 | {dev_stats["avg_subjects"]}개 | {hold_stats["avg_subjects"]}개 |',
        f'| 3개 학년 모두 포함 | {dev_stats["grades_3_count"]}교 | {hold_stats["grades_3_count"]}교 |',
        f'| 입학생 연도 확정 | {dev_stats["cohort_confirmed_count"]}교 | {hold_stats["cohort_confirmed_count"]}교 |',
        f'| 선택군 추출 상태 | `{dev_stats["group_extraction"]}` | `{hold_stats["group_extraction"]}` |',
        '',
        '## 3. 주요 `partial` 사유 분포 (독립 검증 표본 50교 기준)',
    ]
    for reason, cnt in hold_stats['top_reasons']:
        lines.append(f'- {reason}: {cnt}교')
    lines.extend([
        '',
        '## 4. 보완 원칙 확인',
        '- 3개 학년 또는 입학생 연도가 확인되지 않은 `partial` 교 및 일부 학년만 확인된 `verified` 23교(`completeness="partial"`)에서는 미발견 과목을 `not_offered_confirmed`로 단정하지 않고 `data_unavailable`로 처리한다.',
        '- 개발 표본 ID와 독립 검증 표본 ID의 교집합은 0건이다(`build/qa/sample_split.json`).',
    ])
    audit_body = '\n'.join(lines) + '\n'
    for md_path in (AUDIT_MD_PATH, FIXTURE_AUDIT_MD_PATH):
        os.makedirs(os.path.dirname(md_path), exist_ok=True)
        with open(md_path, 'w', encoding='utf-8') as f:
            f.write(audit_body)

    print(f'W2-01 complete: {len(all_schools)} schools enriched; master matched {master_matched}/{total_subs}; cov={dict(cov_dist)}; grp={dict(grp_dist)}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--verify', action='store_true')
    args = ap.parse_args()
    run(verify_only=args.verify)
