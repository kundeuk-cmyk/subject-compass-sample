/* 사용설명서 팝업 — 헤더·히어로·푸터에서 열고, ✕ / 배경 클릭 / ESC 로 닫는다. */
(function (global) {
  'use strict';

  var modal = null, backdrop = null, lastFocus = null;

  function el(id) { return document.getElementById(id); }

  function isOpen() {
    return !!(modal && !modal.hidden);
  }

  function open() {
    modal = modal || el('guideModal');
    backdrop = backdrop || el('guideBackdrop');
    if (!modal || !backdrop) return;
    lastFocus = document.activeElement;
    backdrop.hidden = false;
    modal.hidden = false;
    document.body.classList.add('guide-open');
    modal.scrollTop = 0;
    var body = modal.querySelector('.modal-body');
    if (body) body.scrollTop = 0;
    var close = el('btnGuideClose');
    if (close) close.focus();
  }

  function close() {
    if (!isOpen()) return;
    modal.hidden = true;
    backdrop.hidden = true;
    document.body.classList.remove('guide-open');
    if (lastFocus && lastFocus.focus) {
      try { lastFocus.focus(); } catch (e) { /* noop */ }
    }
  }

  function toggle() { if (isOpen()) close(); else open(); }

  function bind() {
    modal = el('guideModal');
    backdrop = el('guideBackdrop');
    if (!modal || !backdrop) return;

    ['btnGuide', 'btnGuideHero', 'btnGuideFoot'].forEach(function (id) {
      var b = el(id);
      if (b) b.addEventListener('click', open);
    });
    var c = el('btnGuideClose');
    if (c) c.addEventListener('click', close);
    var s = el('btnGuideStart');
    if (s) s.addEventListener('click', close);
    backdrop.addEventListener('click', close);

    document.addEventListener('keydown', function (e) {
      if (!isOpen()) return;
      if (e.key === 'Escape') { e.preventDefault(); close(); return; }
      /* 간단한 포커스 가둠: Tab 이 팝업 밖으로 나가지 않게 한다 */
      if (e.key === 'Tab') {
        var items = modal.querySelectorAll('button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])');
        if (!items.length) return;
        var first = items[0], last = items[items.length - 1];
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bind);
  } else {
    bind();
  }

  global.Guide = { open: open, close: close, toggle: toggle, isOpen: isOpen };
})(window);
