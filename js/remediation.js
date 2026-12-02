/* S2 — 공동교육과정·온라인학교 실제 보완 경로 안내
 *
 * 데이터: data/remediation.json (수동 큐레이션, 기준 학기·확인일 명시)
 * 원칙: ① 살아 있는 공식 사이트만 수록한다 — 모든 url 은 2026-12-02 HTTP 200 확인분이고,
 *        접속되지 않는 주소는 데이터에서 삭제했다.
 *      ② 개설 여부·신청 결과는 기관 공고 확인이 필요하다는 고지를 항상 붙인다.
 *      ③ 링크가 죽었을 때를 대비해 '검색으로 찾기' 대체 경로를 함께 제공한다.
 */
(function (global) {
  'use strict';

  var esc = global.Util.esc;

  var R = {
    data: null,
    meta: null
  };

  R.set = function (json) {
    R.data = json || { institutions: [], regions: {}, meta: {} };
    R.meta = R.data.meta || {};
  };

  function regionOf(school) {
    if (!school || !school.area) return '전국';
    return String(school.area);
  }

  /* 지역에 맞는 기관 목록(전국 기관은 항상 포함, 지역 기관을 먼저) */
  R.forSchool = function (school) {
    var region = regionOf(school);
    var all = (R.data && R.data.institutions) || [];
    var local = all.filter(function (i) { return i.region === region; });
    var nationwide = all.filter(function (i) { return i.region === '전국'; });
    var links = (R.data && R.data.regions && R.data.regions[region]) || [];
    if (!links.length) {
      links = local.map(function (i) { return { kind: i.kind, name: i.name, url: i.url, linkStatus: i.linkStatus }; });
    }
    return {
      region: region,
      meta: R.meta || {},
      list: local.concat(nationwide),
      local: local,
      nationwide: nationwide,
      links: links
    };
  };

  R.searchUrl = function (inst, subject) {
    var q = (subject ? subject + ' ' : '') + (inst.fallbackQuery || inst.name);
    return 'https://search.naver.com/search.naver?query=' + encodeURIComponent(q);
  };

  function instHtml(inst, subject) {
    var link = inst.linkStatus === 'ok'
      ? '<a class="btn btn-line btn-sm" href="' + esc(inst.url) + '" target="_blank" rel="noopener noreferrer" title="새 창에서 기관 페이지가 열립니다">기관 페이지 ↗</a>'
      : '<span class="badge b-man"><span class="b-ic" aria-hidden="true">!</span>링크 확인 필요</span>';
    return '<li class="ri">' +
      '<div class="ri-top"><b>' + esc(inst.name) + '</b> <span class="rem-kind">' + esc(inst.kind) + '</span>' +
        (inst.region === '전국' ? ' <span class="rem-kind">전국</span>' : '') + '</div>' +
      '<div class="ri-meta"><span class="ri-k">신청 시기</span> ' + esc(inst.applyWindow) + '</div>' +
      '<div class="ri-meta"><span class="ri-k">대상 과목</span> ' + esc(inst.scope) + '</div>' +
      (inst.howTo && inst.howTo.length
        ? '<ul class="ri-how">' + inst.howTo.map(function (h) { return '<li>' + esc(h) + '</li>'; }).join('') + '</ul>'
        : '') +
      (inst.linkStatus === 'ok' ? '' :
        '<div class="ri-meta muted">' + esc(inst.linkNote || '링크 상태를 확인하지 못했습니다.') + '</div>') +
      '<div class="ri-act">' + link +
        '<a class="btn btn-ghost btn-sm" href="' + esc(R.searchUrl(inst, subject)) + '" target="_blank" rel="noopener noreferrer">' +
          '검색으로 찾기 ↗</a>' +
      '</div>' +
      '</li>';
  }

  function metaNote(school) {
    var m = R.meta || {};
    return '<p class="rem-note"><b>기관 공고 확인 필요</b> · 기준 학기 ' + esc(m.baseTerm || '–') +
      ' · 확인일 ' + esc(m.checkedAt || '–') + '<br>' +
      esc(m.disclaimer || '') + '</p>' +
      (m.commonRules && m.commonRules.length
        ? '<details class="fold rem-rules"><summary>공동교육과정 공통 이수 기준 보기</summary><ul class="rem-rule-list">' +
          m.commonRules.map(function (r) { return '<li>' + esc(r) + '</li>'; }).join('') + '</ul></details>'
        : '');
  }
  R.metaNote = metaNote;

  /* 내 지역 공식 바로가기 — 2026-12-02 접속 확인분만 */
  R.regionLinksHtml = function (school) {
    var info = R.forSchool(school);
    var m = R.meta || {};
    var head = '<div class="rem-region"><b class="rem-region-h">' + esc(info.region === '전국' ? '지역' : info.region) +
      ' 공식 경로</b>';
    /* 상세 기관이 있는 지역(서울·경기)은 그 목록을, 나머지는 regions 바로가기를 쓴다 */
    var links = info.links.length ? info.links : info.local.map(function (i) {
      return { kind: i.kind, name: i.name, url: i.url };
    });
    if (!links.length) {
      return head + '<p class="hint">이 지역의 개별 주소는 확인하지 않았습니다. 아래 <b>고교학점제 공식 홈페이지 — 시·도별 바로가기</b>에서 ' +
        esc(info.region) + '을 골라 지원센터·온라인학교·공동교육과정 사이트로 이동하세요.</p></div>';
    }
    return head + '<div class="rem-region-links">' + links.map(function (l) {
      return '<a class="rem-link" href="' + esc(l.url) + '" target="_blank" rel="noopener noreferrer">' +
        '<span class="rl-kind">' + esc(l.kind) + '</span><span class="rl-name">' + esc(l.name) + '</span></a>';
    }).join('') + '</div>' +
      '<p class="hint">' + esc(m.linkPolicy || '접속이 확인된 공식 사이트만 표시합니다.') +
      (links.length < 3 ? ' 이 지역은 확인된 경로만 표시했으니, 전체 목록은 위 시·도별 바로가기에서 보세요.' : '') +
      '</p></div>';
  };

  /* 과목 목록 → 보완 경로 카드 HTML */
  R.cardsHtml = function (subjects, school, opts) {
    opts = opts || {};
    var info = R.forSchool(school);
    var names = [];
    (subjects || []).forEach(function (s) {
      var n = typeof s === 'string' ? s : s.label;
      if (n && names.indexOf(n) === -1) names.push(n);
    });
    if (!names.length) return '';
    var max = opts.max || 8;
    var shown = names.slice(0, max);
    var per = opts.perSubject || 4;
    var body = shown.map(function (n) {
      return '<li class="rem-card">' +
        '<div class="rem-head"><b>' + esc(n) + '</b> <span class="badge b-man"><span class="b-ic" aria-hidden="true">○</span>이 학교 미개설</span></div>' +
        '<ul class="rem-insts">' + info.list.slice(0, per).map(function (i) {
          return instHtml(i, n);
        }).join('') + '</ul></li>';
    }).join('');
    return metaNote(school) + R.regionLinksHtml(school) +
      '<ul class="rem-list">' + body + '</ul>' +
      (names.length > shown.length
        ? '<p class="hint">이하 ' + (names.length - shown.length) + '과목은 같은 경로로 확인할 수 있습니다.</p>' : '');
  };

  /* 과목을 특정하지 않고 기관 목록만 보여 줄 때(미개설 과목이 없을 때) */
  R.institutionListHtml = function (school) {
    var info = R.forSchool(school);
    return R.regionLinksHtml(school) +
      '<ul class="rem-insts rem-insts-all">' + info.list.map(function (i) {
        return instHtml(i, '');
      }).join('') + '</ul>';
  };

  /* 결과 안의 한 줄 요약(접기) */
  R.briefHtml = function (subjects, school) {
    var names = [];
    (subjects || []).forEach(function (s) {
      var n = typeof s === 'string' ? s : s.label;
      if (n && names.indexOf(n) === -1) names.push(n);
    });
    if (!names.length) return '';
    var info = R.forSchool(school);
    return '<p class="rem-brief"><b>' + names.length + '과목</b>의 실제 보완 경로 — ' +
      info.list.map(function (i) { return esc(i.name); }).join(' · ') +
      ' <span class="muted">· 기관 공고 확인 필요</span>' +
      ' <button class="btn btn-ghost btn-sm" type="button" data-view-go="path">보완 경로 보기</button></p>';
  };

  global.Remediation = R;
})(window);
