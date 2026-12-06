(function (global) {
  'use strict';

  /**
   * W3-02: 과목 매칭·비교·역방향 탐색 독립 엔진 (DOM 비의존).
   * - 6대 독립 사실 상태 분리 (offered_confirmed / not_offered_confirmed / data_unavailable /
   *   actual_class_verified / conditional_or_constrained / external_remediation_available)
   * - coverageScope 불완전(partial / needs_manual / 미확인 학년·교과군) 시 not_offered_confirmed 단정 금지
   * - 2015↔2022 Crosswalk partial_overlap 자동 인정 금지 (autoSatisfied: false)
   * - 역방향 고교 검색 기본 정렬: region_name (시·도 → 시군구 → 학교명 가나다), 순위·추천점수 0건
   */
  var ROMAN = { 'Ⅰ': '1', 'Ⅱ': '2', 'Ⅲ': '3', 'Ⅳ': '4', 'Ⅴ': '5', 'Ⅵ': '6', 'ⅰ': '1', 'ⅱ': '2' };
  var ALIAS = {
    '행성과우주': '행성우주과학',
    '과학탐구실험': '과학탐구실험1',
    '사회문화': '사회와문화',
    '생활과윤리': '현대사회와윤리'
  };

  var GROUPS = {
    '제2외국어': ['독일어', '프랑스어', '스페인어', '일본어', '중국어', '러시아어', '아랍어', '베트남어', '한문', '이탈리아어'],
    '과학': ['물리학', '화학', '생명과학', '지구과학', '역학과에너지', '전자기와양자', '물질과에너지',
             '화학반응의세계', '세포와물질대사', '생물의유전', '행성우주과학', '행성과우주', '지구시스템과학', '과학사',
             '생활과학탐구', '기후변화와환경생태', '융합과학탐구', '과학과제연구', '과학의역사와문화'],
    '수학': ['대수', '미적분1', '미적분2', '미적분', '기하', '확률과통계', '인공지능수학', '실용수학', '수학과문화',
             '수학과제탐구', '경제수학', '직무수학'],
    '국어': ['공통국어1', '공통국어2', '화법과언어', '독서와작문', '문학', '주제탐구독서', '문학과영상', '직무의사소통',
             '독서토론과글쓰기', '매체의사소통', '언어생활탐구', '독서', '화법과작문', '언어와매체'],
    '영어': ['공통영어1', '공통영어2', '영어1', '영어2', '영어독해와작문', '영미문학읽기', '영어발표와토론', '심화영어',
             '심화영어독해와작문', '직무영어', '진로영어', '영어'],
    '사회': ['통합사회1', '통합사회2', '세계시민과지리', '세계사', '사회와문화', '현대사회와윤리', '한국지리탐구',
             '도시의미래탐구', '동아시아역사기행', '법과사회', '정치', '경제', '윤리와사상', '인문학과윤리',
             '국제관계의이해', '사회문제탐구', '금융과경제생활', '윤리문제탐구', '여행지리'],
    '한국사': ['한국사1', '한국사2', '한국사'],
    '역사': ['세계사', '한국사1', '한국사2', '동아시아역사기행', '동아시아사', '한국사'],
    '지리': ['세계시민과지리', '한국지리탐구', '여행지리', '도시의미래탐구', '한국지리', '세계지리'],
    '윤리': ['현대사회와윤리', '윤리와사상', '인문학과윤리', '윤리문제탐구', '고전과윤리', '생활과윤리'],
    '예술': ['음악', '미술', '연극', '무용', '영화', '사진'],
    '체육': ['체육1', '체육2', '체육', '운동과건강', '스포츠생활'],
    '정보': ['정보', '인공지능기초', '데이터과학', '소프트웨어와생활'],
    '교양': ['논리와사고', '진로와직업', '철학', '심리학', '교육학', '종교학', '보건', '환경', '생태와환경', '인간과철학']
  };

  var state = {
    subjectsMaster: null,
    masterByKey: {},
    crosswalkByKey: {},
    policyEngine: null
  };

  function norm(name) {
    var s = String(name || '').replace(/[\[\(（][^\]\)）]*[\]\)）]/g, ' ');
    s = s.replace(/[\u00a0\u3000]/g, ' ');
    s = s.replace(/[ⅠⅡⅢⅣⅤⅥⅰⅱ]/g, function (m) { return ROMAN[m] || m; });
    s = s.replace(/[·ㆍ•,\-–—\s]+/g, '');
    return s.trim();
  }

  function keyOf(name) {
    var k = norm(name);
    return ALIAS[k] || k;
  }

  function init(opts) {
    opts = opts || {};
    state.policyEngine = opts.policyEngine || state.policyEngine;
    if (opts.subjectsMaster) {
      state.subjectsMaster = opts.subjectsMaster;
      state.masterByKey = {};
      state.crosswalkByKey = {};
      var arr = opts.subjectsMaster.subjects || [];
      for (var i = 0; i < arr.length; i++) {
        var e = arr[i];
        var keys = [keyOf(e.officialName)].concat((e.aliases || []).map(keyOf));
        for (var j = 0; j < keys.length; j++) {
          if (!keys[j]) continue;
          if (!state.masterByKey[keys[j]] || e.curriculumRevision === '2022') {
            state.masterByKey[keys[j]] = e;
          }
        }
        if (Array.isArray(e.crosswalk) && e.crosswalk.length) {
          state.crosswalkByKey[keyOf(e.officialName)] = e.crosswalk;
        }
      }
    }
    return MatchEngine;
  }

  function inferGroupForToken(token) {
    var k = keyOf(token);
    if (GROUPS[k]) return k === '역사' || k === '지리' || k === '윤리' ? '사회' : k;
    var m = state.masterByKey[k];
    if (m && m.subjectGroup) return m.subjectGroup;
    var gnames = Object.keys(GROUPS);
    for (var i = 0; i < gnames.length; i++) {
      var list = GROUPS[gnames[i]];
      for (var j = 0; j < list.length; j++) {
        if (k === list[j]) return gnames[i];
      }
    }
    return null;
  }

  function decodeCompactSubs(school, rawSubs, neisObj) {
    var dict = (school && school._vdict) || [];
    var SEMS = ['1-1', '1-2', '2-1', '2-2', '3-1', '3-2'];
    var verPos = {};
    if (neisObj && Array.isArray(neisObj.verifiedPositions)) {
      neisObj.verifiedPositions.forEach(function (idx) { verPos[idx] = true; });
    }
    var refMap = (neisObj && neisObj.refHistoryByPos) || {};
    return (rawSubs || []).map(function (row, idx) {
      if (!Array.isArray(row)) return row;
      var pair = dict[row[0]] || ['', '기타'];
      var gb = row[1] || 0, tb = row[2] || 0;
      var item = {
        name: pair[0],
        gua: pair[1],
        grades: [1, 2, 3].filter(function (g) { return gb & (1 << (g - 1)); }),
        terms: SEMS.filter(function (_t, i) { return tb & (1 << i); }),
        conditional: Boolean(row[3]),
        actualClassStatus: verPos[idx] ? 'verified_opened' : 'unverified'
      };
      var refs = refMap[String(idx)] || [];
      if (verPos[idx]) {
        item.actualClassMatchScope = 'exact_cohort_term';
      } else if (refs.length) {
        item.actualClassMatchScope = 'reference_other_cohort_or_term';
        item.otherTermObservations = refs;
      }
      if (row[4] != null && row[4] !== '') { item.credit = row[4]; item.creditConfirmed = true; }
      if (row[5]) item.group = row[5];
      if (row[6] != null) item.pickLimit = row[6];
      return item;
    });
  }

  function resolveSubjectsForCohort(school, cohortYear) {
    if (!school) return { cohortUsed: null, subjects: [], isFallbackCohort: false, dataStatus: 'needs_manual' };
    var cy = cohortYear ? String(cohortYear) : (school.cohortYear ? String(school.cohortYear) : null);
    if (cy && school.versions && school.versions[cy] && Array.isArray(school.versions[cy].subs)) {
      return {
        cohortUsed: cy,
        subjects: decodeCompactSubs(school, school.versions[cy].subs, school.versions[cy].neis),
        isFallbackCohort: false,
        dataStatus: school.versions[cy].st || school.versions[cy].dataStatus || school.dataStatus
      };
    }
    var baseCohort = school.cohortYear ? String(school.cohortYear) : null;
    var fallback = Boolean(cy && baseCohort && cy !== baseCohort);
    return {
      cohortUsed: baseCohort,
      subjects: school.subjects || [],
      isFallbackCohort: fallback,
      dataStatus: school.dataStatus
    };
  }

  function buildSubjectIndex(subjects) {
    var map = {};
    for (var i = 0; i < (subjects || []).length; i++) {
      var sub = subjects[i];
      if (!sub || !sub.name) continue;
      var k = keyOf(sub.name);
      if (k && !map[k]) map[k] = sub;
    }
    return map;
  }

  function isCoverageCompleteFor(school, subjectGroup, resolvedCohort) {
    if (!school || school.dataStatus !== 'verified') {
      return { ok: false, reason: 'school_data_' + (school ? (school.dataStatus || 'missing') : 'missing') };
    }
    if (resolvedCohort && resolvedCohort.isFallbackCohort) {
      return { ok: false, reason: 'fallback_cohort_unverified' };
    }
    if (resolvedCohort && resolvedCohort.dataStatus && resolvedCohort.dataStatus !== 'verified') {
      return { ok: false, reason: 'cohort_version_' + resolvedCohort.dataStatus };
    }
    var cov = school.coverageScope;
    if (!cov) {
      return { ok: false, reason: 'coverage_scope_missing' };
    }
    if (cov.completeness !== 'full' || cov.cohortConfirmed !== true) {
      return { ok: false, reason: 'incomplete_coverage_scope' };
    }
    if (Array.isArray(cov.coveredGrades) && cov.coveredGrades.length > 0) {
      if (cov.coveredGrades.indexOf(1) === -1 || cov.coveredGrades.indexOf(2) === -1 || cov.coveredGrades.indexOf(3) === -1) {
        return { ok: false, reason: 'incomplete_covered_grades' };
      }
    }
    if (cov.sourceCoverageEvidence !== undefined) {
      var ev = cov.sourceCoverageEvidence;
      if (!ev || ev.hasSourceFile !== true || ev.allGradesHaveTerms !== true || ev.allCoreGroupsPresent !== true || ev.noTruncationFlag !== true || (ev.grade1CoreGroupsCount != null && ev.grade1CoreGroupsCount < 2)) {
        return { ok: false, reason: 'insufficient_source_coverage_evidence' };
      }
    }
    if (subjectGroup && Array.isArray(cov.coveredGroups) && cov.coveredGroups.length > 0) {
      var mapped = subjectGroup === '체육' || subjectGroup === '예술' ? '체육·예술' : subjectGroup;
      if (cov.coveredGroups.indexOf(subjectGroup) === -1 && cov.coveredGroups.indexOf(mapped) === -1) {
        return { ok: false, reason: 'outside_covered_groups' };
      }
    }
    return { ok: true, reason: 'full_coverage_verified' };
  }

  function findCrosswalkNotes(token, subjIndex) {
    var k = keyOf(token);
    var entry = state.masterByKey[k];
    var hints = [];
    // 1. target에 연결된 crosswalk 확인
    if (entry && Array.isArray(entry.crosswalk)) {
      for (var i = 0; i < entry.crosswalk.length; i++) {
        var cw = entry.crosswalk[i];
        var relName = cw.targetName || '';
        var hit = relName ? subjIndex[keyOf(relName)] : null;
        if (hit) {
          hints.push({
            relation: cw.relation || 'partial_overlap',
            autoSatisfied: Boolean(cw.autoSatisfied && cw.relation === 'exact_equivalent'),
            matchedName: hit.name,
            note: cw.note || '교육과정 개정 전·후 부분 대응(동일 과목 자동 인정 안 됨)'
          });
        }
      }
    }
    // 2. 반대로 학교 개설 과목의 crosswalk가 target을 가리키는 경우
    var skeys = Object.keys(subjIndex);
    for (var j = 0; j < skeys.length; j++) {
      var me = state.masterByKey[skeys[j]];
      if (!me || !Array.isArray(me.crosswalk)) continue;
      for (var m = 0; m < me.crosswalk.length; m++) {
        var mcw = me.crosswalk[m];
        if (entry && mcw.targetId === entry.serviceSubjectId) {
          hints.push({
            relation: mcw.relation || 'partial_overlap',
            autoSatisfied: Boolean(mcw.autoSatisfied && mcw.relation === 'exact_equivalent'),
            matchedName: subjIndex[skeys[j]].name,
            note: mcw.note || '교육과정 개정 간 부분 대응 참고(자동 대체 인정 불가)'
          });
        }
      }
    }
    return hints;
  }

  function evaluateGroupToken(groupToken, school, subjIndex) {
    var k = keyOf(groupToken);
    var kws = GROUPS[k];
    if (!kws) return null;
    var hits = [];
    var skeys = Object.keys(subjIndex);
    for (var i = 0; i < skeys.length; i++) {
      var sk = skeys[i];
      for (var j = 0; j < kws.length; j++) {
        if (sk === kws[j] || (kws[j].length >= 3 && sk.indexOf(kws[j]) !== -1)) {
          hits.push(subjIndex[sk]);
          break;
        }
      }
    }
    if (!hits.length) return null;
    var allCond = hits.every(function (h) { return Boolean(h.conditional); });
    var hasExact = hits.some(function (h) { return h.actualClassStatus === 'verified_opened'; });
    var firstRef = hits.find(function (h) { return Array.isArray(h.otherTermObservations) && h.otherTermObservations.length > 0; });
    return {
      matched: true,
      isGroupMatch: true,
      matchedName: groupToken + ' 교과 개설 과목',
      examples: hits.slice(0, 4).map(function (h) { return h.name; }),
      conditional: allCond,
      actualClassStatus: hasExact ? 'verified_opened' : 'unverified',
      actualClassMatchScope: hasExact ? 'exact_cohort_term' : (firstRef ? 'reference_other_cohort_or_term' : null),
      otherTermObservations: firstRef ? firstRef.otherTermObservations.slice(0, 3) : [],
      grades: [],
      terms: [],
      group: null,
      pickLimit: null,
      provenance: hits[0].provenance || null
    };
  }

  function resolveSubjectToken(token, school, opts) {
    opts = opts || {};
    var resolvedCohort = resolveSubjectsForCohort(school, opts.cohortYear);
    var subjIndex = buildSubjectIndex(resolvedCohort.subjects);
    var alternatives = String(token || '').split('/').map(function (t) { return t.trim(); }).filter(Boolean);
    if (!alternatives.length) alternatives = [String(token || '')];

    var altResults = [];
    for (var i = 0; i < alternatives.length; i++) {
      var alt = alternatives[i];
      var k = keyOf(alt);
      var hit = subjIndex[k] || null;
      var groupHit = !hit ? evaluateGroupToken(alt, school, subjIndex) : null;
      var cwHints = !hit && !groupHit ? findCrosswalkNotes(alt, subjIndex) : [];
      var exactCw = null;
      for (var c = 0; c < cwHints.length; c++) {
        if (cwHints[c].relation === 'exact_equivalent' && cwHints[c].autoSatisfied) {
          exactCw = cwHints[c];
          break;
        }
      }

      if (hit) {
        altResults.push({
          token: alt,
          offeringStatus: 'offered_confirmed',
          actualClassStatus: hit.actualClassStatus === 'verified_opened' ? 'verified_opened' : 'unverified',
          actualClassMatchScope: hit.actualClassMatchScope || null,
          otherTermObservations: Array.isArray(hit.otherTermObservations) ? hit.otherTermObservations : [],
          conditional: Boolean(hit.conditional),
          matchedName: hit.name,
          serviceSubjectId: hit.serviceSubjectId || null,
          grades: hit.grades || [],
          terms: hit.terms || [],
          credit: hit.credit != null ? hit.credit : null,
          creditConfirmed: Boolean(hit.creditConfirmed),
          group: hit.group || null,
          pickLimit: hit.pickLimit != null ? hit.pickLimit : null,
          crosswalkMatch: null,
          provenance: hit.provenance || { sourceFile: school.sourceFile || '', sourceUrl: school.homepage || '' }
        });
      } else if (groupHit) {
        altResults.push({
          token: alt,
          offeringStatus: 'offered_confirmed',
          actualClassStatus: groupHit.actualClassStatus,
          actualClassMatchScope: groupHit.actualClassMatchScope || null,
          otherTermObservations: groupHit.otherTermObservations || [],
          conditional: groupHit.conditional,
          matchedName: groupHit.matchedName,
          examples: groupHit.examples,
          serviceSubjectId: null,
          grades: [],
          terms: [],
          credit: null,
          creditConfirmed: false,
          group: null,
          pickLimit: null,
          crosswalkMatch: null,
          provenance: groupHit.provenance
        });
      } else if (exactCw) {
        altResults.push({
          token: alt,
          offeringStatus: 'offered_confirmed',
          actualClassStatus: 'unverified',
          conditional: false,
          matchedName: exactCw.matchedName,
          serviceSubjectId: null,
          grades: [],
          terms: [],
          crosswalkMatch: exactCw,
          provenance: { sourceFile: school.sourceFile || '', sourceUrl: school.homepage || '' }
        });
      } else {
        var covCheck = isCoverageCompleteFor(school, inferGroupForToken(alt), resolvedCohort);
        altResults.push({
          token: alt,
          offeringStatus: covCheck.ok ? 'not_offered_confirmed' : 'data_unavailable',
          availabilityReason: covCheck.reason,
          actualClassStatus: 'unverified',
          conditional: false,
          matchedName: alt,
          serviceSubjectId: null,
          grades: [],
          terms: [],
          crosswalkMatch: cwHints.length ? cwHints[0] : null,
          provenance: { sourceFile: (school && school.sourceFile) || '', sourceUrl: (school && school.homepage) || '' }
        });
      }
    }

    // 최선 후보 선정 (offered_confirmed 우선, 그다음 data_unavailable, 마지막 not_offered_confirmed)
    var rank = { offered_confirmed: 0, data_unavailable: 1, not_offered_confirmed: 2 };
    altResults.sort(function (a, b) {
      if (rank[a.offeringStatus] !== rank[b.offeringStatus]) return rank[a.offeringStatus] - rank[b.offeringStatus];
      return (a.conditional ? 1 : 0) - (b.conditional ? 1 : 0);
    });
    var best = altResults[0];
    var remediationAvail = best.offeringStatus !== 'offered_confirmed' || best.conditional;

    return {
      label: token,
      offeringStatus: best.offeringStatus,
      actualClassStatus: best.actualClassStatus,
      actualClassMatchScope: best.actualClassMatchScope || null,
      otherTermObservations: best.otherTermObservations || [],
      conditionalOrConstrained: best.conditional,
      remediationAvailable: remediationAvail,
      availabilityReason: best.availabilityReason || null,
      matchedName: best.matchedName,
      examples: best.examples || null,
      serviceSubjectId: best.serviceSubjectId || null,
      grades: best.grades || [],
      terms: best.terms || [],
      credit: best.credit != null ? best.credit : null,
      creditConfirmed: Boolean(best.creditConfirmed),
      group: best.group || null,
      pickLimit: best.pickLimit != null ? best.pickLimit : null,
      groupExtractionStatus: school ? (school.groupExtractionStatus || 'not_extracted') : 'not_extracted',
      crosswalkMatch: best.crosswalkMatch || null,
      alternatives: altResults.length > 1 ? altResults : null,
      provenance: best.provenance || null
    };
  }

  function summarizeList(items) {
    var counts = {
      total: items.length,
      offeredConfirmed: 0,
      conditional: 0,
      notOfferedConfirmed: 0,
      dataUnavailable: 0,
      actualClassVerified: 0,
      actualClassReferenceOnly: 0
    };
    for (var i = 0; i < items.length; i++) {
      var it = items[i];
      if (it.offeringStatus === 'offered_confirmed') {
        counts.offeredConfirmed++;
        if (it.conditionalOrConstrained) counts.conditional++;
      } else if (it.offeringStatus === 'not_offered_confirmed') {
        counts.notOfferedConfirmed++;
      } else {
        counts.dataUnavailable++;
      }
      if (it.actualClassStatus === 'verified_opened') counts.actualClassVerified++;
      else if (Array.isArray(it.otherTermObservations) && it.otherTermObservations.length > 0) counts.actualClassReferenceOnly++;
    }
    return counts;
  }

  function analyzeSingle(school, uni, unit, opts) {
    opts = opts || {};
    var cohortInfo = resolveSubjectsForCohort(school, opts.cohortYear);
    var coreList = (unit && unit.coreSubjects) || [];
    var recList = (unit && unit.recSubjects) || [];

    var core = coreList.map(function (t) { return resolveSubjectToken(t, school, opts); });
    var rec = recList.map(function (t) { return resolveSubjectToken(t, school, opts); });

    var availYears = uni && uni.byAdmissionYear ? Object.keys(uni.byAdmissionYear) : [uni && uni.admissionYear ? String(uni.admissionYear) : '2028'];
    var studentCohort = (opts && opts.cohortYear ? String(opts.cohortYear) : null) || cohortInfo.cohortUsed || '2025';
    var admRes = state.policyEngine && state.policyEngine.resolveAdmissionYear
      ? state.policyEngine.resolveAdmissionYear(studentCohort, availYears)
      : { resolvedAdmissionYear: availYears[0], isReferenceFallback: false };

    return {
      schoolId: school ? school.id : null,
      schoolName: school ? school.name : '',
      schoolDataStatus: school ? school.dataStatus : 'needs_manual',
      coverageScope: school ? school.coverageScope : null,
      groupExtractionStatus: school ? school.groupExtractionStatus : 'not_extracted',
      cohortUsed: cohortInfo.cohortUsed,
      isFallbackCohort: cohortInfo.isFallbackCohort,
      uniId: uni ? uni.id : null,
      uniName: uni ? uni.name : '',
      unitId: unit ? unit.unitId : null,
      unitName: unit ? unit.unit : '',
      admissionResolution: admRes,
      core: core,
      rec: rec,
      coreSummary: summarizeList(core),
      recSummary: summarizeList(rec),
      provenance: {
        schoolCurriculumVersion: (cohortInfo.cohortUsed || '미확인') + '학년도 입학생 편제 (' + (school && school.sourceFile ? school.sourceFile : '공시 파일') + ')',
        schoolSourceUrl: school ? (school.homepage || '') : '',
        universityAdmissionVersion: (admRes.resolvedAdmissionYear || '2028') + '학년도 대입 자료',
        universitySource: unit && unit.provenance ? unit.provenance : (uni ? { sourceTitle: uni.sourceTitle, sourceUrl: uni.sourceUrl, sourcePage: uni.sourcePage, verifiedDate: uni.specDate } : null),
        policyVersion: state.policyEngine && opts.policyVersion ? opts.policyEngine : (admRes.policyVersion || '2026.2')
      }
    };
  }

  function analyzeMultiTarget(school, targets, opts) {
    targets = Array.isArray(targets) ? targets : [];
    var analyses = targets.map(function (t) {
      return analyzeSingle(school, t.uni, t.unit, opts);
    });
    return {
      schoolId: school ? school.id : null,
      schoolName: school ? school.name : '',
      cohortYear: opts && opts.cohortYear ? String(opts.cohortYear) : (school ? school.cohortYear : null),
      targetCount: analyses.length,
      analyses: analyses
    };
  }

  function compareSchools(schools, targets, opts) {
    schools = (Array.isArray(schools) ? schools : []).slice(0, 3);
    targets = Array.isArray(targets) ? targets : [];
    var rows = schools.map(function (sc) {
      var groupCounts = {};
      var subs = sc.subjects || [];
      for (var i = 0; i < subs.length; i++) {
        var g = subs[i].gua || '기타';
        groupCounts[g] = (groupCounts[g] || 0) + 1;
      }
      var targetAnalyses = targets.map(function (t) {
        var res = analyzeSingle(sc, t.uni, t.unit, opts);
        return {
          uniName: res.uniName,
          unitName: res.unitName,
          coreSummary: res.coreSummary,
          recSummary: res.recSummary,
          core: res.core,
          rec: res.rec
        };
      });
      return {
        schoolId: sc.id,
        schoolName: sc.name,
        area: sc.area,
        district: sc.district,
        kind: sc.kind,
        dataStatus: sc.dataStatus,
        coverageScope: sc.coverageScope || null,
        groupExtractionStatus: sc.groupExtractionStatus || 'not_extracted',
        totalSubjects: subs.length,
        groupCounts: groupCounts,
        targetAnalyses: targetAnalyses
      };
    });
    return {
      comparedCount: rows.length,
      targetsCount: targets.length,
      schools: rows
    };
  }

  function reverseSearchSchools(unit, schoolsIndex, matchIndex, subjectsCatalog, opts) {
    opts = opts || {};
    var sortBy = opts.sortBy === 'coverage' ? 'coverage' : 'region_name';
    var areaFilter = opts.area || '';
    var districtFilter = opts.district || '';

    var subjList = Array.isArray(subjectsCatalog) ? subjectsCatalog : (subjectsCatalog && subjectsCatalog.subjects) || [];
    var idByKey = {};
    for (var i = 0; i < subjList.length; i++) {
      idByKey[keyOf(subjList[i].name)] = i;
    }

    function resolveCandidateSids(token) {
      var alts = String(token || '').split('/').map(function (t) { return t.trim(); }).filter(Boolean);
      var out = [];
      for (var j = 0; j < alts.length; j++) {
        var idx = idByKey[keyOf(alts[j])];
        if (idx !== undefined) out.push(idx);
      }
      return out;
    }

    var coreTokens = (unit && unit.coreSubjects) || [];
    var recTokens = (unit && unit.recSubjects) || [];
    var coreSidSets = coreTokens.map(resolveCandidateSids);
    var recSidSets = recTokens.map(resolveCandidateSids);

    var matchSchools = (matchIndex && matchIndex.schools) || matchIndex || {};
    var idxSchools = (schoolsIndex && schoolsIndex.schools) || schoolsIndex || [];

    var results = [];
    for (var s = 0; s < idxSchools.length; s++) {
      var sc = idxSchools[s];
      if (areaFilter && sc.area !== areaFilter) continue;
      if (districtFilter && sc.district !== districtFilter) continue;

      var compact = matchSchools[sc.id] || [];
      var presentMap = {};
      for (var c = 0; c < compact.length; c++) {
        var sid = compact[c][0];
        var condBit = compact[c][2];
        presentMap[sid] = condBit ? 'conditional' : 'offered';
      }

      var coreHits = 0;
      var recHits = 0;
      var conditionalHits = 0;
      for (var k = 0; k < coreSidSets.length; k++) {
        var setK = coreSidSets[k];
        var matched = null;
        for (var p = 0; p < setK.length; p++) {
          if (presentMap[setK[p]]) {
            matched = presentMap[setK[p]];
            if (matched === 'offered') break;
          }
        }
        if (matched) {
          coreHits++;
          if (matched === 'conditional') conditionalHits++;
        }
      }
      for (var r = 0; r < recSidSets.length; r++) {
        var setR = recSidSets[r];
        var matchedR = null;
        for (var q = 0; q < setR.length; q++) {
          if (presentMap[setR[q]]) {
            matchedR = presentMap[setR[q]];
            if (matchedR === 'offered') break;
          }
        }
        if (matchedR) {
          recHits++;
          if (matchedR === 'conditional') conditionalHits++;
        }
      }

      // 순위/점수 없이 사실 수치만 적재
      results.push({
        id: sc.id,
        name: sc.name,
        area: sc.area,
        district: sc.district,
        kind: sc.kind,
        dataStatus: sc.dataStatus,
        cov: sc.cov || (sc.dataStatus === 'verified' ? 'F' : (sc.dataStatus === 'partial' ? 'P' : 'N')),
        subjCount: sc.subjCount || 0,
        coreOfferedCount: coreHits,
        coreTotal: coreTokens.length,
        recOfferedCount: recHits,
        recTotal: recTokens.length,
        conditionalCount: conditionalHits
      });
    }

    function cmpRegionName(a, b) {
      var c1 = String(a.area || '').localeCompare(String(b.area || ''), 'ko');
      if (c1 !== 0) return c1;
      var c2 = String(a.district || '').localeCompare(String(b.district || ''), 'ko');
      if (c2 !== 0) return c2;
      return String(a.name || '').localeCompare(String(b.name || ''), 'ko');
    }

    if (sortBy === 'coverage') {
      results.sort(function (a, b) {
        var dCore = b.coreOfferedCount - a.coreOfferedCount;
        if (dCore !== 0) return dCore;
        var dRec = b.recOfferedCount - a.recOfferedCount;
        if (dRec !== 0) return dRec;
        return cmpRegionName(a, b);
      });
    } else {
      results.sort(cmpRegionName);
    }

    return {
      sortBy: sortBy,
      totalCount: results.length,
      schools: results
    };
  }

  function diffCohorts(school, yearA, yearB, vdict) {
    if (!school) return null;
    function getSubs(yr) {
      var y = String(yr);
      if (String(school.cohortYear) === y) return school.subjects || [];
      var ver = school.versions && school.versions[y];
      if (!ver) return null;
      var subs = ver.subs || [];
      // vdict 정수 인덱스 배열 형식 지원 ([sid, gradeMask, cond, credit])
      if (subs.length && typeof subs[0][0] === 'number' && Array.isArray(vdict)) {
        return subs.map(function (row) {
          var meta = vdict[row[0]] || {};
          return { name: meta.name || meta[0] || String(row[0]), gua: meta.gua || '', credit: row[3] || null };
        });
      }
      return subs;
    }

    var aSubs = getSubs(yearA);
    var bSubs = getSubs(yearB);
    if (!aSubs || !bSubs) {
      return {
        status: 'unavailable',
        yearA: String(yearA),
        yearB: String(yearB),
        availableYears: school.cohortYears || (school.cohortYear ? [String(school.cohortYear)] : []),
        added: [],
        removed: [],
        persisted: [],
        changed: []
      };
    }

    var mapA = {}, mapB = {};
    aSubs.forEach(function (s) { if (s && s.name) mapA[keyOf(s.name)] = s; });
    bSubs.forEach(function (s) { if (s && s.name) mapB[keyOf(s.name)] = s; });

    var added = [], removed = [], persisted = [], changed = [];
    Object.keys(mapB).forEach(function (k) {
      if (!mapA[k]) added.push(mapB[k].name);
      else {
        persisted.push(mapB[k].name);
        var aTerms = (mapA[k].terms || []).join(',');
        var bTerms = (mapB[k].terms || []).join(',');
        if (mapA[k].credit !== mapB[k].credit || aTerms !== bTerms) {
          changed.push({
            name: mapB[k].name,
            before: { credit: mapA[k].credit || null, terms: mapA[k].terms || [] },
            after: { credit: mapB[k].credit || null, terms: mapB[k].terms || [] }
          });
        }
      }
    });
    Object.keys(mapA).forEach(function (k) {
      if (!mapB[k]) removed.push(mapA[k].name);
    });

    return {
      status: 'compared',
      yearA: String(yearA),
      yearB: String(yearB),
      added: added.sort(),
      removed: removed.sort(),
      persistedCount: persisted.length,
      changed: changed
    };
  }

  function diffAdmissionYears(uni, unitIdOrName, yearA, yearB) {
    if (!uni) return null;
    var byY = uni.byAdmissionYear || {};
    var yA = String(yearA);
    var yB = String(yearB);
    var hasA = Boolean(byY[yA]);
    var hasB = Boolean(byY[yB]);
    if (!hasA || !hasB) {
      return {
        status: 'single_year_only',
        availableYears: Object.keys(byY),
        requestedYears: [yA, yB],
        notice: '요청한 대입년도 중 원문 자료가 확보되지 않은 연도가 있어 단일 연도 기준만 제공합니다.'
      };
    }
    var aInfo = byY[yA];
    var bInfo = byY[yB];
    return {
      status: 'compared',
      yearA: yA,
      yearB: yB,
      uniName: uni.name,
      unitIdOrName: unitIdOrName,
      before: aInfo,
      after: bInfo,
      unitsCountDelta: (bInfo.unitsCount || 0) - (aInfo.unitsCount || 0)
    };
  }

  var MatchEngine = {
    init: init,
    keyOf: keyOf,
    norm: norm,
    resolveSubjectToken: resolveSubjectToken,
    analyzeSingle: analyzeSingle,
    analyzeMultiTarget: analyzeMultiTarget,
    compareSchools: compareSchools,
    reverseSearchSchools: reverseSearchSchools,
    diffCohorts: diffCohorts,
    diffAdmissionYears: diffAdmissionYears
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = MatchEngine;
  } else {
    global.MatchEngine = MatchEngine;
  }
})(typeof window !== 'undefined' ? window : globalThis);
