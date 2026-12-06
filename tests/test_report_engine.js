'use strict';

const assert = require('assert');
const fs = require('fs');
const path = require('path');

const BASE = path.resolve(__dirname, '..');
const PolicyEngine = require(path.join(BASE, 'js', 'engines', 'policy-engine.js'));
const MatchEngine = require(path.join(BASE, 'js', 'engines', 'match-engine.js'));
const ConstraintEngine = require(path.join(BASE, 'js', 'engines', 'constraint-engine.js'));
const RemediationEngine = require(path.join(BASE, 'js', 'engines', 'remediation-engine.js'));
const ReportEngine = require(path.join(BASE, 'js', 'engines', 'report-engine.js'));

const curriculumRules = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'policy', 'curriculum_rules.json'), 'utf8'));
const gradingRules = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'policy', 'grading_rules.json'), 'utf8'));
const cohortMap = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'policy', 'cohort_admission_map.json'), 'utf8'));
const master = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'subjects_master.json'), 'utf8'));
const unisDoc = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'universities.json'), 'utf8'));
const remediationData = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'remediation.json'), 'utf8'));
const seoul = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'schools', 'seoul.json'), 'utf8'));

PolicyEngine.init(curriculumRules, gradingRules, cohortMap);
MatchEngine.init({ subjectsMaster: master, policyEngine: PolicyEngine });
ConstraintEngine.init({ subjectsMaster: master, policyEngine: PolicyEngine });
RemediationEngine.init(remediationData, PolicyEngine);

const joongdong = seoul.schools.find((s) => s.name === '중동고등학교');
const snu = unisDoc.universities.find((u) => u.name === '서울대학교');
const snuMed = snu.units.find((un) => un.unit.includes('의예'));

let passed = 0;
function check(name, fn) { fn(); passed++; }

function buildSampleCtx(over = {}) {
  const anal = MatchEngine.analyzeSingle(joongdong, snu, snuMed, { cohortYear: '2026' });
  const feas = ConstraintEngine.analyzeFeasibility(joongdong, { required: snuMed.coreSubjects, recommended: snuMed.recSubjects });
  const planVal = ConstraintEngine.validatePlan(joongdong, { '2-1': ['미적분Ⅰ'] }, { cohortYear: '2026' });
  const rem = RemediationEngine.analyzeGaps({ region: joongdong.area, missingSubjects: ['세포와 물질대사'], cohortYear: '2026' });
  return Object.assign({
    scenarioTitle: '중동고 2026 입학생 진학 설계',
    school: joongdong,
    targets: [{ uni: snu, unit: snuMed }],
    matchAnalyses: [anal],
    feasibility: feas,
    planValidation: planVal,
    remediationGuide: rem,
    policySummary: { policyVersion: '2026.2' },
    cohortYear: '2026',
    memoText: '학생 희망 분야: 의생명/바이오 (로컬 상담 메모)'
  }, over);
}

check('01_buildReportModel_offline_non_llm_mode', () => {
  const m = ReportEngine.buildReportModel(buildSampleCtx());
  assert.strictEqual(m.mode, 'offline_deterministic_non_llm');
  assert.strictEqual(m.school.name, '중동고등학교');
});

check('02_versions_include_school_uni_policy', () => {
  const m = ReportEngine.buildReportModel(buildSampleCtx());
  assert.ok(m.versions.schoolCurriculumVersion.includes('2025'));
  assert.ok(m.versions.universityAdmissionVersion.includes('2028'));
  assert.strictEqual(m.versions.policyVersion, '2026.2');
});

check('03_sources_include_provenance_links', () => {
  const m = ReportEngine.buildReportModel(buildSampleCtx());
  assert.ok(m.sources.length >= 2);
  assert.ok(m.sources.some((s) => s.kind.includes('대학')));
});

check('04_unverified_section_captures_reference_year_and_neis_status', () => {
  const m = ReportEngine.buildReportModel(buildSampleCtx());
  assert.ok(m.unverifiedItems.some((u) => u.includes('참고 기준')));
  assert.ok(m.unverifiedItems.some((u) => u.includes('NEIS')));
});

check('05_unverified_section_captures_partial_school_warning', () => {
  const partialSc = seoul.schools.find((s) => s.dataStatus === 'partial');
  const anal = MatchEngine.analyzeSingle(partialSc, snu, snuMed, { cohortYear: '2025' });
  const m = ReportEngine.buildReportModel(buildSampleCtx({ school: partialSc, matchAnalyses: [anal], memoText: '' }));
  assert.ok(m.unverifiedItems.some((u) => u.includes('partial')));
});

check('06_toMarkdown_generates_structured_sections', () => {
  const m = ReportEngine.buildReportModel(buildSampleCtx());
  const md = ReportEngine.toMarkdown(m);
  ['## 1.', '## 2.', '## 3.', '## 4.', '## 5.', '## 6.', '## 7.', '## 8.'].forEach((h) => assert.ok(md.includes(h)));
  assert.ok(md.includes('중동고등학교'));
});

check('07_toPlainText_strips_markdown_markers', () => {
  const m = ReportEngine.buildReportModel(buildSampleCtx());
  const txt = ReportEngine.toPlainText(m);
  assert.strictEqual(txt.includes('## '), false);
  assert.strictEqual(txt.includes('**'), false);
  assert.ok(txt.includes('중동고등학교'));
});

check('08_toPrintableHtml_escapes_html_injection', () => {
  const m = ReportEngine.buildReportModel(buildSampleCtx({ memoText: '<script>alert(1)</script> 안전 메모' }));
  const html = ReportEngine.toPrintableHtml(m);
  assert.strictEqual(html.includes('<script>'), false);
  assert.ok(html.includes('&lt;script&gt;'));
});

check('09_buildShareablePayload_excludes_memo_and_keys', () => {
  const payload = ReportEngine.buildShareablePayload(buildSampleCtx({
    memoText: 'PRIVATE_COUNSELOR_MEMO_123',
    freeText: 'SECRET_FREE_TEXT',
    apiKey: 'sk-secret',
    llmKey: 'gm-secret',
    semesterPlan: { '2-1': ['대수'] }
  }));
  const str = JSON.stringify(payload);
  assert.strictEqual(str.includes('PRIVATE_COUNSELOR_MEMO_123'), false);
  assert.strictEqual(str.includes('SECRET_FREE_TEXT'), false);
  assert.strictEqual(str.includes('sk-secret'), false);
  assert.strictEqual(str.includes('gm-secret'), false);
  assert.strictEqual(payload.s, joongdong.id);
  assert.strictEqual(payload.u[0].unitId, snuMed.unitId);
});

check('10_assertNoForbiddenTerms_detects_all_banned_words', () => {
  for (const w of ['합격 예측', '당락', '추천', '적합', '우수', '유리', '불리']) {
    assert.throws(() => ReportEngine.assertNoForbiddenTerms(`이 과목은 ${w}입니다.`), /Forbidden terms/);
  }
});

check('11_generated_reports_have_zero_forbidden_terms', () => {
  const m = ReportEngine.buildReportModel(buildSampleCtx({ memoText: '2학년 1학기 이수 후기 확인' }));
  assert.ok(ReportEngine.assertNoForbiddenTerms(ReportEngine.toMarkdown(m)));
  assert.ok(ReportEngine.assertNoForbiddenTerms(ReportEngine.toPlainText(m)));
  assert.ok(ReportEngine.assertNoForbiddenTerms(ReportEngine.toPrintableHtml(m)));
});

check('12_empty_context_safe', () => {
  const m = ReportEngine.buildReportModel({});
  const md = ReportEngine.toMarkdown(m);
  assert.ok(md.includes('미선택'));
});

check('13_multiple_targets_all_rendered', () => {
  const snuCs = snu.units.find((un) => un.unit.includes('컴퓨터'));
  const a1 = MatchEngine.analyzeSingle(joongdong, snu, snuMed);
  const a2 = MatchEngine.analyzeSingle(joongdong, snu, snuCs);
  const m = ReportEngine.buildReportModel(buildSampleCtx({ targets: [{ uni: snu, unit: snuMed }, { uni: snu, unit: snuCs }], matchAnalyses: [a1, a2] }));
  const md = ReportEngine.toMarkdown(m);
  assert.ok(md.includes(snuMed.unit) && md.includes(snuCs.unit));
});

check('14_no_memo_omits_section_8', () => {
  const m = ReportEngine.buildReportModel(buildSampleCtx({ memoText: '' }));
  const md = ReportEngine.toMarkdown(m);
  assert.strictEqual(md.includes('## 8.'), false);
});

check('15_remediation_null_safe', () => {
  const m = ReportEngine.buildReportModel(buildSampleCtx({ remediationGuide: null }));
  const md = ReportEngine.toMarkdown(m);
  assert.strictEqual(md.includes('## 5.'), false);
});

check('16_feasibility_null_safe', () => {
  const m = ReportEngine.buildReportModel(buildSampleCtx({ feasibility: null }));
  const md = ReportEngine.toMarkdown(m);
  assert.strictEqual(md.includes('## 3.'), false);
});

check('17_planValidation_null_safe', () => {
  const m = ReportEngine.buildReportModel(buildSampleCtx({ planValidation: null }));
  const md = ReportEngine.toMarkdown(m);
  assert.strictEqual(md.includes('## 4.'), false);
});

check('18_html_no_memo_omits_memo_section', () => {
  const m = ReportEngine.buildReportModel(buildSampleCtx({ memoText: '' }));
  const html = ReportEngine.toPrintableHtml(m);
  assert.strictEqual(html.includes('report-memo'), false);
});

check('19_unconfirmed_credits_logged_in_unverified_items', () => {
  const pv = ConstraintEngine.validatePlan(joongdong, { '2-1': [{ name: '기하', credit: null, creditConfirmed: false, defaultCreditHint: 4 }] });
  const m = ReportEngine.buildReportModel(buildSampleCtx({ planValidation: pv }));
  assert.ok(m.unverifiedItems.some((u) => u.includes('학점 정보 미확인')));
});

check('20_shareable_payload_with_empty_targets', () => {
  const p = ReportEngine.buildShareablePayload({});
  assert.strictEqual(p.v, 2);
  assert.deepStrictEqual(p.u, []);
});

check('21_school_needs_manual_logged_unverified', () => {
  const manSc = seoul.schools.find((s) => s.dataStatus === 'needs_manual');
  const anal = MatchEngine.analyzeSingle(manSc, snu, snuMed);
  const m = ReportEngine.buildReportModel(buildSampleCtx({ school: manSc, matchAnalyses: [anal] }));
  assert.ok(m.unverifiedItems.some((u) => u.includes('needs_manual')));
});

check('22_markdown_contains_generated_date', () => {
  const m = ReportEngine.buildReportModel(buildSampleCtx({ generatedAt: '2026-12-06' }));
  assert.ok(ReportEngine.toMarkdown(m).includes('2026-12-06'));
});

check('23_html_escapes_title', () => {
  const m = ReportEngine.buildReportModel(buildSampleCtx({ scenarioTitle: 'A & B <보고서>' }));
  assert.ok(ReportEngine.toPrintableHtml(m).includes('A &amp; B &lt;보고서&gt;'));
});

check('24_forbidden_word_in_memo_is_caught', () => {
  const m = ReportEngine.buildReportModel(buildSampleCtx({ memoText: '이 학교가 훨씬 유리함' }));
  assert.throws(() => ReportEngine.toMarkdown(m), /Forbidden terms/);
});

check('25_beta_notice_and_reference_date_included', () => {
  const m = ReportEngine.buildReportModel(buildSampleCtx());
  assert.strictEqual(m.serviceVersion, 'V2.0 Beta');
  assert.strictEqual(m.dataReferenceDate, '2026-12-06');
  assert.ok(m.betaNotice.includes('원문'));
  assert.ok(ReportEngine.toMarkdown(m).includes('V2.0 Beta'));
  assert.ok(ReportEngine.toPrintableHtml(m).includes('V2.0 Beta'));
});

check('26_count_check', () => {
  assert.ok(passed >= 25);
});

console.log(`OK — test_report_engine passed (${passed} cases)`);
