'use strict';

const assert = require('assert');
const fs = require('fs');
const path = require('path');

const BASE = path.resolve(__dirname, '..');
const PolicyEngine = require(path.join(BASE, 'js', 'engines', 'policy-engine.js'));
const RemediationEngine = require(path.join(BASE, 'js', 'engines', 'remediation-engine.js'));

const curriculumRules = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'policy', 'curriculum_rules.json'), 'utf8'));
const gradingRules = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'policy', 'grading_rules.json'), 'utf8'));
const cohortMap = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'policy', 'cohort_admission_map.json'), 'utf8'));
const remediationData = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'remediation.json'), 'utf8'));
const schoolsIndex = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'schools_index.json'), 'utf8'));

PolicyEngine.init(curriculumRules, gradingRules, cohortMap);
RemediationEngine.init(remediationData, PolicyEngine);

let passed = 0;
function check(name, fn) { fn(); passed++; }

const ALL_16_AREAS = [...new Set(schoolsIndex.schools.map((s) => s.area))];

check('01_covers_all_16_areas_from_schools_index', () => {
  assert.strictEqual(ALL_16_AREAS.length, 16);
  for (const area of ALL_16_AREAS) {
    const g = RemediationEngine.getRegionGuide(area, '2026');
    assert.ok(g.regionLinks.length > 0 || g.regionalInstitutions.length > 0, `no links for ${area}`);
  }
});

check('02_seoul_includes_detailed_institutions_and_links', () => {
  const g = RemediationEngine.getRegionGuide('서울', '2026');
  assert.strictEqual(g.regionalInstitutions.length, 3);
  assert.ok(g.regionLinks.length >= 2);
});

check('03_gyeonggi_includes_ieumon_and_cocurrent', () => {
  const g = RemediationEngine.getRegionGuide('경기', '2026');
  assert.strictEqual(g.regionalInstitutions.length, 2);
  assert.ok(g.regionLinks.some((l) => l.name.includes('경기이음온학교')));
});

check('04_gangwon_covered_with_valid_links', () => {
  const g = RemediationEngine.getRegionGuide('강원', '2026');
  assert.ok(g.regionLinks.some((l) => l.url.includes('hscredit.gwe.go.kr')));
});

check('05_jeonnam_gwangju_combined_resolves_both_links', () => {
  const g = RemediationEngine.getRegionGuide('전남광주', '2026');
  assert.ok(g.regionLinks.some((l) => l.name.includes('전남')));
  assert.ok(g.regionLinks.some((l) => l.name.includes('광주')));
});

check('06_area_aliases_resolve_cleanly', () => {
  assert.strictEqual(RemediationEngine.normalizeArea('서울특별시'), '서울');
  assert.strictEqual(RemediationEngine.normalizeArea('강원특별자치도'), '강원');
  assert.strictEqual(RemediationEngine.normalizeArea('전북특별자치도'), '전북');
});

check('07_grading_notices_include_dot_rule', () => {
  const g = RemediationEngine.getRegionGuide('부산', '2026');
  assert.strictEqual(g.gradingNotices.jointOnline.ruleId, 'KR-MOE-2025-JOINT-ONLINE');
  assert.ok(g.gradingNotices.jointOnline.rankGrade.includes('ㆍ'));
  assert.strictEqual(g.gradingNotices.outSchool.ruleId, 'KR-MOE-2025-OUT-SCHOOL');
});

check('08_analyzeGaps_maps_missing_and_constrained_subjects', () => {
  const res = RemediationEngine.analyzeGaps({
    region: '대구',
    missingSubjects: ['미적분Ⅱ'],
    constrainedSubjects: ['기하'],
    cohortYear: '2026'
  });
  assert.strictEqual(res.totalGapSubjects, 2);
  assert.strictEqual(res.items[0].gapType, 'not_offered_confirmed');
  assert.strictEqual(res.items[1].gapType, 'conditional_conflict');
  assert.ok(res.items[0].primaryPaths.length >= 1);
});

check('09_analyzeGaps_preserves_data_unavailable_gapType', () => {
  const res = RemediationEngine.analyzeGaps({
    region: '제주',
    missingSubjects: [{ name: '역학과 에너지', gapType: 'data_unavailable' }]
  });
  assert.strictEqual(res.items[0].subjectName, '역학과 에너지');
  assert.strictEqual(res.items[0].gapType, 'data_unavailable');
});

check('10_output_contains_zero_html_tags', () => {
  const res = RemediationEngine.analyzeGaps({ region: '서울', missingSubjects: ['기하'] });
  const dumped = JSON.stringify(res);
  assert.strictEqual(/<\/?(div|span|a|p|table|tr|td|ul|li|script)\b/i.test(dumped), false);
});

check('11_all_16_regions_have_verified_http_or_https_urls', () => {
  for (const area of ALL_16_AREAS) {
    const g = RemediationEngine.getRegionGuide(area);
    for (const l of g.regionLinks) {
      assert.ok(l.url.startsWith('http://') || l.url.startsWith('https://'), `bad url in ${area}: ${l.url}`);
    }
  }
});

check('12_national_portals_present', () => {
  const g = RemediationEngine.getRegionGuide('울산');
  assert.strictEqual(g.nationalPortals.length, 3);
  assert.ok(g.nationalPortals.some((p) => p.url.includes('hscredit.kr')));
});

check('13_nationwide_lookup_when_region_omitted', () => {
  const g = RemediationEngine.getRegionGuide('');
  assert.strictEqual(g.region, '전국');
  assert.ok(g.regionLinks.length > 20);
});

check('14_zero_forbidden_terms_in_remediation_output', () => {
  const res = RemediationEngine.analyzeGaps({ region: '인천', missingSubjects: ['화학 반응의 세계'] });
  const txt = JSON.stringify(res);
  ['추천', '합격 예측', '당락', '유리', '불리'].forEach((w) => assert.strictEqual(txt.includes(w), false));
});

check('15_disclaimer_always_present', () => {
  const g = RemediationEngine.getRegionGuide('충북');
  assert.ok(g.disclaimer.includes('소속 학교 승인'));
});

check('16_gwangju_and_jeonnam_individual_keys_work', () => {
  assert.ok(RemediationEngine.getRegionGuide('광주').regionLinks.length >= 1);
  assert.ok(RemediationEngine.getRegionGuide('전남').regionLinks.length >= 1);
});

check('17_sejong_and_daejeon_and_ulsan_work', () => {
  for (const r of ['세종', '대전', '울산', '충남', '전북', '경북', '경남']) {
    assert.ok(RemediationEngine.getRegionGuide(r).regionLinks.length >= 1, r);
  }
});

check('18_empty_gaps_returns_zero_items_with_guide', () => {
  const res = RemediationEngine.analyzeGaps({ region: '서울', missingSubjects: [] });
  assert.strictEqual(res.totalGapSubjects, 0);
  assert.ok(res.guide.regionalInstitutions.length > 0);
});

check('19_common_rules_populated', () => {
  const g = RemediationEngine.getRegionGuide('경기');
  assert.ok(g.commonRules.length >= 4);
});

check('20_count_check', () => {
  assert.ok(passed >= 19);
});

console.log(`OK — test_remediation_engine passed (${passed} cases)`);
