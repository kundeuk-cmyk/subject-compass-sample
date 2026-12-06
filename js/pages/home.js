(function () {
  'use strict';

  var esc = window.Shell.esc;

  // 레거시 공유 링크(?s=<uuid>&u=...) 무손실 복원 후 planner.html 연결
  function checkLegacyRedirect() {
    var dec = window.UrlCodec.decodeParams(window.location.search);
    if (!dec.schoolId && !(dec.targetTokens && dec.targetTokens.length) && !dec.semesterPlan) {
      return Promise.resolve(false);
    }
    return window.DataLoader.loadUniversities().then(function (unisDoc) {
      var patch = {};
      if (dec.schoolId) patch.selectedSchoolId = dec.schoolId;
      if (dec.cohortYear) patch.cohortYear = dec.cohortYear;
      if (dec.targetTokens && dec.targetTokens.length) {
        patch.targets = window.UrlCodec.resolveTargetsFromTokens(dec.targetTokens, unisDoc);
      }
      if (dec.semesterPlan) {
        var cur = window.Store.getContext().semesterPlan;
        patch.semesterPlan = Object.assign({}, cur, dec.semesterPlan);
      }
      window.Store.updateContext(patch);
      var nextUrl = 'planner.html' + window.location.search;
      window.location.replace(nextUrl);
      return true;
    }).catch(function () {
      return false;
    });
  }

  function renderStats(idx, unisDoc) {
    var schools = idx.schools || [];
    var unis = unisDoc.universities || [];
    var unitTotal = unis.reduce(function (acc, u) { return acc + (u.units ? u.units.length : 0); }, 0);
    var areas = new Set(schools.map(function (s) { return s.area; }).filter(Boolean));
    document.getElementById('statSchools').textContent = schools.length.toLocaleString() + '개교';
    document.getElementById('statUnis').textContent = unis.length.toLocaleString() + '개교';
    document.getElementById('statUnits').textContent = unitTotal.toLocaleString() + '개';
    document.getElementById('statAreas').textContent = areas.size + '개 권역';
  }

  function renderPdfNotice() {
    var pdf = window.Store.getPdfSchool();
    var el = document.getElementById('sessionPdfBanner');
    if (!pdf || !el) return;
    el.hidden = false;
    el.innerHTML = '현재 세션에 업로드된 로컬 편제표가 유지되고 있습니다: <strong>' + esc(pdf.name) +
      '</strong> (' + (pdf.subjects ? pdf.subjects.length : 0) + '과목 추출) · ' +
      '<a href="planner.html">진학 설계에서 바로 사용하기</a>';
  }

  function renderRecent() {
    var box = document.getElementById('homeRecentBox');
    var ctx = window.Store.getContext();
    var scenarios = window.Store.getScenarios();
    var html = [];

    if (ctx.selectedSchoolId || (ctx.targets && ctx.targets.length)) {
      html.push(
        '<div class="banner banner-info">' +
        '<div><strong>진행 중인 설계</strong>: ' + esc(ctx.selectedSchoolName || ctx.selectedSchoolId || '고교 미선택') +
        ' · 희망 모집단위 ' + (ctx.targets ? ctx.targets.length : 0) + '개 (' + esc(ctx.cohortYear || '2026') + ' 입학)</div>' +
        '<div style="margin-top:0.5rem"><a class="btn btn-sm btn-primary" href="planner.html">이어서 설계하기</a></div>' +
        '</div>'
      );
    }

    var bm = window.Store.getBookmarks();
    var rec = window.Store.getRecent();
    if ((bm.schools && bm.schools.length) || (bm.units && bm.units.length)) {
      var bmChips = (bm.schools || []).slice(0, 4).map(function (b) {
        return '<a class="badge badge-offered" href="schools.html?s=' + encodeURIComponent(b.id) + '">' + esc(b.name) + '</a>';
      }).concat((bm.units || []).slice(0, 4).map(function (b) {
        return '<a class="badge badge-actual" href="universities.html?uni=' + encodeURIComponent(b.sub || '') + '">' + esc(b.name) + '</a>';
      }));
      html.push('<div><strong>즐겨찾기(북마크)</strong><div class="row" style="margin-top:0.35rem">' + bmChips.join(' ') + '</div></div>');
    }
    if ((rec.schools && rec.schools.length) || (rec.units && rec.units.length)) {
      var recChips = (rec.schools || []).slice(0, 4).map(function (r) {
        return '<a class="badge badge-unavail" href="schools.html?s=' + encodeURIComponent(r.id) + '">' + esc(r.name) + '</a>';
      }).concat((rec.units || []).slice(0, 3).map(function (r) {
        return '<a class="badge badge-cond" href="universities.html?uni=' + encodeURIComponent(r.sub || '') + '">' + esc(r.name) + '</a>';
      }));
      html.push('<div><strong>최근 조회 고교 · 모집단위</strong><div class="row" style="margin-top:0.35rem">' + recChips.join(' ') + '</div></div>');
    }

    if (!scenarios.length) {
      html.push('<div class="empty-state">저장된 진로 시나리오가 없습니다. 고교와 희망 모집단위를 선택해 시나리오를 저장할 수 있습니다.</div>');
    } else {
      scenarios.slice(0, 4).forEach(function (sc) {
        html.push(
          '<div class="row" style="justify-content:space-between;padding:0.65rem;border:1px solid var(--border);border-radius:var(--radius-sm)">' +
          '  <div><strong>' + esc(sc.title || '시나리오') + '</strong><br>' +
          '  <span class="muted">' + esc(sc.schoolName || '고교 미선택') + ' · 목표 ' + (sc.targets ? sc.targets.length : 0) + '개 · ' + esc(sc.cohortYear || '') + ' 입학</span></div>' +
          '  <button type="button" class="btn btn-sm btn-soft" data-open-scn="' + esc(sc.id) + '">불러오기</button>' +
          '</div>'
        );
      });
    }
    box.innerHTML = html.join('');
    box.querySelectorAll('[data-open-scn]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var id = btn.getAttribute('data-open-scn');
        var found = window.Store.getScenarios().find(function (s) { return s.id === id; });
        if (!found) return;
        window.Store.updateContext({
          selectedSchoolId: found.schoolId || null,
          selectedSchoolName: found.schoolName || '',
          cohortYear: found.cohortYear || '2026',
          targets: found.targets || [],
          semesterPlan: found.semesterPlan || { '1-1': [], '1-2': [], '2-1': [], '2-2': [], '3-1': [], '3-2': [] },
          activeScenarioId: found.id
        });
        window.location.href = 'planner.html';
      });
    });
  }

  var _searchState = { idx: null, unisDoc: null, subjectsDoc: null, promise: null };

  function ensureSearchIndexes() {
    if (_searchState.promise) return _searchState.promise;
    _searchState.promise = Promise.all([
      window.DataLoader.loadIndex(),
      window.DataLoader.loadUniversities(),
      window.DataLoader.loadSubjects()
    ]).then(function (res) {
      _searchState.idx = res[0];
      _searchState.unisDoc = res[1];
      _searchState.subjectsDoc = res[2];
      renderStats(res[0], res[1]);
      return _searchState;
    });
    return _searchState.promise;
  }

  function renderSummaryStats(st) {
    if (!st) return;
    if (st.schoolCount) document.getElementById('statSchools').textContent = st.schoolCount.toLocaleString() + '개교';
    if (st.uniCount) document.getElementById('statUnis').textContent = st.uniCount.toLocaleString() + '교';
    if (st.unitCount) document.getElementById('statUnits').textContent = st.unitCount.toLocaleString() + '개';
    if (st.areaCount) document.getElementById('statAreas').textContent = st.areaCount + '개 권역';
  }

  function setupUnifiedSearch() {
    var input = document.getElementById('homeUnifiedSearch');
    var out = document.getElementById('homeSearchResults');
    if (input.dataset.boundSearch) return;
    input.dataset.boundSearch = '1';

    function runSearch() {
      var q = input.value.trim().toLowerCase();
      if (q.length < 1) {
        out.innerHTML = '';
        return;
      }
      if (!_searchState.idx || !_searchState.unisDoc || !_searchState.subjectsDoc) {
        out.innerHTML = '<div class="muted" style="padding:0.5rem">검색 색인을 불러오는 중...</div>';
        ensureSearchIndexes().then(runSearch);
        return;
      }
      var schools = (_searchState.idx && _searchState.idx.schools) || [];
      var unis = (_searchState.unisDoc && _searchState.unisDoc.universities) || [];
      var subjs = (_searchState.subjectsDoc && _searchState.subjectsDoc.subjects) || [];

      var sHits = schools.filter(function (s) {
        return window.Shell.chosungMatch(s.name, q) || window.Shell.chosungMatch(s.district, q) || window.Shell.chosungMatch(s.area, q);
      }).slice(0, 6);

      var uHits = [];
      unis.forEach(function (u) {
        if (uHits.length >= 6) return;
        if (window.Shell.chosungMatch(u.name, q)) {
          uHits.push({ uniId: u.id, uniName: u.name, unit: (u.units && u.units[0] ? u.units[0].unit : '전체 정보'), unitId: u.units && u.units[0] ? u.units[0].unitId : '' });
        } else {
          (u.units || []).forEach(function (un) {
            if (uHits.length < 6 && window.Shell.chosungMatch(un.unit, q)) {
              uHits.push({ uniId: u.id, uniName: u.name, unit: un.unit, unitId: un.unitId });
            }
          });
        }
      });

      var subHits = subjs.filter(function (sb) {
        return sb.name && window.Shell.chosungMatch(sb.name, q);
      }).slice(0, 6);

      if (!sHits.length && !uHits.length && !subHits.length) {
        out.innerHTML = '<div class="empty-state">검색어 "' + esc(input.value) + '"와 일치하는 고교·모집단위·과목이 없습니다.</div>';
        return;
      }

      var html = '<div class="cols-3">';
      html += '<div><strong>고등학교 (' + sHits.length + ')</strong><div class="stack" style="margin-top:0.4rem;gap:0.35rem">' +
        (sHits.length ? sHits.map(function (s) {
          return '<a class="btn btn-sm" style="justify-content:flex-start" href="schools.html?s=' + encodeURIComponent(s.id) + '">' + esc(s.name) + ' <span class="muted">(' + esc(s.area + ' ' + s.district) + ')</span></a>';
        }).join('') : '<span class="muted">일치 고교 없음</span>') + '</div></div>';

      html += '<div><strong>대학·모집단위 (' + uHits.length + ')</strong><div class="stack" style="margin-top:0.4rem;gap:0.35rem">' +
        (uHits.length ? uHits.map(function (u) {
          return '<a class="btn btn-sm" style="justify-content:flex-start" href="universities.html?uni=' + encodeURIComponent(u.uniId) + '">' + esc(u.uniName) + ' · ' + esc(u.unit) + '</a>';
        }).join('') : '<span class="muted">일치 모집단위 없음</span>') + '</div></div>';

      html += '<div><strong>과목 (' + subHits.length + ')</strong><div class="stack" style="margin-top:0.4rem;gap:0.35rem">' +
        (subHits.length ? subHits.map(function (sb) {
          return '<a class="btn btn-sm" style="justify-content:flex-start" href="universities.html?subj=' + encodeURIComponent(sb.name) + '">' + esc(sb.name) + ' <span class="muted">(' + (sb.schools || 0) + '교)</span></a>';
        }).join('') : '<span class="muted">일치 과목 없음</span>') + '</div></div>';

      html += '</div>';
      out.innerHTML = html;
    }

    input.addEventListener('focus', ensureSearchIndexes, { once: true });
    input.addEventListener('input', runSearch);
  }

  window.Shell.initShell('home');
  checkLegacyRedirect().then(function (redirected) {
    if (redirected) return;
    renderPdfNotice();
    renderRecent();
    setupUnifiedSearch();
    fetch('data/stats_summary.json')
      .then(function (res) {
        if (!res.ok) throw new Error('stats_summary HTTP ' + res.status);
        return res.json();
      })
      .then(function (st) {
        renderSummaryStats(st);
        if (typeof window.requestIdleCallback === 'function') {
          window.requestIdleCallback(function () { ensureSearchIndexes(); }, { timeout: 1200 });
        } else {
          setTimeout(function () { ensureSearchIndexes(); }, 250);
        }
      })
      .catch(function () {
        return ensureSearchIndexes().catch(function (err) {
          document.getElementById('homeSearchResults').innerHTML =
            '<div class="banner banner-error">초기 데이터를 불러오는 중 오류가 발생했습니다: ' + esc(err.message) + '</div>';
        });
      });
  });
})();
