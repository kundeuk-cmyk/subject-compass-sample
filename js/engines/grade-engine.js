(function (global) {
  'use strict';

  /**
   * W3-04: 내신 등급 계산 · 시뮬레이션 독립 엔진 (DOM 비의존).
   * - data/policy/grading_rules.json 기반 5등급(10/24/32/24/10%) 및 9등급(4/7/12/17/20/17/12/7/4%) 경계 산출
   * - 동석차 중간석차 공식: rank + (ties - 1) / 2
   * - 수강자 5명 이하(5등급, 9등급 13명 이하) 교육부훈령 제15조 제10항 선택 기재(석차등급 또는 'ㆍ') 판정
   */
  var DEFAULT_SYSTEMS = {
    '5tier': {
      policyId: 'KR-MOE-2022-GRADING-5TIER',
      label: '내신 5등급제 (2022 개정 교육과정)',
      smallClassThreshold: 5,
      tiers: [
        { tier: 1, sharePct: 10, cumPct: 10, label: '1등급' },
        { tier: 2, sharePct: 24, cumPct: 34, label: '2등급' },
        { tier: 3, sharePct: 32, cumPct: 66, label: '3등급' },
        { tier: 4, sharePct: 24, cumPct: 90, label: '4등급' },
        { tier: 5, sharePct: 10, cumPct: 100, label: '5등급' }
      ],
      smallClassRule: {
        mode: 'school_choice_rank_or_dot',
        clause: '학교생활기록 작성 및 관리지침 제15조 제10항',
        summary: "수강자 수 5명 이하 과목은 '석차등급' 또는 'ㆍ' 중 학교가 선택 입력(동일 입학년도 내 동일 과목 통일 기재)."
      }
    },
    '9tier': {
      policyId: 'KR-MOE-2015-GRADING-9TIER',
      label: '내신 9등급제 (2015 개정 교육과정 참고용)',
      smallClassThreshold: 13,
      tiers: [
        { tier: 1, sharePct: 4, cumPct: 4, label: '1등급' },
        { tier: 2, sharePct: 7, cumPct: 11, label: '2등급' },
        { tier: 3, sharePct: 12, cumPct: 23, label: '3등급' },
        { tier: 4, sharePct: 17, cumPct: 40, label: '4등급' },
        { tier: 5, sharePct: 20, cumPct: 60, label: '5등급' },
        { tier: 6, sharePct: 17, cumPct: 77, label: '6등급' },
        { tier: 7, sharePct: 12, cumPct: 89, label: '7등급' },
        { tier: 8, sharePct: 7, cumPct: 96, label: '8등급' },
        { tier: 9, sharePct: 4, cumPct: 100, label: '9등급' }
      ],
      smallClassRule: {
        mode: 'school_choice_rank_or_dot',
        clause: '학교생활기록 작성 및 관리지침(구 9등급제)',
        summary: "2015 개정 9등급제에서는 수강자 수 13명 이하 과목에 대해 '석차등급' 또는 'ㆍ' 중 학교 선택 입력."
      }
    }
  };

  var state = {
    gradingRules: null
  };

  function init(gradingRules) {
    state.gradingRules = gradingRules || null;
    return GradeEngine;
  }

  function getSystem(systemKey) {
    var k = systemKey === '9tier' ? '9tier' : '5tier';
    var sys = (state.gradingRules && state.gradingRules.systems && state.gradingRules.systems[k]) || DEFAULT_SYSTEMS[k];
    return sys;
  }

  function roundHalfAwayFromZero(val) {
    return Math.floor(val + 0.5 + 1e-9);
  }

  function calculateBoundaries(enrolledCount, systemKey) {
    var n = Math.max(1, Math.floor(Number(enrolledCount || 0)));
    var sys = getSystem(systemKey);
    var threshold = sys.smallClassThreshold != null ? sys.smallClassThreshold : (systemKey === '9tier' ? 13 : 5);
    var isSmall = n <= threshold;
    var tiers = sys.tiers || [];
    var rows = [];
    var prevCum = 0;

    for (var i = 0; i < tiers.length; i++) {
      var t = tiers[i];
      var cum = i === tiers.length - 1 ? n : Math.min(n, roundHalfAwayFromZero((n * t.cumPct) / 100));
      if (cum < prevCum) cum = prevCum;
      var tierCount = Math.max(0, cum - prevCum);
      var startRank = tierCount > 0 ? prevCum + 1 : null;
      var endRank = tierCount > 0 ? cum : null;
      rows.push({
        tier: t.tier,
        label: t.label,
        sharePct: t.sharePct,
        cumPct: t.cumPct,
        cumCount: cum,
        tierCount: tierCount,
        startRank: startRank,
        endRank: endRank,
        rangeLabel: tierCount > 0 ? (startRank === endRank ? (startRank + '등') : (startRank + '~' + endRank + '등')) : '인원 없음'
      });
      prevCum = cum;
    }

    return {
      systemKey: systemKey === '9tier' ? '9tier' : '5tier',
      systemLabel: sys.label,
      policyVersion: (state.gradingRules && state.gradingRules.policyVersion) || '2026.2',
      enrolledCount: n,
      smallClassRule: {
        threshold: threshold,
        triggered: isSmall,
        mode: isSmall ? (sys.smallClassRule && sys.smallClassRule.mode) : null,
        clause: sys.smallClassRule ? sys.smallClassRule.clause : '',
        summary: sys.smallClassRule ? sys.smallClassRule.summary : ''
      },
      boundaries: rows,
      sources: sys.source ? [sys.source] : []
    };
  }

  function evaluateRank(opts) {
    opts = opts || {};
    var n = Math.max(1, Math.floor(Number(opts.enrolledCount || 0)));
    var ties = Math.max(1, Math.floor(Number(opts.ties || 1)));
    var rank;
    if (opts.percentile != null && opts.rank == null) {
      rank = Math.max(1, Math.min(n, roundHalfAwayFromZero((n * Number(opts.percentile)) / 100)));
    } else {
      rank = Math.max(1, Math.min(n, Math.floor(Number(opts.rank || 1))));
    }
    if (rank + ties - 1 > n) {
      ties = Math.max(1, n - rank + 1);
    }
    var midRank = rank + (ties - 1) / 2;
    var effectivePct = (midRank / n) * 100;

    var res = calculateBoundaries(n, opts.systemKey);
    var assignedTier = res.boundaries[res.boundaries.length - 1];
    for (var i = 0; i < res.boundaries.length; i++) {
      if (midRank <= res.boundaries[i].cumCount + 1e-9 && res.boundaries[i].tierCount > 0) {
        assignedTier = res.boundaries[i];
        break;
      }
    }

    return Object.assign({}, res, {
      inputRank: rank,
      ties: ties,
      midRank: midRank,
      effectivePct: Number(effectivePct.toFixed(2)),
      assignedTier: assignedTier.tier,
      assignedLabel: assignedTier.label,
      displayValue: res.smallClassRule.triggered ? (assignedTier.label + " (또는 학교 선택 시 'ㆍ')") : assignedTier.label
    });
  }

  function comparePools(opts) {
    opts = opts || {};
    var pools = Array.isArray(opts.pools) && opts.pools.length ? opts.pools.slice(0, 3) : [];
    var pct = opts.percentile != null ? Number(opts.percentile) : null;
    var rank = opts.rank != null ? Number(opts.rank) : null;
    var ties = opts.ties != null ? Number(opts.ties) : 1;

    var comparisons = pools.map(function (p) {
      var n = typeof p === 'number' ? p : Number(p.enrolledCount || 0);
      var label = typeof p === 'object' && p.label ? p.label : ('수강자 ' + n + '명');
      var evalRes = evaluateRank({
        enrolledCount: n,
        rank: rank,
        percentile: rank == null ? pct : null,
        ties: ties,
        systemKey: opts.systemKey
      });
      return {
        label: label,
        enrolledCount: evalRes.enrolledCount,
        smallClassTriggered: evalRes.smallClassRule.triggered,
        tier1Cutoff: evalRes.boundaries[0].cumCount,
        tier2Cutoff: evalRes.boundaries[1] ? evalRes.boundaries[1].cumCount : evalRes.enrolledCount,
        assignedTier: evalRes.assignedTier,
        assignedLabel: evalRes.assignedLabel,
        midRank: evalRes.midRank,
        effectivePct: evalRes.effectivePct,
        boundaries: evalRes.boundaries
      };
    });

    return {
      systemKey: opts.systemKey === '9tier' ? '9tier' : '5tier',
      comparisons: comparisons
    };
  }

  var GradeEngine = {
    init: init,
    calculateBoundaries: calculateBoundaries,
    evaluateRank: evaluateRank,
    comparePools: comparePools
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = GradeEngine;
  } else {
    global.GradeEngine = GradeEngine;
  }
})(typeof window !== 'undefined' ? window : globalThis);
