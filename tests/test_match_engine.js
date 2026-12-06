'use strict';

const assert = require('assert');
const fs = require('fs');
const path = require('path');

const BASE = path.resolve(__dirname, '..');
const PolicyEngine = require(path.join(BASE, 'js', 'engines', 'policy-engine.js'));
const MatchEngine = require(path.join(BASE, 'js', 'engines', 'match-engine.js'));

const curriculumRules = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'policy', 'curriculum_rules.json'), 'utf8'));
const gradingRules = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'policy', 'grading_rules.json'), 'utf8'));
const cohortMap = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'policy', 'cohort_admission_map.json'), 'utf8'));
const master = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'subjects_master.json'), 'utf8'));
const unisDoc = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'universities.json'), 'utf8'));
const schoolsIndex = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'schools_index.json'), 'utf8'));
const matchIndex = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'match_index.json'), 'utf8'));
const subjectsJson = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'subjects.json'), 'utf8'));
const seoul = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'schools', 'seoul.json'), 'utf8'));
const busan = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'schools', 'busan.json'), 'utf8'));

PolicyEngine.init(curriculumRules, gradingRules, cohortMap);
MatchEngine.init({ subjectsMaster: master, policyEngine: PolicyEngine });

let passed = 0;
function check(name, fn) { fn(); passed++; }

const FORBIDDEN = ['합격 예측', '당락', '우수고', '추천고', '최고 학교'];

// 1~10: 키 정규화 · 오매칭 방지 · Crosswalk 비자동인정
check('01_keyOf_normalizes_roman_spaces_dots', () => {
  assert.strictEqual(MatchEngine.keyOf('미적분 Ⅱ'), '미적분2');
  assert.strictEqual(MatchEngine.keyOf('화법과 · 작문'), '화법과작문');
});

check('02_행성과우주_maps_to_행성우주과학', () => {
  assert.strictEqual(MatchEngine.keyOf('행성과 우주'), '행성우주과학');
  const sc = {
    id: 't1', name: '테스트고', dataStatus: 'verified', cohortYear: '2025',
    coverageScope: { cohortConfirmed: true, coveredGrades: [1,2,3], coveredGroups: ['과학'], completeness: 'full' },
    subjects: [{ name: '행성우주과학', gua: '과학', grades: [3], terms: ['3-1'], conditional: false }]
  };
  const res = MatchEngine.resolveSubjectToken('행성과 우주', sc);
  assert.strictEqual(res.offeringStatus, 'offered_confirmed');
  assert.strictEqual(res.matchedName, '행성우주과학');
});

check('03_물리학실험_does_not_satisfy_물리학', () => {
  const sc = {
    id: 't2', name: '테스트고2', dataStatus: 'verified', cohortYear: '2025',
    coverageScope: { cohortConfirmed: true, coveredGrades: [1,2,3], coveredGroups: ['과학'], completeness: 'full' },
    subjects: [{ name: '물리학 실험', gua: '과학', grades: [3], terms: ['3-1'], conditional: false }]
  };
  const res = MatchEngine.resolveSubjectToken('물리학', sc);
  assert.strictEqual(res.offeringStatus, 'not_offered_confirmed');
});

check('04_물리학2_2015_does_not_auto_satisfy_2022_역학과에너지_crosswalk', () => {
  const sc = {
    id: 't3', name: '테스트고3', dataStatus: 'verified', cohortYear: '2025',
    coverageScope: { cohortConfirmed: true, coveredGrades: [1,2,3], coveredGroups: ['과학'], completeness: 'full' },
    subjects: [{ name: '물리학Ⅱ', gua: '과학', grades: [3], terms: ['3-1'], conditional: false }]
  };
  const res = MatchEngine.resolveSubjectToken('역학과 에너지', sc);
  assert.notStrictEqual(res.offeringStatus, 'offered_confirmed');
  assert.strictEqual(res.offeringStatus, 'not_offered_confirmed');
  if (res.crosswalkMatch) {
    assert.strictEqual(res.crosswalkMatch.autoSatisfied, false);
  }
});

check('05_물리학2_2015_does_not_match_물리학', () => {
  const sc = {
    id: 't4', name: 't4', dataStatus: 'verified', cohortYear: '2025',
    coverageScope: { cohortConfirmed: true, coveredGrades: [1,2,3], coveredGroups: ['과학'], completeness: 'full' },
    subjects: [{ name: '물리학Ⅱ', gua: '과학', grades: [3], terms: ['3-1'], conditional: false }]
  };
  const res = MatchEngine.resolveSubjectToken('물리학', sc);
  assert.strictEqual(res.offeringStatus, 'not_offered_confirmed');
});

check('06_or_token_prefers_offered_alternative', () => {
  const sc = {
    id: 't5', name: 't5', dataStatus: 'verified', cohortYear: '2025',
    coverageScope: { cohortConfirmed: true, coveredGrades: [1,2,3], coveredGroups: ['수학'], completeness: 'full' },
    subjects: [{ name: '기하', gua: '수학', grades: [3], terms: ['3-1'], conditional: true, group: 'T3-1-수학' }]
  };
  const res = MatchEngine.resolveSubjectToken('미적분Ⅱ/기하', sc);
  assert.strictEqual(res.offeringStatus, 'offered_confirmed');
  assert.strictEqual(res.conditionalOrConstrained, true);
  assert.ok(Array.isArray(res.alternatives) && res.alternatives.length === 2);
});

check('07_actual_class_verified_state_preserved', () => {
  const sc = {
    id: 't6', name: 't6', dataStatus: 'verified', cohortYear: '2025',
    coverageScope: { cohortConfirmed: true, coveredGrades: [1,2,3], coveredGroups: ['수학'], completeness: 'full' },
    subjects: [{ name: '기하', gua: '수학', grades: [3], terms: ['3-1'], conditional: false, actualClassStatus: 'verified_opened' }]
  };
  const res = MatchEngine.resolveSubjectToken('기하', sc);
  assert.strictEqual(res.offeringStatus, 'offered_confirmed');
  assert.strictEqual(res.actualClassStatus, 'verified_opened');
});

check('08_group_token_제2외국어_matches_subject_hits', () => {
  const sc = {
    id: 't7', name: 't7', dataStatus: 'verified', cohortYear: '2025',
    coverageScope: { cohortConfirmed: true, coveredGrades: [1,2,3], coveredGroups: ['기술·가정/정보/교양'], completeness: 'full' },
    subjects: [{ name: '일본어', gua: '제2외국어/한문', grades: [2], terms: ['2-1'], conditional: false }]
  };
  const res = MatchEngine.resolveSubjectToken('제2외국어', sc);
  assert.strictEqual(res.offeringStatus, 'offered_confirmed');
  assert.ok(res.examples.includes('일본어'));
});

check('09_split_to_crosswalk_2015_화학2_never_auto_satisfies_2022_물질과에너지', () => {
  const sc = {
    id: 't8', name: 't8', dataStatus: 'verified', cohortYear: '2025',
    coverageScope: { cohortConfirmed: true, coveredGrades: [1,2,3], coveredGroups: ['과학'], completeness: 'full' },
    subjects: [{ name: '화학Ⅱ', gua: '과학', grades: [3], terms: ['3-1'], conditional: false }]
  };
  const res = MatchEngine.resolveSubjectToken('물질과 에너지', sc);
  assert.strictEqual(res.offeringStatus, 'not_offered_confirmed');
  assert.ok(res.crosswalkMatch && res.crosswalkMatch.autoSatisfied === false);
});

check('10_remediation_flag_false_when_unconditional_offered', () => {
  const sc = {
    id: 't9', name: 't9', dataStatus: 'verified', cohortYear: '2025',
    coverageScope: { cohortConfirmed: true, coveredGrades: [1,2,3], coveredGroups: ['수학'], completeness: 'full' },
    subjects: [{ name: '미적분Ⅰ', gua: '수학', grades: [2], terms: ['2-1'], conditional: false }]
  };
  const res = MatchEngine.resolveSubjectToken('미적분Ⅰ', sc);
  assert.strictEqual(res.remediationAvailable, false);
});

// 11~18: coverageScope 엄격 미편성 판정 규칙
check('11_partial_school_absent_subject_is_data_unavailable', () => {
  const partialSc = seoul.schools.find((s) => s.dataStatus === 'partial');
  assert.ok(partialSc);
  const res = MatchEngine.resolveSubjectToken('양자정보입문가상과목', partialSc);
  assert.strictEqual(res.offeringStatus, 'data_unavailable');
  assert.notStrictEqual(res.offeringStatus, 'not_offered_confirmed');
});

check('12_needs_manual_school_absent_is_data_unavailable', () => {
  const manSc = seoul.schools.find((s) => s.dataStatus === 'needs_manual');
  assert.ok(manSc);
  const res = MatchEngine.resolveSubjectToken('미적분Ⅱ', manSc);
  assert.strictEqual(res.offeringStatus, 'data_unavailable');
});

check('13_verified_school_with_incomplete_grades_absent_is_data_unavailable', () => {
  const allFiles = fs.readdirSync(path.join(BASE, 'data', 'schools')).filter((f) => f.endsWith('.json'));
  let incompleteVerified = null;
  for (const f of allFiles) {
    const doc = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'schools', f), 'utf8'));
    incompleteVerified = doc.schools.find((s) => s.dataStatus === 'verified' && s.coverageScope && s.coverageScope.completeness !== 'full');
    if (incompleteVerified) break;
  }
  assert.ok(incompleteVerified, 'expected verified school with partial coverageScope nationwide');
  const res = MatchEngine.resolveSubjectToken('가상미발견과목XYZ', incompleteVerified);
  assert.strictEqual(res.offeringStatus, 'data_unavailable');
});

check('14_verified_school_outside_covered_groups_is_data_unavailable', () => {
  const sc = {
    id: 'cg1', name: 'cg1', dataStatus: 'verified', cohortYear: '2025',
    coverageScope: { cohortConfirmed: true, coveredGrades: [1,2,3], coveredGroups: ['국어', '수학'], completeness: 'full' },
    subjects: [{ name: '대수', gua: '수학', grades: [2], terms: ['2-1'], conditional: false }]
  };
  const res = MatchEngine.resolveSubjectToken('물리학', sc);
  assert.strictEqual(res.offeringStatus, 'data_unavailable');
  assert.strictEqual(res.availabilityReason, 'outside_covered_groups');
});

check('15_verified_school_unconfirmed_cohort_is_data_unavailable', () => {
  const sc = {
    id: 'cg2', name: 'cg2', dataStatus: 'verified', cohortYear: null,
    coverageScope: { cohortConfirmed: false, coveredGrades: [1,2,3], coveredGroups: ['수학'], completeness: 'partial' },
    subjects: [{ name: '대수', gua: '수학', grades: [2], terms: ['2-1'], conditional: false }]
  };
  const res = MatchEngine.resolveSubjectToken('기하', sc);
  assert.strictEqual(res.offeringStatus, 'data_unavailable');
});

check('16_verified_full_scope_absent_is_not_offered_confirmed', () => {
  const fullVerified = seoul.schools.find((s) => s.dataStatus === 'verified' && s.coverageScope && s.coverageScope.completeness === 'full');
  assert.ok(fullVerified);
  const res = MatchEngine.resolveSubjectToken('가상없는과학과목XYZ', {
    ...fullVerified,
    coverageScope: { ...fullVerified.coverageScope, coveredGroups: fullVerified.coverageScope.coveredGroups.concat(['과학']) }
  });
  assert.strictEqual(res.offeringStatus, 'not_offered_confirmed');
});

check('17_partial_school_present_subject_is_offered_confirmed', () => {
  const partialSc = seoul.schools.find((s) => s.dataStatus === 'partial' && s.subjects && s.subjects.length > 0);
  assert.ok(partialSc);
  const firstName = partialSc.subjects[0].name;
  const res = MatchEngine.resolveSubjectToken(firstName, partialSc);
  assert.strictEqual(res.offeringStatus, 'offered_confirmed');
});

check('18_actual_class_status_defaults_to_unverified_without_neis', () => {
  const fullVerified = seoul.schools.find((s) => s.dataStatus === 'verified' && s.subjects.length > 0);
  const withoutNeis = Object.assign({}, fullVerified, {
    neis: null,
    subjects: fullVerified.subjects.map((s) => Object.assign({}, s, { actualClassStatus: 'unverified', actualClassProvenance: undefined }))
  });
  const res = MatchEngine.resolveSubjectToken(withoutNeis.subjects[0].name, withoutNeis);
  assert.strictEqual(res.actualClassStatus, 'unverified');
  const jd = seoul.schools.find((s) => s.name === '중동고등학교');
  const openedSub = jd && (jd.subjects || []).find((s) => s.actualClassStatus === 'verified_opened');
  if (jd && jd.neis && jd.neis.mappedStatus === 'mapped' && openedSub) {
    const liveRes = MatchEngine.resolveSubjectToken(openedSub.name, jd);
    assert.strictEqual(liveRes.actualClassStatus, 'verified_opened');
  }
});

// 19~27: analyzeSingle, analyzeMultiTarget, compareSchools
const snu = unisDoc.universities.find((u) => u.name === '서울대학교');
const snuMed = snu.units.find((un) => un.unit.includes('의예'));
const snuCs = snu.units.find((un) => un.unit.includes('컴퓨터'));
const joongdong = seoul.schools.find((s) => s.name === '중동고등학교');

check('19_analyzeSingle_snu_med_joongdong_has_provenance', () => {
  const res = MatchEngine.analyzeSingle(joongdong, snu, snuMed, { cohortYear: '2025' });
  assert.strictEqual(res.schoolName, '중동고등학교');
  assert.ok(res.provenance.schoolCurriculumVersion.includes('2025'));
  assert.ok(res.provenance.universityAdmissionVersion.includes('2028'));
  assert.ok(res.provenance.universitySource && res.provenance.universitySource.sourceTitle);
});

check('20_analyzeSingle_2026_cohort_marks_reference_fallback', () => {
  const res = MatchEngine.analyzeSingle(joongdong, snu, snuMed, { cohortYear: '2026' });
  assert.strictEqual(res.admissionResolution.isReferenceFallback, true);
  assert.strictEqual(res.admissionResolution.resolvedAdmissionYear, '2028');
});

check('21_analyzeMultiTarget_returns_matrix_for_multiple_units', () => {
  const targets = snu.units.slice(0, 5).map((u) => ({ uni: snu, unit: u }));
  const res = MatchEngine.analyzeMultiTarget(joongdong, targets, { cohortYear: '2025' });
  assert.strictEqual(res.targetCount, 5);
  assert.strictEqual(res.analyses.length, 5);
});

check('22_compareSchools_supports_3_schools_without_ranks_or_scores', () => {
  const three = seoul.schools.filter((s) => s.dataStatus === 'verified').slice(0, 3);
  const res = MatchEngine.compareSchools(three, [{ uni: snu, unit: snuCs }], { cohortYear: '2025' });
  assert.strictEqual(res.comparedCount, 3);
  const dumped = JSON.stringify(res);
  FORBIDDEN.forEach((w) => assert.strictEqual(dumped.includes(w), false, 'forbidden word: ' + w));
  assert.strictEqual('rank' in res.schools[0], false);
  assert.strictEqual('score' in res.schools[0], false);
});

check('23_compareSchools_caps_at_3', () => {
  const four = seoul.schools.slice(0, 4);
  const res = MatchEngine.compareSchools(four, [{ uni: snu, unit: snuMed }]);
  assert.strictEqual(res.comparedCount, 3);
});

check('24_compareSchools_across_different_regions', () => {
  const b0 = busan.schools.find((s) => s.dataStatus === 'verified');
  const res = MatchEngine.compareSchools([joongdong, b0], [{ uni: snu, unit: snuMed }]);
  assert.strictEqual(res.comparedCount, 2);
  assert.strictEqual(res.schools[0].area, '서울');
  assert.strictEqual(res.schools[1].area, '부산');
});

check('25_partial_school_analyzeSingle_tracks_unavailable_count', () => {
  const partialSc = seoul.schools.find((s) => s.dataStatus === 'partial');
  const kyunghee = unisDoc.universities.find((u) => u.name.includes('경희대학교'));
  const target = kyunghee.units[3];
  const res = MatchEngine.analyzeSingle(partialSc, kyunghee, target, { cohortYear: '2025' });
  assert.ok(res.coreSummary.total > 0);
  assert.strictEqual(res.coreSummary.notOfferedConfirmed, 0, 'partial school must never have not_offered_confirmed');
});

// 26~35: reverseSearchSchools (기본 정렬 region_name, 선택 정렬 coverage, 순위/점수 0건)
check('26_reverseSearch_default_sort_is_region_name', () => {
  const kyunghee = unisDoc.universities.find((u) => u.name.includes('경희대학교'));
  const unit = kyunghee.units.find((u) => u.coreSubjects.length >= 4);
  const res = MatchEngine.reverseSearchSchools(unit, schoolsIndex, matchIndex, subjectsJson);
  assert.strictEqual(res.sortBy, 'region_name');
  assert.strictEqual(res.totalCount, 1811);
  // 강원 → 경기 순서 확인
  assert.strictEqual(res.schools[0].area, '강원');
  // 동일 지역/시군구 내 학교명 가나다 정렬 검증
  for (let i = 1; i < 40; i++) {
    const a = res.schools[i - 1], b = res.schools[i];
    const cmp = a.area.localeCompare(b.area, 'ko') || a.district.localeCompare(b.district, 'ko') || a.name.localeCompare(b.name, 'ko');
    assert.ok(cmp <= 0, `sort order violated at ${i}: ${a.area}/${a.district}/${a.name} vs ${b.area}/${b.district}/${b.name}`);
  }
});

check('27_reverseSearch_has_no_rank_or_recommendation_score', () => {
  const res = MatchEngine.reverseSearchSchools(snuMed, schoolsIndex, matchIndex, subjectsJson);
  const first = res.schools[0];
  assert.strictEqual('rank' in first, false);
  assert.strictEqual('score' in first, false);
  assert.strictEqual(JSON.stringify(first).includes('추천'), false);
});

check('28_reverseSearch_coverage_sort_explicit_option', () => {
  const kyunghee = unisDoc.universities.find((u) => u.name.includes('경희대학교'));
  const unit = kyunghee.units.find((u) => u.coreSubjects.length >= 4);
  const res = MatchEngine.reverseSearchSchools(unit, schoolsIndex, matchIndex, subjectsJson, { sortBy: 'coverage' });
  assert.strictEqual(res.sortBy, 'coverage');
  for (let i = 1; i < 50; i++) {
    assert.ok(res.schools[i - 1].coreOfferedCount >= res.schools[i].coreOfferedCount);
  }
});

check('29_reverseSearch_area_filter_seoul_240', () => {
  const res = MatchEngine.reverseSearchSchools(snuMed, schoolsIndex, matchIndex, subjectsJson, { area: '서울' });
  assert.strictEqual(res.totalCount, 240);
  assert.ok(res.schools.every((s) => s.area === '서울'));
});

check('30_reverseSearch_area_and_district_filter', () => {
  const res = MatchEngine.reverseSearchSchools(snuMed, schoolsIndex, matchIndex, subjectsJson, { area: '서울', district: '강남구' });
  assert.ok(res.totalCount >= 15);
  assert.ok(res.schools.every((s) => s.area === '서울' && s.district === '강남구'));
});

// 31~45: diffCohorts, diffAdmissionYears, edge cases
check('31_diffCohorts_finds_added_and_removed', () => {
  const multiCohortSchool = seoul.schools.find((s) => s.cohortYear && s.versions && Object.keys(s.versions).length > 0);
  if (multiCohortSchool) {
    const otherYear = Object.keys(multiCohortSchool.versions)[0];
    const diff = MatchEngine.diffCohorts(multiCohortSchool, multiCohortSchool.cohortYear, otherYear);
    assert.strictEqual(diff.status, 'compared');
    assert.ok(Array.isArray(diff.added) && Array.isArray(diff.removed));
  } else {
    const synthetic = {
      cohortYear: '2025',
      subjects: [{ name: '대수', credit: 4, terms: ['2-1'] }],
      versions: { '2026': { subs: [{ name: '대수', credit: 4, terms: ['2-1'] }, { name: '기하', credit: 4, terms: ['3-1'] }] } }
    };
    const diff = MatchEngine.diffCohorts(synthetic, '2025', '2026');
    assert.deepStrictEqual(diff.added, ['기하']);
  }
});

check('32_diffCohorts_synthetic_changed_terms', () => {
  const sc = {
    cohortYear: '2025',
    subjects: [{ name: '미적분Ⅰ', credit: 4, terms: ['2-1'] }],
    versions: { '2026': { subs: [{ name: '미적분Ⅰ', credit: 5, terms: ['2-2'] }] } }
  };
  const diff = MatchEngine.diffCohorts(sc, '2025', '2026');
  assert.strictEqual(diff.status, 'compared');
  assert.strictEqual(diff.changed.length, 1);
  assert.strictEqual(diff.changed[0].before.credit, 4);
  assert.strictEqual(diff.changed[0].after.credit, 5);
});

check('33_diffCohorts_unavailable_year_handled_cleanly', () => {
  const diff = MatchEngine.diffCohorts(joongdong, '2025', '2099');
  assert.strictEqual(diff.status, 'unavailable');
});

check('34_diffAdmissionYears_single_year_only', () => {
  const diff = MatchEngine.diffAdmissionYears(snu, snuMed.unitId, '2028', '2029');
  assert.strictEqual(diff.status, 'single_year_only');
  assert.ok(diff.availableYears.includes('2028'));
});

check('35_diffAdmissionYears_multi_year_compared', () => {
  const syntheticUni = {
    name: '테스트대',
    byAdmissionYear: {
      '2028': { unitsCount: 40, sourceTitle: '2028 자료집' },
      '2029': { unitsCount: 43, sourceTitle: '2029 안내' }
    }
  };
  const diff = MatchEngine.diffAdmissionYears(syntheticUni, 'u1', '2028', '2029');
  assert.strictEqual(diff.status, 'compared');
  assert.strictEqual(diff.unitsCountDelta, 3);
});

check('36_null_school_safety', () => {
  const res = MatchEngine.resolveSubjectToken('기하', null);
  assert.strictEqual(res.offeringStatus, 'data_unavailable');
});

check('37_empty_token_safety', () => {
  const res = MatchEngine.resolveSubjectToken('', joongdong);
  assert.ok(res && res.offeringStatus);
});

check('38_subject_master_2022_vs_2015_aliased_cleanly', () => {
  const sc = {
    id: 'a1', name: 'a1', dataStatus: 'verified', cohortYear: '2025',
    coverageScope: { cohortConfirmed: true, coveredGrades: [1,2,3], coveredGroups: ['사회'], completeness: 'full' },
    subjects: [{ name: '생활과 윤리', gua: '사회', grades: [2], terms: ['2-1'] }]
  };
  const res = MatchEngine.resolveSubjectToken('현대사회와 윤리', sc);
  assert.strictEqual(res.offeringStatus, 'offered_confirmed');
});

check('39_group_metadata_exposed_in_token_resolution', () => {
  const sc = seoul.schools.find((s) => s.subjects.some((sub) => sub.group));
  const groupedSub = sc.subjects.find((sub) => sub.group);
  const res = MatchEngine.resolveSubjectToken(groupedSub.name, sc);
  assert.strictEqual(res.group, groupedSub.group);
  assert.strictEqual(res.groupExtractionStatus, sc.groupExtractionStatus);
});

check('40_empty_units_safe_in_analyzeSingle', () => {
  const emptyUni = unisDoc.universities.find((u) => u.specStatus === 'unverified');
  const res = MatchEngine.analyzeSingle(joongdong, emptyUni, null);
  assert.strictEqual(res.coreSummary.total, 0);
  assert.strictEqual(res.recSummary.total, 0);
});

check('41_pickLimit_preserved_when_null', () => {
  const sc = seoul.schools.find((s) => s.subjects.length > 0);
  const res = MatchEngine.resolveSubjectToken(sc.subjects[0].name, sc);
  assert.strictEqual(res.pickLimit, null);
});

check('42_analyzeSingle_prefers_exact_cohort_version_over_default', () => {
  const sc = {
    id: 'coh', name: 'coh', dataStatus: 'verified', cohortYear: '2026',
    coverageScope: { cohortConfirmed: true, coveredGrades: [1,2,3], coveredGroups: ['수학'], completeness: 'full' },
    subjects: [{ name: '대수', gua: '수학', grades: [2], terms: ['2-1'] }],
    versions: { '2025': { subs: [{ name: '기하', gua: '수학', grades: [3], terms: ['3-1'] }] } }
  };
  const r25 = MatchEngine.resolveSubjectToken('기하', sc, { cohortYear: '2025' });
  const r26 = MatchEngine.resolveSubjectToken('기하', sc, { cohortYear: '2026' });
  assert.strictEqual(r25.offeringStatus, 'offered_confirmed');
  assert.strictEqual(r26.offeringStatus, 'not_offered_confirmed');
});

check('43_fallback_cohort_flag_set_when_requested_year_absent', () => {
  const sc = { id: 'fb', name: 'fb', dataStatus: 'verified', cohortYear: '2026', subjects: [] };
  const res = MatchEngine.analyzeSingle(sc, snu, snuMed, { cohortYear: '2025' });
  assert.strictEqual(res.isFallbackCohort, true);
  assert.strictEqual(res.cohortUsed, '2026');
});

check('44_multiTarget_empty_list_returns_empty', () => {
  const res = MatchEngine.analyzeMultiTarget(joongdong, []);
  assert.strictEqual(res.targetCount, 0);
});

check('45_strict_neis_versions_and_other_term_reference', () => {
  const sc = {
    id: 'nv', name: 'nv', dataStatus: 'verified', cohortYear: '2025',
    _vdict: [['물리학', '과학'], ['화학', '과학']],
    subjects: [
      { name: '물리학', gua: '과학', grades: [2], terms: ['2-2'], actualClassStatus: 'unverified', actualClassMatchScope: 'reference_other_cohort_or_term', otherTermObservations: [{ ay: 2025, sem: 1, grade: 3, inferredCohort: 2023 }] }
    ],
    versions: {
      '2023': {
        subs: [[0, 4, 16, 0], [1, 4, 16, 0]],
        neis: { verifiedPositions: [0], refHistoryByPos: { '1': [{ ay: 2026, sem: 1, grade: 2, inferredCohort: 2025 }] } }
      }
    }
  };
  const r25 = MatchEngine.resolveSubjectToken('물리학', sc, { cohortYear: '2025' });
  assert.strictEqual(r25.actualClassStatus, 'unverified');
  assert.strictEqual(r25.actualClassMatchScope, 'reference_other_cohort_or_term');
  assert.strictEqual(r25.otherTermObservations.length, 1);
  const r23p = MatchEngine.resolveSubjectToken('물리학', sc, { cohortYear: '2023' });
  assert.strictEqual(r23p.actualClassStatus, 'verified_opened');
  const r23c = MatchEngine.resolveSubjectToken('화학', sc, { cohortYear: '2023' });
  assert.strictEqual(r23c.actualClassStatus, 'unverified');
  assert.strictEqual(r23c.otherTermObservations.length, 1);
});

check('46_incomplete_source_evidence_or_partial_version_never_not_offered', () => {
  const scBadEv = {
    id: 'bad-ev', name: '불완전증거고', dataStatus: 'verified', cohortYear: '2025',
    coverageScope: {
      cohortConfirmed: true, coveredGrades: [1, 2, 3], coveredGroups: ['수학', '과학'], completeness: 'full',
      sourceCoverageEvidence: { hasSourceFile: true, allGradesHaveTerms: true, allCoreGroupsPresent: true, grade1CoreGroupsCount: 3, noTruncationFlag: false }
    },
    subjects: [{ name: '대수', gua: '수학', grades: [2], terms: ['2-1'] }]
  };
  const rEv = MatchEngine.resolveSubjectToken('기하', scBadEv, { cohortYear: '2025' });
  assert.strictEqual(rEv.offeringStatus, 'data_unavailable');
  assert.strictEqual(rEv.availabilityReason, 'insufficient_source_coverage_evidence');

  const scPartVer = {
    id: 'part-ver', name: '부분연도고', dataStatus: 'verified', cohortYear: '2025',
    coverageScope: { cohortConfirmed: true, coveredGrades: [1, 2, 3], coveredGroups: ['수학', '과학'], completeness: 'full' },
    subjects: [{ name: '대수', gua: '수학', grades: [2], terms: ['2-1'] }],
    versions: {
      '2024': { st: 'partial', subs: [{ name: '대수', gua: '수학', grades: [2], terms: ['2-1'] }] }
    }
  };
  const rPart = MatchEngine.resolveSubjectToken('기하', scPartVer, { cohortYear: '2024' });
  assert.strictEqual(rPart.offeringStatus, 'data_unavailable');
  assert.strictEqual(rPart.availabilityReason, 'cohort_version_partial');

  const rFb = MatchEngine.resolveSubjectToken('기하', scPartVer, { cohortYear: '2023' });
  assert.strictEqual(rFb.offeringStatus, 'data_unavailable');
  assert.strictEqual(rFb.availabilityReason, 'fallback_cohort_unverified');
});

check('47_count_check', () => {
  assert.ok(passed >= 46);
});

console.log(`OK — test_match_engine passed (${passed} cases)`);
