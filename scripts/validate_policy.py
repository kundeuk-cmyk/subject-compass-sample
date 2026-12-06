#!/usr/bin/env python3
"""W0-01: 공식 교육정책 JSON(data/policy/*.json) 스키마·산술·출처 완전성 검증기."""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
POLICY_DIR = os.path.join(BASE, 'data', 'policy')


def load(name):
    with open(os.path.join(POLICY_DIR, name), encoding='utf-8') as f:
        return json.load(f)


def check_source(src, label):
    req = ('document', 'clause', 'pageOrSection', 'url', 'verifiedAt')
    for k in req:
        assert src and src.get(k), f'{label}: missing source.{k}'


def main():
    cur = load('curriculum_rules.json')
    grd = load('grading_rules.json')
    cam = load('cohort_admission_map.json')

    p = cur['policies']
    # 1. 졸업 학점 구조
    g = p['totalGraduationCredits']
    assert g['totalCredits'] == g['subjectCredits'] + g['creativeActivityCredits'] == 192
    assert g['subjectCredits'] == g['mandatorySubjectCredits'] + g['electiveSubjectCredits'] == 174
    assert g['mandatorySubjectCredits'] == 84
    check_source(g['source'], 'totalGraduationCredits')

    # 2. 필수이수학점 84 검증
    m = p['mandatoryCreditsByGroup']
    grp_sum = sum(x['credits'] for x in m['groups'])
    assert grp_sum == m['totalMandatory'] == 84, f'mandatory sum={grp_sum}'
    assert any(x['group'] == '한국사' and x['credits'] == 6 for x in m['groups'])
    check_source(m['source'], 'mandatoryCreditsByGroup')

    # 3. 국·수·영 81학점 상한식 검증
    cap = p['koreanMathEnglishCap']
    assert cap['baseCapCredits'] == 81
    assert cap['baseTotalSubjectCredits'] == 174
    assert '국어' in cap['includedGroups'] and '수학' in cap['includedGroups'] and '영어' in cap['includedGroups']
    assert '한국사' in cap['excludedGroups']
    for total_subj, expected_cap in ((174, 81), (170, 81), (180, 84), (186, 87)):
        calc = cap['baseCapCredits'] + max(0, total_subj - cap['baseTotalSubjectCredits']) * cap['excessSubjectAllowanceRatio']
        assert calc == expected_cap, (total_subj, calc, expected_cap)
    check_source(cap['source'], 'koreanMathEnglishCap')

    # 4. 2025 vs 2026 학점 이수 기준(소급 적용 포함) 검증
    comp_vers = p['completionRequirements']['versions']
    v2025 = [v for v in comp_vers if v['effectiveYear'] == '2025'][0]
    v2026 = [v for v in comp_vers if v['effectiveYear'] == '2026'][0]
    assert v2025['rules']['일반선택']['minAchievementRatio'] == 0.4
    assert v2026['rules']['공통']['minAchievementRatio'] == 0.4
    assert v2026['rules']['일반선택']['minAchievementRatio'] is None
    assert v2026['rules']['진로선택']['minAchievementRatio'] is None
    assert v2026['rules']['융합선택']['minAchievementRatio'] is None
    assert '2025' in v2026['applicableCohorts'] and 2 in v2026['applicableGradesByYear']['2026']
    check_source(v2025['source'], 'completion 2025')
    check_source(v2026['source'], 'completion 2026')

    # 5. 5등급/9등급 및 5명 이하 선택 기재 검증
    t5 = grd['systems']['5tier']
    assert sum(t['sharePct'] for t in t5['tiers']) == 100
    assert [t['cumPct'] for t in t5['tiers']] == [10, 34, 66, 90, 100]
    assert t5['smallClassThreshold'] == 5
    assert t5['smallClassRule']['mode'] == 'school_choice_rank_or_dot'
    check_source(t5['source'], '5tier')

    t9 = grd['systems']['9tier']
    assert sum(t['sharePct'] for t in t9['tiers']) == 100
    assert t9['tiers'][-1]['cumPct'] == 100
    assert t9['smallClassThreshold'] == 13
    check_source(t9['source'], '9tier')

    # 6. 과목 유형별 성적 규칙 & 융합선택 9과목 검증
    rules = {r['ruleId']: r for r in grd['subjectGradingRules']}
    f9 = rules['KR-MOE-2025-FUSION9-NO-RANK']
    assert len(f9['subjectNames']) == 9 and len(f9['serviceSubjectIds']) == 9
    assert f9['isRankComputed'] is False
    assert rules['KR-MOE-2025-JOINT-ONLINE']['isRankComputed'] is False
    assert rules['KR-MOE-2025-OUT-SCHOOL']['isRankComputed'] is False
    for rid, r in rules.items():
        check_source(r['source'], rid)

    # 7. 입학년도-대입년도 연계 검증
    cohorts = {m['cohortYear']: m for m in cam['mappings']}
    assert set(cohorts.keys()) == {'2024', '2025', '2026', '2027'}
    assert cohorts['2025']['targetAdmissionYear'] == '2028' and cohorts['2025']['universityDataPolicy'] == 'direct_match'
    assert cohorts['2026']['targetAdmissionYear'] == '2029' and cohorts['2026']['universityDataPolicy'] == 'exact_or_prior_year_reference'
    for cy, m in cohorts.items():
        check_source(m['source'], f'cohort_{cy}')

    print('OK — W0-01 policy validation passed (curriculum_rules + grading_rules + cohort_admission_map)')


if __name__ == '__main__':
    main()
