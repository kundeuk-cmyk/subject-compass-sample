'use strict';

const assert = require('assert');
const fs = require('fs');
const path = require('path');

const BASE = path.resolve(__dirname, '..');
const GradeEngine = require(path.join(BASE, 'js', 'engines', 'grade-engine.js'));
const gradingRules = JSON.parse(fs.readFileSync(path.join(BASE, 'data', 'policy', 'grading_rules.json'), 'utf8'));

GradeEngine.init(gradingRules);

let passed = 0;
function check(name, fn) { fn(); passed++; }

check('01_5tier_100_students_exact_boundaries', () => {
  const r = GradeEngine.calculateBoundaries(100, '5tier');
  assert.strictEqual(r.boundaries.length, 5);
  assert.deepStrictEqual(r.boundaries.map((b) => b.cumCount), [10, 34, 66, 90, 100]);
  assert.deepStrictEqual(r.boundaries.map((b) => b.tierCount), [10, 24, 32, 24, 10]);
  assert.strictEqual(r.smallClassRule.triggered, false);
});

check('02_5tier_300_students_boundaries', () => {
  const r = GradeEngine.calculateBoundaries(300, '5tier');
  assert.deepStrictEqual(r.boundaries.map((b) => b.cumCount), [30, 102, 198, 270, 300]);
});

check('03_5tier_25_students_rounding_boundaries', () => {
  const r = GradeEngine.calculateBoundaries(25, '5tier');
  // 2.5->3, 8.5->9, 16.5->17, 22.5->23, 25
  assert.deepStrictEqual(r.boundaries.map((b) => b.cumCount), [3, 9, 17, 23, 25]);
});

check('04_5tier_small_class_n5_triggers_school_choice_rule', () => {
  const r = GradeEngine.calculateBoundaries(5, '5tier');
  assert.strictEqual(r.smallClassRule.triggered, true);
  assert.strictEqual(r.smallClassRule.threshold, 5);
  assert.strictEqual(r.smallClassRule.mode, 'school_choice_rank_or_dot');
});

check('05_5tier_n6_does_not_trigger_small_class_rule', () => {
  const r = GradeEngine.calculateBoundaries(6, '5tier');
  assert.strictEqual(r.smallClassRule.triggered, false);
});

check('06_5tier_n1_all_students_assigned', () => {
  const r = GradeEngine.calculateBoundaries(1, '5tier');
  assert.strictEqual(r.boundaries.reduce((a, b) => a + b.tierCount, 0), 1);
  assert.strictEqual(r.smallClassRule.triggered, true);
});

check('07_9tier_100_students_exact_boundaries', () => {
  const r = GradeEngine.calculateBoundaries(100, '9tier');
  assert.strictEqual(r.boundaries.length, 9);
  assert.deepStrictEqual(r.boundaries.map((b) => b.cumCount), [4, 11, 23, 40, 60, 77, 89, 96, 100]);
});

check('08_9tier_n13_triggers_small_class_rule', () => {
  const r = GradeEngine.calculateBoundaries(13, '9tier');
  assert.strictEqual(r.smallClassRule.triggered, true);
  assert.strictEqual(r.smallClassRule.threshold, 13);
});

check('09_9tier_n14_does_not_trigger_small_class_rule', () => {
  const r = GradeEngine.calculateBoundaries(14, '9tier');
  assert.strictEqual(r.smallClassRule.triggered, false);
});

check('10_evaluateRank_exact_10th_of_100_is_tier1', () => {
  const e = GradeEngine.evaluateRank({ enrolledCount: 100, rank: 10, ties: 1, systemKey: '5tier' });
  assert.strictEqual(e.assignedTier, 1);
  assert.strictEqual(e.midRank, 10);
});

check('11_evaluateRank_11th_of_100_is_tier2', () => {
  const e = GradeEngine.evaluateRank({ enrolledCount: 100, rank: 11, ties: 1, systemKey: '5tier' });
  assert.strictEqual(e.assignedTier, 2);
});

check('12_evaluateRank_ties_midrank_formula', () => {
  // 10등 동석차 4명 -> 중간석차 = 10 + (4-1)/2 = 11.5 (>10) -> 2등급
  const e = GradeEngine.evaluateRank({ enrolledCount: 100, rank: 10, ties: 4, systemKey: '5tier' });
  assert.strictEqual(e.midRank, 11.5);
  assert.strictEqual(e.assignedTier, 2);
});

check('13_evaluateRank_ties_within_cutoff_stays_tier1', () => {
  // 9등 동석차 3명 -> 중간석차 = 9 + 1 = 10.0 (<=10) -> 1등급
  const e = GradeEngine.evaluateRank({ enrolledCount: 100, rank: 9, ties: 3, systemKey: '5tier' });
  assert.strictEqual(e.midRank, 10);
  assert.strictEqual(e.assignedTier, 1);
});

check('14_evaluateRank_by_percentile', () => {
  const e = GradeEngine.evaluateRank({ enrolledCount: 200, percentile: 20, ties: 1, systemKey: '5tier' });
  assert.strictEqual(e.inputRank, 40);
  assert.strictEqual(e.assignedTier, 2);
});

check('15_evaluateRank_n5_mentions_school_choice_dot', () => {
  const e = GradeEngine.evaluateRank({ enrolledCount: 5, rank: 1, ties: 1, systemKey: '5tier' });
  assert.ok(e.displayValue.includes('ㆍ'));
});

check('16_comparePools_3_schools_quantitative_only', () => {
  const c = GradeEngine.comparePools({
    pools: [
      { label: '소규모 A고', enrolledCount: 5 },
      { label: '중규모 B고', enrolledCount: 120 },
      { label: '대규모 C고', enrolledCount: 300 }
    ],
    percentile: 10,
    systemKey: '5tier'
  });
  assert.strictEqual(c.comparisons.length, 3);
  assert.strictEqual(c.comparisons[0].smallClassTriggered, true);
  assert.strictEqual(c.comparisons[1].tier1Cutoff, 12);
  assert.strictEqual(c.comparisons[2].tier1Cutoff, 30);
  const s = JSON.stringify(c);
  ['유리', '불리', '추천', '적합', '우수'].forEach((w) => assert.strictEqual(s.includes(w), false));
});

check('17_comparePools_numeric_array', () => {
  const c = GradeEngine.comparePools({ pools: [50, 200], rank: 8, systemKey: '5tier' });
  assert.strictEqual(c.comparisons.length, 2);
  assert.strictEqual(c.comparisons[0].assignedTier, 2); // 50명의 8등 -> 2등급(6~17)
  assert.strictEqual(c.comparisons[1].assignedTier, 1); // 200명의 8등 -> 1등급(1~20)
});

check('18_ties_clamped_at_enrolledCount', () => {
  const e = GradeEngine.evaluateRank({ enrolledCount: 10, rank: 9, ties: 10 });
  assert.strictEqual(e.ties, 2);
});

check('19_rank_clamped_between_1_and_n', () => {
  const e = GradeEngine.evaluateRank({ enrolledCount: 20, rank: 99 });
  assert.strictEqual(e.inputRank, 20);
  assert.strictEqual(e.assignedTier, 5);
});

check('20_zero_enrolled_safe_clamp_to_1', () => {
  const r = GradeEngine.calculateBoundaries(0, '5tier');
  assert.strictEqual(r.enrolledCount, 1);
});

check('21_sources_attached_from_policy_json', () => {
  const r = GradeEngine.calculateBoundaries(100, '5tier');
  assert.ok(r.sources.length >= 1 && r.sources[0].clause);
});

check('22_9tier_last_tier_cumulative_matches_n', () => {
  for (const n of [14, 37, 111, 250]) {
    const r = GradeEngine.calculateBoundaries(n, '9tier');
    assert.strictEqual(r.boundaries[8].cumCount, n);
  }
});

check('23_5tier_last_tier_cumulative_matches_n', () => {
  for (const n of [4, 15, 73, 219, 355]) {
    const r = GradeEngine.calculateBoundaries(n, '5tier');
    assert.strictEqual(r.boundaries[4].cumCount, n);
  }
});

check('24_5tier_tier1_cutoff_for_14_is_1', () => {
  const r = GradeEngine.calculateBoundaries(14, '5tier');
  assert.strictEqual(r.boundaries[0].cumCount, 1); // 1.4 rounds to 1
});

check('25_count_check', () => {
  assert.ok(passed >= 24);
});

console.log(`OK — test_grade_engine passed (${passed} cases)`);
