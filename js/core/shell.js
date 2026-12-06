(function (global) {
  'use strict';

  /**
   * W4-01: 공통 7페이지 셸 (헤더·모바일 5탭 바·인라인 SVG 스프라이트·<dialog> 30초 가이드·토스트·공통 푸터).
   * - 이모지 UI 아이콘 전면 금지: 1.75px 선 두께 인라인 SVG 심볼 사용
   * - 모달은 네이티브 <dialog>, 더보기 메뉴·출처 안내 등은 네이티브 [popover="auto"] 사용
   */
  var NAV_ITEMS = [
    { id: 'home', href: 'index.html', label: '홈', icon: 'home' },
    { id: 'schools', href: 'schools.html', label: '고교 탐색', icon: 'school' },
    { id: 'universities', href: 'universities.html', label: '대학·전공 탐색', mobLabel: '대학·전공', icon: 'uni' },
    { id: 'planner', href: 'planner.html', label: '진학 설계', icon: 'plan' },
    { id: 'grades', href: 'grades.html', label: '내신 시뮬레이션', icon: 'chart' },
    { id: 'my-plan', href: 'my-plan.html', label: '나의 계획', icon: 'folder' },
    { id: 'guide', href: 'guide.html', label: '입시 가이드', icon: 'book' }
  ];

  var SPRITE_HTML =
    '<svg aria-hidden="true" style="position:absolute;width:0;height:0;overflow:hidden">' +
    '<defs>' +
    '<symbol id="ic-home" viewBox="0 0 24 24"><path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/></symbol>' +
    '<symbol id="ic-school" viewBox="0 0 24 24"><path d="M3 10 12 4l9 6"/><path d="M5 10v10h14V10"/><path d="M9 20v-5h6v5"/></symbol>' +
    '<symbol id="ic-uni" viewBox="0 0 24 24"><path d="M2 9 12 4l10 5-10 5z"/><path d="M6 11.5v5.5c0 1.7 2.7 3 6 3s6-1.3 6-3v-5.5"/></symbol>' +
    '<symbol id="ic-plan" viewBox="0 0 24 24"><rect x="4" y="4" width="16" height="16" rx="2"/><path d="M8 9h8M8 13h8M8 17h5"/></symbol>' +
    '<symbol id="ic-chart" viewBox="0 0 24 24"><path d="M4 19h16"/><path d="M7 15v-4M12 15V7M17 15v-7"/></symbol>' +
    '<symbol id="ic-folder" viewBox="0 0 24 24"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></symbol>' +
    '<symbol id="ic-book" viewBox="0 0 24 24"><path d="M4 5a2 2 0 0 1 2-2h5v17H6a2 2 0 0 1-2-2z"/><path d="M20 5a2 2 0 0 0-2-2h-5v17h5a2 2 0 0 0 2-2z"/></symbol>' +
    '<symbol id="ic-menu" viewBox="0 0 24 24"><circle cx="12" cy="5" r="1.5"/><circle cx="12" cy="12" r="1.5"/><circle cx="12" cy="19" r="1.5"/></symbol>' +
    '<symbol id="ic-help" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 0 1 5 .8c0 1.7-2.5 2-2.5 3.7"/><circle cx="12" cy="17.2" r=".7"/></symbol>' +
    '<symbol id="ic-upload" viewBox="0 0 24 24"><path d="M12 16V5"/><path d="m7 10 5-5 5 5"/><path d="M4 19h16"/></symbol>' +
    '<symbol id="ic-print" viewBox="0 0 24 24"><path d="M6 9V4h12v5"/><rect x="4" y="9" width="16" height="8" rx="2"/><path d="M6 14h12v6H6z"/></symbol>' +
    '<symbol id="ic-check" viewBox="0 0 24 24"><path d="m5 12 5 5L20 7"/></symbol>' +
    '<symbol id="ic-alert" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 8v5"/><circle cx="12" cy="16.5" r=".7"/></symbol>' +
    '<symbol id="ic-close" viewBox="0 0 24 24"><path d="m6 6 12 12M18 6 6 18"/></symbol>' +
    '</defs></svg>';

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function icon(name, extraClass) {
    return '<svg class="icon ' + (extraClass || '') + '" aria-hidden="true"><use href="#ic-' + esc(name) + '"></use></svg>';
  }

  function statusBadge(offeringStatus, conditional, actualClassStatus, otherTermObs) {
    var html = '';
    if (offeringStatus === 'offered_confirmed') {
      html += conditional
        ? '<span class="badge badge-cond">선택군 조건부</span>'
        : '<span class="badge badge-offered">편성 확인</span>';
    } else if (offeringStatus === 'not_offered_confirmed') {
      html += '<span class="badge badge-missing">미편성 확인</span>';
    } else {
      html += '<span class="badge badge-unavail">확인 불가</span>';
    }
    if (actualClassStatus === 'verified_opened') {
      html += ' <span class="badge badge-actual">시간표 개설확인</span>';
    } else if (Array.isArray(otherTermObs) && otherTermObs.length > 0) {
      html += ' <span class="badge badge-unavail">타 연도·학기 수업이력</span>';
    }
    return html;
  }

  function feasibilityBadge(status) {
    var map = {
      feasible: ['badge-offered', '동시 수강 가능'],
      conditionally_feasible: ['badge-cond', '조건부 가능'],
      infeasible: ['badge-missing', '수강 제약 충돌'],
      indeterminate: ['badge-unavail', '확인 불가(자료 보완 필요)'],
      search_incomplete: ['badge-cond', '탐색 제한(범위 확인 필요)']
    };
    var row = map[status] || ['badge-unavail', '상태 미확인'];
    return '<span class="badge ' + row[0] + '">' + esc(row[1]) + '</span>';
  }

  function toast(msg) {
    var region = document.getElementById('v2ToastRegion');
    if (!region) return;
    var item = document.createElement('div');
    item.className = 'toast';
    item.setAttribute('role', 'status');
    item.textContent = msg;
    region.appendChild(item);
    setTimeout(function () { item.remove(); }, 3200);
  }

  function initShell(activePageId) {
    if (document.getElementById('v2ShellMounted')) return;
    var marker = document.createElement('div');
    marker.id = 'v2ShellMounted';
    marker.hidden = true;
    document.body.prepend(marker);

    // SVG sprite + skip link
    document.body.insertAdjacentHTML('afterbegin', SPRITE_HTML + '<a class="skip-link" href="#mainContent">본문으로 바로가기</a>');

    // Header
    var header = document.getElementById('siteHeader');
    if (header) {
      header.className = 'site-header';
      header.innerHTML =
        '<div class="header-inner">' +
        '  <a class="brand-link" href="index.html">' + icon('school') + ' <span>과목나침반</span> <span class="badge badge-cond" aria-label="V2.0 베타 버전">V2.0 Beta</span></a>' +
        '  <nav class="desktop-nav" aria-label="주요 메뉴">' +
        NAV_ITEMS.map(function (it) {
          var cur = it.id === activePageId ? ' aria-current="page"' : '';
          return '<a class="nav-link" href="' + it.href + '"' + cur + '>' + icon(it.icon, 'icon-sm') + '<span>' + it.label + '</span></a>';
        }).join('') +
        '  </nav>' +
        '  <div class="header-actions">' +
        '    <button type="button" class="btn btn-sm btn-soft" id="btnOpenQuickGuide">' + icon('help', 'icon-sm') + '<span>이용 안내</span></button>' +
        '  </div>' +
        '</div>';
    }

    // Mobile 5-tab bottom bar + More popover
    var mobNav = document.getElementById('mobileNav');
    if (mobNav) {
      mobNav.className = 'mobile-nav';
      mobNav.setAttribute('aria-label', '모바일 하단 메뉴');
      var primaryIds = ['home', 'schools', 'universities', 'planner'];
      var moreActive = ['grades', 'my-plan', 'guide'].indexOf(activePageId) >= 0;
      mobNav.innerHTML =
        primaryIds.map(function (pid) {
          var it = NAV_ITEMS.find(function (x) { return x.id === pid; });
          var cur = it.id === activePageId ? ' aria-current="page"' : '';
          return '<a class="mob-tab" href="' + it.href + '"' + cur + '>' + icon(it.icon) + '<span>' + (it.mobLabel || it.label) + '</span></a>';
        }).join('') +
        '<button type="button" class="mob-tab" popovertarget="mobMorePopover"' + (moreActive ? ' aria-current="page"' : '') + '>' +
        icon('menu') + '<span>더보기</span></button>';
    }

    // More popover & 30s Quick Guide <dialog> & toast container
    var extraHtml =
      '<div id="mobMorePopover" popover="auto" class="v2-popover" aria-label="추가 메뉴">' +
      '  <div class="stack" style="gap:0.4rem">' +
      '    <a class="nav-link" href="grades.html">' + icon('chart', 'icon-sm') + '<span>내신 시뮬레이션</span></a>' +
      '    <a class="nav-link" href="my-plan.html">' + icon('folder', 'icon-sm') + '<span>나의 계획</span></a>' +
      '    <a class="nav-link" href="guide.html">' + icon('book', 'icon-sm') + '<span>입시 가이드</span></a>' +
      '  </div>' +
      '</div>' +
      '<dialog id="quickGuideDialog" class="v2-dialog" aria-labelledby="quickGuideTitle">' +
      '  <div class="dialog-head">' +
      '    <h2 id="quickGuideTitle" style="margin:0;font-size:1.125rem">과목나침반 30초 이용 안내</h2>' +
      '    <button type="button" class="btn btn-sm" id="btnCloseQuickGuide" aria-label="창 닫기">' + icon('close', 'icon-sm') + '</button>' +
      '  </div>' +
      '  <div class="dialog-body stack">' +
      '    <p><strong>과목나침반 V2.0 Beta</strong> (데이터 기준일 2026-12-06)는 2022 개정 교육과정·고교학점제·2028학년도 이후 대입 공시 자료를 바탕으로 고등학교별 편성 과목 구조, 선택군 제약, 이수 학점 기준, 외부 보완 경로를 사실 기반으로 대조하는 교육과정 설계 도구입니다.</p>' +
      '    <div class="banner banner-info">이 서비스는 합격 가능성 예측, 학교 서열화, 내신 손익 계산을 제공하지 않습니다. 베타 버전의 자동 추출 과정상 일부 공시 편제표 과목이 누락될 수 있으며, 확인되지 않은 공시 자료는 임의로 추정하지 않고 ‘확인 불가’로 구분합니다. 최종 수강·진학 결정 전 학교 교육과정 편제표 및 대학 입학처 원문을 확인하시기 바랍니다.</div>' +
      '    <h3>6가지 독립 상태 구분</h3>' +
      '    <ul>' +
      '      <li><span class="badge badge-offered">편성 확인</span> 학교 교육과정 편제표에 과목이 확인됨</li>' +
      '      <li><span class="badge badge-cond">선택군 조건부</span> 동일 학기 내 택1·택N 제약으로 일부만 선택 가능</li>' +
      '      <li><span class="badge badge-missing">미편성 확인</span> 전체 학년·교과군이 완전 검증된 학교 편제표에서 미확인</li>' +
      '      <li><span class="badge badge-unavail">확인 불가</span> 부분 확인(partial) 또는 확인 필요 학교 등 원문 범위 부족</li>' +
      '      <li><span class="badge badge-actual">시간표 개설확인</span> NEIS 시간표 기준 실제 수업 개설 추가 확인</li>' +
      '      <li><span class="badge badge-remedy">외부 이수 가능</span> 공동교육과정·온라인학교·학교 밖 교육 경로 연계(석차등급 ㆍ 처리 포함)</li>' +
      '    </ul>' +
      '    <p class="muted">로컬 PDF 업로드와 API 키는 현재 브라우저 세션(sessionStorage)에만 보관됩니다. 서비스 자체 서버에 저장되지 않으며, 사용자가 AI 요약·API 확인을 명시적으로 실행할 때에만 브라우저에서 해당 외부 제공자로 직접 전송됩니다.</p>' +
      '  </div>' +
      '  <div class="dialog-foot">' +
      '    <a href="guide.html" class="btn btn-soft">전체 정책·자료 기준 보기</a>' +
      '    <button type="button" class="btn btn-primary" id="btnConfirmQuickGuide">닫기</button>' +
      '  </div>' +
      '</dialog>' +
      '<div id="v2ToastRegion" class="toast-region" aria-live="polite"></div>';
    document.body.insertAdjacentHTML('beforeend', extraHtml);

    var footer = document.getElementById('siteFooter');
    if (footer) {
      footer.className = 'site-footer';
      footer.innerHTML =
        '<div class="footer-inner">' +
        '  <span>과목나침반 V2.0 Beta · 데이터 기준일 2026-12-06 · 공시·입학처·NEIS 원문 기반(최종 확인은 원문 기준 · 학교 서열화·합격 가능성 산정 미제공)</span>' +
        '  <span>로그인·서버 저장 없음 · <a href="guide.html">정책 출처 및 데이터 한계</a></span>' +
        '</div>';
    }

    var dlg = document.getElementById('quickGuideDialog');
    var openBtn = document.getElementById('btnOpenQuickGuide');
    var closeBtn = document.getElementById('btnCloseQuickGuide');
    var okBtn = document.getElementById('btnConfirmQuickGuide');
    if (openBtn && dlg) {
      openBtn.addEventListener('click', function () {
        if (typeof dlg.showModal === 'function') dlg.showModal();
        else dlg.setAttribute('open', 'open');
      });
    }
    [closeBtn, okBtn].forEach(function (btn) {
      if (btn && dlg) btn.addEventListener('click', function () {
        if (typeof dlg.close === 'function') dlg.close();
        else dlg.removeAttribute('open');
      });
    });
    if (dlg) {
      dlg.addEventListener('click', function (ev) {
        if (ev.target === dlg && typeof dlg.close === 'function') dlg.close();
      });
    }

    function ensureTableWraps() {
      document.querySelectorAll('.table-wrap:not([tabindex])').forEach(function (tw) {
        tw.setAttribute('tabindex', '0');
        if (!tw.getAttribute('role')) tw.setAttribute('role', 'region');
        if (!tw.getAttribute('aria-label')) tw.setAttribute('aria-label', '데이터 표 가로 스크롤 영역');
      });
    }
    ensureTableWraps();
    if (typeof MutationObserver !== 'undefined') {
      new MutationObserver(ensureTableWraps).observe(document.body, { childList: true, subtree: true });
    }
  }

  var CHOSUNG = ['ㄱ', 'ㄲ', 'ㄴ', 'ㄷ', 'ㄸ', 'ㄹ', 'ㅁ', 'ㅂ', 'ㅃ', 'ㅅ', 'ㅆ', 'ㅇ', 'ㅈ', 'ㅉ', 'ㅊ', 'ㅋ', 'ㅌ', 'ㅍ', 'ㅎ'];

  function chosungOf(text) {
    var out = '';
    var s = String(text || '');
    for (var i = 0; i < s.length; i++) {
      var code = s.charCodeAt(i);
      if (code >= 0xAC00 && code <= 0xD7A3) {
        out += CHOSUNG[Math.floor((code - 0xAC00) / 588)];
      } else {
        out += s[i].toLowerCase();
      }
    }
    return out;
  }

  function chosungMatch(text, query) {
    var q = String(query || '').trim().toLowerCase();
    if (!q) return true;
    var t = String(text || '').toLowerCase();
    if (t.indexOf(q) !== -1) return true;
    if (/^[ㄱ-ㅎ\s]+$/.test(q)) {
      return chosungOf(t).replace(/\s+/g, '').indexOf(q.replace(/\s+/g, '')) !== -1;
    }
    return false;
  }

  global.Shell = {
    NAV_ITEMS: NAV_ITEMS,
    esc: esc,
    icon: icon,
    statusBadge: statusBadge,
    feasibilityBadge: feasibilityBadge,
    toast: toast,
    initShell: initShell,
    chosungMatch: chosungMatch
  };
})(window);
