(function () {
  'use strict';

  var esc = window.Shell.esc;
  var state = { unisDoc: null, roadmaps: null, idx: null, matchIdx: null, subjectsDoc: null, activeTrack: null };

  function switchTab(tabId) {
    document.querySelectorAll('[data-utab]').forEach(function (btn) {
      var active = btn.getAttribute('data-utab') === tabId;
      btn.setAttribute('aria-selected', active ? 'true' : 'false');
    });
    ['search', 'roadmaps', 'bysubj', 'reverse'].forEach(function (id) {
      var el = document.getElementById('utab-' + id);
      if (el) el.hidden = id !== tabId;
    });
  }

  function addTargetAndOpen(uni, unit, goPlanner) {
    var ctx = window.Store.getContext();
    var targets = (ctx.targets || []).slice();
    var exists = targets.some(function (t) { return t.unitId === unit.unitId; });
    if (!exists) {
      if (targets.length >= 5) {
        window.Shell.toast('목표 모집단위는 최대 5개까지 추가할 수 있습니다.');
        return;
      }
      targets.push({ uniId: uni.id, uniName: uni.name, unitId: unit.unitId, unitName: unit.unit });
      window.Store.updateContext({ targets: targets });
    }
    window.Shell.toast(uni.name + ' ' + unit.unit + '을(를) 목표 모집단위에 담았습니다.');
    if (goPlanner) window.location.href = 'planner.html';
    window.Store.pushRecent('unit', { id: unit.unitId, name: uni.name + ' ' + unit.unit, sub: uni.name });
  }

  function renderUniSearch() {
    var q = document.getElementById('uniQuery').value.trim().toLowerCase();
    var spec = document.getElementById('uniSpecFilter').value;
    var cmpYear = document.getElementById('uniCompareYear').value;
    var unis = state.unisDoc.universities || [];

    var filtered = unis.filter(function (u) {
      if (spec && u.specStatus !== spec) return false;
      if (!q) return true;
      if (window.Shell.chosungMatch(u.name, q) || (u.searchAlias && window.Shell.chosungMatch(u.searchAlias, q))) return true;
      return (u.units || []).some(function (un) { return window.Shell.chosungMatch(un.unit, q); });
    });

    document.getElementById('uniSearchMeta').textContent = '검색 결과: ' + filtered.length + '개 대학 (상위 25개 대학 펼침 지원)';
    var out = document.getElementById('uniSearchList');
    if (!filtered.length) {
      out.innerHTML = '<div class="empty-state">검색 조건에 일치하는 대학이 없습니다.</div>';
      return;
    }

    out.innerHTML = filtered.slice(0, 25).map(function (u) {
      var yearNote = cmpYear !== '2028'
        ? ' <span class="badge badge-cond">' + esc(cmpYear) + ' 미공시(2028 참고)</span>' : '';
      var uniMatched = q && (window.Shell.chosungMatch(u.name, q) || (u.searchAlias && window.Shell.chosungMatch(u.searchAlias, q)));
      var matchingUnits = q && !uniMatched
        ? (u.units || []).filter(function (un) { return window.Shell.chosungMatch(un.unit, q); })
        : (u.units || []);

      var body = '';
      if (!matchingUnits.length) {
        body = '<p class="muted" style="margin:0.4rem 0 0">' + esc(u.note || '지정 권장과목 없음 / 별도 안내 확인 필요') + '</p>';
      } else {
        body = '<div class="table-wrap" style="margin-top:0.65rem"><table class="data-table"><thead><tr><th>계열/단과</th><th>모집단위</th><th>핵심(필수) 과목</th><th>권장 과목</th><th>원문·담기</th></tr></thead><tbody>' +
          matchingUnits.slice(0, 60).map(function (un) {
            return '<tr>' +
              '<td>' + esc(un.group || '-') + '</td>' +
              '<td><strong>' + esc(un.unit) + '</strong></td>' +
              '<td>' + esc((un.coreSubjects && un.coreSubjects.join(', ')) || un.core || '-') + '</td>' +
              '<td>' + esc((un.recSubjects && un.recSubjects.join(', ')) || un.recommended || '-') + '</td>' +
              '<td style="white-space:nowrap">' +
              '<button type="button" class="btn btn-sm" data-bm-uni="' + esc(u.id) + '" data-bm-unit="' + esc(un.unitId) + '">' + (window.Store.isBookmarked('unit', un.unitId) ? '★' : '☆') + '</button> ' +
              '<button type="button" class="btn btn-sm btn-soft" data-add-uni="' + esc(u.id) + '" data-add-unit="' + esc(un.unitId) + '">담기</button> ' +
              '<button type="button" class="btn btn-sm btn-primary" data-go-uni="' + esc(u.id) + '" data-go-unit="' + esc(un.unitId) + '">설계</button>' +
              '</td></tr>';
          }).join('') +
          '</tbody></table></div>';
      }

      return '<details class="card" ' + (filtered.length <= 3 ? 'open' : '') + '>' +
        '<summary style="cursor:pointer;font-weight:700">' + esc(u.name) +
        ' <span class="muted">(' + esc(u.region || '') + ' · ' + esc(u.specStatus) + ' · ' + (u.units ? u.units.length : 0) + '개 모집단위)</span>' + yearNote + '</summary>' +
        '<div class="muted" style="margin-top:0.35rem">출처: ' + esc(u.sourceTitle || '-') + ' ' + esc(u.sourcePage || '') +
        (u.sourceUrl ? ' · <a href="' + esc(u.sourceUrl) + '" target="_blank" rel="noopener noreferrer">원문 링크 ↗</a>' : '') + '</div>' +
        body +
        '</details>';
    }).join('');

    out.querySelectorAll('[data-bm-uni]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var uni = unis.find(function (x) { return x.id === btn.getAttribute('data-bm-uni'); });
        var un = uni && (uni.units || []).find(function (y) { return y.unitId === btn.getAttribute('data-bm-unit'); });
        if (!uni || !un) return;
        window.Store.toggleBookmark('unit', { id: un.unitId, name: uni.name + ' ' + un.unit, sub: uni.name });
        var on = window.Store.isBookmarked('unit', un.unitId);
        btn.textContent = on ? '★' : '☆';
        window.Shell.toast(on ? (un.unit + '을(를) 즐겨찾기에 저장했습니다.') : '즐겨찾기에서 해제했습니다.');
      });
    });

    out.querySelectorAll('[data-add-uni]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var uni = unis.find(function (x) { return x.id === btn.getAttribute('data-add-uni'); });
        var un = uni && (uni.units || []).find(function (y) { return y.unitId === btn.getAttribute('data-add-unit'); });
        if (uni && un) addTargetAndOpen(uni, un, false);
      });
    });
    out.querySelectorAll('[data-go-uni]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var uni = unis.find(function (x) { return x.id === btn.getAttribute('data-go-uni'); });
        var un = uni && (uni.units || []).find(function (y) { return y.unitId === btn.getAttribute('data-go-unit'); });
        if (uni && un) addTargetAndOpen(uni, un, true);
      });
    });
  }

  function renderRoadmaps() {
    var tracks = (state.roadmaps && state.roadmaps.tracks) || [];
    if (!tracks.length) return;
    if (!state.activeTrack) state.activeTrack = tracks[0].trackId;

    var tabsBox = document.getElementById('roadmapTabs');
    tabsBox.innerHTML = tracks.map(function (t) {
      var act = t.trackId === state.activeTrack ? ' btn-primary' : '';
      return '<button type="button" class="btn btn-sm' + act + '" data-track="' + esc(t.trackId) + '">' + esc(t.title) + ' (' + t.unitCount + ')</button>';
    }).join('');
    tabsBox.querySelectorAll('[data-track]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        state.activeTrack = btn.getAttribute('data-track');
        renderRoadmaps();
      });
    });

    var cur = tracks.find(function (t) { return t.trackId === state.activeTrack; }) || tracks[0];
    var coreRows = (cur.topCoreSubjects || []).map(function (x) {
      return '<tr><td>' + esc(x.subject) + '</td><td class="num">' + x.unitCount + '개 모집단위</td></tr>';
    }).join('');
    var recRows = (cur.topRecSubjects || []).map(function (x) {
      return '<tr><td>' + esc(x.subject) + '</td><td class="num">' + x.unitCount + '개 모집단위</td></tr>';
    }).join('');

    document.getElementById('roadmapDetail').innerHTML =
      '<div class="banner banner-info"><strong>' + esc(cur.title) + '</strong> (' + esc(cur.subtitle) + ') — 실제 지정 대학 <strong>' +
      cur.universityCount + '개교 · ' + cur.unitCount + '개 모집단위</strong> 집계</div>' +
      '<div class="cols-2">' +
      '  <div><h3>핵심과목 제시 빈도</h3><div class="table-wrap"><table class="data-table"><thead><tr><th>과목명</th><th class="num">제시 단위 수</th></tr></thead><tbody>' + (coreRows || '<tr><td colspan="2">집계 없음</td></tr>') + '</tbody></table></div></div>' +
      '  <div><h3>권장과목 제시 빈도</h3><div class="table-wrap"><table class="data-table"><thead><tr><th>과목명</th><th class="num">제시 단위 수</th></tr></thead><tbody>' + (recRows || '<tr><td colspan="2">집계 없음</td></tr>') + '</tbody></table></div></div>' +
      '</div>' +
      '<div><h3>대표 포함 모집단위</h3><div class="row">' +
      (cur.sampleUnits || []).slice(0, 12).map(function (su) {
        return '<button type="button" class="btn btn-sm" data-rm-unit="' + esc(su.uniId + '|' + su.unitId) + '">' + esc(su.uniName + ' ' + su.unit) + '</button>';
      }).join('') +
      '</div></div>';

    document.getElementById('roadmapDetail').querySelectorAll('[data-rm-unit]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var parts = btn.getAttribute('data-rm-unit').split('|');
        var uni = (state.unisDoc.universities || []).find(function (u) { return u.id === parts[0]; });
        var unit = uni && (uni.units || []).find(function (un) { return un.unitId === parts[1]; });
        if (uni && unit) addTargetAndOpen(uni, unit, true);
      });
    });
  }

  function setupBySubjectLookup() {
    var input = document.getElementById('subjReverseInput');
    var out = document.getElementById('subjReverseOut');
    function run() {
      var q = input.value.trim();
      if (!q) { out.innerHTML = '<div class="empty-state">과목명을 입력하면 핵심·권장과목으로 제시한 대학·모집단위를 찾습니다.</div>'; return; }
      var qk = window.MatchEngine.keyOf(q);
      var hits = [];
      (state.unisDoc.universities || []).forEach(function (u) {
        (u.units || []).forEach(function (un) {
          var isCore = (un.coreSubjects || []).some(function (s) { return window.MatchEngine.keyOf(s) === qk; });
          var isRec = (un.recSubjects || []).some(function (s) { return window.MatchEngine.keyOf(s) === qk; });
          if (isCore || isRec) {
            hits.push({ uniName: u.name, unit: un.unit, role: isCore ? '핵심' : '권장', uniId: u.id, unitId: un.unitId });
          }
        });
      });
      if (!hits.length) {
        out.innerHTML = '<div class="empty-state">"' + esc(q) + '" 과목을 명시적으로 제시한 모집단위가 없습니다.</div>';
        return;
      }
      out.innerHTML = '<div class="muted">검색 결과: ' + hits.length + '개 모집단위 (상위 80건 표시)</div>' +
        '<div class="table-wrap"><table class="data-table"><thead><tr><th>구분</th><th>대학</th><th>모집단위</th><th>연계</th></tr></thead><tbody>' +
        hits.slice(0, 80).map(function (h) {
          return '<tr><td><span class="badge ' + (h.role === '핵심' ? 'badge-offered' : 'badge-cond') + '">' + h.role + '</span></td>' +
            '<td>' + esc(h.uniName) + '</td><td>' + esc(h.unit) + '</td>' +
            '<td><button type="button" class="btn btn-sm btn-soft" data-rev-pick="' + esc(h.uniId + '|' + h.unitId) + '">고교 찾기</button></td></tr>';
        }).join('') + '</tbody></table></div>';

      out.querySelectorAll('[data-rev-pick]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          var p = btn.getAttribute('data-rev-pick').split('|');
          document.getElementById('revUnitSelect').value = p[1];
          switchTab('reverse');
          runReverseSearch();
        });
      });
    }
    input.addEventListener('input', run);
    run();
  }

  function populateReverseControls() {
    var sel = document.getElementById('revUnitSelect');
    var opts = [];
    (state.unisDoc.universities || []).forEach(function (u) {
      (u.units || []).forEach(function (un) {
        if ((un.coreSubjects && un.coreSubjects.length) || (un.recSubjects && un.recSubjects.length)) {
          opts.push({ unitId: un.unitId, label: u.name + ' · ' + un.unit, uni: u, unit: un });
        }
      });
    });
    sel.innerHTML = opts.slice(0, 350).map(function (o) {
      return '<option value="' + esc(o.unitId) + '">' + esc(o.label) + '</option>';
    }).join('');

    var areaSel = document.getElementById('revAreaFilter');
    Array.from(new Set((state.idx.schools || []).map(function (s) { return s.area; }))).sort(function (a, b) {
      return a.localeCompare(b, 'ko');
    }).forEach(function (a) {
      var o = document.createElement('option');
      o.value = a;
      o.textContent = a;
      areaSel.appendChild(o);
    });
  }

  function runReverseSearch() {
    var uid = document.getElementById('revUnitSelect').value;
    var area = document.getElementById('revAreaFilter').value;
    var sortBy = document.getElementById('revSortSelect').value;
    var unit = null;
    (state.unisDoc.universities || []).some(function (u) {
      var found = (u.units || []).find(function (un) { return un.unitId === uid; });
      if (found) { unit = found; return true; }
      return false;
    });
    var out = document.getElementById('revSchoolOut');
    if (!unit) {
      out.innerHTML = '<div class="empty-state">기준 모집단위를 선택하세요.</div>';
      return;
    }
    var res = window.MatchEngine.reverseSearchSchools(unit, state.idx, state.matchIdx, state.subjectsDoc, {
      area: area,
      sortBy: sortBy
    });
    out.innerHTML = '<div class="muted">정렬: <strong>' + (res.sortBy === 'region_name' ? '지역·학교명 가나다순' : '확인된 과목 수 순') +
      '</strong> · 대상 ' + res.totalCount.toLocaleString() + '개교 (상위 60개교 표시, 순위/점수 미제공)</div>' +
      '<div class="table-wrap"><table class="data-table"><thead><tr><th>지역</th><th>학교명</th><th>검증상태</th><th class="num">핵심 확인</th><th class="num">권장 확인</th><th>진학 설계</th></tr></thead><tbody>' +
      res.schools.slice(0, 60).map(function (s) {
        return '<tr><td>' + esc(s.area + ' ' + s.district) + '</td>' +
          '<td><strong>' + esc(s.name) + '</strong></td>' +
          '<td>' + esc(s.dataStatus) + '</td>' +
          '<td class="num">' + s.coreOfferedCount + '/' + s.coreTotal + '</td>' +
          '<td class="num">' + s.recOfferedCount + '/' + s.recTotal + '</td>' +
          '<td><a class="btn btn-sm btn-soft" href="planner.html?s=' + encodeURIComponent(s.id) + '&u=' + encodeURIComponent(unit.unitId) + '">설계</a></td></tr>';
      }).join('') + '</tbody></table></div>';
  }

  window.Shell.initShell('universities');
  document.querySelectorAll('[data-utab]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      switchTab(btn.getAttribute('data-utab'));
    });
  });

  Promise.all([
    window.DataLoader.ensureEnginesReady(),
    window.DataLoader.loadUniversities(),
    window.DataLoader.loadMajorRoadmaps(),
    window.DataLoader.loadIndex(),
    window.DataLoader.loadMatchIndex(),
    window.DataLoader.loadSubjects()
  ]).then(function (res) {
    state.unisDoc = res[1];
    state.roadmaps = res[2];
    state.idx = res[3];
    state.matchIdx = res[4];
    state.subjectsDoc = res[5];

    renderUniSearch();
    renderRoadmaps();
    setupBySubjectLookup();
    populateReverseControls();
    runReverseSearch();

    document.getElementById('uniQuery').addEventListener('input', renderUniSearch);
    document.getElementById('uniSpecFilter').addEventListener('change', renderUniSearch);
    document.getElementById('uniCompareYear').addEventListener('change', renderUniSearch);
    document.getElementById('revUnitSelect').addEventListener('change', runReverseSearch);
    document.getElementById('revAreaFilter').addEventListener('change', runReverseSearch);
    document.getElementById('revSortSelect').addEventListener('change', runReverseSearch);

    var p = new URLSearchParams(window.location.search);
    if (p.get('uni')) {
      var hitUni = (state.unisDoc.universities || []).find(function (u) { return u.id === p.get('uni'); });
      if (hitUni) {
        document.getElementById('uniQuery').value = hitUni.name;
        renderUniSearch();
      }
    }
    if (p.get('subj')) {
      document.getElementById('subjReverseInput').value = p.get('subj');
      switchTab('bysubj');
      setupBySubjectLookup();
    }
  });
})();
