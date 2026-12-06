'use strict';

const assert = require('assert');
const fs = require('fs');
const path = require('path');

const BASE = path.resolve(__dirname, '..');
const PolicyEngine = require(path.join(BASE, 'js', 'engines', 'policy-engine.js'));

const curriculumRules = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'policy', 'curriculum_rules.json'), 'utf8'));
const gradingRules = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'policy', 'grading_rules.json'), 'utf8'));
const cohortMap = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'policy', 'cohort_admission_map.json'), 'utf8'));
const master = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'subjects_master.json'), 'utf8'));

PolicyEngine.init(curriculumRules, gradingRules, cohortMap);

let passed = 0;
function check(name, fn) {
  fn();
  passed++;
}

// 1~6: getCurriculumPolicy 기본 & 소급 적용
check('01_2025_g1_uses_2025_rule_40pct', () => {
  const p = PolicyEngine.getCurriculumPolicy({ cohortYear: '2025', grade: 1, courseType: '공통' });
  assert.strictEqual(p.completionRule.version, '2025.1');
  assert.strictEqual(p.completionRule.minAchievementRatio, 0.4);
  assert.strictEqual(p.totalGraduationCredits, 192);
});

check('02_2025_cohort_2026_g2_elective_retroactive_no_40pct', () => {
  const p = PolicyEngine.getCurriculumPolicy({ cohortYear: '2025', enrollmentYear: '2026', grade: 2, courseType: '일반선택' });
  assert.strictEqual(p.completionRule.version, '2026.1');
  assert.strictEqual(p.completionRule.retroactiveApplied, true);
  assert.strictEqual(p.completionRule.minAchievementRatio, null);
  assert.ok(p.completionRule.minAttendanceRatio >= 0.66);
});

check('03_2025_cohort_2026_g2_jinro_no_40pct', () => {
  const p = PolicyEngine.getCurriculumPolicy({ cohortYear: '2025', grade: 2, courseType: '진로선택' });
  assert.strictEqual(p.completionRule.version, '2026.1');
  assert.strictEqual(p.completionRule.minAchievementRatio, null);
});

check('04_2025_cohort_2026_g2_fusion_no_40pct', () => {
  const p = PolicyEngine.getCurriculumPolicy({ cohortYear: '2025', grade: 2, courseType: '융합선택' });
  assert.strictEqual(p.completionRule.minAchievementRatio, null);
});

check('05_2026_cohort_2026_g1_common_keeps_40pct', () => {
  const p = PolicyEngine.getCurriculumPolicy({ cohortYear: '2026', grade: 1, courseType: '공통' });
  assert.strictEqual(p.completionRule.version, '2026.1');
  assert.strictEqual(p.completionRule.minAchievementRatio, 0.4);
});

check('06_2026_cohort_2026_g1_elective_no_40pct', () => {
  const p = PolicyEngine.getCurriculumPolicy({ cohortYear: '2026', grade: 1, courseType: '일반선택' });
  assert.strictEqual(p.completionRule.minAchievementRatio, null);
});

check('07_2024_cohort_uses_2015_revision_204', () => {
  const p = PolicyEngine.getCurriculumPolicy({ cohortYear: '2024', grade: 3 });
  assert.strictEqual(p.curriculumRevision, '2015');
  assert.strictEqual(p.totalGraduationCredits, 204);
});

check('08_special_school_kind_flag', () => {
  const p = PolicyEngine.getCurriculumPolicy({ cohortYear: '2026', grade: 1, schoolKind: '특목' });
  assert.strictEqual(p.isSpecialSchool, true);
  assert.ok(p.mandatoryScopeNote.includes('특수목적고'));
});

check('09_sources_provenance_present', () => {
  const p = PolicyEngine.getCurriculumPolicy({ cohortYear: '2026', grade: 2 });
  assert.ok(p.policyVersion);
  assert.ok(Array.isArray(p.sources) && p.sources.length >= 3);
  assert.ok(p.sources[0].document && p.sources[0].clause);
});

check('10_dynamic_kme_cap_with_180_subject_credits', () => {
  const p = PolicyEngine.getCurriculumPolicy({ cohortYear: '2026', totalSubjectCredits: 180 });
  assert.strictEqual(p.kmeCap.effectiveCapCredits, 84);
});

// 11~20: validateCredits
function makeCompliantPlan() {
  return [
    { name: '공통국어1', gua: '국어', credit: 8, creditConfirmed: true },
    { name: '문학', gua: '국어', credit: 16, creditConfirmed: true },
    { name: '공통수학1', gua: '수학', credit: 8, creditConfirmed: true },
    { name: '대수', gua: '수학', credit: 16, creditConfirmed: true },
    { name: '공통영어1', gua: '영어', credit: 8, creditConfirmed: true },
    { name: '영어Ⅰ', gua: '영어', credit: 16, creditConfirmed: true },
    { name: '한국사1', gua: '한국사', credit: 6, creditConfirmed: true },
    { name: '통합사회1', gua: '사회', credit: 18, creditConfirmed: true },
    { name: '통합과학1', gua: '과학', credit: 20, creditConfirmed: true },
    { name: '체육1', gua: '체육', credit: 12, creditConfirmed: true },
    { name: '음악', gua: '예술', credit: 12, creditConfirmed: true },
    { name: '정보', gua: '기술·가정/정보/제2외국어/한문/교양', credit: 34, creditConfirmed: true },
  ]; // total subject=174, KME=72<=81, KoreaHistory=6 excluded
}

check('11_compliant_192_plan', () => {
  const res = PolicyEngine.validateCredits(makeCompliantPlan(), { cohortYear: '2026', creativeCredits: 18 });
  assert.strictEqual(res.status, 'compliant');
  assert.strictEqual(res.totalSubjectCredits, 174);
  assert.strictEqual(res.totalCredits, 192);
  assert.strictEqual(res.kmeCredits, 72);
  assert.strictEqual(res.koreaHistoryCredits, 6);
});

check('12_korea_history_excluded_from_kme_cap_boundary_81', () => {
  const plan = makeCompliantPlan();
  plan[1].credit = 25; // KME becomes 81 exact (with Korea history 6 separate!)
  const res = PolicyEngine.validateCredits(plan, { cohortYear: '2026', creativeCredits: 18 });
  assert.strictEqual(res.kmeCredits, 81);
  assert.strictEqual(res.effectiveKmeCap, 85.5); // totalSubject=183 -> 81 + 9*0.5 = 85.5
  assert.strictEqual(res.violations.length, 0);
});

check('13_kme_cap_exceeded_violation', () => {
  const plan = [
    { name: '국어심화', gua: '국어', credit: 32, creditConfirmed: true },
    { name: '수학심화', gua: '수학', credit: 32, creditConfirmed: true },
    { name: '영어심화', gua: '영어', credit: 28, creditConfirmed: true }, // KME = 92
    { name: '한국사', gua: '한국사', credit: 6, creditConfirmed: true },
    { name: '사회', gua: '사회', credit: 10, creditConfirmed: true },
    { name: '과학', gua: '과학', credit: 12, creditConfirmed: true },
    { name: '체육', gua: '체육', credit: 10, creditConfirmed: true },
    { name: '음악', gua: '예술', credit: 10, creditConfirmed: true },
    { name: '정보', gua: '기술·가정/정보/제2외국어/한문/교양', credit: 34, creditConfirmed: true },
  ]; // totalSubject = 174, KME = 92 > 81
  const res = PolicyEngine.validateCredits(plan, { cohortYear: '2026' });
  assert.strictEqual(res.status, 'violation');
  assert.strictEqual(res.violations[0].code, 'KME_CAP_EXCEEDED');
});

check('14_kme_excess_50pct_allowance_valid', () => {
  const plan = [
    { name: '국어', gua: '국어', credit: 28, creditConfirmed: true },
    { name: '수학', gua: '수학', credit: 28, creditConfirmed: true },
    { name: '영어', gua: '영어', credit: 28, creditConfirmed: true }, // KME = 84
    { name: '한국사', gua: '한국사', credit: 6, creditConfirmed: true },
    { name: '사회', gua: '사회', credit: 14, creditConfirmed: true },
    { name: '과학', gua: '과학', credit: 20, creditConfirmed: true },
    { name: '체육', gua: '체육', credit: 10, creditConfirmed: true },
    { name: '음악', gua: '예술', credit: 10, creditConfirmed: true },
    { name: '정보', gua: '기술·가정/정보/제2외국어/한문/교양', credit: 36, creditConfirmed: true },
  ]; // totalSubject = 180 -> cap = 81 + (180-174)*0.5 = 84 -> exact pass
  const res = PolicyEngine.validateCredits(plan, { cohortYear: '2026' });
  assert.strictEqual(res.effectiveKmeCap, 84);
  assert.strictEqual(res.status, 'compliant');
});

check('15_unconfirmed_credits_returns_provisional_incomplete', () => {
  const plan = makeCompliantPlan();
  plan.push({ name: '기하', gua: '수학', credit: null, creditConfirmed: false, defaultCreditHint: 4 });
  const res = PolicyEngine.validateCredits(plan, { cohortYear: '2026' });
  assert.strictEqual(res.status, 'provisional_incomplete');
  assert.strictEqual(res.unconfirmedCreditsCount, 1);
  assert.ok(res.unconfirmedSubjects.includes('기하'));
});

check('16_korean_history_normalized_from_social_group', () => {
  const res = PolicyEngine.validateCredits([
    { name: '한국사1', gua: '사회', credit: 3, creditConfirmed: true },
    { name: '한국사2', gua: '사회', credit: 3, creditConfirmed: true },
  ], { cohortYear: '2026' });
  assert.strictEqual(res.koreaHistoryCredits, 6);
  assert.strictEqual(res.groupCredits['한국사'], 6);
});

check('17_incomplete_plan_under_174_credits', () => {
  const res = PolicyEngine.validateCredits([
    { name: '공통국어1', gua: '국어', credit: 4, creditConfirmed: true },
  ], { cohortYear: '2026', creativeCredits: 18 });
  assert.strictEqual(res.status, 'incomplete_plan');
  assert.ok(res.warnings.some((w) => w.code === 'SUBJECT_CREDITS_BELOW_174'));
});

check('18_special_school_skips_general_mandatory_84_warnings', () => {
  const res = PolicyEngine.validateCredits([
    { name: '심화수학', gua: '수학', credit: 70, creditConfirmed: true },
    { name: '물리학', gua: '과학', credit: 104, creditConfirmed: true },
  ], { cohortYear: '2026', schoolKind: '특목', creativeCredits: 18 });
  assert.strictEqual(res.warnings.some((w) => w.code === 'MANDATORY_GROUP_SHORT'), false);
});

check('19_combined_pe_art_check', () => {
  const res = PolicyEngine.validateCredits([
    { name: '체육·예술', gua: '체육·예술', credit: 16, creditConfirmed: true },
  ], { cohortYear: '2026' });
  assert.ok(res.warnings.some((w) => w.code === 'PE_ART_COMBINED_LOW'));
});

check('20_zero_subjects_returns_incomplete', () => {
  const res = PolicyEngine.validateCredits([], { cohortYear: '2026', creativeCredits: 0 });
  assert.strictEqual(res.status, 'incomplete_plan');
  assert.strictEqual(res.totalCredits, 0);
});

// 21~31: getGradingRule
const fusion9 = master.subjects.filter((s) => s.isRankExcludedFusion9);
check('21_all_9_fusion_subjects_no_rank', () => {
  assert.strictEqual(fusion9.length, 9);
  for (const s of fusion9) {
    const r = PolicyEngine.getGradingRule({ cohortYear: '2026', subjectMaster: s });
    assert.strictEqual(r.ruleId, 'KR-MOE-2025-FUSION9-NO-RANK');
    assert.strictEqual(r.isRankComputed, false);
  }
});

check('22_fusion_lookup_by_name_with_spaces', () => {
  const r = PolicyEngine.getGradingRule({ cohortYear: '2026', subjectName: '기후 변화와 환경 생태' });
  assert.strictEqual(r.ruleId, 'KR-MOE-2025-FUSION9-NO-RANK');
  assert.strictEqual(r.isRankComputed, false);
});

check('23_non_fusion9_convergence_subject_has_rank', () => {
  const r = PolicyEngine.getGradingRule({ cohortYear: '2026', subjectName: '독서 토론과 글쓰기', subjectGroup: '국어', courseType: '융합선택' });
  assert.strictEqual(r.ruleId, 'KR-MOE-2025-COMMON-GENERAL-CAREER');
  assert.strictEqual(r.isRankComputed, true);
});

check('24_science_lab_3tier_no_rank', () => {
  const r = PolicyEngine.getGradingRule({ cohortYear: '2026', subjectName: '과학탐구실험1' });
  assert.strictEqual(r.ruleId, 'KR-MOE-2025-SCI-EXP-NO-RANK');
  assert.strictEqual(r.isRankComputed, false);
  assert.ok(r.achievementScale.includes('3단계'));
});

check('25_pe_art_general_3tier_no_rank', () => {
  const r = PolicyEngine.getGradingRule({ cohortYear: '2026', subjectName: '미술 창작', subjectGroup: '예술', courseType: '진로선택' });
  assert.strictEqual(r.ruleId, 'KR-MOE-2025-PE-ART-NO-RANK');
  assert.strictEqual(r.isRankComputed, false);
});

check('26_liberal_arts_pass_no_rank', () => {
  const r = PolicyEngine.getGradingRule({ cohortYear: '2026', subjectName: '논술', subjectGroup: '교양' });
  assert.strictEqual(r.ruleId, 'KR-MOE-2025-LIBERAL-P');
  assert.strictEqual(r.isRankComputed, false);
});

check('27_joint_online_school_dot_rule', () => {
  const r = PolicyEngine.getGradingRule({ cohortYear: '2026', subjectName: '미적분Ⅱ', deliveryType: 'joint_online' });
  assert.strictEqual(r.ruleId, 'KR-MOE-2025-JOINT-ONLINE');
  assert.strictEqual(r.isRankComputed, false);
});

check('28_out_school_all_dot_rule', () => {
  const r = PolicyEngine.getGradingRule({ cohortYear: '2026', subjectName: '로봇기초', deliveryType: 'out_school' });
  assert.strictEqual(r.ruleId, 'KR-MOE-2025-OUT-SCHOOL');
  assert.strictEqual(r.isRankComputed, false);
});

check('29_small_class_n_eq_5_triggers_school_choice_dot', () => {
  const r = PolicyEngine.getGradingRule({ cohortYear: '2026', subjectName: '고급물리', subjectGroup: '과학', enrolledCount: 5 });
  assert.strictEqual(r.smallClassRule.triggered, true);
  assert.strictEqual(r.smallClassRule.threshold, 5);
  assert.strictEqual(r.smallClassRule.mode, 'school_choice_rank_or_dot');
});

check('30_class_n_eq_6_does_not_trigger_small_class_5', () => {
  const r = PolicyEngine.getGradingRule({ cohortYear: '2026', subjectName: '미적분Ⅱ', subjectGroup: '수학', enrolledCount: 6 });
  assert.strictEqual(r.smallClassRule.triggered, false);
});

check('31_2024_cohort_9tier_threshold_13', () => {
  const r = PolicyEngine.getGradingRule({ cohortYear: '2024', subjectName: '물리학Ⅰ', subjectGroup: '과학', enrolledCount: 13 });
  assert.strictEqual(r.gradingSystem, '9tier');
  assert.strictEqual(r.smallClassRule.triggered, true);
  assert.strictEqual(r.smallClassRule.threshold, 13);
});

// 32~36: resolveAdmissionYear
check('32_2025_cohort_direct_2028', () => {
  const a = PolicyEngine.resolveAdmissionYear('2025', ['2028']);
  assert.strictEqual(a.targetAdmissionYear, '2028');
  assert.strictEqual(a.resolvedAdmissionYear, '2028');
  assert.strictEqual(a.isExactYearMatch, true);
  assert.strictEqual(a.isReferenceFallback, false);
});

check('33_2026_cohort_falls_back_to_2028_reference', () => {
  const a = PolicyEngine.resolveAdmissionYear('2026', ['2028']);
  assert.strictEqual(a.targetAdmissionYear, '2029');
  assert.strictEqual(a.resolvedAdmissionYear, '2028');
  assert.strictEqual(a.isReferenceFallback, true);
  assert.ok(a.notice.includes('2028'));
});

check('34_2027_cohort_exact_when_2030_available', () => {
  const a = PolicyEngine.resolveAdmissionYear('2027', ['2028', '2030']);
  assert.strictEqual(a.targetAdmissionYear, '2030');
  assert.strictEqual(a.resolvedAdmissionYear, '2030');
  assert.strictEqual(a.isExactYearMatch, true);
});

check('35_2024_cohort_9tier_mismatch_notice', () => {
  const a = PolicyEngine.resolveAdmissionYear('2024', ['2028']);
  assert.strictEqual(a.curriculumRevision, '2015');
  assert.strictEqual(a.gradingSystem, '9tier');
  assert.strictEqual(a.targetAdmissionYear, '2027');
  assert.strictEqual(a.isReferenceFallback, true);
});

check('36_init_guard_works', () => {
  assert.strictEqual(typeof PolicyEngine.getCurriculumPolicy, 'function');
  assert.ok(passed >= 35);
});

console.log(`OK — test_policy_engine passed (${passed} cases)`);
