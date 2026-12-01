/* 화면 렌더링 */
(function (global) {
  'use strict';

  var esc = global.Util.esc;
  var num = global.Util.num;

  /* U3: 색 + 기호 + 문자를 함께 쓰는 신뢰도 배지 */
  var STATUS_LABEL = { verified: '공시 확인', partial: '부분 확인', needs_manual: '직접 확인 필요' };
  var STATUS_ICON = { verified: '✓', partial: '◐', needs_manual: '!' };
  var STATUS_CLASS = { verified: 'b-ok', partial: 'b-part', needs_manual: 'b-man' };

  var SCHOOLINFO_BASE = 'https://www.schoolinfo.go.kr/ei/ss/Pneiss_b01_s0.do?SHL_IDF_CD=';
  var SCHOOLINFO_SEARCH = 'https://www.schoolinfo.go.kr/ei/ss/pneiss_a06_s0.do';
  var SCHOOLINFO_ITEM = '2-가 학교교육과정 편성·운영 및 평가에 관한 사항';

  /* U1: 입시·교육과정 용어 */
  var TERMS = {
    '핵심과목': '대학이 해당 모집단위를 이해하는 데 우선적으로 제시한 과목입니다. 필수 이수 조건이 아니며, 대학마다 표기 기준이 다릅니다.',
    '권장과목': '핵심과목 외에 함께 이수하면 도움이 된다고 제시한 과목입니다. 이수 의무가 아니라 참고 자료입니다.',
    '일반선택': '보통교과의 일반선택 과목입니다(예: 물리학, 화학, 생명과학, 지구과학, 사회·문화). 대부분의 학생이 폭넓게 이수합니다.',
    '진로선택': '진로·심화 탐구를 위한 선택 과목입니다(예: 미적분Ⅱ, 기하, 세포와 물질대사). 학교가 열지 않으면 이수할 수 없습니다.',
    '융합선택': '실생활·교과 융합형 선택 과목입니다(예: 기후변화와 환경생태). 학교에 따라 석차등급을 산출하지 않습니다.',
    '5등급제 1등급 상한': '학년 정원의 10%를 상한으로 가정해 계산한 추정 인원입니다. 실제 1등급 인원은 과목별 이수 인원과 학교 내신 산출 방식에 따라 달라집니다.',
    '권장과목 미지정': '대학이 2028학년도 권장과목을 지정·공개하지 않았다는 뜻입니다. “이수 제한이 없다”는 뜻이 아니므로 모집요강을 직접 확인해야 합니다.',
    '미확인': '이번 수록에서 그 대학의 권장과목 원문을 확인하지 못했다는 뜻입니다. “권장과목이 없다”는 뜻이 아닙니다.',
    '택1': '그룹 안에서 1과목(또는 정해진 수)만 선택해 개설하는 과목입니다. 편제표에 있어도 선택하지 않으면 이수할 수 없습니다.',
    '모수': '석차등급 산출의 기준이 되는 이수 학생 수입니다. 이 서비스는 공시된 학년별 학생 수만 보여 줍니다.',
    '공통 핵심': '선택한 모든 모집단위가 핵심으로 제시한 과목의 교집합입니다. 어디든 지원하려면 먼저 확보할 과목입니다.',
    '공통 미개설': '모든 모집단위가 요구하는데 이 학교 편제표에 없는 과목입니다. 공동교육과정·온라인학교 등 보완 경로를 먼저 확인할 대상입니다.',
    '개설 충족': '편제표에 개설(또는 택1 조건부 개설)된 과목 수입니다. 입시 결과·합격 가능성과는 무관합니다.'
  };

  var UI = {
    state: {
      schoolId: null,
      mode: 'school',
      targets: [],
      result: null
    }
  };
  UI.TERMS = TERMS;

  /* ---------- 공통 조각 ---------- */
  function termBtn(key) {
    if (!TERMS[key]) return '';
    return '<button class="term" type="button" data-term="' + esc(key) + '" aria-label="용어 설명: ' + esc(key) +
      '" aria-expanded="false" aria-describedby="termPop">?</button>';
  }

  function statusBadge(status) {
    var cls = STATUS_CLASS[status] || 'b-man';
    var label = STATUS_LABEL[status] || status;
    return '<span class="badge ' + cls + '"><span class="b-ic" aria-hidden="true">' + (STATUS_ICON[status] || '·') +
      '</span>' + esc(label) + '</span>';
  }

  function schoolInfoUrl(school) {
    if (!school) return SCHOOLINFO_SEARCH;
    if (/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(String(school.id || ''))) {
      return SCHOOLINFO_BASE + encodeURIComponent(school.id);
    }
    return SCHOOLINFO_SEARCH;
  }

  function copyPayload(school) {
    return (school.name || '') + ' ' + SCHOOLINFO_ITEM;
  }

  /* U2: 학교알리미 원문 원클릭 + 복사 폴백 */
  function schoolInfoButtons(school, compact) {
    var sm = compact ? ' btn-sm' : '';
    return '<a class="btn btn-line' + sm + '" href="' + esc(schoolInfoUrl(school)) +
      '" target="_blank" rel="noopener noreferrer" title="새 창에서 학교알리미 학교 정보가 열립니다">' +
      '학교알리미 원문 ↗</a>' +
      '<button class="btn btn-ghost' + sm + '" type="button" data-copy="' + esc(copyPayload(school)) +
      '" title="학교명과 공시 항목명을 복사합니다">학교명 복사</button>';
  }
  UI.schoolInfoButtons = schoolInfoButtons;

  /* 모든 학교에 원문 링크를 둔다(P3 출처 상시 노출) */
  function schoolSrcRow(school) {
    return '<div class="school-src print-hide">' +
      '<span class="muted">공시 원문 · ' + esc(school.sourceFile || '학교알리미 2-가 항목') + '</span>' +
      '<span class="ss-btns">' + schoolInfoButtons(school) + '</span>' +
      '</div>';
  }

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
      return '<li class="' + cls + '" data-id="' + esc(s.id) + '" role="option" tabindex="0" aria-selected="' +
        (UI.state.schoolId === s.id) + '">' +
        '<span class="nm" title="' + esc(s.name + ' · ' + s.address) + '">' + esc(s.name) + '</span>' +
        statusBadge(s.dataStatus) +
        '</li>';
    }).join('');
  };

  /* ---------- 대학 select ---------- */
  var UNI_STATUS = {
    specified: { tail: '', cls: 'b-ok', label: '권장과목 확인', ic: '✓' },
    specified_admission: { tail: '', cls: 'b-ok', label: '입학처 원문', ic: '✓' },
    unspecified: { tail: ' · 권장과목 미지정', cls: 'b-part', label: '권장과목 미지정', ic: '◐' },
    needs_manual: { tail: ' · 확인 필요', cls: 'b-man', label: '확인 필요', ic: '!' },
    unverified: { tail: ' · 미확인', cls: 'b-man', label: '미확인', ic: '!' }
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
    var curName = (global.App && global.App.state) ? global.App.state.uniName : null;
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
    var app = global.App && global.App.state;
    var uniName = app ? app.uniName : null;
    var uni = global.Data.findUniversity(uniName);
    if (!uni) {
      sel.innerHTML = '<option value="">대학을 먼저 선택하세요</option>';
      document.getElementById('unitNote').innerHTML = '';
      return;
    }
    if (!(uni.units || []).length) {
      sel.innerHTML = '<option value="">모집단위 없음</option>';
      document.getElementById('unitNote').innerHTML = '<span class="badge ' + UI.uniStatus(uni).cls + '"><span class="b-ic" aria-hidden="true">' +
        UI.uniStatus(uni).ic + '</span>' + esc(UI.uniStatus(uni).label) + '</span> <span class="muted">' + esc(uni.note || '') + '</span>';
      return;
    }
    var curKey = app ? app.unitKey : null;
    sel.innerHTML = '<option value="">모집단위를 선택하세요</option>' + (uni.units || []).map(function (u, i) {
      var label = u.unit || '(모집단위 미기재)';
      if (!(u.coreSubjects || []).length && !(u.recSubjects || []).length) label += ' · 권장과목 미제시';
      return '<option value="' + i + '"' + (String(curKey) === String(i) ? ' selected' : '') + '>' + esc(label) + '</option>';
    }).join('');
    var note = document.getElementById('unitNote');
    var src = uni.specStatus === 'specified_admission'
      ? '입학처 원문 기준' : '자료집 ' + (uni.sourcePage ? 'p.' + uni.sourcePage : '기준');
    note.innerHTML = '<span class="badge ' + UI.uniStatus(uni).cls + '"><span class="b-ic" aria-hidden="true">' +
      UI.uniStatus(uni).ic + '</span>' + esc(UI.uniStatus(uni).label) + '</span>' +
      ' <span class="muted">' + esc(src) + ' · 모집단위 ' + uni.units.length + '개</span>';
  };

  /* ---------- 비교 목록(E1) ---------- */
  UI.renderCompareList = function () {
    var box = document.getElementById('compareList');
    var cnt = document.getElementById('compareCount');
    if (!box) return;
    var targets = (global.App && global.App.state) ? global.App.state.targets : [];
    if (cnt) cnt.textContent = targets.length;
    if (!targets.length) {
      box.innerHTML = '<li class="cmp-empty">비교할 모집단위를 고른 뒤 <b>비교에 추가</b>를 누르세요. 지금 고른 모집단위는 결과 화면에 바로 표시됩니다.</li>';
      return;
    }
    box.innerHTML = targets.map(function (t, i) {
      var uni = global.Data.findUniversity(t.uniName);
      var unit = uni && uni.units ? uni.units[Number(t.unitKey)] : null;
      var label = (uni ? uni.name : '') + ' · ' + (unit ? (unit.unit || '모집단위') : '');
      return '<li class="cmp-chip" title="' + esc(label) + '">' +
        '<span class="cmp-n">' + (i + 1) + '</span>' +
        '<span class="cmp-t">' + esc(label) + '</span>' +
        '<button class="cmp-x" type="button" data-remove-target="' + i + '" aria-label="' + esc(label) + ' 비교에서 빼기">✕</button>' +
        '</li>';
    }).join('');
  };

  function targetRefs() {
    return (global.App && global.App.state) ? global.App.state.targets : [];
  }

  function resolvedTargets() {
    return targetRefs().map(function (t) {
      var uni = global.Data.findUniversity(t.uniName);
      var unit = uni && uni.units ? uni.units[Number(t.unitKey)] : null;
      return uni && unit ? { uni: uni, unit: unit } : null;
    }).filter(Boolean);
  }

  /* ---------- 결과 공통 ---------- */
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
    return '<div class="table-wrap"><table class="subj"><thead><tr><th>학년</th><th>학생 수 (2026 공시)</th><th>5등급제 1등급 예상(상위 10%) ' + termBtn('5등급제 1등급 상한') + '</th></tr></thead><tbody>' +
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
      return '<div class="gua-block"><b class="muted">' + esc(g) + '</b><div class="gua-list">' +
        guas[g].map(function (x) {
          var tag = x.conditional ? ' <span class="muted">(택1)</span>' : '';
          var gr = (x.grades && x.grades.length) ? ' <span class="muted g-small">' + x.grades.join('·') + '학년</span>' : '';
          return '<span class="gtag">' + esc(x.name) + gr + tag + '</span>';
        }).join('') + '</div></div>';
    }).join('');
    return '<details class="subjects-all"><summary>이 학교 편제 과목 ' + list.length + '개 전체 보기</summary><div class="gua-wrap">' + body + '</div></details>';
  }

  /* ---------- 리포트 머리말(E3) ---------- */
  function reportHead(school, targets, mode) {
    var today = new Date();
    var iso = today.getFullYear() + '-' + ('0' + (today.getMonth() + 1)).slice(-2) + '-' + ('0' + today.getDate()).slice(-2);
    var list = targets.map(function (t) {
      return (t.uni ? t.uni.name : '') + ' ' + ((t.unit && t.unit.unit) || '');
    });
    return '<div class="report-head">' +
      '<div class="rh-title print-only">과목나침반 · 상담 리포트</div>' +
      '<div class="rh-line"><b>기준 학교</b> ' + esc(school.name) +
        ' <span class="muted">(' + esc(school.area) + ' ' + esc(school.district) + ' · ' + esc(school.subkind || school.kind) + ')</span>' + statusBadge(school.dataStatus) + '</div>' +
      '<div class="rh-line"><b>조회 방식</b> ' + (mode === 'reverse' ? '대학·학과 → 고교 찾기' : '학교 → 대학') +
        ' · <b>희망 모집단위</b> ' + list.length + '개</div>' +
      '<div class="rh-line"><b>데이터 기준</b> ' + esc(school.cohortYear ? school.cohortYear + '학년도 입학생' : '2025학년도 입학생(2028 대입)') +
        ' 편제 · 학교알리미 2026 공시 · 대교협 2028 자료집</div>' +
      '<div class="rh-line"><b>조회 기준일</b> ' + iso + '</div>' +
      '</div>';
  }

  /* 인쇄 시 모든 페이지에 머리말·고지·출처가 반복되도록 표 머리/꼬리로 감싼다 */
  function printDoc(headLine, inner) {
    return '<div class="print-doc-wrap"><table class="print-doc">' +
      '<thead><tr><td><div class="pd-head">' + headLine + '</div></td></tr></thead>' +
      '<tfoot><tr><td><div class="pd-foot">권장과목은 필수 이수 조건이 아닙니다 · 편성 ≠ 개설 · 본 결과는 공시 자료를 정리한 참고 자료이며 입시 결과를 보장하지 않습니다 · ' +
      '출처: 학교알리미 2026 공시 · 대교협 2028 자료집 및 대학 입학처 원문</div></td></tr></tfoot>' +
      '<tbody><tr><td>' + inner + '</td></tr></tbody></table></div>';
  }

  function printHeadLine(school, targets, mode) {
    var today = new Date();
    var iso = today.getFullYear() + '-' + ('0' + (today.getMonth() + 1)).slice(-2) + '-' + ('0' + today.getDate()).slice(-2);
    return '과목나침반 상담 리포트 · ' + esc(school.name) + ' × 희망 모집단위 ' + targets.length + '곳 · ' +
      (mode === 'reverse' ? '대학·학과 → 고교 찾기' : '학교 → 대학') + ' · 조회 ' + iso;
  }

  /* ---------- 결과: 미개설 보완 안내 ---------- */
  function supplementBlock(labels, school) {
    if (!labels.length) return '';
    var items = labels.slice(0, 6).map(function (lb) {
      var s = global.Match.supplementFor(lb, school);
      return '<li><b>' + esc(s.title) + '</b><ul class="supp-lines">' +
        s.lines.map(function (l) { return '<li>' + esc(l) + '</li>'; }).join('') + '</ul></li>';
    }).join('');
    return '<h3 class="card-h">부족 과목과 보완 경로</h3>' +
      '<ul class="supp-list">' + items + '</ul>' +
      (labels.length > 6 ? '<p class="hint">이하 ' + (labels.length - 6) + '과목은 같은 방식으로 확인할 수 있습니다.</p>' : '');
  }

  /* ---------- 결과: 단일 ---------- */
  UI.renderNoUnits = function (uni) {
    var body = document.getElementById('resultBody');
    var empty = document.getElementById('resultEmpty');
    var st = UI.uniStatus(uni);
    var link = uni.sourceUrl
      ? ' <a href="' + esc(uni.sourceUrl) + '" target="_blank" rel="noopener noreferrer">원문 보기 ↗</a>' : '';
    body.innerHTML = '<div class="res-head"><div><div class="res-title">' + esc(uni.name) +
      ' <span class="badge ' + st.cls + '"><span class="b-ic" aria-hidden="true">' + st.ic + '</span>' + esc(st.label) + '</span></div>' +
      '<div class="res-sub">' + esc(uni.city || '') + (uni.kind ? ' · ' + esc(uni.kind) : '') +
      (uni.category && uni.category !== '일반대학' ? ' · ' + esc(uni.category) : '') + '</div></div></div>' +
      '<div class="warn-box">' + esc(uni.note || '이 대학은 2028학년도 모집단위별 핵심·권장과목이 확인되지 않았습니다.') +
      '<br><b>미지정은 “이수 제한 없음”이 아닙니다.</b> 대학이 공개한 모집요강과 전공 안내를 확인하세요.' + link + '</div>' +
      '<p class="src">출처: ' + esc(uni.sourceTitle || '대학 입학처 공개 자료') +
      (uni.specDate ? ' · 기준일 ' + esc(uni.specDate) : '') + '</p>';
    body.hidden = false;
    empty.hidden = true;
  };

  /* ---------- 결과 본문 렌더 분기 ---------- */
  UI.renderResult = function () {
    var body = document.getElementById('resultBody');
    var empty = document.getElementById('resultEmpty');
    var mode = UI.state.mode || 'school';
    var r = UI.state.result;

    if (mode !== 'reverse' && targetRefs().length > 1) {
      var school = global.Data.bySchoolId[UI.state.schoolId] || null;
      if (school) {
        body.innerHTML = renderCompareBody(school, resolvedTargets());
        body.hidden = false;
        empty.hidden = true;
        return;
      }
    }
    if (!r) {
      body.hidden = true;
      empty.hidden = false;
      return;
    }
    body.innerHTML = renderSingleBody(r);
    body.hidden = false;
    empty.hidden = true;

    var aiBtn = document.getElementById('btnAi');
    if (aiBtn) {
      var cfg = global.Store.getSettings();
      aiBtn.disabled = !(cfg.llmProvider !== 'none' && cfg.llmKey);
      aiBtn.title = aiBtn.disabled ? '설정에서 LLM API 키를 먼저 저장하세요' : '';
    }
  };

  function renderFoot(opts) {
    opts = opts || {};
    return '<div class="res-foot print-hide">' +
      (opts.ai ? '<button class="btn btn-primary btn-sm" id="btnAi" type="button">AI 상담 브리핑</button>' : '') +
      (opts.copy ? '<button class="btn btn-line btn-sm" id="btnCopySummary" type="button">요약 복사</button>' : '') +
      '<button class="btn btn-line btn-sm" type="button" data-copy-link>결과 링크 복사</button>' +
      '<button class="btn btn-primary btn-sm" type="button" data-print>상담 리포트 인쇄/PDF</button>' +
      '</div>';
  }

  function renderSingleBody(r) {
    var s = r.school;
    var unit = r.unit;
    var refs = targetRefs();
    var uni = global.Data.findUniversity(UI.state.uniName || (refs[0] && refs[0].uniName));
    var targets = resolvedTargets();

    var warn = '';
    if (s.dataStatus === 'needs_manual') {
      warn = '<div class="warn-box"><b>이 학교는 공시 편제표 자동 인식이 되지 않았습니다.</b> ' + esc(s.reason || '') +
        '<div class="warn-act">' + schoolInfoButtons(s) + '</div>' +
        '<span class="muted">학교알리미에서 <b>항목공시 → 2-가 학교교육과정 편성·운영 및 평가에 관한 사항</b>을 여세요. PDF를 끌어다 놓아 바로 매칭할 수도 있습니다.</span></div>';
    } else if (s.dataStatus === 'partial') {
      warn = '<div class="warn-box"><b>부분 확인</b> — ' + esc(s.reason || '일부 과목만 확인되었습니다.') +
        '<br>과목명이 확인된 범위에서 판정했으므로, ‘미개설’이 실제 미개설과 다를 수 있습니다.' +
        '<div class="warn-act">' + schoolInfoButtons(s) + '</div></div>';
    }

    var miss = r.core.concat(r.rec).filter(function (x) { return x.status === 'none'; })
      .map(function (x) { return x.label; });

    return printDoc(printHeadLine(s, targets, 'school'), reportHead(s, targets, 'school') +
      '<div class="res-head">' +
        '<div><div class="res-title">' + esc(s.name) + ' ' + statusBadge(s.dataStatus) + '</div>' +
        '<div class="res-sub">' + esc(s.subkind) + ' · ' + esc(s.address) + '</div></div>' +
        '<div class="res-unit">' + esc(uni ? uni.name : '') + ' · ' + esc(unit.unit || '모집단위') + '</div>' +
      '</div>' +
      '<p class="notice-line"><b>편성 ≠ 개설</b> · 권장과목은 필수 이수 조건이 아닙니다. ' +
        '<a href="#about" class="print-hide">자세히</a>' +
        '<span class="muted"> 충족 수치는 과목 기준이며, 모집단위별 이수 조건은 아래 표와 별도로 적었습니다.</span></p>' +
      schoolSrcRow(s) +
      warn +
      '<div class="score-wrap">' +
        '<div class="score"><div class="k">핵심과목 충족 ' + termBtn('핵심과목') + '</div><div class="v">' + r.coreSum.met + '<small> / ' + r.coreSum.total + '</small></div>' + meter(r.coreSum) + '</div>' +
        '<div class="score"><div class="k">권장과목 충족 ' + termBtn('권장과목') + '</div><div class="v">' + r.recSum.met + '<small> / ' + r.recSum.total + '</small></div>' + meter(r.recSum) + '</div>' +
        '<div class="score"><div class="k">미개설 과목 ' + termBtn('개설 충족') + '</div><div class="v">' + r.totalSum.none + '<small> 개</small></div>' +
          '<div class="hint">공동교육과정·온라인학교로 보완</div></div>' +
      '</div>' +
      '<h3 class="card-h">핵심과목 ' + termBtn('핵심과목') + '</h3>' +
      '<div class="table-wrap"><table class="subj"><thead><tr><th style="width:38%">과목</th><th style="width:22%">판정</th><th>안내</th></tr></thead><tbody>' +
        subjectRows(r.core, '핵심과목') + '</tbody></table></div>' +
      '<h3 class="card-h">권장과목 ' + termBtn('권장과목') + '</h3>' +
      '<div class="table-wrap"><table class="subj"><thead><tr><th style="width:38%">과목</th><th style="width:22%">판정</th><th>안내</th></tr></thead><tbody>' +
        subjectRows(r.rec, '권장과목') + '</tbody></table></div>' +
      (unit.answerMerged ? '<div class="info-box">자료집이 이 모집단위의 과목을 <b>핵심·권장으로 나누지 않고 “반영과목” 한 칸</b>으로 적었습니다. 그래서 위 표의 핵심과목 칸에 함께 표시했습니다.</div>' : '') +
      (unit.note ? '<div class="info-box">자료집 비고: ' + esc(unit.note) + '</div>' : '') +
      supplementBlock(miss, s) +
      '<h3 class="card-h">학년별 <span>모수' + termBtn('모수') + '</span> · 1등급 예상</h3>' + studentsBlock(s) +
      subjectsBlock(s) +
      renderFoot({ ai: true, copy: true }) +
      '<p class="src">출처: ' +
        (s.sourceFile ? '학교알리미 공시 2-가 「' + esc(s.sourceFile) + '」 · ' : '') +
        (s.cohortYear ? esc(s.cohortYear) + '학년도 입학생 편제 기준 · ' : '') +
        (uni && uni.specStatus === 'specified_admission'
          ? '입학처 2028 권장과목 원문(' + esc(uni.sourceTitle || '') + ')'
          : '대교협 2028 자료집' + (uni && uni.sourcePage ? ' p.' + uni.sourcePage : '')) +
        ' · 학년별 학생 수는 2026년 공시값 · 학교알리미 원문 ' + esc(schoolInfoUrl(s)) +
        '<br>편성 ≠ 개설: 편제표에 있어도 수강 인원·교사 확보에 따라 폐강될 수 있습니다. 대학의 권장과목은 필수 이수 조건이 아닙니다.</p>');
  }

  /* ---------- 결과: 다중 비교(E1) ---------- */
  function mxCell(row, ti) {
    if (!row.need[ti]) return '<td class="mx-na" aria-label="요구하지 않음"><span aria-hidden="true">–</span></td>';
    var st = row.status[ti];
    var cls = st.status === 'open' ? 'st-open' : st.status === 'cond' ? 'st-cond' : 'st-none';
    var label = st.status === 'open' ? '개설' : st.status === 'cond' ? '택1 조건부' : '미개설';
    var mark = st.status === 'open' ? '●' : st.status === 'cond' ? '◐' : '○';
    var kind = row.need[ti] === 'core' ? '핵심' : '권장';
    return '<td class="mx"><span class="mx-dot ' + cls + '" title="' + kind + ' · ' + label + '">' +
      '<span aria-hidden="true">' + mark + '</span><span class="sr">' + kind + ' · ' + label + '</span></span></td>';
  }

  function matrixTable(school, rows, targets) {
    var head = '<tr><th class="mx-first">과목</th>' + targets.map(function (t) {
      var uni = t.uni || global.Data.findUniversity(t.uniName);
      var uniName = uni ? uni.name : (t.uniName || '');
      var unitName = (t.unit && t.unit.unit) || t.unitName || '';
      return '<th class="mx-th"><b>' + esc(uniName) + '</b><span title="' + esc(uniName + ' ' + unitName) + '">' +
        esc(unitName) + '</span></th>';
    }).join('') + '</tr>';
    var body = rows.map(function (row) {
      var tags = [];
      if (row.allCore) tags.push('<span class="mini-tag">공통 핵심</span>');
      if (row.allReq && !row.allCore) tags.push('<span class="mini-tag">공통 권장</span>');
      if (row.needCount === 1 && row.unmet === 1) tags.push('<span class="mini-tag man">단일 요구 · 미개설</span>');
      return '<tr><td class="mx-first"><b>' + esc(row.label) + '</b>' +
        (tags.length ? '<div class="mini-tags">' + tags.join('') + '</div>' : '') + '</td>' +
        targets.map(function (t, ti) { return mxCell(row, ti); }).join('') + '</tr>';
    }).join('');
    return '<div class="table-wrap mx-wrap"><table class="subj matrix"><thead>' + head + '</thead><tbody>' + body + '</tbody></table></div>' +
      '<p class="legend"><span class="mx-dot st-open" aria-hidden="true">●</span> 개설 · <span class="mx-dot st-cond" aria-hidden="true">◐</span> 택1 조건부 · <span class="mx-dot st-none" aria-hidden="true">○</span> 미개설 · – 요구하지 않음</p>';
  }

  function renderCompareBody(school, targets) {
    var cmp = global.Compare.build(school, targets);
    var sm = cmp.summary;
    var targetRows = cmp.targets.map(function (t, i) {
      return '<tr><td><span class="cmp-no">' + (i + 1) + '</span> <b>' + esc(t.uniName) + '</b><div class="muted small">' + esc(t.unitName) + '</div></td>' +
        '<td>' + t.coreSum.met + '<small class="muted"> / ' + t.coreSum.total + '</small></td>' +
        '<td>' + t.recSum.met + '<small class="muted"> / ' + t.recSum.total + '</small></td>' +
        '<td>' + t.totalSum.none + '</td>' +
        '<td class="pct">' + t.pct + '%' + meter(t.totalSum) + '</td></tr>';
    }).join('');

    var conditions = cmp.targets.filter(function (t) {
      return (t.conditions.core && t.conditions.core !== '-') || (t.conditions.recommended && t.conditions.recommended !== '-') ||
        (t.conditions.note && t.conditions.note !== '-');
    }).map(function (t) {
      return '<tr><td><b>' + esc(t.uniName) + '</b><div class="muted small">' + esc(t.unitName) + '</div></td>' +
        '<td>' + esc(t.conditions.core || '–') + '</td>' +
        '<td>' + esc(t.conditions.recommended || '–') + '</td>' +
        '<td>' + esc(t.conditions.note || '–') + '</td></tr>';
    }).join('');

    var mergedNote = cmp.targets.some(function (t) { return t.answerMerged; })
      ? '<div class="info-box">자료집이 핵심·권장을 나누지 않고 <b>“반영과목” 한 칸</b>으로 적은 모집단위가 있습니다. 그 모집단위의 과목은 핵심 목록으로 계산했습니다.</div>' : '';

    return printDoc(printHeadLine(school, targets, 'school'), reportHead(school, targets, 'school') +
      '<div class="res-head">' +
        '<div><div class="res-title">' + esc(school.name) + ' ' + statusBadge(school.dataStatus) + '</div>' +
        '<div class="res-sub">' + esc(school.subkind) + ' · ' + esc(school.address) + '</div></div>' +
        '<div class="res-unit">희망 모집단위 ' + targets.length + '곳 비교</div>' +
      '</div>' +
      '<p class="notice-line"><b>과목 기준</b>으로만 계산했습니다 · 모집단위별 이수 조건은 아래 <a href="#condBlock">조건 표</a>에 따로 적었습니다. ' +
        '<span class="muted">편성 ≠ 개설, 권장과목은 필수 이수 조건이 아닙니다.</span></p>' +
      schoolSrcRow(school) +
      (school.dataStatus === 'needs_manual'
        ? '<div class="warn-box"><b>이 학교는 공시 편제표 자동 인식이 되지 않았습니다.</b> ' + esc(school.reason || '') +
          '<div class="warn-act">' + schoolInfoButtons(school) + '</div></div>' : '') +
      (school.dataStatus === 'partial'
        ? '<div class="warn-box"><b>부분 확인</b> — ' + esc(school.reason || '') +
          '<div class="warn-act">' + schoolInfoButtons(school) + '</div></div>' : '') +
      '<div class="score-wrap">' +
        '<div class="score"><div class="k">공통 핵심 확보 ' + termBtn('공통 핵심') + '</div>' +
          (sm.commonCoreTotal
            ? '<div class="v">' + sm.commonCoreMet + '<small> / ' + sm.commonCoreTotal + '</small></div>' + meter({ met: sm.commonCoreMet, total: sm.commonCoreTotal })
            : '<div class="v">–</div><div class="hint">모든 곳이 함께 핵심으로 제시한 과목 없음</div>') + '</div>' +
        '<div class="score"><div class="k">공통 미개설 ' + termBtn('공통 미개설') + '</div>' +
          '<div class="v">' + sm.missing + '<small> 개</small></div>' +
          '<div class="hint">보완 경로를 먼저 확보할 대상</div></div>' +
        '<div class="score"><div class="k">공통 권장 확보 ' + termBtn('권장과목') + '</div>' +
          (sm.commonRecTotal
            ? '<div class="v">' + sm.commonRecMet + '<small> / ' + sm.commonRecTotal + '</small></div>' + meter({ met: sm.commonRecMet, total: sm.commonRecTotal })
            : '<div class="v">–</div><div class="hint">공통 권장 과목 없음</div>') + '</div>' +
      '</div>' +
      '<h3 class="card-h">지원처별 충족률</h3>' +
      '<div class="table-wrap"><table class="subj compact"><thead><tr><th>희망 모집단위</th><th>핵심 충족</th><th>권장 충족</th><th>미개설</th><th>충족률</th></tr></thead><tbody>' +
        targetRows + '</tbody></table></div>' +
      mergedNote +
      '<h3 class="card-h">공통 핵심 과목 <span class="cnt">' + sm.commonCoreTotal + '과목</span> ' + termBtn('공통 핵심') + '</h3>' +
      (cmp.commonCore.length ? matrixTable(school, cmp.commonCore, targets)
        : '<p class="hint">모든 모집단위가 함께 핵심으로 제시한 과목이 없습니다. 아래 공통 권장·부분 요구를 보세요.</p>') +
      '<h3 class="card-h">공통 권장 과목 <span class="cnt">' + sm.commonRecTotal + '과목</span></h3>' +
      (cmp.commonRec.length ? matrixTable(school, cmp.commonRec, targets)
        : '<p class="hint">모든 모집단위가 함께 권장한 과목이 없습니다.</p>') +
      '<details class="fold"' + (cmp.partial.length ? '' : ' hidden') + '><summary>부분 요구 과목 ' + sm.partialCount + '개 — 일부 지원처만 요구</summary>' +
        (cmp.partial.length ? matrixTable(school, cmp.partial, targets) : '') + '</details>' +
      '<details class="fold"><summary>단일 요구 · 미개설 과목 ' + sm.singleMissingCount + '개 — 그 지원처를 포기할지 판단할 지점</summary>' +
        (cmp.singleMissing.length ? matrixTable(school, cmp.singleMissing, targets)
          : '<p class="hint">한 곳만 요구하면서 미개설인 과목은 없습니다.</p>') + '</details>' +
      supplementBlock(cmp.commonMissing.map(function (r) { return r.label; }), school) +
      (conditions ? '<h3 class="card-h" id="condBlock">모집단위별 이수 조건 <span class="muted small">(과목 표와 별도)</span></h3>' +
        '<div class="table-wrap"><table class="subj compact"><thead><tr><th>모집단위</th><th>핵심 조건 원문</th><th>권장 조건 원문</th><th>비고</th></tr></thead><tbody>' +
        conditions + '</tbody></table></div>' : '') +
      '<h3 class="card-h">학년별 모수 · 1등급 예상</h3>' + studentsBlock(school) +
      subjectsBlock(school) +
      renderFoot({ copy: true }) +
      '<p class="src">출처: ' + (school.sourceFile ? '학교알리미 공시 2-가 「' + esc(school.sourceFile) + '」 · ' : '') +
        (school.cohortYear ? esc(school.cohortYear) + '학년도 입학생 편제 기준 · ' : '') +
        '대교협 2028 자료집 및 대학 입학처 원문 · 학교알리미 원문 ' + esc(schoolInfoUrl(school)) +
        '<br>편성 ≠ 개설: 편제표에 있어도 수강 인원·교사 확보에 따라 폐강될 수 있습니다. 대학의 권장과목은 필수 이수 조건이 아닙니다.</p>');
  }

  /* ---------- 결과: 역방향(E2) ---------- */
  UI.renderReverse = function () {
    var body = document.getElementById('resultBody');
    var empty = document.getElementById('resultEmpty');
    var st = UI.state.reverse || {};
    var targets = resolvedTargets();
    if (!targets.length) {
      body.innerHTML = '<div class="empty"><div class="empty-icon">◇</div>' +
        '<p><b>희망 모집단위를 먼저 담아 주세요.</b><br>왼쪽 ‘대학 · 모집단위’에서 대학과 모집단위를 고르고 <b>＋ 비교에 추가</b>를 누르면,<br>' +
        '이 지역 학교를 충족 수 순으로 보여 줍니다.</p></div>';
      body.hidden = false;
      empty.hidden = true;
      return;
    }
    var res = global.Compare.rank(st.schools || [], targets, { includeManual: !!st.manual });
    var limit = st.limit || 50;
    var shown = res.ranked.slice(0, limit);

    function card(item, i) {
      var sc = item.school;
      var miss = item.score.commonMissing.length ? item.score.commonMissing : item.score.missing;
      var missHtml = miss.slice(0, 3).map(function (m) { return '<span class="miss-tag">' + esc(m) + '</span>'; }).join('');
      return '<li class="rev-card">' +
        (i == null ? '' : '<span class="rev-rank" aria-hidden="true">' + i + '</span>') +
        '<div class="rev-main">' +
          '<div class="rev-nm">' + esc(sc.name) + ' ' + statusBadge(sc.dataStatus) + '</div>' +
          '<div class="rev-sub">' + esc(sc.area) + ' ' + esc(sc.district) + ' · ' + esc(sc.subkind || sc.kind) +
            ' · 편제 과목 ' + item.score.subjects + '개</div>' +
          '<div class="rev-nums"><b>핵심 ' + item.score.coreMet + '/' + item.score.coreTotal + '</b>' +
            ' · 권장 ' + item.score.recMet + '/' + item.score.recTotal + '</div>' +
          (miss.length ? '<div class="rev-miss"><span class="muted">미개설</span> ' + missHtml +
            (miss.length > 3 ? ' <span class="muted">외 ' + (miss.length - 3) + '</span>' : '') + '</div>' : '') +
        '</div>' +
        '<div class="rev-act">' + schoolInfoButtons(sc, true) +
          '<button class="btn btn-primary btn-sm" type="button" data-pick-school="' + esc(sc.id) + '">이 학교로 보기</button>' +
        '</div></li>';
    }

    body.innerHTML =
      '<div class="res-head"><div><div class="res-title">대학·학과 → 고교 찾기</div>' +
        '<div class="res-sub">핵심 충족 수 → 권장 충족 수 → 공시 신뢰도(공시 확인 &gt; 부분 확인) → 학교명 순</div></div>' +
        '<div class="res-unit">' + targets.length + '개 모집단위 기준</div></div>' +
      '<p class="notice-line"><b>개설 충족은 입시 결과와 무관합니다.</b> 이 화면은 판정·순위 경쟁을 위한 것이 아니라, ' +
        '어느 학교가 요구 과목을 열어 두었는지 사실만 보여 줍니다. <span class="muted">정렬 기준은 위 문장 그대로입니다.</span></p>' +
      '<p class="hint">대상 학교 ' + res.total + '개교 · 표시 ' + shown.length + '개교' +
        (res.manualCount ? ' · 직접 확인 필요 ' + res.manualCount + '개교는 순위와 분리했습니다' : '') + '</p>' +
      (shown.length ? '<ol class="rev-list">' + shown.map(function (item, i) { return card(item, i + 1); }).join('') + '</ol>'
        : '<div class="empty"><div class="empty-icon">◇</div><p>조건에 맞는 학교가 없습니다. 지역·유형 필터를 넓혀 보세요.</p></div>') +
      (res.ranked.length > shown.length
        ? '<div class="btn-row"><button class="btn btn-line btn-sm" type="button" data-rev-more="' + (limit + 50) + '">더 보기 (+50)</button></div>' : '') +
      (res.manual.length
        ? '<details class="fold man-fold"><summary>직접 확인 필요 ' + res.manualCount + '개교 — 편제표 자동 인식 실패로 순위에서 제외</summary>' +
          '<p class="hint">이 학교들은 공시 자료를 자동으로 읽지 못해 과목이 비어 있습니다. 순위에 넣으면 실제와 다른 결과가 되므로 분리해 두었습니다.</p>' +
          '<ol class="rev-list">' + res.manual.map(function (item) { return card(item, null); }).join('') + '</ol></details>'
        : (res.manualCount
          ? '<p class="hint print-hide">‘직접 확인 필요’ ' + res.manualCount + '개교는 위 정렬에서 제외했습니다. 위쪽 <b>직접 확인 필요 학교도 보기</b>를 켜면 따로 볼 수 있습니다.</p>'
          : '')) +
      '<div class="res-foot print-hide">' +
        '<button class="btn btn-line btn-sm" type="button" data-copy-link>결과 링크 복사</button>' +
        '<button class="btn btn-primary btn-sm" type="button" data-print>상담 리포트 인쇄/PDF</button>' +
      '</div>' +
      '<p class="src">출처: 학교알리미 정보공시 2026 · 대교협 2028 자료집 · 대학 입학처 원문. ' +
        '충족 수는 선택한 모집단위들이 제시한 과목을 이 학교 편제표와 대조한 개수입니다.</p>';
    body.hidden = false;
    empty.hidden = true;
    UI.state.result = null;
  };

  /* ---------- 요약 복사 ---------- */
  UI.summaryText = function () {
    var r = UI.state.result;
    var targets = resolvedTargets();
    if (!r && targets.length < 2) return '';
    var lines = [];
    var school = r ? r.school : (global.Data.bySchoolId[UI.state.schoolId] || null);
    if (!school) return '';
    if (targets.length > 1) {
      var cmp = global.Compare.build(school, targets);
      lines.push('[과목나침반] ' + school.name + ' × 희망 모집단위 ' + targets.length + '곳');
      cmp.targets.forEach(function (t, i) {
        lines.push(' ' + (i + 1) + '. ' + t.uniName + ' ' + t.unitName + ' — 핵심 ' + t.coreSum.met + '/' + t.coreSum.total +
          ', 권장 ' + t.recSum.met + '/' + t.recSum.total);
      });
      lines.push('· 공통 핵심 ' + cmp.summary.commonCoreMet + '/' + cmp.summary.commonCoreTotal + ' 확보, 공통 미개설 ' + cmp.summary.missing + '개');
      if (cmp.commonMissing.length) lines.push('· 공통 미개설: ' + cmp.commonMissing.map(function (x) { return x.label; }).join(', '));
      lines.push('※ 과목 기준 집계, 편성≠개설, 권장과목은 필수 이수 조건이 아닙니다.');
      return lines.join('\n');
    }
    var refs0 = targetRefs();
    var uni = global.Data.findUniversity(UI.state.uniName || (refs0[0] && refs0[0].uniName));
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
    global.Util.copy(text, '요약을 복사했습니다');
  };

  global.UI = UI;
})(window);
