(function () {
  'use strict';

  var esc = window.Shell.esc;
  var TERMS = ['1-1', '1-2', '2-1', '2-2', '3-1', '3-2'];
  var state = {
    idx: null,
    unisDoc: null,
    school: null,
    activeTab: 'matrix',
    targetObjects: [] // [{ uni, unit }]
  };

  function switchTab(tabId) {
    state.activeTab = tabId;
    document.querySelectorAll('[data-ptab]').forEach(function (btn) {
      btn.setAttribute('aria-selected', btn.getAttribute('data-ptab') === tabId ? 'true' : 'false');
    });
    ['matrix', 'feasibility', 'grid', 'remediation'].forEach(function (id) {
      var el = document.getElementById('ptab-' + id);
      if (el) el.hidden = id !== tabId;
    });
  }

  function resolveTargetObjects() {
    var ctx = window.Store.getContext();
    var unis = (state.unisDoc && state.unisDoc.universities) || [];
    state.targetObjects = (ctx.targets || []).map(function (t) {
      var uni = unis.find(function (u) { return u.id === t.uniId; });
      var unit = uni && (uni.units || []).find(function (un) { return un.unitId === t.unitId; });
      return uni && unit ? { uni: uni, unit: unit } : null;
    }).filter(Boolean);
  }

  function renderContextBar() {
    var ctx = window.Store.getContext();
    document.getElementById('plCohortSelect').value = ctx.cohortYear || '2026';
    var lbl = document.getElementById('plSchoolActiveLabel');
    if (state.school) {
      lbl.innerHTML = '적용 중: <strong>' + esc(state.school.name) + '</strong> (' +
        esc(state.school.area + ' ' + state.school.district + ' · ' + state.school.dataStatus) + ')';
    } else {
      lbl.textContent = '선택된 학교가 없습니다 (위 입력창에서 검색 후 적용하세요)';
    }

    var chips = document.getElementById('plTargetChips');
    if (!state.targetObjects.length) {
      chips.innerHTML = '<span class="muted">목표 모집단위 없음 (위 선택창에서 최대 5개까지 추가)</span>';
    } else {
      chips.innerHTML = state.targetObjects.map(function (t) {
        return '<span class="badge badge-actual" style="gap:0.4rem">' +
          esc(t.uni.name + ' · ' + t.unit.unit) +
          ' <button type="button" class="btn btn-sm" style="min-height:20px;padding:0 5px;border:0;background:transparent" aria-label="' +
          esc(t.unit.unit + ' 제거') + '" data-remove-unit="' + esc(t.unit.unitId) + '">×</button></span>';
      }).join('');
      chips.querySelectorAll('[data-remove-unit]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          var uid = btn.getAttribute('data-remove-unit');
          var next = (window.Store.getContext().targets || []).filter(function (x) { return x.unitId !== uid; });
          window.Store.updateContext({ targets: next });
          refreshAll();
        });
      });
    }

    // 다차원 정책/연도 참고 안내 배너
    var cohort = document.getElementById('plCohortSelect').value;
    var polRes = window.PolicyEngine.resolveAdmissionYear(cohort, ['2028']);
    var currPol = window.PolicyEngine.getCurriculumPolicy({ cohortYear: cohort, grade: 2, courseType: '일반선택', schoolKind: state.school ? state.school.kind : '일반고' });
    var nb = document.getElementById('plNoticeBanner');
    nb.hidden = false;
    nb.innerHTML = '<strong>연계 기준</strong>: ' + esc(polRes.notice) +
      (currPol.completionRule.retroactiveApplied ? ' · <strong>2026 학점 이수 개편 적용</strong>: 선택과목 출석률 2/3 기준 적용(성취율 40% 폐지).' : '');
  }

  function renderMatrixTab() {
    var box = document.getElementById('ptab-matrix');
    if (!state.school || !state.targetObjects.length) {
      box.innerHTML = '<div class="empty-state">상단 컨텍스트 바에서 고등학교와 목표 모집단위(1~5개)를 선택하면 6대 독립 사실 상태 매트릭스가 표시됩니다.</div>';
      return;
    }
    var cohort = window.Store.getContext().cohortYear || '2026';
    var multi = window.MatchEngine.analyzeMultiTarget(state.school, state.targetObjects, { cohortYear: cohort });

    var html = '<div class="card-header" style="margin-bottom:0">' +
      '<h2 class="card-title">과목 매칭 매트릭스 (' + esc(state.school.name) + ' · ' + multi.targetCount + '개 모집단위)</h2>' +
      '<span class="muted">편성 확인 / 선택군 조건부 / 미편성 확인 / 확인 불가(partial·미확인 범위) 엄격 구분</span>' +
      '</div>';

    if (state.school.dataStatus !== 'verified' || (state.school.coverageScope && state.school.coverageScope.completeness !== 'full')) {
      html += '<div class="banner banner-warn">현재 학교 편제 자료가 전체 학년·교과군 완전 검증 범위가 아니므로, 편제표에서 발견되지 않은 과목은 임의로 미편성 단정하지 않고 <strong>확인 불가</strong>로 표시합니다.</div>';
    }
    if (state.school.neis && state.school.neis.mappedStatus === 'mapped') {
      var sn = state.school.neis;
      html += '<div class="banner banner-info"><strong>NEIS 시간표 교차검증</strong> (정적 기준일: ' + esc(sn.referenceDate || '-') +
        ' · 학교코드 ' + esc((sn.atptCode || '') + '/' + (sn.schoolCode || '')) +
        ' · 입학년도·학기 개설확인 <strong>' + esc(sn.exactMatchedCount != null ? sn.exactMatchedCount : (sn.matchedCurriculumCount || 0)) + '과목</strong>' +
        ' · 타 연도·학기 참고이력 ' + esc(sn.referenceHistoryCount || 0) + '과목' +
        ' · 시간표 단독 관측 ' + esc((sn.neisOnlySubjects || []).length) + '과목) — 입학년도+학기가 일치한 경우에만 개설확인으로 표기하며 미관측 과목을 미편성·폐강으로 단정하지 않습니다.</div>';
    }

    multi.analyses.forEach(function (a, idx) {
      var popId = 'provPop_' + idx;
      var uniSrc = a.provenance.universitySource || {};
      var actualCnt = (a.coreSummary.actualClassVerified || 0) + (a.recSummary.actualClassVerified || 0);
      html += '<div class="card" style="box-shadow:none">' +
        '<div class="card-header">' +
        '  <div><strong>' + esc(a.uniName + ' — ' + a.unitName) + '</strong> ' +
        (a.admissionResolution && a.admissionResolution.isReferenceFallback
          ? '<span class="badge badge-cond">' + esc(a.admissionResolution.resolvedAdmissionYear) + ' 참고 기준</span>'
          : '<span class="badge badge-offered">' + esc(a.admissionResolution.resolvedAdmissionYear) + ' 기준</span>') +
        '  <div class="muted">핵심 ' + a.coreSummary.offeredConfirmed + '/' + a.coreSummary.total +
        ' · 교과 안내 ' + a.recSummary.offeredConfirmed + '/' + a.recSummary.total +
        (actualCnt > 0 ? (' · NEIS 시간표 개설확인 ' + actualCnt + '건') : '') +
        (a.coreSummary.dataUnavailable + a.recSummary.dataUnavailable > 0 ? (' · 확인 불가 ' + (a.coreSummary.dataUnavailable + a.recSummary.dataUnavailable) + '건') : '') +
        '</div></div>' +
        '  <button type="button" class="btn btn-sm btn-soft" popovertarget="' + popId + '">원문 출처 보기</button>' +
        '  <div id="' + popId + '" popover="auto" class="v2-popover">' +
        '    <strong>원문 추적 정보 (Provenance)</strong><br>' +
        '    학교 편제: ' + esc(a.provenance.schoolCurriculumVersion) + '<br>' +
        '    대입 안내: ' + esc(uniSrc.sourceTitle || '-') + ' (' + esc(uniSrc.sourcePage || '') + ' ' + esc(uniSrc.rawRowRef || '') + ')<br>' +
        (uniSrc.sourceUrl ? '<a href="' + esc(uniSrc.sourceUrl) + '" target="_blank" rel="noopener noreferrer">대학 원문 열기 ↗</a>' : '') +
        '  </div>' +
        '</div>';

      var allRows = a.core.map(function (c) { return Object.assign({ role: '핵심(필수)' }, c); })
        .concat(a.rec.map(function (r) { return Object.assign({ role: '권장·안내' }, r); }));

      if (!allRows.length) {
        html += '<p class="muted">모집단위별 별도 지정 과목 목록이 없습니다 (공시 원문 참고).</p>';
      } else {
        html += '<div class="table-wrap"><table class="data-table"><thead><tr><th>구분</th><th>제시 과목</th><th>상태(6대 사실)</th><th>편성 학기·학점·제약</th></tr></thead><tbody>' +
          allRows.map(function (it) {
            var meta = [];
            if (it.terms && it.terms.length) meta.push(it.terms.join(', '));
            else if (it.grades && it.grades.length) meta.push(it.grades.join('·') + '학년');
            if (it.credit) meta.push(it.credit + '학점');
            if (it.group) meta.push('선택군 ' + it.group + (it.pickLimit ? '(택' + it.pickLimit + ')' : '(택N 미확인)'));
            if (it.crosswalkMatch) meta.push('개정대응: ' + it.crosswalkMatch.matchedName + ' (자동대체 불가)');
            if (it.actualClassStatus !== 'verified_opened' && Array.isArray(it.otherTermObservations) && it.otherTermObservations.length) {
              var oo = it.otherTermObservations[0];
              meta.push('타 연도·학기 관측이력: ' + (oo.ay || '?') + '학년도 ' + (oo.grade || '?') + '-' + (oo.sem || '?'));
            }
            return '<tr>' +
              '<td>' + it.role + '</td>' +
              '<td><strong>' + esc(it.label) + '</strong>' + (it.matchedName && it.matchedName !== it.label ? ' <span class="muted">→ ' + esc(it.matchedName) + '</span>' : '') + '</td>' +
              '<td>' + window.Shell.statusBadge(it.offeringStatus, it.conditionalOrConstrained, it.actualClassStatus, it.otherTermObservations) +
              (it.remediationAvailable ? ' <span class="badge badge-remedy">보완 경로 있음</span>' : '') + '</td>' +
              '<td>' + esc(meta.join(' · ') || '-') + '</td></tr>';
          }).join('') +
          '</tbody></table></div>';
      }
      html += '</div>';
    });

    box.innerHTML = html;
  }

  function combinedRequirements() {
    var reqMap = {}, recMap = {};
    state.targetObjects.forEach(function (t) {
      (t.unit.coreSubjects || []).forEach(function (s) { reqMap[s] = true; });
      (t.unit.recSubjects || []).forEach(function (s) { if (!reqMap[s]) recMap[s] = true; });
    });
    return { required: Object.keys(reqMap), recommended: Object.keys(recMap) };
  }

  function renderFeasibilityTab() {
    var box = document.getElementById('ptab-feasibility');
    if (!state.school || !state.targetObjects.length) {
      box.innerHTML = '<div class="empty-state">고등학교와 목표 모집단위를 선택하면 선택군(택N)·선수과목 동시 수강 가능성을 계산합니다.</div>';
      return;
    }
    var reqs = combinedRequirements();
    var cohort = window.Store.getContext().cohortYear || '2026';
    var res = window.ConstraintEngine.analyzeFeasibility(state.school, reqs, { cohortYear: cohort });

    var html = '<div class="card-header" style="margin-bottom:0">' +
      '<h2 class="card-title">동시 수강 가능성 및 제약 분석 (5대 상태)</h2>' +
      window.Shell.feasibilityBadge(res.feasibilityStatus) +
      '</div>' +
      '<p class="muted">합산 대상: 핵심(필수) ' + reqs.required.length + '과목 · 권장 ' + reqs.recommended.length + '과목 · 탐색 노드 ' + res.nodesExplored + '회</p>';

    if (res.conflicts.length) {
      html += '<div class="banner banner-error"><strong>수강 불가 / 충돌 지점 (' + res.conflicts.length + '건)</strong><ul>' +
        res.conflicts.map(function (c) { return '<li>' + esc(c.message) + '</li>'; }).join('') + '</ul></div>';
    }
    if (res.indeterminateReasons.length) {
      html += '<div class="banner banner-warn"><strong>확인 불가 사유 (' + res.indeterminateReasons.length + '건 — 임의 확정 제외)</strong><ul>' +
        res.indeterminateReasons.map(function (r) { return '<li>' + esc(r.message) + '</li>'; }).join('') + '</ul></div>';
    }
    if (res.warnings.length) {
      html += '<div class="banner banner-info"><strong>유의·권장 선수 확인 (' + res.warnings.length + '건)</strong><ul>' +
        res.warnings.map(function (w) { return '<li>' + esc(w.message) + '</li>'; }).join('') + '</ul></div>';
    }
    if (res.sampleSchedule.length) {
      html += '<div><h3>가능 이수 과목 조합 예시 (' + res.sampleSchedule.length + '과목)</h3>' +
        '<div class="row">' + res.sampleSchedule.map(function (s) {
          return '<span class="badge badge-offered">' + esc(s.name) + (s.terms && s.terms.length ? ' (' + esc(s.terms.join(',')) + ')' : '') + '</span>';
        }).join('') + '</div></div>';
    }

    box.innerHTML = html;
  }

  function renderGridTab() {
    var box = document.getElementById('ptab-grid');
    var ctx = window.Store.getContext();
    var plan = ctx.semesterPlan || { '1-1': [], '1-2': [], '2-1': [], '2-2': [], '3-1': [], '3-2': [] };
    var cohort = ctx.cohortYear || '2026';

    var val = window.ConstraintEngine.validatePlan(state.school, plan, {
      cohortYear: cohort,
      schoolKind: state.school ? state.school.kind : '일반고'
    });
    var cv = val.creditValidation;

    var schoolSubOptions = state.school && state.school.subjects
      ? state.school.subjects.map(function (s) {
          return '<option value="' + esc(s.name) + '">' + esc(s.name) + ' (' + esc(s.gua) + ')</option>';
        }).join('')
      : '';

    var html = '<div class="card-header" style="margin-bottom:0">' +
      '<div><h2 class="card-title">6학기 수강계획 그리드 · 교육과정 정책 검증</h2>' +
      '<span class="muted">192학점(교과 174 + 창체 18) · 국수영 81학점 상한(한국사 제외) · 선수과목 순서 점검</span></div>' +
      '<div class="row">' +
      '  <button type="button" id="btnAutoFillPlan" class="btn btn-sm btn-primary"' + (state.school && state.targetObjects.length ? '' : ' disabled') + '>목표 과목 자동 배치</button>' +
      '  <button type="button" id="btnClearPlan" class="btn btn-sm">그리드 비우기</button>' +
      '</div></div>';

    if (cv) {
      var bannerCls = cv.violations.length ? 'banner-error' : (cv.status === 'provisional_incomplete' ? 'banner-warn' : 'banner-info');
      html += '<div class="banner ' + bannerCls + '">' +
        '<strong>정책 판정: ' + esc(cv.status) + '</strong> · 배치 교과 학점: <strong>' + cv.totalSubjectCredits + '학점</strong> / 174학점 기준 · ' +
        '국·수·영 합계: <strong>' + cv.kmeCredits + '</strong> / ' + cv.effectiveKmeCap + '학점 상한 (한국사 ' + cv.koreaHistoryCredits + '학점 제외)' +
        (cv.unconfirmedCreditsCount > 0 ? '<br>학점 미확인 과목 ' + cv.unconfirmedCreditsCount + '개 포함(참고 기본학점 표시 중 — 학교 편제표 재확인 필요).' : '') +
        (cv.violations.length ? '<ul>' + cv.violations.map(function (v) { return '<li>' + esc(v.message) + '</li>'; }).join('') + '</ul>' : '') +
        '</div>';
    }

    if (val.errors.length || val.warnings.length) {
      html += '<div class="banner banner-warn"><strong>수강계획 점검 항목</strong><ul>' +
        val.errors.concat(val.warnings).slice(0, 8).map(function (x) { return '<li>' + esc(x.message) + '</li>'; }).join('') +
        '</ul></div>';
    }

    html += '<div class="row">' +
      '<select id="gridAddTerm" class="select" style="width:120px">' + TERMS.map(function (t) { return '<option value="' + t + '">' + t + '</option>'; }).join('') + '</select>' +
      '<input id="gridAddSubject" class="input" style="max-width:260px" placeholder="과목명 선택 또는 직접 입력" list="gridSchoolSubjList">' +
      '<datalist id="gridSchoolSubjList">' + schoolSubOptions + '</datalist>' +
      '<button type="button" id="btnGridAddSubj" class="btn btn-sm btn-soft">학기에 추가</button>' +
      '</div>';

    html += '<div class="cols-3">';
    TERMS.forEach(function (term) {
      var items = plan[term] || [];
      html += '<div class="card" style="box-shadow:none;padding:0.85rem">' +
        '<div class="row" style="justify-content:space-between;margin-bottom:0.5rem"><strong>' + term + '학기</strong><span class="muted">' + items.length + '과목</span></div>' +
        '<div class="stack" style="gap:0.35rem">' +
        (items.length ? items.map(function (it, idx) {
          var nm = typeof it === 'string' ? it : it.name;
          return '<div class="row" style="justify-content:space-between;padding:0.3rem 0.5rem;background:var(--surface-subtle);border-radius:6px">' +
            '<span style="font-size:0.875rem">' + esc(nm) + '</span>' +
            '<button type="button" class="btn btn-sm" style="min-height:22px;padding:0 6px" data-rm-term="' + term + '" data-rm-idx="' + idx + '" aria-label="' + esc(nm + ' 삭제') + '">×</button></div>';
        }).join('') : '<span class="muted">배치된 과목 없음</span>') +
        '</div></div>';
    });
    html += '</div>';

    box.innerHTML = html;

    document.getElementById('btnAutoFillPlan').addEventListener('click', function () {
      var out = window.ConstraintEngine.autoFillPlan(state.school, combinedRequirements(), plan, { cohortYear: cohort });
      window.Store.updateContext({ semesterPlan: out.plan });
      window.Shell.toast('목표 과목을 학기 그리드에 자동 배치했습니다.');
      renderGridTab();
    });

    document.getElementById('btnClearPlan').addEventListener('click', function () {
      window.Store.updateContext({ semesterPlan: { '1-1': [], '1-2': [], '2-1': [], '2-2': [], '3-1': [], '3-2': [] } });
      renderGridTab();
    });

    document.getElementById('btnGridAddSubj').addEventListener('click', function () {
      var term = document.getElementById('gridAddTerm').value;
      var nm = document.getElementById('gridAddSubject').value.trim();
      if (!nm) return;
      var schoolSub = state.school && (state.school.subjects || []).find(function (s) { return s.name === nm; });
      var nextPlan = Object.assign({}, plan);
      nextPlan[term] = (nextPlan[term] || []).concat([{
        name: nm,
        gua: schoolSub ? schoolSub.gua : '기타',
        credit: schoolSub && schoolSub.credit ? schoolSub.credit : 4,
        creditConfirmed: schoolSub ? Boolean(schoolSub.creditConfirmed) : false
      }]);
      window.Store.updateContext({ semesterPlan: nextPlan });
      renderGridTab();
    });

    box.querySelectorAll('[data-rm-term]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var tm = btn.getAttribute('data-rm-term');
        var ix = Number(btn.getAttribute('data-rm-idx'));
        var nextPlan = Object.assign({}, plan);
        nextPlan[tm] = (nextPlan[tm] || []).filter(function (_, i) { return i !== ix; });
        window.Store.updateContext({ semesterPlan: nextPlan });
        renderGridTab();
      });
    });
  }

  function renderRemediationTab() {
    var box = document.getElementById('ptab-remediation');
    var area = (state.school && state.school.area) || '서울';
    var cohort = window.Store.getContext().cohortYear || '2026';

    var missing = [];
    var constrained = [];
    if (state.school && state.targetObjects.length) {
      var multi = window.MatchEngine.analyzeMultiTarget(state.school, state.targetObjects, { cohortYear: cohort });
      multi.analyses.forEach(function (a) {
        a.core.concat(a.rec).forEach(function (it) {
          if (it.offeringStatus === 'not_offered_confirmed' || it.offeringStatus === 'data_unavailable') {
            if (!missing.some(function (x) { return x.name === it.label; })) {
              missing.push({ name: it.label, gapType: it.offeringStatus });
            }
          } else if (it.conditionalOrConstrained && constrained.indexOf(it.label) === -1) {
            constrained.push(it.label);
          }
        });
      });
    }

    var rem = window.RemediationEngine.analyzeGaps({
      region: area,
      missingSubjects: missing,
      constrainedSubjects: constrained,
      cohortYear: cohort
    });

    var html = '<div class="card-header" style="margin-bottom:0">' +
      '<h2 class="card-title">외부 보완 이수 경로 (' + esc(rem.region) + ' 기준)</h2>' +
      '<span class="badge badge-remedy">' + esc(rem.guide.gradingNotices.jointOnline.rankGrade) + '</span>' +
      '</div>' +
      '<div class="banner banner-info"><strong>성적 처리 안내</strong>: ' + esc(rem.guide.gradingNotices.jointOnline.note) +
      '<br>' + esc(rem.guide.gradingNotices.outSchool.note) + '</div>';

    if (rem.items.length) {
      html += '<div class="table-wrap"><table class="data-table"><thead><tr><th>대상 과목</th><th>사유</th><th>이수 경로</th><th>지역 공식 안내</th></tr></thead><tbody>' +
        rem.items.map(function (it) {
          var links = it.primaryPaths.slice(0, 2).map(function (p) {
            return '<a href="' + esc(p.url) + '" target="_blank" rel="noopener noreferrer">' + esc(p.name) + ' ↗</a>';
          }).join('<br>');
          return '<tr><td><strong>' + esc(it.subjectName) + '</strong></td>' +
            '<td>' + esc(it.gapType) + '</td>' +
            '<td>' + esc(it.availableModes.join(', ')) + '</td>' +
            '<td>' + links + '</td></tr>';
        }).join('') + '</tbody></table></div>';
    } else {
      html += '<p class="muted">부족·조건부 과목이 없거나 기준 학교/목표 학과를 선택하지 않았습니다. 아래 ' + esc(rem.region) + ' 지역 공식 포털에서 강좌를 미리 확인할 수 있습니다.</p>';
    }

    html += '<div class="row">' +
      rem.guide.regionLinks.concat(rem.guide.nationalPortals).slice(0, 6).map(function (l) {
        return '<a class="btn btn-sm btn-soft" href="' + esc(l.url) + '" target="_blank" rel="noopener noreferrer">' + esc(l.name) + ' ↗</a>';
      }).join('') + '</div>';

    box.innerHTML = html;
  }

  function refreshAll() {
    resolveTargetObjects();
    var ctx = window.Store.getContext();
    return window.DataLoader.loadSchoolById(ctx.selectedSchoolId).then(function (sc) {
      state.school = sc;
      renderContextBar();
      renderMatrixTab();
      renderFeasibilityTab();
      renderGridTab();
      renderRemediationTab();
    });
  }

  function populatePickers() {
    var dl = document.getElementById('plSchoolDatalist');
    dl.innerHTML = (state.idx.schools || []).slice(0, 500).map(function (s) {
      return '<option value="' + esc(s.name) + ' (' + esc(s.area + ' ' + s.district) + ')"></option>';
    }).join('');

    var unitSel = document.getElementById('plUnitPicker');
    var opts = [];
    (state.unisDoc.universities || []).forEach(function (u) {
      (u.units || []).forEach(function (un) {
        if ((un.coreSubjects && un.coreSubjects.length) || (un.recSubjects && un.recSubjects.length)) {
          opts.push('<option value="' + esc(u.id + '|' + un.unitId) + '">' + esc(u.name + ' · ' + un.unit) + '</option>');
        }
      });
    });
    unitSel.innerHTML = opts.slice(0, 450).join('');
  }

  window.Shell.initShell('planner');
  document.querySelectorAll('[data-ptab]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      switchTab(btn.getAttribute('data-ptab'));
    });
  });

  Promise.all([
    window.DataLoader.ensureEnginesReady(),
    window.DataLoader.loadIndex(),
    window.DataLoader.loadUniversities()
  ]).then(function (res) {
    state.idx = res[1];
    state.unisDoc = res[2];
    populatePickers();

    // URL 파라미터 우선 복원 (무손실)
    var dec = window.UrlCodec.decodeParams(window.location.search);
    var patch = {};
    if (dec.schoolId) patch.selectedSchoolId = dec.schoolId;
    if (dec.cohortYear) patch.cohortYear = dec.cohortYear;
    if (dec.targetTokens && dec.targetTokens.length) {
      patch.targets = window.UrlCodec.resolveTargetsFromTokens(dec.targetTokens, state.unisDoc);
    }
    if (dec.semesterPlan) {
      patch.semesterPlan = Object.assign({}, window.Store.getContext().semesterPlan, dec.semesterPlan);
    }
    if (Object.keys(patch).length) window.Store.updateContext(patch);
    if (dec.tab && ['matrix', 'feasibility', 'grid', 'remediation'].indexOf(dec.tab) >= 0) {
      switchTab(dec.tab);
    }

    document.getElementById('btnSetSchool').addEventListener('click', function () {
      var raw = document.getElementById('plSchoolSearch').value.trim();
      var nameOnly = raw.split(' (')[0].trim().toLowerCase();
      var hit = (state.idx.schools || []).find(function (s) { return s.name.toLowerCase() === nameOnly; }) ||
        (state.idx.schools || []).find(function (s) { return s.name.toLowerCase().includes(nameOnly); });
      if (!hit) {
        window.Shell.toast('일치하는 고등학교를 찾지 못했습니다.');
        return;
      }
      window.Store.updateContext({ selectedSchoolId: hit.id, selectedSchoolName: hit.name });
      refreshAll();
    });

    document.getElementById('plCohortSelect').addEventListener('change', function () {
      window.Store.updateContext({ cohortYear: document.getElementById('plCohortSelect').value });
      refreshAll();
    });

    document.getElementById('btnAddTargetUnit').addEventListener('click', function () {
      var val = document.getElementById('plUnitPicker').value;
      var parts = val.split('|');
      var uni = (state.unisDoc.universities || []).find(function (u) { return u.id === parts[0]; });
      var unit = uni && (uni.units || []).find(function (un) { return un.unitId === parts[1]; });
      if (!uni || !unit) return;
      var ctx = window.Store.getContext();
      var list = (ctx.targets || []).slice();
      if (list.some(function (x) { return x.unitId === unit.unitId; })) return;
      if (list.length >= 5) {
        window.Shell.toast('희망 모집단위는 최대 5개까지 선택할 수 있습니다.');
        return;
      }
      list.push({ uniId: uni.id, uniName: uni.name, unitId: unit.unitId, unitName: unit.unit });
      window.Store.updateContext({ targets: list });
      refreshAll();
    });

    document.getElementById('btnShareShortUrl').addEventListener('click', function () {
      var ctx = window.Store.getContext();
      var shortUrl = window.UrlCodec.encodeShortUrl('planner.html', {
        schoolId: ctx.selectedSchoolId,
        cohortYear: ctx.cohortYear,
        targets: ctx.targets,
        semesterPlan: ctx.semesterPlan
      });
      var box = document.getElementById('plSharePreview');
      box.hidden = false;
      box.innerHTML = '<strong>단축 공유 URL (' + shortUrl.length + '자)</strong> (상담 메모·API 키 제외): <code class="mono" style="word-break:break-all">' + esc(shortUrl) + '</code>';
      if (navigator.share && typeof navigator.share === 'function') {
        navigator.share({ title: '과목나침반 진학 설계', url: shortUrl }).catch(function () {});
      } else if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
        navigator.clipboard.writeText(shortUrl).catch(function () {});
      }
      window.Shell.toast('단축 공유 링크(' + shortUrl.length + '자)를 생성했습니다.');
    });

    document.getElementById('btnSaveScenarioNow').addEventListener('click', function () {
      var ctx = window.Store.getContext();
      var title = (state.school ? state.school.name : '미선택 고교') + ' · ' + (ctx.cohortYear || '2026') + ' 입학 (' + (ctx.targets ? ctx.targets.length : 0) + '학과)';
      window.Store.saveScenario({
        title: title,
        schoolId: ctx.selectedSchoolId,
        schoolName: state.school ? state.school.name : ctx.selectedSchoolName,
        cohortYear: ctx.cohortYear,
        targets: ctx.targets || [],
        semesterPlan: ctx.semesterPlan
      });
      window.Shell.toast('현재 설계를 시나리오로 저장했습니다.');
    });

    return refreshAll();
  });
})();
