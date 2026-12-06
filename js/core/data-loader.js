(function (global) {
  'use strict';

  /**
   * W4-01: 캐시 기반 데이터 로더 및 분석 엔진 자동 초기화.
   * - 모든 페이지가 필요한 JSON만 지연/병렬 로드하고 메모리 캐시를 공유한다.
   * - pdf:... 가상 학교 ID는 Store.getPdfSchool()을 통해 투명하게 해석한다.
   */
  var cache = {};
  var areaCache = {};
  var policiesReady = false;

  function fetchJson(path) {
    if (cache[path]) return cache[path];
    cache[path] = fetch(path).then(function (r) {
      if (!r.ok) throw new Error('데이터 로드 실패 (' + path + ': HTTP ' + r.status + ')');
      return r.json();
    }).catch(function (err) {
      delete cache[path];
      throw err;
    });
    return cache[path];
  }

  function loadIndex() {
    return fetchJson('data/schools_index.json');
  }

  function loadMatchIndex() {
    return fetchJson('data/match_index.json');
  }

  function loadSubjects() {
    return fetchJson('data/subjects.json');
  }

  function loadSubjectsMaster() {
    return fetchJson('data/subjects_master.json');
  }

  function loadUniversities() {
    return fetchJson('data/universities.json');
  }

  function loadMajorRoadmaps() {
    return fetchJson('data/major_roadmaps.json');
  }

  function loadRemediation() {
    return fetchJson('data/remediation.json');
  }

  function loadChangelog() {
    return fetchJson('data/changelog.json');
  }

  function loadPolicies() {
    return Promise.all([
      fetchJson('data/policy/curriculum_rules.json'),
      fetchJson('data/policy/grading_rules.json'),
      fetchJson('data/policy/cohort_admission_map.json')
    ]).then(function (arr) {
      return { curriculum: arr[0], grading: arr[1], cohortMap: arr[2] };
    });
  }

  function loadSchoolArea(areaName) {
    var slug = (global.Store && global.Store.SLUG && global.Store.SLUG[areaName]) || areaName;
    if (areaCache[slug]) return areaCache[slug];
    areaCache[slug] = fetchJson('data/schools/' + encodeURIComponent(slug) + '.json');
    return areaCache[slug];
  }

  function loadSchoolById(schoolId) {
    if (!schoolId) return Promise.resolve(null);
    if (String(schoolId).indexOf('pdf:') === 0) {
      var pdfSc = global.Store ? global.Store.getPdfSchool() : null;
      return Promise.resolve(pdfSc);
    }
    return loadIndex().then(function (idx) {
      var meta = (idx.schools || []).find(function (s) { return s.id === schoolId; });
      if (!meta) return null;
      return loadSchoolArea(meta.area).then(function (doc) {
        var found = (doc.schools || []).find(function (s) { return s.id === schoolId; }) || null;
        if (found && doc.vdict) found._vdict = doc.vdict;
        return found;
      });
    });
  }

  function ensureEnginesReady() {
    if (policiesReady) return Promise.resolve(true);
    return Promise.all([
      loadPolicies(),
      loadSubjectsMaster(),
      loadRemediation()
    ]).then(function (res) {
      var pol = res[0];
      var master = res[1];
      var rem = res[2];
      if (global.PolicyEngine) global.PolicyEngine.init(pol.curriculum, pol.grading, pol.cohortMap);
      if (global.MatchEngine) global.MatchEngine.init({ subjectsMaster: master, policyEngine: global.PolicyEngine });
      if (global.ConstraintEngine) global.ConstraintEngine.init({ subjectsMaster: master, policyEngine: global.PolicyEngine, matchEngine: global.MatchEngine });
      if (global.GradeEngine) global.GradeEngine.init(pol.grading);
      if (global.RemediationEngine) global.RemediationEngine.init(rem, global.PolicyEngine);
      policiesReady = true;
      return true;
    });
  }

  global.DataLoader = {
    fetchJson: fetchJson,
    loadIndex: loadIndex,
    loadMatchIndex: loadMatchIndex,
    loadSubjects: loadSubjects,
    loadSubjectsMaster: loadSubjectsMaster,
    loadUniversities: loadUniversities,
    loadMajorRoadmaps: loadMajorRoadmaps,
    loadRemediation: loadRemediation,
    loadChangelog: loadChangelog,
    loadPolicies: loadPolicies,
    loadSchoolArea: loadSchoolArea,
    loadSchoolById: loadSchoolById,
    ensureEnginesReady: ensureEnginesReady
  };
})(window);
