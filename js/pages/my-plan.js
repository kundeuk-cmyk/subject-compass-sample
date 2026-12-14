(function () {
  'use strict';

  var esc = window.Shell.esc;
  var state = { unisDoc: null, school: null, reportModel: null, lastFacts: null };

  function renderScenarios() {
    var list = window.Store.getScenarios();
    var box = document.getElementById('scenarioListBox');
    var curId = window.Store.getContext().activeScenarioId;

    if (!list.length) {
      box.innerHTML = '<div class="empty-state">저장된 시나리오가 없습니다. ‘현재 설계 새로 저장’을 눌러 첫 시나리오를 만드세요.</div>';
    } else {
      box.innerHTML = list.map(function (sc) {
        var active = sc.id === curId ? ' style="border-color:var(--accent);background:var(--accent-soft)"' : '';
        return '<div class="row" style="justify-content:space-between;padding:0.6rem 0.75rem;border:1px solid var(--border);border-radius:var(--radius-sm)"' + active + '>' +
          '  <div><strong>' + esc(sc.title || '시나리오') + '</strong>' +
          '  <div class="muted">' + esc(sc.schoolName || '고교 미선택') + ' · ' + esc(sc.cohortYear || '') + ' 입학 · 목표 ' + (sc.targets ? sc.targets.length : 0) + '학과</div></div>' +
          '  <div class="row">' +
          '    <button type="button" class="btn btn-sm btn-soft" data-load-scn="' + esc(sc.id) + '">활성화</button>' +
          '    <button type="button" class="btn btn-sm" data-rename-scn="' + esc(sc.id) + '">이름 변경</button>' +
          '    <button type="button" class="btn btn-sm" data-dup-scn="' + esc(sc.id) + '">복제</button>' +
          '    <button type="button" class="btn btn-sm btn-danger" data-del-scn="' + esc(sc.id) + '">삭제</button>' +
          '  </div>' +
          '</div>';
      }).join('');
    }

    var selA = document.getElementById('cmpScnA');
    var selB = document.getElementById('cmpScnB');
    var optHtml = list.map(function (sc, i) {
      return '<option value="' + esc(sc.id) + '"' + (i === 0 ? ' selected' : '') + '>' + esc(sc.title) + '</option>';
    }).join('');
    selA.innerHTML = optHtml || '<option value="">시나리오 없음</option>';
    selB.innerHTML = list.map(function (sc, i) {
      return '<option value="' + esc(sc.id) + '"' + (i === Math.min(1, list.length - 1) ? ' selected' : '') + '>' + esc(sc.title) + '</option>';
    }).join('') || '<option value="">시나리오 없음</option>';

    renderScenarioCompare();

    box.querySelectorAll('[data-load-scn]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var found = window.Store.getScenarios().find(function (s) { return s.id === btn.getAttribute('data-load-scn'); });
        if (!found) return;
        window.Store.updateContext({
          selectedSchoolId: found.schoolId || null,
          selectedSchoolName: found.schoolName || '',
          cohortYear: found.cohortYear || '2026',
          targets: found.targets || [],
          semesterPlan: found.semesterPlan || { '1-1': [], '1-2': [], '2-1': [], '2-2': [], '3-1': [], '3-2': [] },
          activeScenarioId: found.id
        });
        refreshAll();
      });
    });

    var renameDlg = document.getElementById('renameScenarioDialog');
    var renameInp = document.getElementById('inpRenameTitle');
    box.querySelectorAll('[data-rename-scn]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var sid = btn.getAttribute('data-rename-scn');
        var found = window.Store.getScenarios().find(function (s) { return s.id === sid; });
        renameDlg.dataset.targetId = sid;
        renameInp.value = found ? (found.title || '') : '';
        renameDlg.showModal();
      });
    });

    box.querySelectorAll('[data-dup-scn]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        window.Store.duplicateScenario(btn.getAttribute('data-dup-scn'));
        window.Shell.toast('시나리오를 복제했습니다.');
        renderScenarios();
      });
    });

    box.querySelectorAll('[data-del-scn]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        window.Store.deleteScenario(btn.getAttribute('data-del-scn'));
        renderScenarios();
      });
    });
  }

  function renderScenarioCompare() {
    var list = window.Store.getScenarios();
    var out = document.getElementById('scenarioCompareOut');
    var a = list.find(function (s) { return s.id === document.getElementById('cmpScnA').value; });
    var b = list.find(function (s) { return s.id === document.getElementById('cmpScnB').value; });
    if (!a || !b) {
      out.innerHTML = '<div class="muted">비교할 시나리오가 1개 이상 필요합니다.</div>';
      return;
    }
    function countPlan(p) {
      return Object.keys(p || {}).reduce(function (sum, k) { return sum + ((p[k] && p[k].length) || 0); }, 0);
    }
    out.innerHTML = '<div class="table-wrap"><table class="data-table"><thead><tr><th>비교 항목</th><th>' + esc(a.title) + '</th><th>' + esc(b.title) + '</th></tr></thead><tbody>' +
      '<tr><td>기준 고교</td><td>' + esc(a.schoolName || '-') + '</td><td>' + esc(b.schoolName || '-') + '</td></tr>' +
      '<tr><td>입학년도</td><td>' + esc(a.cohortYear || '-') + '</td><td>' + esc(b.cohortYear || '-') + '</td></tr>' +
      '<tr><td>목표 모집단위 수</td><td class="num">' + (a.targets ? a.targets.length : 0) + '개</td><td class="num">' + (b.targets ? b.targets.length : 0) + '개</td></tr>' +
      '<tr><td>학기 그리드 과목 수</td><td class="num">' + countPlan(a.semesterPlan) + '과목</td><td class="num">' + countPlan(b.semesterPlan) + '과목</td></tr>' +
      '</tbody></table></div>';
  }

  function renderReportStudio() {
    var ctx = window.Store.getContext();
    var memoKey = ctx.activeScenarioId || 'default';
    var memo = window.Store.getMemo(memoKey);
    document.getElementById('localMemoInput').value = memo;

    var unis = (state.unisDoc && state.unisDoc.universities) || [];
    var targets = (ctx.targets || []).map(function (t) {
      var u = unis.find(function (x) { return x.id === t.uniId; });
      var un = u && (u.units || []).find(function (y) { return y.unitId === t.unitId; });
      return u && un ? { uni: u, unit: un } : null;
    }).filter(Boolean);

    var analyses = state.school && targets.length
      ? window.MatchEngine.analyzeMultiTarget(state.school, targets, { cohortYear: ctx.cohortYear }).analyses
      : [];

    var reqMap = {}, recMap = {};
    targets.forEach(function (t) {
      (t.unit.coreSubjects || []).forEach(function (s) { reqMap[s] = true; });
      (t.unit.recSubjects || []).forEach(function (s) { if (!reqMap[s]) recMap[s] = true; });
    });
    var feas = state.school && targets.length
      ? window.ConstraintEngine.analyzeFeasibility(state.school, { required: Object.keys(reqMap), recommended: Object.keys(recMap) }, { cohortYear: ctx.cohortYear })
      : null;

    var planVal = window.ConstraintEngine.validatePlan(state.school, ctx.semesterPlan, { cohortYear: ctx.cohortYear });
    var missing = [];
    analyses.forEach(function (a) {
      a.core.concat(a.rec).forEach(function (it) {
        if ((it.offeringStatus === 'not_offered_confirmed' || it.offeringStatus === 'data_unavailable') && !missing.some(function (x) { return x.name === it.label; })) {
          missing.push({ name: it.label, gapType: it.offeringStatus });
        }
      });
    });
    var rem = window.RemediationEngine.analyzeGaps({ region: (state.school && state.school.area) || '서울', missingSubjects: missing, cohortYear: ctx.cohortYear });

    state.lastFacts = {
      school: state.school ? { name: state.school.name, area: state.school.area, cohort: ctx.cohortYear, status: state.school.dataStatus } : null,
      targets: analyses
    };

    try {
      state.reportModel = window.ReportEngine.buildReportModel({
        scenarioTitle: (state.school ? state.school.name : '미선택 고교') + ' 진학 교육과정 설계 보고서',
        school: state.school,
        targets: targets,
        matchAnalyses: analyses,
        feasibility: feas,
        planValidation: planVal,
        remediationGuide: rem,
        cohortYear: ctx.cohortYear,
        memoText: memo
      });
      document.getElementById('reportStudioBody').innerHTML = window.ReportEngine.toPrintableHtml(state.reportModel);
      applySectionToggles();
    } catch (err) {
      document.getElementById('reportStudioBody').innerHTML =
        '<div class="banner banner-error">보고서 안전성 검사 오류: ' + esc(err.message) + '</div>';
    }
  }

  function applySectionToggles() {
    var body = document.getElementById('reportStudioBody');
    if (!body) return;
    var vis = {};
    document.querySelectorAll('#reportSectionToggles [data-rsec]').forEach(function (cb) {
      vis[cb.getAttribute('data-rsec')] = cb.checked;
    });
    body.querySelectorAll('h2, h3').forEach(function (h) {
      var m = /^(\d+)\./.exec((h.textContent || '').trim());
      if (!m) return;
      var show = vis[m[1]] !== false;
      h.hidden = !show;
      var sib = h.nextElementSibling;
      while (sib && !/^H[23]$/.test(sib.tagName)) {
        sib.hidden = !show;
        sib = sib.nextElementSibling;
      }
    });
  }

  function refreshAll() {
    var ctx = window.Store.getContext();
    return window.DataLoader.loadSchoolById(ctx.selectedSchoolId).then(function (sc) {
      state.school = sc;
      renderScenarios();
      renderReportStudio();
    });
  }

  function loadSettingsUi() {
    var cfg = window.Store.getSettings();
    document.getElementById('setLlmProvider').value = cfg.llmProvider || 'none';
    document.getElementById('setLlmKey').value = cfg.llmKey || '';
  }

  window.Shell.initShell('my-plan');
  Promise.all([
    window.DataLoader.ensureEnginesReady(),
    window.DataLoader.loadUniversities()
  ]).then(function (res) {
    state.unisDoc = res[1];
    loadSettingsUi();
    return refreshAll();
  });

  document.getElementById('cmpScnA').addEventListener('change', renderScenarioCompare);
  document.getElementById('cmpScnB').addEventListener('change', renderScenarioCompare);

  document.getElementById('btnSaveCurAsNew').addEventListener('click', function () {
    var ctx = window.Store.getContext();
    window.Store.saveScenario({
      title: (state.school ? state.school.name : '설계안') + ' (' + new Date().toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' }) + ')',
      schoolId: ctx.selectedSchoolId,
      schoolName: state.school ? state.school.name : ctx.selectedSchoolName,
      cohortYear: ctx.cohortYear,
      targets: ctx.targets || [],
      semesterPlan: ctx.semesterPlan
    });
    window.Shell.toast('새 시나리오를 저장했습니다.');
    refreshAll();
  });

  document.getElementById('btnSaveMemo').addEventListener('click', function () {
    var ctx = window.Store.getContext();
    window.Store.setMemo(ctx.activeScenarioId || 'default', document.getElementById('localMemoInput').value);
    window.Shell.toast('상담 메모를 로컬 저장소에 저장했습니다.');
    renderReportStudio();
  });

  function safeCopy(text, okMsg) {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      navigator.clipboard.writeText(text).then(function () {
        if (okMsg) window.Shell.toast(okMsg);
      }).catch(function () {
        if (okMsg) window.Shell.toast(okMsg + ' (클립보드 권한 제한 시 직접 복사하세요)');
      });
    } else if (okMsg) {
      window.Shell.toast(okMsg);
    }
  }

  document.getElementById('btnPrintReport').addEventListener('click', function () { window.print(); });
  document.getElementById('btnCopyMd').addEventListener('click', function () {
    if (!state.reportModel) return;
    safeCopy(window.ReportEngine.toMarkdown(state.reportModel), 'Markdown 보고서를 복사했습니다.');
  });
  document.getElementById('btnCopyText').addEventListener('click', function () {
    if (!state.reportModel) return;
    safeCopy(window.ReportEngine.toPlainText(state.reportModel), '텍스트 보고서를 복사했습니다.');
  });
  document.getElementById('btnGenShareUrl').addEventListener('click', function () {
    var ctx = window.Store.getContext();
    var url = window.UrlCodec.encodeShareUrl('planner.html', {
      schoolId: ctx.selectedSchoolId,
      cohortYear: ctx.cohortYear,
      targets: ctx.targets,
      semesterPlan: ctx.semesterPlan
    });
    var box = document.getElementById('shareUrlPreview');
    box.hidden = false;
    box.innerHTML = '<strong>공유 링크 생성 완료</strong> (로컬 상담 메모·API 키 완전 제외)<br><code class="mono" style="word-break:break-all">' + esc(url) + '</code>';
    safeCopy(url, '무손실 공유 URL을 생성했습니다.');
  });

  document.getElementById('btnShareShortReport').addEventListener('click', function () {
    var ctx = window.Store.getContext();
    var shortUrl = window.UrlCodec.encodeShortUrl('planner.html', {
      schoolId: ctx.selectedSchoolId,
      cohortYear: ctx.cohortYear,
      targets: ctx.targets,
      semesterPlan: ctx.semesterPlan
    });
    var box = document.getElementById('shareUrlPreview');
    box.hidden = false;
    box.innerHTML = '<strong>단축 URL (' + shortUrl.length + '자)</strong> (상담 메모·API 키 제외)<br><code class="mono" style="word-break:break-all">' + esc(shortUrl) + '</code>';
    if (navigator.share && typeof navigator.share === 'function') {
      navigator.share({ title: '과목나침반 설계 보고서', url: shortUrl }).catch(function () {});
    } else {
      safeCopy(shortUrl, '단축 공유 URL(' + shortUrl.length + '자)을 생성했습니다.');
    }
  });

  document.querySelectorAll('#reportSectionToggles [data-rsec]').forEach(function (cb) {
    cb.addEventListener('change', applySectionToggles);
  });

  var renameDlg = document.getElementById('renameScenarioDialog');
  document.getElementById('btnConfirmRename').addEventListener('click', function () {
    var sid = renameDlg.dataset.targetId;
    var val = document.getElementById('inpRenameTitle').value.trim();
    if (sid && val) {
      window.Store.renameScenario(sid, val);
      window.Shell.toast('시나리오 이름을 변경했습니다.');
      renderScenarios();
    }
    renameDlg.close();
  });
  ['btnCloseRenameDlg', 'btnCancelRenameDlg'].forEach(function (id) {
    document.getElementById(id).addEventListener('click', function () { renameDlg.close(); });
  });

  var resetDlg = document.getElementById('resetAllDialog');
  document.getElementById('btnOpenResetAll').addEventListener('click', function () { resetDlg.showModal(); });
  document.getElementById('btnConfirmResetAll').addEventListener('click', function () {
    window.Store.clearAllLocalData();
    resetDlg.close();
    loadSettingsUi();
    window.Shell.toast('모든 로컬·세션 데이터를 초기화했습니다.');
    refreshAll();
  });
  ['btnCloseResetDlg', 'btnCancelResetDlg'].forEach(function (id) {
    document.getElementById(id).addEventListener('click', function () { resetDlg.close(); });
  });

  document.getElementById('btnSaveSessionKey').addEventListener('click', function () {
    window.Store.saveSettings({
      llmProvider: document.getElementById('setLlmProvider').value,
      llmKey: document.getElementById('setLlmKey').value.trim()
    });
    window.Shell.toast('API 키를 현재 탭 sessionStorage에 저장했습니다.');
  });
  document.getElementById('btnClearSessionKey').addEventListener('click', function () {
    window.Store.clearSecrets();
    document.getElementById('setLlmKey').value = '';
    window.Shell.toast('세션 API 키를 삭제했습니다.');
  });
  document.getElementById('btnExportSettings').addEventListener('click', function () {
    var payload = window.Store.exportSettings();
    var blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'subject-compass-settings.json';
    a.click();
    window.Shell.toast('API 키를 제외한 설정 JSON을 내보냈습니다.');
  });
  document.getElementById('inpImportSettings').addEventListener('change', function (ev) {
    var f = ev.target.files && ev.target.files[0];
    if (!f) return;
    f.text().then(function (txt) {
      window.Store.importSettings(JSON.parse(txt));
      loadSettingsUi();
      refreshAll();
      window.Shell.toast('설정을 불러왔습니다.');
    }).catch(function (e) { window.Shell.toast('불러오기 오류: ' + e.message); });
  });

  // 선택적 AI 브리핑 <dialog>
  var aiDlg = document.getElementById('aiBriefingDialog');
  var chkConsent = document.getElementById('chkAiConsent');
  var btnRunAi = document.getElementById('btnRunAiBriefing');
  document.getElementById('btnOpenAiBriefing').addEventListener('click', function () {
    var cfg = window.Store.getSettings();
    var out = document.getElementById('aiBriefingOut');
    var hasKey = cfg.llmProvider && cfg.llmProvider !== 'none' && !!cfg.llmKey;
    var facts = state.lastFacts || {};
    var hasFacts = !!(facts.school || (facts.targets && facts.targets.length));
    chkConsent.checked = false;
    btnRunAi.disabled = true;
    // 키·사실이 없으면 동의 체크 전에 이유를 먼저 알려 준다(실행 후 오류로 끝나지 않게)
    if (!hasKey) {
      out.textContent = '이 브라우저 세션에 LLM 제공자·API 키가 설정되어 있지 않습니다. 같은 화면의 ‘세션 API 키 및 설정 백업’에서 제공자와 키를 저장하면 사용할 수 있고, 키 없이도 비LLM 상담 보고서 스튜디오로 같은 내용을 만들 수 있습니다.';
    } else if (!hasFacts) {
      out.textContent = '먼저 위에서 고교와 목표 모집단위를 고르면 브리핑에 쓸 사실이 준비됩니다.';
    } else {
      out.textContent = '동의 체크 후 ‘요약 생성’을 누르세요.';
    }
    aiDlg.showModal();
  });
  chkConsent.addEventListener('change', function () { btnRunAi.disabled = !chkConsent.checked; });
  ['btnCloseAiDlg', 'btnCancelAiDlg'].forEach(function (id) {
    document.getElementById(id).addEventListener('click', function () { aiDlg.close(); });
  });
  btnRunAi.addEventListener('click', function () {
    var cfg = window.Store.getSettings();
    var out = document.getElementById('aiBriefingOut');
    if (cfg.llmProvider === 'none' || !cfg.llmKey) {
      out.textContent = '세션 API 키가 설정되지 않았습니다. 오른쪽 설정에서 제공자와 키를 저장하거나, 기본 비LLM 보고서 스튜디오를 사용하세요.';
      return;
    }
    out.textContent = '외부 LLM 응답 생성 중...';
    window.AiBriefing.requestBriefing({
      consentGiven: chkConsent.checked,
      provider: cfg.llmProvider,
      apiKey: cfg.llmKey,
      facts: state.lastFacts
    }).then(function (res) {
      out.innerHTML = '<div>' + esc(res.text).replace(/\n/g, '<br>') + '</div>' +
        '<div class="muted" style="margin-top:0.5rem">검증: ' + (res.validation.ok ? '이상 없음' : esc(JSON.stringify(res.validation))) + '</div>';
    }).catch(function (err) {
      out.textContent = '생성 중단: ' + err.message;
    });
  });
})();
