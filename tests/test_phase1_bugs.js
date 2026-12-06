#!/usr/bin/env node
/**
 * W1-05: Phase 1 결함(BUG-01~06) + 분할 데이터 정합성 Node.js 검증 스위트.
 */
'use strict';

const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const ROOT = path.resolve(__dirname, '..');

function loadCtx() {
  const ctx = vm.createContext({ window: null, console, setTimeout: (f) => f() });
  ctx.window = ctx;
  ctx.global = ctx;
  for (const rel of ['js/store.js', 'js/match.js', 'js/conditions.js', 'js/cohort.js', 'js/compare.js', 'js/simulate.js']) {
    vm.runInContext(fs.readFileSync(path.join(ROOT, rel), 'utf8'), ctx);
  }
  return ctx;
}

function main() {
  const ctx = loadCtx();
  const idx = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/schools_index.json'), 'utf8'));
  const mi = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/match_index.json'), 'utf8'));
  const subs = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/subjects.json'), 'utf8'));
  const unis = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/universities.json'), 'utf8'));

  // BUG-04: subjects.json 잡음 0건 & match_index 인덱스 범위 일치
  for (const item of subs.subjects) {
    assert(!item.name.startsWith('/'), `leading slash remains: ${item.name}`);
    assert(/[가-힣]/.test(item.name), `non-Korean noise remains: ${item.name}`);
  }
  const dictLen = subs.subjects.length;
  for (const [sid, rows] of Object.entries(mi.schools)) {
    for (const r of rows) {
      assert(r[0] >= 0 && r[0] < dictLen, `match_index out of range for ${sid}: ${r[0]}`);
    }
  }

  // BUG-01: 전수 cohortYear=null 학교 404교 과목 보존 확인
  let nullCount = 0;
  let seoulDocs = null;
  for (const [area, slug] of Object.entries(idx.meta.areaSlug)) {
    const doc = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/schools', `${slug}.json`), 'utf8'));
    if (slug === 'seoul') seoulDocs = doc.schools;
    for (const sc of doc.schools) {
      if (!sc.cohortYear && (sc.subjects || []).length > 0) {
        nullCount++;
        sc._detail = true;
        sc._vdict = doc.vdict;
        const ap = ctx.Cohort.apply(sc, '2025');
        const expectedLen = (sc.versions && sc.versions['2025']) ? sc.versions['2025'].subs.length : sc.subjects.length;
        assert.strictEqual((ap.subjects || []).length, expectedLen, `BUG-01 regression on ${sc.name}`);
        if (sc.dataStatus !== 'needs_manual') {
          assert.notStrictEqual(ap.dataStatus, 'needs_manual', `status downgraded on ${sc.name}`);
        }
      }
    }
  }
  assert(nullCount >= 100, `expected >=100 cohortYear=null schools with fallback versions, saw ${nullCount}`);

  // BUG-02 & BUG-06: 대원외고 x 서울대 의예과 = 0/3 부족 + 전 외고 과학 진로선택에 체육/교양 미포함
  const snu = unis.universities.find((u) => u.name === '서울대학교');
  const snuMed = snu.units.find((u) => u.unit && u.unit.includes('의예'));
  const daewon = seoulDocs.find((s) => s.name === '대원외국어고등학교');
  const dwConds = ctx.Condition.judgeUnit(snuMed, ctx.Condition.schoolPool(daewon));
  const dwSci = dwConds.find((c) => c.cond && c.cond.group === '과학');
  assert.strictEqual(dwSci.status, 'short', 'Daewon x SNU Med science jinro must be short');
  assert.strictEqual(dwSci.have, 0, `Daewon science jinro expected 0, got ${dwSci.have}: ${dwSci.names}`);

  // BUG-03: 물리학 실험 != 물리학, 물리학Ⅱ != 물리학
  const expOnly = { _subjKeys: { '물리학실험': { name: '물리학 실험', grades: [3], conditional: false } } };
  assert.strictEqual(ctx.Match.judgeToken('물리학', expOnly).status, 'none');
  assert.notStrictEqual(ctx.Match.keyOf('물리학Ⅱ'), ctx.Match.keyOf('물리학'));

  // BUG-06: 행성우주과학
  assert.strictEqual(ctx.Match.keyOf('행성과 우주'), ctx.Match.keyOf('행성우주과학'));
  assert.strictEqual(ctx.Condition.groupOf('행성우주과학', ''), '과학');
  assert.strictEqual(ctx.Condition.isJinro('행성우주과학'), true);

  console.log(`OK — test_phase1_bugs passed (checked ${nullCount} cohortYear=null schools, BUG-01~06 all clean)`);
}

main();
