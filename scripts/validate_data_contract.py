#!/usr/bin/env python3
"""W0-03: 6대 독립 사실 상태 및 원문 추적(Provenance) 데이터 계약 검증기 (정상 10건 + 위반 경계 10건)."""
import sys

sys.stdout.reconfigure(encoding='utf-8')

VALID_OFFERING = {'offered_confirmed', 'not_offered_confirmed', 'data_unavailable'}
VALID_ACTUAL = {'verified_opened', 'unverified'}
VALID_GRP_EXT = {'none_in_source', 'extracted', 'not_extracted'}
VALID_FEASIBILITY = {'feasible', 'infeasible', 'conditionally_feasible', 'indeterminate', 'search_incomplete'}


def validate_subject_match(rec):
    errors = []
    if rec.get('offeringStatus') not in VALID_OFFERING:
        errors.append('invalid offeringStatus')
    if rec.get('actualClassStatus') not in VALID_ACTUAL:
        errors.append('invalid actualClassStatus')
    cov = rec.get('coverageScope') or {}
    if not isinstance(cov.get('cohortConfirmed'), bool):
        errors.append('missing coverageScope.cohortConfirmed')
    if cov.get('completeness') not in ('full', 'partial', 'none'):
        errors.append('invalid coverageScope.completeness')
    # 핵심 불변 규칙: partial/none 자료에서 미발견 과목을 not_offered_confirmed 로 단정 금지
    if rec.get('offeringStatus') == 'not_offered_confirmed':
        if cov.get('completeness') != 'full' or not cov.get('cohortConfirmed'):
            errors.append('not_offered_confirmed forbidden when coverageScope is incomplete')
        sg = rec.get('subjectGroup')
        if sg and cov.get('coveredGroups') is not None and sg not in cov['coveredGroups']:
            errors.append('not_offered_confirmed forbidden outside coveredGroups')
    con = rec.get('constraints') or {}
    if con.get('groupExtractionStatus') not in VALID_GRP_EXT:
        errors.append('invalid groupExtractionStatus')
    if con.get('groupExtractionStatus') == 'extracted' and con.get('groupId') and 'pickLimit' not in con:
        errors.append('extracted group must carry pickLimit (nullable)')
    # Crosswalk partial_overlap 은 autoSatisfied: false 강제
    cw = rec.get('crosswalkMatch')
    if cw and cw.get('relation') in ('partial_overlap', 'split_to', 'merged_from') and cw.get('autoSatisfied') is True:
        errors.append('partial crosswalk cannot autoSatisfy')
    prov = rec.get('provenance') or {}
    for k in ('sourceTitle', 'sourceUrl', 'pageOrRowRef', 'verifiedAt'):
        if not prov.get(k):
            errors.append(f'missing provenance.{k}')
    return errors


def validate_feasibility(res):
    errors = []
    if res.get('feasibilityStatus') not in VALID_FEASIBILITY:
        errors.append('invalid feasibilityStatus')
    if res.get('timedOut') and res.get('feasibilityStatus') == 'infeasible':
        errors.append('timeout must return search_incomplete, never infeasible')
    if res.get('feasibilityStatus') == 'infeasible' and not res.get('conflicts'):
        errors.append('infeasible requires non-empty conflicts')
    return errors


def base_valid(**over):
    r = {
        'serviceSubjectId': 'SC-2022-MAT-CAR-GEOM',
        'subjectGroup': '수학',
        'offeringStatus': 'offered_confirmed',
        'actualClassStatus': 'verified_opened',
        'coverageScope': {'cohortConfirmed': True, 'coveredGrades': [1, 2, 3], 'coveredGroups': ['수학', '과학'], 'completeness': 'full'},
        'constraints': {'terms': ['3-1'], 'credits': 4, 'creditConfirmed': True, 'groupId': 'G3-1-1', 'pickLimit': 1, 'groupExtractionStatus': 'extracted'},
        'externalPaths': [],
        'provenance': {'sourceTitle': '2026 교육과정 편성표.pdf', 'sourceUrl': 'https://www.schoolinfo.go.kr', 'pageOrRowRef': 'p.55 row 12', 'verifiedAt': '2026-12-06'},
    }
    r.update(over)
    return r


def main():
    # 정상 10건
    valids = [
        base_valid(),
        base_valid(offeringStatus='not_offered_confirmed', actualClassStatus='unverified'),
        base_valid(offeringStatus='data_unavailable', actualClassStatus='unverified',
                   coverageScope={'cohortConfirmed': False, 'coveredGrades': [], 'coveredGroups': [], 'completeness': 'partial'}),
        base_valid(constraints={'groupExtractionStatus': 'none_in_source'}),
        base_valid(constraints={'groupExtractionStatus': 'not_extracted'}),
        base_valid(constraints={'groupExtractionStatus': 'extracted', 'groupId': 'G2-1', 'pickLimit': None}),
        base_valid(crosswalkMatch={'relation': 'partial_overlap', 'autoSatisfied': False}),
        base_valid(crosswalkMatch={'relation': 'exact_equivalent', 'autoSatisfied': True}),
        base_valid(actualClassStatus='unverified'),
        base_valid(externalPaths=[{'institutionId': 'seoul-online', 'gradingRuleId': 'KR-MOE-2025-JOINT-ONLINE'}]),
    ]
    for i, v in enumerate(valids):
        errs = validate_subject_match(v)
        assert not errs, f'valid[{i}] failed: {errs}'

    # 위반 경계 10건
    invalids = [
        base_valid(offeringStatus='not_offered_confirmed',
                   coverageScope={'cohortConfirmed': True, 'coveredGrades': [1, 2], 'coveredGroups': ['수학'], 'completeness': 'partial'}),
        base_valid(offeringStatus='not_offered_confirmed',
                   coverageScope={'cohortConfirmed': False, 'coveredGrades': [1, 2, 3], 'coveredGroups': ['수학'], 'completeness': 'full'}),
        base_valid(offeringStatus='not_offered_confirmed', subjectGroup='과학',
                   coverageScope={'cohortConfirmed': True, 'coveredGrades': [1, 2, 3], 'coveredGroups': ['수학'], 'completeness': 'full'}),
        base_valid(offeringStatus='unknown_legacy'),
        base_valid(actualClassStatus='closed'),
        base_valid(constraints={'groupExtractionStatus': 'unknown'}),
        base_valid(constraints={'groupExtractionStatus': 'extracted', 'groupId': 'G1'}),
        base_valid(crosswalkMatch={'relation': 'partial_overlap', 'autoSatisfied': True}),
        base_valid(provenance={'sourceTitle': 'x'}),
        base_valid(coverageScope={'cohortConfirmed': 'yes', 'completeness': 'full'}),
    ]
    for i, inv in enumerate(invalids):
        errs = validate_subject_match(inv)
        assert errs, f'invalid[{i}] unexpectedly passed'

    # 제약 5상태 + 타임아웃 금지 검증
    assert not validate_feasibility({'feasibilityStatus': 'feasible'})
    assert not validate_feasibility({'feasibilityStatus': 'search_incomplete', 'timedOut': True})
    assert validate_feasibility({'feasibilityStatus': 'infeasible', 'timedOut': True, 'conflicts': ['c1']})
    assert validate_feasibility({'feasibilityStatus': 'infeasible', 'conflicts': []})

    print('OK — W0-03 data contract validator passed (10 valid + 10 invalid + feasibility boundary checks)')


if __name__ == '__main__':
    main()
