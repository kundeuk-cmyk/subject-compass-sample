#!/usr/bin/env python3
"""W2-06: NEIS 시간표 모듈 단위·입학년도+학기 엄격 매칭·안전 매핑·페이지네이션·재개·정적 데이터 통합 검증."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(BASE, 'scripts'))

spec = importlib.util.spec_from_file_location('neis', os.path.join(BASE, 'scripts', '37_neis_timetable.py'))
neis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(neis)

spec_c = importlib.util.spec_from_file_location('collect_neis', os.path.join(BASE, 'scripts', 'collect_neis_nationwide.py'))
coll = importlib.util.module_from_spec(spec_c)
spec_c.loader.exec_module(coll)


def test_p0_cohort_term_mismatch():
    """외부 검수 재현 사례(P0): 2025 입학생 고2 2학기 물리학 vs NEIS 2025학년도 고3 1학기 물리학 -> verified_opened 금지."""
    payload = {
        'hisTimetable': [
            {
                'head': [{'list_total_count': 2}, {'RESULT': {'CODE': 'INFO-000'}}],
                'row': [
                    {
                        'ATPT_OFCDC_SC_CODE': 'B10', 'SD_SCHUL_CODE': '7010057', 'SCHUL_NM': '테스트고',
                        'AY': '2025', 'SEM': '1', 'GRADE': '3', 'ITRT_CNTNT': '물리학', 'ALL_TI_YMD': '20250408',
                    },
                    {
                        'ATPT_OFCDC_SC_CODE': 'B10', 'SD_SCHUL_CODE': '7010057', 'SCHUL_NM': '테스트고',
                        'AY': '2026', 'SEM': '2', 'GRADE': '2', 'ITRT_CNTNT': '화학', 'ALL_TI_YMD': '20261014',
                    },
                ],
            }
        ]
    }
    opened = neis.parse_his_timetable(payload)
    # 1) 2025-1 3학년 물리학 => inferredCohort=2023 != 2025
    # 2) 2026-2 2학년 화학 => inferredCohort=2025 == 2025, term='2-2'
    school = {
        'id': 'p0-test',
        'name': '테스트고',
        'cohortYear': '2025',
        'dataStatus': 'verified',
        '_vdict': [['물리학', '과학']],
        'subjects': [
            {'name': '물리학', 'gua': '과학', 'grades': [2], 'terms': ['2-2'], 'serviceSubjectId': 'SC-2022-SCI-PHY'},
            {'name': '화학', 'gua': '과학', 'grades': [2], 'terms': ['2-2'], 'serviceSubjectId': 'SC-2022-SCI-CHM'},
        ],
        'versions': {
            '2023': {'st': 'verified', 'r': '', 'f': 'doc', 'subs': [[0, 4, 16, 0]]},  # term bit 16 => 3-1
        },
    }
    merged, exact_cnt = neis.merge_actual_class_status(school, opened, 'NEIS test', reference_date='2026-12-06')
    by_nm = {s['name']: s for s in merged['subjects']}
    assert exact_cnt == 1
    assert by_nm['물리학']['actualClassStatus'] == 'unverified', '타 연도·학기 관측으로 verified_opened 부여 금지'
    assert by_nm['물리학']['actualClassMatchScope'] == 'reference_other_cohort_or_term'
    obs0 = by_nm['물리학']['otherTermObservations'][0]
    assert obs0['ay'] == 2025 and obs0['sem'] == 1 and obs0['grade'] == 3 and obs0['inferredCohort'] == 2023
    assert by_nm['화학']['actualClassStatus'] == 'verified_opened'
    assert by_nm['화학']['actualClassMatchScope'] == 'exact_cohort_term'
    # 2023 입학생 버전의 고3 1학기(2025-1) 물리학은 정확 일치해야 함
    assert merged['versions']['2023']['neis']['exactMatchedCount'] == 1
    assert 0 in merged['versions']['2023']['neis']['verifiedPositions']


def test_ambiguous_school_mapping():
    """동일 시도·동명 복수 학교 후보가 시군구/코드로 좁혀지지 않으면 cands[0] 임의 선택 대신 ambiguous 반환."""
    sc = {'id': 'amb-1', 'name': '중앙고등학교', 'area': '경기', 'district': ''}
    cands = [
        {'ATPT_OFCDC_SC_CODE': 'J10', 'SD_SCHUL_CODE': '7530001', 'SCHUL_NM': '중앙고등학교', 'SCHUL_KND_SC_NM': '고등학교', 'ORG_RDNMA': '경기도 수원시'},
        {'ATPT_OFCDC_SC_CODE': 'J10', 'SD_SCHUL_CODE': '7530002', 'SCHUL_NM': '중앙고등학교', 'SCHUL_KND_SC_NM': '고등학교', 'ORG_RDNMA': '경기도 안양시'},
    ]
    status, chosen, out_cands = coll.resolve_school_candidates(sc, cands)
    assert status == 'ambiguous' and chosen is None and len(out_cands) == 2

    # 시군구가 유일하게 일치하면 확정
    sc_unique = {'id': 'amb-2', 'name': '중앙고등학교', 'area': '경기', 'district': '안양시'}
    status2, chosen2, _ = coll.resolve_school_candidates(sc_unique, cands)
    assert status2 == 'mapped' and chosen2['SD_SCHUL_CODE'] == '7530002'


def test_pagination_truncation_and_partial_retry():
    """페이지네이션 상한 도달 시 isPartial 표시 및 일부 학기 실패 시 기존 정상 학기 보존 후 실패 학기만 재수집."""
    def trunc_fetch(_ep, p, _k):
        pi = p['pIndex']
        return {
            'hisTimetable': [
                {'head': [{'list_total_count': 2500}]},
                {'row': [{'AY': '2026', 'SEM': '1', 'GRADE': '1', 'ITRT_CNTNT': f'과목{pi}'}]},
            ]
        }, None

    rows, pm, err = coll.neis_paginated('hisTimetable', {}, 'dummy', max_pages=2, fetch_fn=trunc_fetch)
    assert err is None and len(rows) == 2 and pm['listTotalCount'] == 2500 and pm['isPartial'] is True

    # 일부 학기 실패 + 선택 재수집 테스트
    windows = [
        ('2025', '1', [('20250407', '20250411')]),
        ('2025', '2', [('20251013', '20251017')]),
    ]
    calls = []

    def fail_one_term(ep, params, _k, max_pages=10):
        calls.append((ep, params.get('AY'), params.get('SEM')))
        if ep == 'classInfo':
            return [{'GRADE': '1'}], {'isPartial': False, 'listTotalCount': 1}, None
        if params.get('AY') == '2025' and params.get('SEM') == '2':
            return [], {'isPartial': False, 'listTotalCount': 0}, 'ERROR-500: temp'
        return [{'AY': '2025', 'SEM': '1', 'GRADE': '1', 'ITRT_CNTNT': '공통국어1', 'ALL_TI_YMD': '20250408'}], {'isPartial': False, 'listTotalCount': 1}, None

    mrec = {'id': 'retry-test-school', 'mappedStatus': 'mapped', 'atptCode': 'B10', 'schoolCode': '7010001'}
    with tempfile.TemporaryDirectory() as tmpd:
        _sid, rec1 = coll.fetch_one_school(mrec, 'dummy', windows, cache_dir=tmpd, paginated_fn=fail_one_term)
        assert rec1['collectionState'] == 'partial' and rec1['done'] is False
        assert rec1['windowStatus']['2025-1']['status'] == 'ok'
        assert rec1['windowStatus']['2025-2']['status'] == 'api_error'

        # 재시도: 2025-1 은 캐시 재사용(호출 0회), 실패했던 2025-2만 재호출
        calls.clear()

        def succeed_failed_term(ep, params, _k, max_pages=10):
            calls.append((ep, params.get('AY'), params.get('SEM')))
            return [{'AY': '2025', 'SEM': '2', 'GRADE': '1', 'ITRT_CNTNT': '공통국어2', 'ALL_TI_YMD': '20251014'}], {'isPartial': False, 'listTotalCount': 1}, None

        _sid, rec2 = coll.fetch_one_school(mrec, 'dummy', windows, cache_dir=tmpd, paginated_fn=succeed_failed_term)
        assert rec2['collectionState'] == 'complete' and rec2['done'] is True
        assert ('hisTimetable', '2025', '1') not in calls, '기존 정상 2025-1 학기를 불필요하게 재호출함'
        assert ('hisTimetable', '2025', '2') in calls
        assert '공통국어1' in rec2['openedRaw'] and '공통국어2' in rec2['openedRaw']


def main():
    fix_path = os.path.join(BASE, 'tests', 'fixtures', 'neis_timetable_sample.json')
    payload = json.load(open(fix_path, encoding='utf-8'))
    opened = neis.parse_his_timetable(payload)
    assert len(opened) == 4, f'expected 4 opened subjects, got {len(opened)}'
    assert '미적분1' in opened and '기하' in opened
    assert opened['미적분1']['observations'][0]['inferredCohort'] == 2025
    assert opened['기하']['observations'][0]['inferredCohort'] == 2024

    mock_school = {
        'id': 'test-uuid',
        'name': '테스트고',
        'cohortYear': '2025',
        'dataStatus': 'partial',
        'subjects': [
            {'name': '미적분Ⅰ', 'gua': '수학', 'grades': [2], 'terms': ['2-1']},
            {'name': '기하', 'gua': '수학', 'grades': [3], 'terms': ['3-1']},
            {'name': '화학', 'gua': '과학', 'grades': [2], 'terms': ['2-1']},
        ],
    }
    merged, count = neis.merge_actual_class_status(mock_school, opened, 'NEIS hisTimetable fixture')
    assert count == 1  # 미적분Ⅰ(2025입학 2-1)만 정확 일치; 기하는 2024입학 관측이므로 참고이력
    by_name = {s['name']: s for s in merged['subjects']}
    assert by_name['미적분Ⅰ']['actualClassStatus'] == 'verified_opened'
    assert by_name['기하']['actualClassStatus'] == 'unverified' and by_name['기하'].get('otherTermObservations')
    assert by_name['화학']['actualClassStatus'] == 'unverified'
    assert 'offeringStatus' not in by_name['화학'], 'NEIS unverified must not fabricate not_offered_confirmed'

    test_p0_cohort_term_mismatch()
    test_ambiguous_school_mapping()
    test_pagination_truncation_and_partial_retry()

    # --limit 부분 실행 시 미수집 학교 기존 NEIS 데이터 보존 검증 (in-memory write_files=False)
    seoul = json.load(open(os.path.join(BASE, 'data', 'schools', 'seoul.json'), encoding='utf-8'))
    jd = next((s for s in seoul['schools'] if s['name'] == '중동고등학교'), None)
    assert jd and jd.get('neis')
    partial_summary = coll.apply_static_merge({jd['id']: jd}, {}, {}, write_files=False, write_report=False)
    assert partial_summary['mappedSchools'] >= 1750, '미수집 학교 기존 NEIS 통계 보존 실패'

    # 1) CLI --fixture 및 --no-dotenv / NEIS_SKIP_DOTENV=1 BLOCKED 가드 확인
    env_no_key = dict(os.environ)
    env_no_key.pop('NEIS_API_KEY', None)
    env_no_key['NEIS_SKIP_DOTENV'] = '1'
    r1 = subprocess.run([sys.executable, os.path.join(BASE, 'scripts', '37_neis_timetable.py'), '--fixture', fix_path],
                        capture_output=True, text=True, encoding='utf-8', env=env_no_key)
    assert r1.returncode == 0 and 'FIXTURE_OK' in r1.stdout, r1.stdout + r1.stderr

    r2 = subprocess.run([sys.executable, os.path.join(BASE, 'scripts', '37_neis_timetable.py'), '--no-dotenv'],
                        capture_output=True, text=True, encoding='utf-8', env=env_no_key)
    assert r2.returncode == 2 and 'BLOCKED' in r2.stderr, r2.stderr

    # 2) 프로젝트 루트 .env 자동 로드 + 실제 NEIS API 호출 검증(인증키 비노출 확인)
    verify_mode = os.environ.get('SC_VERIFY_MODE', '').lower()
    api_key = neis.load_neis_api_key()
    if verify_mode == 'ci' or (os.environ.get('CI', '').lower() == 'true' and not api_key):
        print('[MODE=ci] 일반 CI 결정적 검증 모드: 외부 실 NEIS API 호출 서브검증 분리(픽스처·P0·정적 NEIS·--no-dotenv 통과)')
    else:
        assert api_key, 'NEIS_API_KEY missing in environment or .env'
        r3 = subprocess.run(
            [
                sys.executable,
                os.path.join(BASE, 'scripts', '37_neis_timetable.py'),
                '--atpt', 'B10', '--school-code', '7010238',
                '--ay', '2026', '--sem', '1', '--ti-from', '20260406', '--ti-to', '20260410',
            ],
            capture_output=True, text=True, encoding='utf-8',
        )
        assert r3.returncode == 0 and 'LIVE_OK' in r3.stdout, r3.stdout + r3.stderr
        assert api_key not in r3.stdout and api_key not in r3.stderr, 'NEIS_API_KEY leaked in CLI output!'

    # 3) 정적 수집 산출물(data/neis_summary.json & data/schools/seoul.json) 검증
    ns_path = os.path.join(BASE, 'data', 'neis_summary.json')
    assert os.path.exists(ns_path), 'missing data/neis_summary.json'
    ns = json.load(open(ns_path, encoding='utf-8'))
    assert ns['totalSchools'] == 1811 and ns['mappedSchools'] >= 1750 and ns['timetableSchools'] >= 1700
    assert 'exactCohortTermMatchedSubjects' in ns and 'referenceOtherCohortTermSubjects' in ns
    assert ns['exactCohortTermMatchedSubjects'] > 0 and ns['referenceOtherCohortTermSubjects'] > 0
    if api_key:
        assert api_key not in json.dumps(ns), 'NEIS_API_KEY leaked in data/neis_summary.json!'

    assert jd['neis']['mappedStatus'] == 'mapped' and jd['neis']['schoolCode'] == '7010238'
    assert jd['neis'].get('exactMatchedCount', 0) > 0
    assert any(sub.get('actualClassStatus') == 'verified_opened' and sub.get('actualClassMatchScope') == 'exact_cohort_term' for sub in jd['subjects'])
    assert all(sub.get('actualClassStatus') in ('verified_opened', 'unverified') for sub in jd['subjects'])

    print(
        f"OK — W2-06 NEIS real API, P0 cohort-term regression & static integration passed "
        f"(mapped={ns['mappedSchools']}/1811, exactMatched={ns['exactCohortTermMatchedSubjects']}, refHistory={ns['referenceOtherCohortTermSubjects']})"
    )


if __name__ == '__main__':
    main()
