'use strict';

const assert = require('assert');
const fs = require('fs');
const path = require('path');

const BASE = path.resolve(__dirname, '..');
const PolicyEngine = require(path.join(BASE, 'js', 'engines', 'policy-engine.js'));
const ConstraintEngine = require(path.join(BASE, 'js', 'engines', 'constraint-engine.js'));

const curriculumRules = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'policy', 'curriculum_rules.json'), 'utf8'));
const gradingRules = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'policy', 'grading_rules.json'), 'utf8'));
const cohortMap = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'policy', 'cohort_admission_map.json'), 'utf8'));
const master = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'subjects_master.json'), 'utf8'));
const seoul = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'schools', 'seoul.json'), 'utf8'));

PolicyEngine.init(curriculumRules, gradingRules, cohortMap);
ConstraintEngine.init({ subjectsMaster: master, policyEngine: PolicyEngine });

let passed = 0;
function check(name, fn) { fn(); passed++; }

function mkSchool(subs, over = {}) {
  return Object.assign({
    id: 'syn-1', name: '합성고', dataStatus: 'verified', cohortYear: '2025',
    coverageScope: { cohortConfirmed: true, coveredGrades: [1,2,3], coveredGroups: ['수학','과학'], completeness: 'full' },
    groupExtractionStatus: 'extracted',
    subjects: subs
  }, over);
}

// 1~8: 5대 결과 상태 검증 (feasible / infeasible / conditionally_feasible / indeterminate / search_incomplete)
check('01_feasible_all_required_offered_unconditional', () => {
  const sc = mkSchool([
    { name: '공통수학1', gua: '수학', grades: [1], terms: ['1-1'], credit: 4, conditional: false },
    { name: '대수', gua: '수학', grades: [2], terms: ['2-1'], credit: 4, conditional: false },
    { name: '미적분Ⅰ', gua: '수학', grades: [2], terms: ['2-2'], credit: 4, conditional: false },
    { name: '미적분Ⅱ', gua: '수학', grades: [3], terms: ['3-1'], credit: 4, conditional: false }
  ]);
  const r = ConstraintEngine.analyzeFeasibility(sc, { required: ['대수', '미적분Ⅰ', '미적분Ⅱ'] });
  assert.strictEqual(r.feasibilityStatus, 'feasible');
  assert.strictEqual(r.conflicts.length, 0);
});

check('02_infeasible_required_subject_not_offered', () => {
  const sc = mkSchool([
    { name: '대수', gua: '수학', grades: [2], terms: ['2-1'], credit: 4 }
  ]);
  const r = ConstraintEngine.analyzeFeasibility(sc, { required: ['대수', '미적분Ⅱ'] });
  assert.strictEqual(r.feasibilityStatus, 'infeasible');
  assert.ok(r.conflicts.some((c) => c.type === 'not_offered_required'));
});

check('03_infeasible_pick1_conflict_between_two_required', () => {
  const sc = mkSchool([
    { name: '물리학', gua: '과학', grades: [2], terms: ['2-1'], conditional: true, group: 'T2-1-과학', pickLimit: 1 },
    { name: '화학', gua: '과학', grades: [2], terms: ['2-1'], conditional: true, group: 'T2-1-과학', pickLimit: 1 }
  ]);
  const r = ConstraintEngine.analyzeFeasibility(sc, { required: ['물리학', '화학'] });
  assert.strictEqual(r.feasibilityStatus, 'infeasible');
  assert.ok(r.conflicts.some((c) => c.type === 'pick_limit_exceeded'));
});

check('04_feasible_when_pick2_allows_both_required', () => {
  const sc = mkSchool([
    { name: '물리학', gua: '과학', grades: [2], terms: ['2-1'], conditional: true, group: 'T2-1-과학', pickLimit: 2 },
    { name: '화학', gua: '과학', grades: [2], terms: ['2-1'], conditional: true, group: 'T2-1-과학', pickLimit: 2 }
  ]);
  const r = ConstraintEngine.analyzeFeasibility(sc, { required: ['물리학', '화학'] });
  assert.strictEqual(r.feasibilityStatus, 'conditionally_feasible'); // conditional group flag warns without failing
  assert.strictEqual(r.conflicts.length, 0);
});

check('05_conditionally_feasible_when_recommended_missing_but_required_ok', () => {
  const sc = mkSchool([
    { name: '미적분Ⅰ', gua: '수학', grades: [2], terms: ['2-1'], conditional: false }
  ]);
  const r = ConstraintEngine.analyzeFeasibility(sc, { required: ['미적분Ⅰ'], recommended: ['기하'] });
  assert.strictEqual(r.feasibilityStatus, 'conditionally_feasible');
  assert.ok(r.warnings.some((w) => w.type === 'not_offered_recommended'));
});

check('06_indeterminate_when_partial_school_missing_required', () => {
  const sc = mkSchool([
    { name: '대수', gua: '수학', grades: [2], terms: ['2-1'] }
  ], { dataStatus: 'partial', coverageScope: { cohortConfirmed: true, coveredGrades: [2], coveredGroups: ['수학'], completeness: 'partial' } });
  const r = ConstraintEngine.analyzeFeasibility(sc, { required: ['대수', '미적분Ⅱ'] });
  assert.strictEqual(r.feasibilityStatus, 'indeterminate');
  assert.notStrictEqual(r.feasibilityStatus, 'infeasible');
});

check('07_indeterminate_when_pick_limit_null_and_not_extracted', () => {
  const sc = mkSchool([
    { name: '물리학', gua: '과학', grades: [2], terms: ['2-1'], conditional: true, group: 'T2-1-과학', pickLimit: null },
    { name: '화학', gua: '과학', grades: [2], terms: ['2-1'], conditional: true, group: 'T2-1-과학', pickLimit: null }
  ], { groupExtractionStatus: 'not_extracted' });
  const r = ConstraintEngine.analyzeFeasibility(sc, { required: ['물리학', '화학'] });
  assert.strictEqual(r.feasibilityStatus, 'indeterminate');
  assert.ok(r.indeterminateReasons.some((x) => x.type === 'pick_limit_unconfirmed'));
});

check('08_search_incomplete_on_budget_timeout_never_infeasible', () => {
  const sc = mkSchool([
    { name: 'A1', grades: [2], terms: ['2-1'] },
    { name: 'A2', grades: [2], terms: ['2-1'] },
    { name: 'B1', grades: [2], terms: ['2-2'] },
    { name: 'B2', grades: [2], terms: ['2-2'] },
    { name: 'C1', grades: [3], terms: ['3-1'] },
    { name: 'C2', grades: [3], terms: ['3-1'] }
  ]);
  const r = ConstraintEngine.analyzeFeasibility(sc, { required: ['A1/A2', 'B1/B2', 'C1/C2'] }, { maxNodes: 2 });
  assert.strictEqual(r.feasibilityStatus, 'search_incomplete');
  assert.strictEqual(r.timedOut, true);
  assert.notStrictEqual(r.feasibilityStatus, 'infeasible');
});

// 9~18: OR 분기, 선수과목 mandatory vs recommended, 학기 배치
check('09_or_branch_picks_non_conflicting_option', () => {
  const sc = mkSchool([
    { name: '미적분Ⅰ', gua: '수학', grades: [2], terms: ['2-2'], conditional: false },
    { name: '미적분Ⅱ', gua: '수학', grades: [3], terms: ['3-1'], conditional: true, group: 'G1', pickLimit: 1 },
    { name: '기하', gua: '수학', grades: [3], terms: ['3-1'], conditional: false }
  ]);
  const r = ConstraintEngine.analyzeFeasibility(sc, { required: ['미적분Ⅱ', '미적분Ⅱ/기하'] });
  assert.strictEqual(r.conflicts.length, 0);
  assert.strictEqual(r.sampleSchedule.length, 2);
});

check('10_or_branch_avoids_same_pick1_group_conflict', () => {
  const sc = mkSchool([
    { name: '물리학', gua: '과학', grades: [2], terms: ['2-1'], conditional: true, group: 'G1', pickLimit: 1 },
    { name: '화학', gua: '과학', grades: [2], terms: ['2-1'], conditional: true, group: 'G1', pickLimit: 1 },
    { name: '생명과학', gua: '과학', grades: [2], terms: ['2-2'], conditional: false }
  ]);
  const r = ConstraintEngine.analyzeFeasibility(sc, { required: ['물리학', '화학/생명과학'] });
  assert.strictEqual(r.conflicts.length, 0);
  assert.ok(r.sampleSchedule.some((s) => s.name === '생명과학'));
});

check('11_mandatory_prereq_missing_causes_infeasible', () => {
  const sc = mkSchool([
    { name: '미적분Ⅱ', gua: '수학', grades: [3], terms: ['3-1'], conditional: false }
  ]);
  const r = ConstraintEngine.analyzeFeasibility(sc, {
    required: ['미적분Ⅱ'],
    prerequisites: [{ target: '미적분Ⅱ', prereq: '미적분Ⅰ', severity: 'mandatory' }]
  });
  assert.strictEqual(r.feasibilityStatus, 'infeasible');
  assert.ok(r.conflicts.some((c) => c.type === 'mandatory_prerequisite_missing'));
});

check('12_mandatory_prereq_order_violation_causes_infeasible', () => {
  const sc = mkSchool([
    { name: '미적분Ⅱ', gua: '수학', grades: [2], terms: ['2-1'], conditional: false },
    { name: '미적분Ⅰ', gua: '수학', grades: [3], terms: ['3-1'], conditional: false }
  ]);
  const r = ConstraintEngine.analyzeFeasibility(sc, {
    required: ['미적분Ⅰ', '미적분Ⅱ'],
    prerequisites: [{ target: '미적분Ⅱ', prereq: '미적분Ⅰ', severity: 'mandatory' }]
  });
  assert.strictEqual(r.feasibilityStatus, 'infeasible');
  assert.ok(r.conflicts.some((c) => c.type === 'mandatory_prerequisite_order'));
});

check('13_recommended_prereq_order_gives_conditional_warning_not_infeasible', () => {
  const sc = mkSchool([
    { name: '커스텀심화', gua: '수학', grades: [2], terms: ['2-1'], conditional: false },
    { name: '커스텀기초', gua: '수학', grades: [3], terms: ['3-1'], conditional: false }
  ]);
  const r = ConstraintEngine.analyzeFeasibility(sc, {
    required: ['커스텀기초', '커스텀심화'],
    prerequisites: [{ target: '커스텀심화', prereq: '커스텀기초', severity: 'recommended' }]
  });
  assert.strictEqual(r.feasibilityStatus, 'conditionally_feasible');
  assert.ok(r.warnings.some((w) => w.type === 'recommended_prerequisite_order'));
});

check('14_orGroups_explicit_object_handled', () => {
  const sc = mkSchool([
    { name: '대수', gua: '수학', grades: [2], terms: ['2-1'] },
    { name: '경제 수학', gua: '수학', grades: [3], terms: ['3-1'] },
    { name: '인공지능 수학', gua: '수학', grades: [3], terms: ['3-2'] }
  ]);
  const r = ConstraintEngine.analyzeFeasibility(sc, {
    orGroups: [{ label: '응용 수학 택1', options: ['경제 수학', '인공지능 수학'], severity: 'required' }]
  });
  assert.strictEqual(r.feasibilityStatus, 'feasible');
  assert.strictEqual(r.sampleSchedule.length, 1);
});

check('15_orGroups_missing_in_verified_school_infeasible', () => {
  const sc = mkSchool([{ name: '대수', grades: [2], terms: ['2-1'] }]);
  const r = ConstraintEngine.analyzeFeasibility(sc, {
    orGroups: [{ label: '물리 심화 택1', options: ['역학과 에너지', '전자기와 양자'], severity: 'required' }]
  });
  assert.strictEqual(r.feasibilityStatus, 'infeasible');
});

check('16_recommended_conflicts_with_required_pick1_warns_without_failing_required', () => {
  const sc = mkSchool([
    { name: '미적분Ⅰ', grades: [2], terms: ['2-2'], conditional: false },
    { name: '미적분Ⅱ', grades: [3], terms: ['3-1'], conditional: true, group: 'G3', pickLimit: 1 },
    { name: '기하', grades: [3], terms: ['3-1'], conditional: true, group: 'G3', pickLimit: 1 }
  ]);
  const r = ConstraintEngine.analyzeFeasibility(sc, { required: ['미적분Ⅱ'], recommended: ['기하'] });
  assert.strictEqual(r.feasibilityStatus, 'conditionally_feasible');
  assert.ok(r.warnings.some((w) => w.type === 'recommended_pick_conflict'));
});

check('17_null_school_returns_indeterminate', () => {
  const r = ConstraintEngine.analyzeFeasibility(null, { required: ['대수'] });
  assert.strictEqual(r.feasibilityStatus, 'indeterminate');
});

check('18_empty_requirements_returns_feasible', () => {
  const sc = mkSchool([{ name: '대수', grades: [2], terms: ['2-1'] }]);
  const r = ConstraintEngine.analyzeFeasibility(sc, {});
  assert.strictEqual(r.feasibilityStatus, 'feasible');
});

// 19~30: validatePlan · autoFillPlan · 실학교 검증
check('19_validatePlan_detects_group_pick_exceeded', () => {
  const sc = mkSchool([
    { name: '물리학', gua: '과학', terms: ['2-1'], credit: 4, creditConfirmed: true, group: 'G1', pickLimit: 1 },
    { name: '화학', gua: '과학', terms: ['2-1'], credit: 4, creditConfirmed: true, group: 'G1', pickLimit: 1 }
  ]);
  const res = ConstraintEngine.validatePlan(sc, { '2-1': ['물리학', '화학'] }, { cohortYear: '2026' });
  assert.strictEqual(res.isValid, false);
  assert.ok(res.errors.some((e) => e.type === 'group_pick_exceeded'));
});

check('20_validatePlan_detects_duplicate_subject', () => {
  const sc = mkSchool([{ name: '대수', gua: '수학', terms: ['2-1'], credit: 4, creditConfirmed: true }]);
  const res = ConstraintEngine.validatePlan(sc, { '2-1': ['대수'], '2-2': ['대수'] });
  assert.ok(res.warnings.some((w) => w.type === 'duplicate_subject'));
});

check('21_validatePlan_detects_prereq_order_warning', () => {
  const sc = mkSchool([
    { name: '미적분Ⅰ', gua: '수학', terms: ['2-1', '3-1'], credit: 4, creditConfirmed: true },
    { name: '미적분Ⅱ', gua: '수학', terms: ['2-2', '3-1'], credit: 4, creditConfirmed: true }
  ]);
  const res = ConstraintEngine.validatePlan(sc, { '2-2': ['미적분Ⅱ'], '3-1': ['미적분Ⅰ'] });
  assert.ok(res.warnings.some((w) => w.type === 'prereq_order_invalid'));
});

check('22_validatePlan_detects_unoffered_subject_in_full_school', () => {
  const sc = mkSchool([{ name: '대수', gua: '수학', terms: ['2-1'], credit: 4, creditConfirmed: true }]);
  const res = ConstraintEngine.validatePlan(sc, { '3-1': ['미적분Ⅱ'] });
  assert.ok(res.warnings.some((w) => w.type === 'unoffered_in_plan'));
});

check('23_validatePlan_integrates_policyEngine_kme_cap', () => {
  const sc = mkSchool([]);
  const bigPlan = {
    '1-1': [{ name: '국A', gua: '국어', credit: 30, creditConfirmed: true }],
    '1-2': [{ name: '수A', gua: '수학', credit: 30, creditConfirmed: true }],
    '2-1': [{ name: '영A', gua: '영어', credit: 30, creditConfirmed: true }],
    '2-2': [{ name: '사회', gua: '사회', credit: 84, creditConfirmed: true }]
  };
  const res = ConstraintEngine.validatePlan(sc, bigPlan, { cohortYear: '2026' });
  assert.strictEqual(res.isValid, false);
  assert.ok(res.creditValidation.violations.some((v) => v.code === 'KME_CAP_EXCEEDED'));
});

check('24_autoFillPlan_places_subjects_into_matching_terms', () => {
  const sc = mkSchool([
    { name: '대수', gua: '수학', grades: [2], terms: ['2-1'], credit: 4, creditConfirmed: true },
    { name: '미적분Ⅰ', gua: '수학', grades: [2], terms: ['2-2'], credit: 4, creditConfirmed: true },
    { name: '기하', gua: '수학', grades: [3], terms: ['3-1'], credit: 4, creditConfirmed: true }
  ]);
  const out = ConstraintEngine.autoFillPlan(sc, { required: ['대수', '미적분Ⅰ'], recommended: ['기하'] }, {});
  assert.strictEqual(out.plan['2-1'][0].name, '대수');
  assert.strictEqual(out.plan['2-2'][0].name, '미적분Ⅰ');
  assert.strictEqual(out.plan['3-1'][0].name, '기하');
});

check('25_autoFillPlan_does_not_duplicate_existing_plan_subjects', () => {
  const sc = mkSchool([{ name: '대수', gua: '수학', grades: [2], terms: ['2-1'], credit: 4 }]);
  const out = ConstraintEngine.autoFillPlan(sc, { required: ['대수'] }, { '2-1': ['대수'] });
  assert.strictEqual(out.plan['2-1'].length, 1);
});

check('26_real_school_joongdong_analysis', () => {
  const jd = seoul.schools.find((s) => s.name === '중동고등학교');
  const r = ConstraintEngine.analyzeFeasibility(jd, { required: ['미적분Ⅰ', '화학', '생명과학'], recommended: ['기하'] });
  assert.ok(['feasible', 'conditionally_feasible', 'indeterminate'].includes(r.feasibilityStatus));
  assert.strictEqual(r.timedOut, false);
});

check('27_real_school_with_not_extracted_groups_flags_indeterminate_when_cond', () => {
  const partialSc = seoul.schools.find((s) => s.dataStatus === 'partial' && s.subjects.length > 0);
  const sub = partialSc.subjects[0];
  const r = ConstraintEngine.analyzeFeasibility(partialSc, { required: [sub.name, '가상없는과목XYZ'] });
  assert.strictEqual(r.feasibilityStatus, 'indeterminate');
});

check('28_zero_forbidden_terms_in_messages', () => {
  const sc = mkSchool([{ name: '대수', grades: [2], terms: ['2-1'] }]);
  const r = ConstraintEngine.analyzeFeasibility(sc, { required: ['대수', '기하'] });
  const text = JSON.stringify(r);
  ['추천', '적합', '유리', '불리', '합격 예측', '당락'].forEach((w) => assert.strictEqual(text.includes(w), false));
});

// 29~35: 경계 케이스
check('29_roman_numeral_equivalency_in_solver', () => {
  const sc = mkSchool([
    { name: '공통수학1', grades: [1], terms: ['1-1'] },
    { name: '대수', grades: [2], terms: ['2-1'] },
    { name: '미적분Ⅰ', grades: [2], terms: ['2-2'] },
    { name: '미적분 Ⅱ', grades: [3], terms: ['3-1'] }
  ]);
  const r = ConstraintEngine.analyzeFeasibility(sc, { required: ['미적분2'] });
  assert.strictEqual(r.feasibilityStatus, 'feasible');
});

check('30_grade_only_subject_prereq_check', () => {
  const sc = mkSchool([
    { name: '공통수학1', grades: [1], terms: [] },
    { name: '대수', grades: [2], terms: [] },
    { name: '미적분Ⅰ', grades: [2], terms: [] },
    { name: '미적분Ⅱ', grades: [3], terms: [] }
  ]);
  const r = ConstraintEngine.analyzeFeasibility(sc, {
    required: ['대수', '미적분Ⅰ', '미적분Ⅱ'],
    prerequisites: [{ target: '미적분Ⅱ', prereq: '미적분Ⅰ', severity: 'mandatory' }]
  });
  assert.strictEqual(r.feasibilityStatus, 'feasible');
});

check('31_maxMs_zero_forces_search_incomplete', () => {
  const sc = mkSchool([{ name: '대수', grades: [2], terms: ['2-1'] }]);
  const r = ConstraintEngine.analyzeFeasibility(sc, { required: ['대수'] }, { maxMs: -1 });
  assert.strictEqual(r.feasibilityStatus, 'search_incomplete');
});

check('32_validatePlan_empty_plan_safe', () => {
  const sc = mkSchool([]);
  const res = ConstraintEngine.validatePlan(sc, {});
  assert.strictEqual(res.totalPlacedSubjects, 0);
});

check('33_pick2_with_3_required_infeasible', () => {
  const sc = mkSchool([
    { name: '물리학', terms: ['2-1'], conditional: true, group: 'G', pickLimit: 2 },
    { name: '화학', terms: ['2-1'], conditional: true, group: 'G', pickLimit: 2 },
    { name: '생명과학', terms: ['2-1'], conditional: true, group: 'G', pickLimit: 2 }
  ]);
  const r = ConstraintEngine.analyzeFeasibility(sc, { required: ['물리학', '화학', '생명과학'] });
  assert.strictEqual(r.feasibilityStatus, 'infeasible');
  assert.strictEqual(r.conflicts[0].pickLimit, 2);
});

check('34_group_none_in_source_all_unconditional_feasible', () => {
  const sc = mkSchool([
    { name: '물리학', terms: ['2-1'], conditional: false },
    { name: '화학', terms: ['2-1'], conditional: false }
  ], { groupExtractionStatus: 'none_in_source' });
  const r = ConstraintEngine.analyzeFeasibility(sc, { required: ['물리학', '화학'] });
  assert.strictEqual(r.feasibilityStatus, 'feasible');
});

check('35_incomplete_source_evidence_or_partial_version_never_infeasible', () => {
  const scBadEv = mkSchool([{ name: '대수', gua: '수학', grades: [2], terms: ['2-1'] }], {
    coverageScope: {
      cohortConfirmed: true, coveredGrades: [1, 2, 3], coveredGroups: ['수학', '과학'], completeness: 'full',
      sourceCoverageEvidence: { hasSourceFile: true, allGradesHaveTerms: false, allCoreGroupsPresent: true, grade1CoreGroupsCount: 3, noTruncationFlag: true }
    }
  });
  const rEv = ConstraintEngine.analyzeFeasibility(scBadEv, { required: ['대수', '미적분Ⅱ'] });
  assert.strictEqual(rEv.feasibilityStatus, 'indeterminate');
  assert.strictEqual(rEv.conflicts.length, 0);

  const scPartVer = mkSchool([{ name: '대수', gua: '수학', grades: [2], terms: ['2-1'] }], {
    versions: {
      '2024': { st: 'partial', subs: [{ name: '대수', gua: '수학', grades: [2], terms: ['2-1'] }] }
    }
  });
  const rPart = ConstraintEngine.analyzeFeasibility(scPartVer, { required: ['대수', '기하'] }, { cohortYear: '2024' });
  assert.strictEqual(rPart.feasibilityStatus, 'indeterminate');
  assert.strictEqual(rPart.conflicts.length, 0);

  const rFb = ConstraintEngine.analyzeFeasibility(scPartVer, { required: ['대수', '기하'] }, { cohortYear: '2023' });
  assert.strictEqual(rFb.feasibilityStatus, 'indeterminate');
  assert.strictEqual(rFb.conflicts.length, 0);
});

check('36_count_check', () => {
  assert.ok(passed >= 35);
});

console.log(`OK — test_constraint_engine passed (${passed} cases)`);
