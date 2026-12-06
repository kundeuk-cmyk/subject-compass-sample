/* 데이터 로더 — 경량 색인(data/schools_index.json)으로 목록을 만들고,
   학교 상세(과목·학생 수·출처)는 시도별 파일(data/schools/{sido}.json)에서 그때그때 읽는다.
   전국 규모(1,800여 교)에서도 첫 화면이 가볍게 뜨도록 나눈 구조다. */
(function (global) {
  'use strict';

  var Data = {
    loaded: false,
    schools: [],
    universities: [],
    subjects: { subjects: [] },
    meta: { schools: {}, universities: {} },
    bySchoolId: {},
    byUniId: {},
    detail: {
      area: 'all',
      district: 'all',
      kind: 'all',
      q: ''
    },
    remediation: null,
    areaCache: {},      /* 시도 → 로딩 Promise (중복 요청 방지) */
    matchReady: null,   /* 매칭 색인(data/match_index.json) 로딩 Promise */
    _areaOfDistrict: null
  };

  /* 한글 초성 — 'ㄱㅁ' 같은 초성 검색을 위해 색인에 함께 넣는다 */
  var CHO = 'ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ';
  function chosung(str) {
    var out = '';
    for (var i = 0; i < str.length; i++) {
      var c = str.charCodeAt(i);
      if (c >= 0xAC00 && c <= 0xD7A3) out += CHO.charAt(Math.floor((c - 0xAC00) / 588));
      else out += str.charAt(i);
    }
    return out;
  }
  Data.chosung = chosung;

  function fetchJson(url) {
    return fetch(url, { cache: 'no-cache' }).then(function (r) {
      if (!r.ok) throw new Error(url + ' ' + r.status);
      return r.json();
    });
  }

  function searchText(sc) {
    return [
      sc.name, sc.address, chosung(sc.name), chosung(sc.name.replace(/\s+/g, '')),
      sc.name.replace(/외국어고등학교$/, '외고')
             .replace(/국제고등학교$/, '국제고')
             .replace(/과학고등학교$/, '과학고')
             .replace(/영재학교$/, '영재')
             .replace(/여자고등학교$/, '여고')
             .replace(/고등학교$/, '고')
             .replace(/고등학교/, '고'),
      sc.name.replace(/\s+/g, ''),
      sc.name.replace('외국어고등학교', '외고').replace(/여자고등학교$/, '여고'),
      sc.area || '', sc.district || '', (sc.area || '') + ' ' + (sc.district || '')
    ].join(' ').toLowerCase();
  }

  function prep(sc) {
    if (!sc._search) sc._search = searchText(sc);
    if (!sc._subjKeys) sc._subjKeys = {};
    return sc;
  }

  /* 색인만으로 매칭·역방향 조회가 되도록 압축 과목 색인을 붙인다 */
  Data.loadMatchIndex = function () {
    return fetchJson('data/match_index.json').then(function (mi) {
      var dict = (Data.subjects && Data.subjects.subjects) || [];
      var names = [], keys = [];
      for (var i = 0; i < dict.length; i++) {
        names[i] = dict[i].name;
        keys[i] = global.Match ? global.Match.keyOf(dict[i].name) : dict[i].name;
      }
      var byId = Data.bySchoolId;
      Object.keys(mi.schools || {}).forEach(function (id) {
        var sc = byId[id];
        if (!sc) return;
        var map = {};
        (mi.schools[id] || []).forEach(function (row) {
          var nm = names[row[0]];
          if (!nm) return;
          var g = [];
          if (row[1] & 1) g.push(1);
          if (row[1] & 2) g.push(2);
          if (row[1] & 4) g.push(3);
          map[keys[row[0]]] = { name: nm, grades: g, conditional: !!row[2] };
        });
        sc._subjKeys = map;
      });
      Data.matchIndexLoaded = true;
      return true;
    }).catch(function (e) {
      console.warn('매칭 색인을 불러오지 못했습니다', e);
      return false;
    });
  };

  Data.load = function () {
    return Promise.all([
      fetchJson('data/schools_index.json'),
      fetchJson('data/universities.json'),
      fetchJson('data/subjects.json').catch(function () { return { subjects: [] }; }),
      fetchJson('data/remediation.json').catch(function () { return { institutions: [], meta: {} }; })
    ]).then(function (res) {
      var s = res[0], u = res[1];
      Data.subjects = res[2] || { subjects: [] };
      Data.remediation = res[3] || { institutions: [], meta: {} };
      if (global.Remediation) global.Remediation.set(Data.remediation);
      Data.schools = (s.schools || []).map(function (sc) { return prep(sc); });
      Data.meta.schools = s.meta || {};
      Data.universities = u.universities || [];
      Data.meta.universities = u.meta || {};

      Data.schools.forEach(function (sc) { Data.bySchoolId[sc.id] = sc; });

      Data.universities.forEach(function (uni) {
        if (uni.id) Data.byUniId[uni.id] = uni;
        uni._unitIndex = {};
        (uni.units || []).forEach(function (unit, i) {
          uni._unitIndex[unit.unit + '|' + i] = unit;
        });
      });

      Data.loaded = true;
      /* 과목 색인은 뒤이어 조용히 받는다(역방향·매칭은 이 색인으로 계산) */
      Data.matchReady = Data.loadMatchIndex();
      return Data;
    });
  };

  function areaSlug(area) {
    var m = Data.meta.schools.areaSlug || {};
    return m[area] || '';
  }

  /* 시도별 상세(과목·학생 수·출처)를 그때 읽어 색인 항목에 합친다 */
  Data.ensureArea = function (area) {
    if (!area || !areaSlug(area)) return Promise.resolve([]);
    if (Data.areaCache[area]) return Data.areaCache[area];
    var url = 'data/schools/' + areaSlug(area) + '.json';
    Data.areaCache[area] = fetchJson(url).then(function (doc) {
      var vdict = doc.vdict || [];
      (doc.schools || []).forEach(function (full) {
        var sc = Data.bySchoolId[full.id];
        if (!sc) {
          sc = prep(full);
          sc._detail = true;
          sc._vdict = vdict;
          Data.schools.push(sc);
          Data.bySchoolId[full.id] = sc;
          return;
        }
        Object.keys(full).forEach(function (k) {
          if (k !== 'subjects') sc[k] = full[k];
        });
        sc._vdict = vdict;
        sc._dec = null;
        sc.subjects = full.subjects || [];
        sc._detail = true;
        var map = {};
        sc.subjects.forEach(function (x) {
          map[global.Match ? global.Match.keyOf(x.name) : x.name] = {
            name: x.name, grades: x.grades || [], conditional: !!x.conditional
          };
        });
        sc._subjKeys = map;
      });
      return doc.schools || [];
    }).catch(function (e) {
      delete Data.areaCache[area];
      throw e;
    });
    return Data.areaCache[area];
  };

  Data.ensureSchool = function (id) {
    var sc = Data.bySchoolId[id];
    if (!sc) return Promise.resolve(null);
    if (sc._detail || String(id).indexOf('pdf:') === 0) return Promise.resolve(sc);
    var ready = Data.matchReady || Promise.resolve(false);
    return ready.then(function () { return Data.ensureArea(sc.area); }).then(function () {
      return Data.bySchoolId[id] || null;
    });
  };

  Data.isDetail = function (id) {
    var sc = Data.bySchoolId[id];
    return !!(sc && (sc._detail || String(id).indexOf('pdf:') === 0));
  };

  Data.schoolsFiltered = function () {
    var d = Data.detail;
    var q = (d.q || '').trim().toLowerCase();
    return Data.schools.filter(function (s) {
      if (s._uploaded) return true;
      if (d.area !== 'all' && s.area !== d.area) return false;
      if (d.district !== 'all' && s.district !== d.district) return false;
      if (d.kind !== 'all' && s.kind !== d.kind) return false;
      if (q && s._search.indexOf(q) === -1) return false;
      return true;
    });
  };

  /* 역방향(E2) 조회용 — 지역·유형 필터만 적용 */
  Data.reverseSchools = function (f) {
    f = f || {};
    return Data.schools.filter(function (s) {
      if (f.area && f.area !== 'all' && s.area !== f.area) return false;
      if (f.district && f.district !== 'all' && s.district !== f.district) return false;
      if (f.kind && f.kind !== 'all' && s.kind !== f.kind) return false;
      return true;
    });
  };

  Data.areas = function () {
    var order = Data.meta.schools.areaOrder || [];
    var cnt = Data.meta.schools.areaCount || {};
    var out = [];
    order.forEach(function (a) {
      if (cnt[a]) out.push({ key: a, count: cnt[a] });
    });
    /* 색인에 없는 지역(업로드 등)은 뒤에 붙인다 */
    Object.keys(cnt).forEach(function (a) {
      if (order.indexOf(a) === -1) out.push({ key: a, count: cnt[a] });
    });
    return out;
  };

  Data.districts = function (area) {
    var groups = Data.meta.schools.districtGroups || {};
    var counts = {};
    Data.schools.forEach(function (s) {
      if (area !== 'all' && s.area !== area) return;
      counts[s.district] = (counts[s.district] || 0) + 1;
    });
    var keys = (area !== 'all' && groups[area]) ? groups[area].slice() : Object.keys(counts);
    return keys.filter(function (k) { return counts[k]; })
      .sort(function (a, b) { return a.localeCompare(b, 'ko'); })
      .map(function (k) { return { key: k, count: counts[k] }; });
  };

  /* 지역 키 → 시·도 (필터 한 줄에 지역명을 함께 보여 주기 위해) */
  Data.areaOfDistrict = function (district) {
    if (!district) return '';
    if (!Data._areaOfDistrict) {
      var m = {};
      Data.schools.forEach(function (s) { if (s.district && !m[s.district]) m[s.district] = s.area; });
      Data._areaOfDistrict = m;
    }
    return Data._areaOfDistrict[district] || '';
  };

  Data.areaCounts = function () {
    var c = {};
    Data.schools.forEach(function (s) { c[s.area] = (c[s.area] || 0) + 1; });
    return c;
  };

  Data.statusCounts = function () {
    var c = { verified: 0, partial: 0, needs_manual: 0 };
    Data.schools.forEach(function (s) {
      if (c[s.dataStatus] == null) c[s.dataStatus] = 0;
      c[s.dataStatus]++;
    });
    return c;
  };

  Data.statusByArea = function () {
    return Data.meta.schools.statusByArea || {};
  };

  Data.unitCount = function () {
    return Data.universities.reduce(function (n, u) { return n + (u.units || []).length; }, 0);
  };

  Data.findUniversity = function (name) {
    for (var i = 0; i < Data.universities.length; i++) {
      if (Data.universities[i].name === name) return Data.universities[i];
    }
    return null;
  };

  global.Data = Data;
})(window);
