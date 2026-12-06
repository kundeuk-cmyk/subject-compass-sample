(function (global) {
  'use strict';

  /**
   * W3-03: 제약조건 기반 동시 수강 가능성 · 6학기 수강계획 검증 엔진 (DOM 비의존).
   * - 5분류 제약: required(필수), recommended(권장), or(택1/A/B), prerequisite(mandatory/recommended), pickN + 학점
   * - 5상태 결과: feasible | infeasible | conditionally_feasible | indeterminate | search_incomplete
   * - 탐색 예산(maxNodes / maxMs) 초과는 반드시 search_incomplete 반환 (절대 infeasible 단정 금지)
   */
  var TERM_ORDER = { '1-1': 0, '1-2': 1, '2-1': 2, '2-2': 3, '3-1': 4, '3-2': 5 };
  var ROMAN = { 'Ⅰ': '1', 'Ⅱ': '2', 'Ⅲ': '3', 'Ⅳ': '4', 'Ⅴ': '5', 'Ⅵ': '6' };

  var state = {
    subjectsMaster: null,
    masterByKey: {},
    masterById: {},
    policyEngine: null,
    matchEngine: null
  };

  function keyOf(s) {
    return String(s || '')
      .replace(/[\[\(（][^\]\)）]*[\]\)）]/g, ' ')
      .replace(/[ⅠⅡⅢⅣⅤⅥ]/g, function (m) { return ROMAN[m] || m; })
      .replace(/[·ㆍ•,\-–—\s\u00a0\u3000]+/g, '')
      .trim();
  }

  function init(opts) {
    opts = opts || {};
    state.policyEngine = opts.policyEngine || state.policyEngine;
    state.matchEngine = opts.matchEngine || state.matchEngine;
    if (opts.subjectsMaster) {
      state.subjectsMaster = opts.subjectsMaster;
      state.masterByKey = {};
      state.masterById = {};
      (opts.subjectsMaster.subjects || []).forEach(function (e) {
        if (e.serviceSubjectId) state.masterById[e.serviceSubjectId] = e;
        var ks = [keyOf(e.officialName)].concat((e.aliases || []).map(keyOf));
        ks.forEach(function (k) {
          if (k && (!state.masterByKey[k] || e.curriculumRevision === '2022')) {
            state.masterByKey[k] = e;
          }
        });
      });
    }
    return ConstraintEngine;
  }

  var GROUP_MEMBERS = {
    '국어': ['공통국어1', '공통국어2', '화법과언어', '독서와작문', '문학', '주제탐구독서', '문학과영상', '직무의사소통', '독서토론과글쓰기', '매체의사소통', '언어생활탐구', '독서', '화법과작문', '언어와매체'],
    '수학': ['공통수학1', '공통수학2', '대수', '미적분1', '미적분2', '미적분', '기하', '확률과통계', '인공지능수학', '실용수학', '수학과문화', '수학과제탐구', '경제수학', '직무수학'],
    '영어': ['공통영어1', '공통영어2', '영어1', '영어2', '영어독해와작문', '영미문학읽기', '영어발표와토론', '심화영어', '심화영어독해와작문', '직무영어', '진로영어', '영어'],
    '사회': ['통합사회1', '통합사회2', '세계시민과지리', '세계사', '사회와문화', '현대사회와윤리', '한국지리탐구', '도시의미래탐구', '동아시아역사기행', '법과사회', '정치', '경제', '윤리와사상', '인문학과윤리', '국제관계의이해', '사회문제탐구', '금융과경제생활', '윤리문제탐구', '여행지리', '사회문화', '생활과윤리', '한국지리', '세계지리', '동아시아사', '정치와법'],
    '과학': ['통합과학1', '통합과학2', '물리학', '화학', '생명과학', '지구과학', '역학과에너지', '전자기와양자', '물질과에너지', '화학반응의세계', '세포와물질대사', '생물의유전', '행성우주과학', '행성과우주', '지구시스템과학', '과학사', '생활과학탐구', '기후변화와환경생태', '융합과학탐구', '과학과제연구', '과학의역사와문화', '물리학1', '화학1', '생명과학1', '지구과학1', '물리학2', '화학2', '생명과학2', '지구과학2'],
    '한국사': ['한국사1', '한국사2', '한국사'],
    '역사': ['세계사', '한국사1', '한국사2', '동아시아역사기행', '동아시아사', '한국사'],
    '지리': ['세계시민과지리', '한국지리탐구', '여행지리', '도시의미래탐구', '한국지리', '세계지리'],
    '윤리': ['현대사회와윤리', '윤리와사상', '인문학과윤리', '윤리문제탐구', '고전과윤리', '생활과윤리'],
    '제2외국어': ['독일어', '프랑스어', '스페인어', '일본어', '중국어', '러시아어', '아랍어', '베트남어', '이탈리아어', '독일어1', '일본어1', '중국어1'],
    '제2외국어/한문': ['독일어', '프랑스어', '스페인어', '일본어', '중국어', '러시아어', '아랍어', '베트남어', '한문', '한문1', '독일어1', '일본어1', '중국어1'],
    '한문': ['한문', '한문1', '한문고전읽기'],
    '기술': ['기술가정', '로봇과공학세계', '공학일반'],
    '가정': ['기술가정', '가정과학', '생활과학탐구'],
    '체육': ['체육1', '체육2', '체육', '운동과건강', '스포츠과학', '스포츠문화', '스포츠생활'],
    '예술': ['음악', '미술', '연극', '음악연주와창작', '미술창작', '음악감상과비평', '미술감상과비평']
  };

  function decodeVersionSubs(school, rawSubs) {
    var dict = (school && school._vdict) || [];
    var SEMS = ['1-1', '1-2', '2-1', '2-2', '3-1', '3-2'];
    return (rawSubs || []).map(function (row) {
      if (!Array.isArray(row)) return row;
      var pair = dict[row[0]] || ['', '기타'];
      var gb = row[1] || 0, tb = row[2] || 0;
      var item = {
        name: pair[0],
        gua: pair[1],
        grades: [1, 2, 3].filter(function (g) { return gb & (1 << (g - 1)); }),
        terms: SEMS.filter(function (_t, i) { return tb & (1 << i); }),
        conditional: Boolean(row[3])
      };
      if (row[4] != null && row[4] !== '') { item.credit = row[4]; item.creditConfirmed = true; }
      if (row[5]) item.group = row[5];
      if (row[6] != null) item.pickLimit = row[6];
      return item;
    });
  }

  function buildSchoolSubjectMap(school, cohortYear) {
    var subs = (school && school.subjects) || [];
    var cy = cohortYear ? String(cohortYear) : (school && school.cohortYear ? String(school.cohortYear) : null);
    var baseCohort = school && school.cohortYear ? String(school.cohortYear) : null;
    var isFallbackCohort = false;
    var versionStatus = school ? (school.dataStatus || 'needs_manual') : 'needs_manual';
    if (cy && school && school.versions && school.versions[cy] && Array.isArray(school.versions[cy].subs)) {
      subs = decodeVersionSubs(school, school.versions[cy].subs);
      versionStatus = school.versions[cy].st || school.versions[cy].dataStatus || school.dataStatus || 'needs_manual';
    } else if (cy && baseCohort && cy !== baseCohort) {
      isFallbackCohort = true;
    }
    var byKey = {};
    subs.forEach(function (s) {
      if (s && s.name) byKey[keyOf(s.name)] = s;
    });
    return { subs: subs, byKey: byKey, isFallbackCohort: isFallbackCohort, versionStatus: versionStatus };
  }

  function earliestTermIndex(sub) {
    if (!sub) return null;
    if (Array.isArray(sub.terms) && sub.terms.length) {
      var minIdx = 99;
      sub.terms.forEach(function (t) {
        if (TERM_ORDER[t] != null && TERM_ORDER[t] < minIdx) minIdx = TERM_ORDER[t];
      });
      if (minIdx < 99) return minIdx;
    }
    if (Array.isArray(sub.grades) && sub.grades.length) {
      return (Math.min.apply(null, sub.grades) - 1) * 2;
    }
    return null;
  }

  function latestTermIndex(sub) {
    if (!sub) return null;
    if (Array.isArray(sub.terms) && sub.terms.length) {
      var maxIdx = -1;
      sub.terms.forEach(function (t) {
        if (TERM_ORDER[t] != null && TERM_ORDER[t] > maxIdx) maxIdx = TERM_ORDER[t];
      });
      if (maxIdx >= 0) return maxIdx;
    }
    if (Array.isArray(sub.grades) && sub.grades.length) {
      return (Math.max.apply(null, sub.grades) - 1) * 2 + 1;
    }
    return null;
  }

  /**
   * targetRequirements: {
   *   required: ['미적분Ⅰ', '기하', ...],
   *   recommended: ['인공지능 수학', ...],
   *   orGroups: [{ label: '물리/화학 중 1', options: ['물리학', '화학'], pick: 1, severity: 'required'|'recommended' }],
   *   prerequisites: [{ target: '미적분Ⅱ', prereq: '미적분Ⅰ', severity: 'mandatory'|'recommended' }]
   * }
   */
  function analyzeFeasibility(school, targetRequirements, opts) {
    opts = opts || {};
    targetRequirements = targetRequirements || {};
    var maxNodes = opts.maxNodes != null ? Number(opts.maxNodes) : 2500;
    var maxMs = opts.maxMs != null ? Number(opts.maxMs) : 150;
    var startMs = Date.now();

    if (!school) {
      return {
        feasibilityStatus: 'indeterminate',
        timedOut: false,
        nodesExplored: 0,
        conflicts: [],
        warnings: [],
        indeterminateReasons: ['대상 고등학교 정보가 선택되지 않았습니다.'],
        sampleSchedule: []
      };
    }

    var cohortData = buildSchoolSubjectMap(school, opts.cohortYear);
    var byKey = cohortData.byKey;
    var reqList = (targetRequirements.required || []).slice();
    var recList = (targetRequirements.recommended || []).slice();
    var orGroups = (targetRequirements.orGroups || []).slice();
    var customPrereqs = (targetRequirements.prerequisites || []).slice();

    var conflicts = [];
    var warnings = [];
    var indeterminateReasons = [];
    var cov = school.coverageScope;
    var ev = cov && cov.sourceCoverageEvidence;
    var evIncomplete = ev !== undefined && (
      !ev ||
      ev.hasSourceFile !== true ||
      ev.allGradesHaveTerms !== true ||
      ev.allCoreGroupsPresent !== true ||
      ev.noTruncationFlag !== true ||
      (ev.grade1CoreGroupsCount != null && ev.grade1CoreGroupsCount < 2)
    );
    var isIncompleteScope =
      school.dataStatus !== 'verified' ||
      cohortData.isFallbackCohort ||
      (cohortData.versionStatus && cohortData.versionStatus !== 'verified') ||
      !cov ||
      cov.completeness !== 'full' ||
      cov.cohortConfirmed !== true ||
      (Array.isArray(cov.coveredGrades) && cov.coveredGrades.length > 0 &&
        (cov.coveredGrades.indexOf(1) === -1 || cov.coveredGrades.indexOf(2) === -1 || cov.coveredGrades.indexOf(3) === -1)) ||
      evIncomplete;
    var grpExt = school.groupExtractionStatus || 'not_extracted';

    // 1. 필수 / OR / 권장 요건별 개설 후보 확인 (슬래시 'A / B' 자동 OR 그룹화)
    var candidateSlots = []; // each slot: { label, severity, options: [subName...] }

    function resolveCandidateToken(tok, severity) {
      var alts = String(tok || '').split('/').map(function (t) { return t.trim(); }).filter(Boolean);
      var available = [];
      alts.forEach(function (alt) {
        var ak = keyOf(alt);
        var hit = byKey[ak];
        if (hit) available.push(hit);
      });
      if (!available.length && GROUP_MEMBERS[String(tok || '').trim()]) {
        var gKws = GROUP_MEMBERS[String(tok || '').trim()];
        Object.keys(byKey).forEach(function (sk) {
          for (var gi = 0; gi < gKws.length; gi++) {
            if (sk === gKws[gi] || (gKws[gi].length >= 3 && sk.indexOf(gKws[gi]) !== -1)) {
              available.push(byKey[sk]);
              break;
            }
          }
        });
      } else if (!available.length) {
        alts.forEach(function (alt) {
          var gKws2 = GROUP_MEMBERS[alt];
          if (!gKws2) return;
          Object.keys(byKey).forEach(function (sk) {
            for (var gi = 0; gi < gKws2.length; gi++) {
              if (sk === gKws2[gi] || (gKws2[gi].length >= 3 && sk.indexOf(gKws2[gi]) !== -1)) {
                available.push(byKey[sk]);
                break;
              }
            }
          });
        });
      }
      if (!available.length) {
        if (isIncompleteScope) {
          indeterminateReasons.push({
            type: 'data_unavailable',
            subject: tok,
            severity: severity,
            message: tok + ' 과목의 개설 여부를 공시 자료에서 확정할 수 없습니다(' + school.dataStatus + ').'
          });
        } else if (severity === 'required') {
          conflicts.push({
            type: 'not_offered_required',
            subject: tok,
            message: '핵심(필수) 과목 ' + tok + ' 이(가) ' + school.name + ' 편제표에 편성되어 있지 않습니다.'
          });
        } else {
          warnings.push({
            type: 'not_offered_recommended',
            subject: tok,
            message: '권장 과목 ' + tok + ' 은(는) 교내 미편성으로 보완 경로 검토가 필요합니다.'
          });
        }
        return;
      }
      candidateSlots.push({
        label: tok,
        severity: severity,
        options: available
      });
    }

    reqList.forEach(function (tok) { resolveCandidateToken(tok, 'required'); });
    orGroups.forEach(function (og) {
      var available = [];
      (og.options || []).forEach(function (opt) {
        var hit = byKey[keyOf(opt)];
        if (hit) available.push(hit);
      });
      if (!available.length) {
        if (isIncompleteScope) {
          indeterminateReasons.push({ type: 'data_unavailable', subject: og.label, severity: og.severity || 'required', message: og.label + ' 선택 후보 개설 확인 불가' });
        } else {
          conflicts.push({ type: 'or_group_unavailable', subject: og.label, message: (og.label || '선택 조건') + ' 후보 과목이 교내에 편성되지 않았습니다.' });
        }
      } else {
        candidateSlots.push({ label: og.label || available.map(function (a) { return a.name; }).join('/'), severity: og.severity || 'required', options: available });
      }
    });
    recList.forEach(function (tok) { resolveCandidateToken(tok, 'recommended'); });

    // 선택군 추출 미완(not_extracted) 또는 pickLimit===null 인 conditional 과목 확인
    var hasConditionalInRequired = false;
    var hasIndeterminatePick = false;
    candidateSlots.forEach(function (slot) {
      if (slot.severity !== 'required') return;
      slot.options.forEach(function (sub) {
        if (sub.conditional) {
          hasConditionalInRequired = true;
          if (grpExt === 'not_extracted' || (sub.group && sub.pickLimit == null)) {
            hasIndeterminatePick = true;
            indeterminateReasons.push({
              type: 'pick_limit_unconfirmed',
              subject: sub.name,
              group: sub.group || null,
              message: sub.name + ' 과목의 선택군 정원(택N)이 원문에서 확정되지 않아 동시 수강 여부를 단정할 수 없습니다.'
            });
          }
        }
      });
    });

    // 선수과목 규칙 수집 (마스터 + 사용자 정의)
    var prereqRules = customPrereqs.slice();
    Object.keys(state.masterByKey).forEach(function (k) {
      var me = state.masterByKey[k];
      if (!me || !Array.isArray(me.prerequisites) || !me.prerequisites.length) return;
      me.prerequisites.forEach(function (pr) {
        var tgt = state.masterById[pr.targetId];
        if (tgt) {
          prereqRules.push({
            target: me.officialName,
            prereq: tgt.officialName,
            severity: pr.severity || 'recommended'
          });
        }
      });
    });

    // 2. 백트래킹 조합 탐색 (예산 제한 strict check: 초과 시 search_incomplete 반환!)
    var nodesExplored = 0;
    var timedOut = false;
    var bestSolution = null;
    var onlyRequiredSlots = candidateSlots.filter(function (s) { return s.severity === 'required'; });

    function checkScheduleValidity(chosenSubs) {
      // 그룹별 pickLimit 검사
      var groupCounts = {};
      var groupLimits = {};
      var chosenByKey = {};
      var localConflicts = [];
      var localWarnings = [];

      chosenSubs.forEach(function (sub) {
        var sk = keyOf(sub.name);
        chosenByKey[sk] = sub;
        var grpId = sub.group || sub.groupId;
        if (grpId && typeof sub.pickLimit === 'number' && sub.pickLimit > 0) {
          if (!groupCounts[grpId]) groupCounts[grpId] = {};
          groupCounts[grpId][sk] = sub.name;
          groupLimits[grpId] = sub.pickLimit;
        }
      });

      Object.keys(groupCounts).forEach(function (gId) {
        var picked = Object.keys(groupCounts[gId]);
        var lim = groupLimits[gId];
        if (picked.length > lim) {
          localConflicts.push({
            type: 'pick_limit_exceeded',
            group: gId,
            pickLimit: lim,
            subjects: picked.map(function (pk) { return groupCounts[gId][pk]; }),
            message: '선택군(' + gId + ')에서 최대 ' + lim + '과목만 선택할 수 있으나 ' + picked.length + '과목이 동시 요구됩니다.'
          });
        }
      });

      // 선수과목 순서 검사
      prereqRules.forEach(function (pr) {
        var tgtSub = chosenByKey[keyOf(pr.target)];
        if (!tgtSub) return;
        var reqSub = chosenByKey[keyOf(pr.prereq)] || byKey[keyOf(pr.prereq)];
        if (!reqSub) {
          if (pr.severity === 'mandatory') {
            if (isIncompleteScope) {
              localWarnings.push({
                type: 'mandatory_prerequisite_unverified',
                subject: pr.target,
                prerequisite: pr.prereq,
                message: pr.target + ' 필수 선수과목 ' + pr.prereq + ' 개설 여부를 전체 원문 범위에서 확정할 수 없습니다.'
              });
            } else {
              localConflicts.push({
                type: 'mandatory_prerequisite_missing',
                subject: pr.target,
                prerequisite: pr.prereq,
                message: pr.target + ' 필수 선수과목 ' + pr.prereq + ' 이(가) 미편성 또는 미선택입니다.'
              });
            }
          } else {
            localWarnings.push({
              type: 'recommended_prerequisite_missing',
              subject: pr.target,
              prerequisite: pr.prereq,
              message: pr.target + ' 권장 선수과목 ' + pr.prereq + ' 이수 여부를 확인하세요.'
            });
          }
          return;
        }
        var preIdx = earliestTermIndex(reqSub);
        var tgtIdx = latestTermIndex(tgtSub);
        if (preIdx != null && tgtIdx != null && preIdx >= tgtIdx) {
          var msg = pr.target + '(' + (tgtSub.terms || []).join(',') + ')보다 선수과목 ' + pr.prereq + '(' + (reqSub.terms || []).join(',') + ')이 선행 학기에 배치되지 않았습니다.';
          if (pr.severity === 'mandatory') {
            localConflicts.push({ type: 'mandatory_prerequisite_order', subject: pr.target, prerequisite: pr.prereq, message: msg });
          } else {
            localWarnings.push({ type: 'recommended_prerequisite_order', subject: pr.target, prerequisite: pr.prereq, message: msg });
          }
        }
      });

      return { localConflicts: localConflicts, localWarnings: localWarnings };
    }

    function backtrack(idx, chosen) {
      if (timedOut || (bestSolution && bestSolution.warnings.length === 0)) return;
      nodesExplored++;
      if (nodesExplored > maxNodes || (Date.now() - startMs) > maxMs) {
        timedOut = true;
        return;
      }
      if (idx >= onlyRequiredSlots.length) {
        var chk = checkScheduleValidity(chosen);
        if (chk.localConflicts.length === 0) {
          if (!bestSolution || chk.localWarnings.length < bestSolution.warnings.length) {
            bestSolution = { chosen: chosen.slice(), warnings: chk.localWarnings };
          }
        }
        return;
      }
      var slot = onlyRequiredSlots[idx];
      for (var i = 0; i < slot.options.length; i++) {
        chosen.push(slot.options[i]);
        backtrack(idx + 1, chosen);
        chosen.pop();
        if (timedOut || (bestSolution && bestSolution.warnings.length === 0)) return;
      }
    }

    if (conflicts.length === 0 && !hasIndeterminatePick) {
      backtrack(0, []);
      if (!bestSolution && !timedOut && onlyRequiredSlots.length > 0) {
        // 구체적 충돌 사유 기록
        var firstAttempt = onlyRequiredSlots.map(function (s) { return s.options[0]; });
        var detail = checkScheduleValidity(firstAttempt);
        detail.localConflicts.forEach(function (c) { conflicts.push(c); });
        if (!conflicts.length) {
          conflicts.push({ type: 'constraint_conflict', message: '선택군 제한(택N) 또는 필수 선수과목 조건으로 모든 필수 과목을 동시에 이수할 수 없습니다.' });
        }
      }
    }

    // 최종 5상태 결정 (우선순위: timeout → search_incomplete > conflicts → infeasible > indeterminate > warnings/conditional → conditionally_feasible > feasible)
    var status;
    if (timedOut) {
      status = 'search_incomplete';
    } else if (conflicts.length > 0) {
      status = 'infeasible';
    } else if (indeterminateReasons.length > 0) {
      status = 'indeterminate';
    } else if (warnings.length > 0 || (bestSolution && bestSolution.warnings.length > 0) || hasConditionalInRequired) {
      status = 'conditionally_feasible';
      if (bestSolution && bestSolution.warnings.length) {
        warnings = warnings.concat(bestSolution.warnings);
      }
    } else {
      status = 'feasible';
    }

    // 권장 과목도 가능 시 sampleSchedule에 합쳐서 제공
    var scheduleSubs = bestSolution ? bestSolution.chosen.slice() : [];
    if (bestSolution) {
      candidateSlots.forEach(function (s) {
        if (s.severity === 'recommended' && s.options.length) {
          var cand = s.options[0];
          if (!scheduleSubs.some(function (x) { return keyOf(x.name) === keyOf(cand.name); })) {
            var testChk = checkScheduleValidity(scheduleSubs.concat([cand]));
            if (testChk.localConflicts.length === 0) scheduleSubs.push(cand);
            else warnings.push({ type: 'recommended_pick_conflict', subject: cand.name, message: '권장 과목 ' + cand.name + ' 은(는) 선택군 제약으로 필수 과목과 동시 이수 시 충돌합니다.' });
          }
        }
      });
    }

    return {
      feasibilityStatus: status,
      timedOut: timedOut,
      nodesExplored: nodesExplored,
      conflicts: conflicts,
      warnings: warnings,
      indeterminateReasons: indeterminateReasons,
      sampleSchedule: scheduleSubs.map(function (s) {
        return { name: s.name, gua: s.gua, terms: s.terms || [], grades: s.grades || [], credit: s.credit || s.defaultCreditHint || null, group: s.group || null, pickLimit: s.pickLimit != null ? s.pickLimit : null };
      })
    };
  }

  function validatePlan(school, semesterPlan, policyOpts) {
    semesterPlan = semesterPlan || {};
    var byKey = buildSchoolSubjectMap(school, policyOpts && policyOpts.cohortYear).byKey;
    var terms = ['1-1', '1-2', '2-1', '2-2', '3-1', '3-2'];
    var placedMap = {};
    var flatSubjects = [];
    var planErrors = [];
    var planWarnings = [];
    var termGroupPicks = {};

    terms.forEach(function (term) {
      var list = semesterPlan[term] || [];
      termGroupPicks[term] = {};
      list.forEach(function (item) {
        var name = typeof item === 'string' ? item : (item && item.name);
        if (!name) return;
        var k = keyOf(name);
        var schoolSub = byKey[k] || null;
        if (placedMap[k] != null) {
          planWarnings.push({ type: 'duplicate_subject', subject: name, terms: [placedMap[k], term], message: name + ' 과목이 여러 학기에 중복 배치되었습니다.' });
        } else {
          placedMap[k] = term;
        }
        if (school && school.dataStatus === 'verified' && (!school.coverageScope || school.coverageScope.completeness === 'full') && !schoolSub) {
          planWarnings.push({ type: 'unoffered_in_plan', subject: name, term: term, message: name + ' 은(는) 학교 편제표에 없는 과목입니다(공동교육과정 등 외부 이수 필요).' });
        }
        if (schoolSub && schoolSub.group && typeof schoolSub.pickLimit === 'number' && schoolSub.pickLimit > 0) {
          termGroupPicks[term][schoolSub.group] = (termGroupPicks[term][schoolSub.group] || []).concat([name]);
          if (termGroupPicks[term][schoolSub.group].length > schoolSub.pickLimit) {
            planErrors.push({
              type: 'group_pick_exceeded',
              term: term,
              group: schoolSub.group,
              limit: schoolSub.pickLimit,
              subjects: termGroupPicks[term][schoolSub.group],
              message: term + ' 선택군(' + schoolSub.group + ') 제한 ' + schoolSub.pickLimit + '과목 초과'
            });
          }
        }
        var merged = Object.assign({}, schoolSub || {}, typeof item === 'object' ? item : { name: name });
        flatSubjects.push(merged);
      });
    });

    // 선수과목 순서 검증
    Object.keys(state.masterByKey).forEach(function (k) {
      var me = state.masterByKey[k];
      if (!me || !Array.isArray(me.prerequisites)) return;
      var tgtTerm = placedMap[k];
      if (!tgtTerm) return;
      me.prerequisites.forEach(function (pr) {
        var preEntry = state.masterById[pr.targetId];
        if (!preEntry) return;
        var preTerm = placedMap[keyOf(preEntry.officialName)];
        if (!preTerm) {
          planWarnings.push({ type: 'prereq_not_in_plan', subject: me.officialName, prerequisite: preEntry.officialName, severity: pr.severity, message: me.officialName + ' 선수과목(' + preEntry.officialName + ')이 계획에 포함되지 않았습니다.' });
        } else if (TERM_ORDER[preTerm] >= TERM_ORDER[tgtTerm]) {
          planWarnings.push({ type: 'prereq_order_invalid', subject: me.officialName, prerequisite: preEntry.officialName, message: preEntry.officialName + '(' + preTerm + ')을 ' + me.officialName + '(' + tgtTerm + ')보다 앞선 학기에 배치하세요.' });
        }
      });
    });

    var policyCheck = state.policyEngine && state.policyEngine.validateCredits
      ? state.policyEngine.validateCredits(flatSubjects, policyOpts || {})
      : null;

    return {
      isValid: planErrors.length === 0 && (!policyCheck || policyCheck.violations.length === 0),
      errors: planErrors,
      warnings: planWarnings,
      creditValidation: policyCheck,
      totalPlacedSubjects: flatSubjects.length
    };
  }

  function autoFillPlan(school, targetRequirements, existingPlan, opts) {
    var terms = ['1-1', '1-2', '2-1', '2-2', '3-1', '3-2'];
    var plan = {};
    terms.forEach(function (t) { plan[t] = (existingPlan && existingPlan[t] ? existingPlan[t].slice() : []); });
    var byKey = buildSchoolSubjectMap(school, opts && opts.cohortYear).byKey;

    var placedKeys = {};
    terms.forEach(function (t) {
      plan[t].forEach(function (x) { placedKeys[keyOf(typeof x === 'string' ? x : x.name)] = t; });
    });

    var feasibility = analyzeFeasibility(school, targetRequirements, opts);
    var unplaced = [];
    feasibility.sampleSchedule.forEach(function (s) {
      var k = keyOf(s.name);
      if (placedKeys[k]) return;
      var sub = byKey[k] || s;
      var targetTerm = (sub.terms && sub.terms.length) ? sub.terms[0]
        : (sub.grades && sub.grades.length ? (sub.grades[0] + '-1') : '2-1');
      if (TERM_ORDER[targetTerm] == null) targetTerm = '2-1';
      plan[targetTerm].push({
        name: sub.name,
        gua: sub.gua,
        credit: sub.credit != null ? sub.credit : (sub.defaultCreditHint || null),
        creditConfirmed: Boolean(sub.creditConfirmed),
        defaultCreditHint: sub.defaultCreditHint || null
      });
      placedKeys[k] = targetTerm;
    });

    return {
      plan: plan,
      feasibility: feasibility,
      unplaced: unplaced
    };
  }

  var ConstraintEngine = {
    init: init,
    analyzeFeasibility: analyzeFeasibility,
    validatePlan: validatePlan,
    autoFillPlan: autoFillPlan
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = ConstraintEngine;
  } else {
    global.ConstraintEngine = ConstraintEngine;
  }
})(typeof window !== 'undefined' ? window : globalThis);
