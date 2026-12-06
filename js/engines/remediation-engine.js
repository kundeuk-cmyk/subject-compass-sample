(function (global) {
  'use strict';

  /**
   * W3-05: 보완 경로 분석 엔진 (DOM/HTML 비의존 순수 데이터 반환).
   * - data/remediation.json 기준 16개 권역(17개 시·도 + 전남광주 매핑) 및 성적 처리 규칙('ㆍ') 제공
   */
  var AREA_ALIASES = {
    '서울특별시': '서울',
    '부산광역시': '부산',
    '대구광역시': '대구',
    '인천광역시': '인천',
    '광주광역시': '광주',
    '전라남도': '전남',
    '대전광역시': '대전',
    '울산광역시': '울산',
    '세종특별자치시': '세종',
    '경기도': '경기',
    '강원특별자치도': '강원',
    '충청북도': '충북',
    '충청남도': '충남',
    '전북특별자치도': '전북',
    '전라북도': '전북',
    '경상북도': '경북',
    '경상남도': '경남',
    '제주특별자치도': '제주'
  };

  var state = {
    remediationData: null,
    policyEngine: null
  };

  function init(remediationData, policyEngine) {
    state.remediationData = remediationData || null;
    state.policyEngine = policyEngine || state.policyEngine;
    return RemediationEngine;
  }

  function normalizeArea(area) {
    var a = String(area || '').trim();
    return AREA_ALIASES[a] || a;
  }

  function getGradePolicyNotice(gradingRuleId, cohortYear) {
    if (state.policyEngine && state.policyEngine.getGradingRule) {
      var delivery = gradingRuleId === 'KR-MOE-2025-OUT-SCHOOL' ? 'out_school' : 'joint_online';
      var r = state.policyEngine.getGradingRule({ cohortYear: cohortYear || '2026', deliveryType: delivery });
      return {
        ruleId: r.ruleId,
        rankGrade: r.rankGrade,
        achievementScale: r.achievementScale,
        note: r.note,
        sources: r.sources || []
      };
    }
    return {
      ruleId: gradingRuleId || 'KR-MOE-2025-JOINT-ONLINE',
      rankGrade: "석차등급 미기재 ('ㆍ' 입력)",
      achievementScale: gradingRuleId === 'KR-MOE-2025-OUT-SCHOOL' ? "미산출 ('ㆍ' 일괄 입력)" : '원점수·과목평균·성취도 산출',
      note: "공동교육과정·온라인학교 및 학교 밖 교육 이수 시 석차등급란에는 'ㆍ'가 기재됩니다.",
      sources: []
    };
  }

  function getRegionGuide(regionOrArea, cohortYear) {
    if (!state.remediationData) {
      throw new Error('RemediationEngine.init(remediationData) must be called first');
    }
    var rem = state.remediationData;
    var normRegion = normalizeArea(regionOrArea);
    var insts = (rem.institutions || []).filter(function (i) { return i.linkStatus !== 'broken'; });
    var nationalPortals = insts.filter(function (i) { return i.region === '전국'; });
    var regionalInsts = insts.filter(function (i) {
      if (!normRegion) return i.region !== '전국';
      return i.region === normRegion;
    });

    var regionsMap = rem.regions || {};
    var regionLinks = [];
    if (normRegion && Array.isArray(regionsMap[normRegion])) {
      regionLinks = regionsMap[normRegion].slice();
    } else if (!normRegion) {
      Object.keys(regionsMap).forEach(function (rk) {
        (regionsMap[rk] || []).forEach(function (item) {
          regionLinks.push(Object.assign({ region: rk }, item));
        });
      });
    }

    // 전남광주 통합 시·도인 경우 광주·전남 개별 링크도 보강
    if (normRegion === '전남광주') {
      ['광주', '전남'].forEach(function (sub) {
        (regionsMap[sub] || []).forEach(function (l) {
          if (!regionLinks.some(function (x) { return x.url === l.url; })) {
            regionLinks.push(l);
          }
        });
      });
    }

    var jointRule = getGradePolicyNotice('KR-MOE-2025-JOINT-ONLINE', cohortYear);
    var outSchoolRule = getGradePolicyNotice('KR-MOE-2025-OUT-SCHOOL', cohortYear);

    return {
      region: normRegion || '전국',
      baseTerm: (rem.meta && rem.meta.baseTerm) || '',
      checkedAt: (rem.meta && rem.meta.checkedAt) || '',
      nationalPortals: nationalPortals,
      regionalInstitutions: regionalInsts,
      regionLinks: regionLinks,
      commonRules: (rem.meta && rem.meta.commonRules) || [],
      gradingNotices: {
        jointOnline: jointRule,
        outSchool: outSchoolRule
      },
      disclaimer: (rem.meta && rem.meta.disclaimer) || ''
    };
  }

  function analyzeGaps(opts) {
    opts = opts || {};
    var guide = getRegionGuide(opts.region || opts.area, opts.cohortYear);
    var missing = Array.isArray(opts.missingSubjects) ? opts.missingSubjects : [];
    var constrained = Array.isArray(opts.constrainedSubjects) ? opts.constrainedSubjects : [];
    var preferredLinks = guide.regionalInstitutions.length ? guide.regionalInstitutions : guide.regionLinks;

    function mapItem(subName, gapReason) {
      return {
        subjectName: typeof subName === 'string' ? subName : (subName.name || subName.label || ''),
        gapType: gapReason, // 'not_offered_confirmed' | 'data_unavailable' | 'conditional_conflict'
        availableModes: ['학교 간 공동교육과정', '시·도 온라인학교', '학교 밖 교육(고교-대학 연계)'],
        primaryPaths: preferredLinks.slice(0, 4).map(function (p) {
          return {
            name: p.name,
            kind: p.kind,
            url: p.url,
            gradingRuleId: p.gradingRuleId || 'KR-MOE-2025-JOINT-ONLINE',
            gradeDisplayNote: p.gradeDisplayNote || guide.gradingNotices.jointOnline.note
          };
        }),
        fallbackPortal: guide.nationalPortals[0] ? guide.nationalPortals[0].url : 'https://www.hscredit.kr/sido',
        gradingNotice: guide.gradingNotices.jointOnline
      };
    }

    var items = missing.map(function (m) {
      var reason = (typeof m === 'object' && m.gapType) ? m.gapType : 'not_offered_confirmed';
      return mapItem(m, reason);
    }).concat(constrained.map(function (c) {
      return mapItem(c, 'conditional_conflict');
    }));

    return {
      region: guide.region,
      totalGapSubjects: items.length,
      items: items,
      guide: guide
    };
  }

  var RemediationEngine = {
    init: init,
    normalizeArea: normalizeArea,
    getRegionGuide: getRegionGuide,
    analyzeGaps: analyzeGaps
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = RemediationEngine;
  } else {
    global.RemediationEngine = RemediationEngine;
  }
})(typeof window !== 'undefined' ? window : globalThis);
