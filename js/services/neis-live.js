(function (global) {
  'use strict';

  /**
   * NEIS Open API 브라우저 직접 연동 클라이언트 (선택적 최신 시간표 조회).
   * - 사용자 인증키(dataKey)는 sessionStorage(Store.getSettings().dataKey)에서만 읽으며
   *   오류 메시지, URL, 설정 내보내기 JSON에 절대 노출하지 않는다.
   * - 키 미입력 또는 CORS/네트워크 실패 시 정적 공시 데이터 및 사전 수집 NEIS 데이터를 그대로 유지한다.
   */
  var NEIS_BASE = 'https://open.neis.go.kr/hub/';
  var ROMAN = { 'Ⅰ': '1', 'Ⅱ': '2', 'Ⅲ': '3', 'Ⅳ': '4', 'Ⅴ': '5' };
  var NON_COURSE = [
    '창의적체험활동', '창체', '자율활동', '자치활동', '자율자치', '동아리활동', '동아리',
    '진로활동', '봉사활동', '조례', '종례', '조회', '종회', '점심', '중식', '석식',
    '자습', '자기주도학습', '행사', '토요휴업일', '공휴일', '방학', '시험', '고사',
    '학급활동', '안전교육', '보건교육', '학교스포츠클럽', '스포츠클럽', 'hr'
  ];

  function getSessionKey() {
    if (!global.Store || !global.Store.getSettings) return '';
    return String(global.Store.getSettings().dataKey || '').trim();
  }

  function maskSecret(text, key) {
    var s = String(text || '');
    if (key) s = s.split(key).join('***');
    return s.replace(/KEY=[^&\s]+/gi, 'KEY=***');
  }

  function normKey(s) {
    var out = String(s || '').replace(/[\s·ㆍ・()\[\]]+/g, '');
    Object.keys(ROMAN).forEach(function (k) { out = out.split(k).join(ROMAN[k]); });
    return out.trim();
  }

  function cleanSubjectName(raw) {
    var s = String(raw || '').replace(/\s+/g, ' ').trim();
    if (!s || s === '-' || s === '.' || s === '·') return null;
    s = s.replace(/^(?:\[[^\]]{1,12}\]\s*)+/, '').trim();
    s = s.replace(/\s*\((?:[A-Za-z]|\d+반|[A-Za-z]\d*반|수준별|심화|보충|선택|교과교실|이동|[가-힣]{1,3}반|\d+군)\)\s*$/, '').trim();
    s = s.replace(/^[\d.)]+\s*/, '').trim();
    if (s.length < 2) return null;
    var compact = s.replace(/[\s·ㆍ・()\[\]\-]+/g, '').toLowerCase();
    for (var i = 0; i < NON_COURSE.length; i++) {
      var nw = NON_COURSE[i];
      if (compact === nw || (compact.endsWith(nw) && compact.length <= nw.length + 2)) return null;
    }
    if (/^(토요휴업|중간고사|기말고사|전국연합|모의고사|재량휴업|개교기념)/.test(compact)) return null;
    return s;
  }

  function buildUrl(endpoint, params) {
    var usp = new URLSearchParams();
    Object.keys(params || {}).forEach(function (k) {
      if (params[k] !== undefined && params[k] !== null && params[k] !== '') {
        usp.set(k, String(params[k]));
      }
    });
    return NEIS_BASE + endpoint + '?' + usp.toString();
  }

  function neisFetchJson(endpoint, params, apiKey) {
    var key = String(apiKey || getSessionKey() || '').trim();
    if (!key) {
      return Promise.reject(new Error('NO_API_KEY'));
    }
    var reqParams = Object.assign({}, params, { KEY: key, Type: 'json' });
    var url = buildUrl(endpoint, reqParams);
    return fetch(url, { mode: 'cors' }).then(function (res) {
      if (!res.ok) throw new Error('HTTP_' + res.status);
      return res.json();
    }).catch(function (err) {
      throw new Error(maskSecret(err && err.message ? err.message : 'FETCH_ERROR', key));
    });
  }

  function testConnection(apiKey) {
    var key = String(apiKey || getSessionKey() || '').trim();
    var nowIso = new Date().toISOString().slice(0, 19).replace('T', ' ');
    if (!key) {
      return Promise.resolve({ ok: false, corsSupported: null, code: 'NO_KEY', message: '입력된 NEIS API 키가 없습니다.', checkedAt: nowIso });
    }
    return neisFetchJson('schoolInfo', { pIndex: 1, pSize: 1, SCHUL_NM: '중동고등학교' }, key)
      .then(function (data) {
        if (data && Array.isArray(data.schoolInfo) && data.schoolInfo[1] && Array.isArray(data.schoolInfo[1].row)) {
          var r0 = data.schoolInfo[1].row[0] || {};
          return {
            ok: true,
            corsSupported: true,
            code: 'INFO-000',
            message: '실시간 CORS 연결 성공 (' + (r0.SCHUL_NM || '중동고등학교') + ' · ' + (r0.ATPT_OFCDC_SC_CODE || '') + '/' + (r0.SD_SCHUL_CODE || '') + ')',
            schoolName: r0.SCHUL_NM || '중동고등학교',
            checkedAt: nowIso
          };
        }
        var res = (data && data.RESULT) || {};
        return {
          ok: false,
          corsSupported: true,
          code: res.CODE || 'API_ERROR',
          message: maskSecret(res.MESSAGE || '인증키 또는 응답 오류', key),
          checkedAt: nowIso
        };
      })
      .catch(function (err) {
        var msg = String(err && err.message || 'NETWORK_ERROR');
        var isCorsOrNet = /Failed to fetch|NetworkError|CORS|Load failed/i.test(msg);
        return {
          ok: false,
          corsSupported: isCorsOrNet ? false : null,
          code: isCorsOrNet ? 'CORS_OR_NETWORK_ERROR' : 'REQUEST_FAILED',
          message: maskSecret(msg, key),
          checkedAt: nowIso
        };
      });
  }

  function resolveCodes(school, key) {
    if (school && school.neis && school.neis.mappedStatus === 'ambiguous_mapping') {
      return Promise.reject(new Error('AMBIGUOUS_SCHOOL_MAPPING'));
    }
    if (school && school.neis && school.neis.atptCode && school.neis.schoolCode) {
      return Promise.resolve({ atptCode: school.neis.atptCode, schoolCode: school.neis.schoolCode });
    }
    return neisFetchJson('schoolInfo', { pIndex: 1, pSize: 10, SCHUL_NM: school.name }, key).then(function (data) {
      var rows = (data && Array.isArray(data.schoolInfo) && data.schoolInfo[1] && data.schoolInfo[1].row) || [];
      var exact = rows.filter(function (r) {
        return String(r.SCHUL_NM || '').trim() === String(school.name || '').trim() &&
          (!school.area || String(r.LCTN_SC_NM || '').indexOf(school.area.slice(0, 2)) >= 0);
      });
      if (exact.length > 1 && school.district) {
        var byDist = exact.filter(function (r) {
          return String(r.ORG_RDNMA || '').indexOf(school.district) >= 0;
        });
        if (byDist.length === 1) exact = byDist;
      }
      if (exact.length === 1) {
        return { atptCode: exact[0].ATPT_OFCDC_SC_CODE, schoolCode: exact[0].SD_SCHUL_CODE };
      }
      if (exact.length > 1) throw new Error('AMBIGUOUS_SCHOOL_MAPPING');
      throw new Error('SCHOOL_NOT_FOUND_IN_NEIS');
    });
  }

  function parseTimetableRows(rows) {
    var openedMap = {};
    (rows || []).forEach(function (r) {
      var nm = cleanSubjectName(r.ITRT_CNTNT);
      if (!nm) return;
      var k = normKey(nm);
      if (!k) return;
      if (!openedMap[k]) {
        openedMap[k] = { subjectName: nm, normalizedKey: k, grades: [], terms: [], years: [], observations: [] };
      }
      var e = openedMap[k];
      var ayStr = String(r.AY || '').trim();
      var semStr = String(r.SEM || '').trim();
      var gr = Number(r.GRADE);
      var ayInt = /^\d{4}$/.test(ayStr) ? Number(ayStr) : null;
      var semInt = (semStr === '1' || semStr === '2') ? Number(semStr) : null;
      var grInt = (gr >= 1 && gr <= 3) ? gr : null;
      var conf = (ayInt && grInt) ? 'standard_progression' : 'uncertain';
      var infCoh = (ayInt && grInt) ? (ayInt - (grInt - 1)) : null;
      if (ayStr && e.years.indexOf(ayStr) < 0) e.years.push(ayStr);
      if (grInt && e.grades.indexOf(grInt) < 0) e.grades.push(grInt);
      if (grInt && semInt) {
        var term = grInt + '-' + semInt;
        if (e.terms.indexOf(term) < 0) e.terms.push(term);
      }
      var hasObs = e.observations.some(function (o) {
        return o.ay === ayInt && o.sem === semInt && o.grade === grInt && o.inferredCohort === infCoh;
      });
      if (!hasObs) {
        e.observations.push({ ay: ayInt, sem: semInt, grade: grInt, inferredCohort: infCoh, cohortConfidence: conf });
      }
    });
    return openedMap;
  }

  function matchSchoolCohort(school, openedMap) {
    if (!school || !Array.isArray(school.subjects)) return { exactMatched: 0, refOnly: 0 };
    var cohInt = /^\d{4}$/.test(String(school.cohortYear || '')) ? Number(school.cohortYear) : null;
    var exactMatched = 0, refOnly = 0;
    school.subjects.forEach(function (sub) {
      var hit = openedMap[normKey(sub.name)];
      if (!hit) return;
      var terms = Array.isArray(sub.terms) ? sub.terms : [];
      var exact = cohInt && terms.length && (hit.observations || []).some(function (o) {
        return o.cohortConfidence === 'standard_progression' && o.inferredCohort === cohInt &&
          o.grade && o.sem && terms.indexOf(o.grade + '-' + o.sem) >= 0;
      });
      if (exact) exactMatched++;
      else if ((hit.observations || []).length) refOnly++;
    });
    return { exactMatched: exactMatched, refOnly: refOnly };
  }

  function fetchLiveTimetable(school, apiKey, opts) {
    opts = opts || {};
    var key = String(apiKey || getSessionKey() || '').trim();
    var ay = String(opts.ay || '2026');
    var sem = String(opts.sem || '1');
    var windows = ay === '2026'
      ? (sem === '2' ? [['20261012', '20261016'], ['20261102', '20261106']] : [['20260406', '20260410'], ['20260511', '20260515']])
      : (sem === '2' ? [['20251013', '20251017'], ['20251103', '20251107']] : [['20250407', '20250411'], ['20250512', '20250516']]);

    if (!key) {
      return Promise.resolve({ ok: false, code: 'NO_KEY', message: 'NEIS API 키가 입력되지 않았습니다.' });
    }
    var fetchedAt = new Date().toISOString().slice(0, 19).replace('T', ' ');
    return resolveCodes(school, key).then(function (codes) {
      function tryWindow(idx) {
        if (idx >= windows.length) {
          return {
            ok: false,
            code: 'INFO-200',
            message: ay + '학년도 ' + sem + '학기 시간표 데이터가 아직 NEIS에 공시되지 않았습니다.',
            atptCode: codes.atptCode,
            schoolCode: codes.schoolCode,
            fetchedAt: fetchedAt
          };
        }
        var w = windows[idx];
        return neisFetchJson('hisTimetable', {
          pIndex: 1,
          pSize: 1000,
          ATPT_OFCDC_SC_CODE: codes.atptCode,
          SD_SCHUL_CODE: codes.schoolCode,
          AY: ay,
          SEM: sem,
          TI_FROM_YMD: w[0],
          TI_TO_YMD: w[1]
        }, key).then(function (data) {
          var rows = (data && Array.isArray(data.hisTimetable) && data.hisTimetable[1] && data.hisTimetable[1].row) || [];
          if (!rows.length) {
            if (data && data.RESULT && data.RESULT.CODE && data.RESULT.CODE !== 'INFO-200') {
              return {
                ok: false,
                code: data.RESULT.CODE,
                message: maskSecret(data.RESULT.MESSAGE || 'NEIS API 오류', key),
                fetchedAt: fetchedAt
              };
            }
            return tryWindow(idx + 1);
          }
          var openedMap = parseTimetableRows(rows);
          var cohortSummary = matchSchoolCohort(school, openedMap);
          var subjects = Object.keys(openedMap).map(function (k) { return openedMap[k]; })
            .sort(function (a, b) { return a.subjectName.localeCompare(b.subjectName, 'ko'); });
          return {
            ok: true,
            source: 'NEIS 실시간 조회',
            fetchedAt: fetchedAt,
            ay: ay,
            sem: sem,
            windowUsed: w[0] + '~' + w[1],
            atptCode: codes.atptCode,
            schoolCode: codes.schoolCode,
            rowCount: rows.length,
            openedMap: openedMap,
            cohortMatchSummary: cohortSummary,
            subjects: subjects
          };
        });
      }
      return tryWindow(0);
    }).catch(function (err) {
      return {
        ok: false,
        code: 'FETCH_ERROR',
        message: maskSecret(err && err.message ? err.message : '실시간 조회 실패', key),
        fetchedAt: fetchedAt
      };
    });
  }

  global.NeisLive = {
    normKey: normKey,
    cleanSubjectName: cleanSubjectName,
    testConnection: testConnection,
    fetchLiveTimetable: fetchLiveTimetable
  };
})(typeof window !== 'undefined' ? window : globalThis);
