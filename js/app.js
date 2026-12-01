/* 앱 초기화와 이벤트 연결 */
(function (global) {
  'use strict';

  var esc = global.Util.esc;
  var App = {
    state: {
      schoolId: null,
      uniName: null,
      unitKey: null,
      result: null
    },
    uploaded: []
  };

  function setStep(n) {
    document.querySelectorAll('.step').forEach(function (el) {
      el.classList.toggle('is-done', Number(el.dataset.step) <= n);
    });
  }

  function updateResult() {
    var school = App.currentSchool();
    var uni = global.Data.findUniversity(App.state.uniName);
    var unit = null;
    if (uni && App.state.unitKey !== null && App.state.unitKey !== '') {
      unit = (uni.units || [])[Number(App.state.unitKey)] || null;
    }
    var uniEmpty = uni && (!uni.units || !uni.units.length);
    if (school && unit) {
      App.state.result = global.Match.match(school, unit);
      setStep(3);
      store();
    } else if (uniEmpty && App.state.uniName) {
      App.state.result = null;
      setStep(school ? 2 : 1);
      global.UI.renderNoUnits(uni);
      return;
    } else {
      App.state.result = null;
      setStep(school ? 2 : 1);
    }
    global.UI.state.schoolId = App.state.schoolId;
    global.UI.state.uniName = App.state.uniName;
    global.UI.state.unitKey = App.state.unitKey;
    global.UI.state.result = App.state.result;
    global.UI.renderResult();
  }

  function store() {
    global.Store.saveSelection({
      schoolId: App.state.schoolId,
      uniName: App.state.uniName,
      unitKey: App.state.unitKey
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

    /* 대학·모집단위 */
    document.getElementById('uniSearch').addEventListener('input', global.Util.debounce(function () {
      global.UI.renderUniSelect();
    }, 160));
    document.getElementById('uniSelect').addEventListener('change', function (e) {
      App.state.uniName = e.target.value || null;
      App.state.unitKey = null;
      global.UI.renderUnitSelect();
      updateResult();
    });
    document.getElementById('unitSelect').addEventListener('change', function (e) {
      App.state.unitKey = e.target.value;
      updateResult();
    });

    document.getElementById('btnCompare').addEventListener('click', function () {
      if (!App.state.uniName) { global.Util.toast('대학을 먼저 선택하세요'); return; }
      var uni = global.Data.findUniversity(App.state.uniName);
      var card = document.getElementById('resultCard');
      if (!uni || !App.state.result) { global.Util.toast('모집단위를 먼저 선택하세요'); return; }
      var school = App.currentSchool();
      var rows = uni.units.map(function (u) {
        var m = global.Match.match(school, u);
        var pct = m.totalSum.total ? Math.round(m.totalSum.met / m.totalSum.total * 100) : 0;
        return '<tr><td>' + esc(u.unit || '(미기재)') + '</td><td>' + m.coreSum.met + '/' + m.coreSum.total +
          '</td><td>' + m.recSum.met + '/' + m.recSum.total + '</td><td>' + m.totalSum.none + '</td><td>' + pct + '%</td></tr>';
      }).join('');
      var html = '<div class="res-head"><div><div class="res-title">' + esc(school.name) + ' × ' + esc(uni.name) +
        '</div><div class="res-sub">같은 대학 모집단위별 충족도 비교</div></div></div>' +
        '<div class="table-wrap"><table class="subj"><thead><tr><th>모집단위</th><th>핵심 충족</th><th>권장 충족</th><th>미개설</th><th>충족률</th></tr></thead><tbody>' +
        rows + '</tbody></table></div>' +
        '<p class="src">충족 = 개설 + 택1 조건부. 모집단위 이름은 자료집 표기 그대로입니다.</p>';
      var body = document.getElementById('resultBody');
      var empty = document.getElementById('resultEmpty');
      body.innerHTML = html;
      body.hidden = false;
      empty.hidden = true;
      card.scrollIntoView({ behavior: 'smooth', block: 'start' });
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
      var t = document.getElementById('aiOutput').textContent;
      if (navigator.clipboard) navigator.clipboard.writeText(t).then(function () { global.Util.toast('복사했습니다'); });
    });

    document.addEventListener('click', function (e) {
      if (e.target && e.target.id === 'btnAi') {
        document.getElementById('aiBackdrop').hidden = false;
        document.getElementById('aiModal').hidden = false;
        document.getElementById('aiOutput').textContent = '브리핑 생성을 누르세요.';
        App.refreshAiButtons();
      }
    });

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') {
        global.AI.closeSettings();
        global.Upload.close();
        document.getElementById('aiBackdrop').hidden = true;
        document.getElementById('aiModal').hidden = true;
      }
    });
  }

  function fillStats() {
    var sc = global.Data.statusCounts();
    document.getElementById('statSchools').textContent = global.Data.schools.length;
    document.getElementById('statParsed').textContent = sc.verified + sc.partial;
    document.getElementById('statUnis').textContent =
      global.Data.universities.filter(function (u) {
        return u.status !== 'unspecified' && u.status !== 'not_parsed';
      }).length;
    document.getElementById('statUnits').textContent = global.Data.unitCount();
    document.getElementById('st-Verified').textContent = sc.verified;
    document.getElementById('st-Partial').textContent = sc.partial;
    document.getElementById('st-Manual').textContent = sc.needs_manual;
    document.getElementById('st-Pdf').textContent = '∞';
    document.getElementById('footDate').textContent = (global.Data.meta.schools.generatedAt || '2026-12-01') + ' 기준';
  }

  function restore() {
    var sel = global.Store.getSelection();
    if (sel.uniName) App.state.uniName = sel.uniName;
    if (sel.unitKey !== undefined && sel.unitKey !== null) App.state.unitKey = sel.unitKey;
    if (sel.schoolId && global.Data.bySchoolId[sel.schoolId]) App.state.schoolId = sel.schoolId;
    global.UI.renderUniSelect();
    global.UI.renderUnitSelect();
    global.UI.renderSchoolList();
    updateResult();
  }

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

  /* data.js 가 subjects.json 도 읽도록 보완 */
  global.App = App;
  document.addEventListener('DOMContentLoaded', App.init);
})(window);
