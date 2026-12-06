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
    '개설 충족': '편제표에 개설(또는 택1 조건부 개설)된 과목 수입니다. 입시 결과·합격 가능성과는 무관합니다.',
    '택1 그룹': '같은 학기·같은 교과에서 1과목(또는 정해진 수)만 고르는 묶음입니다. 편제표에는 택1 표시만 있고 그룹 ID·필수 선택 수가 없어, 이 화면은 같은 학기·교과의 택1 표시 과목을 후보로 묶어 경고만 합니다.',
    '선수 과목': '심화 과목을 듣기 전에 먼저 이수하는 것이 권장되는 과목입니다(예: 미적분Ⅰ → 미적분Ⅱ). 필수 조건이 아니라 순서 권장입니다.',
    '추정 학점': '편제표에 과목별 학점이 없어 과목당 4학점을 가정해 곱한 값입니다. 학기 기준 8과목은 192학점 ÷ 6학기 ÷ 4학점에서 온 참고 기준입니다.',
    '공동교육과정': '소속 학교에 없는 과목을 여러 학교가 함께 개설해 학점으로 인정하는 교육과정입니다. 거점형·연합형, 온라인·오프라인으로 나뉩니다.',
    '온라인학교': '실시간 쌍방향 원격수업으로 선택 과목을 여는 학교입니다. 서울온라인학교·경기이음온학교·대구온라인학교 등 시·도마다 한 곳씩 있습니다.',
    '이수 조건': '대학이 모집단위별로 적어 둔 과목 이수 조건입니다. “과학 진로선택 3과목 이상”처럼 숫자로 적힌 조건은 이 학교 개설 과목(또는 수강 계획)으로 충족 여부를 계산하고, 서술형 조건은 추측하지 않고 원문과 함께 개별 확인으로 표시합니다.'
  };

  var UI = {
    state: {
      schoolId: null,
      mode: 'school',
      targets: [],
      result: null,
      plan: [],
      planTargets: [],
      matrix: { filter: 'all', sort: 'default' },
      view: 'result'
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
  /* Phase 4: 데이터 오류 제보 — GitHub Issues 양식으로 미리 채워 보낸다 */
  var ISSUE_BASE = 'https://github.com/kundeuk-cmyk/subject-compass-sample/issues/new';
  function reportUrl(school) {
    var title = '[데이터 오류] ' + (school.name || '') + (school.area ? ' (' + school.area + ' ' + school.district + ')' : '');
    var body = [
      '고등학교: ' + (school.name || ''),
      '지역: ' + (school.area || '') + ' ' + (school.district || ''),
      '학교 ID: ' + (school.id || ''),
      '공시 원문: ' + schoolInfoUrl(school),
      '확인 기준일: ' + (school.cohortYear ? school.cohortYear + '학년도 입학생' : (global.Data.meta.schools.generatedAt || '')),
      '',
      '무엇이 다른가요? (과목명·학기·학점·미개설 판정 등)',
      '',
      '근거(공시 첨부 파일명·쪽수):',
      ''
    ].join('\n');
    return ISSUE_BASE + '?labels=data-error&title=' + encodeURIComponent(title) + '&body=' + encodeURIComponent(body);
  }
  UI.reportUrl = reportUrl;

  function schoolInfoButtons(school, compact) {
    var sm = compact ? ' btn-sm' : '';
    return '<a class="btn btn-line' + sm + '" href="' + esc(schoolInfoUrl(school)) +
      '" target="_blank" rel="noopener noreferrer" title="새 창에서 학교알리미 학교 정보가 열립니다">' +
      '학교알리미 원문 ↗</a>' +
      '<button class="btn btn-ghost' + sm + '" type="button" data-copy="' + esc(copyPayload(school)) +
      '" title="학교명과 공시 항목명을 복사합니다">학교명 복사</button>' +
      '<a class="btn btn-ghost' + sm + '" href="' + esc(reportUrl(school)) +
      '" target="_blank" rel="noopener noreferrer" title="이 학교 데이터의 오류를 GitHub 이슈로 알립니다">오류 제보 ↗</a>';
  }
  UI.schoolInfoButtons = schoolInfoButtons;

  /* 모든 학교에 원문 링크를 둔다(P3 출처 상시 노출) */
  function schoolSrcRow(school) {
    return '<div class="school-src print-hide">' +
      '<span class="muted">공시 원문 · ' + esc(school.sourceFile || '학교알리미 2-가 항목') + '</span>' +
      '<span class="ss-btns">' + schoolInfoButtons(school) + '</span>' +
      '</div>';
  }

  /* ---------- 입학년도 선택기(2025·2026·2027 입학생) ---------- */
  function currentYear() {
    return (global.App && global.App.state && global.App.state.year) || '2025';
  }

  UI.yearPills = function (school) {
    var cur = currentYear();
    var counts = (global.Data.meta.schools || {}).cohortCount || {};
    var C = global.Cohort;
    return (C ? C.YEARS : ['2025', '2026', '2027']).map(function (y) {
      var has = school ? (C ? C.has(school, y) : true) : !!counts[y];
      var cls = 'pill year-pill' + (cur === y ? ' is-on' : '') + (has ? '' : ' is-na');
      var tail = school ? '' : (counts[y] ? ' <small>' + counts[y] + '</small>' : '');
      return '<button class="' + cls + '" data-year="' + y + '" type="button" aria-pressed="' +
        (cur === y) + '" title="' + y + '학년도 입학생 편제표' + (has ? '' : ' — 확인된 편제표 없음') + '">' +
        y + '학년도' + tail + '</button>';
    }).join('');
  };

  UI.renderYearBar = function () {
    var row = document.getElementById('yearRow');
    if (!row) return;
    var school = (global.App && global.App.currentSchool) ? global.App.currentSchool() : null;
    row.innerHTML = UI.yearPills(school);
    var note = document.getElementById('yearNote');
    if (note) {
      try {
        note.innerHTML = school ? (yearNotice(school) + curriculumNote(school)) : '';
      } catch (e) {
        note.innerHTML = '';
      }
    }
    var hint = document.getElementById('yearHint');
    if (!hint) return;
    if (!school) {
      var c = (global.Data.meta.schools || {}).cohortCount || {};
      hint.textContent = '연도별 편제 확인 학교 — 2025학년도 ' + (c['2025'] || 0) + '교 · 2026학년도 ' +
        (c['2026'] || 0) + '교 · 2027학년도 ' + (c['2027'] || 0) + '교';
    } else if (school.yearPending) {
      hint.textContent = '선택한 연도의 편제를 불러오는 중입니다…';
    } else if (school.yearUnknown) {
      hint.textContent = '공시 표제에서 입학년도를 확인하지 못한 학교입니다';
    } else if (school.yearFallback) {
      hint.textContent = currentYear() + '학년도 편제표가 없어 ' + school.yearShown + '학년도로 대체 조회 중';
    } else {
      hint.textContent = school.cohortYear ? school.cohortYear + '학년도 입학생 편제 기준' : '입학년도를 선택하세요';
    }
  };

  function yearTag(school) {
    if (school.yearPending) return '<span class="src-tag is-warn">불러오는 중</span>';
    if (school.yearUnknown) return '<span class="src-tag is-warn">입학년도 미확인</span>';
    if (school.yearFallback) return '<span class="src-tag is-warn">' + esc(school.yearShown || '') + '학년도 기준(대체)</span>';
    if (school.cohortYear) return '<span class="src-tag">' + esc(school.cohortYear) + '학년도 입학생</span>';
    return '<span class="src-tag is-warn">입학년도 미확인</span>';
  }

  /* 2015 개정 교육과정 적용 대상(2024학년도 입학생)은 화면에서 한 줄로 알린다 */
  function curriculumNote(school) {
    if (!school || !school.cohortYear) return '';
    if (String(school.cohortYear) !== '2024') return '';
    return '<div class="hint year-cur">2024학년도 입학생은 2015 개정 교육과정 편제입니다(2028 대입 대상 아님).</div>';
  }

  function yearHeader(school) {
    if (!school) return '';
    if (school._uploaded) {
      return '<div class="year-line"><span>입학년도</span>' + yearTag(school) +
        '<span class="muted">PDF에서 읽은 편제표 기준입니다</span></div>';
    }
    return '<div class="year-line"><span>입학년도</span><div class="filter-row">' + UI.yearPills(school) + '</div>' +
      yearTag(school) + '</div>' + curriculumNote(school);
  }

  /* 연도에 따른 안내 — 미공시·미확인·불러오는 중 */
  function yearNotice(school) {
    if (!school || school._uploaded) return '';
    var C = global.Cohort;
    if (school.yearPending) {
      return '<div class="info-box">선택한 입학년도의 편제표를 불러오는 중입니다. 잠시만 기다려 주세요…</div>';
    }
    if (school.yearUnknown) {
      return '<div class="info-box"><b>입학년도 미확인</b> — 공시 첨부의 편제표에서 입학년도 표제를 확인하지 못했습니다. ' +
        '학교가 공시한 편제 내용을 그대로 보여 드리며, 특정 입학년도의 편제라고 단정하지 않습니다.' +
        (C && C.yearsOf(school).length ? ' 아래에서 확인된 연도를 고를 수 있습니다.' : '') + '</div>';
    }
    if (school.yearFallback) {
      var req = currentYear();
      var seen = !!school.yearSeen;
      var all = (school.cohortYears || []).slice();
      if (!all.length) all = (global.Cohort ? global.Cohort.yearsOf(school) : []);
      var alts = all.filter(function (y) { return y !== school.yearShown; });
      return '<div class="warn-box year-miss"><b>' + req + '학년도 입학생 편제표 ' +
        (seen ? '는 공시 첨부에서 읽지 못했습니다' : '미공시') + '</b> — 확인된 <b>' + esc(school.yearShown) +
        '학년도 입학생</b> 편제표 기준으로 대체 조회하고 있습니다. ' +
        '<span class="muted">(확인된 연도: ' + esc(all.join('·') || school.yearShown) + ')</span>' +
        '<div class="ym-act"><button class="btn btn-line" type="button" data-year-fallback="' + esc(school.yearShown) + '">' +
        esc(school.yearShown) + '학년도로 보기</button>' + (alts.length ? '<span class="hint">다른 확인 연도: ' +
        alts.map(function (y) { return '<button class="btn btn-ghost" type="button" data-year="' + esc(y) + '">' + esc(y) + '학년도</button>'; }).join(' ') + '</span>' : '') +
        '</div></div>';
    }
    return '';
  }
  UI.yearHeader = yearHeader;

  /* ---------- 필터 ---------- */
  /* ① 시·도 — 전국 16개 조회 지역(광주·전남은 2026년 행정통합으로 한 지역) */
  UI.renderAreas = function () {
    var row = document.getElementById('areaRow');
    if (!row) return;
    var cur = global.Data.detail.area;
    var html = ['<button class="pill' + (cur === 'all' ? ' is-on' : '') + '" data-area="all" type="button">전국 <span class="muted">' +
      global.Data.schools.length + '</span></button>'];
    global.Data.areas().forEach(function (a) {
      html.push('<button class="pill' + (cur === a.key ? ' is-on' : '') + '" data-area="' + esc(a.key) +
        '" type="button">' + esc(a.key) + ' <span class="muted">' + a.count + '</span></button>');
    });
    row.innerHTML = html.join('');
  };

  UI.renderDistricts = function () {
    var row = document.getElementById('districtRow');
    var hint = document.getElementById('districtHint');
    var area = global.Data.detail.area;
    if (area === 'all') {
      row.innerHTML = '<span class="muted drill-empty">시·도를 먼저 선택하면 시군구 목록이 나옵니다</span>';
      if (hint) hint.textContent = '(시·도를 먼저 고르세요)';
      return;
    }
    if (hint) hint.textContent = '';
    var list = global.Data.districts(area);
    var html = ['<button class="pill' + (global.Data.detail.district === 'all' ? ' is-on' : '') + '" data-district="all" type="button">' +
      esc(area) + ' 전체</button>'];
    list.forEach(function (d) {
      html.push('<button class="pill' + (global.Data.detail.district === d.key ? ' is-on' : '') +
        '" data-district="' + esc(d.key) + '" type="button">' + esc(d.key) + ' <span class="muted">' + d.count + '</span></button>');
    });
    row.innerHTML = html.join('');
  };

  var LIST_PAGE = 60;
  UI.listLimit = LIST_PAGE;

  /* 여러 입학년도 편제를 함께 가진 학교는 목록에서 표시한다(2개년 이상) */
  function yearCountBadge(s) {
    var m = s.ym;
    if (typeof m !== 'number') return '';
    var n = 0;
    for (var i = 0; i < 7; i++) if (m & (1 << i)) n++;
    if (n < 2) return '';
    return '<span class="src-tag" title="입학년도별 편제를 ' + n + '개년 확인했습니다">' + n + '개년</span>';
  }

  UI.renderSchoolList = function (opts) {
    var list = document.getElementById('schoolList');
    var rows = global.Data.schoolsFiltered();
    if (!(opts && opts.keep)) UI.listLimit = LIST_PAGE;
    /* 지금 고른 학교(공유 URL·복원)가 첫 묶음 밖에 있으면 그때까지 펼친다 */
    var selIdx = -1;
    for (var i = 0; i < rows.length; i++) { if (rows[i].id === UI.state.schoolId) { selIdx = i; break; } }
    if (selIdx >= UI.listLimit) UI.listLimit = Math.ceil((selIdx + 1) / LIST_PAGE) * LIST_PAGE;
    var shown = rows.slice(0, UI.listLimit);
    document.getElementById('listCount').textContent = rows.length + '개 학교' +
      (rows.length !== global.Data.schools.length ? ' / 전체 ' + global.Data.schools.length + '개' : '') +
      (rows.length > shown.length ? ' · ' + shown.length + '개 표시' : '');
    if (!rows.length) {
      list.innerHTML = '<li class="school-item"><span class="nm muted">조건에 맞는 학교가 없습니다</span></li>';
      return;
    }
    var html = shown.map(function (s) {
      var cls = 'school-item' + (UI.state.schoolId === s.id ? ' is-on' : '');
      return '<li class="' + cls + '" data-id="' + esc(s.id) + '" role="option" tabindex="0" aria-selected="' +
        (UI.state.schoolId === s.id) + '">' +
        '<span class="nm" title="' + esc(s.name + ' · ' + s.address) + '">' + esc(s.name) + '</span>' +
        yearCountBadge(s) +
        statusBadge(s.dataStatus) +
        '</li>';
    });
    if (rows.length > shown.length) {
      html.push('<li class="school-more print-hide"><button class="btn btn-line btn-sm" id="btnMoreSchools" type="button">' +
        '더 보기 (+' + Math.min(LIST_PAGE, rows.length - shown.length) + ' / 남은 ' + (rows.length - shown.length) + '개)</button></li>');
    }
    list.innerHTML = html.join('');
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

  /* ---------- B-05: 이수 조건 개수 판정 ---------- */
  function condChip(r) {
    var txt = global.Condition ? global.Condition.chipText(r) : '개별 확인';
    var cls = r.status === 'met' ? 'cc-ok' : r.status === 'short' ? 'cc-short' : 'cc-man';
    var mark = r.status === 'met' ? '✓' : r.status === 'short' ? '!' : '◐';
    return '<span class="cond-chip ' + cls + '">' +
      '<span class="cc-ic" aria-hidden="true">' + mark + '</span>' + esc(txt) + '</span>';
  }

  function condChips(list, max) {
    if (!list || !list.length) return '<span class="muted">–</span>';
    var shown = list.slice(0, max || 3);
    return shown.map(condChip).join(' ') +
      (list.length > shown.length ? ' <span class="muted">외 ' + (list.length - shown.length) + '</span>' : '');
  }

  function condBlock(r, basis) {
    var conds = r.conds || [];
    if (!conds.length || !global.Condition) return '';
    var sum = r.condSum || global.Condition.summary(conds);
    var rows = conds.map(function (x) {
      var c = x.cond || {};
      var names = (x.names && x.names.length)
        ? '<div class="cond-names"><span class="muted">' + (basis === 'plan' ? '계획에 담은 과목' : '이 학교 개설 과목') + '</span> ' +
          x.names.slice(0, 6).map(esc).join(', ') + (x.names.length > 6 ? ' 외 ' + (x.names.length - 6) + '과목' : '') + '</div>'
        : '';
      return '<li class="cond-row' + (x.status === 'short' ? ' is-short' : '') + '">' +
        '<div class="cond-top"><b>' + esc(c.label || '개별 확인') + '</b> ' + condChip(x) + '</div>' +
        (c.raw ? '<div class="cond-raw">원문: ' + esc(c.raw) + '</div>' : '') + names + '</li>';
    }).join('');
    return '<h3 class="card-h">이수 조건 개수 판정 ' + termBtn('이수 조건') +
      ' <span class="muted small">(' + (basis === 'plan' ? '수강 계획에 담은 과목 기준' : '이 학교 개설 과목 기준') + ')</span></h3>' +
      '<div class="cond-block">' +
      '<div class="cond-sum">숫자로 적힌 조건 <b>' + sum.total + '개</b> — 충족 <b class="ok">' + sum.met + '</b>' +
        ' · 부족 <b class="' + (sum.short ? 'short' : '') + '">' + sum.short + '</b>' +
        ((sum.manual + sum.credits) ? ' · 개별 확인 <b>' + (sum.manual + sum.credits) + '</b>' : '') + '</div>' +
      '<ul class="cond-list">' + rows + '</ul>' +
      '<p class="hint">숫자로 적힌 개수 조건만 자동 계산했습니다. 서술형·학점 기준·특정 과목 포함 조건은 추측하지 않고 원문과 함께 <b>개별 확인</b>으로 두었습니다. ' +
        '개수는 편제표의 개설 과목 기준이라 실제 수강 신청 결과와 다를 수 있으며, 합격·불합격과 무관합니다.</p></div>';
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
    if (!list.length) {
      /* 시도별 상세는 학교를 열 때 지연 로드한다 — 아직이면 로딩 안내만 둔다 */
      if (!school._detail && !school._uploaded) {
        return '<p class="hint subj-loading">편제 과목 목록을 불러오는 중입니다…</p>';
      }
      return '';
    }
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
      '<div class="rh-line"><b>데이터 기준</b> ' + (school.cohortYear ? esc(school.cohortYear + '학년도 입학생') : '입학년도 미확인') +
        ' 편제' + (school.yearFallback ? ' (요청 ' + esc(currentYear()) + '학년도 편제표 미공시 · 확인된 ' + esc(school.yearShown || '') + '학년도로 대체)' : '') +
        ' · 학교알리미 2026 공시 · 대교협 2028 자료집</div>' +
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
    if (global.Remediation && global.Remediation.data) {
      return '<h3 class="card-h">부족 과목과 보완 경로 <span class="muted small">(기관·신청 시기)</span></h3>' +
        global.Remediation.briefHtml(labels, school) +
        '<details class="fold rem-fold"><summary>기관별 신청 시기·경로 펼쳐 보기</summary>' +
        global.Remediation.cardsHtml(labels.slice(0, 4), school, { max: 4, perSubject: 2 }) + '</details>';
    }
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
      var school = (global.App && global.App.currentSchool) ? global.App.currentSchool() : (global.Data.bySchoolId[UI.state.schoolId] || null);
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
      yearHeader(s) +
      schoolSrcRow(s) +
      yearNotice(s) +
      warn +
      '<div class="score-wrap">' +
        '<div class="score"><div class="k">핵심과목 충족 ' + termBtn('핵심과목') + '</div><div class="v">' + r.coreSum.met + '<small> / ' + r.coreSum.total + '</small></div>' + meter(r.coreSum) + '</div>' +
        '<div class="score"><div class="k">권장과목 충족 ' + termBtn('권장과목') + '</div><div class="v">' + r.recSum.met + '<small> / ' + r.recSum.total + '</small></div>' + meter(r.recSum) + '</div>' +
        '<div class="score"><div class="k">미개설 과목 ' + termBtn('개설 충족') + '</div><div class="v">' + r.totalSum.none + '<small> 개</small></div>' +
          '<div class="hint">공동교육과정·온라인학교로 보완</div></div>' +
      '</div>' +
      condBlock(r, 'school') +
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
        (s.cohortYear ? esc(s.cohortYear) + '학년도 입학생 편제 기준 · ' : '입학년도 미확인 편제 기준 · ') +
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

  /* ---------- U5: 매트릭스 필터·정렬 ---------- */
  function sortRows(list) {
    var s = (UI.state.matrix || {}).sort || 'default';
    if (s === 'name') {
      return list.slice().sort(function (a, b) { return a.label.localeCompare(b.label, 'ko'); });
    }
    if (s === 'unmet') {
      return list.slice().sort(function (a, b) {
        return (b.unmet - a.unmet) || (b.needCount - a.needCount) || a.label.localeCompare(b.label, 'ko');
      });
    }
    if (s === 'need') {
      return list.slice().sort(function (a, b) {
        return (b.needCount - a.needCount) || (b.unmet - a.unmet) || a.label.localeCompare(b.label, 'ko');
      });
    }
    return list.slice();
  }

  function matrixRows(rows) {
    var f = (UI.state.matrix || {}).filter || 'all';
    var list = rows || [];
    if (f === 'missing') list = list.filter(function (r) { return r.unmet > 0; });
    else if (f === 'core') list = list.filter(function (r) { return r.allCore; });
    return sortRows(list);
  }
  UI.matrixRows = matrixRows;

  function matrixControls(total, shown) {
    var st = UI.state.matrix || { filter: 'all', sort: 'default' };
    var fbtn = [['all', '전체'], ['missing', '미개설만 보기'], ['core', '공통 핵심만 보기']].map(function (p) {
      return '<button class="pill' + (st.filter === p[0] ? ' is-on' : '') + '" type="button" data-mx-filter="' + p[0] +
        '" aria-pressed="' + (st.filter === p[0]) + '">' + p[1] + '</button>';
    }).join('');
    var sortOpt = [['default', '기본 (공통 미개설 → 공통 핵심 → 공통 권장)'], ['name', '과목명 가나다순'],
      ['unmet', '미개설 많은 순'], ['need', '요구 지원처 많은 순']].map(function (p) {
      return '<option value="' + p[0] + '"' + (st.sort === p[0] ? ' selected' : '') + '>' + esc(p[1]) + '</option>';
    }).join('');
    return '<div class="mx-controls print-hide">' +
      '<span class="mx-c-l">보기</span><div class="filter-row mx-filters" role="group" aria-label="비교 표 필터">' + fbtn + '</div>' +
      '<label class="mx-sort"><span>정렬</span><select id="mxSort" aria-label="비교 표 정렬">' + sortOpt + '</select></label>' +
      (shown !== total ? '<span class="hint">전체 ' + total + '과목 중 ' + shown + '과목 표시</span>' : '<span class="hint">' + total + '과목</span>') +
      '</div>';
  }
  UI.matrixControls = matrixControls;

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
    /* 열별 요약 행: 이 표 안에서 지원처가 요구한 과목 중 개설·택1로 확보되는 수 */
    var foot = '<tr class="mx-sum-row"><td class="mx-first"><span class="muted">열별 확보</span></td>' +
      targets.map(function (t, ti) {
        var need = 0, met = 0;
        rows.forEach(function (row) {
          if (!row.need[ti]) return;
          need++;
          if (row.status[ti] && row.status[ti].status !== 'none') met++;
        });
        return '<td class="mx-sum">' + (need ? met + '/' + need : '–') + '</td>';
      }).join('') + '</tr>';
    return '<div class="table-wrap mx-wrap"><table class="subj matrix"><caption class="sr">과목별 지원처 개설 여부 매트릭스</caption><thead>' + head + '</thead><tbody>' + body +
      '</tbody><tfoot>' + foot + '</tfoot></table></div>' +
      '<p class="legend"><span class="mx-dot st-open" aria-hidden="true">●</span> 개설 · <span class="mx-dot st-cond" aria-hidden="true">◐</span> 택1 조건부 · <span class="mx-dot st-none" aria-hidden="true">○</span> 미개설 · – 요구하지 않음 · 아래 행은 열별 확보 수</p>';
  }

  function renderCompareBody(school, targets) {
    var cmp = global.Compare.build(school, targets);
    var sm = cmp.summary;
    var coreRows = matrixRows(cmp.commonCore);
    var recRows = matrixRows(cmp.commonRec);
    var partRows = matrixRows(cmp.partial);
    var singleRows = matrixRows(cmp.singleMissing);
    var shownRows = coreRows.length + recRows.length + partRows.length + singleRows.length;
    var targetRows = cmp.targets.map(function (t, i) {
      return '<tr><td><span class="cmp-no">' + (i + 1) + '</span> <b>' + esc(t.uniName) + '</b><div class="muted small">' + esc(t.unitName) + '</div></td>' +
        '<td>' + t.coreSum.met + '<small class="muted"> / ' + t.coreSum.total + '</small></td>' +
        '<td>' + t.recSum.met + '<small class="muted"> / ' + t.recSum.total + '</small></td>' +
        '<td>' + t.totalSum.none + '</td>' +
        '<td class="pct">' + t.pct + '%' + meter(t.totalSum) + '</td></tr>';
    }).join('');

    var conditions = cmp.targets.filter(function (t) {
      return (t.conditions.core && t.conditions.core !== '-') || (t.conditions.recommended && t.conditions.recommended !== '-') ||
        (t.conditions.note && t.conditions.note !== '-') || (t.conds && t.conds.length);
    }).map(function (t) {
      return '<tr><td><b>' + esc(t.uniName) + '</b><div class="muted small">' + esc(t.unitName) + '</div>' +
        (t.conds && t.conds.length ? '<div class="cmp-cond"><span class="muted small">과목 개수</span> ' + condChips(t.conds) + '</div>' : '') +
        '</td>' +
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
      yearHeader(school) +
      schoolSrcRow(school) +
      yearNotice(school) +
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
      matrixControls(cmp.rows.length, shownRows) +
      (coreRows.length ? matrixTable(school, coreRows, targets)
        : '<p class="hint">' + (cmp.commonCore.length ? '필터에 맞는 과목이 없습니다.' : '모든 모집단위가 함께 핵심으로 제시한 과목이 없습니다. 아래 공통 권장·부분 요구를 보세요.') + '</p>') +
      '<h3 class="card-h">공통 권장 과목 <span class="cnt">' + sm.commonRecTotal + '과목</span></h3>' +
      (recRows.length ? matrixTable(school, recRows, targets)
        : '<p class="hint">' + (cmp.commonRec.length ? '필터에 맞는 과목이 없습니다.' : '모든 모집단위가 함께 권장한 과목이 없습니다.') + '</p>') +
      '<details class="fold"' + (cmp.partial.length ? '' : ' hidden') + '><summary>부분 요구 과목 ' + sm.partialCount + '개 — 일부 지원처만 요구</summary>' +
        (partRows.length ? matrixTable(school, partRows, targets) : '<p class="hint">필터에 맞는 과목이 없습니다.</p>') + '</details>' +
      '<details class="fold"><summary>단일 요구 · 미개설 과목 ' + sm.singleMissingCount + '개 — 그 지원처를 포기할지 판단할 지점</summary>' +
        (singleRows.length ? matrixTable(school, singleRows, targets)
          : '<p class="hint">' + (cmp.singleMissing.length ? '필터에 맞는 과목이 없습니다.' : '한 곳만 요구하면서 미개설인 과목은 없습니다.') + '</p>') + '</details>' +
      supplementBlock(cmp.commonMissing.map(function (r) { return r.label; }), school) +
      (conditions ? '<h3 class="card-h" id="condBlock">모집단위별 이수 조건 <span class="muted small">(과목 표와 별도)</span> ' + termBtn('이수 조건') + '</h3>' +
        '<p class="hint">모집단위 아래 ‘과목 개수’는 이 학교 <b>개설 과목 기준</b>의 자동 판정입니다. 서술형 조건은 개별 확인으로 두고 원문을 함께 적었습니다.</p>' +
        '<div class="table-wrap"><table class="subj compact condtbl"><thead><tr><th>모집단위 · 과목 개수</th><th>핵심 조건 원문</th><th>권장 조건 원문</th><th>비고</th></tr></thead><tbody>' +
        conditions + '</tbody></table></div>' : '') +
      '<h3 class="card-h">학년별 모수 · 1등급 예상</h3>' + studentsBlock(school) +
      subjectsBlock(school) +
      renderFoot({ ai: true, copy: true }) +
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

  /* ---------- S1: 수강 계획 시뮬레이터 ---------- */
  function planSchool() {
    if (global.App && global.App.currentSchool) return global.App.currentSchool();
    return global.Data.bySchoolId[UI.state.schoolId] || null;
  }

  function termSubjects(school, term) {
    var out = [];
    (school.subjects || []).forEach(function (x, i) {
      if ((x.terms || []).indexOf(term) !== -1) out.push({ idx: i, x: x });
    });
    out.sort(function (a, b) {
      var g = String(a.x.gua || '').localeCompare(String(b.x.gua || ''), 'ko');
      if (g) return g;
      return String(a.x.name).localeCompare(String(b.x.name), 'ko');
    });
    return out;
  }

  function planChip(o, chosen) {
    var x = o.x;
    var on = chosen.indexOf(o.idx) !== -1;
    return '<label class="pl-subj' + (on ? ' is-on' : '') + '">' +
      '<input type="checkbox" data-plan-idx="' + o.idx + '"' + (on ? ' checked' : '') + '>' +
      '<span class="pl-nm">' + esc(x.name) + '</span>' +
      (x.conditional ? '<span class="mini-tag">택1</span>' : '') +
      '</label>';
  }

  function guaGroups(list, chosen) {
    var groups = {}, order = [];
    list.forEach(function (o) {
      var g = o.x.gua || '기타';
      if (!groups[g]) { groups[g] = []; order.push(g); }
      groups[g].push(o);
    });
    return order.map(function (g) {
      return '<div class="pl-gua-block"><b class="pl-gua">' + esc(g) + '</b><div class="pl-chips">' +
        groups[g].map(function (o) { return planChip(o, chosen); }).join('') + '</div></div>';
    }).join('');
  }

  function planWarningsHtml(sim) {
    var w = sim.warnings;
    var items = [];
    w.dup.forEach(function (d) {
      items.push('<li class="pw pw-dup"><b>택1 그룹 중복 후보</b> — ' + esc(d.termLabel) + ' ' + esc(d.gua) + ': ' +
        d.names.map(esc).join(' · ') +
        '<div class="pw-note">' + (d.group
          ? '편제표에서 읽은 같은 택1 그룹(' + esc(d.group) + ')의 과목을 2개 골랐습니다. 실제로 둘 다 이수할 수 없으니 하나로 줄이세요.'
          : '이 학교 편제표에는 그룹 ID가 없어, 같은 학기·같은 교과의 <b>택1 표시 과목을 후보로</b> 묶었습니다. 실제로 같은 그룹이면 둘 다 이수할 수 없으니 교육과정 담당 교사에게 확인하세요.') +
        '</div></li>');
    });
    w.order.forEach(function (o) {
      items.push('<li class="pw pw-order"><b>선수 과목 권장 순서</b> — ' + esc(o.name) + '(' + esc(o.termLabel) + ')는 ' +
        esc(o.preName) + '(' + esc(o.preTermLabel) + ')보다 뒤에 두는 것이 권장됩니다. 필수 조건은 아닙니다.</li>');
    });
    w.load.forEach(function (l) {
      items.push('<li class="pw pw-load ' + (l.kind === 'over' ? 'is-over' : 'is-low') + '">' +
        '<b>' + (l.kind === 'over' ? '학기 부담 과다' : '학기 이수 과목 적음') + '</b> — ' + esc(l.text) + '</li>');
    });
    if (!items.length) {
      return '<div class="plan-warn is-clear"><b>확인할 점</b><p>지금 계획에서 확인된 택1 중복·선수 순서·학기 부담 경고가 없습니다.</p></div>';
    }
    return '<div class="plan-warn"><b>확인할 점 ' + items.length + '건</b><ul class="pw-list">' + items.join('') + '</ul>' +
      '<p class="pw-note">경고는 선택을 막지 않습니다. 판단은 교육과정 담당 교사·진로 상담과 함께 하세요.</p></div>';
  }

  function coverageHtml(sim, targets) {
    if (!targets.length) {
      return '<div class="info-box">② 단계에서 희망 모집단위를 담으면, 이 계획으로 <b>핵심·권장과목을 얼마나 확보하는지</b> 계산해 보여 줍니다.' +
        ' <button class="btn btn-line btn-sm" type="button" data-wstep-go="2">대학·모집단위 고르기</button></div>';
    }
    var rows = sim.coverage.map(function (c) {
      var addable = c.coreSum.addable + c.recSum.addable;
      var path = c.coreSum.path + c.recSum.path;
      return '<tr><td><b>' + esc(c.uniName) + '</b><div class="muted small">' + esc(c.unitName) + '</div></td>' +
        '<td>' + c.coreSum.met + '<small class="muted"> / ' + c.coreSum.total + '</small></td>' +
        '<td>' + c.recSum.met + '<small class="muted"> / ' + c.recSum.total + '</small></td>' +
        '<td>' + ((c.condSum && (c.condSum.met + c.condSum.short))
          ? '<span class="cond-mini' + (c.condSum.short ? ' is-short' : ' is-ok') + '">' +
            c.condSum.met + '/' + (c.condSum.met + c.condSum.short) + ' 조건 충족</span>' +
            (c.condSum.manual + c.condSum.credits ? '<div class="muted small">개별 확인 ' + (c.condSum.manual + c.condSum.credits) + '</div>' : '')
          : '<span class="muted">–</span>') + '</td>' +
        '<td>' + addable + '</td><td>' + path + '</td></tr>';
    }).join('');

    var detail = sim.coverage.map(function (c) {
      function badges(list) {
        return list.map(function (x) {
          var cls = x.state === 'met' ? 'st st-open' : x.state === 'addable' ? 'st st-cond' : 'st st-none';
          var lb = x.state === 'met' ? '계획에 있음' : x.state === 'addable' ? '추가 가능' : '보완 필요';
          return '<span class="' + cls + '" title="' + esc(x.label) + ' · ' + esc(lb) + '">' +
            esc(x.label) + ' · ' + lb + '</span>';
        }).join(' ');
      }
      return '<details class="fold"><summary>' + esc(c.uniName) + ' ' + esc(c.unitName) +
        ' <span class="muted small">핵심 ' + c.coreSum.met + '/' + c.coreSum.total + ' · 권장 ' + c.recSum.met + '/' + c.recSum.total + '</span></summary>' +
        (c.conds && c.conds.length
          ? '<div class="cov-line cov-cond"><b>이수 조건</b> ' + c.conds.map(function (x) {
              return '<span class="cov-cond-item">' + esc(x.cond ? x.cond.label : '') + ' ' + condChip(x) + '</span>';
            }).join(' ') + '</div>'
          : '') +
        (c.core.length ? '<div class="cov-line"><b>핵심</b> ' + badges(c.core) + '</div>' : '') +
        (c.rec.length ? '<div class="cov-line"><b>권장</b> ' + badges(c.rec) + '</div>' : '') +
        '</details>';
    }).join('');

    return '<h3 class="card-h">희망 모집단위 대비 확보 시뮬레이션</h3>' +
      '<div class="table-wrap"><table class="subj compact plan-cov"><thead><tr><th>희망 모집단위</th><th>핵심 확보</th><th>권장 확보</th>' +
      '<th>이수 조건</th><th>추가하면 확보</th><th>보완 경로 필요</th></tr></thead><tbody>' + rows + '</tbody></table></div>' +
      '<p class="hint">‘추가 가능’은 이 학교에 개설되어 있고 계획에만 없는 과목입니다. ‘보완 경로 필요’는 학교에 없어 공동교육과정·온라인학교로 확인할 과목입니다. ' +
        '‘이수 조건’(계획 기준)은 숫자로 적힌 조건을 <b>지금 계획에 담은 과목</b>으로 다시 계산한 값입니다(서술형은 개별 확인).</p>' +
      detail;
  }

  function planTopHtml(sim) {
    return '<div class="plan-stat"><span class="k">선택 과목</span><span class="v">' + sim.counts.subjects + '<small>과목</small></span></div>' +
      '<div class="plan-stat"><span class="k">추정 학점 ' + termBtn('추정 학점') + '</span><span class="v">' + sim.counts.credits + '<small>학점</small></span></div>' +
      '<div class="plan-stat"><span class="k">학기 사용</span><span class="v">' + sim.counts.termsUsed + '<small> / 6</small></span></div>' +
      '<div class="plan-stat"><span class="k">경고</span><span class="v">' + sim.counts.warnTotal + '<small>건</small></span></div>';
  }

  UI.renderPlan = function () {
    var box = document.getElementById('planCard');
    if (!box) return;
    var school = planSchool();
    var targets = UI.state.planTargets || [];
    if (!school) {
      box.innerHTML = '<div class="empty"><div class="empty-icon">◇</div><p>학교를 먼저 선택하면 수강 계획을 설계할 수 있습니다.</p>' +
        '<button class="btn btn-line btn-sm" type="button" data-wstep-go="1">학교 고르기</button></div>';
      return;
    }
    var sim = global.Sim.build(school, UI.state.plan || [], targets);
    var chosen = UI.state.plan || [];
    var firstOpen = -1;
    for (var fi = 0; fi < sim.terms.length && firstOpen === -1; fi++) {
      if (termSubjects(school, sim.terms[fi]).length) firstOpen = fi;
    }

    var termBlocks = sim.terms.map(function (t, i) {
      var list = termSubjects(school, t);
      var b = sim.byTerm[i];
      var cls = b.count === 0 ? ' is-empty' : b.over ? ' is-over' : b.low ? ' is-low' : '';
      return '<details class="pl-term' + cls + '" data-term="' + t + '"' + ((b.count || i === firstOpen) ? ' open' : '') + '>' +
        '<summary><b>' + esc(b.label) + '</b> <span class="pl-cnt">' + b.count + '과목 선택</span>' +
        ' <span class="muted small">추정 ' + b.credits + '학점 / 기준 ' + b.target + '과목</span>' +
        (list.length ? '' : ' <span class="muted small">개설 과목 미확인</span>') + '</summary>' +
        (list.length ? guaGroups(list, chosen) : '<p class="hint">이 학기의 개설 과목이 편제표에서 확인되지 않았습니다.</p>') +
        '</details>';
    }).join('');

    var orphan = '';
    if (sim.noTerm.length) {
      orphan = '<details class="pl-term is-unknown"><summary><b>학기 귀속 미확인</b> <span class="pl-cnt">' + sim.noTerm.length + '과목 선택</span></summary>' +
        '<p class="hint">편제표에서 학기 열을 복원하지 못한 과목입니다. 학년만 확인됩니다.</p>' +
        '<div class="pl-chips">' + sim.noTerm.map(function (s) {
          return planChip({ idx: s.idx, x: { name: s.name, gua: s.gua, conditional: s.conditional } }, chosen);
        }).join('') + '</div></details>';
    }

    var noTermsNote = sim.hasTerms ? '' :
      '<div class="warn-box"><b>이 학교는 학기 귀속이 확인되지 않았습니다.</b> 편제표에서 과목명만 읽혔기 때문에 학기별 배치는 할 수 없고, 학년 단위 목록으로만 계획을 세웁니다. 정확한 학기는 학교알리미 원문을 확인하세요.</div>';

    box.innerHTML =
      '<div class="res-head"><div><div class="res-title">수강 계획 설계 — ' + esc(school.name) + ' ' + statusBadge(school.dataStatus) + '</div>' +
      '<div class="res-sub">학기별 과목을 체크하면 희망 모집단위 권장과목 대비 확보 여부를 계산합니다.</div></div>' +
      '<div class="res-unit">' + (targets.length ? '희망 ' + targets.length + '곳 기준' : '희망 모집단위 미선택') + '</div></div>' +
      '<p class="notice-line"><b>요건 충족 여부만 계산합니다.</b> 당락 판정이 아니며, 편성 ≠ 개설입니다. ' +
      '<span class="muted">' + (sim.creditsSource && sim.creditsSource.known ? '편제표에서 확인된 과목별 학점을 우선 쓰고, 확인되지 않은 과목은 과목당 '
        + sim.assumptions.creditsPerSubject + '학점으로 추정했습니다.' : '편제표에서 과목별 학점을 확인하지 못해 과목당 '
        + sim.assumptions.creditsPerSubject + '학점을 가정했습니다.') + ' 학기 기준 ' + sim.assumptions.termTarget +
      '과목은 192학점÷6학기÷4학점 기준입니다.</span></p>' +
      noTermsNote +
      '<div class="plan-top" id="planTop">' + planTopHtml(sim) + '</div>' +
      '<div class="plan-actions print-hide">' +
        '<button class="btn btn-primary btn-sm" type="button" data-plan-autofill' + (targets.length ? '' : ' disabled') + '>희망 모집단위 요구 과목 자동 배치</button>' +
        '<button class="btn btn-line btn-sm" type="button" data-plan-clear>선택 모두 해제</button>' +
        '<button class="btn btn-line btn-sm" type="button" data-copy-link>계획 링크 복사</button>' +
        '<button class="btn btn-primary btn-sm" type="button" data-print>계획 인쇄/PDF</button>' +
      '</div>' +
      '<div id="planWarn">' + planWarningsHtml(sim) + '</div>' +
      '<div id="planCov">' + coverageHtml(sim, targets) + '</div>' +
      '<h3 class="card-h">학기별 과목 선택 ' + termBtn('택1 그룹') + '</h3>' +
      '<p class="hint print-hide">학기 카드를 눌러 펼치세요. 택1 표시는 편제표의 표기를 그대로 옮겼습니다.</p>' +
      '<div class="pl-terms" id="planTerms">' + termBlocks + orphan + '</div>' +
      '<p class="src">기준: ' + esc(school.name) + ' 편제표(' + (school.cohortYear ? esc(school.cohortYear) + '학년도 입학생' : '연도 미확인') + ') · ' +
      '학점·과목 수 기준은 참고 가정값입니다. 실제 학점 배당과 택1 그룹은 학교 교육과정 편성표 원문을 확인하세요.</p>';
  };

  /* 체크 한 건마다 전체를 다시 그리지 않고, 파생 영역만 갱신한다(포커스·펼침 유지). */
  UI.updatePlan = function () {
    var box = document.getElementById('planCard');
    var school = planSchool();
    if (!box || !school || box.hidden) return;
    var targets = UI.state.planTargets || [];
    var sim = global.Sim.build(school, UI.state.plan || [], targets);
    var top = document.getElementById('planTop');
    if (top) top.innerHTML = planTopHtml(sim);
    var warn = document.getElementById('planWarn');
    if (warn) warn.innerHTML = planWarningsHtml(sim);
    var cov = document.getElementById('planCov');
    if (cov) cov.innerHTML = coverageHtml(sim, targets);
    var terms = document.getElementById('planTerms');
    if (terms) {
      sim.terms.forEach(function (b) {
        var d = terms.querySelector('.pl-term[data-term="' + b.term + '"]');
        if (!d) return;
        d.classList.toggle('is-empty', b.count === 0);
        d.classList.toggle('is-over', !!b.over);
        d.classList.toggle('is-low', !!b.low);
        var cnt = d.querySelector('.pl-cnt');
        if (cnt) cnt.textContent = b.count + '과목 선택';
        var sm = d.querySelector('summary .muted');
        if (sm) sm.textContent = '추정 ' + b.credits + '학점 / 기준 ' + b.target + '과목';
      });
    }
    if (global.Wizard) global.Wizard.update();
  };

  /* ---------- S2: 보완 경로 탭 ---------- */
  UI.currentMissing = function () {
    var targets = resolvedTargets();
    var school = planSchool();
    if (!school) return [];
    if (targets.length > 1) {
      var cmp = global.Compare.build(school, targets);
      if (cmp.commonMissing.length) return cmp.commonMissing.map(function (r) { return r.label; });
    }
    var one = targets[0] || null;
    if (!one && UI.state.uniName && UI.state.unitKey !== null && UI.state.unitKey !== '') {
      var uni = global.Data.findUniversity(UI.state.uniName);
      var unit = uni && uni.units ? uni.units[Number(UI.state.unitKey)] : null;
      if (uni && unit) one = { uni: uni, unit: unit };
    }
    if (one) {
      var m = global.Match.match(school, one.unit);
      return m.core.concat(m.rec)
        .filter(function (x) { return x.status === 'none'; })
        .map(function (x) { return x.label; });
    }
    return [];
  };

  UI.renderPath = function () {
    var box = document.getElementById('pathCard');
    if (!box) return;
    var school = planSchool();
    if (!school) {
      box.innerHTML = '<div class="empty"><div class="empty-icon">◇</div><p>학교와 희망 모집단위를 고르면, 이 학교에 없는 과목의 실제 신청 경로를 보여 줍니다.</p></div>';
      return;
    }
    var miss = UI.currentMissing();
    if (!miss.length) {
      var sub = school.area === '경기' ? '경기' : school.area === '서울' ? '서울' : '전국';
      box.innerHTML = '<div class="res-head"><div><div class="res-title">보완 경로 — ' + esc(school.name) + '</div>' +
        '<div class="res-sub">' + esc(sub) + ' 기준 기관 안내</div></div></div>' +
        '<div class="info-box">지금 선택한 희망 모집단위에 <b>미개설 과목이 없습니다.</b> 다른 모집단위를 담으면 그 과목의 보완 경로가 여기에 나옵니다.</div>' +
        (global.Remediation
          ? global.Remediation.metaNote(school) + global.Remediation.institutionListHtml(school)
          : '<p class="hint">보완 경로 데이터를 불러오지 못했습니다.</p>');
      return;
    }
    box.innerHTML = '<div class="res-head"><div><div class="res-title">보완 경로 — ' + esc(school.name) + '</div>' +
      '<div class="res-sub">미개설 과목 ' + miss.length + '개의 실제 신청 경로 · ' + esc(global.Remediation ? global.Remediation.forSchool(school).region : '전국') + ' 기준</div></div>' +
      '<div class="res-unit">' + termBtn('공동교육과정') + termBtn('온라인학교') + '</div></div>' +
      (global.Remediation ? global.Remediation.cardsHtml(miss, school, { max: 12, perSubject: 4 }) : '<p class="hint">보완 경로 데이터를 불러오지 못했습니다.</p>');
  };

  /* ---------- S3: 브리핑용 사실 묶음 ---------- */
  UI.briefFacts = function () {
    var school = planSchool();
    var targets = resolvedTargets();
    if (!targets.length && UI.state.uniName && UI.state.unitKey !== null && UI.state.unitKey !== '') {
      var uni0 = global.Data.findUniversity(UI.state.uniName);
      var unit0 = uni0 && uni0.units ? uni0.units[Number(UI.state.unitKey)] : null;
      if (uni0 && unit0) targets = [{ uni: uni0, unit: unit0 }];
    }
    if (!school || !targets.length) return null;
    var facts = {
      school: {
        name: school.name, area: school.area, district: school.district,
        kind: school.subkind || school.kind, dataStatus: school.dataStatus,
        cohortYear: school.cohortYear || '', source: school.sourceFile || '',
        students: school.students || {}
      },
      targets: [],
      common: null
    };
    if (targets.length > 1) {
      var cmp = global.Compare.build(school, targets);
      facts.targets = cmp.targets.map(function (t) {
        return {
          university: t.uniName, unit: t.unitName,
          core: t.coreSum, recommended: t.recSum, missingCount: t.totalSum.none,
          source: t.sourceRef || ''
        };
      });
      facts.common = {
        coreTotal: cmp.summary.commonCoreTotal, coreMet: cmp.summary.commonCoreMet,
        recTotal: cmp.summary.commonRecTotal, recMet: cmp.summary.commonRecMet,
        missing: cmp.commonMissing.map(function (r) { return r.label; })
      };
    } else {
      var m = global.Match.match(school, targets[0].unit);
      facts.targets = [{
        university: targets[0].uni.name,
        unit: targets[0].unit.unit || '',
        core: m.coreSum, recommended: m.recSum, missingCount: m.totalSum.none,
        subjects: m.core.map(function (x) { return { name: x.label, status: x.status }; })
          .concat(m.rec.map(function (x) { return { name: x.label, status: x.status }; }))
      }];
    }
    return facts;
  };

  global.UI = UI;
})(window);
