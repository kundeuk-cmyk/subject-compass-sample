/* 다중 희망 모집단위 비교(E1) · 역방향 매칭(E2) 엔진
 * - 과목 단위 교집합만 계산한다(점수화·판정 없음).
 * - 모집단위별 '이수 조건'은 과목 행과 섞지 않고 별도 조건 행으로 넘긴다.
 */
(function (global) {
  'use strict';

  var M = global.Match;

  var CONF_RANK = { verified: 0, partial: 1, needs_manual: 2 };
  var CONF_LABEL = { verified: '공시 확인', partial: '부분 확인', needs_manual: '직접 확인 필요' };

  function normLabel(s) {
    return String(s == null ? '' : s).replace(/\s+/g, ' ').trim();
  }

  function tokensOf(unit) {
    var out = [];
    (unit.coreSubjects || []).forEach(function (t) {
      var v = normLabel(t);
      if (v) out.push({ label: v, kind: 'core' });
    });
    (unit.recSubjects || []).forEach(function (t) {
      var v = normLabel(t);
      if (v) out.push({ label: v, kind: 'rec' });
    });
    return out;
  }

  /* ---------- E1: 과목 축 통합 ---------- */

  function build(school, targets) {
    var n = targets.length;
    var index = {};
    var rows = [];

    targets.forEach(function (t, ti) {
      tokensOf(t.unit || {}).forEach(function (item) {
        var k = M.keyOf(item.label);
        if (!k) return;
        var row = index[k];
        if (!row) {
          row = {
            key: k,
            label: item.label,
            labels: new Array(n),
            need: new Array(n),
            status: new Array(n),
            firstSeen: rows.length
          };
          for (var i = 0; i < n; i++) { row.labels[i] = null; row.need[i] = null; row.status[i] = null; }
          index[k] = row;
          rows.push(row);
        }
        if (row.need[ti] !== 'core') row.need[ti] = item.kind;
        if (!row.labels[ti]) row.labels[ti] = item.label;
      });
    });

    rows.forEach(function (row) {
      var needCount = 0, coreCount = 0, noneCount = 0, unmet = 0;
      for (var i = 0; i < n; i++) {
        if (row.need[i]) {
          needCount++;
          if (row.need[i] === 'core') coreCount++;
          var j = M.judgeToken(row.labels[i] || row.label, school);
          row.status[i] = j;
          if (j.status === 'none') { noneCount++; unmet++; }
        } else {
          row.status[i] = null;
        }
      }
      row.needCount = needCount;
      row.coreCount = coreCount;
      row.noneCount = noneCount;
      row.unmet = unmet;
      row.allReq = n > 0 && needCount === n;
      row.allCore = n > 0 && coreCount === n;
      row.metAll = unmet === 0;
    });

    var commonCore = rows.filter(function (r) { return r.allReq && r.allCore; });
    var commonRec = rows.filter(function (r) { return r.allReq && !r.allCore; });
    var commonAll = commonCore.concat(commonRec);
    var commonMissing = commonAll.filter(function (r) { return !r.metAll; });
    var singleMissing = n > 1 ? rows.filter(function (r) { return r.needCount === 1 && r.unmet === 1; }) : [];
    var partial = rows.filter(function (r) {
      if (r.allReq) return false;
      if (n > 1 && r.needCount === 1 && r.unmet === 1) return false;
      return r.needCount > 0;
    });

    function orderCommon(list) {
      return list.slice().sort(function (a, b) {
        if (b.unmet !== a.unmet) return b.unmet - a.unmet;
        return a.firstSeen - b.firstSeen;
      });
    }
    function orderPartial(list) {
      return list.slice().sort(function (a, b) {
        if (b.needCount !== a.needCount) return b.needCount - a.needCount;
        if (b.unmet !== a.unmet) return b.unmet - a.unmet;
        return a.firstSeen - b.firstSeen;
      });
    }

    var perTarget = targets.map(function (t, ti) {
      var m = M.match(school, t.unit);
      var pct = m.totalSum.total ? Math.round(m.totalSum.met / m.totalSum.total * 100) : 0;
      return {
        idx: ti,
        uniName: t.uni ? t.uni.name : '',
        unitName: (t.unit && t.unit.unit) || '(모집단위 미기재)',
        coreSum: m.coreSum,
        recSum: m.recSum,
        totalSum: m.totalSum,
        pct: pct,
        conds: m.conds || [],
        condSum: m.condSum || null,
        answerMerged: !!(t.unit && t.unit.answerMerged),
        conditions: {
          core: normLabel(t.unit && t.unit.core),
          recommended: normLabel(t.unit && t.unit.recommended),
          note: normLabel(t.unit && t.unit.note)
        },
        sourceRef: (t.unit && t.unit.rawRowRef) || ''
      };
    });

    return {
      school: school,
      targets: perTarget,
      n: n,
      rows: rows,
      commonCore: orderCommon(commonCore),
      commonRec: orderCommon(commonRec),
      commonMissing: orderCommon(commonMissing),
      partial: orderPartial(partial),
      singleMissing: orderPartial(singleMissing),
      summary: {
        commonCoreTotal: commonCore.length,
        commonCoreMet: commonCore.filter(function (r) { return r.metAll; }).length,
        commonRecTotal: commonRec.length,
        commonRecMet: commonRec.filter(function (r) { return r.metAll; }).length,
        missing: commonMissing.length,
        partialCount: partial.length,
        singleMissingCount: singleMissing.length
      }
    };
  }

  /* ---------- E2: 모집단위 → 학교 ---------- */

  function score(school, targets) {
    var coreMet = 0, coreTotal = 0, recMet = 0, recTotal = 0;
    var missing = [];
    var seenMissing = {};
    var commonKeys = null;
    var commonLabels = {};

    targets.forEach(function (t) {
      var m = M.match(school, t.unit);
      coreMet += m.coreSum.met; coreTotal += m.coreSum.total;
      recMet += m.recSum.met; recTotal += m.recSum.total;
      var keys = {};
      m.core.concat(m.rec).forEach(function (x) {
        var k = M.keyOf(x.label);
        keys[k] = true;
        commonLabels[k] = x.label;
        if (x.status === 'none' && !seenMissing[k]) {
          seenMissing[k] = true;
          missing.push(x.label);
        }
      });
      commonKeys = commonKeys === null ? keys : Object.keys(commonKeys).filter(function (k) { return keys[k]; }).reduce(function (acc, k) { acc[k] = true; return acc; }, {});
    });

    var commonMissing = Object.keys(commonKeys || {}).filter(function (k) {
      return missing.some(function (lb) { return M.keyOf(lb) === k; });
    }).map(function (k) { return commonLabels[k]; });

    return {
      coreMet: coreMet, coreTotal: coreTotal,
      recMet: recMet, recTotal: recTotal,
      missing: missing,
      commonMissing: commonMissing,
      subjects: (school.subjects || []).length
    };
  }

  function rank(schools, targets, opts) {
    opts = opts || {};
    var includeManual = !!opts.includeManual;
    var list = [];
    var manualAll = [];
    (schools || []).forEach(function (sc) {
      var s = score(sc, targets);
      var item = {
        school: sc,
        score: s,
        conf: sc.dataStatus,
        confRank: CONF_RANK[sc.dataStatus] == null ? 9 : CONF_RANK[sc.dataStatus]
      };
      if (sc.dataStatus === 'needs_manual') {
        manualAll.push(item);
      } else {
        list.push(item);
      }
    });
    function cmp(a, b) {
      if (b.score.coreMet !== a.score.coreMet) return b.score.coreMet - a.score.coreMet;
      if (b.score.recMet !== a.score.recMet) return b.score.recMet - a.score.recMet;
      if (a.confRank !== b.confRank) return a.confRank - b.confRank;
      return a.school.name.localeCompare(b.school.name, 'ko');
    }
    list.sort(cmp);
    manualAll.sort(cmp);
    return {
      ranked: list,
      manual: includeManual ? manualAll : [],
      manualCount: manualAll.length,
      total: list.length + manualAll.length
    };
  }

  global.Compare = {
    build: build,
    score: score,
    rank: rank,
    tokensOf: tokensOf,
    CONF_RANK: CONF_RANK,
    CONF_LABEL: CONF_LABEL
  };
})(window);
