(function () {
  'use strict';

  var esc = window.Shell.esc;

  function renderPolicies(pol) {
    var cur = pol.curriculum;
    var gr = pol.grading;
    var cm = pol.cohortMap;
    document.getElementById('policyVersionBadge').textContent = '정책 버전 v' + cur.policyVersion;

    var p = cur.policies;
    var grad = p.totalGraduationCredits;
    var mand = p.mandatoryCreditsByGroup;
    var kme = p.koreanMathEnglishCap;
    var comp26 = p.completionRequirements.versions.find(function (v) { return v.version === '2026.1'; });

    var html = [];
    html.push(
      '<div class="banner banner-info">' +
      '<strong>졸업 기준 학점</strong>: 총 <strong>' + grad.totalCredits + '학점</strong> = 교과 ' + grad.subjectCredits + '학점(필수 ' +
      grad.mandatorySubjectCredits + ' + 자율 ' + grad.electiveSubjectCredits + ') + 창체 ' + grad.creativeActivityCredits + '학점(' + grad.creativeActivityHours + '시간) · ' +
      '<strong>국·수·영 상한</strong>: ' + esc(kme.formulaDescription) + ' (한국사 제외) ' +
      '<div class="muted">출처: ' + esc(grad.source.document + ' — ' + grad.source.clause) + '</div>' +
      '</div>'
    );

    if (comp26) {
      html.push(
        '<div class="banner banner-warn">' +
        '<strong>2026학년도 학점 이수 기준 개편 (소급 적용 포함)</strong>: ' + esc(comp26.retroactiveRule) +
        '<div class="muted">출처: ' + esc(comp26.source.document + ' (' + comp26.source.verifiedAt + ')') + '</div>' +
        '</div>'
      );
    }

    html.push(
      '<div class="cols-2">' +
      '<div><h3>일반고 교과별 필수 이수 84학점</h3><div class="table-wrap"><table class="data-table"><thead><tr><th>교과(군)</th><th class="num">필수 학점</th><th>비고</th></tr></thead><tbody>' +
      mand.groups.map(function (g) {
        return '<tr><td><strong>' + esc(g.group) + '</strong></td><td class="num">' + g.credits + '학점</td><td>' + esc(g.note) + '</td></tr>';
      }).join('') +
      '</tbody></table></div></div>' +
      '<div><h3>입학년도별 교육과정·대입 연계</h3><div class="table-wrap"><table class="data-table"><thead><tr><th>입학년도</th><th>개정·등급</th><th>목표 대입</th><th>기준 안내</th></tr></thead><tbody>' +
      cm.mappings.map(function (m) {
        var gs = m.gradingSystem === '5tier' ? '5등급제' : (m.gradingSystem === '9tier' ? '9등급제' : m.gradingSystem);
        return '<tr><td><strong>' + esc(m.cohortYear) + '학년도</strong></td><td>' + esc(m.curriculumRevision + '개정 · ' + gs) + '</td>' +
          '<td>' + esc(m.targetAdmissionYear) + '학년도</td><td>' + esc(m.notice) + '</td></tr>';
      }).join('') +
      '</tbody></table></div></div>' +
      '</div>'
    );

    var s5 = gr.systems['5tier'];
    html.push(
      '<div class="banner"><strong>내신 5등급제 (' + esc(s5.smallClassRule.clause) + ')</strong>: ' +
      s5.tiers.map(function (t) { return t.label + ' ' + t.sharePct + '%(누적 ' + t.cumPct + '%)'; }).join(' · ') +
      '<br><span class="muted">' + esc(s5.smallClassRule.summary) + '</span></div>'
    );

    document.getElementById('policyDynamicOut').innerHTML = html.join('');
  }

  function renderRegionStats(idx) {
    var byArea = {};
    (idx.schools || []).forEach(function (s) {
      var a = s.area || '기타';
      if (!byArea[a]) byArea[a] = { total: 0, verified: 0, partial: 0, needs_manual: 0 };
      byArea[a].total++;
      if (s.dataStatus === 'verified') byArea[a].verified++;
      else if (s.dataStatus === 'partial') byArea[a].partial++;
      else byArea[a].needs_manual++;
    });
    var areas = Object.keys(byArea).sort(function (a, b) { return a.localeCompare(b, 'ko'); });
    document.getElementById('regionStatsTable').innerHTML =
      '<div class="table-wrap"><table class="data-table"><thead><tr><th>권역</th><th class="num">전체</th><th class="num">verified</th><th class="num">partial</th><th class="num">확인필요</th></tr></thead><tbody>' +
      areas.map(function (a) {
        var r = byArea[a];
        return '<tr><td><strong>' + esc(a) + '</strong></td><td class="num">' + r.total + '</td><td class="num">' + r.verified +
          '</td><td class="num">' + r.partial + '</td><td class="num">' + r.needs_manual + '</td></tr>';
      }).join('') +
      '</tbody></table></div>';
  }

  function renderChangelog(cl) {
    var box = document.getElementById('changelogOut');
    box.innerHTML = (cl.releases || []).map(function (rel) {
      return '<div class="card" style="box-shadow:none">' +
        '<div><strong>v' + esc(rel.version) + '</strong> <span class="muted">(' + esc(rel.date) + ')</span> — ' + esc(rel.title) + '</div>' +
        '<ul style="margin-top:0.5rem;margin-bottom:0">' + rel.items.map(function (i) { return '<li>' + esc(i) + '</li>'; }).join('') + '</ul>' +
        '</div>';
    }).join('');
  }

  function renderNeisSummary(ns) {
    var box = document.getElementById('neisStaticSummaryBox');
    if (!box || !ns || !ns.totalSchools) return;
    box.hidden = false;
    box.innerHTML =
      '<strong>사전 수집 정적 NEIS 시간표 현황 (기준일: ' + esc(ns.referenceDate || '-') + ')</strong><br>' +
      '학교코드 매핑 <strong>' + Number(ns.mappedSchools || 0).toLocaleString() + '/' + Number(ns.totalSchools || 0).toLocaleString() + '교</strong>' +
      (ns.ambiguousSchools ? (' (복수후보 보류 ' + Number(ns.ambiguousSchools) + '교)') : '') +
      ' · 학급정보 <strong>' + Number(ns.classInfoSchools || 0).toLocaleString() + '교</strong>' +
      ' · 실제 시간표 확인 <strong>' + Number(ns.timetableSchools || 0).toLocaleString() + '교</strong>' +
      ' · 입학년도·학기 일치 개설확인 <strong>' + Number(ns.exactCohortTermMatchedSubjects != null ? ns.exactCohortTermMatchedSubjects : (ns.matchedCurriculumSubjects || 0)).toLocaleString() + '건</strong>' +
      ' · 타 연도·학기 참고이력 <strong>' + Number(ns.referenceOtherCohortTermSubjects || 0).toLocaleString() + '건</strong>' +
      ' <span class="muted">(일반 사용자는 인증키 없이 정적 NEIS 데이터 조회 가능 · 최신 실시간 조회 시 아래 세션 키 입력)</span>';
  }

  window.Shell.initShell('guide');
  Promise.all([
    window.DataLoader.loadPolicies(),
    window.DataLoader.loadIndex(),
    window.DataLoader.loadChangelog(),
    fetch('data/neis_summary.json').then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; })
  ]).then(function (res) {
    renderPolicies(res[0]);
    renderRegionStats(res[1]);
    renderChangelog(res[2]);
    if (res[3]) renderNeisSummary(res[3]);
  });

  var inpDataKey = document.getElementById('inpDataKey');
  var statusBox = document.getElementById('dataKeyStatusBox');
  if (inpDataKey && window.Store) {
    inpDataKey.value = window.Store.getSettings().dataKey || '';
    document.getElementById('btnSaveDataKey').addEventListener('click', function () {
      var val = inpDataKey.value.trim();
      window.Store.saveSettings({ dataKey: val });
      statusBox.hidden = false;
      statusBox.className = 'banner banner-info';
      statusBox.textContent = val ? '세션 API 키(dataKey)를 sessionStorage에 저장했습니다 (JSON 내보내기 제외).' : '빈 키가 저장되었습니다.';
    });
    document.getElementById('btnTestDataKey').addEventListener('click', function () {
      var val = inpDataKey.value.trim() || window.Store.getSettings().dataKey;
      statusBox.hidden = false;
      if (!val) {
        statusBox.className = 'banner banner-warn';
        statusBox.textContent = '등록된 NEIS API 키가 없습니다. 사전 수집된 정적 공시·NEIS 데이터는 키 없이도 정상 동작합니다.';
        return;
      }
      if (!/^[A-Za-z0-9_-]{16,64}$/.test(val)) {
        statusBox.className = 'banner banner-warn';
        statusBox.textContent = '입력한 인증키 형식(영문·숫자 16~64자)이 올바르지 않습니다.';
        return;
      }
      statusBox.className = 'banner banner-info';
      statusBox.textContent = '형식 검증 통과(길이 ' + val.length + '자) — NEIS Open API 브라우저 CORS 연결 확인 중...';
      if (window.NeisLive && window.NeisLive.testConnection) {
        window.NeisLive.testConnection(val).then(function (res) {
          if (res.ok) {
            statusBox.className = 'banner banner-info';
            statusBox.textContent = '형식 검증 통과(길이 ' + val.length + '자) · ' + res.message + ' (' + res.checkedAt + ')';
          } else if (res.corsSupported === false) {
            statusBox.className = 'banner banner-warn';
            statusBox.textContent = '형식 검증 통과(길이 ' + val.length + '자) · 브라우저 CORS/네트워크 차단으로 실시간 응답 실패 (' + res.message + '). 정적 NEIS 데이터는 정상 유지됩니다.';
          } else {
            statusBox.className = 'banner banner-warn';
            statusBox.textContent = '형식 검증 통과(길이 ' + val.length + '자) · NEIS API 응답: ' + res.code + ' (' + res.message + ') — 정적 데이터는 정상 유지됩니다.';
          }
        });
      }
    });
    document.getElementById('btnClearDataKey').addEventListener('click', function () {
      window.Store.saveSettings({ dataKey: '' });
      inpDataKey.value = '';
      statusBox.hidden = false;
      statusBox.className = 'banner';
      statusBox.textContent = '세션 dataKey를 삭제했습니다.';
    });
  }
})();
