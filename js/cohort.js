/* 입학년도 버전(2025·2026·2027 입학생) — 학교 레코드의 연도별 편제를 골라 보여 준다.
 *
 * 데이터
 *   school.cohortYear          기본 버전의 입학년도(공시 표제에서 확인된 연도, 없으면 null)
 *   school.subjects            기본 버전 과목 목록(연도 = cohortYear)
 *   school.versions[연도]       그 연도의 실제 공시 표에서 뽑은 과목(sub, st 상태, r 사유, f 출처)
 *   school.cohortYears         이 학교에서 확인된 연도(기본 + versions)
 *   school.cs                  공시 첨부에는 나왔지만 편제표를 읽지 못한 연도
 *   school.ym                  색인용 연도 비트(2023=1 … 2027=16)
 *   school._vdict              시도별 파일의 이름 사전([[이름, 교과군], …])
 *
 * 원칙: 문서에 실제로 있는 연도만 보여 준다. 없는 연도는 '미공시'로 알리고,
 *      확인된 다른 연도로 대체 조회할 수 있게 한다(가짜 복제 금지).
 */
(function (global) {
  'use strict';

  var M = global.Match;
  var SEMS = ['1-1', '1-2', '2-1', '2-2', '3-1', '3-2'];
  var YEARS = ['2025', '2026', '2027'];   /* 화면 선택기 노출 연도 */
  var DEFAULT_YEAR = '2025';
  var BIT_BASE = 2023;

  function s(v) { return v == null ? '' : String(v); }

  function bitOf(year) {
    var i = parseInt(year, 10) - BIT_BASE;
    return (i >= 0 && i <= 6) ? (1 << i) : 0;
  }

  function bitYears(m) {
    var out = [];
    for (var i = 0; i <= 6; i++) if (m & (1 << i)) out.push(String(BIT_BASE + i));
    return out;
  }

  function keysOf(list) {
    var map = {};
    (list || []).forEach(function (x) {
      if (!x || !x.name) return;
      map[M.keyOf(x.name)] = { name: x.name, grades: x.grades || [], conditional: !!x.conditional };
    });
    return map;
  }

  function decode(school, year) {
    var v = (school.versions || {})[year];
    if (!v) return null;
    if (school._dec && school._dec[year]) return school._dec[year];
    var dict = school._vdict || [];
    var neisObj = v.neis || null;
    var verPos = {};
    if (neisObj && Array.isArray(neisObj.verifiedPositions)) {
      neisObj.verifiedPositions.forEach(function (idx) { verPos[idx] = true; });
    }
    var refMap = (neisObj && neisObj.refHistoryByPos) || {};
    var subs = (v.subs || []).map(function (row, idx) {
      var pair = dict[row[0]] || ['', '기타'];
      var gb = row[1] || 0, tb = row[2] || 0;
      var item = {
        name: pair[0], gua: pair[1],
        grades: [1, 2, 3].filter(function (g) { return gb & (1 << (g - 1)); }),
        terms: SEMS.filter(function (_t, i) { return tb & (1 << i); }),
        conditional: !!row[3],
        actualClassStatus: verPos[idx] ? 'verified_opened' : 'unverified'
      };
      var refs = refMap[String(idx)] || [];
      if (verPos[idx]) {
        item.actualClassMatchScope = 'exact_cohort_term';
      } else if (refs.length) {
        item.actualClassMatchScope = 'reference_other_cohort_or_term';
        item.otherTermObservations = refs;
      }
      if (row[4] != null && row[4] !== '' ) item.credit = row[4];
      if (row[5]) item.group = row[5];
      return item;
    });
    school._dec = school._dec || {};
    school._dec[year] = subs;
    return subs;
  }

  function nearest(alts, year) {
    var t = parseInt(year, 10);
    var best = null, bd = 99;
    (alts || []).forEach(function (y) {
      var d = Math.abs(parseInt(y, 10) - t);
      if (d < bd || (d === bd && parseInt(y, 10) > parseInt(best, 10))) { bd = d; best = y; }
    });
    return best;
  }

  var Cohort = {
    YEARS: YEARS,
    DEFAULT_YEAR: DEFAULT_YEAR,
    current: DEFAULT_YEAR
  };

  Cohort.baseYear = function (school) {
    return (school && school.cohortYear) ? s(school.cohortYear) : null;
  };

  /* 이 학교에서 실제 데이터가 있는 연도(기본 연도 포함) */
  Cohort.yearsOf = function (school) {
    if (!school) return [];
    if (school._uploaded || s(school.id).indexOf('pdf:') === 0) {
      return school.cohortYear ? [s(school.cohortYear)] : [];
    }
    var out = [];
    var cy = Cohort.baseYear(school);
    if (cy) out.push(cy);
    Object.keys(school.versions || {}).forEach(function (y) {
      if (out.indexOf(y) === -1) out.push(y);
    });
    if (!out.length && typeof school.ym === 'number') out = bitYears(school.ym);
    return out.sort();
  };

  Cohort.has = function (school, year) {
    if (!school || !year) return false;
    year = s(year);
    if (school._uploaded || s(school.id).indexOf('pdf:') === 0) return s(school.cohortYear) === year;
    if (school.versions && school.versions[year]) return true;
    if (typeof school.ym === 'number' && !school._detail) return !!(school.ym & bitOf(year));
    if (Cohort.baseYear(school) === year) return !school._detail || (school.subjects || []).length > 0;
    return false;
  };

  /* 요청 연도를 실제로 보여 줄 수 있는지 판단한다 */
  Cohort.resolve = function (school, requested) {
    var year = s(requested || DEFAULT_YEAR);
    if (!school) return { kind: 'none', year: year, alternatives: [] };
    if (school._uploaded || s(school.id).indexOf('pdf:') === 0) {
      return { kind: 'base', year: s(school.cohortYear) || null, subjects: school.subjects || [],
               status: school.dataStatus, reason: school.reason || '', sourceFile: school.sourceFile || '',
               alternatives: Cohort.yearsOf(school), uploaded: true, fallback: false };
    }
    var base = Cohort.baseYear(school);
    var alts = Cohort.yearsOf(school);

    if (base === year) {
      return { kind: 'base', year: year, subjects: school.subjects || [], status: school.dataStatus,
               reason: school.reason || '', sourceFile: school.sourceFile || '', alternatives: alts,
               fallback: false };
    }
    if (school.versions && school.versions[year]) {
      var v = school.versions[year];
      return { kind: 'version', year: year, subjects: decode(school, year) || [], status: v.st || 'partial',
               reason: v.r || '', sourceFile: v.f || '', alternatives: alts, fallback: false };
    }
    if (!school._detail) {
      /* 상세(시도 파일)를 아직 받지 않아 그 연도를 확인할 수 없다 */
      if (base === null || !alts.length) return { kind: 'pending', year: year, alternatives: alts };
      if (typeof school.ym === 'number') return { kind: 'pending', year: year, alternatives: alts };
      return { kind: 'pending', year: year, alternatives: alts };
    }
    var hasSubjects = (school.subjects || []).length > 0;
    if (!hasSubjects && !alts.length) {
      return { kind: 'empty', year: year, alternatives: [] };
    }
    if (!base && hasSubjects) {
      /* 기본 데이터는 있으나 입학년도 표제를 확인하지 못한 학교 — 과목·부분확인 상태를 유지 */
      return { kind: 'unknown', year: year, subjects: school.subjects || [], status: school.dataStatus,
               reason: school.reason || '', sourceFile: school.sourceFile || '', alternatives: alts,
               fallback: false };
    }
    var shown = nearest(alts, year);
    var v2 = shown && shown === base ? null : (school.versions || {})[shown];
    return {
      kind: 'missing', year: year, alternatives: alts, seen: (school.cs || []).indexOf(year) !== -1,
      shown: shown,
      subjects: shown === base ? (school.subjects || []) : (decode(school, shown) || []),
      status: shown === base ? school.dataStatus : (v2 && v2.st) || 'partial',
      reason: shown === base ? (school.reason || '') : (v2 && v2.r) || '',
      sourceFile: shown === base ? (school.sourceFile || '') : (v2 && v2.f) || '',
      fallback: true
    };
  };

  /* 요청 연도를 반영한 '보기용' 학교 객체(원본은 그대로 둔다) */
  Cohort.apply = function (school, requested) {
    if (!school) return null;
    var r = Cohort.resolve(school, requested);
    if (r.kind === 'none' || r.kind === 'pending') {
      var p = Object.create(school);
      p.cohortRequested = r.year;
      p.yearPending = r.kind === 'pending';
      return p;
    }
    var out = Object.create(school);
    out.cohortRequested = r.year;
    out.yearKind = r.kind;
    out.yearFallback = !!r.fallback;
    out.yearSeen = !!r.seen;
    if (r.kind === 'base') {
      out.cohortYear = r.year;
      if (r.subjects && r.subjects.length) {
        out.subjects = r.subjects;
        out._subjKeys = keysOf(r.subjects);
      }
      return out;
    }
    if (r.kind === 'version') {
      out.cohortYear = r.year;
      out.subjects = r.subjects;
      out.dataStatus = r.status;
      out.reason = r.reason;
      out.sourceFile = r.sourceFile;
      out._subjKeys = keysOf(r.subjects);
      return out;
    }
    if (r.kind === 'unknown') {
      out.yearUnknown = true;
      if (r.subjects && r.subjects.length) {
        out.subjects = r.subjects;
        out._subjKeys = keysOf(r.subjects);
      }
      return out;
    }
    if (r.kind === 'missing') {
      out.cohortYear = r.shown;
      out.yearShown = r.shown;
      out.subjects = r.subjects;
      out.dataStatus = r.status;
      out.reason = r.reason;
      out.sourceFile = r.sourceFile;
      out._subjKeys = keysOf(r.subjects);
      return out;
    }
    /* empty — 이 학교는 편제 데이터가 없다 */
    out.subjects = [];
    out.dataStatus = 'needs_manual';
    return out;
  };

  /* 연도 표기 헬퍼 */
  Cohort.label = function (y) { return y ? s(y) + '학년도 입학생' : '입학년도 미확인'; };

  global.Cohort = Cohort;
})(window);
