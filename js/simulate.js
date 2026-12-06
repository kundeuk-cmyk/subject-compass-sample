/* S1 — 학생 개인 수강 계획 시뮬레이터 엔진
 *
 * 데이터: 학교 편제표(subjects[])의 terms(1-1~3-2 학기 귀속) · conditional(택1 표시) ·
 *        credit(과목별 학점, Phase 3에서 표에서 읽은 학교만) · group(택1 그룹 ID, 같은 이유로 일부만)
 * 한계(화면에도 그대로 고지):
 *   - group 이 있는 학교는 같은 그룹에서 2과목을 고르면 경고한다. group 이 없는 학교는
 *     예전처럼 같은 학기·같은 교과의 '택1 표시' 과목을 후보로 묶어 경고만 한다.
 *   - credit 이 확인된 과목은 그 값을 쓰고, 확인되지 않은 과목은 과목당 4학점으로 추정한다.
 *   - 이 엔진은 요건 '충족 여부'만 계산합니다. 합격·불합격 판정은 하지 않습니다.
 */
(function (global) {
  'use strict';

  var M = global.Match;

  var TERMS = ['1-1', '1-2', '2-1', '2-2', '3-1', '3-2'];
  var TERM_LABEL = {
    '1-1': '1학년 1학기', '1-2': '1학년 2학기',
    '2-1': '2학년 1학기', '2-2': '2학년 2학기',
    '3-1': '3학년 1학기', '3-2': '3학년 2학기'
  };
  var CREDITS_PER_SUBJECT = 4;   /* 가정값 */
  var TERM_TARGET_COUNT = 8;     /* 192학점 ÷ 6학기 ÷ 4학점 */
  var TERM_OVER_COUNT = 10;      /* 학기 과다 기준 */
  var TERM_LOW_COUNT = 4;        /* 학기 부족 기준 */

  /* 선수 과목 권장 순서 (2022 개정 교육과정의 통상적인 이수 순서)
   * key: 정규화 과목명, value: 먼저 이수하는 것이 권장되는 과목 key 목록 */
  var PREREQ = {
    '미적분2': ['미적분1'],
    '경제수학': ['미적분1'],
    '물리학실험': ['물리학'],
    '화학실험': ['화학'],
    '생명과학실험': ['생명과학'],
    '지구과학실험': ['지구과학'],
    '역학과에너지': ['물리학'],
    '전자기와양자': ['물리학'],
    '물질과에너지': ['화학'],
    '화학반응의세계': ['화학'],
    '세포와물질대사': ['생명과학'],
    '생물의유전': ['생명과학'],
    '행성우주과학': ['지구과학'],
    '행성과우주': ['지구과학'],
    '지구시스템과학': ['지구과학'],
    '고급수학': ['미적분2']
  };

  var PREREQ_LABEL = {
    '미적분1': '미적분Ⅰ', '미적분2': '미적분Ⅱ', '물리학': '물리학', '화학': '화학',
    '생명과학': '생명과학', '지구과학': '지구과학', '경제수학': '경제 수학'
  };

  function termIndex(t) {
    var i = TERMS.indexOf(t);
    return i === -1 ? null : i;
  }

  function gradeOfTerm(t) {
    return t ? Number(String(t).charAt(0)) : null;
  }

  /* 학교 편제 과목 → 시뮬레이터 항목 */
  function subjectList(school) {
    var out = [];
    (school && school.subjects || []).forEach(function (x, i) {
      var terms = (x.terms || []).filter(function (t) { return TERMS.indexOf(t) !== -1; });
      out.push({
        idx: i,
        name: x.name,
        key: M.keyOf(x.name),
        gua: x.gua || '기타',
        grades: x.grades || [],
        terms: terms,
        conditional: !!x.conditional,
        credit: (typeof x.credit === 'number' && x.credit > 0) ? x.credit : null,
        group: x.group || null,
        term: terms.length === 1 ? terms[0] : (terms.length > 1 ? terms[0] : null),
        multiTerm: terms.length > 1
      });
    });
    return out;
  }

  function hasTerms(school) {
    return (school && school.subjects || []).some(function (x) {
      return (x.terms || []).some(function (t) { return TERMS.indexOf(t) !== -1; });
    });
  }

  function termCount(school) {
    var n = 0;
    (school && school.subjects || []).forEach(function (x) {
      if ((x.terms || []).some(function (t) { return TERMS.indexOf(t) !== -1; })) n++;
    });
    return n;
  }

  /* ---------- 계획 직렬화(URL·localStorage) ---------- */
  function parsePlan(str) {
    if (!str) return [];
    var out = [];
    String(str).split(',').forEach(function (tok) {
      var n = Number(String(tok).trim());
      if (isFinite(n) && n >= 0 && n < 10000 && out.indexOf(n) === -1) out.push(n);
    });
    return out.slice(0, 80);
  }

  function serializePlan(ids) {
    return (ids || []).filter(function (n) { return isFinite(n); }).join(',');
  }

  /* ---------- 계획 평가 ---------- */
  function build(school, ids, targets) {
    var list = subjectList(school);
    var byIdx = {};
    list.forEach(function (s) { byIdx[s.idx] = s; });

    var chosen = [];
    (ids || []).forEach(function (i) {
      if (byIdx[i] && chosen.indexOf(byIdx[i]) === -1) chosen.push(byIdx[i]);
    });

    var byTerm = TERMS.map(function (t) {
      return { term: t, label: TERM_LABEL[t], items: [], count: 0, credits: 0, warnings: [] };
    });
    var noTerm = [];
    var noTermByGrade = {};

    chosen.forEach(function (s) {
      if (s.term) {
        var bi = termIndex(s.term);
        if (bi !== null) byTerm[bi].items.push(s);
      } else {
        noTerm.push(s);
        var g = (s.grades && s.grades[0]) ? s.grades[0] + '학년' : '학년 미확인';
        (noTermByGrade[g] = noTermByGrade[g] || []).push(s);
      }
    });

    var knownCredit = 0;
    chosen.forEach(function (s) { if (s.credit) knownCredit++; });

    byTerm.forEach(function (b) {
      b.count = b.items.length;
      b.credits = b.items.reduce(function (n, s) { return n + (s.credit || CREDITS_PER_SUBJECT); }, 0);
      b.knownCredits = b.items.filter(function (s) { return !!s.credit; }).length;
      b.target = TERM_TARGET_COUNT;
    });

    /* ① 같은 학기·같은 교과의 택1 표시 과목 중복 선택 */
    var dupWarnings = [];

    /* 편제표에서 읽은 그룹 ID는 학기를 넘어서도 같은 묶음이므로 계획 전체에서 센다 */
    var allByGroup = {};
    chosen.forEach(function (s) {
      if (s.group) (allByGroup[s.group] = allByGroup[s.group] || []).push(s);
    });
    Object.keys(allByGroup).forEach(function (g) {
      if (allByGroup[g].length >= 2) {
        var first = allByGroup[g][0];
        dupWarnings.push({
          term: first.term,
          termLabel: first.term ? TERM_LABEL[first.term] : '학기 미확인',
          gua: first.gua,
          group: g,
          names: allByGroup[g].map(function (s) { return s.name; })
        });
      }
    });

    byTerm.forEach(function (b) {
      var byGua = {};
      b.items.forEach(function (s) {
        if (!s.conditional) return;
        (byGua[s.gua] = byGua[s.gua] || []).push(s);
      });
      Object.keys(byGua).forEach(function (g) {
        if (byGua[g].length >= 2 && !byGua[g].some(function (s) { return !!s.group; })) {
          dupWarnings.push({
            term: b.term,
            termLabel: b.label,
            gua: g,
            names: byGua[g].map(function (s) { return s.name; })
          });
        }
      });
    });

    /* ② 선수 과목 권장 순서 */
    var orderWarnings = [];
    var prereqMissing = [];
    chosen.forEach(function (s) {
      var pres = PREREQ[s.key];
      if (!pres) return;
      pres.forEach(function (pk) {
        var pre = null;
        chosen.forEach(function (c) { if (c.key === pk) pre = c; });
        var label = PREREQ_LABEL[pk] || pk;
        if (!pre) {
          var offered = list.some(function (x) { return x.key === pk; });
          if (offered && s.term) {
            prereqMissing.push({ name: s.name, preLabel: label, termLabel: TERM_LABEL[s.term] });
          }
          return;
        }
        if (!s.term || !pre.term) return;
        if (termIndex(s.term) <= termIndex(pre.term)) {
          orderWarnings.push({
            name: s.name,
            preName: pre.name,
            termLabel: TERM_LABEL[s.term],
            preTermLabel: TERM_LABEL[pre.term]
          });
        }
      });
    });

    /* ③ 학기 부담(과목 수·추정 학점) 과다/부족 */
    var loadWarnings = [];
    var lowTerms = [];
    byTerm.forEach(function (b) {
      b.over = b.count > TERM_OVER_COUNT;
      b.low = b.count > 0 && b.count < TERM_LOW_COUNT;
      if (b.over) {
        loadWarnings.push({
          kind: 'over', term: b.term, termLabel: b.label, count: b.count,
          text: b.label + '에 ' + b.count + '과목을 담았습니다. 학기 기준 ' + TERM_TARGET_COUNT +
            '과목 내외(추정 ' + (TERM_TARGET_COUNT * CREDITS_PER_SUBJECT) + '학점)를 넘습니다.'
        });
      } else if (b.low) {
        lowTerms.push(b);
      }
    });
    if (lowTerms.length) {
      loadWarnings.push({
        kind: 'low',
        term: lowTerms[0].term,
        termLabel: lowTerms[0].label,
        terms: lowTerms.map(function (b) { return b.label; }),
        count: lowTerms.length,
        text: lowTerms.map(function (b) { return b.label; }).join('·') + '에 고른 과목이 ' + TERM_LOW_COUNT +
          '과목 미만입니다. 학기 기준 ' + TERM_TARGET_COUNT + '과목 내외보다 적어, 나머지는 학교 기본 편성 과목으로 채워집니다.'
      });
    }
    var emptyTerms = byTerm.filter(function (b) { return b.count === 0; });

    /* ④ 희망 모집단위 요구 과목 대비 충족 시뮬레이션 */
    var chosenKeys = {};
    chosen.forEach(function (s) { chosenKeys[s.key] = true; });
    var chosenNames = {};
    chosen.forEach(function (s) { chosenNames[M.keyOf(s.name)] = s.name; });

    function planHas(j) {
      if (chosenKeys[M.keyOf(j.name)]) return true;
      if (j.examples && j.examples.length) {
        return j.examples.some(function (ex) { return chosenKeys[M.keyOf(ex)]; });
      }
      if (j.alternatives) {
        return j.alternatives.some(function (a) { return chosenKeys[M.keyOf(a.name)]; });
      }
      return false;
    }

    /* B-05 — 계획에 담은 과목을 기준으로 한 조건 판정 풀 */
    var planPool = global.Condition ? global.Condition.poolOf(chosen) : [];

    var coverage = (targets || []).map(function (t) {
      var m = M.match(school, t.unit);
      function rows(list) {
        return (list || []).map(function (j) {
          var inPlan = planHas(j);
          var state = inPlan ? 'met' : (j.status === 'none' ? 'path' : 'addable');
          return {
            label: j.label, name: j.name, schoolStatus: j.status, inPlan: inPlan, state: state
          };
        });
      }
      var core = rows(m.core);
      var rec = rows(m.rec);
      function sum(rs) {
        return {
          total: rs.length,
          met: rs.filter(function (x) { return x.state === 'met'; }).length,
          addable: rs.filter(function (x) { return x.state === 'addable'; }).length,
          path: rs.filter(function (x) { return x.state === 'path'; }).length
        };
      }
      var conds = global.Condition ? global.Condition.judgeUnit(t.unit, planPool) : [];
      return {
        uniName: t.uni ? t.uni.name : '',
        unitName: (t.unit && t.unit.unit) || '(모집단위 미기재)',
        core: core, rec: rec,
        conds: conds,
        condSum: global.Condition ? global.Condition.summary(conds) : null,
        coreSum: sum(core), recSum: sum(rec)
      };
    });

    var totalCount = chosen.length;
    return {
      terms: TERMS,
      hasTerms: hasTerms(school),
      subjectCount: (school && school.subjects || []).length,
      termSubjectCount: termCount(school),
      chosen: chosen,
      byTerm: byTerm,
      noTerm: noTerm,
      noTermByGrade: noTermByGrade,
      warnings: {
        dup: dupWarnings,
        order: orderWarnings,
        load: loadWarnings,
        prereqMissing: prereqMissing,
        emptyTerms: emptyTerms
      },
      creditsSource: {
        known: knownCredit > 0,
        knownCount: knownCredit,
        assumed: totalCount - knownCredit
      },
      counts: {
        subjects: totalCount,
        credits: chosen.reduce(function (n, s) { return n + (s.credit || CREDITS_PER_SUBJECT); }, 0),
        termsUsed: byTerm.filter(function (b) { return b.count > 0; }).length,
        warnTotal: dupWarnings.length + orderWarnings.length + loadWarnings.length
      },
      coverage: coverage,
      assumptions: {
        creditsPerSubject: CREDITS_PER_SUBJECT,
        termTarget: TERM_TARGET_COUNT,
        termOver: TERM_OVER_COUNT,
        termLow: TERM_LOW_COUNT
      }
    };
  }

  /* 요구 과목 중 '학교에 있고 계획에 없는' 과목을 계획에 추가 */
  function autoFill(school, ids, targets) {
    var list = subjectList(school);
    var next = (ids || []).slice();
    var added = [];
    var seen = {};
    next.forEach(function (i) {
      var s = list.filter(function (x) { return x.idx === i; })[0];
      if (s) seen[s.key] = true;
    });
    (targets || []).forEach(function (t) {
      var m = M.match(school, t.unit);
      m.core.concat(m.rec).forEach(function (j) {
        if (j.status === 'none') return;
        var cand = null;
        var k = M.keyOf(j.name);
        list.forEach(function (s) {
          if (cand) return;
          if (s.key === k) cand = s;
        });
        if (!cand && j.examples) {
          j.examples.forEach(function (ex) {
            if (cand) return;
            var ek = M.keyOf(ex);
            list.forEach(function (s) { if (!cand && s.key === ek) cand = s; });
          });
        }
        if (cand && !seen[cand.key] && next.indexOf(cand.idx) === -1 && next.length < 80) {
          next.push(cand.idx);
          seen[cand.key] = true;
          added.push(cand.name);
        }
      });
    });
    return { ids: next, added: added };
  }

  global.Sim = {
    TERMS: TERMS,
    TERM_LABEL: TERM_LABEL,
    PREREQ: PREREQ,
    assumptions: {
      creditsPerSubject: CREDITS_PER_SUBJECT,
      termTarget: TERM_TARGET_COUNT,
      termOver: TERM_OVER_COUNT,
      termLow: TERM_LOW_COUNT
    },
    subjectList: subjectList,
    hasTerms: hasTerms,
    gradeOfTerm: gradeOfTerm,
    parsePlan: parsePlan,
    serializePlan: serializePlan,
    build: build,
    autoFill: autoFill
  };
})(window);
