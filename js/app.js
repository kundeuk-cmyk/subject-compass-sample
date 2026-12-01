/* 앱 초기화와 이벤트 연결 */
(function (global) {
  'use strict';

  var esc = global.Util.esc;

  var AREA_VALUES = ['all', '서울', '경기'];
  var KIND_VALUES = ['all', '특목', '자사고', '일반고'];
  var MAX_TARGETS = 5;
  var MAX_REVERSE_TARGETS = 5;

  var App = {
    state: {
      mode: 'school',
      schoolId: null,
      uniName: null,
      unitKey: null,
      targets: [],
      result: null,
      reverse: { area: 'all', district: 'all', kind: 'all', manual: false, limit: 50, schools: [] }
    },
    uploaded: []
  };

  function setStep(n) {
    document.querySelectorAll('.step').forEach(function (el) {
      el.classList.toggle('is-done', Number(el.dataset.step) <= n);
    });
  }

  /* ---------- 상태 → 화면 ---------- */
  function syncUIState() {
    global.UI.state.mode = App.state.mode;
    global.UI.state.schoolId = App.state.schoolId;
    global.UI.state.targets = App.state.targets;
    global.UI.state.uniName = App.state.uniName;
    global.UI.state.unitKey = App.state.unitKey;
    global.UI.state.result = App.state.result;
    global.UI.state.reverse = App.state.reverse;
    document.body.setAttribute('data-mode', App.state.mode);
  }

  function updateResult() {
    var school = App.currentSchool();
    var uni = global.Data.findUniversity(App.state.uniName);
    var uniEmpty = uni && (!uni.units || !uni.units.length);

    App.state.result = null;
    if (uniEmpty && App.state.mode !== 'reverse') {
      syncUIState();
      global.UI.renderCompareList();
      global.UI.renderNoUnits(uni);
      setStep(school ? 2 : 1);
      store(); writeUrl();
      return;
    }

    if (App.state.mode === 'reverse') {
      App.state.reverse.schools = global.Data.reverseSchools(App.state.reverse);
      syncUIState();
      global.UI.renderCompareList();
      global.UI.renderReverse();
      setStep(App.state.targets.length ? 3 : 2);
      store(); writeUrl();
      return;
    }

    if (school && App.state.unitKey !== null && App.state.unitKey !== '') {
      var u2 = global.Data.findUniversity(App.state.uniName);
      var unit = u2 && u2.units ? u2.units[Number(App.state.unitKey)] : null;
      App.state.result = unit ? global.Match.match(school, unit) : null;
    }
    syncUIState();
    global.UI.renderCompareList();
    global.UI.renderResult();
    setStep(school ? ((App.state.result || App.state.targets.length > 1) ? 3 : 2) : 1);
    store(); writeUrl();
  }

  function store() {
    global.Store.saveSelection({
      mode: App.state.mode,
      schoolId: App.state.schoolId,
      targets: App.state.targets,
      reverse: {
        area: App.state.reverse.area,
        district: App.state.reverse.district,
        kind: App.state.reverse.kind,
        manual: App.state.reverse.manual
      }
    });
  }

  App.currentSchool = function () {
    if (App.state.schoolId && String(App.state.schoolId).indexOf('pdf:') === 0) {
      for (var i = 0; i < App.uploaded.length; i++) {
        if (App.uploaded[i].id === App.state.schoolId) return App.uploaded[i];
      }
    }
    return global.Data.bySchoolId[App.state.schoolId] || null;
  };

  App.selectSchool = function (id) {
    App.state.schoolId = id;
    global.UI.renderSchoolList();
    updateResult();
  };

  App.useUploadedSchool = function (school) {
    App.uploaded.push(school);
    global.Data.schools.unshift(school);
    global.Data.bySchoolId[school.id] = school;
    global.Data.detail.area = 'all';
    global.Data.detail.district = 'all';
    global.Data.detail.kind = 'all';
    global.Data.detail.q = '';
    document.getElementById('q').value = '';
    syncPills();
    global.UI.renderDistricts();
    global.UI.renderSchoolList();
    App.selectSchool(school.id);
    global.Util.toast('PDF에서 읽은 과목으로 매칭합니다');
  };

  App.refreshAiButtons = function () {
    var btn = document.getElementById('btnAi');
    if (!btn) return;
    var cfg = global.Store.getSettings();
    var ready = cfg.llmProvider !== 'none' && !!cfg.llmKey;
    btn.disabled = !ready;
    btn.title = ready ? '' : '설정에서 LLM API 키를 먼저 저장하세요';
  };

  function syncPills() {
    document.querySelectorAll('[data-area]').forEach(function (b) {
      b.classList.toggle('is-on', b.dataset.area === global.Data.detail.area);
    });
    document.querySelectorAll('[data-kind]').forEach(function (b) {
      b.classList.toggle('is-on', b.dataset.kind === global.Data.detail.kind);
    });
  }

  /* ---------- 모드 ---------- */
  function setMode(mode) {
    App.state.mode = mode === 'reverse' ? 'reverse' : 'school';
    document.querySelectorAll('[data-mode-tab]').forEach(function (b) {
      var on = b.getAttribute('data-mode-tab') === App.state.mode;
      b.classList.toggle('is-on', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    document.getElementById('reverseBar').hidden = App.state.mode !== 'reverse';
    document.getElementById('stepbar').hidden = App.state.mode === 'reverse';
    App.state.reverse.limit = 50;
    updateResult();
  }

  /* ---------- 비교 목록(E1) ---------- */
  function pickedRef() {
    if (!App.state.uniName || App.state.unitKey === null || App.state.unitKey === '') return null;
    return { uniName: App.state.uniName, unitKey: String(App.state.unitKey) };
  }

  function inTargets(ref) {
    return App.state.targets.some(function (t) { return t.uniName === ref.uniName && t.unitKey === ref.unitKey; });
  }

  function addTarget() {
    var ref = pickedRef();
    if (!ref) { global.Util.toast('대학과 모집단위를 먼저 선택하세요'); return; }
    if (inTargets(ref)) { global.Util.toast('이미 비교 목록에 있습니다'); return; }
    var cap = App.state.mode === 'reverse' ? MAX_REVERSE_TARGETS : MAX_TARGETS;
    if (App.state.targets.length >= cap) { global.Util.toast('비교는 최대 ' + cap + '개까지입니다'); return; }
    App.state.targets.push(ref);
    updateResult();
    global.Util.toast('비교 목록에 추가했습니다 (' + App.state.targets.length + '/' + cap + ')');
  }

  function removeTarget(i) {
    App.state.targets.splice(i, 1);
    if (App.state.targets.length === 1) {
      App.state.uniName = App.state.targets[0].uniName;
      App.state.unitKey = App.state.targets[0].unitKey;
      global.UI.renderUniSelect();
      global.UI.renderUnitSelect();
    }
    updateResult();
  }

  function clearTargets() {
    App.state.targets = [];
    updateResult();
  }

  function notePickedOutsideTargets() {
    var note = document.getElementById('unitNote');
    var ref = pickedRef();
    if (!note || !ref) return;
    var prev = note.querySelector('.note-add');
    if (prev) prev.parentNode.removeChild(prev);
    if (App.state.targets.length >= 1 && !inTargets(ref)) {
      var d = document.createElement('div');
      d.className = 'hint note-add';
      d.innerHTML = '지금 고른 모집단위는 비교 목록에 없습니다 — <b>＋ 비교에 추가</b>를 누르면 함께 비교합니다.';
      note.appendChild(d);
    }
  }

  /* ---------- 역방향(E2) ---------- */
  function renderReverseFilters() {
    var areaRow = document.getElementById('revAreaRow');
    if (!areaRow) return;
    areaRow.innerHTML = [['all', '전체'], ['서울', '서울'], ['경기', '경기']].map(function (p) {
      return '<button class="pill' + (App.state.reverse.area === p[0] ? ' is-on' : '') + '" data-rev-area="' + p[0] + '" type="button">' + p[1] + '</button>';
    }).join('');

    var dRow = document.getElementById('revDistrictRow');
    var list = global.Data.districts(App.state.reverse.area);
    dRow.innerHTML = ['<button class="pill' + (App.state.reverse.district === 'all' ? ' is-on' : '') + '" data-rev-district="all" type="button">모든 지역</button>']
      .concat(list.map(function (d) {
        return '<button class="pill' + (App.state.reverse.district === d.key ? ' is-on' : '') + '" data-rev-district="' + esc(d.key) + '" type="button">' +
          esc(d.key) + ' <span class="muted">' + d.count + '</span></button>';
      })).join('');

    var kRow = document.getElementById('revKindRow');
    kRow.innerHTML = [['all', '모든 유형'], ['특목', '특목고'], ['자사고', '자사고'], ['일반고', '일반고']].map(function (p) {
      return '<button class="pill' + (App.state.reverse.kind === p[0] ? ' is-on' : '') + '" data-rev-kind="' + p[0] + '" type="button">' + p[1] + '</button>';
    }).join('');

    document.getElementById('revManual').checked = !!App.state.reverse.manual;
  }

  /* ---------- URL(E3) ---------- */
  function targetToParam(t) {
    var uni = global.Data.findUniversity(t.uniName);
    if (!uni || !uni.id) return '';
    return uni.id + '-' + t.unitKey;
  }

  function buildUrl() {
    var p = [];
    if (App.state.mode === 'reverse') p.push('m=reverse');
    if (App.state.schoolId) p.push('s=' + encodeURIComponent(App.state.schoolId));
    if (App.state.targets.length) {
      p.push('u=' + App.state.targets.map(targetToParam).filter(Boolean).join(','));
    }
    if (App.state.mode === 'reverse') {
      var r = App.state.reverse;
      if (r.area !== 'all') p.push('a=' + encodeURIComponent(r.area));
      if (r.district !== 'all') p.push('d=' + encodeURIComponent(r.district));
      if (r.kind !== 'all') p.push('k=' + encodeURIComponent(r.kind));
      if (r.manual) p.push('hm=1');
    }
    return location.origin + location.pathname + (p.length ? '?' + p.join('&') : '');
  }

  function writeUrl() {
    if (!global.history || !global.history.replaceState) return;
    try { history.replaceState(null, '', buildUrl()); } catch (e) { /* 무시 */ }
  }

  function readUrl() {
    var out = { errors: [] };
    if (typeof URLSearchParams === 'undefined') return out;
    var q;
    try { q = new URLSearchParams(location.search); } catch (e) { return out; }
    if (!q.toString()) return out;

    if (q.get('m') === 'reverse') out.mode = 'reverse';
    var s = q.get('s');
    if (s) {
      if (global.Data.bySchoolId[s]) out.schoolId = s;
      else out.errors.push('school');
    }
    var u = q.get('u');
    if (u) {
      out.targets = [];
      u.split(',').forEach(function (tok) {
        var m = /^([A-Za-z]+[0-9]+)-([0-9]+)$/.exec(tok.trim());
        var uni = m ? global.Data.byUniId[m[1]] : null;
        var idx = m ? Number(m[2]) : -1;
        if (!uni || !uni.units || !uni.units[idx]) { out.errors.push('unit'); return; }
        if (out.targets.length >= MAX_TARGETS) return;
        out.targets.push({ uniName: uni.name, unitKey: String(idx) });
      });
    }
    var a = q.get('a');
    if (a && AREA_VALUES.indexOf(a) !== -1) out.area = a;
    var d = q.get('d');
    if (d) out.district = d;
    var k = q.get('k');
    if (k && KIND_VALUES.indexOf(k) !== -1) out.kind = k;
    if (q.get('hm') === '1') out.manual = true;
    return out;
  }

  function applyUrl() {
    var u = readUrl();
    if (u.mode) App.state.mode = u.mode;
    if (u.schoolId) App.state.schoolId = u.schoolId;
    if (u.targets && u.targets.length) App.state.targets = u.targets.slice(0, MAX_TARGETS);
    if (u.area) App.state.reverse.area = u.area;
    if (u.district) App.state.reverse.district = u.district;
    if (u.kind) App.state.reverse.kind = u.kind;
    if (u.manual) App.state.reverse.manual = true;
    return u.errors || [];
  }

  function copyLink(btn) {
    var url = buildUrl();
    global.Util.copy(url, '결과 링크를 복사했습니다');
    if (btn) btn.blur();
  }

  /* ---------- U1 용어 툴팁 ---------- */
  var openTermBtn = null;

  function closeTerm() {
    var pop = document.getElementById('termPop');
    if (!pop) return;
    pop.hidden = true;
    if (openTermBtn) {
      openTermBtn.setAttribute('aria-expanded', 'false');
      openTermBtn = null;
    }
  }

  function openTerm(btn) {
    var pop = document.getElementById('termPop');
    var key = btn.getAttribute('data-term');
    var text = global.UI.TERMS[key];
    if (!pop || !text) return;
    if (openTermBtn === btn) { closeTerm(); return; }
    closeTerm();
    pop.innerHTML = '<b>' + esc(key) + '</b><span>' + esc(text) + '</span>';
    pop.hidden = false;
    var w = Math.min(320, window.innerWidth - 24);
    pop.style.width = w + 'px';
    var r = btn.getBoundingClientRect();
    var ph = pop.offsetHeight || 120;
    var left = Math.min(Math.max(12, r.left + r.width / 2 - w / 2), window.innerWidth - w - 12);
    var top = r.bottom + 8;
    if (top + ph > window.innerHeight - 12) top = Math.max(12, r.top - ph - 8);
    pop.style.left = Math.round(left) + 'px';
    pop.style.top = Math.round(top) + 'px';
    openTermBtn = btn;
    btn.setAttribute('aria-expanded', 'true');
  }

  /* ---------- 이벤트 ---------- */
  function bind() {
    /* 검색 */
    document.getElementById('q').addEventListener('input', global.Util.debounce(function (e) {
      global.Data.detail.q = e.target.value;
      global.UI.renderSchoolList();
    }, 140));

    /* 지역 */
    document.getElementById('districtRow').addEventListener('click', function (e) {
      var b = e.target.closest('[data-district]');
      if (!b) return;
      global.Data.detail.district = b.dataset.district;
      global.UI.renderDistricts();
      global.UI.renderSchoolList();
    });

    document.querySelectorAll('[data-area]').forEach(function (b) {
      b.addEventListener('click', function () {
        global.Data.detail.area = b.dataset.area;
        global.Data.detail.district = 'all';
        syncPills();
        global.UI.renderDistricts();
        global.UI.renderSchoolList();
      });
    });

    document.querySelectorAll('[data-kind]').forEach(function (b) {
      b.addEventListener('click', function () {
        global.Data.detail.kind = b.dataset.kind;
        syncPills();
        global.UI.renderSchoolList();
      });
    });

    /* 학교 목록 */
    document.getElementById('schoolList').addEventListener('click', function (e) {
      var li = e.target.closest('[data-id]');
      if (!li) return;
      App.selectSchool(li.dataset.id);
    });
    document.getElementById('schoolList').addEventListener('keydown', function (e) {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      var li = e.target.closest('[data-id]');
      if (!li) return;
      e.preventDefault();
      App.selectSchool(li.dataset.id);
    });

    /* 모드 탭 */
    document.querySelectorAll('[data-mode-tab]').forEach(function (b) {
      b.addEventListener('click', function () { setMode(b.getAttribute('data-mode-tab')); });
    });

    /* 대학·모집단위 */
    document.getElementById('uniSearch').addEventListener('input', global.Util.debounce(function () {
      global.UI.renderUniSelect();
    }, 160));
    document.getElementById('uniSelect').addEventListener('change', function (e) {
      App.state.uniName = e.target.value || null;
      App.state.unitKey = null;
      global.UI.renderUnitSelect();
      updateResult();
      notePickedOutsideTargets();
    });
    document.getElementById('unitSelect').addEventListener('change', function (e) {
      App.state.unitKey = e.target.value;
      updateResult();
      notePickedOutsideTargets();
    });

    document.getElementById('btnAddTarget').addEventListener('click', addTarget);
    document.getElementById('btnCompareClear').addEventListener('click', clearTargets);

    document.getElementById('btnCompare').addEventListener('click', function () {
      if (!App.state.uniName) { global.Util.toast('대학을 먼저 선택하세요'); return; }
      var uni = global.Data.findUniversity(App.state.uniName);
      var school = App.currentSchool();
      if (!uni || !school) { global.Util.toast('모집단위를 먼저 선택하세요'); return; }
      var card = document.getElementById('resultCard');
      var rows = (uni.units || []).map(function (u) {
        var m = global.Match.match(school, u);
        var pct = m.totalSum.total ? Math.round(m.totalSum.met / m.totalSum.total * 100) : 0;
        return '<tr><td>' + esc(u.unit || '(미기재)') + '</td><td>' + m.coreSum.met + '/' + m.coreSum.total +
          '</td><td>' + m.recSum.met + '/' + m.recSum.total + '</td><td>' + m.totalSum.none + '</td><td>' + pct + '%</td></tr>';
      }).join('');
      var html = '<div class="res-head"><div><div class="res-title">' + esc(school.name) + ' × ' + esc(uni.name) +
        '</div><div class="res-sub">같은 대학 모집단위별 충족도 비교 — 비교 목록에 담으면 다른 대학과 나란히 볼 수 있습니다.</div></div></div>' +
        '<div class="table-wrap"><table class="subj"><thead><tr><th>모집단위</th><th>핵심 충족</th><th>권장 충족</th><th>미개설</th><th>충족률</th></tr></thead><tbody>' +
        rows + '</tbody></table></div>' +
        '<p class="src">충족 = 개설 + 택1 조건부. 모집단위 이름은 자료집 표기 그대로입니다.</p>' +
        '<div class="res-foot print-hide"><button class="btn btn-line btn-sm" type="button" data-print>상담 리포트 인쇄/PDF</button></div>';
      var body = document.getElementById('resultBody');
      var empty = document.getElementById('resultEmpty');
      body.innerHTML = html;
      body.hidden = false;
      empty.hidden = true;
      card.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });

    /* 역방향 필터 */
    document.getElementById('revAreaRow').addEventListener('click', function (e) {
      var b = e.target.closest('[data-rev-area]');
      if (!b) return;
      App.state.reverse.area = b.dataset.revArea;
      App.state.reverse.district = 'all';
      App.state.reverse.limit = 50;
      renderReverseFilters();
      updateResult();
    });
    document.getElementById('revDistrictRow').addEventListener('click', function (e) {
      var b = e.target.closest('[data-rev-district]');
      if (!b) return;
      App.state.reverse.district = b.dataset.revDistrict;
      App.state.reverse.limit = 50;
      renderReverseFilters();
      updateResult();
    });
    document.getElementById('revKindRow').addEventListener('click', function (e) {
      var b = e.target.closest('[data-rev-kind]');
      if (!b) return;
      App.state.reverse.kind = b.dataset.revKind;
      App.state.reverse.limit = 50;
      renderReverseFilters();
      updateResult();
    });
    document.getElementById('revManual').addEventListener('change', function (e) {
      App.state.reverse.manual = e.target.checked;
      updateResult();
    });

    /* 위임: 결과 본문 안의 버튼들 */
    document.addEventListener('click', function (e) {
      var t = e.target;

      if (t.closest && t.closest('[data-term]')) {
        openTerm(t.closest('[data-term]'));
        return;
      }
      var pop = document.getElementById('termPop');
      if (pop && !pop.hidden && !(t.closest && t.closest('#termPop'))) closeTerm();

      var copyEl = t.closest && t.closest('[data-copy]');
      if (copyEl) { global.Util.copy(copyEl.getAttribute('data-copy'), '복사했습니다'); return; }

      var linkEl = t.closest && t.closest('[data-copy-link]');
      if (linkEl) { copyLink(linkEl); return; }

      var printEl = t.closest && t.closest('[data-print]');
      if (printEl) { closeTerm(); window.print(); return; }

      var rm = t.closest && t.closest('[data-remove-target]');
      if (rm) { removeTarget(Number(rm.getAttribute('data-remove-target'))); return; }

      var pick = t.closest && t.closest('[data-pick-school]');
      if (pick) {
        App.state.schoolId = pick.getAttribute('data-pick-school');
        global.UI.renderSchoolList();
        setMode('school');
        var cardEl = document.getElementById('resultCard');
        if (cardEl && cardEl.scrollIntoView) cardEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
        return;
      }

      var more = t.closest && t.closest('[data-rev-more]');
      if (more) {
        App.state.reverse.limit = Number(more.getAttribute('data-rev-more')) || (App.state.reverse.limit + 50);
        updateResult();
        return;
      }

      if (t && t.id === 'btnAi') {
        document.getElementById('aiBackdrop').hidden = false;
        document.getElementById('aiModal').hidden = false;
        document.getElementById('aiOutput').textContent = '브리핑 생성을 누르세요.';
        App.refreshAiButtons();
      }
      if (t && t.id === 'btnCopySummary') global.UI.copySummary();
    });

    /* 설정 */
    document.getElementById('btnSettings').addEventListener('click', global.AI.openSettings);
    document.getElementById('btnSettingsClose').addEventListener('click', global.AI.closeSettings);
    document.getElementById('drawerBackdrop').addEventListener('click', global.AI.closeSettings);
    document.getElementById('btnDataSave').addEventListener('click', global.AI.saveDataKey);
    document.getElementById('btnDataTest').addEventListener('click', global.AI.testDataKey);
    document.getElementById('btnDataClear').addEventListener('click', global.AI.clearDataKey);
    document.getElementById('btnLlmSave').addEventListener('click', global.AI.saveLlm);
    document.getElementById('btnLlmClear').addEventListener('click', global.AI.clearLlm);
    document.getElementById('btnResetAll').addEventListener('click', global.AI.resetAll);
    document.getElementById('llmProvider').addEventListener('change', function (e) {
      document.getElementById('modelField').hidden = e.target.value === 'none';
    });

    /* PDF 업로드 */
    document.getElementById('btnUploadOpen').addEventListener('click', global.Upload.open);
    document.getElementById('btnUploadClose').addEventListener('click', global.Upload.close);
    document.getElementById('uploadBackdrop').addEventListener('click', global.Upload.close);
    var drop = document.getElementById('dropZone');
    var input = document.getElementById('fileInput');
    drop.addEventListener('click', function () { input.click(); });
    drop.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); input.click(); }
    });
    ['dragenter', 'dragover'].forEach(function (ev) {
      drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.add('is-over'); });
    });
    ['dragleave', 'drop'].forEach(function (ev) {
      drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.remove('is-over'); });
    });
    drop.addEventListener('drop', function (e) {
      var f = e.dataTransfer.files && e.dataTransfer.files[0];
      if (f) global.Upload.handleFile(f);
    });
    input.addEventListener('change', function (e) {
      if (e.target.files && e.target.files[0]) global.Upload.handleFile(e.target.files[0]);
    });

    /* AI 브리핑 */
    document.getElementById('btnAiClose').addEventListener('click', function () {
      document.getElementById('aiBackdrop').hidden = true;
      document.getElementById('aiModal').hidden = true;
    });
    document.getElementById('aiBackdrop').addEventListener('click', function () {
      document.getElementById('aiBackdrop').hidden = true;
      document.getElementById('aiModal').hidden = true;
    });
    document.getElementById('btnAiRun').addEventListener('click', global.AI.runBriefing);
    document.getElementById('btnAiCopy').addEventListener('click', function () {
      global.Util.copy(document.getElementById('aiOutput').textContent, '복사했습니다');
    });

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') {
        closeTerm();
        global.AI.closeSettings();
        global.Upload.close();
        document.getElementById('aiBackdrop').hidden = true;
        document.getElementById('aiModal').hidden = true;
      }
    });

    /* 인쇄(E3): 접힌 비교 표를 펼쳐서 출력 */
    window.addEventListener('beforeprint', function () {
      closeTerm();
      document.querySelectorAll('details.fold').forEach(function (d) { d.open = true; });
    });
  }

  function fillStats() {
    var sc = global.Data.statusCounts();
    document.getElementById('statSchools').textContent = global.Data.schools.length;
    document.getElementById('statParsed').textContent = sc.verified + sc.partial;
    document.getElementById('statUnis').textContent = global.Data.universities.length;
    document.getElementById('statUnits').textContent = global.Data.unitCount();
    document.getElementById('st-Verified').textContent = sc.verified;
    document.getElementById('st-Partial').textContent = sc.partial;
    document.getElementById('st-Manual').textContent = sc.needs_manual;
    document.getElementById('st-Pdf').textContent = '∞';
    document.getElementById('footDate').textContent = (global.Data.meta.schools.generatedAt || '2026-12-01') + ' 기준';
  }

  function restore() {
    var errors = applyUrl();
    var hasUrlState = !!(location.search && location.search.length > 1);
    if (!hasUrlState) {
      var sel = global.Store.getSelection();
      if (sel.mode === 'reverse') App.state.mode = 'reverse';
      if (Array.isArray(sel.targets) && sel.targets.length) {
        App.state.targets = sel.targets.filter(function (t) {
          var uni = global.Data.findUniversity(t.uniName);
          return uni && uni.units && uni.units[Number(t.unitKey)];
        }).slice(0, MAX_TARGETS);
      }
      /* 구버전(단일 선택) 저장값 이전 */
      if (!App.state.targets.length && sel.uniName && sel.unitKey !== undefined && sel.unitKey !== null) {
        var legacyUni = global.Data.findUniversity(sel.uniName);
        if (legacyUni && legacyUni.units && legacyUni.units[Number(sel.unitKey)]) {
          App.state.targets = [{ uniName: sel.uniName, unitKey: String(sel.unitKey) }];
        }
      }
      if (sel.schoolId && global.Data.bySchoolId[sel.schoolId]) App.state.schoolId = sel.schoolId;
      if (sel.reverse) {
        if (sel.reverse.area) App.state.reverse.area = sel.reverse.area;
        if (sel.reverse.district) App.state.reverse.district = sel.reverse.district;
        if (sel.reverse.kind) App.state.reverse.kind = sel.reverse.kind;
        App.state.reverse.manual = !!sel.reverse.manual;
      }
    }

    if (App.state.targets.length) {
      App.state.uniName = App.state.targets[0].uniName;
      App.state.unitKey = App.state.targets[0].unitKey;
    }
    setMode(App.state.mode);
    renderReverseFilters();
    global.UI.renderUniSelect();
    global.UI.renderUnitSelect();
    global.UI.renderSchoolList();
    updateResult();

    if (errors.length) {
      global.Util.toast('일부 조건을 불러오지 못했습니다 — 불러올 수 있는 조건만 적용했습니다', 4200);
    }
  }

  /* PDF 결과 화면에서 쓰는 보조 */
  App.addTarget = addTarget;
  App.setMode = setMode;
  App.copyLink = copyLink;

  App.init = function () {
    bind();
    global.Data.load().then(function () {
      global.UI.renderDistricts();
      global.UI.renderSchoolList();
      global.UI.renderUniSelect();
      global.UI.renderUnitSelect();
      fillStats();
      restore();
      if (!global.Store.available) {
        global.Util.toast('이 브라우저에서는 localStorage를 쓸 수 없어 설정이 저장되지 않습니다', 4000);
      }
    }).catch(function (err) {
      document.getElementById('listCount').innerHTML =
        '데이터를 불러오지 못했습니다 — ' + esc(err.message) + '<br>로컬에서 열었다면 <code>python3 -m http.server</code>로 실행해 주세요.';
    });
  };

  global.App = App;
  document.addEventListener('DOMContentLoaded', App.init);
})(window);
