(function () {
  'use strict';

  var esc = window.Shell.esc;
  var state = { index: null, master: null, unis: null, filtered: [], selectedSchool: null };

  function areaList(schools) {
    return Array.from(new Set(schools.map(function (s) { return s.area; }).filter(Boolean))).sort(function (a, b) {
      return a.localeCompare(b, 'ko');
    });
  }

  function populateFilters() {
    var schools = state.index.schools || [];
    var areaSel = document.getElementById('scAreaFilter');
    areaList(schools).forEach(function (a) {
      var opt = document.createElement('option');
      opt.value = a;
      opt.textContent = a;
      areaSel.appendChild(opt);
    });
  }

  function updateDistrictOptions() {
    var schools = state.index.schools || [];
    var area = document.getElementById('scAreaFilter').value;
    var distSel = document.getElementById('scDistFilter');
    var cur = distSel.value;
    var dists = Array.from(new Set(
      schools.filter(function (s) { return !area || s.area === area; }).map(function (s) { return s.district; }).filter(Boolean)
    )).sort(function (a, b) { return a.localeCompare(b, 'ko'); });
    distSel.innerHTML = '<option value="">전체 시군구</option>' + dists.map(function (d) {
      return '<option value="' + esc(d) + '">' + esc(d) + '</option>';
    }).join('');
    if (dists.indexOf(cur) >= 0) distSel.value = cur;
  }

  function applyFilter() {
    var area = document.getElementById('scAreaFilter').value;
    var dist = document.getElementById('scDistFilter').value;
    var status = document.getElementById('scStatusFilter').value;
    var q = document.getElementById('scKeyword').value.trim().toLowerCase();
    var schools = state.index.schools || [];
    state.filtered = schools.filter(function (s) {
      if (area && s.area !== area) return false;
      if (dist && s.district !== dist) return false;
      if (status && s.dataStatus !== status) return false;
      if (q && !window.Shell.chosungMatch(s.name, q) && !window.Shell.chosungMatch(s.district, q)) return false;
      return true;
    }).sort(function (a, b) {
      return a.area.localeCompare(b.area, 'ko') || a.district.localeCompare(b.district, 'ko') || a.name.localeCompare(b.name, 'ko');
    });
    renderList();
  }

  function statusLabel(st) {
    if (st === 'verified') return '<span class="badge badge-offered">공시 검증</span>';
    if (st === 'partial') return '<span class="badge badge-cond">일부 확인</span>';
    return '<span class="badge badge-unavail">확인 필요</span>';
  }

  function renderList() {
    var box = document.getElementById('scListBox');
    document.getElementById('scListCount').textContent = '검색 결과: ' + state.filtered.length.toLocaleString() + '개교 (최대 80개 표시)';
    if (!state.filtered.length) {
      box.innerHTML = '<div class="empty-state">조건에 해당하는 고등학교가 없습니다.</div>';
      return;
    }
    var curId = state.selectedSchool ? state.selectedSchool.id : window.Store.getContext().selectedSchoolId;
    box.innerHTML = state.filtered.slice(0, 80).map(function (s) {
      var active = s.id === curId ? ' btn-primary' : '';
      return '<button type="button" class="btn btn-sm' + active + '" style="justify-content:space-between;text-align:left" data-school-id="' + esc(s.id) + '">' +
        '<span>' + esc(s.name) + ' <span class="muted" style="' + (s.id === curId ? 'color:#e2e8f0' : '') + '">(' + esc(s.district) + ')</span></span>' +
        '<span class="tabular-nums">' + (s.subjCount || 0) + '과목</span></button>';
    }).join('');

    box.querySelectorAll('[data-school-id]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        selectSchool(btn.getAttribute('data-school-id'));
      });
    });
  }

  function selectSchool(schoolId) {
    var card = document.getElementById('schoolProfileCard');
    card.innerHTML = '<div class="skeleton" style="height:120px"></div>';
    window.DataLoader.loadSchoolById(schoolId).then(function (sc) {
      if (!sc) {
        card.innerHTML = '<div class="banner banner-error">학교 정보를 찾지 못했습니다.</div>';
        return;
      }
      state.selectedSchool = sc;
      window.Store.updateContext({ selectedSchoolId: sc.id, selectedSchoolName: sc.name });
      window.Store.pushRecent('school', { id: sc.id, name: sc.name, sub: (sc.area || '') + ' ' + (sc.district || '') });
      renderList();
      renderProfile(sc);
    });
  }

  function renderProfile(sc) {
    var card = document.getElementById('schoolProfileCard');
    var subs = sc.subjects || [];
    var byGroup = {};
    subs.forEach(function (s) {
      var g = s.gua || '기타';
      byGroup[g] = (byGroup[g] || []).concat([s]);
    });

    var cov = sc.coverageScope || {};
    var covNote = cov.completeness === 'full'
      ? '1·2·3학년 및 전체 교과군 원문 확인 범위 충족'
      : '일부 학년·교과군만 확인됨 (미확인 과목은 미편성 단정 제외)';

    var grpNote = sc.groupExtractionStatus === 'extracted'
      ? '선택군(택N) 정보 추출됨'
      : (sc.groupExtractionStatus === 'none_in_source' ? '원문에 별도 선택군 구분 없음' : '선택군(택N) 정보 미추출 — 제약 분석 시 확인 불가 구분');

    var manualHtml = '';
    if (sc.dataStatus === 'needs_manual') {
      manualHtml = '<div class="banner banner-warn"><strong>직접 확인 필요 (' + esc(sc.reasonCode || 'MANUAL') + ')</strong><br>' +
        esc(sc.reasonSummary || sc.reason || '학교 교육과정 편성표를 직접 확인하세요.') +
        (sc.homepage ? ' <a href="' + esc(sc.homepage) + '" target="_blank" rel="noopener noreferrer" class="btn btn-sm btn-soft" style="margin-left:0.5rem">학교 공식 홈페이지 ↗</a>' : '') +
        '</div>';
    }

    // 입학년도 Diff
    var availCohorts = Array.from(new Set([sc.cohortYear].concat(Object.keys(sc.versions || {})).filter(Boolean))).sort();
    var diffHtml = '<div class="banner"><strong>입학년도별 편제 변화 비교</strong>: 확인된 연도 [' + esc(availCohorts.join(', ') || '단일 연도') + ']';
    if (availCohorts.length >= 2) {
      var diff = window.MatchEngine.diffCohorts(sc, availCohorts[0], availCohorts[availCohorts.length - 1]);
      if (diff && diff.status === 'compared') {
        diffHtml += '<br>' + esc(diff.yearA) + ' → ' + esc(diff.yearB) + ': 추가 <strong>' + diff.added.length + '과목</strong> (' + esc(diff.added.slice(0, 6).join(', ') || '없음') + '), 제외 <strong>' + diff.removed.length + '과목</strong> (' + esc(diff.removed.slice(0, 6).join(', ') || '없음') + ')';
      }
    } else {
      diffHtml += ' — 단일 입학년도 자료만 공시되어 연도 간 차이 비교는 추가 공시 후 가능합니다.';
    }
    diffHtml += '</div>';

    var grpSummaryRows = Object.keys(byGroup).map(function (g) {
      return '<span class="badge badge-unavail">' + esc(g) + ' ' + byGroup[g].length + '</span>';
    }).join(' ');

    var neisInfo = sc.neis || null;
    var neisHtml = '';
    if (neisInfo) {
      var clsByGr = neisInfo.classCountByGrade || {};
      var clsDesc = ['1', '2', '3'].filter(function (g) { return clsByGr[g]; })
        .map(function (g) { return g + '학년 ' + clsByGr[g] + '학급'; }).join(' · ');
      var neisOnly = neisInfo.neisOnlySubjects || [];
      neisHtml =
        '<div id="neisStaticPanel" class="banner" style="background:#f8fafc;border:1px solid #cbd5e1">' +
        '  <div class="row" style="justify-content:space-between;align-items:center">' +
        '    <div><strong>NEIS 실제 시간표 보조 교차검증</strong> <span class="badge badge-actual">정적 기준일 ' + esc(neisInfo.referenceDate || '-') + '</span></div>' +
        '    <div class="row" style="gap:0.35rem">' +
        '      <select id="selLiveNeisSem" class="select" aria-label="실시간 NEIS 조회 학기" style="width:auto;padding:0.25rem 0.5rem;font-size:0.82rem">' +
        '        <option value="2026-1">2026학년도 1학기</option>' +
        '        <option value="2026-2">2026학년도 2학기</option>' +
        '        <option value="2025-1">2025학년도 1학기</option>' +
        '        <option value="2025-2">2025학년도 2학기</option>' +
        '      </select>' +
        '      <button type="button" id="btnFetchLiveNeis" class="btn btn-sm btn-soft">NEIS 실시간 최신 시간표 조회</button>' +
        '    </div>' +
        '  </div>' +
        '  <div class="muted" style="margin-top:0.3rem">학교코드: <code>' + esc((neisInfo.atptCode || '-') + '/' + (neisInfo.schoolCode || '-')) + '</code>' +
        (neisInfo.mappedStatus && neisInfo.mappedStatus !== 'mapped' ? (' · 매핑 상태: <strong>' + esc(neisInfo.mappedStatus) + '</strong> (' + esc(neisInfo.failureReason || '') + ')') : '') +
        (clsDesc ? (' · 학급수: ' + esc(clsDesc) + ' (총 ' + esc(neisInfo.totalClasses) + '학급)') : '') +
        ' · 입학년도·학기 일치 개설확인: <strong>' + esc(neisInfo.exactMatchedCount != null ? neisInfo.exactMatchedCount : (neisInfo.matchedCurriculumCount || 0)) + '과목</strong>' +
        ' · 타 연도·학기 참고 이력: <strong>' + esc(neisInfo.referenceHistoryCount || 0) + '과목</strong>' +
        (neisInfo.yearsCollected && neisInfo.yearsCollected.length ? (' · 수집 학년도: ' + esc(neisInfo.yearsCollected.join(', '))) : '') + '</div>' +
        (neisOnly.length
          ? '<div style="margin-top:0.35rem;font-size:0.85rem"><strong>시간표 단독 추가 관측 과목 (' + neisOnly.length + '과목)</strong>: ' +
            esc(neisOnly.slice(0, 12).map(function (x) { return x.name; }).join(', ')) +
            (neisOnly.length > 12 ? (' 외 ' + (neisOnly.length - 12) + '개') : '') + '</div>'
          : '') +
        '  <div class="muted" style="margin-top:0.25rem;font-size:0.8rem">※ 실제 시간표는 입학년도별 전체 편제표를 대체하지 않으며, 시간표에 미관측된 과목을 미편성·폐강으로 단정하지 않습니다.</div>' +
        '  <div id="neisLiveResultBox" style="margin-top:0.45rem" hidden></div>' +
        '</div>';
    }

    var tableRows = subs.map(function (s) {
      var refNote = '';
      if (s.actualClassStatus !== 'verified_opened' && Array.isArray(s.otherTermObservations) && s.otherTermObservations.length) {
        var o0 = s.otherTermObservations[0];
        refNote = ' <span class="badge badge-unavail">타 연도·학기 이력(' + esc((o0.ay || '?') + ' ' + (o0.grade || '?') + '-' + (o0.sem || '?')) + ')</span>';
      }
      return '<tr>' +
        '<td>' + esc(s.gua || '-') + '</td>' +
        '<td><strong>' + esc(s.name) + '</strong>' +
        (s.conditional ? ' <span class="badge badge-cond">선택군</span>' : '') +
        (s.actualClassStatus === 'verified_opened' ? ' <span class="badge badge-actual">시간표 개설확인</span>' : refNote) + '</td>' +
        '<td>' + esc(s.courseType || '-') + '</td>' +
        '<td class="num">' + esc((s.terms && s.terms.join(', ')) || (s.grades && s.grades.map(function (g) { return g + '학년'; }).join(', ')) || '-') + '</td>' +
        '<td class="num">' + (s.creditConfirmed ? (esc(s.credit) + '학점') : (s.defaultCreditHint ? ('참고 ' + s.defaultCreditHint) : '미확인')) + '</td>' +
        '</tr>';
    }).join('');

    card.innerHTML =
      '<div class="card-header" style="margin-bottom:0">' +
      '  <div><h2 class="card-title">' + esc(sc.name) + '</h2>' +
      '  <div class="muted">' + esc((sc.area || '') + ' ' + (sc.district || '') + ' · ' + (sc.kind || '')) + ' · ' + statusLabel(sc.dataStatus) + '</div></div>' +
      '  <div class="row">' +
      '    <button type="button" class="btn btn-sm" id="btnBookmarkSchool">' + (window.Store.isBookmarked('school', sc.id) ? '★ 즐겨찾기됨' : '☆ 즐겨찾기') + '</button>' +
      '    <button type="button" class="btn btn-sm btn-soft" id="btnAddCompare">구조 비교에 추가</button>' +
      '    <a href="planner.html?s=' + encodeURIComponent(sc.id) + '" class="btn btn-sm btn-primary">진학 설계에 적용</a>' +
      '  </div>' +
      '</div>' +
      manualHtml +
      '<div class="banner banner-info">' +
      '  <div><strong>편성 확인 범위(coverageScope)</strong>: ' + esc(covNote) + ' · <strong>선택군 상태</strong>: ' + esc(grpNote) + '</div>' +
      '  <div class="muted" style="margin-top:0.25rem">원문 출처: ' + esc(sc.sourceFile || '공시 파일') + (sc.cohortYear ? ' (' + sc.cohortYear + ' 입학생)' : '') +
      (sc.homepage ? ' · <a href="' + esc(sc.homepage) + '" target="_blank" rel="noopener noreferrer">학교 홈페이지 ↗</a>' : '') + '</div>' +
      '</div>' +
      neisHtml +
      diffHtml +
      '<div class="row">' + grpSummaryRows + '</div>' +
      (subs.length
        ? '<div class="table-wrap" style="max-height:420px;overflow-y:auto"><table class="data-table"><thead><tr><th>교과군</th><th>과목명</th><th>유형</th><th class="num">학년·학기</th><th class="num">학점</th></tr></thead><tbody>' + tableRows + '</tbody></table></div>'
        : '<div class="empty-state">추출된 편제 과목 목록이 없습니다.</div>');

    var btnLiveNeis = document.getElementById('btnFetchLiveNeis');
    if (btnLiveNeis) {
      btnLiveNeis.addEventListener('click', function () {
        var box = document.getElementById('neisLiveResultBox');
        var sel = document.getElementById('selLiveNeisSem');
        var parts = (sel && sel.value ? sel.value : '2026-1').split('-');
        var key = window.Store && window.Store.getSettings ? window.Store.getSettings().dataKey : '';
        box.hidden = false;
        if (!key) {
          box.className = 'banner banner-warn';
          box.innerHTML = '실시간 NEIS 조회를 위해 <a href="guide.html#dataKeySecTitle">입시 가이드 → 세션 NEIS API 키 설정</a>에서 본인 인증키를 먼저 입력하세요. 위의 정적 NEIS 기준일 데이터는 키 없이 계속 유지됩니다.';
          return;
        }
        box.className = 'banner banner-info';
        box.textContent = 'NEIS 실시간 시간표(' + parts[0] + '-' + parts[1] + ')를 조회 중입니다...';
        window.NeisLive.fetchLiveTimetable(sc, key, { ay: parts[0], sem: parts[1] }).then(function (r) {
          if (!r.ok) {
            box.className = 'banner banner-warn';
            box.textContent = '실시간 조회 실패 (' + (r.code || 'ERROR') + ': ' + (r.message || '') + ') — 기존 정적 NEIS 데이터(기준일 ' + ((sc.neis && sc.neis.referenceDate) || '-') + ')가 그대로 유지됩니다.';
            return;
          }
          box.className = 'banner banner-info';
          box.innerHTML =
            '<strong>' + esc(r.source) + ' 성공 (' + esc(r.ay) + '학년도 ' + esc(r.sem) + '학기 · 조회시각 ' + esc(r.fetchedAt) + ')</strong>' +
            ' <span class="muted">(정적 기준일 ' + esc((sc.neis && sc.neis.referenceDate) || '-') + '과 별도 구분 · 표본주간 ' + esc(r.windowUsed) + ')</span><br>' +
            '확인 과목 ' + r.subjects.length + '개: ' + esc(r.subjects.slice(0, 15).map(function (x) { return x.subjectName; }).join(', ')) +
            (r.subjects.length > 15 ? (' 외 ' + (r.subjects.length - 15) + '개') : '');
        });
      });
    }

    document.getElementById('btnBookmarkSchool').addEventListener('click', function () {
      window.Store.toggleBookmark('school', { id: sc.id, name: sc.name, sub: (sc.area || '') + ' ' + (sc.district || '') });
      var on = window.Store.isBookmarked('school', sc.id);
      this.textContent = on ? '★ 즐겨찾기됨' : '☆ 즐겨찾기';
      window.Shell.toast(on ? (sc.name + '을(를) 즐겨찾기에 저장했습니다.') : '즐겨찾기에서 해제했습니다.');
    });

    document.getElementById('btnAddCompare').addEventListener('click', function () {
      var ctx = window.Store.getContext();
      var list = (ctx.compareSchoolIds || []).slice();
      if (list.indexOf(sc.id) === -1) {
        if (list.length >= 3) list.shift();
        list.push(sc.id);
        window.Store.updateContext({ compareSchoolIds: list });
        window.Shell.toast(sc.name + '을(를) 비교 목록에 추가했습니다.');
      }
      renderCompare();
    });
  }

  function renderCompare() {
    var box = document.getElementById('schoolCompareBody');
    var ids = window.Store.getContext().compareSchoolIds || [];
    if (!ids.length) {
      box.innerHTML = '<div class="empty-state">비교할 학교가 선택되지 않았습니다. 최대 3개 학교를 추가하세요.</div>';
      return;
    }
    Promise.all(ids.map(window.DataLoader.loadSchoolById)).then(function (schools) {
      var valid = schools.filter(Boolean);
      if (!valid.length) return;
      var targets = (window.Store.getContext().targets || []).map(function (t) {
        var uni = (state.unis.universities || []).find(function (u) { return u.id === t.uniId; });
        var unit = uni && (uni.units || []).find(function (un) { return un.unitId === t.unitId; });
        return uni && unit ? { uni: uni, unit: unit } : null;
      }).filter(Boolean);

      var cmp = window.MatchEngine.compareSchools(valid, targets, { cohortYear: window.Store.getContext().cohortYear });
      var groups = ['국어', '수학', '영어', '사회', '과학', '체육·예술', '기술·가정/정보/교양'];

      var html = '<div class="table-wrap"><table class="data-table"><thead><tr><th>비교 항목</th>' +
        cmp.schools.map(function (s) {
          return '<th>' + esc(s.schoolName) + ' <span class="muted">(' + esc(s.area + ' ' + s.district) + ')</span></th>';
        }).join('') +
        '</tr></thead><tbody>' +
        '<tr><td>검증 상태 / 선택군 추출</td>' + cmp.schools.map(function (s) {
          return '<td>' + esc(s.dataStatus) + ' · ' + esc(s.groupExtractionStatus) + '</td>';
        }).join('') + '</tr>' +
        '<tr><td>전체 추출 과목 수</td>' + cmp.schools.map(function (s) {
          return '<td class="num">' + s.totalSubjects + '과목</td>';
        }).join('') + '</tr>';

      groups.forEach(function (g) {
        html += '<tr><td>' + esc(g) + ' 편성 수</td>' + cmp.schools.map(function (s) {
          return '<td class="num">' + (s.groupCounts[g] || 0) + '과목</td>';
        }).join('') + '</tr>';
      });

      if (targets.length) {
        cmp.schools[0].targetAnalyses.forEach(function (ta, idx) {
          html += '<tr><td>목표 학과: ' + esc(ta.uniName + ' ' + ta.unitName) + '</td>' +
            cmp.schools.map(function (s) {
              var a = s.targetAnalyses[idx];
              return '<td>핵심 ' + a.coreSummary.offeredConfirmed + '/' + a.coreSummary.total +
                ' · 권장 ' + a.recSummary.offeredConfirmed + '/' + a.recSummary.total + '</td>';
            }).join('') + '</tr>';
        });
      }
      html += '</tbody></table></div>';
      box.innerHTML = html;
    });
  }

  function setupPdfHandlers() {
    var fileInput = document.getElementById('pdfFileInput');
    var rawBtn = document.getElementById('btnParseRawText');
    var st = document.getElementById('pdfStatusBox');
    var curPdf = window.Store.getPdfSchool();
    if (curPdf) {
      st.textContent = '세션 유지 중: ' + curPdf.name + ' (' + (curPdf.subjects ? curPdf.subjects.length : 0) + '과목)';
    }

    fileInput.addEventListener('change', function () {
      var f = fileInput.files && fileInput.files[0];
      if (!f) return;
      st.textContent = '로컬 PDF 읽는 중...';
      window.PdfUploadService.processFile(f, state.master, function (pct) {
        st.textContent = '추출 진행률 ' + pct + '%';
      }).then(function (sc) {
        st.textContent = '세션 저장 완료: ' + sc.name + ' (' + sc.subjects.length + '과목)';
        window.Shell.toast('로컬 PDF가 현재 세션에 적용되었습니다.');
        renderProfile(sc);
      }).catch(function (err) {
        st.textContent = 'PDF 추출 실패: ' + err.message + ' — 아래 텍스트 붙여넣기를 이용해 주세요.';
      });
    });

    rawBtn.addEventListener('click', function () {
      var txt = document.getElementById('pdfTextInput').value.trim();
      if (!txt) {
        st.textContent = '과목 목록 텍스트를 먼저 입력하세요.';
        return;
      }
      var sc = window.PdfUploadService.processRawText(txt, '사용자 입력 편제표', state.master);
      st.textContent = '세션 저장 완료: ' + sc.name + ' (' + sc.subjects.length + '과목)';
      window.Shell.toast('입력한 편제표가 7개 페이지 세션에 적용되었습니다.');
      renderProfile(sc);
    });
  }

  window.Shell.initShell('schools');
  Promise.all([
    window.DataLoader.ensureEnginesReady(),
    window.DataLoader.loadIndex(),
    window.DataLoader.loadSubjectsMaster(),
    window.DataLoader.loadUniversities()
  ]).then(function (res) {
    state.index = res[1];
    state.master = res[2];
    state.unis = res[3];
    populateFilters();
    updateDistrictOptions();
    applyFilter();
    setupPdfHandlers();
    renderCompare();

    document.getElementById('scAreaFilter').addEventListener('change', function () {
      updateDistrictOptions();
      applyFilter();
    });
    document.getElementById('scDistFilter').addEventListener('change', applyFilter);
    document.getElementById('scStatusFilter').addEventListener('change', applyFilter);
    document.getElementById('scKeyword').addEventListener('input', applyFilter);
    document.getElementById('btnClearCompare').addEventListener('click', function () {
      window.Store.updateContext({ compareSchoolIds: [] });
      renderCompare();
    });

    var dec = window.UrlCodec.decodeParams(window.location.search);
    var initId = dec.schoolId || window.Store.getContext().selectedSchoolId;
    if (initId) selectSchool(initId);
  });
})();
