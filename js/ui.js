/* 화면 렌더링 */
(function (global) {
  'use strict';

  var esc = global.Util.esc;
  var num = global.Util.num;
  var STATUS_LABEL = { verified: '공시 확인', partial: '부분 확인', needs_manual: '직접 확인 필요' };
  var STATUS_CLASS = { verified: 'b-ok', partial: 'b-part', needs_manual: 'b-man' };

  var UI = {
    state: {
      schoolId: null,
      uniName: null,
      unitKey: null,
      result: null
    }
  };

  /* ---------- 필터 ---------- */
  UI.renderDistricts = function () {
    var row = document.getElementById('districtRow');
    var list = global.Data.districts(global.Data.detail.area);
    var html = ['<button class="pill' + (global.Data.detail.district === 'all' ? ' is-on' : '') + '" data-district="all" type="button">모든 지역</button>'];
    list.forEach(function (d) {
      html.push('<button class="pill' + (global.Data.detail.district === d.key ? ' is-on' : '') +
        '" data-district="' + esc(d.key) + '" type="button">' + esc(d.key) + ' <span class="muted">' + d.count + '</span></button>');
    });
    row.innerHTML = html.join('');
  };

  UI.renderSchoolList = function () {
    var list = document.getElementById('schoolList');
    var rows = global.Data.schoolsFiltered();
    document.getElementById('listCount').textContent = rows.length + '개 학교' +
      (rows.length !== global.Data.schools.length ? ' / 전체 ' + global.Data.schools.length + '개' : '');
    if (!rows.length) {
      list.innerHTML = '<li class="school-item"><span class="nm muted">조건에 맞는 학교가 없습니다</span></li>';
      return;
    }
    list.innerHTML = rows.map(function (s) {
      var cls = 'school-item' + (UI.state.schoolId === s.id ? ' is-on' : '');
      var subs = (s.subjects || []).length;
      return '<li class="' + cls + '" data-id="' + esc(s.id) + '" role="option" tabindex="0" aria-selected="' +
        (UI.state.schoolId === s.id) + '">' +
        '<span class="nm" title="' + esc(s.name + ' · ' + s.address) + '">' + esc(s.name) + '</span>' +
        '<span class="badge ' + STATUS_CLASS[s.dataStatus] + '">' + STATUS_LABEL[s.dataStatus] + '</span>' +
        '</li>';
    }).join('');
  };

  /* ---------- 대학 select ---------- */
  var UNI_STATUS = {
    specified: { tail: '', cls: 'b-ok', label: '권장과목 확인' },
    specified_admission: { tail: '', cls: 'b-ok', label: '입학처 원문' },
    unspecified: { tail: ' · 권장과목 미지정', cls: 'b-part', label: '권장과목 미지정' },
    needs_manual: { tail: ' · 확인 필요', cls: 'b-man', label: '확인 필요' },
    unverified: { tail: ' · 미확인', cls: 'b-man', label: '미확인' }
  };
  UI.UNI_STATUS = UNI_STATUS;

  UI.uniStatus = function (u) {
    return UNI_STATUS[u.specStatus] || UNI_STATUS.unverified;
  };

  UI.renderUniSelect = function () {
    var sel = document.getElementById('uniSelect');
    var q = (document.getElementById('uniSearch').value || '').trim().toLowerCase();
    var list = global.Data.universities.filter(function (u) {
      if (!q) return true;
      var hay = (u.name + ' ' + (u.short || '') + ' ' + (u.city || '') + ' ' + (u.category || '') + ' ' + (u.searchAlias || '')).toLowerCase();
      return hay.indexOf(q) !== -1;
    });
    var curName = (global.App && global.App.state) ? global.App.state.uniName : UI.state.uniName;
    var groups = {}, order = [];
    list.forEach(function (u) {
      var k = u.city || '기타';
      if (!groups[k]) { groups[k] = []; order.push(k); }
      groups[k].push(u);
    });
    var out = ['<option value="">대학을 선택하세요</option>'];
    order.forEach(function (k) {
      out.push('<optgroup label="' + esc(k) + '">');
      groups[k].forEach(function (u) {
        var n = (u.units || []).length;
        var st = UI.uniStatus(u);
        var tail = n ? ' (' + n + ')' : st.tail;
        out.push('<option value="' + esc(u.name) + '"' + (u.name === curName ? ' selected' : '') + '>' +
          esc(u.name) + tail + '</option>');
      });
      out.push('</optgroup>');
    });
    sel.innerHTML = out.join('');
  };

  UI.renderUnitSelect = function () {
    var sel = document.getElementById('unitSelect');
    var uniName = (global.App && global.App.state) ? global.App.state.uniName : UI.state.uniName;
    var uni = global.Data.findUniversity(uniName);
    if (!uni) {
      sel.innerHTML = '<option value="">대학을 먼저 선택하세요</option>';
      document.getElementById('unitNote').innerHTML = '';
      return;
    }
    if (!(uni.units || []).length) {
      sel.innerHTML = '<option value="">모집단위 없음</option>';
      document.getElementById('unitNote').innerHTML = '<span class="badge ' + UI.uniStatus(uni).cls + '">' +
        esc(UI.uniStatus(uni).label) + '</span> <span class="muted">' + esc(uni.note || '') + '</span>';
      return;
    }
    sel.innerHTML = '<option value="">모집단위를 선택하세요</option>' + (uni.units || []).map(function (u, i) {
      var label = u.unit || '(모집단위 미기재)';
      if (!(u.coreSubjects || []).length && !(u.recSubjects || []).length) label += ' · 권장과목 미제시';
      var curKey = (global.App && global.App.state) ? global.App.state.unitKey : UI.state.unitKey;
      return '<option value="' + i + '"' + (String(curKey) === String(i) ? ' selected' : '') + '>' + esc(label) + '</option>';
    }).join('');
    var note = document.getElementById('unitNote');
    var src = uni.specStatus === 'specified_admission'
      ? '입학처 원문 기준' : '자료집 ' + (uni.sourcePage ? 'p.' + uni.sourcePage : '기준');
    note.innerHTML = '<span class="badge ' + UI.uniStatus(uni).cls + '">' + esc(UI.uniStatus(uni).label) + '</span>' +
      ' <span class="muted">' + esc(src) + ' · 모집단위 ' + uni.units.length + '개</span>';
  };

  /* ---------- 결과 ---------- */
  function statusChip(item) {
    if (item.status === 'open') return '<span class="st st-open">● 개설</span>';
    if (item.status === 'cond') return '<span class="st st-cond">◐ 택1 조건부</span>';
    return '<span class="st st-none">○ 미개설</span>';
  }

  function gradeTags(item) {
    if (item.status === 'none' || !item.grades || !item.grades.length) return '';
    return '<span class="grade-tags">' + item.grades.map(function (g) {
      return '<span class="gtag">' + g + '학년</span>';
    }).join('') + '</span>';
  }

  function subjectRows(list, kind) {
    if (!list.length) {
      return '<tr><td colspan="3" class="muted">자료집에 ' + kind + ' 항목이 없습니다.</td></tr>';
    }
    return list.map(function (item) {
      var extra = '';
      if (item.examples && item.examples.length) {
        extra = '<div class="supp">교과 개설 과목: ' + item.examples.map(esc).join(', ') +
          (item.status === 'cond' ? ' <span class="muted">(모두 택1 과목)</span>' : '') + '</div>';
      } else if (item.alternatives) {
        extra = '<div class="supp">대체 과목: ' + item.alternatives.map(function (a) {
          return esc(a.name) + ' <span class="muted">(' + (a.status === 'open' ? '개설' : a.status === 'cond' ? '택1' : '미개설') + ')</span>';
        }).join(' · ') + '</div>';
      } else if (item.status === 'none') {
        extra = '<div class="supp">보완: 공동교육과정 · 온라인학교에서 이수 가능 여부를 학교 교육과정 담당 교사에게 확인하세요.</div>';
      } else if (item.conditional) {
        extra = '<div class="supp">여러 과목 중 일부를 선택해 개설하는 과목(택1)입니다. 실제 개설 여부는 학기별 수강 신청 결과에 따릅니다.</div>';
      }
      return '<tr><td><b>' + esc(item.label) + '</b>' + (item.name !== item.label ? ' <span class="muted">→ ' + esc(item.name) + '</span>' : '') + '</td>' +
        '<td>' + statusChip(item) + gradeTags(item) + '</td>' +
        '<td>' + extra + '</td></tr>';
    }).join('');
  }

  function meter(sum) {
    var pct = sum.total ? Math.round((sum.met / sum.total) * 100) : 0;
    var cls = pct >= 80 ? 'is-ok' : pct >= 40 ? 'is-warn' : '';
    return '<div class="meter ' + cls + '"><i style="width:' + pct + '%"></i></div>';
  }

  function studentsBlock(school) {
    var st = school.students || {};
    var g1 = st['1학년'], g2 = st['2학년'], g3 = st['3학년'];
    if (g1 == null && g2 == null && g3 == null) {
      return '<div class="info-box">학년별 학생 수 공시값이 없습니다. 설정에서 공공데이터 API 키를 넣어 실시간 조회를 시도하거나 학교알리미 원문을 확인하세요.</div>';
    }
    var rows = [['1학년', g1], ['2학년', g2], ['3학년', g3]].map(function (r) {
      var est = global.Match.firstGradeEstimate(r[1]);
      return '<tr><td>' + r[0] + '</td><td>' + num(r[1]) + '명</td><td>' + (est == null ? '–' : '약 ' + est + '명') + '</td></tr>';
    }).join('');
    return '<div class="table-wrap"><table class="subj"><thead><tr><th>학년</th><th>학생 수 (2026 공시)</th><th>5등급제 1등급 예상(상위 10%)</th></tr></thead><tbody>' +
      rows + '</tbody></table></div>' +
      '<p class="hint">1등급 예상 인원은 학년 정원의 10% 상한 추정입니다. 실제 등급 인원은 과목별 이수 인원과 학교 내신 산출 방식에 따라 달라집니다.</p>';
  }

  function subjectsBlock(school) {
    var list = school.subjects || [];
    if (!list.length) return '';
    var guas = {};
    list.forEach(function (x) {
      var g = x.gua || '기타';
      (guas[g] = guas[g] || []).push(x);
    });
    var body = Object.keys(guas).map(function (g) {
      return '<div style="margin-bottom:8px"><b class="muted" style="font-size:11.5px">' + esc(g) + '</b><div style="display:flex;flex-wrap:wrap;gap:5px;margin-top:5px">' +
        guas[g].map(function (x) {
          var tag = x.conditional ? ' <span class="muted">(택1)</span>' : '';
          var gr = (x.grades && x.grades.length) ? ' <span class="muted" style="font-size:10px">' + x.grades.join('·') + '학년</span>' : '';
          return '<span class="gtag" style="font-size:11.5px;padding:3px 7px">' + esc(x.name) + gr + tag + '</span>';
        }).join('') + '</div></div>';
    }).join('');
    return '<details class="subjects-all" style="margin-top:14px"><summary style="cursor:pointer;font-size:12.5px;font-weight:700;color:var(--brand)">' +
      '이 학교 편제 과목 ' + list.length + '개 전체 보기</summary><div style="margin-top:10px">' + body + '</div></details>';
  }

  UI.renderNoUnits = function (uni) {
    var body = document.getElementById('resultBody');
    var empty = document.getElementById('resultEmpty');
    var st = UI.uniStatus(uni);
    var link = uni.sourceUrl
      ? ' <a href="' + esc(uni.sourceUrl) + '" target="_blank" rel="noopener">원문 보기</a>' : '';
    body.innerHTML = '<div class="res-head"><div><div class="res-title">' + esc(uni.name) +
      ' <span class="badge ' + st.cls + '">' + esc(st.label) + '</span></div>' +
      '<div class="res-sub">' + esc(uni.city || '') + (uni.kind ? ' · ' + esc(uni.kind) : '') +
      (uni.category && uni.category !== '일반대학' ? ' · ' + esc(uni.category) : '') + '</div></div></div>' +
      '<div class="warn-box">' + esc(uni.note || '이 대학은 2028학년도 모집단위별 핵심·권장과목이 확인되지 않았습니다.') +
      '<br><b>미지정은 “이수 제한 없음”이 아닙니다.</b> 대학이 공개한 모집요강과 전공 안내를 확인하세요.' + link + '</div>' +
      '<p class="src">출처: ' + esc(uni.sourceTitle || '대학 입학처 공개 자료') +
      (uni.specDate ? ' · 기준일 ' + esc(uni.specDate) : '') + '</p>';
    body.hidden = false;
    empty.hidden = true;
  };

  UI.renderResult = function () {
    var body = document.getElementById('resultBody');
    var empty = document.getElementById('resultEmpty');
    var r = UI.state.result;
    if (!r) {
      body.hidden = true;
      empty.hidden = false;
      return;
    }
    var s = r.school;
    var unit = r.unit;
    var uni = global.Data.findUniversity(UI.state.uniName);
    var statusBadge = '<span class="badge ' + STATUS_CLASS[s.dataStatus] + '">' + STATUS_LABEL[s.dataStatus] + '</span>';

    var warn = '';
    if (s.dataStatus === 'needs_manual') {
      warn = '<div class="warn-box"><b>이 학교는 공시 편제표 자동 인식이 되지 않았습니다.</b> ' + esc(s.reason || '') +
        '<br>학교알리미 원문을 확인하거나, PDF를 업로드해 바로 매칭해 보세요.</div>';
    } else if (s.dataStatus === 'partial') {
      warn = '<div class="warn-box"><b>부분 확인</b> — ' + esc(s.reason || '일부 과목만 확인되었습니다.') +
        '<br>과목명이 확인된 범위에서 판정했으므로, ‘미개설’이 실제 미개설과 다를 수 있습니다.</div>';
    }

    body.innerHTML =
      '<div class="res-head">' +
        '<div><div class="res-title">' + esc(s.name) + ' ' + statusBadge + '</div>' +
        '<div class="res-sub">' + esc(s.subkind) + ' · ' + esc(s.address) + '</div></div>' +
        '<div class="res-unit">' + esc(uni ? uni.name : '') + ' · ' + esc(unit.unit || '모집단위') + '</div>' +
      '</div>' +
      warn +
      '<div class="score-wrap">' +
        '<div class="score"><div class="k">핵심과목 충족</div><div class="v">' + r.coreSum.met + '<small> / ' + r.coreSum.total + '</small></div>' + meter(r.coreSum) + '</div>' +
        '<div class="score"><div class="k">권장과목 충족</div><div class="v">' + r.recSum.met + '<small> / ' + r.recSum.total + '</small></div>' + meter(r.recSum) + '</div>' +
        '<div class="score"><div class="k">미개설 과목</div><div class="v">' + r.totalSum.none + '<small> 개</small></div>' +
          '<div class="hint">공동교육과정·온라인학교로 보완</div></div>' +
      '</div>' +
      '<h3 class="card-h">핵심과목</h3>' +
      '<div class="table-wrap"><table class="subj"><thead><tr><th style="width:38%">과목</th><th style="width:22%">판정</th><th>안내</th></tr></thead><tbody>' +
        subjectRows(r.core, '핵심과목') + '</tbody></table></div>' +
      '<h3 class="card-h">권장과목</h3>' +
      '<div class="table-wrap"><table class="subj"><thead><tr><th style="width:38%">과목</th><th style="width:22%">판정</th><th>안내</th></tr></thead><tbody>' +
        subjectRows(r.rec, '권장과목') + '</tbody></table></div>' +
      (unit.answerMerged ? '<div class="info-box">자료집이 이 모집단위의 과목을 <b>핵심·권장으로 나누지 않고 “반영과목” 한 칸</b>으로 적었습니다. 그래서 위 표의 핵심과목 칸에 함께 표시했습니다.</div>' : '') +
      (unit.note ? '<div class="info-box">자료집 비고: ' + esc(unit.note) + '</div>' : '') +
      '<h3 class="card-h">학년별 모수 · 1등급 예상</h3>' + studentsBlock(s) +
      subjectsBlock(s) +
      '<div class="res-foot">' +
        '<button class="btn btn-primary btn-sm" id="btnAi" type="button">AI 상담 브리핑</button>' +
        '<button class="btn btn-line btn-sm" id="btnCopySummary" type="button">요약 복사</button>' +
      '</div>' +
      '<p class="src">출처: ' +
        (s.sourceFile ? '학교알리미 공시 2-가 「' + esc(s.sourceFile) + '」 · ' : '') +
        (s.cohortYear ? esc(s.cohortYear) + '학년도 입학생 편제 기준 · ' : '') +
        (uni && uni.specStatus === 'specified_admission'
          ? '입학처 2028 권장과목 원문(' + esc(uni.sourceTitle || '') + ')'
          : '대교협 2028 자료집' + (uni && uni.sourcePage ? ' p.' + uni.sourcePage : '')) +
        ' · 학년별 학생 수는 2026년 공시값' +
        '<br>편성 ≠ 개설: 편제표에 있어도 수강 인원·교사 확보에 따라 폐강될 수 있습니다. 대학의 권장과목은 필수 이수 조건이 아닙니다.</p>';

    body.hidden = false;
    empty.hidden = true;

    var aiBtn = document.getElementById('btnAi');
    if (aiBtn) {
      var cfg = global.Store.getSettings();
      aiBtn.disabled = !(cfg.llmProvider !== 'none' && cfg.llmKey);
      aiBtn.title = aiBtn.disabled ? '설정에서 LLM API 키를 먼저 저장하세요' : '';
    }
    var copyBtn = document.getElementById('btnCopySummary');
    if (copyBtn) copyBtn.onclick = UI.copySummary;
  };

  UI.summaryText = function () {
    var r = UI.state.result;
    if (!r) return '';
    var uni = global.Data.findUniversity(UI.state.uniName);
    var lines = [];
    lines.push('[과목나침반] ' + r.school.name + ' × ' + (uni ? uni.name : '') + ' ' + (r.unit.unit || ''));
    lines.push('· 핵심과목 충족 ' + r.coreSum.met + '/' + r.coreSum.total + ', 권장과목 충족 ' + r.recSum.met + '/' + r.recSum.total);
    var miss = r.core.concat(r.rec).filter(function (x) { return x.status === 'none'; });
    if (miss.length) lines.push('· 미개설: ' + miss.map(function (x) { return x.label; }).join(', '));
    var cond = r.core.concat(r.rec).filter(function (x) { return x.status === 'cond'; });
    if (cond.length) lines.push('· 택1 조건부: ' + cond.map(function (x) { return x.label; }).join(', '));
    var st = r.school.students || {};
    if (st['2학년']) lines.push('· 2학년 모수 ' + st['2학년'] + '명 (1등급 예상 약 ' + global.Match.firstGradeEstimate(st['2학년']) + '명)');
    lines.push('※ 편성≠개설, 권장과목은 필수 이수 조건이 아닙니다.');
    return lines.join('\n');
  };

  UI.copySummary = function () {
    var text = UI.summaryText();
    if (!text) return;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { global.Util.toast('요약을 복사했습니다'); },
        function () { global.Util.toast('복사에 실패했습니다'); });
    } else {
      global.Util.toast('이 브라우저에서는 자동 복사를 지원하지 않습니다');
    }
  };

  global.UI = UI;
})(window);
