/* 데이터 로더 — data/*.json 을 읽어 색인을 만든다. */
(function (global) {
  'use strict';

  var Data = {
    loaded: false,
    schools: [],
    universities: [],
    subjects: {},
    meta: { schools: {}, universities: {} },
    bySchoolId: {},
    byUniId: {},
    detail: {
      area: 'all',
      district: 'all',
      kind: 'all',
      q: ''
    },
    remediation: null
  };

  function fetchJson(url) {
    return fetch(url, { cache: 'no-cache' }).then(function (r) {
      if (!r.ok) throw new Error(url + ' ' + r.status);
      return r.json();
    });
  }

  Data.load = function () {
    return Promise.all([
      fetchJson('data/schools.json'),
      fetchJson('data/universities.json'),
      fetchJson('data/subjects.json').catch(function () { return { subjects: [] }; }),
      fetchJson('data/remediation.json').catch(function () { return { institutions: [], meta: {} }; })
    ]).then(function (res) {
      var s = res[0], u = res[1];
      Data.subjects = res[2] || { subjects: [] };
      Data.remediation = res[3] || { institutions: [], meta: {} };
      if (global.Remediation) global.Remediation.set(Data.remediation);
      Data.schools = s.schools || [];
      Data.meta.schools = s.meta || {};
      Data.universities = u.universities || [];
      Data.meta.universities = u.meta || {};

      Data.schools.forEach(function (sc) {
        Data.bySchoolId[sc.id] = sc;
        sc._search = [
          sc.name, sc.address,
          sc.name.replace(/외국어고등학교$/, '외고')
                 .replace(/국제고등학교$/, '국제고')
                 .replace(/과학고등학교$/, '과학고')
                 .replace(/영재학교$/, '영재')
                 .replace(/여자고등학교$/, '여고')
                 .replace(/고등학교$/, '고')
                 .replace(/고등학교/, '고'),
          sc.name.replace(/\s+/g, ''),
          sc.name.replace('외국어고등학교', '외고').replace('여자고등학교', '여고')
        ].join(' ').toLowerCase();
        sc._subjKeys = {};
        (sc.subjects || []).forEach(function (x) {
          var k = global.Match.keyOf(x.name);
          sc._subjKeys[k] = { name: x.name, grades: x.grades || [], conditional: !!x.conditional };
        });
      });

      Data.universities.forEach(function (uni) {
        if (uni.id) Data.byUniId[uni.id] = uni;
        uni._unitIndex = {};
        (uni.units || []).forEach(function (unit, i) {
          uni._unitIndex[unit.unit + '|' + i] = unit;
        });
      });

      Data.loaded = true;
      return Data;
    });
  };

  Data.schoolsFiltered = function () {
    var d = Data.detail;
    var q = (d.q || '').trim().toLowerCase();
    return Data.schools.filter(function (s) {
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

  Data.districts = function (area) {
    var set = {};
    Data.schools.forEach(function (s) {
      if (area !== 'all' && s.area !== area) return;
      set[s.district] = (set[s.district] || 0) + 1;
    });
    return Object.keys(set).sort(function (a, b) {
      /* 특목·자사 → 서울 자치구(가나다) → 경기 순 */
      var rank = function (k) {
        if (k === '특목·자사') return 0;
        if (/구$/.test(k)) return 1;
        return 2;
      };
      var ra = rank(a), rb = rank(b);
      if (ra !== rb) return ra - rb;
      return a.localeCompare(b, 'ko');
    }).map(function (k) { return { key: k, count: set[k] }; });
  };

  Data.statusCounts = function () {
    var c = { verified: 0, partial: 0, needs_manual: 0 };
    Data.schools.forEach(function (s) {
      if (c[s.dataStatus] == null) c[s.dataStatus] = 0;
      c[s.dataStatus]++;
    });
    return c;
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
