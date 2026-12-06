(function (global) {
  'use strict';

  /**
   * W3-01: 다차원 교육정책 평가 엔진 (DOM 비의존).
   * - data/policy/{curriculum_rules, grading_rules, cohort_admission_map}.json 을 기반으로
   *   입학년도·실제 수강학년도·학년·학교유형·교과유형·개설방식·소급 적용을 평가한다.
   */
  var state = {
    curriculumRules: null,
    gradingRules: null,
    cohortMap: null
  };

  var FUSION9_NAMES = {
    '여행지리': true,
    '역사로탐구하는현대세계': true,
    '사회문제탐구': true,
    '금융과경제생활': true,
    '윤리문제탐구': true,
    '기후변화와지속가능한세계': true,
    '과학의역사와문화': true,
    '기후변화와환경생태': true,
    '융합과학탐구': true
  };

  function normKey(s) {
    return String(s || '')
      .replace(/[\s·ㆍ•,\-–—()（）]/g, '')
      .replace(/Ⅰ/g, '1')
      .replace(/Ⅱ/g, '2')
      .replace(/Ⅲ/g, '3')
      .trim();
  }

  function cloneSources(list) {
    var out = [];
    for (var i = 0; i < list.length; i++) {
      if (list[i]) out.push(list[i]);
    }
    return out;
  }

  function ensureInit() {
    if (!state.curriculumRules || !state.gradingRules || !state.cohortMap) {
      throw new Error('PolicyEngine.init(curriculumRules, gradingRules, cohortMap) must be called first');
    }
  }

  function init(curriculumRules, gradingRules, cohortMap) {
    state.curriculumRules = curriculumRules || null;
    state.gradingRules = gradingRules || null;
    state.cohortMap = cohortMap || null;
    return PolicyEngine;
  }

  function normalizeGroup(gua, name) {
    var k = normKey(name);
    if (k.indexOf('한국사') === 0) return '한국사';
    var g = String(gua || '').trim();
    if (g === '국어' || g === '수학' || g === '영어' || g === '한국사' || g === '사회' || g === '과학') return g;
    if (g === '체육' || g === '예술' || g === '체육·예술') return g;
    if (g.indexOf('기술') >= 0 || g.indexOf('정보') >= 0 || g.indexOf('교양') >= 0 || g.indexOf('제2외국어') >= 0 || g.indexOf('한문') >= 0) {
      return '기술·가정/정보/제2외국어/한문/교양';
    }
    return g || '기타';
  }

  function resolveEnrollmentYear(ctx) {
    if (ctx.enrollmentYear) return Number(ctx.enrollmentYear);
    var cohort = Number(ctx.cohortYear || 2025);
    var grade = Number(ctx.grade || 1);
    return cohort + Math.max(0, grade - 1);
  }

  function getCurriculumPolicy(ctx) {
    ensureInit();
    ctx = ctx || {};
    var policies = state.curriculumRules.policies || {};
    var cohort = String(ctx.cohortYear || '2025');
    var grade = ctx.grade != null ? Number(ctx.grade) : null;
    var enrollYear = resolveEnrollmentYear({ cohortYear: cohort, grade: grade, enrollmentYear: ctx.enrollmentYear });
    var schoolKind = String(ctx.schoolKind || '일반고');
    var courseType = String(ctx.courseType || '일반선택');

    var grad = policies.totalGraduationCredits || {};
    var mand = policies.mandatoryCreditsByGroup || {};
    var kme = policies.koreanMathEnglishCap || {};
    var comp = policies.completionRequirements || {};
    var compVersions = comp.versions || [];

    // 2026학년도 이후(2025 입학생의 고2·고3 포함)는 2026.1 개편 적용
    var use2026Comp = enrollYear >= 2026 || (cohort === '2025' && grade != null && grade >= 2);
    var compVer = compVersions[0] || null;
    for (var i = 0; i < compVersions.length; i++) {
      if (use2026Comp && compVersions[i].version === '2026.1') {
        compVer = compVersions[i];
        break;
      }
      if (!use2026Comp && compVersions[i].version === '2025.1') {
        compVer = compVersions[i];
        break;
      }
    }

    var compRule = compVer && compVer.rules ? (compVer.rules[courseType] || compVer.rules['일반선택']) : null;
    var totalSubjectCredits = ctx.totalSubjectCredits != null ? Number(ctx.totalSubjectCredits) : (grad.subjectCredits || 174);
    var baseSubj = kme.baseTotalSubjectCredits || 174;
    var baseCap = kme.baseCapCredits || 81;
    var allowance = Math.max(0, totalSubjectCredits - baseSubj) * (kme.excessSubjectAllowanceRatio != null ? kme.excessSubjectAllowanceRatio : 0.5);

    var is2015Rev = Number(cohort) <= 2024;
    var specialKinds = ['특목', '과학고', '외국어고', '국제고', '예술고', '체육고', '영재학교'];
    var isSpecialSchool = specialKinds.indexOf(schoolKind) >= 0;

    return {
      policyVersion: state.curriculumRules.policyVersion,
      cohortYear: cohort,
      enrollmentYear: String(enrollYear),
      grade: grade,
      schoolKind: schoolKind,
      curriculumRevision: is2015Rev ? '2015' : '2022',
      totalGraduationCredits: is2015Rev ? 204 : (grad.totalCredits || 192),
      subjectCredits: is2015Rev ? 180 : (grad.subjectCredits || 174),
      creativeActivityCredits: is2015Rev ? 24 : (grad.creativeActivityCredits || 18),
      mandatoryTotalCredits: is2015Rev ? 94 : (mand.totalMandatory || 84),
      mandatoryGroups: is2015Rev ? [] : (mand.groups || []),
      mandatoryScopeNote: isSpecialSchool ? (mand.specialSchoolNote || '특목·자율 등 별도 편성 기준 확인 필요') : null,
      isSpecialSchool: isSpecialSchool,
      kmeCap: {
        baseCapCredits: baseCap,
        effectiveCapCredits: baseCap + allowance,
        includedGroups: kme.includedGroups || ['국어', '수학', '영어'],
        excludedGroups: kme.excludedGroups || ['한국사'],
        koreaHistoryExcluded: true
      },
      completionRule: {
        version: compVer ? compVer.version : '2026.1',
        courseType: courseType,
        retroactiveApplied: use2026Comp && cohort === '2025',
        retroactiveNote: compVer ? compVer.retroactiveRule : '',
        minAttendanceRatio: compRule ? compRule.minAttendanceRatio : 0.6667,
        minAchievementRatio: compRule ? compRule.minAchievementRatio : null,
        remediation: compRule ? compRule.remediation : ''
      },
      sources: cloneSources([grad.source, mand.source, kme.source, compVer && compVer.source])
    };
  }

  function validateCredits(planSubjects, opts) {
    ensureInit();
    opts = opts || {};
    var subjects = Array.isArray(planSubjects) ? planSubjects : [];
    var creativeCredits = opts.creativeCredits != null ? Number(opts.creativeCredits) : 18;
    var policy = getCurriculumPolicy(opts);

    var groupCredits = {};
    var totalSubjectCredits = 0;
    var kmeCredits = 0;
    var koreaHistoryCredits = 0;
    var peArtCombinedCredits = 0;
    var techOtherCredits = 0;
    var unconfirmedSubjects = [];

    for (var i = 0; i < subjects.length; i++) {
      var s = subjects[i] || {};
      var hasExplicitCredit = typeof s.credit === 'number' && s.credit > 0;
      var confirmed = s.creditConfirmed !== false && hasExplicitCredit;
      var cr = hasExplicitCredit ? s.credit : (typeof s.defaultCreditHint === 'number' ? s.defaultCreditHint : 0);

      if (!confirmed) {
        unconfirmedSubjects.push(s.name || s.serviceSubjectId || ('과목#' + (i + 1)));
      }
      totalSubjectCredits += cr;
      var ng = normalizeGroup(s.gua || s.subjectGroup, s.name);
      groupCredits[ng] = (groupCredits[ng] || 0) + cr;

      if (ng === '국어' || ng === '수학' || ng === '영어') {
        kmeCredits += cr;
      } else if (ng === '한국사') {
        koreaHistoryCredits += cr;
      } else if (ng === '체육' || ng === '예술' || ng === '체육·예술') {
        peArtCombinedCredits += cr;
      } else if (ng === '기술·가정/정보/제2외국어/한문/교양') {
        techOtherCredits += cr;
      }
    }

    var effectiveKmeCap = policy.kmeCap.baseCapCredits + Math.max(0, totalSubjectCredits - policy.subjectCredits) * 0.5;
    var violations = [];
    var warnings = [];

    if (policy.curriculumRevision === '2022') {
      if (kmeCredits > effectiveKmeCap) {
        violations.push({
          code: 'KME_CAP_EXCEEDED',
          message: '국어·수학·영어 이수학점 합계(' + kmeCredits + '학점)가 상한(' + effectiveKmeCap + '학점, 한국사 제외)을 초과했습니다.',
          actual: kmeCredits,
          limit: effectiveKmeCap
        });
      }
      if (totalSubjectCredits < policy.subjectCredits) {
        warnings.push({
          code: 'SUBJECT_CREDITS_BELOW_174',
          message: '교과 이수학점(' + totalSubjectCredits + '학점)이 기준 ' + policy.subjectCredits + '학점보다 부족합니다.',
          actual: totalSubjectCredits,
          required: policy.subjectCredits
        });
      }
      var totalGrad = totalSubjectCredits + creativeCredits;
      if (totalGrad < policy.totalGraduationCredits) {
        warnings.push({
          code: 'TOTAL_CREDITS_BELOW_192',
          message: '총 이수학점(' + totalGrad + '학점)이 졸업 기준 ' + policy.totalGraduationCredits + '학점 미만입니다.',
          actual: totalGrad,
          required: policy.totalGraduationCredits
        });
      }
      if (!policy.isSpecialSchool) {
        var reqList = policy.mandatoryGroups || [];
        for (var j = 0; j < reqList.length; j++) {
          var req = reqList[j];
          var grpName = req.group;
          var actualCr = groupCredits[grpName] || 0;
          // 데이터에서 체육·예술이 합쳐져 들어온 경우 분리 확인 불가 안내로 분리
          if ((grpName === '체육' || grpName === '예술') && actualCr === 0 && groupCredits['체육·예술'] > 0) {
            if (grpName === '체육' && peArtCombinedCredits < 20) {
              warnings.push({
                code: 'PE_ART_COMBINED_LOW',
                message: '체육·예술 합산(' + peArtCombinedCredits + '학점)이 필수 기준 합계(20학점) 미만입니다.',
                actual: peArtCombinedCredits,
                required: 20
              });
            }
            continue;
          }
          if (actualCr < req.credits) {
            warnings.push({
              code: 'MANDATORY_GROUP_SHORT',
              group: grpName,
              message: grpName + ' 필수 이수학점(' + actualCr + '/' + req.credits + '학점)이 부족합니다.',
              actual: actualCr,
              required: req.credits
            });
          }
        }
      }
    }

    var status = unconfirmedSubjects.length > 0
      ? 'provisional_incomplete'
      : (violations.length > 0 ? 'violation' : (warnings.length > 0 ? 'incomplete_plan' : 'compliant'));

    return {
      status: status,
      policyVersion: policy.policyVersion,
      curriculumRevision: policy.curriculumRevision,
      totalSubjectCredits: totalSubjectCredits,
      creativeCredits: creativeCredits,
      totalCredits: totalSubjectCredits + creativeCredits,
      kmeCredits: kmeCredits,
      koreaHistoryCredits: koreaHistoryCredits,
      effectiveKmeCap: effectiveKmeCap,
      groupCredits: groupCredits,
      unconfirmedCreditsCount: unconfirmedSubjects.length,
      unconfirmedSubjects: unconfirmedSubjects,
      violations: violations,
      warnings: warnings,
      sources: policy.sources
    };
  }

  function findRuleById(id) {
    var list = (state.gradingRules && state.gradingRules.subjectGradingRules) || [];
    for (var i = 0; i < list.length; i++) {
      if (list[i].ruleId === id) return list[i];
    }
    return list[0] || null;
  }

  function getGradingRule(ctx) {
    ensureInit();
    ctx = ctx || {};
    var cohort = String(ctx.cohortYear || '2025');
    var systems = state.gradingRules.systems || {};
    var sysKey = Number(cohort) <= 2024 ? '9tier' : '5tier';
    var sys = systems[sysKey] || systems['5tier'];

    var deliveryType = String(ctx.deliveryType || 'school'); // school | joint_online | out_school
    var master = ctx.subjectMaster || null;
    var name = (master && master.officialName) || ctx.subjectName || '';
    var k = normKey(name);
    var group = (master && master.subjectGroup) || ctx.subjectGroup || '';
    var ctype = (master && master.courseType) || ctx.courseType || '';
    var schoolKind = String(ctx.schoolKind || '일반고');

    var rule = null;
    if (deliveryType === 'out_school') {
      rule = findRuleById('KR-MOE-2025-OUT-SCHOOL');
    } else if (deliveryType === 'joint_online') {
      rule = findRuleById('KR-MOE-2025-JOINT-ONLINE');
    } else if (k.indexOf('과학탐구실험') === 0) {
      rule = findRuleById('KR-MOE-2025-SCI-EXP-NO-RANK');
    } else if (FUSION9_NAMES[k] || (master && master.isRankExcludedFusion9)) {
      rule = findRuleById('KR-MOE-2025-FUSION9-NO-RANK');
    } else if ((group === '체육' || group === '예술' || group === '체육·예술') && ctype !== '전문교과' && schoolKind !== '예술고' && schoolKind !== '체육고') {
      rule = findRuleById('KR-MOE-2025-PE-ART-NO-RANK');
    } else if (group === '교양') {
      rule = findRuleById('KR-MOE-2025-LIBERAL-P');
    } else {
      rule = findRuleById('KR-MOE-2025-COMMON-GENERAL-CAREER');
    }

    var enrolledCount = ctx.enrolledCount != null ? Number(ctx.enrolledCount) : null;
    var threshold = sys.smallClassThreshold != null ? sys.smallClassThreshold : 5;
    var smallClassTriggered = enrolledCount != null && enrolledCount > 0 && enrolledCount <= threshold;

    var isRankComputed = Boolean(rule && rule.isRankComputed);
    if (sysKey === '9tier' && ctype === '진로선택' && deliveryType === 'school') {
      isRankComputed = false;
    }

    return {
      policyVersion: state.gradingRules.policyVersion,
      gradingSystem: sysKey,
      systemLabel: sys.label,
      ruleId: rule ? rule.ruleId : null,
      ruleLabel: rule ? rule.label : '',
      achievementScale: rule ? rule.achievementScale : '',
      rankGrade: (!isRankComputed && rule && rule.rankGrade) ? rule.rankGrade : (sysKey === '9tier' && !isRankComputed ? '성취도 3단계(A·B·C)만 산출' : (rule ? rule.rankGrade : '')),
      isRankComputed: isRankComputed,
      note: rule ? rule.note : '',
      smallClassRule: {
        threshold: threshold,
        enrolledCount: enrolledCount,
        triggered: smallClassTriggered,
        mode: smallClassTriggered ? (sys.smallClassRule && sys.smallClassRule.mode) : null,
        summary: sys.smallClassRule ? sys.smallClassRule.summary : '',
        clause: sys.smallClassRule ? sys.smallClassRule.clause : ''
      },
      sources: cloneSources([sys.source, rule && rule.source])
    };
  }

  function resolveAdmissionYear(cohortYear, availableYears) {
    ensureInit();
    var cohort = String(cohortYear || '2025');
    var mappings = state.cohortMap.mappings || [];
    var row = null;
    for (var i = 0; i < mappings.length; i++) {
      if (String(mappings[i].cohortYear) === cohort) {
        row = mappings[i];
        break;
      }
    }
    var targetYear = row ? String(row.targetAdmissionYear) : String(Number(cohort) + 3);
    var avail = Array.isArray(availableYears) && availableYears.length ? availableYears.map(String) : ['2028'];
    var exact = avail.indexOf(targetYear) >= 0;
    var resolved = targetYear;
    var isReferenceFallback = false;

    if (!exact) {
      var sorted = avail.slice().sort();
      var lower = sorted.filter(function (y) { return y <= targetYear; });
      resolved = lower.length ? lower[lower.length - 1] : sorted[sorted.length - 1];
      isReferenceFallback = true;
    }

    return {
      policyVersion: state.cohortMap.policyVersion,
      cohortYear: cohort,
      targetAdmissionYear: targetYear,
      resolvedAdmissionYear: resolved,
      isExactYearMatch: exact,
      isReferenceFallback: isReferenceFallback,
      universityDataPolicy: row ? row.universityDataPolicy : (isReferenceFallback ? 'exact_or_prior_year_reference' : 'direct_match'),
      curriculumRevision: row ? row.curriculumRevision : (Number(cohort) <= 2024 ? '2015' : '2022'),
      gradingSystem: row ? row.gradingSystem : (Number(cohort) <= 2024 ? '9tier' : '5tier'),
      notice: row ? row.notice : (isReferenceFallback ? (targetYear + '학년도 대입 자료가 없어 ' + resolved + '학년도 참고 기준을 표시합니다.') : ''),
      sources: cloneSources([row && row.source])
    };
  }

  var PolicyEngine = {
    init: init,
    getCurriculumPolicy: getCurriculumPolicy,
    validateCredits: validateCredits,
    getGradingRule: getGradingRule,
    resolveAdmissionYear: resolveAdmissionYear,
    _normalizeGroup: normalizeGroup
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = PolicyEngine;
  } else {
    global.PolicyEngine = PolicyEngine;
  }
})(typeof window !== 'undefined' ? window : globalThis);
