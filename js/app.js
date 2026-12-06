/* 앱 초기화와 이벤트 연결 */
(function (global) {
  'use strict';

  var esc = global.Util.esc;

  /* 지역·유형 값은 데이터(전국 16개 조회 지역)에서 만든다 */
  function areaValues() {
    var out = ['all'];
    (global.Data && global.Data.meta.schools.areaOrder || []).forEach(function (a) { out.push(a); });
    return out;
  }
  var KIND_VALUES = ['all', '특목', '자율고', '일반고'];
  var MAX_TARGETS = 5;
  var MAX_REVERSE_TARGETS = 5;

  var App = {
    state: {
      mode: 'school',
      schoolId: null,
      year: '2025',        /* 요청한 입학년도(2025·2026·2027) — 실제 표시 연도는 Cohort 가 정한다 */
      uniName: null,
      unitKey: null,
      targets: [],
      result: null,
      plan: [],
      view: 'result',
      matrix: { filter: 'all', sort: 'default' },
      reverse: { area: 'all', district: 'all', kind: 'all', manual: false, limit: 50, schools: [] }
    },
    uploaded: []
  };

  function setStep(n) {
    if (!global.Wizard) return;
    if (global.Wizard.isMobile() && n > global.Wizard.step) global.Wizard.setStep(n, { push: true });
    global.Wizard.markProgress(n);
  }

  /* ---------- 상태 → 화면 ---------- */
  function syncUIState() {
    global.UI.state.mode = App.state.mode;
    global.UI.state.schoolId = App.state.schoolId;
    global.UI.state.year = App.state.year;
    global.UI.state.targets = App.state.targets;
    global.UI.state.uniName = App.state.uniName;
    global.UI.state.unitKey = App.state.unitKey;
    global.UI.state.result = App.state.result;
    global.UI.state.reverse = App.state.reverse;
    global.UI.state.plan = App.state.plan;
    global.UI.state.matrix = App.state.matrix;
    global.UI.state.view = App.state.view;
    document.body.setAttribute('data-mode', App.state.mode);
  }

  /* ---------- 결과 영역 보기 전환(매칭 결과 / 수강 설계 / 보완 경로) ---------- */
  function planTargetRefs() {
    var refs = (App.state.targets || []).slice();
    if (!refs.length && App.state.uniName && App.state.unitKey !== null && App.state.unitKey !== '') {
      refs = [{ uniName: App.state.uniName, unitKey: String(App.state.unitKey) }];
    }
    return refs.map(function (t) {
      var uni = global.Data.findUniversity(t.uniName);
      var unit = uni && uni.units ? uni.units[Number(t.unitKey)] : null;
      return uni && unit ? { uni: uni, unit: unit } : null;
    }).filter(Boolean);
  }

  function setView(view) {
    App.state.view = (view === 'plan' || view === 'path') ? view : 'result';
    global.UI.state.view = App.state.view;
    document.body.setAttribute('data-view', App.state.view);
    var tabs = document.getElementById('viewTabs');
    var hasSchool = !!App.currentSchool();
    if (tabs) tabs.hidden = !hasSchool || App.state.mode === 'reverse';
    document.querySelectorAll('#viewTabs [data-view]').forEach(function (b) {
      var on = b.getAttribute('data-view') === App.state.view;
      b.classList.toggle('is-on', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    var cardResult = document.getElementById('resultCard');
    var cardPlan = document.getElementById('planCard');
    var cardPath = document.getElementById('pathCard');
    if (cardResult) cardResult.hidden = App.state.view !== 'result';
    if (cardPlan) cardPlan.hidden = App.state.view !== 'plan';
    if (cardPath) cardPath.hidden = App.state.view !== 'path';

    App.state.planTargets = planTargetRefs();
    global.UI.state.planTargets = App.state.planTargets;
    if (App.state.view === 'plan') global.UI.renderPlan();
    else if (App.state.view === 'path') global.UI.renderPath();
    if (global.Wizard) global.Wizard.update();
    store(); writeUrl();
  }
  App.setView = setView;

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
      store(); writeUrl(); refreshPanels();
      return;
    }

    if (App.state.mode === 'reverse') {
      App.state.reverse.schools = global.Data.reverseSchools(App.state.reverse);
      syncUIState();
      global.UI.renderCompareList();
      global.UI.renderReverse();
      setStep(App.state.targets.length ? 3 : 2);
      store(); writeUrl(); refreshPanels();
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
    store(); writeUrl(); refreshPanels();
  }

  /* 결과를 다시 그린 뒤 수강 설계·보완 경로·모바일 요약 바를 함께 맞춘다 */
  function refreshPanels() {
    App.state.planTargets = planTargetRefs();
    global.UI.state.planTargets = App.state.planTargets;
    if (global.UI.renderYearBar) global.UI.renderYearBar();
    var tabs = document.getElementById('viewTabs');
    if (tabs) tabs.hidden = !App.currentSchool() || App.state.mode === 'reverse';
    if (App.state.view === 'plan') global.UI.renderPlan();
    if (App.state.view === 'path') global.UI.renderPath();
    if (global.Wizard) global.Wizard.update();
  }

  function store() {
    global.Store.saveSelection({
      mode: App.state.mode,
      schoolId: App.state.schoolId,
      year: App.state.year,
      targets: App.state.targets,
      plan: App.state.plan,
      view: App.state.view,
      matrix: App.state.matrix,
      reverse: {
        area: App.state.reverse.area,
        district: App.state.reverse.district,
        kind: App.state.reverse.kind,
        manual: App.state.reverse.manual
      }
    });
  }

  App.currentSchool = function () {
    var base = null;
    if (App.state.schoolId && String(App.state.schoolId).indexOf('pdf:') === 0) {
      for (var i = 0; i < App.uploaded.length; i++) {
        if (App.uploaded[i].id === App.state.schoolId) { base = App.uploaded[i]; break; }
      }
    }
    if (!base) base = global.Data.bySchoolId[App.state.schoolId] || null;
    if (!base) return null;
    if (global.Cohort) return global.Cohort.apply(base, App.state.year);
    return base;
  };

  /* 입학년도 전환 — 요청 연도를 바꾸고, 수강 계획 인덱스는 과목 이름으로 옮긴다 */
  App.setYear = function (year) {
    year = String(year || '');
    if (!/^20\d\d$/.test(year) || year === App.state.year) return;
    var prev = App.currentSchool();
    App.state.year = year;
    if (App.state.schoolId) {
      var base = global.Data.bySchoolId[App.state.schoolId];
      if (base && global.Cohort) {
        var next = global.Cohort.apply(base, year);
        App.state.plan = remapPlan(prev, next, App.state.plan);
      }
    }
    updateResult();
    setView(App.state.view);
    if (global.UI && global.UI.renderYearBar) global.UI.renderYearBar();
  };

  /* 연도를 바꾸면 과목 목록 인덱스가 달라진다 — 이름이 같은 과목으로 계획을 옮긴다 */
  function remapPlan(prev, next, plan) {
    if (!plan || !plan.length) return [];
    var oldList = (prev && prev.subjects) || [];
    var newList = (next && next.subjects) || [];
    var idx = {};
    newList.forEach(function (x, i) { if (x && x.name) idx[global.Match.keyOf(x.name)] = i; });
    var out = [];
    plan.forEach(function (i) {
      var x = oldList[i];
      if (!x || !x.name) return;
      var k = global.Match.keyOf(x.name);
      if (idx[k] != null && out.indexOf(idx[k]) === -1) out.push(idx[k]);
    });
    return out;
  }

  App.selectSchool = function (id) {
    if (App.state.schoolId !== id) {
      App.state.plan = [];   /* 계획은 학교별 과목 인덱스라 학교를 바꾸면 비운다 */
      if (App.state.view === 'plan') App.state.view = 'result';
    }
    App.state.schoolId = id;
    global.UI.renderSchoolList();
    updateResult();
    /* 시도별 상세(과목 전체·학점·학생 수)는 그때 읽어 다시 그린다 */
    if (global.Data.ensureSchool) {
      global.Data.ensureSchool(id).then(function () {
        if (App.state.schoolId !== id) return;
        global.UI.renderSchoolList();
        updateResult();
      }).catch(function () { /* 상세를 못 받아도 색인 정보로 화면은 유지 */ });
    }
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
    if (App.state.mode === 'reverse') App.state.view = 'result';  /* 역방향에는 계획·경로 탭이 없다 */
    document.querySelectorAll('[data-mode-tab]').forEach(function (b) {
      var on = b.getAttribute('data-mode-tab') === App.state.mode;
      b.classList.toggle('is-on', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    document.getElementById('reverseBar').hidden = App.state.mode !== 'reverse';
    document.getElementById('stepbar').hidden = App.state.mode === 'reverse';
    App.state.reverse.limit = 50;
    updateResult();
    setView(App.state.view);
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
    var areas = [['all', '전체']].concat(global.Data.areas().map(function (a) { return [a.key, a.key + ' ' + a.count]; }));
    areaRow.innerHTML = areas.map(function (p) {
      return '<button class="pill' + (App.state.reverse.area === p[0] ? ' is-on' : '') + '" data-rev-area="' + esc(p[0]) + '" type="button">' + esc(p[1]) + '</button>';
    }).join('');
    areaRow.className = 'filter-row filter-row-scroll';

    var dRow = document.getElementById('revDistrictRow');
    if (App.state.reverse.area === 'all') {
      dRow.innerHTML = '<span class="muted drill-empty">지역을 먼저 선택하면 시군구 목록이 나옵니다</span>';
    } else {
      var list = global.Data.districts(App.state.reverse.area);
      dRow.innerHTML = ['<button class="pill' + (App.state.reverse.district === 'all' ? ' is-on' : '') + '" data-rev-district="all" type="button">' +
        esc(App.state.reverse.area) + ' 전체</button>']
        .concat(list.map(function (d) {
          return '<button class="pill' + (App.state.reverse.district === d.key ? ' is-on' : '') + '" data-rev-district="' + esc(d.key) + '" type="button">' +
            esc(d.key) + ' <span class="muted">' + d.count + '</span></button>';
        })).join('');
    }

    var kRow = document.getElementById('revKindRow');
    kRow.innerHTML = [['all', '모든 유형'], ['특목', '특목고'], ['자율고', '자율고'], ['일반고', '일반고']].map(function (p) {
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
    if (App.state.year && App.state.year !== '2025') p.push('y=' + encodeURIComponent(App.state.year));
    if (App.state.targets.length) {
      p.push('u=' + App.state.targets.map(targetToParam).filter(Boolean).join(','));
    }
    if (App.state.plan && App.state.plan.length) {
      p.push('p=' + global.Sim.serializePlan(App.state.plan));
    }
    if (App.state.view && App.state.view !== 'result') p.push('v=' + App.state.view);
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
    var st = { wstep: global.Wizard ? global.Wizard.step : 1 };
    try { history.replaceState(st, '', buildUrl()); } catch (e) { /* 무시 */ }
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
    var yy = q.get('y');
    if (yy && /^20\d\d$/.test(yy)) out.year = yy;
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
    if (a && areaValues().indexOf(a) !== -1) out.area = a;
    var pp = q.get('p');
    if (pp) out.plan = global.Sim.parsePlan(pp);
    var vv = q.get('v');
    if (vv === 'plan' || vv === 'path') out.view = vv;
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
    if (u.year) App.state.year = u.year;
    if (u.targets && u.targets.length) App.state.targets = u.targets.slice(0, MAX_TARGETS);
    if (u.plan) App.state.plan = u.plan;
    if (u.view) App.state.view = u.view;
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
    document.getElementById('schoolList').addEventListener('click', function (e) {
      if (e.target.closest('#btnMoreSchools')) {
        global.UI.listLimit += 60;
        global.UI.renderSchoolList({ keep: true });
      }
    });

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

    /* 지역(시·도) — 데이터로 그리므로 위임으로 받는다 */
    var areaRow = document.getElementById('areaRow');
    if (areaRow) {
      areaRow.addEventListener('click', function (e) {
        var b = e.target.closest('[data-area]');
        if (!b) return;
        global.Data.detail.area = b.getAttribute('data-area');
        global.Data.detail.district = 'all';
        syncPills();
        global.UI.renderDistricts();
        global.UI.renderSchoolList();
      });
    }

    var kindRow = document.getElementById('kindRow');
    if (kindRow) {
      kindRow.addEventListener('click', function (e) {
        var b = e.target.closest('[data-kind]');
        if (!b) return;
        global.Data.detail.kind = b.getAttribute('data-kind');
        syncPills();
        global.UI.renderSchoolList();
      });
    }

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

    /* U4: 결과 보기 전환 */
    var vt = document.getElementById('viewTabs');
    if (vt) {
      vt.addEventListener('click', function (e) {
        var b = e.target.closest('[data-view]');
        if (!b) return;
        setView(b.getAttribute('data-view'));
      });
    }

    /* S1: 수강 계획 체크 */
    document.addEventListener('change', function (e) {
      var t = e.target;
      if (!t) return;
      if (t.id === 'mxSort') {
        App.state.matrix.sort = t.value;
        global.UI.renderResult();
        return;
      }
      if (!t.getAttribute) return;
      var idx = t.getAttribute('data-plan-idx');
      if (idx === null) return;
      var i = Number(idx);
      var pos = App.state.plan.indexOf(i);
      if (t.checked && pos === -1) App.state.plan.push(i);
      if (!t.checked && pos !== -1) App.state.plan.splice(pos, 1);
      var lab = t.closest && t.closest('.pl-subj');
      if (lab) lab.classList.toggle('is-on', !!t.checked);
      global.UI.state.plan = App.state.plan;
      global.UI.updatePlan();
      store(); writeUrl();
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

      /* U5: 비교 표 필터 */
      var mf = t.closest && t.closest('[data-mx-filter]');
      if (mf) {
        App.state.matrix.filter = mf.getAttribute('data-mx-filter');
        global.UI.renderResult();
        return;
      }

      /* S2: 보완 경로 탭으로 이동 */
      var vg = t.closest && t.closest('[data-view-go]');
      if (vg) {
        setView(vg.getAttribute('data-view-go'));
        return;
      }

      /* U4: 스텝 이동 */
      var wg = t.closest && t.closest('[data-wstep-go]');
      if (wg) {
        var n = Number(wg.getAttribute('data-wstep-go')) || 1;
        if (n > 1 && !App.currentSchool()) {
          global.Util.toast('학교를 먼저 선택하세요');
          n = 1;
        }
        if (global.Wizard) {
          global.Wizard.setStep(n, { push: true });
          if (global.Wizard.isMobile()) setView('result');
        }
        return;
      }

      /* S1: 자동 배치·전체 해제 */
      var af = t.closest && t.closest('[data-plan-autofill]');
      if (af) {
        var school = App.currentSchool();
        if (!school) return;
        var filled = global.Sim.autoFill(school, App.state.plan, App.state.planTargets || []);
        App.state.plan = filled.ids;
        global.UI.state.plan = App.state.plan;
        global.UI.renderPlan();
        store(); writeUrl();
        global.Util.toast(filled.added.length
          ? filled.added.length + '과목을 계획에 담았습니다'
          : '추가할 수 있는 요구 과목이 없습니다');
        return;
      }
      var pcl = t.closest && t.closest('[data-plan-clear]');
      if (pcl) {
        App.state.plan = [];
        global.UI.state.plan = App.state.plan;
        global.UI.renderPlan();
        store(); writeUrl();
        return;
      }

      if (t && t.id === 'btnAi') {
        global.AI.openBriefing();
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

    /* 입학년도 선택기 · 미공시 안내의 대체 조회 버튼 */
    document.addEventListener('click', function (e) {
      var b = e.target.closest('[data-year]');
      if (b) {
        App.setYear(b.getAttribute('data-year'));
        return;
      }
      var f = e.target.closest('[data-year-fallback]');
      if (f) App.setYear(f.getAttribute('data-year-fallback'));
    });

    /* 인쇄(E3): 접힌 비교 표를 펼쳐서 출력 */
    window.addEventListener('beforeprint', function () {
      closeTerm();
      document.querySelectorAll('details.fold, details.pl-term').forEach(function (d) { d.open = true; });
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
    document.getElementById('footDate').textContent = (global.Data.meta.schools.generatedAt || '2026-12-06') + ' 기준';
    var aboutUni = document.getElementById('aboutUniStats');
    if (aboutUni && global.Data.meta && global.Data.meta.universities && global.Data.meta.universities.statusCount) {
      var uSc = global.Data.meta.universities.statusCount;
      var specN = (uSc.specified || 0) + (uSc.specified_admission || 0);
      aboutUni.innerHTML = '권장과목이 확인된 대학은 <b>' + specN + '개교</b>(자료집 ' + (uSc.specified || 0) +
        '·입학처 원문 ' + (uSc.specified_admission || 0) + ')입니다. 나머지는 <b>미지정 ' + (uSc.unspecified || 0) +
        '</b>·<b>확인 필요 ' + (uSc.needs_manual || 0) + '</b>·<b>미확인 ' + (uSc.unverified || 0) +
        '</b>이며, 미확인은 “권장과목이 없다”는 뜻이 아닙니다.';
    }
  }

  function trimPlan(sc) {
    var total = (sc.subjects || []).length;
    App.state.plan = (App.state.plan || []).filter(function (i) { return i >= 0 && i < total; });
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
      if (sel.year && /^20\d\d$/.test(String(sel.year))) App.state.year = String(sel.year);
      if (Array.isArray(sel.plan)) App.state.plan = sel.plan;
      if (sel.view === 'plan' || sel.view === 'path') App.state.view = sel.view;
      if (sel.matrix && sel.matrix.filter) App.state.matrix.filter = sel.matrix.filter;
      if (sel.matrix && sel.matrix.sort) App.state.matrix.sort = sel.matrix.sort;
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
    /* 저장된 계획 인덱스가 이 학교 과목 범위를 벗어나면 버린다 */
    var sc0 = App.currentSchool();
    if (sc0 && (sc0._detail || sc0._uploaded)) {
      trimPlan(sc0);
    } else if (!sc0) {
      App.state.plan = [];
    }
    setMode(App.state.mode);
    renderReverseFilters();
    global.UI.renderUniSelect();
    global.UI.renderUnitSelect();
    global.UI.renderSchoolList();
    updateResult();
    setView(App.state.view);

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
      global.UI.renderAreas();
      global.UI.renderDistricts();
      if (global.UI.renderYearBar) global.UI.renderYearBar();
      global.UI.renderSchoolList();
      global.UI.renderUniSelect();
      global.UI.renderUnitSelect();
      fillStats();
      if (global.Wizard) global.Wizard.init();
      /* 매칭 색인(전국 과목)이 준비되면 선택 복원·결과 계산을 한다 */
      return global.Data.matchReady;
    }).then(function () {
      restore();
      App.refreshAiButtons();
      if (!global.Store.available) {
        global.Util.toast('이 브라우저에서는 localStorage를 쓸 수 없어 설정이 저장되지 않습니다', 4000);
      }
      var sid = App.state.schoolId;
      if (sid && global.Data.ensureSchool) {
        global.Data.ensureSchool(sid).then(function () {
          if (App.state.schoolId !== sid) return;
          var sc = App.currentSchool();
          if (sc) trimPlan(sc);
          global.UI.renderSchoolList();
          updateResult();
          if (App.state.view !== 'result') setView(App.state.view);
        }).catch(function () { /* 상세를 못 받아도 색인 정보로 유지 */ });
      }
    }).catch(function (err) {
      document.getElementById('listCount').innerHTML =
        '데이터를 불러오지 못했습니다 — ' + esc(err.message) + '<br>로컬에서 열었다면 <code>python3 -m http.server</code>로 실행해 주세요.';
    });
  };

  global.App = App;
  document.addEventListener('DOMContentLoaded', App.init);
})(window);
