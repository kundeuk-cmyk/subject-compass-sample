(function () {
  'use strict';

  var esc = window.Shell.esc;
  var state = { gradingRules: null, master: null };

  function renderSim() {
    var sysKey = document.getElementById('grSystem').value;
    var n = Math.max(1, Number(document.getElementById('grCount').value || 1));
    var rank = Math.max(1, Number(document.getElementById('grRank').value || 1));
    var ties = Math.max(1, Number(document.getElementById('grTies').value || 1));

    var res = window.GradeEngine.evaluateRank({ enrolledCount: n, rank: rank, ties: ties, systemKey: sysKey });

    var scBanner = document.getElementById('grSmallClassBanner');
    if (res.smallClassRule.triggered) {
      scBanner.hidden = false;
      scBanner.innerHTML = '<strong>소인수 과목 선택 기재 규칙 적용 (수강자 ' + n + '명 ≤ ' + res.smallClassRule.threshold + '명)</strong><br>' +
        esc(res.smallClassRule.summary) + ' <span class="muted">(' + esc(res.smallClassRule.clause) + ')</span>';
    } else {
      scBanner.hidden = true;
    }

    document.getElementById('grEvalResult').innerHTML =
      '<div><strong>산출 결과: ' + esc(res.displayValue) + '</strong> · 중간석차 = <span class="tabular-nums">' +
      res.midRank + '등</span> (상위 <span class="tabular-nums">' + res.effectivePct + '%</span>)</div>' +
      '<div class="muted">공식: 중간석차 = 석차(' + res.inputRank + ') + (동석차(' + res.ties + ') - 1) ÷ 2</div>';

    document.getElementById('grBoundaryTable').innerHTML =
      '<div class="table-wrap"><table class="data-table"><thead><tr><th>등급</th><th class="num">비율</th><th class="num">누적 비율</th><th class="num">누적 상한 인원</th><th class="num">등급 해당 인원</th><th>석차 범위</th></tr></thead><tbody>' +
      res.boundaries.map(function (b) {
        var active = b.tier === res.assignedTier ? ' style="background:var(--accent-soft);font-weight:700"' : '';
        return '<tr' + active + '><td>' + esc(b.label) + '</td><td class="num">' + b.sharePct + '%</td><td class="num">' + b.cumPct + '%</td>' +
          '<td class="num">' + b.cumCount + '명</td><td class="num">' + b.tierCount + '명</td><td>' + esc(b.rangeLabel) + '</td></tr>';
      }).join('') + '</tbody></table></div>';
  }

  function renderPools() {
    var sysKey = document.getElementById('grSystem').value;
    var p1 = Math.max(1, Number(document.getElementById('pool1').value || 5));
    var p2 = Math.max(1, Number(document.getElementById('pool2').value || 120));
    var p3 = Math.max(1, Number(document.getElementById('pool3').value || 300));

    var cmp = window.GradeEngine.comparePools({
      pools: [
        { label: '소규모 (' + p1 + '명)', enrolledCount: p1 },
        { label: '중규모 (' + p2 + '명)', enrolledCount: p2 },
        { label: '대규모 (' + p3 + '명)', enrolledCount: p3 }
      ],
      percentile: 10,
      systemKey: sysKey
    });

    document.getElementById('grPoolCompare').innerHTML =
      '<div class="table-wrap"><table class="data-table"><thead><tr><th>구분</th><th class="num">1등급 상한</th><th class="num">2등급 누적 상한</th><th>5명 이하 규칙</th></tr></thead><tbody>' +
      cmp.comparisons.map(function (c) {
        return '<tr><td><strong>' + esc(c.label) + '</strong></td>' +
          '<td class="num">' + c.tier1Cutoff + '등</td>' +
          '<td class="num">' + c.tier2Cutoff + '등</td>' +
          '<td>' + (c.smallClassTriggered ? '<span class="badge badge-cond">석차등급 또는 &ldquo;&middot;&rdquo; 선택</span>' : '석차등급 정상 산출') + '</td></tr>';
      }).join('') + '</tbody></table></div>';
  }

  function renderRuleTables() {
    var q = document.getElementById('grSubjSearch').value.trim();
    var out = document.getElementById('grRuleLookupOut');
    var rules = (state.gradingRules && state.gradingRules.subjectGradingRules) || [];

    if (q) {
      var isJoint = q.includes('공동') || q.includes('온라인');
      var isOut = q.includes('학교 밖') || q.includes('대학 연계');
      var foundMaster = (state.master.subjects || []).find(function (s) {
        return s.officialName.replace(/\s/g, '') === q.replace(/\s/g, '') ||
          (s.aliases || []).some(function (a) { return a.replace(/\s/g, '') === q.replace(/\s/g, ''); });
      });
      var gr = window.PolicyEngine.getGradingRule({
        cohortYear: '2026',
        subjectName: q,
        subjectMaster: foundMaster || null,
        deliveryType: isOut ? 'out_school' : (isJoint ? 'joint_online' : 'school')
      });
      out.innerHTML = '<strong>"' + esc(q) + '" 산출 규칙</strong>: ' + esc(gr.ruleLabel) +
        ' · 성취도: <strong>' + esc(gr.achievementScale) + '</strong> · 석차등급: <strong>' + esc(gr.rankGrade) + '</strong><br>' +
        '<span class="muted">' + esc(gr.note) + '</span>';
    } else {
      out.innerHTML = '과목명(예: <code>여행지리</code>, <code>과학탐구실험1</code>, <code>공동교육과정</code>)을 입력하면 해당 과목의 석차등급 산출 여부를 즉시 조회합니다.';
    }

    document.getElementById('grAllRulesTable').innerHTML =
      '<div class="table-wrap"><table class="data-table"><thead><tr><th>유형</th><th>성취도</th><th>석차등급</th><th>비고 및 근거</th></tr></thead><tbody>' +
      rules.map(function (r) {
        return '<tr><td><strong>' + esc(r.label) + '</strong>' +
          (r.subjectNames ? '<div class="muted">' + esc(r.subjectNames.join(', ')) + '</div>' : '') + '</td>' +
          '<td>' + esc(r.achievementScale) + '</td>' +
          '<td>' + (r.isRankComputed ? '<span class="badge badge-offered">' : '<span class="badge badge-cond">') + esc(r.rankGrade) + '</span></td>' +
          '<td>' + esc(r.note) + ' <span class="muted">(' + esc(r.source && r.source.clause) + ')</span></td></tr>';
      }).join('') + '</tbody></table></div>';
  }

  window.Shell.initShell('grades');
  Promise.all([
    window.DataLoader.ensureEnginesReady(),
    window.DataLoader.loadPolicies(),
    window.DataLoader.loadSubjectsMaster()
  ]).then(function (res) {
    state.gradingRules = res[1].grading;
    state.master = res[2];
    renderSim();
    renderPools();
    renderRuleTables();

    ['grSystem', 'grCount', 'grRank', 'grTies'].forEach(function (id) {
      document.getElementById(id).addEventListener('input', function () {
        renderSim();
        renderPools();
      });
    });
    ['pool1', 'pool2', 'pool3'].forEach(function (id) {
      document.getElementById(id).addEventListener('input', renderPools);
    });
    document.getElementById('grSubjSearch').addEventListener('input', renderRuleTables);
  });
})();
